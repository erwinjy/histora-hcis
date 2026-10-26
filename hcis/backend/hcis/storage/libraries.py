"""PHASE L1: the multi-library registry.

A Library is an **identity**, not a path.  ``library_id`` is the primary key; the
root is an attribute that may be re-pointed when a volume is remapped or a
directory is moved, and doing so must never mint a second logical library.  Each
root carries ``.histora-library.json`` so a rescan can recover the identity from
disk instead of trusting the drive letter.

This module deliberately does NOT touch the Level-A frozen ``WorkspacePaths``
(seven string fields) or ``WorkspaceManager`` protocol.  Instead it adds a sibling
concept the contract cannot express -- role, writability, availability, priority
and project binding -- and the write-side resolvers (adapters, acquisition) ask
this registry where they may write.

Fail-closed is the point: an unresolved target raises
``LIBRARY_TARGET_UNRESOLVED`` rather than falling back to the user's home,
``%APPDATA%``, the application directory or the system drive.
"""
from __future__ import annotations

import os
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import select

LIBRARY_MARKER = ".histora-library.json"
MARKER_SCHEMA_VERSION = "0001"
ROLES = ("PRIMARY", "SOURCE", "DERIVED", "ARCHIVE")
STATUSES = ("ONLINE", "OFFLINE", "READ_ONLY", "UNAVAILABLE", "DEGRADED")
WRITABLE_STATUSES = ("ONLINE", "DEGRADED")

#: The project whose bindings the ambient resolvers should consult.  Set by the
#: storage runtime once a workspace is resolved; empty means "no project context",
#: which makes the derived tiers collapse to the PRIMARY/legacy path or refuse.
ACTIVE_PROJECT = ""


class LibraryError(RuntimeError):
    """Named storage refusals.

    The message always starts with the code (``LIBRARY_TARGET_UNRESOLVED`` /
    ``MULTIPLE_WRITABLE_PRIMARY`` / ``LIBRARY_READ_ONLY`` / ``LIBRARY_OFFLINE`` /
    ``LIBRARY_TYPE_INVALID`` / ``IDENTITY_MISMATCH`` …) so a caller can branch on
    it and a log reader can see *why* nothing was written.
    """


@dataclass(frozen=True)
class Library:
    library_id: str
    name: str
    root_path: str
    library_type: str
    read_only: bool = False
    priority: int = 0
    status: str = "ONLINE"
    availability_reason: str | None = None
    marker_schema_version: str = MARKER_SCHEMA_VERSION
    created_at: datetime | None = None
    last_verified_at: datetime | None = None

    def as_dict(self) -> dict[str, Any]:
        return {"library_id": self.library_id, "name": self.name,
                "root_path": self.root_path, "library_type": self.library_type,
                "read_only": self.read_only, "priority": self.priority,
                "status": self.status, "availability_reason": self.availability_reason,
                "marker_schema_version": self.marker_schema_version,
                "created_at": self.created_at.isoformat() if self.created_at else None,
                "last_verified_at": (self.last_verified_at.isoformat()
                                     if self.last_verified_at else None)}


def current_project_id() -> str:
    return ACTIVE_PROJECT or os.environ.get("HCIS_PROJECT_ID", "") or ""


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _fingerprint(root: Path) -> str:
    """Path-independent volume identity, reusing the workspace primitive.

    Deliberately imported rather than re-implemented: two fingerprint formulas
    would eventually disagree about whether a drive-letter change was a move.
    """
    try:
        from hcis.storage.workspace import volume_fingerprint
        return str(volume_fingerprint(root))
    except Exception:
        return "unavailable"


def _to_path(value: Any) -> Path:
    return Path(str(value)).expanduser()


def _is_path_like(value: Any) -> bool:
    """Does this value look like a location rather than a name?

    ``resolve_for_write`` accepts either, and the difference decides which failure is
    honest: an unregistered ``library_id`` must be reported as an unknown destination
    (the caller named something the registry does not know), while a path is a location
    the caller chose directly.  Treating a typo'd id as a path would quietly create a
    directory named after the typo.
    """
    if isinstance(value, Path):
        return True
    text = str(value)
    return ("/" in text or "\\" in text or text.startswith(".")
            or (len(text) > 1 and text[1] == ":"))


