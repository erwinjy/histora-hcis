"""Full-text search, timeline and the derived graph projection."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.api import views
from hcis.api.deps import get_session
from hcis.core.db import get_engine
from hcis.derived import fts
from hcis.domain.models import (HistoricalDate, Observation, Segment, SourceLocation, SourceVersion, Claim)

router = APIRouter(prefix="/api", tags=["search"])


@router.get("/search")
def search(q: str, limit: int = 50, source_version_id: str | None = None,
           session: Session = Depends(get_session)):
    result = fts.search(get_engine(), q, limit=limit, source_version_id=source_version_id)
    hits = []
    for hit in result.get("hits", []):
        location = session.get(SourceLocation, hit["segment_id"] and _location_of(session, hit["segment_id"]))
        hits.append({**hit, "segment_id": hit["segment_id"],
                     "location_id": location.id if location else None,
                     "page": location.page if location else None,
                     "char_range": [location.char_start, location.char_end] if location else None})
    return {"query": q, "engine": result.get("engine"), "hits": hits,
            "note": "each hit links to the SourceLocation of the original text"}


@router.get("/timeline")
def timeline(date_from: int | None = None, date_to: int | None = None, place: str | None = None,
             limit: int = 400, session: Session = Depends(get_session)):
    """Original expression first, normalized interval second (UI SOT)."""
    dates = session.scalars(select(HistoricalDate)).all()
    records = []
    for item in dates:
        start = _year(item.normalized_start) or _year(item.original_expression)
        end = _year(item.normalized_end) or start
        if start is None:
            continue
        if date_from and start < date_from:
            continue
        if date_to and start > date_to:
            continue
        location = session.get(SourceLocation, item.source_location_id) if item.source_location_id else None
        claims = session.scalars(select(Claim).where(Claim.source_location_id == item.source_location_id)).all() \
            if location else []
        places = {(c.object_json or {}).get("place") for c in claims if (c.object_json or {}).get("place")}
        if place and place not in places:
            continue
        records.append({"item": item, "location": location, "claims": claims,
                        "places": sorted(p for p in places if p), "year": start, "year_end": end})
    records.sort(key=lambda r: r["year"])
    events = [_timeline_entry(session, r) for r in records[:limit]]
    return {"events": events, "total": len(records),
            "unresolved_dropped": sum(1 for d in dates
                                      if not (_year(d.normalized_start) or _year(d.original_expression))),
            "display_rule": "原始日期优先，换算结果为派生估计 / original expression first, "
                            "normalized interval is a derived estimate"}


def _timeline_entry(session: Session, record: dict) -> dict:
    """One timeline item, carrying the evidence object the timeline renders."""
    item: HistoricalDate = record["item"]
    location: SourceLocation | None = record["location"]
    claims = record["claims"]
    claim = claims[0] if claims else None
    place = (record["places"] or [None])[0]
    status = "INFERRED" if item.normalized_start else ("CONFIRMED" if _year(item.original_expression) else "UNKNOWN")
    entry = {
        "item_id": item.id,
        "kind": "CLAIM" if claim is not None else "EVENT",
        "label": (f"{claim.subject_ref or ''} {claim.predicate or ''}".strip() if claim is not None
                  else item.original_expression),
        "ref_id": claim.id if claim is not None else item.id,
        "original_time": item.original_expression,
        "calendar_system": item.calendar_system, "reign_title": item.reign_title,
        "normalized_start": item.normalized_start, "normalized_end": item.normalized_end or item.normalized_start,
        "time_status": status, "rule_version": item.conversion_rule_id,
        "confidence": item.confidence, "year": record["year"], "year_end": record["year_end"],
        "place": place, "places": record["places"],
        "version_id": location.source_version_id if location else None,
        "location_id": item.source_location_id,
        "claim_count": len(claims),
    }
    # a HistoricalDate is not attested by its own Evidence row (that table links
    # claims/observations), so the reference is named as absent rather than invented
    ref = _evidence_ref(session, location, evidence_id=None,
                        original_text=_locus_text(session, location))
    if ref is not None:
        entry["evidence"] = ref
    return entry


def _locator_dict(location: SourceLocation) -> dict:
    return views.locator_dict(location)


def _locator_label(location: SourceLocation) -> str:
    return views.locator_label(location)


def _locus_text(session: Session, location: SourceLocation | None) -> str:
    return views.locus_text(session, location)


def _evidence_ref(session: Session, location: SourceLocation | None, *, evidence_id: str,
                  original_text: str | None = None, relation: str = "QUOTED",
                  confidence: float = 0.0, layer_id: str | None = None) -> dict | None:
    return views.evidence_ref(session, location, evidence_id=evidence_id,
                              original_text=original_text, relation=relation,
                              confidence=confidence, layer_id=layer_id)


@router.get("/graph")
def graph(scope: str | None = None, node: str | None = None,
          research_question_id: str | None = None, hops: int = 1,
          session: Session = Depends(get_session)):
    projection = _projection(session)
    data = projection.snapshot(scope=scope)
    scoping = None
    if research_question_id:
        # 作用域过滤必须是真过滤：无命中就返回空，绝不回落到全图（GAP-E2）。
        from hcis.services.graph_scope import question_seeds, subgraph
        try:
            seeds = question_seeds(session, research_question_id)
        except KeyError as exc:
            raise HTTPException(404, detail={"code": "QUESTION_NOT_FOUND"}) from exc
        scoping = subgraph(data.get("nodes") or [], data.get("edges") or [],
                           seeds["seeds"], hops=hops)
        data = {**data, "nodes": scoping["nodes"], "edges": scoping["edges"]}
    neighbourhood = None
    if node:
        neighbourhood = projection.neighbourhood(node, scope=scope)
        data = neighbourhood
    nodes = [_graph_node(n) for n in (data.get("nodes") or [])]
    edges = [_graph_edge(e) for e in (data.get("edges") or [])]
    payload = {"scope": data.get("scope_key") or scope or "GLOBAL", "nodes": nodes, "edges": edges,
               "derived_at": data.get("built_at") or data.get("rebuilt_at"),
               "rebuild_required": data.get("status") == "BUILT_ON_DEMAND",
               "projection_engine": data.get("engine") or type(projection).__name__,
               "snapshot_status": data.get("status"),
               "truth_counts": data.get("truth_counts"),
               "node_count": len(nodes), "edge_count": len(edges)}
    if scoping is not None:
        payload["research_question_id"] = research_question_id
        payload["scope_applied"] = True
        payload["hops"] = max(0, min(int(hops or 1), 2))
        payload["hypothesis_count"] = seeds["hypothesis_count"]
        payload["seed_count"] = scoping["seed_count"]
        payload["seeds_in_projection"] = scoping["seeds_in_projection"]
        payload["unresolved_refs"] = seeds["unresolved_refs"]
        payload["alternative_hypothesis_refs"] = seeds["alternative_hypothesis_refs"]
        payload["hypotheses_in_scope"] = seeds["hypotheses_in_scope"]
        payload["matched"] = len(nodes)
        if not nodes:
            payload["reason"] = ("NO_RESOLVED_HYPOTHESIS_EVIDENCE" if seeds["seeds"] else
                                 "NO_HYPOTHESES_FOR_QUESTION")
    if neighbourhood:
        payload["neighborhood"] = {"center": node, "nodes": nodes, "edges": edges}
    return {**payload, "derived_only": True,
            "note": "the graph is a projection of the knowledge tables; deleting it deletes no truth"}


_NODE_ATTR_KEYS = ("subject_ref", "predicate", "epistemic_status", "status", "entity_type",
                   "observation_type", "time", "valid_time", "location", "locator",
                   "confidence", "surface", "canonical_label", "variable", "original_unit")


def _graph_node(node) -> dict:
    """One node shape for both projections (they name the same things differently)."""
    if not isinstance(node, dict):
        node = {"id": str(node), "label": str(node)}
    node_id = node.get("node_id") or node.get("id")
    kind = node.get("kind")
    prefix = str(node_id or "").split(":", 1)[0].strip()
    prefixed = bool(prefix) and prefix != str(node_id)
    if not kind and prefixed:
        # 关系型回退带 kind；NetworkX 投影把类别写进 label（而 label 也可能是显示名）。
        # 但节点 id 的 "<类>:<行id>" 前缀是构建器自己加的，用它还原类别，不由调用方猜。
        kind = prefix.upper()
    return {"node_id": node_id, "label": node.get("label") or node_id,
            "kind": kind or "UNKNOWN",
            # the projection names a node by kind + row id; the knowledge routes take the
            # bare row id, so every node has to carry the id it can be dereferenced with
            "ref_id": str(node_id).split(":", 1)[1] if prefixed else node_id,
            "entity_type": node.get("entity_type"),
            "evidence_refs": node.get("evidence_refs") or [], "status": node.get("status"),
            "attributes": {k: node[k] for k in _NODE_ATTR_KEYS if k in node}}


def _graph_edge(edge) -> dict:
    if not isinstance(edge, dict):
        return {"edge_id": str(edge), "from": None, "to": None, "source": None, "target": None,
                "relation": "UNKNOWN", "edge_type": "UNKNOWN", "derived": True,
                "confidence": 0.0, "evidence": [], "evidence_refs": []}
    relation = edge.get("relation") or edge.get("edge_type") or "LINK"
    refs = edge.get("evidence") or edge.get("evidence_refs") or []
    return {"edge_id": edge.get("edge_id") or f"{edge.get('source')}->{edge.get('target')}:{relation}",
            "from": edge.get("source"), "to": edge.get("target"),
            "source": edge.get("source"), "target": edge.get("target"),
            "relation": relation, "edge_type": relation, "derived": True,
            "confidence": edge.get("confidence") or 0.0,
            "evidence": [r if isinstance(r, dict) else {"evidence_id": str(r)} for r in refs],
            "evidence_refs": refs}


@router.post("/graph/rebuild")
def rebuild_graph(scope: str | None = None, session: Session = Depends(get_session)):
    return _projection(session).rebuild(scope={"scope_key": scope} if scope else None)


@router.delete("/graph")
def delete_graph(session: Session = Depends(get_session)):
    return _projection(session).drop()


@router.post("/search/reindex")
def reindex(session: Session = Depends(get_session)):
    return fts.rebuild(get_engine())


@router.get("/search/status")
def search_status():
    engine = get_engine()
    return {"fts": fts.ensure_fts(engine),
            "indexed": _count(engine, "hcis_segment_fts")}


def _projection(session: Session):
    """Prefer the NetworkX projection, but only when its own health says READY.

    Choosing on the constructor alone hid a missing graph library behind a route
    that crashed later, and picking the third-party engine is a requirement rather
    than a preference.
    """
    try:
        from hcis.adapters.graph_networkx import NetworkXGraphProjection
        projection = NetworkXGraphProjection(session)
        health = projection.health()
        if getattr(health, "status", None) == "READY":
            return projection
    except Exception:
        pass
    from hcis.derived.graph_fallback import RelationalGraphProjection
    return RelationalGraphProjection(session)


def _count(engine, table: str) -> int | None:
    try:
        with engine.connect() as conn:
            return int(conn.exec_driver_sql(f"SELECT COUNT(*) FROM {table}").scalar())
    except Exception:
        return None


def _location_of(session: Session, segment_id: str) -> str | None:
    segment = session.get(Segment, segment_id)
    return segment.source_location_id if segment else None


def _year(value) -> int | None:
    import re
    match = re.search(r"(1[0-2]\d{2}|16\d{2}|17\d{2})", str(value or ""))
    return int(match.group(1)) if match else None
