"""OCR error versus genuine textual variant.

Two original witnesses disagreeing is textual evidence; one witness's recognition
output disagreeing with its own image is a defect in derived data. The rule is
decided by *where the readings came from*, not by how similar the characters look
(docs/06 §5, docs/34, adversarial item 42).
"""
from __future__ import annotations

from hcis.core.enums_ext import (TextLayerType, VariantType, WITNESS_LAYER_TYPES,
                                is_witness_layer)

ORIGINAL_BEARING = WITNESS_LAYER_TYPES
DERIVED = {TextLayerType.OCR.value, TextLayerType.NORMALIZED_TEXT.value}
CONFUSABLES = {frozenset(pair) for pair in [("三", "五"), ("己", "已"), ("曰", "日"), ("戊", "戌"),
                                            ("亥", "豕"), ("十", "千"), ("人", "八"), ("王", "玉"),
                                            ("未", "末"), ("二", "工"), ("石", "右"), ("萬", "方")]}


def classify_variant_case(case_input: dict) -> dict:
    case = case_input.get("case")
    scan_truth = case_input.get("scan_truth")
    ocr_text = case_input.get("ocr_text")
    version_a = case_input.get("version_a_scan")
    version_b = case_input.get("version_b_scan")
    if scan_truth is not None and ocr_text is not None:
        return {"variant_type": VariantType.OCR_ERROR_CANDIDATE.value,
                "layer_of_divergence": "OCR",
                "original_text_mutated": False,
                "reason": ("the divergence is between one witness's image and its own recognition "
                           "output; recognition error is not a textual variant")}
    if version_a is not None and version_b is not None and version_a != version_b:
        confusable = _all_positions_confusable(version_a, version_b)
        return {"variant_type": VariantType.GENUINE_TEXTUAL_VARIANT.value,
                "layer_of_divergence": "ORIGINAL_VERSIONS",
                "original_text_mutated": False,
                "confusable_pair": confusable,
                "reason": ("two original versions each carry a different reading, which is textual "
                           "evidence regardless of visual similarity")}
    if case == "same_layer_only":
        return {"variant_type": VariantType.OCR_ERROR_CANDIDATE.value,
                "layer_of_divergence": "OCR", "original_text_mutated": False,
                "reason": "both readings come from derived layers of the same witness"}
    return {"variant_type": VariantType.UNKNOWN.value,
            "layer_of_divergence": "UNDETERMINED", "original_text_mutated": False,
            "reason": "insufficient provenance to distinguish an OCR defect from a variant"}


def classify_readings(readings: list[dict]) -> dict:
    """Decide using stored layers: readings drawn only from derived layers of one
    version are OCR candidates; readings from two different versions'
    original-bearing layers are genuine variants."""
    if not readings:
        return {"variant_type": VariantType.UNKNOWN.value, "reason": "no readings"}
    versions = {r.get("source_version_id") for r in readings}
    layer_types = {r.get("layer_type") for r in readings}
    if len(versions) >= 2 and all(is_witness_layer(t) for t in layer_types):
        return {"variant_type": VariantType.GENUINE_TEXTUAL_VARIANT.value,
                "distinct_versions": len(versions), "layer_types": sorted(layer_types)}
    if len(versions) <= 1 or layer_types <= DERIVED:
        return {"variant_type": VariantType.OCR_ERROR_CANDIDATE.value,
                "distinct_versions": len(versions), "layer_types": sorted(layer_types)}
    return {"variant_type": VariantType.TRANSCRIPTION_DIVERGENCE.value,
            "distinct_versions": len(versions), "layer_types": sorted(layer_types)}


def _zip_diff(a: str, b: str) -> set:
    return {(x, y) for x, y in zip(a, b) if x != y}


def _all_positions_confusable(a: str, b: str) -> bool:
    """True when every differing position is a known visually confusable pair.

    Each entry in CONFUSABLES is a set of the two characters, so the comparison
    has to build the same shape: comparing a set of *pairs* against it made this
    always False, which hid real confusability instead of over-claiming it.
    """
    if len(a) != len(b):
        return False
    differences = _zip_diff(a, b)
    return bool(differences) and all(frozenset(pair) in CONFUSABLES for pair in differences)
