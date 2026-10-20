"""Multilingual Text Layer service (docs/30, P0-3).

A ``SourceLocation`` may carry many derived text layers, but only the
original-bearing ones are evidence. This module therefore enforces a layer-type
predecessor table, keeps ``parent_layer_id`` provenance, and answers the one
question the acceptance gate asks: *given a Claim extracted from a translation,
what original layer does it walk back to?*

Language support is open-world by design: the shipped registry is a convenience,
not a whitelist. Adding 满文 / 吏读 / 谚文 / 梵文 requires no code change — a test
proves that an entirely unknown language code can still hold a layer.
"""
from __future__ import annotations

import re
import uuid
from datetime import datetime
from typing import Iterable, Optional

from hcis.core.enums_ext import DERIVED_LAYERS, ORIGINAL_BEARING_LAYERS, TextLayerType
from hcis.core.versions import build_versions, sha256_of
from hcis.domain.models import TextLayer

ENGINE_NAME = "hcis.text_layers"
RULE_VERSION = "text_layers_rc0_1"

# docs/30 requires these to be representable; the registry is extensible at runtime.
LANGUAGE_REGISTRY: dict[str, dict] = {
    "lzh": {"label": "文言文（Classical Chinese）", "scripts": ["HAN", "HANFAN"], "direction": "TTB"},
    "zh-Hans": {"label": "简体现代汉语", "scripts": ["HANS"], "direction": "LTR"},
    "zh-Hant": {"label": "繁体现代汉语", "scripts": ["HANT"], "direction": "TTB"},
    "en": {"label": "English", "scripts": ["LATIN"], "direction": "LTR"},
    "pt": {"label": "Português", "scripts": ["LATIN"], "direction": "LTR"},
    "es": {"label": "Español", "scripts": ["LATIN"], "direction": "LTR"},
    "la": {"label": "Latina", "scripts": ["LATIN"], "direction": "LTR"},
    "ja": {"label": "日本語", "scripts": ["HIRA", "KATA", "KANJI"], "direction": "TTB"},
    "ko": {"label": "한국어 / 諺文", "scripts": ["HANG"], "direction": "LTR"},
    "ko-Hanmun": {"label": "한문 / 朝鲜汉文（Hanmun）", "scripts": ["HAN"], "direction": "TTB"},
    "mnc": {"label": "ᠮᠠᠨᠵᡠ ᠪᡝ ᡠᠯᠠᠨ（Manchu, 满文）", "scripts": ["MANU", "LATIN"], "direction": "TTB"},
    "bo": {"label": "བོད་སྐད་（Tibetan）", "scripts": ["TIBT"], "direction": "LTR"},
    "mn": {"label": "Монгол（Mongolian）", "scripts": ["CYRL", "MONG"], "direction": "LTR"},
    "ar": {"label": "العربية", "scripts": ["ARAB"], "direction": "RTL"},
    "vi": {"label": "Tiếng Việt / 喃字", "scripts": ["LATIN", "NUSH"], "direction": "LTR"},
    "ru": {"label": "Русский", "scripts": ["CYRL"], "direction": "LTR"},
    "it": {"label": "Italiano", "scripts": ["LATIN"], "direction": "LTR"},
    "nl": {"label": "Nederlands", "scripts": ["LATIN"], "direction": "LTR"},
    "de": {"label": "Deutsch", "scripts": ["LATIN"], "direction": "LTR"},
    "und": {"label": "未定语言（UNKNOWN）", "scripts": [], "direction": "UNKNOWN"},
}

