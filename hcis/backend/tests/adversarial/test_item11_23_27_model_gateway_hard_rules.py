"""Adversarial items 11 and 21-27 — the model gateway's hard constraints.

The locked acceptance test only exercises ``ModelRouter.route``. These tests go
through the *service* call sites, because a bypass would appear at a different
entry point: privacy resolved from the source row instead of an argument, budget
checked before dispatch, capability checked before a request object exists.
"""
from __future__ import annotations
from sqlalchemy import select

import asyncio
import sys
import uuid
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.core.enums import JobStatus, PrivacyClass, RoutingMode  # noqa: E402
from hcis.core.enums_ext import ProviderStatus, TaskClass  # noqa: E402
from hcis.domain.models import Claim, ModelCall, SourceVersion  # noqa: E402
from hcis.domain.models_ext import DerivedState, ExtractionRun, ParsedArtifact  # noqa: E402
from hcis.model_control.providers import CountingTransport, MockProvider  # noqa: E402
from hcis.model_control.registry import ModelRegistry  # noqa: E402
from hcis.model_control.router import CandidateMeta, ModelRouter  # noqa: E402
from hcis.model_control.secrets import InMemorySecretStore  # noqa: E402
from hcis.model_control.service import (CapabilityMismatch, ModelControlService, NoEligibleModel,  # noqa: E402
                                        PrivacyBlocked)
from hcis.model_control.usage import BudgetBlocked, BudgetGuard, UsageLedger  # noqa: E402

db = extra.db
runtime_env = extra.runtime_env

ALL_CAPS = {"text": True, "vision": True, "structured_output": True, "json_schema": True,
            "tools": True, "embeddings": True, "reasoning": True}
TEXT_ONLY = {"text": True, "vision": False, "structured_output": False, "json_schema": False,
             "tools": False, "embeddings": False, "reasoning": False}
SCHEMA = {"type": "object", "properties": {"claims": {"type": "array"}}, "required": ["claims"]}


def _service(session, *, responses=None, locality="LOCAL", max_attempts=3):
    secrets = InMemorySecretStore()
    registry = ModelRegistry(secret_store=secrets)
    provider = registry.create_provider(session, name=f"p-{uuid.uuid4().hex[:8]}", provider_type="mock",
                                        base_url=f"{locality.lower()}://test", locality=locality,
                                        enabled=True)
    service = ModelControlService(registry=registry, ledger=UsageLedger(),
                                  budget=BudgetGuard(UsageLedger()), secret_store=secrets,
                                  max_attempts=max_attempts,
                                  provider_factory=lambda s, pid, mid: MockProvider(
                                      models=[mid], locality=locality, responses=responses,
                                      capabilities={"*": ALL_CAPS}))
    return service, registry, provider["provider_id"]


def run(coroutine):
    return asyncio.run(coroutine)


# --------------------------------------------------------------------------- #
# item 11 / 23 — LOCAL_ONLY leakage attempt, service level
# --------------------------------------------------------------------------- #
def test_service_level_local_only_source_cannot_reach_the_cloud(runtime_env, db):
    """Privacy comes from the *source row*, not from a caller-supplied argument."""
    imported = extra.ingest_text(db, runtime_env["root"], "聞京師戒嚴。\n", "私人抄本.txt",
                                 title="私人抄本", local_only=True)
    version_id = imported["source_version_id"]
    assert db.get(SourceVersion, version_id).privacy_class == PrivacyClass.LOCAL_ONLY.value

    service, registry, provider_id = _service(db, locality="CLOUD")
    cloud = registry.register_manual_model(db, provider_id, "cloud-large", capabilities=ALL_CAPS)
    registry.set_model_status(db, cloud["model_profile_id"], ProviderStatus.READY.value)

    transport = CountingTransport(httpx.MockTransport(lambda request: httpx.Response(200, json={})))
    service.transport = transport

    with pytest.raises(PermissionError, match="BLOCKED_PRIVACY_POLICY"):
        run(service.run_task(TaskClass.CLAIM_EXTRACTION.value, source_version_id=version_id,
                             required_capabilities={"text"}, payload={"text": "聞京師戒嚴"},
                             session=db, commit=False))
    assert transport.count == 0, "a blocked route must send zero bytes"
    assert service.dispatched == []
    blocked = db.scalars(select(ModelCall).where(
        ModelCall.status == JobStatus.BLOCKED_PRIVACY_POLICY.value)).all()
    assert blocked, "the refusal itself is a recorded fact"
    assert blocked[0].metadata_json["privacy_class"] == PrivacyClass.LOCAL_ONLY.value
    run_row = db.get(ExtractionRun, blocked[0].metadata_json["extraction_run_id"])
    assert run_row.status == JobStatus.BLOCKED_PRIVACY_POLICY.value
    assert db.query(Claim).count() == 0, "a blocked call may not have written knowledge rows"


