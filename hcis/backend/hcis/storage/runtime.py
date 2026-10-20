"""Runtime storage resolution: first-run selection, loss detection, maintenance.

Everything that touches the filesystem goes through here so the STORAGE_UNAVAILABLE
rule is enforced in one place instead of being re-derived (and forgotten) at each
call site.
"""
from __future__ import annotations

import os
import threading
from dataclasses import dataclass, field
from pathlib import Path

from hcis.core.enums_ext import StorageState

from . import app_config
from .contracts import WorkspacePaths
from .workspace import (COMPONENTS, LocalWorkspaceManager, StorageUnavailableError,
                        free_bytes, is_network_path, volume_fingerprint)

APP_VERSION = os.environ.get("HCIS_APP_VERSION", "0.2.0")


class MaintenancePaused(RuntimeError):
    """Raised when a worker tries to start a stage during maintenance."""


@dataclass
class MaintenanceGate:
    """Jobs consult this so relocation can genuinely pause work instead of
    racing it."""
    paused_reason: str | None = None
    _lock: threading.RLock = field(default_factory=threading.RLock, repr=False)

    def pause(self, reason: str) -> bool:
        with self._lock:
            was_paused = self.paused_reason is not None
            self.paused_reason = reason
        return not was_paused

    def resume(self) -> None:
        with self._lock:
            self.paused_reason = None

    @property
    def is_paused(self) -> bool:
        return self.paused_reason is not None

    def check(self, what: str) -> None:
        if self.paused_reason:
            raise MaintenancePaused(f"{what} blocked by maintenance: {self.paused_reason}")


@dataclass
class ResolvedStorage:
    state: str
    workspace_id: str | None
    paths: WorkspacePaths | None
    marker: dict = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    free_bytes: dict = field(default_factory=dict)
    db_state: str | None = None

    @property
    def usable(self) -> bool:
        return self.state in (StorageState.READY.value, StorageState.READY_FOR_INITIALIZATION.value)

    @property
    def ready(self) -> bool:
        return self.usable and self.paths is not None

    def database_url(self) -> str:
        if self.paths is None:
            raise StorageUnavailableError("NO_WORKSPACE_SELECTED")
        return "sqlite:///" + str(Path(self.paths.database)).replace("\\", "/")