class LibraryRegistry:
    """DB-backed registry + the marker file that makes a root self-identifying."""

    def __init__(self, session) -> None:
        self.db = session

    # ------------------------------------------------------------- persistence
    def _rows(self, library_type: str | None = None):
        from hcis.domain.models_ext import Library as Row

        query = self.db.query(Row)
        if library_type:
            query = query.filter(Row.library_type == library_type)
        return query.order_by(Row.priority.desc(), Row.name)

    @staticmethod
    def _to_lib(row) -> Library:
        return Library(library_id=row.library_id, name=row.name,
                       root_path=row.root_path, library_type=row.library_type,
                       read_only=bool(row.read_only), priority=int(row.priority or 0),
                       status=row.status or "ONLINE",
                       availability_reason=row.availability_reason,
                       marker_schema_version=row.marker_schema_version or MARKER_SCHEMA_VERSION,
                       created_at=row.created_at, last_verified_at=row.last_verified_at)

    # ------------------------------------------------------------- lifecycle
    def register(self, *, root: Any, name: str, library_type: str,
                 read_only: bool = False, priority: int = 0) -> Library:
        library_type = str(library_type).upper()
        if library_type not in ROLES:
            raise LibraryError(f"LIBRARY_TYPE_INVALID:{library_type}:allowed={ROLES}")
        if not str(name).strip():
            raise LibraryError("LIBRARY_NAME_REQUIRED")
        path = _to_path(root).resolve()
        existing = self.discover(path)
        if existing is not None:
            if existing.library_type != library_type:
                raise LibraryError(f"LIBRARY_TYPE_CONFLICT:{existing.library_id}:"
                                   f"{existing.library_type}!={library_type}")
            return existing

        path.mkdir(parents=True, exist_ok=True)
        marker = path / LIBRARY_MARKER
        library_id = f"lib-{uuid.uuid4()}"
        payload = {"library_id": library_id, "name": name, "library_type": library_type,
                   "schema_version": MARKER_SCHEMA_VERSION, "created_at": _now().isoformat(),
                   "read_only": bool(read_only)}
        marker.write_text(__import__("json").dumps(payload, ensure_ascii=False, indent=2),
                          encoding="utf-8")
        from hcis.domain.models_ext import Library as Row

        row = Row(library_id=library_id, name=name, root_path=str(path),
                  library_type=library_type, read_only=bool(read_only),
                  priority=int(priority), status="READ_ONLY" if read_only else "ONLINE",
                  marker_schema_version=MARKER_SCHEMA_VERSION,
                  volume_fingerprint=_fingerprint(path), created_at=_now(),
                  last_verified_at=_now())
        self.db.add(row)
        self.db.commit()
        return self._to_lib(row)

    def discover(self, root: Any) -> Library | None:
        """Read a root's marker and resolve it to the registered library."""
        import json

        path = _to_path(root)
        marker = path / LIBRARY_MARKER
        if not marker.is_file():
            return None
        try:
            payload = json.loads(marker.read_text(encoding="utf-8"))
        except Exception as exc:                        # unreadable marker != no library
            raise LibraryError(f"LIBRARY_MARKER_UNREADABLE:{marker}:{exc}") from exc
        library_id = payload.get("library_id")
        if not library_id:
            raise LibraryError(f"LIBRARY_MARKER_INCOMPLETE:{marker}:library_id missing")
        row = self.get_row(library_id)
        if row is None:
            return None
        return self._to_lib(row)

    def get_row(self, library_id: str):
        from hcis.domain.models_ext import Library as Row

        return self.db.get(Row, library_id)

    def get(self, library_id: str) -> Library | None:
        row = self.get_row(library_id)
        return self._to_lib(row) if row else None

    def list(self, role: str | None = None) -> list[Library]:
        return [self._to_lib(r) for r in self._rows(role)]

    def update_root(self, library_id: str, new_root: Any) -> Library:
        """Re-point a library's root.  The identity is preserved by construction."""
        row = self.get_row(library_id)
        if row is None:
            raise LibraryError(f"LIBRARY_NOT_FOUND:{library_id}")
        path = _to_path(new_root)
        marker = path / LIBRARY_MARKER
        if not marker.is_file():
            raise LibraryError(f"LIBRARY_MARKER_MISSING:{path}:a moved root must carry "
                               f"{LIBRARY_MARKER} before it can be re-bound")
        row.root_path = str(path.resolve() if path.exists() else path)
        row.volume_fingerprint = _fingerprint(path)
        row.last_verified_at = _now()
        self.db.commit()
        return self._to_lib(row)

    def set_status(self, library_id: str, status: str, *, reason: str = "") -> dict:
        status = str(status).upper()
        if status not in STATUSES:
            raise LibraryError(f"LIBRARY_STATUS_INVALID:{status}:allowed={STATUSES}")
        row = self.get_row(library_id)
        if row is None:
            raise LibraryError(f"LIBRARY_NOT_FOUND:{library_id}")
        row.status = status
        row.availability_reason = reason or None
        self.db.commit()
        return {"library_id": library_id, "status": status, "reason": reason}

    # -------------------------------------------------------------- binding
    def bind(self, project_id: str, library_id: str, role: str,
             is_default: bool = False) -> dict:
        from hcis.domain.models_ext import ProjectLibraryBinding as Binding

        role = str(role).upper()
        if role not in ROLES:
            raise LibraryError(f"LIBRARY_ROLE_INVALID:{role}:allowed={ROLES}")
        row = self.get_row(library_id)
        if row is None:
            raise LibraryError(f"LIBRARY_NOT_FOUND:{library_id}")
        if role == "PRIMARY" and not self.get_row(library_id):   # guard reads clearly
            raise LibraryError(f"LIBRARY_NOT_FOUND:{library_id}")
        if role == "PRIMARY":
            writable_primary = self._writable_primary(project_id)
            if writable_primary is not None and writable_primary.library_id != library_id:
                raise LibraryError(f"MULTIPLE_WRITABLE_PRIMARY:{project_id}:already bound"
                                   f" to {writable_primary.library_id}; detach it first")
        existing = self.db.get(Binding, (project_id, library_id))
        if existing is None:
            self.db.add(Binding(project_id=project_id, library_id=library_id, role=role,
                                is_default=bool(is_default), bound_at=_now()))
        else:
            existing.role = role
            existing.is_default = bool(is_default)
            existing.bound_at = _now()
        self.db.commit()
        return {"status": "BOUND", "project_id": project_id, "library_id": library_id,
                "role": role, "read_only": bool(row.read_only)}

    def unbind(self, project_id: str, library_id: str) -> dict:
        from hcis.domain.models_ext import ProjectLibraryBinding as Binding

        binding = self.db.get(Binding, (project_id, library_id))
        if binding is None:
            raise LibraryError(f"BINDING_NOT_FOUND:{project_id}:{library_id}")
        self.db.delete(binding)
        self.db.commit()
        return {"status": "UNBOUND", "project_id": project_id, "library_id": library_id}

    def bindings(self, project_id: str) -> dict[str, list[Library]]:
        from hcis.domain.models_ext import ProjectLibraryBinding as Binding

        out: dict[str, list[Library]] = {role: [] for role in ROLES}
        for binding in self.db.query(Binding).filter(Binding.project_id == project_id):
            row = self.get_row(binding.library_id)
            if row is None:
                continue
            lib = self._to_lib(row)
            out.setdefault(binding.role, []).append(lib)
        return out

    def _bound(self, project_id: str, role: str) -> list[Library]:
        libs = self.bindings(project_id).get(role) or []
        return sorted(libs, key=lambda l: (-l.priority, l.name))

    def _writable_primary(self, project_id: str) -> Library | None:
        for lib in self._bound(project_id, "PRIMARY"):
            if not lib.read_only:
                return lib
        return None

    # ------------------------------------------------------- write resolution
    def resolve_for_write(self, project_id: str, *, kind: str, adapter: str | None = None,
                          explicit: Any = None, subdir: str | None = None,
                          permitted_roles: tuple | None = None,
                          create: bool = True) -> Path:
        """explicit > project library of ``kind`` > PRIMARY/<kind> > FAIL CLOSED.

        A read-only library of the right role is a *refusal*, not a skip: silently
        sliding past a library the operator marked read-only is exactly the
        "redirect to another disk" behaviour the decision forbids.  An offline or
        unavailable one is skipped -- it is not there to be respected -- and if
        nothing else resolves, the caller gets a named error and no bytes land
        anywhere.

        PHASE L3.2: ``explicit`` may now name a **library identity** as well as a
        path, because the acquisition destination is ``libraries.library_id`` and an
        identity must survive the destination being remounted on another drive.  An
        identity named here is honoured or refused -- it is never skipped in favour of
        the project default, and never substituted -- which is why every branch of
        :meth:`_writable_library_root` raises.  ``permitted_roles`` lets a caller state
        what kind of library may receive what it is about to write (an acquisition of
        originals admits PRIMARY/SOURCE/ARCHIVE, not DERIVED); ``subdir`` names the
        namespace inside the resolved root instead of the ``kind`` default.  The
        path-shaped branch is unchanged: it predates this phase and its callers pass a
        resolved directory, not a destination choice.
        """
        if explicit is not None:
            named = None if isinstance(explicit, Path) else self.get(str(explicit))
            if named is None and not _is_path_like(explicit):
                raise LibraryError(f"LIBRARY_NOT_FOUND:{explicit}:an explicit destination is "
                                   "either a registered library_id or a path, and this is "
                                   "neither -- a bare word is not a location")
            if named is not None:
                return self._writable_library_root(named, kind=kind, subdir=subdir,
                                                  permitted_roles=permitted_roles,
                                                  create=create)
        if explicit:
            return _to_path(explicit)
        kind = str(kind).upper()
        if kind not in ROLES:
            raise LibraryError(f"LIBRARY_ROLE_INVALID:{kind}:allowed={ROLES}")

        candidates: list[str] = []
        for lib in self._bound(project_id or current_project_id(), kind):
            candidates.append(f"{lib.library_id}:{lib.status}")
            if lib.read_only or lib.status == "READ_ONLY":
                raise LibraryError(f"LIBRARY_READ_ONLY:{lib.library_id}:{kind} library is "
                                   f"mounted read-only; refusing to write derived artefacts")
            if lib.status not in WRITABLE_STATUSES:
                continue
            root = _to_path(lib.root_path)
            if not root.exists():
                raise LibraryError(f"LIBRARY_UNAVAILABLE:{lib.library_id}:root missing "
                                   f"({root}); status={lib.status}")
            target = root / (subdir or (f"adapters/{adapter}" if adapter else kind.lower()))
            target.mkdir(parents=True, exist_ok=True)
            if kind == "DERIVED":
                set_derived_root(str(_to_path(lib.root_path)), str(root))
            return target

        primary = self._writable_primary(project_id or current_project_id())
        if primary is not None:
            root = _to_path(primary.root_path)
            base = root / "derived"
            target = base / (subdir or (f"adapters/{adapter}" if adapter else kind.lower()))
            target.mkdir(parents=True, exist_ok=True)
            if kind == "DERIVED":
                set_derived_root(str(root), str(base))
            return target

        raise LibraryError("LIBRARY_TARGET_UNRESOLVED:"
                           f"kind={kind}:adapter={adapter or '-'}:"
                           f"project={project_id or current_project_id() or '-'}:"
                           f"candidates=[{';'.join(candidates)}]:no writable {kind} "
                           "library and no writable PRIMARY; refusing to fall back to "
                           "the user's home, %APPDATA%, the application directory or "
                           "the system drive")

    def _writable_library_root(self, library: "Library", *, kind: str,
                               subdir: str | None = None,
                               permitted_roles: tuple | None = None,
                               create: bool = True) -> Path:
        """A destination named by identity: honour it or refuse it, never replace it.

        Each refusal is a distinct named code because the operator has to know which
        condition stopped the write -- an unplugged drive, a library marked read-only,
        a marker that no longer agrees with the registry row.  Nothing here falls
        through to the project default: a destination that was *chosen* and then became
        unusable is a question for the operator, not a cue for a guess.  No directory is
        created until every check has passed, so a refusal leaves no staging tree behind
        (the invariant PHASE L1 pinned for the temp-drive fallback).
        """
        root = _to_path(library.root_path)
        # PHASE L3.3-a, Owner §4: this order is locked.  A volume that is not mounted
        # cannot answer "who are you", so reachability is judged *before* identity --
        # reporting IDENTITY_MISMATCH for an unplugged drive would call a missing disk a
        # tamper.  Role and writability come after identity, and nothing is created until
        # every one of them has passed.
        if not root.is_dir():
            raise LibraryError(f"LIBRARY_UNAVAILABLE:{library.library_id}:root missing or "
                               f"detached ({root}); the recorded destination is kept and "
                               "nothing is written")
        verdict = self.verify(library.library_id)
        if verdict.get("status") == "IDENTITY_MISMATCH":
            raise LibraryError(f"LIBRARY_IDENTITY_MISMATCH:{library.library_id}:"
                               f"{';'.join(verdict.get('problems') or [])}")
        if permitted_roles and library.library_type not in tuple(permitted_roles):
            raise LibraryError(f"LIBRARY_ROLE_INVALID:{library.library_id}:"
                               f"role={library.library_type}:allowed="
                               f"{sorted(permitted_roles)}")
        if library.read_only or library.status == "READ_ONLY":
            raise LibraryError(f"LIBRARY_READ_ONLY:{library.library_id}:the named destination is "
                               "mounted read-only; refusing to write there and refusing to pick "
                               "another library instead")
        if library.status not in WRITABLE_STATUSES:
            raise LibraryError(f"LIBRARY_NOT_WRITABLE:{library.library_id}:status="
                               f"{library.status}:the named destination is not accepting writes; "
                               "no substitution is performed")
        relative = str(kind).lower() if subdir is None else str(subdir)
        # ``subdir=""`` asks for the library root itself: the Source Vault keeps its
        # content-addressed layout directly under it, and an acquisition commit has to land
        # there rather than inside a kind-named subdirectory.
        target = root if relative in ("", ".") else root / relative
        # ``create=False`` is for a caller with one more check to make before any
        # directory may exist -- acquisition, which must attribute the path to exactly
        # one Library first.  A refusal that leaves a staging tree behind is the failure
        # this whole branch exists to prevent, so creation is the caller's to ask for.
        if create:
            target.mkdir(parents=True, exist_ok=True)
        return target

    # ------------------------------------------------------------ integrity
    def verify(self, library_id: str | None = None) -> dict[str, Any]:
        """Three separate readings for every library, never collapsed into one word.

        ``registered_status`` is what the row says (an operator's last record).
        ``live_availability`` is measured now: root, marker identity, writability.
        ``content_availability`` is measured now: do the recorded physical copies
        actually exist under the current root?

        The legacy top-level ``status``/``problems`` keep their old meanings for
        callers and tests; a registered ONLINE is never re-labelled as proof that
        the files are present.  No library file is ever written here.
        """
        import json

        rows = ([self.get_row(library_id)] if library_id else list(self._rows()))
        problems: list[str] = []
        checked: list[dict[str, Any]] = []
        verified: list[dict[str, Any]] = []
        for row in rows:
            if row is None:
                continue
            lib = self._to_lib(row)
            root = _to_path(lib.root_path)
            marker = root / LIBRARY_MARKER
            checked.append(lib.as_dict())
            live = {
                "state": "UNVERIFIED", "reason": "", "root": str(root),
                "root_exists": root.exists(), "is_dir": root.is_dir(),
                "marker_present": marker.is_file(),
                "marker_library_id": None, "marker_library_type": None,
                "identity_match": None, "writable": None, "read_only": None,
            }
            marker_payload: dict[str, Any] | None = None
            if lib.status in ("OFFLINE", "UNAVAILABLE"):
                live["state"] = "REGISTERED_OFFLINE"
                live["reason"] = f"registered status is {lib.status}"
            elif not root.is_dir():
                problems.append(f"{lib.library_id}: root missing ({root})")
                live["state"] = "ROOT_MISSING"
                live["reason"] = "the registered root is not a directory"
            elif not marker.is_file():
                problems.append(f"{lib.library_id}: {LIBRARY_MARKER} missing at {root}")
                live["state"] = "MARKER_MISSING"
                live["reason"] = f"{LIBRARY_MARKER} is not present at the root"
            else:
                try:
                    marker_payload = json.loads(marker.read_text(encoding="utf-8"))
                except Exception as exc:  # noqa: BLE001 - a broken marker is a reading
                    problems.append(f"{lib.library_id}: marker unreadable ({exc})")
                    live["state"] = "MARKER_UNREADABLE"
                    live["reason"] = f"marker cannot be parsed: {exc}"
                if marker_payload is not None:
                    live["marker_library_id"] = marker_payload.get("library_id")
                    live["marker_library_type"] = marker_payload.get("library_type")
                    identity_ok = (marker_payload.get("library_id") == lib.library_id
                                   and marker_payload.get("library_type") == lib.library_type)
                    live["identity_match"] = identity_ok
                    if marker_payload.get("library_id") != lib.library_id:
                        problems.append(f"{lib.library_id}: marker library_id mismatch "
                                        f"(marker={marker_payload.get('library_id')})")
                    if marker_payload.get("library_type") != lib.library_type:
                        problems.append(f"{lib.library_id}: marker library_type mismatch "
                                        f"(marker={marker_payload.get('library_type')} vs "
                                        f"registry={lib.library_type})")
                    writable = bool(os.stat(root).st_mode & 0o200)
                    live["writable"] = writable and not lib.read_only
                    live["read_only"] = lib.read_only or not writable
                    if not identity_ok:
                        live["state"] = "IDENTITY_MISMATCH"
                        live["reason"] = "marker identity differs from the registry row"
                    elif lib.read_only or not writable:
                        live["state"] = "ROOT_READ_ONLY"
                        live["reason"] = ("registered read_only" if lib.read_only
                                          else "root is not writable on disk")
                    else:
                        live["state"] = "ACCESSIBLE"
            row.last_verified_at = _now()

            content = self._measure_content(lib.library_id, root, live)
            verified.append({"library_id": lib.library_id,
                             "registered_status": lib.status,
                             "live_availability": live,
                             "content_availability": content})
        self.db.commit()

        single = self._to_lib(rows[0]) if len(rows) == 1 and rows[0] else None
        if problems:
            status = (verified[0]["live_availability"]["state"]
                      if len(verified) == 1 else "IDENTITY_MISMATCH")
        elif single is not None:
            status = single.status if single.status not in WRITABLE_STATUSES else "OK"
            if status == "OK":
                live_state = verified[0]["live_availability"]["state"] if verified else "UNVERIFIED"
                status = {"ACCESSIBLE": "OK", "ROOT_READ_ONLY": "READ_ONLY",
                          "REGISTERED_OFFLINE": single.status}.get(live_state, live_state)
        else:
            status = "OK"
        out: dict[str, Any] = {"status": status, "problems": problems, "checked": checked,
                               "verified_libraries": verified}
        if len(verified) == 1:
            out.update({"registered_status": verified[0]["registered_status"],
                        "live_availability": verified[0]["live_availability"],
                        "content_availability": verified[0]["content_availability"]})
        return out

    def _measure_content(self, library_id: str, root: Path,
                         live: dict[str, Any]) -> dict[str, Any]:
        """Filesystem truth for this library's recorded copies; existence only.

        A missing copy is not data loss while another copy is reachable — the
        caller compares libraries.  Hashing every copy belongs to fixity, not to
        a registry status sweep, so it is deliberately not done here.
        """
        from hcis.domain.models_ext import ContentBlobLocation

        rows = self.db.scalars(
            select(ContentBlobLocation).where(ContentBlobLocation.library_id == library_id)
        ).all()
        base = {"locations": len(rows), "present": 0, "missing": 0,
                "unchecked": 0, "missing_locations": []}
        if not live.get("is_dir"):
            base.update({"state": "UNVERIFIED",
                         "reason": "the root is not a directory; copies cannot be measured",
                         "unchecked": len(rows)})
            return base
        for row in rows:
            path = root / str(row.relative_path)
            if path.is_file():
                base["present"] += 1
            else:
                base["missing"] += 1
                base["missing_locations"].append({
                    "location_id": row.location_id, "blob_id": row.blob_id,
                    "relative_path": row.relative_path, "reason": "FILE_MISSING"})
        if not rows:
            base["state"] = "NO_LOCATIONS"
        elif base["missing"] == 0:
            base["state"] = "ALL_PRESENT"
        elif base["present"] == 0:
            base["state"] = "NONE_PRESENT"
        else:
            base["state"] = "PARTIAL"
        return base

    def snapshot(self, project_id: str | None = None) -> dict[str, Any]:
        """Everything the settings screen and the audit need, in one payload."""
        project = project_id or current_project_id()
        bindings = self.bindings(project) if project else {}
        return {"active_project": project,
                "libraries": [lib.as_dict() for lib in self.list()],
                "bindings": {role: [l.as_dict() for l in libs]
                             for role, libs in bindings.items()},
                "writable_primary": (self._writable_primary(project).library_id
                                      if project and self._writable_primary(project)
                                      else None),
                "statuses": list(STATUSES), "roles": list(ROLES)}


