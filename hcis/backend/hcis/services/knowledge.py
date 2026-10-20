"""Writing extractions into the knowledge tables with full provenance.

Every derived row records the location it came from, the extraction run that
produced it, and a dependency edge, so recomputation and staleness are possible
without re-deriving the whole corpus (Gate G13, Addendum §5).
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.enums import ClaimEpistemicStatus, ObservationType, SourceRelationType
from hcis.core.enums_ext import (CandidateStatus, RelationStatus, SegmentType, TextLayerType,
                                 TaskClass)
from hcis.core.ids import det_id, rand_id
from hcis.domain.models import (Alias, Claim, DependencyEdge, Entity, EntityMention, EventCandidate,
                                HistoricalDate, HistoricalQuantity, Observation, Segment, SourceLocation,
                                SourceVersion, TextLayer)
from hcis.domain.models_ext import DerivedState, ExtractionRun
from hcis.services import edges, engines, extraction, upsert
from hcis.services.epistemic import claim_can_auto_verify, minimum_fact_status_for_claim

UNRECORDED_UNIT = "UNRECORDED"   # the source gives a bare numeral with no unit

LAYER_PREFERENCE = [TextLayerType.TRANSCRIPTION.value, TextLayerType.OCR.value,
                    TextLayerType.NORMALIZED_TEXT.value]


def normalize_surface(surface: str) -> str:
    """Fold whitespace and full-width noise for candidate matching only. The
    recorded surface keeps the original characters — normalization is a lookup
    key, never a rewrite of the source."""
    compact = re.sub(r"\s+", "", surface or "")
    return compact.translate(str.maketrans("０１２３４５６７８９", "0123456789"))


class KnowledgeWriter:
    def __init__(self, db: Session):
        self.db = db
        self._edge_keys: set[tuple] = set()
        # sessions here run with autoflush disabled, so session.get() cannot see a
        # row that is pending in the same flush; dedupe explicitly instead of
        # letting a duplicate primary key abort the whole stage
        self._pending_ids: set[tuple] = set()

    # ------------------------------------------------------------------ helpers
    def segments_for_version(self, source_version_id: str,
                             layer_types: Iterable[str] | None = None) -> list[Segment]:
        preferred = list(layer_types or LAYER_PREFERENCE)
        rows = self.db.execute(select(Segment, TextLayer.layer_type).join(
            TextLayer, TextLayer.id == Segment.text_layer_id).join(
            SourceLocation, SourceLocation.id == Segment.source_location_id).where(
            SourceLocation.source_version_id == source_version_id)).all()
        scored = sorted(rows, key=lambda pair: (preferred.index(pair[1])
                                                if pair[1] in preferred else len(preferred),))
        return [seg for seg, _layer in scored]

    def start_run(self, task_class: str, source_version_id: str | None, job_id: str | None = None,
                  model_info: dict | None = None, versions: dict | None = None) -> ExtractionRun:
        from hcis.core.versions import build_versions
        versions = versions or build_versions()
        model_info = model_info or {}
        run = ExtractionRun(id=rand_id(), task_class=task_class, source_version_id=source_version_id,
                            job_id=job_id, provider_id=model_info.get("provider_id"),
                            model_profile_id=model_info.get("model_profile_id"),
                            model_id=model_info.get("model_id"),
                            prompt_version=model_info.get("prompt_version"),
                            rule_version=versions.get("rule_version") or "rules-rc0-1",
                            parser_version=model_info.get("parser_version"),
                            extraction_schema_version=versions.get("extraction_schema_version"),
                            application_version=versions.get("application_version"),
                            status="RUNNING")
        self.db.add(run)
        self.db.commit()
        return run

    def finish_run(self, run: ExtractionRun, counts: dict, status: str = "SUCCEEDED") -> None:
        run.counts_json = counts
        run.status = status
        run.finished_at = datetime.now(timezone.utc)
        self.db.commit()

    def _add_once(self, table: str, row_id: str, obj) -> bool:
        """Add a derived row only if neither this session nor the database
        already holds it."""
        key = (table, row_id)
        if key in self._pending_ids:
            return False
        added = upsert.ensure_row(self.db, obj, row_id)
        if added:
            self._pending_ids.add(key)
        return added

    def register_dependency(self, derived_ref: str, upstream_refs: Iterable[str],
                            relation: str = "DEPENDS_ON") -> None:
        for upstream in upstream_refs:
            if not upstream:
                continue
            key = (derived_ref, upstream, relation)
            if key in self._edge_keys:
                continue
            if edges.ensure_edge(self.db, derived_ref, upstream, relation) is not None:
                self._edge_keys.add(key)

    def mark_derived(self, derived_ref: str, derived_type: str, upstream_versions: dict,
                     extraction_run_id: str | None = None) -> None:
        """Record freshness for a derived object.

        ``derived_ref`` is the unique column, so dedupe is done on it rather than
        on the primary key: a row created elsewhere for the same object must be
        updated, not inserted a second time.
        """
        state_id = det_id("derived-state", derived_ref)
        row = self.db.scalars(select(DerivedState).where(
            DerivedState.derived_ref == derived_ref)).first()
        if row is None:
            if ("DerivedState", state_id) in self._pending_ids:
                return
            self._pending_ids.add(("DerivedState", state_id))
            self.db.add(DerivedState(
                id=state_id, derived_ref=derived_ref, derived_type=derived_type, is_stale=False,
                upstream_versions_json=upstream_versions, extraction_run_id=extraction_run_id,
                last_recomputed_at=datetime.now(timezone.utc)))
            return
        self._pending_ids.add(("DerivedState", row.id))
        row.is_stale = False
        row.stale_reason = None
        row.upstream_versions_json = upstream_versions
        row.extraction_run_id = extraction_run_id or row.extraction_run_id
        row.last_recomputed_at = datetime.now(timezone.utc)

    # ------------------------------------------------------------------- entities
    def ensure_entity(self, entity_type: str, surface: str, *, source_location_id: str | None,
                      confidence: float, mention_offset: tuple[int, int] | None,
                      segment_id: str, source_version_id: str,
                      entity_status: str = "CANDIDATE") -> tuple[Entity, EntityMention]:
        norm = normalize_surface(surface)
        entity_id = det_id("entity", entity_type, norm)
        entity = self.db.get(Entity, entity_id)
        if entity is None:
            entity = Entity(id=entity_id, entity_type=entity_type, canonical_label=surface,
                            status=entity_status, confidence=confidence)
            self._add_once("Entity", entity_id, entity)
            self.db.flush()
        alias_id = det_id("alias", entity_id, norm)
        self._add_once("Alias", alias_id, Alias(id=alias_id, entity_id=entity_id, label=surface,
                                                alias_type="SURFACE"))
        mention_id = det_id("mention", segment_id, entity_type, norm,
                            mention_offset[0] if mention_offset else 0)
        mention = self.db.get(EntityMention, mention_id)
        if mention is None:
            mention = EntityMention(id=mention_id, entity_id=entity_id,
                                    source_location_id=source_location_id, surface=surface,
                                    confidence=confidence)
            if self._add_once("EntityMention", mention_id, mention):
                self.db.flush()
        self.register_dependency(mention_id, [segment_id, source_location_id, source_version_id])
        return entity, mention

    # ----------------------------------------------------------------------- main
    def _identity(self, run: ExtractionRun | None) -> str:
        """Extraction identity: model, provider and prompt/rule version.

        Two different models reading the same passage are two different
        derivations, so the identity must be part of the derived key — otherwise a
        model change silently produces nothing and the previous answer is the only
        thing left to audit.
        """
        if run is None:
            return "rules"
        return "|".join(str(part or "") for part in
                        (run.model_id, run.provider_id, run.model_profile_id,
                         run.prompt_version, run.rule_version, run.parser_version))

    def extract_version(self, source_version_id: str, *, job_id: str | None = None,
                        model_info: dict | None = None, skip_kinds: set[str] | None = None) -> dict:
        """Run the deterministic Tier-0/Tier-1 extractor over every segment."""
        skip = skip_kinds or set()
        version = self.db.get(SourceVersion, source_version_id)
        if version is None:
            raise KeyError(f"unknown source version: {source_version_id}")
        segments = self.segments_for_version(source_version_id)
        counts = {"segments": len(segments), "mentions": 0, "entities": 0, "events": 0,
                  "claims": 0, "dates": 0, "quantities": 0, "observations": 0,
                  "unresolved_time": 0, "unresolved_place": 0, "invalid": 0}
        runs = {}
        for task in (TaskClass.ENTITY_EXTRACTION, TaskClass.EVENT_EXTRACTION,
                     TaskClass.CLAIM_EXTRACTION, TaskClass.TIME_NORMALIZATION):
            if task.value in skip:
                continue
            runs[task.value] = self.start_run(task.value, source_version_id, job_id, model_info)

        seen_entities: set[str] = set()
        for segment_index, segment in enumerate(segments):
            location = self.db.get(SourceLocation, segment.source_location_id)
            if location is None:
                counts["invalid"] += 1
                continue
            text = segment.content
            try:
                counts["mentions"] += self._write_entities(text, segment, location, counts, seen_entities)
                if TaskClass.EVENT_EXTRACTION.value not in skip:
                    counts["events"] += self._write_events(text, segment, location, counts)
                if TaskClass.TIME_NORMALIZATION.value not in skip:
                    written, unresolved = self._write_times(text, segment, location)
                    counts["dates"] += written
                    counts["unresolved_time"] += unresolved
                counts["quantities"] += self._write_quantities(text, segment, location, counts)
                if TaskClass.CLAIM_EXTRACTION.value not in skip:
                    counts["claims"] += self._write_claims(
                    text, segment, location, counts,
                    runs.get(TaskClass.CLAIM_EXTRACTION.value))
            except Exception as exc:  # a bad segment must not poison the run
                self.db.rollback()
                self._pending_ids.clear()
                counts["invalid"] += 1
                counts.setdefault("errors", []).append({"segment_id": getattr(segment, "id", "?"),
                                                        "error": f"{type(exc).__name__}: {exc}"[:200]})
                continue
            if segment_index % 25 == 24:
                self.db.commit()
        self.db.commit()
        for task, run in runs.items():
            self.finish_run(run, {k: v for k, v in counts.items() if k != "errors"},
                            "SUCCEEDED" if not counts.get("errors") else "DEGRADED")
        counts["extraction_run_ids"] = {k: v.id for k, v in runs.items()}
        return counts

    def _write_entities(self, text: str, segment: Segment, location: SourceLocation,
                        counts: dict, seen: set[str]) -> int:
        written = 0
        for group, extractor in (("PERSON", extraction.extract_entities),
                                 ("PLACE", extraction.extract_places)):
            for item in extractor(text):
                if item.payload["entity_type"] != group and group == "PERSON":
                    continue
                key = (segment.id, item.payload["surface"])
                if key in seen:
                    continue
                seen.add(key)
                entity, mention = self.ensure_entity(
                    item.payload["entity_type"], item.payload["surface"],
                    source_location_id=location.id, confidence=item.confidence,
                    mention_offset=item.offset, segment_id=segment.id,
                    source_version_id=location.source_version_id)
                if entity.id not in seen:
                    seen.add(entity.id)
                    counts["entities"] += 1
                self.mark_derived(mention.id, "EntityMention",
                                  {"segment": segment.id, "location": location.id}, None)
                written += 1
        return written

    def _write_events(self, text: str, segment: Segment, location: SourceLocation, counts: dict) -> int:
        written = 0
        persons = [e.payload["surface"] for e in extraction.extract_entities(text)]
        places = [e.payload["surface"] for e in extraction.extract_places(text)]
        times = [t.payload["original_expression"] for t in extraction.extract_time(text)]
        for item in extraction.extract_events(text):
            event_id = det_id("event", location.id, item.payload["predicate"], item.offset[0])
            created = self._add_once("EventCandidate", event_id, EventCandidate(
                id=event_id, event_type=item.payload["event_type"],
                time_start=times[0] if times else None, time_end=times[-1] if times else None,
                location_refs=places[:5], participant_refs=persons[:8],
                status=CandidateStatus.CANDIDATE.value, confidence=item.confidence))
            if created:
                self.register_dependency(event_id, [segment.id, location.id, location.source_version_id])
                self.mark_derived(event_id, "EventCandidate", {"segment": segment.id}, None)
                written += 1
        return written

    def _write_times(self, text: str, segment: Segment, location: SourceLocation) -> tuple[int, int]:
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
            self.register_dependency(date_id, [segment.id, location.id, location.source_version_id])
            written += 1
        return written, unresolved

    def _write_quantities(self, text: str, segment: Segment, location: SourceLocation,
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
            self.register_dependency(quantity_id,
                                     [segment.id, location.id, location.source_version_id])
            written += 1
            if normalized.get("status") != "RESOLVED":
                counts["unresolved_unit"] = counts.get("unresolved_unit", 0) + 1
        return written

    def _supersede_prior_generation(self, new_ref: str, kind: str) -> None:
        """Point the previous derivation of the same proposition at the new one.

        The old row is kept: an audit must be able to show what an earlier model
        concluded, not only what the current one does.
        """
        stable = str(new_ref).rsplit("|", 1)[0] if "|" in str(new_ref) else str(new_ref)
        row = self.db.get(DerivedState, det_id("derived-state", new_ref))
        if row is None:
            return
        prefix = f"{kind.lower()}-"
        priors = self.db.scalars(select(DerivedState).where(
            DerivedState.derived_type == kind,
            DerivedState.derived_ref != new_ref,
            DerivedState.derived_ref.like(f'{prefix}%'))).all()
        for prior in priors:
            prior_claim = self.db.get(Claim, prior.derived_ref)
            if prior_claim is None:
                continue
            same_proposition = (prior_claim.source_location_id ==
                                self.db.get(Claim, new_ref).source_location_id and
                                prior_claim.predicate == self.db.get(Claim, new_ref).predicate)
            if same_proposition and prior.current_ref != new_ref:
                prior.is_stale = True
                prior.stale_reason = "superseded by a newer extraction generation"
                prior.current_ref = new_ref

    def _write_claims(self, text: str, segment: Segment, location: SourceLocation, counts: dict,
                      run: ExtractionRun | None = None) -> int:
        written = 0
        for item in extraction.extract_claims(text, layer_id=segment.text_layer_id):
            payload = item.payload
            identity = self._identity(run)
            claim_id = det_id("claim", location.id, payload.get("predicate"), item.offset[0],
                              payload.get("subject") or "", identity)
            if self.db.get(Claim, claim_id) is not None:
                continue
            object_json = dict(payload.get("object") or {})
            object_json["_extraction"] = {"rule": item.rule, "confidence": item.confidence,
                                          "status_rationale": payload.get("status_rationale"),
                                          "status_markers": payload.get("status_markers")}
            self._add_once("Claim", claim_id, Claim(
                id=claim_id, source_location_id=location.id, text_layer_id=segment.text_layer_id,
                subject_ref=payload.get("subject"), predicate=payload.get("predicate"),
                object_json=object_json, epistemic_status=payload["epistemic_status"],
                confidence=item.confidence, extraction_run_id=run.id if run else None))
            self.register_dependency(claim_id, [segment.id, location.id, segment.text_layer_id,
                                                location.source_version_id])
            self.mark_derived(claim_id, "Claim", {"segment": segment.id,
                                                  "layer": segment.text_layer_id,
                                                  "source_version": location.source_version_id},
                              run.id if run else None)
            self._supersede_prior_generation(claim_id, "Claim")
            written += 1
            if payload["epistemic_status"] in (ClaimEpistemicStatus.RUMORED.value,
                                               ClaimEpistemicStatus.REPORTED.value):
                counts["hearsay_claims"] = counts.get("hearsay_claims", 0) + 1
        return written


def _int_or_none(value) -> int | None:
    if value is None:
        return None
    text = str(value)
    if text.isdigit():
        return int(text)
    parsed = extraction.parse_cjk_number(text)
    return parsed





def claims_are_hearsay(claims: list[Claim]) -> bool:
    return any(c.epistemic_status in (ClaimEpistemicStatus.RUMORED.value,
                                      ClaimEpistemicStatus.REPORTED.value) for c in claims)


def fact_status_for(claims: list[Claim], independent_cluster_count: int,
                    contradicting: list[Claim] | None = None) -> str:
    """Reconstruct a FactCandidate status from evidence without ever promoting
    hearsay to VERIFIED — the guard is the locked ``claim_can_auto_verify``."""
    from hcis.core.enums import FactStatus
    if not claims:
        return FactStatus.UNKNOWN.value
    if contradicting:
        return FactStatus.DISPUTED.value
    direct = [c for c in claims if c.epistemic_status == ClaimEpistemicStatus.ASSERTED.value]
    if all(claim_can_auto_verify(c.epistemic_status) is False for c in claims):
        if independent_cluster_count >= 2 and direct:
            return FactStatus.POSSIBLE.value
        return minimum_fact_status_for_claim(claims[0].epistemic_status).value if hasattr(
            minimum_fact_status_for_claim(claims[0].epistemic_status), "value") else \
            str(minimum_fact_status_for_claim(claims[0].epistemic_status))
    if independent_cluster_count >= 3 and len(direct) >= 2:
        return FactStatus.PROBABLE.value
    return FactStatus.POSSIBLE.value
