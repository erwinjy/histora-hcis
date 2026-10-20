"""Application-level storage configuration.

Lives outside the workspace (``%APPDATA%/HCIS`` on Windows, ``$XDG_CONFIG_HOME``
or ``~/.config`` elsewhere) and only *points at* a workspace, because the whole
point of the spec is that the workspace can be moved, renamed by drive letter,
or unplugged while the pointer must survive.
"""
from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path


CONFIG_SCHEMA = 1


def config_dir() -> Path:
    override = os.environ.get("HCIS_APP_CONFIG_DIR")
    if override:
        return Path(override).expanduser().resolve()
    appdata = os.environ.get("APPDATA")
    if appdata:
        return Path(appdata) / "HCIS"
    return Path.home() / ".config" / "hcis"


def config_path() -> Path:
    return config_dir() / "app.json"


def default_config() -> dict:
    return {
        "schema": CONFIG_SCHEMA,
        "first_run_complete": False,
        "workspace_root": None,
        "workspace_id": None,
        "components": {},
        "storage_state": "NOT_INITIALIZED",
        "last_storage_error": None,
    }


def load() -> dict:
    """Read the pointer file. Corrupt content is reported, never silently
    replaced, because that is exactly how a user would end up staring at an
    empty library believing their data was gone."""
    p = config_path()
    if not p.exists():
        return default_config()
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        raise RuntimeError(f"APP_CONFIG_UNREADABLE:{p}:{exc}") from exc
    merged = default_config()
    merged.update(data or {})
    return merged


def save(cfg: dict) -> Path:
    """Atomic replace so a crash mid-write cannot destroy the pointer."""
    p = config_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix="app.", suffix=".json.tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, ensure_ascii=False, indent=2)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, p)
    except Exception:
        Path(tmp).unlink(missing_ok=True)
        raise
    return p


def reset() -> None:
    config_path().unlink(missing_ok=True)
