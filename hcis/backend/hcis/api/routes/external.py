"""External benchmark search — the only production path into ``external_candidates``.

The adapter module existed for the whole of RC0 with **no caller at all**: nothing in
services, routes or workers constructed ``ExternalBenchmarkRegistry``, and
``persist_external_candidates`` had zero references. That made "CBDB / WHG / CHGIS /
Seshat are integrated, candidates only" a claim about code that could not be reached,
while ``PlaceResolutionService._gazetteer_candidates()`` read a table nothing wrote.

Invariants this route keeps:
  * candidates only — the response says ``is_hcis_verified_fact: false`` and no write
    here ever touches a truth table;
  * measured status per provider, including the recorded block reason (403, robots,
    missing key, offline switch) instead of an empty list pretending to be a search;
  * a refused/blocked provider contributes no rows, so a failed lookup cannot silently
    become evidence.
"""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.api.deps import get_session
from hcis.domain.models_ext import ExternalCandidate

router = APIRouter(prefix="/api/external", tags=["external"])

_KINDS = ("PLACE", "PERSON", "DATASET")


def _registry():
    from hcis.adapters.registry import get_registry

    return get_registry().get("external_benchmarks")


@router.get("/providers")
def provider_health() -> dict:
    """Measured readiness of every external benchmark, with the reason when not."""
    return _registry().health_all()


class CandidateSearch(BaseModel):
    query: str
    kind: str = "PLACE"
    provider_ids: list[str] | None = None
    hcis_ref: str | None = None
    context: dict[str, Any] | None = None
    persist: bool = True


@router.post("/candidates")
def search_candidates(body: CandidateSearch, session: Session = Depends(get_session)) -> dict:
    from hcis.adapters.external_benchmarks import (external_candidate_rows,
                                                   persist_external_candidates)

    kind = (body.kind or "").upper()
    if kind not in _KINDS:
        raise HTTPException(400, detail={"code": "UNKNOWN_KIND", "allowed": list(_KINDS)})
    if not (body.query or "").strip():
        raise HTTPException(400, detail={"code": "EMPTY_QUERY"})

    registry = _registry()
    if kind == "PLACE":
        fanout = registry.search_place(body.query, body.context, body.provider_ids)
    elif kind == "PERSON":
        fanout = registry.search_person(body.query, body.context, body.provider_ids)
    else:
        fanout = registry.describe_dataset(body.query, body.provider_ids)

    per_provider: dict[str, dict] = {}
    rows: list[dict] = []
    for provider_id, envelope in (fanout.get("providers") or {}).items():
        status = str(envelope.get("status") or envelope.get("blocked") or "UNKNOWN")
        per_provider[provider_id] = {
            "status": status,
            "reason": envelope.get("reason") or envelope.get("blocked"),
            "candidate_count": envelope.get("candidate_count"),
            "returned_count": envelope.get("returned_count"),
            "truncated": envelope.get("truncated"),
            "retrieved_at": envelope.get("retrieved_at"),
            "license": envelope.get("license"),
        }
        if status == "OK" and envelope.get("candidates"):
            built = external_candidate_rows(envelope, hcis_ref=body.hcis_ref)
            # ``kind`` is the bucket the read side queries — PlaceResolutionService filters
            # kind="PLACE", EntityResolutionService kind="PERSON" — while the envelope's own
            # provider_kind is "gazetteer"/"biography"/"historical_dataset". Stamping the
            # requested kind here is what makes the row findable; provider_kind still says
            # which upstream benchmark produced it.
            for row in built:
                row["kind"] = kind
            rows.extend(built)

    stored = persist_external_candidates(session, rows) if (rows and body.persist) else 0
    ok = [pid for pid, info in per_provider.items() if info["status"] == "OK"]
    blocked = [pid for pid, info in per_provider.items() if info["status"] != "OK"]
    return {
        "status": "OK" if ok else ("NO_PROVIDER_ANSWERED" if fanout.get("providers") else "NO_PROVIDER_RAN"),
        "kind": kind,
        "query": body.query,
        "hcis_ref": body.hcis_ref,
        "candidates_returned": [{k: v for k, v in (row.get("payload_json") or {}).items()
                                 if k in ("label", "external_id", "coordinates", "valid_time",
                                          "upstream_uri", "attribution")}
                                | {"provider_id": row.get("provider_id")}
                                for row in rows][:50],
        "stored_this_call": stored,
        "providers_answered": sorted(ok),
        "providers_blocked": sorted(blocked),
        "per_provider": per_provider,
        "epistemic_status": "EXTERNAL_CANDIDATE",
        "is_hcis_verified_fact": False,
        "may_be_used_as_truth": False,
    }


@router.get("/candidates")
def list_candidates(kind: str | None = None, hcis_ref: str | None = None, provider_id: str | None = None,
                    limit: int = 50, session: Session = Depends(get_session)) -> dict:
    """What is already in the derived candidate table (never a truth table)."""
    stmt = select(ExternalCandidate)
    if kind:
        stmt = stmt.where(ExternalCandidate.kind == kind.upper())
    if hcis_ref:
        stmt = stmt.where(ExternalCandidate.hcis_ref == hcis_ref)
    if provider_id:
        stmt = stmt.where(ExternalCandidate.provider_id == provider_id)
    rows = session.scalars(stmt.order_by(ExternalCandidate.id).limit(max(1, min(int(limit), 500)))).all()
    return {
        "count": len(rows),
        "items": [{"external_candidate_id": r.id, "provider_id": r.provider_id,
                   "kind": r.kind, "label": r.label, "external_id": r.external_id,
                   "license": r.license, "retrieved_at": r.retrieved_at.isoformat()
                   if r.retrieved_at else None, "hcis_ref": r.hcis_ref,
                   "match_confidence": r.match_confidence,
                   "provenance": r.provenance_json, "payload": r.payload_json}
                  for r in rows],
        "epistemic_status": "EXTERNAL_CANDIDATE",
        "note": "candidates only; nothing here is a verified fact and none of it is merged "
                "into an entity without an explicit adjudication",
    }
