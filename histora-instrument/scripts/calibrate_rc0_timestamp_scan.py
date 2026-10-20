"""F6-3 校准：证明时间戳语义扫描器**两头都有牙**。

扫描器报"0 个候选"本身不是结论 —— 它可能是干净，也可能是瞎。
这里在 scratch 目录里种四类样本，逐条要求：
  该抓的必须抓到（direct / via_local / UI 文案 / UI 字段）
  不该抓的必须沉默（事件时间来自真实事件列；创建时间配创建字段）
并且验证门禁的两个失败方向：未裁定候选 → 退出 1；裁定表里的候选消失了 → 退出 1。
"""
from __future__ import annotations

import io
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

HERE = Path(__file__).resolve().parent
SCRIPT = HERE / "rc0_timestamp_semantics_scan.py"
results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, bool(ok), detail))


# 把扫描器当模块加载，改它的扫描根，指向一棵只装样本的 scratch 树
sys.path.insert(0, str(HERE))
import rc0_timestamp_semantics_scan as scan  # noqa: E402

tmp = Path(tempfile.mkdtemp(prefix="rc0_ts_calib_"))
backend = tmp / "hcis" / "backend" / "hcis"
src = tmp / "histora-instrument" / "src"
(backend / "sub").mkdir(parents=True)
src.mkdir(parents=True)

(backend / "planted.py").write_text('''
from datetime import datetime


def emit_direct(fact):
    return {"fact_id": fact.id,
            "last_recalculated_at": fact.created_at.isoformat()}


def emit_via_local(fact):
    stamp = fact.created_at.isoformat()
    return {"job_id": fact.id, "finished_at": stamp}


def emit_or_fallback(row):
    return {"id": row.id, "updated_at": getattr(row, "updated_at", None) or row.created_at}


def legit_event_time(run):
    return {"run_id": run.id, "generated_at": run.run_at.isoformat()}


def legit_created_field(entity):
    return {"id": entity.id, "created_at": entity.created_at.isoformat()}
''', encoding="utf-8", newline="\n")

(src / "Planted.tsx").write_text('''
export function Row({ a, b }: { a: any; b: any }) {
  return <div>重算于 {a.last_recalculated_at ?? b.created_at}</div>;
}

export function Fine({ run }: { run: any }) {
  return <div>完成于 {run.finished_at ?? '未记录'}</div>;
}
''', encoding="utf-8", newline="\n")

scan.BACKEND = backend
scan.SRC = src

py = {f"{h['file']}::{h['field']}::{h.get('detection', '')}" for h in scan.py_candidates()}
ts = {f"{h['file']}::{h['field']}" for h in scan.ts_candidates()}

check("抓 direct：last_recalculated_at ← created_at",
      any("last_recalculated_at::direct" in x for x in py), sorted(py))
check("抓 via_local：finished_at ← 变量（变量来自 created_at）",
      any("finished_at::via_local" in x for x in py), sorted(py))
check("抓 or 回落：updated_at ← `... or created_at`",
      any("updated_at" in x for x in py), sorted(py))
check("不冤枉：generated_at ← run.run_at（真实事件列）",
      not any("generated_at" in x for x in py), sorted(py))
check("不冤枉：created_at ← created_at（同语义字段）",
      not any(x.endswith("created_at::direct") for x in py), sorted(py))
check("抓 UI：重算于 {… ?? b.created_at}",
      bool(ts), sorted(ts))
check("不冤枉 UI：完成于 {run.finished_at ?? '未记录'}",
      len(ts) == 1, sorted(ts))

# 门禁的两个失败方向：未裁定 → 1；空候选 + 空账本 → 0
scan.ADJUDICATION.clear()
out_a = tmp / "a.json"
scan.OUT = out_a
rc_unreviewed = scan.main()
check("未裁定候选 ⇒ main() 返回 1", rc_unreviewed == 1, f"rc={rc_unreviewed}")
env = json.loads(out_a.read_text(encoding="utf-8"))
check("未裁定候选被点名（不是只给个 FAIL）",
      any(p.startswith("UNREVIEWED_CANDIDATE") for p in env["problems"]), env["problems"][:3])
check("裁定前状态标成最严（FORBIDDEN_SUBSTITUTION）",
      all(r["status"] == "FORBIDDEN_SUBSTITUTION" for r in env["sites"]),
      [(r["field"], r["status"]) for r in env["sites"]])

# 反向：候选全清 + 账本留有过期条目 → 也要 1
(backend / "planted.py").write_text("def ok(x):\n    return {'id': x.id, 'created_at': x.created_at}\n",
                                    encoding="utf-8", newline="\n")
(src / "Planted.tsx").write_text("export const Fine = () => null;\n", encoding="utf-8", newline="\n")
scan.ADJUDICATION[("hcis/backend/hcis/planted.py", "ghost_field")] = (
    "ACCEPTED_SAME_EVENT", "幽灵条目", "无")
out_b = tmp / "b.json"
scan.OUT = out_b
rc_stale = scan.main()
check("账本里的候选消失 ⇒ main() 返回 1（STALE）", rc_stale == 1, f"rc={rc_stale}")
check("过期条目按名报出",
      any(p.startswith("STALE_ADJUDICATION") for p in
          json.loads(out_b.read_text(encoding="utf-8"))["problems"]),
      json.loads(out_b.read_text(encoding="utf-8"))["problems"][:3])

# 真树的当前状态：干净且没有幽灵条目
rc_real = subprocess.run([sys.executable, str(SCRIPT)], capture_output=True, text=True,
                         encoding="utf-8")
check("真树扫描退出码为 0（无候选、无未裁定、无过期条目）",
      rc_real.returncode == 0, (rc_real.stdout or "")[-200:])

passed = sum(1 for _, ok, _ in results if ok)
print(f"timestamp-scan calibration: {passed}/{len(results)} passed")
for name, ok, detail in results:
    print(f"  {'PASS' if ok else 'FAIL'}  {name}" + (f" | {str(detail)[:120]}" if not ok else ""))
print(json.dumps({"checks": len(results), "passed": passed,
                  "failed": len(results) - passed,
                  "detail": [{"check": n, "ok": o, "context": str(d)[:200]} for n, o, d in results]},
                 ensure_ascii=False, indent=1, sort_keys=True),
      )
Path(HERE.parent / "reports" / "rc0_timestamp_scan_calibration.json").write_text(
    json.dumps({"checks": len(results), "passed": passed, "failed": len(results) - passed,
                "detail": [{"check": n, "ok": o, "context": str(d)[:200]} for n, o, d in results]},
               ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
sys.exit(0 if passed == len(results) else 1)
