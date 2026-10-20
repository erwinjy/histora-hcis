"""HTTP layer tests for the Model Control Center routers (/models and /model-control).

Run against the real FastAPI app objects with the workspace session overridden, so
what is checked is the endpoint behaviour a UI would see — including the rule that
no response ever contains an API key.
"""
from __future__ import annotations

import os
import tempfile
import uuid
from pathlib import Path

os.environ.setdefault("HCIS_APP_CONFIG_DIR", str(Path(tempfile.mkdtemp(prefix="hcis-mc-api-"))))

import pytest  # noqa: E402
from fastapi import FastAPI  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from hcis.api.deps import get_session  # noqa: E402
from hcis.api.routes.model_control import router as model_control_router  # noqa: E402
from hcis.api.routes.models import router as models_router  # noqa: E402

OLLAMA_URL = os.environ.get("HCIS_OLLAMA_BASE_URL", "http://127.0.0.1:11434")


@pytest.fixture
def client(session):
    app = FastAPI()
    app.include_router(models_router)
    app.include_router(model_control_router)
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as test_client:
        yield test_client
    session.rollback()


def ollama_available() -> bool:
    import httpx
    try:
        return httpx.get(f"{OLLAMA_URL}/api/tags", timeout=5).status_code == 200
    except Exception:
        return False


def create_mock_provider(client, name="mock-main"):
    response = client.post("/models/providers", json={
        "name": name, "provider_type": "mock", "base_url": f"mock://{name}",
        "locality": "LOCAL", "timeout_ms": 60000, "max_concurrency": 2})
    assert response.status_code == 201, response.text
    return response.json()


# --------------------------------------------------------------------------- #
# providers
# --------------------------------------------------------------------------- #
def test_provider_crud_over_http_never_echoes_a_secret(client):
    created = create_mock_provider(client)
    assert created["secret_ref"] is None and created["secret_configured"] is False
    put = client.put(f"/models/providers/{created['provider_id']}/secret",
                     json={"api_key": "sk-httptest-abcdefghijklmnop"})
    assert put.status_code == 200, put.text
    body = put.json()
    assert body["configured"] is True and "sk-httptest-abcdefghijklmnop" not in body["secret_ref"]
    assert "sk-httptest-abcdefghijklmnop" not in put.text
    fetched = client.get(f"/models/providers/{created['provider_id']}").json()
    assert fetched["secret_configured"] is True and "sk-httptest-abcdefghijklmnop" not in fetched["base_url"]
    listed = client.get("/models/providers").json()["providers"]
    assert "sk-httptest-abcdefghijklmnop" not in str(listed)
    patched = client.patch(f"/models/providers/{created['provider_id']}",
                          json={"display_name": "本地模型", "timeout_ms": 30000}).json()
    assert patched["timeout_ms"] == 30000 and patched["display_name"] == "本地模型"
    disabled = client.post(f"/models/providers/{created['provider_id']}/enable",
                           json={"enabled": False}).json()
    assert disabled["enabled"] is False
    enabled = client.post(f"/models/providers/{created['provider_id']}/enable",
                          json={"enabled": True}).json()
    assert enabled["enabled"] is True
    deleted = client.delete(f"/models/providers/{created['provider_id']}").json()
    assert deleted["status"] == "DELETED" and deleted["secret_forgotten"] is True
    assert client.get(f"/models/providers/{created['provider_id']}").status_code == 400
    assert client.get("/models/types").json()["provider_types"]


def test_provider_type_validation_is_a_400_not_a_silent_accept(client):
    bad = client.post("/models/providers", json={"name": "x", "provider_type": "not_a_type"})
    assert bad.status_code == 400
    assert bad.json()["detail"]["code"] == "UNSUPPORTED_PROVIDER_TYPE"
    good = client.post("/models/providers", json={"name": "y", "provider_type": "gemini",
                                                 "locality": "CLOUD"})
    assert good.status_code == 201 and good.json()["provider_type"] == "gemini"


def test_plaintext_key_in_secret_ref_field_is_rejected_over_http(client):
    response = client.post("/models/providers", json={
        "name": "leaky", "provider_type": "openai_compatible", "locality": "CLOUD",
        "base_url": "https://x.invalid/v1", "secret_ref": "sk-httptest-abcdefghijklmnop"})
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "PLAINTEXT_SECRET_REJECTED"


