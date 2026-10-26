"""PHASE L2.1 / RC1-STO-7: the library registry, reachable through the running product.

Before this router existed the registry could only be driven from Python, which made a
second library *implementable but unreachable*: the acquisition cross-library cases were
prod-unreachable (``RC1-STO-7``) because no product operation could register one.

These endpoints are a thin HTTP skin over ``hcis/storage/libraries.py`` -- deliberately
**not** a second implementation.  Every route calls the same registry the write resolver
uses, so a library registered here is the same row ``resolve_for_write`` reads; the
production probe proves that by registering through HTTP and then counting the derived
writes that land in it.

Operation map (the Owner's minimum set):

    list            GET    /api/libraries
    register        POST   /api/libraries/register
    discover        POST   /api/libraries/discover
    verify          POST   /api/libraries/{id}/verify
    update root     POST   /api/libraries/{id}/root
    attach          POST   /api/libraries/{id}/projects
    detach          DELETE /api/libraries/{id}/projects/{project_id}
    set status      POST   /api/libraries/{id}/status

Refusals keep the registry's own code (``LIBRARY_TYPE_INVALID``, ``LIBRARY_NOT_FOUND``,
``LIBRARY_MARKER_MISSING``, ``MULTIPLE_WRITABLE_PRIMARY`` …) in the response body, because
the point of this surface is that an operator can tell *which* rule stopped them.
"""
from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from hcis.api.deps import get_session
from hcis.storage.libraries import (LibraryError, LibraryRegistry, ROLES, STATUSES,
                                    current_project_id)

router = APIRouter(prefix="/api/libraries", tags=["libraries"])


class RegisterRequest(BaseModel):
    root: str
    name: str
    library_type: str = Field(pattern="^(PRIMARY|SOURCE|DERIVED|ARCHIVE)$")
    read_only: bool = False
    priority: int = 0


class DiscoverRequest(BaseModel):
    root: str


class RootRequest(BaseModel):
    new_root: str


class StatusRequest(BaseModel):
    status: str = Field(pattern="^(ONLINE|OFFLINE|READ_ONLY|UNAVAILABLE|DEGRADED)$")
    reason: str = ""


class BindRequest(BaseModel):
    role: str = Field(pattern="^(PRIMARY|SOURCE|DERIVED|ARCHIVE)$")
    project_id: Optional[str] = None
    is_default: bool = False


def _code(exc: LibraryError) -> tuple[str, str]:
    text = str(exc)
    code = text.split(":", 1)[0] if ":" in text else "LIBRARY_ERROR"
    return code, text


def _registry(session: Session) -> LibraryRegistry:
    return LibraryRegistry(session)


def _project_or_422(project_id: Optional[str]) -> str:
    chosen = project_id or current_project_id()
    if not chosen:
        raise HTTPException(422, detail={"code": "PROJECT_ID_REQUIRED",
                                         "reason": "no project is active and none was named; "
                                                   "bindings are always to one project"})
    return chosen


@router.get("")
def list_libraries(session: Session = Depends(get_session), project_id: Optional[str] = None):
    """Every registered library, plus how the current project is bound to them."""
    registry = _registry(session)
    chosen = project_id or current_project_id()
    bindings = registry.bindings(chosen) if chosen else {}
    return {"libraries": [lib.as_dict() for lib in registry.list()],
            "count": len(registry.list()),
            "project_id": chosen or None,
            "bindings": {role: [lib.as_dict() for lib in rows] for role, rows in bindings.items()},
            "allowed_roles": list(ROLES), "allowed_statuses": list(STATUSES)}


@router.post("/register")
def register(body: RegisterRequest, session: Session = Depends(get_session)):
    try:
        library = _registry(session).register(root=body.root, name=body.name,
                                              library_type=body.library_type,
                                              read_only=body.read_only,
                                              priority=body.priority)
    except LibraryError as exc:
        code, text = _code(exc)
        raise HTTPException(409, detail={"code": code, "reason": text}) from exc
    return {"status": "REGISTERED", "library": library.as_dict()}


