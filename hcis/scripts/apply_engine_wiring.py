"""One-off integration patch: route the pipeline's calendar / metrology / philology
calls through hcis.services.engines (the bridge to the P0 engines).

Applied once; kept in the tree so the wiring change is reviewable rather than
invisible.
"""
from pathlib import Path
import ast

BACKEND = Path("D:/Project/历史知识库/hcis/backend")

NEW_TIMES = '''    def _write_times(self, text: str, segment: Segment, location: SourceLocation) -> tuple[int, int]:
        """Record HistoricalDate rows.

        The original expression is stored verbatim and is never replaced by the
        conversion result; a conversion the engine cannot support stays UNRESOLVED
        with the reason recorded.
        """
        written = unresolved = 0
        for item in extraction.extract_time(text):
            payload = item.payload
            original = payload.get("original_expression") or text
            date_id = det_id("date", location.id, original, item.offset[0])
            if self.db.get(HistoricalDate, date_id) is not None:
                continue
            candidate = engines.calendar_best(original, context={"source_location_id": location.id})
            if candidate.get("status") != "RESOLVED":
                unresolved += 1
            confidence = candidate.get("confidence")
            self._add_once("HistoricalDate", date_id, HistoricalDate(
                id=date_id, source_location_id=location.id, original_expression=original,
                calendar_system=candidate.get("calendar_system") or payload.get("calendar_system"),
                reign_title=candidate.get("reign_title") or payload.get("reign_title"),
                reign_year=candidate.get("reign_year") or _int_or_none(payload.get("reign_year_raw")),
                normalized_start=candidate.get("normalized_start"),
                normalized_end=candidate.get("normalized_end"),
                conversion_rule_id=candidate.get("conversion_rule_id")
                or ("CALENDAR_" + str(candidate.get("status") or "UNRESOLVED")),
                confidence=confidence if isinstance(confidence, (int, float)) else item.confidence))
            self.register_dependency(date_id, [segment.id, location.id])
            written += 1
        return written, unresolved

'''

NEW_QTY = '''    def _write_quantities(self, text: str, segment: Segment, location: SourceLocation,
                          counts: dict) -> int:
        """HistoricalQuantity rows: original value and unit stay immutable and the
        normalization is a time/place-scoped derived estimate."""
        written = 0
        times = extraction.extract_time(text)
        places = extraction.extract_places(text)
        as_time = times[0].payload.get("original_expression") if times else None
        as_place = places[0].payload.get("surface") if places else None
        for item in extraction.extract_quantity(text):
            payload = item.payload
            quantity_id = det_id("qty", location.id, payload["original_value"], item.offset[0])
            if self.db.get(HistoricalQuantity, quantity_id) is not None:
                continue
            normalized = engines.metrology_normalize(
                payload["parsed_value"], payload.get("original_unit") or "",
                time=as_time, place=as_place, quantity_type=payload.get("quantity_type"))
            self._add_once("HistoricalQuantity", quantity_id, HistoricalQuantity(
                id=quantity_id, source_location_id=location.id,
                original_value_json={"raw": payload["original_value"],
                                     "parsed_number": payload["parsed_value"],
                                     "quote": text[:200],
                                     "announced_or_hearsay": payload.get("in_flattering_context")},
                original_unit=payload["original_unit"] or UNRECORDED_UNIT,
                quantity_type=payload["quantity_type"],
                normalized_range_json=normalized,
                normalized_unit=normalized.get("normalized_unit") or normalized.get("target_unit"),
                conversion_rule_id=normalized.get("conversion_rule_id")
                or ("METROLOGY_" + str(normalized.get("status") or "UNRESOLVED"))))
            self.register_dependency(quantity_id, [segment.id, location.id])
            written += 1
            if normalized.get("status") != "RESOLVED":
                counts["unresolved_unit"] = counts.get("unresolved_unit", 0) + 1
        return written

'''

NEW_TEXT_LAYER = '''def stage_text_layer(db: Session, job, payload: dict) -> dict:
    """Materialize a NORMALIZED_TEXT layer for each OCR layer with an explicit
    parent link, so normalization is derived data and never touches the source."""
    from sqlalchemy import select
    from hcis.domain.models import SourceLocation, TextLayer
    from hcis.services import engines
    version = _version(db, job, payload)
    layers = db.scalars(select(TextLayer).join(SourceLocation,
                          SourceLocation.id == TextLayer.source_location_id).where(
        SourceLocation.source_version_id == version.id,
        TextLayer.layer_type == TextLayerType.OCR.value)).all()
    if not layers:
        return {"status": "SKIPPED", "reason": "no OCR layer present", "normalized_layers": 0}
    produced, notes = 0, []
    for layer in layers:
        outcome = engines.normalize_layer_to_derived(db, layer)
        if outcome.get("status") == "SUCCEEDED":
            produced += 1
        else:
            notes.append({"layer_id": layer.id, "status": outcome.get("status"),
                          "reason": outcome.get("reason")})
    if not produced:
        return {"status": "DEGRADED", "ocr_layers": len(layers), "normalized_layers": 0,
                "notes": notes[:6]}
    return {"status": "SUCCEEDED", "ocr_layers": len(layers), "normalized_layers": produced,
            "notes": notes[:6]}


'''

NEW_PHILOLOGY = '''def stage_philology(db: Session, job, payload: dict) -> dict:
    from hcis.services import engines
    version = _version(db, job, payload)
    return engines.annotate_version(db, version.id)


'''


def replace_between(text: str, start_marker: str, end_marker: str, replacement: str) -> str:
    start = text.index(start_marker)
    end = text.index(end_marker, start)
    return text[:start] + replacement + text[end:]


def main() -> int:
    kp = BACKEND / "hcis/services/knowledge.py"
    s = kp.read_text(encoding="utf-8")
    if "engines.calendar_best" not in s:
        s = replace_between(s, "    def _write_times(", "    def _write_quantities(", NEW_TIMES)
        s = replace_between(s, "    def _write_quantities(", "    def _write_claims(", NEW_QTY)
        s = s.replace("from hcis.services import extraction", "from hcis.services import extraction, engines", 1)
        for dead in ("def _calendar_engine():", "def _metrology_engine():", "def _quantity_context("):
            if dead in s:
                start = s.index(dead)
                end = s.index("\n\n", start)
                s = s[:start] + s[end + 2:]
    kp.write_text(s, encoding="utf-8", newline="")
    ast.parse(s)
    print("knowledge.py wired:", "engines.calendar_best" in s, "| metrology:", "engines.metrology_normalize" in s)

    pp = BACKEND / "hcis/workers/pipeline.py"
    t = pp.read_text(encoding="utf-8")
    if "engines.normalize_layer_to_derived" not in t:
        t = replace_between(t, "def stage_text_layer(", "def stage_philology(", NEW_TEXT_LAYER)
        t = replace_between(t, "def stage_philology(", "def stage_segment(", NEW_PHILOLOGY)
    pp.write_text(t, encoding="utf-8", newline="")
    ast.parse(t)
    print("pipeline.py wired:", "engines.normalize_layer_to_derived" in t,
          "| annotate:", "engines.annotate_version" in t)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
