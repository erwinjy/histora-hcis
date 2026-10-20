"""Generic insert-if-absent helper.

Derived rows in this codebase are keyed by a deterministic id computed from their
inputs so that a re-run reuses the same row. Because sessions run with autoflush
disabled, a plain ``session.get()`` cannot see a row that is still pending in the
same flush, which turns an intended no-op into a duplicate-key abort. Every
derived-row insert goes through here.
"""
from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session


def row_exists(db: Session, model, primary_id: str) -> bool:
    if primary_id is None:
        return False
    pk = model.__mapper__.primary_key[0]
    return db.execute(select(pk).where(pk == primary_id)).first() is not None


def ensure_row(db: Session, obj, primary_id: str | None = None) -> bool:
    """Add ``obj`` unless a row with its primary key already exists.

    Returns True when the object was added. The insert is flushed so the next
    call in the same transaction can see it.
    """
    model = type(obj)
    if primary_id is None:
        primary_id = getattr(obj, model.__mapper__.primary_key[0].name)
    if row_exists(db, model, primary_id):
        return False
    db.add(obj)
    db.flush()
    return True
