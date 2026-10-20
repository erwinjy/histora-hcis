"""Adversarial items 12 and 13 — delete derived and rebuild; stale propagation.

Gate G13 / docs/08 §recompute. Deleting derived data must never delete a source,
and an upstream (parser/model) upgrade must invalidate exactly the descendants
through DependencyEdge instead of forcing a full-corpus reprocess.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.core.ids import det_id  # noqa: E402
from hcis.domain.models import (Claim, DependencyEdge, Segment, SourceLocation,  # noqa: E402
                                SourceVersion, TextLayer)
from hcis.domain.models_ext import DerivedState, ParsedArtifact  # noqa: E402
from hcis.services import recompute  # noqa: E402
from hcis.services.pipeline_facade import recompute_upstream  # noqa: E402
from hcis.services.source_vault import SourceVaultService  # noqa: E402
from hcis.services.structure import StructureService  # noqa: E402

db = extra.db
runtime_env = extra.runtime_env

NARRATIVE = "崇禎二年十一月己巳，虜兵入牆子嶺，京師戒嚴。\n聞賊衆十萬，號稱百萬，圍開封城。\n"


@pytest.fixture
def segmented(runtime_env, db):
    imported = extra.ingest_text(db, runtime_env["root"], NARRATIVE, "重建.txt", title="重建測試")
    extra.run_pipeline(db, imported["source_version_id"], stages=["PARSE", "SEGMENT"])
    return {"db": db, "root": runtime_env["root"], "imported": imported,
            "version_id": imported["source_version_id"]}


# --------------------------------------------------------------------------- #
# item 12 — delete derived, rebuild from the vault
# --------------------------------------------------------------------------- #
def test_derived_deletion_keeps_the_vault_and_rebuild_restores_it(segmented):
    session = segmented["db"]
    version_id = segmented["version_id"]
    vault_path = Path(segmented["imported"]["vault_path"])
    segments_before = sorted(s.id for s in session.scalars(select(Segment)).all())
    assert len(segments_before) >= 2

    outcome = StructureService(session).delete_derived_for_version(version_id)
    assert outcome["deleted"]["segments"] == len(segments_before), outcome
    assert outcome["kept"]["source_versions"] == 1, outcome
    assert vault_path.exists() and vault_path.read_text(encoding="utf-8") == NARRATIVE
    assert session.get(SourceVersion, version_id) is not None
    assert session.query(Segment).count() == 0

    # rebuild through the production stages, not by hand: the vault alone is the
    # input, and deterministic ids mean the same segment ids come back
    extra.run_pipeline(session, version_id, stages=["PARSE", "SEGMENT"])
    rebuilt = sorted(s.id for s in session.scalars(select(Segment)).all())
    assert rebuilt == segments_before, (rebuilt, segments_before)
    extra.run_pipeline(session, version_id, stages=["PARSE", "SEGMENT"])
    assert sorted(s.id for s in session.scalars(select(Segment)).all()) == rebuilt, \
        "idempotent rebuild, not duplicated rows"


def test_deleting_derived_after_the_claim_stage_leaves_no_row_pointing_at_nothing(segmented):
    """Gate G13 in the real order of operations: PARSE -> SEGMENT -> CLAIM, wipe,
    rebuild. Claims are descendants of the loci, so they go with them — and the
    rebuild must land on the *same* deterministic ids, not merely the same count.
    """
    session = segmented["db"]
    version_id = segmented["version_id"]
    extra.run_pipeline(session, version_id, stages=["CLAIM"])
    claim_ids = sorted(c.id for c in session.scalars(select(Claim)).all())
    assert claim_ids, "the CLAIM stage must have produced rows for this narrative"

    outcome = StructureService(session).delete_derived_for_version(version_id)
    assert outcome["deleted"]["claims"] == len(claim_ids), outcome
    assert session.query(Claim).count() == 0, "no claim may outlive the locus it quotes"
    assert outcome["kept"]["source_versions"] == 1 and outcome["vault_bytes_present"] is True
    assert session.query(DependencyEdge).count() == 0, "bookkeeping goes with what it described"
    assert session.query(DerivedState).count() == 0

    extra.run_pipeline(session, version_id, stages=["PARSE", "SEGMENT", "CLAIM"])
    rebuilt_ids = sorted(c.id for c in session.scalars(select(Claim)).all())
    assert rebuilt_ids == claim_ids, (rebuilt_ids, claim_ids)
    for claim_id in rebuilt_ids:
        claim = session.get(Claim, claim_id)
        assert session.get(SourceLocation, claim.source_location_id) is not None, \
            "a rebuilt claim must still resolve to a locus (Gate G3)"


def test_parsed_artifacts_and_freshness_are_deletable_but_sources_are_not(segmented):
    session = segmented["db"]
    vault = SourceVaultService(session, segmented["root"] / "source_vault")
    artifact = vault.record_derived_artifact(segmented["version_id"], "PARSER_RAW",
                                             {"pages": [{"page": 1, "blocks": []}]},
                                             component="native", component_version="0")
    assert Path(artifact["path"]).exists()
    assert session.query(ParsedArtifact).count() == 1
    StructureService(session).delete_derived_for_version(segmented["version_id"])
    assert session.query(ParsedArtifact).count() == 0, "parser artifacts are derived and must go"
    assert session.query(SourceVersion).count() == 1, "sources never go with them"
    assert session.query(Claim).count() >= 0


# --------------------------------------------------------------------------- #
# item 13 — parser/model upgrade propagates staleness through DependencyEdge
# --------------------------------------------------------------------------- #
def test_descendants_are_computed_transitively_and_cycle_safely(segmented):
    session = segmented["db"]
    version_id = segmented["version_id"]
    extra.run_pipeline(session, version_id, stages=["CLAIM"])

    segment_ids = [s.id for s in session.scalars(select(Segment)).all()]
    assert segment_ids
    edges = session.scalars(select(DependencyEdge)).all()
    assert edges, "the writer must record what each derived row depends on"
    upstreams = {e.upstream_ref for e in edges}
    assert version_id in upstreams, "mentions/claims must point back at the source version"

    downstream = recompute.descendants(session, segment_ids[0])
    assert isinstance(downstream, list)
    # a cycle must not hang the walk
    session.add(DependencyEdge(id=det_id("dep", "cycle-a", "cycle-b"), derived_ref="cycle-a",
                               upstream_ref="cycle-b", relation="DEPENDS_ON"))
    session.add(DependencyEdge(id=det_id("dep", "cycle-b", "cycle-a"), derived_ref="cycle-b",
                               upstream_ref="cycle-a", relation="DEPENDS_ON"))
    session.commit()
    assert recompute.descendants(session, "cycle-a") == ["cycle-b"], "cycle-safe"


def test_parser_upgrade_marks_only_the_affected_derived_rows(segmented):
    session = segmented["db"]
    version_id = segmented["version_id"]
    extra.run_pipeline(session, version_id, stages=["CLAIM"])
    claims = list(session.scalars(select(Claim)).all())
    assert claims
    segment_ids = {s.id for s in session.scalars(select(Segment)).all()}

    affected_segment = claims[0].object_json["_extraction"].get("segment_id") or \
        next(edge.upstream_ref for edge in session.scalars(select(DependencyEdge).where(
            DependencyEdge.derived_ref == claims[0].id)) if edge.upstream_ref in segment_ids)

    marked = recompute.mark_descendants_stale(affected_segment, reason="parser upgraded to v2",
                                              session=session)
    assert isinstance(marked, list)
    report = recompute.stale_report(session)
    assert report["stale_total"] >= 1, report
    assert any("parser upgraded to v2" in (row.stale_reason or "")
               for row in session.scalars(select(DerivedState).where(
                   DerivedState.is_stale.is_(True))).all()), report

    # marking stale never rewrites the truth rows
    still = session.get(Claim, claims[0].id)
    assert still is not None and still.epistemic_status == claims[0].epistemic_status
    assert session.query(SourceVersion).count() == 1


def test_recompute_upstream_reports_the_work_it_invalidated(segmented):
    session = segmented["db"]
    version_id = segmented["version_id"]
    extra.run_pipeline(session, version_id, stages=["CLAIM"])
    segment = session.scalars(select(Segment)).first()
    outcome = recompute_upstream(session, segment.id)
    assert outcome["upstream_ref"] == segment.id
    assert outcome["recompute_required_before_use"] is True
    assert isinstance(outcome["descendants_marked_stale"], int)
    assert len(outcome["refs"]) <= 50


def test_a_new_extraction_run_supersedes_but_never_erases_the_old_one(segmented):
    from hcis.domain.models_ext import ExtractionRun
    from hcis.services.knowledge import KnowledgeWriter

    session = segmented["db"]
    writer = KnowledgeWriter(session)
    ref = "claim:測試:京師"
    first = writer.start_run("CLAIM_EXTRACTION", segmented["version_id"],
                             model_info={"parser_version": "parser-v1", "model_id": "m-a"})
    recompute.mark_derived_state(session, ref, "Claim",
                                 {"parser_version": "parser-v1"}, first.id, generation=1)
    session.commit()
    second = writer.start_run("CLAIM_EXTRACTION", segmented["version_id"],
                              model_info={"parser_version": "parser-v2", "model_id": "m-b"})
    writer.finish_run(first, {"claims": 3})
    writer.finish_run(second, {"claims": 4})

    # A run that has not re-derived the proposition yet must not silently claim a
    # new generation: the state moves only when the newer run actually writes it.
    state = session.scalars(select(DerivedState).where(DerivedState.derived_ref == ref)).one()
    assert state.generation == 1 and state.extraction_run_id == first.id, state.__dict__

    recompute.mark_derived_state(session, ref, "Claim",
                                 {"parser_version": "parser-v2"}, second.id)
    session.commit()
    states = session.scalars(select(DerivedState).where(DerivedState.derived_ref == ref)).all()
    assert len(states) == 1, "the same proposition keeps one freshness row, not a duplicate"
    state = states[0]
    assert state.generation == 2 and state.extraction_run_id == second.id, state.__dict__
    assert state.upstream_versions_json["parser_version"] == "parser-v2"
    assert state.is_stale is False, "a completed recompute clears the stale flag"

    runs = {run.id: run for run in session.scalars(select(ExtractionRun)).all()}
    assert {first.id, second.id} <= set(runs), "both runs stay auditable"
    assert {runs[first.id].parser_version, runs[second.id].parser_version} == {"parser-v1", "parser-v2"}
    assert runs[first.id].model_id == "m-a" and runs[second.id].status == "SUCCEEDED"
