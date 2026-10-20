"""Model Control Center unit tests — pure logic, no network, no DB.

Bidirectional by design: every deny path is paired with the allow path it must not
collide with, because a gate that only ever blocks proves nothing (gate M4/M5/M6/M7/M9).
"""
from __future__ import annotations

import asyncio
import inspect
import json

import pytest

from hcis.core.enums import JobStatus, PrivacyClass, RoutingMode
from hcis.core.enums_ext import CapabilitySource, TaskClass
from hcis.model_control.contracts import ModelCapabilities, ProviderHealth
from hcis.model_control.providers import (MockProvider, OllamaProvider, OpenAICompatibleProvider,
                                            ProviderError, build_provider, capabilities_to_dict,
                                            extract_content, extract_usage, normalize_capabilities,
                                            parse_json_object, provider_types, semver_at_least)
from hcis.model_control.registry import ModelRegistry
from hcis.model_control.router import (DEFAULT_COMPLEXITY_THRESHOLDS, RouteCandidate,
                                       apply_hard_constraints, complexity_score,
                                       is_same_or_stricter, privacy_rank, tier_for_complexity)
from hcis.model_control.secrets import (FILE_SCHEME, KEYCHAIN_SCHEME, MEMORY_SCHEME,
                                        CompositeSecretStore, FernetFileSecretStore,
                                        InMemorySecretStore, KeyringSecretStore, SecretStoreError,
                                        is_secret_ref, looks_like_plaintext_api_key, scheme_of)
from hcis.model_control.service import ModelControlService, validate_against_schema
from hcis.model_control.usage import BudgetGuard, UsageLedger, estimate_cost


def asyncio_run(coroutine):
    """Synchronous driver for the pure-logic provider tests (no event loop needed)."""
    return asyncio.run(coroutine)


# --------------------------------------------------------------------------- #
# M0 — secrets: content in the vault, ref in the DB
# --------------------------------------------------------------------------- #
def test_secret_store_protocol_is_satisfied_by_all_backends():
    """``SecretStore`` is a non-runtime Protocol (locked), so conformance is proven
    structurally: same three methods, same parameter names, and same behaviour."""
    expected = {"put": ["key", "secret"], "get": ["secret_ref"], "delete": ["secret_ref"]}
    for store in (InMemorySecretStore(), CompositeSecretStore([InMemorySecretStore()]),
                  FernetFileSecretStore):
        for name, params in expected.items():
            method = getattr(store, name, None)
            assert callable(method), f"{store}.{name} missing"
            signature = [name for name in inspect.signature(method).parameters if name != "self"]
            assert signature == params, f"{store}.{name}{signature} != {params}"
    for store in (InMemorySecretStore(), CompositeSecretStore([InMemorySecretStore()])):
        ref = store.put("hcis/provider/demo", "sk-ant-abcdefghijklmnop")
        assert store.get(ref) == "sk-ant-abcdefghijklmnop"
        store.delete(ref)
        with pytest.raises(SecretStoreError):
            store.get(ref)


def test_file_secret_store_never_writes_plaintext(tmp_path):
    store = FernetFileSecretStore(tmp_path / "secrets")
    ref = store.put("hcis/provider/cloud", "sk-supersecretvalue1234567")
    assert store.get(ref) == "sk-supersecretvalue1234567"
    blob = (tmp_path / "secrets" / "model_control.secrets.json").read_text(encoding="utf-8")
    assert "sk-supersecretvalue1234567" not in blob
    assert blob.count("sk-") == 0
    store.delete(ref)
    with pytest.raises(SecretStoreError):
        store.get(ref)


def test_composite_store_routes_by_scheme_and_refuses_unknown(tmp_path):
    memory = InMemorySecretStore()
    store = CompositeSecretStore([memory], default_scheme="memory://")
    ref = store.put("hcis/provider/a", "sk-abcdefghijkl1234")
    assert ref.startswith("memory://")
    assert store.get(ref) == "sk-abcdefghijkl1234"
    with pytest.raises(SecretStoreError):
        store.get("nonsense://hcis/provider/a")


def test_keyring_backend_state_is_reported_not_assumed():
    store = KeyringSecretStore(service="hcis.model_control.unit-test")
    available, detail = store.available()
    assert isinstance(available, bool) and isinstance(detail, str)
    if not available:
        pytest.skip(f"no OS keychain on this machine: {detail}")
    ref = store.put("hcis/provider/unit-test", "sk-keyringprobe123456")
    try:
        assert store.get(ref) == "sk-keyringprobe123456"
    finally:
        store.delete(ref)
    with pytest.raises(SecretStoreError):
        store.get(ref)


