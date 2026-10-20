"""Audit trail, human adjudication and derived-state control."""
from __future__ import annotations

import uuid
from datetime import datetime
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, text as sa_text
from sqlalchemy.orm import Session

from hcis.api.deps import get_session
from hcis.domain.models import (AuditEvent, Claim, DependencyEdge, Observation, Segment,
                                SourceVersion, TextLayer)
from hcis.domain.models_ext import (Adjudication, DerivedState, GraphProjectionSnapshot,
                                    ParsedArtifact)
from hcis.services.epistemics import EpistemicService
from hcis.services.pipeline_facade import recompute_upstream, start_narrative, start_structured
from hcis.services.recompute import dependency_graph, stale_report
from hcis.services.source_vault import SourceVaultService
from hcis.services.structure import StructureService

router = APIRouter(prefix="/api", tags=["audit"])


@router.get("/audit")
def audit(object_ref: str | None = None, event_type: str | None = None, limit: int = 200,
          session: Session = Depends(get_session)):
    rows = list(session.scalars(select(AuditEvent).order_by(AuditEvent.created_at.desc()).limit(limit * 3)).all())
    if object_ref:
        rows = [r for r in rows if r.object_ref == object_ref]
    if event_type:
        rows = [r for r in rows if r.event_type == event_type]
    return {"events": [_audit_entry(e) for e in rows[:limit]]}


def _scalar_or_json(value) -> str | None:
    if value is None:
        return None
    if isinstance(value, (str, int, float, bool)):
        return str(value)
    import json as _json
    return _json.dumps(value, ensure_ascii=False, default=str)[:400]


def _audit_entry(event: AuditEvent) -> dict:
    """The audit trail is rendered from these fields, so an absent list must be an
    empty list rather than a missing key — the page may not crash on real data."""
    details = dict(event.details_json or {})
    refs = [r for r in (details.get("evidence_refs") or details.get("evidence") or [])
            if isinstance(r, dict) and r.get("evidence_id")]
    ids = [str(r) for r in (details.get("evidence_refs") or []) if isinstance(r, (str, int))]
    return {"entry_id": event.id,
            "at": event.created_at.isoformat() if event.created_at else "",
            "actor": event.actor, "action": event.event_type,
            "object_ref": event.object_ref or "",
            "object_label": str(details.get("label") or details.get("title")
                                or event.object_ref or event.event_type),
            "before": _scalar_or_json(details.get("before")),
            "after": _scalar_or_json(details.get("after")),
            "reason": _scalar_or_json(details.get("reason") or details.get("note")),
            "evidence_refs": refs,
            "evidence_ref_ids": ids,
            "details": details}


@router.get("/adjudications")
def list_adjudications(object_ref: str | None = None, session: Session = Depends(get_session)):
    rows = list(session.scalars(select(Adjudication).order_by(Adjudication.created_at.desc())).all())
    if object_ref:
        rows = [r for r in rows if r.object_ref == object_ref]
    return {"adjudications": [{
        "id": a.id, "adjudication_id": a.id,
        "object_type": a.object_type, "object_ref": a.object_ref,
        "action": a.action, "decision": a.action,
        "before": a.before_json, "after": a.after_json,
        "reason": a.reason, "rationale": a.reason,
        "actor": a.actor, "lock_level": a.lock_level,
        "evidence_refs": [],
        "evidence_ref_ids": [str(r) for r in (a.evidence_refs_json or [])],
        "at": a.created_at.isoformat() if a.created_at else "",
        "adjudicated_at": a.created_at.isoformat() if a.created_at else ""} for a in rows]}


@router.post("/adjudications")
def create_adjudication(request: dict, session: Session = Depends(get_session)):
    for key in ("object_type", "object_ref", "action", "reason"):
        if not (request or {}).get(key):
            raise HTTPException(422, detail={"code": "FIELD_REQUIRED", "field": key})
    adjudication_id = EpistemicService(session).record_adjudication(
        object_type=request["object_type"], object_ref=request["object_ref"], action=request["action"],
        before=request.get("before") or {}, after=request.get("after") or {}, reason=request["reason"],
        evidence_refs=request.get("evidence_refs"), actor=request.get("actor", "USER"),
        lock_level=request.get("lock_level", "SOFT"))
    return {"adjudication_id": adjudication_id,
            "note": "human correction is an override record; original source bytes are unchanged"}


@router.get("/dependencies/{ref}")
def dependencies(ref: str, session: Session = Depends(get_session)):
    return dependency_graph(session, ref)


