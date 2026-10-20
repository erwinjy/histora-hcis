"""Entity resolution: candidate generation, MERGE, SPLIT, RELINK, RECALCULATE.

Public method names are locked. The non-negotiable rules implemented here:
merging never deletes the original entities (canonical mapping + evidence +
audit), splitting never copies all old relations blindly, and undecidable
content is left UNKNOWN (Gate G10, docs/05 MERGE/SPLIT).
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from sqlalchemy import String, cast, select
from sqlalchemy.orm import Session

from hcis.core.enums_ext import CandidateStatus, EntityAction, TaskClass
from hcis.core.ids import det_id
from hcis.domain.models import (Alias, Claim, AuditEvent, DependencyEdge, Entity, EntityMention,
                                EventCandidate, FactCandidate, SourceLocation)
from hcis.domain.models_ext import Adjudication, DerivedState, ExternalCandidate

NAME_NOISE = re.compile(r"^(公|侯|伯|子|男|太|先|故|前|現|现|本|逆|賊|贼|流|匪|官|軍|军)\s*")
TITLE_SUFFIX = re.compile(r"(總兵|总兵|巡撫|巡抚|尚書|尚书|侍郎|御史|大學士|大学士|閣部|閣臣|督師|督师|提督|將軍|将军|伯|侯)$")


def normalize_name(surface: str) -> str:
    compact = re.sub(r"\s+", "", surface or "")
    compact = NAME_NOISE.sub("", compact)
    compact = TITLE_SUFFIX.sub("", compact)
    return compact


class EntityResolutionService:
    def __init__(self, db: Session, matcher=None):
        self.db = db
        self._matcher = matcher

    # ------------------------------------------------------------------ candidates
    def candidates(self, mention: str, context: dict | None = None) -> list[dict]:
        """Ranked CANDIDATES only. Nothing here decides identity: an ambiguous
        name stays ambiguous until evidence supports a merge."""
        context = context or {}
        target = normalize_name(mention)
        if not target:
            return []
        out: list[dict] = []
        entities = self.db.scalars(select(Entity).where(Entity.entity_type ==
                                                        context.get("entity_type", "PERSON"))).all()
        alias_lookup: dict[str, list[str]] = {}
        for alias in self.db.scalars(select(Alias)).all():
            alias_lookup.setdefault(alias.entity_id, []).append(alias.label)
        for entity in entities:
            labels = [entity.canonical_label] + alias_lookup.get(entity.id, [])
            best_score, best_label, method = 0.0, None, ""
            for label in labels:
                normalized = normalize_name(label)
                if not normalized:
                    continue
                if normalized == target:
                    score, method = 0.95, "exact_normalized"
                elif target and (target in normalized or normalized in target):
                    score, method = 0.6, "substring"
                else:
                    score, method = self._fuzzy_score(target, normalized), "fuzzy"
                if score > best_score:
                    best_score, best_label, method = score, label, method
            if best_score >= 0.45:
                out.append({"entity_id": entity.id, "label": entity.canonical_label,
                            "matched_label": best_label, "score": round(best_score, 3), "method": method,
                            "mentions": self._mention_count(entity.id),
                            "distinct_versions": self._distinct_versions(entity.id)})
        external = self._external_candidates(target)
        out.extend(external)
        out.sort(key=lambda item: -item["score"])
        return out[:20]

    def _fuzzy_score(self, a: str, b: str) -> float:
        matcher = self._matcher
        if matcher is None:
            try:
                from rapidfuzz import fuzz
                matcher = lambda x, y: fuzz.ratio(x, y) / 100.0  # noqa: E731
            except Exception:
                matcher = _sequence_ratio
        try:
            return float(matcher(a, b))
        except Exception:
            return 0.0

    def _external_candidates(self, target: str) -> list[dict]:
        rows = self.db.scalars(select(ExternalCandidate).where(ExternalCandidate.kind == "PERSON")).all()
        out = []
        for row in rows:
            label = row.label or ""
            score = self._fuzzy_score(target, normalize_name(label))
            if score >= 0.6:
                out.append({"entity_id": row.hcis_ref, "label": label, "score": round(score, 3),
                            "method": f"external:{row.provider_id}", "external_candidate_id": row.id,
                            "license": row.license, "mentions": 0, "distinct_versions": 0,
                            "note": "external benchmark candidate; never canonicalizes identity"})
        return out

    def _mention_count(self, entity_id: str) -> int:
        return self.db.query(EntityMention).filter(EntityMention.entity_id == entity_id).count()

    def _distinct_versions(self, entity_id: str) -> int:
        rows = self.db.scalars(select(SourceLocation.source_version_id).join(
            EntityMention, EntityMention.source_location_id == SourceLocation.id).where(
            EntityMention.entity_id == entity_id)).all()
        return len(set(rows))

    # ----------------------------------------------------------------------- merge
    def merge(self, canonical_entity_id: str, source_entity_ids: list[str], reason: str,
              evidence_refs: list[str] | None = None, actor: str = "SYSTEM",
              lock_level: str = "SOFT") -> dict:
        """Transactional MERGE: keep every original row, record a canonical
        mapping, relink mentions, emit an audit event and mark dependents stale."""
        canonical = self.db.get(Entity, canonical_entity_id)
        if canonical is None:
            raise KeyError(f"canonical entity not found: {canonical_entity_id}")
        relinked = 0
        absorbed = []
        for entity_id in source_entity_ids:
            if entity_id == canonical_entity_id:
                continue
            entity = self.db.get(Entity, entity_id)
            if entity is None:
                continue
            entity.canonical_entity_id = canonical_entity_id
            entity.status = CandidateStatus.SUPERSEDED.value
            for mention in self.db.scalars(select(EntityMention).where(
                    EntityMention.entity_id == entity_id)).all():
                mention.entity_id = canonical_entity_id
                relinked += 1
            for alias in self.db.scalars(select(Alias).where(Alias.entity_id == entity_id)).all():
                if self.db.get(Alias, det_id("alias", canonical_entity_id,
                                             normalize_name(alias.label))) is None:
                    self.db.add(Alias(id=det_id("alias", canonical_entity_id, normalize_name(alias.label)),
                                      entity_id=canonical_entity_id, label=alias.label,
                                      alias_type=alias.alias_type or "MERGED_ALIAS"))
            absorbed.append(entity_id)
        self.db.add(AuditEvent(id=det_id("audit", "merge", canonical_entity_id,
                                         datetime.now(timezone.utc).isoformat()),
                               event_type="ENTITY_MERGE", actor=actor, object_ref=canonical_entity_id,
                               details_json={"absorbed": absorbed, "reason": reason,
                                             "evidence_refs": evidence_refs or [],
                                             "relinked_mentions": relinked, "lock_level": lock_level}))
        self.db.add(Adjudication(id=det_id("adjudication", "merge", canonical_entity_id,
                                           "|".join(sorted(absorbed))),
                                 object_type="Entity", object_ref=canonical_entity_id,
                                 action=EntityAction.MERGE.value,
                                 before_json={"absorbed": absorbed},
                                 after_json={"canonical_entity_id": canonical_entity_id},
                                 reason=reason, evidence_refs_json=evidence_refs or [], actor=actor,
                                 lock_level=lock_level))
        self.db.commit()
        stale = self.recalculate_for_entities([canonical_entity_id] + absorbed)
        return {"canonical_entity_id": canonical_entity_id, "absorbed": absorbed,
                "relinked_mentions": relinked, "stale_dependents": stale,
                "originals_preserved": True}

    # ----------------------------------------------------------------------- split
    def split(self, source_entity_id: str, assignments: dict[str, str], reason: str,
              new_entities: list[dict] | None = None, actor: str = "SYSTEM") -> dict:
        """Transactional SPLIT: create new entities, distribute mentions by the
        given assignment, and leave undecidable content UNKNOWN rather than
        copying every old relation onto both children."""
        parent = self.db.get(Entity, source_entity_id)
        if parent is None:
            raise KeyError(source_entity_id)
        created: dict[str, str] = {}
        for spec in new_entities or []:
            label = spec.get("canonical_label") or spec.get("label") or "unnamed"
            entity_type = spec.get("entity_type") or parent.entity_type
            entity_id = spec.get("entity_id") or det_id("entity-split", source_entity_id, label, entity_type)
            if self.db.get(Entity, entity_id) is None:
                self.db.add(Entity(id=entity_id, entity_type=entity_type, canonical_label=label,
                                   status=CandidateStatus.CANDIDATE.value, confidence=0.0))
                created[label] = entity_id
            else:
                created[label] = entity_id
        moved = unresolved = 0
        # the children were only added, never flushed: with autoflush off, the
        # assignment loop below would not be able to read them back and would
        # report every mention as unresolvable
        self.db.flush()
        moved_ids: set[str] = set()
        for mention_id, target in assignments.items():
            target_id = created.get(target, target)
            mention = self.db.get(EntityMention, mention_id)
            if mention is None or self.db.get(Entity, target_id) is None:
                continue
            mention.entity_id = target_id
            moved_ids.add(mention.id)
            moved += 1
        remaining = [m for m in self.db.scalars(select(EntityMention).where(
            EntityMention.entity_id == source_entity_id)).all() if m.id not in moved_ids]
        for mention in remaining:
            mention.entity_id = None
            unresolved += 1
        parent.status = CandidateStatus.SUPERSEDED.value
        self.db.add(AuditEvent(id=det_id("audit", "split", source_entity_id,
                                         datetime.now(timezone.utc).isoformat()),
                               event_type="ENTITY_SPLIT", actor=actor, object_ref=source_entity_id,
                               details_json={"created": created, "moved": moved,
                                             "unresolved_mentions": unresolved, "reason": reason}))
        self.db.add(Adjudication(id=det_id("adjudication", "split", source_entity_id,
                                           str(datetime.now(timezone.utc).timestamp())),
                                 object_type="Entity", object_ref=source_entity_id,
                                 action=EntityAction.SPLIT.value,
                                 before_json={"mentions": len(remaining) + moved},
                                 after_json={"created": created, "unresolved": unresolved},
                                 reason=reason, actor=actor, lock_level="SOFT"))
        self.db.commit()
        stale = self.recalculate_for_entities(list(created.values()) + [source_entity_id])
        return {"created": created, "moved_mentions": moved, "unresolved_mentions": unresolved,
                "relations_not_copied": True, "stale_dependents": stale}

    def relink(self, mention_id: str, target_entity_id: str, reason: str) -> dict:
        mention = self.db.get(EntityMention, mention_id)
        target = self.db.get(Entity, target_entity_id)
        if mention is None or target is None:
            raise KeyError("unknown mention or entity")
        before = mention.entity_id
        mention.entity_id = target_entity_id
        self.db.add(AuditEvent(id=det_id("audit", "relink", mention_id), event_type="ENTITY_RELINK",
                               actor="USER", object_ref=mention_id,
                               details_json={"before": before, "after": target_entity_id, "reason": reason}))
        self.db.commit()
        stale = self.recalculate_for_entities([target_entity_id])
        return {"mention_id": mention_id, "before": before, "after": target_entity_id,
                "stale_dependents": stale}

    # ------------------------------------------------------------------ recalculate
    def recalculate_for_entities(self, entity_ids: list[str]) -> list[str]:
        """Mark dependent claims/facts/events stale instead of rewriting them
        in place, so an old derivation stays auditable (M10)."""
        stale: list[str] = []
        for entity_id in entity_ids:
            for fact in self.db.scalars(select(FactCandidate).where(
                    FactCandidate.subject_ref.in_([self._label(e) for e in [entity_id] if self._label(e)]))).all():
                self._mark_stale(fact.id, "FactCandidate", f"entity {entity_id} changed")
                stale.append(fact.id)
            for event in self.db.scalars(select(EventCandidate)).all():
                if entity_id in (event.participant_refs or []) or self._label(entity_id) in (
                        event.participant_refs or []):
                    self._mark_stale(event.id, "EventCandidate", f"entity {entity_id} changed")
                    stale.append(event.id)
            for mention in self.db.scalars(select(EntityMention).where(
                    EntityMention.entity_id == entity_id)).all():
                for claim in self.db.scalars(select(Claim).where(
                        Claim.source_location_id == mention.source_location_id)).all():
                    self._mark_stale(claim.id, "Claim", f"entity resolution changed at {mention.id}")
                    stale.append(claim.id)
        self.db.commit()
        return sorted(set(stale))

    def _label(self, entity_id: str) -> str | None:
        entity = self.db.get(Entity, entity_id)
        return entity.canonical_label if entity else None

    @staticmethod
    def _mark_stale(ref: str, kind: str, reason: str) -> None:
        from hcis.services.recompute import mark_stale_by_ref
        mark_stale_by_ref(ref, kind, reason)

    # ------------------------------------------------------------------ resolution
    def resolve_mentions(self, source_version_id: str | None = None,
                         auto_merge_threshold: float = 0.0) -> dict:
        """Propose merges without performing them. A score threshold of 0 means
        'never auto-merge', which is the RC0 default: identity decisions need
        evidence a human or an adjudication can see."""
        entities = list(self.db.scalars(select(Entity).where(
            Entity.canonical_entity_id.is_(None))).all())
        if source_version_id:
            pass
        proposals = []
        by_type: dict[str, list[Entity]] = {}
        for entity in entities:
            by_type.setdefault(entity.entity_type, []).append(entity)
        for entity_type, group in by_type.items():
            for index, left in enumerate(group):
                for right in group[index + 1:]:
                    score = self._fuzzy_score(normalize_name(left.canonical_label),
                                              normalize_name(right.canonical_label))
                    if score >= 0.85:
                        versions_shared = self._shared_versions(left.id, right.id)
                        proposals.append({"entity_ids": [left.id, right.id], "entity_type": entity_type,
                                          "labels": [left.canonical_label, right.canonical_label],
                                          "score": round(score, 3),
                                          "shared_source_versions": versions_shared,
                                          "status": "CANDIDATE",
                                          "auto_merged": False})
        if auto_merge_threshold > 0:
            raise ValueError("auto-merge is disabled in RC0: identity requires evidence, not a threshold")
        return {"candidate_entities": len(entities), "merge_proposals": proposals,
                "auto_merge_performed": False}

    def _shared_versions(self, entity_id_a: str, entity_id_b: str) -> int:
        a = set(self.db.scalars(select(SourceLocation.source_version_id).join(
            EntityMention, EntityMention.source_location_id == SourceLocation.id).where(
            EntityMention.entity_id == entity_id_a)).all())
        b = set(self.db.scalars(select(SourceLocation.source_version_id).join(
            EntityMention, EntityMention.source_location_id == SourceLocation.id).where(
            EntityMention.entity_id == entity_id_b)).all())
        return len(a & b)

    def entity_view(self, entity_id: str) -> dict:
        entity = self.db.get(Entity, entity_id)
        if entity is None:
            raise KeyError(entity_id)
        mentions = self.db.scalars(select(EntityMention).where(EntityMention.entity_id == entity_id)).all()
        aliases = self.db.scalars(select(Alias).where(Alias.entity_id == entity_id)).all()
        location_ids = [m.source_location_id for m in mentions]
        claims = self.db.scalars(select(Claim).where(Claim.source_location_id.in_(location_ids))).all() if location_ids else []
        versions = set(self.db.scalars(select(SourceLocation.source_version_id).where(
            SourceLocation.id.in_(location_ids))).all()) if location_ids else set()
        from hcis.services.coverage import CoverageEngine
        index = CoverageEngine(self.db).cluster_index()
        independent = {index.get(v, v) for v in versions}
        adjudications = self.db.scalars(select(Adjudication).where(
            Adjudication.object_ref == entity_id).order_by(Adjudication.created_at)).all()

        from hcis.api.views import (attested_evidence_id, evidence_ref, locator_dict,
                                   locator_label, locus_text)
        from hcis.domain.models import HistoricalDate, Source, SourceVersion
        from hcis.domain.models_ext import ExtractionRun

        def _evidence(loc, evidence_id: str | None, confidence: float, relation: str) -> dict | None:
            return evidence_ref(self.db, loc, evidence_id=evidence_id,
                                relation=relation, confidence=confidence)

        mention_rows = []
        for m in mentions:
            loc = self.db.get(SourceLocation, m.source_location_id)
            mention_rows.append({"id": m.id, "mention_id": m.id, "surface": m.surface,
                                 "location_id": m.source_location_id, "confidence": m.confidence,
                                 "locator": locator_dict(loc) if loc else {},
                                 "locator_label": locator_label(loc) if loc else "无位置记录",
                                 "evidence": _evidence(loc, None, m.confidence, "QUOTED")})

        claim_rows = []
        for c in claims:
            loc = self.db.get(SourceLocation, c.source_location_id)
            evidence = _evidence(loc, attested_evidence_id(self.db, claim_id=c.id,
                                                              relation="SUPPORTS"),
                                c.confidence, "SUPPORTS")
            claim_rows.append({"id": c.id, "claim_id": c.id, "predicate": c.predicate,
                               "epistemic_status": c.epistemic_status,
                               "location_id": c.source_location_id,
                               "confidence": c.confidence,
                               "text": (locus_text(self.db, loc) if loc else None) or (c.predicate or ""),
                               "source_title": evidence["source_title"] if evidence else None,
                               "locator_label": evidence["locator_label"] if evidence else "无位置记录",
                               "evidence": evidence})

        # Events are linked to entities only through participant_refs (a JSON list), so the
        # filter runs in SQL and the exact membership check re-runs here — scanning every
        # event row in Python was the O(E)-per-request pattern this project already got
        # bitten by once.
        event_rows = []
        pattern = f'%"{entity_id}"%'
        for ev in self.db.scalars(select(EventCandidate).where(
                cast(EventCandidate.participant_refs, String).like(pattern))
                .order_by(EventCandidate.id).limit(50)).all():
            refs = [str(r) for r in (ev.participant_refs or [])]
            if entity_id not in refs:
                continue
            event_rows.append({"event_id": ev.id, "id": ev.id, "label": ev.event_type or ev.id,
                               "event_type": ev.event_type, "time_start": ev.time_start,
                               "time_end": ev.time_end, "status": ev.status})

        dates_by_locus: dict[str, list] = {}
        if location_ids:
            for d in self.db.scalars(select(HistoricalDate).where(
                    HistoricalDate.source_location_id.in_(location_ids))).all():
                dates_by_locus.setdefault(d.source_location_id, []).append(d)

        timeline = []
        for c in claims:
            for d in dates_by_locus.get(c.source_location_id, []):
                loc = self.db.get(SourceLocation, c.source_location_id)
                timeline.append({"item_id": f"tl-claim:{c.id}:{d.id}", "kind": "CLAIM",
                                 "label": c.predicate or "记载",
                                 "original_time": d.original_expression,
                                 "normalized_start": d.normalized_start,
                                 "normalized_end": d.normalized_end,
                                 # a normalised date here is rule-derived, never "CONFIRMED"
                                 "time_status": "INFERRED" if d.normalized_start else "UNKNOWN",
                                 "rule_version": d.conversion_rule_id,
                                 "place": entity.valid_place_ref, "ref_id": c.id,
                                 "version_id": loc.source_version_id if loc else None,
                                 "evidence": _evidence(loc, None, d.confidence, "SUPPORTS")})
        for ev in event_rows:
            if ev["time_start"] or ev["time_end"]:
                timeline.append({"item_id": f"tl-event:{ev['event_id']}", "kind": "EVENT",
                                 "label": ev["label"], "original_time": ev["time_start"] or ev["time_end"],
                                 "normalized_start": None, "normalized_end": None,
                                 "time_status": "UNKNOWN", "rule_version": None,
                                 "place": entity.valid_place_ref, "ref_id": ev["event_id"],
                                 "version_id": None, "evidence": None})

        target = normalize_name(entity.canonical_label)
        unresolved = []
        if location_ids:
            for m in self.db.scalars(select(EntityMention).where(
                    EntityMention.entity_id.is_(None),
                    EntityMention.source_location_id.in_(location_ids))).all():
                if normalize_name(m.surface) == target:
                    unresolved.append({"candidate_id": m.id, "surface": m.surface,
                                       "confidence": m.confidence,
                                       "reason": "同一位置上有未归属 mention，规范化后与本实体名称一致"})

        clusters = []
        by_cluster: dict[str, list[str]] = {}
        for v in sorted(versions):
            by_cluster.setdefault(index.get(v, v), []).append(v)
        for cluster_id, members in by_cluster.items():
            rows = []
            for version_id in members:
                ver = self.db.get(SourceVersion, version_id)
                src = self.db.get(Source, ver.source_id) if ver else None
                rows.append({"source_id": (src.id if src else None) or version_id,
                             "source_title": ((src.canonical_title if src else None)
                                              or (ver.filename if ver else version_id)),
                             "relation": None, "status": "UNKNOWN"})
            clusters.append({"cluster_id": cluster_id,
                             "label": f"{len(members)} 个版本"
                                      f"{'（同簇=可能有依赖）' if len(members) > 1 else '（自成簇）'}",
                             "members": rows})

        run_ids = sorted({c.extraction_run_id for c in claims if c.extraction_run_id})
        run = self.db.get(ExtractionRun, run_ids[0]) if run_ids else None
        provenance = {
            "provider": run.provider_id if run else None,
            "model_name": run.model_id if run else None,
            "model_version": run.extraction_schema_version if run else None,
            "prompt_version": run.prompt_version if run else None,
            "rule_version": run.rule_version if run else None,
            "extraction_run_id": run.id if run else None,
            "created_at": (run.finished_at.isoformat() if (run and run.finished_at)
                           else (run.created_at.isoformat() if run else None)),
            "derived": True,
            "note": (None if run else
                     "该实体没有可回指的 ExtractionRun 记录；这里是规则抽取的结果，"
                     "模型/提示词版本无法从数据库证明"),
        }

        return {"entity": {"id": entity.id, "entity_id": entity.id, "type": entity.entity_type,
                           "entity_type": entity.entity_type, "label": entity.canonical_label,
                           "canonical_label": entity.canonical_label, "status": entity.status,
                           "confidence": entity.confidence,
                           "valid_time_start": entity.valid_time_start,
                           "valid_time_end": entity.valid_time_end,
                           "canonical_entity_id": entity.canonical_entity_id},
                "aliases": [{"alias_id": a.id, "id": a.id, "label": a.label, "type": a.alias_type,
                             "alias_type": a.alias_type} for a in aliases],
                "mentions": mention_rows,
                "claims": claim_rows,
                "events": event_rows,
                "timeline": timeline,
                "unresolved_candidates": unresolved,
                "independent_clusters": clusters,
                "provenance": provenance,
                "evidence": [r["evidence"] for r in mention_rows if r["evidence"]][:20],
                "source_count_raw": len(versions), "source_count_independent": len(independent),
                "merge_split_audit": [{"audit_id": a.id, "action": a.action, "reason": a.reason,
                                       "at": a.created_at.isoformat() if a.created_at else None,
                                       "by": a.actor, "before": a.before_json, "after": a.after_json,
                                       "lock_level": a.lock_level,
                                       "source_entity_ids": (a.before_json or {}).get("source_entity_ids", []),
                                       "target_entity_id": (a.after_json or {}).get("canonical_entity_id",
                                                                                    entity_id),
                                       "evidence_refs": a.evidence_refs_json or []}
                                      for a in adjudications]}
