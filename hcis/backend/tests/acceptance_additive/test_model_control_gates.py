"""Acceptance gates M0-M12 for the Model Control Center (docs/23), one test per gate.

Additive only: the locked acceptance suite keeps its own authority. Each gate test
asserts the required behaviour AND the near-miss that must not be allowed.
"""
from __future__ import annotations

import asyncio
import json
import re
import uuid
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select, text

from hcis.core.enums import JobStatus, PrivacyClass, RoutingMode
from hcis.core.enums_ext import CapabilitySource, ProviderStatus, RC0_TASK_CLASSES, TaskClass
from hcis.domain.models import Claim, Entity, Evidence, ModelCall, Observation
from hcis.domain.models_ext import DerivedState, ExtractionRun, ParsedArtifact
from hcis.model_control.contracts import ModelCapabilities
from hcis.model_control.providers import (CountingTransport, MockProvider, capabilities_to_dict,
                                           provider_types)
from hcis.model_control.registry import ModelRegistry, RegistryError, PlaintextSecretRejected
from hcis.model_control.router import ModelRouter, RouteCandidate
from hcis.model_control.secrets import InMemorySecretStore
from hcis.model_control.service import (CapabilityMismatch, ModelControlService, NoEligibleModel,
                                        PrivacyBlocked)
from hcis.model_control.usage import BudgetBlocked, BudgetGuard, UsageLedger

BACKEND = Path(__file__).resolve().parents[2]
CAPS_ALL = capabilities_to_dict(ModelCapabilities(
    text=True, vision=True, structured_output=True, json_schema=True, tools=True,
    embeddings=True, reasoning=True))
TEXT_ONLY = {**CAPS_ALL, "vision": False, "structured_output": False, "json_schema": False,
             "tools": False, "embeddings": False, "reasoning": False}
SCHEMA = {"type": "object", "properties": {"persons": {"type": "array", "items": {"type": "object",
          "properties": {"name": {"type": "string"}}, "required": ["name"]}}}, "required": ["persons"]}


@pytest.fixture
def ctx(session):
    secrets = InMemorySecretStore()
    registry = ModelRegistry(secret_store=secrets)
    ledger = UsageLedger()
    service = ModelControlService(registry=registry, ledger=ledger, budget=BudgetGuard(ledger),
                                 secret_store=secrets)
    return {"session": session, "registry": registry, "service": service,
            "ledger": ledger, "secrets": secrets, "budget": service.budget}


def local_model(ctx, name="ollama", model_id="qwen3:8b", *, caps=None, status="READY", tier=1,
                pricing=None, enabled=True):
    registry = ctx["registry"]
    session = ctx["session"]
    existing = [p for p in registry.list_providers(session) if p["name"] == name]
    provider = existing[0] if existing else registry.create_provider(
        session, name=name, provider_type="mock", base_url=f"mock://{name}", locality="LOCAL")
    profile = registry.register_manual_model(session, provider["provider_id"], model_id,
                                            capabilities=caps or {"text": True, "structured_output": True,
                                                                  "json_schema": True},
                                            tier=tier)
    registry.set_model_status(session, profile["model_profile_id"], status)
    if pricing:
        registry.set_model_pricing(session, profile["model_profile_id"], pricing)
    if not enabled:
        registry.set_model_enabled(session, profile["model_profile_id"], False)
    return profile


def cloud_model(ctx, name="cloud", model_id="gpt-4o", *, caps=None, pricing=None):
    registry = ctx["registry"]
    session = ctx["session"]
    provider = registry.create_provider(session, name=name, provider_type="openai_compatible",
                                       base_url="https://127.0.0.1:9/v1", locality="CLOUD",
                                       secret="sk-acceptance-abcdefghijklmnop")
    profile = registry.register_manual_model(session, provider["provider_id"], model_id,
                                            capabilities=caps or CAPS_ALL)
    registry.set_model_status(session, profile["model_profile_id"], "READY")
    if pricing:
        registry.set_model_pricing(session, profile["model_profile_id"], pricing)
    return {**profile, "provider_id": provider["provider_id"]}


def run(coro):
    return asyncio.run(coro)


# --------------------------------------------------------------------------- #
# M0 Provider management
# --------------------------------------------------------------------------- #
def test_M0_provider_add_edit_disable_and_secret_stays_out_of_columns(ctx):
    registry, session = ctx["registry"], ctx["session"]
    created = registry.create_provider(session, name="M0 cloud", provider_type="openai_compatible",
                                       base_url="https://api.example.invalid/v1", locality="CLOUD",
                                       secret="sk-M0supersecret123456789")
    assert created["secret_configured"] and created["secret_ref"].startswith("memory://")
    edited = registry.update_provider(session, created["provider_id"], timeout_ms=45000,
                                     max_concurrency=3, rate_limit={"rpm": 60},
                                     config_json={"custom": True})
    assert edited["timeout_ms"] == 45000 and edited["max_concurrency"] == 3
    assert edited["rate_limit"]["rpm"] == 60 and edited["config_json"]["custom"] is True
    disabled = registry.set_provider_enabled(session, created["provider_id"], False)
    assert disabled["enabled"] is False
    with pytest.raises(PlaintextSecretRejected):
        registry.create_provider(session, name="M0 leak", provider_type="openai_compatible",
                                 locality="CLOUD", secret_ref="sk-M0supersecret123456789")
    all_values = []
    for table in ("provider_profiles", "model_profiles", "task_routing_policies", "model_calls",
                  "parsed_artifacts", "extraction_runs", "hcis_meta"):
        for row in session.execute(text(f"SELECT * FROM {table}")).mappings().all():
            all_values.extend(str(v) for v in row.values())
    assert "sk-M0supersecret123456789" not in " ".join(all_values)
    assert ctx["secrets"].get(created["secret_ref"]) == "sk-M0supersecret123456789"
    assert registry.list_providers(session)  # add/edit/disable never destroys the others


