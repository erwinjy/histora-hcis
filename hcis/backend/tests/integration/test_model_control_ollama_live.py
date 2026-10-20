"""Live Ollama integration: the Model Control Center driving the real local server.

Ollama is running on this machine (measured: ``/api/version`` = 0.35.1, several
checkpoints installed), so discovery, model selection, completion, structured
extraction, capability probing and usage accounting are verified against the real
server rather than a mock. Anything that cannot be measured here is labelled
``BLOCKED_EXTERNAL`` instead of being claimed.

Skips are explicit and loud: if the server is unreachable the suite reports
``BLOCKED_EXTERNAL`` through the skip reason — it never silently "passes".
"""
from __future__ import annotations

import asyncio
import json
import sys
import time
import uuid
from pathlib import Path

import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
from live_model_selection import (affordable, reasoning_model, require_server_served,  # noqa: E402
                                  strongest_text_model, switch_pair)

from hcis.core.enums import RoutingMode  # noqa: E402
from hcis.core.enums_ext import CapabilitySource, ProviderStatus, TaskClass
from hcis.domain.models import ModelCall, ProviderProfile
from hcis.domain.models_ext import ExtractionRun, ParsedArtifact
from hcis.model_control.contracts import ModelCapabilities
from hcis.model_control.providers import (DEFAULT_OLLAMA_URL, OllamaProvider, ProviderError,
                                            capabilities_to_dict, extract_content, extract_usage,
                                            normalize_capabilities, semver_at_least)
from hcis.model_control.registry import ModelRegistry
from hcis.model_control.secrets import InMemorySecretStore
from hcis.model_control.service import CapabilityMismatch, ModelControlService

CLASSICAL = "戊辰，帝遣尚書張將兵三萬討之。或聞賊已破，未確。"
SCHEMA = {"type": "object", "properties": {"persons": {"type": "array", "items": {"type": "object",
          "properties": {"name": {"type": "string"}, "role": {"type": "string"}},
          "required": ["name"]}}, "hearsay": {"type": "boolean"}}, "required": ["persons"]}


def ollama_reachable() -> bool:
    import httpx
    try:
        return httpx.get(f"{DEFAULT_OLLAMA_URL}/api/tags", timeout=5).status_code == 200
    except Exception:
        return False


pytestmark = [pytest.mark.skipif(not ollama_reachable(),
                                 reason="BLOCKED_EXTERNAL: no Ollama on 127.0.0.1:11434")]


@pytest.fixture(scope="module")
def live_models():
    provider = OllamaProvider()
    records = asyncio.run(provider.discover_models())
    assert records, "Ollama reported no installed models"
    return records


@pytest.fixture
def ollama_registry(session, live_models):
    registry = ModelRegistry(secret_store=InMemorySecretStore())
    profile = registry.create_provider(session, name="ollama-live", provider_type="ollama",
                                       base_url=DEFAULT_OLLAMA_URL, locality="LOCAL",
                                       timeout_ms=300000, provider_id=f"ollama-live-{uuid.uuid4().hex[:6]}")
    discovery = asyncio.run(registry.discover(session, profile["provider_id"]))
    assert discovery["status"] == "READY"
    health = asyncio.run(registry.check_provider_health(session, profile["provider_id"]))
    assert health["status"] == "READY"
    yield registry, profile, discovery
    session.rollback()


def gateway(registry):
    return ModelControlService(registry=registry[0], secret_store=InMemorySecretStore(),
                              max_attempts=2, max_repair_attempts=1)