class StorageRuntime:
    def __init__(self, config: dict | None = None):
        self.config = config if config is not None else app_config.load()
        self.gate = MaintenanceGate()
        self._resolved: ResolvedStorage | None = None

    # ------------------------------------------------------------- configuration
    @classmethod
    def from_env(cls) -> "StorageRuntime":
        override = os.environ.get("HCIS_WORKSPACE_ROOT")
        cfg = app_config.load()
        if override:
            cfg["workspace_root"] = str(Path(override).expanduser())
            cfg.setdefault("components", {})
        return cls(cfg)

    def save(self) -> None:
        app_config.save(self.config)

    # -------------------------------------------------------------- first-run API
    def initialize(self, root: str, components: dict | None = None) -> ResolvedStorage:
        """Simple mode (root only) or advanced mode (per-component roots)."""
        mgr = LocalWorkspaceManager(root)
        paths = mgr.create(root, components or self.config.get("components") or {})
        marker = mgr.read_marker(Path(root) / "workspace.json")
        self.config.update({
            "first_run_complete": True,
            "workspace_root": str(Path(root)),
            "workspace_id": marker["workspace_id"],
            "components": mgr._marker_components(marker),
            "storage_state": StorageState.READY.value,
            "last_storage_error": None,
        })
        self.save()
        self._resolved = None
        return self.resolve(force=True)

    def locate_existing(self, root: str) -> ResolvedStorage:
        """Attach to a workspace that already exists (drive-letter change, moved
        folder, restored backup volume)."""
        mgr = LocalWorkspaceManager(root)
        paths = mgr.locate(root)
        marker = mgr.read_marker(Path(root) / "workspace.json")
        verification = mgr.verify(marker.get("workspace_id"))
        if verification["status"] == StorageState.STORAGE_UNAVAILABLE.value:
            raise StorageUnavailableError(
                f"WORKSPACE_INCOMPLETE:{root}", {"verification": verification, "path": paths.root})
        self.config.update({
            "first_run_complete": True,
            "workspace_root": str(Path(root)),
            "workspace_id": marker["workspace_id"],
            "components": mgr._marker_components(marker),
            "storage_state": verification["status"],
            "last_storage_error": None,
        })
        self.save()
        self._resolved = None
        return self.resolve(force=True)

    def set_component(self, component: str, path: str) -> ResolvedStorage:
        if component not in COMPONENTS:
            raise ValueError(f"unknown storage component: {component}")
        res = self.resolve(force=True)
        if not res.ready:
            raise StorageUnavailableError("STORAGE_NOT_READY", {"state": res.state})
        mgr = LocalWorkspaceManager(res.paths.root)
        handler = {
            "database": mgr.relocate_database,
            "source_vault": mgr.relocate_source_vault,
            "derived": mgr.relocate_derived,
            "cache": mgr.relocate_cache,
            "logs": mgr.relocate_logs,
            "backups": mgr.relocate_backups,
        }[component]
        outcome = handler(path, **({"pause_jobs": self.pause_jobs, "resume_jobs": self.resume_jobs,
                                   "app_version": APP_VERSION} if component == "database" else
                                  {"pause_ingest": self.pause_jobs,
                                   "resume_ingest": self.resume_jobs} if component == "source_vault"
                                  else {}))
        if outcome.get("status") not in ("SUCCEEDED", "COPIED", "INVALIDATED_FOR_REGENERATION",
                                         "SWITCHED", "CACHE_INVALIDATED_AND_SWITCHED"):
            raise RuntimeError(f"RELOCATION_FAILED:{component}:{outcome.get('error')}")
        marker = mgr.read_marker(Path(res.paths.root) / "workspace.json")
        self.config["components"] = mgr._marker_components(marker)
        self.save()
        self._resolved = None
        return self.resolve(force=True)

    # ------------------------------------------------------------------ resolution
    def resolve(self, force: bool = False) -> ResolvedStorage:
        if self._resolved is not None and not force:
            return self._resolved
        root = self.config.get("workspace_root")
        if not root:
            self._resolved = ResolvedStorage(state=StorageState.NOT_INITIALIZED.value,
                                             workspace_id=None, paths=None)
            return self._resolved
        r = Path(root)
        marker_path = r / "workspace.json"
        if not marker_path.exists():
            reason = "WORKSPACE_ROOT_MISSING" if not r.exists() else "WORKSPACE_MARKER_MISSING"
            detail = {"path": str(r), "reason": reason, "state": StorageState.STORAGE_UNAVAILABLE.value,
                      "allowed_actions": list(StorageUnavailableError.ALLOWED_ACTIONS)}
            self._record_error(reason, detail)
            self._resolved = ResolvedStorage(state=StorageState.STORAGE_UNAVAILABLE.value,
                                             workspace_id=self.config.get("workspace_id"),
                                             paths=None, problems=[reason])
            return self._resolved
        mgr = LocalWorkspaceManager(r)
        expected_id = self.config.get("workspace_id")
        verification = mgr.verify(expected_id, self.config.get("components", {}).get("database"))
        paths = mgr.paths(mgr._marker_components(verification["workspace"]))
        warnings = []
        if verification["workspace"].get("network_filesystem") or is_network_path(paths.root):
            warnings.append("NETWORK_FILESYSTEM_EXPERIMENTAL_WAL_DISABLED")
        state = verification["status"]
        usable = state in (StorageState.READY.value, StorageState.READY_FOR_INITIALIZATION.value)
        if not usable:
            self._record_error(",".join(verification["problems"]), verification)
        else:
            self.config["storage_state"] = state
            self.config["last_storage_error"] = None
        self._resolved = ResolvedStorage(
            state=state,
            workspace_id=verification["workspace"].get("workspace_id"),
            paths=paths if usable else None,
            marker=verification["workspace"],
            problems=verification["problems"],
            warnings=warnings,
            db_state=verification.get("db_state"),
            free_bytes=verification["free_bytes"])
        return self._resolved

    def _record_error(self, reason: str, detail: dict) -> None:
        state = detail.get("status") or StorageState.STORAGE_UNAVAILABLE.value
        self.config["storage_state"] = state
        self.config["last_storage_error"] = {"reason": reason, "detail": detail.get("reason") or detail}
        try:
            self.save()
        except OSError:
            pass

    def require(self) -> ResolvedStorage:
        """The single gate every write path must pass. Returns READY storage or
        raises, so 'silently make a new empty database' is not reachable from
        application code."""
        res = self.resolve()
        if res.state == StorageState.NOT_INITIALIZED.value:
            raise StorageUnavailableError("FIRST_RUN_WORKSPACE_SELECTION_REQUIRED")
        if not res.ready:
            raise StorageUnavailableError(
                f"STORAGE_UNAVAILABLE:{','.join(res.problems) or res.state}",
                {"state": res.state, "problems": res.problems})
        return res

    def assert_live(self) -> ResolvedStorage:
        """Re-check before writes: a drive can disappear after startup."""
        self._resolved = None
        return self.require()

    def status(self) -> dict:
        res = self.resolve()
        out = {"state": res.state, "workspace_id": res.workspace_id,
               "workspace_root": (res.paths.root if res.paths else self.config.get("workspace_root")),
               "problems": res.problems, "warnings": res.warnings,
               "first_run_complete": bool(self.config.get("first_run_complete")),
               "maintenance_paused": self.gate.is_paused,
               "components": {}, "free_bytes": res.free_bytes}
        if res.paths:
            out["components"] = {"database": res.paths.database, "source_vault": res.paths.source_vault,
                                 "derived": res.paths.derived, "cache": res.paths.cache,
                                 "logs": res.paths.logs, "backups": res.paths.backups}
            for name, value in out["components"].items():
                p = Path(value)
                out.setdefault("sizes", {})[name] = _size_of(p)
        out["allowed_actions"] = (list(StorageUnavailableError.ALLOWED_ACTIONS)
                                  if res.state == StorageState.STORAGE_UNAVAILABLE.value else [])
        if res.state == StorageState.NOT_INITIALIZED.value:
            out["allowed_actions"] = ["SELECT_WORKSPACE", "LOCATE_EXISTING_WORKSPACE", "RESTORE_BACKUP"]
        return out

    def volume_fingerprint(self) -> str | None:
        res = self.resolve()
        return volume_fingerprint(Path(res.paths.root)) if res.paths else None

    # -------------------------------------------------------------- maintenance
    def pause_jobs(self, reason: str) -> bool:
        return self.gate.pause(reason)

    def resume_jobs(self) -> None:
        self.gate.resume()

    # ------------------------------------------------------------------ derived
    def derived_path(self, *parts: str) -> Path:
        res = self.require()
        p = Path(res.paths.derived, *parts)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def cache_path(self, *parts: str) -> Path:
        res = self.require()
        p = Path(res.paths.cache, *parts)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def logs_path(self, *parts: str) -> Path:
        res = self.resolve()
        base = Path(res.paths.logs) if res.paths else Path(self.config.get("workspace_root") or ".")
        p = base.joinpath(*parts) if parts else base
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def vault_path(self, *parts: str) -> Path:
        res = self.require()
        self.gate.check("source_vault_write")
        p = Path(res.paths.source_vault, *parts)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def backups_path(self, *parts: str) -> Path:
        res = self.require()
        p = Path(res.paths.backups, *parts)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p


def _size_of(path: Path) -> int:
    p = Path(path)
    if p.is_file():
        return p.stat().st_size
    if not p.exists():
        return 0
    total = 0
    for f in p.rglob("*"):
        if f.is_file():
            try:
                total += f.stat().st_size
            except OSError:
                pass
    return total


_runtime: StorageRuntime | None = None
_runtime_lock = threading.Lock()


def get_runtime(reload: bool = False) -> StorageRuntime:
    global _runtime
    with _runtime_lock:
        if _runtime is None or reload:
            _runtime = StorageRuntime.from_env()
        return _runtime


def reset_runtime() -> None:
    global _runtime
    with _runtime_lock:
        _runtime = None