# --------------------------------------------------------------------------- #
# M1 Ollama (structure verified offline; live discovery has its own suite)
# --------------------------------------------------------------------------- #
def test_M1_discovery_shape_and_selection_without_a_server(ctx):
    registry, session = ctx["registry"], ctx["session"]
    transport = CountingTransport(httpx.MockTransport(lambda request: httpx.Response(
        200, json={"models": [{"name": "a:latest", "model": "a:latest",
                               "modified_at": "2026-01-01T00:00:00Z", "size": 1_000_000_000,
                               "details": {"parameter_size": "8B", "quantization_level": "Q4_K_M",
                                           "context_length": 40960},
                               "capabilities": ["completion", "tools", "thinking"]},
                              {"name": "b:latest", "model": "b:latest",
                               "modified_at": "2026-01-02T00:00:00Z", "size": 2_000_000_000,
                               "details": {"parameter_size": "27B", "quantization_level": "Q4_K_S",
                                           "context_length": 262144},
                               "capabilities": ["completion", "vision", "embedding"]}]})))
    provider = registry.create_provider(session, name="M1 ollama", provider_type="ollama",
                                       base_url="http://127.0.0.1:11434", locality="LOCAL")
    discovery = run(registry.discover(session, provider["provider_id"], transport=transport))
    assert discovery["status"] == "READY" and discovery["count"] == 2
    rows = registry.list_model_profiles(session, provider_id=provider["provider_id"])
    by_id = {r["model_id"]: r for r in rows}
    assert by_id["a:latest"]["parameter_size"] == "8B"
    assert by_id["a:latest"]["quantization"] == "Q4_K_M"
    assert by_id["a:latest"]["context_window"] == 40960
    assert by_id["a:latest"]["modified_at"] == "2026-01-01T00:00:00Z"
    assert by_id["a:latest"]["size_bytes"] == 1_000_000_000
    assert by_id["b:latest"]["capabilities"]["vision"] is True
    assert by_id["b:latest"]["capabilities"]["embeddings"] is True
    assert by_id["a:latest"]["capabilities"]["reasoning"] is True
    assert all(r["capability_source"] == CapabilitySource.PROVIDER_METADATA.value for r in rows)
    assert all(r["discovery"] == "auto" for r in rows)
    # user selects among them
    registry.set_model_enabled(session, by_id["a:latest"]["model_profile_id"], False)
    routable = ctx["service"].registry.candidate_metas(session)
    assert by_id["b:latest"]["model_profile_id"] in {m.model_profile_id for m in routable}
    assert by_id["a:latest"]["model_profile_id"] not in {m.model_profile_id for m in routable}
    health = run(registry.check_provider_health(session, provider["provider_id"], transport=transport))
    assert health["status"] == "READY" and health["latency_ms"] is not None


# --------------------------------------------------------------------------- #
# M2 OpenAI-compatible (live socket proof lives in the stub suite)
# --------------------------------------------------------------------------- #
def test_M2_base_url_secret_ref_and_manual_id_are_all_supported(ctx):
    registry, session = ctx["registry"], ctx["session"]
    provider = registry.create_provider(session, name="M2 api", provider_type="openai_compatible",
                                       base_url="https://gw.example.invalid/v1", locality="CLOUD",
                                       secret="sk-M2abcdefghijklmnop")
    manual = registry.register_manual_model(session, provider["provider_id"], "hand-added-model",
                                           capabilities={"text": True}, context_window=7000)
    assert manual["discovery"] == "manual"
    assert manual["capability_source"] == CapabilitySource.USER_OVERRIDE.value
    assert provider["secret_ref"] and "sk-M2abcdefghijklmnop" not in json.dumps(provider)
    rebuilt = registry.build_provider(session, provider["provider_id"], secret_store=ctx["secrets"])
    assert rebuilt.base_url.endswith("/v1")
    assert rebuilt.auth_headers()["Authorization"] == "Bearer sk-M2abcdefghijklmnop"
    counted = CountingTransport(httpx.MockTransport(lambda request: httpx.Response(
        404, json={"error": "no listing"})))
    probe = registry.build_provider(session, provider["provider_id"], secret_store=ctx["secrets"],
                                    transport=counted)
    with pytest.raises(Exception) as excinfo:
        run(probe.list_models())
    assert excinfo.value.code == "DISCOVERY_UNSUPPORTED"
    assert counted.count == 2  # /models then /v1/models, both 404 -> manual path


