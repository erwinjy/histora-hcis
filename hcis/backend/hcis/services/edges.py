"""One shared writer for DependencyEdge rows.

Several services create provenance edges, and the sessions here run with
autoflush disabled, so a per-call-site ``session.get()`` check cannot see a row
that is still pending in the same flush — which shows up as a duplicate primary
key aborting a whole stage. Every edge goes through this function instead.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.ids import det_id
from hcis.domain.models import DependencyEdge


def edge_id(derived_ref: str, upstream_ref: str, relation: str = "DEPENDS_ON") -> str:
    return det_id("dep", derived_ref, upstream_ref, relation)


def ensure_edge(db: Session, derived_ref: str, upstream_ref: str,
                relation: str = "DEPENDS_ON") -> str | None:
    """Insert the edge if it does not already exist and return its id.

    The row is flushed immediately so a second call in the same transaction is
    visible to the existence check.
    """
    if not derived_ref or not upstream_ref:
        return None
    primary = edge_id(derived_ref, upstream_ref, relation)
    if db.execute(select(DependencyEdge.id).where(DependencyEdge.id == primary)).first() is not None:
        return None
    db.add(DependencyEdge(id=primary, derived_ref=derived_ref, upstream_ref=upstream_ref,
                         relation=relation))
    db.flush()
    return primary


def ensure_edges(db: Session, derived_ref: str, upstream_refs, relation: str = "DEPENDS_ON") -> int:
    return sum(1 for upstream in (upstream_refs or [])
               if ensure_edge(db, derived_ref, upstream, relation))
