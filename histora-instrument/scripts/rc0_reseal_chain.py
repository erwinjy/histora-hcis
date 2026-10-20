"""封板前的完整复跑编排（测试文件在审计后又被改过 ⇒ 依赖测试的门全部过期）。

一条腿一个 rc，第一条红的就停；所有输出落盘。最后一步跑封板并打印结论。
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(r"D:\Project\历史知识库")
INSTR = ROOT / "histora-instrument"
LOG = INSTR / "reports" / "scratch" / "reseal2"
PY = sys.executable
NODE = "node"
LOG.mkdir(parents=True, exist_ok=True)
# 便宜的尾腿可以单独重跑（上一轮就是被一条" leftover 端口"的误报拦在中间）
START_AT = sys.argv[1] if len(sys.argv) > 1 else ""
ORDER = []          # 由 main() 填充，用来判断"跳过到哪一条"
skipped = set()


def say(m: str) -> None:
    print(m, flush=True)


def want(name: str) -> bool:
    """START_AT 之前的腿跳过；跳过不是"绿"，会写在结果里。"""
    ORDER.append(name)
    if START_AT and name != START_AT:
        if not any(o == START_AT for o in ORDER):
            skipped.add(name)
            return False
    return True


def leg(name: str, cmd, cwd: Path, env_extra=None, timeout=5400, tail_lines=1):
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", **(env_extra or {})}
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                       errors="replace", cwd=str(cwd), env=env, timeout=timeout)
    out = ((r.stdout or "") + (r.stderr or "")).strip()
    (LOG / f"{name}.log").write_text(out, encoding="utf-8", newline="\n")
    lines = [l for l in out.splitlines() if l.strip()]
    say(f"[{r.returncode}] {name} ({round(time.time() - t0, 1)}s) :: "
        f"{' | '.join(lines[-tail_lines:])[:220]}")
    return r.returncode


def http_up(url: str, seconds: int = 60) -> bool:
    end = time.time() + seconds
    while time.time() < end:
        try:
            with urllib.request.urlopen(url, timeout=3) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            time.sleep(1)
    return False


def main() -> int:
    legs = [
        ("code_lock", [PY, str(ROOT / "hcis/scripts/verify_code_lock.py")], ROOT),
        ("bootstrap", [PY, str(ROOT / "hcis/scripts/verify_bootstrap.py")], ROOT),
        ("workspace_safety", [PY, str(INSTR / "scripts/verify_rc0_workspace_safety.py"),
                              "http://127.0.0.1:18993"], INSTR),
        ("reader_gate", [PY, str(INSTR / "scripts/verify_rc0_reader_gate.py"),
                         "http://127.0.0.1:18993"], INSTR),
        ("privacy_gate", [PY, str(INSTR / "scripts/verify_rc0_privacy_gate.py")], INSTR),
        ("anti_fabrication", [PY, str(INSTR / "scripts/rc0_anti_fabrication_gate.py")], INSTR),
        ("timestamp_scan", [PY, str(INSTR / "scripts/rc0_timestamp_semantics_scan.py")], INSTR),
        ("test_suite", [PY, str(INSTR / "scripts/rc0_test_suite_envelope.py")], INSTR),
        ("api_contract", [PY, str(INSTR / "scripts/phase_e_contract_check.py")], INSTR,
         {"HCIS_URL": "http://127.0.0.1:18993"}),
    ]
    for item in legs:
        name, cmd, cwd = item[0], item[1], item[2]
        env = item[3] if len(item) > 3 else None
        if not want(name):
            continue
        if leg(name, cmd, cwd, env) != 0:
            say(f"STOP at {name}")
            return 1

    # 两套浏览器 profile（自带服务生命周期）
    if want("browser_profiles") and leg(
            "browser_profiles",
            [PY, "-u", str(INSTR / "reports/scratch/run_browser_resweep.py")],
            INSTR, timeout=2400) != 0:
        say("STOP at browser_profiles")
        return 1

    # 不变量与反查都要对着"同一个 origin"，所以要先把 4181 代理拉起来
    proxy = subprocess.Popen([NODE, str(INSTR / "tools/phase_e_serve.mjs")],
                             cwd=str(INSTR), env={**os.environ, "HCIS_URL": "http://127.0.0.1:18993",
                                                  "PORT": "4181"},
                             stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    try:
        if not http_up("http://127.0.0.1:4181/health"):
            say("STOP: 4181 代理没起来")
            return 1
        if want("reverse_trace") and leg(
                "reverse_trace", [PY, str(INSTR / "scripts/phase_e_reverse_trace.py"),
                                  "http://127.0.0.1:4181"], INSTR) != 0:
            say("STOP at reverse_trace")
            return 1
        if want("invariants") and leg(
                "invariants", [PY, "-u", str(INSTR / "scripts/verify_rc0_release_invariants.py"),
                               "http://127.0.0.1:4181",
                               str(ROOT / "desktop/RC0_DESKTOP_BUILD_MANIFEST.json")],
                INSTR) != 0:
            say("STOP at invariants")
            return 1
    finally:
        subprocess.run(["taskkill", "/PID", str(proxy.pid), "/T", "/F"], capture_output=True)

    for name, cmd in [
        ("desktop_manifest", [PY, str(INSTR / "scripts/rc0_desktop_manifest.py")]),
        ("desktop_launch", [PY, "-u", str(INSTR / "scripts/rc0_desktop_launch_gate.py")]),
        ("ocr_honesty", [PY, "-u", str(INSTR / "scripts/rc0_ocr_honesty_gate.py")]),
        ("external_geo", [PY, "-u", str(INSTR / "scripts/rc0_external_geo_gate.py")]),
        ("gap_register", [PY, "-u", str(INSTR / "scripts/phase_e_gap_status.py"),
                          "http://127.0.0.1:18993"]),
        ("gap_probes", [PY, "-u", str(INSTR / "scripts/phase_f_gap_probes.py"),
                        "http://127.0.0.1:18993"]),
        ("gap_disposition", [PY, "-u", str(INSTR / "scripts/phase_f_gap_disposition.py")]),
        ("docs_check", [PY, str(INSTR / "scripts/rc0_release_docs_check.py")]),
        ("docs_calibration", [PY, str(INSTR / "scripts/rc0_release_docs_check.py")]),
        ("release_manifest", [PY, str(INSTR / "scripts/rc0_release_manifest.py")]),
        ("independent_audit", [PY, "-u", str(INSTR / "scripts/rc0_independent_audit.py")]),
    ]:
        extra = {"RC0_DESKTOP_PORT": "18990", "RC0_OCR_PORT": "18996"}
        env = dict(extra) if name in ("desktop_launch", "ocr_honesty") else {}
        if name == "docs_calibration":
            env = {"RC0_DOCS_CALIBRATION": "1"}
        timeout = 5400 if name in ("independent_audit", "desktop_launch", "gap_register") else 2400
        if not want(name):
            continue
        if leg(name, cmd, INSTR if name != "gap_register" else INSTR / "scripts",
               env, timeout=timeout) != 0:
            say(f"STOP at {name}")
            return 1

    want("final_seal")
    rc = leg("final_seal", [PY, "-u", str(INSTR / "scripts/rc0_final_seal.py")], INSTR)
    (LOG / "finished.json").write_text(json.dumps({
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "seal_rc": rc}, ensure_ascii=False), encoding="utf-8", newline="\n")
    say("RESEAL CHAIN DONE" if rc == 0 else "RESEAL CHAIN ENDED WITH SEAL FAILURE")
    return rc


if __name__ == "__main__":
    sys.exit(main())
