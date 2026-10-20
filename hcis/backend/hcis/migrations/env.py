"""Alembic environment bound to the resolved workspace.

Migrations must run against *the user's* database, which is only knowable after
the storage runtime resolves it, so the URL is taken from the runtime rather
than from a static alembic.ini value.
"""
from __future__ import annotations

import os
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import create_engine, pool

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from hcis.domain.models import Base  # locked tables only
from hcis.core.db import _build_engine

config = context.config
if config.config_file_name is not None:
    try:
        fileConfig(config.config_file_name, disable_existing_loggers=False)
    except Exception:
        pass

target_metadata = Base.metadata


def _url() -> str:
    explicit = os.environ.get("HCIS_MIGRATION_DATABASE")
    if explicit:
        return explicit
    from hcis.storage.runtime import get_runtime
    res = get_runtime().require()
    return "sqlite:///" + str(Path(res.paths.database)).replace("\\", "/")


def run_migrations_offline() -> None:
    context.configure(url=_url(), target_metadata=target_metadata, literal_binds=True,
                      dialect_opts={"paramstyle": "named"})
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    from alembic.runtime.plugins import manager
    db_url = _url()
    if db_url.startswith("sqlite:///"):
        engine = _build_engine(Path(db_url.replace("sqlite:///", "")))
    else:
        engine = create_engine(db_url, poolclass=pool.NullPool)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata,
                          render_as_batch=True, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
