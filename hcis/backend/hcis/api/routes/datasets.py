"""Dataset reader: raw table, inferred schema, observations, click back to cell."""
from __future__ import annotations

import re

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.api.deps import get_session
from hcis.domain.models import Observation, SourceLocation
from hcis.services.observations import StructuredObservationService

router = APIRouter(prefix="/api/datasets", tags=["datasets"])


@router.get("/{source_version_id}")
def dataset(source_version_id: str, sheet: str | None = None, limit: int = 50,
            session: Session = Depends(get_session)):
    from hcis.storage.vault_registry import BlobError

    try:
        return StructuredObservationService(session).preview(source_version_id, sheet=sheet, limit=limit)
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "SOURCE_VERSION_NOT_FOUND"}) from exc
    except BlobError as exc:
        # an unmounted library is not a missing dataset: say which, and keep the
        # evidence marked present (the reader renders 503, never "no data")
        raise HTTPException(503, detail={"code": exc.code, "reason": str(exc),
                                         "source_version_id": source_version_id,
                                         "source_present": (exc.resolution or {}).get("source_present"),
                                         "not_deleted_evidence": True}) from exc
    except Exception as exc:
        return {"status": "DEGRADED", "reason": f"{type(exc).__name__}: {exc}"[:200]}


@router.get("/{source_version_id}/observations")
def observations(source_version_id: str, page: int = 1, size: int = 50, variable: str | None = None,
                 observation_type: str | None = None, session: Session = Depends(get_session)):
    """Observations in the shape the dataset reader consumes.

    ``original_value`` is the cell's own string and never a number the system
    produced; the derived estimate is separate (``parsed_value`` plus the full
    ``parsed_range`` band and the rule id it came from). A unit with no conversion
    rule reports ``conversion_status: UNIT_RULE_ABSENT`` and no parsed value, so the
    screen cannot present an unconverted number as a modern one.
    """
    location_ids = list(session.scalars(select(SourceLocation.id).where(
        SourceLocation.source_version_id == source_version_id)).all())
    rows = session.scalars(select(Observation).where(
        Observation.source_location_id.in_(location_ids)).order_by(Observation.id)).all() if location_ids else []
    if variable:
        rows = [r for r in rows if r.variable == variable]
    if observation_type:
        rows = [r for r in rows if r.observation_type == observation_type]
    start = max(0, (page - 1) * size)
    return {"total": len(rows), "page": page, "size": size,
            "observations": [_observation_view(session, o) for o in rows[start:start + size]]}


ISO_LIKE = re.compile(r"^\d{4}(?:-\d{2}(?:-\d{2})?)?$")