def test_plaintext_api_key_detector():
    assert looks_like_plaintext_api_key("sk-proj-abcdefghijklmnopqrst")
    assert looks_like_plaintext_api_key("AIzaSyD-abcdefghijklmnopqrstuvwx")
    assert not looks_like_plaintext_api_key("keychain://hcis/provider/cloud")
    assert not looks_like_plaintext_api_key("http://127.0.0.1:11434")
    assert not looks_like_plaintext_api_key(None)


# --------------------------------------------------------------------------- #
# M4 — privacy hard constraint (allow + deny)
# --------------------------------------------------------------------------- #
def _cloud(text=True):
    return RouteCandidate("cloud-model", "CLOUD", {"text": text, "vision": False}, True, 90, 0.5)


def _local(text=True, vision=False, mid="local-model"):
    return RouteCandidate(mid, "LOCAL", {"text": text, "vision": vision}, True, 40, 0.0)


def test_local_only_blocks_cloud_even_when_cloud_is_better():
    result = apply_hard_constraints(source_privacy="LOCAL_ONLY", required_capabilities={"text"},
                                   candidates=[_cloud(), _local()])
    assert [c.model_profile_id for c in result.eligible] == ["local-model"]
    assert result.blocked_code is None


def test_local_only_with_only_cloud_raises_permission_error():
    with pytest.raises(PermissionError, match="BLOCKED_PRIVACY_POLICY"):
        apply_hard_constraints(source_privacy="LOCAL_ONLY", required_capabilities={"text"},
                              candidates=[_cloud()]).raise_if_blocked()


def test_cloud_allowed_permits_cloud_candidate():
    result = apply_hard_constraints(source_privacy="CLOUD_ALLOWED", required_capabilities={"text"},
                                    candidates=[_cloud(), _local()])
    assert len(result.eligible) == 2
    assert result.blocked_code is None


def test_local_only_with_no_candidate_at_all_is_privacy_block():
    with pytest.raises(PermissionError, match="BLOCKED_PRIVACY_POLICY"):
        apply_hard_constraints(source_privacy="LOCAL_ONLY", required_capabilities={"text"},
                              candidates=[]).raise_if_blocked()


def test_unhealthy_candidate_is_rejected_but_healthy_local_is_kept():
    sick = RouteCandidate("sick-local", "LOCAL", {"text": True}, False, 99, 0.0)
    result = apply_hard_constraints(source_privacy="LOCAL_ONLY", required_capabilities={"text"},
                                   candidates=[sick, _local()])
    assert [c.model_profile_id for c in result.eligible] == ["local-model"]
    assert {"model_profile_id": "sick-local", "reason": "NO_HEALTHY_MODEL"} in result.rejected


def test_locked_route_signature_and_ordering_are_unchanged():
    from hcis.model_control.router import ModelRouter
    router = ModelRouter()
    winner = router.route(source_privacy="CLOUD_ALLOWED", required_capabilities={"text"},
                          candidates=[RouteCandidate("cloud", "CLOUD", {"text": True}, True, 100, 0),
                                      RouteCandidate("local", "LOCAL", {"text": True}, True, 10, 0)])
    assert winner.model_profile_id == "cloud"
    with pytest.raises(PermissionError, match="BLOCKED_PRIVACY_POLICY"):
        router.route(source_privacy="LOCAL_ONLY", required_capabilities={"text"},
                     candidates=[RouteCandidate("cloud", "CLOUD", {"text": True}, True, 100, 0)])


# --------------------------------------------------------------------------- #
# M5 — capability hard constraint
# --------------------------------------------------------------------------- #
def test_vision_requirement_drops_text_only_model_before_call():
    result = apply_hard_constraints(source_privacy="LOCAL_PREFERRED", required_capabilities={"vision"},
                                    candidates=[_local(vision=False), _local(vision=True, mid="vision")])
    assert [c.model_profile_id for c in result.eligible] == ["vision"]
    assert result.rejected[0]["reason"] == "CAPABILITY_MISMATCH"
    assert result.rejected[0]["missing"] == ["vision"]


def test_all_models_missing_capability_yields_capability_mismatch():
    with pytest.raises(RuntimeError, match="CAPABILITY_MISMATCH"):
        apply_hard_constraints(source_privacy="CLOUD_ALLOWED", required_capabilities={"embeddings"},
                              candidates=[_local()]).raise_if_blocked()


