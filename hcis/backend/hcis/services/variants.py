"""Textual variant detection across source versions.

The discrimination that matters: two ORIGINAL versions disagreeing is a textual
variant; one version's OCR disagreeing with its own image is an OCR error
candidate. Conflating them fabricates textual criticism out of recognition
noise (docs/06 §5, Gate G7, adversarial item 42).
"""
from __future__ import annotations

import re
from difflib import SequenceMatcher

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.enums_ext import (RelationStatus, TextLayerType, VariantType,
                                WITNESS_LAYER_TYPES)
from hcis.core.ids import det_id
from hcis.domain.models import (DependencyEdge, Segment, SourceLocation, SourceVersion, TextLayer,
                                TextualVariant)
from hcis.domain.models_ext import DerivedState, VariantGroup
from hcis.services import edges
from hcis.services.epistemics import EpistemicService

# Characters a scanner plausibly confuses. Presence of one of these in a
# divergence lowers the "genuine variant" reading and raises OCR suspicion.
OCR_CONFUSABLES = {("三", "五"), ("己", "已"), ("曰", "日"), ("戊", "戌"), ("亥", "豕"),
                   ("十", "千"), ("万", "方"), ("人", "八"), ("干", "于"), ("氏", "民"),
                   ("王", "玉"), ("未", "末"), ("石", "右"), ("二", "工"), ("主", "王")}
ORIGINAL_BEARING = WITNESS_LAYER_TYPES


def _confusable_pair(a: str, b: str) -> bool:
    return (a, b) in OCR_CONFUSABLES or (b, a) in OCR_CONFUSABLES


