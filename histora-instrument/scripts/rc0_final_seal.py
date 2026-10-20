"""F23 — RC0 Final Seal（18 项，输出 reports/rc0_final_seal.json）。

Owner 的话：不能继续拿 14/14 的 legacy seal 当 RC0 的最终封板；legacy 只是历史。
这一份封板额外要求三件以前没人管的事：

 1. **陈旧性按"这项量的是哪摊输入"判**，不是"仓库里有没有文件变过"。
    后端改了不等于浏览器走查作废——但后端改了 *确实* 让浏览器走查作废，
    因为那一屏渲染的就是后端数据；所以每一项都写清自己的输入范围。
 2. **封板窗口内不许有人改交付物**：先取一次全树 mtime/大小快照，
    跑完再取一次，任何变动就判 SEAL_WINDOW_MUTATED。
 3. **信封里"通过"的那个键到底叫什么**：不同工具词表不同（status/verdict/rc0_status），
    套一个通用字段会把绿判成红或把红判成绿；这里逐项点名。
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", line_buffering=True)

ROOT = Path(r"D:\Project\历史知识库")
INSTRUMENT = ROOT / "histora-instrument"
REPORTS = INSTRUMENT / "reports"
OUT = REPORTS / "rc0_final_seal.json"
PY = sys.executable
BACKEND_PRODUCT = ["hcis/backend/hcis"]
BACKEND_ALL = ["hcis/backend/hcis", "hcis/backend/tests"]
BACKEND_SRC = BACKEND_PRODUCT        # 兼容下面尚未细分的条目
RUNS_TESTS = ["release_invariants", "anti_fabrication", "timestamp_semantics",
              "workspace_safety", "global_state_mutation_guard", "privacy",
              "gap_consistency"]
FRONTEND_SRC = ["histora-instrument/src", "histora-instrument/dist"]
# 桌面产物里只有包代码与前端 dist：测试文件不进 exe，所以不算它的输入
DESKTOP_SRC = ["desktop/hcis_desktop.py", "desktop/HCIS.spec"] + BACKEND_PRODUCT + FRONTEND_SRC
DOCS = ["histora-instrument/RELEASE_NOTES_RC0.md", "histora-instrument/KNOWN_LIMITATIONS_RC0.md",
        "histora-instrument/RC1_BACKLOG.md", "histora-instrument/FIXED_HISTORY.md"]

# item: (名字, 信封, 允许的状态集合, 该项读哪些输入, 额外脚本自身)
ITEMS = [
    ("code_lock", "reports/rc0_final_seal.self.json", {"PASS"}, ["hcis/CODE_LOCK_MANIFEST.json",
                                                                  "hcis/backend/hcis"],
     "hcis/scripts/verify_code_lock.py（当场复算，不读旧结果）"),
    ("bootstrap", "reports/rc0_final_seal.self.json", {"PASS"}, ["hcis/scripts/verify_bootstrap.py"],
     "hcis/scripts/verify_bootstrap.py（当场复算）"),
    ("release_invariants", "reports/rc0_release_invariants.json", {"PASS"},
     BACKEND_SRC + ["histora-instrument/scripts/verify_rc0_release_invariants.py"], ""),
    ("anti_fabrication", "reports/rc0_anti_fabrication.json", {"PASS"},
     ["histora-instrument/src", "histora-instrument/scripts/ui_anti_fabrication_scan.py",
      "histora-instrument/scripts/rc0_anti_fabrication_gate.py"], ""),
    ("timestamp_semantics", "reports/rc0_timestamp_semantics_scan.json", {"NO_CANDIDATE"},
     BACKEND_SRC + FRONTEND_SRC, ""),
    ("evidence_trace", "reports/rc0_release_invariants.json", {"PASS"}, BACKEND_SRC,
     "证据链由不变量第 2/3/4/5/6 项复算"),
    ("workspace_safety", "reports/rc0_workspace_safety.json", {"PASS"}, BACKEND_SRC, ""),
    ("global_state_mutation_guard", "reports/rc0_workspace_safety.json", {"PASS"},
     ["hcis/backend/tests/conftest.py"], "USER_GLOBAL_STATE_MUTATIONS 必须为 0"),
    ("privacy", "reports/rc0_privacy_gate.json", {"PASS"}, BACKEND_SRC, ""),
    ("reader_source_bytes", "reports/rc0_reader_gate.json", {"PASS"}, BACKEND_SRC, ""),
    ("browser_empty", "reports/rc0_browser_empty.json", {"PASS"}, BACKEND_SRC + FRONTEND_SRC, ""),
    ("browser_real", "reports/rc0_browser_real.json", {"PASS"}, BACKEND_SRC + FRONTEND_SRC, ""),
    ("desktop_build", "../desktop/RC0_DESKTOP_BUILD_MANIFEST.json", {"PASS"}, DESKTOP_SRC, ""),
    ("desktop_launch", "reports/rc0_desktop_launch.json", {"PASS"}, DESKTOP_SRC, ""),
    ("gap_consistency", "CURRENT_GAP_STATUS.json", {"PASS"},
     ["histora-instrument/scripts/phase_e_gap_status.py", "hcis/backend/hcis"], ""),
    ("release_manifest_consistency", "RC0_RELEASE_MANIFEST.json", {"PASS"},
     ["histora-instrument/scripts/rc0_release_manifest.py"], ""),
    ("release_docs_consistency", "reports/rc0_release_docs_check.json", {"PASS"}, DOCS, ""),
    ("independent_audit", "reports/rc0_independent_audit.json", {"PASS"},
     ["histora-instrument/scripts/rc0_independent_audit.py"], ""),
]
MUTABLE_SCOPE = ["hcis/backend/hcis", "hcis/backend/tests", "histora-instrument/src",
                 "histora-instrument/dist", "desktop/hcis_desktop.py", "desktop/HCIS.spec",
                 "histora-instrument/scripts", "histora-instrument/tools", "histora-instrument/reports"]


def newest_mtime(rels) -> tuple[float, str]:
    best, who = 0.0, ""
    for rel in rels:
        p = ROOT / rel
        if p.is_file():
            st = p.stat()
            if st.st_mtime > best:
                best, who = st.st_mtime, rel
        elif p.is_dir():
            for q in p.rglob("*"):
                if q.is_file() and q.suffix not in {".pyc", ".log"}:
                    m = q.stat().st_mtime
                    if m > best:
                        best, who = m, q.relative_to(ROOT).as_posix()
    return best, who


def tree_signature() -> dict:
    agg = hashlib.sha256()
    count = 0
    for rel in MUTABLE_SCOPE:
        base = ROOT / rel
        files = [base] if base.is_file() else (base.rglob("*") if base.is_dir() else [])
        for p in sorted(files):
            if not p.is_file() or p.suffix in {".pyc", ".log"}:
                continue
            st = p.stat()
            count += 1
            agg.update(p.relative_to(ROOT).as_posix().encode("utf-8"))
            agg.update(f"{st.st_size}:{int(st.st_mtime)}".encode("ascii"))
    return {"files": count, "digest": agg.hexdigest()[:24]}


def run_self(name: str):
    script = {"code_lock": ROOT / "hcis/scripts/verify_code_lock.py",
              "bootstrap": ROOT / "hcis/scripts/verify_bootstrap.py"}[name]
    r = subprocess.run([PY, str(script)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=900,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    try:
        body = json.loads(r.stdout)
    except json.JSONDecodeError:
        body = {}
    status = body.get("status") or ("PASS" if r.returncode == 0 else "FAIL")
    return {"status": status, "rc": r.returncode,
            "detail": {k: body.get(k) for k in ("locked_files", "checked", "errors") if k in body},
            "tail": (r.stdout or "").strip().splitlines()[-1:]}


def main() -> int:
    pre = tree_signature()
    self_results = {n: run_self(n) for n in ("code_lock", "bootstrap")}
    rows = []
    problems = []
    for name, env_rel, allowed, scope, note in ITEMS:
        path = (INSTRUMENT / env_rel) if not env_rel.startswith("../") else (ROOT / env_rel[3:])
        if name in self_results:
            sr = self_results[name]
            rows.append({"item": name, "status": sr["status"], "source": "本次当场复算",
                         "detail": sr["detail"], "expected": sorted(allowed)})
            if sr["status"] not in allowed:
                problems.append({"item": name, "why": "当场复算没通过", "detail": sr})
            continue
        if not path.is_file():
            rows.append({"item": name, "status": "NOT_MEASURED", "source": str(path)})
            problems.append({"item": name, "why": "没有信封 ⇒ 不能算通过"})
            continue
        body = json.loads(path.read_text(encoding="utf-8"))
        status = next((body[k] for k in ("status", "verdict", "rc0_status", "overall")
                       if body.get(k) is not None), None)
        if status is None and "checks_failed" in body:
            # 台账没有统一的状态字段：它的"绿"定义就是"复算没有失败项、也没有传输失败"
            status = ("PASS" if not body["checks_failed"] and not body.get("transport_failures")
                      else "FAIL")
        measured_at = body.get("measured_at") or body.get("generated_at")
        newest, who = newest_mtime(scope)
        envelope_mtime = path.stat().st_mtime
        stale = newest > envelope_mtime          # 信封之后又变了输入 ⇒ 过期
        stale_against_measured_at = None
        try:
            ts = datetime.fromisoformat(str(measured_at).replace("Z", "+00:00"))
            stale_against_measured_at = datetime.fromtimestamp(newest, timezone.utc) > ts
        except (ValueError, TypeError):
            pass
        row = {"item": name, "status": status, "source": str(path),
               "envelope_sha256": hashlib.sha256(path.read_bytes()).hexdigest()[:16],
               "expected": sorted(allowed), "measured_at": measured_at,
               "newest_input": datetime.fromtimestamp(newest, timezone.utc)
               .isoformat(timespec="seconds") if newest else None,
               "newest_input_file": who, "stale": stale,
               "envelope_mtime": datetime.fromtimestamp(envelope_mtime, timezone.utc)
               .isoformat(timespec="seconds"),
               "stale_vs_measured_at": stale_against_measured_at, "note": note}
        rows.append(row)
        if status not in allowed:
            problems.append({"item": name, "why": f"状态 {status!r} 不在允许集合", "row": row})
        elif stale:
            problems.append({"item": name, "why": f"输入 {who} 比这次测量更新 ⇒ 该信封已过期",
                             "row": row})
    post = tree_signature()
    mutated_during_seal = post != pre
    extra = {}
    ws = REPORTS / "rc0_workspace_safety.json"
    if ws.is_file():
        b = json.loads(ws.read_text(encoding="utf-8"))
        extra["USER_GLOBAL_STATE_MUTATIONS"] = b.get("USER_GLOBAL_STATE_MUTATIONS")
    clean = REPORTS / "rc0_clean_environment.json"
    if clean.is_file():
        b = json.loads(clean.read_text(encoding="utf-8"))
        extra["CLEAN_MACHINE"] = b.get("CLEAN_MACHINE")
    suite = REPORTS / "rc0_test_suite.json"
    if suite.is_file():
        b = json.loads(suite.read_text(encoding="utf-8"))
        extra["test_suite"] = {"verdict": b.get("verdict"), "counts": b.get("counts")}
    disposition = INSTRUMENT / "PHASE_F_GAP_DISPOSITION.json"
    if disposition.is_file():
        b = json.loads(disposition.read_text(encoding="utf-8"))
        extra["rc0_blockers"] = b.get("rc0_blockers")
    # F24 的前置条件里有一条"contract = 0 fail"，它住在另一份信封里，且没有 status 键：
    # 判定要按它自己的字段来（failures==0），不能假设有统一的状态字段。
    contract = INSTRUMENT / "reports" / "phase_e_contract_tests.json"
    if contract.is_file():
        b = json.loads(contract.read_text(encoding="utf-8"))
        warns = b.get("warnings")
        extra["api_contract"] = {"failures": b.get("failures"), "cases": b.get("total_cases"),
                                 "warnings": len(warns) if isinstance(warns, list) else warns,
                                 "warning_kind": "响应里多出的键（additive，不是缺键）"}
    for name in ("browser_real", "browser_empty"):
        p = REPORTS / f"rc0_{name}.json"
        if p.is_file():
            b = json.loads(p.read_text(encoding="utf-8"))
            extra[f"{name}_failed"] = b.get("failed")
    audit = REPORTS / "rc0_independent_audit.json"
    if audit.is_file():
        b = json.loads(audit.read_text(encoding="utf-8"))
        extra["independent_audit"] = {"verdict": b.get("verdict"),
                                      "attacks": b.get("attacks_total"),
                                      "detected": b.get("attacks_detected"),
                                      "not_detected": b.get("attacks_not_detected")}
    manifest = INSTRUMENT / "RC0_RELEASE_MANIFEST.json"
    if manifest.is_file():
        extra["release_manifest"] = json.loads(manifest.read_text(encoding="utf-8")).get("overall")
    contract_ok = extra.get("api_contract", {}).get("failures") == 0
    browsers_ok = extra.get("browser_real_failed") == 0 and extra.get("browser_empty_failed") == 0
    audit_ok = extra.get("independent_audit", {}).get("verdict") == "PASS"
    manifest_ok = extra.get("release_manifest") == "PASS"
    overall = ("PASS" if not problems and not mutated_during_seal
               and extra.get("rc0_blockers") == [] and extra.get("test_suite", {}).get("verdict") == "PASS"
               and extra.get("USER_GLOBAL_STATE_MUTATIONS") == 0
               and contract_ok and browsers_ok and audit_ok and manifest_ok else "NOT_READY")
    extra["conditions"] = {"contract_zero_fail": contract_ok, "browsers_zero_fail": browsers_ok,
                           "independent_audit_pass": audit_ok, "release_manifest_pass": manifest_ok}
    payload = {"seal": "HCIS RC0", "measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "items_total": len(rows), "items": rows, "problems": problems,
               "extra_guards": extra,
               "seal_window": {"pre": pre, "post": post, "mutated_during_seal": mutated_during_seal},
               "legacy_seal_is_history_only": True,
               "legacy_note": "hcis/scripts/final_seal.py 的 14 项是 Phase E 前的封板形状（Tauri/nsis），"
                              "只作历史；RC0 的最终封板是这一份 18 项。",
               "status": overall}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps({"status": overall, "items": len(rows), "problems": len(problems),
                      "mutated_during_seal": mutated_during_seal, "extra": extra},
                     ensure_ascii=False, indent=1))
    for p in problems[:8]:
        print("  PROBLEM", p["item"], "::", p["why"], str(p.get("row", {}).get("newest_input_file") or "")[:60])
    print(f"→ {OUT}")
    return 0 if overall == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