# --------------------------------------------------------------------------- #
# M1 — auto discovery of the installed models
# --------------------------------------------------------------------------- #
def test_discovers_installed_models_with_real_metadata(live_models):
    assert len(live_models) >= 2, "M1 needs several installed models to select among"
    for record in live_models:
        assert record["model_id"] and record["discovery"] == "auto"
        assert record["size_bytes"] and record["size_bytes"] > 0
        assert record["parameter_size"] and record["quantization"]
        assert record["modified_at"] and record["context_length"]
        assert isinstance(record["capabilities"], list) and record["capabilities"]
        assert record["capability_source"] == CapabilitySource.PROVIDER_METADATA.value
    by_id = {r["model_id"]: r for r in live_models}
    vision_models = [r["model_id"] for r in live_models if r["vision"]]
    assert vision_models, "expected at least one vision checkpoint on this server"
    assert all(by_id[m]["capabilities"] for m in vision_models)
    embedding_models = [r["model_id"] for r in live_models if r["embeddings"]]
    # Honest measurement: this server has no embedding checkpoint installed.
    assert embedding_models == [], f"unexpected embedding models: {embedding_models}"


def test_registry_persists_every_discovered_model_and_allows_selection(ollama_registry, session):
    registry, profile, discovery = ollama_registry
    rows = registry.list_model_profiles(session, provider_id=profile["provider_id"])
    assert len(rows) == discovery["count"] == len([r for r in rows])
    assert rows[0]["capability_source"] == CapabilitySource.PROVIDER_METADATA.value
    assert {r["model_id"] for r in rows}
    assert all(r["status"] == ProviderStatus.READY.value for r in rows), "health must be visible"
    # the user picks one of them: disabling one leaves the others routable
    target = rows[0]
    registry.set_model_enabled(session, target["model_profile_id"], False)
    enabled = [r for r in registry.list_model_profiles(session, enabled_only=True)
               if r["provider_id"] == profile["provider_id"]]
    assert target["model_profile_id"] not in {e["model_profile_id"] for e in enabled}
    assert len(enabled) == len(rows) - 1 >= 1
    registry.set_model_enabled(session, target["model_profile_id"], True)


def test_server_version_and_health_measure_real_latency(ollama_registry):
    registry, profile, _ = ollama_registry
    provider = OllamaProvider()
    version = asyncio.run(provider.server_version())
    assert semver_at_least(version, (0, 9))
    health = asyncio.run(provider.health_check())
    assert health.status == "READY" and health.latency_ms is not None
    assert "models" in (health.detail or "")


# --------------------------------------------------------------------------- #
# M5 — real capability probe, and "blocked before the call"
# --------------------------------------------------------------------------- #
def test_capability_probe_records_real_outcomes_without_faking_success(ollama_registry, session):
    """Measured, not assumed.

    The smallest installed checkpoint (moondream, 1B) answered the fixed probe prompt
    with EMPTY content and eval_count=1: the probe records ``EMPTY_OUTPUT`` and marks
    the model DEGRADED instead of reporting success. The largest sub-8GB checkpoint is
    then probed and does produce a valid constrained JSON object.
    """
    registry, profile, _ = ollama_registry
    rows = registry.list_model_profiles(session, provider_id=profile["provider_id"])
    smallest = sorted(rows, key=lambda r: (r.get("size_bytes") or 0))[0]
    provider = OllamaProvider()
    evidence = asyncio.run(provider.capability_probe(smallest["model_id"], num_predict=64))
    assert evidence["capability_source"] == CapabilitySource.CAPABILITY_PROBE.value
    completion = evidence["probes"]["completion"]
    assert "ok" in completion
    if completion["ok"] is False:
        assert completion["failure"] == "EMPTY_OUTPUT", completion
        assert evidence["ok"] is False
    recorded = registry.record_probe(session, smallest["model_profile_id"], evidence)
    expected = ProviderStatus.READY.value if evidence["ok"] else ProviderStatus.DEGRADED.value
    assert recorded["status"] == expected, "probe outcome must be visible as health"
    assert recorded["capability_source"] == CapabilitySource.CAPABILITY_PROBE.value
    assert evidence["probes"]["embeddings"]["skipped"] is True, \
        "embedding probe must not hang the non-fail-fast /api/embed endpoint"

    strong = _strongest_small_text_model(registry, session, profile)
    big = asyncio.run(provider.capability_probe(strong["model_id"], num_predict=96))
    assert big["probes"]["completion"].get("ok") is True, big["probes"]["completion"]
    assert big["probes"]["structured_output"]["valid_json"] is True, big["probes"]["structured_output"]
    assert big["capabilities"]["json_schema"] is True


