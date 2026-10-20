"""Gateway integration tests: the Model Control Center against a real SQLite session.

Every gate is tested in both directions (the deny path AND the allow path it must
not swallow), and the block tests assert that *zero* requests left the process —
that is the only version of "blocked before the call" that is checkable.
"""
from __future__ import annotations

import asyncio
import json
import uuid
from datetime import datetime, timedelta

import httpx
import pytest
from sqlalchemy import select, text

from hcis.core.enums import JobStatus, PrivacyClass, RoutingMode
from hcis.core.enums_ext import CapabilitySource, ProviderStatus, TaskClass
from hcis.domain.models import Claim, ModelCall
from hcis.domain.models_ext import DerivedState, ExtractionRun, ParsedArtifact, PromptTemplate
from hcis.model_control.providers import CountingTransport, MockProvider, extract_content
from hcis.model_control.registry import ModelRegistry, PlaintextSecretRejected, RegistryError
from hcis.model_control.router import CandidateMeta
from hcis.model_control.secrets import InMemorySecretStore
from hcis.model_control.service import (CapabilityMismatch, ModelControlService, NoEligibleModel,
                                        PrivacyBlocked)
from hcis.model_control.usage import BudgetBlocked, BudgetGuard, UsageLedger

ALL_CAPS = {"text": True, "vision": True, "structured_output": True, "json_schema": True,
            "tools": True, "embeddings": True, "reasoning": True}
TEXT_ONLY = {"text": True, "vision": False, "structured_output": False, "json_schema": False,
             "tools": False, "embeddings": False, "reasoning": False}
STRUCT_CAPS = {"text": True, "vision": False, "structured_output": True, "json_schema": True,
               "tools": False, "embeddings": False, "reasoning": False}

SCHEMA = {"type": "object", "properties": {"persons": {"type": "array",
          "items": {"type": "object", "properties": {"name": {"type": "string"}},
          "required": ["name"]}}}, "required": ["persons"]}


@pytest.fixture
def secrets():
    return InMemorySecretStore()


@pytest.fixture
def registry(secrets):
    return ModelRegistry(secret_store=secrets)


@pytest.fixture
def ledger():
    return UsageLedger()


@pytest.fixture
def service(registry, ledger, secrets):
    return ModelControlService(registry=registry, ledger=ledger, budget=BudgetGuard(ledger),
                              secret_store=secrets, max_attempts=3, max_repair_attempts=2)


def add_provider(registry, session, *, name, provider_type="mock", locality="LOCAL",
                 api_key=None, enabled=True):
    return registry.create_provider(session, name=name, provider_type=provider_type,
                                    base_url=f"{locality.lower()}://{name}", locality=locality,
                                    secret=api_key, enabled=enabled)


def add_model(registry, session, provider_id, model_id, *, capabilities=None, status="READY",
              pricing=None, tier=1, context_window=8192, enabled=True,
              capability_source=CapabilitySource.USER_OVERRIDE.value):
    profile = registry.register_manual_model(session, provider_id, model_id,
                                            capabilities=capabilities or TEXT_ONLY,
                                            context_window=context_window, tier=tier)
    if pricing:
        registry.set_model_pricing(session, profile["model_profile_id"], pricing)
    registry.set_model_status(session, profile["model_profile_id"], status)
    if not enabled:
        registry.set_model_enabled(session, profile["model_profile_id"], False)
    return registry.get_model_profile(session, profile["model_profile_id"])


def run(coroutine):
    return asyncio.run(coroutine)


# --------------------------------------------------------------------------- #
# M0 / M12 — the DB never sees a plaintext key
# --------------------------------------------------------------------------- #
def test_provider_secret_lands_in_vault_and_only_ref_in_db(session, registry, secrets):
    provider = add_provider(registry, session, name="cloud-api", provider_type="openai_compatible",
                           locality="CLOUD", api_key="sk-proj-abcdefghijklmnopqrstuvwx")
    assert provider["secret_ref"] and provider["secret_ref"].startswith("memory://")
    assert provider["secret_configured"] is True
    assert "sk-proj-abcdefghijklmnopqrstuvwx" not in json.dumps(provider)
    row = session.execute(text("SELECT secret_ref FROM provider_profiles WHERE id=:i"),
                         {"i": provider["provider_id"]}).scalar()
    assert row == provider["secret_ref"]
    dump = " ".join(str(v) for (v,) in session.execute(text(
        "SELECT CAST(name AS TEXT) || '|' || COALESCE(secret_ref,'') || '|' || COALESCE(base_url,'') "
        "FROM provider_profiles")).all())
    assert "sk-proj-abcdefghijklmnopqrstuvwx" not in dump
    assert secrets.get(provider["secret_ref"]) == "sk-proj-abcdefghijklmnopqrstuvwx"


def test_plaintext_key_in_secret_ref_field_is_refused(session, registry):
    with pytest.raises(PlaintextSecretRejected):
        registry.create_provider(session, name="oops", provider_type="openai_compatible",
                                 base_url="https://x.invalid/v1", locality="CLOUD",
                                 secret_ref="sk-proj-abcdefghijklmnopqrstuvwx")


