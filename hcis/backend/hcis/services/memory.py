"""Long-horizon historical memory (Framework Addendum v1.1).

Four tiers, each structured rather than summarized: state changes, persistent
effects, unresolved disputes, source coverage, evidence refs and uncertainty are
separate fields, because a prose digest is not a memory HCIS can be held to
(Addendum §3 and §6).
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.enums_ext import MemoryLevel, RelationStatus
from hcis.core.ids import det_id
from hcis.core.versions import build_versions
from hcis.domain.models import (Claim, ConflictGroup, CoverageCell, Entity, EventCandidate, FactCandidate,
                                Observation, SourceLocation)
from hcis.domain.models_ext import HistoricalMemory, IndependenceCluster

REIGN_WINDOWS = [("萬曆", 1573, 1620), ("万历", 1573, 1620), ("泰昌", 1620, 1621),
                 ("天啟", 1621, 1628), ("天启", 1621, 1628), ("崇禎", 1628, 1644),
                 ("崇祯", 1628, 1644), ("弘光", 1644, 1645), ("隆武", 1645, 1646)]


class MemoryBuilder:
    def __init__(self, db: Session):
        self.db = db

    def cluster_index(self) -> dict[str, str]:
        index: dict[str, str] = {}
        for cluster in self.db.scalars(select(IndependenceCluster)).all():
            for member in cluster.member_version_ids or []:
                index[member] = cluster.representative_version_id
        return index

    def build(self, *, time_start: str | None = None, time_end: str | None = None) -> dict:
        index = self.cluster_index()
        events = list(self.db.scalars(select(EventCandidate)).all())
        observations = list(self.db.scalars(select(Observation)).all())
        conflicts = list(self.db.scalars(select(ConflictGroup)).all())
        written = {"EVENT": 0, "ANNUAL": 0, "PERIOD": 0, "LONG_CYCLE": 0}
        events_in_range = [e for e in events if _in_range(e.time_start, time_start, time_end)]
        time_index = self._time_index()

        for event in events_in_range:
            evidence_refs = self._evidence_for_event(event, time_index)
            coverage = self._coverage(evidence_refs, index)
            memory_id = det_id("memory", MemoryLevel.EVENT.value, event.id)
            self._store(HistoricalMemory(
                id=memory_id, memory_level=MemoryLevel.EVENT.value,
                valid_time_start=event.time_start, valid_time_end=event.time_end,
                place_ref=(event.location_refs or [None])[0], group_ref=None,
                state_changes_json=[{"event_type": event.event_type, "event_id": event.id,
                                     "participants": (event.participant_refs or [])[:8],
                                     "status": event.status}],
                persistent_effects_json=[],
                unresolved_disputes_json=[{"conflict_group_id": c.id, "topic_key": c.topic_key}
                                          for c in conflicts if self._conflict_touches(c, evidence_refs)],
                source_coverage_json=coverage,
                evidence_refs_json=evidence_refs,
                uncertainty_json={"event_status": event.status, "confidence": event.confidence,
                                  "note": "event identity is a candidate until cross-checked"},
                dependency_refs_json=[event.id] + evidence_refs[:10],
                generated_by="MEMORY_BUILDER_EVENT", version=build_versions()["application_version"],
                status="ACTIVE" if evidence_refs else "EMPTY", enabled=bool(evidence_refs)))
            written["EVENT"] += 1

        by_year = defaultdict(list)
        for event in events_in_range:
            for year in _years(event.time_start, event.time_end):
                by_year[year].append(event)
        for observation in observations:
            for year in _years(observation.time_start, observation.time_end):
                by_year[year].append(observation)
        for year, items in sorted(by_year.items()):
            evidence_refs = [getattr(item, "id", str(item)) for item in items]
            coverage = self._coverage(evidence_refs, index)
            disputes = [{"conflict_group_id": c.id, "topic_key": c.topic_key} for c in conflicts
                        if self._conflict_touches(c, evidence_refs)]
            self._store(HistoricalMemory(
                id=det_id("memory", MemoryLevel.ANNUAL.value, year),
                memory_level=MemoryLevel.ANNUAL.value,
                valid_time_start=str(year), valid_time_end=str(year),
                state_changes_json=[self._summarize_state(item) for item in items[:40]],
                persistent_effects_json=[],
                unresolved_disputes_json=disputes, source_coverage_json=coverage,
                evidence_refs_json=evidence_refs,
                uncertainty_json={"events": sum(1 for i in items if isinstance(i, EventCandidate)),
                                  "observations": sum(1 for i in items if isinstance(i, Observation)),
                                  "note": "annual state is an aggregate of candidates, not an "
                                          "established yearly fact"},
                dependency_refs_json=evidence_refs[:20],
                generated_by="MEMORY_BUILDER_ANNUAL",
                version=build_versions()["application_version"], status="ACTIVE", enabled=True))
            written["ANNUAL"] += 1

        for label, start, end in _periods():
            in_window = [e for e in events_in_range if _years(e.time_start, e.time_end)
                         and start <= min(_years(e.time_start, e.time_end)) <= end]
            obs_in_window = [o for o in observations if _years(o.time_start, o.time_end)
                             and start <= min(_years(o.time_start, o.time_end)) <= end]
            if not in_window and not obs_in_window:
                continue
            evidence_refs = [x.id for x in in_window + obs_in_window]
            self._store(HistoricalMemory(
                id=det_id("memory", MemoryLevel.PERIOD.value, label, start),
                memory_level=MemoryLevel.PERIOD.value, valid_time_start=str(start),
                valid_time_end=str(end),
                state_changes_json=[{"dimension": "crisis_intensity",
                                     "event_count": len(in_window),
                                     "observation_count": len(obs_in_window),
                                     "dominant_event_types": sorted({(e.event_type or "OTHER")
                                                                     for e in in_window})[:8]}],
                persistent_effects_json=[],
                unresolved_disputes_json=[{"conflict_group_id": c.id, "topic_key": c.topic_key}
                                          for c in conflicts
                                          if self._conflict_touches(c, evidence_refs)],
                source_coverage_json=self._coverage(evidence_refs, index),
                evidence_refs_json=evidence_refs,
                uncertainty_json={"period_label": label,
                                  "note": "period boundaries follow reign titles and are a "
                                          "convention, not a causal break"},
                dependency_refs_json=evidence_refs[:20],
                generated_by="MEMORY_BUILDER_PERIOD", version=build_versions()["application_version"],
                status="ACTIVE", enabled=True))
            written["PERIOD"] += 1

        long_cycle = self._long_cycle(observations, index)
        if long_cycle:
            written["LONG_CYCLE"] += 1

        return {"written": written, "events_in_range": len(events_in_range),
                "observations": len(observations), "conflicts": len(conflicts)}

    # ---------------------------------------------------------------- long cycle
    def _long_cycle(self, observations: list[Observation], index: dict) -> dict | None:
        if not observations:
            return None
        by_variable: dict[str, list[Observation]] = defaultdict(list)
        for observation in observations:
            by_variable[observation.variable or "unspecified"].append(observation)
        series = {}
        for variable, rows in by_variable.items():
            points = []
            for row in rows:
                years = _years(row.time_start, row.time_end)
                value = (row.parsed_value_json or {}).get("value")
                if years and isinstance(value, (int, float)):
                    points.append((min(years), value, row.observation_type))
            if points:
                points.sort()
                series[variable] = {
                    "points": points[:60],
                    "types": sorted({t for _, _, t in points}),
                    "administrative_share": round(sum(1 for *_, t in points
                                                      if t == "ADMINISTRATIVE") / len(points), 3),
                    "span_years": [points[0][0], points[-1][0]],
                }
        if not series:
            return None
        evidence_refs = [o.id for o in observations][:40]
        memory_id = det_id("memory", MemoryLevel.LONG_CYCLE.value, "quantitative-structure")
        self._store(HistoricalMemory(
            id=memory_id, memory_level=MemoryLevel.LONG_CYCLE.value,
            valid_time_start=str(min(s["span_years"][0] for s in series.values())),
            valid_time_end=str(max(s["span_years"][1] for s in series.values())),
            state_changes_json=[{"dimension": variable, "series": payload}
                                for variable, payload in series.items()],
            persistent_effects_json=[{"candidate": "path_dependence_unassessed",
                                      "note": "long-cycle structure requires causal analysis that RC0 "
                                              "does not perform"}],
            unresolved_disputes_json=[], source_coverage_json=self._coverage(evidence_refs, index),
            evidence_refs_json=evidence_refs,
            uncertainty_json={"administrative_share_by_variable": {
                k: v["administrative_share"] for k, v in series.items()},
                "warning": "registered/administrative series measure record-keeping as much as "
                           "the underlying phenomenon"},
            dependency_refs_json=evidence_refs,
            generated_by="MEMORY_BUILDER_LONG_CYCLE", version=build_versions()["application_version"],
            status="ACTIVE", enabled=True))
        return series

    # -------------------------------------------------------------------- helpers
    def _store(self, memory: HistoricalMemory) -> None:
        existing = self.db.get(HistoricalMemory, memory.id)
        if existing is None:
            self.db.add(memory)
        else:
            for key in ("state_changes_json", "persistent_effects_json", "unresolved_disputes_json",
                        "source_coverage_json", "evidence_refs_json", "uncertainty_json",
                        "dependency_refs_json", "status", "enabled", "valid_time_start", "valid_time_end",
                        "version", "generated_by"):
                setattr(existing, key, getattr(memory, key))

    def _time_index(self) -> dict[str, list[str]]:
        """One pass over HistoricalDate + Claim, reused by every event.

        The previous version scanned all claims per event, which is quadratic and
        stalled a 10k-segment corpus.
        """
        from hcis.domain.models import Claim, HistoricalDate
        locations_by_expression: dict[str, set[str]] = {}
        for row in self.db.scalars(select(HistoricalDate)).all():
            if not row.source_location_id:
                continue
            for key in {row.original_expression, str(row.normalized_start or ""),
                        str(row.normalized_end or "")}:
                if key:
                    locations_by_expression.setdefault(key, set()).add(row.source_location_id)
        claims_by_location: dict[str, list[str]] = {}
        for claim in self.db.scalars(select(Claim)).all():
            claims_by_location.setdefault(claim.source_location_id, []).append(claim.id)
        index: dict[str, list[str]] = {}
        for expression, locations in locations_by_expression.items():
            refs: list[str] = []
            for location in locations:
                refs.extend(claims_by_location.get(location, [])[:8])
            index[expression] = refs[:24]
        return index

    def _evidence_for_event(self, event: EventCandidate, index: dict[str, list[str]] | None = None) -> list[str]:
        index = index if index is not None else self._time_index()
        refs: list[str] = []
        for key in (event.time_start, event.time_end):
            if not key:
                continue
            for candidate in (key, str(key).split("，")[0], str(key)[:12]):
                refs.extend(index.get(candidate, []))
        if not refs and event.time_start:
            match = re.search(r"(1[0-9]\d{2})", str(event.time_start))
            if match:
                for expression, claims in index.items():
                    if match.group(1) in expression:
                        refs.extend(claims[:4])
                        break
        return list(dict.fromkeys(refs))[:24]

    def _coverage(self, evidence_refs: list[str], index: dict) -> dict:
        versions: set[str] = set()
        for ref in evidence_refs:
            versions.update(self._versions_for(ref))
        clusters = {index.get(v, v) for v in versions}
        return {"raw_source_count": len(versions), "independent_cluster_count": len(clusters),
                "coverage_note": "independent clusters collapse copied witnesses"}

    def _versions_for(self, ref: str) -> list[str]:
        claim = self.db.get(Claim, ref)
        if claim is not None:
            location = self.db.get(SourceLocation, claim.source_location_id)
            return [location.source_version_id] if location else []
        observation = self.db.get(Observation, ref)
        if observation is not None:
            location = self.db.get(SourceLocation, observation.source_location_id)
            return [location.source_version_id] if location else []
        return []

    @staticmethod
    def _conflict_touches(conflict: ConflictGroup, evidence_refs: list[str]) -> bool:
        return bool(set(conflict.member_refs or []) & set(evidence_refs))

    @staticmethod
    def _summarize_state(item) -> dict:
        if isinstance(item, EventCandidate):
            return {"kind": "event", "event_type": item.event_type, "status": item.status,
                    "participants": (item.participant_refs or [])[:5], "confidence": item.confidence}
        if isinstance(item, Observation):
            return {"kind": "observation", "variable": item.variable,
                    "value": (item.parsed_value_json or {}).get("value"),
                    "observation_type": item.observation_type, "unit": item.unit_original}
        return {"kind": "unknown"}

    def retrieve_context(self, *, time_start: str | None = None, time_end: str | None = None,
                         place: str | None = None, question: str | None = None,
                         include_levels: list[str] | None = None) -> dict:
        """Model context for long spans: tiered memory plus direct evidence,
        never the whole corpus pushed into a prompt (Addendum §7)."""
        levels = include_levels or [MemoryLevel.LONG_CYCLE.value, MemoryLevel.PERIOD.value,
                                   MemoryLevel.ANNUAL.value, MemoryLevel.EVENT.value]
        memories = []
        for level in levels:
            rows = self.db.scalars(select(HistoricalMemory).where(
                HistoricalMemory.memory_level == level,
                HistoricalMemory.enabled.is_(True))).all()
            filtered = [r for r in rows if _overlaps(r.valid_time_start, r.valid_time_end,
                                                     time_start, time_end)
                        and (place is None or place in str(r.state_changes_json)
                             or place in str(r.evidence_refs_json))]
            memories.extend(filtered[:5])
        direct = []
        if question:
            from hcis.derived.fts import search
            from hcis.core.db import get_engine
            direct = search(get_engine(), question, limit=8).get("hits", [])
        return {"levels_used": levels, "memories": [self._view(m) for m in memories],
                "direct_evidence_hits": direct,
                "token_strategy": "memory-first, evidence-on-demand",
                "coverage_note": "any conclusion must state the independent cluster count it rests on"}

    @staticmethod
    def _view(memory: HistoricalMemory) -> dict:
        return {"id": memory.id, "level": memory.memory_level,
                "valid_time": [memory.valid_time_start, memory.valid_time_end],
                "state_changes": memory.state_changes_json,
                "persistent_effects": memory.persistent_effects_json,
                "unresolved_disputes": memory.unresolved_disputes_json,
                "source_coverage": memory.source_coverage_json,
                "evidence_refs": (memory.evidence_refs_json or [])[:10],
                "uncertainty": memory.uncertainty_json, "version": memory.version,
                "generated_by": memory.generated_by}

    def list_memories(self, level: str | None = None) -> list[dict]:
        stmt = select(HistoricalMemory).order_by(HistoricalMemory.valid_time_start)
        rows = self.db.scalars(stmt).all()
        if level:
            rows = [r for r in rows if r.memory_level == level]
        return [self._view(r) for r in rows]


def _years(start: str | None, end: str | None) -> list[int]:
    out = []
    for value in (start, end):
        match = re.search(r"(1[0-9]\d{2})", str(value or ""))
        if match:
            out.append(int(match.group(1)))
    if not out:
        return []
    if len(out) == 2 and out[1] > out[0]:
        return list(range(out[0], out[1] + 1))[:10]
    return out[:1]


def _in_range(value, start, end) -> bool:
    if start is None and end is None:
        return True
    years = _years(value, value)
    if not years:
        return True
    year = years[0]
    if start and year < int(start):
        return False
    if end and year > int(end):
        return False
    return True


def _overlaps(a_start, a_end, b_start, b_end) -> bool:
    if not b_start and not b_end:
        return True
    try:
        left = int(a_start or 0)
        right = int(a_end or left)
    except (TypeError, ValueError):
        return True
    low = int(b_start) if b_start else 0
    high = int(b_end) if b_end else 9999
    return not (right < low or left > high)


def _periods() -> list[tuple[str, int, int]]:
    merged: dict[str, tuple[int, int]] = {}
    for label, start, end in REIGN_WINDOWS:
        canonical = {"万历": "萬曆", "天启": "天啟", "崇祯": "崇禎"}.get(label, label)
        merged.setdefault(canonical, (start, end))
    return sorted(merged.items(), key=lambda kv: kv[1][0]) and \
        [(label, start, end) for label, (start, end) in sorted(merged.items(),
                                                               key=lambda kv: kv[1][0])]
