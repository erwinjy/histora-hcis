"""F6-3：全库扫描"事件时间伪造"——把对象创建时间冒充处理/重算/完成/更新时间。

设计成**门禁**而不是报告：
* 候选由 AST + 前端正则机械枚举，不靠我记得哪几处；
* 每个候选必须在 ADJUDICATION 里被点名裁定，否则整支脚本以 `UNREVIEWED_CANDIDATE` 退出 1
  （新增一处伪造不会悄悄变成"扫描通过"）；
* 已裁定的条目若站点消失，也会退出 1（`STALE_ADJUDICATION`），防止账本烂在代码里。

status 词表（封闭）：
  FORBIDDEN_SUBSTITUTION  事件时间被创建时间冒充，必须改
  ACCEPTED_SAME_EVENT     字段与来源本来就是同一个事件（例如工件行的创建即生成）
  NOT_PRODUCT_CODE        测试/脚本/迁移夹具里的写法，不进产品语义
"""
from __future__ import annotations

import ast
import io
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(r"D:\Project\历史知识库")
BACKEND = ROOT / "hcis" / "backend" / "hcis"
SRC = ROOT / "histora-instrument" / "src"
OUT = ROOT / "histora-instrument" / "reports" / "rc0_timestamp_semantics_scan.json"

# 早先写成 `(recalc|updated|finished|...)$`，那些词尾后面还有 `_at`，于是 `finished_at` /
# `updated_at` / `generated_at` **一个都不匹配** —— 而我的负对照恰好因此"通过"，
# 这就是"只朝一个方向过的检查"：负例绿是因为量具瞎。
EVENT_KEYS = re.compile(
    r"(recalculated|recalc|updated|finished|started|completed|generated|processed|computed"
    r"|resolved|applied|closed|emitted|derived)_at$", re.I)
CREATED_READ = re.compile(r"created_at", re.I)

STATUSES = {"FORBIDDEN_SUBSTITUTION", "ACCEPTED_SAME_EVENT", "NOT_PRODUCT_CODE"}

# (file_rel, field) -> (status, reason, display_semantics)
# GAP-E4 修好后这里应当是空的：站点表达式不再引用 created_at ⇒ 不再成为候选。
# 如果它哪天回来了，会以 UNREVIEWED_CANDIDATE 让本门禁退出 1；
# 修复的历史记录归 FIXED_HISTORY.md 与 tests/integration/test_phase_f_timestamp_honesty.py，
# 不放在这张待审表里（待审表只装"当前存在的候选"，过期条目会被 STALE 规则揪出来）。
ADJUDICATION: dict[tuple[str, str], tuple[str, str, str]] = {}


def _rel(path: Path) -> str:
    """相对哪棵树算的，取决于当前扫描根，而不是写死的原树路径。
    量具必须能在副本/scratch 里跑（校准就是把 BACKEND/SRC 指向一棵样本树）——
    早先直接 `relative_to(ROOT)`，一指向 temp 就 ValueError。"""
    for base in (BACKEND.parent.parent.parent, SRC.parent.parent, ROOT):
        try:
            return path.relative_to(base).as_posix()
        except ValueError:
            continue
    return path.as_posix()


def tainted_locals(fn: ast.FunctionDef) -> set[str]:
    """`x = ... created_at ...` 之后 `"last_recalculated_at": x` 也是同一种冒充。
    只看字典字面量本身会漏掉经过变量的一跳，所以先收集被 created_at 污染的局部名。"""
    names: set[str] = set()
    for node in ast.walk(fn):
        if isinstance(node, ast.Assign):
            text = ast.unparse(node.value)
            if CREATED_READ.search(text):
                for tgt in node.targets:
                    if isinstance(tgt, ast.Name):
                        names.add(tgt.id)
        elif isinstance(node, (ast.AnnAssign,)) and node.value is not None:
            if CREATED_READ.search(ast.unparse(node.value)) and isinstance(node.target, ast.Name):
                names.add(node.target.id)
    return names