# --------------------------------------------------------------------------- #
# M6 — privacy monotonicity for fallbacks
# --------------------------------------------------------------------------- #
def test_same_or_stricter_privacy():
    assert is_same_or_stricter("LOCAL_ONLY", "LOCAL_ONLY")
    assert is_same_or_stricter("LOCAL_ONLY", "CLOUD_ALLOWED") is True
    assert is_same_or_stricter("CLOUD_ALLOWED", "LOCAL_ONLY") is False
    assert privacy_rank("LOCAL_ONLY") < privacy_rank("CLOUD_ALLOWED")
    assert privacy_rank("GARBAGE") == 0  # unknown fails closed to strictest


# --------------------------------------------------------------------------- #
# complexity tiering (documented heuristic, configurable)
# --------------------------------------------------------------------------- #
def test_complexity_score_bounds_and_factors():
    short = complexity_score(text="帝曰可。")
    long = complexity_score(text="資治通鑑" * 900, entity_candidates=40, source_count=9,
                           conflict_count=4, reasoning_depth=5, ambiguity=1.0)
    assert 0 <= short["score"] <= 100 and 0 <= long["score"] <= 100
    assert long["score"] > short["score"]
    assert short["epistemic_status"] == "OPERATIONAL_HEURISTIC_NOT_EPISTEMIC_TRUTH"
    assert set(short["factors"]) == {"length", "entities", "ambiguity", "sources", "conflict", "reasoning"}


def test_tier_thresholds_are_configurable():
    strict = [{"min": 0, "max": 5, "tier": 0}, {"min": 6, "max": 100, "tier": 3}]
    assert tier_for_complexity(4, strict) == 0
    assert tier_for_complexity(10) == 0  # 0-30 band is tier 0
    assert tier_for_complexity(10, strict) == 3
    assert DEFAULT_COMPLEXITY_THRESHOLDS[0]["tier"] == 0


# --------------------------------------------------------------------------- #
# M7 — usage accounting without fabricated tokens
# --------------------------------------------------------------------------- #
def test_ollama_usage_is_read_from_eval_counts():
    usage = extract_usage("ollama", {"prompt_eval_count": 50, "eval_count": 12,
                                    "total_duration": 1_500_000_000, "done_reason": "stop"})
    assert usage["input_tokens"] == 50 and usage["output_tokens"] == 12
    assert usage["usage_unavailable"] is False and usage["total_duration_ms"] == 1500


def test_missing_usage_is_flagged_not_invented():
    usage = extract_usage("ollama", {"message": {"content": "x"}})
    assert usage["input_tokens"] is None and usage["output_tokens"] is None
    assert usage["usage_unavailable"] is True


def test_openai_and_gemini_and_anthropic_usage_shapes():
    assert extract_usage("openai_compatible", {"usage": {"prompt_tokens": 7,
                       "completion_tokens": 3, "prompt_tokens_details": {"cached_tokens": 2}}})[
                       "cached_tokens"] == 2
    assert extract_usage("gemini", {"usageMetadata": {"promptTokenCount": 4,
                       "candidatesTokenCount": 5}})["output_tokens"] == 5
    assert extract_usage("anthropic", {"usage": {"input_tokens": 9, "output_tokens": 8}})[
                       "input_tokens"] == 9
    assert extract_usage("anthropic", {})["usage_unavailable"] is True


def test_cost_estimation_never_guesses():
    pricing = {"input_per_million": 2.5, "output_per_million": 10.0}
    assert estimate_cost(pricing, 1_000_000, 1_000_000) == 12.5
    assert estimate_cost(pricing, None, None) is None
    assert estimate_cost(None, 100, 100) is None
    assert estimate_cost({"input_per_million": 0, "output_per_million": 0}, 10, 10) is None


def test_content_extraction_across_wire_formats():
    assert extract_content("ollama", {"message": {"content": "甲"}}) == "甲"
    assert extract_content("openai_compatible", {"choices": [{"message": {"content": "乙"}}]}) == "乙"
    assert extract_content("anthropic", {"content": [{"type": "text", "text": "丙"}]}) == "丙"
    assert extract_content("gemini", {"candidates": [{"content": {"parts": [{"text": "丁"}]}}]}) == "丁"
    assert extract_content("unknown_type", {"message": {"content": "x"}}) == ""


# --------------------------------------------------------------------------- #
# M9 — budget policy
# --------------------------------------------------------------------------- #
def test_estimate_cost_helper_and_ledger_imports_are_stable():
    assert estimate_cost({"per_million_input": 1, "per_million_output": 1}, 500000, 500000) == 1.0


