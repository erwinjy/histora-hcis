"""L2.1 schema repair: byte identity moves to ``content_blobs.sha256``.

Owner-approved contract change RC1-STO-4.  ``source_versions.sha256`` stays a column
and keeps being written, but it is no longer the authoritative byte identity and no
longer carries a UNIQUE constraint -- identical bytes may belong to two different
documentary Sources.

Why a repair module instead of only a migration file: production does not run Alembic
(``init_db`` calls ``create_all``), and ``create_all`` never alters an existing table.
A constraint *removal* is therefore invisible to every installed database unless
something applies it at startup.  So the repair lives here and ``0005`` calls the
same function -- one implementation, two entry points, no second account of the truth.

Transaction ownership: the caller owns it.  ``init_db`` wraps us in ``engine.begin()``
and Alembic already runs a migration inside one, so we never issue BEGIN/COMMIT
ourselves -- a raw BEGIN inside an open transaction fails, and issuing ROLLBACK by hand
would be a second, contradicting notion of who commits.  Verification failure raises,
which rolls the caller's transaction back.

Safety of the rebuild: SQLite represents UNIQUE as an implicit autoindex that can only
disappear by rebuilding the table, and a rebuild is exactly how rows, foreign keys or
columns get quietly lost.  So the function fingerprints the whole table (row count plus
a row-order-independent digest) before and after, re-creates every explicit index from
its own stored DDL, runs ``PRAGMA foreign_key_check``, and refuses outright if the live
table has a column the model does not know about.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from sqlalchemy import text
from sqlalchemy.schema import CreateTable

REPAIR_ID = "0005_source_versions_sha256_not_unique"
TABLE = "source_versions"
NEW_TABLE = "source_versions__l21"


class SchemaRepairError(RuntimeError):
    """The repair ran but did not verify; the caller's transaction must not stand."""


def _execute(bind, sql: str) -> None:
    bind.execute(text(sql))


def _rows(bind, sql: str):
    return bind.execute(text(sql)).fetchall()


def _columns(bind) -> list[str]:
    return [r[1] for r in _rows(bind, f"PRAGMA table_info({TABLE})")]


def _table_sql(bind) -> str | None:
    row = _rows(bind, "SELECT sql FROM sqlite_master WHERE type='table' AND name='source_versions'")
    return row[0][0] if row else None


def unique_on_sha256(bind) -> bool:
    """Is the legacy byte-identity constraint still present on the live table?

    Two independent detections on purpose.  ``PRAGMA index_list`` rows are
    (seq, name, unique, origin, partial) -- reading the wrong offset once made a
    UNIQUE look absent, and a table-level ``UNIQUE (sha256)`` has no column-level
    keyword in the DDL to text-match against.
    """
    for row in _rows(bind, f"PRAGMA index_list({TABLE})"):
        name, unique, origin = row[1], int(row[2] or 0), str(row[3] or "")
        if not unique:
            continue
        if origin == "u" or str(name).lower().startswith("sqlite_autoindex"):
            cols = [r[2] for r in _rows(bind, f'PRAGMA index_info("{name}")')]
            if cols == ["sha256"]:
                return True
    ddl = _table_sql(bind) or ""
    return bool(re.search(r"unique\s*\(\s*\"?sha256\"?\s*\)", ddl, re.I))


def _fingerprint(bind) -> dict[str, Any]:
    cols = _columns(bind)
    if not cols:
        return {"columns": [], "rows": 0, "row_digest": "NO_TABLE"}
    order = ", ".join(f'"{c}"' for c in cols)
    rows = _rows(bind, f"SELECT {order} FROM {TABLE} ORDER BY id")
    h = hashlib.sha256()
    for r in rows:
        h.update(json.dumps([None if v is None else str(v) for v in r],
                            ensure_ascii=False).encode("utf-8"))
        h.update(b"\x1f\n")
    return {"columns": cols, "rows": len(rows), "row_digest": h.hexdigest()}


def _model_columns() -> list[str]:
    from hcis.domain.models import SourceVersion

    return [c.name for c in SourceVersion.__table__.columns]


def _replacement_ddl() -> str:
    """The repaired CREATE TABLE, generated from the model rather than by editing the
    old DDL text -- string surgery is how a constraint shape one did not think of gets
    silently missed."""
    from sqlalchemy.dialects.sqlite import dialect as sqlite_dialect

    table = __import__("hcis.domain.models", fromlist=["SourceVersion"]).SourceVersion.__table__
    ddl = str(CreateTable(table).compile(dialect=sqlite_dialect()))
    return ddl.replace(f"CREATE TABLE {table.name}", f"CREATE TABLE {NEW_TABLE}", 1)


