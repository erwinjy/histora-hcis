"""封板前的复跑链：后端在 F15-F18 之间改过 ⇒ 所有量过后端的门必须重跑。

用 Python 驱动而不是 shell 串联：每条腿取自己的 rc，第一条非 0 就停，
完整输出落盘可查。`--from` 只重跑尾部便宜的腿（这是上一轮被教训出来的形状）。
"""
from __future__ import annotations

import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(r"D:\Project\历史知识库")
INSTR = ROOT / "histora-instrument"
LOG_DIR = INSTR / "reports" / "scratch" / "reclose"
PY = sys.executable

LEGS = [
    ("code_lock", ROOT / "hcis/scripts/verify_code_lock.py", []),
    ("bootstrap", ROOT / "hcis/scripts/verify_bootstrap.py", []),
    ("timestamp_semantics", INSTR / "scripts/rc0_timestamp_semantics_scan.py", []),
    ("workspace_safety", INSTR / "scripts/verify_rc0_workspace_safety.py",
     ["http://127.0.0.1:18993"]),
    ("reader_gate", INSTR / "scripts/verify_rc0_reader_gate.py", ["http://127.0.0.1:18993"]),
    ("privacy_gate", INSTR / "scripts/verify_rc0_privacy_gate.py", []),
    ("anti_fabrication", INSTR / "scripts/rc0_anti_fabrication_gate.py", []),
]


def main() -> int:
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    start_from = None
    if "--from" in sys.argv:
        start_from = sys.argv[sys.argv.index("--from") + 1]
    results = []
    skip = start_from is not None
    for name, script, args in LEGS:
        if skip:
            if name != start_from:
                results.append({"leg": name, "rc": None, "skipped": True})
                continue
            skip = False
        t0 = time.time()
        r = subprocess.run([PY, str(script), *args], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=2400,
                           cwd=str(script.parent))
        out = (r.stdout or "") + (r.stderr or "")
        (LOG_DIR / f"{name}.log").write_text(out, encoding="utf-8", newline="\n")
        results.append({"leg": name, "rc": r.returncode, "seconds": round(time.time() - t0, 1),
                        "tail": out.strip().splitlines()[-1][:200] if out.strip() else ""})
        print(f"[{r.returncode}] {name} ({round(time.time() - t0, 1)}s) "
              f":: {results[-1]['tail'][:150]}", flush=True)
        if r.returncode != 0:
            print(f"STOP：{name} 失败，后续腿不跑（链的结论必须由最后一条腿自己的 rc 决定）")
            break
    failed = [x for x in results if x.get("rc") not in (0, None)]
    ran = [x for x in results if not x.get("skipped") and x.get("rc") is not None]
    all_green = bool(ran) and not failed and all(x["rc"] == 0 for x in ran)
    print("\nreclose chain:", "ALL GREEN" if all_green else "NOT GREEN（见上面第一条失败腿）")
    (LOG_DIR / "chain.json").write_text(
        __import__("json").dumps({"finished_at": datetime.now(timezone.utc).isoformat(
            timespec="seconds"), "legs": results}, ensure_ascii=False, indent=1),
        encoding="utf-8", newline="\n")
    return 0 if not failed and all(x.get("rc") == 0 for x in results if not x.get("skipped")) else 1


if __name__ == "__main__":
    sys.exit(main())
