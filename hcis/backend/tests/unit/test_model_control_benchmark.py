"""Internal benchmark corpus and scoring — unit level (docs/20 §14, docs/22)."""
from __future__ import annotations

import asyncio
import json

import pytest
from sqlalchemy import select

from hcis.core.enums_ext import CapabilitySource, TaskClass
from hcis.domain.models_ext import ModelBenchmarkRun
from hcis.model_control.benchmark import (BENCHMARK_ID, BENCHMARK_VERSION, CORPUS, BenchmarkItem,
                                          BenchmarkRunner, _collect_locators, score_run)
from hcis.model_control.providers import MockProvider
from hcis.model_control.registry import ModelRegistry
from hcis.model_control.secrets import InMemorySecretStore
from hcis.model_control.service import ModelControlService


def run(coro):
    return asyncio.run(coro)


def test_corpus_covers_every_required_category():
    categories = {item.category for item in CORPUS}
    assert {"CLASSICAL_CHINESE", "ALIAS_DISAMBIGUATION", "SAME_NAME_DIFFERENT_PERSON",
            "HEARSAY_CLASSIFICATION", "JSON_SCHEMA_EXTRACTION", "DATE_NUMBER_CONFLICT",
            "MODERN_SCHOLARSHIP", "HALLUCINATED_LOCATOR"} <= categories
    assert len(CORPUS) >= 8
    for item in CORPUS:
        assert item.item_id and item.task_class in {t.value for t in TaskClass}
        assert callable(item.scorer)
        assert item.json_schema is None or item.json_schema.get("type") == "object"
        assert item.note


def test_scoring_math_and_hallucination_penalty():
    perfect = score_run(n_items=4, valid_json=4, failures=0, empty_outputs=0, schema_failures=0,
                        exactness_values=[1.0, 1.0, 1.0, 1.0], latencies=[100, 200, 300, 400],
                        costs=[0.01], hallucinated_locators=0)
    assert perfect["valid_json_rate"] == 1.0 and perfect["extraction_exactness"] == 1.0
    assert perfect["failure_rate"] == 0.0 and perfect["score"] == 1.0
    assert perfect["hallucinated_locators_must_be_zero"] is True
    assert perfect["latency_ms"]["p95"] >= 100 and perfect["latency_ms"]["n"] == 4
    hallucinating = score_run(n_items=4, valid_json=4, failures=0, empty_outputs=0, schema_failures=0,
                             exactness_values=[1.0, 1.0, 1.0, 1.0], latencies=[100],
                             costs=[], hallucinated_locators=3)
    assert hallucinating["score"] == 0.5 and hallucinating["hallucinated_locator_count"] == 3
    broken = score_run(n_items=4, valid_json=0, failures=4, empty_outputs=4, schema_failures=0,
                       exactness_values=[], latencies=[], costs=[], hallucinated_locators=0)
    assert broken["valid_json_rate"] == 0.0 and broken["failure_rate"] == 1.0
    assert broken["empty_output_failures"] == 4 and broken["score"] == 0.0
    assert broken["not_epistemic_truth"] is True


def test_hallucinated_locator_counter_ignores_allowed_refs():
    output = {"claims": [{"text": "x", "source_locator": "page-3"}],
              "source_locators": ["段落 1", "已知引用"]}
    assert _collect_locators(output, allowed={"page-3", "已知引用"}) == 1
    assert _collect_locators({"claims": [{"text": "x"}]}, allowed=set()) == 0
    assert _collect_locators([{"page": 7}, {"cell": "B3"}], allowed={"B3"}) == 1