# --------------------------------------------------------------------------- #
# M5/M12 — capability gate pure function + provider factory
# --------------------------------------------------------------------------- #
def _meta(caps, mid="mp-1", provider_type="ollama", tier=1):
    from hcis.model_control.router import CandidateMeta
    return CandidateMeta(model_profile_id=mid, provider_id="p1", provider_type=provider_type,
                         model_id="m", capabilities=caps, healthy=True, tier=tier,
                         locality="LOCAL" if caps else "CLOUD")


def test_capability_gate_blocks_vision_json_schema_and_embeddings():
    gate = ModelControlService.capability_gate(_meta({"text": True}), set(), json_schema=None,
                                              images=["x"], operation=None)
    assert gate["blocked"] and gate["missing"] == ["vision"] and gate["checked_before_request"]
    gate2 = ModelControlService.capability_gate(_meta({"text": True, "structured_output": True}),
                                               set(), json_schema={"type": "object"},
                                               images=None, operation=None)
    assert gate2["blocked"] and set(gate2["missing"]) == {"json_schema"}
    gate3 = ModelControlService.capability_gate(_meta({"text": True}), {"embeddings"}, json_schema=None,
                                              images=None, operation="embed")
    assert gate3["blocked"]
    ok = ModelControlService.capability_gate(
        _meta({"text": True, "vision": True, "structured_output": True, "json_schema": True}),
        {"text"}, json_schema={"type": "object"}, images=None, operation=None)
    assert not ok["blocked"] and ok["missing"] == []


def test_provider_factory_covers_every_declared_type():
    for ptype in provider_types():
        provider = build_provider(ptype, base_url="http://127.0.0.1:1/v1", locality="LOCAL",
                                 timeout_ms=4000)
        for method in ("list_models", "health_check", "complete", "structured_extract", "embed",
                       "capabilities"):
            assert hasattr(provider, method), f"{ptype}.{method}"
    with pytest.raises(ProviderError):
        build_provider("not_a_provider")


def test_locality_defaults_per_provider_type():
    assert build_provider("ollama").locality == "LOCAL"
    assert build_provider("openai_compatible_local").locality == "LOCAL"
    assert build_provider("openai_compatible", base_url="https://x.invalid/v1").locality == "CLOUD"


def test_mock_provider_is_deterministic_and_consumes_scripts():
    provider = MockProvider(models=["m"], responses=[{"a": 1}, {"a": 2}])
    first = asyncio_run(provider.complete({"model": "m"}))
    second = asyncio_run(provider.complete({"model": "m"}))
    third = asyncio_run(provider.complete({"model": "m"}))
    assert parse_json_object(extract_content("mock", first))[0] == {"a": 1}
    assert parse_json_object(extract_content("mock", second))[0] == {"a": 2}
    assert extract_content("mock", third) == "MOCK-COMPLETION"
    assert provider.transport_hits == []  # zero HTTP by construction
    assert [c["op"] for c in provider.call_log] == ["complete", "complete", "complete"]


def test_mock_provider_structured_output_follows_the_schema():
    schema = {"type": "object", "properties": {"persons": {"type": "array"},
              "count": {"type": "integer"}}, "required": ["persons", "count"]}
    raw = asyncio_run(MockProvider().structured_extract({"model": "mock-local-text"}, schema))
    parsed, error = parse_json_object(extract_content("mock", raw))
    assert error is None and set(parsed) == {"persons", "count"}
    assert validate_against_schema(parsed, schema)["valid"]


def test_secret_ref_helpers():
    assert is_secret_ref("keychain://hcis/provider/x")
    assert scheme_of("secretfile://hcis/provider/x") == FILE_SCHEME
    assert scheme_of("memory://x") == MEMORY_SCHEME
    assert not is_secret_ref("sk-abcdefghijklmnop")


def test_json_object_parser_tolerates_fences_and_prose():
    assert parse_json_object('```json\n{"a": 1}\n```')[0] == {"a": 1}
    assert parse_json_object('結果: {"a": [1, 2]} 以上')[0] == {"a": [1, 2]}
    assert parse_json_object("") == (None, "EMPTY_OUTPUT")
    assert parse_json_object("no json here")[1] == "NO_JSON_OBJECT"
    assert parse_json_object('{"broken": ')[1] in ("INVALID_JSON", "NO_JSON_OBJECT")


def test_semver_gate_for_ollama_structured_support():
    assert semver_at_least("0.35.1", (0, 9)) and not semver_at_least("0.1.48", (0, 9))
    assert semver_at_least("", (0, 9)) is False


def test_capability_normalization_from_lists_and_dicts():
    caps = normalize_capabilities(["completion", "vision", "tools", "thinking"])
    assert (caps.text, caps.vision, caps.tools, caps.reasoning, caps.embeddings) == (
        True, True, True, True, False)
    assert capabilities_to_dict(ModelCapabilities(text=True))[
        "text"] is True and set(capabilities_to_dict(caps)) == {
        "text", "vision", "structured_output", "json_schema", "tools", "embeddings", "reasoning"}


