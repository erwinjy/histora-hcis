"""F20.1 — RC0_RELEASE_MANIFEST.json：每个字段都当场算，不抄散文。

这份清单是"RC0 到底交了什么"的机器可读答案。写它的原因很具体：
上一轮里"45 files / 47 files"这种数字在文档里互相打脸过，而检查器只看第一处。
所以这里所有数字都来自**信封或磁盘字节**，文档要引用就得引用这份。

三条自己的规矩：
  * 任何一项读不到（缺文件 / 传输失败 / 数不出数）就记 NOT_MEASURED，不猜
  * not_claimed 与 measured 同等重要：没量到的东西必须写在明处
  * 清单不把自己的哈希写进去（自引用）
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", line_buffering=True)

ROOT = Path(r"D:\Project\历史知识库")
INSTRUMENT = ROOT / "histora-instrument"
REPORTS = INSTRUMENT / "reports"
OUT = INSTRUMENT / "RC0_RELEASE_MANIFEST.json"
ORIGIN = os.environ.get("RC0_ORIGIN", "http://127.0.0.1:18993")
ENVELOPES = [
    ("release_invariants", "reports/rc0_release_invariants.json"),
    ("workspace_safety", "reports/rc0_workspace_safety.json"),
    ("reader_gate", "reports/rc0_reader_gate.json"),
    ("privacy_gate", "reports/rc0_privacy_gate.json"),
    ("anti_fabrication", "reports/rc0_anti_fabrication.json"),
    ("browser_real", "reports/rc0_browser_real.json"),
    ("browser_empty", "reports/rc0_browser_empty.json"),
    ("timestamp_scan", "reports/rc0_timestamp_semantics_scan.json"),
    ("desktop_build_manifest", "../desktop/RC0_DESKTOP_BUILD_MANIFEST.json"),
    ("desktop_launch", "reports/rc0_desktop_launch.json"),
    ("ocr_honesty", "reports/rc0_ocr_honesty.json"),
    ("external_geo", "reports/rc0_external_geo.json"),
    ("clean_environment", "reports/rc0_clean_environment.json"),
    ("test_suite", "reports/rc0_test_suite.json"),
    ("release_docs_check", "reports/rc0_release_docs_check.json"),
    ("release_docs_calibration", "reports/rc0_release_docs_calibration.json"),
    ("gap_register", "CURRENT_GAP_STATUS.json"),
    ("gap_disposition", "PHASE_F_GAP_DISPOSITION.json"),
]
DOCUMENTS = ["RELEASE_NOTES_RC0.md", "KNOWN_LIMITATIONS_RC0.md", "RC1_BACKLOG.md",
             "FIXED_HISTORY.md", "RC0_RELEASE_DECISION.md",
             "PHASE_F_RC0_CLOSURE_REPORT.md", "RC0_RELEASE_AUDIT.md"]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def brief(path: Path) -> dict:
    if not path.is_file():
        return {"path": str(path), "present": False, "status": "NOT_MEASURED"}
    body = json.loads(path.read_text(encoding="utf-8"))
    tally = body.get("tally") or body.get("counts")
    if tally is None and isinstance(body.get("steps"), list):
        tally = {"PASS": sum(1 for s in body["steps"] if s.get("status") == "PASS"),
                 "FAIL": sum(1 for s in body["steps"] if s.get("status") == "FAIL")}
    status = next((body[k] for k in ("status", "verdict", "rc0_status")
                   if body.get(k) is not None), None)
    if status is None:
        # 台账与处置表没有"status"键：它们的"绿"定义在别处，必须写清楚，
        # 不能让读的人以为这两份没被判定。
        if "checks_failed" in body:
            status = ("PASS" if not body["checks_failed"] and not body.get("transport_failures")
                      else "FAIL")
            body_note = "台账：checks_failed 与 transport_failures 皆空"
        elif "rc0_blockers" in body:
            status = "PASS" if not body["rc0_blockers"] else "FAIL"
            body_note = "处置表：rc0_blockers 为空"
        else:
            body_note = None
    else:
        body_note = None
    return {"path": str(path), "present": True, "sha256": sha256(path),
            "status": status, "tally": tally,
            "status_derived_from": body_note,
            "failed_rows": body.get("failed") if isinstance(body.get("failed"), int) else None,
            "measured_at": body.get("measured_at") or body.get("generated_at")}


# 每一份信封"什么算通过"必须点名写出来：不同工具各有词表，
# 用一句 `status in {"PASS","PARTIAL",...}` 的宽松判断会把没跑起来也算绿。
EXPECT = {
    "release_invariants": {"PASS"},
    "workspace_safety": {"PASS"},
    "reader_gate": {"PASS"},
    "privacy_gate": {"PASS"},
    "anti_fabrication": {"PASS"},
    "browser_real": {"PASS"},
    "browser_empty": {"PASS"},
    "timestamp_scan": {"NO_CANDIDATE"},
    "desktop_build_manifest": {"PASS"},
    "desktop_launch": {"PASS"},
    "ocr_honesty": {"PASS"},
    "external_geo": {"PASS"},
    "clean_environment": {"PARTIAL"},
    "test_suite": {"PASS"},
    "release_docs_check": {"PASS"},
    "release_docs_calibration": {"PASS"},
    "gap_register": {"PASS"},
    "gap_disposition": {"PASS"},
}


def served_db() -> Path | None:
    try:
        with urllib.request.urlopen(ORIGIN + "/api/storage/identity", timeout=60) as r:
            idn = json.loads(r.read())
    except (urllib.error.URLError, OSError, json.JSONDecodeError):
        return None
    for s in (idn.get("sources") or []):
        cand = (s.get("evidence") or {}).get("database")
        if cand and Path(cand).is_file():
            return Path(cand)
    return None


def corpus(db: Path | None) -> dict:
    if db is None:
        return {"status": "NOT_MEASURED",
                "reason": f"{ORIGIN} 不可达或身份没给出可打开的库 ⇒ 不猜语料规模"}
    tables = ("sources", "source_versions", "claims", "evidence", "fact_candidates",
              "entities", "observations", "text_layers", "source_locations",
              "research_questions", "hypotheses", "jobs", "immutable_objects")
    con = sqlite3.connect("file:" + str(db) + "?mode=ro", uri=True)
    counts: dict[str, int] = {}
    present = {r[0] for r in con.execute("select name from sqlite_master where type='table'")}
    for t in tables:
        counts[t] = con.execute(f'select count(*) from "{t}"').fetchone()[0] if t in present else None
    con.close()
    return {"status": "MEASURED", "database": str(db), "database_bytes": db.stat().st_size,
            "tables_total": len(present), "counts": counts}


def code_lock() -> dict:
    r = subprocess.run([sys.executable, str(ROOT / "hcis" / "scripts" / "verify_code_lock.py")],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=600, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    try:
        body = json.loads(r.stdout)
    except json.JSONDecodeError:
        body = {"raw": (r.stdout or "")[:200]}
    return {"rc": r.returncode, "status": body.get("status"),
            "locked_files": len(body.get("locked_files") or body.get("checked") or []),
            "errors": body.get("errors") or []}


def main() -> int:
    manifest_env = ROOT / "desktop" / "RC0_DESKTOP_BUILD_MANIFEST.json"
    artifact_sha = None
    if manifest_env.is_file():
        artifact_sha = (json.loads(manifest_env.read_text(encoding="utf-8"))
                        .get("artifact") or {}).get("sha256")

    envelopes = {name: brief(INSTRUMENT / rel) for name, rel in ENVELOPES}
    disp_path = INSTRUMENT / "PHASE_F_GAP_DISPOSITION.json"
    gaps = {}
    if disp_path.is_file():
        disp = json.loads(disp_path.read_text(encoding="utf-8"))
        rows = disp.get("dispositions") or disp.get("items") or disp.get("gaps") or []
        by_cat: dict[str, list[str]] = {}
        for row in rows if isinstance(rows, list) else []:
            by_cat.setdefault(str(row.get("category")), []).append(str(row.get("gap_id")))
        gaps = {"registered_total": len(rows) if isinstance(rows, list) else None,
                "by_category": {k: sorted(v) for k, v in sorted(by_cat.items())},
                "counts": {k: len(v) for k, v in sorted(by_cat.items())},
                "rc0_blocker": sorted(by_cat.get("RC0_BLOCKER", [])),
                "source": str(disp_path), "source_sha256": sha256(disp_path)}
    else:
        gaps = {"status": "NOT_MEASURED", "reason": f"{disp_path} 不存在"}

    suite = envelopes.get("test_suite") or {}
    docs = {}
    for name in DOCUMENTS:
        p = INSTRUMENT / name
        docs[name] = ({"path": str(p), "sha256": sha256(p), "bytes": p.stat().st_size}
                      if p.is_file() else {"path": str(p), "present": False})

    payload = {
        "release": "HCIS RC0",
        "measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "origin_probed": ORIGIN,
        "artifact": {"exe_sha256": artifact_sha,
                     "bytes": (ROOT / "desktop" / "dist" / "HCIS" / "HCIS.exe").stat().st_size
                     if (ROOT / "desktop" / "dist" / "HCIS" / "HCIS.exe").is_file() else None,
                     "path": str(ROOT / "desktop" / "dist" / "HCIS" / "HCIS.exe")},
        "envelopes": envelopes,
        "test_suite": suite,
        "code_lock": code_lock(),
        "corpus": corpus(served_db()),
        "gaps": gaps,
        "documents": docs,
        "not_claimed": {
            "CLEAN_MACHINE": "NOT_MEASURED — 本机是开发机，§F18.1 不许写成 PASS",
            "desktop_ocr": "RESOURCES_MISSING — 桌面包有意排除 paddle/paddleocr/cv2",
            "place_geometries": "无 HTTP 出口（BLOCKED_EXTERNAL：无 WHG/CHGIS 授权）",
            "pixel_level_trace": "无 bbox 记录处一律 NOT_AVAILABLE，不画像素高亮",
            "level_a_items": gaps.get("by_category", {}).get("BLOCKED_CONTRACT", []),
            "recalculation_times": "last_recalculated_at 保持 null（没有真重算时间就不写）",
        },
        "self_reference_rule": "本清单不计算自己的哈希；封板信封才计算交付物哈希",
    }
    for name, allowed in EXPECT.items():
        got = envelopes.get(name, {}).get("status")
        envelopes.setdefault(name, {})["expected"] = sorted(allowed)
        envelopes[name]["meets_expectation"] = got in allowed
    blockers = sorted(set(EXPECT) - {n for n in EXPECT
                                     if envelopes.get(n, {}).get("meets_expectation")})
    payload["overall"] = "PASS" if (not blockers
                                    and payload["code_lock"]["status"] == "PASS"
                                    and gaps.get("rc0_blocker") == []) else "NOT_READY"
    payload["unmet_envelopes"] = blockers
    payload["code_lock_meets"] = payload["code_lock"]["status"] == "PASS"
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(json.dumps({"overall": payload["overall"],
                      "artifact": (payload["artifact"]["exe_sha256"] or "")[:16],
                      "tests": suite.get("tally"),
                      "code_lock": payload["code_lock"]["status"],
                      "corpus": payload["corpus"]["status"],
                      "gap_counts": gaps.get("counts"),
                      "missing_envelopes": [k for k, v in envelopes.items() if not v.get("present")]},
                     ensure_ascii=False, indent=1))
    print(f"→ {OUT}")
    return 0 if payload["overall"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