# --------------------------------------------------------------------------- #
# M3 Per-task routing
# --------------------------------------------------------------------------- #
def test_M3_three_modes_and_different_models_per_task(ctx):
    registry, service, session = ctx["registry"], ctx["service"], ctx["session"]
    a = local_model(ctx, "M3", "model-a", tier=1)
    b = local_model(ctx, "M3", "model-b", tier=3)
    registry.upsert_routing_policy(session, TaskClass.ENTITY_EXTRACTION.value, mode=RoutingMode.FIXED.value,
                                  primary_model_profile_id=a["model_profile_id"],
                                  required_capabilities=["text"])
    registry.upsert_routing_policy(session, TaskClass.SOURCE_CRITICISM.value,
                                  mode=RoutingMode.PREFERRED_WITH_FALLBACK.value,
                                  primary_model_profile_id=b["model_profile_id"],
                                  fallback_model_profile_ids=[a["model_profile_id"]],
                                  required_capabilities=["text"])
    registry.upsert_routing_policy(session, TaskClass.RESEARCH_SYNTHESIS.value, mode=RoutingMode.AUTO.value,
                                  required_capabilities=["text"])
    fixed = run(service.run_task(TaskClass.ENTITY_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                required_capabilities={"text"}, payload={"text": "x"},
                                session=session, commit=False))
    preferred = run(service.run_task(TaskClass.SOURCE_CRITICISM.value, privacy_class="LOCAL_ONLY",
                                    required_capabilities={"text"}, payload={"text": "x"},
                                    session=session, commit=False))
    auto_low = run(service.run_task(TaskClass.RESEARCH_SYNTHESIS.value, privacy_class="LOCAL_ONLY",
                                   required_capabilities={"text"}, payload={"text": "帝曰可。"},
                                   session=session, commit=False))
    auto_high = run(service.run_task(TaskClass.RESEARCH_SYNTHESIS.value, privacy_class="LOCAL_ONLY",
                                    required_capabilities={"text"},
                                    payload={"text": "資治通鑑" * 500, "entity_candidates": 30,
                                           "source_count": 8, "conflict_count": 4,
                                           "reasoning_depth": 5, "ambiguity": 1.0},
                                    session=session, commit=False))
    assert fixed.model_id == "model-a"
    assert preferred.model_id == "model-b"
    assert auto_low.model_id == "model-a"
    assert auto_high.model_id == "model-b"
    assert len({fixed.model_profile_id, auto_high.model_profile_id}) == 2
    # every RC0 task class is represented even when unconfigured, and the reserved
    # FUTURE_* hooks are routable but never seeded
    policies = registry.list_routing_policies(session)
    assert len(policies) == len(RC0_TASK_CLASSES)
    assert {p["task_class"] for p in policies} == {str(t.value) for t in RC0_TASK_CLASSES}
    assert all(p.get("seeded_default") or p["mode"] for p in policies)
    future = registry.upsert_routing_policy(session, TaskClass.FUTURE_CAUSAL_REASONING.value,
                                           mode=RoutingMode.AUTO.value,
                                           required_capabilities=["text"])
    assert future["task_class"] == "FUTURE_CAUSAL_REASONING"
    assert len(registry.list_routing_policies(session)) == len(RC0_TASK_CLASSES) + 1


# --------------------------------------------------------------------------- #
# M4 Privacy
# --------------------------------------------------------------------------- #
def test_M4_local_only_attempt_produces_blocked_privacy_policy(ctx):
    cloud = cloud_model(ctx, "M4 cloud", pricing={"input_per_million": 1.0, "output_per_million": 1.0})
    transport = CountingTransport(httpx.MockTransport(lambda request: httpx.Response(500)))
    ctx["service"].transport = transport
    with pytest.raises(PrivacyBlocked) as excinfo:
        run(ctx["service"].run_task(TaskClass.CLAIM_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                   required_capabilities={"text"}, payload={"text": "機密"},
                                   session=session_of(ctx), commit=False))
    assert excinfo.value.code == "BLOCKED_PRIVACY_POLICY"
    assert transport.count == 0 and ctx["service"].dispatched == []
    row = session_of(ctx).scalars(select(ModelCall).where(
        ModelCall.status == "BLOCKED_PRIVACY_POLICY")).all()
    assert row and row[0].metadata_json["rejected_model_profile_ids"]
    run_row = session_of(ctx).get(ExtractionRun, row[0].metadata_json["extraction_run_id"])
    assert run_row.status == "BLOCKED_PRIVACY_POLICY"
    # allow side: same source class with a local model present routes without a block
    local_model(ctx, "M4 local")
    ok = run(ctx["service"].run_task(TaskClass.CLAIM_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                    required_capabilities={"text"}, payload={"text": "機密"},
                                    session=session_of(ctx), commit=False))
    assert ok.status == "SUCCEEDED" and ok.locality == "LOCAL"
    # and the locked router keeps the same rule
    with pytest.raises(PermissionError, match="BLOCKED_PRIVACY_POLICY"):
        ModelRouter().route(source_privacy="LOCAL_ONLY", required_capabilities={"text"},
                           candidates=[RouteCandidate(cloud["model_profile_id"], "CLOUD", CAPS_ALL,
                                                     True, 100, 0)])