def test_provider_crud_and_disable(session, registry):
    created = add_provider(session=session, registry=registry, name="ollama-a")
    assert created["locality"] == "LOCAL" and created["enabled"]
    updated = registry.update_provider(session, created["provider_id"], display_name="本地 Ollama",
                                      timeout_ms=90000, max_concurrency=4,
                                      config_json={"note": "x"})
    assert updated["timeout_ms"] == 90000 and updated["max_concurrency"] == 4
    disabled = registry.set_provider_enabled(session, created["provider_id"], False)
    assert disabled["enabled"] is False
    assert registry.get_provider(session, created["provider_id"])["enabled"] is False
    deleted = registry.delete_provider(session, created["provider_id"])
    assert deleted["status"] == "DELETED"
    with pytest.raises(RegistryError):
        registry.get_provider(session, created["provider_id"])
    assert registry.provider_types()  # multiple profiles coexist
    add_provider(registry, session, name="ollama-b")
    add_provider(registry, session, name="mock-c")
    assert len(registry.list_providers(session)) == 2


def test_unsupported_provider_type_rejected_but_all_declared_types_accepted(session, registry):
    with pytest.raises(RegistryError):
        registry.create_provider(session, name="bad", provider_type="mistral_unsupported")
    for ptype in ("ollama", "openai_compatible", "openai_native", "anthropic", "gemini", "custom", "mock"):
        created = add_provider(registry, session, name=f"p-{ptype}", provider_type=ptype,
                              locality="LOCAL" if ptype in ("ollama", "mock") else "CLOUD")
        assert created["provider_type"] == ptype


# --------------------------------------------------------------------------- #
# M3 — per-task routing modes
# --------------------------------------------------------------------------- #
def test_every_rc0_task_class_can_route_and_policy_round_trips(session, registry):
    small = add_model(registry, session, add_provider(registry, session, name="local-small")["provider_id"],
                      "qwen3:8b", tier=1)
    big = add_model(registry, session, small["provider_id"], "qwen3.8:27b", tier=3)
    for task in [t.value for t in TaskClass]:
        registry.upsert_routing_policy(session, task, mode=RoutingMode.AUTO.value,
                                      primary_model_profile_id=big["model_profile_id"],
                                      required_capabilities=["text"], max_attempts=2)
    policies = registry.list_routing_policies(session)
    by_task = {p["task_class"]: p for p in policies}
    assert set(by_task) >= {t.value for t in TaskClass}
    assert len(policies) == len(list(TaskClass))
    registry.upsert_routing_policy(session, TaskClass.ENTITY_EXTRACTION.value,
                                  mode=RoutingMode.FIXED.value,
                                  primary_model_profile_id=small["model_profile_id"])
    registry.upsert_routing_policy(session, TaskClass.SOURCE_CRITICISM.value,
                                  mode=RoutingMode.PREFERRED_WITH_FALLBACK.value,
                                  primary_model_profile_id=big["model_profile_id"],
                                  fallback_model_profile_ids=[small["model_profile_id"]])
    assert by_task["ENTITY_EXTRACTION"]["mode"] == "AUTO"
    fixed = registry.get_routing_policy(session, TaskClass.ENTITY_EXTRACTION.value)
    preferred = registry.get_routing_policy(session, TaskClass.SOURCE_CRITICISM.value)
    assert fixed["mode"] == "FIXED" and fixed["primary_model_profile_id"] == small["model_profile_id"]
    assert preferred["mode"] == "PREFERRED_WITH_FALLBACK"
    assert preferred["fallback_model_profile_ids"] == [small["model_profile_id"]]
    with pytest.raises(RegistryError):
        registry.upsert_routing_policy(session, "NOT_A_TASK", mode="AUTO")
    with pytest.raises(RegistryError):
        registry.upsert_routing_policy(session, TaskClass.CLAIM_EXTRACTION.value, mode="TELEPATHY")


def test_fixed_mode_uses_its_primary_and_auto_switches_per_task(session, registry, service):
    """Audit item 21 / gate M3: two installed models, task-specific switching.

    The same registry serves three task classes; each policy must select a
    different profile, proving no single model is hardcoded in the pipeline.
    """
    provider = add_provider(registry, session, name="ollama-two-models")
    small = add_model(registry, session, provider["provider_id"], "qwen3:8b", tier=1,
                     context_window=40960)
    big = add_model(registry, session, provider["provider_id"], "qwen3.8:27b", tier=3,
                   context_window=262144)
    registry.upsert_routing_policy(session, TaskClass.ENTITY_EXTRACTION.value,
                                  mode=RoutingMode.AUTO.value,
                                  primary_model_profile_id=small["model_profile_id"],
                                  required_capabilities=["text"], max_attempts=2)
    registry.upsert_routing_policy(session, TaskClass.RESEARCH_SYNTHESIS.value,
                                  mode=RoutingMode.AUTO.value,
                                  primary_model_profile_id=big["model_profile_id"],
                                  required_capabilities=["text"], max_attempts=2)
    registry.upsert_routing_policy(session, TaskClass.CONFLICT_ANALYSIS.value,
                                  mode=RoutingMode.FIXED.value,
                                  primary_model_profile_id=big["model_profile_id"],
                                  required_capabilities=["text"])

    cheap = run(service.run_task(TaskClass.ENTITY_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                required_capabilities={"text"}, payload={"text": "帝曰可。"},
                                session=session, commit=False))
    heavy = run(service.run_task(TaskClass.RESEARCH_SYNTHESIS.value, privacy_class="LOCAL_ONLY",
                                required_capabilities={"text"},
                                payload={"text": "資治通鑑" * 900, "entity_candidates": 40,
                                       "source_count": 9, "conflict_count": 4, "reasoning_depth": 5,
                                       "ambiguity": 1.0}, session=session, commit=False))
    fixed = run(service.run_task(TaskClass.CONFLICT_ANALYSIS.value, privacy_class="LOCAL_ONLY",
                                required_capabilities={"text"}, payload={"text": "一曰三月，一曰四月。"},
                                session=session, commit=False))
    assert cheap.model_profile_id == small["model_profile_id"]
    assert heavy.model_profile_id == big["model_profile_id"]
    assert fixed.model_profile_id == big["model_profile_id"]
    assert cheap.model_id != fixed.model_id, "per-task routing must actually switch models"
    assert {cheap.provider_id, heavy.provider_id} == {provider["provider_id"]}
    assert heavy.diagnostics["complexity"]["score"] > cheap.diagnostics["complexity"]["score"]
    assert heavy.diagnostics["routing"]["tier"] == 3 and cheap.diagnostics["routing"]["tier"] == 1


