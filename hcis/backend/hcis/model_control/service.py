"""Model Control Service — the single gateway every model-derived object goes through.

This is where the hard rules become executable instead of documented:

* privacy, capability and budget are evaluated **before** a request is built or
  sent, so a blocked route sends zero bytes (gates ``M4``/``M5``/``M9``);
* every dispatch, retry, fallback and block writes a ``ModelCall`` row (``M7``);
* raw model output lands in ``ParsedArtifact`` — outside the truth tables — and
  every derivation is stamped with ``extraction_run_id`` + provider/model +
  prompt/rule version (``M8``, docs/16 "raw model outputs");
* changing the model never rewrites an old derivation: a reprocess creates a new
  ``ExtractionRun`` and bumps ``DerivedState.generation`` while the previous rows
  stay readable (``M10``, audit item 25);
* invalid output means diagnostics are retained and **no core write happens** —
  the run ends DEGRADED/FAILED (docs/16 hallucination containment).

Callers only need :meth:`ModelControlService.run_task`.
"""
from __future__ import annotations

import hashlib
import json
import time
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.enums import JobStatus, PrivacyClass, RoutingMode
from hcis.core.enums_ext import TaskClass
from hcis.core.versions import build_versions
from hcis.domain.models import ModelProfile, ProviderProfile, SourceVersion
from hcis.domain.models_ext import (DerivedState, ExtractionRun, ParsedArtifact, PromptTemplate,
                                    RuleVersion)

from .providers import (ProviderError, extract_content, extract_embeddings, extract_usage,
                        parse_json_object)
from .registry import ModelRegistry, RegistryError
from .router import (CLOUD, HARD_BLOCK_CAPABILITY, HARD_BLOCK_PRIVACY, CandidateMeta, ModelRouter,
                     complexity_score)
from .secrets import get_secret_store
from .usage import BudgetBlocked, BudgetGuard, CallRecord, UsageLedger, estimate_cost

__all__ = ["ModelControlService", "ModelTaskResult", "AttemptRecord", "ModelGatewayError",
           "PrivacyBlocked", "CapabilityMismatch", "NoEligibleModel", "validate_against_schema",
           "VISION_TASK_CLASSES", "EMBEDDING_TASK_CLASSES"]

BLOCK_STATUSES = {HARD_BLOCK_PRIVACY, HARD_BLOCK_CAPABILITY,
                  JobStatus.BLOCKED_BUDGET_POLICY.value}

#: Tasks whose input is an image: they die at the capability gate unless the model
#: really declares vision (audit item 27).
VISION_TASK_CLASSES = frozenset({"STRUCTURE_RECONSTRUCTION", "TABLE_SEMANTIC_MAPPING"})
EMBEDDING_TASK_CLASSES = frozenset({"ENTITY_RESOLUTION"})
REPAIR_INSTRUCTION = ("上一回覆未通過 JSON Schema 校驗，錯誤：{error}。請只重新輸出一個符合该 Schema 的 "
                      "JSON 物件，不要說明文字、代碼圍欄或額外欄位。")
RETRYABLE_FAILURES = ("SCHEMA_INVALID", "EMPTY_OUTPUT", "PROVIDER_ERROR", "BAD_RESPONSE", "NO_CONTENT")


# --------------------------------------------------------------------------- #
# errors
# --------------------------------------------------------------------------- #
class ModelGatewayError(RuntimeError):
    def __init__(self, code: str, detail: Any = None):
        super().__init__(code if detail is None else f"{code}:{_text(detail)}")
        self.code = code
        self.detail = detail

    def as_dict(self) -> dict:
        return {"code": self.code, "detail": _text(self.detail)}


class PrivacyBlocked(ModelGatewayError, PermissionError):
    """LOCAL_ONLY with no eligible local model — raised, never silently re-routed."""

    def __init__(self, detail: Any = None):
        super().__init__(HARD_BLOCK_PRIVACY, detail)


class CapabilityMismatch(ModelGatewayError):
    def __init__(self, detail: Any = None):
        super().__init__(HARD_BLOCK_CAPABILITY, detail)


class NoEligibleModel(ModelGatewayError):
    def __init__(self, detail: Any = None):
        super().__init__("NO_ELIGIBLE_MODEL", detail)


def _text(value: Any) -> str:
    if isinstance(value, str):
        return value
    try:
        return json.dumps(value, ensure_ascii=False, default=str)[:500]
    except (TypeError, ValueError):
        return str(value)[:500]


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# --------------------------------------------------------------------------- #
# schema validation
# --------------------------------------------------------------------------- #
try:  # pragma: no cover - environment probe
    import jsonschema as _jsonschema
except ImportError:  # pragma: no cover
    _jsonschema = None


def _jsonschema_version() -> str:
    from importlib.metadata import version
    try:
        return version("jsonschema")
    except Exception:  # pragma: no cover
        return "unknown"


def validate_against_schema(instance: Any, json_schema: dict | None) -> dict:
    """Validation with a stdlib fallback so RC0 never hard-depends on a package."""
    if not json_schema:
        return {"valid": True, "validator": "NONE", "errors": []}
    if _jsonschema is not None:
        try:
            _jsonschema.validate(instance=instance, schema=json_schema)
            return {"valid": True, "validator": f"jsonschema/{_jsonschema_version()}", "errors": []}
        except _jsonschema.SchemaError as exc:
            return {"valid": False, "validator": "jsonschema", "errors": [f"SCHEMA_ERROR:{exc.message}"]}
        except _jsonschema.ValidationError as exc:
            path = "$" + "".join(f"[{p}]" for p in exc.absolute_path)
            return {"valid": False, "validator": f"jsonschema/{_jsonschema_version()}",
                    "errors": [f"{path}: {exc.message}"]}
    missing = [f"MISSING_REQUIRED:{name}" for name in (json_schema.get("required") or [])
               if not (isinstance(instance, dict) and name in instance)]
    return {"valid": not missing, "validator": "built_in_minimal", "errors": missing}


# --------------------------------------------------------------------------- #
# results
# --------------------------------------------------------------------------- #
@dataclass
class AttemptRecord:
    index: int
    model_profile_id: str
    provider_id: str
    model_id: str
    locality: str
    operation: str
    outcome: str
    reason: str | None = None
    fallback_from: str | None = None
    latency_ms: int | None = None
    usage_unavailable: bool = False
    estimated_cost: float | None = None
    retry_count: int = 0
    schema_valid: bool | None = None
    error_code: str | None = None
    artifact_id: str | None = None
    request_sent: bool = True
    tier: int | None = None

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class ModelTaskResult:
    """The attribution tuple gate ``M8`` demands: which model, which provider,
    which prompt version, which rule version, which extraction run, which raw
    artifact — plus the validated output."""
    task_class: str
    status: str
    output: Any = None
    output_valid: bool = False
    model_profile_id: str | None = None
    provider_id: str | None = None
    provider_type: str | None = None
    model_id: str | None = None
    locality: str | None = None
    prompt_version: str | None = None
    rule_version: str | None = None
    extraction_run_id: str | None = None
    artifact_id: str | None = None
    request_id: str | None = None
    source_version_id: str | None = None
    privacy_class: str | None = None
    usage: dict | None = None
    attempts: list[AttemptRecord] = field(default_factory=list)
    escalation_log: list[dict] = field(default_factory=list)
    diagnostics: dict = field(default_factory=dict)
    schema_validation: dict = field(default_factory=dict)
    generation: int | None = None

    @property
    def succeeded(self) -> bool:
        return self.status in (JobStatus.SUCCEEDED.value, JobStatus.DEGRADED.value) and self.output_valid

    def as_dict(self) -> dict:
        payload = asdict(self)
        payload["succeeded"] = self.succeeded
        return payload


