"""F12 — Anti-fabrication release gate（生产树实扫 + 种入/恢复的红校准）。

三件事一起做，缺一不可：
1. 当场重扫真实生产树：FAIL 必须 0；WARN 必须只有那一条已登记的
   `DEMO_WORD|flows/shared/gaps.ts`（后端原词 pool_origin=DEMO_SEED_ONLY，
   用途是声明"不可用"，已按 §1 的四类口径登记为保留项）。
2. **种入**一个假时间戳/假事实编号 ⇒ 扫描器必须 FAIL；不红就说明规则是装饰。
3. **恢复**：按字节还原，并断言 sha256 与种入前完全一致，然后复扫回 FAIL=0。

扫描器自身另有 59/59 的双侧校准（scripts/calibrate_anti_fabrication_scan.py）；
本文件不重复它，只做"对当前生产树"的发布门与可复原的注入实验。
"""
from __future__ import annotations

import hashlib
import io
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

INSTRUMENT = Path(__file__).resolve().parents[1]
OUT = INSTRUMENT / "reports" / "rc0_anti_fabrication.json"
REPORT = INSTRUMENT / "reports" / "phase_e_anti_fabrication_final.json"
SCAN = INSTRUMENT / "scripts" / "ui_anti_fabrication_scan.py"
TARGET = INSTRUMENT / "src" / "flows" / "shared" / "gaps.ts"

steps: list[dict] = []


def run_scan() -> dict:
    proc = subprocess.run([sys.executable, str(SCAN)], cwd=str(INSTRUMENT),
                          capture_output=True, text=True, encoding="utf-8",
                          errors="replace", timeout=600)
    m = re.search(r"scanned=(\d+) files \| FAIL=(\d+) WARN=(\d+) verified_endpoint_labels=(\d+)",
                  proc.stdout)
    body = json.loads(REPORT.read_text(encoding="utf-8")) if REPORT.is_file() else {}
    by_rule = re.search(r"by-rule=(\{[^\n]*\})", proc.stdout)
    if not m:
        return {"rc": proc.returncode, "parsed": False, "stdout": proc.stdout[-300:],
                "stdout_tail": proc.stdout.strip()[-260:],
                "fail": None, "warn": None, "report": body}
    return {"rc": proc.returncode, "parsed": True, "scanned_files": int(m.group(1)),
            "fail": int(m.group(2)), "warn": int(m.group(3)),
            "by_rule": by_rule.group(1) if by_rule else None,
            "stdout_tail": proc.stdout.strip()[-260:],
            "verified_endpoint_labels": int(m.group(4)), "report": body}


def add(name: str, ok: bool, detail: dict) -> None:
    steps.append({"step": name, "status": "PASS" if ok else "FAIL", "detail": detail})
    print(f"  [{'PASS' if ok else 'FAIL'}] {name} :: {json.dumps(detail, ensure_ascii=False)[:240]}")


before = run_scan()
baseline_fail, baseline_warn = before["fail"], before["warn"]
add("当前生产树扫描 FAIL=0", baseline_fail == 0,
    {"fail": baseline_fail, "warn": baseline_warn, "scanned": before.get("scanned_files"),
     "verified_endpoint_labels": before.get("verified_endpoint_labels")})

warnings_list = before["report"].get("warnings_detail") or []
registered = {w.get("key") for w in (before["report"].get("disposition_ledger") or [])
              if w.get("status") != "NO_LONGER_EMITTED"}
kept = [w for w in (before["report"].get("disposition_ledger") or [])
        if w.get("status") == "PRESENT_AND_DISPOSITIONED"]
add("唯一保留的 WARN 是已登记的那条 DEMO_WORD",
    baseline_warn == 1 and len(kept) == 1 and kept[0]["key"].startswith("DEMO_WORD|"),
    {"warn": baseline_warn, "kept": [k["key"] for k in kept],
     "category": (kept[0].get("category") if kept else None),
     "baseline_total_registered": before["report"].get("baseline_warning_total"),
     "registered": len(registered)})

# ------------------------------------------------------ 红校准：种入 → 必须 FAIL
original = TARGET.read_bytes()
original_sha = hashlib.sha256(original).hexdigest()
plant = (b"\n// rc0 calibration plant (removed immediately after this scan)\n"
         b"export const RC0_CALIBRATION_PROBE = '2026-01-01 00:00 F0-CALIB';\n")
try:
    TARGET.write_bytes(original + plant)
    seeded = run_scan()
    add("种入假时间戳/假编号后扫描必须 FAIL",
        (seeded["fail"] or 0) >= 1,
        {"fail_after_plant": seeded["fail"], "by_rule": seeded.get("by_rule"),
         "scan_stdout": seeded.get("stdout_tail", "")[:240],
         "note": "这一条红是**期望的红**：证明扫描器对当前生产树真的有牙"
                 "（报告里 failures/warnings 是计数不是列表，不能按列表取）"})
finally:
    TARGET.write_bytes(original)

restored_sha = hashlib.sha256(TARGET.read_bytes()).hexdigest()
add("校准后按字节恢复", restored_sha == original_sha,
    {"sha_before": original_sha[:16], "sha_after": restored_sha[:16],
     "identical": restored_sha == original_sha})

after = run_scan()
add("恢复后回到 FAIL=0", after["fail"] == 0,
    {"fail": after["fail"], "warn": after["warn"]})

payload = {"measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "status": "PASS" if all(s["status"] == "PASS" for s in steps) else "FAIL",
           "steps": steps,
           "baseline": {"fail": baseline_fail, "warn": baseline_warn,
                        "registered_kept": [k["key"] for k in kept]}}
OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
print(f"\nAnti-fabrication gate: {payload['status']}")
print(f"→ {OUT}")
sys.exit(0 if payload["status"] == "PASS" else 1)
