"""Database access bound to the resolved workspace.

The engine is created lazily from the storage runtime rather than at import
time, because first-run workspace selection and STORAGE_UNAVAILABLE have to be
decided before any file is opened. Opening a *new empty* database while the real
workspace is unreachable is the failure mode this module exists to prevent.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import URL, Engine
from sqlalchemy.orm import Session, sessionmaker

from hcis.domain.models import Base as LockedBase
from hcis.domain import models_ext  # noqa: F401  (registers additive tables on Base)
from hcis.storage.runtime import StorageUnavailableError, get_runtime
from hcis.storage.workspace import is_network_path

from .settings import settings

_engine: Engine | None = None
_engine_key: str | None = None
_session_factory: sessionmaker | None = None

LOCKED_TABLES = {"sources", "source_versions", "source_locations", "claims", "fact_candidates",
                 "evidence", "source_relations", "textual_variants", "observations",
                 "provider_profiles", "model_profiles", "research_questions", "hypotheses",
                 "golden_cases", "research_runs"}


def _database_path() -> Path:
    res = get_runtime().require()
    return Path(res.paths.database)


def _build_engine(url_or_path: str | Path) -> Engine:
    path = Path(url_or_path)
    if str(path).endswith(".db") or str(path).endswith(".sqlite"):
        url = URL.create("sqlite", database=str(path))
        kwargs = {"connect_args": {"check_same_thread": False, "timeout": 30}, "future": True}
    else:
        url = str(url_or_path)
        kwargs = {"future": True}
    engine = create_engine(url, **kwargs)
    network = is_network_path(str(path))

    @event.listens_for(engine, "connect")
    def _configure(dbapi_conn, _record):  # pragma: no cover - driver hook
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA busy_timeout=30000")
        if network:
            # WAL over SMB/UNC is unsafe; the spec says warn and disable.
            cur.execute("PRAGMA journal_mode=DELETE")
            cur.execute("PRAGMA synchronous=FULL")
        else:
            cur.execute("PRAGMA journal_mode=WAL")
            cur.execute("PRAGMA synchronous=NORMAL")
        cur.execute("PRAGMA recursive_triggers=ON")
        cur.close()

    return engine


def get_engine() -> Engine:
    """Return the engine for the currently resolved workspace, rebuilding it if
    the workspace moved underneath us."""
    global _engine, _engine_key, _session_factory
    path = _database_path()
    key = str(path.resolve())
    if _engine is None or _engine_key != key:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        _engine = _build_engine(path)
        _engine_key = key
        _session_factory = sessionmaker(bind=_engine, autoflush=False, expire_on_commit=False)
    return _engine


def new_session() -> Session:
    return get_session_factory()()


def get_session_factory() -> sessionmaker:
    get_engine()
    assert _session_factory is not None
    return _session_factory


class _SessionLocalProxy:
    """Keeps the ``SessionLocal()`` call shape used across the app while the
    underlying engine stays workspace-bound."""

    def __call__(self) -> Session:
        return new_session()

    def __getattr__(self, name):
        return getattr(get_session_factory(), name)


SessionLocal = _SessionLocalProxy()


@contextmanager
def session_scope():
    session = new_session()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def dispose_for_relocation() -> None:
    """Close every pooled connection so a relocation cannot race a live
    transaction."""
    global _engine, _engine_key, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine, _engine_key, _session_factory = None, None, None


def stamp_identity(session: Session, workspace_id: str, schema_version: str, app_version: str) -> None:
    from hcis.domain.models_ext import HcisMeta
    values = {"workspace_id": workspace_id, "schema_version": schema_version,
              "app_version": app_version, "framework_version": "1.0+addendum-1.1",
              "locked_schema_revision": "0001", "extension_schema_revision": "0002"}
    for key, value in values.items():
        row = session.get(HcisMeta, key)
        if row is None:
            session.add(HcisMeta(key=key, value=value))
        elif key == "workspace_id" and row.value != value:
            raise StorageUnavailableError(
                f"DB_WORKSPACE_ID_MISMATCH:db={row.value} config={value}",
                {"db_workspace_id": row.value, "config_workspace_id": value})
        else:
            row.value = value
    session.commit()


def read_meta(session: Session) -> dict:
    from hcis.domain.models_ext import HcisMeta
    return {r.key: r.value for r in session.query(HcisMeta).all()}


def init_db() -> dict:
    """Create the locked tables, the additive extension tables and the derived
    indexes, then verify workspace identity three ways (config, marker, DB
    metadata) as docs/03 requires."""
    res = get_runtime().require()
    engine = get_engine()
    LockedBase.metadata.create_all(engine)
    from hcis.derived.fts import ensure_fts
    ensure_fts(engine)
    with session_scope() as session:
        stamp_identity(session, res.workspace_id or "", res.marker.get("schema_version", settings.schema_version),
                       settings.app_version)
        existing = read_meta(session)
        tables = {r[0] for r in session.execute(text(
            "SELECT name FROM sqlite_master WHERE type='table'")).all()}
    missing = sorted(LOCKED_TABLES - tables)
    if missing:
        raise RuntimeError(f"INIT_DB_LOCKED_TABLES_MISSING:{missing}")
    from hcis.storage.workspace import LocalWorkspaceManager
    stamp = LocalWorkspaceManager(res.paths.root).mark_database_created(settings.schema_version)
    # PHASE L1: with the database open, the workspace root becomes a PRIMARY
    # library carrying its own marker, and the derived-root cache is filled for
    # this exact root.  A failure here is reported in the payload and never
    # papered over -- the adapters then refuse to write derived artefacts rather
    # than guessing a location.
    with session_scope() as session:
        from hcis.storage.libraries import ensure_primary

        library, library_error = ensure_primary(session, res.paths.root,
                                                project_id=res.workspace_id or "")
    registry = ({"status": "FAILED", "error": library_error} if library_error
                else {"status": "OK", "library_id": library.library_id})
    # PHASE L2.1 (RC1-STO-4, owner-approved contract change): byte identity now lives
    # on content_blobs.sha256.  create_all never alters an existing table, and this
    # deployment does not run Alembic, so a constraint *removal* has to be applied
    # here or every already-installed database keeps enforcing the old authority.
    # Same function the 0005 migration calls -- one implementation, two entry points.
    from hcis.storage import schema_repairs, schema_upgrades

    with get_engine().begin() as conn:      # neither repair nor upgrade owns the transaction
        repair_report = schema_repairs.repair(conn)
        # PHASE L3.1: create_all never alters an existing table, so an additive
        # *column* needs the same startup treatment a constraint removal needed
        # 0005.  Same function migration 0006 calls -- one rule, two entry points.
        upgrade_report = schema_upgrades.apply(conn)
    get_runtime().resolve(force=True)
    return {"status": "READY", "workspace_id": res.workspace_id, "table_count": len(tables),
            "meta": existing, "database": str(_database_path()), "database_stamp": stamp,
            "library_registry": registry, "schema_repairs": [repair_report],
            "schema_upgrades": upgrade_report}


def health() -> dict:
    try:
        res = get_runtime().resolve()
    except StorageUnavailableError as exc:
        return {"status": exc.detail["state"], "reason": str(exc)}
    if not res.ready:
        return {"status": res.state, "problems": res.problems,
                "allowed_actions": ["RETRY", "LOCATE_EXISTING_WORKSPACE", "CHOOSE_NEW_LOCATION",
                                    "RESTORE_BACKUP"]}
    try:
        with session_scope() as session:
            integrity = session.execute(text("PRAGMA integrity_check")).scalar()
            counts = {t: session.execute(text(f"SELECT COUNT(*) FROM {t}")).scalar()
                      for t in ("sources", "source_versions", "claims", "observations")}
        return {"status": "READY", "integrity": integrity, "counts": counts,
                "workspace_id": res.workspace_id, "warnings": res.warnings}
    except sqlite3.Error as exc:
        return {"status": "DATABASE_ERROR", "reason": str(exc)}


def create_engine_from_settings():
    """Backwards-compatible entry point for the bootstrap smoke check."""
    return get_engine()
