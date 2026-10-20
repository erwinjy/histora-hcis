"""Bridge between the RC0 pipeline and the P0 engines.

The calendar, metrology and philology engines own their own APIs; this module is
the single place the pipeline talks to them, so an engine that is missing,
half-installed or raising is recorded honestly as UNRESOLVED instead of either
crashing a job or silently producing a confident-looking date.
"""
from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from hcis.core.enums_ext import TextLayerType
from hcis.domain.models import TextLayer

UNRESOLVED = {"status": "UNRESOLVED"}


def calendar():
    try:
        from hcis.services.calendar_engine import CalendarEngine
        return CalendarEngine()
    except Exception:
        return None


def metrology():
    try:
        from hcis.services.metrology import MetrologyEngine
        return MetrologyEngine()
    except Exception:
        return None


def philology():
    try:
        from hcis.services.philology import PhilologyEngine
        return PhilologyEngine()
    except Exception:
        return None


def calendar_candidates(expression: str, *, context: dict | None = None) -> list[dict]:
    engine = calendar()
    if engine is None:
        return [{"status": "ENGINE_UNAVAILABLE", "original_expression": expression}]
    try:
        out = engine.convert(expression, context=context)
    except Exception as exc:
        return [{"status": "ENGINE_ERROR", "original_expression": expression,
                 "reason": f"{type(exc).__name__}: {exc}"[:200]}]
    if isinstance(out, dict):
        out = [out]
    return list(out or [])


def calendar_best(expression: str, *, context: dict | None = None) -> dict:
    """Pick the best conversion candidate and flatten it into the fields the
    locked HistoricalDate row needs, keeping the original expression untouched."""
    candidates = calendar_candidates(expression, context=context)
    if not candidates:
        return dict(UNRESOLVED, original_expression=expression, reason="no candidates returned")
    resolved = [c for c in candidates if isinstance(c, dict) and c.get("normalized_start")]
    best = (resolved or candidates)[0]
    if not isinstance(best, dict):
        return dict(UNRESOLVED, original_expression=expression, reason="candidate not a mapping")
    if not best.get("normalized_start"):
        warnings = ((best.get("decomposition") or {}).get("warnings")
                    or best.get("warnings") or [])
        return dict(UNRESOLVED, original_expression=expression,
                    reason=str(warnings[:2] or best.get("status") or "engine returned no interval"),
                    decomposition=best.get("decomposition"), precision=best.get("precision"),
                    candidate_count=len(candidates))
    return {"status": "RESOLVED",
            "original_expression": best.get("original_expression") or expression,
            "normalized_start": best.get("normalized_start"),
            "normalized_end": best.get("normalized_end") or best.get("normalized_start"),
            "conversion_rule_id": best.get("conversion_rule_id") or best.get("rule_id"),
            "conversion_version": best.get("conversion_version") or best.get("version"),
            "calendar_system": best.get("calendar_system"),
            "reign_title": (best.get("decomposition") or {}).get("reign_title") or best.get("reign_title"),
            "reign_year": (best.get("decomposition") or {}).get("reign_year") or best.get("reign_year"),
            "confidence": best.get("confidence") if isinstance(best.get("confidence"), (int, float)) else 0.0,
            "uncertainty": best.get("uncertainty") or {},
            "assumptions": best.get("assumptions") or [],
            "candidate_count": len(candidates),
            "alternatives": [c.get("normalized_start") for c in candidates[1:5]]}


def metrology_normalize(value: Any, unit: str, *, time: Any = None, place: str | None = None,
                        quantity_type: str | None = None) -> dict:
    engine = metrology()
    if engine is None:
        return dict(UNRESOLVED, reason="METROLOGY_ENGINE_UNAVAILABLE")
    if not unit:
        return dict(UNRESOLVED, reason="NO_UNIT_RECORDED_IN_SOURCE")
    try:
        outcome = engine.normalize(value, unit, time=time, place=place, quantity_type=quantity_type)
    except Exception as exc:
        # an engine defect must degrade the conversion, never the whole stage
        return dict(UNRESOLVED, reason=f"METROLOGY_ENGINE_ERROR:{type(exc).__name__}:{str(exc)[:160]}")
    if not isinstance(outcome, dict):
        return dict(UNRESOLVED, reason="METROLOGY_RETURNED_NON_MAPPING")
    outcome.setdefault("status", "RESOLVED" if outcome.get("normalized") or outcome.get("normalized_value_min")
                       else "UNRESOLVED")
    return outcome


