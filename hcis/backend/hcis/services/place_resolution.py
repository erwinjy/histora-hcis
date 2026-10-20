"""Place resolution: candidate toponyms with valid-time discipline.

Modern coordinates are not valid for all periods, so a resolution stays a
CANDIDATE carrying the time context it was proposed for; nothing here promotes a
match to established geography (docs/05 Place, F031, integration lock on T-Res).
"""
from __future__ import annotations

import re

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.enums_ext import CandidateStatus, EntityAction, TaskClass
from hcis.core.ids import det_id
from hcis.domain.models import Alias, Entity, EntityMention, SourceLocation
from hcis.domain.models_ext import ExternalCandidate
from hcis.services.entity_resolution import normalize_name

ADMIN_SUFFIXES = ["府", "州", "縣", "县", "衛", "卫", "所", "關", "关", "鎮", "镇", "堡", "營", "营",
                  "道", "司", "城", "京"]


class PlaceResolutionService:
    def __init__(self, db: Session, resolver=None):
        self.db = db
        self._resolver = resolver

    def resolve_version(self, source_version_id: str) -> dict:
        location_ids = list(self.db.scalars(select(SourceLocation.id).where(
            SourceLocation.source_version_id == source_version_id)).all())
        mentions = self.db.scalars(select(EntityMention).where(
            EntityMention.source_location_id.in_(location_ids))).all()
        place_mentions = [m for m in mentions if self._is_place(m)]
        resolved = unresolved = 0
        for mention in place_mentions:
            candidates = self.candidates(mention.surface, time_context=self._time_context(mention))
            if candidates:
                self._record_candidates(mention, candidates)
                resolved += 1
            else:
                unresolved += 1
        return {"place_mentions": len(place_mentions), "with_candidates": resolved,
                "unresolved": unresolved,
                "note": "candidates only; no modern coordinate is asserted for a historical toponym "
                        "without a time-scoped source"}

    def candidates(self, mention: str, time_context: dict | None = None,
                   geo_context: dict | None = None) -> list[dict]:
        target = normalize_name(mention)
        out: list[dict] = []
        if self._resolver is not None:
            try:
                out.extend(self._resolver.candidates(mention, time_context=time_context,
                                                     geo_context=geo_context) or [])
            except Exception as exc:
                out.append({"source": "resolver_error", "error": str(exc)[:120], "score": 0.0})
        adapter_candidates = self._adapter_candidates(mention, time_context)
        if adapter_candidates:
            out.extend(adapter_candidates)
        internal = self._internal_candidates(target)
        out.extend(internal)
        gazetteer = self._gazetteer_candidates(target, time_context)
        out.extend(gazetteer)
        seen: set[tuple] = set()
        unique = []
        for item in out:
            key = (item.get("label"), item.get("external_id"), item.get("source"))
            if key in seen:
                continue
            seen.add(key)
            unique.append(item)
        return sorted(unique, key=lambda item: -float(item.get("score") or 0))[:12]

    def _adapter_candidates(self, mention: str, time_context: dict | None) -> list[dict]:
        try:
            from hcis.adapters.registry import get_adapter
            resolver = get_adapter("tres") or get_adapter("place_resolver")
        except Exception:
            return []
        if resolver is None:
            return []
        try:
            rows = resolver.candidates(mention, time_context=time_context, geo_context=None) or []
        except Exception as exc:
            return [{"source": "t_res", "error": str(exc)[:120], "score": 0.0,
                     "status": "RESOURCES_MISSING"}]
        return [{**row, "source": row.get("source", "t_res")} for row in rows]

    def _internal_candidates(self, target: str) -> list[dict]:
        out = []
        for entity in self.db.scalars(select(Entity).where(Entity.entity_type == "PLACE")).all():
            label = normalize_name(entity.canonical_label)
            if not label:
                continue
            score = 0.95 if label == target else (0.6 if target and target in label else 0.0)
            if score:
                out.append({"label": entity.canonical_label, "entity_id": entity.id, "score": score,
                            "source": "internal_gazetteer",
                            "valid_time": [entity.valid_time_start, entity.valid_time_end],
                            "status": CandidateStatus.CANDIDATE.value})
        return out

    def _gazetteer_candidates(self, target: str, time_context: dict | None) -> list[dict]:
        rows = self.db.scalars(select(ExternalCandidate).where(ExternalCandidate.kind == "PLACE")).all()
        out = []
        for row in rows:
            label = normalize_name(row.label or "")
            if label and (label == target or target in label):
                out.append({"label": row.label, "external_id": row.external_id, "score": 0.55,
                            "source": f"external:{row.provider_id}", "license": row.license,
                            "external_candidate_id": row.id,
                            "valid_time": (row.payload_json or {}).get("valid_time"),
                            "warning": "external gazetteer entry; validate the time scope before use"})
        return out

    def _record_candidates(self, mention: EntityMention, candidates: list[dict]) -> None:
        best = candidates[0]
        entity_id = best.get("entity_id")
        if entity_id and self.db.get(Entity, entity_id) is not None:
            if mention.entity_id in (None, entity_id):
                mention.entity_id = entity_id
        candidate_id = det_id("place-candidate", mention.id, best.get("label"), best.get("source"))
        if self.db.get(ExternalCandidate, candidate_id) is None:
            self.db.add(ExternalCandidate(
                id=candidate_id, provider_id=best.get("source", "internal"),
                provider_kind="PLACE_RESOLVER", external_id=best.get("external_id"),
                kind="PLACE", label=best.get("label"),
                payload_json={"candidates": candidates[:6], "time_context": mention.surface},
                license=best.get("license"), retrieved_at=None, hcis_ref=mention.id,
                match_confidence=float(best.get("score") or 0.0)))
            self.db.commit()

    def _time_context(self, mention: EntityMention) -> dict:
        from hcis.domain.models import HistoricalDate
        dates = self.db.scalars(select(HistoricalDate).where(
            HistoricalDate.source_location_id == mention.source_location_id)).all()
        return {"expressions": [d.original_expression for d in dates][:5],
                "normalized": [d.normalized_start for d in dates if d.normalized_start][:5]}

    def _is_place(self, mention: EntityMention) -> bool:
        if mention.entity_id:
            entity = self.db.get(Entity, mention.entity_id)
            if entity is not None and entity.entity_type == "PLACE":
                return True
        surface = mention.surface or ""
        return any(suffix in surface for suffix in ADMIN_SUFFIXES)

    def link_alias(self, entity_id: str, label: str, alias_type: str = "FORMER_NAME",
                   reason: str = "") -> str:
        alias_id = det_id("alias", entity_id, normalize_name(label))
        if self.db.get(Alias, alias_id) is None:
            self.db.add(Alias(id=alias_id, entity_id=entity_id, label=label, alias_type=alias_type))
            self.db.commit()
        return alias_id
