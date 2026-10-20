"""Shared pytest fixtures.

Every test that needs a database gets an isolated workspace on a temp directory
with its own engine, so no test can touch a real user workspace and no test
depends on process-global state.
"""
from __future__ import annotations

import hashlib
import json
import os
import uuid
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker


def pointer_snapshot(real_path: Path) -> dict:
    """受保护的机器全局状态的**可比较快照**：文件字节摘要 + 目录清单 + 存在性。

    只比 app.json 一个文件是不够的：`save()` 之外的路径还会在配置目录里落日志/缓存类文件。
    指针本来不存在时必须记成 NOT_PRESENT，且不许为了测试去创建它。
    """
    digest = None
    if real_path.is_file():
        digest = hashlib.sha256(real_path.read_bytes()).hexdigest()
    cfg_dir = real_path.parent
    listing = {}
    if cfg_dir.is_dir():
        for p in sorted(cfg_dir.iterdir()):
            if p.is_file():
                try:
                    listing[p.name] = f"{p.stat().st_size}:{hashlib.sha256(p.read_bytes()).hexdigest()[:12]}"
                except OSError as exc:
                    listing[p.name] = f"unreadable:{type(exc).__name__}"
    return {"pointer_present": real_path.is_file(),
            "pointer_sha256": digest,
            "config_dir": str(cfg_dir),
            "dir_listing": listing}


@pytest.fixture(scope="session", autouse=True)
def global_pointer_untouched(tmp_path_factory):
    """产品码有四条会写**机器全局**配置指针的路径
    （`StorageRuntime.initialize/adopt/relocate/_record_error` 都调 `save()`），
    而 `app_config.config_dir()` 默认落在 `%APPDATA%\\HCIS\\app.json`。
    只要有一个测试没隔离 `HCIS_APP_CONFIG_DIR`，整套跑完就会把用户自己的指针
    改成 tmp 目录里那个已经消失的测试工作区（2026-10-10 实测发生过：文件里
    `components.database` 指向 `pytest-of-…/test_full_read_returns_real_by0/…`，
    `storage_state=IDENTITY_MISMATCH`，是 `_record_error` 写的）。

    本模块开头那句 "no test can touch a real user workspace" 因此必须兑现：
    会话级统一隔离 + 收尾用字节与目录清单比对断言真实状态没被碰过。
    """
    from hcis.storage import app_config

    real_path = app_config.config_path()          # 先按调用方环境解析出"真"路径
    before = pointer_snapshot(real_path)
    isolated = tmp_path_factory.mktemp("全局配置隔离")
    previous = os.environ.get("HCIS_APP_CONFIG_DIR")
    os.environ["HCIS_APP_CONFIG_DIR"] = str(isolated)
    try:
        yield
    finally:
        after = pointer_snapshot(real_path)
        if previous is None:
            os.environ.pop("HCIS_APP_CONFIG_DIR", None)
        else:
            os.environ["HCIS_APP_CONFIG_DIR"] = previous
        assert after == before, (
            "测试改写了机器全局配置状态："
            f"before_present={before['pointer_present']} "
            f"before_sha={before['pointer_sha256']} "
            f"after_present={after['pointer_present']} after_sha={after['pointer_sha256']} "
            f"dir_delta={_delta_keys(before, after)} path={real_path}")


def _delta_keys(before: dict, after: dict) -> list[str]:
    changed = [k for k in set(before["dir_listing"]) | set(after["dir_listing"])
               if before["dir_listing"].get(k) != after["dir_listing"].get(k)]
    return sorted(changed)[:6] or ["(none)"]


def build_engine(db_path: Path):
    """Standalone engine carrying the locked + additive schema (used by tests
    and by subprocess-mode migrations, never the process-global engine)."""
    from hcis.domain.models import Base
    from hcis.domain import models_ext  # noqa: F401  registers additive tables

    db_path.parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(URL.create("sqlite", database=str(db_path)),
                           connect_args={"check_same_thread": False, "timeout": 30}, future=True)
    Base.metadata.create_all(engine)
    from hcis.derived.fts import ensure_fts
    ensure_fts(engine)
    return engine


@pytest.fixture
def workspace(tmp_path: Path) -> dict:
    from hcis.storage.workspace import LocalWorkspaceManager

    root = tmp_path / "历史 workspace 测试"
    mgr = LocalWorkspaceManager(root)
    paths = mgr.create(str(root))
    engine = build_engine(Path(paths.database))
    ws_id = json.loads((root / "workspace.json").read_text(encoding="utf-8"))["workspace_id"]
    yield {"root": root, "paths": paths, "manager": mgr, "engine": engine,
           "workspace_id": ws_id, "session_factory": sessionmaker(bind=engine, expire_on_commit=False)}
    engine.dispose()


@pytest.fixture
def session(workspace):
    s = workspace["session_factory"]()
    try:
        yield s
    finally:
        s.close()


@pytest.fixture
def new_id():
    return lambda: str(uuid.uuid4())
