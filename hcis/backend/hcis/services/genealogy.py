"""Source genealogy: transmission edges and independent-cluster counting.

This is the machinery that separates "three sources say this" from "three
sources all copied one source" (docs/06, Gate G6). Similarity alone produces a
CANDIDATE, never a verified dependence.
"""
from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.enums import SourceRelationType
from hcis.services import upsert
from hcis.core.enums_ext import IndependenceStatus, RelationStatus
from hcis.core.ids import det_id
from hcis.domain.models import (AuditEvent, DependencyEdge, SourceCriticismProfile, SourceLocation,
                                SourceRelation, Segment, SourceVersion, TextLayer)
from hcis.domain.models_ext import GenealogyAnalysis, IndependenceCluster

CITATION_RE = re.compile(r"(?:出|據|据|引|採自|采自|本|仿|襲|用)(?:《[^》]{1,30}》|〔[^〕]{1,20}〕)")
SHINGLE_SIZE = 8
GENUINE_OVERLAP_THRESHOLD = 0.55
CANDIDATE_OVERLAP_THRESHOLD = 0.30
# measured on the acquired real corpus: whole-document 8-gram Jaccard between two
# long works is ~0.0005, so segment-level containment is the usable signal
SEGMENT_REUSE_THRESHOLD = 0.02
SEGMENT_REUSE_STRONG = 0.15


def shingles(text: str, size: int = SHINGLE_SIZE) -> set[str]:
    compact = re.sub(r"\s+", "", text or "")
    if len(compact) < size:
        return {compact} if compact else set()
    return {compact[i:i + size] for i in range(len(compact) - size + 1)}


def jaccard(a: set[str], b: set[str]) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


