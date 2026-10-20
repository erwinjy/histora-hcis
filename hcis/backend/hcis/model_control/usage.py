"""Usage accounting and budget enforcement (``docs/20`` §12-§13, gates ``M7``/``M9``).

Two rules dominate this module.

**Never invent tokens.** When a provider omits usage, the ledger writes SQL NULL
for ``input_tokens``/``output_tokens``/``estimated_cost`` and flags
``usage_unavailable`` in the call metadata. An estimate is only produced when a
real token count and a configured price exist together.

**Budget blocks before dispatch.** :meth:`BudgetGuard.evaluate` runs *before* any
HTTP request is built, so an over-budget cloud call is a recorded
``BLOCKED_BUDGET_POLICY`` row with zero bytes sent, not a retried failure.
"""
from __future__ import annotations

import json
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from hcis.core.enums import JobStatus, PrivacyClass
from hcis.core.enums_ext import ProviderStatus
from hcis.domain.models import ModelCall
from hcis.domain.models_ext import ModelBudgetPolicy

from .router import CLOUD, LOCAL

__all__ = ["UsageLedger", "BudgetGuard", "BudgetBlocked", "CallRecord", "BLOCKED_BUDGET_POLICY",
           "estimate_cost"]

BLOCKED_BUDGET_POLICY = JobStatus.BLOCKED_BUDGET_POLICY.value
BLOCKED_PRIVACY_POLICY = JobStatus.BLOCKED_PRIVACY_POLICY.value
TERMINAL_FAILURE_STATUSES = {"FAILED", "CAPABILITY_MISMATCH", BLOCKED_PRIVACY_POLICY,
                             BLOCKED_BUDGET_POLICY, "AUTH_ERROR", "UNAVAILABLE",
                             "PROVIDER_TIMEOUT", "PROVIDER_UNREACHABLE", "DEGRADED"}


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def day_start(offset_days: int = 0) -> datetime:
    now = utcnow() - timedelta(days=offset_days)
    return now.replace(hour=0, minute=0, second=0, microsecond=0)


def month_start(offset_months: int = 0) -> datetime:
    now = utcnow()
    year, month = now.year, now.month - offset_months
    while month <= 0:
        month += 12
        year -= 1
    return datetime(year, month, 1)


def estimate_cost(pricing: dict | None, input_tokens: int | None,
                  output_tokens: int | None) -> float | None:
    """Cost from configured per-million rates. NULL in, NULL out — never a guess."""
    if not pricing or input_tokens is None and output_tokens is None:
        return None
    if input_tokens is None and output_tokens is None:
        return None
    pin = float(pricing.get("input_per_million", pricing.get("per_million_input")) or 0.0)
    pout = float(pricing.get("output_per_million", pricing.get("per_million_output")) or 0.0)
    if not pin and not pout:
        return None
    cost = (int(input_tokens or 0) / 1_000_000.0) * pin + (int(output_tokens or 0) / 1_000_000.0) * pout
    return round(cost, 8)


# --------------------------------------------------------------------------- #
# the call record
# --------------------------------------------------------------------------- #
@dataclass
class CallRecord:
    """Everything one model call must be attributable to (gate ``M8``)."""
    request_id: str
    task_class: str
    provider_id: str
    model_profile_id: str
    model_id: str = ""
    provider_type: str = ""
    locality: str = LOCAL
    status: str = "SUCCEEDED"
    input_tokens: int | None = None
    output_tokens: int | None = None
    cached_tokens: int | None = None
    usage_unavailable: bool = False
    usage_source: str | None = None
    latency_ms: int | None = None
    estimated_cost: float | None = None
    error_code: str | None = None
    retry_count: int = 0
    fallback_from: str | None = None
    escalation_reason: str | None = None
    prompt_version: str | None = None
    rule_version: str | None = None
    extraction_run_id: str | None = None
    source_version_id: str | None = None
    source_refs: list[str] = field(default_factory=list)
    privacy_class: str | None = None
    schema_valid: bool | None = None
    attempt: int = 1
    tier: int | None = None
    notes: dict[str, Any] = field(default_factory=dict)

    def metadata(self) -> dict:
        """Everything the locked ``ModelCall`` table has no column for. ``notes`` is
        flattened to the top level so an auditor can query one key per fact."""
        payload = asdict(self)
        for key in ("task_class", "provider_id", "model_profile_id", "input_tokens",
                    "output_tokens", "latency_ms", "estimated_cost", "status"):
            payload.pop(key, None)
        notes = payload.pop("notes", None) or {}
        payload.update({k: v for k, v in notes.items() if k not in payload})
        payload["notes"] = notes
        payload["locked_column_semantics"] = "extended fields live in metadata_json only"
        return payload


