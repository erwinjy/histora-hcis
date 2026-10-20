"""Adversarial item 9 — source B copies A; evidence independence must not double.

Both paths are pinned, because the pipeline uses one and the golden corpus uses the
other: ``hcis.services.genealogy_fixture.independent_clusters`` (pure union-find)
and ``GenealogyService.compute_independence`` (DB union-find over SourceRelation).
Fixing only one of them would leave the other inflating coverage.
"""
from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.core.enums import ClaimEpistemicStatus, FactStatus, SourceRelationType  # noqa: E402
from hcis.core.ids import det_id  # noqa: E402
from hcis.domain.models import FactCandidate, SourceRelation  # noqa: E402
from hcis.domain.models_ext import GenealogyAnalysis, IndependenceCluster  # noqa: E402
from hcis.services.epistemics import EpistemicService  # noqa: E402
from hcis.services.genealogy import GenealogyService  # noqa: E402
from hcis.services.genealogy_fixture import independent_clusters  # noqa: E402

db = extra.db
runtime_env = extra.runtime_env


# --------------------------------------------------------------------------- #
# pure path (used by the golden corpus)
# --------------------------------------------------------------------------- #
def test_fixture_copy_chain_collapses_to_one_witness():
    assert independent_clusters(["A", "B"], [["B", "COPIES", "A"]]) == 1


def test_fixture_transitive_chain_stays_one_witness():
    chain = [["B", "COPIES", "A"], ["C", "DERIVES_FROM", "B"], ["D", "REPRINTS", "C"]]
    assert independent_clusters(["A", "B", "C", "D"], chain) == 1


def test_fixture_citation_collapses_but_absence_of_relation_does_not():
    assert independent_clusters(["A", "B"], [["B", "CITES", "A"]]) == 1
    # deny path: two genuinely unrelated witnesses must stay two
    assert independent_clusters(["A", "B"], []) == 2
    assert independent_clusters(["A", "B", "C"], [["B", "COPIES", "A"]]) == 2


def test_fixture_relation_to_an_unknown_source_is_ignored():
    assert independent_clusters(["A", "B"], [["B", "COPIES", "Z"]]) == 2


# --------------------------------------------------------------------------- #
# DB path (used by the GENEALOGY stage)
# --------------------------------------------------------------------------- #
def test_db_compute_independence_collapses_a_copy(db):
    a = extra.add_version(db, sha="a1" + "0" * 62)
    b = extra.add_version(db, sha="b1" + "0" * 62)
    service = GenealogyService(db)

    # deny path first: with no recorded dependence two witnesses really are two
    empty = service.compute_independence(scope_key="SCOPE-NONE")
    assert empty["raw_source_count"] == 2, empty
    assert empty["independent_cluster_count"] == 2, empty

    extra.add_relation(db, b, a, SourceRelationType.COPIES.value, status="POSSIBLE")
    result = service.compute_independence(scope_key="SCOPE-COPIES")
    assert result["raw_source_count"] == 2, result
    assert result["independent_cluster_count"] == 1, result
    assert [len(c["members"]) for c in result["clusters"]] == [2], result

    rows = db.scalars(select(IndependenceCluster).where(
        IndependenceCluster.scope_key == "SCOPE-COPIES")).all()
    assert len(rows) == 1, rows
    assert set(rows[0].member_version_ids) == {a, b}
    analysis = db.get(GenealogyAnalysis, det_id("genealogy-analysis", "SCOPE-COPIES", sorted([a, b])))
    assert analysis is not None and analysis.independent_cluster_count == 1
    assert analysis.raw_source_count == 2


def test_db_unknown_dependence_is_not_counted_as_dependence(db):
    """An unproven link must not silently collapse two witnesses either."""
    a = extra.add_version(db, sha="a2" + "0" * 62)
    b = extra.add_version(db, sha="b2" + "0" * 62)
    extra.add_relation(db, b, a, SourceRelationType.POSSIBLY_DEPENDS_ON.value, status="UNKNOWN")
    result = GenealogyService(db).compute_independence(scope_key="SCOPE-UNKNOWN")
    assert result["independent_cluster_count"] == 2, result


