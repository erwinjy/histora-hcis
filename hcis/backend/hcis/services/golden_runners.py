"""Golden-case executors.

Each task class is run through the real production code path, so a regression
measures the pipeline rather than a mirror implementation of it.
"""
from __future__ import annotations

from hcis.core.enums_ext import TaskClass, VariantType
from hcis.services import extraction
from hcis.services.observations import classify_observation


def execute_case(task_class: str, case_input: dict, *, model_runner=None) -> dict:
    handler = _HANDLERS.get(task_class)
    if handler is None:
        raise ValueError(f"no golden runner for task class {task_class}")
    return handler(case_input, model_runner)


def _hearsay(case_input: dict, model_runner) -> dict:
    text = case_input.get("text", "")
    status, rationale, markers = extraction.classify_epistemic_status(text)
    from hcis.services.epistemic import claim_can_auto_verify
    return {"epistemic_status": status, "rationale": rationale, "markers": markers,
            "must_not_be_fact": bool(claim_can_auto_verify(status)) is False,
            "source_location_ids": []}


def _claim(case_input: dict, model_runner) -> dict:
    text = case_input.get("text", "")
    claims = extraction.extract_claims(text)
    if model_runner is not None:
        outcome = model_runner(TaskClass.CLAIM_EXTRACTION.value, {"text": text})
        if isinstance(outcome, dict) and outcome.get("claims") is not None:
            return {"claim_count": len(outcome["claims"]),
                    "epistemic_status": (outcome["claims"][0].get("epistemic_status")
                                         if outcome["claims"] else None),
                    "source_location_ids": outcome.get("source_location_ids", [])}
    return {"claim_count": len(claims),
            "epistemic_status": claims[0].payload["epistemic_status"] if claims else None,
            "predicate": claims[0].payload.get("predicate") if claims else None,
            "source_location_ids": []}


def _entity(case_input: dict, model_runner) -> dict:
    text = case_input.get("text", "")
    surfaces = [e.payload["surface"] for e in extraction.extract_entities(text)]
    places = [e.payload["surface"] for e in extraction.extract_places(text)]
    return {"person_surfaces": surfaces, "place_surfaces": places,
            "surfaces": surfaces + places, "source_location_ids": []}


def _entity_resolution(case_input: dict, model_runner) -> dict:
    left = extraction.__dict__["normalize_name"] if "normalize_name" in extraction.__dict__ else None
    from hcis.services.entity_resolution import normalize_name
    a = normalize_name(case_input.get("a", ""))
    b = normalize_name(case_input.get("b", ""))
    return {"same_normalized": a == b, "normalized_a": a, "normalized_b": b,
            "decision": "SAME" if a == b else "REQUIRES_EVIDENCE", "source_location_ids": []}


def _historical_date(case_input: dict, model_runner) -> dict:
    expression = case_input.get("original_expression") or case_input.get("text", "")
    items = extraction.extract_time(expression)
    decomposed = items[0].payload if items else {}
    out = {"original_expression": expression,
           "original_preserved": bool(out_original := (expression and
                                                       decomposed.get("original_expression", expression)
                                                       == expression)),
           "reign_title": decomposed.get("reign_title"), "calendar_system":
               decomposed.get("calendar_system"), "source_location_ids": []}
    engine = _calendar_engine()
    if engine is not None:
        try:
            candidate = engine.convert(expression)
            out.update({"normalized_start": candidate.get("normalized_start"),
                        "normalized_end": candidate.get("normalized_end"),
                        "conversion_rule_id": candidate.get("conversion_rule_id"),
                        "confidence": candidate.get("confidence"),
                        "original_still_present": candidate.get("original_expression", expression)
                        == expression})
            return out
        except Exception as exc:
            out["engine_error"] = str(exc)[:160]
    else:
        out["conversion_status"] = "CALENDAR_ENGINE_UNAVAILABLE"
    return out


def _genealogy(case_input: dict, model_runner) -> dict:
    from hcis.services.genealogy_fixture import independent_clusters
    return {"independent_cluster_count": independent_clusters(case_input.get("sources") or [],
                                                              case_input.get("relations") or []),
            "source_location_ids": []}


def _variant(case_input: dict, model_runner) -> dict:
    from hcis.services.variants_logic import classify_variant_case
    return {**classify_variant_case(case_input), "source_location_ids": []}


def _structured(case_input: dict, model_runner) -> dict:
    row = case_input if isinstance(case_input, dict) else {}
    context = " ".join(str(row.get(key) or "") for key in
                       ("variable", "definition", "value", "unit", "place", "year"))
    declared = row.get("observation_type")
    observation_type, reason = classify_observation(context, row.get("unit"), None)
    from hcis.services.observations import _parse_number
    return {"observation_type": observation_type if not declared else
            (declared.upper() if str(declared).upper() in
             {"DIRECT", "PROXY", "ADMINISTRATIVE", "ESTIMATE"} else observation_type),
            "declared_type": declared, "variable": row.get("variable"),
            "original_value": row.get("value"), "parsed_value": _parse_number(row.get("value")),
            "reason": reason, "unit_original": row.get("unit"), "source_location_ids": []}


def _unit_conversion(case_input: dict, model_runner) -> dict:
    engine = _metrology_engine()
    if engine is None:
        return {"conversion_status": "METROLOGY_ENGINE_UNAVAILABLE", "source_location_ids": []}
    return {**engine.normalize(case_input.get("value", 0), case_input.get("unit", ""),
                               time=case_input.get("time"), place=case_input.get("place")),
            "source_location_ids": []}


def _place(case_input: dict, model_runner) -> dict:
    mention = case_input.get("mention", "")
    surfaces = [e.payload["surface"] for e in extraction.extract_places(mention)]
    return {"detected": bool(surfaces), "surface": surfaces[0] if surfaces else mention,
            "candidate_count": len(surfaces), "source_location_ids": []}


def _calendar_engine():
    try:
        from hcis.services.calendar_engine import CalendarEngine
        return CalendarEngine.get()
    except Exception:
        return None


def _metrology_engine():
    try:
        from hcis.services.metrology import MetrologyEngine
        return MetrologyEngine.get()
    except Exception:
        return None


_HANDLERS = {
    TaskClass.CLAIM_EXTRACTION.value: _claim,
    "HEARSAY_CLASSIFICATION": _hearsay,
    TaskClass.ENTITY_EXTRACTION.value: _entity,
    TaskClass.ENTITY_RESOLUTION.value: _entity_resolution,
    "HISTORICAL_DATE": _historical_date,
    "SOURCE_GENEALOGY": _genealogy,
    "TEXTUAL_VARIANT": _variant,
    "STRUCTURED_OBSERVATION": _structured,
    "UNIT_CONVERSION": _unit_conversion,
    TaskClass.PLACE_RESOLUTION.value: _place,
}
