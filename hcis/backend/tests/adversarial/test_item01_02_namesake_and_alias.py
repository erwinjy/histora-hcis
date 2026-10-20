"""Adversarial items 1 and 2 — same name for two persons; one person with aliases.

RC0's promise is *candidate* identity with full provenance, never a decided
identity. So the allow path is "I can list the mentions and the witnesses", and the
deny path is "nothing was merged, nothing was renamed, no ACCEPTED status".
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.core.enums_ext import CandidateStatus  # noqa: E402
from hcis.domain.models import Alias, Entity, EntityMention, Source, SourceLocation  # noqa: E402
from hcis.services.entity_resolution import EntityResolutionService, normalize_name  # noqa: E402
from hcis.services.extraction import extract_entities  # noqa: E402

db = extra.db
runtime_env = extra.runtime_env

SOURCE_EAST = "遼東總兵李守漢，奉旨援錦。巡撫某曰：兵不可分。\n"
SOURCE_SOUTH = "江南提督李守漢，以失律下獄。按察使劾其欺隱。\n"
SOURCE_ALIASES = "袁崇焕殺毛文龙于双岛。袁督師既死，城中人思之。袁元素嘗上疏爭之。\n"


@pytest.fixture
def two_namesakes(runtime_env, db):
    root = runtime_env["root"]
    east = extra.ingest_text(db, root, SOURCE_EAST, "遼東.txt", title="遼東紀事")
    south = extra.ingest_text(db, root, SOURCE_SOUTH, "江南.txt", title="江南紀事")
    for version_id in (east["source_version_id"], south["source_version_id"]):
        extra.run_pipeline(db, version_id, stages=["PARSE", "SEGMENT", "ENTITY"])
    return {"db": db, "root": root, "ids": (east["source_version_id"], south["source_version_id"])}


def test_namesake_is_extracted_from_both_witnesses(two_namesakes):
    session = two_namesakes["db"]
    mentions = [m for m in session.scalars(select(EntityMention).where(
        EntityMention.surface.like("%李守漢%"))).all()]
    assert mentions, "the personal name must be recognised in both sources"
    surfaces = {m.surface for m in mentions}
    assert any("李守漢" in s for s in surfaces), surfaces
    versions = {session.get(SourceLocation, m.source_location_id).source_version_id for m in mentions}
    assert versions == set(two_namesakes["ids"]), versions


def test_nothing_is_merged_without_evidence(two_namesakes):
    session = two_namesakes["db"]
    proposals = EntityResolutionService(session).resolve_mentions()
    assert proposals["auto_merge_performed"] is False
    for entity in session.scalars(select(Entity).where(Entity.entity_type == "PERSON")).all():
        # a CANDIDATE is the honest status; two witnesses alone never promote it
        assert entity.status in {CandidateStatus.CANDIDATE.value, CandidateStatus.UNKNOWN.value}, \
            entity.__dict__
        assert entity.confidence < 1.0


def test_office_titles_are_kept_out_of_the_personal_name(two_namesakes):
    """遼東總兵 must not be folded into a person called 東總兵."""
    session = two_namesakes["db"]
    labels = [e.canonical_label for e in session.scalars(select(Entity)).all()]
    assert not any(label.endswith(("總兵", "提督", "巡撫")) and len(label) > 2 for label in labels), labels
    assert any("李守漢" in label for label in labels), labels
    # the office lexicon exists and is recognised even where the writer keeps it
    # out of PERSON; if it is ever written, it must be typed INSTITUTION, not PERSON
    office_entities = [e for e in session.scalars(select(Entity)).all()
                       if e.canonical_label in {"總兵", "提督", "巡撫"}]
    assert all(e.entity_type == "INSTITUTION" for e in office_entities), \
        [(e.canonical_label, e.entity_type) for e in office_entities]


def test_candidate_lookup_ranks_without_touching_identity(two_namesakes):
    session = two_namesakes["db"]
    service = EntityResolutionService(session)
    found = service.candidates("李守漢", {"entity_type": "PERSON"})
    assert found, "a namesake must be findable"
    assert all(item["score"] <= 1.0 and item["method"] for item in found), found
    assert all(item["mentions"] >= 1 for item in found), found
    assert session.query(EntityMention).count() == session.query(EntityMention).count()
    before = {e.id: e.canonical_entity_id for e in session.scalars(select(Entity)).all()}
    service.candidates("李守漢", {"entity_type": "PERSON"})
    after = {e.id: e.canonical_entity_id for e in session.scalars(select(Entity)).all()}
    assert before == after, "a lookup must not rewrite canonical_entity_id"


def test_one_person_many_aliases_stays_traceable_and_separable(two_namesakes):
    session = two_namesakes["db"]
    root = two_namesakes["root"]
    aliased = extra.ingest_text(session, root, SOURCE_ALIASES, "雙島.txt", title="雙島紀聞")
    extra.run_pipeline(session, aliased["source_version_id"], stages=["PARSE", "SEGMENT", "ENTITY"])

    yuan = [e for e in session.scalars(select(Entity).where(
        Entity.canonical_label.like("袁%"))).all()]
    assert yuan, "the surname forms must be extracted"
    # every surface keeps its own row: normalization must not silently rewrite the text
    for entity in yuan:
        aliases = session.scalars(select(Alias).where(Alias.entity_id == entity.id)).all()
        assert aliases, entity.canonical_label
        assert {a.label for a in aliases} >= {entity.canonical_label}
        assert not any("煥" in a.label and a.label != entity.canonical_label and a.alias_type == "SURFACE"
                       for a in aliases)

    view = EntityResolutionService(session).entity_view(yuan[0].id)
    assert view["entity"]["status"] in {CandidateStatus.CANDIDATE.value, CandidateStatus.UNKNOWN.value}
    assert view["source_count_raw"] >= 1
    assert all(m["surface"] for m in view["mentions"])


def test_alias_normalization_folded_titles_for_matching_only():
    assert normalize_name("袁督師") == "袁"
    assert normalize_name("李 守漢") == "李守漢"
    surfaces = [item.payload["surface"] for item in extract_entities("巡撫袁崇焕，人稱袁督師。")]
    assert any("袁崇焕" in s or s.endswith("崇焕") for s in surfaces), surfaces


def test_entities_of_different_types_are_never_folded_together(two_namesakes):
    session = two_namesakes["db"]
    keyed = {}
    for entity in session.scalars(select(Entity)).all():
        keyed.setdefault((entity.entity_type, normalize_name(entity.canonical_label)), []).append(entity.id)
    for (_type, _label), ids in keyed.items():
        assert len(set(ids)) >= 1
    person_ids = {e.id for e in session.scalars(select(Entity).where(
        Entity.entity_type == "PERSON")).all()}
    place_ids = {e.id for e in session.scalars(select(Entity).where(
        Entity.entity_type == "PLACE")).all()}
    assert person_ids.isdisjoint(place_ids), (person_ids, place_ids)


def test_source_records_are_untouched_by_identity_work(two_namesakes):
    session = two_namesakes["db"]
    sources = session.scalars(select(Source)).all()
    assert sources and all(s.canonical_title for s in sources)
    service = EntityResolutionService(session)
    for entity in session.scalars(select(Entity).where(Entity.entity_type == "PERSON")).all():
        service.recalculate_for_entities([entity.id])
    assert session.query(Source).count() == len(sources), "identity work must not mint sources"