def session_of(ctx):
    return ctx["session"]


def test_M4_cloud_rerank_and_ocr_capabilities_are_privacy_gated_too(ctx):
    """docs/20 §7 forbids cloud LLM *and* cloud embedding/OCR/rerank for LOCAL_ONLY.

    Rerank/OCR are not fields of the locked ``ModelCapabilities`` dataclass, so they
    travel as extra boolean keys inside ``ModelProfile.capabilities_json`` and are
    checked by exactly the same shared path — no second, weaker rule.
    """
    registry, service, session = ctx["registry"], ctx["service"], ctx["session"]
    cloud = cloud_model(ctx, "M4c cloud", model_id="cloud-reranker",
                       caps={**CAPS_ALL, "rerank": True})
    transport = CountingTransport(httpx.MockTransport(lambda request: httpx.Response(500)))
    service.transport = transport
    with pytest.raises(PrivacyBlocked):
        run(service.run_task(TaskClass.ENTITY_RESOLUTION.value, privacy_class="LOCAL_ONLY",
                            required_capabilities={"text", "rerank"},
                            payload={"text": "候選排序"}, session=session, commit=False))
    assert transport.count == 0 and service.dispatched == []
    # allow side: a local profile declaring rerank serves the same request
    local = local_model(ctx, "M4c local", "local-reranker",
                        caps={"text": True, "rerank": True})
    assert local["capabilities"]["rerank"] is True
    ok = run(service.run_task(TaskClass.ENTITY_RESOLUTION.value, privacy_class="LOCAL_ONLY",
                             required_capabilities={"text", "rerank"},
                             payload={"text": "候選排序"}, session=session, commit=False))
    assert ok.status == "SUCCEEDED" and ok.locality == "LOCAL"
    # and a local model without rerank dies at the capability gate, not the privacy one
    text_only = local_model(ctx, "M4c local2", "no-rerank", caps={"text": True})
    with pytest.raises(CapabilityMismatch):
        run(service.run_task(TaskClass.ENTITY_RESOLUTION.value, privacy_class="LOCAL_ONLY",
                            required_capabilities={"text", "rerank"},
                            payload={"text": "候選排序"}, session=session, commit=False,
                            model_profile_id=text_only["model_profile_id"]))
    assert transport.count == 0


def test_M4_streaming_and_batch_flags_are_recorded_not_invented(ctx):
    """Gate M4: a flag nobody declared may not be defaulted on.

    Nothing in this build streams (no provider class implements it), so a profile
    that never declared ``streaming`` must report False and a task that requires it
    must die at the capability gate — an inherited True would advertise a transport
    that does not exist. A declared flag is still recorded verbatim.
    """
    registry, session = ctx["registry"], ctx["session"]
    profile = local_model(ctx, "M4d", "flagged-model")
    row = registry.get_model_profile(session, profile["model_profile_id"])
    assert set(row["capabilities"]) >= {"text", "vision", "structured_output", "json_schema",
                                       "tools", "embeddings", "reasoning", "rerank", "streaming",
                                       "batch"}
    declared = {"text": True, "streaming": True}
    stated = local_model(ctx, "M4d", "declared-streaming", caps=declared)
    stated_row = registry.get_model_profile(session, stated["model_profile_id"])
    assert stated_row["capabilities"]["streaming"] is True, stated_row["capabilities"]
    assert stated_row["capabilities"]["rerank"] is False and \
        stated_row["capabilities"]["batch"] is False, stated_row["capabilities"]
    # unstated flags are not inherited from `text`
    assert row["capabilities"]["streaming"] is False, row["capabilities"]
    meta = {m.model_profile_id: m for m in registry.candidate_metas(session)}
    assert meta[profile["model_profile_id"]].capabilities["streaming"] is False
    assert meta[stated["model_profile_id"]].capabilities["streaming"] is True
    # and the gate really refuses the task rather than running it unstreamed
    with pytest.raises(CapabilityMismatch):
        run(ctx["service"].run_task(TaskClass.RESEARCH_SYNTHESIS.value, privacy_class="LOCAL_ONLY",
                                    required_capabilities={"text", "streaming"},
                                    payload={"text": "論崇禎之亡"}, session=session, commit=False,
                                    model_profile_id=profile["model_profile_id"]))