def test_benchmark_runs_offline_and_persists_scores(session):
    registry = ModelRegistry(secret_store=InMemorySecretStore())
    ledger_provider = registry.create_provider(session, name="bench-mock", provider_type="mock",
                                               locality="LOCAL")
    profile = registry.register_manual_model(
        session, ledger_provider["provider_id"], "bench-model",
        capabilities={"text": True, "structured_output": True, "json_schema": True})
    registry.set_model_status(session, profile["model_profile_id"], "READY")
    service = ModelControlService(registry=registry, secret_store=InMemorySecretStore(),
                                 provider_factory=lambda s, pid, mid: MockProvider(models=[mid]))
    runner = BenchmarkRunner(service, registry)
    payload = run(runner.run(session, model_profile_id=profile["model_profile_id"],
                            privacy_class="LOCAL_ONLY"))
    assert payload["benchmark_id"] == BENCHMARK_ID and payload["benchmark_version"] == BENCHMARK_VERSION
    assert payload["epistemic_status"] == "ROUTING_SIGNAL_NOT_HISTORICAL_TRUTH"
    assert payload["metrics"]["n_items"] == len(CORPUS)
    assert payload["metrics"]["valid_json_rate"] == 1.0, payload["items"]
    assert 0.0 <= payload["metrics"]["score"] <= 1.0
    assert payload["metrics"]["hallucinated_locator_count"] == 0
    assert payload["metrics"]["latency_ms"]["n"] == len(CORPUS)
    assert len(payload["items"]) == len(CORPUS)
    rows = session.scalars(select(ModelBenchmarkRun)).all()
    assert len(rows) == 1 and rows[0].metrics_json["metrics"]["score"] == payload["metrics"]["score"]
    refreshed = registry.get_model_profile(session, profile["model_profile_id"])
    assert refreshed["benchmark"]["score"] == payload["metrics"]["score"]
    assert refreshed["benchmark"]["epistemic_status"] == "ROUTING_SIGNAL_NOT_HISTORICAL_TRUTH"
    # and AUTO routing may consume the score without treating it as truth
    metas = registry.candidate_metas(session)
    assert metas and metas[0].benchmark_score == pytest.approx(payload["metrics"]["score"])


def test_benchmark_counts_failures_in_the_denominator(session):
    registry = ModelRegistry(secret_store=InMemorySecretStore())
    provider = registry.create_provider(session, name="bench-failing", provider_type="mock",
                                       locality="LOCAL")
    profile = registry.register_manual_model(session, provider["provider_id"], "failing-model",
                                            capabilities={"text": True, "structured_output": True,
                                                          "json_schema": True})
    registry.set_model_status(session, profile["model_profile_id"], "READY")
    service = ModelControlService(registry=registry, secret_store=InMemorySecretStore(),
                                 provider_factory=lambda s, pid, mid: MockProvider(models=[mid],
                                                                                   responses=["", ""]))
    payload = run(BenchmarkRunner(service, registry).run(
        session, model_profile_id=profile["model_profile_id"], items=CORPUS[:3]))
    assert payload["metrics"]["valid_json_rate"] == 0.0
    assert payload["metrics"]["failure_rate"] == 1.0
    assert payload["metrics"]["empty_output_failures"] == 3, "empty output is never a success"
    assert payload["metrics"]["score"] < 0.2


def test_benchmark_privacy_block_is_recorded_not_silently_dropped(session):
    registry = ModelRegistry(secret_store=InMemorySecretStore())
    provider = registry.create_provider(session, name="bench-cloud", provider_type="mock",
                                       locality="LOCAL")
    profile = registry.register_manual_model(session, provider["provider_id"], "cloud-only-bench",
                                            capabilities={"text": True})
    registry.set_model_status(session, profile["model_profile_id"], "READY")
    registry.set_model_enabled(session, profile["model_profile_id"], False)  # nothing eligible
    service = ModelControlService(registry=registry, secret_store=InMemorySecretStore())
    payload = run(BenchmarkRunner(service, registry).run(
        session, model_profile_id=profile["model_profile_id"], items=CORPUS[:2]))
    assert all(item["outcome"] in ("BLOCKED_PRIVACY_POLICY", "NO_ELIGIBLE_MODEL")
               for item in payload["items"]), payload["items"]
    assert payload["metrics"]["failure_rate"] == 1.0
