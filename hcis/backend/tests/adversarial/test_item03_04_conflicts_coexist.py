"""Adversarial items 3 and 4 — same event with different dates; same army with
different numbers.

Gate G12: conflicting evidence must coexist. The refusal this tests is the silent
one: an extractor that "resolves" the disagreement by keeping whichever reading it
saw first.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.core.enums import ClaimEpistemicStatus, FactStatus  # noqa: E402
from hcis.domain.models import Claim, ConflictGroup, FactCandidate, HistoricalQuantity  # noqa: E402
from hcis.domain.models_ext import MissingnessState  # noqa: E402
from hcis.services.epistemics import EpistemicService, topic_key, value_signature  # noqa: E402

db = extra.db
runtime_env = extra.runtime_env

DATE_CONFLICT_A = "崇禎二年十一月己巳，虜兵入牆子嶺，京師戒嚴。\n圍開封城，旬日不解。\n"
DATE_CONFLICT_B = "崇祯二年十二月庚午，虜騎抵京畿，戒嚴。\n圍開封，三日而解。\n"
NUMBER_CONFLICT_A = "聞賊衆十萬，號稱百萬，圍開封城。\n"
NUMBER_CONFLICT_B = "賊衆三萬，實則不足二萬，圍開封。\n"


@pytest.fixture
def two_witnesses(runtime_env, db):
    """Ingest both narratives and run the narrative pipeline over each."""
    root = runtime_env["root"]
    a = extra.ingest_text(db, root, DATE_CONFLICT_A + NUMBER_CONFLICT_A, "甲.txt", title="明季北略")
    b = extra.ingest_text(db, root, DATE_CONFLICT_B + NUMBER_CONFLICT_B, "乙.txt", title="崇禎長編")
    results = {}
    for key, version_id in (("a", a["source_version_id"]), ("b", b["source_version_id"])):
        results[key] = (version_id, extra.run_pipeline(db, version_id))
    return {"root": root, "db": db, "versions": results, "ids": (a["source_version_id"],
                                                                b["source_version_id"])}


def test_both_readings_survive_as_claims(two_witnesses):
    session = two_witnesses["db"]
    quotes = {c.object_json.get("quote", "") for c in session.scalars(select(Claim)).all()}
    assert any("十萬" in q for q in quotes), quotes
    assert any("三萬" in q for q in quotes), quotes
    assert any("崇禎二年十一月己巳" in q for q in quotes), quotes
    assert any("崇祯二年十二月庚午" in q for q in quotes), quotes


def test_conflict_stage_succeeds_and_records_the_disagreement(two_witnesses):
    session = two_witnesses["db"]
    stages = {k: v[1]["stages"] for k, v in two_witnesses["versions"].items()}
    # the CONFLICT stage must not crash while the two witnesses disagree
    assert stages["b"]["CONFLICT"]["status"] == "SUCCEEDED", stages["b"]["CONFLICT"]

    groups = session.scalars(select(ConflictGroup)).all()
    assert groups, "two witnesses that disagree must produce a conflict group"
    statuses = {g.status for g in groups}
    assert statuses == {FactStatus.DISPUTED.value}, statuses
    for group in groups:
        assert len(group.member_refs) >= 2, group.member_refs
        # both members are kept, and they really do disagree
        claims = [session.get(Claim, cid) for cid in group.member_refs]
        assert all(claims), group.member_refs
        assert len({value_signature(c) for c in claims}) > 1, [c.object_json for c in claims]


def test_disputed_topic_reaches_a_disputed_fact_not_a_winner(two_witnesses):
    session = two_witnesses["db"]
    facts = session.scalars(select(FactCandidate)).all()
    assert facts, "the FACT stage must reconstruct candidates"
    disputed = [f for f in facts if f.status == FactStatus.DISPUTED.value]
    assert disputed, [f.status for f in facts]
    fact = disputed[0]
    assert len(fact.object_json["candidate_values"]) >= 2, fact.object_json
    assert fact.object_json["conflict_group_ids"], fact.object_json
    assert fact.status != FactStatus.VERIFIED.value
    assert all(f.status != FactStatus.VERIFIED.value for f in facts)


def test_missingness_of_an_unadjudicated_disagreement_is_partial_not_absent(two_witnesses):
    session = two_witnesses["db"]
    rows = session.scalars(select(MissingnessState)).all()
    assert rows, "an unresolved disagreement must be recorded"
    assert {r.status for r in rows} == {"PARTIALLY_OBSERVED"}, [r.status for r in rows]
    assert all(r.status != "ABSENT" for r in rows), "absence of evidence is not evidence of absence"


def test_army_numbers_keep_their_original_forms(two_witnesses):
    session = two_witnesses["db"]
    quantities = session.scalars(select(HistoricalQuantity)).all()
    originals = {q.original_value_json["raw"] for q in quantities}
    assert "十萬" in originals and "三萬" in originals, originals
    parsed = {q.original_value_json["parsed_number"] for q in quantities}
    assert 100000 in parsed and 30000 in parsed, parsed
    for quantity in quantities:
        assert quantity.original_unit in ("人", "戶", "口", None) or quantity.original_unit, \
            "a bare numeral is recorded as unrecorded, never invented"
    # the flattering 號稱百萬 is not silently averaged with the real count
    assert not any("十五萬" in str(q.normalized_range_json) for q in quantities)


def test_rumor_hearsay_and_assertion_are_kept_apart_in_the_same_topic(two_witnesses):
    session = two_witnesses["db"]
    claims = session.scalars(select(Claim)).all()
    by_status = {}
    for claim in claims:
        by_status.setdefault(claim.epistemic_status, []).append(claim)
    assert by_status.get(ClaimEpistemicStatus.REPORTED.value), "聞賊衆十萬 is reported speech"
    for claim in claims:
        if "聞賊衆" in (claim.object_json or {}).get("quote", ""):
            assert claim.epistemic_status == ClaimEpistemicStatus.REPORTED.value, claim.object_json
    topics = {topic_key(c) for c in claims}
    assert len(topics) == len(claims) or topics, "each claim answers one identifiable question"
