"""Model Control Center API: routing policy, task execution, usage, budget, benchmark.

Mounted by ``hcis.main`` (the orchestrator owns the mount); this file only creates
the router. Every endpoint routes through :class:`ModelControlService`, so the
privacy / capability / budget gates cannot be bypassed from the API surface.
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from hcis.api.deps import get_session
from hcis.core.enums_ext import RC0_TASK_CLASSES, TaskClass
from hcis.model_control.benchmark import BENCHMARK_ID, BENCHMARK_VERSION, BenchmarkRunner
from hcis.model_control.registry import ModelRegistry, RegistryError
from hcis.model_control.secrets import get_secret_store
from hcis.model_control.service import (CapabilityMismatch, ModelControlService, NoEligibleModel,
                                        PrivacyBlocked)
from hcis.model_control.usage import BudgetGuard, BudgetBlocked, UsageLedger, day_start, month_start

router = APIRouter(prefix="/model-control", tags=["model-control"])
registry = ModelRegistry(secret_store=get_secret_store())
ledger = UsageLedger()
budget_guard = BudgetGuard(ledger)
service = ModelControlService(registry=registry, ledger=ledger, budget=budget_guard)


class RoutingPolicyBody(BaseModel):
    mode: str
    primary_model_profile_id: Optional[str] = None
    fallback_model_profile_ids: list[str] = Field(default_factory=list)
    privacy_requirement: str = "SOURCE_POLICY"
    min_capabilities: dict = Field(default_factory=dict)
    max_cost: Optional[float] = None
    complexity_thresholds: Optional[list[dict]] = None
    required_capabilities: list[str] = Field(default_factory=list)
    notes: Optional[str] = None
    max_attempts: int = 3


class TaskRunBody(BaseModel):
    task_class: str
    source_version_id: Optional[str] = None
    privacy_class: Optional[str] = None
    required_capabilities: list[str] = Field(default_factory=list)
    prompt_name: Optional[str] = None
    json_schema: Optional[dict] = None
    payload: dict = Field(default_factory=dict)
    images: Optional[list[str]] = None
    model_profile_id: Optional[str] = None
    max_attempts: Optional[int] = None
    derived_ref: Optional[str] = None
    commit: bool = True


class BudgetBody(BaseModel):
    scope: str = "GLOBAL"
    task_class: Optional[str] = None
    daily_usd_limit: Optional[float] = None
    monthly_usd_limit: Optional[float] = None
    per_task_max_usd: Optional[float] = None
    cloud_allowed: bool = True
    local_only_mode: bool = False
    enforced: bool = True


class PromptBody(BaseModel):
    task_class: str
    name: str
    content: str
    version: Optional[str] = None


class StaleBody(BaseModel):
    derived_ref: str
    reason: str


def _http(exc: Exception) -> HTTPException:
    if isinstance(exc, PrivacyBlocked):
        return HTTPException(403, detail={"code": "BLOCKED_PRIVACY_POLICY", "detail": exc.detail})
    if isinstance(exc, BudgetBlocked):
        return HTTPException(403, detail={"code": "BLOCKED_BUDGET_POLICY", "detail": exc.detail})
    if isinstance(exc, CapabilityMismatch):
        return HTTPException(415, detail={"code": "CAPABILITY_MISMATCH", "detail": exc.detail})
    if isinstance(exc, NoEligibleModel):
        return HTTPException(409, detail={"code": "NO_ELIGIBLE_MODEL", "detail": exc.detail})
    if isinstance(exc, RegistryError):
        return HTTPException(400, detail={"code": exc.code, "detail": exc.detail})
    if isinstance(exc, HTTPException):
        return exc
    return HTTPException(500, detail={"code": type(exc).__name__, "detail": str(exc)[:300]})


@router.get("/summary")
def summary(session: Session = Depends(get_session)) -> dict:
    providers = registry.list_providers(session)
    models = registry.list_model_profiles(session)
    return {"providers": len(providers), "models": len(models),
            "local_models": sum(1 for m in models if m.get("discovery") and m["capability_source"]),
            "task_classes": [str(t.value) for t in RC0_TASK_CLASSES],
            "routing": service and registry.list_routing_policies(session),
            "budget_policies": budget_guard.list_policies(session)}


# --------------------------------------------------------------------------- #
# routing policy (M3)
# --------------------------------------------------------------------------- #
@router.get("/routing")
def list_routing(session: Session = Depends(get_session)) -> dict:
    return {"policies": registry.list_routing_policies(session),
            "task_classes": sorted(str(t.value) for t in TaskClass),
            "modes": ["FIXED", "PREFERRED_WITH_FALLBACK", "AUTO"]}


@router.get("/routing/{task_class}")
def get_routing(task_class: str, session: Session = Depends(get_session)) -> dict:
    try:
        policy = registry.get_routing_policy(session, task_class)
        if policy is None:
            raise HTTPException(404, detail={"code": "ROUTING_POLICY_NOT_FOUND",
                                             "task_class": task_class})
        return policy
    except HTTPException:
        raise
    except Exception as exc:
        raise _http(exc) from exc


@router.put("/routing/{task_class}")
def put_routing(task_class: str, body: RoutingPolicyBody,
                session: Session = Depends(get_session)) -> dict:
    try:
        policy = registry.upsert_routing_policy(
            session, task_class, mode=body.mode, primary_model_profile_id=body.primary_model_profile_id,
            fallback_model_profile_ids=body.fallback_model_profile_ids,
            privacy_requirement=body.privacy_requirement, min_capabilities=body.min_capabilities,
            max_cost=body.max_cost, complexity_thresholds=body.complexity_thresholds,
            required_capabilities=body.required_capabilities, notes=body.notes,
            max_attempts=body.max_attempts)
        session.commit()
        return policy
    except Exception as exc:
        session.rollback()
        raise _http(exc) from exc


@router.get("/routing/{task_class}/decision")
async def routing_decision(task_class: str, session: Session = Depends(get_session),
                          privacy_class: str = "LOCAL_PREFERRED",
                          text: str = "", complexity: Optional[float] = None) -> dict:
    """Explainable AUTO decision: which candidate ranks where and why (docs/22)."""
    try:
        policy = registry.get_routing_policy(session, task_class) or {}
        metas = registry.candidate_metas(session)
        score = complexity if complexity is not None else None
        if score is None:
            from hcis.model_control.router import complexity_score
            score = complexity_score(text=text)["score"]
        trace = service.router.decision_trace(source_privacy=privacy_class,
                                             required_capabilities=set(policy.get(
                                                 "required_capabilities") or ["text"]),
                                             metas=metas, complexity=score, policy=policy,
                                             thresholds=policy.get("complexity_thresholds"))
        return {"task_class": task_class, "privacy_class": privacy_class, "complexity": score, **trace}
    except PermissionError as exc:
        raise HTTPException(403, detail={"code": "BLOCKED_PRIVACY_POLICY",
                                         "detail": {"task_class": task_class}}) from exc
    except RuntimeError as exc:
        raise HTTPException(409, detail={"code": str(exc), "detail": {"task_class": task_class}}) from exc


# --------------------------------------------------------------------------- #
# task execution (M4-M8)
# --------------------------------------------------------------------------- #
@router.post("/tasks/run")
async def run_task(body: TaskRunBody, session: Session = Depends(get_session)) -> dict:
    try:
        result = await service.run_task(
            body.task_class, source_version_id=body.source_version_id,
            privacy_class=body.privacy_class, required_capabilities=set(body.required_capabilities),
            prompt_name=body.prompt_name, json_schema=body.json_schema, payload=body.payload,
            images=body.images, model_profile_id=body.model_profile_id,
            max_attempts=body.max_attempts, derived_ref=body.derived_ref,
            session=session, commit=body.commit)
        if body.commit:
            session.commit()
        return result.as_dict()
    except (PrivacyBlocked, CapabilityMismatch, NoEligibleModel, BudgetBlocked) as exc:
        # A block is itself a recorded fact: keep the ModelCall / ExtractionRun rows
        # instead of rolling them back, so "attempted and refused" stays auditable.
        try:
            session.commit()
        except Exception:  # pragma: no cover - persistence failure must not hide the block
            session.rollback()
        raise _http(exc) from exc
    except (RegistryError, HTTPException) as exc:
        session.rollback()
        raise _http(exc) from exc
    except Exception as exc:
        session.rollback()
        raise _http(exc) from exc


@router.get("/derivations")
def derivations(session: Session = Depends(get_session), task_class: Optional[str] = None,
               source_version_id: Optional[str] = None, model_profile_id: Optional[str] = None,
               limit: int = 50) -> dict:
    return {"extraction_runs": service.derivation_history(session, task_class=task_class,
                                                          source_version_id=source_version_id,
                                                          model_profile_id=model_profile_id, limit=limit)}


@router.get("/prompts")
def list_prompts(session: Session = Depends(get_session), task_class: Optional[str] = None) -> dict:
    from hcis.domain.models_ext import PromptTemplate
    from sqlalchemy import select
    stmt = select(PromptTemplate)
    if task_class:
        stmt = stmt.where(PromptTemplate.task_class == task_class)
    rows = session.scalars(stmt.order_by(PromptTemplate.created_at.desc())).all()
    return {"prompts": [{"prompt_template_id": r.id, "task_class": r.task_class, "name": r.name,
                         "version": r.version, "sha256": r.sha256, "active": r.active,
                         "content": r.content} for r in rows]}


@router.post("/prompts", status_code=201)
def put_prompt(body: PromptBody, session: Session = Depends(get_session)) -> dict:
    try:
        result = service.ensure_prompt(session, task_class=body.task_class, name=body.name,
                                      content=body.content, version=body.version)
        session.commit()
        return result
    except Exception as exc:
        session.rollback()
        raise _http(exc) from exc


# --------------------------------------------------------------------------- #
# usage + budget (M7 / M9)
# --------------------------------------------------------------------------- #
@router.get("/usage")
def usage(session: Session = Depends(get_session), scope: str = "today") -> dict:
    since = day_start() if scope == "today" else (month_start() if scope == "month" else None)
    summary = ledger.summarize(session, since=since)
    summary["scope"] = scope
    return summary


@router.get("/calls")
def calls(session: Session = Depends(get_session), task_class: Optional[str] = None,
          model_profile_id: Optional[str] = None, status: Optional[str] = None,
          limit: int = 100) -> dict:
    return {"calls": ledger.calls(session, task_class=task_class, model_profile_id=model_profile_id,
                                 status=status, limit=limit)}


@router.get("/budget")
def list_budget(session: Session = Depends(get_session)) -> dict:
    return {"policies": budget_guard.list_policies(session),
            "spend": {"today_all": ledger.spend(session, since=day_start()),
                      "today_cloud": ledger.spend(session, since=day_start(), locality="CLOUD"),
                      "month_all": ledger.spend(session, since=month_start()),
                      "month_cloud": ledger.spend(session, since=month_start(), locality="CLOUD")}}


@router.put("/budget")
def put_budget(body: BudgetBody, session: Session = Depends(get_session)) -> dict:
    try:
        policy = budget_guard.upsert_policy(
            session, scope=body.scope, task_class=body.task_class, daily_usd_limit=body.daily_usd_limit,
            monthly_usd_limit=body.monthly_usd_limit, per_task_max_usd=body.per_task_max_usd,
            cloud_allowed=body.cloud_allowed, local_only_mode=body.local_only_mode,
            enforced=body.enforced)
        session.commit()
        return policy
    except ValueError as exc:
        raise HTTPException(400, detail={"code": str(exc)}) from exc
    except Exception as exc:
        session.rollback()
        raise _http(exc) from exc


@router.post("/budget/evaluate")
def evaluate_budget(session: Session = Depends(get_session), locality: str = "CLOUD",
                   task_class: Optional[str] = None, estimated_cost: Optional[float] = None) -> dict:
    decision = budget_guard.evaluate(session, locality=locality, task_class=task_class,
                                    estimated_cost=estimated_cost, raise_on_block=False)
    return {"locality": locality, "task_class": task_class, **decision}


# --------------------------------------------------------------------------- #
# benchmark (M3 AUTO input, docs/20 §14)
# --------------------------------------------------------------------------- #
@router.get("/benchmarks")
def benchmarks(session: Session = Depends(get_session), model_profile_id: Optional[str] = None,
               limit: int = 20) -> dict:
    from hcis.model_control.benchmark import benchmark_history
    return {"runs": benchmark_history(session, model_profile_id=model_profile_id, limit=limit),
            "benchmark_id": BENCHMARK_ID, "benchmark_version": BENCHMARK_VERSION,
            "epistemic_status": "ROUTING_SIGNAL_NOT_HISTORICAL_TRUTH"}


@router.post("/benchmarks/run")
async def run_benchmark(session: Session = Depends(get_session), model_profile_id: str = "",
                       privacy_class: str = "LOCAL_ONLY", limit: Optional[int] = None,
                       categories: Optional[str] = None) -> dict:
    if not model_profile_id:
        raise HTTPException(400, detail={"code": "MODEL_PROFILE_ID_REQUIRED"})
    runner = BenchmarkRunner(service, registry)
    from hcis.model_control.benchmark import CORPUS
    items = [item for item in CORPUS
             if not categories or item.category in {c.strip().upper() for c in categories.split(",")}]
    if limit:
        items = items[:int(limit)]
    try:
        payload = await runner.run(session, model_profile_id=model_profile_id,
                                  privacy_class=privacy_class, items=items)
        session.commit()
        return payload
    except Exception as exc:
        session.rollback()
        raise _http(exc) from exc


@router.post("/derivations/stale")
def mark_stale(body: StaleBody, session: Session = Depends(get_session)) -> dict:
    result = service.mark_stale(session, derived_ref=body.derived_ref, reason=body.reason)
    if result is None:
        raise HTTPException(404, detail={"code": "DERIVED_STATE_NOT_FOUND",
                                         "derived_ref": body.derived_ref})
    session.commit()
    return result