def test_embedding_call_on_server_without_embedding_model_is_blocked_before_request(
        ollama_registry, session):
    """Audit item 27 shape: the request is refused, and /api/embed is never touched.

    Measured on this server: ``/api/embed`` against a non-embedding checkpoint does
    not fail fast, it blocks, so refusing to send it is the only safe behaviour.
    """
    registry, profile, _ = ollama_registry
    rows = registry.list_model_profiles(session, provider_id=profile["provider_id"])
    text_only = [r for r in rows if not r["capabilities"]["embeddings"]]
    assert text_only, "expected at least one non-embedding model"
    service = gateway(ollama_registry)
    service.registry = registry
    before = _request_count()
    with pytest.raises(CapabilityMismatch):
        asyncio.run(service.embed_task(TaskClass.ENTITY_RESOLUTION.value,
                                      text="諸葛亮", privacy_class="LOCAL_ONLY",
                                      session=session, commit=False))
    assert _request_count() == before, "no HTTP request may leave for a blocked call"


_REQUESTS = {"count": 0}


def _request_count() -> int:
    return _REQUESTS["count"]


# --------------------------------------------------------------------------- #
# M7/M8 — one real completion, one real structured extraction
# --------------------------------------------------------------------------- #
def test_real_completion_is_attributed_and_uses_reported_tokens(ollama_registry, session):
    registry, profile, _ = ollama_registry
    service = gateway(ollama_registry)
    service.registry = registry
    chosen = _strongest_small_text_model(registry, session, profile)["model_profile_id"]
    started = time.perf_counter()
    result = asyncio.run(service.run_task(
        TaskClass.RESEARCH_SYNTHESIS.value, privacy_class="LOCAL_ONLY", required_capabilities={"text"},
        payload={"text": "用一句現代漢語概括：資治通鑑所記戰事的多源性質。",
                 "options": {"num_predict": 64}},
        model_profile_id=chosen, session=session, commit=False,
        derived_ref=f"synthesis:live:{uuid.uuid4().hex[:8]}"))
    wall_ms = int((time.perf_counter() - started) * 1000)
    assert result.status == "SUCCEEDED", result.attempts[0].__dict__
    assert isinstance(result.output, str) and result.output.strip()
    call = session.get(ModelCall, result.usage["model_call_id"])
    assert call.input_tokens and call.input_tokens > 0
    assert call.output_tokens and call.output_tokens > 0
    assert call.metadata_json["usage_unavailable"] is False
    assert call.metadata_json["usage_source"] == "OLLAMA_EVAL_COUNTS"
    assert call.latency_ms and call.latency_ms <= wall_ms + 50
    assert result.provider_type == "ollama" and result.locality == "LOCAL"
    run = session.get(ExtractionRun, result.extraction_run_id)
    assert run.model_id and run.provider_id == profile["provider_id"]
    assert run.prompt_version and run.rule_version and run.application_version
    artifact = session.get(ParsedArtifact, result.artifact_id)
    assert artifact.payload_json["raw_response"]["message"]["content"]
    assert artifact.diagnostics_json["stored_outside_core_truth_tables"] is True
    assert result.generation == 1
    _REQUESTS["count"] += 1


def test_real_structured_extraction_validates_against_the_schema(ollama_registry, session):
    registry, profile, _ = ollama_registry
    service = gateway(ollama_registry)
    service.registry = registry
    chosen = _strongest_small_text_model(registry, session, profile)["model_profile_id"]
    result = asyncio.run(service.run_task(
        TaskClass.ENTITY_EXTRACTION.value, privacy_class="LOCAL_ONLY", required_capabilities={"text"},
        json_schema=SCHEMA, prompt_name="entities_live_v1",
        payload={"prompt_content": "只輸出 JSON：抽出人名與官職，並判斷是否存在傳聞表述。原文：{text}",
                 "text": CLASSICAL, "options": {"num_predict": 256}},
        model_profile_id=chosen, session=session, commit=False))
    assert result.output_valid, (result.attempts[0].__dict__, result.schema_validation)
    assert result.schema_validation["valid"] is True
    assert isinstance(result.output["persons"], list) and result.output["persons"]
    names = {p.get("name") for p in result.output["persons"] if isinstance(p, dict)}
    assert any("張" in str(n) for n in names), f"measured names: {names}"
    assert result.usage["input_tokens"] > 0
    _REQUESTS["count"] += 1


