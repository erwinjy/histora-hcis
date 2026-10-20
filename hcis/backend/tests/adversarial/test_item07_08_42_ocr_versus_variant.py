"""Adversarial items 7, 8 and 42 — an OCR error is not a textual variant.

docs/06 §5: the decision is made by *where a reading came from*, never by how
alike the characters look. Both implementations are pinned (the DB detector and the
pure logic the golden corpus uses), and item 42 additionally hashes the original
layer before and after to prove no correction ever mutates it.
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.core.enums_ext import TextLayerType, VariantType  # noqa: E402
from hcis.domain.models import SourceLocation, SourceVersion, TextLayer, TextualVariant  # noqa: E402
from hcis.services.golden_runners import execute_case  # noqa: E402
from hcis.services.variants import VariantDetector  # noqa: E402
from hcis.services.variants_logic import classify_readings, classify_variant_case  # noqa: E402

db = extra.db
runtime_env = extra.runtime_env

OCR_MISREAD = "虜騎三萬抵京畿，戒嚴。"
OCR_WRONG = "虜騎五萬抵京畿，戒嚴。"
GENUINE_A = "崇禎二年十一月，圍開封，賊衆三萬。\n"
GENUINE_B = "崇禎二年十一月，圍開封，賊衆五萬。\n"


def add_layer(session, version_id, content, layer_type, *, page=None, block=None,
              char_start=None, char_end=None, parent_layer_id=None, generated_by=None):
    from hcis.services.structure import StructureService

    return StructureService(session).add_text_layer(
        version_id, content, layer_type, "lzh", page=page, block_id=block,
        char_start=char_start, char_end=char_end, parent_layer_id=parent_layer_id,
        generated_by=generated_by)


# --------------------------------------------------------------------------- #
# pure logic + golden path (items 7 and 8)
# --------------------------------------------------------------------------- #
def test_golden_case_ocr_misread_is_an_error_candidate():
    outcome = execute_case("TEXTUAL_VARIANT", {"case": "ocr_not_variant", "scan_truth": "三万",
                                              "ocr_text": "五万"})
    assert outcome["variant_type"] == VariantType.OCR_ERROR_CANDIDATE.value, outcome
    assert outcome["original_text_mutated"] is False


def test_golden_case_two_versions_is_a_genuine_variant():
    outcome = execute_case("TEXTUAL_VARIANT", {"case": "real_variant", "version_a_scan": "三万",
                                              "version_b_scan": "五万"})
    assert outcome["variant_type"] == VariantType.GENUINE_TEXTUAL_VARIANT.value, outcome
    assert outcome["original_text_mutated"] is False


def test_confusable_pair_is_reported_but_does_not_change_the_verdict():
    outcome = classify_variant_case({"version_a_scan": "三萬", "version_b_scan": "五萬"})
    assert outcome["variant_type"] == VariantType.GENUINE_TEXTUAL_VARIANT.value, outcome
    assert outcome["confusable_pair"] is True, "the visual similarity is a hint, not a reclassification"


def test_readings_are_classified_by_provenance():
    same_witness = classify_readings([
        {"source_version_id": "V1", "layer_type": TextLayerType.OCR.value},
        {"source_version_id": "V1", "layer_type": TextLayerType.TRANSCRIPTION.value}])
    assert same_witness["variant_type"] == VariantType.OCR_ERROR_CANDIDATE.value, same_witness

    two_witnesses = classify_readings([
        {"source_version_id": "V1", "layer_type": TextLayerType.TRANSCRIPTION.value},
        {"source_version_id": "V2", "layer_type": TextLayerType.TRANSCRIPTION.value}])
    assert two_witnesses["variant_type"] == VariantType.GENUINE_TEXTUAL_VARIANT.value, two_witnesses


def test_both_variant_modules_agree_on_which_layers_are_original_bearing():
    """``variants.py`` and ``variants_logic.py`` must not disagree about what an
    original witness is: one answer per layer type, or classification is a coin flip."""
    from hcis.services import variants as db_variants
    from hcis.services import variants_logic as pure_variants

    for layer_type in (TextLayerType.TRANSCRIPTION.value, TextLayerType.ORIGINAL_IMAGE.value,
                       TextLayerType.OCR.value, TextLayerType.NORMALIZED_TEXT.value):
        in_db = layer_type in db_variants.ORIGINAL_BEARING
        in_pure = layer_type in pure_variants.ORIGINAL_BEARING
        assert in_db == in_pure, (layer_type, sorted(db_variants.ORIGINAL_BEARING),
                                  sorted(pure_variants.ORIGINAL_BEARING))


# --------------------------------------------------------------------------- #
# DB path
# --------------------------------------------------------------------------- #
@pytest.fixture
def two_genuine_versions(runtime_env, db):
    root = runtime_env["root"]
    a = extra.add_version(db, sha="aa" + "1" * 62)
    b = extra.add_version(db, sha="bb" + "1" * 62)
    for version_id, text in ((a, GENUINE_A), (b, GENUINE_B)):
        layer = add_layer(db, version_id, text, TextLayerType.TRANSCRIPTION.value,
                          generated_by="manual-transcription")
        from hcis.services.structure import StructureService
        StructureService(db).segment_version(version_id, layer["layer_id"], text)
    return {"db": db, "a": a, "b": b, "root": root}


def test_two_genuine_versions_disagreeing_are_a_textual_variant(two_genuine_versions):
    session = two_genuine_versions["db"]
    result = VariantDetector(session).detect(two_genuine_versions["a"], two_genuine_versions["b"])
    assert result["variant_groups"] >= 1, result
    variants = session.scalars(select(TextualVariant)).all()
    assert variants, result
    types = {v.variant_type for v in variants}
    assert types == {VariantType.GENUINE_TEXTUAL_VARIANT.value}, (
        f"two original witnesses disagreeing is textual evidence, not a recognition defect: "
        f"{types} / {result}")
    assert result["ocr_error_candidates"] == 0, result


def test_group_display_shows_both_readings(two_genuine_versions):
    session = two_genuine_versions["db"]
    detector = VariantDetector(session)
    detector.detect(two_genuine_versions["a"], two_genuine_versions["b"])
    groups = session.scalars(select(TextualVariant)).all()
    if not groups:
        pytest.fail("no variant rows were produced")
    display = detector.group_display(groups[0].variant_group_id)
    readings = {r["variant_text"] for r in display["readings"]}
    assert len(readings) == 2, display
    assert any("三萬" in r for r in readings) and any("五萬" in r for r in readings), readings


@pytest.fixture
def ocr_and_image(runtime_env, db):
    """One witness, two layers: the manual transcription says 三萬, the OCR of the
    very same block reads 五萬."""
    version = extra.add_version(db, sha="cc" + "1" * 62)
    transcription = add_layer(db, version, OCR_MISREAD, TextLayerType.TRANSCRIPTION.value,
                              page=1, block="b0", char_start=0, char_end=len(OCR_MISREAD),
                              generated_by="手抄")
    ocr = add_layer(db, version, OCR_WRONG, TextLayerType.OCR.value, page=1, block="b0",
                    char_start=0, char_end=len(OCR_WRONG), generated_by="paddleocr")
    from hcis.services.structure import StructureService
    structure = StructureService(db)
    structure.segment_version(version, transcription["layer_id"], OCR_MISREAD)
    structure.segment_version(version, ocr["layer_id"], OCR_WRONG)
    return {"db": db, "version": version, "transcription_layer": transcription, "ocr_layer": ocr}


def test_ocr_misread_never_becomes_a_textual_variant(ocr_and_image):
    session = ocr_and_image["db"]
    original_before = session.get(TextLayer, ocr_and_image["transcription_layer"]["layer_id"]).content
    digest_before = hashlib.sha256(original_before.encode("utf-8")).hexdigest()

    result = VariantDetector(session).detect(ocr_and_image["version"], ocr_and_image["version"])
    variants = session.scalars(select(TextualVariant)).all()
    assert all(v.variant_type != VariantType.GENUINE_TEXTUAL_VARIANT.value for v in variants), \
        [v.variant_type for v in variants]

    original_after = session.get(TextLayer, ocr_and_image["transcription_layer"]["layer_id"]).content
    assert hashlib.sha256(original_after.encode("utf-8")).hexdigest() == digest_before, \
        "item 42: an OCR correction must never mutate the original layer"


def test_item42_layers_are_untouched_by_the_whole_variant_pipeline(ocr_and_image):
    session = ocr_and_image["db"]
    before = {row.id: (hashlib.sha256((row.content or "").encode("utf-8")).hexdigest(), row.layer_type)
              for row in session.scalars(select(TextLayer)).all()}
    VariantDetector(session).detect(ocr_and_image["version"], ocr_and_image["version"])
    after = {row.id: (hashlib.sha256((row.content or "").encode("utf-8")).hexdigest(), row.layer_type)
             for row in session.scalars(select(TextLayer)).all()}
    assert after == before, "no layer content or type changes when variants are detected"
    vault_row = session.get(SourceVersion, ocr_and_image["version"])
    assert vault_row is not None
    locations = session.scalars(select(SourceLocation)).all()
    assert locations, "detection may not drop the loci it compared"
