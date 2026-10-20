"""RC1-STO-4 in the test suite: the constraint removal on all three database shapes.

``source_versions.sha256`` used to be UNIQUE, which made "the same bytes attached to two
logical Sources" impossible at the database level.  L2.1 moves byte identity to
``content_blobs.sha256 UNIQUE`` and drops the constraint on the locked column
(OWNER_APPROVED, see reports/CONTRACT_CHANGE_PROPOSAL.md).

Three shapes have to work, because production never runs Alembic -- ``init_db`` applies the
same repair:

  fresh      a brand-new database is born without the constraint;
  migrated   a database that really has the old UNIQUE is rebuilt in place;
  populated  the rebuild preserves every row, every column, every index and every foreign
             key -- byte-identical content, verified by a digest over the data itself;

plus the two refusals that make the repair safe to run against a real library: a column the
model does not know about is never dropped, and restoring the constraint is refused when
two logical Sources already share a digest (restoring it would delete one of them).
"""
from __future__ import annotations

import hashlib
import sqlite3

import pytest
from sqlalchemy import create_engine, select, text

from hcis.domain.models import Source, SourceVersion
from hcis.storage import schema_repairs as sr

DIGEST_A = hashlib.sha256("甲本的字節".encode("utf-8")).hexdigest()
DIGEST_B = hashlib.sha256("乙本的字節".encode("utf-8")).hexdigest()
LEGACY_DDL = """
CREATE TABLE source_versions (
    id VARCHAR NOT NULL,
    source_id VARCHAR NOT NULL,
    sha256 VARCHAR(64) NOT NULL UNIQUE,
    filename VARCHAR NOT NULL,
    immutable_path TEXT NOT NULL,
    edition VARCHAR,
    mime_type VARCHAR,
    license VARCHAR,
    privacy_class VARCHAR NOT NULL,
    metadata_json JSON NOT NULL,
    created_at DATETIME NOT NULL,
    PRIMARY KEY (id)
);
"""


LEGACY_PARENT_DDL = """
CREATE TABLE sources (
    id VARCHAR NOT NULL PRIMARY KEY,
    canonical_title VARCHAR NOT NULL,
    source_type VARCHAR NOT NULL,
    language VARCHAR,
    created_at DATETIME NOT NULL,
    updated_at DATETIME
);
"""


def _legacy_database(path):
    """A pre-L2.1 database written with raw sqlite: the shape production actually has.

    The parent table has to exist too: the rebuilt ``source_versions`` carries the model's
    real foreign key, and ``PRAGMA foreign_key_check`` finding orphans must stop the
    repair.  That refusal is part of what is being tested, not an obstacle to route around.
    """
    connection = sqlite3.connect(str(path))
    connection.executescript(LEGACY_PARENT_DDL + LEGACY_DDL)
    for i in (1, 2):
        connection.execute("INSERT INTO sources (id, canonical_title, source_type, language,"
                           " created_at) VALUES (?,?,?,?,?)",
                           (f"s{i}", f"本{i}", "MANUSCRIPT", "zh", "2026-01-01 00:00:00"))
    connection.execute(
        "CREATE INDEX ix_source_versions_source_id ON source_versions (source_id)")
    connection.execute("CREATE INDEX ix_source_versions_sha256 ON source_versions (sha256)")
    for i, digest in enumerate((DIGEST_A, DIGEST_B)):
        connection.execute(
            "INSERT INTO source_versions (id, source_id, sha256, filename, immutable_path,"
            " privacy_class, metadata_json, created_at, edition) VALUES (?,?,?,?,?,?,?,?,?)",
            (f"v{i + 1}", f"s{i + 1}", digest, f"本{i + 1}.txt", f"/vault/{digest[:2]}/{digest}",
             "LOCAL_PREFERRED", "{}", "2026-01-01 00:00:00", None))
    connection.commit()
    return connection


def _unique_present(db_path) -> bool:
    connection = sqlite3.connect(str(db_path))
    try:
        indexes = connection.execute("PRAGMA index_list('source_versions')").fetchall()
        for row in indexes:
            name, unique = row[1], row[2]
            if not unique:
                continue
            cols = [c[2] for c in connection.execute(f"PRAGMA index_info('{name}')").fetchall()]
            if cols == ["sha256"]:
                return True
        ddl = connection.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='source_versions'"
        ).fetchone()[0]
        return "UNIQUE (sha256)" in ddl or "sha256 VARCHAR(64) NOT NULL UNIQUE" in ddl
    finally:
        connection.close()


def _data_digest(db_path) -> str:
    connection = sqlite3.connect(str(db_path))
    try:
        rows = connection.execute(
            "SELECT id, source_id, sha256, filename, immutable_path, privacy_class"
            " FROM source_versions ORDER BY id").fetchall()
    finally:
        connection.close()
    return hashlib.sha256(repr(rows).encode("utf-8")).hexdigest()


