"""GAP-E31：`database_created_at` 不许每次开机都被写成"刚刚创建"。

实测经过（Phase F §F15 Desktop 重启门）：同一个桌面实例重启两次后，工作区 marker
的字节变了，逐字段一比只有 `database_created_at` 在动 —— 因为 `init_db()` 每次都调
`mark_database_created()`，而那里无条件 `= now()`。库文件本身一个字节都没变。
这个戳的保护语义（"这个工作区曾经有过库，之后文件不见了就是丢了，不许拿空库顶上"）
是对的；错的是它同时宣称了创建时间。§F6-1 的口径早就说过：不许让时间字段说不实话。

两条测试各管一侧：
  * 第二次戳必须保留第一次的时间（并且明说 ALREADY_STAMPED）
  * 保留下来的戳必须仍然触发保护 —— 删掉库之后不许静默建空库
"""
from __future__ import annotations

import json
import sys
from datetime import datetime, timezone
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[2]
TESTS = Path(__file__).resolve().parents[1]
for _p in (str(BACKEND), str(TESTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import conftest_extra as extra  # noqa: E402
from hcis.storage.workspace import LocalWorkspaceManager  # noqa: E402

runtime_env = extra.runtime_env


def _marker(root: Path) -> dict:
    return json.loads((root / "workspace.json").read_text(encoding="utf-8"))


def test_second_startup_keeps_the_original_creation_time(runtime_env):
    root = Path(runtime_env["root"])
    mgr = LocalWorkspaceManager(root)
    first = _marker(root).get("database_created_at")
    assert first, f"初始化后 marker 里应当已有创建戳：{sorted(_marker(root))}"

    out = mgr.mark_database_created("stamp-test-schema")
    assert out["status"] == "ALREADY_STAMPED", out
    assert out["restamped"] is True, out
    kept = _marker(root).get("database_created_at")
    assert kept == first, f"库没动，创建时间却变了：{first!r} -> {kept!r}"
    # 而且它必须仍是"过去"的时间，不是被顺手刷成未来
    assert datetime.fromisoformat(kept) <= datetime.now(timezone.utc), kept


def test_stamp_is_written_once_and_still_protects_the_missing_database(runtime_env):
    root = Path(runtime_env["root"])
    marker = root / "workspace.json"
    data = _marker(root)
    data.pop("database_created_at", None)
    marker.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8",
                      newline="\n")

    mgr = LocalWorkspaceManager(root)
    out = mgr.mark_database_created("stamp-test-schema")
    assert out["status"] == "STAMPED" and out["restamped"] is False, out
    stamped = _marker(root)["database_created_at"]
    assert abs(datetime.now(timezone.utc)
               - datetime.fromisoformat(stamped)).total_seconds() < 120, stamped

    # 戳留着，库删掉 ⇒ verify 必须说"曾经有库现在没了"，不许静默建一个空库蒙过去
    # （先让产品自己的关连接助手把库放开，否则 Windows 上根本删不掉）
    from hcis.core.db import dispose_for_relocation

    dispose_for_relocation()
    Path(out["database"]).unlink()
    verdict = LocalWorkspaceManager(root).verify()
    assert verdict["db_state"] == "MISSING_AFTER_CREATION", verdict
    assert "DATABASE_FILE_MISSING" in verdict["problems"], verdict