# layer_type -> allowed parent layer types (None means the chain root)
ALLOWED_PARENTS: dict[str, Optional[frozenset[str]]] = {
    TextLayerType.ORIGINAL_IMAGE: None,
    TextLayerType.TRANSCRIPTION: frozenset({TextLayerType.ORIGINAL_IMAGE}),
    TextLayerType.OCR: frozenset({TextLayerType.ORIGINAL_IMAGE}),
    TextLayerType.NORMALIZED_TEXT: frozenset({TextLayerType.TRANSCRIPTION, TextLayerType.OCR,
                                              TextLayerType.NORMALIZED_TEXT}),
    TextLayerType.TRANSLATION: frozenset({TextLayerType.TRANSCRIPTION, TextLayerType.OCR,
                                          TextLayerType.NORMALIZED_TEXT, TextLayerType.TRANSLATION}),
    TextLayerType.MODERN_LANGUAGE_EXPLANATION: frozenset({TextLayerType.TRANSCRIPTION, TextLayerType.OCR,
                                                          TextLayerType.NORMALIZED_TEXT,
                                                          TextLayerType.TRANSLATION,
                                                          TextLayerType.MODERN_LANGUAGE_EXPLANATION}),
}

_SCRIPT_RANGES = {
    "HAN": (0x4E00, 0x9FFF),
    "HANA": (0x3400, 0x4DBF),
    "HIRA": (0x3040, 0x309F),
    "KATA": (0x30A0, 0x30FF),
    "HANG": (0xAC00, 0xD7AF),
    "LATIN": (0x0041, 0x024F),
    "CYRL": (0x0400, 0x04FF),
    "ARAB": (0x0600, 0x06FF),
}

_MAX_CHAIN_DEPTH = 32


class LayerChainError(ValueError):
    """Raised when a layer would break the provenance chain docs/30 requires."""


def register_language(code: str, *, label: Optional[str] = None, scripts: Optional[Iterable[str]] = None,
                      direction: str = "UNKNOWN", replace: bool = False) -> dict:
    """Add a language without touching code (docs/30: extensible languages)."""
    key = (code or "").strip()
    if not key:
        raise ValueError("LANGUAGE_CODE_REQUIRED")
    if key in LANGUAGE_REGISTRY and not replace:
        LANGUAGE_REGISTRY[key].update({"label": label or LANGUAGE_REGISTRY[key]["label"],
                                       "scripts": list(scripts or LANGUAGE_REGISTRY[key]["scripts"]),
                                       "direction": direction})
        return LANGUAGE_REGISTRY[key]
    LANGUAGE_REGISTRY[key] = {"label": label or f"UNLABELLED({key})",
                              "scripts": list(scripts or []), "direction": direction,
                              "registered_at": datetime.utcnow().isoformat()}
    return LANGUAGE_REGISTRY[key]


def known_languages() -> dict:
    return dict(LANGUAGE_REGISTRY)


def is_registered_language(code: str) -> bool:
    return (code or "").strip() in LANGUAGE_REGISTRY


def detect_scripts(text: str) -> list[str]:
    if not text:
        return []
    hits: dict[str, int] = {}
    for ch in text:
        cp = ord(ch)
        for name, (lo, hi) in _SCRIPT_RANGES.items():
            if lo <= cp <= hi:
                hits[name] = hits.get(name, 0) + 1
                break
    return sorted(hits, key=lambda k: -hits[k])


