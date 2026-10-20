"""Gate M2 measured against a real local OpenAI-compatible stub server.

Cloud APIs are not configured on this machine, so instead of pretending, this
suite starts a real HTTP server on ``127.0.0.1`` (uvicorn, random port) and drives
``OpenAICompatibleProvider`` over an actual socket: ``/models`` discovery, manual
model id when discovery is unsupported, chat completion, constrained (json_schema)
output, embeddings, bearer-token handling, 401 and 429 paths.

Any claim about the *public internet* stays ``BLOCKED_EXTERNAL``; everything here
is measured locally.
"""
from __future__ import annotations

import asyncio
import json
import socket
import threading
import time

import httpx
import pytest
from fastapi import FastAPI, Header, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.orm import sessionmaker

from hcis.model_control.providers import (OpenAICompatibleProvider, ProviderError,
                                           extract_content, extract_embeddings, extract_usage)
from hcis.model_control.registry import ModelRegistry, PlaintextSecretRejected
from hcis.model_control.secrets import InMemorySecretStore

VALID_KEY = "sk-stub-abcdefghijklmnopqrstuvwxyz"
BAD_KEY = "sk-stub-wrong-key-000000000000"
RECEIVED: list[dict] = []
COUNTER = {"chat": 0, "models": 0, "embeddings": 0}