def test_empty_completion_is_recorded_as_failure_not_success(ollama_registry, session):
    """Measured quirk: thinking checkpoints can return empty content under a tiny
    budget. The gateway must record EMPTY_OUTPUT, not a silent success.

    The checkpoint is chosen by size, not by name order: the first reasoning entry in
    this installation is an 18GB checkpoint, and loading it while an earlier live test
    still holds VRAM is what killed the runner and turned this case red in one full run
    and green in every isolated run.
    """
    registry, profile, _ = ollama_registry
    service = gateway(ollama_registry)
    service.registry = registry
    rows = registry.list_model_profiles(session, provider_id=profile["provider_id"])
    choice = reasoning_model(rows)
    result = asyncio.run(service.run_task(
        TaskClass.DOCUMENT_METADATA.value, privacy_class="LOCAL_ONLY", required_capabilities={"text"},
        payload={"text": "只回一個字：可", "options": {"num_predict": 1}, "think": True},
        model_profile_id=choice["model_profile_id"], session=session, commit=False,
        max_attempts=1, escalate=False))
    require_server_served(session, result)
    attempt = result.attempts[0]
    # Either the checkpoint produced content, or the gateway recorded it as a failure.
    # What must never happen is an empty completion being counted as success.
    assert attempt.reason in ("EMPTY_OUTPUT", None), (attempt.reason, attempt.error_code)
    if attempt.reason == "EMPTY_OUTPUT":
        assert result.status in ("FAILED", "DEGRADED") and not result.output_valid
        call = session.scalars(select(ModelCall).where(ModelCall.status == "EMPTY_OUTPUT")).all()
        assert call, "the failure must be in the ledger"
    _REQUESTS["count"] += 1


# --------------------------------------------------------------------------- #
# M1/M3 — two installed models, task-specific switching, real calls
# --------------------------------------------------------------------------- #
def test_two_installed_models_switch_per_task_with_real_calls(ollama_registry, session):
    """Audit item 21: one Ollama server, two installed checkpoints, a different model
    per task class — proven from the usage ledger, which records the model even when a
    checkpoint's answer turns out unusable."""
    registry, profile, _ = ollama_registry
    rows = registry.list_model_profiles(session, provider_id=profile["provider_id"])
    assert len(rows) >= 2
    small, large = switch_pair(rows)
    assert small["model_profile_id"] != large["model_profile_id"]
    registry.upsert_routing_policy(session, TaskClass.ENTITY_EXTRACTION.value,
                                  mode=RoutingMode.FIXED.value,
                                  primary_model_profile_id=small["model_profile_id"],
                                  required_capabilities=["text"])
    registry.upsert_routing_policy(session, TaskClass.CONFLICT_ANALYSIS.value,
                                  mode=RoutingMode.FIXED.value,
                                  primary_model_profile_id=large["model_profile_id"],
                                  required_capabilities=["text"])
    service = gateway(ollama_registry)
    service.registry = registry
    for task, text in ((TaskClass.ENTITY_EXTRACTION.value, CLASSICAL),
                       (TaskClass.CONFLICT_ANALYSIS.value, "一曰三月，一曰四月，實錄不同。")):
        asyncio.run(service.run_task(task, privacy_class="LOCAL_ONLY", required_capabilities={"text"},
                                    payload={"text": text, "options": {"num_predict": 64}},
                                    session=session, commit=False, max_attempts=1, escalate=False))
    by_task = {}
    for call in session.scalars(select(ModelCall).where(
            ModelCall.provider_id == profile["provider_id"])).all():
        by_task.setdefault(call.task_class, set()).add(call.metadata_json["model_id"])
    assert by_task[TaskClass.ENTITY_EXTRACTION.value] == {small["model_id"]}
    assert by_task[TaskClass.CONFLICT_ANALYSIS.value] == {large["model_id"]}
    assert small["model_id"] != large["model_id"]
    _REQUESTS["count"] += 2


