"""Bridge from stored Observations to the metrology and calendar engines.

The structured pipeline ends at UNIT_TIME_PLACE. A cell keeps its original string
forever (``original_value_json`` is never rewritten); what happens here is the
*derived* side of the same row: a normalised unit, a band instead of a point, the
conversion rule id it came from, and an explicit verdict when no rule exists.

Three rules hold throughout:
* an absent rule is recorded as ``UNIT_RULE_ABSENT`` with the unit named — the
  number is never re-emitted unchanged and called modern;
* every normalisation is a range plus ``is_derived_estimate``, matching the
  HistoricalQuantity semantics;
* the observation gets a DependencyEdge to the conversion rule, so a rule upgrade
  invalidates exactly these rows instead of forcing a full-corpus reprocess.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.domain.models import Observation, SourceLocation
from hcis.services import edges, engines

ISO_TIME = re.compile(r"^\d{4}(?:-\d{2}(?:-\d{2})?)?$")
RESOLVED_STATUSES = ("RESOLVED", "CANDIDATE")


def normalize_observations(db: Session, source_version_id: str) -> dict:
    """Normalise unit and time for every Observation of one source version."""
    location_ids = list(db.scalars(select(SourceLocation.id).where(
        SourceLocation.source_version_id == source_version_id)).all())
    observations = list(db.scalars(select(Observation).where(
        Observation.source_location_id.in_(location_ids))).all()) if location_ids else []
    counts = {"observations": len(observations), "unit_resolved": 0, "unit_rule_absent": 0,
              "no_unit_recorded": 0, "non_numeric": 0, "already_normalised": 0,
              "time_resolved": 0, "time_left_original": 0}
    absent_units: dict[str, int] = {}
    engine_probe = engines.metrology_normalize(1, "两")
    if str(engine_probe.get("status") or "") == "UNRESOLVED" and str(
            engine_probe.get("reason") or "").startswith("METROLOGY_ENGINE"):
        return {"status": "DEGRADED", "reason": "metrology engine unavailable",
                "detail": engine_probe.get("reason"), **counts}

    for observation in observations:
        parsed = dict(observation.parsed_value_json or {})
        original = dict(observation.original_value_json or {})
        value = parsed.get("value")
        if value in (None, ""):
            counts["non_numeric"] += 1
            continue
        unit = observation.unit_original or ""
        already = parsed.get("conversion_status") in RESOLVED_STATUSES and observation.unit_normalized
        if already:
            counts["already_normalised"] += 1
        else:
            outcome = engines.metrology_normalize(value, unit, time=observation.time_start,
                                                  place=observation.place_ref)
            status = str(outcome.get("status") or "UNRESOLVED")
            if status in RESOLVED_STATUSES and outcome.get("normalized_range_json"):
                parsed["conversion_status"] = status
                parsed["normalized_range"] = outcome["normalized_range_json"]
                observation.unit_normalized = outcome.get("normalized_unit") or observation.unit_normalized
                rule_id = outcome.get("conversion_rule_id")
                parsed["conversion_rule_id"] = rule_id
                observation.uncertainty_json = _merge_uncertainty(
                    observation.uncertainty_json, {
                        "unit_conversion": {"status": status, "confidence": outcome.get("confidence"),
                                            "uncertainty": outcome.get("uncertainty"),
                                            "rule_ids": outcome.get("conversion_rule_ids") or [],
                                            "assumptions": outcome.get("assumptions") or [],
                                            "evidence": outcome.get("evidence") or [],
                                            "is_derived_estimate": True,
                                            "normalised_at": _now()},
                        "note": "normalisation is a derived estimate; original_value_json stays as recorded"})
                if rule_id:
                    edges.ensure_edge(db, observation.id, f"conversion-rule:{rule_id}", "USES_RULE")
                counts["unit_resolved"] += 1
            elif status == "UNKNOWN":
                parsed["conversion_status"] = "UNIT_RULE_ABSENT"
                absent_units[unit or "(blank)"] = absent_units.get(unit or "(blank)", 0) + 1
                observation.uncertainty_json = _merge_uncertainty(
                    observation.uncertainty_json, {"unit_conversion": {
                        "status": "UNIT_RULE_ABSENT", "unit_original": unit,
                        "reason": "no conversion rule covers this unit; the value is reported "
                                  "in the unit the source used", "normalised_at": _now()}})
                counts["unit_rule_absent"] += 1
            elif status == "UNRESOLVED" and str(outcome.get("reason") or "") == "NO_UNIT_RECORDED_IN_SOURCE":
                parsed["conversion_status"] = "NO_UNIT_RECORDED"
                counts["no_unit_recorded"] += 1
            else:
                parsed["conversion_status"] = "UNRESOLVED"
                observation.uncertainty_json = _merge_uncertainty(
                    observation.uncertainty_json, {"unit_conversion": {
                        "status": "UNRESOLVED", "reason": outcome.get("reason") or status,
                        "normalised_at": _now()}})
                counts["unit_rule_absent"] += 1

        if observation.time_start and not ISO_TIME.match(str(observation.time_start)):
            converted = engines.calendar_best(str(observation.time_start))
            if str(converted.get("status") or "") == "RESOLVED" and converted.get("normalized_start"):
                parsed["time_normalized"] = {"original_expression": observation.time_start,
                                             "start": converted["normalized_start"],
                                             "end": converted.get("normalized_end"),
                                             "confidence": converted.get("confidence"),
                                             "conversion_rule_id": converted.get("conversion_rule_id"),
                                             "is_derived_estimate": True}
                counts["time_resolved"] += 1
            else:
                # the original expression stays authoritative in time_start; an
                # unresolved reign year is a recorded gap, not a silent approximation
                parsed["time_normalized"] = {"original_expression": observation.time_start,
                                             "status": converted.get("status") or "UNRESOLVED",
                                             "reason": converted.get("reason")
                                             or converted.get("conversion_rule_id")}
                counts["time_left_original"] += 1
        observation.parsed_value_json = parsed

    db.commit()
    counts["absent_units"] = absent_units
    counts["status"] = "SUCCEEDED"
    counts["note"] = ("original_value_json untouched; unit/time normalisation recorded beside it "
                      "as a derived estimate, with the conversion rule as a dependency")
    return counts


def _merge_uncertainty(existing, patch: dict) -> dict:
    merged = dict(existing or {})
    merged.update(patch)
    return merged


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()