def test_local_only_source_is_served_by_a_local_model(runtime_env, db):
    """The allow path for the same source: a registered LOCAL model serves it."""
    imported = extra.ingest_text(db, runtime_env["root"], "聞賊衆十萬。\n", "本地.txt",
                                 title="本地史料", local_only=True)
    service, registry, provider_id = _service(db, locality="LOCAL")
    model = registry.register_manual_model(db, provider_id, "qwen3:8b", capabilities=ALL_CAPS)
    registry.set_model_status(db, model["model_profile_id"], ProviderStatus.READY.value)

    result = run(service.run_task(TaskClass.ENTITY_EXTRACTION.value,
                                  source_version_id=imported["source_version_id"],
                                  required_capabilities={"text"}, payload={"text": "聞賊衆十萬"},
                                  session=db, commit=False))
    assert result.status == "SUCCEEDED", result.as_dict()
    assert result.locality == "LOCAL"
    assert result.privacy_class == PrivacyClass.LOCAL_ONLY.value


def test_fallback_never_relaxes_privacy_at_the_service_level(db):
    service, registry, provider_id = _service(db, locality="LOCAL", responses=[""])
    local = registry.register_manual_model(db, provider_id, "local-a", capabilities=ALL_CAPS)
    registry.set_model_status(db, local["model_profile_id"], ProviderStatus.READY.value)
    cloud_provider = registry.create_provider(db, name="cloud-fallback", provider_type="mock",
                                              base_url="cloud://x", locality="CLOUD", enabled=True)
    cloud = registry.register_manual_model(db, cloud_provider["provider_id"], "cloud-a",
                                           capabilities=ALL_CAPS)
    registry.set_model_status(db, cloud["model_profile_id"], ProviderStatus.READY.value)

    result = run(service.run_task(TaskClass.VARIANT_ANALYSIS.value, privacy_class="LOCAL_ONLY",
                                  required_capabilities={"text"}, payload={"text": "異文"},
                                  session=db, commit=False))
    assert result.attempts, result.as_dict()
    assert {a.locality for a in result.attempts} == {"LOCAL"}, [a.locality for a in result.attempts]
    assert "cloud-a" not in [a.model_id for a in result.attempts]


# --------------------------------------------------------------------------- #
# item 24 — primary unavailable -> privacy-safe fallback, with a logged reason
# --------------------------------------------------------------------------- #
def test_unavailable_primary_falls_back_locally_and_says_why(db):
    secrets = InMemorySecretStore()
    registry = ModelRegistry(secret_store=secrets)
    provider = registry.create_provider(db, name="ollama-x", provider_type="mock",
                                        base_url="mock://x", locality="LOCAL")
    dead = registry.register_manual_model(db, provider["provider_id"], "evicted", capabilities=ALL_CAPS)
    registry.set_model_status(db, dead["model_profile_id"], ProviderStatus.UNAVAILABLE.value)
    alive = registry.register_manual_model(db, provider["provider_id"], "present", capabilities=ALL_CAPS)
    registry.set_model_status(db, alive["model_profile_id"], ProviderStatus.READY.value)
    cloud_provider = registry.create_provider(db, name="cloud-x", provider_type="openai_compatible",
                                              base_url="https://cloud.invalid/v1", locality="CLOUD")
    cloud = registry.register_manual_model(db, cloud_provider["provider_id"], "gpt-cloud",
                                           capabilities=ALL_CAPS)
    registry.set_model_status(db, cloud["model_profile_id"], ProviderStatus.READY.value)
    registry.upsert_routing_policy(db, TaskClass.CLAIM_EXTRACTION.value, mode=RoutingMode.AUTO.value,
                                   primary_model_profile_id=dead["model_profile_id"],
                                   fallback_model_profile_ids=[alive["model_profile_id"]],
                                   required_capabilities=["text"], max_attempts=3)
    service = ModelControlService(registry=registry, ledger=UsageLedger(), secret_store=secrets,
                                  provider_factory=lambda s, pid, mid: MockProvider(models=[mid],
                                                                                    capabilities={"*": ALL_CAPS}))
    transport = CountingTransport(httpx.MockTransport(lambda request: httpx.Response(200, json={})))
    service.transport = transport

    result = run(service.run_task(TaskClass.CLAIM_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                  required_capabilities={"text"}, payload={"text": "或聞賊至"},
                                  session=db, commit=False))
    assert result.status == "SUCCEEDED", result.as_dict()
    assert result.model_profile_id == alive["model_profile_id"]
    assert all(a.locality == "LOCAL" for a in result.attempts), [a.locality for a in result.attempts]
    assert "gpt-cloud" not in [a.model_id for a in result.attempts]
    assert transport.count == 0, "falling back locally must not touch the cloud transport"
    escalation = [e for e in result.escalation_log]
    assert escalation and escalation[0]["to_model_profile_id"] == alive["model_profile_id"], escalation


