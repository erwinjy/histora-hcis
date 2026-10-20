"""Additive PHASE L2 schema: content blobs and their per-library locations.

Same discipline as 0002/0003: create only absent tables, alter nothing Level-A
locked.  ``source_versions`` is not touched -- it keeps ``sha256``/``immutable_path``
-- because those columns are sealed contract surface; byte identity and physical
location move into their own tables, and ``immutable_path`` survives as a derived
projection that a consistency check keeps honest.

The table objects are handed to ``create_all`` rather than rebuilt with
``op.create_table(name, *table.c)``: the column-only form silently omits the
``UNIQUE(blob_id, library_id, relative_path)`` dedup guarantee and the indexes,
which is exactly the kind of gap that only shows up on a migrated database.
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

from hcis.domain.models import Base
from hcis.domain import models_ext  # noqa: F401  registers additive tables on Base

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

ADDITIVE_TABLES = ["content_blobs", "content_blob_locations"]


def upgrade() -> None:
    bind = op.get_bind()
    existing = set(sa.inspect(bind).get_table_names())
    to_create = [t for t in ADDITIVE_TABLES if t not in existing]
    if not to_create:
        return
    Base.metadata.create_all(bind=bind, tables=[Base.metadata.tables[t] for t in to_create])


def downgrade() -> None:
    bind = op.get_bind()
    existing = set(sa.inspect(bind).get_table_names())
    for name in reversed(ADDITIVE_TABLES):
        if name in existing:
            op.drop_table(name)
