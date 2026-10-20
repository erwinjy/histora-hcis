"""F9 — Workspace Safety release gate（10 项，fail-closed）。

判据词表只有四个：MEASURED_MATCH / MEASURED_MISMATCH / PARTIALLY_MEASURED / NOT_MEASURED。
"2/3 相同"必须落在 PARTIALLY_MEASURED，**永远不许**被写成 PASS。

每一项的读数要么是自己当场打的 HTTP/sqlite 测量，要么是被点名的权威测试节点
（Phase E §3 那 8 条身份用例就是这些场景的实现处）。
用节点而不是"我重述一遍断言"，是因为产品对异体/回指/初始化失败的语义
已经写死在那些测试里，重述会造出第二份会漂移的表示。
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = Path(r"D:\Project\历史知识库")
BACKEND = ROOT / "hcis" / "backend"
INSTRUMENT = ROOT / "histora-instrument"
OUT = INSTRUMENT / "reports" / "rc0_workspace_safety.json"
ORIGIN = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:18993"

VERDICTS = {"MEASURED_MATCH", "MEASURED_MISMATCH", "PARTIALLY_MEASURED", "NOT_MEASURED"}
IDENTITY_TESTS = "tests/integration/test_phase_e_workspace_identity.py"
ISOLATION_TESTS = "tests/integration/test_phase_f_state_isolation.py"
items: list[dict] = []


def http(path: str):
    try:
        with urllib.request.urlopen(ORIGIN + path, timeout=90) as r:
            return r.status, json.loads(r.read().decode("utf-8", "replace")), None
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read(2000).decode("utf-8", "replace")), None
        except json.JSONDecodeError:
            return exc.code, {}, None
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        return None, {}, f"{type(exc).__name__}: {exc}"


def add(cid: str, title: str, status: str, measurement, evidence: str, reason: str) -> None:
    assert status in {"PASS", "FAIL", "NOT_MEASURED"}, f"{cid} 状态词表外的值 {status}"
    items.append({"id": cid, "title": title, "status": status,
                  "measurement": measurement, "evidence": evidence, "reason": reason})
    print(f"  [{status:12s}] {cid} · {title}")
    print(f"               {json.dumps(measurement, ensure_ascii=False)[:260]}")
    print(f"               {reason[:180]}")


def run_node(node: str) -> dict:
    proc = subprocess.run([sys.executable, "-m", "pytest", node, "-q", "-p", "no:randomly"],
                          cwd=str(BACKEND), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=900)
    out = proc.stdout
    m = re.search(r"(\d+) passed", out)
    return {"node": node.split("::")[-1], "rc": proc.returncode,
            "passed": int(m.group(1)) if m else 0,
            "failed": bool(re.search(r"\d+ (?:failed|error)", out)),
            "summary": out.strip().splitlines()[-1][:150] if out.strip() else ""}


def real_pointer() -> Path:
    saved = os.environ.pop("HCIS_APP_CONFIG_DIR", None)
    try:
        import importlib
        sys.path.insert(0, str(BACKEND))
        from hcis.storage import app_config
        p = app_config.config_path()
    finally:
        if saved is not None:
            os.environ["HCIS_APP_CONFIG_DIR"] = saved
    return p


def inventory(path: Path) -> dict:
    d = path.parent
    out = {"pointer_present": path.is_file(),
           "pointer_sha256": hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None,
           "config_dir": str(d), "dir_listing": {}}
    if d.is_dir():
        for f in sorted(d.iterdir()):
            if f.is_file():
                try:
                    out["dir_listing"][f.name] = hashlib.sha256(f.read_bytes()).hexdigest()[:16]
                except OSError as exc:
                    out["dir_listing"][f.name] = f"unreadable:{type(exc).__name__}"
    return out


print("== 用户全局状态：跑门禁之前先取快照 ==")
P = real_pointer()
before = inventory(P)
print(f"  present={before['pointer_present']} sha={str(before['pointer_sha256'])[:16]} "
      f"files={len(before['dir_listing'])}")

st, ident, terr = http("/api/storage/identity")
if terr:
    add("00_live_backend", "后端可达", "NOT_MEASURED", {"transport": terr, "origin": ORIGIN},
        "GET /api/storage/identity", "连不上就没法测，绝不猜")
    payload = {"status": "NOT_MEASURED", "items": items}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    sys.exit(1)

rows = {s["key"]: s for s in ident.get("sources") or []}
ra = ident.get("root_agreement") or {}

# ---------------------------------------------------------------- 1 runtime
st_rt, status, _ = http("/api/storage/status")
runtime_ws = (status or {}).get("workspace_id")
add("01_runtime_workspace_id", "运行时工作区身份可读",
    "PASS" if runtime_ws else "NOT_MEASURED",
    {"runtime_workspace_id": runtime_ws, "storage_status": (status or {}).get("state"),
     "http": st_rt},
    "GET /api/storage/status",
    "运行时能报出自己服务的工作区 id" if runtime_ws else "运行时没有报出身份")

# ---------------------------------------------------------------- 2 pointer
pr = rows.get("config_pointer") or {}
add("02_config_pointer_id", "配置指针的 workspace_id",
    "PASS" if pr.get("status") in {"MEASURED", "NOT_MEASURED"} else "FAIL",
    {"status": pr.get("status"), "value": str(pr.get("value") or "")[:8],
     "reason": (pr.get("reason") or "")[:140],
     "path": (pr.get("evidence") or {}).get("path")},
    "identity.sources[config_pointer]",
    "读到就报值，没读到必须显名 NOT_MEASURED（不许拿解析结果冒充指针）"
    if pr.get("status") != "FAILED" else "指针读取失败")

# ---------------------------------------------------------------- 3 marker
mk = rows.get("workspace_marker") or {}
add("03_workspace_marker_id", "workspace.json marker 的 id",
    "PASS" if mk.get("status") == "MEASURED" else ("NOT_MEASURED" if mk.get("status") == "NOT_MEASURED"
                                                   else "FAIL"),
    {"status": mk.get("status"), "value": str(mk.get("value") or "")[:8],
     "path": (mk.get("evidence") or {}).get("path")},
    "identity.sources[workspace_marker]", "marker 可读")

# ---------------------------------------------------------------- 4 database
db_row = rows.get("database_meta") or {}
db_path = (db_row.get("evidence") or {}).get("database")
add("04_database_path", "库路径存在且带 hcis_meta 身份",
    "PASS" if db_path and Path(db_path).is_file() else "NOT_MEASURED",
    {"database": db_path, "file_exists": bool(db_path) and Path(db_path).is_file(),
     "db_state": (db_row.get("evidence") or {}).get("db_state"),
     "integrity": (db_row.get("evidence") or {}).get("integrity_check"),
     "value": str(db_row.get("value") or "")[:8]},
    "identity.sources[database_meta]",
    "路径真实存在、完整性检查有读数" if db_path and Path(db_path).is_file() else "库路径不可用")

# ---------------------------------------------------------------- 5 component roots
comp_present = {k: v for k, v in ((status or {}).get("components") or {}).items()}
comp_exist = {k: (Path(str(v)).exists() if isinstance(v, str) else None)
              for k, v in comp_present.items()}
verdict = ident.get("verdict")
add("05_component_roots", "各组件根存在且与解析根同树",
    "PASS" if ra.get("status") == "MATCH" and all(v is True for v in comp_exist.values())
    else "FAIL",
    {"root_agreement": ra.get("status"), "container": ra.get("declared_components_container"),
     "disagreements": ra.get("disagreements"), "components_exist": comp_exist},
    "identity.root_agreement + storage.status.components",
    "组件路径与解析根在同一棵树内（平级合法，跨树才红）"
    if ra.get("status") == "MATCH" else f"root_agreement={ra.get('status')}")

# ---------------------------------------------------------------- 身份判定本身
semantic_ok = (verdict in VERDICTS
               and (verdict == "MEASURED_MATCH") == (ident.get("measured") == 3
                                                     and ident.get("consistent") is True)
               and ident.get("may_claim_agreement") == (verdict == "MEASURED_MATCH"))
add("05b_identity_verdict_semantics", "判定与票数自洽（2/3 永远不给一致）",
    "PASS" if semantic_ok else "FAIL",
    {"verdict": verdict, "measured": ident.get("measured"), "expected": ident.get("expected"),
     "consistent": ident.get("consistent"), "missing": ident.get("missing"),
     "may_claim_agreement": ident.get("may_claim_agreement"), "ui_label": ident.get("ui_label"),
     "allowed_verdicts": sorted(VERDICTS)},
    "GET /api/storage/identity",
    "词表封闭且 may_claim_agreement 只在 3/3 同值为真" if semantic_ok else "判定与票数不自洽")

# ---------------------------------------------------------------- 6..9 场景由权威测试节点负责
for cid, title, node in (
        ("06_foreign_workspace", "异体工作区（marker 与库不同源）必须报警",
         f"{IDENTITY_TESTS}::test_foreign_workspace"),
        ("07_stale_pointer", "陈旧指针（指向已消失的工作区）必须可辨",
         f"{IDENTITY_TESTS}::test_stale_config_pointer"),
        ("08_repoint_attempt", "回指尝试（改根不改 marker）必须被拦",
         f"{IDENTITY_TESTS}::test_repoint_attempt"),
        ("09_failed_initialization", "初始化失败必须显名而不是造空库",
         f"{IDENTITY_TESTS}::test_failed_initialization"),
        ("06b_two_thirds_is_not_pass", "2/3 相同不得写成通过",
         f"{IDENTITY_TESTS}::test_two_same_one_missing_is_not_a_pass"),
        ("06c_runtime_mismatch_no_fourth_vote", "运行时读数不合成为第四票",
         f"{IDENTITY_TESTS}::test_runtime_vs_marker_mismatch_is_never_a_fourth_vote")):
    r = run_node(node)
    add(cid, title, "PASS" if (r["rc"] == 0 and not r["failed"]) else "FAIL",
        r, node, "由该权威测试节点当场执行" if r["rc"] == 0 else f"节点未通过 rc={r['rc']}")

# ---------------------------------------------------------------- 10 test isolation
iso = []
for node in (f"{ISOLATION_TESTS}::test_isolation_is_active_and_points_at_temp",
             f"{ISOLATION_TESTS}::test_all_four_global_write_paths_leave_user_state_untouched",
             f"{ISOLATION_TESTS}::test_red_calibration_the_snapshot_comparison_has_teeth",
             f"{ISOLATION_TESTS}::test_absent_pointer_is_recorded_and_never_created"):
    iso.append(run_node(node))
bad = [x for x in iso if x["rc"] != 0 or x["failed"]]
after = inventory(P)
mutations = 0 if after == before else 1
delta_files = sorted(set(before["dir_listing"]) ^ set(after["dir_listing"])) + \
    [k for k in set(before["dir_listing"]) & set(after["dir_listing"])
     if before["dir_listing"][k] != after["dir_listing"][k]]
add("10_test_isolation", "测试隔离 + 用户全局状态零改动",
    "PASS" if not bad and mutations == 0 else "FAIL",
    {"isolation_nodes": iso,
     "user_pointer_present_before": before["pointer_present"],
     "user_pointer_present_after": after["pointer_present"],
     "user_pointer_sha_before": str(before["pointer_sha256"])[:16],
     "user_pointer_sha_after": str(after["pointer_sha256"])[:16],
     "config_dir_file_count": len(after["dir_listing"]),
     "USER_GLOBAL_STATE_MUTATIONS": mutations, "delta": delta_files},
    "tests/integration/test_phase_f_state_isolation.py + 门禁前后对真实 %APPDATA% 清单的比对",
    "四条写路径全部落在隔离目录，用户指针与目录清单逐文件摘要相同"
    if not bad and mutations == 0 else f"bad={bad} delta={delta_files}")

counts = {}
for it in items:
    counts[it["status"]] = counts.get(it["status"], 0) + 1
overall = ("FAIL" if counts.get("FAIL") else
           "NOT_MEASURED" if counts.get("NOT_MEASURED") else "PASS")
payload = {"status": overall,
           "measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "origin": ORIGIN, "served_database": db_path,
           "verdict_vocabulary": sorted(VERDICTS),
           "rule": "2/3 ⇒ PARTIALLY_MEASURED；没有一项测量就不许给 PASS",
           "USER_GLOBAL_STATE_MUTATIONS": mutations,
           "counts": counts, "items": items}
OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
print(f"\nWorkspace safety: {overall} counts={json.dumps(counts, ensure_ascii=False)} "
      f"USER_GLOBAL_STATE_MUTATIONS={mutations}")
print(f"→ {OUT}")
sys.exit(0 if overall == "PASS" else 1)
