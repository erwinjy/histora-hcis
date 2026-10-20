"""Adversarial item 38 — a translation-derived Claim must trace back to the original layer.

P0-3 / docs/30. A modern-language reading is a *layer* with a parent, never a
replacement of the classical text; a claim built on it has to name the layer it
ultimately rests on.
"""
from __future__ import annotations

import sys
import hashlib
from pathlib import Path

import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.core.enums_ext import TextLayerType  # noqa: E402
from hcis.domain.models import Claim, SourceLocation, TextLayer  # noqa: E402
from hcis.services.knowledge import KnowledgeWriter  # noqa: E402
from hcis.services.structure import StructureService, script_for, segment_text  # noqa: E402

db = extra.db
runtime_env = extra.runtime_env

ORIGINAL = "崇禎二年十一月己巳，虜兵入牆子嶺，京師戒嚴。\n"
TRANSLATION = "崇祯二年十一月初三，清军攻破墙子岭，京师宣布戒严。\n"
MODERN = "1629 年冬，后金军队入墙子岭，北京戒严。\n"


@pytest.fixture
def layered(runtime_env, db):
    imported = extra.ingest_text(db, runtime_env["root"], ORIGINAL, "原文.txt", title="崇禎長編")
    version_id = imported["source_version_id"]
    structure = StructureService(db)
    original_layer = structure.add_text_layer(version_id, ORIGINAL,
                                             TextLayerType.TRANSCRIPTION.value, "lzh",
                                             generated_by="手抄錄入")
    translation = structure.add_text_layer(version_id, TRANSLATION,
                                           TextLayerType.TRANSLATION.value, "zh",
                                           parent_layer_id=original_layer["layer_id"],
                                           generated_by="現代譯注")
    explanation = structure.add_text_layer(version_id, MODERN,
                                          TextLayerType.MODERN_LANGUAGE_EXPLANATION.value, "zh",
                                          parent_layer_id=translation["layer_id"],
                                          generated_by="編註說明")
    return {"db": db, "version_id": version_id, "structure": structure,
            "original": original_layer, "translation": translation, "explanation": explanation}


def test_translation_claim_traces_to_the_original_layer(layered):
    session = layered["db"]
    chain = layered["structure"].trace_to_original(layered["explanation"]["layer_id"])
    assert [entry["layer_id"] for entry in chain] == [
        layered["explanation"]["layer_id"], layered["translation"]["layer_id"],
        layered["original"]["layer_id"]], chain
    assert chain[-1]["layer_type"] == TextLayerType.TRANSCRIPTION.value, chain
    assert "崇禎二年" in chain[-1]["content"], chain[-1]
    assert chain[-1]["parent_layer_id"] is None, "the original is the root of the chain"


def test_a_claim_on_a_translation_layer_keeps_its_layer_provenance(layered):
    session = layered["db"]
    version_id = layered["version_id"]
    structure = layered["structure"]
    segmented = structure.segment_version(version_id, layered["translation"]["layer_id"], TRANSLATION)
    assert segmented["total"] >= 1, segmented
    counts = KnowledgeWriter(session).extract_version(version_id)
    assert counts["claims"] >= 1, counts
    claims = session.scalars(select(Claim)).all()
    translation_claims = [c for c in claims
                          if c.text_layer_id == layered["translation"]["layer_id"]]
    assert translation_claims, [c.text_layer_id for c in claims]
    for claim in translation_claims:
        chain = structure.trace_to_original(claim.text_layer_id)
        assert chain and chain[-1]["layer_id"] == layered["original"]["layer_id"], claim.id
        assert chain[-1]["layer_type"] == TextLayerType.TRANSCRIPTION.value
        # the claim points at a real locus inside this very version
        assert session.get(TextLayer, claim.text_layer_id) is not None


def test_original_layer_is_never_edited_by_the_translation(layered):
    session = layered["db"]
    original = session.get(TextLayer, layered["original"]["layer_id"])
    assert original.content == ORIGINAL, "adding a translation must not touch the original"
    assert original.layer_type == TextLayerType.TRANSCRIPTION.value
    assert original.language == "lzh"
    assert layered["translation"]["layer_id"] != original.id
    # a translation is a derived layer, never an original-bearing witness
    assert TextLayerType.TRANSLATION.value in {entry.value for entry in
                                               __import__("hcis.core.enums_ext",
                                                          fromlist=["DERIVED_LAYERS"]).DERIVED_LAYERS}


