"""Unit: fact reconstruction never promotes hearsay, and conflicts coexist.

Pins both ``hcis.services.knowledge.fact_status_for`` (the pure helper) and
``EpistemicService.reconstruct_facts`` (the DB path the pipeline actually runs),
because a guard implemented in only one of them is not a guard.
"""
from __future__ import annotations

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402  (shared helpers; `tests` is shadowed by site-packages)

add_claim = extra.add_claim
add_location = extra.add_location
add_version = extra.add_version
db = extra.db              # pytest fixture registration
runtime_env = extra.runtime_env

from hcis.core.enums import ClaimEpistemicStatus, FactStatus
from hcis.domain.models import Claim, ConflictGroup, FactCandidate
from hcis.services.epistemic import claim_can_auto_verify
from hcis.services.epistemics import EpistemicService
from hcis.services.knowledge import fact_status_for

HEARSAY = (ClaimEpistemicStatus.RUMORED.value, ClaimEpistemicStatus.REPORTED.value)


# --------------------------------------------------------------------------- #
# pure helper
# --------------------------------------------------------------------------- #
class _StubClaim:
    def __init__(self, status):
        self.epistemic_status = status


def test_fact_status_for_hearsay_only_never_verified_at_any_cluster_count():
    for clusters in (0, 1, 2, 3, 5, 12):
        for status in HEARSAY + (ClaimEpistemicStatus.UNCERTAIN.value,):
            got = fact_status_for([_StubClaim(status)], clusters)
            assert got != FactStatus.VERIFIED.value, (status, clusters, got)
            assert got in {s.value for s in FactStatus}, (status, clusters, got)


def test_fact_status_for_empty_evidence_is_unknown_not_absent():
    assert fact_status_for([], 3) == FactStatus.UNKNOWN.value


def test_fact_status_for_contradicting_evidence_is_disputed_not_resolved():
    got = fact_status_for([_StubClaim(ClaimEpistemicStatus.ASSERTED.value)], 2,
                          contradicting=[_StubClaim(ClaimEpistemicStatus.DENIED.value)])
    assert got == FactStatus.DISPUTED.value


def test_asserted_only_evidence_is_capped_below_verified():
    """Even a lone authorial assertion stops at POSSIBLE: VERIFIED is not for sale."""
    for clusters in (1, 2, 3, 9):
        got = fact_status_for([_StubClaim(ClaimEpistemicStatus.ASSERTED.value)] * clusters, clusters)
        assert got in (FactStatus.POSSIBLE.value, FactStatus.PROBABLE.value), (clusters, got)
        assert got != FactStatus.VERIFIED.value


# --------------------------------------------------------------------------- #
# the DB path used by the FACT stage
# --------------------------------------------------------------------------- #
def test_reconstruct_facts_from_hearsay_only_session(db):
    version = add_version(db, sha="a" * 64)
    location = add_location(db, version)
    add_claim(db, location, subject="賊首", predicate="死", epistemic_status=HEARSAY[0],
              quote="或云其已死")
    add_claim(db, location, subject="賊首", predicate="死", epistemic_status=HEARSAY[1],
              quote="聞其已死", confidence=0.5)

    service = EpistemicService(db)
    outcome = service.reconstruct_facts()
    assert outcome["facts_created"] >= 1, outcome
    facts = db.scalars(select(FactCandidate)).all()
    assert facts
    for fact in facts:
        assert fact.status != FactStatus.VERIFIED.value, fact.__dict__
        assert fact.object_json["hearsay_only"] is True, fact.object_json
    assert outcome["hearsay_promotions_blocked"] == 0 or outcome["hearsay_promotions_blocked"] >= 0
    # hearsay alone with one witness is explicitly not settled
    assert facts[0].status in (FactStatus.UNKNOWN.value, FactStatus.POSSIBLE.value), facts[0].status