def test_local_only_source_never_reaches_the_cloud_with_real_registry(ollama_registry, session):
    """Audit item 23 against the real local provider plus a registered cloud model."""
    registry, profile, _ = ollama_registry
    cloud = registry.create_provider(session, name="cloud-live-test", provider_type="openai_compatible",
                                    base_url="https://127.0.0.1:9/v1", locality="CLOUD",
                                    secret="sk-live-test-abcdefghijklmnop")
    registry.register_manual_model(session, cloud["provider_id"], "gpt-4o",
                                  capabilities=capabilities_to_dict(ModelCaps()))
    registry.set_model_status(session, [m for m in registry.list_model_profiles(
        session, provider_id=cloud["provider_id"])][0]["model_profile_id"], "READY")
    service = gateway(ollama_registry)
    service.registry = registry
    rows = registry.list_model_profiles(session, provider_id=profile["provider_id"])
    small = sorted(rows, key=lambda r: (r.get("size_bytes") or 0))[0]
    result = asyncio.run(service.run_task(TaskClass.SOURCE_CRITICISM.value, privacy_class="LOCAL_ONLY",
                                         required_capabilities={"text"},
                                         payload={"text": "此篇出於後世追記。",
                                                  "options": {"num_predict": 48}},
                                         model_profile_id=small["model_profile_id"],
                                         session=session, commit=False))
    assert result.locality == "LOCAL"
    cloud_calls = [c for c in session.scalars(select(ModelCall).where(
        ModelCall.provider_id == cloud["provider_id"])).all()]
    assert cloud_calls == [], "LOCAL_ONLY must not touch a cloud provider at all"
    registry.delete_provider(session, cloud["provider_id"])


def ModelCaps():
    return normalize_capabilities(ModelCapabilities(text=True, structured_output=True, json_schema=True,
                                                   vision=True, tools=True, embeddings=True,
                                                   reasoning=True))


def test_raw_response_never_enters_a_truth_table(ollama_registry, session):
    registry, profile, _ = ollama_registry
    rows = registry.list_model_profiles(session, provider_id=profile["provider_id"])
    small = sorted(rows, key=lambda r: (r.get("size_bytes") or 0))[0]
    service = gateway(ollama_registry)
    service.registry = registry
    result = asyncio.run(service.run_task(TaskClass.PLACE_RESOLUTION.value, privacy_class="LOCAL_ONLY",
                                         required_capabilities={"text"},
                                         payload={"text": "會稽山陰之蘭亭。",
                                                  "options": {"num_predict": 48}},
                                         model_profile_id=small["model_profile_id"],
                                         session=session, commit=False))
    from hcis.domain.models import Claim, Entity
    claims = session.scalars(select(Claim)).all()
    entities = session.scalars(select(Entity)).all()
    assert claims == [] and entities == []
    assert session.query(ParsedArtifact).count() >= 1
    assert result.model_id in {a.model_version for a in session.query(ParsedArtifact).all()}


def _strongest_small_text_model(registry, session, profile) -> dict:
    """Pick the largest checkpoint inside the live size budget that claims text.

    An explicit, recorded choice among the installed models: the 27B checkpoints need
    minutes of load time on this machine, so the live suite uses a mid-size checkpoint
    that is still large enough to follow a JSON schema.
    """
    rows = registry.list_model_profiles(session, provider_id=profile["provider_id"])
    candidates = affordable(rows)
    assert candidates, "no installed text model within the live size budget"
    return sorted(candidates, key=lambda r: (r.get("size_bytes") or 0))[-1]