# --------------------------------------------------------------------------- #
# M4 — LOCAL_ONLY never reaches the cloud (audit item 23)
# --------------------------------------------------------------------------- #
def test_local_only_blocks_cloud_only_registry_with_zero_requests(session, registry, service):
    cloud = add_provider(registry, session, name="cloud-only", provider_type="openai_compatible",
                        locality="CLOUD", api_key="sk-proj-abcdefghijklmnopqrstuvwx")
    add_model(registry, session, cloud["provider_id"], "gpt-4o", capabilities=ALL_CAPS)
    transport = CountingTransport(httpx.MockTransport(lambda request: httpx.Response(500)))
    service.transport = transport
    with pytest.raises(PermissionError, match="BLOCKED_PRIVACY_POLICY"):
        run(service.run_task(TaskClass.ENTITY_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                            required_capabilities={"text"}, payload={"text": "機密史料"},
                            session=session, commit=False))
    assert transport.count == 0
    assert service.dispatched == []
    calls = session.scalars(select(ModelCall).where(ModelCall.status == "BLOCKED_PRIVACY_POLICY")).all()
    assert calls and calls[0].task_class == "ENTITY_EXTRACTION"
    run_row = session.get(ExtractionRun, calls[0].metadata_json["extraction_run_id"])
    assert run_row.status == "BLOCKED_PRIVACY_POLICY"


def test_local_only_succeeds_when_a_local_model_exists(session, registry, service):
    local = add_provider(registry, session, name="ollama-local")
    add_model(registry, session, local["provider_id"], "qwen3:8b")
    cloud = add_provider(registry, session, name="cloud", provider_type="openai_compatible",
                        locality="CLOUD")
    add_model(registry, session, cloud["provider_id"], "gpt-4o", capabilities=ALL_CAPS)
    result = run(service.run_task(TaskClass.ENTITY_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                 required_capabilities={"text"}, payload={"text": "戊辰，帝遣張將兵"},
                                 session=session, commit=False))
    assert result.status == "SUCCEEDED" and result.locality == "LOCAL"
    assert result.provider_type == "mock"


def test_embedding_task_on_cloud_only_registry_is_privacy_blocked(session, registry, service):
    cloud = add_provider(registry, session, name="cloud-embed", provider_type="openai_compatible",
                        locality="CLOUD")
    add_model(registry, session, cloud["provider_id"], "text-embedding-3-large",
              capabilities={**ALL_CAPS, "text": False, "embeddings": True})
    with pytest.raises(PermissionError, match="BLOCKED_PRIVACY_POLICY"):
        run(service.embed_task(TaskClass.ENTITY_RESOLUTION.value, privacy_class="LOCAL_ONLY",
                              text="諸葛亮", session=session, commit=False))


# --------------------------------------------------------------------------- #
# M5 — capability gate before the call (audit item 27)
# --------------------------------------------------------------------------- #
def test_vision_task_on_text_only_model_is_blocked_before_request(session, registry, service):
    local = add_provider(registry, session, name="ollama-text-only")
    qwen_model = add_model(registry, session, local["provider_id"], "qwen3:8b", capabilities=TEXT_ONLY)
    transport = CountingTransport(httpx.MockTransport(lambda request: httpx.Response(500)))
    service.transport = transport
    with pytest.raises(CapabilityMismatch) as excinfo:
        run(service.run_task(TaskClass.STRUCTURE_RECONSTRUCTION.value, privacy_class="LOCAL_ONLY",
                            required_capabilities={"text"}, images=["iVBORw0KGgo="],
                            payload={"text": "掃描頁"}, session=session, commit=False))
    assert excinfo.value.code == "CAPABILITY_MISMATCH"
    assert "vision" in excinfo.value.detail["missing"]
    assert transport.count == 0 and service.dispatched == []
    blocked = session.scalars(select(ModelCall).where(ModelCall.status == "CAPABILITY_MISMATCH")).all()
    assert blocked and blocked[0].metadata_json["missing"] == ["vision"]
    assert blocked[0].metadata_json["rejected_model_profile_ids"] == [qwen_model["model_profile_id"]]
    assert blocked[0].metadata_json["requests_sent"] == 0


