"""External benchmark candidates must be reachable, idempotent, and never truth.

Two defects this pins:
  * ``AdapterRegistry`` used to hand ``session_factory`` to
    ``ExternalBenchmarkRegistry``, whose ``__init__`` does not accept it — so the
    component was permanently ``UNAVAILABLE`` with a TypeError, and nothing else in
    the product constructed it either (the module had zero callers).
  * ``persist_external_candidates`` re-inserted content-derived ids on a second
    identical search, which would raise and double-count candidates.

HTTP is stubbed at the policy's client seam; no test here reaches the network.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

os.environ.setdefault("HCIS_APP_CONFIG_DIR", str(Path(tempfile.mkdtemp(prefix="hcis-ext-api-"))))

from hcis.adapters import http_policy  # noqa: E402
from hcis.adapters.external_benchmarks import (CbdbBiographyProvider, ExternalBenchmarkRegistry,  # noqa: E402
                                               WikidataGazetteerProvider, external_candidate_rows,
                                               persist_external_candidates)
from hcis.adapters.registry import AdapterRegistry  # noqa: E402
from hcis.api.deps import get_session  # noqa: E402
from hcis.api.routes import external as external_routes  # noqa: E402
from hcis.domain.models_ext import ExternalCandidate  # noqa: E402

WIKIDATA_SEARCH = {"search": [{"id": "Q617404", "label": "開封府",
                               "description": "prefecture of Northern Song China"}]}
WIKIDATA_ENTITIES = {"entities": {"Q617404": {
    "labels": {"zh": {"language": "zh", "value": "開封府"}, "en": {"language": "en", "value": "Kaifeng"}},
    "aliases": {"zh": [{"language": "zh", "value": "東京"}]},
    "descriptions": {"zh": {"language": "zh", "value": "宋代的府"}},
    "claims": {"P31": [{"mainsnak": {"datavalue": {"value": {"id": "Q1136697"}}}}]},
    "sitelinks": {"zhwiki": {"title": "開封府"}}}}}


def _handler(request: httpx.Request) -> httpx.Response:
    url = str(request.url)
    if "www.loc.gov" in url or "cbdb" in url:
        return httpx.Response(403, text="denied")
    if "wbgetentities" in url:
        return httpx.Response(200, json=WIKIDATA_ENTITIES, headers={"content-type": "application/json"})
    if "wbsearchentities" in url:
        return httpx.Response(200, json=WIKIDATA_SEARCH, headers={"content-type": "application/json"})
    return httpx.Response(404, json={})


@pytest.fixture
def stub_registry(monkeypatch):
    monkeypatch.delenv("HCIS_ADAPTERS_DISABLE_NETWORK", raising=False)
    policy = http_policy.HttpPolicy(client=httpx.Client(transport=httpx.MockTransport(_handler)),
                                    rate=10_000.0, capacity=10_000.0, sleeper=lambda _s: None)
    registry = ExternalBenchmarkRegistry(
        providers=[WikidataGazetteerProvider(policy=policy), CbdbBiographyProvider(policy=policy)],
        policy=policy)
    monkeypatch.setattr(external_routes, "_registry", lambda: registry)
    return registry


@pytest.fixture
def client(session, stub_registry):
    app = FastAPI()
    app.include_router(external_routes.router)
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as test_client:
        yield test_client
    session.rollback()


# --------------------------------------------------------------------------- #
def test_registry_can_construction_check_external_benchmarks_at_all(monkeypatch):
    """The TypeError that pinned the component at UNAVAILABLE must not come back."""
    monkeypatch.setenv("HCIS_ADAPTERS_DISABLE_NETWORK", "1")
    health = AdapterRegistry().health("external_benchmarks")
    assert "TypeError" not in (health.detail or ""), health.detail
    assert health.status in ("READY", "CODE_READY", "DEGRADED", "BLOCKED_EXTERNAL"), health.status


def test_provider_health_lists_every_benchmark_with_a_measured_state(client):
    payload = client.get("/api/external/providers").json()
    assert {"wikidata", "cbdb"} <= set(payload["providers"])
    for provider_id, info in payload["providers"].items():
        assert info["status"], f"{provider_id} reports no state"
        assert "license" in info and "max_records" in info
    assert payload["core_depends_on_any_external"] is False


def test_place_search_returns_real_candidates_and_stores_only_candidates(client, session):
    answer = client.post("/api/external/candidates",
                         json={"query": "開封府", "kind": "PLACE", "hcis_ref": "ENT-kaifeng"}).json()
    assert answer["status"] == "OK", answer
    assert answer["providers_answered"] == ["wikidata"]
    assert answer["per_provider"]["cbdb"]["status"] != "OK"
    assert answer["is_hcis_verified_fact"] is False and answer["may_be_used_as_truth"] is False
    labels = {c.get("label") for c in answer["candidates_returned"]}
    assert "開封府" in labels, answer["candidates_returned"]
    assert answer["stored_this_call"] >= 1

    rows = session.scalars(select(ExternalCandidate)).all()
    assert rows, "the route reported storage but wrote nothing"
    row = rows[0]
    assert row.provider_id == "wikidata" and row.kind == "PLACE"
    assert row.hcis_ref == "ENT-kaifeng"
    assert (row.provenance_json or {}).get("retrieved_at")
    assert row.retrieved_at is not None
    # the modern-coordinate warning survives the trip into the table
    assert any("MODERN" in json.dumps(r.payload_json, ensure_ascii=False) for r in rows)

    listed = client.get("/api/external/candidates", params={"kind": "PLACE"}).json()
    assert listed["count"] == len(rows) and listed["epistemic_status"] == "EXTERNAL_CANDIDATE"


def test_a_blocked_provider_stores_nothing(client, session):
    answer = client.post("/api/external/candidates",
                         json={"query": "毛文龍", "kind": "PERSON", "provider_ids": ["cbdb"]}).json()
    assert answer["status"] != "OK", answer
    assert answer["stored_this_call"] == 0
    assert answer["candidates_returned"] == []
    assert session.scalars(select(ExternalCandidate)).all() == []


def test_repeating_the_query_is_a_refetch_not_a_second_evidence(client, session):
    first = client.post("/api/external/candidates", json={"query": "開封府", "kind": "PLACE"}).json()
    assert first["stored_this_call"] >= 1
    before = session.scalars(select(ExternalCandidate)).all()
    second = client.post("/api/external/candidates", json={"query": "開封府", "kind": "PLACE"}).json()
    session.expire_all()
    after = session.scalars(select(ExternalCandidate)).all()
    assert second["stored_this_call"] == 0, second
    assert {r.id for r in before} == {r.id for r in after}


def test_persist_helper_itself_is_idempotent(client, session, stub_registry):
    answer = stub_registry.search_place("開封府", None, ["wikidata"])
    envelope = answer["providers"]["wikidata"]
    rows = external_candidate_rows(envelope, hcis_ref="ENT-x")
    assert persist_external_candidates(session, rows) == len(rows)
    assert persist_external_candidates(session, rows) == 0


@pytest.mark.parametrize("bad,code", [({"kind": "NOPE"}, "UNKNOWN_KIND"),
                                      ({"query": "  ", "kind": "PLACE"}, "EMPTY_QUERY")])
def test_invalid_requests_are_refused_with_a_code(client, bad, code):
    payload = {"query": "開封府", "kind": "PLACE"} | bad
    response = client.post("/api/external/candidates", json=payload)
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == code


def test_place_resolver_sees_the_stored_candidates(client, session):
    """The read side of this table is PlaceResolutionService._gazetteer_candidates()."""
    client.post("/api/external/candidates", json={"query": "開封府", "kind": "PLACE"}).json()
    from hcis.services.place_resolution import PlaceResolutionService

    service = PlaceResolutionService(session)
    found = service._gazetteer_candidates("開封府", None)
    assert found and found[0]["source"] == "external:wikidata"
    assert "time scope" in (found[0]["warning"] or "").lower() or found[0]["warning"]