# --------------------------------------------------------------------------- #
# discovery + models
# --------------------------------------------------------------------------- #
@pytest.mark.skipif(not ollama_available(), reason="BLOCKED_EXTERNAL: no Ollama at 127.0.0.1:11434")
def test_ollama_discovery_endpoint_returns_real_installed_models(client):
    payload = client.get("/models/ollama/discover").json()
    assert payload["status"] == "READY", payload
    assert len(payload["models"]) >= 2
    first = payload["models"][0]
    assert {"model_id", "size_bytes", "parameter_size", "quantization", "modified_at",
            "context_length", "capabilities", "capability_source"} <= set(first)
    assert first["capability_source"] == "PROVIDER_METADATA"


@pytest.mark.skipif(not ollama_available(), reason="BLOCKED_EXTERNAL: no Ollama at 127.0.0.1:11434")
def test_persisted_discovery_and_model_selection_through_the_api(client):
    provider = client.post("/models/providers", json={"name": "ollama-http", "provider_type": "ollama",
                                                     "base_url": OLLAMA_URL, "locality": "LOCAL",
                                                     "timeout_ms": 300000}).json()
    discovered = client.post(f"/models/providers/{provider['provider_id']}/discover").json()
    assert discovered["status"] == "READY" and discovered["count"] >= 2
    models = client.get("/models/profiles", params={"provider_id": provider["provider_id"]}).json()["models"]
    assert len(models) == discovered["count"]
    target = models[0]
    patched = client.post(f"/models/profiles/{target['model_profile_id']}/enable",
                          json={"enabled": False}).json()
    assert patched["enabled"] is False
    remaining = client.get("/models/profiles", params={"provider_id": provider["provider_id"],
                                                     "enabled_only": True}).json()["models"]
    assert len(remaining) == len(models) - 1
    health = client.get(f"/models/providers/{provider['provider_id']}/health").json()
    assert health["status"] == "READY" and health["latency_ms"] is not None


def test_manual_model_registration_and_capability_override(client):
    provider = create_mock_provider(client, name="mock-manual")
    manual = client.post("/models/profiles/manual", json={
        "provider_id": provider["provider_id"], "model_id": "hand-added",
        "capabilities": {"text": True, "vision": False}, "context_window": 7000}).json()
    assert manual["discovery"] == "manual" and manual["capability_source"] == "USER_OVERRIDE"
    assert manual["capabilities"]["vision"] is False
    patched = client.patch(f"/models/profiles/{manual['model_profile_id']}/capabilities",
                          json={"capabilities": {"text": True, "vision": True},
                                "source": "USER_OVERRIDE", "context_window": 8000}).json()
    assert patched["capabilities"]["vision"] is True and patched["context_window"] == 8000
    priced = client.put(f"/models/profiles/{manual['model_profile_id']}/pricing",
                        json={"pricing": {"input_per_million": 1.0, "output_per_million": 2.0}}).json()
    assert priced["pricing"]["input_per_million"] == 1.0


# --------------------------------------------------------------------------- #
# routing / tasks / budget / usage over HTTP
# --------------------------------------------------------------------------- #
def routing_setup(client):
    provider = create_mock_provider(client, name="mock-routing")
    model = client.post("/models/profiles/manual", json={
        "provider_id": provider["provider_id"], "model_id": "qwen3:8b",
        "capabilities": {"text": True, "structured_output": True, "json_schema": True},
        "tier": 1}).json()
    policy = client.put(f"/model-control/routing/{model['model_id'] and 'ENTITY_EXTRACTION'}",
                        json={"mode": "AUTO", "primary_model_profile_id": model["model_profile_id"],
                              "required_capabilities": ["text"]}).json()
    return provider, model, policy


def test_routing_policy_round_trip_and_task_class_coverage(client):
    listed = client.get("/model-control/routing").json()
    assert "ENTITY_EXTRACTION" in listed["task_classes"]
    assert len(listed["policies"]) == 14, "every RC0 task class must be visible in the routing table"
    provider, model, policy = routing_setup(client)
    assert policy["mode"] == "AUTO"
    fetched = client.get("/model-control/routing/ENTITY_EXTRACTION").json()
    assert fetched["primary_model_profile_id"] == model["model_profile_id"]
    bad = client.put("/model-control/routing/ENTITY_EXTRACTION", json={"mode": "TELEPATHY"})
    assert bad.status_code == 400 and bad.json()["detail"]["code"] == "INVALID_ROUTING_MODE"
    unknown = client.put("/model-control/routing/NOT_A_TASK", json={"mode": "AUTO"})
    assert unknown.status_code == 400 and unknown.json()["detail"]["code"] == "UNKNOWN_TASK_CLASS"
    missing = client.get("/model-control/routing/PLACE_RESOLUTION")
    assert missing.status_code == 200 or missing.status_code == 404