class VariantDetector:
    def __init__(self, db: Session):
        self.db = db
        self.epistemic = EpistemicService(db)

    # ------------------------------------------------------------------ alignment
    def align_loci(self, version_a: str, version_b: str) -> list[dict]:
        """Pair up comparable passages across two versions by anchor similarity,
        so a locus can be normalised before readings are compared."""
        rows_a = self._body_segments(version_a)
        rows_b = self._body_segments(version_b)
        pairs = []
        cursor_b = 0
        for seg_a in rows_a:
            best = None
            for candidate in rows_b[cursor_b:cursor_b + 12]:
                ratio = SequenceMatcher(None, _compact(seg_a.content), _compact(candidate.content)).ratio()
                if best is None or ratio > best[1]:
                    best = (candidate, ratio)
            if best and best[1] >= 0.45:
                cursor_b = rows_b.index(best[0]) + 1
                pairs.append({"segment_a": seg_a, "segment_b": best[0], "similarity": best[1]})
        return pairs

    def detect(self, version_a: str, version_b: str, *, scope_key: str = "GLOBAL") -> dict:
        created_groups = created_variants = ocr_suspects = 0
        for pair in self.align_loci(version_a, version_b):
            seg_a, seg_b = pair["segment_a"], pair["segment_b"]
            if _compact(seg_a.content) == _compact(seg_b.content):
                continue
            locus = det_id("locus", seg_a.source_location_id, seg_b.source_location_id)
            differences = self._character_differences(seg_a.content, seg_b.content)
            if not differences:
                continue
            layer_a = self.db.get(TextLayer, seg_a.text_layer_id)
            layer_b = self.db.get(TextLayer, seg_b.text_layer_id)
            both_original_bearing = (layer_a is not None and layer_b is not None and
                                     layer_a.layer_type in ORIGINAL_BEARING and
                                     layer_b.layer_type in ORIGINAL_BEARING)
            same_version_ocr = (seg_a.source_location_id == seg_b.source_location_id) or \
                (layer_a and layer_b and layer_a.layer_type == TextLayerType.OCR.value and
                 layer_b.layer_type == TextLayerType.OCR.value and
                 layer_a.source_location_id == layer_b.source_location_id)
            all_confusable = all(_confusable_pair(d["a"], d["b"]) for d in differences)
            # provenance decides the class: two original-bearing witnesses of two
            # different versions are textual evidence even when the differing
            # characters happen to be visually confusable. Confusability only
            # lowers confidence and is reported as a note, never as a reclassification.
            if same_version_ocr or not both_original_bearing:
                variant_type = VariantType.OCR_ERROR_CANDIDATE.value
                ocr_suspects += 1
            else:
                variant_type = VariantType.GENUINE_TEXTUAL_VARIANT.value
            if all_confusable and pair["similarity"] > 0.85:
                pair_confidence = round(min(0.9, pair["similarity"]) * 0.8, 3)
                confusable_note = True
            else:
                pair_confidence = round(min(0.9, pair["similarity"]), 3)
                confusable_note = False
            group_id = self.epistemic.ensure_variant_group(
                normalized_locus=locus, anchor_version_id=version_a,
                anchor_text=seg_a.content[:200],
                location_ids=[seg_a.source_location_id, seg_b.source_location_id],
                detection_method="segment_alignment_char_diff_v1",
                confidence=round(min(0.9, pair["similarity"]), 3))
            for side, segment in (("a", seg_a), ("b", seg_b)):
                text = segment.content if side == "a" else seg_b.content
                variant_id = self.epistemic.add_variant(
                    variant_group_id=group_id, source_location_id=segment.source_location_id,
                    variant_text=text[:500], variant_type=variant_type,
                    confidence=pair_confidence,
                    notes={"paired_with": seg_b.id if side == "a" else seg_a.id,
                           "differences": differences[:8],
                           "both_layers_original": both_original_bearing,
                           "confusable_characters": confusable_note,
                           "class_decided_by": "layer provenance, not character shape"})
                created_variants += 1
                edges.ensure_edge(self.db, variant_id, segment.id, "DERIVED_FROM")
            if self.db.get(DerivedState, det_id("derived-state", group_id)) is None:
                self.db.add(DerivedState(id=det_id("derived-state", group_id), derived_ref=group_id,
                                         derived_type="VariantGroup", is_stale=False, generation=1))
            created_groups += 1
        self.db.commit()
        return {"variant_groups": created_groups, "variants": created_variants,
                "ocr_error_candidates": ocr_suspects,
                "note": "OCR error candidates are recognition defects, not textual witnesses"}

    @staticmethod
    def _character_differences(text_a: str, text_b: str) -> list[dict]:
        compact_a, compact_b = _compact(text_a), _compact(text_b)
        matcher = SequenceMatcher(None, compact_a, compact_b)
        out = []
        for tag, i1, i2, j1, j2 in matcher.get_opcodes():
            if tag == "equal":
                continue
            for left, right in zip(compact_a[i1:i2], compact_b[j1:j2]):
                out.append({"a": left, "b": right, "confusable": _confusable_pair(left, right)})
        return out

    def _body_segments(self, version_id: str) -> list[Segment]:
        rows = self.db.scalars(select(Segment).join(
            SourceLocation, SourceLocation.id == Segment.source_location_id).where(
            SourceLocation.source_version_id == version_id,
            Segment.segment_type.in_(["BODY", "QUOTE", "NOTE"])).order_by(
            Segment.created_at, Segment.id)).all()
        return list(rows)

    def group_display(self, group_id: str) -> dict:
        """Side-by-side readings; the minority reading is never hidden."""
        group = self.db.get(VariantGroup, group_id)
        variants = self.db.scalars(select(TextualVariant).where(
            TextualVariant.variant_group_id == group_id)).all()
        return {"group_id": group_id, "normalized_locus": group.normalized_locus if group else None,
                "readings": [{"source_location_id": v.source_location_id, "variant_text": v.variant_text,
                              "variant_type": v.variant_type, "confidence": v.confidence,
                              "version_id": self._version_for_location(v.source_location_id)}
                             for v in variants],
                "distinct_types": sorted({v.variant_type for v in variants})}

    def _version_for_location(self, location_id: str) -> str | None:
        row = self.db.get(SourceLocation, location_id)
        return row.source_version_id if row else None


def _compact(text: str) -> str:
    return re.sub(r"[\s\u3000]+", "", text or "")
