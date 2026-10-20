r"""F13-A 抓出来的健壮性缺陷：`/api/gates` 不许因为路径形状而 500。

实测经过：我给"空工作区"用了 MSYS 风格根（`\tmp\tmp.xxx\ws`），于是
`storage.components.database` 是相对路径，`Path(db).as_uri()` 抛
`ValueError: relative path can't be expressed as a file URI`，而那一支只接
`sqlite3.Error` ⇒ `/api/gates` 整个 500，浏览器里 12 屏每屏一条 console error。
门禁自己崩了不许被读成"检查过了"，也不许把状态条别的格子一起带走。

两条测试方向相反：
  * 相对路径 ⇒ 不抛、`database_readable` 给 NOT_MEASURED 并写明原因，且六行齐全
  * 绝对路径 ⇒ 真实读数（SUCCEEDED + 当场数出的表数），防止"修红"修成永不报数
"""
from __future__ import annotations

import sqlite3
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

BACKEND = Path(__file__).resolve().parents[2]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from hcis.api.routes import gates as G  # noqa: E402

RUNTIME_ROWS = {"storage_ready", "database_readable", "optional_routers",
                "adapters", "job_queue", "model_runtime"}


class _FakeRuntime:
    """只替代 `get_runtime()`：runtime_gates 从它的 .status() 取工作区读数。"""

    def __init__(self, database: str):
        self._db = database
        self.config = {"workspace_root": str(Path(database).parent.parent), "workspace_id": "ws-f"}

    def status(self):
        return {"state": "READY", "workspace_id": "ws-f", "free_bytes": 1024 ** 3,
                "components": {"database": self._db,
                               "source_vault": str(Path(self._db).parent)},
                "warnings": [], "problems": []}

    def resolve(self, force: bool = False):
        return SimpleNamespace(state="READY", usable=True,
                               paths=SimpleNamespace(database=self._db))


def test_relative_database_path_reports_not_measured_instead_of_500(monkeypatch):
    rows = None
    try:
        monkeypatch.setattr("hcis.storage.runtime.get_runtime",
                            lambda reload=False: _FakeRuntime(r"relative\ws\database\hcis.db"))
        rows = G.runtime_gates()          # 修复前：这里直接抛 ValueError
    except ValueError as exc:             # noqa: PERF203
        raise AssertionError(f"门禁仍然把相对路径当异常抛给调用方：{exc}") from exc
    assert rows is not None
    names = {r["gate"] for r in rows}
    assert RUNTIME_ROWS <= names, f"其他格子被一起吞掉了：{sorted(names)}"
    row = next(r for r in rows if r["gate"] == "database_readable")
    assert row["status"] == "NOT_MEASURED", row
    assert "绝对路径" in (row.get("reason") or ""), row


def test_absolute_database_path_still_measures_real_numbers(monkeypatch):
    with tempfile.TemporaryDirectory() as d:
        dbp = Path(d) / "database" / "hcis.db"
        dbp.parent.mkdir(parents=True, exist_ok=True)
        con = sqlite3.connect(dbp)
        con.execute("create table probe_marker(x)")
        con.commit()
        con.close()
        monkeypatch.setattr("hcis.storage.runtime.get_runtime",
                            lambda reload=False: _FakeRuntime(str(dbp)))
        rows = G.runtime_gates()
        row = next(r for r in rows if r["gate"] == "database_readable")
        assert row["status"] in {"SUCCEEDED", "DEGRADED"}, row
        count = (row.get("detail") or {}).get("table_count")
        assert isinstance(count, int) and count >= 1, row
        # 表数是真的数出来的：这张库只有我建的那一张表
        assert count == 1, row
