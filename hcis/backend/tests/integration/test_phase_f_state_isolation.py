"""F8：机器全局状态不许被测试改动（RC0 Release Gate）。

起因（实测，不是推测）：2026-10-10 用户机器上的 `%APPDATA%\\HCIS\\app.json`
被自己的测试套件改写 —— `components.database` 指向
`Temp\\pytest-of-…\\test_full_read_returns_real_by0\\历史 workspace 测试\\…`，
`storage_state=IDENTITY_MISMATCH`（`_record_error` 那次写的）。
产品侧有四条路径都会 `save()` 到同一个全局文件：
`StorageRuntime.initialize / adopt / relocate / _record_error`。
所以隔离必须是**会话级**的，而不是"每个测试记得自己设 env"。

本文件测四件事，方向都齐全：
1. 隔离现在确实生效：解析出来的配置目录 != 用户真实目录，且指向会话 temp。
2. 走一遍真实写路径 ⇒ 用户状态逐字节不变（原本不存在则**仍然不存在**，不许为了测试创建它）。
3. 红校准：对被保护文件故意改 3 字节 ⇒ 快照比对必须报不一致（否则守卫是装饰品），
   恢复之后必须重新一致。校准只在 scratch 副本上做，绝不碰用户真文件。
4. 写入确实落在了隔离目录（证明第 2 条不是因为"什么都没发生"而通过）。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

BACKEND = Path(__file__).resolve().parents[2]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))   # backend/tests
from conftest import pointer_snapshot  # noqa: E402  量具与守卫共用同一个取数函数

from hcis.storage import app_config  # noqa: E402
from hcis.storage.runtime import StorageRuntime, reset_runtime  # noqa: E402


def real_pointer_path() -> Path:
    """按**未被隔离的用户环境**解析真实路径：临时摘掉 env 再算，读完立刻装回。"""
    saved = os.environ.pop("HCIS_APP_CONFIG_DIR", None)
    try:
        return app_config.config_path()
    finally:
        if saved is not None:
            os.environ["HCIS_APP_CONFIG_DIR"] = saved


# ---------------------------------------------------------------- 1
def test_isolation_is_active_and_points_at_temp():
    isolated = os.environ.get("HCIS_APP_CONFIG_DIR")
    assert isolated, "会话级隔离没生效：HCIS_APP_CONFIG_DIR 未设置"
    assert Path(isolated).is_dir()
    assert app_config.config_path().parent == Path(isolated).resolve(), \
        "产品解析出的配置目录不是隔离目录"
    assert app_config.config_path() != real_pointer_path(), \
        "隔离目录与用户真实指针重合 ⇒ 本套测试其实在写用户状态"


# ---------------------------------------------------------------- 2 + 4
def test_all_four_global_write_paths_leave_user_state_untouched(tmp_path):
    real = real_pointer_path()
    before = pointer_snapshot(real)
    isolated = Path(os.environ["HCIS_APP_CONFIG_DIR"])

    root = tmp_path / "身分 工作區"
    cfg = dict(app_config.default_config())
    cfg.update({"first_run_complete": False, "workspace_root": None, "storage_state": "NOT_INITIALIZED"})
    rt = StorageRuntime(cfg)

    wrote_anything = False
    # (a) initialize —— 第一条公开写路径
    rt.initialize(str(root))
    wrote_anything = True
    # (b) _record_error —— 出事时也会 save()（当初就是它把用户指针写成 IDENTITY_MISMATCH 的）
    rt._record_error("TEST_SEeded_FAILURE", {"status": "IDENTITY_MISMATCH", "reason": "guard test"})
    # (c) adopt：把一个不属于它的工作区交给它，仍走 save()
    other = tmp_path / "另一份 工作區"
    try:
        rt.adopt(str(other))
    except Exception:  # noqa: BLE001 —— adopt 失败也算走到位，本用例不裁它成败
        pass
    # (d) relocate：对不存在的组件应直接抛，同样在 save 路径上
    try:
        rt.relocate("cache", str(tmp_path / "新缓存"))
    except Exception:  # noqa: BLE001
        pass

    after = pointer_snapshot(real)
    assert after == before, (
        f"测试写到了用户机器全局状态：present {before['pointer_present']}→{after['pointer_present']}, "
        f"sha {before['pointer_sha256']}→{after['pointer_sha256']}, path={real}")
    if not before["pointer_present"]:
        assert not real.exists(), "原本没有指针文件 ⇒ 绝不允许为了测试把它造出来"

    # 第 4 条：证明这些写**真的发生了**，只是落在了隔离目录里
    isolated_pointer = isolated / "app.json"
    assert wrote_anything and isolated_pointer.is_file(), "隔离目录里没出现任何写入痕迹"
    text = isolated_pointer.read_text(encoding="utf-8")
    assert str(root) in text or "IDENTITY_MISMATCH" in text, \
        "隔离指针里没有本次写入的痕迹 ⇒ 上面的比对可能是空转"
    reset_runtime()


# ---------------------------------------------------------------- 3 红校准
def test_red_calibration_the_snapshot_comparison_has_teeth(tmp_path):
    """守卫能不能反对，只能在被保护对象**之外**证：这里用 scratch 副本，
    绝不往用户真文件上写一个字节。"""
    victim = tmp_path / "HCIS" / "app.json"
    victim.parent.mkdir()
    original = b'{"workspace_id": "abc", "components": {"database": "x"}}'
    victim.write_bytes(original)

    snap_a = pointer_snapshot(victim)
    victim.write_bytes(original + b"  \n")          # 3 字节的故意突变
    snap_b = pointer_snapshot(victim)
    assert snap_b != snap_a, "快照比对看不出 3 字节的改动 ⇒ 守卫是装饰品"
    assert snap_b["pointer_sha256"] != snap_a["pointer_sha256"]

    victim.write_bytes(original)                     # 恢复
    snap_c = pointer_snapshot(victim)
    assert snap_c == snap_a, "恢复后应当重新相等，否则守卫只会恒红"


def test_absent_pointer_is_recorded_and_never_created(tmp_path):
    missing = tmp_path / "HCIS-absent" / "app.json"
    snap = pointer_snapshot(missing)
    assert snap["pointer_present"] is False and snap["pointer_sha256"] is None
    assert snap["dir_listing"] == {}
    missing.parent.mkdir()
    (missing.parent / "other.json").write_text("{}", encoding="utf-8")
    assert pointer_snapshot(missing)["pointer_present"] is False, \
        "目录里有别的文件不等于指针存在（不许靠目录存在来判断）"