def test_task_run_endpoint_returns_attribution_and_records_usage(client):
    provider, model, _ = routing_setup(client)
    response = client.post("/model-control/tasks/run", json={
        "task_class": "ENTITY_EXTRACTION", "privacy_class": "LOCAL_ONLY",
        "required_capabilities": ["text"], "prompt_name": "entities_http",
        "payload": {"text": "張良從高祖"}})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "SUCCEEDED" and body["output_valid"] is True
    assert body["model_profile_id"] == model["model_profile_id"] and body["model_id"] == "qwen3:8b"
    assert body["provider_id"] == provider["provider_id"] and body["locality"] == "LOCAL"
    assert {"prompt_version", "rule_version", "extraction_run_id", "artifact_id",
            "request_id"} <= set(body) and all(body[k] for k in ("prompt_version", "rule_version",
                                                                "extraction_run_id", "artifact_id"))
    calls = client.get("/model-control/calls", params={"task_class": "ENTITY_EXTRACTION"}).json()["calls"]
    assert calls and calls[0]["metadata"]["model_id"] == "qwen3:8b"
    assert calls[0]["usage_unavailable"] is False and calls[0]["input_tokens"] > 0
    usage = client.get("/model-control/usage", params={"scope": "today"}).json()
    assert usage["totals"]["calls"] >= 1 and usage["per_task"]["ENTITY_EXTRACTION"]["calls"] >= 1
    runs = client.get("/model-control/derivations", params={"task_class": "ENTITY_EXTRACTION"}).json()
    assert runs["extraction_runs"][0]["extraction_run_id"] == body["extraction_run_id"]
    prompts = client.get("/model-control/prompts", params={"task_class": "ENTITY_EXTRACTION"}).json()
    assert any(p["name"] == "entities_http" for p in prompts["prompts"])


def test_local_only_cloud_attempt_returns_403_and_blocks_the_run(client):
    client.post("/models/providers", json={"name": "cloud-http", "provider_type": "openai_compatible",
                                          "base_url": "https://127.0.0.1:9/v1", "locality": "CLOUD",
                                          "api_key": "sk-httptest-abcdefghijklmnop"})
    cloud_model = client.post("/models/profiles/manual", json={
        "provider_id": [p["provider_id"] for p in client.get("/models/providers").json()["providers"]
                        if p["name"] == "cloud-http"][0],
        "model_id": "gpt-4o", "capabilities": {"text": True}}).json()
    response = client.post("/model-control/tasks/run", json={
        "task_class": "CLAIM_EXTRACTION", "privacy_class": "LOCAL_ONLY",
        "required_capabilities": ["text"], "payload": {"text": "機密"},
        "model_profile_id": cloud_model["model_profile_id"]})
    assert response.status_code == 403, response.text
    assert response.json()["detail"]["code"] == "BLOCKED_PRIVACY_POLICY"
    blocked = client.get("/model-control/calls", params={"status": "BLOCKED_PRIVACY_POLICY"}).json()["calls"]
    assert blocked and blocked[0]["task_class"] == "CLAIM_EXTRACTION"


def test_capability_mismatch_returns_415_with_no_request(client):
    provider = create_mock_provider(client, name="mock-vision")
    text_only = client.post("/models/profiles/manual", json={
        "provider_id": provider["provider_id"], "model_id": "text-only",
        "capabilities": {"text": True}}).json()
    response = client.post("/model-control/tasks/run", json={
        "task_class": "STRUCTURE_RECONSTRUCTION", "privacy_class": "LOCAL_ONLY",
        "required_capabilities": ["text"], "images": ["ZglCg=="],
        "payload": {"text": "掃描頁"}, "model_profile_id": text_only["model_profile_id"]})
    assert response.status_code == 415, response.text
    detail = response.json()["detail"]
    assert detail["code"] == "CAPABILITY_MISMATCH" and detail["detail"]["missing"] == ["vision"]


