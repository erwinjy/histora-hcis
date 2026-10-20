"""Adversarial item 10 — MERGE then SPLIT round-trip.

Gate G10 / docs/05. The non-negotiables pinned here: merging never deletes an
original entity, splitting never copies every old relation onto both children, and
a mention nobody can decide about is left with no entity (UNKNOWN) instead of being
guessed.
"""
from __future__ import annotations

import sys
import uuid
from pathlib import Path

import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.core.enums import ClaimEpistemicStatus  # noqa: E402
from hcis.core.enums_ext import CandidateStatus, EntityAction  # noqa: E402
from hcis.domain.models import (Alias, AuditEvent, Claim, DependencyEdge, Entity,  # noqa: E402
                                EntityMention)
from hcis.domain.models_ext import Adjudication, DerivedState  # noqa: E402
from hcis.services.entity_resolution import EntityResolutionService, normalize_name  # noqa: E402
from hcis.services.knowledge import KnowledgeWriter  # noqa: E402

db = extra.db
runtime_env = extra.runtime_env


def _person(session, label, *, entity_id=None):
    entity = Entity(id=entity_id or str(uuid.uuid4()), entity_type="PERSON", canonical_label=label,
                    status=CandidateStatus.CANDIDATE.value, confidence=0.4)
    session.add(entity)
    session.commit()
    return entity.id


def _mention(session, entity_id, version_id, surface, *, block="b0"):
    location = extra.add_location(session, version_id, block_id=block)
    mention = EntityMention(id=str(uuid.uuid4()), entity_id=entity_id, source_location_id=location,
                            surface=surface, confidence=0.5)
    session.add(mention)
    session.commit()
    return mention.id, location


def test_same_name_is_not_enough_to_be_one_person(db):
    """Two rows for one name stay two candidates until evidence merges them."""
    left = _person(db, "李守漢")
    right = _person(db, "李守漢")
    assert left != right
    proposals = EntityResolutionService(db).resolve_mentions()
    assert proposals["auto_merge_performed"] is False
    assert any(set(item["entity_ids"]) == {left, right} for item in proposals["merge_proposals"]), proposals
    assert db.get(Entity, left).status == CandidateStatus.CANDIDATE.value
    assert db.get(Entity, right).status == CandidateStatus.CANDIDATE.value


def test_auto_merge_by_threshold_is_refused(db):
    left = _person(db, "王樸")
    _person(db, "王樸")
    with pytest.raises(ValueError, match="auto-merge is disabled"):
        EntityResolutionService(db).resolve_mentions(auto_merge_threshold=0.99)
    assert db.get(Entity, left).canonical_entity_id is None, "nothing may merge behind the user's back"


def test_merge_keeps_every_original_and_records_the_reason(db):
    canonical = _person(db, "袁崇煥")
    absorbed = _person(db, "袁督師")
    db.add(Alias(id=str(uuid.uuid4()), entity_id=absorbed, label="袁督師", alias_type="TITLE"))
    db.commit()
    version = extra.add_version(db, sha="m1" + "0" * 62)
    first_mention, _loc1 = _mention(db, canonical, version, "袁崇煥", block="b0")
    second_mention, _loc2 = _mention(db, absorbed, version, "袁督師", block="b1")

    result = EntityResolutionService(db).merge(
        canonical, [absorbed], reason="同一人：奏疏署名與職稱並見",
        evidence_refs=[first_mention, second_mention], actor="USER", lock_level="HARD")

    assert result["originals_preserved"] is True
    assert db.get(Entity, canonical) is not None and db.get(Entity, absorbed) is not None
    assert db.get(Entity, absorbed).canonical_entity_id == canonical
    assert db.get(Entity, absorbed).status == CandidateStatus.SUPERSEDED.value
    assert db.get(EntityMention, second_mention).entity_id == canonical
    aliases = {a.label for a in db.scalars(select(Alias).where(Alias.entity_id == canonical)).all()}
    assert "袁督師" in aliases, aliases
    audits = db.scalars(select(AuditEvent).where(AuditEvent.event_type == "ENTITY_MERGE")).all()
    assert audits and audits[0].details_json["absorbed"] == [absorbed]
    adjudications = db.scalars(select(Adjudication).where(
        Adjudication.action == EntityAction.MERGE.value)).all()
    assert adjudications and adjudications[0].lock_level == "HARD"
    assert adjudications[0].reason == "同一人：奏疏署名與職稱並見"

    view = EntityResolutionService(db).entity_view(canonical)
    assert {m["surface"] for m in view["mentions"]} >= {"袁崇煥", "袁督師"}, view["mentions"]
    assert any(entry["action"] == "MERGE" for entry in view["merge_split_audit"]), view


