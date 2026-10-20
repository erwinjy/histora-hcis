"""PHASE L3.1: one rule for *adding* a persisted column, used by both entry points.

``create_all`` never alters an existing table, and this deployment does not run
Alembic in production, so a new column is invisible to every already-installed
database unless something applies it at startup.  ``init_db`` therefore calls
:func:`apply`, and ``0006_acquisition_target_library.py`` calls the same
function -- one implementation, two entry points, no second account of the truth
(the same reasoning that produced :mod:`hcis.storage.schema_repairs`).

What the rule promises, and what the evidence has to show:

* the table is never rebuilt, so rows and foreign keys cannot be lost by
  construction -- but we fingerprint rows and a content digest anyway, because
  "cannot be lost" is a claim, not a measurement;
* ``ADD COLUMN`` is nullable with no default, so pre-existing rows read as NULL,
  which for ``target_library_id`` means *not selected yet*, never a guessed
  destination;
* running it twice is a no-op that reports ``ALREADY_PRESENT`` rather than an
  error, because startup is not the only place a rule may be applied.

Transaction ownership matches ``schema_repairs``: the caller owns the
transaction, so we issue no BEGIN/COMMIT of our own.
"""
from __future__ import annotations

import hashlib
from typing import Any

from sqlalchemy import text

#: (rule id, table, column, SQLite column type, index name or None)
UPGRADES: tuple[tuple[str, str, str, str, str | None], ...] = (
    ("0006_acquisition_target_library", "acquisition_jobs", "target_library_id",
     "VARCHAR", "ix_acquisition_jobs_target_library_id"),
)


class SchemaUpgradeError(RuntimeError):
    """The additive rule could not be applied or verified."""


def _rows(bind, sql: str):
    return bind.execute(text(sql)).fetchall()


def tables(bind) -> set[str]:
    return {r[0] for r in _rows(bind, "SELECT name FROM sqlite_master WHERE type='table'")}


def columns(bind, table: str) -> list[str]:
    return [r[1] for r in _rows(bind, f"PRAGMA table_info({table})")]


def indexes(bind, table: str) -> list[str]:
    return [r[1] for r in _rows(bind, f"PRAGMA index_list({table})")]


def fingerprint(bind, table: str, *, only: list[str] | None = None) -> dict[str, Any]:
    """Row count plus an order-independent digest over every row.

    ``only`` restricts the digest to a named column set.  An additive rule changes
    the shape of ``SELECT *``, so a content-preservation claim has to be made
    against the columns that existed beforehand -- otherwise the two digests
    simply differ because a column was added, and the comparison proves nothing.
    """
    if not only:
        sql = f"SELECT * FROM {table}"
    else:
        sql = "SELECT {} FROM {}".format(", ".join(only), table)
    rows = _rows(bind, sql)
    digest = hashlib.sha256()
    for row in rows:
        digest.update(repr(tuple("" if v is None else str(v) for v in row)).encode("utf-8"))
    return {"rows": len(rows), "row_digest": digest.hexdigest(),
            "digest_over": list(only) if only else ["*"]}


def _report(bind, table: str, *, prior: dict, prior_columns: list[str], applied: bool,
            already: bool, index_created: bool, fk_before: int, fk_after: int) -> dict[str, Any]:
    now = fingerprint(bind, table, only=prior_columns)
    full = fingerprint(bind, table)
    return {
        "table": table, "applied": applied, "already_present": already,
        "measured": True,
        "columns_after": columns(bind, table),
        "index_created": index_created,
        "rows_before": prior["rows"], "rows_after": full["rows"],
        "digest_before": prior["row_digest"], "digest_after": now["row_digest"],
        "digest_over": now["digest_over"],
        # a newly added nullable column changes no existing value, so the digest
        # over the *pre-existing* columns is what has to stay put
        "rows_preserved": full["rows"] == prior["rows"],
        "content_preserved": now["row_digest"] == prior["row_digest"],
        "foreign_key_problems_before": fk_before,
        "foreign_key_problems_after": fk_after,
        "foreign_key_problems_introduced": fk_after - fk_before,
    }