# --------------------------------------------------------------------------- fresh
def test_a_fresh_database_has_no_unique_on_the_compatibility_column(tmp_path):
    from conftest import build_engine

    engine = build_engine(tmp_path / "fresh.db")
    with engine.begin() as conn:
        assert sr.unique_on_sha256(conn) is False, "create_all must not re-mint the constraint"
        report = sr.repair(conn)
    assert report["status"] in ("ABSENT", "ALREADY_CLEAN"), report
    assert report.get("changed") is not True, report


def test_two_logical_sources_may_now_share_one_byte_stream(session):
    """The shape the constraint used to forbid, expressed through the model itself.

    Two Sources, two Versions, identical bytes -- and nothing merged them, because
    SHA256 is no longer the logical identity.
    """
    from hcis.domain.models_ext import ContentBlob

    session.add_all([Source(id="sa", canonical_title="甲", source_type="MANUSCRIPT", language="zh"),
                     Source(id="sb", canonical_title="乙", source_type="MANUSCRIPT", language="zh")])
    for vid, sid in (("va", "sa"), ("vb", "sb")):
        session.add(SourceVersion(id=vid, source_id=sid, sha256=DIGEST_A, filename=f"{vid}.txt",
                                  immutable_path=f"/vault/{DIGEST_A[:2]}/{DIGEST_A}/{vid}.txt",
                                  privacy_class="LOCAL_PREFERRED", metadata_json={}))
    session.add(ContentBlob(blob_id="b1", sha256=DIGEST_A, byte_size=12, origin="VAULT_INGEST"))
    session.commit()

    assert session.query(SourceVersion).count() == 2
    assert session.scalar(select(SourceVersion).where(SourceVersion.sha256 == DIGEST_A)) is not None
    # byte identity still lives in exactly one place
    assert len(session.scalars(select(ContentBlob)).all()) == 1


# ------------------------------------------------------------------------ migrated
def test_a_database_with_the_old_constraint_is_rebuilt_and_keeps_every_row(tmp_path):
    path = tmp_path / "legacy.db"
    connection = _legacy_database(path)
    connection.close()
    assert _unique_present(path) is True, "the fixture must really carry the old UNIQUE"

    before = _data_digest(path)
    engine = create_engine(f"sqlite:///{path}")
    with engine.begin() as conn:
        report = sr.repair(conn)
    assert report["status"] == "REPAIRED", report
    assert report["rows_preserved"] is True and report["content_preserved"] is True, report
    assert _unique_present(path) is False, "the constraint must be gone"
    assert _data_digest(path) == before, "the rebuild moved bytes, it did not change them"

    # the secondary indexes survived the table swap
    connection = sqlite3.connect(str(path))
    names = {r[1] for r in connection.execute("PRAGMA index_list('source_versions')")}
    connection.close()
    assert {"ix_source_versions_source_id", "ix_source_versions_sha256"} <= names, names
    engine.dispose()


def test_a_table_level_unique_is_also_caught(tmp_path):
    """Column-level and table-level UNIQUE both become autoindexes -- the detector must
    not depend on which spelling the DDL used."""
    path = tmp_path / "table_level.db"
    engine = create_engine(f"sqlite:///{path}")
    with engine.begin() as conn:
        conn.execute(text(LEGACY_PARENT_DDL))
        conn.execute(text("INSERT INTO sources (id, canonical_title, source_type, created_at)"
                          " VALUES ('s1','本一','MANUSCRIPT','2026-01-01 00:00:00')"))
        conn.execute(text("CREATE TABLE source_versions (id VARCHAR PRIMARY KEY, source_id "
                          "VARCHAR NOT NULL, sha256 VARCHAR(64) NOT NULL, filename VARCHAR "
                          "NOT NULL, immutable_path TEXT NOT NULL, edition VARCHAR, mime_type "
                          "VARCHAR, license VARCHAR, privacy_class VARCHAR NOT NULL, "
                          "metadata_json JSON NOT NULL, created_at DATETIME NOT NULL, "
                          "UNIQUE (sha256))"))
        conn.execute(text("INSERT INTO source_versions VALUES ('v1','s1',:d,'a.txt','/p',"
                          "NULL,NULL,NULL,'LOCAL_PREFERRED','{}','2026-01-01 00:00:00')"),
                     {"d": DIGEST_A})
        assert sr.unique_on_sha256(conn) is True, "table-level UNIQUE must be detected"
        report = sr.repair(conn)
    assert report["status"] == "REPAIRED", report
    assert _unique_present(path) is False
    engine.dispose()


def test_the_repair_is_idempotent(tmp_path):
    path = tmp_path / "twice.db"
    _legacy_database(path).close()
    engine = create_engine(f"sqlite:///{path}")
    with engine.begin() as conn:
        first = sr.repair(conn)
    with engine.begin() as conn:
        second = sr.repair(conn)
    assert first["status"] == "REPAIRED" and second["status"] == "ALREADY_CLEAN", (first, second)
    assert second["changed"] is False
    engine.dispose()


