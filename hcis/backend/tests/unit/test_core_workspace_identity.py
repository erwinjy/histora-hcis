"""Unit: workspace identity is cross-checked three ways (docs/03, Gate G1).

The config pointer, the ``workspace.json`` marker and the ``hcis_meta`` row inside
the database must agree. Each leg is broken on purpose and the refusal asserted,
then repaired and the allow path re-asserted — a check that only fires once is
not a cross-check.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.core.enums_ext import StorageState  # noqa: E402
from hcis.core.ids import det_id  # noqa: E402
from hcis.domain.models_ext import HcisMeta  # noqa: E402
from hcis.storage.runtime import StorageRuntime  # noqa: E402
from hcis.storage.workspace import LocalWorkspaceManager, StorageUnavailableError  # noqa: E402

runtime_env = extra.runtime_env
db = extra.db


def _config(runtime_env) -> dict:
    return json.loads((runtime_env["config_dir"] / "app.json").read_text(encoding="utf-8"))


def test_config_marker_and_database_agree_by_default(runtime_env):
    cfg = _config(runtime_env)
    marker = json.loads((runtime_env["root"] / "workspace.json").read_text(encoding="utf-8"))
    assert cfg["workspace_id"] == marker["workspace_id"] == runtime_env["workspace_id"]
    from hcis.core.db import read_meta, session_scope
    with session_scope() as session:
        assert read_meta(session)["workspace_id"] == marker["workspace_id"]
    resolved = StorageRuntime(cfg).resolve(force=True)
    assert resolved.state == StorageState.READY.value, resolved.problems


def test_tampered_config_workspace_id_is_rejected_then_accepted(runtime_env):
    good = _config(runtime_env)
    tampered = dict(good)
    tampered["workspace_id"] = det_id("workspace", "not-mine")
    runtime = StorageRuntime(tampered)
    resolved = runtime.resolve(force=True)
    assert resolved.state == StorageState.IDENTITY_MISMATCH.value, resolved.problems
    assert "DB_WORKSPACE_ID_MISMATCH" in resolved.problems, resolved.problems
    assert "MARKER_WORKSPACE_ID_MISMATCH" in resolved.problems, resolved.problems
    with pytest.raises(StorageUnavailableError, match="STORAGE_UNAVAILABLE"):
        runtime.require()
    # allow path again once the pointer is corrected
    ok = StorageRuntime(good).resolve(force=True)
    assert ok.state == StorageState.READY.value, ok.problems


def test_database_row_disagreeing_with_the_marker_is_rejected(runtime_env):
    """Even with a perfect config, a database that came from another workspace is
    refused — that is the case a copy-pasted ``hcis.db`` would hit."""
    from hcis.core.db import session_scope
    with session_scope() as session:
        row = session.get(HcisMeta, "workspace_id")
        row.value = det_id("workspace", "stale-db")
        session.commit()

    manager = LocalWorkspaceManager(runtime_env["root"])
    marker = json.loads((runtime_env["root"] / "workspace.json").read_text(encoding="utf-8"))
    verification = manager.verify(marker["workspace_id"])
    assert verification["status"] == StorageState.IDENTITY_MISMATCH.value, verification
    assert "DB_WORKSPACE_ID_MISMATCH" in verification["problems"], verification["problems"]
    assert verification["db_workspace_id"] == det_id("workspace", "stale-db")

    runtime = StorageRuntime(_config(runtime_env))
    with pytest.raises(StorageUnavailableError):
        runtime.require()

    # and the repair direction: writing the true id back makes it usable again
    with session_scope() as session:
        session.get(HcisMeta, "workspace_id").value = marker["workspace_id"]
        session.commit()
    assert runtime.resolve(force=True).state == StorageState.READY.value


def test_stamp_identity_refuses_to_overwrite_a_different_workspace(tmp_path, monkeypatch):
    config_dir = tmp_path / "cfg"
    config_dir.mkdir()
    monkeypatch.setenv("HCIS_APP_CONFIG_DIR", str(config_dir))
    with extra.fresh_runtime(tmp_path, monkeypatch, root_name="身份 校驗") as env:
        from hcis.core.db import read_meta, session_scope, stamp_identity
        with session_scope() as session:
            recorded = read_meta(session)["workspace_id"]
        assert recorded == env["workspace_id"], "init_db must stamp the real workspace id"

        with session_scope() as session:
            with pytest.raises(StorageUnavailableError, match="DB_WORKSPACE_ID_MISMATCH"):
                stamp_identity(session, "workspace-B", "0002", "0.2.0")
        with session_scope() as session:
            assert read_meta(session)["workspace_id"] == recorded, "a refused stamp must not write"

        # allow path: re-stamping the same identity is idempotent
        with session_scope() as session:
            stamp_identity(session, recorded, "0002", "0.2.0")
            meta = read_meta(session)
        assert meta["workspace_id"] == recorded and meta["app_version"] == "0.2.0"


def test_marker_component_paths_conflict_is_caught_on_reopen(tmp_path, monkeypatch):
    """Re-opening a workspace with different component roots must raise, not
    silently point the vault at a second folder."""
    config_dir = tmp_path / "cfg"
    config_dir.mkdir()
    monkeypatch.setenv("HCIS_APP_CONFIG_DIR", str(config_dir))
    root = tmp_path / "歷史 組件"
    manager = LocalWorkspaceManager(root)
    manager.create(str(root))
    other = tmp_path / "另一個 vault"
    with pytest.raises(RuntimeError, match="WORKSPACE_COMPONENT_CONFLICT"):
        manager.create(str(root), components={"source_vault": str(other)})
    # allow path: reopening with the recorded components is fine
    paths = manager.create(str(root))
    assert Path(paths.source_vault).parent == root


def test_no_pointer_cannot_serve_a_foreign_database(tmp_path, runtime_env):
    """The one-directional hole: every earlier test handed ``verify()`` an expected id.

    Reproduced state: ``HCIS_WORKSPACE_ROOT`` names a workspace whose marker is new,
    while its database component still points at another workspace's file, and no
    pointer/config supplied an expectation. ``verify()`` used to skip the comparison
    in that case, so ``GET /api/storage/status`` answered READY with the foreign
    database's rows while the startup path had already logged the mismatch.
    """
    from hcis.core.db import read_meta, session_scope

    with session_scope() as session:
        original_id = read_meta(session)["workspace_id"]
    db_a = Path(runtime_env["db_path"])
    vault_a = Path(runtime_env["vault"])

    root_b = tmp_path / "历史 workspace B"
    manager_b = LocalWorkspaceManager(root_b)
    manager_b.create(str(root_b), components={
        "database": str(db_a), "source_vault": str(vault_a),
        "derived": str(tmp_path / "derived_b"), "cache": str(tmp_path / "cache_b"),
        "logs": str(tmp_path / "logs_b"), "backups": str(tmp_path / "backups_b")})
    marker_b = json.loads((root_b / "workspace.json").read_text(encoding="utf-8"))
    assert marker_b["workspace_id"] != original_id, marker_b

    verification = manager_b.verify()          # no expectation passed in
    assert verification["status"] == StorageState.IDENTITY_MISMATCH.value, verification
    assert "DB_WORKSPACE_ID_MISMATCH" in verification["problems"], verification["problems"]
    assert verification["db_workspace_id"] == original_id

    # calibration in the other direction: the same call on a self-consistent workspace
    # must stay clean, otherwise the new comparison would just be a blanket refusal.
    manager_a = LocalWorkspaceManager(runtime_env["root"])
    clean = manager_a.verify()
    assert clean["status"] != StorageState.IDENTITY_MISMATCH.value, clean
    assert "DB_WORKSPACE_ID_MISMATCH" not in clean["problems"], clean["problems"]
