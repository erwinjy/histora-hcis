"""Adversarial items 21 and 22 — provider discovery and task-specific switching.

Item 21 runs against the live local Ollama server when it answers
``GET /api/tags``; when it does not, the test skips with the measured error instead
of pretending the gate passed. Item 22 uses a stubbed OpenAI-compatible server
(explicitly marked as a stub) because there is no cloud endpoint to hit locally.
"""
from __future__ import annotations

import asyncio
import os
import sys
import uuid
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.core.enums import RoutingMode  # noqa: E402
from hcis.core.enums_ext import CapabilitySource, ProviderStatus, TaskClass  # noqa: E402
from hcis.domain.models import ModelProfile  # noqa: E402
from hcis.model_control.providers import OllamaProvider  # noqa: E402
from hcis.model_control.registry import ModelRegistry  # noqa: E402
from hcis.model_control.router import ModelRouter  # noqa: E402
from hcis.model_control.secrets import InMemorySecretStore  # noqa: E402

db = extra.db
runtime_env = extra.runtime_env
OLLAMA_URL = os.environ.get("HCIS_OLLAMA_URL", "http://127.0.0.1:11434")


def run(coroutine):
    return asyncio.run(coroutine)


def _registry(session):
    secrets = InMemorySecretStore()
    return ModelRegistry(secret_store=secrets), secrets


# --------------------------------------------------------------------------- #
# item 21 — live Ollama
# --------------------------------------------------------------------------- #
@pytest.fixture
def live_ollama(runtime_env, db):
    registry, secrets = _registry(db)
    provider = registry.create_provider(db, name=f"ollama-live-{uuid.uuid4().hex[:6]}",
                                        provider_type="ollama", base_url=OLLAMA_URL,
                                        locality="LOCAL", enabled=True)
    try:
        discovered = run(registry.discover(db, provider["provider_id"]))
    except Exception as exc:  # noqa: BLE001 - the server is an external dependency
        pytest.skip(f"live Ollama at {OLLAMA_URL} unusable: {type(exc).__name__}: {str(exc)[:200]}")
    if discovered.get("status") != "READY":
        pytest.skip(f"live Ollama at {OLLAMA_URL} discovery returned {discovered.get('status')}: "
                    f"{str(discovered.get('detail'))[:160]}")
    if len(discovered["models"]) < 2:
        pytest.skip(f"item 21 needs two installed models; server reported {len(discovered['models'])}")
    return {"registry": registry, "secrets": secrets, "db": db, "session": db,
            "provider_id": provider["provider_id"], "discovered": discovered}


def test_two_installed_models_are_discovered_with_real_metadata(live_ollama):
    models = live_ollama["discovered"]["models"]
    ids = {m["model_id"] for m in models}
    assert len(ids) >= 2, ids
    assert live_ollama["discovered"]["discovery"] == "auto"
    for model in models:
        assert model["capabilities"], model
        assert model["locality"] == "LOCAL", model
    sources = {m["capability_source"] for m in models}
    assert sources <= {CapabilitySource.PROVIDER_METADATA.value, CapabilitySource.CAPABILITY_PROBE.value,
                       CapabilitySource.BUILT_IN_REGISTRY.value, CapabilitySource.USER_OVERRIDE.value}, sources


def test_task_specific_routing_switches_between_the_installed_models(live_ollama):
    """Same registry, different task classes, different profiles — nothing is hardcoded."""
    registry = live_ollama["registry"]
    session = live_ollama["session"]
    profiles = registry.list_model_profiles(session, locality="LOCAL")
    small = min(profiles, key=lambda m: (m.get("size_bytes") or 0))
    big = max(profiles, key=lambda m: (m.get("size_bytes") or 0))
    assert small["model_profile_id"] != big["model_profile_id"], "the server needs two distinct models"
    for profile in (small, big):
        registry.set_model_status(session, profile["model_profile_id"], ProviderStatus.READY.value)
    registry.upsert_routing_policy(session, TaskClass.ENTITY_EXTRACTION.value,
                                   mode=RoutingMode.FIXED.value,
                                   primary_model_profile_id=small["model_profile_id"],
                                   required_capabilities=["text"])
    registry.upsert_routing_policy(session, TaskClass.RESEARCH_SYNTHESIS.value,
                                   mode=RoutingMode.FIXED.value,
                                   primary_model_profile_id=big["model_profile_id"],
                                   required_capabilities=["text"])

    metas = registry.candidate_metas(session)
    router = ModelRouter()
    light = router.route_ranked(source_privacy="LOCAL_ONLY", required_capabilities={"text"}, metas=metas,
                                complexity=5.0,
                                policy=registry.get_routing_policy(session, TaskClass.ENTITY_EXTRACTION.value))
    heavy = router.route_ranked(source_privacy="LOCAL_ONLY", required_capabilities={"text"}, metas=metas,
                                complexity=95.0,
                                policy=registry.get_routing_policy(session,
                                                                   TaskClass.RESEARCH_SYNTHESIS.value))
    assert light.model_profile_id == small["model_profile_id"], light.as_dict()
    assert heavy.model_profile_id == big["model_profile_id"], heavy.as_dict()
    assert light.locality == heavy.locality == "LOCAL"