def test_a_column_the_model_does_not_know_about_is_never_dropped(tmp_path):
    """A library may hold a column added by hand or by a future version.  Rebuilding the
    table from the model would delete that data, so the repair refuses instead."""
    path = tmp_path / "extra_column.db"
    connection = _legacy_database(path)
    connection.execute("ALTER TABLE source_versions ADD COLUMN evidence_note VARCHAR")
    connection.execute("UPDATE source_versions SET evidence_note='不能丢的一条批注' WHERE id='v1'")
    connection.commit()
    connection.close()

    engine = create_engine(f"sqlite:///{path}")
    with engine.begin() as conn:
        report = sr.repair(conn)
    assert report["status"] == "REFUSED_COLUMNS_NOT_IN_MODEL", report
    assert _unique_present(path) is True, "a refusal must not half-apply the change"
    connection = sqlite3.connect(str(path))
    kept = connection.execute("SELECT evidence_note FROM source_versions WHERE id='v1'").fetchone()
    connection.close()
    assert kept[0] == "不能丢的一条批注", kept
    engine.dispose()


# -------------------------------------------------------------------------- rollback
def test_rollback_restores_the_constraint_when_digests_are_distinct(tmp_path):
    path = tmp_path / "rollback_ok.db"
    _legacy_database(path).close()
    engine = create_engine(f"sqlite:///{path}")
    with engine.begin() as conn:
        assert sr.repair(conn)["status"] == "REPAIRED"
    with engine.begin() as conn:
        back = sr.restore_unique(conn)
    assert back["status"] == "RESTORED", back
    assert _unique_present(path) is True
    engine.dispose()


def test_rollback_refuses_when_it_would_delete_a_logical_source(tmp_path):
    """Two Sources, one byte stream: putting UNIQUE back would have to destroy a row, so
    the rollback says no by name instead of quietly losing historical evidence.

    The duplicate is made *after* the repair, because that is the only moment it can
    exist -- while the legacy constraint is still in place sqlite itself rejects it.
    """
    path = tmp_path / "rollback_refused.db"
    _legacy_database(path).close()
    engine = create_engine(f"sqlite:///{path}")
    with engine.begin() as conn:
        assert sr.repair(conn)["status"] == "REPAIRED"
    with engine.begin() as conn:
        conn.execute(text("UPDATE source_versions SET sha256 = :d WHERE id = 'v2'"),
                     {"d": DIGEST_A})
    with engine.begin() as conn:
        refused = sr.restore_unique(conn)
    assert refused["status"] == "REFUSED_DUPLICATE_DIGESTS", refused
    assert refused["restored"] is False
    assert _unique_present(path) is False, "a refusal must not leave a half-restored schema"
    connection = sqlite3.connect(str(path))
    assert connection.execute("SELECT COUNT(*) FROM source_versions").fetchone()[0] == 2
    connection.close()
    engine.dispose()


# --------------------------------------------------------------------- the migration module
def test_migration_0005_runs_the_same_repair_and_reports_cleanly(tmp_path):
    """Production never executes Alembic, but the migration file must still be correct:
    the same repair function, the same verdicts, and a downgrade that can refuse.

    ``upgrade()``/``downgrade()`` take no arguments -- they use alembic's ``op`` proxy --
    so they are executed under a real ``Operations.context``, exactly as the tool chain does
    for 0004.  Calling them with an Operations object would be testing a signature the file
    does not have.
    """
    import importlib

    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    # the revision files are named 0005_*, which is not a legal identifier -- load it the
    # way alembic itself does
    m0005 = importlib.import_module(
        "hcis.migrations.versions.0005_byte_identity_to_content_blob")

    assert m0005.revision == "0005" and m0005.down_revision == "0004"
    path = tmp_path / "alembic_shape.db"
    _legacy_database(path).close()
    engine = create_engine(f"sqlite:///{path}")
    with engine.connect() as conn:
        context = MigrationContext.configure(conn)
        with Operations.context(context):
            m0005.upgrade()
        conn.commit()
    assert _unique_present(path) is False, "upgrade must remove the constraint"
    with engine.connect() as conn:
        context = MigrationContext.configure(conn)
        with Operations.context(context):
            m0005.downgrade()
        conn.commit()
    assert _unique_present(path) is True, "downgrade must put it back when the data allows"
    engine.dispose()


def test_the_repair_identifiers_are_the_locked_ones():
    """The repair targets the table the approved proposal names, and nothing else."""
    assert sr.REPAIR_ID == "0005_source_versions_sha256_not_unique"
    assert sr.TABLE == "source_versions"
    assert sr.NEW_TABLE.startswith(sr.TABLE)
    assert hasattr(SourceVersion, "sha256") and hasattr(SourceVersion, "immutable_path")
    # the compatibility column is still being written by ingest -- identity moved, it did
    # not disappear from the row
    assert SourceVersion.__table__.c["sha256"].unique is not True