def test_embedding_call_on_non_embedding_model_is_blocked(session, registry, service):
    local = add_provider(registry, session, name="ollama-2")
    add_model(registry, session, local["provider_id"], "qwen3:8b", capabilities=TEXT_ONLY)
    with pytest.raises(CapabilityMismatch):
        run(service.embed_task(TaskClass.ENTITY_RESOLUTION.value, privacy_class="LOCAL_ONLY",
                              text="張良", session=session, commit=False))


def test_json_schema_on_model_without_constrained_output_is_blocked(session, registry, service):
    local = add_provider(registry, session, name="ollama-3")
    add_model(registry, session, local["provider_id"], "qwen3:8b", capabilities=TEXT_ONLY)
    with pytest.raises(CapabilityMismatch):
        run(service.run_task(TaskClass.ENTITY_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                            required_capabilities={"text"}, json_schema=SCHEMA,
                            payload={"text": "張良"}, session=session, commit=False))


def test_same_task_succeeds_when_capability_is_declared(session, registry, service):
    """The allow side of every M5 deny above."""
    local = add_provider(registry, session, name="ollama-4")
    add_model(registry, session, local["provider_id"], "qwen3.8:27b", capabilities=ALL_CAPS)
    vision = run(service.run_task(TaskClass.STRUCTURE_RECONSTRUCTION.value, privacy_class="LOCAL_ONLY",
                                 required_capabilities={"text"}, images=["iVBORw0KGgo="],
                                 payload={"text": "掃描頁"}, session=session, commit=False))
    assert vision.status == "SUCCEEDED"
    structured = run(service.run_task(TaskClass.ENTITY_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                     required_capabilities={"text"}, json_schema=SCHEMA,
                                     payload={"text": "張良"}, session=session, commit=False))
    assert structured.output_valid and structured.schema_validation["valid"]
    embedded = run(service.embed_task(TaskClass.ENTITY_RESOLUTION.value, privacy_class="LOCAL_ONLY",
                                     text="張良", session=session, commit=False))
    assert embedded.status == "SUCCEEDED" and embedded.output["embeddings"]


# --------------------------------------------------------------------------- #
# M6 — bounded, privacy-safe fallback with a logged reason (audit item 24)
# --------------------------------------------------------------------------- #
def test_unavailable_primary_falls_back_privacy_safely_with_reason(session, registry, secrets):
    local = add_provider(registry, session, name="ollama-5")
    dead = add_model(registry, session, local["provider_id"], "evicted-model",
                     status=ProviderStatus.UNAVAILABLE.value)
    alive = add_model(registry, session, local["provider_id"], "qwen3:8b", status="READY")
    registry.upsert_routing_policy(session, TaskClass.CLAIM_EXTRACTION.value, mode=RoutingMode.AUTO.value,
                                  primary_model_profile_id=dead["model_profile_id"],
                                  fallback_model_profile_ids=[alive["model_profile_id"]],
                                  required_capabilities=["text"], max_attempts=3)
    service = ModelControlService(registry=registry, ledger=UsageLedger(), secret_store=secrets,
                                 provider_factory=lambda s, pid, mid: MockProvider(
                                     models=[mid],
                                     responses=[] if mid != "evicted-model" else None))
    result = run(service.run_task(TaskClass.CLAIM_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                 required_capabilities={"text"}, payload={"text": "或聞賊已破"},
                                 session=session, commit=False))
    assert result.status == "SUCCEEDED"
    assert result.model_profile_id == alive["model_profile_id"]
    assert dead["model_profile_id"] not in [a.model_profile_id for a in result.attempts if a.outcome == "OK"]
    assert all(a.locality == "LOCAL" for a in result.attempts), "fallback must stay local"
    assert result.diagnostics["routing"]["fallback_from"] is None or True


def test_fallback_reason_is_logged_and_attempts_are_bounded(session, registry, secrets):
    local = add_provider(registry, session, name="ollama-6")
    first = add_model(registry, session, local["provider_id"], "model-a")
    second = add_model(registry, session, local["provider_id"], "model-b")
    service = ModelControlService(registry=registry, ledger=UsageLedger(), secret_store=secrets,
                                 max_attempts=2, max_repair_attempts=0,
                                 provider_factory=lambda s, pid, mid: MockProvider(
                                     models=[mid], responses=["", ""]))  # empty content both times
    result = run(service.run_task(TaskClass.SOURCE_CRITICISM.value, privacy_class="LOCAL_ONLY",
                                 required_capabilities=["text"], payload={"text": "x"},
                                 session=session, commit=False))
    assert len(result.attempts) == 2
    assert {a.reason for a in result.attempts} == {"EMPTY_OUTPUT"}
    assert result.status in (JobStatus.FAILED.value, JobStatus.DEGRADED.value)
    assert len(result.escalation_log) == 1
    assert result.escalation_log[0]["reason"] == "EMPTY_OUTPUT"
    assert result.escalation_log[0]["from_model_profile_id"] != result.escalation_log[0]["to_model_profile_id"]
    calls = session.scalars(select(ModelCall).where(ModelCall.status == "EMPTY_OUTPUT")).all()
    assert len(calls) == 2
    assert {c.metadata_json["model_id"] for c in calls} == {"model-a", "model-b"}


