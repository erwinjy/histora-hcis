"""Adversarial items 14, 15, 16 — Chinese paths, lost drives, and failed relocation.

Gate G1 / docs/03. The three failure modes that lose user data are: a path the
database cannot open, a drive that vanishes, and a relocation that dies halfway.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.core.enums_ext import StorageState  # noqa: E402
from hcis.storage.runtime import StorageRuntime, get_runtime, reset_runtime  # noqa: E402
from hcis.storage.workspace import (LocalWorkspaceManager, StorageUnavailableError,  # noqa: E402
                                   sqlite_uri)

db = extra.db
runtime_env = extra.runtime_env


@pytest.fixture
def off_system(request, monkeypatch):
    """A workspace on this checkout's own drive, named in Chinese with spaces.

    Item 14 asks for a *non-system* path. pytest's ``tmp_path`` lives under
    ``%LOCALAPPDATA%``, so asserting "not on the system path" against it can only
    ever be false — this fixture puts the workspace next to the code instead, and
    skips honestly when the checkout itself sits on the system drive.
    """
    import shutil
    import time
    import uuid as _uuid

    base = Path(__file__).resolve().parents[2] / ".test-workspaces" / f"run-{_uuid.uuid4().hex[:8]}"
    base.mkdir(parents=True, exist_ok=True)
    try:
        with extra.fresh_runtime(base, monkeypatch, root_name="历史 工作区 adversarial") as env:
            root = env["root"]
            if root.drive.upper() == Path.home().drive.upper():
                pytest.skip(f"this checkout is on the system drive ({root.drive}); item 14's "
                            "non-system-drive half cannot be measured here")
            from hcis.core.db import session_scope
            with session_scope() as session:
                try:
                    yield {**env, "session": session}
                finally:
                    session.rollback()
    finally:
        # only after fresh_runtime has disposed the engine: an open WAL handle makes
        # the delete fail on Windows and leaves a workspace tree behind
        for _ in range(5):
            shutil.rmtree(base, ignore_errors=True)
            if not base.exists():
                break
            time.sleep(0.2)


# --------------------------------------------------------------------------- #
# item 14 — the whole workspace lives on a Chinese, non-system path
# --------------------------------------------------------------------------- #
def test_database_on_a_chinese_non_system_path_round_trips(off_system):
    from hcis.core.db import get_engine, health

    runtime_env, db = off_system, off_system["session"]
    root = runtime_env["root"]
    assert "历史" in str(root) and "adversarial" in str(root)
    assert not str(root).startswith(str(Path.home() / "AppData")), "must not sit on the system path"
    assert root.drive.upper() != Path.home().drive.upper(), str(root)

    imported = extra.ingest_text(db, root, "崇禎二年十一月己巳，京師戒嚴。", "中國路徑測試.txt",
                                 title="中國路徑")
    extra.run_pipeline(db, imported["source_version_id"], stages=["PARSE", "SEGMENT", "CLAIM"])

    report = health()
    assert report["status"] == "READY", report
    assert report["integrity"] == "ok", report
    assert report["counts"]["claims"] >= 1, report["counts"]

    # reopen by URI in read-only mode the way the workspace manager does
    with sqlite3.connect(sqlite_uri(str(runtime_env["db_path"]), "ro"), uri=True) as conn:
        title = conn.execute("SELECT canonical_title FROM sources").fetchone()[0]
        quote = conn.execute("SELECT json_extract(object_json, '$.quote') FROM claims LIMIT 1").fetchone()[0]
    assert title == "中國路徑"
    assert "崇禎二年" in quote, quote
    assert get_engine().url.database.endswith("hcis.db")


def test_vault_bytes_survive_a_chinese_path_with_spaces(runtime_env, db):
    from hcis.services.source_vault import SourceVaultService

    exotic = runtime_env["root"] / "子目錄 與空格"
    imported = extra.ingest_text(db, exotic, "聞京師圍。", "史料 名字很長 带空格.txt", title="生僻 路徑")
    stored = Path(imported["vault_path"])
    assert stored.exists(), stored
    assert " " in str(stored) and any(ord(ch) > 0x2FFF for ch in str(stored))
    check = SourceVaultService(db, exotic).assert_untouched(imported["source_version_id"])
    assert check["outcome"] == "MATCH", check


# --------------------------------------------------------------------------- #
# item 15 — the drive disappears
# --------------------------------------------------------------------------- #
def test_lost_drive_reports_storage_unavailable_and_never_an_empty_db(runtime_env, db):
    from hcis.core.db import dispose_for_relocation, init_db, new_session

    database = Path(runtime_env["db_path"])
    # simulate an unplugged volume: the file is gone but the workspace once had it
    dispose_for_relocation()
    database.rename(database.with_suffix(".db.on_the_lost_drive"))
    reset_runtime()
    resolved = get_runtime().resolve(force=True)
    assert resolved.state == StorageState.STORAGE_UNAVAILABLE.value, resolved.problems
    assert "DATABASE_FILE_MISSING" in resolved.problems

    with pytest.raises(StorageUnavailableError, match="STORAGE_UNAVAILABLE"):
        get_runtime().require()
    with pytest.raises(StorageUnavailableError):
        new_session()
    assert not database.exists(), "no empty database may be minted behind the user's back"

    # the vault bytes are unreachable too, so writes must be refused rather than
    # silently re-importing an empty library — and there is no fallback temp vault
    from hcis.services.source_vault import SourceVaultService
    with pytest.raises(StorageUnavailableError):
        SourceVaultService(db)
    with pytest.raises(StorageUnavailableError):
        get_runtime().vault_path()


def test_health_endpoint_reports_the_loss_and_the_allowed_actions(runtime_env):
    from hcis.core.db import dispose_for_relocation, health

    database = Path(runtime_env["db_path"])
    dispose_for_relocation()
    database.rename(database.with_suffix(".db.gone"))
    reset_runtime()
    report = health()
    assert report["status"] == StorageState.STORAGE_UNAVAILABLE.value, report
    assert "LOCATE_EXISTING_WORKSPACE" in report["allowed_actions"], report


# --------------------------------------------------------------------------- #
# item 16 — relocation fails halfway; the old database stays valid and configured
# --------------------------------------------------------------------------- #
def test_failed_relocation_keeps_the_old_database_valid_and_configured(runtime_env, db):
    from hcis.core.db import health, session_scope
    from hcis.services.source_vault import SourceVaultService

    imported = extra.ingest_text(db, runtime_env["root"], "崇禎十七年三月，京師陷。", "原版.txt",
                                 title="原版")
    version_id = imported["source_version_id"]
    before = health()
    assert before["status"] == "READY" and before["counts"]["source_versions"] == 1, before

    manager = LocalWorkspaceManager(runtime_env["root"])
    target = runtime_env["root"] / "new_location" / "hcis.db"
    # force a failure *after* the copy: the target already exists as a foreign file
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(b"an unrelated sqlite file that is not our schema")

    outcome = manager.relocate_database(str(target))
    assert outcome["status"] == "FAILED_ROLLED_BACK", outcome
    assert outcome["old_database_remains_valid"] is True, outcome
    assert Path(outcome["config_still_points_to"]) == Path(runtime_env["db_path"]), outcome
    assert Path(runtime_env["db_path"]).exists()

    reset_runtime()
    after = health()
    assert after["status"] == "READY", after
    assert after["integrity"] == "ok", after
    with session_scope() as session:
        assert SourceVaultService(session).assert_untouched(version_id)["outcome"] == "MATCH"
        assert session.query(__import__("hcis.domain.models", fromlist=["SourceVersion"]).SourceVersion).count() == 1
    marker = json.loads((runtime_env["root"] / "workspace.json").read_text(encoding="utf-8"))
    assert Path(marker["database_relative_or_absolute_path"]) == Path(runtime_env["db_path"]), marker


def test_successful_relocation_moves_the_pointer_and_keeps_identity(runtime_env, db):
    from hcis.core.db import session_scope
    from hcis.services.source_vault import SourceVaultService

    imported = extra.ingest_text(db, runtime_env["root"], "聞賊衆十萬。", "遷移.txt", title="遷移測試")
    manager = LocalWorkspaceManager(runtime_env["root"])
    target = runtime_env["root"] / "新位置 資料庫" / "hcis.db"
    outcome = manager.relocate_database(str(target))
    assert outcome["status"] == "SUCCEEDED", outcome
    assert outcome["integrity"] == "ok"
    assert outcome["workspace_id"] == runtime_env["workspace_id"], "identity must survive the copy"
    assert Path(outcome["old_database_retained"]).exists(), "the good copy is never deleted by success"

    marker = json.loads((runtime_env["root"] / "workspace.json").read_text(encoding="utf-8"))
    assert Path(marker["database_relative_or_absolute_path"]) == target
    with session_scope() as session:
        assert SourceVaultService(session).assert_untouched(imported["source_version_id"])["outcome"] == "MATCH"


def test_relocate_refuses_a_missing_source_database(tmp_path):
    root = tmp_path / "空 工作區"
    manager = LocalWorkspaceManager(root)
    manager.create(str(root))
    with pytest.raises(FileNotFoundError):
        manager.relocate_database(str(root / "其他地方" / "hcis.db"))
    assert not (root / "其他地方").exists() or not (root / "其他地方" / "hcis.db").exists()
