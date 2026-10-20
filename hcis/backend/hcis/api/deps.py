"""Shared FastAPI dependencies.

Routes must not each invent their own session handling: one dependency, bound to
the resolved workspace, that surfaces STORAGE_UNAVAILABLE as an explicit 503
rather than letting the app silently open an empty database.
"""
from __future__ import annotations

from typing import Iterator

from fastapi import HTTPException, Request
from sqlalchemy.orm import Session

from hcis.core.db import new_session
from hcis.storage.runtime import StorageUnavailableError, get_runtime


def get_session() -> Iterator[Session]:
    session = new_session()
    try:
        yield session
    except StorageUnavailableError as exc:
        session.rollback()
        raise HTTPException(503, detail={"code": "STORAGE_UNAVAILABLE", **exc.detail}) from exc
    finally:
        session.close()


def storage_status() -> dict:
    return get_runtime().status()


def require_storage() -> None:
    try:
        get_runtime().require()
    except StorageUnavailableError as exc:
        raise HTTPException(503, detail={"code": "STORAGE_UNAVAILABLE", **exc.detail}) from exc


def request_workspace_id(request: Request) -> str | None:
    res = get_runtime().resolve()
    return res.workspace_id
