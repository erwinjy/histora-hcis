"""Unit: storage first-run state machine and the "no silent empty database" rule.

docs/03, Gate G1. The four states are asserted in order on one workspace, and
every refusal is checked to leave *no* new database file behind.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.core.enums_ext import StorageState  # noqa: E402
from hcis.storage.runtime import StorageRuntime, get_runtime, reset_runtime  # noqa: E402
from hcis.storage.workspace import LocalWorkspaceManager, StorageUnavailableError  # noqa: E402

BLANK = {"first_run_complete": False, "workspace_root": None, "components": {}, "workspace_id": None}


def test_state_machine_not_initialized_to_ready_to_unavailable(tmp_path, monkeypatch):
    from hcis.core.db import dispose_for_relocation, init_db

    config_dir = tmp_path / "配置"
    config_dir.mkdir()
    monkeypatch.setenv("HCIS_APP_CONFIG_DIR", str(config_dir))
    monkeypatch.delenv("HCIS_WORKSPACE_ROOT", raising=False)
    reset_runtime()
    root = tmp_path / "历史 工作区"

    # 1. nothing configured -> NOT_INITIALIZED, and starting must not create anything
    runtime = StorageRuntime(dict(BLANK))
    resolved = runtime.resolve()
    assert resolved.state == StorageState.NOT_INITIALIZED.value, resolved
    assert resolved.usable is False
    with pytest.raises(StorageUnavailableError, match="FIRST_RUN_WORKSPACE_SELECTION_REQUIRED"):
        runtime.require()
    assert not root.exists(), "refusing to start must not create the user's workspace by accident"

    # 2. marker exists, no database yet -> the only legitimate "go and create it" state
    manager = LocalWorkspaceManager(root)
    paths = manager.create(str(root))
    pending = StorageRuntime({"first_run_complete": False, "workspace_root": str(root),
                              "components": {}, "workspace_id": None})
    resolved = pending.resolve()
    assert resolved.state == StorageState.READY_FOR_INITIALIZATION.value, resolved.problems
    assert resolved.db_state == "NOT_YET_CREATED"
    assert resolved.usable and resolved.ready
    assert Path(pending.require().paths.database) == Path(paths.database)
    assert not Path(paths.database).exists(), "resolve() itself must not create the file"

    # 3. database created and stamped -> READY, reached the way the app reaches it
    monkeypatch.setenv("HCIS_WORKSPACE_ROOT", str(root))
    reset_runtime()
    info = init_db()
    assert info["status"] == "READY"
    reset_runtime()
    assert get_runtime().resolve(force=True).state == StorageState.READY.value
    assert get_runtime().require().ready

    # 4. the database disappears after it once existed -> STORAGE_UNAVAILABLE
    database = Path(info["database"])
    dispose_for_relocation()
    database.rename(database.with_suffix(".db.moved"))
    reset_runtime()
    resolved = get_runtime().resolve(force=True)
    assert resolved.state == StorageState.STORAGE_UNAVAILABLE.value, resolved.problems
    assert resolved.db_state == "MISSING_AFTER_CREATION"
    assert "DATABASE_FILE_MISSING" in resolved.problems, resolved.problems
    with pytest.raises(StorageUnavailableError, match="DATABASE_FILE_MISSING") as excinfo:
        get_runtime().require()
    assert excinfo.value.detail["allowed_actions"] == [
        "RETRY", "LOCATE_EXISTING_WORKSPACE", "CHOOSE_NEW_LOCATION", "RESTORE_BACKUP"]
    assert not database.exists(), "require() must never hand back a fresh empty database"
    assert not database.with_suffix(".db-wal").exists()
    reset_runtime()


def test_missing_workspace_root_is_unavailable_not_recreated(tmp_path, monkeypatch):
    config_dir = tmp_path / "cfg"
    config_dir.mkdir()
    monkeypatch.setenv("HCIS_APP_CONFIG_DIR", str(config_dir))
    gone = tmp_path / "未挂载 磁盘" / "历史 工作区"
    runtime = StorageRuntime({"first_run_complete": True, "workspace_root": str(gone),
                              "components": {}, "workspace_id": "ws-1", "storage_state": "READY"})
    resolved = runtime.resolve()
    assert resolved.state == StorageState.STORAGE_UNAVAILABLE.value, resolved.problems
    assert resolved.problems == ["WORKSPACE_ROOT_MISSING"], resolved.problems
    with pytest.raises(StorageUnavailableError):
        runtime.require()
    assert not gone.exists(), "a lost drive must not be 'fixed' by making an empty folder"
    assert not list(gone.parent.glob("*")), "no side directories either"


def test_marker_present_but_corrupt_is_reported_not_replaced(tmp_path, monkeypatch):
    config_dir = tmp_path / "cfg2"
    config_dir.mkdir()
    monkeypatch.setenv("HCIS_APP_CONFIG_DIR", str(config_dir))
    root = tmp_path / "历史 标记坏掉"
    LocalWorkspaceManager(root).create(str(root))
    (root / "workspace.json").write_text("{ this is not json", encoding="utf-8")
    runtime = StorageRuntime({"first_run_complete": True, "workspace_root": str(root),
                              "components": {}, "workspace_id": "ws-2"})
    with pytest.raises(StorageUnavailableError, match="WORKSPACE_MARKER_CORRUPT"):
        runtime.resolve()
    assert not (root / "database" / "hcis.db").exists()


def test_locate_existing_reattaches_a_moved_workspace(tmp_path, monkeypatch):
    """A drive-letter/path change is the documented reason locate() exists."""
    config_dir = tmp_path / "cfg3"
    config_dir.mkdir()
    monkeypatch.setenv("HCIS_APP_CONFIG_DIR", str(config_dir))
    root = tmp_path / "移動前 历史 工作区"
    manager = LocalWorkspaceManager(root)
    manager.create(str(root))
    marker_id = json.loads((root / "workspace.json").read_text(encoding="utf-8"))["workspace_id"]

    runtime = StorageRuntime(dict(BLANK))
    resolved = runtime.locate_existing(str(root))
    assert resolved.state == StorageState.READY_FOR_INITIALIZATION.value, resolved.problems
    assert resolved.workspace_id == marker_id
    saved = json.loads((config_dir / "app.json").read_text(encoding="utf-8"))
    assert saved["workspace_id"] == marker_id and saved["first_run_complete"] is True
    # locate() never creates a database on its own
    assert not Path(resolved.paths.database).exists()


def test_locate_refuses_a_non_workspace_directory(tmp_path, monkeypatch):
    config_dir = tmp_path / "cfg4"
    config_dir.mkdir()
    monkeypatch.setenv("HCIS_APP_CONFIG_DIR", str(config_dir))
    fake = tmp_path / "只是 一個文件夾"
    fake.mkdir()
    runtime = StorageRuntime(dict(BLANK))
    with pytest.raises(StorageUnavailableError, match="WORKSPACE_MARKER_MISSING"):
        runtime.locate_existing(str(fake))
    assert not (fake / "database").exists()
    assert not (fake / "source_vault").exists()