class TextLayerService:
    def __init__(self, session):
        self.session = session

    # ------------------------------------------------------------------ #
    # creation
    # ------------------------------------------------------------------ #
    def create_layer(self, *, source_location_id: str, layer_type: str, language: str,
                     content: Optional[str] = None, parent_layer_id: Optional[str] = None,
                     script: Optional[str] = None, generated_by: Optional[str] = None,
                     model_version: Optional[str] = None, confidence: Optional[float] = None,
                     layer_id: Optional[str] = None, strict: bool = True) -> TextLayer:
        layer_type = str(layer_type)
        if layer_type not in set(TextLayerType):
            raise LayerChainError(f"UNKNOWN_LAYER_TYPE:{layer_type}")
        if not source_location_id:
            raise LayerChainError("SOURCE_LOCATION_REQUIRED")
        parent = None
        if parent_layer_id:
            parent = self.session.get(TextLayer, parent_layer_id)
            if parent is None:
                raise LayerChainError(f"PARENT_LAYER_NOT_FOUND:{parent_layer_id}")
        allowed = ALLOWED_PARENTS.get(layer_type)
        if allowed is None:
            if parent is not None:
                raise LayerChainError("ORIGINAL_IMAGE_MUST_BE_CHAIN_ROOT")
        else:
            if parent is None:
                raise LayerChainError(f"LAYER_TYPE_REQUIRES_PARENT:{layer_type}")
            if parent.layer_type not in allowed:
                raise LayerChainError(
                    f"ILLEGAL_PARENT_TYPE:{parent.layer_type}->({layer_type}); allowed="
                    f"{sorted(allowed)}")
            if parent.source_location_id != source_location_id:
                raise LayerChainError("PARENT_SOURCE_LOCATION_MISMATCH")
        if layer_type != TextLayerType.ORIGINAL_IMAGE and not content:
            raise LayerChainError(f"CONTENT_REQUIRED_FOR:{layer_type}")
        if not language or not str(language).strip():
            raise LayerChainError("LANGUAGE_REQUIRED")
        layer = TextLayer(
            id=layer_id or str(uuid.uuid4()), source_location_id=source_location_id,
            parent_layer_id=parent_layer_id, layer_type=layer_type, language=str(language).strip(),
            script=script, content=content, generated_by=generated_by,
            model_version=model_version or build_versions()["application_version"],
            confidence=confidence)
        if strict and layer_type != TextLayerType.ORIGINAL_IMAGE and content:
            detected = detect_scripts(content)
            declared = (script or "").upper()
            if declared and detected and declared not in detected and declared not in {
                    s for lang in LANGUAGE_REGISTRY.values() for s in lang["scripts"]}:
                raise LayerChainError(f"SCRIPT_CONTENT_MISMATCH:{declared} vs {detected}")
        self.session.add(layer)
        self.session.flush()
        return layer

    def build_chain(self, source_location_id: str, *, image_ref: Optional[str] = None,
                    transcription: Optional[str] = None, ocr: Optional[str] = None,
                    normalized: Optional[str] = None, translation: Optional[dict] = None,
                    modern_explanation: Optional[dict] = None, language: str = "lzh",
                    generated_by: str = "MANUAL") -> list[TextLayer]:
        """Convenience chain builder: ORIGINAL_IMAGE → TRANSCRIPTION/OCR → NORMALIZED → TRANSLATION."""
        created: list[TextLayer] = []
        root = self.create_layer(source_location_id=source_location_id,
                                 layer_type=TextLayerType.ORIGINAL_IMAGE, language=language,
                                 content=image_ref, generated_by=generated_by)
        created.append(root)
        anchor = root
        if transcription:
            anchor = self.create_layer(source_location_id=source_location_id,
                                       layer_type=TextLayerType.TRANSCRIPTION, language=language,
                                       content=transcription, parent_layer_id=root.id,
                                       generated_by=generated_by, confidence=1.0)
            created.append(anchor)
        text_layer = anchor
        if ocr:
            ocr_layer = self.create_layer(source_location_id=source_location_id,
                                          layer_type=TextLayerType.OCR, language=language,
                                          content=ocr, parent_layer_id=root.id,
                                          generated_by="OCR_ENGINE", confidence=0.7)
            created.append(ocr_layer)
            if transcription is None:
                text_layer = ocr_layer
        if normalized:
            text_layer = self.create_layer(
                source_location_id=source_location_id, layer_type=TextLayerType.NORMALIZED_TEXT,
                language=language, content=normalized, parent_layer_id=text_layer.id,
                generated_by=ENGINE_NAME + ".philology", confidence=0.8)
            created.append(text_layer)
        if translation:
            text_layer = self.create_layer(
                source_location_id=source_location_id, layer_type=TextLayerType.TRANSLATION,
                language=translation.get("language", "en"), content=translation.get("content"),
                parent_layer_id=text_layer.id, generated_by=translation.get("generated_by", "TRANSLATOR"),
                model_version=translation.get("model_version"),
                script=translation.get("script"), confidence=translation.get("confidence", 0.6))
            created.append(text_layer)
        if modern_explanation:
            expl = self.create_layer(
                source_location_id=source_location_id,
                layer_type=TextLayerType.MODERN_LANGUAGE_EXPLANATION,
                language=modern_explanation.get("language", "zh-Hans"),
                content=modern_explanation.get("content"), parent_layer_id=text_layer.id,
                generated_by=modern_explanation.get("generated_by", "EDITOR"),
                confidence=modern_explanation.get("confidence", 0.5))
            created.append(expl)
        self.session.flush()
        return created

    # ------------------------------------------------------------------ #
    # provenance
    # ------------------------------------------------------------------ #
    def chain(self, layer_id: str) -> list[TextLayer]:
        """Root -> node ordering of the parent chain (cycle-guarded)."""
        seen, out, current = set(), [], self.session.get(TextLayer, layer_id)
        if current is None:
            raise LayerChainError(f"LAYER_NOT_FOUND:{layer_id}")
        while current is not None:
            if current.id in seen:
                raise LayerChainError(f"LAYER_PARENT_CYCLE_AT:{current.id}")
            seen.add(current.id)
            out.append(current)
            if len(out) > _MAX_CHAIN_DEPTH:
                raise LayerChainError("LAYER_CHAIN_TOO_DEEP")
            current = self.session.get(TextLayer, current.parent_layer_id) if current.parent_layer_id else None
        return list(reversed(out))

    def trace_to_original(self, layer_id: str) -> dict:
        """Walk the parent chain to the original-bearing witness of this layer.

        Returns the whole chain, the ORIGINAL_IMAGE root, the best original-bearing
        layer (a hand TRANSCRIPTION counts as original-bearing, an OCR does not), and
        explicit breakage reasons instead of a silent answer.
        """
        try:
            full = self.chain(layer_id)
        except LayerChainError as exc:
            return {"layer_id": layer_id, "chain": [], "original_layer_id": None,
                    "image_root_id": None, "traced": False, "reason": str(exc),
                    "broken": True, "depth": 0, "derived_only": True}
        node = full[-1]
        images = [l for l in full if l.layer_type == TextLayerType.ORIGINAL_IMAGE]
        originals = [l for l in full if l.layer_type in ORIGINAL_BEARING_LAYERS]
        derived_count = sum(1 for l in full if l.layer_type in DERIVED_LAYERS)
        root = images[0] if images else None
        best_original = originals[-1] if originals else None
        out = {
            "layer_id": layer_id,
            "chain": [{"id": l.id, "layer_type": l.layer_type, "language": l.language,
                       "script": l.script, "generated_by": l.generated_by,
                       "model_version": l.model_version, "confidence": l.confidence,
                       "is_original_bearing": l.layer_type in ORIGINAL_BEARING_LAYERS,
                       "is_derived": l.layer_type in DERIVED_LAYERS} for l in full],
            "image_root_id": root.id if root else None,
            "original_layer_id": best_original.id if best_original else None,
            "original_layer_type": best_original.layer_type if best_original else None,
            "depth": len(full) - 1,
            "derived_hops": derived_count,
            "traced": bool(root or best_original),
            "broken": not (root or best_original),
            "reason": None,
            "this_layer": node.layer_type,
            "this_layer_is_original_evidence": node.layer_type in ORIGINAL_BEARING_LAYERS,
            "translation_provenance_required": node.layer_type in (TextLayerType.TRANSLATION,
                                                                  TextLayerType.MODERN_LANGUAGE_EXPLANATION),
        }
        if not out["traced"]:
            out["reason"] = "NO_ORIGINAL_BEARING_LAYER_IN_CHAIN"
        elif not root:
            out["reason"] = "CHAIN_HAS_TRANSCRIPTION_BUT_NO_IMAGE_ROOT"
        return out

    def is_original_evidence(self, layer_id: str) -> bool:
        layer = self.session.get(TextLayer, layer_id)
        return bool(layer and layer.layer_type in ORIGINAL_BEARING_LAYERS)

    def claim_provenance(self, claim) -> dict:
        """Where did this Claim's wording actually come from?

        A Claim taken from a translation is *not* original evidence; it must show the
        chain back to the original layer, and the extraction layer must be recorded.
        """
        from hcis.domain.models import Claim

        if isinstance(claim, str):
            claim = self.session.get(Claim, claim)
        if claim is None:
            return {"claim_id": None, "status": "UNKNOWN", "reason": "CLAIM_NOT_FOUND"}
        layer_id = getattr(claim, "text_layer_id", None)
        if not layer_id:
            return {"claim_id": claim.id, "status": "UNKNOWN",
                    "reason": "CLAIM_EXTRACTION_LAYER_NOT_RECORDED",
                    "p0_3_gap": "docs/36 P0-3 要求 Claim 记录抽取所在 TextLayer",
                    "source_location_id": claim.source_location_id}
        trace = self.trace_to_original(layer_id)
        return {
            "claim_id": claim.id,
            "extraction_layer_id": layer_id,
            "extraction_layer_type": trace["this_layer"],
            "extraction_language": (self.session.get(TextLayer, layer_id).language
                                    if self.session.get(TextLayer, layer_id) else None),
            "is_original_evidence": trace["this_layer_is_original_evidence"],
            "derived_extraction": not trace["this_layer_is_original_evidence"],
            "original_layer_id": trace["original_layer_id"],
            "image_root_id": trace["image_root_id"],
            "chain": trace["chain"],
            "traced_to_original": trace["traced"],
            "translation_provenance": trace["translation_provenance_required"],
            "status": "TRACED" if trace["traced"] else "BROKEN_PROVENANCE",
            "reason": trace["reason"],
            "display_rule": ("翻译/白话层之 Claim 必须显示派生来源，且不得当作原始证据（docs/30）"
                             if not trace["this_layer_is_original_evidence"] else
                             "抽取层即原始承继层"),
        }

    # ------------------------------------------------------------------ #
    # maintenance helpers (derived layers are recomputable, never truth)
    # ------------------------------------------------------------------ #
    def descendants(self, layer_id: str) -> list[TextLayer]:
        out, frontier = [], [layer_id]
        while frontier:
            rows = self.session.query(TextLayer).filter(TextLayer.parent_layer_id.in_(frontier)).all()
            frontier = []
            for row in rows:
                if row.id in {l.id for l in out}:
                    continue
                out.append(row)
                frontier.append(row.id)
        return out

    def layers_of_location(self, source_location_id: str) -> list[TextLayer]:
        return (self.session.query(TextLayer).filter_by(source_location_id=source_location_id)
                .order_by(TextLayer.created_at).all())

    def coverage_report(self, source_location_id: str) -> dict:
        layers = self.layers_of_location(source_location_id)
        types: dict[str, int] = {}
        languages: dict[str, int] = {}
        for layer in layers:
            types[layer.layer_type] = types.get(layer.layer_type, 0) + 1
            languages[layer.language] = languages.get(layer.language, 0) + 1
        return {"source_location_id": source_location_id, "layer_count": len(layers),
                "by_layer_type": types, "by_language": languages,
                "has_original_image": TextLayerType.ORIGINAL_IMAGE in types,
                "unregistered_languages": sorted(l for l in languages if not is_registered_language(l)),
                "fingerprint": sha256_of([l.id for l in layers])[:16]}


__all__ = ["TextLayerService", "LayerChainError", "LANGUAGE_REGISTRY", "ALLOWED_PARENTS",
           "register_language", "known_languages", "is_registered_language", "detect_scripts",
           "RULE_VERSION"]