def registry_from_session(session) -> LibraryRegistry:
    return LibraryRegistry(session)

# ---------------------------------------------------------------- bootstrapping
#: Cached writable DERIVED root for the resolved project (None = "registry had
#: nothing to say"); consulted by the adapter resolver before the legacy
#: PRIMARY-root fallback.
_DERIVED_ROOT_CACHE: dict[str, str] = {}


def set_derived_root(project_id: str, root: Any) -> None:
    _DERIVED_ROOT_CACHE[str(project_id or "")] = str(root) if root else None


def current_workspace_root() -> str | None:
    """The workspace root the *process* currently resolves, or None.

    Keyed on this rather than on a module-level project string: an ambient
    project id outlives the workspace it described, which is exactly how a
    resolver starts answering from another run's answer.
    """
    try:
        from hcis.storage.runtime import get_runtime

        resolved = get_runtime().resolve()
        if not resolved.ready:
            return None
        return str(_to_path(resolved.paths.root).resolve())
    except Exception:
        return None


def writable_derived_root(workspace_root: Any = None) -> Path | None:
    """Where derived artefacts may go, as decided for the current workspace."""
    root = str(_to_path(workspace_root).resolve()) if workspace_root else current_workspace_root()
    if not root:
        return None
    cached = _DERIVED_ROOT_CACHE.get(root)
    return Path(cached) if cached else None