def py_candidates() -> list[dict]:
    hits: list[dict] = []
    for path in sorted(BACKEND.rglob("*.py")):
        rel = _rel(path)
        src = path.read_text(encoding="utf-8", errors="replace")
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        for fn in [f for f in ast.walk(tree) if isinstance(f, ast.FunctionDef | ast.AsyncFunctionDef)]:
            tainted = tainted_locals(fn)
            for node in ast.walk(fn):
                if not isinstance(node, ast.Dict):
                    continue
                for key, value in zip(node.keys, node.values):
                    if not (isinstance(key, ast.Constant) and isinstance(key.value, str)):
                        continue
                    field = key.value
                    if not EVENT_KEYS.search(field):
                        continue
                    text = ast.unparse(value)
                    via_var = any(re.search(rf"\b{re.escape(n)}\b", text) for n in tainted)
                    if not (CREATED_READ.search(text) or via_var):
                        continue
                    hits.append({"file": rel, "line": getattr(node, "lineno", 0), "field": field,
                                 "source_expression": text[:220],
                                 "detection": "direct" if CREATED_READ.search(text) else "via_local",
                                 "source_timestamp": "created_at"})
    return hits


def ts_candidates() -> list[dict]:
    hits: list[dict] = []
    patterns = [
        # 事件语义文案 + 兜底值来自创建时间。
        # 早先用 `[^{\n]*?` 卡住了 JSX 的 `{`，`重算于 {a.x ?? b.created_at}` 永远不匹配。
        re.compile(r"(重算于|完成于|更新于|生成于|处理于)[^\n]{0,120}?(created_at|createdAt)"),
        re.compile(r"(?:last_recalculated_at|finished_at|updated_at|generated_at|processed_at"
                   r"|completed_at|computed_at)\s*[:=][^\n]{0,120}?\?[?]?\s*[^\n]{0,120}?created"),
        re.compile(r"(?:last_recalculated_at|finished_at|generated_at)\s*=\s*[^\n]{0,80}?\.createdAt"),
    ]
    for path in sorted(SRC.rglob("*.ts*")):
        rel = _rel(path)
        for n, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
            for pat in patterns:
                if pat.search(line):
                    hits.append({"file": rel, "line": n, "field": "(inline)",
                                 "source_expression": line.strip()[:200],
                                 "source_timestamp": "created_at"})
    return hits


def main() -> int:
    rows = py_candidates() + ts_candidates()
    problems: list[str] = []
    out_rows = []
    used = set()
    for h in rows:
        k = (h["file"], h["field"])
        adj = ADJUDICATION.get(k)
        if adj is None:
            problems.append(f"UNREVIEWED_CANDIDATE {h['file']}:{h['line']} field={h['field']}")
            status, reason, semantics = "FORBIDDEN_SUBSTITUTION", "未被裁定，按最严处理", "未裁定"
        else:
            status, reason, semantics = adj
            used.add(k)
        out_rows.append({**h, "display_semantics": semantics, "status": status, "reason": reason})
    stale = sorted(set(ADJUDICATION) - used)
    for f, field in stale:
        problems.append(f"STALE_ADJUDICATION {f} field={field}（候选已消失，账本要一起清）")

    payload = {
        "measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "scanned": {"backend_py_files": len(list(BACKEND.rglob('*.py'))),
                    "frontend_ts_files": len(list(SRC.rglob('*.ts*'))),
                    "candidate_sites": len(out_rows)},
        "status_vocabulary": sorted(STATUSES),
        "problems": problems,
        "sites": out_rows,
        "rule": "对象的 created_at 不得作为处理/重算/完成/更新/生成时间发出或展示；"
                "没有真实事件时刻就发 null，UI 显示未记录",
        "verdict": "FAIL" if problems else ("PASS" if out_rows else "NO_CANDIDATE"),
    }
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"candidate sites = {len(out_rows)} | problems = {len(problems)} | verdict={payload['verdict']}")
    for p in problems[:12]:
        print("  ", p)
    for r in out_rows:
        print(f"  {r['status']:23s} {r['file']}:{r['line']} {r['field']}")
    print(f"→ {OUT}")
    return 1 if problems else 0


if __name__ == "__main__":
    # 只在作为脚本跑的时候包 stdout（GBK 控制台打中文会崩）；
    # 被别的脚本 import 时不许重包，否则两个 wrapper 共用同一 buffer 会把对方关掉。
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    sys.exit(main())