def philology_normalize(layer_content: str, *, source_layer_id: str | None = None,
                        source_location_id: str | None = None, language: str | None = None,
                        extraction_run_id: str | None = None) -> dict:
    engine = philology()
    if engine is None:
        return {"status": "ENGINE_UNAVAILABLE", "candidates": []}
    try:
        return engine.normalize(layer_content, source_layer_id=source_layer_id,
                               source_location_id=source_location_id, language=language,
                               extraction_run_id=extraction_run_id)
    except Exception as exc:
        return {"status": "ENGINE_ERROR", "reason": f"{type(exc).__name__}: {exc}"[:200],
                "candidates": []}


def normalize_layer_to_derived(db: Session, layer: TextLayer) -> dict:
    """Create a NORMALIZED_TEXT layer from an OCR or acquired layer, keeping the
    parent link and recording candidates rather than editing the source."""
    from hcis.services.structure import StructureService
    from hcis.domain.models import SourceLocation
    engine = philology()
    if engine is None:
        return {"status": "DEGRADED", "reason": "philology engine unavailable",
                "normalized_layer_id": None}
    location = db.get(SourceLocation, layer.source_location_id)
    result = philology_normalize(layer.content or "", source_layer_id=layer.id,
                                 source_location_id=layer.id and layer.source_location_id,
                                 language=layer.language)
    if result.get("status") in ("ENGINE_ERROR", "ENGINE_UNAVAILABLE"):
        return {"status": "DEGRADED", "reason": result.get("reason", "engine failure"),
                "normalized_layer_id": None}
    normalized_text = result.get("normalized_text") or result.get("text")
    if not normalized_text or normalized_text == layer.content:
        return {"status": "SKIPPED", "reason": "no normalization change",
                "normalized_layer_id": None}
    persist_out = {}
    try:
        persist_out = engine.persist(db, result, extraction_run_id=result.get("extraction_run_id"))
    except Exception as exc:
        persist_out = {"status": "PERSIST_FAILED", "reason": f"{type(exc).__name__}: {exc}"[:160]}
    structure = StructureService(db)
    made = structure.add_text_layer(location.source_version_id, normalized_text,
                                    TextLayerType.NORMALIZED_TEXT.value, layer.language,
                                    page=location.page, block_id=location.block_id,
                                    char_start=0, char_end=len(normalized_text),
                                    parent_layer_id=layer.id,
                                    generated_by="philology-engine", confidence=0.7)
    segmented = structure.segment_version(location.source_version_id, made["layer_id"],
                                          normalized_text, layer.language)
    return {"status": "SUCCEEDED", "normalized_layer_id": made["layer_id"],
            "location_id": made["location_id"], "segments": segmented["total"],
            "candidates_persisted": persist_out,
            "change_count": len(result.get("candidates") or result.get("changes") or [])}


def annotate_version(db: Session, source_version_id: str) -> dict:
    """Run philology over every OCR layer of a version."""
    from sqlalchemy import select
    from hcis.services.recompute import mark_derived_state
    layers = db.scalars(select(TextLayer).join(
        __import__("hcis.domain.models", fromlist=["SourceLocation"]).SourceLocation,
        __import__("hcis.domain.models", fromlist=["SourceLocation"]).SourceLocation.id
        == TextLayer.source_location_id).where(
        __import__("hcis.domain.models", fromlist=["SourceLocation"]).SourceLocation.source_version_id
        == source_version_id,
        TextLayer.layer_type.in_([TextLayerType.OCR.value, TextLayerType.TRANSCRIPTION.value]))).all()
    produced = 0
    reasons = []
    for layer in layers:
        outcome = normalize_layer_to_derived(db, layer)
        if outcome.get("status") == "SUCCEEDED":
            produced += 1
            mark_derived_state(db, outcome["normalized_layer_id"], "TextLayer",
                               {"parent": layer.id})
        else:
            reasons.append({"layer_id": layer.id, "status": outcome.get("status"),
                            "reason": outcome.get("reason")})
    db.commit()
    status = "SUCCEEDED" if produced else ("SKIPPED" if not reasons else "DEGRADED")
    return {"status": status, "layers_examined": len(layers), "normalized_layers": produced,
            "notes": reasons[:6]}