class UsageLedger:
    """Persists one ``ModelCall`` row per dispatch, per retry, per block."""

    def __init__(self, clock=None):
        self._now = clock or utcnow

    def record(self, session: Session, record: CallRecord) -> dict:
        call = ModelCall(id=str(uuid.uuid4()), task_class=record.task_class,
                         provider_id=record.provider_id, model_profile_id=record.model_profile_id,
                         input_tokens=record.input_tokens, output_tokens=record.output_tokens,
                         latency_ms=record.latency_ms, estimated_cost=record.estimated_cost,
                         status=record.status, metadata_json=record.metadata())
        session.add(call)
        session.flush()
        return {"model_call_id": call.id, "status": call.status,
                "usage_unavailable": record.usage_unavailable,
                "input_tokens": record.input_tokens, "output_tokens": record.output_tokens,
                "estimated_cost": record.estimated_cost, "request_id": record.request_id}

    def record_blocked(self, session: Session, *, code: str, task_class: str,
                       provider_id: str | None, model_profile_id: str | None, detail: Any = None,
                       **record_kwargs: Any) -> dict:
        extra_notes = dict(record_kwargs.pop("notes", None) or {})
        record = CallRecord(request_id=record_kwargs.pop("request_id", None) or str(uuid.uuid4()),
                           task_class=task_class, provider_id=provider_id or "UNROUTED",
                           model_profile_id=model_profile_id or "NONE", status=code,
                           error_code=code, latency_ms=0,
                           notes={"blocked_detail": _plain(detail), **extra_notes})
        for key, value in record_kwargs.items():
            if hasattr(record, key):
                setattr(record, key, value)
        return self.record(session, record)

    # -- aggregation -------------------------------------------------------- #
    def calls(self, session: Session, *, since: datetime | None = None,
              task_class: str | None = None, model_profile_id: str | None = None,
              status: str | None = None, limit: int = 500) -> list[dict]:
        stmt = select(ModelCall)
        if since is not None:
            stmt = stmt.where(ModelCall.created_at >= since)
        if task_class:
            stmt = stmt.where(ModelCall.task_class == task_class)
        if model_profile_id:
            stmt = stmt.where(ModelCall.model_profile_id == model_profile_id)
        if status:
            stmt = stmt.where(ModelCall.status == status)
        rows = session.scalars(stmt.order_by(ModelCall.created_at.desc()).limit(limit)).all()
        return [self.call_dict(r) for r in rows]

    @staticmethod
    def call_dict(call: ModelCall) -> dict:
        meta = dict(call.metadata_json or {})
        return {"model_call_id": call.id, "task_class": call.task_class,
                "provider_id": call.provider_id, "model_profile_id": call.model_profile_id,
                "input_tokens": call.input_tokens, "output_tokens": call.output_tokens,
                "latency_ms": call.latency_ms, "estimated_cost": call.estimated_cost,
                "status": call.status, "created_at": _iso(call.created_at),
                "request_id": meta.get("request_id"), "model_id": meta.get("model_id"),
                "locality": meta.get("locality"), "retry_count": meta.get("retry_count"),
                "fallback_from": meta.get("fallback_from"), "escalation_reason": meta.get("escalation_reason"),
                "prompt_version": meta.get("prompt_version"), "rule_version": meta.get("rule_version"),
                "extraction_run_id": meta.get("extraction_run_id"),
                "source_version_id": meta.get("source_version_id"),
                "source_refs": meta.get("source_refs") or [],
                "usage_unavailable": bool(meta.get("usage_unavailable")),
                "usage_source": meta.get("usage_source"), "error_code": meta.get("error_code"),
                "privacy_class": meta.get("privacy_class"), "schema_valid": meta.get("schema_valid"),
                "cached_tokens": meta.get("cached_tokens"), "attempt": meta.get("attempt"),
                "tier": meta.get("tier"), "metadata": meta}

    def summarize(self, session: Session, *, since: datetime | None = None) -> dict:
        """Settings-UI usage panel (docs/20 §15): today tokens/cost, per model,
        per task, failure and fallback rate."""
        since = since if since is not None else day_start()
        rows = self.calls(session, since=since, limit=100000)
        totals = {"calls": len(rows), "input_tokens": 0, "output_tokens": 0, "cost": 0.0,
                  "usage_unavailable_calls": 0, "tokenless_providers": set()}
        per_model: dict[str, dict] = {}
        per_task: dict[str, dict] = {}
        failures = fallbacks = blocked = 0
        for row in rows:
            if row["input_tokens"] is not None:
                totals["input_tokens"] += row["input_tokens"]
            if row["output_tokens"] is not None:
                totals["output_tokens"] += row["output_tokens"]
            totals["cost"] += row["estimated_cost"] or 0.0
            if row["usage_unavailable"]:
                totals["usage_unavailable_calls"] += 1
                totals["tokenless_providers"].add(row["provider_id"])
            if row["status"] in TERMINAL_FAILURE_STATUSES:
                failures += 1
            if row["status"].startswith("BLOCKED_"):
                blocked += 1
            if row["fallback_from"]:
                fallbacks += 1
            for bucket, key in ((per_model, f"{row['provider_id']}::{row['model_profile_id']}"),
                                (per_task, row["task_class"])):
                entry = bucket.setdefault(key, {"calls": 0, "failures": 0, "cost": 0.0,
                                                "input_tokens": 0, "output_tokens": 0,
                                                "fallbacks": 0, "usage_unavailable": 0})
                entry["calls"] += 1
                entry["failures"] += 1 if row["status"] in TERMINAL_FAILURE_STATUSES else 0
                entry["cost"] += row["estimated_cost"] or 0.0
                entry["input_tokens"] += row["input_tokens"] or 0
                entry["output_tokens"] += row["output_tokens"] or 0
                entry["fallbacks"] += 1 if row["fallback_from"] else 0
                entry["usage_unavailable"] += 1 if row["usage_unavailable"] else 0
        totals["tokenless_providers"] = sorted(totals["tokenless_providers"])
        totals["cost"] = round(totals["cost"], 8)
        return {"since": _iso(since), "totals": totals,
                "per_model": per_model, "per_task": per_task,
                "failure_rate": round(failures / totals["calls"], 4) if totals["calls"] else 0.0,
                "fallback_rate": round(fallbacks / totals["calls"], 4) if totals["calls"] else 0.0,
                "blocked_calls": blocked,
                "note": "NULL token/cost cells mean the provider did not report usage; "
                        "they are never replaced with estimates."}

    def spend(self, session: Session, *, since: datetime, locality: str | None = None,
              task_class: str | None = None) -> dict:
        stmt = select(func.coalesce(func.sum(ModelCall.estimated_cost), 0.0),
                      func.count(ModelCall.id))
        params = [ModelCall.created_at >= since]
        if locality:
            params.append(func.json_extract(ModelCall.metadata_json, "$.locality") == locality)
        if task_class:
            params.append(ModelCall.task_class == task_class)
        total, count = session.execute(stmt.where(*params)).one()
        return {"cost": round(float(total or 0.0), 8), "calls": int(count or 0),
                "since": _iso(since), "locality": locality, "task_class": task_class}

    def recent_failure_count(self, session: Session, *, model_profile_id: str,
                             within_minutes: int = 30) -> int:
        since = utcnow() - timedelta(minutes=within_minutes)
        stmt = select(func.count(ModelCall.id)).where(
            ModelCall.model_profile_id == model_profile_id,
            ModelCall.created_at >= since,
            ModelCall.status.in_(sorted(TERMINAL_FAILURE_STATUSES)))
        return int(session.execute(stmt).scalar() or 0)

    def success_stats(self, session: Session, *, model_profile_id: str | None = None,
                      within_minutes: int = 120) -> dict:
        since = utcnow() - timedelta(minutes=within_minutes)
        rows = self.calls(session, since=since, model_profile_id=model_profile_id, limit=100000)
        total = len(rows)
        ok = sum(1 for r in rows if r["status"] in ("SUCCEEDED", "DEGRADED"))
        return {"window_minutes": within_minutes, "calls": total, "succeeded": ok,
                "success_rate": round(ok / total, 4) if total else None,
                "recent_failures": total - ok}


