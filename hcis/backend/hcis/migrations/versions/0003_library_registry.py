"""Additive PHASE L1 schema: the multi-library registry.

Same discipline as 0002 -- create only absent tables, alter nothing that is
Level-A locked.  Production reaches these tables through ``init_db()``'s
``create_all``, so this file exists to keep the two mechanisms in agreement:
``test_library_registry_tables_are_covered_by_a_migration`` fails if a table is
declared on ``Base`` but named by no migration, which is how an un-migrated
database would otherwise be discovered on a fresh install instead of in review.
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

from hcis.domain.models import Base
from hcis.domain import models_ext  # noqa: F401  registers additive tables on Base

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

ADDITIVE_TABLES = ["libraries", "project_library_bindings"]


def upgrade() -> None:
    bind = op.get_bind()
    existing = {r[0] for r in bind.execute(sa.text(
        "SELECT name FROM sqlite_master WHERE type='table'")).all()}
    to_create = [t for t in ADDITIVE_TABLES if t not in existing]
    if not to_create:
        return
    Base.metadata.create_all(bind=bind, tables=[Base.metadata.tables[t] for t in to_create])


def downgrade() -> None:
    bind = op.get_bind()
    existing = {r[0] for r in bind.execute(sa.text(
        "SELECT name FROM sqlite_master WHERE type='table'")).all()}
    for table in reversed(ADDITIVE_TABLES):
        if table in existing:
            op.execute(sa.text(f"DROP TABLE {table}"))