# --------------------------------------------------------------------------- #
# M5 Capability
# --------------------------------------------------------------------------- #
def test_M5_capability_is_checked_before_the_call(ctx):
    registry, service, session = ctx["registry"], ctx["service"], ctx["session"]
    text_only = local_model(ctx, "M5", "text-only", caps=TEXT_ONLY)
    vision = local_model(ctx, "M5", "vision-model", caps={**CAPS_ALL})
    registry.upsert_routing_policy(session, TaskClass.STRUCTURE_RECONSTRUCTION.value,
                                  mode=RoutingMode.FIXED.value,
                                  primary_model_profile_id=text_only["model_profile_id"],
                                  required_capabilities=["text"])
    transport = CountingTransport(httpx.MockTransport(lambda request: httpx.Response(200, json={})))
    service.transport = transport
    with pytest.raises(CapabilityMismatch):
        run(service.run_task(TaskClass.STRUCTURE_RECONSTRUCTION.value, privacy_class="LOCAL_ONLY",
                            required_capabilities={"text"}, images=["ZglCg=="],
                            payload={"text": "掃描頁"}, session=session, commit=False,
                            model_profile_id=text_only["model_profile_id"]))
    assert transport.count == 0 and service.dispatched == []
    blocked = session.scalars(select(ModelCall).where(
        ModelCall.status == "CAPABILITY_MISMATCH")).all()
    assert blocked and blocked[0].metadata_json["missing"] == ["vision"]
    # allow side: the vision-capable model serves the same task
    allowed = run(service.run_task(TaskClass.STRUCTURE_RECONSTRUCTION.value, privacy_class="LOCAL_ONLY",
                                  required_capabilities={"text"}, images=["ZglCg=="],
                                  payload={"text": "掃描頁"}, session=session, commit=False,
                                  model_profile_id=vision["model_profile_id"]))
    assert allowed.status == "SUCCEEDED"
    # embeddings on a non-embedding model, json_schema on a model without it
    with pytest.raises(CapabilityMismatch):
        run(service.embed_task(TaskClass.ENTITY_RESOLUTION.value, privacy_class="LOCAL_ONLY",
                              text="張良", session=session, commit=False,
                              model_profile_id=text_only["model_profile_id"]))
    with pytest.raises(CapabilityMismatch):
        run(service.run_task(TaskClass.TABLE_SEMANTIC_MAPPING.value, privacy_class="LOCAL_ONLY",
                            required_capabilities={"text"}, json_schema=SCHEMA,
                            payload={"text": "戶口表"}, session=session, commit=False,
                            model_profile_id=text_only["model_profile_id"]))
    assert transport.count <= 1, "no blocked attempt may open a connection"


# --------------------------------------------------------------------------- #
# M6 Fallback
# --------------------------------------------------------------------------- #
def test_M6_fallback_is_bounded_privacy_safe_and_logged(ctx):
    registry, session = ctx["registry"], ctx["session"]
    flaky = local_model(ctx, "M6", "flaky-primary", status="UNAVAILABLE")
    good = local_model(ctx, "M6", "healthy-fallback", status="READY")
    cloud = cloud_model(ctx, "M6 cloud")
    registry.upsert_routing_policy(session, TaskClass.EVENT_EXTRACTION.value,
                                  mode=RoutingMode.PREFERRED_WITH_FALLBACK.value,
                                  primary_model_profile_id=flaky["model_profile_id"],
                                  fallback_model_profile_ids=[good["model_profile_id"]],
                                  required_capabilities=["text"], max_attempts=2)
    service = ModelControlService(registry=registry, secret_store=ctx["secrets"], max_attempts=2,
                                 provider_factory=lambda s, pid, mid: MockProvider(models=[mid],
                                                                                   responses=[""]
                                                                                   if mid == "healthy-fallback"
                                                                                   else [""]))
    result = run(service.run_task(TaskClass.EVENT_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                 required_capabilities={"text"}, payload={"text": "事件"},
                                 session=session, commit=False))
    assert len(result.attempts) <= 2, "fallback must be bounded"
    assert all(a.locality == "LOCAL" for a in result.attempts)
    assert cloud["model_id"] not in [a.model_id for a in result.attempts]
    assert result.status in (JobStatus.FAILED.value, JobStatus.DEGRADED.value)
    reasons = session.scalars(select(ModelCall).where(
        ModelCall.task_class == "EVENT_EXTRACTION")).all()
    assert reasons and all(c.metadata_json["privacy_class"] == "LOCAL_ONLY" for c in reasons)
    # the healthy primary case: no fallback, no escalation log
    registry.upsert_routing_policy(session, TaskClass.TABLE_SEMANTIC_MAPPING.value,
                                  mode=RoutingMode.AUTO.value,
                                  required_capabilities=["text"])
    clean = run(ModelControlService(registry=registry, secret_store=ctx["secrets"],
                                   provider_factory=lambda s, pid, mid: MockProvider(models=[mid])
                                   ).run_task(TaskClass.TABLE_SEMANTIC_MAPPING.value,
                                             privacy_class="LOCAL_ONLY", required_capabilities={"text"},
                                             payload={"text": "表"}, session=session, commit=False))
    assert clean.status == "SUCCEEDED" and clean.escalation_log == []


# --------------------------------------------------------------------------- #
# M7 Usage
# --------------------------------------------------------------------------- #
def test_M7_usage_has_model_task_tokens_latency_cost_and_retries(ctx):
    registry, service, session = ctx["registry"], ctx["service"], ctx["session"]
    model = local_model(ctx, "M7", "priced-model",
                       pricing={"input_per_million": 2_000_000.0, "output_per_million": 0.0})
    result = run(service.run_task(TaskClass.CLAIM_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                 required_capabilities={"text"}, json_schema=SCHEMA,
                                 payload={"text": "張良曰"}, session=session, commit=False))
    call = session.get(ModelCall, result.usage["model_call_id"])
    assert {call.task_class, call.provider_id, call.model_profile_id} == {
        "CLAIM_EXTRACTION", model["provider_id"], model["model_profile_id"]}
    assert call.input_tokens == 11 and call.output_tokens > 0
    assert call.estimated_cost == 22.0 and call.latency_ms >= 0
    meta = call.metadata_json
    assert {"request_id", "model_id", "locality", "retry_count", "fallback_from",
            "prompt_version", "rule_version", "extraction_run_id", "usage_unavailable",
            "source_refs", "privacy_class", "cached_tokens"} <= set(meta)
    assert meta["usage_unavailable"] is False
    summary = ctx["ledger"].summarize(session)
    assert summary["totals"]["calls"] >= 1
    assert summary["per_model"] and summary["per_task"]
    assert {"failure_rate", "fallback_rate", "blocked_calls"} <= set(summary)


