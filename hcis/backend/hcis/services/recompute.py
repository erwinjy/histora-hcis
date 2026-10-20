"""Incremental recompute and staleness propagation.

Deleting derived data must never delete truth, and an upstream change must
invalidate exactly the affected descendants rather than forcing a full-corpus
reprocess (Gate G13, Addendum §5).
"""
from __future__ import annotations

from collections import deque
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.ids import det_id
from hcis.domain.models import DependencyEdge
from hcis.domain.models_ext import DerivedState


def mark_derived_state(db: Session, ref: str, kind: str, upstream_versions: dict,
                       extraction_run_id: str | None = None, generation: int | None = None) -> None:
    row_id = det_id("derived-state", ref)
    row = db.scalars(select(DerivedState).where(DerivedState.derived_ref == ref)).first()
    if row is None:
        db.add(DerivedState(id=row_id, derived_ref=ref, derived_type=kind, is_stale=False,
                            upstream_versions_json=upstream_versions, extraction_run_id=extraction_run_id,
                            generation=generation or 1, last_recomputed_at=datetime.now(timezone.utc)))
    else:
        row.upstream_versions_json = upstream_versions
        row.is_stale = False
        row.stale_reason = None
        row.extraction_run_id = extraction_run_id or row.extraction_run_id
        row.generation = (generation or (row.generation or 1) + 1) if extraction_run_id else row.generation
        row.last_recomputed_at = datetime.now(timezone.utc)


def mark_stale_by_ref(ref: str, kind: str, reason: str, session: Session | None = None) -> None:
    """Standalone helper used by services that only hold a session-scoped
    transaction; safe to call with or without one."""
    if session is not None:
        _mark(session, ref, kind, reason)
        session.commit()
        return
    from hcis.core.db import session_scope
    with session_scope() as scoped:
        _mark(scoped, ref, kind, reason)


def _mark(db: Session, ref: str, kind: str, reason: str) -> None:
    row = db.scalars(select(DerivedState).where(DerivedState.derived_ref == ref)).first()
    if row is None:
        row = DerivedState(id=det_id("derived-state", ref), derived_ref=ref, derived_type=kind)
        db.add(row)
    row.is_stale = True
    row.stale_reason = reason
    row.last_recomputed_at = datetime.now(timezone.utc)


def descendants(db: Session, upstream_ref: str, max_depth: int = 12) -> list[str]:
    """Transitive closure over DependencyEdge, breadth-first, cycle-safe.

    The queried node is never one of its own descendants — a cycle must not make
    the walk return its starting point.
    """
    edges = db.scalars(select(DependencyEdge)).all()
    children: dict[str, list[str]] = {}
    for edge in edges:
        children.setdefault(edge.upstream_ref, []).append(edge.derived_ref)
    seen: set[str] = {upstream_ref}
    queue = deque([(upstream_ref, 0)])
    while queue:
        current, depth = queue.popleft()
        for child in children.get(current, []):
            if child in seen or depth >= max_depth:
                continue
            seen.add(child)
            queue.append((child, depth + 1))
    seen.discard(upstream_ref)
    return sorted(seen)


def mark_descendants_stale(upstream_ref: str, reason: str = "upstream changed",
                           session: Session | None = None) -> list[str]:
    if session is not None:
        return _mark_descendants(session, upstream_ref, reason)
    from hcis.core.db import session_scope
    with session_scope() as scoped:
        result = _mark_descendants(scoped, upstream_ref, reason)
        scoped.commit()
        return result


def _mark_descendants(db: Session, upstream_ref: str, reason: str) -> list[str]:
    affected = descendants(db, upstream_ref)
    # the changed node itself has to be recomputed too, it is just not its own
    # descendant
    for ref in [upstream_ref] + affected:
        kind = ref.split("-", 1)[0] if "-" in ref else "Derived"
        _mark(db, ref, kind, f"{reason} (transitive from {upstream_ref})"
              if ref != upstream_ref else reason)
    db.commit()
    return affected


def stale_report(db: Session) -> dict:
    rows = db.scalars(select(DerivedState).where(DerivedState.is_stale.is_(True))).all()
    by_type: dict[str, int] = {}
    for row in rows:
        by_type[row.derived_type or "Unknown"] = by_type.get(row.derived_type or "Unknown", 0) + 1
    return {"stale_total": len(rows), "by_type": by_type,
            "examples": [{"ref": r.derived_ref, "type": r.derived_type, "reason": r.stale_reason}
                         for r in rows[:20]]}


def dependency_graph(db: Session, ref: str) -> dict:
    edges = db.scalars(select(DependencyEdge)).all()
    upstream = sorted({e.upstream_ref for e in edges if e.derived_ref == ref})
    downstream = sorted({e.derived_ref for e in edges if e.upstream_ref == ref})
    return {"ref": ref, "upstream": upstream, "downstream": downstream}