def apply(bind, *, rules: tuple = UPGRADES) -> dict[str, Any]:
    """Bring every additive rule to its head.  Idempotent, fail-closed."""
    existing = tables(bind)
    per_rule = []
    for rule_id, table, column, column_type, index_name in rules:
        if table not in existing:
            raise SchemaUpgradeError(
                f"SCHEMA_UPGRADE_TABLE_MISSING:{rule_id}:{table} does not exist; "
                "additive rules run after create_all and never create tables")
        prior_columns = columns(bind, table)
        had_column = column in prior_columns
        index_there = bool(index_name) and index_name in indexes(bind, table)
        if had_column and index_there:
            # Nothing to add, so nothing is read.  ``init_db`` runs on every start and this
            # table grows with every acquisition; hashing all its rows on an up-to-date
            # database would make boot cost proportional to history for no evidence gained.
            # The measurement fields stay NULL rather than claiming a preservation it never
            # measured -- the shape (column + index) is what is asserted here.
            per_rule.append({"rule_id": rule_id, "table": table, "column": column,
                             "applied": False, "already_present": True,
                             "index_created": False, "column_present": True,
                             "index_present": True, "measured": False,
                             "rows_before": None, "rows_after": None,
                             "digest_before": None, "digest_after": None,
                             "digest_over": None, "rows_preserved": None,
                             "content_preserved": None,
                             "foreign_key_problems_before": None,
                             "foreign_key_problems_after": None,
                             "foreign_key_problems_introduced": None})
            continue
        before_fingerprint = fingerprint(bind, table, only=prior_columns)
        # ``PRAGMA foreign_key_check`` is measured on both sides.  An additive column
        # cannot create a foreign-key violation, so an absolute "must be zero" here would
        # blame the upgrade for orphan rows the database already had -- and would then
        # refuse to record a destination on exactly the installed databases that need the
        # column most.  The claim that can be made is the narrower true one: the upgrade
        # introduced no new violation.
        fk_before = len(_rows(bind, "PRAGMA foreign_key_check"))
        had_column = column in prior_columns
        applied = already = False
        if not had_column:
            bind.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {column_type}"))
            applied = True
        else:
            already = True
        index_created = False
        if index_name and index_name not in indexes(bind, table):
            bind.execute(text(f"CREATE INDEX {index_name} ON {table} ({column})"))
            index_created = True
        fk_after = len(_rows(bind, "PRAGMA foreign_key_check"))
        report = _report(bind, table, prior=before_fingerprint, prior_columns=prior_columns,
                         applied=applied, already=already, index_created=index_created,
                         fk_before=fk_before, fk_after=fk_after)
        report.update({"rule_id": rule_id, "column": column,
                       "column_present": column in report["columns_after"]})
        if not report["column_present"]:
            raise SchemaUpgradeError(f"SCHEMA_UPGRADE_NOT_APPLIED:{rule_id}")
        if not report["rows_preserved"]:
            raise SchemaUpgradeError(
                f"SCHEMA_UPGRADE_LOST_ROWS:{rule_id}:{report['rows_before']}->"
                f"{report['rows_after']}")
        if not report["content_preserved"]:
            raise SchemaUpgradeError(
                f"SCHEMA_UPGRADE_CHANGED_ROWS:{rule_id}:the pre-existing columns of "
                f"{table} are not byte-for-byte what they were before the additive rule")
        if report["foreign_key_problems_after"] > report["foreign_key_problems_before"]:
            raise SchemaUpgradeError(
                f"SCHEMA_UPGRADE_FOREIGN_KEYS:{rule_id}:{fk_before}->{fk_after} violations "
                "were introduced by the additive change")
        per_rule.append(report)
    return {"status": "OK", "rules": len(per_rule),
            "applied": sum(1 for r in per_rule if r["applied"]),
            "already_present": sum(1 for r in per_rule if r["already_present"]),
            "detail": per_rule}


def verify(bind) -> dict[str, Any]:
    """Measure the head state without changing anything."""
    rules = []
    for rule_id, table, column, _type, index_name in UPGRADES:
        present = table in tables(bind)
        index_columns = []
        if index_name and index_name in indexes(bind, table):
            index_columns = [r[2] for r in _rows(bind, f"PRAGMA index_info({index_name})")]
        rules.append({"rule_id": rule_id, "table": table, "column": column,
                      "table_present": present,
                      "column_present": present and column in columns(bind, table),
                      "index_present": bool(index_name) and index_name in indexes(bind, table),
                      # the name alone would also be satisfied by an index over the wrong
                      # column, which is what "indexed" is supposed to mean here
                      "index_columns": index_columns,
                      "index_covers_column": index_columns == [column]})
    return {"rules": rules}


def revert(bind, *, rules: tuple = UPGRADES) -> dict[str, Any]:
    """Drop the added columns again (migration downgrade).

    ``DROP COLUMN`` needs SQLite 3.35+; if the running library is older the caller
    gets a named error instead of a silent no-op, because a downgrade that did not
    happen is worse than one that refused.
    """
    out = []
    for rule_id, table, column, _type, index_name in rules:
        if table not in tables(bind):
            # a downgrade against the wrong file must not report ALREADY_ABSENT and be read
            # as success: symmetry with apply, which refuses a missing table outright
            raise SchemaUpgradeError(
                f"SCHEMA_UPGRADE_TABLE_MISSING:{rule_id}:{table} does not exist; refusing to "
                "report a downgrade against a database that never had this table")
        if column not in columns(bind, table):
            out.append({"rule_id": rule_id, "column": column, "dropped": False,
                        "reason": "ALREADY_ABSENT"})
            continue
        remaining = [c for c in columns(bind, table) if c != column]
        before = fingerprint(bind, table, only=remaining)
        if index_name and index_name in indexes(bind, table):
            bind.execute(text(f"DROP INDEX {index_name}"))
        bind.execute(text(f"ALTER TABLE {table} DROP COLUMN {column}"))
        after = fingerprint(bind, table, only=remaining)
        out.append({"rule_id": rule_id, "column": column, "dropped": True,
                    "rows_before": before["rows"], "rows_after": after["rows"],
                    "content_preserved": before["row_digest"] == after["row_digest"],
                    "column_present": column in columns(bind, table)})
    return {"status": "REVERTED", "detail": out}