@router.post("/discover")
def discover(body: DiscoverRequest, session: Session = Depends(get_session)):
    """Adopt a library that already carries its own marker (a disk from another machine)."""
    found = _registry(session).discover(body.root)
    if found is None:
        raise HTTPException(404, detail={"code": "LIBRARY_NOT_DISCOVERABLE",
                                         "reason": "no registered library, and the directory "
                                                   "carries no readable library marker"})
    return {"status": "DISCOVERED", "library": found.as_dict()}


@router.get("/{library_id}")
def library_detail(library_id: str, session: Session = Depends(get_session)):
    lib = _registry(session).get(library_id)
    if lib is None:
        raise HTTPException(404, detail={"code": "LIBRARY_NOT_FOUND", "library_id": library_id})
    return {"library": lib.as_dict(), "verification": _registry(session).verify(library_id)}


@router.post("/{library_id}/verify")
def verify(library_id: str, session: Session = Depends(get_session)):
    registry = _registry(session)
    if registry.get(library_id) is None:
        # the registry's own verify says "OK" for nothing-at-all (it iterates rows), so
        # existence has to be asked before the answer can mean anything
        raise HTTPException(404, detail={"code": "LIBRARY_NOT_FOUND", "library_id": library_id})
    result = registry.verify(library_id)
    # Flatten the three readings so a reader cannot accidentally use the registered
    # status as a measurement.  ``verification`` stays for older callers.
    return {"status": result.get("status", "OK"), "library_id": library_id,
            "registered_status": result.get("registered_status"),
            "live_availability": result.get("live_availability"),
            "content_availability": result.get("content_availability"),
            "verification": result}


@router.post("/{library_id}/root")
def update_root(library_id: str, body: RootRequest, session: Session = Depends(get_session)):
    """Re-point a library at its new location.  The identity is the row, not the path."""
    try:
        library = _registry(session).update_root(library_id, body.new_root)
    except LibraryError as exc:
        code, text = _code(exc)
        raise HTTPException(409, detail={"code": code, "reason": text}) from exc
    return {"status": "ROOT_UPDATED", "library": library.as_dict(),
            "note": "sources keep resolving: locations are stored as library_id + "
                    "relative_path, so the bytes are still reachable from here"}


@router.post("/{library_id}/projects")
def attach(library_id: str, body: BindRequest, session: Session = Depends(get_session)):
    project = _project_or_422(body.project_id)
    try:
        outcome = _registry(session).bind(project, library_id, body.role,
                                          is_default=body.is_default)
    except LibraryError as exc:
        code, text = _code(exc)
        raise HTTPException(409, detail={"code": code, "reason": text,
                                         "project_id": project}) from exc
    return {"status": "ATTACHED", "project_id": project, "library_id": library_id,
            "role": body.role, "binding": outcome}


@router.delete("/{library_id}/projects/{project_id}")
def detach(library_id: str, project_id: str, session: Session = Depends(get_session)):
    """Detach from one project.  The library row and its bytes are untouched."""
    try:
        outcome = _registry(session).unbind(project_id, library_id)
    except LibraryError as exc:
        code, text = _code(exc)
        if code == "BINDING_NOT_FOUND":
            raise HTTPException(404, detail={"code": code, "reason": text,
                                             "project_id": project_id,
                                             "library_id": library_id}) from exc
        raise HTTPException(409, detail={"code": code, "reason": text}) from exc
    return {"status": "DETACHED", "project_id": project_id, "library_id": library_id,
            "detached": outcome}


@router.post("/{library_id}/status")
def set_status(library_id: str, body: StatusRequest, session: Session = Depends(get_session)):
    try:
        outcome = _registry(session).set_status(library_id, body.status, reason=body.reason)
    except LibraryError as exc:
        code, text = _code(exc)
        raise HTTPException(409, detail={"code": code, "reason": text}) from exc
    lib = _registry(session).get(library_id)
    return {"status": "STATUS_SET", "library_id": library_id, "result": outcome,
            "library": lib.as_dict() if lib else None}