# --------------------------------------------------------------------------- #
# item 25 — model change keeps the old derivation auditable
# --------------------------------------------------------------------------- #
def test_model_change_creates_a_new_generation_and_keeps_the_old_run(db):
    derived_ref = "claim:測試:京師戒嚴"
    service, registry, provider_id = _service(db)
    first_model = registry.register_manual_model(db, provider_id, "model-one", capabilities=ALL_CAPS)
    registry.set_model_status(db, first_model["model_profile_id"], ProviderStatus.READY.value)
    registry.upsert_routing_policy(db, TaskClass.CLAIM_EXTRACTION.value, mode=RoutingMode.FIXED.value,
                                   primary_model_profile_id=first_model["model_profile_id"],
                                   required_capabilities=["text"])
    first = run(service.run_task(TaskClass.CLAIM_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                 required_capabilities={"text"}, payload={"text": "京師戒嚴"},
                                 derived_ref=derived_ref, session=db, commit=False))
    assert first.generation == 1 and first.model_id == "model-one"

    registry.set_model_status(db, first_model["model_profile_id"], ProviderStatus.UNAVAILABLE.value)
    second_model = registry.register_manual_model(db, provider_id, "model-two", capabilities=ALL_CAPS)
    registry.set_model_status(db, second_model["model_profile_id"], ProviderStatus.READY.value)
    registry.upsert_routing_policy(db, TaskClass.CLAIM_EXTRACTION.value, mode=RoutingMode.FIXED.value,
                                   primary_model_profile_id=second_model["model_profile_id"],
                                   required_capabilities=["text"])
    second = run(service.run_task(TaskClass.CLAIM_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                  required_capabilities={"text"}, payload={"text": "京師戒嚴"},
                                  derived_ref=derived_ref, session=db, commit=False))

    assert second.generation == 2, (first.generation, second.generation)
    assert second.model_id == "model-two"
    assert second.extraction_run_id != first.extraction_run_id
    old_run = db.get(ExtractionRun, first.extraction_run_id)
    assert old_run.model_id == "model-one" and old_run.status == "SUCCEEDED"
    state = db.scalars(select(DerivedState).where(DerivedState.derived_ref == derived_ref)).one()
    assert state.generation == 2 and state.extraction_run_id == second.extraction_run_id
    history = service.derivation_history(db)
    assert {row["extraction_run_id"] for row in history} >= {first.extraction_run_id,
                                                             second.extraction_run_id}
    assert db.query(ParsedArtifact).count() >= 2, "both raw outputs stay readable"
    assert service.mark_stale(db, derived_ref=derived_ref, reason="MODEL_CHANGED")["is_stale"]


# --------------------------------------------------------------------------- #
# item 26 — budget exceeded blocks before dispatch
# --------------------------------------------------------------------------- #
def test_budget_exceeded_blocks_before_any_request(db):
    service, registry, provider_id = _service(db, locality="CLOUD")
    model = registry.register_manual_model(db, provider_id, "paid-model", capabilities=ALL_CAPS)
    registry.set_model_status(db, model["model_profile_id"], ProviderStatus.READY.value)
    registry.set_model_pricing(db, model["model_profile_id"], {"input_per_million": 10.0,
                                                               "output_per_million": 30.0})
    budget = BudgetGuard(service.ledger)
    service.budget = budget
    budget.upsert_policy(db, scope="GLOBAL", daily_usd_limit=0.0)
    transport = CountingTransport(httpx.MockTransport(lambda request: httpx.Response(200, json={})))
    service.transport = transport

    with pytest.raises(BudgetBlocked, match="BLOCKED_BUDGET_POLICY"):
        run(service.run_task(TaskClass.RESEARCH_SYNTHESIS.value, privacy_class="CLOUD_ALLOWED",
                             required_capabilities={"text"}, payload={"text": "論崇禎之亡"},
                             session=db, commit=False))
    assert transport.count == 0
    blocked = db.scalars(select(ModelCall).where(
        ModelCall.status == JobStatus.BLOCKED_BUDGET_POLICY.value)).all()
    assert blocked, "the refusal must be recorded"

    # allow path: with no ceiling the same call goes through
    from sqlalchemy import text as sql_text
    db.execute(sql_text("DELETE FROM model_budget_policies"))
    db.commit()
    result = run(service.run_task(TaskClass.RESEARCH_SYNTHESIS.value, privacy_class="CLOUD_ALLOWED",
                                  required_capabilities={"text"}, payload={"text": "論崇禎之亡"},
                                  session=db, commit=False))
    assert result.status == "SUCCEEDED", result.as_dict()


