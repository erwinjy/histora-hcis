"""Local workspace manager: identity, layout, relocation, backup, loss protection.

Implements docs/03. Two behaviours dominate the design: a workspace is
identified by a durable ID plus volume fingerprint rather than by path alone, so
a drive-letter change cannot be mistaken for a brand-new workspace; and an
unreachable workspace is reported as ``STORAGE_UNAVAILABLE`` with a closed set of
recovery actions rather than silently replaced by an empty database.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path

from hcis.core.enums_ext import StorageState

from .contracts import WorkspacePaths

WORKSPACE_FILE = "workspace.json"
WORKSPACE_SCHEMA_VERSION = "0002"
COMPONENTS = ("database", "source_vault", "derived", "cache", "logs", "backups")

# marker key used for each component, matching the spec's workspace.json shape
_MARKER_KEYS = {
    "database": "database_relative_or_absolute_path",
    "source_vault": "source_vault_path",
    "derived": "derived_path",
    "cache": "cache_path",
    "logs": "logs_path",
    "backups": "backups_path",
}


class StorageUnavailableError(RuntimeError):
    """The configured workspace cannot be reached. Carries the allowed recovery
    actions so no caller can improvise 'just create a new one'."""

    ALLOWED_ACTIONS = ("RETRY", "LOCATE_EXISTING_WORKSPACE", "CHOOSE_NEW_LOCATION", "RESTORE_BACKUP")

    def __init__(self, message: str, detail: dict | None = None):
        super().__init__(message)
        self.detail = {
            "state": StorageState.STORAGE_UNAVAILABLE.value,
            "reason": message,
            "allowed_actions": list(self.ALLOWED_ACTIONS),
            **(detail or {}),
        }


def _utc_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def is_network_path(path: str) -> bool:
    p = str(path)
    if p.startswith("\\\\") or p.startswith("//"):
        return True
    if sys.platform == "win32" and len(p) > 2 and p[1] == ":":
        try:
            return ctypes.windll.kernel32.GetDriveTypeW(p[:3]) == 4  # DRIVE_REMOTE
        except Exception:
            return False
    return False


def _existing_anchor(path: Path) -> Path | None:
    for candidate in [Path(path), *Path(path).parents]:
        if candidate.exists():
            return candidate
    return None


def volume_fingerprint(path: Path) -> str | None:
    """Stable for the physical volume even when the drive letter changes."""
    anchor = _existing_anchor(path)
    if anchor is None:
        return None
    if sys.platform == "win32":
        try:
            name_buf = ctypes.create_unicode_buffer(256)
            serial = ctypes.c_uint32(0)
            ok = ctypes.windll.kernel32.GetVolumeInformationW(
                ctypes.c_wchar_p(str(anchor)), name_buf, ctypes.sizeof(name_buf),
                ctypes.byref(serial), None, 0, None, 0)
            if ok:
                return f"win:{name_buf.value}:{serial.value:08x}"
        except Exception:
            return None
    try:
        return f"ino:{os.stat(str(anchor)).st_dev:x}"
    except OSError:
        return None


def drive_of(path: Path) -> str | None:
    s = str(path)
    if len(s) > 1 and s[1] == ":":
        return s[:2].upper()
    return None


def free_bytes(path: Path) -> int | None:
    anchor = _existing_anchor(path)
    if anchor is None:
        return None
    try:
        return shutil.disk_usage(str(anchor)).free
    except OSError:
        return None


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def sqlite_uri(path: str, mode: str | None = None) -> str:
    """SQLite URI syntax reserves '?' and '#'; Windows paths also need forward
    slashes. Keeps Chinese and space-bearing paths openable read-only."""
    p = str(path).replace("\\", "/").replace("%", "%25").replace("?", "%3f").replace("#", "%23")
    if not p.startswith("/"):
        p = "/" + p
    return f"file:{p}" + (f"?mode={mode}" if mode else "")


def atomic_write_json(path: Path, data: dict) -> None:
    fd, tmp = tempfile_mkstemp(path.parent, ".json")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=2)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except Exception:
        Path(tmp).unlink(missing_ok=True)
        raise


def tempfile_mkstemp(directory: Path, suffix: str) -> tuple[int, str]:
    Path(directory).mkdir(parents=True, exist_ok=True)
    return tempfile_module.mkstemp(dir=str(directory), prefix=".hcis.", suffix=suffix)


import tempfile as tempfile_module  # noqa: E402  (kept next to the helper that uses it)


def fsync_path(path: Path) -> None:
    """Flush a file so a removable drive pulled right after a write cannot leave
    a half-materialized database. Windows requires a writable handle for the
    equivalent of fsync, so read-only handles are skipped rather than treated as
    a failure — checksum verification covers correctness."""
    for flags in (os.O_RDWR, os.O_RDONLY):
        try:
            fd = os.open(str(path), flags)
        except OSError:
            continue
        try:
            os.fsync(fd)
        except OSError:
            pass
        finally:
            os.close(fd)
        return


class LocalWorkspaceManager:
    """One instance per workspace root. Component paths may live elsewhere."""

    def __init__(self, root: Path | str):
        self.root = Path(root).expanduser()

    # ------------------------------------------------------------------ layout
    def component_map(self, components: dict | None = None) -> dict:
        components = components or {}
        merged = {}
        for component in COMPONENTS:
            explicit = components.get(component)
            if explicit:
                merged[component] = str(Path(explicit).expanduser())
            elif component == "database":
                merged[component] = str(self.root / "database" / "hcis.db")
            else:
                merged[component] = str(self.root / component)
        return merged

    def paths(self, components: dict | None = None) -> WorkspacePaths:
        m = self.component_map(components)
        return WorkspacePaths(root=str(self.root), database=m["database"], source_vault=m["source_vault"],
                              derived=m["derived"], cache=m["cache"], logs=m["logs"], backups=m["backups"])

    def create(self, root: str, components: dict | None = None) -> WorkspacePaths:
        r = Path(root).expanduser()
        try:
            r.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise StorageUnavailableError(
                f"WORKSPACE_ROOT_UNCREATABLE:{r}:{exc.__class__.__name__}", {"path": str(r)}) from exc
        self.root = r
        resolved = self.component_map(components)
        for component, value in resolved.items():
            target = Path(value)
            (target.parent if component == "database" else target).mkdir(parents=True, exist_ok=True)
        marker = r / WORKSPACE_FILE
        if marker.exists():
            existing = self.read_marker(marker)
            self._assert_marker_matches(existing, resolved)
            return self.paths(self._marker_components(existing))
        atomic_write_json(marker, {
            "workspace_id": str(uuid.uuid4()),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "schema_version": WORKSPACE_SCHEMA_VERSION,
            "app_version": os.environ.get("HCIS_APP_VERSION", "unknown"),
            "root_path": str(r),
            **{_MARKER_KEYS[k]: v for k, v in resolved.items()},
            "volume_fingerprint": volume_fingerprint(r),
            "root_drive": drive_of(r),
            "network_filesystem": is_network_path(str(r)),
        })
        return self.paths(resolved)

    def locate(self, root: str) -> WorkspacePaths:
        """Point at an existing workspace. Never creates anything."""
        r = Path(root).expanduser()
        marker = r / WORKSPACE_FILE
        if not marker.exists():
            raise StorageUnavailableError(f"WORKSPACE_MARKER_MISSING:{r}", {"path": str(r)})
        data = self.read_marker(marker)
        self.root = r
        return self.paths(self._marker_components(data))

    @staticmethod
    def read_marker(marker: Path) -> dict:
        try:
            data = json.loads(marker.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            raise StorageUnavailableError(f"WORKSPACE_MARKER_CORRUPT:{marker}:{exc}") from exc
        data.setdefault("root_path", str(Path(marker).parent))
        return data

    def _marker_components(self, marker: dict) -> dict:
        return {c: marker[_MARKER_KEYS[c]] for c in COMPONENTS if marker.get(_MARKER_KEYS[c])}

    def _assert_marker_matches(self, marker: dict, requested: dict) -> None:
        recorded = self._marker_components(marker)
        conflicts = {c: (recorded[c], requested[c]) for c in recorded
                     if c in requested and Path(recorded[c]) != Path(requested[c])}
        if conflicts:
            raise RuntimeError(
                "WORKSPACE_COMPONENT_CONFLICT:re-opened workspace with different component "
                f"roots {conflicts}; use relocate instead of remapping in place")

    # -------------------------------------------------------------- verification
    def verify(self, expected_workspace_id: str | None = None,
               expected_db_path: str | None = None) -> dict:
        marker = self.root / WORKSPACE_FILE
        if not marker.exists():
            return {"status": StorageState.STORAGE_UNAVAILABLE.value,
                    "reason": "workspace.json missing", "root": str(self.root),
                    "problems": ["MARKER_MISSING"],
                    "allowed_actions": list(StorageUnavailableError.ALLOWED_ACTIONS)}
        data = self.read_marker(marker)
        paths = self.paths(self._marker_components(data))
        components = self.component_map(self._marker_components(data))
        problems: list[str] = []

        current_fp = volume_fingerprint(self.root)
        if data.get("volume_fingerprint") and current_fp and data["volume_fingerprint"] != current_fp:
            problems.append("VOLUME_FINGERPRINT_CHANGED")
        if data.get("root_drive") and drive_of(self.root) != data["root_drive"]:
            problems.append("ROOT_DRIVE_CHANGED")

        present = {}
        for component, value in components.items():
            exists = Path(value).exists()
            present[component] = exists
            # The database file itself is judged by db_state below, because a
            # brand-new workspace legitimately has no database yet.
            if not exists and component != "database":
                problems.append(f"COMPONENT_MISSING:{component}")
        if not Path(components["database"]).parent.exists():
            problems.append("COMPONENT_MISSING:database_directory")

        db_workspace_id = db_integrity = None
        # The marker names this workspace; the database mirrors the workspace it was
        # created for. Those two must agree even when the caller has no expectation of
        # its own — resolving a root straight from HCIS_WORKSPACE_ROOT (no pointer file)
        # used to skip the comparison entirely, which let a marker for one workspace be
        # served together with another workspace's database and still report READY.
        expected_id = expected_workspace_id or (data.get("workspace_id") or None)
        db_path = Path(expected_db_path or components["database"])
        if db_path.is_file():
            db_workspace_id, db_integrity = self._read_db_identity(str(db_path))
            if expected_id:
                if db_workspace_id is None:
                    problems.append("DB_WORKSPACE_ID_ABSENT")
                elif db_workspace_id != expected_id:
                    problems.append("DB_WORKSPACE_ID_MISMATCH")
            db_state = "PRESENT"
        elif data.get("database_created_at"):
            # The workspace once had a database and now does not. This is the
            # case that must NEVER be papered over by creating an empty one.
            db_state = "MISSING_AFTER_CREATION"
            problems.append("DATABASE_FILE_MISSING")
        else:
            # Freshly created workspace: nothing has been written yet, so
            # creating the database is the legitimate next step.
            db_state = "NOT_YET_CREATED"

        if expected_workspace_id and data.get("workspace_id") != expected_workspace_id:
            problems.append("MARKER_WORKSPACE_ID_MISMATCH")

        if any("MISMATCH" in p for p in problems):
            status = StorageState.IDENTITY_MISMATCH.value
        elif problems:
            status = StorageState.STORAGE_UNAVAILABLE.value
        elif db_state == "NOT_YET_CREATED":
            status = StorageState.READY_FOR_INITIALIZATION.value
        else:
            status = StorageState.READY.value
        return {"status": status, "workspace": data, "problems": problems, "paths": components,
                "exists": present, "db_state": db_state,
                "db_workspace_id": db_workspace_id, "db_integrity": db_integrity,
                "free_bytes": {c: free_bytes(Path(v).parent if c == "database" else Path(v))
                               for c, v in components.items()},
                "network_filesystem": bool(data.get("network_filesystem")) or is_network_path(str(self.root)),
                "allowed_actions": list(StorageUnavailableError.ALLOWED_ACTIONS)
                                   if status != StorageState.READY.value else []}

    @staticmethod
    def _read_db_identity(db_path: str) -> tuple[str | None, str | None]:
        try:
            con = sqlite3.connect(sqlite_uri(db_path, "ro"), uri=True)
        except sqlite3.Error:
            return None, "UNOPENABLE"
        try:
            try:
                row = con.execute("SELECT value FROM hcis_meta WHERE key='workspace_id'").fetchone()
                ws = row[0] if row else None
            except sqlite3.Error:
                ws = None
            integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
            return ws, integrity
        except sqlite3.Error as exc:
            return None, f"ERROR:{exc}"
        finally:
            con.close()

    def _target_has_expected_schema(self, db_path: str) -> tuple[bool, dict]:
        try:
            con = sqlite3.connect(sqlite_uri(db_path, "ro"), uri=True)
        except sqlite3.Error as exc:
            return False, {"error": str(exc)}
        try:
            names = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            required = {"sources", "source_versions", "source_locations", "claims", "fact_candidates",
                        "evidence", "source_relations", "textual_variants", "observations",
                        "provider_profiles", "model_profiles", "research_questions", "hypotheses",
                        "golden_cases", "research_runs", "hcis_meta"}
            missing = sorted(required - names)
            return (not missing), {"table_count": len(names), "missing": missing}
        finally:
            con.close()

    # ---------------------------------------------------------------- maintenance
    def maintenance_lock(self, reason: str) -> Path:
        lock = self.root / ".hcis_maintenance.lock"
        lock.write_text(json.dumps({"reason": reason, "pid": os.getpid(),
                                    "at": datetime.now(timezone.utc).isoformat()}), encoding="utf-8")
        return lock

    def release_maintenance_lock(self) -> None:
        (self.root / ".hcis_maintenance.lock").unlink(missing_ok=True)

    def checkpoint_database(self, db_path: str) -> dict:
        """Flush WAL into the main file so any subsequent byte copy is complete."""
        mode = "FULL" if is_network_path(db_path) else "TRUNCATE"
        con = sqlite3.connect(db_path)
        try:
            con.execute(f"PRAGMA wal_checkpoint({mode})")
            con.commit()
            return {"status": "CHECKPOINTED", "mode": mode}
        finally:
            con.close()

    # ------------------------------------------------------------------ relocation
    def relocate_database(self, target: str, pause_jobs=None, resume_jobs=None,
                          app_version: str = "unknown") -> dict:
        """pause jobs -> stop writes -> WAL checkpoint -> SQLite backup API ->
        fsync -> reopen -> integrity_check -> schema + workspace-id verify ->
        atomic config switch -> resume.

        On failure the old database remains valid and still configured, the only
        good copy is never deleted, and the error is explicit."""
        current = self.paths()
        src = Path(current.database)
        if not src.exists():
            raise FileNotFoundError(f"source database missing: {src}")
        tgt = Path(target).expanduser()
        if tgt.is_dir():
            tgt = tgt / "hcis.db"
        report = {"source": str(src), "target": str(tgt), "steps": []}
        target_preexisted = tgt.exists()
        paused = False
        lock = None
        try:
            if pause_jobs:
                paused = bool(pause_jobs("DATABASE_RELOCATION"))
                report["steps"].append("jobs_paused")
            tgt.parent.mkdir(parents=True, exist_ok=True)
            report["steps"].append("target_dir_ready")

            safety = tgt.parent / f"hcis.pre_switch_{_utc_stamp()}.safety_copy.sqlite"
            shutil.copyfile(src, safety)
            if sha256_file(safety) != sha256_file(src):
                raise RuntimeError("safety copy checksum mismatch")
            report["safety_copy"] = str(safety)
            report["steps"].append("safety_copy_verified")

            lock = self.maintenance_lock("DATABASE_RELOCATION")
            report["steps"].append("maintenance_lock")
            report["checkpoint"] = self.checkpoint_database(str(src))
            report["steps"].append("wal_checkpoint")

            src_conn = sqlite3.connect(str(src))
            dst_conn = sqlite3.connect(str(tgt))
            try:
                src_conn.backup(dst_conn)
            finally:
                src_conn.close()
                dst_conn.close()
            fsync_path(tgt)
            report["steps"].append("backup_api_complete_fsync")

            ws_src, _ = self._read_db_identity(str(src))
            ws_tgt, integrity = self._read_db_identity(str(tgt))
            if integrity != "ok":
                raise RuntimeError(f"target integrity_check failed: {integrity}")
            if ws_src is not None and ws_tgt != ws_src:
                raise RuntimeError(f"workspace identity lost: src={ws_src} tgt={ws_tgt}")
            schema_ok, schema_detail = self._target_has_expected_schema(str(tgt))
            if not schema_ok:
                raise RuntimeError(f"target schema verification failed: {schema_detail}")
            report.update({"integrity": integrity, "workspace_id": ws_tgt,
                           "schema_verification": schema_detail})
            report["steps"].append("integrity_and_identity_verified")

            self._switch_component_marker("database", str(tgt))
            report["steps"].append("config_switched_atomically")
            report["status"] = "SUCCEEDED"
            report["old_database_retained"] = str(src)
            return report
        except Exception as exc:
            report["status"] = "FAILED_ROLLED_BACK"
            report["error"] = f"{exc.__class__.__name__}: {exc}"
            report["old_database_remains_valid"] = src.exists()
            report["config_still_points_to"] = str(src)
            if tgt.exists() and not target_preexisted:
                tgt.unlink(missing_ok=True)
            report["partial_target_removed"] = (not target_preexisted)
            return report
        finally:
            if lock:
                Path(lock).unlink(missing_ok=True)
            if resume_jobs and paused:
                resume_jobs()

    def relocate_source_vault(self, target: str, pause_ingest=None, resume_ingest=None) -> dict:
        """pause ingest -> byte-preserving copy -> checksum verify per file ->
        atomic path switch -> rollback on failure."""
        current = self.paths()
        src = Path(current.source_vault)
        if not src.exists():
            raise FileNotFoundError(f"source vault missing: {src}")
        tgt = Path(target).expanduser()
        staged = tgt / ".hcis_incoming"
        report = {"source": str(src), "target": str(tgt), "files": 0, "steps": []}
        paused = False
        try:
            if pause_ingest:
                paused = bool(pause_ingest("VAULT_RELOCATION"))
                report["steps"].append("ingest_paused")
            tgt.mkdir(parents=True, exist_ok=True)
            if staged.exists():
                shutil.rmtree(staged)
            for path in sorted(p for p in src.rglob("*") if p.is_file()):
                rel = path.relative_to(src)
                dst = staged / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, dst)
                if sha256_file(path) != sha256_file(dst):
                    raise RuntimeError(f"byte-preserving copy checksum mismatch: {rel}")
                report["files"] += 1
            report["steps"].append("byte_copy_checksum_verified")

            final = tgt / "source_vault"
            final.mkdir(parents=True, exist_ok=True)
            merged = 0
            for path in sorted(p for p in staged.rglob("*") if p.is_file()):
                rel = path.relative_to(staged)
                dst = final / rel
                if dst.exists() and sha256_file(dst) == sha256_file(path):
                    merged += 1
                    continue
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.move(str(path), dst)
                merged += 1
            shutil.rmtree(staged, ignore_errors=True)
            self._switch_component_marker("source_vault", str(final))
            report.update({"status": "SUCCEEDED", "merged_files": merged, "new_vault": str(final)})
            report["steps"].append("atomic_switch")
            return report
        except Exception as exc:
            report["status"] = "FAILED_ROLLED_BACK"
            report["error"] = f"{exc.__class__.__name__}: {exc}"
            report["old_vault_remains_active"] = src.exists()
            shutil.rmtree(staged, ignore_errors=True)
            return report
        finally:
            if resume_ingest and paused:
                resume_ingest()

    def relocate_derived(self, target: str, mode: str = "regenerate") -> dict:
        """Derived data is rebuildable, so regenerating into the new location is
        as valid as copying it."""
        tgt = Path(target).expanduser()
        tgt.mkdir(parents=True, exist_ok=True)
        status = "INVALIDATED_FOR_REGENERATION"
        if mode == "copy":
            src = Path(self.paths().derived)
            if src.exists():
                shutil.copytree(src, tgt, dirs_exist_ok=True)
            status = "COPIED"
        self._switch_component_marker("derived", str(tgt))
        return {"status": status, "target": str(tgt), "truth_tables_untouched": True}

    def relocate_cache(self, target: str) -> dict:
        tgt = Path(target).expanduser()
        tgt.mkdir(parents=True, exist_ok=True)
        self._switch_component_marker("cache", str(tgt))
        return {"status": "CACHE_INVALIDATED_AND_SWITCHED", "target": str(tgt),
                "source_or_knowledge_affected": False}

    def relocate_logs(self, target: str) -> dict:
        tgt = Path(target).expanduser()
        tgt.mkdir(parents=True, exist_ok=True)
        self._switch_component_marker("logs", str(tgt))
        return {"status": "SWITCHED", "target": str(tgt)}

    def relocate_backups(self, target: str) -> dict:
        tgt = Path(target).expanduser()
        tgt.mkdir(parents=True, exist_ok=True)
        self._switch_component_marker("backups", str(tgt))
        return {"status": "SWITCHED", "target": str(tgt)}

    def _switch_component_marker(self, component: str, new_path: str) -> None:
        marker = self.root / WORKSPACE_FILE
        if not marker.exists():
            raise StorageUnavailableError(f"WORKSPACE_MARKER_MISSING:{marker}")
        data = self.read_marker(marker)
        data[_MARKER_KEYS[component]] = str(Path(new_path).expanduser())
        atomic_write_json(marker, data)

    def mark_database_created(self, schema_version: str = WORKSPACE_SCHEMA_VERSION) -> dict:
        """Record that this workspace has owned a database. From now on a
        missing database file means loss, not a fresh workspace, so it can never
        be quietly replaced by an empty one.

        GAP-E31：`init_db()` 每次启动都会调用这里，而原先它把
        `database_created_at` 无条件写成 `now()` —— 于是一个早就存在的库，
        每次开机就被重新声称"创建于刚才"。保护语义（"曾经有过库"）与
        时间语义是两件事：戳只在第一次写，之后保持不动。
        """
        marker = self.root / WORKSPACE_FILE
        data = self.read_marker(marker)
        paths = self.paths(self._marker_components(data))
        if not Path(paths.database).exists():
            raise FileNotFoundError(f"cannot stamp database that does not exist: {paths.database}")
        previous = data.get("database_created_at")
        data["database_created_at"] = previous or datetime.now(timezone.utc).isoformat()
        data["schema_version"] = schema_version
        atomic_write_json(marker, data)
        return {"status": "ALREADY_STAMPED" if previous else "STAMPED",
                "database_created_at": data["database_created_at"],
                "restamped": bool(previous),
                "schema_version": schema_version, "database": str(paths.database)}

    # ---------------------------------------------------------------------- backup
    def create_backup(self, reason: str, app_version: str = "unknown") -> dict:
        paths = self.paths()
        backups = Path(paths.backups)
        backups.mkdir(parents=True, exist_ok=True)
        db = Path(paths.database)
        if not db.exists():
            raise FileNotFoundError(f"database missing: {db}")
        self.checkpoint_database(str(db))
        stamp = _utc_stamp()
        dest = backups / f"hcis-{stamp}.sqlite"
        src_conn = sqlite3.connect(str(db))
        dst_conn = sqlite3.connect(str(dest))
        try:
            src_conn.backup(dst_conn)
        finally:
            src_conn.close()
            dst_conn.close()
        fsync_path(dest)
        data = self.read_marker(self.root / WORKSPACE_FILE)
        meta = {"backup_path": str(dest), "sha256": sha256_file(dest), "app_version": app_version,
                "schema_version": data.get("schema_version", WORKSPACE_SCHEMA_VERSION),
                "workspace_id": data.get("workspace_id"), "timestamp": stamp, "reason": reason,
                "size_bytes": dest.stat().st_size}
        atomic_write_json(backups / f"hcis-{stamp}.manifest.json", meta)
        return meta

    def restore_backup(self, backup_path: str) -> dict:
        src = Path(backup_path)
        if not src.exists():
            raise FileNotFoundError(f"backup missing: {src}")
        digest = sha256_file(src)
        manifests = sorted(src.parent.glob("hcis-*.manifest.json"))
        for manifest in manifests:
            try:
                payload = json.loads(manifest.read_text(encoding="utf-8"))
            except (json.JSONDecodeError, OSError):
                continue
            if payload.get("backup_path") == str(src) and payload.get("sha256") != digest:
                raise RuntimeError(f"backup checksum mismatch: expected={payload['sha256']} actual={digest}")
        con = sqlite3.connect(sqlite_uri(str(src), "ro"), uri=True)
        try:
            integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
        finally:
            con.close()
        if integrity != "ok":
            raise RuntimeError(f"backup fails integrity_check: {integrity}")
        paths = self.paths()
        db = Path(paths.database)
        db.parent.mkdir(parents=True, exist_ok=True)
        pre = db.parent / f"hcis.before_restore.{_utc_stamp()}.sqlite"
        if db.exists():
            shutil.copyfile(db, pre)
        con_src = sqlite3.connect(str(src))
        con_dst = sqlite3.connect(str(db))
        try:
            con_src.backup(con_dst)
        finally:
            con_src.close()
            con_dst.close()
        fsync_path(db)
        return {"status": "RESTORED", "database": str(db), "previous_kept_at": str(pre), "sha256": digest}
