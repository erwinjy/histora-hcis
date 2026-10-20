"""RC1-STO-6: a caller-supplied path is allowed only inside a permitted root.

The legacy ``POST /api/sources/import`` body field ``path`` is a *server-side* path: the
caller names a file on the machine the backend runs on.  That is fine for a desktop
product where the user owns the box, and dangerous the moment the same code answers a
request from somewhere else -- an arbitrary absolute path plus a readable response is a
file-read primitive over any file the service user can reach.

So the field is restricted rather than removed (the Owner's decision: the contract class
``SourceImportRequest`` is Level-A and stays as it is; L3 replaces the shape with
``library_id`` + ``relative_path``).  A path is accepted when it resolves, after
normalisation, inside one of:

  1. a registered library whose role is PRIMARY or SOURCE -- the library registry is the
     authority on what the product is allowed to read;
  2. the authorised Acquisition staging root;
  3. an explicitly trusted import area (``HCIS_IMPORT_TRUSTED_DIRS``, path-separator
     joined; empty by default, so nothing is trusted unless somebody says so).

Anything else is refused by name with ``SOURCE_IMPORT_PATH_NOT_ALLOWED``, and the refusal
does not echo the resolved path: a 403 that prints ``C:\\Users\\...`` would leak the very
thing the check exists to protect.  The response does say *why* (traversal, home, system
directory, application directory, or simply outside every permitted root) because an
operator needs to know which knob to turn.

Containment lives here and only here; ``vault_registry`` calls the same function, so the
two can never disagree about what "inside" means (``D:\\vault2`` vs ``D:\\vault``).
"""
from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

from hcis.core.settings import settings

IMPORT_PATH_NOT_ALLOWED = "SOURCE_IMPORT_PATH_NOT_ALLOWED"
#: roles a read of original bytes may come from.  ARCHIVE is deliberately absent: an
#: archive is where copies are kept, not where the product is told to import from.
PERMITTED_LIBRARY_ROLES = ("PRIMARY", "SOURCE")
TRUSTED_DIRS_ENV = "HCIS_IMPORT_TRUSTED_DIRS"


class ImportPathError(RuntimeError):
    """A path the caller named is not one the product may read."""

    def __init__(self, reason: str, detail: dict | None = None):
        super().__init__(f"{IMPORT_PATH_NOT_ALLOWED}:{reason}")
        self.code = IMPORT_PATH_NOT_ALLOWED
        self.reason = reason
        self.detail = detail or {}


def norm(candidate: Any) -> str:
    """Normalised, resolved string used for every comparison in this module."""
    return os.path.normcase(str(Path(str(candidate)).resolve(strict=False)))


def path_within(candidate: Any, root: Any) -> bool:
    """Is ``candidate`` at or below ``root``?  Resolved ancestry, never string prefix.

    ``D:\\Histora\\vault2`` is not inside ``D:\\Histora\\vault`` -- that is the case a
    naive ``startswith`` gets wrong, and it is why the containment code lives in one
    function that two callers share.
    """
    target, base = norm(candidate), norm(root)
    return target == base or target.startswith(base + os.sep) or target.startswith(base + "/")


def trusted_import_dirs() -> list[Path]:
    """``HCIS_IMPORT_TRUSTED_DIRS`` / ``settings.import_trusted_dirs``, split on os.pathsep."""
    raw = os.environ.get(TRUSTED_DIRS_ENV) or getattr(settings, "import_trusted_dirs", "") or ""
    return [Path(part) for part in raw.split(os.pathsep) if part.strip()]


def acquisition_staging_root() -> Path | None:
    """The staging area Acquisition itself writes into, when storage can resolve one."""
    from hcis.acquisition.service import default_staging_root

    try:
        return default_staging_root()
    except Exception:  # noqa: BLE001 - an unresolved staging root is simply not a root here
        return None