# --------------------------------------------------------------------------- #
# M8 Reproducibility
# --------------------------------------------------------------------------- #
def test_M8_every_derived_object_names_its_run_model_prompt_and_rule(ctx):
    registry, service, session = ctx["registry"], ctx["service"], ctx["session"]
    model = local_model(ctx, "M8", "attributed-model")
    result = run(service.run_task(TaskClass.ENTITY_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                 required_capabilities={"text"}, json_schema=SCHEMA,
                                 prompt_name="entities_m8",
                                 payload={"prompt_content": "抽出人名：{text}", "text": "張良"},
                                 derived_ref="entity:張良", session=session, commit=False))
    assert result.extraction_run_id and result.artifact_id
    run_row = session.get(ExtractionRun, result.extraction_run_id)
    assert run_row.model_profile_id == model["model_profile_id"]
    assert run_row.model_id == "attributed-model" and run_row.provider_id == model["provider_id"]
    assert run_row.prompt_version and run_row.rule_version and run_row.application_version
    assert run_row.extraction_schema_version
    artifact = session.get(ParsedArtifact, result.artifact_id)
    assert artifact.model_version == "attributed-model" and artifact.prompt_version == run_row.prompt_version
    assert artifact.diagnostics_json["extraction_run_id"] == result.extraction_run_id
    state = session.scalars(select(DerivedState).where(DerivedState.derived_ref == "entity:張良")).one()
    assert state.extraction_run_id == result.extraction_run_id and state.generation == 1
    history = service.derivation_history(session, task_class="ENTITY_EXTRACTION")
    assert history and set(history[0]) >= {"extraction_run_id", "model_id", "prompt_version",
                                          "rule_version", "application_version"}


# --------------------------------------------------------------------------- #
# M9 Budget
# --------------------------------------------------------------------------- #
def test_M9_configured_budget_blocks_cloud_before_dispatch(ctx):
    registry, service, session = ctx["registry"], ctx["service"], ctx["session"]
    cloud = cloud_model(ctx, "M9 cloud", pricing={"input_per_million": 1000.0,
                                                 "output_per_million": 1000.0})
    transport = CountingTransport(httpx.MockTransport(lambda request: httpx.Response(200, json={
        "choices": [{"message": {"content": "ok"}}]})))
    service.transport = transport
    ctx["budget"].upsert_policy(session, scope="GLOBAL", cloud_allowed=True, daily_usd_limit=10.0)
    session.add(ModelCall(id=str(uuid.uuid4()), task_class="RESEARCH_SYNTHESIS",
                          provider_id=cloud["provider_id"],
                          model_profile_id=cloud["model_profile_id"], input_tokens=1, output_tokens=1,
                          latency_ms=1, estimated_cost=11.0, status="SUCCEEDED",
                          metadata_json={"locality": "CLOUD"}))
    session.flush()
    with pytest.raises(BudgetBlocked) as excinfo:
        run(service.run_task(TaskClass.RESEARCH_SYNTHESIS.value, privacy_class="CLOUD_ALLOWED",
                            required_capabilities={"text"}, payload={"text": "x"},
                            model_profile_id=cloud["model_profile_id"], session=session, commit=False))
    assert excinfo.value.code == "BLOCKED_BUDGET_POLICY"
    assert excinfo.value.detail["rule"] == "DAILY_LIMIT"
    assert transport.count == 0 and service.dispatched == []
    blocked = session.scalars(select(ModelCall).where(
        ModelCall.status == "BLOCKED_BUDGET_POLICY")).all()
    assert blocked
    # allow side: raise the limit and the very same cloud call goes through
    ctx["budget"].upsert_policy(session, scope="GLOBAL", cloud_allowed=True, daily_usd_limit=1000.0)
    ok = run(service.run_task(TaskClass.RESEARCH_SYNTHESIS.value, privacy_class="CLOUD_ALLOWED",
                             required_capabilities={"text"}, payload={"text": "x"},
                             model_profile_id=cloud["model_profile_id"], session=session, commit=False))
    assert ok.status in ("SUCCEEDED", "FAILED")
    assert transport.count >= 1
    assert ok.locality == "CLOUD"