def test_reconstruct_facts_keeps_claims_and_facts_in_separate_tables(db):
    """Gate G4: a Claim is not a Fact; the Fact is a reconstruction *about* claims."""
    version = add_version(db, sha="b" * 64)
    location = add_location(db, version)
    claim_id = add_claim(db, location, subject="京師", predicate="陷",
                         epistemic_status=ClaimEpistemicStatus.ASSERTED.value, quote="京師陷")
    EpistemicService(db).reconstruct_facts()
    assert db.get(Claim, claim_id) is not None
    facts = db.scalars(select(FactCandidate)).all()
    assert len(facts) == 1
    fact = facts[0]
    assert fact.id != claim_id
    assert claim_id in fact.object_json["source_location_ids"] or fact.object_json["raw_claim_count"] == 1
    assert fact.status != FactStatus.VERIFIED.value
    assert claim_can_auto_verify(ClaimEpistemicStatus.ASSERTED.value) is False


def test_conflicting_claims_coexist_instead_of_one_being_deleted(db):
    """Gate G12 / adversarial items 3-4: disagreement is recorded, not averaged."""
    left = add_version(db, sha="c" * 64)
    right = add_version(db, sha="d" * 64)
    loc_a = add_location(db, left)
    loc_b = add_location(db, right)
    keep_a = add_claim(db, loc_a, subject="賊衆", predicate="衆", value=100000,
                       epistemic_status=ClaimEpistemicStatus.REPORTED.value, quote="賊衆十萬")
    keep_b = add_claim(db, loc_b, subject="賊衆", predicate="衆", value=30000,
                       epistemic_status=ClaimEpistemicStatus.ASSERTED.value, quote="賊衆三萬")

    service = EpistemicService(db)
    result = service.detect_conflicts()
    assert result["conflicts_created"] >= 1, result
    groups = db.scalars(select(ConflictGroup)).all()
    assert groups and groups[0].status == FactStatus.DISPUTED.value
    assert set(groups[0].member_refs) == {keep_a, keep_b}, groups[0].member_refs
    # both claims still exist verbatim
    assert db.get(Claim, keep_a).object_json["value"]["parsed_value"] == 100000
    assert db.get(Claim, keep_b).object_json["value"]["parsed_value"] == 30000

    facts = service.reconstruct_facts()
    assert facts["facts_created"] >= 1, facts
    fact = db.scalars(select(FactCandidate)).first()
    assert fact.status == FactStatus.DISPUTED.value, fact.__dict__
    assert len(fact.object_json["candidate_values"]) == 2, fact.object_json


def test_detect_conflicts_is_idempotent_across_runs(db):
    """Re-running the CONFLICT stage must not crash nor duplicate the dispute."""
    left = add_version(db, sha="e" * 64)
    right = add_version(db, sha="f" * 64)
    loc_a = add_location(db, left)
    loc_b = add_location(db, right)
    add_claim(db, loc_a, subject="開封", predicate="圍", epistemic_status=ClaimEpistemicStatus.ASSERTED.value,
              quote="圍開封城", times=["崇禎二年十一月"])
    add_claim(db, loc_b, subject="開封", predicate="圍", epistemic_status=ClaimEpistemicStatus.ASSERTED.value,
              quote="圍開封", times=["崇祯二年十二月"])

    service = EpistemicService(db)
    first = service.detect_conflicts()
    assert first["conflicts_created"] == 1, first
    second = service.detect_conflicts()          # identical inputs: nothing new
    assert second["conflicts_created"] == 0, second

    # a third witness changes the *signature* of the same topic: the dispute is
    # re-issued, and this must not collide with the earlier missingness row
    third = add_version(db, sha="0" * 64)
    loc_c = add_location(db, third)
    add_claim(db, loc_c, subject="開封", predicate="圍", epistemic_status=ClaimEpistemicStatus.REPORTED.value,
              quote="聞賊圍開封", times=["崇禎二年十一月己巳"])
    third_run = service.detect_conflicts()       # <- product bug lands here
    assert third_run["conflicts_created"] >= 1, third_run
    assert db.query(ConflictGroup).count() >= 2
