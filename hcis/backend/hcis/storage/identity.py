"""工作区身份三方核验（Phase E §3，Level B 只读）。

要消灭的状态是"没有量全却宣称一致"。身份有三个**互相独立**的来源：

* config_pointer  —— `%APPDATA%/HCIS/app.json` 里的 `workspace_id`（进程指针）
* workspace_marker —— `<root>/workspace.json` 里的 `workspace_id`（目录自述）
* database_meta    —— 库里 `hcis_meta.workspace_id`（数据自述）

判定只用这三个，且：

* 读到几个就说几个（`measured` / `expected` / `missing`）。
* 没量满 `expected` 时 `consistent` 恒为 **null** —— 不是 true，也不是 false。
  "两个相同"不等于"三方一致"。
* 只有三个都读到且完全相同才给 `MEASURED_MATCH`。
* 任意两个读到的值不同 → `MEASURED_MISMATCH`（哪怕第三个没读到），这是安全信号，
  不能被"部分量测"掩盖掉。

runtime 解析出来的 `workspace_id` 是 marker 的投影（见 `StorageRuntime.resolve`），
所以它作为上下文单列，**不当第四票**。

本模块纯函数不碰磁盘，路由负责把真实值取来；这样八种情形可以在测试里逐一定义。
"""
from __future__ import annotations

from typing import Any

SOURCE_LABELS = {
    "config_pointer": "配置指针 app.json",
    "workspace_marker": "workspace.json 标记",
    "database_meta": "数据库 hcis_meta.workspace_id",
}
INDEPENDENT_SOURCES = ("config_pointer", "workspace_marker", "database_meta")
EXPECTED_SOURCES = len(INDEPENDENT_SOURCES)

VERDICTS = {"MEASURED_MATCH", "MEASURED_MISMATCH", "PARTIALLY_MEASURED", "NOT_MEASURED"}
ROW_STATES = {"MEASURED", "NOT_MEASURED", "FAILED"}


def source_row(key: str, value: str | None, *, reason: str | None = None,
               evidence: dict[str, Any] | None = None) -> dict[str, Any]:
    """一条来源的读数。value 为空就是没量到，绝不拿'看起来对得上'顶替。"""
    if key not in SOURCE_LABELS:
        raise ValueError(f"UNKNOWN_IDENTITY_SOURCE:{key}")
    measured = bool(value)
    return {"key": key,
            "label": SOURCE_LABELS[key],
            "status": "MEASURED" if measured else "NOT_MEASURED",
            "value": value if measured else None,
            "display": (value[:8] + "…") if measured and value else "未记录",
            "reason": None if measured else (reason or "该来源没有可读出的 workspace_id"),
            "evidence": evidence or {}}


def failed_row(key: str, reason: str, evidence: dict[str, Any] | None = None) -> dict[str, Any]:
    """来源存在但读失败（文件损坏、库打不开）：记 FAILED，与'本来就没有'区分开。"""
    if key not in SOURCE_LABELS:
        raise ValueError(f"UNKNOWN_IDENTITY_SOURCE:{key}")
    return {"key": key, "label": SOURCE_LABELS[key], "status": "FAILED", "value": None,
            "display": "读取失败", "reason": reason, "evidence": evidence or {}}


def summarize(rows: list[dict[str, Any]], *, expected: int = EXPECTED_SOURCES,
              runtime: dict[str, Any] | None = None,
              measured_at: str | None = None) -> dict[str, Any]:
    """把逐条读数汇总成四态之一。规则见模块 docstring。"""
    order = {k: i for i, k in enumerate(INDEPENDENT_SOURCES)}
    rows = sorted(rows, key=lambda r: order.get(r["key"], 99))
    measured_rows = [r for r in rows if r["status"] == "MEASURED" and r["value"]]
    distinct = sorted({str(r["value"]) for r in measured_rows})
    missing = [r["key"] for r in rows if r["status"] != "MEASURED"]

    if not measured_rows:
        verdict = "NOT_MEASURED"
    elif len(distinct) > 1:
        verdict = "MEASURED_MISMATCH"
    elif len(measured_rows) >= expected:
        verdict = "MEASURED_MATCH"
    else:
        verdict = "PARTIALLY_MEASURED"

    if verdict not in VERDICTS:
        raise ValueError(f"IDENTITY_VERDICT_NOT_IN_VOCABULARY:{verdict}")

    consistent: bool | None
    if verdict == "MEASURED_MATCH":
        consistent = True
    elif verdict == "MEASURED_MISMATCH":
        consistent = False
    else:
        consistent = None          # 没量满，不能给任何"一致/不一致"的结论

    return {
        "measured": len(measured_rows),
        "expected": expected,
        "consistent": consistent,
        "verdict": verdict,
        "missing": missing,
        "distinct_values": distinct,
        "sources": rows,
        "runtime_resolution": runtime,
        "independence_note": "runtime 的 workspace_id 是 workspace marker 的投影，不计入独立来源",
        "measured_at": measured_at,
        "ui_label": (f"{len(measured_rows)} / {expected} 已量测" if verdict != "NOT_MEASURED"
                     else "身份未量测"),
        "may_claim_agreement": verdict == "MEASURED_MATCH",
    }