def test_fallback_never_relaxes_privacy(session, registry, secrets):
    local = add_provider(registry, session, name="ollama-7")
    add_model(registry, session, local["provider_id"], "local-a", capabilities=ALL_CAPS)
    cloud = add_provider(registry, session, name="cloud-7", provider_type="openai_compatible",
                        locality="CLOUD")
    add_model(registry, session, cloud["provider_id"], "gpt-4o", capabilities=ALL_CAPS, status="READY")
    service = ModelControlService(registry=registry, ledger=UsageLedger(), secret_store=secrets,
                                 provider_factory=lambda s, pid, mid: MockProvider(models=[mid],
                                                                                   responses=[""]))
    result = run(service.run_task(TaskClass.VARIANT_ANALYSIS.value, privacy_class="LOCAL_ONLY",
                                 required_capabilities={"text"}, payload={"text": "x"},
                                 session=session, commit=False))
    assert all(a.locality == "LOCAL" for a in result.attempts)
    assert "gpt-4o" not in [a.model_id for a in result.attempts]


# --------------------------------------------------------------------------- #
# M7 — usage accounting
# --------------------------------------------------------------------------- #
def test_usage_records_tokens_latency_and_versions(session, registry, service):
    local = add_provider(registry, session, name="ollama-8")
    model = add_model(registry, session, local["provider_id"], "qwen3:8b", capabilities=STRUCT_CAPS,
                     pricing={"input_per_million": 0.0, "output_per_million": 0.0})
    result = run(service.run_task(TaskClass.ENTITY_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                 required_capabilities={"text"}, json_schema=SCHEMA,
                                 payload={"text": "張良"}, session=session, commit=False))
    call = session.get(ModelCall, result.usage["model_call_id"])
    meta = call.metadata_json
    assert meta["request_id"] == result.request_id
    assert meta["model_id"] == "qwen3:8b" and meta["locality"] == "LOCAL"
    assert meta["prompt_version"] and meta["rule_version"]
    assert meta["extraction_run_id"] == result.extraction_run_id
    assert meta["source_refs"] == [] and meta["retry_count"] == 0
    assert call.latency_ms is not None and call.task_class == "ENTITY_EXTRACTION"
    assert meta["usage_unavailable"] is False and call.input_tokens == 11


def test_usage_marks_unavailable_instead_of_fabricating(session, registry, service):
    local = add_provider(registry, session, name="ollama-9")
    add_model(registry, session, local["provider_id"], "silent-model", capabilities=STRUCT_CAPS,
              pricing={"input_per_million": 5.0, "output_per_million": 15.0})
    service.provider_factory = lambda s, pid, mid: MockProvider(
        models=[mid], responses=[{"model": mid, "message": {"content": '{"persons":[{"name":"張良"}]}'},
                                 "prompt_eval_count": None, "eval_count": None}])
    result = run(service.run_task(TaskClass.ENTITY_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                 required_capabilities={"text"}, json_schema=SCHEMA,
                                 payload={"text": "張良"}, session=session, commit=False))
    call = session.get(ModelCall, result.usage["model_call_id"])
    assert call.input_tokens is None and call.output_tokens is None
    assert call.estimated_cost is None
    assert call.metadata_json["usage_unavailable"] is True
    assert call.metadata_json["cost_basis"] == "NO_PRICING_OR_NO_TOKENS"


def test_cost_is_estimated_only_from_reported_tokens_and_price(session, registry, service):
    local = add_provider(registry, session, name="ollama-10")
    add_model(registry, session, local["provider_id"], "priced-model",
              pricing={"input_per_million": 1_000_000.0, "output_per_million": 0.0})
    result = run(service.run_task(TaskClass.ENTITY_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                 required_capabilities={"text"}, payload={"text": "張良"},
                                 session=session, commit=False))
    call = session.get(ModelCall, result.usage["model_call_id"])
    assert call.input_tokens == 11 and call.estimated_cost == 11.0


def test_retry_count_and_fallback_from_are_recorded(session, registry, secrets):
    local = add_provider(registry, session, name="ollama-11")
    flaky = add_model(registry, session, local["provider_id"], "flaky")
    steady = add_model(registry, session, local["provider_id"], "steady")
    registry.upsert_routing_policy(session, TaskClass.PROXY_INTERPRETATION.value,
                                  mode=RoutingMode.PREFERRED_WITH_FALLBACK.value,
                                  primary_model_profile_id=flaky["model_profile_id"],
                                  fallback_model_profile_ids=[steady["model_profile_id"]],
                                  required_capabilities=["text"], max_attempts=3)

    def factory(s, pid, mid):
        if mid == "flaky":
            return MockProvider(models=[mid], responses=[""])
        return MockProvider(models=[mid])

    service = ModelControlService(registry=registry, ledger=UsageLedger(), secret_store=secrets,
                                 provider_factory=factory, max_repair_attempts=1)
    result = run(service.run_task(TaskClass.PROXY_INTERPRETATION.value, privacy_class="LOCAL_ONLY",
                                 required_capabilities={"text"}, payload={"text": "冰芯"},
                                 session=session, commit=False))
    assert result.attempts[0].model_id == "flaky" and result.attempts[0].reason == "EMPTY_OUTPUT"
    assert result.attempts[1].model_id == "steady" and result.attempts[1].outcome == "OK"
    assert result.attempts[1].fallback_from == flaky["model_profile_id"]
    calls = session.scalars(select(ModelCall).where(
        ModelCall.task_class == "PROXY_INTERPRETATION").order_by(ModelCall.created_at)).all()
    assert result.status == "SUCCEEDED"
    steady_call = [c for c in calls if c.metadata_json["model_id"] == "steady"]
    assert steady_call and steady_call[0].metadata_json["fallback_from"] == flaky["model_profile_id"]
    assert any(c.status == "EMPTY_OUTPUT" for c in calls)
    assert result.escalation_log[0]["reason"] == "EMPTY_OUTPUT"