def test_M9_local_only_mode_and_cloud_disabled_are_both_hard(ctx):
    registry, service, session = ctx["registry"], ctx["service"], ctx["session"]
    cloud = cloud_model(ctx, "M9b cloud")
    ctx["budget"].upsert_policy(session, scope="GLOBAL", local_only_mode=True)
    with pytest.raises(BudgetBlocked):
        run(service.run_task(TaskClass.PLACE_RESOLUTION.value, privacy_class="CLOUD_ALLOWED",
                            required_capabilities={"text"}, payload={"text": "x"},
                            model_profile_id=cloud["model_profile_id"], session=session, commit=False))
    session.execute(text("DELETE FROM model_budget_policies"))
    ctx["budget"].upsert_policy(session, scope="GLOBAL", cloud_allowed=False)
    with pytest.raises(BudgetBlocked):
        run(service.run_task(TaskClass.PLACE_RESOLUTION.value, privacy_class="CLOUD_ALLOWED",
                            required_capabilities={"text"}, payload={"text": "x"},
                            model_profile_id=cloud["model_profile_id"], session=session, commit=False))
    local = local_model(ctx, "M9b local")
    ok = run(service.run_task(TaskClass.PLACE_RESOLUTION.value, privacy_class="CLOUD_ALLOWED",
                             required_capabilities={"text"}, payload={"text": "x"}, session=session,
                             commit=False, model_profile_id=local["model_profile_id"]))
    assert ok.status == "SUCCEEDED" and ok.locality == "LOCAL"


# --------------------------------------------------------------------------- #
# M10 Model change
# --------------------------------------------------------------------------- #
def test_M10_model_change_creates_new_derivation_and_keeps_the_old_one(ctx):
    registry, service, session = ctx["registry"], ctx["service"], ctx["session"]
    old = local_model(ctx, "M10", "old-model")
    registry.upsert_routing_policy(session, TaskClass.CLAIM_EXTRACTION.value, mode=RoutingMode.FIXED.value,
                                  primary_model_profile_id=old["model_profile_id"],
                                  required_capabilities=["text"])
    ref = "claim:蘭亭:1"
    first = run(service.run_task(TaskClass.CLAIM_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                required_capabilities={"text"}, json_schema=SCHEMA,
                                payload={"text": "羣賢畢至"}, derived_ref=ref,
                                session=session, commit=False))
    old_run = session.get(ExtractionRun, first.extraction_run_id)
    old_artifact = session.get(ParsedArtifact, first.artifact_id)
    new = local_model(ctx, "M10", "new-model")
    registry.upsert_routing_policy(session, TaskClass.CLAIM_EXTRACTION.value, mode=RoutingMode.FIXED.value,
                                  primary_model_profile_id=new["model_profile_id"],
                                  required_capabilities=["text"])
    second = run(service.run_task(TaskClass.CLAIM_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                 required_capabilities={"text"}, json_schema=SCHEMA,
                                 payload={"text": "羣賢畢至"}, derived_ref=ref,
                                 session=session, commit=False))
    assert second.model_id == "new-model" and first.model_id == "old-model"
    assert second.extraction_run_id != first.extraction_run_id
    assert second.generation == 2
    assert session.get(ExtractionRun, first.extraction_run_id) is old_run
    assert old_run.model_id == "old-model" and old_artifact.model_version == "old-model"
    assert session.get(ExtractionRun, second.extraction_run_id).model_id == "new-model"
    state = session.scalars(select(DerivedState).where(DerivedState.derived_ref == ref)).one()
    assert state.generation == 2 and state.extraction_run_id == second.extraction_run_id
    runs = session.scalars(select(ExtractionRun).where(
        ExtractionRun.task_class == "CLAIM_EXTRACTION")).all()
    assert len(runs) == 2, "an old derivation must remain auditable, not be overwritten"


# --------------------------------------------------------------------------- #
# M11 Offline
# --------------------------------------------------------------------------- #
def test_M11_with_every_cloud_disabled_local_models_still_serve(ctx):
    registry, service, session = ctx["registry"], ctx["service"], ctx["session"]
    cloud = cloud_model(ctx, "M11 cloud")
    registry.set_provider_enabled(session, cloud["provider_id"], False)
    local = local_model(ctx, "M11 local", "local-only-model", caps=CAPS_ALL)
    transport = CountingTransport(httpx.MockTransport(lambda request: httpx.Response(500)))
    service.transport = transport
    for task in (TaskClass.ENTITY_EXTRACTION.value, TaskClass.CLAIM_EXTRACTION.value,
                 TaskClass.RESEARCH_SYNTHESIS.value, TaskClass.SOURCE_CRITICISM.value):
        result = run(service.run_task(task, privacy_class="LOCAL_PREFERRED",
                                     required_capabilities={"text"}, json_schema=SCHEMA,
                                     payload={"text": "史文"}, session=session, commit=False))
        assert result.status == "SUCCEEDED", (task, result.attempts)
        assert result.locality == "LOCAL"
    assert transport.count == 0
    # the disabled cloud provider cannot be built any more at all
    with pytest.raises(RegistryError):
        registry.build_provider(session, cloud["provider_id"])
    embedded = run(service.embed_task(TaskClass.ENTITY_RESOLUTION.value, privacy_class="LOCAL_ONLY",
                                     text="x", session=session, commit=False))
    assert embedded.status == "SUCCEEDED" and embedded.locality == "LOCAL"
    assert transport.count == 0


# --------------------------------------------------------------------------- #
# M12 Architecture drift
# --------------------------------------------------------------------------- #
SDK_IMPORT = re.compile(r"^\s*(import|from)\s+(openai|anthropic|google\.generativeai|"
                        r"google\.ai|ollama|litellm|cohere|mistralai)\b", re.M)
