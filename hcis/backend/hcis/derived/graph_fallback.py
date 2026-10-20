"""Relational graph fallback projection.

Used when NetworkX is unavailable, and as the truth-check that the graph is only
a projection: it reads knowledge tables and never stores knowledge itself.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.ids import det_id
from hcis.core.versions import sha256_of
from hcis.domain.models import (Alias, Claim, DependencyEdge, Entity, EntityMention, Evidence,
                                EventCandidate, FactCandidate, Observation, SourceLocation,
                                SourceRelation, SourceVersion)
from hcis.domain.models_ext import GraphProjectionSnapshot


class RelationalGraphProjection:
    def __init__(self, db: Session):
        self.db = db

    def health(self):
        from hcis.adapters.contracts import AdapterHealth
        return AdapterHealth(status="READY", version="relational-fallback-1",
                             detail="no third-party graph library required")

    def build(self, scope_key: str = "GLOBAL") -> dict:
        nodes: dict[str, dict] = {}
        edges: list[dict] = []

        def add_node(node_id: str, kind: str, label: str | None, evidence: list[str], **extra):
            if node_id not in nodes:
                nodes[node_id] = {"id": node_id, "kind": kind, "label": label,
                                  "evidence_refs": evidence, **extra}

        for entity in self.db.scalars(select(Entity)).all():
            mentions = self.db.scalars(select(EntityMention).where(
                EntityMention.entity_id == entity.id)).all()
            locations = [m.source_location_id for m in mentions]
            add_node(entity.id, "ENTITY", entity.canonical_label, locations,
                     entity_type=entity.entity_type, status=entity.status,
                     aliases=[a.label for a in self.db.scalars(select(Alias).where(
                         Alias.entity_id == entity.id)).all()])
        for event in self.db.scalars(select(EventCandidate)).all():
            add_node(event.id, "EVENT", event.event_type, event.location_refs or [],
                     time=[event.time_start, event.time_end], status=event.status)
            for participant in event.participant_refs or []:
                match = self._entity_by_label(participant)
                if match:
                    edges.append({"source": match, "target": event.id, "relation": "PARTICIPATED_IN",
                                  "evidence_refs": event.location_refs or [], "time": event.time_start})
        for claim in self.db.scalars(select(Claim)).all():
            add_node(claim.id, "CLAIM", f"{claim.subject_ref}:{claim.predicate}",
                     [claim.source_location_id], epistemic_status=claim.epistemic_status)
            edges.append({"source": claim.id, "target": claim.source_location_id,
                          "relation": "ATTESTED_AT", "evidence_refs": [claim.source_location_id]})
            if claim.subject_ref:
                match = self._entity_by_label(claim.subject_ref)
                if match:
                    edges.append({"source": claim.id, "target": match, "relation": "ABOUT",
                                  "evidence_refs": [claim.source_location_id]})
        for fact in self.db.scalars(select(FactCandidate)).all():
            add_node(fact.id, "FACT_CANDIDATE", f"{fact.subject_ref}:{fact.predicate}",
                     (fact.object_json or {}).get("source_location_ids") or [], status=fact.status)
            for evidence_id in [e.id for e in self.db.scalars(select(Evidence).where(
                    Evidence.fact_candidate_id == fact.id)).all()]:
                edges.append({"source": evidence_id, "target": fact.id, "relation": "EVIDENCES",
                              "evidence_refs": [evidence_id]})
        for evidence in self.db.scalars(select(Evidence)).all():
            if evidence.claim_id:
                add_node(evidence.id, "EVIDENCE", evidence.evidence_type, [evidence.claim_id])
                edges.append({"source": evidence.id, "target": evidence.claim_id,
                              "relation": evidence.evidence_type, "evidence_refs": [evidence.id]})
        for observation in self.db.scalars(select(Observation)).all():
            add_node(observation.id, "OBSERVATION", observation.variable, [observation.source_location_id],
                     observation_type=observation.observation_type)
        for relation in self.db.scalars(select(SourceRelation)).all():
            version_a = self.db.get(SourceVersion, relation.from_source_version_id)
            version_b = self.db.get(SourceVersion, relation.to_source_version_id)
            add_node(relation.from_source_version_id, "SOURCE_VERSION",
                     version_a.filename if version_a else None, [relation.id])
            add_node(relation.to_source_version_id, "SOURCE_VERSION",
                     version_b.filename if version_b else None, [relation.id])
            edges.append({"source": relation.from_source_version_id, "target": relation.to_source_version_id,
                          "relation": relation.relation_type, "evidence_refs": [relation.id],
                          "status": relation.status, "confidence": relation.confidence})
        for location_id in {n["id"] for n in nodes.values() if n["kind"] == "CLAIM"}:
            pass
        for location in self.db.scalars(select(SourceLocation)).all():
            add_node(location.id, "SOURCE_LOCATION", _location_label(location),
                     [location.source_version_id], locator=location.locator_json)
        return {"scope_key": scope_key, "nodes": list(nodes.values()), "edges": edges,
                "node_count": len(nodes), "edge_count": len(edges)}

    def rebuild(self, scope: dict | None = None) -> dict:
        scope_key = (scope or {}).get("scope_key") or "GLOBAL"
        data = self.build(scope_key)
        storage = None
        write_error: str | None = None
        try:
            from hcis.storage.runtime import get_runtime
            res = get_runtime().require()
            directory = Path(res.paths.derived) / "graph"
            directory.mkdir(parents=True, exist_ok=True)
            storage = directory / f"graph-{scope_key}.json"
            storage.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
            storage = str(storage)
        except Exception as exc:                    # L1: a lost file must be visible
            storage = None
            write_error = f"{type(exc).__name__}: {str(exc)[:200]}"
        snapshot_id = det_id("graph-snapshot", scope_key, sha256_of(data["edges"]))
        row = self.db.get(GraphProjectionSnapshot, snapshot_id)
        if row is None:
            self.db.add(GraphProjectionSnapshot(id=snapshot_id, scope_key=scope_key,
                                                node_count=data["node_count"], edge_count=data["edge_count"],
                                                storage_path=storage, content_hash=sha256_of(data["edges"]),
                                                edge_evidence_json={e["relation"]: 1 for e in data["edges"]},
                                                rebuilt_at=datetime.now(timezone.utc)))
            self.db.commit()
        return {"status": "REBUILT", "scope_key": scope_key, "nodes": data["node_count"],
                "edges": data["edge_count"], "storage_path": storage, "derived_only": True,
                "storage_write_error": write_error,
                "persistence": "OK" if storage else ("FAILED:" + (write_error or "unknown"))}

    def snapshot(self, scope: str | None = None) -> dict:
        scope_key = scope or "GLOBAL"
        rows = self.db.scalars(select(GraphProjectionSnapshot).where(
            GraphProjectionSnapshot.scope_key == scope_key).order_by(
            GraphProjectionSnapshot.rebuilt_at.desc())).all()
        if rows and rows[0].storage_path and Path(rows[0].storage_path).exists():
            data = json.loads(Path(rows[0].storage_path).read_text(encoding="utf-8"))
            return {"status": "READY", "scope_key": scope_key, "nodes": data["nodes"],
                    "edges": data["edges"], "rebuilt_at": rows[0].rebuilt_at.isoformat()
                    if rows[0].rebuilt_at else None}
        data = self.build(scope_key)
        return {"status": "BUILT_ON_DEMAND", "scope_key": scope_key, "nodes": data["nodes"],
                "edges": data["edges"]}

    def neighbourhood(self, node_id: str, scope: str | None = None) -> dict:
        data = self.snapshot(scope)
        nodes = {n["id"]: n for n in data["nodes"]}
        incident = [e for e in data["edges"] if e["source"] == node_id or e["target"] == node_id]
        return {"status": "READY", "root": nodes.get(node_id),
                "nodes": [nodes.get(e["source"]) or {"id": e["source"], "kind": "UNKNOWN"}
                          for e in incident] + [nodes.get(e["target"]) or {"id": e["target"],
                                                                          "kind": "UNKNOWN"}
                                                 for e in incident],
                "edges": incident, "evidence_per_edge": True}

    def drop(self) -> dict:
        removed = self.db.query(GraphProjectionSnapshot).delete(synchronize_session=False)
        self.db.commit()
        storage_removed = 0
        try:
            from hcis.storage.runtime import get_runtime
            directory = Path(get_runtime().require().paths.derived) / "graph"
            if directory.exists():
                for path in directory.glob("*.json"):
                    path.unlink()
                    storage_removed += 1
        except Exception:
            pass
        truth_counts = {"claims": self.db.query(Claim).count(),
                        "observations": self.db.query(Observation).count(),
                        "source_versions": self.db.query(SourceVersion).count()}
        return {"status": "DROPPED", "snapshots_removed": removed, "files_removed": storage_removed,
                "truth_tables_untouched": truth_counts}

    def _entity_by_label(self, label: str | None) -> str | None:
        if not label:
            return None
        for entity in self.db.scalars(select(Entity)).all():
            if entity.canonical_label == label:
                return entity.id
            for alias in self.db.scalars(select(Alias).where(Alias.entity_id == entity.id)).all():
                if alias.label == label:
                    return entity.id
        return None


def _location_label(location: SourceLocation) -> str:
    parts = []
    if location.page is not None:
        parts.append(f"p.{location.page}")
    if location.block_id:
        parts.append(location.block_id)
    if location.sheet:
        parts.append(f"sheet:{location.sheet}")
    if location.cell:
        parts.append(f"cell:{location.cell}")
    if location.char_start is not None:
        parts.append(f"chars {location.char_start}-{location.char_end}")
    return " ".join(parts) or location.id[:8]