def _rebuild_into(bind, *, create_sql: str, verify_unique: bool) -> dict[str, Any]:
    """Shared body for repair and rollback: rebuild, copy, swap, restore indexes,
    then verify or raise (the caller's transaction rolls back)."""
    live = _columns(bind)
    before = _fingerprint(bind)
    index_ddl = [r[0] for r in _rows(
        bind, "SELECT sql FROM sqlite_master WHERE type='index' AND tbl_name='source_versions' "
              "AND sql IS NOT NULL")]
    cols = ", ".join(f'"{c}"' for c in live)
    _execute(bind, "PRAGMA foreign_keys=OFF")
    _execute(bind, create_sql)
    _execute(bind, f"INSERT INTO {NEW_TABLE} ({cols}) SELECT {cols} FROM {TABLE}")
    _execute(bind, f"DROP TABLE {TABLE}")
    _execute(bind, f"ALTER TABLE {NEW_TABLE} RENAME TO {TABLE}")
    for statement in index_ddl:
        # the table drop took the explicit indexes with it; replay each stored
        # statement verbatim rather than reconstructing it
        _execute(bind, statement)
    after = _fingerprint(bind)
    fk_problems = _rows(bind, "PRAGMA foreign_key_check")
    unique_now = unique_on_sha256(bind)
    _execute(bind, "PRAGMA foreign_keys=ON")
    problems = []
    if after["rows"] != before["rows"]:
        problems.append(f"row count {before['rows']} -> {after['rows']}")
    if after["row_digest"] != before["row_digest"]:
        problems.append("content digest changed")
    if fk_problems:
        problems.append(f"{len(fk_problems)} foreign key problems")
    if unique_now != verify_unique:
        problems.append(f"UNIQUE present={unique_now}, wanted {verify_unique}")
    if problems:
        raise SchemaRepairError(f"{REPAIR_ID}: rebuild rejected -- {'; '.join(problems)}")
    return {"before": before, "after": after, "indexes_restored": len(index_ddl),
            "unique_present": unique_now, "foreign_key_problems": 0}


def repair(bind) -> dict[str, Any]:
    """Drop the legacy UNIQUE on source_versions.sha256.  Idempotent."""
    if not _columns(bind):
        return {"repair": REPAIR_ID, "status": "ABSENT", "reason": "no source_versions table",
                "changed": False}
    if not unique_on_sha256(bind):
        return {"repair": REPAIR_ID, "status": "ALREADY_CLEAN", "changed": False,
                "fingerprint": _fingerprint(bind)}
    missing = sorted(set(_columns(bind)) - set(_model_columns()))
    if missing:
        # rebuilding from the model would drop a live column: that is data loss
        # dressed up as a migration, so refuse and name the column
        return {"repair": REPAIR_ID, "status": "REFUSED_COLUMNS_NOT_IN_MODEL",
                "changed": False, "columns": missing}
    result = _rebuild_into(bind, create_sql=_replacement_ddl(), verify_unique=False)
    return {"repair": REPAIR_ID, "status": "REPAIRED", "changed": True,
            "rows_preserved": True, "content_preserved": True, **result}


def _rollback_ddl(bind) -> str:
    rows = _rows(bind, f"PRAGMA table_info({TABLE})")
    parts = []
    for _cid, name, type_, notnull, dflt, pk in rows:
        spec = f'"{name}" {type_ or "TEXT"}'
        spec += " NOT NULL" if (pk or notnull) else ""
        if dflt is not None:
            spec += f" DEFAULT {dflt}"
        parts.append(f"\t{spec}")
    pk_cols = [r[1] for r in rows if r[5]]
    if pk_cols:
        parts.append("\tPRIMARY KEY (%s)" % ", ".join(f'"{c}"' for c in pk_cols))
    parts.append("\tUNIQUE (sha256)")
    return f"CREATE TABLE {NEW_TABLE} (\n" + ",\n".join(parts) + "\n)"


def restore_unique(bind) -> dict[str, Any]:
    """Rollback path: put the legacy byte-identity UNIQUE back.

    Refused when real multi-source data now shares a digest -- deleting a Source to
    fit an obsolete constraint is not a rollback.  The refusal is the evidence.
    """
    if not _columns(bind):
        return {"repair": REPAIR_ID, "status": "ABSENT", "restored": False}
    if unique_on_sha256(bind):
        return {"repair": REPAIR_ID, "status": "ALREADY_UNIQUE", "restored": False}
    duplicates = _rows(bind, f"SELECT sha256, COUNT(*) c FROM {TABLE} GROUP BY sha256 HAVING c > 1")
    if duplicates:
        return {"repair": REPAIR_ID, "status": "REFUSED_DUPLICATE_DIGESTS", "restored": False,
                "duplicated_digests": [{"sha256": d[0][:16] + "…", "rows": d[1]} for d in duplicates],
                "reason": "two logical Sources share a digest; restoring the old UNIQUE would "
                          "delete one of them"}
    result = _rebuild_into(bind, create_sql=_rollback_ddl(bind), verify_unique=True)
    return {"repair": REPAIR_ID, "status": "RESTORED", "restored": True, **result}


def summarize(report: dict[str, Any]) -> str:
    return f"{report['repair']}:{report['status']}"