MODEL_ID = re.compile(r"[\"'](?:gpt-[34o][\w.\-]*|claude-[\w.\-]*|gemini-[\w.\-]*|"
                      r"qwen3[\w.:.\-]*|moondream[\w:.\-]*|llama[34][\w:.\-]*)[\"']")
BUSINESS_DIRS = ["hcis/domain", "hcis/services", "hcis/workers", "hcis/research", "hcis/adapters",
                 "hcis/acquisition"]


def test_M12_no_sdk_imports_no_hardcoded_model_in_business_logic_no_plaintext_key():
    offenders = []
    for directory in BUSINESS_DIRS + ["hcis/model_control"]:
        root = BACKEND / directory
        for path in sorted(root.rglob("*.py")):
            source = path.read_text(encoding="utf-8", errors="replace")
            if SDK_IMPORT.search(source):
                offenders.append({"path": str(path), "issue": "provider SDK imported"})
            if directory != "hcis/model_control" and MODEL_ID.search(source):
                offenders.append({"path": str(path), "issue": "hardcoded model id in business logic"})
    assert offenders == [], offenders
    # providers are reached only through the contract + factory
    from hcis.model_control.contracts import ModelProvider
    from hcis.model_control.providers import OllamaProvider, OpenAICompatibleProvider, MockProvider
    from hcis.model_control.providers import (AnthropicProvider, GeminiProvider, OpenAICompatibleProvider,
                                              OpenAIProvider, OllamaProvider)
    instances = [OllamaProvider(), OpenAICompatibleProvider(base_url="http://x.invalid/v1"),
                 MockProvider(), OpenAIProvider(), AnthropicProvider(), GeminiProvider()]
    for instance in instances:
        for method in ("list_models", "health_check", "complete", "structured_extract", "embed",
                       "capabilities"):
            assert callable(getattr(instance, method)), f"{type(instance).__name__}.{method}"
        assert instance.provider_type in provider_types() or instance.provider_type in (
            "openai_native", "lmstudio", "vllm", "llama_cpp")
    # business code reaches providers only through the locked contract + factory
    gateway_source = (BACKEND / "hcis/model_control/service.py").read_text(encoding="utf-8")
    assert "import openai" not in gateway_source and "import anthropic" not in gateway_source
    assert "build_provider" in gateway_source
    # no plaintext credentials committed into config
    config_files = list((BACKEND.parent / "spec_extracted").rglob("*.yaml")) + \
        list(BACKEND.rglob("*.env")) + [BACKEND / "pyproject.toml"]
    secret_pattern = re.compile(r"(?:sk|key|token|secret)[-_][A-Za-z0-9]{16,}")
    leaked = []
    for path in config_files:
        if not path.is_file():
            continue
        for match in secret_pattern.finditer(path.read_text(encoding="utf-8", errors="replace")):
            leaked.append({"path": str(path), "match": match.group(0)[:24]})
    assert leaked == [], leaked


def test_M12_cloud_fallback_can_never_bypass_local_only(ctx):
    registry, session = ctx["registry"], ctx["session"]
    cloud = cloud_model(ctx, "M12 cloud")
    local = local_model(ctx, "M12 local", "dying-model", status="UNAVAILABLE")
    built = []
    original = registry.build_provider

    def spy(sess, provider_id, **kwargs):
        built.append(provider_id)
        return original(sess, provider_id, **kwargs)

    registry.build_provider = spy
    service = ModelControlService(registry=registry, secret_store=ctx["secrets"])
    with pytest.raises(PrivacyBlocked):
        run(service.run_task(TaskClass.CONFLICT_ANALYSIS.value, privacy_class="LOCAL_ONLY",
                            required_capabilities={"text"}, payload={"text": "x"},
                            session=session, commit=False))
    assert cloud["provider_id"] not in built, "a cloud provider object may never be constructed"
    assert all(p != cloud["provider_id"] for p in built)
    # and with a healthy local model the same task runs locally
    registry.set_model_status(session, local["model_profile_id"], ProviderStatus.READY.value)
    ok = run(service.run_task(TaskClass.CONFLICT_ANALYSIS.value, privacy_class="LOCAL_ONLY",
                             required_capabilities={"text"}, payload={"text": "x"},
                             session=session, commit=False))
    assert ok.locality == "LOCAL" and cloud["provider_id"] not in built


def test_M12_truth_tables_stay_empty_of_raw_model_output(ctx):
    registry, service, session = ctx["registry"], ctx["service"], ctx["session"]
    local_model(ctx, "M12b", "hallucinating-model")
    service.provider_factory = lambda s, pid, mid: MockProvider(
        models=[mid], responses=[{"message": {"content": '{"persons": [{"name": "虛構人"}]}'}}])
    run(service.run_task(TaskClass.ENTITY_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                        required_capabilities={"text"}, json_schema=SCHEMA,
                        payload={"text": "原文沒有出一個人"}, session=session, commit=False))
    for table in (Claim, Entity, Evidence, Observation):
        assert session.scalars(select(table)).all() == []
    assert session.query(ParsedArtifact).count() >= 1