def ensure_primary(session, workspace_root: Any, *, project_id: str,
                   name: str = "本机主资料库") -> tuple[Library | None, str | None]:
    """Register (or discover) the PRIMARY library for a resolved workspace.

    Returns ``(library, error)`` and never raises: a workspace whose registry
    could not be written must still open, but the adapters will then refuse to
    write derived artefacts rather than guess a location.
    """
    try:
        path = _to_path(workspace_root).resolve()
        reg = LibraryRegistry(session)
        existing = reg.discover(path)
        if existing is None:
            primary = next((l for l in reg.list("PRIMARY")
                            if _to_path(l.root_path).resolve() == path), None)
            lib = primary or reg.register(root=path, name=name, library_type="PRIMARY")
        else:
            lib = existing
        if project_id:
            try:
                reg.bind(project_id, lib.library_id, "PRIMARY")
            except LibraryError as exc:
                if "MULTIPLE_WRITABLE_PRIMARY" not in str(exc):
                    raise
        # No ambient project global: the resolver is keyed on the workspace this
        # process actually resolved, so a second workspace cannot inherit a
        # first one's derived root.
        set_derived_root(str(path), str(path / "derived"))
        return lib, None
    except Exception as exc:                            # never break workspace opening
        return None, f"{type(exc).__name__}: {str(exc)[:200]}"