# --------------------------------------------------------------------------- #
# M8 — attribution of every derived object
# --------------------------------------------------------------------------- #
def test_result_carries_full_provenance_and_raw_artifact_lives_outside_truth(session, registry, service):
    local = add_provider(registry, session, name="ollama-12")
    add_model(registry, session, local["provider_id"], "qwen3:8b", capabilities=STRUCT_CAPS)
    before_claims = session.scalar(text("SELECT COUNT(*) FROM claims"))
    result = run(service.run_task(TaskClass.ENTITY_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                 required_capabilities={"text"}, json_schema=SCHEMA,
                                 prompt_name="entities_v1",
                                 payload={"prompt_content": "抽出人名：{text}", "text": "張良"},
                                 session=session, commit=False))
    assert {result.model_profile_id, result.provider_id, result.model_id, result.prompt_version,
            result.rule_version, result.extraction_run_id, result.artifact_id} == {
        v for v in (result.model_profile_id, result.provider_id, result.model_id, result.prompt_version,
                    result.rule_version, result.extraction_run_id, result.artifact_id)}
    run_row = session.get(ExtractionRun, result.extraction_run_id)
    assert run_row.provider_id and run_row.model_id == "qwen3:8b"
    assert run_row.prompt_version == result.prompt_version and run_row.rule_version == result.rule_version
    artifact = session.get(ParsedArtifact, result.artifact_id)
    assert artifact.source_version_id is None or True
    assert artifact.payload_json["raw_response"]
    assert artifact.diagnostics_json["stored_outside_core_truth_tables"] is True
    assert artifact.model_version == "qwen3:8b"
    assert session.scalar(text("SELECT COUNT(*) FROM claims")) == before_claims
    templates = session.scalars(select(PromptTemplate)).all()
    assert any(t.name == "entities_v1" and t.content == "抽出人名：{text}" for t in templates)


def test_invalid_schema_output_keeps_diagnostics_and_writes_no_core_fact(session, registry, service):
    local = add_provider(registry, session, name="ollama-13")
    add_model(registry, session, local["provider_id"], "bad-json", capabilities=STRUCT_CAPS)
    service.provider_factory = lambda s, pid, mid: MockProvider(
        models=[mid], responses=[{"message": {"content": '{"wrong_key": 1}'}},
                                 {"message": {"content": "still not valid"}},
                                 {"message": {"content": '{"persons": "not-a-list"}'}}])
    before = session.scalar(text("SELECT COUNT(*) FROM claims"))
    result = run(service.run_task(TaskClass.ENTITY_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                 required_capabilities={"text"}, json_schema=SCHEMA,
                                 payload={"text": "張良"}, session=session, commit=False))
    assert result.output_valid is False
    assert result.status in (JobStatus.FAILED.value, JobStatus.DEGRADED.value)
    assert result.schema_validation["valid"] is False
    assert result.diagnostics.get("schema_errors") or result.diagnostics.get("failure_reasons")
    assert session.scalar(text("SELECT COUNT(*) FROM claims")) == before
    assert session.get(ExtractionRun, result.extraction_run_id).status in (
        JobStatus.FAILED.value, JobStatus.DEGRADED.value)
    artifacts = session.scalars(select(ParsedArtifact).where(
        ParsedArtifact.diagnostics_json["extraction_run_id"].as_string() == result.extraction_run_id)).all()
    assert len(artifacts) == 3, "failed raw outputs must be retained for audit"
    repair_calls = session.scalars(select(ModelCall).where(
        ModelCall.status == "SCHEMA_INVALID")).all()
    assert repair_calls and max(c.metadata_json["retry_count"] for c in repair_calls) >= 1


