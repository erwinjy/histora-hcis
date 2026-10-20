"""Additive PHASE L2.1 change: byte identity moves from source_versions to content_blobs.

Owner-approved contract change RC1-STO-4 (see reports/CONTRACT_CHANGE_PROPOSAL.md):
``source_versions.sha256`` keeps its column and its values but loses UNIQUE, and
``content_blobs.sha256 UNIQUE`` becomes the authoritative byte-equality identity.

This migration does not re-implement anything: it calls the same function
``init_db`` calls, because production does not run Alembic and a constraint removal
is invisible to ``create_all``.  Two entry points, one implementation.

``downgrade`` restores the constraint -- and refuses if real multi-source data now
shares a digest, because deleting a Source to fit an old constraint is not a
rollback, it is data loss.
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

from hcis.domain.models import Base
from hcis.domain import models_ext  # noqa: F401  registers additive tables on Base
from hcis.storage import schema_repairs

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None

ADDITIVE_TABLES: list[str] = []          # this revision changes a constraint, not tables
REPAIR_ID = schema_repairs.REPAIR_ID


def upgrade() -> None:
    report = schema_repairs.repair(op.get_bind())
    # ALREADY_CLEAN / REPAIRED / ABSENT are all fine; anything else must not pass
    # silently, or the installed database keeps enforcing an identity we no longer
    # treat as authoritative.
    if report["status"] not in ("REPAIRED", "ALREADY_CLEAN", "ABSENT"):
        raise RuntimeError(f"{REPAIR_ID} did not complete: {report}")


def downgrade() -> None:
    report = schema_repairs.restore_unique(op.get_bind())
    if report["status"] == "REFUSED_DUPLICATE_DIGESTS":
        raise RuntimeError(f"{REPAIR_ID} rollback refused: {report['reason']} "
                           f"(duplicated digests: {report['duplicated_digests']})")
