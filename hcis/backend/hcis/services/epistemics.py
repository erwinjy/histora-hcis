"""Evidence, conflict, fact-candidate reconstruction and source criticism.

The load-bearing rule of this module is that a FactCandidate is a reconstruction
*from* evidence and can never be produced by promoting a single Claim —
especially not a reported or rumored one (Gate G4, adversarial items 5/9/17).
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.enums import (ClaimEpistemicStatus, FactStatus, ObservationType, SourceRelationType)
from hcis.core.enums_ext import (AuthenticityStatus, GapType, IndependenceStatus, RelationStatus,
                                 VariantType)
from hcis.core.ids import det_id
from hcis.domain.models import (AuditEvent, Claim, ConflictGroup, DependencyEdge, Evidence,
                                FactCandidate, Observation, SourceCriticismProfile, SourceLocation,
                                SourceRelation, SourceVersion, TextualVariant)
from hcis.domain.models_ext import (Adjudication, GenealogyAnalysis, IndependenceCluster,
                                    MissingnessState, VariantGroup)
from hcis.services import edges, upsert
from hcis.services.epistemic import claim_can_auto_verify

HEARSAY = {ClaimEpistemicStatus.REPORTED.value, ClaimEpistemicStatus.RUMORED.value}
TOPIC_STOP = set("之乎其也以而於并于")


def topic_key(claim: Claim) -> str:
    """Normalise a claim into the question it answers, so two sources that
    disagree about the same thing can be compared."""
    subject = re.sub(r"\s+", "", claim.subject_ref or "") or "unassigned"
    predicate = claim.predicate or "statement"
    return f"{subject}:{predicate}"


def value_signature(claim: Claim) -> str:
    payload = (claim.object_json or {}).get("value") or {}
    if isinstance(payload, dict) and payload.get("parsed_value") is not None:
        return f"num:{payload['parsed_value']}:{payload.get('quantity_type')}"
    quote = re.sub(r"\s+", "", str((claim.object_json or {}).get("quote") or ""))
    return f"txt:{quote[:40]}"


class EpistemicService:
    def __init__(self, db: Session):
        self.db = db
        self._pending_ids: set[tuple] = set()

    def _add_once(self, table: str, row_id: str, obj) -> bool:
        key = (table, row_id)
        if key in self._pending_ids:
            return False
        added = upsert.ensure_row(self.db, obj, row_id)
        if added:
            self._pending_ids.add(key)
        return added

    # --------------------------------------------------------------------- evidence
    def link_claim_evidence(self, claim_id: str, *, evidence_type: str = "SUPPORTS",
                            confidence: float = 0.6, note: str = "",
                            fact_candidate_id: str | None = None) -> str:
        claim = self.db.get(Claim, claim_id)
        if claim is None:
            raise KeyError(claim_id)
        evidence_id = det_id("evidence", "claim", claim_id, evidence_type)
        if self._add_once("Evidence", evidence_id, Evidence(id=evidence_id, evidence_type=evidence_type,
                                                            claim_id=claim_id,
                                                            fact_candidate_id=fact_candidate_id,
                                                            confidence=confidence)):
            edges.ensure_edge(self.db, evidence_id, claim_id, "EVIDENCES")
            self.db.commit()
        elif fact_candidate_id:
            self._attach_missing_fact(evidence_id, fact_candidate_id)
        return evidence_id

    def _attach_missing_fact(self, evidence_id: str, fact_candidate_id: str) -> None:
        """Give an evidence row the fact link it was created without.

        The EVIDENCE stage links a claim to itself with no fact, and the row id is
        derived from (claim, stance), so a later FACT run collides on that id and
        ``ensure_row`` skips the insert. Measured on the real workspace: 2,742 evidence
        rows, 0 of them naming a fact, so none of the 1,128 FactCandidates could show
        what it was built on. Only an empty column is filled; an existing fact
        reference is never rewritten.
        """
        row = self.db.get(Evidence, evidence_id)
        if row is None or row.fact_candidate_id is not None:
            return
        row.fact_candidate_id = fact_candidate_id
        self.db.commit()

    def link_observation_evidence(self, observation_id: str, fact_candidate_id: str,
                                  evidence_type: str = "SUPPORTS", confidence: float = 0.6) -> str:
        evidence_id = det_id("evidence", "obs-fact", observation_id, fact_candidate_id, evidence_type)
        self._add_once("Evidence", evidence_id, Evidence(
            id=evidence_id, evidence_type=evidence_type, observation_id=observation_id,
            fact_candidate_id=fact_candidate_id, confidence=confidence))
        self.db.commit()
        return evidence_id

    # --------------------------------------------------------------------- conflicts
    def detect_conflicts(self, source_version_ids: list[str] | None = None) -> dict:
        """Same topic, materially different value/date/identity ⇒ coexisting
        claims in a ConflictGroup (Gate G12: conflicting claims must coexist)."""
        stmt = select(Claim)
        if source_version_ids:
            stmt = stmt.join(SourceLocation, SourceLocation.id == Claim.source_location_id).where(
                SourceLocation.source_version_id.in_(source_version_ids))
        claims = list(self.db.scalars(stmt).all())
        by_topic: dict[str, list[Claim]] = {}
        for claim in claims:
            by_topic.setdefault(topic_key(claim), []).append(claim)
        created = 0
        for topic, group in by_topic.items():
            if len(group) < 2:
                continue
            values = {value_signature(c) for c in group}
            dates = {",".join(sorted((c.object_json or {}).get("time_expressions") or [])) for c in group}
            identities = {(c.subject_ref or "").strip() for c in group}
            differing = len(values) > 1 or len(dates) > 1 or len(identities) > 1
            if not differing:
                continue
            # every signature must be a string before sorting: mixing tuples and
            # strings into one sort raises before any conflict is recorded
            signatures = sorted(str(v) for v in (values | dates))
            conflict_id = det_id("conflict", topic, signatures)
            if upsert.ensure_row(self.db, ConflictGroup(
                    id=conflict_id, topic_key=topic,
                    member_refs=[c.id for c in group], status=FactStatus.DISPUTED.value), conflict_id):
                upsert.ensure_row(self.db, MissingnessState(
                    id=det_id("missing", "topic", topic), subject_ref=conflict_id,
                    dimension="value", status="PARTIALLY_OBSERVED",
                    reason="sources disagree; no adjudication recorded yet",
                    evidence_refs_json=[c.id for c in group], confidence=0.5,
                    last_evaluated=datetime.now(timezone.utc)),
                    det_id("missing", "topic", topic))
                created += 1
        self.db.commit()
        return {"topics_examined": len(by_topic), "conflicts_created": created,
                "claims_considered": len(claims)}

    # ------------------------------------------------------------- fact candidates
    def reconstruct_facts(self, source_version_ids: list[str] | None = None,
                          method_version: str = "facts-rc0-1") -> dict:
        """Reconstruct FactCandidates from independent evidence clusters.

        Hearsay stays hearsay: a group made only of REPORTED/RUMORED claims can
        reach at most POSSIBLE/UNKNOWN, never VERIFIED.
        """
        stmt = select(Claim)
        if source_version_ids:
            stmt = stmt.join(SourceLocation, SourceLocation.id == Claim.source_location_id).where(
                SourceLocation.source_version_id.in_(source_version_ids))
        claims = list(self.db.scalars(stmt).all())
        by_topic: dict[str, list[Claim]] = {}
        for claim in claims:
            by_topic.setdefault(topic_key(claim), []).append(claim)

        created = updated = 0
        hearsay_blocked = 0
        for topic, group in by_topic.items():
            subject, _, predicate = topic.partition(":")
            cluster_count = self._independent_cluster_count(group)
            contradicting = self.db.scalars(select(ConflictGroup).where(
                ConflictGroup.topic_key == topic)).all()
            status = self._fact_status(group, cluster_count, bool(contradicting))
            if all(c.epistemic_status in HEARSAY for c in group) and status in (
                    FactStatus.VERIFIED.value, FactStatus.PROBABLE.value):
                status = FactStatus.POSSIBLE.value
                hearsay_blocked += 1
            fact_id = det_id("fact", topic)
            values = sorted({value_signature(c) for c in group})
            object_json = {
                "candidate_values": values,
                "quote_samples": [str((c.object_json or {}).get("quote"))[:120] for c in group[:3]],
                "source_location_ids": [c.source_location_id for c in group],
                "raw_claim_count": len(group),
                "independent_cluster_count": cluster_count,
                "hearsay_only": all(c.epistemic_status in HEARSAY for c in group),
                "conflict_group_ids": [g.id for g in contradicting],
            }
            row = self.db.get(FactCandidate, fact_id)
            if row is None:
                row = FactCandidate(id=fact_id, subject_ref=subject or None, predicate=predicate or None,
                                    object_json=object_json, status=status, confidence=self._confidence(
                                        group, cluster_count), method_version=method_version)
                self.db.add(row)
                created += 1
            else:
                row.object_json = object_json
                row.status = status
                row.confidence = self._confidence(group, cluster_count)
                row.method_version = method_version
                updated += 1
            # flush before any evidence row names this fact: there is no mapper
            # relationship between the two tables, so with autoflush off SQLite sees the
            # child INSERT first and rejects it on the foreign key
            self.db.flush()
            # The Evidence row itself has to carry fact_candidate_id: the dependency edge
            # alone left 1,138 fact candidates with no queryable evidence in the real run
            # (measured: 0 of 2,742 evidence rows named a fact), so the fact screen could
            # not show what any candidate was built on. Stance is the recorded value side,
            # not the epistemic label — a RUMORED claim can still agree with the majority.
            value_counts: dict[str, int] = {}
            for member in group:
                signature = value_signature(member)
                value_counts[signature] = value_counts.get(signature, 0) + 1
            majority = max(value_counts.items(), key=lambda kv: (kv[1], kv[0]))[0] if value_counts else ""
            for claim in group:
                stance = "SUPPORTS" if value_signature(claim) == majority else "CONTRADICTS"
                evidence_id = self.link_claim_evidence(claim.id, evidence_type=stance,
                                                       confidence=claim.confidence,
                                                       fact_candidate_id=fact_id)
                edges.ensure_edge(self.db, fact_id, evidence_id,
                                  "SUPPORTED_BY" if stance == "SUPPORTS" else "CONTRADICTED_BY")
        self.db.commit()
        return {"facts_created": created, "facts_updated": updated,
                "hearsay_promotions_blocked": hearsay_blocked, "topics": len(by_topic)}

    @staticmethod
    def _fact_status(claims, cluster_count: int, has_conflict: bool) -> str:
        if has_conflict:
            return FactStatus.DISPUTED.value
        if all(c.epistemic_status in HEARSAY for c in claims):
            return (FactStatus.POSSIBLE.value if cluster_count >= 2 else FactStatus.UNKNOWN.value)
        direct = [c for c in claims if c.epistemic_status == ClaimEpistemicStatus.ASSERTED.value]
        if not direct:
            return FactStatus.UNKNOWN.value
        if claim_can_auto_verify(direct[0].epistemic_status):
            return FactStatus.VERIFIED.value
        if cluster_count >= 3 and len(direct) >= 2:
            return FactStatus.PROBABLE.value
        if cluster_count >= 2:
            return FactStatus.POSSIBLE.value
        return FactStatus.POSSIBLE.value if len(direct) == 1 else FactStatus.UNKNOWN.value

    @staticmethod
    def _confidence(claims, cluster_count: int) -> float:
        base = max(c.confidence or 0.0 for c in claims) if claims else 0.0
        return round(min(0.95, base * (0.5 + 0.25 * min(cluster_count, 3))), 3)

    def _independent_cluster_count(self, claims) -> int:
        location_ids = [c.source_location_id for c in claims]
        versions = set(self.db.scalars(select(SourceLocation.source_version_id).where(
            SourceLocation.id.in_(location_ids))).all())
        if not versions:
            return 0
        clusters = self.db.scalars(select(IndependenceCluster)).all()
        members_by_version: dict[str, str] = {}
        for cluster in clusters:
            for member in cluster.member_version_ids or []:
                members_by_version[member] = cluster.representative_version_id
        representatives = {members_by_version.get(v, v) for v in versions}
        return len(representatives)

    # ------------------------------------------------------------------- criticism
    def profile_version(self, source_version_id: str, *, engine_hints: dict | None = None) -> dict:
        """Source criticism must never infer authenticity from a title that
        merely sounds authoritative."""
        version = self.db.get(SourceVersion, source_version_id)
        if version is None:
            raise KeyError(source_version_id)
        hints = engine_hints or {}
        metadata = (version.metadata_json or {})
        stated = str(metadata.get("source_authenticity_status") or "").upper()
        authenticity = stated if stated in {a.value for a in AuthenticityStatus} else \
            AuthenticityStatus.UNKNOWN.value
        row = self.db.get(SourceCriticismProfile, det_id("criticism", source_version_id))
        profile_id = det_id("criticism", source_version_id)
        payload = {
            "id": profile_id, "source_version_id": source_version_id,
            "authenticity_status": authenticity,
            "independence_status": hints.get("independence_status",
                                             IndependenceStatus.UNKNOWN.value),
            "contemporaneity": hints.get("contemporaneity"),
            "directness": hints.get("directness"),
            "known_biases": hints.get("known_biases", []),
            "transmission_notes": hints.get("transmission_notes"),
            "survival_bias_notes": hints.get("survival_bias_notes",
                                             ["unassessed: elite/state-archive survival bias not yet reviewed"]),
            "confidence": float(hints.get("assessment_confidence", 0.0) or 0.0),
        }
        if row is None:
            self.db.add(SourceCriticismProfile(**payload))
        else:
            for key, value in payload.items():
                if key != "id":
                    setattr(row, key, value)
        self.db.commit()
        return {"profile_id": profile_id, "authenticity_status": authenticity,
                "independence_status": payload["independence_status"]}

    # ------------------------------------------------------------------ adjudication
    def record_adjudication(self, *, object_type: str, object_ref: str, action: str,
                            before: dict, after: dict, reason: str,
                            evidence_refs: list[str] | None = None, actor: str = "USER",
                            lock_level: str = "SOFT") -> str:
        """Human input is an explicit override record, never an in-place edit of
        source or derived truth."""
        adjudication_id = det_id("adjudication", object_type, object_ref, action, reason[:60])
        self.db.add(Adjudication(id=adjudication_id, object_type=object_type, object_ref=object_ref,
                                 action=action, before_json=before, after_json=after, reason=reason,
                                 evidence_refs_json=evidence_refs or [], actor=actor, lock_level=lock_level))
        self.db.add(AuditEvent(id=det_id("audit", "adjudication", adjudication_id),
                               event_type="SOURCE_CORRECTION", actor=actor, object_ref=object_ref,
                               details_json={"adjudication_id": adjudication_id, "action": action}))
        self.db.commit()
        return adjudication_id

    def respect_adjudication(self, object_ref: str) -> dict | None:
        rows = self.db.scalars(select(Adjudication).where(Adjudication.object_ref == object_ref).order_by(
            Adjudication.created_at)).all()
        hard = [r for r in rows if r.lock_level == "HARD"]
        if not hard:
            return None
        latest = hard[-1]
        return {"adjudication_id": latest.id, "action": latest.action,
                "after_json": latest.after_json, "reason": latest.reason}

    # -------------------------------------------------------------------- variants
    def add_variant(self, *, variant_group_id: str, source_location_id: str, variant_text: str,
                    variant_type: str, confidence: float, notes: dict | None = None) -> str:
        variant_id = det_id("variant", variant_group_id, source_location_id, variant_text)
        upsert.ensure_row(self.db, TextualVariant(
            id=variant_id, variant_group_id=variant_group_id, source_location_id=source_location_id,
            variant_text=variant_text, variant_type=variant_type, confidence=confidence), variant_id)
        self.db.commit()
        return variant_id

    def ensure_variant_group(self, *, normalized_locus: str, anchor_version_id: str | None,
                             anchor_text: str | None, location_ids: list[str],
                             detection_method: str, confidence: float) -> str:
        group_id = det_id("variant-group", normalized_locus, sorted(location_ids))
        upsert.ensure_row(self.db, VariantGroup(
            id=group_id, normalized_locus=normalized_locus, anchor_source_version_id=anchor_version_id,
            anchor_text=anchor_text, member_location_ids=location_ids,
            status=RelationStatus.POSSIBLE.value, confidence=confidence,
            detection_method=detection_method), group_id)
        self.db.commit()
        return group_id

    def missingness(self, *, subject_ref: str, dimension: str, status: str, reason: str,
                    evidence_refs: list[str] | None = None, confidence: float = 0.5) -> str:
        """Absence of evidence must never be recorded as ABSENT by default."""
        row_id = det_id("missing", subject_ref, dimension)
        row = self.db.get(MissingnessState, row_id)
        if row is None:
            self.db.add(MissingnessState(id=row_id, subject_ref=subject_ref, dimension=dimension,
                                         status=status, reason=reason,
                                         evidence_refs_json=evidence_refs or [], confidence=confidence,
                                         last_evaluated=datetime.now(timezone.utc)))
            self.db.commit()
        else:
            row.status = status
            row.reason = reason
            row.last_evaluated = datetime.now(timezone.utc)
            self.db.commit()
        return row_id