def build_stub_app() -> FastAPI:
    app = FastAPI()

    def authorized(authorization: str | None) -> bool:
        return authorization == f"Bearer {VALID_KEY}"

    @app.get("/v1/models")
    async def models(authorization: str | None = Header(default=None)):
        COUNTER["models"] += 1
        RECEIVED.append({"path": "/v1/models", "authorization": authorization})
        if not authorized(authorization):
            return httpx.Response(401, json={"error": {"message": "invalid api key"}}) if False else \
                __import__("fastapi").responses.JSONResponse(
                    status_code=401, content={"error": {"message": "invalid api key"}})
        return {"object": "list", "data": [
            {"id": "gpt-4o", "object": "model", "created": 1, "owned_by": "stub"},
            {"id": "text-embedding-3-small", "object": "model", "created": 1, "owned_by": "stub"},
            {"id": "unknown-checkpoint", "object": "model", "created": 1, "owned_by": "stub"}]}

    @app.post("/v1/chat/completions")
    async def chat(request: Request, authorization: str | None = Header(default=None)):
        COUNTER["chat"] += 1
        body = await request.json()
        RECEIVED.append({"path": "/v1/chat/completions", "authorization": authorization, "body": body})
        if not authorized(authorization):
            return JSONResponse(status_code=401, content={"error": {"message": "invalid api key"}})
        if body.get("model") == "rate-limited-model":
            return JSONResponse(status_code=429, headers={"retry-after": "7"},
                                content={"error": {"message": "too many requests"}})
        schema = (body.get("response_format") or {}).get("json_schema") or {}
        if schema:
            content = json.dumps({"persons": [{"name": "張良", "role": "相"}]}, ensure_ascii=False)
        elif body.get("response_format", {}).get("type") == "json_object":
            content = '{"persons": []}'
        else:
            content = "STUB-COMPLETION"
        return {"id": "chatcmpl-stub", "object": "chat.completion", "model": body.get("model"),
                "choices": [{"index": 0, "message": {"role": "assistant", "content": content},
                             "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 17, "completion_tokens": 9,
                          "prompt_tokens_details": {"cached_tokens": 4}, "total_tokens": 26}}

    @app.post("/v1/embeddings")
    async def embeddings(request: Request, authorization: str | None = Header(default=None)):
        COUNTER["embeddings"] += 1
        body = await request.json()
        RECEIVED.append({"path": "/v1/embeddings", "authorization": authorization, "body": body})
        if not authorized(authorization):
            return JSONResponse(status_code=401, content={"error": {}})
        inputs = body.get("input") or []
        count = len(inputs) if isinstance(inputs, list) else 1
        return {"object": "list", "model": body.get("model"),
                "data": [{"object": "embedding", "index": i, "embedding": [0.1, 0.2, 0.3]}
                         for i in range(count)],
                "usage": {"prompt_tokens": 5, "total_tokens": 5}}

    # A second mount that deliberately has no usable /models listing: proves the
    # manual model-id path (M2 deny side).
    @app.get("/v1/nosvc/models")
    async def no_service():
        return JSONResponse(status_code=404, content={"error": {"message": "no listing here"}})

    return app


@pytest.fixture(scope="module")
def stub_server():
    import uvicorn
    app = build_stub_app()
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.time() + 20
    while not server.started and time.time() < deadline:
        time.sleep(0.05)
    assert server.started, "stub OpenAI-compatible server failed to start"
    base = f"http://127.0.0.1:{port}/v1"
    with httpx.Client(timeout=5) as client:
        assert client.get(f"{base}/models", headers={"Authorization": f"Bearer {VALID_KEY}"}).status_code == 200
    yield {"base_url": base, "received": RECEIVED, "counter": COUNTER}
    server.should_exit = True
    thread.join(timeout=10)
    RECEIVED.clear()
    for key in COUNTER:
        COUNTER[key] = 0


@pytest.fixture
def secrets():
    return InMemorySecretStore()


@pytest.fixture
def registry(secrets):
    return ModelRegistry(secret_store=secrets)


def provider(base_url, secret_ref=None, api_key=None, store=None, **kwargs):
    """Adapters resolve their secret through an injected SecretStore; passing the
    test store keeps the process-level vault untouched."""
    return OpenAICompatibleProvider(base_url=base_url, secret_ref=secret_ref, api_key=api_key,
                                    secret_store=store, timeout_ms=15000, **kwargs)


# --------------------------------------------------------------------------- #
# M2 — discovery / manual / completion / structured / auth
# --------------------------------------------------------------------------- #
def test_stub_serves_models_discovery_with_bearer_auth(stub_server, secrets):
    ref = secrets.put("hcis/provider/stub", VALID_KEY)
    data = asyncio.run(provider(stub_server["base_url"], secret_ref=ref, store=secrets).list_models())
    assert {m["id"] for m in data} == {"gpt-4o", "text-embedding-3-small", "unknown-checkpoint"}
    hit = [r for r in stub_server["received"] if r["path"] == "/v1/models"][-1]
    assert hit["authorization"] == f"Bearer {VALID_KEY}"
    records = asyncio.run(provider(stub_server["base_url"], secret_ref=ref, store=secrets).discover_models())
    by_id = {r["model_id"]: r for r in records}
    assert by_id["gpt-4o"]["context_length"] == 128000
    assert by_id["gpt-4o"]["capability_source"] == "BUILT_IN_REGISTRY"
    assert by_id["unknown-checkpoint"]["capability_source"] == "PROVIDER_METADATA"


def test_wrong_key_is_auth_error_not_silent_success(stub_server, secrets):
    ref = secrets.put("hcis/provider/stub-bad", BAD_KEY)
    health = asyncio.run(provider(stub_server["base_url"], secret_ref=ref, store=secrets).health_check())
    assert health.status == "AUTH_ERROR"
    with pytest.raises(ProviderError) as excinfo:
        asyncio.run(provider(stub_server["base_url"], secret_ref=ref, store=secrets).list_models())
    assert excinfo.value.code == "AUTH_ERROR" and excinfo.value.status == 401
    good = provider(stub_server["base_url"],
                    secret_ref=secrets.put("hcis/provider/stub-good", VALID_KEY), store=secrets)
    assert asyncio.run(good.health_check()).status == "READY"


def test_chat_completion_and_usage_are_measured(stub_server, secrets):
    ref = secrets.put("hcis/provider/stub", VALID_KEY)
    raw = asyncio.run(provider(stub_server["base_url"], secret_ref=ref, store=secrets).complete(
        {"model": "gpt-4o", "messages": [{"role": "user", "content": "ping"}], "max_tokens": 16}))
    assert extract_content("openai_compatible", raw) == "STUB-COMPLETION"
    usage = extract_usage("openai_compatible", raw)
    assert (usage["input_tokens"], usage["output_tokens"], usage["cached_tokens"]) == (17, 9, 4)
    assert usage["usage_unavailable"] is False


def test_structured_output_sends_json_schema_response_format(stub_server, secrets):
    ref = secrets.put("hcis/provider/stub", VALID_KEY)
    schema = {"type": "object", "properties": {"persons": {"type": "array"}}, "required": ["persons"]}
    raw = asyncio.run(provider(stub_server["base_url"], secret_ref=ref, store=secrets).structured_extract(
        {"model": "gpt-4o", "messages": [{"role": "user", "content": "抽出人名"}]}, schema))
    sent = [r for r in stub_server["received"] if r["path"] == "/v1/chat/completions"][-1]
    assert sent["body"]["response_format"]["type"] == "json_schema"
    assert sent["body"]["response_format"]["json_schema"]["schema"] == schema
    assert sent["body"]["response_format"]["json_schema"]["strict"] is True
    content = extract_content("openai_compatible", raw)
    assert json.loads(content)["persons"][0]["name"] == "張良"


def test_embeddings_endpoint_and_vector_normalisation(stub_server, secrets):
    ref = secrets.put("hcis/provider/stub", VALID_KEY)
    raw = asyncio.run(provider(stub_server["base_url"], secret_ref=ref, store=secrets).embed(
        {"model": "text-embedding-3-small", "input": ["諸葛亮", "臥龍"]}))
    vectors = extract_embeddings("openai_compatible", raw)
    assert len(vectors) == 2 and len(vectors[0]) == 3
    assert extract_usage("openai_compatible", raw)["input_tokens"] == 5


def test_rate_limit_path_is_classified(stub_server, secrets):
    ref = secrets.put("hcis/provider/stub", VALID_KEY)
    with pytest.raises(ProviderError) as excinfo:
        asyncio.run(provider(stub_server["base_url"], secret_ref=ref, store=secrets).complete(
            {"model": "rate-limited-model", "messages": [{"role": "user", "content": "x"}]}))
    assert excinfo.value.code == "RATE_LIMITED" and excinfo.value.status == 429
    assert excinfo.value.detail["retry_after"] == "7"
    health = asyncio.run(provider(stub_server["base_url"], secret_ref=ref, store=secrets,
                                 model_id="rate-limited-model").health_check())
    assert health.status == "READY"  # /models still answers; only the call is limited


def test_discovery_unsupported_falls_back_to_manual_model_id(stub_server, registry, session, secrets):
    """M2 deny/allow pair: no ``/models`` -> manual id flagged ``discovery=manual``."""
    host = stub_server["base_url"].rsplit("/v1", 1)[0]
    provider_profile = registry.create_provider(session, name="no-discovery",
                                               provider_type="openai_compatible",
                                               base_url=f"{host}/v1/nosvc", locality="CLOUD",
                                               secret=VALID_KEY)
    adapter = provider(f"{host}/v1/nosvc", secret_ref=provider_profile["secret_ref"], store=secrets)
    with pytest.raises(ProviderError) as excinfo:
        asyncio.run(adapter.list_models())
    assert excinfo.value.code == "DISCOVERY_UNSUPPORTED"
    assert provider(stub_server["base_url"], secret_ref=secrets.put("hcis/provider/stub", VALID_KEY),
                    store=secrets).base_url.endswith("/v1")
    manual = registry.register_manual_model(session, provider_profile["provider_id"], "custom-llm",
                                           capabilities={"text": True, "structured_output": True,
                                                         "json_schema": True},
                                           context_window=32768)
    assert manual["discovery"] == "manual"
    assert manual["capability_source"] == "USER_OVERRIDE"
    assert provider_profile["secret_ref"].startswith("memory://")
    assert "sk-stub-abcdefghijklmnopqrstuvwxyz" not in json.dumps(manual) + json.dumps(provider_profile)
    registry.set_provider_enabled(session, provider_profile["provider_id"], True)
    rebuilt = registry.build_provider(session, provider_profile["provider_id"],
                                     model_id="custom-llm", secret_store=secrets)
    assert rebuilt.secret_ref == provider_profile["secret_ref"]


def test_test_connection_reports_degraded_and_ready(stub_server, secrets):
    ref = secrets.put("hcis/provider/stub", VALID_KEY)
    report = asyncio.run(provider(stub_server["base_url"], secret_ref=ref, store=secrets,
                                 model_id="gpt-4o").test_connection())
    assert report["status"] == "READY"
    assert report["checks"]["discovery"]["ok"] and report["checks"]["completion"]["ok"]
    assert report["checks"]["auth"]["mode"] == "bearer"
    bad_ref = secrets.put("hcis/provider/stub-bad", BAD_KEY)
    bad = asyncio.run(provider(stub_server["base_url"], secret_ref=bad_ref, store=secrets).test_connection())
    assert bad["status"] == "AUTH_ERROR" and bad["checks"]["auth"]["status"] == 401


def test_multiple_saved_profiles_coexist_with_per_profile_secrets(stub_server, registry, session, secrets):
    a = registry.create_provider(session, name="provider-a", provider_type="openai_compatible",
                                base_url=stub_server["base_url"], locality="CLOUD", secret=VALID_KEY)
    b = registry.create_provider(session, name="provider-b", provider_type="openai_compatible",
                                base_url=stub_server["base_url"], locality="CLOUD", secret=BAD_KEY)
    c = registry.create_provider(session, name="provider-c", provider_type="ollama", locality="LOCAL")
    assert len({a["provider_id"], b["provider_id"], c["provider_id"]}) == 3
    assert len(registry.list_providers(session)) == 3
    for profile, expected in ((a, "READY"), (b, "AUTH_ERROR")):
        adapter = registry.build_provider(session, profile["provider_id"], secret_store=secrets)
        assert asyncio.run(adapter.health_check()).status == expected
    assert a["secret_ref"] != b["secret_ref"]
    assert secrets.get(a["secret_ref"]) == VALID_KEY and secrets.get(b["secret_ref"]) == BAD_KEY
    dumped = " ".join(str(row[0]) for row in session.execute(text(
        "SELECT secret_ref FROM provider_profiles")).all())
    assert VALID_KEY not in dumped and BAD_KEY not in dumped


def test_plaintext_key_is_never_accepted_into_the_database(session, registry):
    with pytest.raises(PlaintextSecretRejected):
        registry.create_provider(session, name="leaky", provider_type="openai_compatible",
                                 base_url="https://example.invalid/v1", locality="CLOUD",
                                 secret_ref=VALID_KEY)
    created = registry.create_provider(session, name="proper", provider_type="openai_compatible",
                                       base_url="https://example.invalid/v1", locality="CLOUD",
                                       secret=VALID_KEY)
    row = session.execute(text("SELECT secret_ref, base_url, name FROM provider_profiles WHERE id=:i"),
                         {"i": created["provider_id"]}).one()
    assert all(VALID_KEY not in str(value) for value in row)
    rotated = registry.set_secret(session, created["provider_id"], "sk-stub-rotatedvalue12345678")
    assert rotated["configured"] is True
    assert registry.secrets().get(rotated["secret_ref"]) == "sk-stub-rotatedvalue12345678"
    status = registry.secret_status(session, created["provider_id"])
    assert "sk-stub-rotatedvalue12345678" not in json.dumps(status)