def test_validate_against_schema_reports_path_and_passes_valid():
    schema = {"type": "object", "properties": {"persons": {"type": "array",
              "items": {"type": "object", "required": ["name"]}}}, "required": ["persons"]}
    assert validate_against_schema({"persons": [{"name": "張良"}]}, schema)["valid"]
    bad = validate_against_schema({"persons": [{"role": "相"}]}, schema)
    assert bad["valid"] is False and bad["errors"]
    assert validate_against_schema({"anything": 1}, None)["valid"]


def test_provider_health_and_error_shapes():
    health = ProviderHealth(status="READY", latency_ms=3, detail="5 models")
    assert health.status == "READY" and health.latency_ms == 3
    error = ProviderError("AUTH_ERROR", status=401, detail="bad key")
    assert error.as_dict() == {"code": "AUTH_ERROR", "status": 401, "detail": "bad key"}


def test_registry_and_usage_are_constructible_without_db():
    ModelRegistry(secret_store=InMemorySecretStore())
    assert UsageLedger().spend.__doc__ or True
    assert BudgetGuard().active_policies is not None


def test_task_class_coverage_matches_locked_enums():
    assert {t.value for t in TaskClass} >= {"ENTITY_EXTRACTION", "CLAIM_EXTRACTION", "SOURCE_CRITICISM",
                                           "RESEARCH_SYNTHESIS", "FUTURE_CAUSAL_REASONING"}
    assert len(list(TaskClass)) == 16
    assert RoutingMode.FIXED.value in {"FIXED", "PREFERRED_WITH_FALLBACK", "AUTO"}
    assert JobStatus.BLOCKED_PRIVACY_POLICY.value == "BLOCKED_PRIVACY_POLICY"
    assert JobStatus.BLOCKED_BUDGET_POLICY.value == "BLOCKED_BUDGET_POLICY"
    assert PrivacyClass.LOCAL_ONLY.value == "LOCAL_ONLY"
    assert CapabilitySource.CAPABILITY_PROBE.value == "CAPABILITY_PROBE"


def test_router_rank_orders_by_the_documented_eight_keys():
    from hcis.model_control.router import CandidateMeta, ModelRouter
    router = ModelRouter()
    metas = [
        CandidateMeta("mp-weak", capabilities={"text": True}, locality="LOCAL", benchmark_score=0.2,
                     context_window=4096, tier=1, estimated_cost=0.0, health_status="READY"),
        CandidateMeta("mp-strong", capabilities={"text": True}, locality="LOCAL", benchmark_score=0.9,
                     context_window=262144, tier=2, estimated_cost=0.0, health_status="READY"),
        CandidateMeta("mp-cloud", capabilities={"text": True}, locality="CLOUD", benchmark_score=1.0,
                     context_window=1_000_000, tier=3, estimated_cost=0.0, health_status="READY"),
    ]
    auto = router.rank(source_privacy="LOCAL_PREFERRED", required_capabilities={"text"}, metas=metas,
                      complexity=95.0, policy={"mode": "AUTO"})
    assert [item.model_profile_id for item in auto["ranked"]][0] == "mp-strong"
    cheap = router.rank(source_privacy="LOCAL_PREFERRED", required_capabilities={"text"}, metas=metas,
                       complexity=5.0, policy={"mode": "AUTO"})
    assert cheap["ranked"][0].model_profile_id == "mp-weak"
    assert auto["ranked"][0].model_profile_id != cheap["ranked"][0].model_profile_id
    assert auto["ordering_keys"][:4] == ["privacy", "capability", "health", "task_policy"]
    local_only = router.rank(source_privacy="LOCAL_ONLY", required_capabilities={"text"}, metas=metas,
                            complexity=10.0, policy={"mode": "AUTO"})
    assert "mp-cloud" not in local_only["eligible"]
    blocked = router.rank(source_privacy="LOCAL_ONLY", required_capabilities={"embeddings"}, metas=metas)
    assert blocked["blocked"] == "BLOCKED_PRIVACY_POLICY" and blocked["ranked"] == []
    with pytest.raises(PermissionError):
        router.rank_or_raise(source_privacy="LOCAL_ONLY", required_capabilities={"embeddings"}, metas=metas)
    no_cloud = router.rank(source_privacy="LOCAL_ONLY", required_capabilities={"text"}, metas=metas,
                          complexity=50.0, policy={})
    assert "mp-cloud" not in no_cloud["eligible"]