# --------------------------------------------------------------------------- #
# gateway
# --------------------------------------------------------------------------- #
class ModelControlService:
    """One shared path: ``policy -> hard gates -> budget -> dispatch -> validate -> persist``.

    Nothing else in HCIS should talk to a provider; the gate order lives here so a
    new call site cannot bypass privacy, capability or budget by hand.
    """

    DEFAULT_MAX_ATTEMPTS = 3
    DEFAULT_REPAIR_ATTEMPTS = 2

    def __init__(self, *, registry: ModelRegistry | None = None, router: ModelRouter | None = None,
                 ledger: UsageLedger | None = None, budget: BudgetGuard | None = None,
                 session_factory: Callable[[], Session] | None = None,
                 secret_store: Any = None, transport: Any = None,
                 provider_factory: Callable[[Session, str, str | None], Any] | None = None,
                 max_attempts: int | None = None, max_repair_attempts: int | None = None,
                 persist_raw_outputs: bool = True):
        self.secret_store = secret_store or get_secret_store()
        self.registry = registry or ModelRegistry(secret_store=self.secret_store)
        self.router = router or ModelRouter()
        self.ledger = ledger or UsageLedger()
        self.budget = budget or BudgetGuard(self.ledger)
        self._session_factory = session_factory
        self.transport = transport
        self.provider_factory = provider_factory
        self.max_attempts = int(max_attempts) if max_attempts else self.DEFAULT_MAX_ATTEMPTS
        self.max_repair_attempts = (int(max_repair_attempts) if max_repair_attempts is not None
                                    else self.DEFAULT_REPAIR_ATTEMPTS)
        self.persist_raw_outputs = persist_raw_outputs
        self.dispatched: list[dict] = []
        self.blocked: list[dict] = []

    # -- session ------------------------------------------------------------ #
    def session(self) -> Session:
        if self._session_factory is None:
            from hcis.core.db import new_session
            self._session_factory = new_session
        return self._session_factory()

    # -- versions ------------------------------------------------------------ #
    def ensure_prompt(self, session: Session, *, task_class: str, name: str, content: str,
                      version: str | None = None) -> dict:
        digest = hashlib.sha256(content.encode("utf-8")).hexdigest()
        version = version or f"v{digest[:10]}"
        row = session.scalars(select(PromptTemplate).where(
            PromptTemplate.task_class == task_class, PromptTemplate.name == name,
            PromptTemplate.version == version)).first()
        if row is None:
            row = PromptTemplate(id=str(uuid.uuid4()), task_class=task_class, name=name,
                                 version=version, content=content, sha256=digest, active=True)
            session.add(row)
            session.flush()
        return {"prompt_template_id": row.id, "name": name, "version": version,
                "sha256": digest, "content": content, "task_class": task_class}

    def get_prompt(self, session: Session, *, task_class: str, name: str,
                   version: str | None = None) -> dict:
        stmt = select(PromptTemplate).where(PromptTemplate.task_class == task_class,
                                           PromptTemplate.name == name)
        if version:
            stmt = stmt.where(PromptTemplate.version == version)
        row = session.scalars(stmt.order_by(PromptTemplate.created_at.desc())).first()
        if row is None:
            raise RegistryError("PROMPT_TEMPLATE_NOT_FOUND",
                                {"task_class": task_class, "name": name, "version": version})
        return {"prompt_template_id": row.id, "name": row.name, "version": row.version,
                "sha256": row.sha256, "content": row.content, "task_class": task_class}

    def rule_version_for(self, session: Session, *, kind: str = "model_control",
                         name: str = "routing_policy", payload: Any = None) -> str:
        versions = build_versions()
        version = versions["extraction_schema_version"]
        if payload is not None:
            digest = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False,
                                               default=str).encode("utf-8")).hexdigest()[:12]
            version = f"{version}-{digest}"
        row = session.scalars(select(RuleVersion).where(
            RuleVersion.kind == kind, RuleVersion.name == name,
            RuleVersion.version == version)).first()
        if row is None:
            session.add(RuleVersion(id=str(uuid.uuid4()), kind=kind, name=name, version=version,
                                    content_sha256=hashlib.sha256(json.dumps(
                                        payload or {}, sort_keys=True, default=str,
                                        ensure_ascii=False).encode("utf-8")).hexdigest(),
                                    notes=_text(versions)))
            session.flush()
        return version

    # -- public entry point --------------------------------------------------- #
    async def run_task(self, task_class: str, *, source_version_id: str | None = None,
                       privacy_class: str | None = None,
                       required_capabilities: set[str] | Sequence[str] | None = None,
                       prompt_name: str | None = None, json_schema: dict | None = None,
                       payload: dict | None = None, session: Session | None = None,
                       commit: bool = True, operation: str | None = None,
                       images: list[str] | None = None, max_attempts: int | None = None,
                       escalate: bool = True, derived_ref: str | None = None,
                       auto_create_prompt: bool = True,
                       model_profile_id: str | None = None) -> ModelTaskResult:
        """Attribution-complete execution for every RC0 task class."""
        task = str(task_class or "").upper()
        if task not in {t.value for t in TaskClass}:
            raise ModelGatewayError("UNKNOWN_TASK_CLASS", {"task_class": task})
        body = dict(payload or {})
        owned = session is None
        session = session or self.session()
        request_id = str(uuid.uuid4())
        required = set(required_capabilities or ())
        privacy = self._resolve_privacy(session, privacy_class, source_version_id)
        policy = self.registry.get_routing_policy(session, task) or {}
        required |= {str(c) for c in (policy.get("required_capabilities") or [])}
        if json_schema is not None:
            required |= {"text", "structured_output", "json_schema"}
        if images:
            required |= {"vision"}
        if (operation or "").lower() in ("embed", "embedding"):
            required |= {"embeddings"}
            required -= {"text", "json_schema", "structured_output"}
        prompt = self._prompt_for(session, task=task, prompt_name=prompt_name, body=body,
                                  auto_create=auto_create_prompt)
        rule = self.rule_version_for(session, payload={"policy": policy, "privacy": privacy,
                                                      "required": sorted(required)})
        run = self._create_extraction_run(session, task=task, source_version_id=source_version_id,
                                          prompt_version=prompt["version"], rule_version=rule,
                                          request_id=request_id)
        source_text = (body.get("text") or body.get("prompt") or body.get("input")
                       or _flatten_messages(body.get("messages")))
        if isinstance(source_text, list):
            source_text = "\n".join(str(item) for item in source_text)
        complexity = complexity_score(
            text=source_text, entity_candidates=body.get("entity_candidates"),
            ambiguity=body.get("ambiguity"),
            source_count=body.get("source_count") or (1 if source_version_id else 1),
            conflict_count=body.get("conflict_count") or 0,
            reasoning_depth=body.get("reasoning_depth") or 1)
        result = ModelTaskResult(task_class=task, status=JobStatus.RUNNING.value,
                                 extraction_run_id=run.id, request_id=request_id, privacy_class=privacy,
                                 source_version_id=run.source_version_id or source_version_id,
                                 prompt_version=prompt["version"], rule_version=rule,
                                 diagnostics={"complexity": complexity,
                                              "routing_mode": policy.get("mode", RoutingMode.AUTO.value),
                                              "required_capabilities": sorted(required),
                                              "chain": [],
                                              "privacy_class": privacy})
        try:
            chain = self._candidate_chain(
                session, task=task, policy=policy, privacy=privacy, required=required,
                complexity=complexity["score"], thresholds=policy.get("complexity_thresholds"),
                target_tokens=len(source_text or "") // 2 + len(prompt["content"] or "") // 2,
                max_attempts=max_attempts or self.max_attempts,
                pinned_model_profile_id=model_profile_id, result=result)
        except (PrivacyBlocked, CapabilityMismatch, NoEligibleModel) as exc:
            self._record_block(session, run=run, code=exc.code, task=task, detail=exc.detail,
                               privacy=privacy, source_version_id=source_version_id,
                               request_id=request_id, prompt=prompt, rule=rule)
            if commit and owned:
                session.commit()
            raise
        result.diagnostics["chain"] = [c.model_profile_id for c in chain]
        if derived_ref:
            result.generation = self.current_generation(session, derived_ref) + 1
        attempts = await self._attempt_chain(session, chain=chain, result=result, task=task, body=body,
                                            images=images, prompt=prompt, json_schema=json_schema,
                                            operation=operation, run=run, privacy=privacy,
                                            required=required, escalate=escalate, policy=policy)
        result.attempts = attempts
        self._finalize_run(session, run, result)
        if derived_ref:
            state = self.register_derivation(session, derived_ref=derived_ref, derived_type=task,
                                             extraction_run_id=run.id,
                                             upstream_versions={"model_profile_id": result.model_profile_id,
                                                                "model_id": result.model_id,
                                                                "prompt_version": result.prompt_version,
                                                                "rule_version": result.rule_version})
            result.generation = state["generation"]
        if commit and owned:
            session.commit()
        return result

    async def complete(self, text: str, **run_kwargs: Any) -> ModelTaskResult:
        return await self.run_task(str(TaskClass.RESEARCH_SYNTHESIS.value),
                                   payload={"text": text}, **run_kwargs)

    async def embed(self, text: str | list[str], task_class: str = TaskClass.ENTITY_RESOLUTION.value,
                    **run_kwargs: Any) -> ModelTaskResult:
        return await self.run_task(task_class, payload={"input": text}, operation="embed",
                                   required_capabilities={"embeddings"}, **run_kwargs)

    async def embed_task(self, task_class: str, *, text: str | list[str],
                         **run_kwargs: Any) -> ModelTaskResult:
        """Named alias used by callers that already hold the task class."""
        return await self.embed(text, task_class=task_class, **run_kwargs)

    async def structured(self, text: str, *, json_schema: dict, task_class: str,
                         **run_kwargs: Any) -> ModelTaskResult:
        return await self.run_task(task_class, payload={"text": text}, json_schema=json_schema,
                                   **run_kwargs)

    async def reprocess(self, task_class: str, *, derived_ref: str, **run_kwargs: Any) -> ModelTaskResult:
        """Re-run a derivation WITHOUT overwriting the previous one (gate ``M10``)."""
        return await self.run_task(task_class, derived_ref=derived_ref, **run_kwargs)

    def current_generation(self, session: Session, derived_ref: str) -> int:
        row = session.scalars(select(DerivedState).where(DerivedState.derived_ref == derived_ref)).first()
        return int(row.generation) if row else 0

    # -- gates ---------------------------------------------------------------- #
    def _resolve_privacy(self, session: Session, privacy_class: str | None,
                         source_version_id: str | None) -> str:
        explicit = str(privacy_class or "").upper()
        if explicit in {p.value for p in PrivacyClass}:
            return explicit
        if source_version_id:
            source = session.get(SourceVersion, source_version_id)
            if source is not None and source.privacy_class:
                return str(source.privacy_class).upper()
        return PrivacyClass.LOCAL_PREFERRED.value

    def _candidate_chain(self, session: Session, *, task: str, policy: dict, privacy: str,
                         required: set[str], complexity: float, thresholds, target_tokens: int,
                         max_attempts: int,
                         pinned_model_profile_id: str | None = None,
                         result: ModelTaskResult | None = None) -> list[CandidateMeta]:
        metas = self.registry.candidate_metas(session)
        if pinned_model_profile_id:
            metas = [m for m in metas if m.model_profile_id == pinned_model_profile_id]
            if not metas:
                raise NoEligibleModel({"pinned_model_profile_id": pinned_model_profile_id,
                                       "reason": "PINNED_MODEL_NOT_REGISTERED_OR_DISABLED"})
        if not metas:
            self._block(privacy, required, {"blocked": HARD_BLOCK_PRIVACY if privacy ==
                                            PrivacyClass.LOCAL_ONLY.value else "NO_REGISTERED_MODEL",
                                            "rejected": [], "ranked": []}, candidates=[])
        ranked = self.router.rank(source_privacy=privacy, required_capabilities=required, metas=metas,
                                  complexity=complexity, target_tokens=target_tokens, policy=policy,
                                  thresholds=thresholds)
        if ranked.get("blocked"):
            self._block(privacy, required, ranked, candidates=metas)
        chain = [item.candidate for item in ranked.get("ranked", [])]
        if not chain:
            self._block(privacy, required, ranked, candidates=metas)
        limited = chain[:max(1, int(max_attempts))]
        # An explicit caller pin (benchmark / targeted reprocess) overrides the policy
        # primary, never a gate: privacy, capability and budget were already applied.
        if (not pinned_model_profile_id and policy.get("mode") == RoutingMode.FIXED.value
                and policy.get("primary_model_profile_id")):
            primary_id = policy["primary_model_profile_id"]
            primary = [m for m in limited if m.model_profile_id == primary_id]
            if not primary:
                raise NoEligibleModel({"mode": "FIXED", "primary_model_profile_id": primary_id,
                                       "reason": "FIXED primary failed privacy/capability/health gates"})
            limited = primary[:1]
        self._record_primary_fallback(result, policy=policy, chain=limited, metas=metas,
                                      task=task, privacy=privacy,
                                      pinned=bool(pinned_model_profile_id))
        return limited

    def _record_primary_fallback(self, result: ModelTaskResult | None, *, policy: dict,
                                 chain: list[CandidateMeta], metas: list[CandidateMeta],
                                 task: str, privacy: str, pinned: bool) -> None:
        """A policy primary that was skipped has to say why it was skipped.

        AUTO routing can quietly replace an evicted/unhealthy primary with the next
        local candidate and still report SUCCEEDED. The task still succeeds — the
        privacy gate already kept cloud out of the chain — but the substitution is
        an escalation and belongs in the log the operator reads.
        """
        primary_id = policy.get("primary_model_profile_id")
        if result is None or pinned or not primary_id or not chain:
            return
        first = chain[0]
        if first.model_profile_id == primary_id:
            return
        skipped = next((m for m in metas if m.model_profile_id == primary_id), None)
        reason = ("PRIMARY_NOT_REGISTERED_OR_DISABLED" if skipped is None
                  else f"PRIMARY_{(skipped.health_status or 'UNKNOWN').upper()}")
        entry = {"from_model_profile_id": primary_id,
                 "from_model_id": skipped.model_id if skipped else None,
                 "to_model_profile_id": first.model_profile_id, "to_model_id": first.model_id,
                 "from_tier": skipped.tier if skipped else None, "to_tier": first.tier,
                 "reason": reason, "privacy_class": privacy, "task_class": task}
        result.escalation_log.append(entry)
        result.diagnostics["policy_primary_skipped"] = entry

    def _block(self, privacy: str, required: set[str], ranked: dict,
               *, candidates: list[CandidateMeta]) -> None:
        """Translate the shared hard-constraint verdict into a gateway error.

        The router already decided which constraint bound; the gateway never
        re-decides it and never has a "try cloud anyway" branch.
        """
        code = ranked.get("blocked")
        missing = sorted({cap for entry in (ranked.get("rejected") or [])
                          for cap in (entry.get("missing") or [])})
        detail = {"rejected": ranked.get("rejected"), "required": sorted(required),
                  "missing": missing, "privacy_class": privacy, "candidate_count": len(candidates)}
        if code == HARD_BLOCK_PRIVACY:
            raise PrivacyBlocked(detail)
        if code == HARD_BLOCK_CAPABILITY:
            raise CapabilityMismatch(detail)
        raise NoEligibleModel(detail)

    @staticmethod
    def capability_gate(candidate: CandidateMeta, required: set[str], *, json_schema: dict | None,
                        images: list[str] | None, operation: str | None) -> dict:
        """Runs BEFORE the request is built: vision on a non-vision model, embedding
        on a non-embedding model, json_schema on a model without constrained output —
        all blocked with ``CAPABILITY_MISMATCH`` and no HTTP request sent."""
        caps = candidate.capabilities or {}
        needed = set(required or ())
        if operation in ("embed", "embedding"):
            needed.add("embeddings")
        if images:
            needed.add("vision")
        if json_schema is not None:
            needed |= {"structured_output", "json_schema"}
        missing = [cap for cap in sorted(needed) if not bool(caps.get(cap, False))]
        return {"blocked": bool(missing), "code": "CAPABILITY_MISMATCH" if missing else None,
                "missing": missing, "required": sorted(needed),
                "model_profile_id": candidate.model_profile_id, "model_id": candidate.model_id,
                "declared_capabilities": {k: bool(v) for k, v in caps.items()},
                "checked_before_request": True}

    # -- attempt loop ---------------------------------------------------------- #
    async def _attempt_chain(self, session: Session, *, chain: list[CandidateMeta],
                            result: ModelTaskResult, task: str, body: dict, images: list[str] | None,
                            prompt: dict, json_schema: dict | None, operation: str | None,
                            run: ExtractionRun, privacy: str, required: set[str], escalate: bool,
                            policy: dict) -> list[AttemptRecord]:
        attempts: list[AttemptRecord] = []
        used: list[str] = []
        last: AttemptRecord | None = None
        limit = max(1, int(policy.get("max_attempts") or self.max_attempts))
        for index, candidate in enumerate(chain[:limit]):
            gate = self.capability_gate(candidate, required, json_schema=json_schema,
                                        images=images, operation=operation)
            if gate["blocked"]:
                self.ledger.record_blocked(
                    session, code="CAPABILITY_MISMATCH", task_class=task,
                    provider_id=candidate.provider_id, model_profile_id=candidate.model_profile_id,
                    detail=gate, request_id=result.request_id, model_id=candidate.model_id,
                    provider_type=candidate.provider_type, locality=candidate.locality,
                    privacy_class=privacy, extraction_run_id=run.id,
                    source_version_id=result.source_version_id, prompt_version=result.prompt_version,
                    rule_version=result.rule_version, attempt=index + 1, tier=candidate.tier,
                    source_refs=[result.source_version_id] if result.source_version_id else [])
                self.blocked.append({"code": "CAPABILITY_MISMATCH", **gate})
                attempts.append(AttemptRecord(index=index, model_profile_id=candidate.model_profile_id,
                                             provider_id=candidate.provider_id,
                                             model_id=candidate.model_id, locality=candidate.locality,
                                             operation=operation or "complete", outcome="BLOCKED",
                                             reason="CAPABILITY_MISMATCH", error_code="CAPABILITY_MISMATCH",
                                             request_sent=False, tier=candidate.tier))
                last = attempts[-1]
                if len(chain) == 1:
                    raise CapabilityMismatch(gate)
                continue

            budget = self.budget.evaluate(session, locality=candidate.locality, task_class=task,
                                         estimated_cost=None, raise_on_block=False)
            if budget.get("blocked"):
                self.ledger.record_blocked(
                    session, code=JobStatus.BLOCKED_BUDGET_POLICY.value, task_class=task,
                    provider_id=candidate.provider_id, model_profile_id=candidate.model_profile_id,
                    detail=budget.get("details"), request_id=result.request_id,
                    model_id=candidate.model_id, locality=candidate.locality, privacy_class=privacy,
                    extraction_run_id=run.id, prompt_version=result.prompt_version,
                    rule_version=result.rule_version, tier=candidate.tier, attempt=index + 1)
                self.blocked.append({"code": JobStatus.BLOCKED_BUDGET_POLICY.value,
                                     "rule": budget["blocked"],
                                     "model_profile_id": candidate.model_profile_id})
                raise BudgetBlocked(JobStatus.BLOCKED_BUDGET_POLICY.value,
                                   {"rule": budget["blocked"], "locality": candidate.locality,
                                    "transport_hits_before_block": len(self.dispatched),
                                    **budget.get("details", {})})

            if used and escalate:
                previous = next((m for m in chain if m.model_profile_id == used[-1]), None)
                result.escalation_log.append({
                    "from_model_profile_id": used[-1],
                    "from_model_id": previous.model_id if previous else None,
                    "to_model_profile_id": candidate.model_profile_id, "to_model_id": candidate.model_id,
                    "from_tier": previous.tier if previous else None, "to_tier": candidate.tier,
                    "reason": (last.reason if last else None) or "previous_attempt_failed",
                    "privacy_class": privacy, "task_class": task})
            used.append(candidate.model_profile_id)
            attempt = await self._run_candidate(
                session, candidate=candidate, index=index, result=result, task=task, body=body,
                images=images, prompt=prompt, json_schema=json_schema, operation=operation, run=run,
                privacy=privacy, fallback_from=used[-2] if len(used) > 1 else None)
            attempts.append(attempt)
            last = attempt
            if attempt.outcome == "OK":
                return attempts
            if attempt.reason not in RETRYABLE_FAILURES:
                return attempts
        return attempts

    async def _run_candidate(self, session: Session, *, candidate: CandidateMeta, index: int,
                            result: ModelTaskResult, task: str, body: dict, images: list[str] | None,
                            prompt: dict, json_schema: dict | None, operation: str | None,
                            run: ExtractionRun, privacy: str,
                            fallback_from: str | None) -> AttemptRecord:
        provider = self._provider_for(session, candidate)
        pricing = self._pricing(session, candidate.model_profile_id)
        artifacts: list[str] = []
        attempt = AttemptRecord(index=index, model_profile_id=candidate.model_profile_id,
                               provider_id=candidate.provider_id, model_id=candidate.model_id,
                               locality=candidate.locality,
                               operation=operation or ("structured_extract" if json_schema else "complete"),
                               outcome="FAILED", fallback_from=fallback_from, tier=candidate.tier)
        repair_used = 0
        last_errors: list[str] | None = None
        while True:
            request = self._build_request(candidate=candidate, body=body, images=images, prompt=prompt,
                                          json_schema=json_schema, repair_errors=last_errors,
                                          repair_attempt=repair_used)
            start = time.perf_counter()
            try:
                raw = await self._dispatch(provider, candidate, request, json_schema=json_schema,
                                          operation=operation)
            except ProviderError as exc:
                latency = int((time.perf_counter() - start) * 1000)
                self._record_call(session, candidate=candidate, task=task, result=result, run=run,
                                  privacy=privacy, raw=None, latency_ms=latency, status=exc.code,
                                  pricing=pricing, retry_count=repair_used, fallback_from=fallback_from,
                                  error_code=exc.code, attempt=index + 1)
                attempt.outcome, attempt.reason, attempt.error_code = "FAILED", "PROVIDER_ERROR", exc.code
                attempt.latency_ms, attempt.retry_count = latency, repair_used
                return attempt
            latency = int((time.perf_counter() - start) * 1000)
            if operation in ("embed", "embedding"):
                # Embedding responses are vectors, not text: extracting "content" from
                # them would always look like an empty completion.
                vectors = extract_embeddings(candidate.provider_type, raw)
                content = json.dumps({"embeddings_produced": len(vectors)}, ensure_ascii=False)
                parsed = {"embeddings": vectors, "dim": len(vectors[0]) if vectors else 0,
                          "count": len(vectors)} if vectors else None
                if parsed is None:
                    self._record_call(session, candidate=candidate, task=task, result=result, run=run,
                                      privacy=privacy, raw=raw, latency_ms=latency, status="NO_EMBEDDING",
                                      pricing=pricing, retry_count=repair_used,
                                      fallback_from=fallback_from, error_code="NO_EMBEDDING",
                                      attempt=index + 1, schema_valid=False, artifact_id=None)
                    attempt.outcome, attempt.reason, attempt.error_code = (
                        "FAILED", "NO_CONTENT", "NO_EMBEDDING")
                    attempt.latency_ms = latency
                    return attempt
                artifact_id = self._store_artifact(session, candidate=candidate, task=task, result=result,
                                                  run=run, raw=raw, content=content, prompt=prompt,
                                                  operation=operation, repair_attempt=repair_used)
                self._record_call(session, candidate=candidate, task=task, result=result, run=run,
                                  privacy=privacy, raw=raw, latency_ms=latency, status="SUCCEEDED",
                                  pricing=pricing, retry_count=repair_used, fallback_from=fallback_from,
                                  attempt=index + 1, artifact_id=artifact_id)
                result.output = parsed
                result.output_valid = True
                result.status = JobStatus.SUCCEEDED.value
                result.model_profile_id, result.provider_id = (candidate.model_profile_id,
                                                              candidate.provider_id)
                result.provider_type, result.model_id = candidate.provider_type, candidate.model_id
                result.locality = candidate.locality
                result.artifact_id = artifact_id
                result.schema_validation = {"valid": True, "validator": "EMBEDDING_SHAPE", "errors": []}
                attempt.outcome, attempt.reason, attempt.latency_ms = "OK", None, latency
                attempt.artifact_id = artifact_id
                self._bind_run_to_model(session, run, candidate)
                return attempt
            content = extract_content(candidate.provider_type, raw)
            artifact_id = self._store_artifact(session, candidate=candidate, task=task, result=result,
                                              run=run, raw=raw, content=content, prompt=prompt,
                                              operation=operation, repair_attempt=repair_used)
            if artifact_id:
                artifacts.append(artifact_id)
            attempt.latency_ms, attempt.retry_count = latency, repair_used
            attempt.artifact_id = artifact_id

            if not content.strip():
                # Measured quirk of thinking checkpoints under a small token budget:
                # empty content is a recorded failure, never treated as success.
                self._record_call(session, candidate=candidate, task=task, result=result, run=run,
                                  privacy=privacy, raw=raw, latency_ms=latency, status="EMPTY_OUTPUT",
                                  pricing=pricing, retry_count=repair_used, fallback_from=fallback_from,
                                  error_code="EMPTY_OUTPUT", attempt=index + 1, schema_valid=False,
                                  artifact_id=artifact_id)
                attempt.outcome, attempt.reason, attempt.error_code = "FAILED", "EMPTY_OUTPUT", "EMPTY_OUTPUT"
                return attempt

            if json_schema is not None or operation in ("embed", "embedding"):
                parsed, parse_error = parse_json_object(content)
            else:
                parsed, parse_error = content, None
            if parsed is None:
                last_errors = [parse_error or "NO_JSON_OBJECT"]
                result.schema_validation = {"valid": False, "validator": "PARSE", "errors": last_errors}
                self._record_call(session, candidate=candidate, task=task, result=result, run=run,
                                  privacy=privacy, raw=raw, latency_ms=latency, status="BAD_RESPONSE",
                                  pricing=pricing, retry_count=repair_used, fallback_from=fallback_from,
                                  error_code=last_errors[0], attempt=index + 1, schema_valid=False,
                                  artifact_id=artifact_id)
                if json_schema is not None and repair_used < self.max_repair_attempts:
                    repair_used += 1
                    continue
                attempt.outcome, attempt.reason, attempt.error_code = "FAILED", "NO_CONTENT", last_errors[0]
                return attempt

            validation = {"valid": True, "validator": "NONE", "errors": []}
            if json_schema is not None:
                validation = validate_against_schema(parsed, json_schema)
                result.schema_validation = validation
                if not validation["valid"]:
                    last_errors = validation["errors"]
                    self._record_call(session, candidate=candidate, task=task, result=result, run=run,
                                      privacy=privacy, raw=raw, latency_ms=latency, status="SCHEMA_INVALID",
                                      pricing=pricing, retry_count=repair_used,
                                      fallback_from=fallback_from, error_code="SCHEMA_INVALID",
                                      attempt=index + 1, schema_valid=False, artifact_id=artifact_id)
                    if repair_used < self.max_repair_attempts:
                        repair_used += 1
                        continue
                    attempt.outcome, attempt.reason, attempt.error_code = (
                        "FAILED", "SCHEMA_INVALID", "SCHEMA_INVALID")
                    attempt.schema_valid = False
                    result.diagnostics["schema_errors"] = validation["errors"]
                    return attempt

            usage = self._record_call(session, candidate=candidate, task=task, result=result, run=run,
                                      privacy=privacy, raw=raw, latency_ms=latency, status="SUCCEEDED",
                                      pricing=pricing, retry_count=repair_used,
                                      fallback_from=fallback_from, attempt=index + 1,
                                      schema_valid=True if json_schema is not None else None,
                                      artifact_id=artifact_id)
            result.output = parsed
            result.output_valid = True
            result.status = JobStatus.SUCCEEDED.value if repair_used == 0 else JobStatus.DEGRADED.value
            result.model_profile_id = candidate.model_profile_id
            result.provider_id = candidate.provider_id
            result.provider_type = candidate.provider_type
            result.model_id = candidate.model_id
            result.locality = candidate.locality
            result.artifact_id = artifact_id or (artifacts[-1] if artifacts else None)
            result.diagnostics.update({"repair_attempts": repair_used, "artifacts": artifacts,
                                       "routing": {"tier": candidate.tier, "locality": candidate.locality,
                                                   "fallback_from": fallback_from}})
            attempt.outcome, attempt.reason = "OK", None
            attempt.schema_valid = True if json_schema is not None else None
            attempt.usage_unavailable = bool(usage.get("usage_unavailable"))
            attempt.estimated_cost = usage.get("estimated_cost")
            self._bind_run_to_model(session, run, candidate)
            return attempt

    def _provider_for(self, session: Session, candidate: CandidateMeta):
        if self.provider_factory is not None:
            return self.provider_factory(session, candidate.provider_id, candidate.model_id)
        return self.registry.build_provider(session, candidate.provider_id, model_id=candidate.model_id,
                                           transport=self.transport, secret_store=self.secret_store)

    async def _dispatch(self, provider, candidate: CandidateMeta, request: dict, *,
                        json_schema: dict | None, operation: str | None) -> dict:
        self.dispatched.append({"model_profile_id": candidate.model_profile_id,
                               "provider_id": candidate.provider_id, "at": utcnow().isoformat()})
        if operation in ("embed", "embedding"):
            return await provider.embed(request)
        if json_schema is not None:
            return await provider.structured_extract(request, json_schema)
        return await provider.complete(request)

    def _build_request(self, *, candidate: CandidateMeta, body: dict, images: list[str] | None,
                       prompt: dict, json_schema: dict | None, repair_errors: list[str] | None,
                       repair_attempt: int) -> dict:
        messages = body.get("messages")
        if not messages:
            text = body.get("text") or body.get("prompt") or body.get("input") or ""
            if isinstance(text, list):
                text = "\n".join(str(item) for item in text)
            template = prompt["content"] or ""
            rendered = template.replace("{text}", str(text)).replace("{task_class}", candidate.model_id) \
                if "{text}" in template else f"{template}\n\n{text}"
            messages = [{"role": "system" if candidate.provider_type == "anthropic" else "user",
                         "content": rendered}]
            if candidate.provider_type == "anthropic":
                messages = [{"role": "user", "content": rendered}]
        else:
            messages = [dict(m) for m in messages]
        if repair_errors:
            messages = messages + [{"role": "user",
                                    "content": REPAIR_INSTRUCTION.format(
                                        error="; ".join(str(e) for e in repair_errors)[:600])}]
        request: dict[str, Any] = {"model": candidate.model_id, "messages": messages, "stream": False}
        options = dict(body.get("options") or {})
        ptype = candidate.provider_type
        if ptype == "ollama":
            # Thinking checkpoints return empty content under a tiny budget, so a real
            # num_predict and an explicit thinking flag are always sent.
            options.setdefault("num_predict", int(body.get("max_output_tokens") or 512))
            options.setdefault("temperature", 0.0)
            request["options"] = options
            request["think"] = bool(body.get("think", options.pop("think", False)))
        elif ptype in ("openai_compatible", "openai_compatible_local", "openai_native", "custom"):
            request["max_tokens"] = int(body.get("max_output_tokens") or options.get("max_tokens") or 512)
            request.update({k: v for k, v in options.items()
                            if k in ("temperature", "top_p", "stop", "presence_penalty")})
        elif ptype == "anthropic":
            request["max_tokens"] = int(body.get("max_output_tokens") or 512)
            request.update({k: v for k, v in options.items() if k in ("temperature", "top_p")})
        elif ptype == "gemini":
            request["generationConfig"] = {"temperature": options.get("temperature", 0.0),
                                          "maxOutputTokens": int(body.get("max_output_tokens") or 512)}
        if images:
            if ptype == "ollama":
                request["messages"][-1]["images"] = list(images)
            else:
                request["messages"][-1]["content"] = [
                    {"type": "text", "text": request["messages"][-1]["content"]},
                    *({"type": "image_url", "image_url": {"url": img}} for img in images)]
        if (candidate.capabilities or {}).get("embeddings") and body.get("input") is not None:
            request["input"] = body["input"]
        if body.get("extra_body"):
            request.update(body["extra_body"])
        if json_schema is not None:
            request["_json_schema"] = json_schema
            request["_repair_attempt"] = repair_attempt
        request.pop("_json_schema", None)
        request.pop("_repair_attempt", None)
        return request

    def _pricing(self, session: Session, model_profile_id: str) -> dict | None:
        try:
            return self.registry.get_model_profile(session, model_profile_id).get("pricing")
        except RegistryError:
            return None

    # -- persistence ----------------------------------------------------------- #
    def _create_extraction_run(self, session: Session, *, task: str, source_version_id: str | None,
                              prompt_version: str, rule_version: str, request_id: str) -> ExtractionRun:
        versions = build_versions()
        resolved = source_version_id if (source_version_id and
                                        session.get(SourceVersion, source_version_id)) else None
        run = ExtractionRun(id=str(uuid.uuid4()), task_class=task, source_version_id=resolved,
                            status=JobStatus.RUNNING.value, prompt_version=prompt_version,
                            rule_version=rule_version, parser_version=versions["application_version"],
                            extraction_schema_version=versions["extraction_schema_version"],
                            application_version=versions["application_version"],
                            counts_json={"request_id": request_id,
                                         "requested_source_version_id": source_version_id,
                                         "source_version_resolved": bool(resolved)})
        session.add(run)
        session.flush()
        return run

    def _bind_run_to_model(self, session: Session, run: ExtractionRun, candidate: CandidateMeta) -> None:
        run.provider_id = candidate.provider_id
        run.model_profile_id = candidate.model_profile_id
        run.model_id = candidate.model_id
        session.flush()

    def _record_call(self, session: Session, *, candidate: CandidateMeta, task: str,
                     result: ModelTaskResult, run: ExtractionRun, privacy: str, raw: dict | None,
                     latency_ms: int | None, status: str, pricing: dict | None, retry_count: int,
                     fallback_from: str | None, error_code: str | None = None, attempt: int = 1,
                     schema_valid: bool | None = None, artifact_id: str | None = None) -> dict:
        usage = extract_usage(candidate.provider_type, raw) if raw is not None else {
            "input_tokens": None, "output_tokens": None, "cached_tokens": None,
            "usage_unavailable": True, "usage_source": "NO_RESPONSE"}
        cost = estimate_cost(pricing, usage["input_tokens"], usage["output_tokens"])
        record = CallRecord(request_id=result.request_id or str(uuid.uuid4()), task_class=task,
                           provider_id=candidate.provider_id, model_profile_id=candidate.model_profile_id,
                           model_id=candidate.model_id, provider_type=candidate.provider_type,
                           locality=candidate.locality, status=status, input_tokens=usage["input_tokens"],
                           output_tokens=usage["output_tokens"], cached_tokens=usage.get("cached_tokens"),
                           usage_unavailable=bool(usage["usage_unavailable"]),
                           usage_source=usage.get("usage_source"), latency_ms=latency_ms,
                           estimated_cost=cost, error_code=error_code, retry_count=retry_count,
                           fallback_from=fallback_from, prompt_version=result.prompt_version,
                           rule_version=result.rule_version, extraction_run_id=run.id,
                           source_version_id=result.source_version_id,
                           source_refs=[result.source_version_id] if result.source_version_id else [],
                           privacy_class=privacy, schema_valid=schema_valid, attempt=attempt,
                           tier=candidate.tier,
                           notes={"provider_duration_ms": {k: usage[k] for k in
                                                           ("total_duration_ms", "load_duration_ms",
                                                            "eval_duration_ms") if k in usage},
                                  "done_reason": usage.get("done_reason"), "artifact_id": artifact_id,
                                  "cost_basis": ("PRICING_X_REPORTED_TOKENS" if cost is not None
                                                 else "NO_PRICING_OR_NO_TOKENS")})
        result.usage = self.ledger.record(session, record)
        return result.usage

    def _store_artifact(self, session: Session, *, candidate: CandidateMeta, task: str,
                        result: ModelTaskResult, run: ExtractionRun, raw: dict | None, content: str,
                        prompt: dict, operation: str | None, repair_attempt: int) -> str | None:
        """Raw model output deliberately lives in ``parsed_artifacts`` (docs/16),
        never in a truth table, so a hallucination cannot become a fact by accident."""
        if not self.persist_raw_outputs or raw is None:
            return None
        payload = {"content": content, "operation": operation or "complete",
                   "provider_type": candidate.provider_type, "locality": candidate.locality}
        artifact = ParsedArtifact(
            id=str(uuid.uuid4()), source_version_id=run.source_version_id,
            kind=f"MODEL_OUTPUT::{task}",
            sha256=hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False,
                                             default=str).encode("utf-8")).hexdigest(),
            payload_json={"raw_response": _jsonable(raw), "extracted_content": content},
            diagnostics_json={"model_profile_id": candidate.model_profile_id,
                              "provider_id": candidate.provider_id, "model_id": candidate.model_id,
                              "extraction_run_id": run.id, "request_id": result.request_id,
                              "repair_attempt": repair_attempt,
                              "stored_outside_core_truth_tables": True},
            component=candidate.provider_type,
            component_version=str((raw or {}).get("model") or candidate.provider_type),
            model_version=candidate.model_id, prompt_version=prompt["version"], schema_valid=None)
        session.add(artifact)
        session.flush()
        return artifact.id

    def _record_block(self, session: Session, *, run: ExtractionRun, code: str, task: str, detail: Any,
                     privacy: str, source_version_id: str | None, request_id: str, prompt: dict,
                     rule: str) -> None:
        rejected = [entry for entry in ((detail or {}).get("rejected") or [])
                    if isinstance(entry, dict)] if isinstance(detail, dict) else []
        attributed: dict[str, Any] = {}
        if len(rejected) == 1 and rejected[0].get("model_profile_id"):
            # A single rejected candidate means the block is attributable to that
            # model, so the refusal row names it instead of saying "UNROUTED".
            model = session.get(ModelProfile, rejected[0]["model_profile_id"])
            if model is not None:
                provider = session.get(ProviderProfile, model.provider_id)
                attributed = {"provider_id": model.provider_id,
                              "model_profile_id": model.id, "model_id": model.model_id,
                              "locality": getattr(provider, "locality", None),
                              "provider_type": getattr(provider, "provider_type", None)}
        self.ledger.record_blocked(
            session, code=code, task_class=task, provider_id=attributed.get("provider_id"),
            model_profile_id=attributed.get("model_profile_id"), detail=detail,
            request_id=request_id, model_id=attributed.get("model_id"),
            locality=attributed.get("locality"), provider_type=attributed.get("provider_type"),
            privacy_class=privacy, extraction_run_id=run.id,
            source_version_id=run.source_version_id, prompt_version=prompt.get("version"),
            rule_version=rule, source_refs=[source_version_id] if source_version_id else [],
            notes={"requests_sent": len(self.dispatched),
                   "missing": (detail or {}).get("missing") if isinstance(detail, dict) else None,
                   "attribution": "SINGLE_REJECTED_CANDIDATE" if attributed else "NO_SINGLE_CANDIDATE",
                   "rejected_model_profile_ids": [entry.get("model_profile_id")
                                                  for entry in rejected]})
        run.status = code
        run.finished_at = utcnow()
        counts = dict(run.counts_json or {})
        counts.update({"block_detail": _text(detail), "privacy_class": privacy,
                       "requests_sent_before_block": len(self.dispatched)})
        run.counts_json = counts
        session.flush()

    def _finalize_run(self, session: Session, run: ExtractionRun, result: ModelTaskResult) -> None:
        if run.status in BLOCK_STATUSES:
            run.finished_at = run.finished_at or utcnow()
            session.flush()
            return
        if result.output_valid:
            run.status = result.status
        else:
            run.status = (JobStatus.DEGRADED.value if any(a.outcome == "OK" for a in result.attempts)
                          else JobStatus.FAILED.value)
            result.status = run.status
            result.diagnostics.setdefault(
                "failure_reasons", [a.error_code or a.reason for a in result.attempts if a.outcome != "OK"])
            result.diagnostics["core_write"] = "REFUSED_NO_VALID_OUTPUT"
        counts = dict(run.counts_json or {})
        counts.update({"attempts": len(result.attempts), "escalations": len(result.escalation_log),
                       "request_id": result.request_id, "provider_id": result.provider_id,
                       "model_profile_id": result.model_profile_id, "model_id": result.model_id,
                       "no_core_write": not result.output_valid,
                       "usage_unavailable": bool((result.usage or {}).get("usage_unavailable"))})
        run.counts_json = counts
        run.provider_id = result.provider_id or run.provider_id
        run.model_profile_id = result.model_profile_id or run.model_profile_id
        run.model_id = result.model_id or run.model_id
        run.finished_at = utcnow()
        session.flush()

    # -- derivation versioning -------------------------------------------------- #
    def register_derivation(self, session: Session, *, derived_ref: str, derived_type: str,
                           extraction_run_id: str | None, is_current: bool = True,
                           upstream_versions: dict | None = None) -> dict:
        """Stamps a derived object's generation. A reprocess increments it and the
        older ``ExtractionRun``/``ParsedArtifact`` rows stay readable (gate ``M10``)."""
        row = session.scalars(select(DerivedState).where(DerivedState.derived_ref == derived_ref)).first()
        if row is None:
            row = DerivedState(id=str(uuid.uuid4()), derived_ref=derived_ref, derived_type=derived_type,
                               generation=1, extraction_run_id=extraction_run_id,
                               current_ref=derived_ref if is_current else None,
                               upstream_versions_json=upstream_versions or {},
                               last_recomputed_at=utcnow())
            session.add(row)
        else:
            row.generation = int(row.generation or 1) + 1
            row.extraction_run_id = extraction_run_id
            row.is_stale = False
            row.stale_reason = None
            row.last_recomputed_at = utcnow()
            row.upstream_versions_json = {**(row.upstream_versions_json or {}),
                                          **(upstream_versions or {})}
            if is_current:
                row.current_ref = derived_ref
        session.flush()
        return {"derived_state_id": row.id, "derived_ref": row.derived_ref, "derived_type": row.derived_type,
                "generation": row.generation, "extraction_run_id": row.extraction_run_id}

    def mark_stale(self, session: Session, *, derived_ref: str, reason: str) -> dict | None:
        row = session.scalars(select(DerivedState).where(DerivedState.derived_ref == derived_ref)).first()
        if row is None:
            return None
        row.is_stale = True
        row.stale_reason = reason
        session.flush()
        return {"derived_ref": derived_ref, "is_stale": True, "stale_reason": reason,
                "generation": row.generation}

    def derivation_history(self, session: Session, *, task_class: str | None = None,
                          source_version_id: str | None = None,
                          model_profile_id: str | None = None, limit: int = 100) -> list[dict]:
        stmt = select(ExtractionRun)
        if task_class:
            stmt = stmt.where(ExtractionRun.task_class == task_class)
        if source_version_id:
            stmt = stmt.where(ExtractionRun.source_version_id == source_version_id)
        if model_profile_id:
            stmt = stmt.where(ExtractionRun.model_profile_id == model_profile_id)
        rows = session.scalars(stmt.order_by(ExtractionRun.created_at.desc()).limit(limit)).all()
        return [{"extraction_run_id": r.id, "task_class": r.task_class,
                 "source_version_id": r.source_version_id, "provider_id": r.provider_id,
                 "model_profile_id": r.model_profile_id, "model_id": r.model_id,
                 "prompt_version": r.prompt_version, "rule_version": r.rule_version,
                 "parser_version": r.parser_version, "application_version": r.application_version,
                 "extraction_schema_version": r.extraction_schema_version, "status": r.status,
                 "counts": r.counts_json, "created_at": _iso(r.created_at),
                 "finished_at": _iso(r.finished_at)} for r in rows]

    # -- prompts ---------------------------------------------------------------- #
    def _prompt_for(self, session: Session, *, task: str, prompt_name: str | None, body: dict,
                    auto_create: bool) -> dict:
        name = prompt_name or f"default_{task.lower()}"
        try:
            return self.get_prompt(session, task_class=task, name=name)
        except RegistryError:
            if not auto_create:
                raise
        content = body.get("prompt_content") or DEFAULT_PROMPTS.get(task, DEFAULT_PROMPT)
        return self.ensure_prompt(session, task_class=task, name=name, content=content)