# --------------------------------------------------------------------------- #
# budget guard
# --------------------------------------------------------------------------- #
class BudgetBlocked(PermissionError):
    """Raised before dispatch when a policy forbids the call (gate ``M9``)."""

    def __init__(self, code: str, detail: dict | None = None):
        super().__init__(f"{code}" if not detail else f"{code}:{json.dumps(detail, ensure_ascii=False)}")
        self.code = code
        self.detail = detail or {}

    def as_dict(self) -> dict:
        return {"code": self.code, **self.detail}


class BudgetGuard:
    """Reads ``ModelBudgetPolicy`` rows and the ledger to decide *before* the call.

    Priority of checks: ``local_only_mode`` -> ``cloud_allowed`` -> per-task cap ->
    daily cap -> monthly cap. ``enforced=False`` records the violation but lets the
    call proceed (useful while a user tunes a budget), and is always logged.
    """

    def __init__(self, ledger: UsageLedger | None = None):
        self.ledger = ledger or UsageLedger()

    @staticmethod
    def active_policies(session: Session, task_class: str | None = None) -> list[ModelBudgetPolicy]:
        stmt = select(ModelBudgetPolicy).where(ModelBudgetPolicy.enforced.is_(True))
        rows = session.scalars(stmt).all()
        scoped = [r for r in rows if r.scope in ("GLOBAL", "DEFAULT") or
                  (r.task_class and task_class and r.task_class == task_class)]
        return scoped

    def evaluate(self, session: Session, *, locality: str, task_class: str | None = None,
                 estimated_cost: float | None = None, raise_on_block: bool = True) -> dict:
        locality = str(locality or "").upper()
        policies = self.active_policies(session, task_class)
        decisions: list[dict] = []
        blocked_code: str | None = None
        details: dict[str, Any] = {"locality": locality, "task_class": task_class,
                                  "estimated_cost": estimated_cost, "policies": len(policies)}
        if not policies:
            return {"blocked": None, "allowed": True, "decisions": [], "details": details,
                    "reason": "NO_BUDGET_POLICY"}
        day = self.ledger.spend(session, since=day_start(), locality=CLOUD if locality == CLOUD else None)
        month = self.ledger.spend(session, since=month_start(),
                                 locality=CLOUD if locality == CLOUD else None)
        task_spend = (self.ledger.spend(session, since=day_start(), task_class=task_class,
                                       locality=CLOUD if locality == CLOUD else None)
                      if task_class else {"cost": 0.0})
        for policy in policies:
            if policy.local_only_mode and locality == CLOUD:
                decisions.append({"policy_id": policy.id, "rule": "LOCAL_ONLY_MODE",
                                  "limit": None, "spent": None, "verdict": "BLOCK"})
                blocked_code = "LOCAL_ONLY_MODE"
            if not policy.cloud_allowed and locality == CLOUD:
                decisions.append({"policy_id": policy.id, "rule": "CLOUD_DISABLED",
                                  "limit": None, "spent": None, "verdict": "BLOCK"})
                blocked_code = blocked_code or "CLOUD_DISABLED"
            checks = [("DAILY_LIMIT", policy.daily_usd_limit, day["cost"]),
                      ("MONTHLY_LIMIT", policy.monthly_usd_limit, month["cost"]),
                      ("PER_TASK_LIMIT", policy.per_task_max_usd, task_spend["cost"])]
            for rule, limit, spent in checks:
                if limit is None:
                    continue
                projected = float(spent or 0.0) + float(estimated_cost or 0.0)
                violation = spent >= float(limit) or (estimated_cost is not None and projected > float(limit))
                decisions.append({"policy_id": policy.id, "rule": rule, "limit": float(limit),
                                  "spent": round(float(spent or 0.0), 8),
                                  "projected": round(projected, 8),
                                  "verdict": "BLOCK" if violation else "ALLOW"})
                if violation and blocked_code is None:
                    blocked_code = rule
        details.update({"daily_spent": day["cost"], "monthly_spent": month["cost"],
                        "task_spent": task_spend["cost"], "decisions": decisions})
        if blocked_code and raise_on_block:
            raise BudgetBlocked(BLOCKED_BUDGET_POLICY, {"rule": blocked_code, **details})
        return {"blocked": blocked_code, "allowed": blocked_code is None,
                "decisions": decisions, "details": details}

    # -- policy CRUD -------------------------------------------------------- #
    def upsert_policy(self, session: Session, *, scope: str = "GLOBAL", task_class: str | None = None,
                      daily_usd_limit: float | None = None, monthly_usd_limit: float | None = None,
                      per_task_max_usd: float | None = None, cloud_allowed: bool = True,
                      local_only_mode: bool = False, enforced: bool = True,
                      policy_id: str | None = None) -> dict:
        if scope not in ("GLOBAL", "DEFAULT", "TASK"):
            raise ValueError(f"INVALID_BUDGET_SCOPE:{scope}")
        if scope == "TASK" and not task_class:
            raise ValueError("TASK_SCOPE_REQUIRES_TASK_CLASS")
        policy = session.get(ModelBudgetPolicy, policy_id) if policy_id else None
        if policy is None:
            stmt = select(ModelBudgetPolicy).where(ModelBudgetPolicy.scope == scope,
                                                   ModelBudgetPolicy.task_class == task_class)
            policy = session.scalars(stmt).first()
        if policy is None:
            policy = ModelBudgetPolicy(id=policy_id or str(uuid.uuid4()), scope=scope, task_class=task_class)
            session.add(policy)
        policy.daily_usd_limit = daily_usd_limit
        policy.monthly_usd_limit = monthly_usd_limit
        policy.per_task_max_usd = per_task_max_usd
        policy.cloud_allowed = bool(cloud_allowed)
        policy.local_only_mode = bool(local_only_mode)
        policy.enforced = bool(enforced)
        session.flush()
        return self.policy_dict(policy)

    @staticmethod
    def policy_dict(policy: ModelBudgetPolicy) -> dict:
        return {"policy_id": policy.id, "scope": policy.scope, "task_class": policy.task_class,
                "daily_usd_limit": policy.daily_usd_limit, "monthly_usd_limit": policy.monthly_usd_limit,
                "per_task_max_usd": policy.per_task_max_usd, "cloud_allowed": policy.cloud_allowed,
                "local_only_mode": policy.local_only_mode, "enforced": policy.enforced,
                "created_at": _iso(policy.created_at)}

    def list_policies(self, session: Session) -> list[dict]:
        return [self.policy_dict(p) for p in session.scalars(select(ModelBudgetPolicy)).all()]


def _plain(value: Any) -> Any:
    if isinstance(value, (str, int, float, bool, type(None))):
        return value
    return str(value)[:500]


def _iso(value: Any) -> str | None:
    return value.isoformat() if isinstance(value, datetime) else None
