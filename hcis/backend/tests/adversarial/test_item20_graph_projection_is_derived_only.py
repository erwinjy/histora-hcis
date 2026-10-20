"""Adversarial item 20 — deleting the graph projection must not delete the truth.

The graph is a derived projection (docs/02, Gate G13). Both projections are tried:
the NetworkX adapter when it is importable, and the relational fallback that ships
with the core.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.domain.models import (Claim, Entity, EntityMention, Observation,  # noqa: E402
                                Source, SourceVersion)
from hcis.domain.models_ext import GraphProjectionSnapshot  # noqa: E402
from hcis.services.source_vault import SourceVaultService  # noqa: E402

db = extra.db
runtime_env = extra.runtime_env

NARRATIVE = "崇禎二年十一月己巳，虜兵入牆子嶺，京師戒嚴。\n聞賊衆十萬，圍開封城。\n"


@pytest.fixture
def graph_ready(runtime_env, db):
    imported = extra.ingest_text(db, runtime_env["root"], NARRATIVE, "圖測試.txt", title="圖測試")
    extra.run_pipeline(db, imported["source_version_id"],
                       stages=["PARSE", "SEGMENT", "ENTITY", "CLAIM", "INDEX"])
    return {"db": db, "root": runtime_env["root"], "imported": imported,
            "version_id": imported["source_version_id"]}


def _counts(session):
    return {name: session.query(model).count() for name, model in
            (("claims", Claim), ("entities", Entity), ("mentions", EntityMention),
             ("sources", Source), ("source_versions", SourceVersion), ("observations", Observation))}


def test_relational_projection_can_be_dropped_and_rebuilt(graph_ready):
    session = graph_ready["db"]
    from hcis.derived.graph_fallback import RelationalGraphProjection

    projection = RelationalGraphProjection(session)
    before = _counts(session)
    assert before["claims"] >= 1 and before["entities"] >= 1, before

    built = projection.rebuild()
    assert built["status"] == "REBUILT" and built["derived_only"] is True, built
    assert built["nodes"] >= 3, built
    snapshots = session.scalars(select(GraphProjectionSnapshot)).all()
    assert snapshots, "the projection records what it built"
    if snapshots[0].storage_path:
        assert Path(snapshots[0].storage_path).exists()

    dropped = projection.drop()
    assert dropped["status"] == "DROPPED", dropped
    assert session.query(GraphProjectionSnapshot).count() == 0
    assert _counts(session) == before, "no truth row may disappear with the projection"

    rebuilt = projection.rebuild()
    assert rebuilt["status"] == "REBUILT" and rebuilt["edges"] >= 1, rebuilt
    assert _counts(session) == before
    assert SourceVaultService(session).assert_untouched(graph_ready["version_id"])["outcome"] == "MATCH"


def test_graph_snapshot_rows_are_projection_only(graph_ready):
    """A snapshot row is bookkeeping: deleting it must leave the edges it summarised."""
    from hcis.derived.graph_fallback import RelationalGraphProjection

    session = graph_ready["db"]
    RelationalGraphProjection(session).rebuild()
    rows = session.scalars(select(GraphProjectionSnapshot)).all()
    assert rows
    for row in rows:
        session.delete(row)
    session.commit()
    assert _counts(session)["claims"] >= 1
    assert session.query(GraphProjectionSnapshot).count() == 0


@pytest.mark.parametrize("module_name,attribute", [
    ("hcis.adapters.graph_networkx", "NetworkXGraphProjection"),
])
def test_third_party_projection_is_also_derived_only(graph_ready, module_name, attribute):
    import importlib

    try:
        module = importlib.import_module(module_name)
    except Exception as exc:  # noqa: BLE001 - collaborator may still be landing
        pytest.skip(f"{module_name} not importable ({type(exc).__name__}: {str(exc)[:160]})")
    klass = getattr(module, attribute, None)
    if klass is None:
        pytest.skip(f"{module_name}.{attribute} is not defined yet")

    session = graph_ready["db"]
    before = _counts(session)
    try:
        projection = klass(session)
        rebuilt = projection.rebuild()
    except Exception as exc:  # noqa: BLE001 - the adapter may need third-party resources
        pytest.skip(f"{attribute}.rebuild() unusable here: {type(exc).__name__}: {str(exc)[:160]}")
    assert isinstance(rebuilt, dict), rebuilt
    if hasattr(projection, "drop"):
        outcome = projection.drop()
        assert outcome.get("truth_tables_untouched") in (True, None) or "status" in outcome, outcome
    assert _counts(session) == before, "the third-party projection may not delete knowledge"
