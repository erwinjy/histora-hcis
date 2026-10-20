"""把"整套测试现在是绿的"变成一份可比对的信封，而不是终端上的一句话。

为什么单独做这一份：Release Notes 与 Final Seal 都要引用测试总数，而这个数会随
新增回归测试变化。任何散文里的测试数字都必须能回指到这份信封，否则就是编。
两侧都有牙：故意让一个用例失败时，信封必须记 failed>0 且 verdict=FAIL。
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", line_buffering=True)

ROOT = Path(r"D:\Project\历史知识库")
BACKEND = ROOT / "hcis" / "backend"
OUT = ROOT / "histora-instrument" / "reports" / "rc0_test_suite.json"
LOG = ROOT / "histora-instrument" / "reports" / "scratch" / "rc0_test_suite.log"
GROUPS = ["tests/unit", "tests/integration", "tests/acceptance",
          "tests/acceptance_additive", "tests/adversarial"]


def run(nodes: list[str]) -> dict:
    r = subprocess.run([sys.executable, "-m", "pytest", *nodes, "-q", "--tb=line",
                        "-p", "no:cacheprovider", "--no-header"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       cwd=str(BACKEND), timeout=5400,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    out = (r.stdout or "") + (r.stderr or "")
    LOG.write_text(out, encoding="utf-8", newline="\n")

    def num(pattern: str) -> int | None:
        m = re.search(pattern, out)
        return int(m.group(1)) if m else None

    passed, failed, error = num(r"(\d+) passed"), num(r"(\d+) failed"), num(r"(\d+) error")
    skipped, xfail, xpass = num(r"(\d+) skipped"), num(r"(\d+) xfailed"), num(r"(\d+) xpassed")
    counts = {"passed": passed or 0, "failed": failed or 0, "errors": error or 0,
              "skipped": skipped or 0, "xfailed": xfail or 0, "xpassed": xpass or 0}
    # 关键：rc=0 但一个用例都没数到 ⇒ 判 NOT_MEASURED，不许把"没跑起来"当通过
    measured = bool(passed or failed or error or skipped)
    verdict = ("NOT_MEASURED" if not measured else
               "PASS" if r.returncode == 0 and counts["failed"] == 0 and counts["errors"] == 0
               else "FAIL")
    tail = [l for l in out.splitlines() if l.strip()][-1:]
    return {"nodes": nodes, "rc": r.returncode, "counts": counts,
            "total_collected_reported": sum(counts.values()), "verdict": verdict,
            "summary_line": tail[0][:200] if tail else "",
            "log_sha256": hashlib.sha256(out.encode("utf-8", "replace")).hexdigest()[:16]}


def main() -> int:
    full = run(GROUPS)
    payload = {"measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "command": "python -m pytest " + " ".join(GROUPS) + " -q --tb=line",
               "cwd": str(BACKEND), **full,
               "verdict": full["verdict"],
               "note": "整树一次跑完的读数；分组单独跑的数字不与这里合并"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps({k: payload[k] for k in ("verdict", "rc", "counts", "summary_line")},
                     ensure_ascii=False))
    print(f"→ {OUT}")
    return 0 if payload["verdict"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
