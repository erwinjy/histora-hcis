"""Shared read-side views for evidence-bearing rows.

Several screens (timeline, claims, conflicts, datasets) must show the same thing:
where a piece of evidence sits and what the source actually says there. Keeping one
implementation is what stops each route from inventing its own placeholder — a
fabricated locator or a hardcoded layer id is exactly the kind of claim this project
may not display.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.domain.models import Evidence, Segment, Source, SourceLocation, SourceVersion, TextLayer


def attested_evidence_id(session: Session, *, claim_id: str | None = None,
                         observation_id: str | None = None,
                         relation: str | None = None) -> str | None:
    """The id of the Evidence row that actually attests this claim/observation.

    Several read-side views used to hand out a *constructed* id (`ev:<claim id>`,
    `claim:<claim id>`). Those ids are not rows, so every UI deep link into
    `GET /api/evidence/{id}` answered 404 while the card still looked populated. A read
    API may name a reference or say it does not exist — it may not invent an identifier.
    """
    stmt = select(Evidence)
    if claim_id is not None:
        stmt = stmt.where(Evidence.claim_id == claim_id)
    elif observation_id is not None:
        stmt = stmt.where(Evidence.observation_id == observation_id)
    else:
        return None
    if relation:
        stmt = stmt.where(Evidence.evidence_type == relation)
    row = session.scalars(stmt).first()
    return row.id if row is not None else None


def locator_dict(location: SourceLocation) -> dict:
    return {"source_version_id": location.source_version_id, "page": location.page,
            "block_id": location.block_id, "paragraph_id": location.paragraph_id,
            "char_start": location.char_start, "char_end": location.char_end,
            "sheet": location.sheet, "row": location.row, "column": location.column,
            "cell": location.cell}


def locator_label(location: SourceLocation) -> str:
    if location.sheet:
        return f"{location.sheet} · {location.cell or f'row {location.row}'}"
    parts = []
    if location.page is not None:
        parts.append(f"p.{location.page}")
    if location.block_id:
        parts.append(str(location.block_id))
    if location.paragraph_id and location.paragraph_id != location.block_id:
        parts.append(str(location.paragraph_id))
    if location.char_start is not None:
        parts.append(f"chars {location.char_start}-{location.char_end}")
    return " · ".join(parts) or location.id


def locus_text(session: Session, location: SourceLocation | None) -> str:
    """The source's own words at that locus: the segment text, else a layer's text."""
    if location is None:
        return ""
    segment = session.scalars(select(Segment).where(
        Segment.source_location_id == location.id)).first()
    if segment is not None:
        return segment.content or ""
    layer = session.scalars(select(TextLayer).where(
        TextLayer.source_location_id == location.id)).first()
    return (layer.content or "") if layer is not None else ""


def layer_id_for(session: Session, location: SourceLocation) -> str:
    layer = session.scalars(select(TextLayer).where(
        TextLayer.source_location_id == location.id)).first()
    return layer.id if layer is not None else ""


def evidence_ref(session: Session, location: SourceLocation | None, *, evidence_id: str | None,
                 original_text: str | None = None, relation: str = "QUOTED",
                 confidence: float = 0.0, layer_id: str | None = None) -> dict | None:
    """Build the evidence object the UI renders — or None, never an empty stand-in.

    A card that points at nothing would let a screen display evidence the database
    does not have, so an unresolvable locus returns None and the caller says so.
    `evidence_id` may be None: that means "no Evidence row attests this yet", which the
    UI must render as an unavailable reference rather than a working deep link.
    """
    if location is None:
        return None
    version = session.get(SourceVersion, location.source_version_id)
    if version is None:
        return None
    source = session.get(Source, version.source_id)
    text = original_text if original_text is not None else locus_text(session, location)
    return {"evidence_id": evidence_id, "source_id": source.id if source else version.source_id,
            "source_title": (source.canonical_title if source else None) or version.filename,
            "version_id": version.id, "edition": version.edition,
            "locator": locator_dict(location), "locator_label": locator_label(location),
            "original_text": text or "",
            "original_language": (source.language if source else None) or "—",
            "layer_id": (layer_id if layer_id is not None else layer_id_for(session, location)) or "",
            "relation": relation, "independence_cluster": "—", "confidence": confidence}
