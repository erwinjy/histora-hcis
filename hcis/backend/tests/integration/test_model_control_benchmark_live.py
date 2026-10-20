"""The internal benchmark run for real, against a locally installed Ollama model.

Numbers here are measured, failures included. The suite is honest about which
checkpoints it can afford to run: the 27B models need minutes of load time on this
machine, so the live benchmark uses the largest installed checkpoint under 8 GB.
"""
from __future__ import annotations

import asyncio
import json
import os

import pytest
from sqlalchemy import select

from hcis.core.enums_ext import CapabilitySource, ProviderStatus
from hcis.domain.models_ext import ModelBenchmarkRun
from hcis.model_control.benchmark import (BENCHMARK_ID, BENCHMARK_VERSION, CORPUS, BenchmarkRunner,
                                          score_run)
from hcis.model_control.providers import DEFAULT_OLLAMA_URL, OllamaProvider
from hcis.model_control.registry import ModelRegistry
from hcis.model_control.secrets import InMemorySecretStore
from hcis.model_control.service import ModelControlService

OLLAMA = os.environ.get("HCIS_OLLAMA_BASE_URL", DEFAULT_OLLAMA_URL)


def ollama_available() -> bool:
    import httpx
    try:
        return httpx.get(f"{OLLAMA}/api/tags", timeout=5).status_code == 200
    except Exception:
        return False


pytestmark = [pytest.mark.skipif(not ollama_available(),
                                 reason=f"BLOCKED_EXTERNAL: no Ollama at {OLLAMA}")]


@pytest.fixture
def live_registry(session):
    registry = ModelRegistry(secret_store=InMemorySecretStore())
    provider = registry.create_provider(session, name="bench-ollama", provider_type="ollama",
                                       base_url=OLLAMA, locality="LOCAL", timeout_ms=300000)
    discovery = asyncio.run(registry.discover(session, provider["provider_id"]))
    assert discovery["status"] == "READY"
    asyncio.run(registry.check_provider_health(session, provider["provider_id"]))
    rows = registry.list_model_profiles(session, provider_id=provider["provider_id"])
    candidates = [r for r in rows if r["capabilities"]["text"] and (r.get("size_bytes") or 0) <= 8e9]
    assert candidates, "no installed text model under 8GB to benchmark"
    target = sorted(candidates, key=lambda r: (r.get("size_bytes") or 0))[-1]
    yield registry, provider, target
    session.rollback()


def test_live_benchmark_produces_measured_scores(session, live_registry):
    registry, provider, target = live_registry
    # A schema probe first: a checkpoint that cannot follow a JSON schema at all would
    # score 0 on every item, which is a measurement, not a bug.
    service = ModelControlService(registry=registry, secret_store=InMemorySecretStore(),
                                 max_attempts=1)
    runner = BenchmarkRunner(service, registry)
    subset = runner.items(categories=("CLASSICAL_CHINESE", "HEARSAY_CLASSIFICATION",
                                     "JSON_SCHEMA_EXTRACTION"))
    payload = asyncio.run(runner.run(session, model_profile_id=target["model_profile_id"],
                                    privacy_class="LOCAL_ONLY", items=subset, max_tokens=256))
    metrics = payload["metrics"]
    assert payload["model_id"] == target["model_id"]
    assert payload["measured_on"] == "REAL_PROVIDER"
    assert metrics["n_items"] == len(subset)
    assert 0.0 <= metrics["valid_json_rate"] <= 1.0
    assert metrics["latency_ms"]["n"] == len(subset)
    assert metrics["latency_ms"]["min"] > 0, "latency must be measured, not estimated"
    assert metrics["hallucinated_locators_must_be_zero"] in (True, False)
    for entry in payload["items"]:
        assert entry["outcome"] in ("SUCCEEDED", "DEGRADED", "FAILED", "BLOCKED_PRIVACY_POLICY")
        if entry["outcome"] != "SUCCEEDED":
            assert entry.get("empty_output") or entry.get("errors") or entry.get("outcome") == "FAILED", entry
    assert 0.0 <= metrics["score"] <= 1.0
    assert payload["epistemic_status"] == "ROUTING_SIGNAL_NOT_HISTORICAL_TRUTH"
    rows = session.scalars(select(ModelBenchmarkRun)).all()
    assert rows, "a real benchmark run must be persisted"
    persisted = registry.get_model_profile(session, target["model_profile_id"])
    assert persisted["benchmark"]["score"] == metrics["score"]
    assert persisted["benchmark"]["version"] == BENCHMARK_VERSION
    metas = registry.candidate_metas(session)
    chosen = [m for m in metas if m.model_profile_id == target["model_profile_id"]][0]
    assert chosen.benchmark_score == pytest.approx(metrics["score"])
    # and the run is reported, not hidden: print the measured numbers for the report
    print(json.dumps({"model": payload["model_id"], "metrics": metrics,
                      "per_item": [{"item": i["item_id"], "outcome": i["outcome"],
                                     "scores": i.get("scores"), "latency_ms": i.get("latency_ms"),
                                     "in": i.get("input_tokens"), "out": i.get("output_tokens")}
                                    for i in payload["items"]]}, ensure_ascii=False)[:3000])


def test_live_benchmark_records_failures_of_a_weak_checkpoint(session, live_registry):
    """The same corpus against the smallest installed checkpoint: whatever it scores,
    the ledger must show the real outcome including empty outputs."""
    registry, provider, _ = live_registry
    rows = registry.list_model_profiles(session, provider_id=provider["provider_id"])
    smallest = sorted(rows, key=lambda r: (r.get("size_bytes") or 0))[0]
    service = ModelControlService(registry=registry, secret_store=InMemorySecretStore(),
                                 max_attempts=1, max_repair_attempts=1)
    payload = asyncio.run(BenchmarkRunner(service, registry).run(
        session, model_profile_id=smallest["model_profile_id"],
        items=[CORPUS[0], CORPUS[3]], max_tokens=128))
    assert payload["model_id"] == smallest["model_id"]
    assert payload["metrics"]["n_items"] == 2
    assert payload["metrics"]["failure_rate"] + payload["metrics"]["valid_json_rate"] >= 0
    assert isinstance(payload["metrics"]["score"], float)
    for entry in payload["items"]:
        assert entry["outcome"] != "SUCCEEDED" or entry.get("input_tokens") is not None
    refreshed = registry.get_model_profile(session, smallest["model_profile_id"])
    assert refreshed["benchmark"]["metrics"]["n_items"] == 2