def test_cloud_disabled_policy_blocks_cloud_but_serves_local(db):
    service, registry, provider_id = _service(db, locality="LOCAL")
    local = registry.register_manual_model(db, provider_id, "local-model", capabilities=ALL_CAPS)
    registry.set_model_status(db, local["model_profile_id"], ProviderStatus.READY.value)
    budget = BudgetGuard(service.ledger)
    service.budget = budget
    budget.upsert_policy(db, scope="GLOBAL", cloud_allowed=False)
    result = run(service.run_task(TaskClass.DOCUMENT_METADATA.value, privacy_class="CLOUD_ALLOWED",
                                  required_capabilities={"text"}, payload={"text": "題目"},
                                  session=db, commit=False))
    assert result.status == "SUCCEEDED" and result.locality == "LOCAL", result.as_dict()


# --------------------------------------------------------------------------- #
# item 27 — capability mismatch is decided before the request exists
# --------------------------------------------------------------------------- #
def test_vision_task_on_text_only_model_is_blocked_before_http(db):
    service, registry, provider_id = _service(db)
    model = registry.register_manual_model(db, provider_id, "text-only", capabilities=TEXT_ONLY)
    registry.set_model_status(db, model["model_profile_id"], ProviderStatus.READY.value)
    transport = CountingTransport(httpx.MockTransport(lambda request: httpx.Response(200, json={})))
    service.transport = transport

    with pytest.raises(CapabilityMismatch) as excinfo:
        run(service.run_task(TaskClass.STRUCTURE_RECONSTRUCTION.value, privacy_class="LOCAL_ONLY",
                             required_capabilities={"text"}, images=["aGVsbG8="],
                             payload={"text": "掃描頁"}, session=db, commit=False))
    assert excinfo.value.code == "CAPABILITY_MISMATCH"
    assert transport.count == 0 and service.dispatched == []
    calls = db.scalars(select(ModelCall).where(ModelCall.status == "CAPABILITY_MISMATCH")).all()
    assert calls and calls[0].metadata_json["model_id"] == "text-only"

    # allow path: declaring vision lets the same task through
    registry.set_model_capabilities(db, model["model_profile_id"], ALL_CAPS)
    result = run(service.run_task(TaskClass.STRUCTURE_RECONSTRUCTION.value, privacy_class="LOCAL_ONLY",
                                  required_capabilities={"text"}, images=["aGVsbG8="],
                                  payload={"text": "掃描頁"}, session=db, commit=False))
    assert result.status == "SUCCEEDED", result.as_dict()


def test_json_schema_on_model_without_constrained_output_is_blocked(db):
    service, registry, provider_id = _service(db)
    model = registry.register_manual_model(db, provider_id, "no-schema", capabilities=TEXT_ONLY)
    registry.set_model_status(db, model["model_profile_id"], ProviderStatus.READY.value)
    with pytest.raises(CapabilityMismatch):
        run(service.run_task(TaskClass.ENTITY_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                             required_capabilities={"text"}, json_schema=SCHEMA,
                             payload={"text": "張良"}, session=db, commit=False))
    registry.set_model_capabilities(db, model["model_profile_id"], ALL_CAPS)
    ok = run(service.run_task(TaskClass.ENTITY_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                              required_capabilities={"text"}, json_schema=SCHEMA,
                              payload={"text": "張良"}, session=db, commit=False))
    assert ok.status == "SUCCEEDED" and ok.schema_validation["valid"], ok.as_dict()


def test_capability_gate_is_a_pure_pre_request_decision():
    candidate = CandidateMeta(model_profile_id="m", model_id="t", capabilities=dict(TEXT_ONLY))
    blocked = ModelControlService.capability_gate(candidate, {"text"}, json_schema=SCHEMA,
                                                 images=["x"], operation="complete")
    assert blocked["blocked"] is True and "vision" in blocked["missing"], blocked
    assert blocked["checked_before_request"] is True
    allowed = ModelControlService.capability_gate(
        CandidateMeta(model_profile_id="m2", model_id="v", capabilities=dict(ALL_CAPS)),
        {"text"}, json_schema=SCHEMA, images=["x"], operation="complete")
    assert allowed["blocked"] is False, allowed


def test_no_registered_model_at_all_is_refused_not_downgraded(db):
    service, _registry, _provider = _service(db)
    with pytest.raises((NoEligibleModel, PrivacyBlocked, RuntimeError)):
        run(service.run_task(TaskClass.CLAIM_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                             required_capabilities={"text"}, payload={"text": "x"},
                             session=db, commit=False))