def test_layers_for_a_location_expose_every_reading(layered):
    """P0-3: readings of the same span are layers on ONE SourceLocation.

    The locked ``SourceLocation`` has no layer-type dimension, so a
    transcription, its translation and a modern explanation of the same span
    legitimately share a locus; what separates them is ``layer_type`` plus the
    parent chain, and what stops a modern reading from masquerading as the
    source is that only a transcription defines the locus quote hash.
    """
    session = layered["db"]
    original_location = session.get(TextLayer, layered["original"]["layer_id"]).source_location_id
    entries = layered["structure"].layers_for_location(original_location)
    by_type = {e["layer_type"]: e for e in entries}
    assert set(by_type) == {TextLayerType.TRANSCRIPTION.value,
                            TextLayerType.TRANSLATION.value,
                            TextLayerType.MODERN_LANGUAGE_EXPLANATION.value}, entries
    assert by_type[TextLayerType.TRANSCRIPTION.value]["layer_id"] == layered["original"]["layer_id"]
    assert by_type[TextLayerType.TRANSCRIPTION.value]["parent_layer_id"] is None
    assert by_type[TextLayerType.TRANSLATION.value]["parent_layer_id"] == layered["original"]["layer_id"]
    assert by_type[TextLayerType.MODERN_LANGUAGE_EXPLANATION.value]["parent_layer_id"] == \
        layered["translation"]["layer_id"]
    assert len({e["layer_id"] for e in entries}) == len(entries), "each reading is its own row"
    # the locus quotes what the source says, not what a translator wrote
    location = session.get(SourceLocation, original_location)
    assert location.quote_hash == hashlib.sha256(ORIGINAL.strip().encode()).hexdigest(), location.quote_hash


def test_a_translation_never_defines_the_locus_quote(db, runtime_env):
    """Adding the modern reading *first* must not make it the source's words."""
    imported = extra.ingest_text(db, runtime_env["root"], ORIGINAL, "譯先.txt", title="譯先")
    version_id = imported["source_version_id"]
    structure = StructureService(db)
    translation = structure.add_text_layer(version_id, TRANSLATION,
                                           TextLayerType.TRANSLATION.value, "zh",
                                           generated_by="現代譯注")
    location = db.get(SourceLocation, translation["location_id"])
    assert location.quote_hash is None, "a derived reading cannot be the locus quote"
    original = structure.add_text_layer(version_id, ORIGINAL,
                                        TextLayerType.TRANSCRIPTION.value, "lzh",
                                        generated_by="手抄錄入")
    assert original["location_id"] == translation["location_id"]
    db.expire_all()
    location = db.get(SourceLocation, translation["location_id"])
    assert location.quote_hash == hashlib.sha256(ORIGINAL.strip().encode()).hexdigest()


def test_trace_to_original_survives_a_parent_cycle():
    """A malformed chain must not hang the provenance walk."""
    from hcis.core.ids import det_id
    import uuid

    session = None  # built on the fixture session below


def test_trace_cycle_guard(db, runtime_env):
    imported = extra.ingest_text(db, runtime_env["root"], "崇禎元年，大旱。\n", "循環.txt", title="循環")
    structure = StructureService(db)
    a = structure.add_text_layer(imported["source_version_id"], "甲文本",
                                 TextLayerType.TRANSCRIPTION.value, "lzh")
    b = structure.add_text_layer(imported["source_version_id"], "乙譯",
                                 TextLayerType.TRANSLATION.value, "zh", parent_layer_id=a["layer_id"])
    # corrupt the chain on purpose: a points back at b
    db.get(TextLayer, a["layer_id"]).parent_layer_id = b["layer_id"]
    db.commit()
    chain = structure.trace_to_original(b["layer_id"])
    assert len(chain) == 2, chain
    assert {entry["layer_id"] for entry in chain} == {a["layer_id"], b["layer_id"]}


def test_script_detection_keeps_manchu_and_cjk_apart():
    assert script_for("崇禎二年") == "Han"
    assert script_for("abc") == "Latin"
    assert script_for("1629") == "Latin"
    assert script_for("") in ("Unknown",)
    assert script_for("ᠴᠣᠩᠵᠢ") == "Manchu"


def test_segmentation_offsets_point_at_the_original_characters():
    pieces = segment_text(ORIGINAL)
    assert pieces, ORIGINAL
    for piece in pieces:
        assert ORIGINAL[piece["char_start"]:piece["char_end"]] == piece["text"], piece