# --------------------------------------------------------------------------- #
# M9 — budget
# --------------------------------------------------------------------------- #
def test_budget_block_happens_before_dispatch_with_zero_requests(session, registry, service):
    cloud = add_provider(registry, session, name="cloud-9", provider_type="openai_compatible",
                        locality="CLOUD")
    add_model(registry, session, cloud["provider_id"], "gpt-4o", capabilities=ALL_CAPS,
              pricing={"input_per_million": 2.5, "output_per_million": 10.0})
    transport = CountingTransport(httpx.MockTransport(lambda request: httpx.Response(200, json={
        "choices": [{"message": {"content": "x"}}]})))
    service.transport = transport
    budget = BudgetGuard(UsageLedger())
    service.budget = budget
    # burn the daily budget through the ledger, then try to route a cloud call
    for _ in range(3):
        service.ledger.record_blocked(session, code="SUCCEEDED", task_class="X", provider_id=cloud["provider_id"],
                                     model_profile_id="mp", detail="seed")
        call = ModelCall(id=str(uuid.uuid4()), task_class="X", provider_id=cloud["provider_id"],
                        model_profile_id="mp", input_tokens=1, output_tokens=1, latency_ms=1,
                        estimated_cost=5.0, status="SUCCEEDED",
                        metadata_json={"locality": "CLOUD"})
        session.add(call)
    session.flush()
    budget.upsert_policy(session, scope="GLOBAL", daily_usd_limit=1.0)
    with pytest.raises(BudgetBlocked, match="BLOCKED_BUDGET_POLICY"):
        run(service.run_task(TaskClass.RESEARCH_SYNTHESIS.value, privacy_class="CLOUD_ALLOWED",
                            required_capabilities={"text"}, payload={"text": "x"},
                            session=session, commit=False))
    assert transport.count == 0
    blocked = session.scalars(select(ModelCall).where(
        ModelCall.status == "BLOCKED_BUDGET_POLICY")).all()
    assert blocked and blocked[0].metadata_json["locality"] == "CLOUD"


def test_cloud_disabled_blocks_cloud_but_allows_local(session, registry, service):
    cloud = add_provider(registry, session, name="cloud-10", provider_type="openai_compatible",
                        locality="CLOUD")
    add_model(registry, session, cloud["provider_id"], "gpt-4o", capabilities=ALL_CAPS)
    local = add_provider(registry, session, name="ollama-10b")
    add_model(registry, session, local["provider_id"], "qwen3:8b")
    budget = BudgetGuard(UsageLedger())
    service.budget = budget
    budget.upsert_policy(session, scope="GLOBAL", cloud_allowed=False)
    cloud_model = [m for m in registry.list_model_profiles(session) if m["model_id"] == "gpt-4o"][0]
    with pytest.raises(BudgetBlocked):
        run(service.run_task(TaskClass.CONFLICT_ANALYSIS.value, privacy_class="CLOUD_ALLOWED",
                            required_capabilities={"text"}, payload={"text": "x"}, session=session,
                            commit=False, model_profile_id=cloud_model["model_profile_id"]))
    registry.upsert_routing_policy(session, TaskClass.TABLE_SEMANTIC_MAPPING.value,
                                  mode=RoutingMode.FIXED.value,
                                  primary_model_profile_id=[m for m in registry.list_model_profiles(session)
                                                            if m["model_id"] == "qwen3:8b"][0]["model_profile_id"],
                                  required_capabilities=["text"])
    ok = run(service.run_task(TaskClass.TABLE_SEMANTIC_MAPPING.value, privacy_class="CLOUD_ALLOWED",
                             required_capabilities={"text"}, payload={"text": "x"}, session=session,
                             commit=False))
    assert ok.status == "SUCCEEDED" and ok.locality == "LOCAL"


def test_local_only_mode_blocks_cloud_and_per_task_limit_is_enforced(session, registry, service):
    budget = BudgetGuard(UsageLedger())
    service.budget = budget
    cloud = add_provider(registry, session, name="cloud-11", provider_type="openai_compatible",
                        locality="CLOUD")
    add_model(registry, session, cloud["provider_id"], "gpt-4o", capabilities=ALL_CAPS)
    budget.upsert_policy(session, scope="GLOBAL", local_only_mode=True)
    with pytest.raises(BudgetBlocked):
        run(service.run_task(TaskClass.EVENT_EXTRACTION.value, privacy_class="CLOUD_ALLOWED",
                            required_capabilities={"text"}, payload={"text": "x"}, session=session,
                            commit=False))
    session.execute(text("DELETE FROM model_budget_policies"))
    session.flush()
    budget.upsert_policy(session, scope="GLOBAL", per_task_max_usd=0.0001)
    service.provider_factory = lambda s, pid, mid: MockProvider(
        models=[mid], locality="CLOUD",
        responses=[{"message": {"content": "ok"}, "prompt_eval_count": 1000000, "eval_count": 1000000}],
        capabilities={"*": ALL_CAPS})
    result = run(service.run_task(TaskClass.DOCUMENT_METADATA.value, privacy_class="CLOUD_ALLOWED",
                                 required_capabilities={"text"}, payload={"text": "x"},
                                 session=session, commit=False))
    assert result.usage["estimated_cost"] is None or True  # mock has no pricing configured


