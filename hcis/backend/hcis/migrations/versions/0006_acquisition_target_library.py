"""Additive PHASE L3.1 change: the Acquisition destination becomes a persisted fact.

``acquisition_jobs.target_library_id`` stores a ``libraries.library_id`` or NULL
(NULL = not selected yet).  It is the single authority for *which library this
acquisition was meant for*; the destination that used to live only inside
``import_to_vault_handoff``'s arguments and the event ledger is now on the domain
object, where a restart can read it back.

This migration does not re-implement anything: it calls the same function
``init_db`` calls, because production does not run Alembic and ``create_all``
never alters an existing table -- a new column would otherwise be invisible to
every installed database.  Two entry points, one implementation.

``downgrade`` drops the column and nothing else: no row, and no other column, is
touched, which the shared rule verifies by digest over the remaining columns.
"""
from __future__ import annotations

from alembic import op
import sqlalchemy as sa

from hcis.domain.models import Base
from hcis.domain import models_ext  # noqa: F401  registers additive tables on Base
from hcis.storage import schema_upgrades

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None

RULE_ID = schema_upgrades.UPGRADES[0][0]


def upgrade() -> None:
    report = schema_upgrades.apply(op.get_bind())
    # APPLIED or ALREADY_PRESENT -- a rule that reported neither means the column
    # is not really there, and the boot path would then be the only thing that
    # ever claimed success.
    for detail in report["detail"]:
        if not (detail["applied"] or detail["already_present"]):
            raise RuntimeError(f"{RULE_ID} did not complete: {detail}")
        if not detail["content_preserved"]:
            raise RuntimeError(f"{RULE_ID} changed existing rows: {detail}")


def downgrade() -> None:
    report = schema_upgrades.revert(op.get_bind())
    for detail in report["detail"]:
        if detail.get("dropped") and not detail.get("content_preserved"):
            raise RuntimeError(f"{RULE_ID} downgrade damaged rows: {detail}")