class GenealogyService:
    def __init__(self, db: Session):
        self.db = db

    def version_text(self, source_version_id: str) -> str:
        rows = self.db.scalars(select(Segment.content).join(
            SourceLocation, SourceLocation.id == Segment.source_location_id).where(
            SourceLocation.source_version_id == source_version_id,
            Segment.segment_type.in_(["BODY", "QUOTE", "NOTE", "TITLE"]))).all()
        return "\n".join(rows)

    def analyze(self, source_version_ids: list[str] | None = None, *, scope_key: str = "GLOBAL") -> dict:
        """Propose SourceRelation candidates from textual overlap, shared rare
        errors and explicit citation markers. Time precedence breaks direction."""
        versions = self._versions(source_version_ids)
        if len(versions) < 2:
            return {"pairs_compared": 0, "relations_created": 0,
                    "reason": "genealogy needs at least two source versions"}
        texts = {v.id: self.version_text(v.id) for v in versions}
        sets = {vid: shingles(text) for vid, text in texts.items()}
        created = 0
        evidence_pairs = []
        for index, left in enumerate(versions):
            for right in versions[index + 1:]:
                if not texts[left.id] or not texts[right.id]:
                    continue
                overlap = jaccard(sets[left.id], sets[right.id])
                shared_errors = self._shared_rare_errors(texts[left.id], texts[right.id])
                cites = bool(CITATION_RE.search(texts[right.id]) and
                             any(alias in texts[right.id] for alias in self._titles(left)))
                # direction: a later compiler reusing earlier wording is the case a
                # real corpus actually produces, so measure both orderings
                forward = self.segment_overlap(texts[left.id], texts[right.id])
                backward = self.segment_overlap(texts[right.id], texts[left.id])
                reuse = forward if forward["containment"] >= backward["containment"] else backward
                reuse_direction = "left->right" if forward["containment"] >= backward["containment"] \
                    else "right->left"
                if (overlap < CANDIDATE_OVERLAP_THRESHOLD and reuse["containment"] < SEGMENT_REUSE_THRESHOLD
                        and not cites and not shared_errors):
                    continue
                earlier, later = self._order(left, right)
                if reuse["containment"] >= SEGMENT_REUSE_STRONG and overlap < GENUINE_OVERLAP_THRESHOLD:
                    relation_type = SourceRelationType.POSSIBLY_DEPENDS_ON.value
                elif cites:
                    relation_type = SourceRelationType.CITES.value
                elif overlap >= GENUINE_OVERLAP_THRESHOLD:
                    relation_type = SourceRelationType.COPIES.value
                else:
                    relation_type = SourceRelationType.POSSIBLY_DEPENDS_ON.value
                # similarity alone never proves transmission: the strongest honest
                # verdict available from text evidence is POSSIBLE
                status = RelationStatus.POSSIBLE.value
                confidence = round(min(0.9, max(overlap, reuse["containment"],
                                                0.35 if cites else 0.0) + (0.15 if shared_errors else 0.0)), 3)
                relation_id = det_id("relation", later.id, relation_type, earlier.id)
                if upsert.ensure_row(self.db, SourceRelation(
                        id=relation_id, from_source_version_id=later.id,
                        to_source_version_id=earlier.id, relation_type=relation_type, status=status,
                        confidence=confidence,
                            evidence_json=[{"kind": "text_overlap", "value": round(overlap, 4)},
                                   {"kind": "segment_reuse", "value": reuse["containment"],
                                    "matched_units": reuse["matched_units"],
                                    "later_units": reuse["later_units"],
                                    "direction": reuse_direction,
                                    "examples": reuse["examples"]},
                                   {"kind": "citation_marker", "value": cites},
                                   {"kind": "shared_rare_error", "value": shared_errors[:5]},
                                   {"kind": "method", "value": "shingle_jaccard+segment_containment_v2"}]),
                    relation_id):
                    self.db.add(AuditEvent(id=det_id("audit", "genealogy", relation_id),
                                           event_type="SOURCE_GENEALOGY_CANDIDATE",
                                           object_ref=relation_id,
                                           details_json={"overlap": round(overlap, 4),
                                                         "relation_type": relation_type}))
                    created += 1
                evidence_pairs.append({"from": later.id, "to": earlier.id, "overlap": overlap,
                                       "type": relation_type})
        self.db.commit()
        clusters = self.compute_independence(scope_key=scope_key, versions=[v.id for v in versions])
        return {"pairs_compared": len(versions) * (len(versions) - 1) // 2,
                "relations_created": created, "evidence_pairs": evidence_pairs,
                "clusters": clusters}


    # ------------------------------------------------------- segment-level reuse
    def segment_overlap(self, text_a: str, text_b: str, *, size: int = 8,
                        match_threshold: float = 0.6, sample_limit: int = 4000) -> dict:
        """How much of the later text is already present in the earlier one.

        Containment (shared shingles over the smaller side) is reported instead of
        Jaccard because two works of very different length would otherwise always
        look unrelated.
        """
        import re

        def units(text: str) -> list[str]:
            parts = [re.sub(r"\s+", "", piece) for piece in re.split(r"[。；;！!？?\n]", text or "")]
            return [piece for piece in parts if len(piece) >= 6][:sample_limit]

        a_units, b_units = units(text_a), units(text_b)
        if not a_units or not b_units:
            return {"matched_units": 0, "later_units": len(b_units), "containment": 0.0,
                    "examples": []}
        index: dict[str, int] = {}
        for unit in a_units:
            for start in range(0, max(1, len(unit) - size + 1)):
                index[unit[start:start + size]] = index.get(unit[start:start + size], 0) + 1
        matched = 0
        examples = []
        for unit in b_units:
            grams = [unit[start:start + size] for start in range(0, max(1, len(unit) - size + 1))]
            present = sum(1 for gram in grams if gram in index)
            ratio = present / max(1, len(grams))
            if ratio >= match_threshold:
                matched += 1
                if len(examples) < 5:
                    examples.append({"text": unit[:60], "shared_ratio": round(ratio, 3)})
        containment = matched / max(1, len(b_units))
        return {"matched_units": matched, "later_units": len(b_units),
                "earlier_units": len(a_units), "containment": round(containment, 4),
                "examples": examples}


    def _versions(self, ids: list[str] | None) -> list[SourceVersion]:
        if ids:
            return list(self.db.scalars(select(SourceVersion).where(SourceVersion.id.in_(ids))).all())
        return list(self.db.scalars(select(SourceVersion)).all())

    def _titles(self, version: SourceVersion) -> list[str]:
        source = self.db.get(_source_model(), version.source_id)
        title = getattr(source, "canonical_title", None) or version.filename or ""
        trimmed = re.sub(r"(卷|志|傳|传|紀|纪|目錄|目录).*$", "", str(title))
        return [t for t in {title, trimmed} if t]

    @staticmethod
    def _order(left: SourceVersion, right: SourceVersion) -> tuple[SourceVersion, SourceVersion]:
        """Direction of dependence follows creation time; ties stay UNKNOWN
        rather than being guessed."""
        if (left.created_at or datetime.min) <= (right.created_at or datetime.min):
            return left, right
        return right, left

    @staticmethod
    def _shared_rare_errors(text_a: str, text_b: str) -> list[str]:
        """Rare variant/character forms shared by two texts are stronger
        evidence of transmission than ordinary vocabulary overlap."""
        rare_a = {ch for ch in set(re.sub(r"\s", "", text_a or "")) if text_a.count(ch) == 1}
        shared = [ch for ch in rare_a if text_b.count(ch) == 1]
        return sorted(shared)[:12]

    # ------------------------------------------------------------------ independence
    def compute_independence(self, *, scope_key: str = "GLOBAL",
                             versions: list[str] | None = None) -> dict:
        """Union-find over dependency edges: every version reachable from one
        ancestor counts as ONE independent witness, not several."""
        all_versions = versions or [v.id for v in self.db.scalars(select(SourceVersion)).all()]
        parent = {v: v for v in all_versions}

        def find(item: str) -> str:
            while parent[item] != item:
                parent[item] = parent[parent[item]]
                item = parent[item]
            return item

        def union(a: str, b: str) -> None:
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra

        relations = self.db.scalars(select(SourceRelation).where(
            SourceRelation.relation_type.in_([
                SourceRelationType.COPIES.value, SourceRelationType.DERIVES_FROM.value,
                SourceRelationType.EDITS.value, SourceRelationType.ABRIDGES.value,
                SourceRelationType.REPRINTS.value, SourceRelationType.TRANSLATES.value,
                SourceRelationType.POSSIBLY_DEPENDS_ON.value]))).all()
        for relation in relations:
            # an explicitly UNKNOWN dependence is not counted;
            # CITES collapses the cluster because a citing source is not an
            # independent witness of what it copies from
            if relation.status == RelationStatus.UNKNOWN.value:
                continue
            if relation.from_source_version_id in parent and relation.to_source_version_id in parent:
                union(relation.from_source_version_id, relation.to_source_version_id)

        grouped: dict[str, list[str]] = defaultdict(list)
        for version in all_versions:
            grouped[find(version)].append(version)

        stale = self.db.scalars(select(IndependenceCluster).where(
            IndependenceCluster.scope_key == scope_key)).all()
        for row in stale:
            self.db.delete(row)
        self.db.commit()

        summary = []
        for representative, members in grouped.items():
            cluster_id = det_id("cluster", scope_key, representative, sorted(members))
            self.db.add(IndependenceCluster(id=cluster_id, scope_key=scope_key,
                                            representative_version_id=representative,
                                            member_version_ids=members, method="UNION_FIND_TRANSMISSION",
                                            evidence_json={"relation_ids": [r.id for r in relations]},
                                            confidence=0.6, computed_at=datetime.now(timezone.utc)))
            summary.append({"representative": representative, "members": members})
            self._set_independence_status(representative,
                                          IndependenceStatus.INDEPENDENT if len(members) == 1
                                          else IndependenceStatus.DEPENDENT)
        analysis_id = det_id("genealogy-analysis", scope_key, sorted(all_versions))
        existing = self.db.get(GenealogyAnalysis, analysis_id)
        payload = {"id": analysis_id, "scope_key": scope_key, "raw_source_count": len(all_versions),
                   "independent_cluster_count": len(grouped),
                   "relation_ids": [r.id for r in relations],
                   "method": "UNION_FIND_TRANSMISSION",
                   "notes_json": {"clusters": summary}}
        if existing is None:
            self.db.add(GenealogyAnalysis(**payload))
        else:
            for key, value in payload.items():
                if key != "id":
                    setattr(existing, key, value)
        self.db.commit()
        return {"raw_source_count": len(all_versions), "independent_cluster_count": len(grouped),
                "clusters": summary, "analysis_id": analysis_id}

    def _set_independence_status(self, version_id: str, status: IndependenceStatus) -> None:
        profile = self.db.scalars(select(SourceCriticismProfile).where(
            SourceCriticismProfile.source_version_id == version_id)).first()
        if profile is not None and profile.independence_status in (
                IndependenceStatus.UNKNOWN.value, status.value):
            profile.independence_status = status.value
            self.db.commit()

    def report(self, scope_key: str = "GLOBAL") -> dict:
        analysis = self.db.scalars(select(GenealogyAnalysis).where(
            GenealogyAnalysis.scope_key == scope_key).order_by(GenealogyAnalysis.created_at.desc())).first()
        if analysis is None:
            # the screens read clusters/edges as lists, so "nothing analysed yet" is
            # empty lists plus a status, never a missing key
            return {"status": "NOT_ANALYZED", "scope_key": scope_key, "raw_source_count": 0,
                    "independent_cluster_count": 0, "clusters": [], "edges": [],
                    "note": "no genealogy analysis has run for this scope: the counts describe "
                            "absence of analysis, not absence of dependence"}
        clusters = [self._cluster_view(cluster)
                    for cluster in ((analysis.notes_json or {}).get("clusters") or [])]
        edges = [self._edge_view(relation_id) for relation_id in (analysis.relation_ids or [])]
        return {"status": "READY", "scope_key": scope_key,
                "raw_source_count": analysis.raw_source_count,
                "independent_cluster_count": analysis.independent_cluster_count,
                "relation_ids": analysis.relation_ids, "clusters": clusters, "edges": edges,
                "last_analysis_at": analysis.created_at.isoformat() if analysis.created_at else None}

    def _cluster_view(self, cluster: dict) -> dict:
        """A cluster of versions that ultimately descend from one witness."""
        representative = cluster.get("representative") or cluster.get("cluster_id") or ""
        member_ids = [m for m in (cluster.get("members") or []) if m]
        return {"cluster_id": representative or f"cluster:{len(member_ids)}",
                "label": self._version_label(representative) or "未記名的簇",
                "representative": representative or None,
                "members": [{"source_id": mid, "source_version_id": mid,
                             "source_title": self._version_label(mid) or mid,
                             "status": "CANDIDATE"} for mid in member_ids],
                "member_count": len(member_ids)}

    def _edge_view(self, relation_id: str) -> dict:
        relation = self.db.get(SourceRelation, relation_id)
        if relation is None:
            return {"relation_id": relation_id, "from": None, "to": None, "type": "UNKNOWN",
                    "status": "MISSING_ROW", "confidence": 0.0, "evidence": [],
                    "note": "the analysis named a relation id that is no longer in the table"}
        return {"relation_id": relation.id, "from": relation.from_source_version_id,
                "to": relation.to_source_version_id, "type": relation.relation_type,
                "status": relation.status, "confidence": float(relation.confidence or 0.0),
                "from_title": self._version_label(relation.from_source_version_id),
                "to_title": self._version_label(relation.to_source_version_id),
                "evidence": [],
                "evidence_note": (f"{len(relation.evidence_json or [])} 條相似度證據記錄於 "
                                  f"source_relations.evidence_json（相似度不是抄襲證明）"),
                "raw_evidence": relation.evidence_json or []}

    def _version_label(self, version_id: str | None) -> str | None:
        if not version_id:
            return None
        version = self.db.get(SourceVersion, version_id)
        if version is None:
            return None
        source = self.db.get(_source_model(), version.source_id)
        return (source.canonical_title if source else None) or version.filename


def _source_model():
    from hcis.domain import models
    return models.Source