def test_local_only_refuses_a_cloud_only_candidate_list(live_ollama):
    """The deny path beside item 21: a cloud model may not serve a LOCAL_ONLY task."""
    registry = live_ollama["registry"]
    session = live_ollama["session"]
    cloud = registry.create_provider(session, name="cloud-only-list", provider_type="openai_compatible",
                                     base_url="https://cloud.invalid/v1", locality="CLOUD",
                                     secret="sk-proj-abcdefghijklmnopqrstuvwx")
    model = registry.register_manual_model(session, cloud["provider_id"], "cloud-large",
                                           capabilities={"text": True})
    registry.set_model_status(session, model["model_profile_id"], ProviderStatus.READY.value)
    cloud_only = [m for m in registry.candidate_metas(session) if m.locality == "CLOUD"]
    assert cloud_only, "the cloud profile must be registered for the refusal to mean anything"
    with pytest.raises(PermissionError, match="BLOCKED_PRIVACY_POLICY"):
        ModelRouter().rank_or_raise(source_privacy="LOCAL_ONLY", required_capabilities={"text"},
                                    metas=cloud_only)
    # allow path: the same list is usable for a cloud-permitted task
    ranked = ModelRouter().rank(source_privacy="CLOUD_ALLOWED", required_capabilities={"text"},
                                metas=cloud_only)
    assert ranked["blocked"] is None and ranked["ranked"], ranked


# --------------------------------------------------------------------------- #
# item 22 — OpenAI-compatible: discovery, and manual when discovery is unsupported
# --------------------------------------------------------------------------- #
def test_openai_compatible_discovery_and_manual_model_id(db):
    """STUB: a local ``httpx.MockTransport`` stands in for an OpenAI-compatible server."""
    registry, _secrets = _registry(db)
    seen = []

    def handler(request):
        seen.append(str(request.url))
        if request.url.path.rstrip("/").endswith("models"):
            return httpx.Response(200, json={"data": [
                {"id": "gpt-stub-mini", "owned_by": "stub"},
                {"id": "gpt-stub-large", "owned_by": "stub"}]})
        return httpx.Response(404, json={"error": "not here"})

    provider = registry.create_provider(db, name="openai-compat-stub", provider_type="openai_compatible",
                                        base_url="https://stub.invalid/v1", locality="CLOUD",
                                        secret="sk-proj-abcdefghijklmnopqrstuvwx")
    outcome = run(registry.discover(db, provider["provider_id"], transport=httpx.MockTransport(handler)))
    assert outcome["status"] == "READY", outcome
    assert outcome["count"] == 2, outcome
    assert {m["model_id"] for m in outcome["models"]} == {"gpt-stub-mini", "gpt-stub-large"}
    assert any("models" in url for url in seen), seen
    assert all(m["status"] in (ProviderStatus.UNAVAILABLE.value, ProviderStatus.READY.value)
               for m in outcome["models"]), outcome["models"]

    # manual path: a server with no model listing must not look like an empty inventory
    silent = registry.create_provider(db, name="no-listing", provider_type="openai_compatible",
                                      base_url="https://silent.invalid/v1", locality="CLOUD",
                                      secret="sk-proj-abcdefghijklmnopqrstuvwx")

    def not_found(_request):
        return httpx.Response(404, json={"error": "no /models"})

    unsupported = run(registry.discover(db, silent["provider_id"],
                                        transport=httpx.MockTransport(not_found)))
    assert unsupported["status"] != "READY", unsupported
    assert unsupported["models"] == [], unsupported
    manual = registry.register_manual_model(db, silent["provider_id"], "user-entered-model",
                                            capabilities={"text": True, "vision": False})
    assert manual["discovery"] == "manual", manual
    assert manual["capability_source"] == CapabilitySource.USER_OVERRIDE.value, manual
    row = db.get(ModelProfile, manual["model_profile_id"])
    assert row is not None and row.status == ProviderStatus.READY.value
    assert registry.get_model_profile(db, manual["model_profile_id"])["model_id"] == "user-entered-model"


def test_secret_never_lands_in_the_row_or_the_listing_json(db):
    """Discovery/manual registration must not echo the API key back into the DB."""
    registry, secrets = _registry(db)
    provider = registry.create_provider(db, name="secret-check", provider_type="openai_compatible",
                                        base_url="https://stub.invalid/v1", locality="CLOUD",
                                        secret="sk-proj-supercalifragilistic")
    assert provider["secret_ref"] and not str(provider["secret_ref"]).startswith("sk-")
    assert "supercalifragilistic" not in str(provider)
    dumped = " ".join(str(row) for row in db.execute(select(ModelProfile.capabilities_json)).all())
    assert "supercalifragilistic" not in dumped
    assert secrets.get(provider["secret_ref"]) == "sk-proj-supercalifragilistic"


def test_ollama_provider_discovery_shape_matches_the_registry():
    """Unit-level contract of the Ollama adapter (no network: stub transport)."""
    payload = {"models": [
        {"name": "qwen3:8b", "model": "qwen3:8b", "size": 5_000_000_000,
         "details": {"parameter_size": "8.2B", "quantization_level": "Q4_K_M", "family": "qwen3"},
         "capabilities": ["completion", "tools"]},
        {"name": "moondream:latest", "model": "moondream:latest", "size": 2_000_000_000,
         "details": {"parameter_size": "1.8B", "quantization_level": "Q4_0"},
         "capabilities": ["completion", "vision"]}]}

    def handler(request):
        if request.url.path == "/api/tags":
            return httpx.Response(200, json=payload)
        if request.url.path == "/api/version":
            return httpx.Response(200, json={"version": "0.9.0"})
        return httpx.Response(404, json={"error": "no"})

    provider = OllamaProvider(base_url="http://ollama.invalid", transport=httpx.MockTransport(handler))
    records = asyncio.run(provider.discover_models())
    assert len(records) == 2, records
    by_id = {record["model_id"]: record for record in records}
    assert by_id["qwen3:8b"]["tools"] is True and by_id["qwen3:8b"]["vision"] is False, by_id
    assert by_id["moondream:latest"]["vision"] is True, by_id
    assert all(record["text"] is True for record in records), records