def _observation_view(session: Session, observation: Observation) -> dict:
    from hcis.domain.models import Source, SourceVersion

    location = session.get(SourceLocation, observation.source_location_id)
    version = session.get(SourceVersion, location.source_version_id) if location else None
    source = session.get(Source, version.source_id) if version else None
    parsed = dict(observation.parsed_value_json or {})
    original = dict(observation.original_value_json or {})
    band = dict(parsed.get("normalized_range") or {})
    time_entry = dict(parsed.get("time_normalized") or {})
    expected = band.get("expected")
    as_recorded = bool(observation.time_start and ISO_LIKE.match(str(observation.time_start)))
    if time_entry.get("start"):
        time_status = "INFERRED"
    elif as_recorded:
        time_status = "CONFIRMED"
    else:
        time_status = "UNKNOWN"
    return {
        "observation_id": observation.id,
        "variable": observation.variable,
        "observation_type": observation.observation_type,
        "original_value": str(original.get("raw") if original.get("raw") is not None else ""),
        "original_unit": observation.unit_original,
        "parsed_value": None if expected is None else str(expected),
        "parsed_unit": observation.unit_normalized,
        "parsed_range": band or None,
        "numeric_as_recorded": parsed.get("value"),
        "conversion_status": parsed.get("conversion_status"),
        "conversion_rule_id": parsed.get("conversion_rule_id"),
        "definition": observation.definition,
        "time": None if not observation.time_start else {
            "date_id": None,
            "original_expression": observation.time_start,
            "calendar_system": time_entry.get("calendar_system"),
            "reign_title": time_entry.get("reign_title"), "reign_year": time_entry.get("reign_year"),
            "normalized_start": time_entry.get("start") or (observation.time_start if as_recorded else None),
            "normalized_end": time_entry.get("end") or (observation.time_end
                                                        or (observation.time_start if as_recorded else None)),
            "conversion_rule_id": time_entry.get("conversion_rule_id"),
            "rule_version": time_entry.get("conversion_version"),
            "confidence": time_entry.get("confidence") or (1.0 if as_recorded else 0.0),
            "status": time_status,
            "uncertainty_note": time_entry.get("reason")},
        "time_end": observation.time_end,
        "place": observation.place_ref,
        "place_unresolved": not observation.place_ref,
        "group": observation.group_ref,
        "coverage": observation.coverage,
        "uncertainty_note": _uncertainty_note(observation.uncertainty_json),
        "uncertainty": observation.uncertainty_json,
        "confidence": observation.confidence,
        "locator": {"source_version_id": (version.id if version else source_version_id),
                    "sheet": location.sheet if location else None,
                    "row": location.row if location else None,
                    "column": location.column if location else None,
                    "cell": location.cell if location else None,
                    "page": location.page if location else None},
        "sheet": (location.sheet if location else None) or "",
        "cell_label": (location.cell if location else None) or "",
        "source_title": source.canonical_title if source else None,
        "source_language": source.language if source else None,
        "version_id": version.id if version else source_version_id,
        "unit_unresolved": not observation.unit_normalized,
        "location_id": observation.source_location_id,
    }


def _uncertainty_note(uncertainty) -> str | None:
    if not isinstance(uncertainty, dict):
        return None
    parts = []
    basis = uncertainty.get("basis")
    if basis:
        parts.append(str(basis))
    conversion = uncertainty.get("unit_conversion")
    if isinstance(conversion, dict):
        status = conversion.get("status")
        if status == "UNIT_RULE_ABSENT":
            parts.append(f"單位 {conversion.get('unit_original') or '?'} 無換算規則，照原文記錄")
        elif status == "UNRESOLVED":
            parts.append(f"換算未決：{conversion.get('reason')}")
        elif status in ("RESOLVED", "CANDIDATE"):
            parts.append(f"歸一化為推定值（{status}, confidence={conversion.get('confidence')}）")
    if conversion and conversion.get("assumptions"):
        parts.extend(str(a) for a in conversion["assumptions"][:2])
    return " · ".join(parts) if parts else None


@router.get("/observations/{observation_id}/cell")
def observation_cell(observation_id: str, session: Session = Depends(get_session)):
    """An Observation must be able to show the exact cell it came from, or the
    structured pipeline is only a pretty chart."""
    try:
        return StructuredObservationService(session).cell_of(observation_id)
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "OBSERVATION_NOT_FOUND"}) from exc


@router.get("/{source_version_id}/proxy-interpretations")
def proxy_interpretations(source_version_id: str, session: Session = Depends(get_session)):
    from hcis.domain.models_ext import ProxyInterpretation
    location_ids = list(session.scalars(select(SourceLocation.id).where(
        SourceLocation.source_version_id == source_version_id)).all())
    observation_ids = [o.id for o in session.scalars(select(Observation).where(
        Observation.source_location_id.in_(location_ids))).all()]
    rows = session.scalars(select(ProxyInterpretation).where(
        ProxyInterpretation.proxy_observation_id.in_(observation_ids))).all()
    return {"interpretations": [{"id": p.id, "proxy_observation_id": p.proxy_observation_id,
                                 "target_variable": p.target_variable,
                                 "method": p.interpretation_method, "assumptions": p.assumptions_json,
                                 "confidence": p.confidence, "uncertainty": p.uncertainty_json,
                                 "status": p.status} for p in rows],
            "rule": "a proxy is never rewritten into a direct observation"}