@router.get("/derived/status")
def derived_status(session: Session = Depends(get_session)):
    return {"stale": stale_report(session),
            "artifacts": session.query(ParsedArtifact).count(),
            "derived_states": session.query(DerivedState).count(),
            "edges": session.query(DependencyEdge).count(),
            "layers": _layer_status(session)}


@router.post("/derived/reset")
def reset_derived(request: dict, session: Session = Depends(get_session)):
    """Wipe one version's derived layer and rebuild it from the vault bytes.

    The whole point of the immutable layer is that this is *safe*: the source stays
    untouched and every derived row (layers, segments, loci, claims, observations,
    dates, quantities, variants, freshness bookkeeping) is reproducible from the
    vault. Deleting derived data must never delete a source, and a rebuild must
    restore the same deterministic identifiers.
    """
    version_id = (request or {}).get("source_version_id")
    if not version_id:
        raise HTTPException(422, detail={"code": "SOURCE_VERSION_ID_REQUIRED"})
    version = session.get(SourceVersion, version_id)
    if version is None:
        raise HTTPException(404, detail={"code": "SOURCE_VERSION_NOT_FOUND",
                                         "source_version_id": version_id})
    reprocess = bool((request or {}).get("reprocess", True))
    deleted = StructureService(session).delete_derived_for_version(version_id)
    session.add(AuditEvent(id=str(uuid.uuid4()), event_type="DERIVED_RESET", actor="USER",
                           object_ref=version_id,
                           details_json={"deleted": deleted["deleted"], "kept": deleted["kept"],
                                         "reprocess": reprocess,
                                         "vault_bytes_present": deleted["vault_bytes_present"]}))
    session.commit()
    outcome = {"source_version_id": version_id, "deleted": deleted["deleted"],
               "kept": deleted["kept"], "vault_paths": deleted["vault_paths"],
               "vault_bytes_present": deleted["vault_bytes_present"]}
    if reprocess:
        pipeline = (request or {}).get("pipeline") or _detect_pipeline(version, session)
        started = start_structured(session, version_id) if pipeline == "structured" \
            else start_narrative(session, version_id)
        outcome["rebuild"] = {"pipeline": pipeline, **started}
        outcome["counts_after"] = _derived_counts(session)
    outcome["note"] = ("vault bytes untouched; the derived layer is reproducible from them, "
                       "and re-running the stages restores the same deterministic ids")
    return outcome