def test_reanalysis_does_not_leave_stale_clusters_behind(db):
    a = extra.add_version(db, sha="a3" + "0" * 62)
    b = extra.add_version(db, sha="b3" + "0" * 62)
    service = GenealogyService(db)
    service.compute_independence(scope_key="SCOPE-RE")
    assert db.query(IndependenceCluster).filter(
        IndependenceCluster.scope_key == "SCOPE-RE").count() == 2
    extra.add_relation(db, b, a, SourceRelationType.COPIES.value, status="PROBABLE")
    service.compute_independence(scope_key="SCOPE-RE")
    rows = db.scalars(select(IndependenceCluster).where(
        IndependenceCluster.scope_key == "SCOPE-RE")).all()
    assert len(rows) == 1, [r.member_version_ids for r in rows]


# --------------------------------------------------------------------------- #
# the consequence that matters: facts and confidence must not be inflated
# --------------------------------------------------------------------------- #
def _topic_claims(session, versions):
    written = []
    for version in versions:
        location = extra.add_location(session, version)
        written.append(extra.add_claim(session, location, subject="京師", predicate="戒嚴",
                                      epistemic_status=ClaimEpistemicStatus.ASSERTED.value,
                                      quote="京師戒嚴"))
    return written


def test_copied_source_does_not_raise_the_fact_above_the_independent_case(db):
    copy_a = extra.add_version(db, sha="a4" + "0" * 62)
    copy_b = extra.add_version(db, sha="b4" + "0" * 62)
    _topic_claims(db, [copy_a, copy_b])
    extra.add_relation(db, copy_b, copy_a, SourceRelationType.COPIES.value, status="POSSIBLE")
    GenealogyService(db).compute_independence(scope_key="GLOBAL")

    copy_result = EpistemicService(db).reconstruct_facts()
    assert copy_result["facts_created"] == 1, copy_result
    copy_fact = db.scalars(select(FactCandidate)).one()
    assert copy_fact.object_json["raw_claim_count"] == 2, copy_fact.object_json
    assert copy_fact.object_json["independent_cluster_count"] == 1, copy_fact.object_json
    assert copy_fact.status != FactStatus.PROBABLE.value, copy_fact.status
    copy_confidence = copy_fact.confidence

    # allow path: one more genuinely independent witness does raise it
    independent = extra.add_version(db, sha="c4" + "0" * 62)
    _topic_claims(db, [independent])
    GenealogyService(db).compute_independence(scope_key="GLOBAL")
    EpistemicService(db).reconstruct_facts()
    fact = db.scalars(select(FactCandidate)).one()
    assert fact.object_json["independent_cluster_count"] == 2, fact.object_json
    assert fact.confidence > copy_confidence, (fact.confidence, copy_confidence)


def test_genealogy_analysis_over_two_copied_texts_proposes_and_collapses(runtime_env, db):
    """The real stage path: shingle overlap proposes the dependence, independence
    then refuses to count it twice."""
    root = runtime_env["root"]
    original = "崇禎二年十一月己巳，虜兵入牆子嶺，京師戒嚴。\n聞賊衆十萬，號稱百萬，圍開封城。\n史臣曰：崇煥無可赦之罪。\n"
    reprint = original.replace("聞賊衆十萬", "聞賊衆拾萬").replace("史臣曰", "史臣曰：")
    first = extra.ingest_text(db, root, original, "原版.txt", title="明季北略")
    second = extra.ingest_text(db, root, reprint, "重抄本.txt", title="明季北略重抄本")
    for version_id in (first["source_version_id"], second["source_version_id"]):
        extra.run_pipeline(db, version_id, stages=["PARSE", "SEGMENT", "GENEALOGY"])

    relations = db.scalars(select(SourceRelation)).all()
    assert relations, "a hand-copied reprint must be proposed as a dependence"
    assert {r.relation_type for r in relations} & {SourceRelationType.COPIES.value,
                                                   SourceRelationType.POSSIBLY_DEPENDS_ON.value}
    assert all(r.status != "VERIFIED" for r in relations), "similarity is a candidate, never proof"

    report = GenealogyService(db).report()
    assert report["status"] == "READY", report
    assert report["raw_source_count"] == 2, report
    assert report["independent_cluster_count"] == 1, report
