"""Unit: FTS5 CJK substring search round-trip (Gate G3 / docs/07).

The derived index must find a classical-Chinese phrase that is *inside* a longer
sentence, and must not invent hits. Drop-and-rebuild is asserted too, because the
index is a projection, not the truth.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.derived import fts  # noqa: E402
from hcis.domain.models import Segment  # noqa: E402

runtime_env = extra.runtime_env
db = extra.db
NARRATIVE_A = extra.NARRATIVE_A


@pytest.fixture
def indexed(runtime_env, db):
    imported = extra.ingest_text(db, runtime_env["root"], NARRATIVE_A, "史料 甲.txt", title="明季北略")
    extra.run_pipeline(db, imported["source_version_id"], stages=["PARSE", "SEGMENT", "CLAIM", "INDEX"])
    from hcis.core.db import get_engine
    return {"engine": get_engine(), "version_id": imported["source_version_id"], "session": db,
            "root": runtime_env["root"]}


def test_cjk_spaced_and_query_phrase_build_a_substring_phrase():
    assert fts.cjk_spaced("賊衆十萬").split() == ["賊", "衆", "十", "萬"]
    assert fts.query_phrase("賊衆十萬") == '"賊 衆 十 萬"'
    assert fts.query_phrase("十萬") == '"十 萬"'
    assert fts.query_phrase("") == ""
    # latin text keeps its own token, CJK spacing must not damage it
    assert "1628" in fts.query_phrase("1628")


def test_fts5_operator_in_a_query_cannot_fabricate_or_crash_a_search(indexed):
    """A query carrying FTS5 syntax characters must either answer or come back
    empty — never raise, never invent a segment."""
    result = fts.search(indexed["engine"], "賊(and)衆")
    assert result["engine"] in ("fts5", "sql_fallback"), result
    for hit in result["hits"]:
        assert "賊" in hit["snippet"], hit


def test_substring_hit_round_trip(indexed):
    result = fts.search(indexed["engine"], "牆子嶺")
    assert result["engine"] == "fts5", result
    hits = result["hits"]
    assert hits, "a three-character phrase inside a longer sentence must be found"
    assert any("牆子嶺" in hit["snippet"] for hit in hits), hits
    for hit in hits:
        assert hit["source_version_id"] == indexed["version_id"], hit
        content = indexed["session"].scalars(
            select(Segment.content).where(Segment.id == hit["segment_id"])).first()
        assert content is not None, "a hit must resolve to a real segment"
        assert "牆子嶺" in content


def test_hearsay_phrase_is_findable_and_keeps_its_characters(indexed):
    hits = fts.search(indexed["engine"], "或云")["hits"]
    assert hits, "the hearsay sentence is indexed like any other"
    assert "或云" in hits[0]["snippet"]


def test_absent_expression_yields_no_hallucinated_hits(indexed):
    assert fts.search(indexed["engine"], "永樂九年鄭和下西洋")["hits"] == []


def test_delete_then_rebuild_restores_identical_hits(indexed):
    engine = indexed["engine"]
    before = {hit["segment_id"] for hit in fts.search(engine, "十萬")["hits"]}
    assert before
    assert fts.drop(engine)["status"] == "DROPPED"
    assert fts.rebuild(engine)["status"] == "REBUILT"
    after = {hit["segment_id"] for hit in fts.search(engine, "十萬")["hits"]}
    assert after == before, (before, after)


def test_version_scoped_search_does_not_leak_other_versions(indexed):
    other = extra.ingest_text(indexed["session"], indexed["root"], "崇禎十七年三月，京師戒嚴。",
                              "史料 乙.txt", title="another witness")
    extra.run_pipeline(indexed["session"], other["source_version_id"], stages=["PARSE", "SEGMENT", "INDEX"])
    scoped = fts.search(indexed["engine"], "京師", source_version_id=other["source_version_id"])["hits"]
    assert scoped, "the newly indexed version becomes searchable"
    assert {hit["source_version_id"] for hit in scoped} == {other["source_version_id"]}, scoped