DATASET_SUFFIXES = (".csv", ".tsv", ".xlsx", ".xls")
DATASET_MEDIA_TYPES = ("text/csv", "application/vnd.ms-excel",
                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


def _detect_pipeline(version: SourceVersion, session: Session | None = None) -> str:
    """Which pipeline rebuilds this version -- decided from the bytes, not the column.

    The suffix comes from where a copy actually lives (registry), then from the blob's
    recorded media type, then from the bibliographic filename, which the locked schema
    guarantees is present.  ``immutable_path`` is not consulted at all: a stale path is
    exactly the kind of remembered fact that mis-routes a rebuild.
    """
    from hcis.storage.vault_registry import VaultRegistry

    hints: list[str] = []
    if session is not None:
        try:
            registry = VaultRegistry(session)
            resolved = registry.resolve_readable(sha256=version.sha256)
            if resolved.get("relative_path"):
                hints.append(str(resolved["relative_path"]))
            blob = registry.blob_for_sha(version.sha256)
            if blob and blob.get("media_type") in DATASET_MEDIA_TYPES:
                return "structured"
        except Exception:  # noqa: BLE001 - a probe must not break the reset endpoint
            pass
    hints.append(str(version.filename or ""))
    return "structured" if any(h.lower().endswith(DATASET_SUFFIXES) for h in hints) else "narrative"


def _derived_counts(session: Session) -> dict:
    return {"segments": session.query(Segment).count(), "text_layers": session.query(TextLayer).count(),
            "claims": session.query(Claim).count(), "observations": session.query(Observation).count(),
            "source_versions": session.query(SourceVersion).count()}


def _layer_status(session: Session) -> list[dict]:
    """One row per derived layer, with the basis each freshness verdict used.

    A layer whose freshness cannot be measured reports ``stale: null`` plus the
    reason, because a UI that renders null as "FRESH" would claim something the
    database does not know.
    """
    layers: list[dict] = []
    segments = session.query(Segment).count()
    try:
        fts_rows: int | None = int(
            session.execute(sa_text("SELECT count(*) FROM segments_fts")).scalar_one())
    except Exception:
        fts_rows = None
    layers.append({"kind": "fts", "record_count": segments if fts_rows is None else fts_rows,
                   "built_at": None, "upstream_version": None,
                   "stale": None if fts_rows is None else fts_rows != segments,
                   "stale_basis": "segments_fts row count vs segments"
                                  if fts_rows is not None else "fts table absent"})

    snapshot = session.scalars(select(GraphProjectionSnapshot)
                               .order_by(GraphProjectionSnapshot.rebuilt_at.desc())).first()
    newest_truth: datetime | None = None
    for table in ("claims", "observations"):
        stamp = session.execute(sa_text(f"SELECT max(created_at) FROM {table}")).scalar()
        if isinstance(stamp, str):
            try:
                stamp = datetime.fromisoformat(stamp)
            except ValueError:
                stamp = None
        if isinstance(stamp, datetime) and (newest_truth is None or stamp > newest_truth):
            newest_truth = stamp
    if snapshot is None:
        graph_stale, graph_basis = None, "no graph snapshot row: never built in this workspace"
    elif snapshot.rebuilt_at is None:
        graph_stale, graph_basis = None, "snapshot carries no rebuilt_at stamp"
    elif newest_truth is None:
        graph_stale, graph_basis = False, "no claim/observation row exists to be stale about"
    else:
        graph_stale = newest_truth > snapshot.rebuilt_at.replace(tzinfo=None)
        graph_basis = "snapshot rebuilt_at vs newest claim/observation"
    layers.append({"kind": "graph", "record_count": snapshot.edge_count if snapshot else 0,
                   "built_at": snapshot.rebuilt_at.isoformat() if snapshot and snapshot.rebuilt_at else None,
                   "upstream_version": (snapshot.content_hash or "")[:12] or None if snapshot else None,
                   "stale": graph_stale, "stale_basis": graph_basis})

    artifacts = session.query(ParsedArtifact).count()
    latest = session.scalars(select(ParsedArtifact).order_by(ParsedArtifact.created_at.desc())).first()
    layers.append({"kind": "parsed_artifacts", "record_count": artifacts,
                   "built_at": latest.created_at.isoformat() if latest and latest.created_at else None,
                   "upstream_version": latest.component_version if latest else None,
                   "stale": False, "stale_basis": "raw parser output: append-only, never stale"})

    stale_types = stale_report(session)["by_type"]
    layers.append({"kind": "extraction",
                   "record_count": session.query(Claim).count() + session.query(Observation).count(),
                   "built_at": None, "upstream_version": None,
                   "stale": bool(stale_types),
                   "stale_basis": f"derived_states marked stale, by type: {stale_types}"})
    layers.append({"kind": "sources", "record_count": session.query(SourceVersion).count(),
                   "built_at": None, "upstream_version": None, "stale": False,
                   "stale_basis": "truth layer: imported, never rebuilt"})
    return layers


@router.post("/derived/rebuild")
def rebuild_derived(request: dict, session: Session = Depends(get_session)):
    kind = (request or {}).get("kind", "all")
    outcome: dict = {"kind": kind}
    if kind in ("fts", "all"):
        from hcis.core.db import get_engine
        from hcis.derived import fts
        outcome["fts"] = fts.rebuild(get_engine())
    if kind in ("graph", "all"):
        try:
            from hcis.adapters.graph_networkx import NetworkXGraphProjection
            outcome["graph"] = NetworkXGraphProjection(session).rebuild()
        except Exception:
            from hcis.derived.graph_fallback import RelationalGraphProjection
            outcome["graph"] = RelationalGraphProjection(session).rebuild()
    if kind == "graph_drop":
        from hcis.derived.graph_fallback import RelationalGraphProjection
        outcome["graph"] = RelationalGraphProjection(session).drop()
    if kind == "vault_check":
        outcome["vault"] = SourceVaultService(session).fixity_sweep()
    return outcome


@router.post("/recompute")
def recompute(request: dict, session: Session = Depends(get_session)):
    upstream_ref = (request or {}).get("upstream_ref")
    if not upstream_ref:
        raise HTTPException(422, detail={"code": "UPSTREAM_REF_REQUIRED"})
    return recompute_upstream(session, upstream_ref)


@router.get("/raw-outputs")
def raw_outputs(kind: str | None = None, limit: int = 50, session: Session = Depends(get_session)):
    rows = list(session.scalars(select(ParsedArtifact).order_by(
        ParsedArtifact.created_at.desc()).limit(limit)).all())
    if kind:
        rows = [r for r in rows if r.kind == kind]
    return {"artifacts": [{"id": a.id, "kind": a.kind, "component": a.component,
                           "component_version": a.component_version, "model_version": a.model_version,
                           "prompt_version": a.prompt_version, "schema_valid": a.schema_valid,
                           "path": a.storage_path, "sha256": a.sha256,
                           "diagnostics": a.diagnostics_json} for a in rows],
            "note": "raw model/parser output lives outside the truth tables"}