def test_budget_endpoints_block_cloud_and_report_spend(client):
    put = client.put("/model-control/budget", json={"scope": "GLOBAL", "cloud_allowed": False,
                                                   "daily_usd_limit": 1.0, "monthly_usd_limit": 5.0})
    assert put.status_code == 200
    policy = put.json()
    assert policy["cloud_allowed"] is False and policy["daily_usd_limit"] == 1.0
    listed = client.get("/model-control/budget").json()
    assert listed["policies"] and listed["spend"]["today_cloud"]["cost"] == 0.0
    decision = client.post("/model-control/budget/evaluate",
                           params={"locality": "CLOUD", "task_class": "RESEARCH_SYNTHESIS"}).json()
    assert decision["blocked"] == "CLOUD_DISABLED" and decision["allowed"] is False
    local_decision = client.post("/model-control/budget/evaluate",
                                params={"locality": "LOCAL"}).json()
    assert local_decision["blocked"] is None and local_decision["allowed"] is True
    assert client.put("/model-control/budget", json={"scope": "TASK"}).status_code == 400


def test_routing_decision_endpoint_explains_the_ordering(client):
    routing_setup(client)
    decision = client.get("/model-control/routing/RESEARCH_SYNTHESIS/decision",
                         params={"privacy_class": "LOCAL_ONLY", "text": "資治通鑑" * 20,
                                "complexity": 90}).json()
    assert decision["ordering_keys"][:4] == ["privacy", "capability", "health", "task_policy"]
    assert decision["target_tier"] == 2 and decision["blocked"] is None
    assert decision["candidates"], decision
    assert "reasons" in decision["candidates"][0]
    local_only = client.get("/model-control/routing/RESEARCH_SYNTHESIS/decision",
                            params={"privacy_class": "LOCAL_ONLY", "complexity": 10}).json()
    assert all(c["locality"] == "LOCAL" for c in local_only["candidates"])


def test_benchmark_and_stale_endpoints_are_wired(client):
    provider, model, _ = routing_setup(client)
    runs = client.get("/model-control/benchmarks").json()
    assert runs["epistemic_status"] == "ROUTING_SIGNAL_NOT_HISTORICAL_TRUTH"
    missing = client.post("/model-control/benchmarks/run", params={"model_profile_id": ""})
    assert missing.status_code == 400
    stale = client.post("/model-control/derivations/stale", json={"derived_ref": "nope:1",
                                                                 "reason": "MODEL_CHANGED"})
    assert stale.status_code == 404
    accepted = client.post("/model-control/prompts", json={"task_class": "ENTITY_EXTRACTION",
                                                          "name": "entities_v2",
                                                          "content": "抽出人名：{text}"})
    assert accepted.status_code == 201 and accepted.json()["sha256"]
    body = client.get("/model-control/prompts").json()["prompts"]
    assert any(p["name"] == "entities_v2" for p in body)


def test_secrets_status_reports_the_store_and_never_the_value(client):
    """GATE M12/M0: the settings screen's "where does my key live" answer is one endpoint."""
    from hcis.api.routes import models as models_routes
    from hcis.model_control.secrets import InMemorySecretStore

    key = "sk-status-abcdefghijklmnop"
    created = create_mock_provider(client, name="mock-status")
    before = client.get("/models/secrets/status").json()
    assert before["providers_with_secrets"] == 0 and before["refs"] == []

    put = client.put(f"/models/providers/{created['provider_id']}/secret", json={"api_key": key})
    assert put.status_code == 200, put.text
    stored_ref = put.json()["secret_ref"]

    monkey = models_routes.registry
    original = monkey.secret_store
    try:
        monkey.secret_store = InMemorySecretStore()
        local = client.get("/models/secrets/status")
        assert local.status_code == 200
        payload = local.json()
        assert key not in local.text
        assert payload["persistent"] is False
        assert "NOT persisted" in payload["note"]
        assert payload["backend"] == "InMemorySecretStore"
        assert payload["providers_with_secrets"] == 1
        row = payload["refs"][0]
        assert row["provider_id"] == created["provider_id"]
        assert row["ref"] == stored_ref
        assert row["scheme"] == str(stored_ref).split("://", 1)[0]

        monkey.secret_store = original
        real = client.get("/models/secrets/status").json()
        assert real["persistent"] is True
        assert "NOT persisted" not in real["note"]
        assert key not in str(real)
    finally:
        monkey.secret_store = original