DEFAULT_PROMPT = ("你是歴史文書解析器。任務：{task_class}。只輸出符合指定 JSON Schema 的結果，"
                  "不得新增原文中不存在的人名、地名、年代或出処標記。原文：{text}")
DEFAULT_PROMPTS: dict[str, str] = {
    TaskClass.ENTITY_EXTRACTION.value: ("抽出文本中的人名、地名、官職。只輸出 JSON，不得推測原文未出現者。"
                                        "文本：{text}"),
    TaskClass.CLAIM_EXTRACTION.value: ("判斷陳述性質（ASSERTED/REPORTED/RUMORED）並抽出主張。"
                                       "只輸出 JSON。文本：{text}"),
    TaskClass.SOURCE_CRITICISM.value: ("評估史料性質與傾向，只輸出 JSON。文本：{text}"),
    TaskClass.TIME_NORMALIZATION.value: ("保留原始紀年並給出可能西曆區間，只輸出 JSON。文本：{text}"),
}


def _flatten_messages(messages: Any) -> str:
    if not isinstance(messages, list):
        return ""
    parts: list[str] = []
    for message in messages:
        content = message.get("content") if isinstance(message, dict) else None
        if isinstance(content, str):
            parts.append(content)
        elif isinstance(content, list):
            parts.extend(str(part.get("text", "")) for part in content if isinstance(part, dict))
    return "\n".join(parts)


def _jsonable(value: Any) -> Any:
    try:
        json.dumps(value, ensure_ascii=False, default=str)
        return value
    except (TypeError, ValueError):
        return str(value)[:2000]


def _iso(value: Any) -> str | None:
    return value.isoformat() if isinstance(value, datetime) else None
