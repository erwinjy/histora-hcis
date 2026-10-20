"""HTTP layer for derived-data control: /api/derived/status and /api/derived/reset.

Deleting derived data and rebuilding it from the Source Vault is only a real
product capability if a caller outside the test suite can reach it — the audit
page is that caller. These tests go through the route, not the service.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.api.deps import get_session  # noqa: E402
from hcis.api.routes.audit import router as audit_router  # noqa: E402
from hcis.domain.models import (AuditEvent, Claim, DependencyEdge, Segment,
                                SourceVersion)  # noqa: E402
from hcis.domain.models_ext import DerivedState  # noqa: E402

db = extra.db
runtime_env = extra.runtime_env

NARRATIVE = "崇禎二年十一月己巳，虜兵入牆子嶺，京師戒嚴。\n聞賊衆十萬，號稱百萬，圍開封城。\n"


@pytest.fixture
def client(db):
    app = FastAPI()
    app.include_router(audit_router)
    app.dependency_overrides[get_session] = lambda: db
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture
def processed(runtime_env, db):
    imported = extra.ingest_text(db, runtime_env["root"], NARRATIVE, "派生重建.txt", title="派生重建")
    version_id = imported["source_version_id"]
    extra.run_pipeline(db, version_id, stages=["PARSE", "SEGMENT", "ENTITY", "CLAIM"])
    return {"version_id": version_id, "imported": imported, "db": db,
            "segments": sorted(s.id for s in db.scalars(select(Segment)).all()),
            "claims": sorted(c.id for c in db.scalars(select(Claim)).all())}


def test_derived_status_reports_measured_layers(client, processed):
    body = client.get("/api/derived/status").json()
    kinds = {row["kind"] for row in body["layers"]}
    assert {"fts", "graph", "extraction", "parsed_artifacts", "sources"} <= kinds, body["layers"]
    for row in body["layers"]:
        assert "stale_basis" in row and "record_count" in row, row
        assert "stale" in row, row
        if row["stale"] is False and row["kind"] == "sources":
            assert row["record_count"] == 1, row
    extraction = [r for r in body["layers"] if r["kind"] == "extraction"][0]
    assert extraction["record_count"] == len(processed["claims"]), extraction


def test_reset_rebuilds_the_same_derived_rows_and_never_touches_the_vault(client, processed):
    session = processed["db"]
    vault_path = Path(processed["imported"]["vault_path"])
    bytes_before = vault_path.read_bytes()

    response = client.post("/api/derived/reset",
                           json={"source_version_id": processed["version_id"], "reprocess": True})
    assert response.status_code == 200, response.text
    outcome = response.json()
    assert outcome["vault_bytes_present"] is True, outcome
    assert outcome["deleted"]["segments"] == len(processed["segments"]), outcome["deleted"]
    assert outcome["deleted"]["claims"] == len(processed["claims"]), outcome["deleted"]
    assert outcome["kept"]["source_versions"] == 1, outcome
    assert "job_id" in outcome["rebuild"], outcome["rebuild"]

    assert vault_path.read_bytes() == bytes_before, "the vault is not a rebuild input that may drift"
    assert sorted(s.id for s in session.scalars(select(Segment)).all()) == processed["segments"], \
        "rebuild from the vault restores the same deterministic segment ids"
    assert sorted(c.id for c in session.scalars(select(Claim)).all()) == processed["claims"], \
        "the epistemic layer is reproducible, not merely recreated"
    events = session.scalars(select(AuditEvent).where(AuditEvent.event_type == "DERIVED_RESET")).all()
    assert events and events[0].object_ref == processed["version_id"]
    assert session.query(DerivedState).count() >= 0 and session.query(DependencyEdge).count() > 0


def test_reset_without_reprocess_leaves_the_version_importable(client, processed):
    session = processed["db"]
    response = client.post("/api/derived/reset",
                           json={"source_version_id": processed["version_id"], "reprocess": False})
    assert response.status_code == 200, response.text
    body = response.json()
    assert "rebuild" not in body, body
    assert session.query(Segment).count() == 0 and session.query(Claim).count() == 0
    assert session.get(SourceVersion, processed["version_id"]) is not None
    assert Path(processed["imported"]["vault_path"]).exists()

    again = client.post("/api/derived/reset",
                        json={"source_version_id": processed["version_id"], "reprocess": True})
    assert again.status_code == 200, again.text
    assert sorted(s.id for s in session.scalars(select(Segment)).all()) == processed["segments"]


def test_reset_refuses_an_unknown_version_and_a_missing_id(client, processed):
    missing = client.post("/api/derived/reset", json={"source_version_id": "no-such-version"})
    assert missing.status_code == 404, missing.text
    assert missing.json()["detail"]["code"] == "SOURCE_VERSION_NOT_FOUND"
    bare = client.post("/api/derived/reset", json={})
    assert bare.status_code == 422, bare.text
    assert bare.json()["detail"]["code"] == "SOURCE_VERSION_ID_REQUIRED"