def test_merge_then_split_round_trip_leaves_undecidable_mentions_unknown(db):
    """The full round trip: A+B -> A, then A -> (A1, A2) with one mention nobody
    can attribute. Nothing is destroyed on either leg."""
    parent = _person(db, "毛文龍")
    twin = _person(db, "毛帥")
    version = extra.add_version(db, sha="m2" + "0" * 62)
    m1, loc1 = _mention(db, parent, version, "毛文龍", block="b0")
    m2, loc2 = _mention(db, parent, version, "毛文龍", block="b1")
    m3, loc3 = _mention(db, twin, version, "毛帥", block="b2")
    claim_id = extra.add_claim(db, loc2, subject="毛文龍", predicate="誅",
                              epistemic_status=ClaimEpistemicStatus.ASSERTED.value,
                              quote="毛文龍誅之")

    service = EntityResolutionService(db)
    merged = service.merge(parent, [twin], reason="毛帥即毛文龍之稱", evidence_refs=[m3])
    assert merged["relinked_mentions"] == 1
    assert db.get(EntityMention, m3).entity_id == parent
    assert {m.id for m in db.scalars(select(EntityMention).where(
        EntityMention.entity_id == parent)).all()} == {m1, m2, m3}
    stale = db.scalars(select(DerivedState).where(DerivedState.is_stale.is_(True))).all()
    assert any(row.derived_ref == claim_id for row in stale), [r.derived_ref for r in stale]

    children = service.split(parent, {m1: "毛文龍(遼東)", m3: "毛文龍(鎮江)"},
                             reason="同名二人：遼東與鎮江各一人",
                             new_entities=[{"canonical_label": "毛文龍(遼東)", "entity_type": "PERSON"},
                                           {"canonical_label": "毛文龍(鎮江)", "entity_type": "PERSON"}])

    east_id = children["created"]["毛文龍(遼東)"]
    zhenjiang_id = children["created"]["毛文龍(鎮江)"]

    # ---- nothing is destroyed by the round trip (these all hold today)
    for entity_id in (parent, twin, east_id, zhenjiang_id):
        assert db.get(Entity, entity_id) is not None, entity_id
    assert db.query(EntityMention).count() == 3, "no mention may be lost by a round trip"
    assert db.get(Claim, claim_id) is not None, "the claim is not rewritten by identity surgery"
    assert db.get(Entity, parent).status == CandidateStatus.SUPERSEDED.value
    assert children["relations_not_copied"] is True
    events = db.scalars(select(AuditEvent).where(AuditEvent.event_type.in_(
        ["ENTITY_MERGE", "ENTITY_SPLIT"]))).all()
    assert {e.event_type for e in events} == {"ENTITY_MERGE", "ENTITY_SPLIT"}
    adjudications = db.scalars(select(Adjudication).where(Adjudication.object_ref == parent)).all()
    assert {a.action for a in adjudications} == {EntityAction.MERGE.value, EntityAction.SPLIT.value}

    # ---- the distribution the signature promises (docs/05 MERGE/SPLIT)
    assert children["moved_mentions"] == 2, children
    assert db.get(EntityMention, m1).entity_id == east_id
    assert db.get(EntityMention, m3).entity_id == zhenjiang_id
    assert children["unresolved_mentions"] == 1, children
    leftover = db.get(EntityMention, m2)
    assert leftover.entity_id is None, "undecidable must stay undecidable"
    assert leftover.surface == "毛文龍", "and keep its original characters"
    assert [m["id"] for m in service.entity_view(east_id)["mentions"]] == [m1]
    assert [m["id"] for m in service.entity_view(zhenjiang_id)["mentions"]] == [m3]


def test_split_onto_pre_existing_children_moves_mentions_and_leaves_the_rest_unknown(db):
    """The same operation does work when the children already exist — which proves
    the failure above is the un-flushed child rows, not the assignment map."""
    parent = _person(db, "趙率教")
    child_a = _person(db, "趙率教(關門)")
    child_b = _person(db, "趙率教(寧遠)")
    version = extra.add_version(db, sha="m6" + "0" * 62)
    ma, _l1 = _mention(db, parent, version, "趙率教", block="b0")
    mb, _l2 = _mention(db, parent, version, "趙率教", block="b1")
    mc, _l3 = _mention(db, parent, version, "趙率教", block="b2")

    result = EntityResolutionService(db).split(parent, {ma: child_a, mb: child_b}, reason="兩地各一人")
    assert result["moved_mentions"] == 2, result
    assert db.get(EntityMention, ma).entity_id == child_a
    assert db.get(EntityMention, mb).entity_id == child_b
    assert db.get(EntityMention, mc).entity_id is None, "undecidable stays UNKNOWN"
    assert result["unresolved_mentions"] == 1, result


def test_relink_moves_one_mention_and_stays_auditable(db):
    target = _person(db, "王樸")
    other = _person(db, "王輔")
    version = extra.add_version(db, sha="m3" + "0" * 62)
    mention, _loc = _mention(db, target, version, "王樸")
    outcome = EntityResolutionService(db).relink(mention, other, reason="此條屬王輔")
    assert outcome["before"] == target and outcome["after"] == other
    assert db.get(EntityMention, mention).entity_id == other
    events = db.scalars(select(AuditEvent).where(AuditEvent.event_type == "ENTITY_RELINK")).all()
    assert events and events[0].details_json["reason"] == "此條屬王輔"
    with pytest.raises(KeyError):
        EntityResolutionService(db).relink(mention, "no-such-entity", reason="x")


def test_normalization_is_a_lookup_key_not_a_rewrite_of_the_source():
    """Titles fold for matching; the recorded surface keeps its characters."""
    assert normalize_name("袁督師") == "袁"
    assert normalize_name(" 李 守漢 ") == "李守漢"
    assert normalize_name("巡撫") == "" or normalize_name("巡撫大學士") == "巡撫"
    session_marker = normalize_name("張獻聲")
    assert session_marker == "張獻聲"


def test_writer_maintains_dependency_edges_for_stale_propagation(db):
    """RECALCULATE reaches dependants through DependencyEdge, never by rewriting."""
    version = extra.add_version(db, sha="m5" + "0" * 62)
    location = extra.add_location(db, version)
    entity, mention = KnowledgeWriter(db).ensure_entity(
        "PERSON", "劉澤深", source_location_id=location, confidence=0.5,
        mention_offset=(0, 3), segment_id="seg-1", source_version_id=version)
    edges = db.scalars(select(DependencyEdge).where(DependencyEdge.derived_ref == mention.id)).all()
    assert edges, "the mention must record what it depends on"
    upstreams = {e.upstream_ref for e in edges}
    assert {location, version, "seg-1"} <= upstreams, upstreams
    assert db.get(Entity, entity.id).status == CandidateStatus.CANDIDATE.value