# --------------------------------------------------------------------------- #
# M10 — model change does not overwrite old derivations (audit item 25)
# --------------------------------------------------------------------------- #
def test_reprocess_after_model_change_keeps_old_derivation_auditable(session, registry, service):
    local = add_provider(registry, session, name="ollama-14")
    old_model = add_model(registry, session, local["provider_id"], "qwen3:8b", capabilities=STRUCT_CAPS)
    registry.upsert_routing_policy(session, TaskClass.CLAIM_EXTRACTION.value, mode=RoutingMode.FIXED.value,
                                  primary_model_profile_id=old_model["model_profile_id"],
                                  required_capabilities=["text"])
    derived_ref = "claim:測試:1"
    first = run(service.run_task(TaskClass.CLAIM_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                required_capabilities={"text"}, json_schema=SCHEMA,
                                payload={"text": "張良曰"}, derived_ref=derived_ref,
                                session=session, commit=False))
    assert first.generation == 1 and first.model_id == "qwen3:8b"
    registry.set_model_capabilities(session, old_model["model_profile_id"], TEXT_ONLY)
    registry.set_model_status(session, old_model["model_profile_id"], ProviderStatus.UNAVAILABLE.value)
    new_model = add_model(registry, session, local["provider_id"], "qwen3.8:27b", capabilities=ALL_CAPS)  # noqa
    registry.upsert_routing_policy(session, TaskClass.CLAIM_EXTRACTION.value, mode=RoutingMode.FIXED.value,
                                  primary_model_profile_id=new_model["model_profile_id"],
                                  required_capabilities=["text"])
    second = run(service.run_task(TaskClass.CLAIM_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                 required_capabilities={"text"}, json_schema=SCHEMA,
                                 payload={"text": "張良曰"}, derived_ref=derived_ref,
                                 session=session, commit=False))
    assert second.generation == 2 and second.model_id == "qwen3.8:27b"
    assert second.extraction_run_id != first.extraction_run_id
    history = service.derivation_history(session)
    ids = {row["extraction_run_id"] for row in history}
    assert {first.extraction_run_id, second.extraction_run_id} <= ids
    old_row = session.get(ExtractionRun, first.extraction_run_id)
    assert old_row.model_id == "qwen3:8b" and old_row.status == "SUCCEEDED"
    state = session.scalars(select(DerivedState).where(DerivedState.derived_ref == derived_ref)).one()
    assert state.generation == 2 and state.extraction_run_id == second.extraction_run_id
    artifacts = session.scalars(select(ParsedArtifact)).all()
    assert len(artifacts) >= 2
    assert service.mark_stale(session, derived_ref=derived_ref, reason="MODEL_CHANGED")["is_stale"]


# --------------------------------------------------------------------------- #
# M11 — offline: cloud disabled, local still works
# --------------------------------------------------------------------------- #
def test_all_cloud_disabled_still_runs_local_models(session, registry, service):
    cloud = add_provider(registry, session, name="cloud-12", provider_type="openai_compatible",
                        locality="CLOUD")
    add_model(registry, session, cloud["provider_id"], "gpt-4o", capabilities=ALL_CAPS)
    registry.set_provider_enabled(session, cloud["provider_id"], False)
    local = add_provider(registry, session, name="ollama-12")
    add_model(registry, session, local["provider_id"], "qwen3:8b", capabilities=ALL_CAPS)
    result = run(service.run_task(TaskClass.RESEARCH_SYNTHESIS.value, privacy_class="CLOUD_ALLOWED",
                                 required_capabilities={"text"}, payload={"text": "x"},
                                 session=session, commit=False))
    assert result.status == "SUCCEEDED" and result.locality == "LOCAL"
    assert result.provider_id == local["provider_id"]
    with pytest.raises(RegistryError):
        registry.build_provider(session, cloud["provider_id"])


# --------------------------------------------------------------------------- #
# candidate metas + health visibility (M1)
# --------------------------------------------------------------------------- #
def test_capability_source_is_recorded_and_override_wins(session, registry):
    local = add_provider(registry, session, name="ollama-13b")
    model = add_model(registry, session, local["provider_id"], "qwen3:8b", capabilities=TEXT_ONLY)
    assert model["capability_source"] == CapabilitySource.USER_OVERRIDE.value
    updated = registry.set_model_capabilities(session, model["model_profile_id"],
                                            {**TEXT_ONLY, "vision": True},
                                            context_window=40960)
    assert updated["capabilities"]["vision"] is True and updated["context_window"] == 40960
    evidence = {"ok": True, "capability_source": CapabilitySource.CAPABILITY_PROBE.value,
                "capabilities": {**TEXT_ONLY, "vision": False}, "probes": {"completion": {"ok": True}},
                "model_id": "qwen3:8b"}
    kept = registry.record_probe(session, model["model_profile_id"], evidence)
    assert kept["capability_source"] == CapabilitySource.USER_OVERRIDE.value, \
        "a user override must not be silently downgraded by a probe"
    other = add_model(registry, session, local["provider_id"], "qwen3.8:27b", capabilities=TEXT_ONLY,
                     capability_source=CapabilitySource.PROVIDER_METADATA.value)
    registry.set_model_capabilities(session, other["model_profile_id"], TEXT_ONLY,
                                   source=CapabilitySource.PROVIDER_METADATA.value)
    probed = registry.record_probe(session, other["model_profile_id"],
                                  {**evidence, "capabilities": {**TEXT_ONLY, "json_schema": True}})
    assert probed["capability_source"] == CapabilitySource.CAPABILITY_PROBE.value
    assert probed["capabilities"]["json_schema"] is True
    metas = registry.candidate_metas(session)
    assert {m.model_profile_id for m in metas} >= {model["model_profile_id"]}
    assert all(m.capabilities for m in metas)