def permitted_roots(session: Any = None) -> list[dict]:
    """Everything the product may read an import from, in the order it will be reported."""
    out: list[dict] = []
    if session is not None:
        from hcis.storage.libraries import LibraryRegistry

        for library in LibraryRegistry(session).list():
            if library.library_type in PERMITTED_LIBRARY_ROLES:
                out.append({"kind": "LIBRARY", "root": library.root_path,
                            "library_id": library.library_id,
                            "library_type": library.library_type,
                            "read_only": bool(library.read_only)})
    staging = acquisition_staging_root()
    if staging is not None:
        out.append({"kind": "ACQUISITION_STAGING", "root": str(staging), "library_id": None})
    for directory in trusted_import_dirs():
        out.append({"kind": "TRUSTED_IMPORT_DIR", "root": str(directory), "library_id": None})
    return out


def _system_dirs() -> list[Path]:
    # deliberately not SystemDrive: "C:" would make every path on the system drive look
    # like a system directory and hide the real reason a request was refused
    candidates = [os.environ.get("SystemRoot"), os.environ.get("windir"),
                  os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"),
                  "/usr", "/bin", "/sbin", "/etc"]
    return [Path(c) for c in candidates if c]


def _app_dirs() -> list[Path]:
    return [Path(sys.prefix), Path(sys.base_prefix) if sys.base_prefix != sys.prefix else None,
            Path(sys.executable).parent]


def classify_outside(candidate: Any) -> str:
    """Why the path is refused -- for the operator, not for an attacker's enumeration."""
    resolved = Path(str(candidate)).resolve(strict=False)
    text = norm(resolved)
    home = os.path.expanduser("~")
    if text == norm(home) or path_within(resolved, home):
        return "INSIDE_HOME"
    if any(path_within(resolved, root) for root in _system_dirs() if Path(root).is_dir()):
        return "INSIDE_SYSTEM_DIRECTORY"
    if any(path_within(resolved, root) for root in _app_dirs() if root and Path(root).is_dir()):
        return "INSIDE_APPLICATION_DIRECTORY"
    if ".." in str(candidate).replace("\\", "/").split("/"):
        return "TRAVERSAL_ESCAPE"
    return "OUTSIDE_PERMITTED_ROOTS"


def evaluate_import_path(raw: Any, session: Any = None) -> dict:
    """The single decision point: may this caller-supplied path be read?  Fail closed.

    Returns the verdict with the root it matched (or the category that made it refuse).
    Never includes the resolved absolute path in the refusal, so a 403 body cannot be
    used to map the machine.
    """
    given = str(raw or "").strip()
    if not given:
        raise ImportPathError("PATH_REQUIRED", {"roots_considered": 0})
    candidate = Path(given)
    if not candidate.is_absolute():
        # a relative name is resolved against the workspace root the product is bound to,
        # never against the process cwd, which is whatever launched the server
        from hcis.storage.runtime import get_runtime

        try:
            root = Path(get_runtime().require().paths.root)
        except Exception as exc:  # noqa: BLE001 - no workspace, no base to resolve against
            raise ImportPathError("WORKSPACE_UNRESOLVED",
                                  {"relative_path_rejected": str(type(exc).__name__)}) from exc
        candidate = root / given
    resolved = candidate.resolve(strict=False)

    for entry in permitted_roots(session):
        if path_within(resolved, entry["root"]):
            relative = str(resolved)[len(str(Path(entry["root"]))):].lstrip("\\/").replace("\\", "/")
            return {"allowed": True, "path": str(resolved), "root_kind": entry["kind"],
                    "library_id": entry.get("library_id"), "relative_path": relative,
                    "code": "SOURCE_IMPORT_PATH_ALLOWED"}
    reason = classify_outside(resolved)
    allowed_roots = sorted({e["kind"] for e in permitted_roots(session)})
    raise ImportPathError(reason, {"permitted_root_kinds": allowed_roots,
                                   "roots_considered": len(permitted_roots(session)),
                                   "hint": "register the directory as a SOURCE library, or set "
                                           f"{TRUSTED_DIRS_ENV} to an import area"})
