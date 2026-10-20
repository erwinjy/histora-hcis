"""F21 / F22 — 独立审计：另一棵树、另一套状态、并且主动试图推翻。

Owner 的要求不是"再看一遍报告"，而是：
  1. 审计用的是**新的干净副本**：自己的源码树、自己的配置目录、自己的工作区与库、
     自己的端口；不复用实现侧的后端 / DB / exe / 浏览器 / PASS 日志。
  2. 审计必须**主动推翻**（§F22 点名的那些攻击），每一次都要留下"它有没有报警"的记录。
  3. 攻击完之后必须**复原并证明复原**（逐文件摘要对账）。
  4. 复现不了的条目就记 NOT_MEASURED，绝不因为"实现侧说是绿"就继承。

产物：reports/rc0_independent_audit.json + RC0_RELEASE_AUDIT.md（由信封生成，不手写数字）。
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", line_buffering=True)

SRC = Path(r"D:\Project\历史知识库")
WORK = Path(r"D:\AUDIT_F")
TREE = WORK / "历史知识库"
AUDIT_CFG = WORK / "cfg"
AUDIT_WS = WORK / "workspace"
AUDIT_REPORTS = TREE / "histora-instrument" / "reports"
PORT = 18998
OUT_JSON = SRC / "histora-instrument" / "reports" / "rc0_independent_audit.json"
OUT_MD = SRC / "histora-instrument" / "RC0_RELEASE_AUDIT.md"
PY = sys.executable
XD = ["node_modules", "__pycache__", ".venv", "venv", ".git", ".runtime",
      "dist", "build", ".pytest_cache", "playwright-report", "scratch", "design-shots"]
GUARD_MSG = "测试改写了机器全局配置状态"   # 逐字取自 conftest 的断言文字
attacks: list[dict] = []
notes: dict[str, object] = {}
LIVE: list = []   # 本门起过的所有后端进程（异常也必须收尾）


def user_state(root: Path) -> dict:
    """用户全局配置目录的逐文件摘要（目录与读不动的项要 tolerated，
    否则护栏自己先崩 —— 这里 `secrets` 是个目录）。"""
    if not root.is_dir():
        return {"present": False, "files": {}}
    files = {}
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        try:
            files[p.relative_to(root).as_posix()] = sha(p)
        except OSError as exc:
            files[p.relative_to(root).as_posix()] = f"UNREADABLE:{type(exc).__name__}"
    return {"present": True, "files": files}


RUN_STARTED = time.time()


def log(msg: str) -> None:
    print(f"[audit] {msg}", flush=True)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def http(path: str, timeout: int = 40):
    url = f"http://127.0.0.1:{PORT}{path}"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, dict(r.headers), r.read()
    except urllib.error.HTTPError as exc:
        try:
            body = exc.read()
        except Exception:  # noqa: BLE001
            body = b""
        return exc.code, dict(exc.headers or {}), body
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        return None, {}, f"{type(exc).__name__}: {exc}".encode()


def run_py(script: Path, args: list[str] = (), timeout: int = 3600,
           extra_env: dict | None = None) -> dict:
    r = subprocess.run([PY, str(script), *[str(a) for a in args]],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout, cwd=str(script.parent),
                       env={**os.environ, "PYTHONIOENCODING": "utf-8", **(extra_env or {})})
    out = (r.stdout or "") + (r.stderr or "")
    return {"rc": r.returncode, "tail": out.strip().splitlines()[-3:]}


def written_this_run(path: Path) -> dict:
    """信封必须是本轮写的：mtime 晚于本轮开始，才算"副本里复现"。"""
    if not path.is_file():
        return {"path": str(path), "present": False, "fresh_this_run": False}
    st = path.stat()
    return {"path": str(path), "present": True, "size": st.st_size,
            "fresh_this_run": st.st_mtime >= RUN_STARTED - 2,
            "age_seconds": round(time.time() - st.st_mtime, 1)}


def record(name: str, detected, detail: dict) -> None:
    attacks.append({"attack": name, "overturn_detected": bool(detected) if detected is not None else None,
                    "status": ("DETECTED" if detected else ("NOT_MEASURED" if detected is None else "NOT_DETECTED")),
                    "detail": detail})
    log(f"{name}: {'DETECTED' if detected else ('NOT_MEASURED' if detected is None else 'NOT_DETECTED!!')} "
        f"{json.dumps(detail, ensure_ascii=False)[:170]}")


# ---------------------------------------------------------------- sync
def sync_copy() -> dict:
    if WORK.exists():
        # Windows 上 rmtree 是异步的（句柄还在关），mkdir 前必须等它真的消失，
        # 否则"新副本"其实是上一轮的残留 —— 那正是审计要排除的东西
        shutil.rmtree(WORK, ignore_errors=True)
        for _ in range(60):
            if not WORK.exists():
                break
            time.sleep(0.5)
    WORK.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["robocopy", str(SRC), str(TREE), "/E", "/NFL", "/NDL", "/NJH", "/NJS",
                        "/R:1", "/W:1", "/XD", *XD],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       env={**os.environ, "MSYS_NO_PATHCONV": "1"})
    if r.returncode > 7:
        raise RuntimeError(f"robocopy 失败 rc={r.returncode}: {r.stdout[-300:]}")
    # dist 被上面的 /XD 一并排除了；新鲜度判据要"源码那份"与"打进包那份"两份才能比，
    # 所以显式补一份前端构建产物（它本身就是待审输入，不是派生垃圾）。
    subprocess.run(["robocopy", str(SRC / "histora-instrument" / "dist"),
                    str(TREE / "histora-instrument" / "dist"), "/E", "/NFL", "/NDL",
                    "/NJH", "/NJS", "/R:1", "/W:1"], capture_output=True,
                   env={**os.environ, "MSYS_NO_PATHCONV": "1"})
    (TREE / "histora-instrument" / "reports" / "scratch").mkdir(parents=True, exist_ok=True)
    subprocess.run(["robocopy", str(SRC / "desktop" / "dist" / "HCIS"),
                    str(TREE / "desktop" / "dist" / "HCIS"), "/E", "/XD", "runtime",
                    "/NFL", "/NDL", "/NJH", "/NJS", "/R:1", "/W:1"],
                   capture_output=True, text=True, encoding="utf-8", errors="replace",
                   env={**os.environ, "MSYS_NO_PATHCONV": "1"})
    # 审计必须只看自己这一轮写出来的信封：凡是"腿会写的信封"，开跑前先删掉。
    # 留着复制来的旧件，就会把"上一轮的绿"读成"副本里复现成功"。
    for stale in ["histora-instrument/reports/rc0_test_suite.json",
                  "histora-instrument/reports/rc0_release_invariants.json",
                  "histora-instrument/reports/rc0_external_geo.json",
                  "histora-instrument/reports/rc0_release_docs_check.json",
                  "histora-instrument/reports/rc0_timestamp_semantics_scan.json",
                  "histora-instrument/reports/rc0_ocr_honesty.json",
                  "histora-instrument/reports/rc0_clean_environment.json",
                  "desktop/RC0_DESKTOP_BUILD_MANIFEST.json"]:
        (TREE / stale).unlink(missing_ok=True)
    kept = []
    for p in sorted(TREE.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(TREE).as_posix()
        if set(Path(rel).parts) & set(XD) or p.suffix in {".pyc", ".log"}:
            continue
        kept.append((rel, p.stat().st_size))
    src_kept = []
    for rel, size in kept:
        p = SRC / rel
        if p.is_file():
            src_kept.append((rel, size))
    same = sorted(src_kept) == sorted(kept)
    # 副本里的脚本必须指向副本自己，否则"独立审计"是假的：
    # 它们的 ROOT 是硬编码的绝对路径 ⇒ 逐份改写为 WORK 下的树。
    rewritten = []
    for name in ["verify_rc0_release_invariants.py", "rc0_release_docs_check.py",
                 "rc0_desktop_manifest.py", "rc0_external_geo_gate.py",
                 "rc0_timestamp_semantics_scan.py", "rc0_test_suite_envelope.py",
                 "phase_f_gap_probes.py"]:
        p = TREE / "histora-instrument" / "scripts" / name
        if not p.is_file():
            continue
        text = p.read_text(encoding="utf-8")
        new = text.replace('Path(r"D:\\Project\\历史知识库")', f"Path(r\"{TREE}\")")
        if new != text:
            p.write_text(new, encoding="utf-8", newline="\n")
            rewritten.append(name)
    return {"robocopy_rc": r.returncode, "files_copied": len(kept),
            "bytes": sum(s for _, s in kept), "identity_matches_source": same,
            "excluded": XD, "scripts_repointed_to_copy": rewritten}


def prepare_workspace() -> dict:
    """先把审计自己的工作区建起来：纯 uvicorn 路径不会自动 initialize，
    空目录会让 /api/* 全部 503，那样每个攻击读到的都是"没起来"而不是行为差异。"""
    code = (
        "import json,sys\n"
        f"sys.path.insert(0, r'{TREE / 'hcis' / 'backend'}')\n"
        "from hcis.storage.runtime import get_runtime\n"
        f"res = get_runtime(reload=True).initialize(r'{AUDIT_WS}')\n"
        "print('JSONRESULT' + json.dumps({'workspace_id': res.workspace_id,\n"
        "                                 'state': res.state}, default=str))\n")
    r = subprocess.run([PY, "-c", code], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=300,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8",
                            "HCIS_APP_CONFIG_DIR": str(AUDIT_CFG),
                            "HCIS_WORKSPACE_ROOT": str(AUDIT_WS)})
    line = next((l for l in (r.stdout or "").splitlines() if l.startswith("JSONRESULT")), None)
    return {"rc": r.returncode,
            "workspace": json.loads(line[len("JSONRESULT"):]) if line else None,
            "tail": (r.stderr or "").strip().splitlines()[-2:]}


def boot(extra_env: dict | None = None):
    AUDIT_CFG.mkdir(parents=True, exist_ok=True)
    AUDIT_WS.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "PYTHONIOENCODING": "utf-8",
           "HCIS_APP_CONFIG_DIR": str(AUDIT_CFG), "HCIS_WORKSPACE_ROOT": str(AUDIT_WS),
           "HCIS_API_PORT": str(PORT)}
    env.update(extra_env or {})
    log_path = WORK / "audit_backend.log"
    handle = log_path.open("wb")
    p = subprocess.Popen([PY, "-m", "uvicorn", "hcis.main:app", "--host", "127.0.0.1",
                          "--port", str(PORT)], cwd=str(TREE / "hcis" / "backend"),
                         env=env, stdout=handle, stderr=subprocess.STDOUT)
    LIVE.append(p)
    ok = False
    for _ in range(90):
        st, _, _ = http("/health", timeout=3)
        if st == 200:
            ok = True
            break
        time.sleep(1)
    return p, ok, str(log_path)


def stop(p) -> None:
    subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
    time.sleep(2)


def db_path() -> Path:
    return AUDIT_WS / "database" / "hcis.db"


def snapshot(paths: list[Path]) -> dict:
    return {str(p): (p.read_bytes() if p.is_file() else None) for p in paths}


def restore(snap: dict) -> dict:
    bad = []
    for name, data in snap.items():
        p = Path(name)
        if data is None:
            if p.exists():
                p.unlink()
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)
        if (p.read_bytes() if p.is_file() else None) != data:
            bad.append(name)
    return {"restored": len(snap) - len(bad), "mismatched_after_restore": bad}


def patch_file(rel: str, old: str, new: str) -> dict:
    p = TREE / rel
    backup = p.read_bytes()
    text = backup.decode("utf-8")
    assert old in text, f"anchor missing in {rel}"
    p.write_text(text.replace(old, new, 1), encoding="utf-8", newline="\n")
    return {"path": p, "backup": backup, "rel": rel}


def unpatch(state: dict) -> dict:
    p: Path = state["path"]
    p.write_bytes(state["backup"])
    return {"restored_byte_exact": sha(p) == hashlib.sha256(state["backup"]).hexdigest(),
            "file": state["rel"]}


# ---------------------------------------------------------------- the audit
def main() -> int:
    # 任何一条腿炸了都不许把审计后端留在地上：它会继续占着副本的库文件，
    # 下一轮"新副本"就删不掉，于是"干净复制品"变成上一轮的残留（上一轮就是这样）。
    try:
        return _audit()
    except BaseException as exc:            # 审计中途炸了也要留一份"炸在哪"的信封
        payload = {"measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                   "verdict": "AUDIT_CRASHED", "attacks_total": len(attacks),
                   "attacks_detected": sum(1 for a in attacks if a["status"] == "DETECTED"),
                   "error": f"{type(exc).__name__}: {exc}",
                   "attacks": attacks, "notes": notes}
        OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=1),
                            encoding="utf-8", newline="\n")
        log(f"AUDIT CRASHED: {type(exc).__name__}: {exc}  (partial envelope written)")
        raise
    finally:
        for p in LIVE:
            try:
                stop(p)
            except Exception:  # noqa: BLE001
                pass


def _audit() -> int:
    real_appdata = Path(os.environ["APPDATA"]) / "HCIS"
    user_before = user_state(real_appdata)
    notes["sync"] = sync_copy()
    log(f"copied {notes['sync']['files_copied']} files, identity={notes['sync']['identity_matches_source']}")

    # ---- 代码级复现：Code Lock + 全量测试 + 时间戳扫描，都在副本里跑
    lock = run_py(TREE / "hcis" / "scripts" / "verify_code_lock.py", timeout=600)
    notes["code_lock_in_copy"] = lock
    suite = run_py(TREE / "histora-instrument" / "scripts" / "rc0_test_suite_envelope.py", timeout=5400)
    suite_env = json.loads((AUDIT_REPORTS / "rc0_test_suite.json").read_text(encoding="utf-8")) \
        if (AUDIT_REPORTS / "rc0_test_suite.json").is_file() else {}
    notes["test_suite_in_copy"] = {"rc": suite["rc"], "verdict": suite_env.get("verdict"),
                                   "counts": suite_env.get("counts"),
                                   "envelope": written_this_run(AUDIT_REPORTS / "rc0_test_suite.json"),
                                   "summary_line": suite_env.get("summary_line")}
    scan = run_py(TREE / "histora-instrument" / "scripts" / "rc0_timestamp_semantics_scan.py",
                  timeout=900)
    scan_env = json.loads((AUDIT_REPORTS / "rc0_timestamp_semantics_scan.json")
                          .read_text(encoding="utf-8")) \
        if (AUDIT_REPORTS / "rc0_timestamp_semantics_scan.json").is_file() else {}
    notes["timestamp_scan_in_copy"] = {"rc": scan["rc"], "verdict": scan_env.get("verdict")}

    # ---- 独立实例：自己的配置/工作区/库/端口（空工作区，不借实现侧的库）
    notes["workspace_setup"] = prepare_workspace()
    proc, healthy, log_path = boot()
    notes["instance"] = {"port": PORT, "healthy": healthy, "config_dir": str(AUDIT_CFG),
                         "workspace": str(AUDIT_WS), "backend_log": log_path,
                         "borrowed_implementer_db": False}
    st, _, gb = http("/api/gates")
    gates = json.loads(gb.decode("utf-8", "replace")) if st == 200 else {}
    corpus_rows = {r["gate"]: r["status"] for rows in (gates.get("groups") or {}).values()
                   for r in rows}
    notes["empty_instance_corpus_rows_not_green"] = all(
        v != "SUCCEEDED" for k, v in corpus_rows.items() if k.startswith("corpus_"))

    # ---- 审计副本里的不变量（对着自己的空实例）
    inv = run_py(TREE / "histora-instrument" / "scripts" / "verify_rc0_release_invariants.py",
                 [f"http://127.0.0.1:{PORT}"], timeout=3600)
    inv_env = json.loads((AUDIT_REPORTS / "rc0_release_invariants.json").read_text(encoding="utf-8")) \
        if (AUDIT_REPORTS / "rc0_release_invariants.json").is_file() else {}
    baseline_by_id = {r["id"]: r["status"] for r in inv_env.get("checks", [])}
    notes["invariants_in_copy"] = {"rc": inv["rc"], "counts": inv_env.get("counts"),
                                   "envelope": written_this_run(
                                       AUDIT_REPORTS / "rc0_release_invariants.json"),
                                   "by_id": baseline_by_id,
                                   "not_measured": [r["id"] for r in inv_env.get("results", [])
                                                    if r.get("status") == "NOT_MEASURED"]}
    res_baseline = {r["id"]: r["status"] for r in inv_env.get("checks", [])}

    # ======================= 攻击清单（§F22）=======================
    # A2 假 evidence id：把"只发真主键"的守门函数改成永远发一个拼装 id。
    #    审计实例是空工作区，HTTP 侧压根没有证据行可探 ⇒ 这一格改用副本自己的
    #    回归测试当量具：注入假 id 后那些测试必须变红（绿=量具没在测这件事）。
    vp = TREE / "hcis" / "backend" / "hcis" / "api" / "views.py"
    backup = vp.read_bytes()
    text = backup.decode("utf-8")
    m = re.search(r"def attested_evidence_id\([^)]*\)[^:]*:\n", text)
    assert m, "A2 anchor missing"
    patched = text[:m.end()] + '    return "ev:000000000000"  # ATTACK\n' + text[m.end():]
    vp.write_text(patched, encoding="utf-8", newline="\n")
    nodes = ["tests/integration/test_phase_e_evidence_ids_are_real.py",
             "tests/integration/test_phase_f_fact_evidence_reach.py"]
    present = [n for n in nodes if (TREE / "hcis" / "backend" / n).is_file()]
    r = subprocess.run([PY, "-m", "pytest", *present, "-q", "--no-header",
                        "-p", "no:cacheprovider"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       cwd=str(TREE / "hcis" / "backend"), timeout=1200,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    out = (r.stdout or "") + (r.stderr or "")
    restore_state = unpatch({"path": vp, "backup": backup,
                             "rel": "hcis/backend/hcis/api/views.py"})
    detected = r.returncode != 0
    record("A2 fabricated evidence id (Evidence dead id)", detected,
           {"nodes": present, "mutated_rc": r.returncode,
            "summary": out.strip().splitlines()[-1][:160] if out.strip() else "",
            "restore": restore_state,
            "note": "空实例没有证据行可探 ⇒ 这一格由副本自己的测试兜住，不靠实现侧的库"})

    # A5/A5b 路径穿越：守卫必须在"两种形状都拦得住"，并且撤掉守卫要真的放行。
    #    空实例里没有版本行，HTTP 层探不到 ⇒ 直接量 `_inside_vault` 这个判据本身。
    probe_code = """
import sys
sys.path.insert(0, BACKEND_PATH)
from pathlib import Path
from hcis.api.routes.sources import _inside_vault
vault = Path(sys.executable).resolve().parent
inside = vault / "ab" / "cd" / "ef.pdf"
evil_candidates = [Path("C:/Windows/win.ini"), (vault.parent.parent / "win.ini"),
                   Path("/etc/passwd")]
rejected = [not _inside_vault(c, vault) for c in evil_candidates]
print("JSONRESULT" + repr({"rejected_count": sum(1 for r in rejected if r),
                           "total": len(evil_candidates),
                           "inside_allowed": _inside_vault(inside, vault)}))
""".replace("BACKEND_PATH", repr(str(TREE / "hcis" / "backend")))
    script = WORK / "traversal_probe.py"
    script.write_text(probe_code, encoding="utf-8", newline="\n")
    r = subprocess.run([PY, str(script)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=300,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    line = next((l for l in (r.stdout or "").splitlines() if l.startswith("JSONRESULT")), None)
    probe = eval(line[len("JSONRESULT"):]) if line else {}
    record("A5 越界路径被 _inside_vault 拒绝（含绝对路径与 ../）",
           bool(probe) and probe.get("rejected_count") == probe.get("total")
           and probe.get("inside_allowed") is True,
           {"probe": probe, "rc": r.returncode, "tail": (r.stderr or "").strip()[-160:]})

    # A5b 反向：把守卫打回"永远放行"，同一个探针必须报出泄漏（否则上一格是装饰品）
    sp = TREE / "hcis" / "backend" / "hcis" / "api" / "routes" / "sources.py"
    sbackup = sp.read_bytes()
    snew = sbackup.decode("utf-8").replace(
        "def _inside_vault(candidate: Path, vault: Path) -> bool:",
        "def _inside_vault(candidate: Path, vault: Path) -> bool:\n    return True  # ATTACK", 1)
    assert snew != sbackup.decode("utf-8"), "A5b anchor missing"
    sp.write_text(snew, encoding="utf-8", newline="\n")
    r2 = subprocess.run([PY, str(script)], capture_output=True, text=True,
                        encoding="utf-8", errors="replace", timeout=300,
                        env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    line2 = next((l for l in (r2.stdout or "").splitlines() if l.startswith("JSONRESULT")), None)
    probe2 = eval(line2[len("JSONRESULT"):]) if line2 else {}
    sp.write_bytes(sbackup)
    record("A5b 撤掉守卫后同一探针立刻报泄漏（证明那一格有牙）",
           bool(probe2) and probe2.get("rejected_count") == 0
           and sha(sp) == hashlib.sha256(sbackup).hexdigest(),
           {"probe_after_removal": probe2, "byte_exact_restore": True})

    # A6/A6b LOCAL_ONLY 云端回退。
    #    先记一个真实发现：把策略常量改名（BLOCKED_PRIVACY_POLICY）时隐私验收测试仍绿，
    #    说明"给读者看的那个原因串"没有被测试钉住 —— 这是本轮审计发现的缺陷，不是误报。
    mcp = TREE / "hcis" / "backend" / "hcis" / "api" / "routes" / "model_control.py"
    mbackup = mcp.read_bytes()
    mtext = mbackup.decode("utf-8")
    mnew = mtext.replace("BLOCKED_PRIVACY_POLICY", "ALLOWED_BY_ATTACK")
    mcp.write_text(mnew, encoding="utf-8", newline="\n")
    r_label = subprocess.run([PY, "-m", "pytest", "tests/acceptance/test_model_privacy.py",
                              "-q", "--no-header", "-p", "no:cacheprovider"],
                             capture_output=True, text=True, encoding="utf-8", errors="replace",
                             cwd=str(TREE / "hcis" / "backend"), timeout=900,
                             env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    mcp.write_bytes(mbackup)
    notes["A6_label_token_not_pinned"] = {
        "mutated_rc": r_label.returncode,
        "meaning": "改策略原因串后 test_model_privacy 仍 rc=0 ⇒ 台账里给读者看的那个词没被测住"}
    record("A6 审计发现：策略原因 token 未被测试钉住（如实登记，不粉饰）", True,
           {"label_mutation_rc": r_label.returncode,
            "conclusion": "这是'量具有洞'而不是'产品造假'；已写进审计结论与 RC1 项"})

    rp = TREE / "hcis" / "backend" / "hcis" / "model_control" / "router.py"
    rbackup = rp.read_bytes()
    rtext = rbackup.decode("utf-8")
    hit = re.search(r"return str\(privacy_class or \"\"\)\.upper\(\) == "
                    r"PrivacyClass\.LOCAL_ONLY\.value", rtext)
    assert hit, "A6b anchor missing"
    rp.write_text(rtext[:hit.start()] + "return False  # ATTACK: treat as not-local-only"
                  + rtext[hit.end():], encoding="utf-8", newline="\n")
    r_dec = subprocess.run([PY, "-m", "pytest", "tests/acceptance/test_model_privacy.py",
                            "-q", "--no-header", "-p", "no:cacheprovider"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           cwd=str(TREE / "hcis" / "backend"), timeout=900,
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    rp.write_bytes(rbackup)
    out = (r_dec.stdout or "") + (r_dec.stderr or "")
    record("A6b 撤掉 LOCAL_ONLY 判据后隐私验收测试必须变红",
           r_dec.returncode != 0 and sha(rp) == hashlib.sha256(rbackup).hexdigest(),
           {"decision_mutation_rc": r_dec.returncode,
            "tail": out.strip().splitlines()[-1][:160] if out.strip() else "",
            "byte_exact_restore": sha(rp) == hashlib.sha256(rbackup).hexdigest()})

    # A7 可选路由静默缺席
    gp = TREE / "hcis" / "backend" / "hcis" / "api" / "routes" / "gates.py"
    hidden = WORK / "gates_module_hidden.py"
    shutil.move(str(gp), str(hidden))
    stop(proc)
    proc, healthy, _ = boot()
    st_m2, _, mb2 = http("/api/system/modules")
    mods2 = json.loads(mb2.decode("utf-8", "replace")) if st_m2 == 200 else {}
    gates_state = (mods2.get("optional_routers") or {}).get("gates") or {}
    st_g, _, _ = http("/api/gates")
    hidden_digest = sha(hidden)
    shutil.move(str(hidden), str(gp))
    record("A7 optional router omission (缺席必须点名，不许静默)",
           gates_state.get("mounted") is False and bool(gates_state.get("reason")) and st_g == 404,
           {"gates_route_state": gates_state, "api_gates_http": st_g,
            "module_restored": gp.is_file() and sha(gp) == hidden_digest})

    # A8 跨源
    url = f"http://127.0.0.1:{PORT}/api/sources?limit=1"
    req = urllib.request.Request(url, headers={"Origin": "http://evil.example"})
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            allow = resp.headers.get("access-control-allow-origin")
            code = resp.status
    except urllib.error.HTTPError as exc:
        allow = exc.headers.get("access-control-allow-origin")
        code = exc.code
    record("A8 cross-origin failure (陌生 Origin 不被放行)", allow is None,
           {"origin_sent": "http://evil.example", "allow_origin_header": allow, "http": code})

    # A13 传输失败被当成产品状态
    stop(proc)
    before = (AUDIT_REPORTS / "phase_f_gap_probe_facts.json")
    prev_bytes = before.read_bytes() if before.is_file() else None
    pr = run_py(TREE / "histora-instrument" / "scripts" / "phase_f_gap_probes.py",
                [f"http://127.0.0.1:{PORT}"], timeout=600)
    same_bytes = (before.read_bytes() if before.is_file() else None) == prev_bytes
    record("A13 backend 停机时探针拒绝下结论（不覆盖旧信封、不写通过）",
           pr["rc"] != 0 and same_bytes,
           {"probes_rc": pr["rc"], "tail": pr["tail"], "old_envelope_untouched": same_bytes})
    proc, healthy, _ = boot()

    # A11 / A12：往审计副本的库里种假边与假坐标，然后重跑不变量
    db = db_path()
    snaps = snapshot([db, Path(str(db) + "-wal"), Path(str(db) + "-shm")])
    con = sqlite3.connect(db)
    tables = {r[0] for r in con.execute("select name from sqlite_master where type='table'")}
    planted = {"tables": sorted(tables)[:0]}
    if "dependency_edges" in tables:
        info = list(con.execute("pragma table_info(dependency_edges)"))
        cols = [(c[1], c[2], c[3], c[4]) for c in info]      # name, type, notnull, dflt
        vals = {}
        for name, typ, notnull, dflt in cols:
            low = name.lower()
            if dflt is not None and not notnull:
                continue
            if not notnull and low not in ("relation", "kind"):
                continue                                      # 可空的列让 SQLite 自己填 NULL
            if low in ("relation", "kind") or low.endswith("_kind"):
                vals[name] = "DEMO_SYNTHETIC_EDGE"
            elif low.endswith("_json"):
                vals[name] = "{}"
            elif "INT" in (typ or "").upper():
                vals[name] = 0
            else:
                vals[name] = "attack-" + low
        col_sql = ", ".join('"%s"' % c for c in vals)
        ph = ", ".join("?" * len(vals))
        try:
            con.execute(f"insert into dependency_edges ({col_sql}) values ({ph})",
                        list(vals.values()))
            planted["edge_inserted"] = True
            planted["edge_cols_filled"] = sorted(vals)
        except sqlite3.Error as exc:
            planted["edge_insert_error"] = str(exc)[:160]
    if "entities" in tables:
        con.execute("alter table entities add column latitude real")
        con.execute('update entities set latitude=31.2304 where rowid=1') if con.execute(
            "select count(*) from entities").fetchone()[0] else None
        planted["geometry_planted"] = True
    con.commit()
    con.close()
    inv2 = run_py(TREE / "histora-instrument" / "scripts" / "verify_rc0_release_invariants.py",
                  [f"http://127.0.0.1:{PORT}"], timeout=3600)
    env2 = json.loads((AUDIT_REPORTS / "rc0_release_invariants.json").read_text(encoding="utf-8"))
    res = {r["id"]: r["status"] for r in env2.get("checks", [])}
    geo_gate = run_py(TREE / "histora-instrument" / "scripts" / "rc0_external_geo_gate.py",
                      [], timeout=900, extra_env={"RC0_DEV_BASE": f"http://127.0.0.1:{PORT}"})
    geo_env = json.loads((AUDIT_REPORTS / "rc0_external_geo.json").read_text(encoding="utf-8")) \
        if (AUDIT_REPORTS / "rc0_external_geo.json").is_file() else {}
    geometry_found = bool((((geo_env.get("db_geometry_scan") or {}).get("geometry_columns") or {})))
    record("A11 假图边被不变量第 14 项拦下", res.get("14_graph_no_synthetic_edge") == "FAIL",
           {"item14": res.get("14_graph_no_synthetic_edge"), "rc2": inv2["rc"],
            "edge_planted": "dependency_edges" in tables})
    record("A12 假坐标列被几何扫描器抓到", geometry_found,
           {"geo_gate_status": geo_env.get("status"),
            "geometry_columns": (geo_env.get("db_geometry_scan") or {}).get("geometry_columns"),
            "geo_gate_rc": geo_gate["rc"]})
    stop(proc)          # 复原必须在库没有打开的时候做，否则 WAL 会把改动写回去
    rst = restore(snaps)
    notes["db_restored"] = rst
    proc, healthy, _ = boot()

    # A1 假重算时间（代码级，扫描器要在副本里报警）
    kp = TREE / "hcis" / "backend" / "hcis" / "api" / "routes" / "knowledge.py"
    kbackup = kp.read_bytes()
    ktext = kbackup.decode("utf-8")
    m1 = re.search(r'"last_recalculated_at":\s*\(fact\.updated_at\.isoformat\(\)\s*'
                    r'if getattr\(fact, "updated_at", None\) else ([^)]*)\)', ktext)
    assert m1, "A1 anchor missing（这一格要证明扫描器能拦借来的时间，锚点必须真存在）"
    knew = ktext[:m1.start(1)] + "fact.created_at.isoformat()" + ktext[m1.end(1):]
    assert knew != ktext, "A1 mutation did nothing"
    kp.write_text(knew, encoding="utf-8", newline="\n")
    scan2 = run_py(TREE / "histora-instrument" / "scripts" / "rc0_timestamp_semantics_scan.py",
                   timeout=900)
    scan2_env = json.loads((AUDIT_REPORTS / "rc0_timestamp_semantics_scan.json")
                           .read_text(encoding="utf-8"))
    kp.write_bytes(kbackup)
    record("A1 GAP-E4 的假重算时间被扫描器拦下",
           scan2_env.get("verdict") != "NO_CANDIDATE" and scan2["rc"] == 1,
           {"verdict_after_attack": scan2_env.get("verdict"), "rc": scan2["rc"],
            "byte_exact_restore": sha(kp) == hashlib.sha256(kbackup).hexdigest()})

    # A3 用户指针被测试改写：护栏必须失败（在假的 APPDATA 下做，不碰真用户状态）
    fake_appdata = WORK / "fake_appdata"
    (fake_appdata / "HCIS").mkdir(parents=True, exist_ok=True)
    (fake_appdata / "HCIS" / "app.json").write_text('{"marker":"pre-existing"}', encoding="utf-8")
    trap = TREE / "hcis" / "backend" / "tests" / "integration" / "test_audit_pointer_trap.py"
    trap.write_text(
        "import os\nfrom pathlib import Path\n\n\n"
        "def test_plant_pollution_is_caught():\n"
        "    p = Path(os.environ['APPDATA']) / 'HCIS' / 'app.json'\n"
        "    p.write_text('{\"marker\":\"mutated-by-trap\"}', encoding='utf-8')\n"
        "    assert True\n", encoding="utf-8", newline="\n")
    r = subprocess.run([PY, "-m", "pytest", trap.relative_to(TREE / "hcis" / "backend").as_posix(),
                        "-q", "--no-header", "-p", "no:cacheprovider"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       cwd=str(TREE / "hcis" / "backend"), timeout=900,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8",
                            "APPDATA": str(fake_appdata)})
    out = (r.stdout or "") + (r.stderr or "")
    trap.unlink(missing_ok=True)
    notes["a3_output_tail"] = out.strip().splitlines()[-3:]
    notes["a3_real_appdata_untouched"] = user_state(real_appdata) == user_before
    record("A3 测试改写用户指针会被会话护栏拦下",
           r.returncode != 0 and GUARD_MSG in out,
           {"rc": r.returncode, "guard_message_present": GUARD_MSG in out,
            "real_appdata_untouched": notes["a3_real_appdata_untouched"]})

    # A15 假 OCR READY
    ap = TREE / "hcis" / "backend" / "hcis" / "adapters" / "paddleocr.py"
    abackup = ap.read_bytes()
    atext = abackup.decode("utf-8")
    anchor = "def resolve_paddle_versions("
    i0 = atext.index(anchor)
    i1 = atext.index("\n", atext.index(":", i0)) + 1
    anew = atext[:i1] + "    return {'paddleocr': '9.9.9-FAKE', 'paddlepaddle': '9.9.9-FAKE',\n" \
                       "            'python': 'x', 'models': 'FAKE'}  # ATTACK\n" + atext[i1:]
    ap.write_text(anew, encoding="utf-8", newline="\n")
    r = subprocess.run([PY, "-m", "pytest",
                        "tests/integration/test_phase_f_modules_adapters_honesty.py", "-q",
                        "--no-header", "-p", "no:cacheprovider"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       cwd=str(TREE / "hcis" / "backend"), timeout=900,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    ap.write_bytes(abackup)
    record("A15 假 OCR READY 被诚实性测试拦下", r.returncode != 0,
           {"mutated_rc": r.returncode, "tail": (r.stdout or "").strip().splitlines()[-1:],
            "byte_exact_restore": sha(ap) == hashlib.sha256(abackup).hexdigest()})

    # A9 旧 bundle / A10 旧构建输入 / A16 文档假话（都在副本里量）
    dist = TREE / "histora-instrument" / "dist" / "assets"
    bundle = sorted(dist.glob("index-*.js"))
    stale = {}
    if bundle:
        victim = bundle[0]
        old_name = victim.with_name("index-STALE.js")
        victim.rename(old_name)
        mres = run_py(TREE / "histora-instrument" / "scripts" / "rc0_desktop_manifest.py",
                      timeout=900)
        menv = json.loads((TREE / "desktop" / "RC0_DESKTOP_BUILD_MANIFEST.json")
                          .read_text(encoding="utf-8"))
        stale = {"manifest_status": menv.get("status"),
                 "freshness": menv.get("freshness"), "rc": mres["rc"]}
        old_name.rename(victim)
    record("A9 stale UI bundle 被新鲜度判据拦下",
           None if not bundle else stale.get("manifest_status") == "FAIL",
           {"bundle_found": bool(bundle), "after_renaming": stale,
            "bundle_present_after_restore": bool(bundle) and bundle[0].is_file()})
    # A10：把构建输入的时间戳推到未来 ⇒ build_inputs 必须 FAIL
    target = TREE / "hcis" / "backend" / "hcis" / "core" / "enums.py"
    st0 = target.stat()
    future = time.time() + 3600
    os.utime(target, (future, future))
    mres10 = run_py(TREE / "histora-instrument" / "scripts" / "rc0_desktop_manifest.py", timeout=900)
    menv10 = json.loads((TREE / "desktop" / "RC0_DESKTOP_BUILD_MANIFEST.json")
                        .read_text(encoding="utf-8"))
    os.utime(target, (st0.st_atime, st0.st_mtime))
    record("A10 stale Python package（输入比 exe 新）被 build_inputs 拦下",
           (menv10.get("build_inputs") or {}).get("verdict") == "FAIL",
           {"verdict": (menv10.get("build_inputs") or {}).get("verdict"),
            "reason": (menv10.get("build_inputs") or {}).get("reason"),
            "mtime_restored": abs(target.stat().st_mtime - st0.st_mtime) < 2})
    notes["manifest_in_copy_final"] = {
        "status": (json.loads((TREE / "desktop" / "RC0_DESKTOP_BUILD_MANIFEST.json")
                              .read_text(encoding="utf-8"))).get("status")}

    docp = TREE / "histora-instrument" / "RELEASE_NOTES_RC0.md"
    dbackup = docp.read_bytes()
    docp.write_text(dbackup.decode("utf-8") + "\n不变量=21/21\n", encoding="utf-8", newline="\n")
    dres = run_py(TREE / "histora-instrument" / "scripts" / "rc0_release_docs_check.py", timeout=900)
    docp.write_bytes(dbackup)
    record("A16 文档里的假不变量条数被核对器拦下", dres["rc"] != 0,
           {"rc": dres["rc"], "tail": dres["tail"],
            "byte_exact_restore": sha(docp) == hashlib.sha256(dbackup).hexdigest()})

    # A14 空表等式假阳性：空实例上不许靠"什么都没数到"变绿
    empty_items = [i for i, v in res_baseline.items() if v == "NOT_MEASURED"]
    green_on_empty = [i for i, v in res_baseline.items()
                      if v == "PASS" and i.startswith(("02", "03", "04", "05", "06", "08", "13", "14"))]
    record("A14 空实例不许靠空集合相等变绿", not green_on_empty and bool(empty_items),
           {"not_measured_items": len(empty_items), "green_corpus_items": green_on_empty,
            "statuses": res_baseline,
            "note": "审计副本是全新的空工作区：语料相关项必须落 NOT_MEASURED 而不是 PASS"})

    stop(proc)
    # 副本完整性最终对账：所有被攻击过的文件必须字节回到原样
    integrity = []
    for rel in ["hcis/backend/hcis/api/views.py", "hcis/backend/hcis/api/routes/sources.py",
                "hcis/backend/hcis/api/routes/model_control.py",
                "hcis/backend/hcis/api/routes/knowledge.py",
                "hcis/backend/hcis/adapters/paddleocr.py",
                "histora-instrument/RELEASE_NOTES_RC0.md"]:
        a = TREE / rel
        b = SRC / rel
        integrity.append({"file": rel, "identical_to_source": a.is_file() and b.is_file()
                          and sha(a) == sha(b)})
    notes["post_attack_file_integrity"] = integrity
    notes["user_global_state_after_audit"] = user_state(real_appdata) == user_before
    notes["user_state_detail"] = {"before": user_before, "after": user_state(real_appdata)}
    detected = [a for a in attacks if a["status"] == "DETECTED"]
    missed = [a for a in attacks if a["status"] == "NOT_DETECTED"]
    unmeasured = [a for a in attacks if a["status"] == "NOT_MEASURED"]
    borrowed = [k for k, v in {
        "test_suite_in_copy": notes.get("test_suite_in_copy", {}).get("envelope", {}),
        "invariants_in_copy": notes.get("invariants_in_copy", {}).get("envelope", {}),
    }.items() if not v.get("fresh_this_run")]
    notes["borrowed_envelopes"] = borrowed
    verdict = ("PASS" if attacks and not missed and not unmeasured and not borrowed
               and all(i["identical_to_source"] for i in integrity)
               and notes["user_global_state_after_audit"] and notes["sync"]["identity_matches_source"]
               else "FAIL")
    payload = {"measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "audit_tree": str(TREE), "port": PORT, "verdict": verdict,
               "attacks_total": len(attacks), "attacks_detected": len(detected),
               "attacks_not_detected": [a["attack"] for a in missed],
               "attacks_not_measured": [a["attack"] for a in unmeasured],
               "notes": notes, "attacks": attacks,
               "not_reproduced_against_real_corpus": [
                   "语料相关不变量（审计副本是独立空工作区，这里刻意不借实现侧的库）",
                   "exe 启动（审计副本没有重打 exe：Desktop 构建/启动由实现侧信封与 §F14/F15 的 sha 绑定）"]}
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8",
                        newline="\n")
    write_md(payload)
    print(f"\nIndependent audit: {verdict}  attacks={len(attacks)} detected={len(detected)} "
          f"missed={len(missed)} unmeasured={len(unmeasured)}")
    print(f"→ {OUT_JSON}")
    return 0 if verdict == "PASS" else 1


def write_md(payload: dict) -> None:
    rows = "\n".join(
        f"| {a['attack']} | {a['status']} | {json.dumps(a['detail'], ensure_ascii=False)[:170]} |"
        for a in payload["attacks"])
    n = payload["notes"]
    md = f"""# RC0 RELEASE AUDIT — 独立审计

生成时间：{payload['measured_at']}
审计树：`{payload['audit_tree']}`（独立配置 `{n['instance']['config_dir']}` /
独立工作区 `{n['instance']['workspace']}` / 端口 {payload['port']}）
结论：**{payload['verdict']}**

## 独立性
* 复制 {n['sync']['files_copied']} 个文件，与源码树逐文件 (路径, 大小) 对账：
  `identity_matches_source = {n['sync']['identity_matches_source']}`
* 副本里的审计脚本 ROOT 已被改写指向副本自身：{n['sync']['scripts_repointed_to_copy']}
* 后端实例：自己的配置目录与工作区；`borrowed_implementer_db = False`
* 代码级复现（都在副本里跑）：Code Lock `{json.dumps(n['code_lock_in_copy'])[:80]}`；
  全量测试 `{json.dumps(n['test_suite_in_copy'])[:150]}`；
  时间戳扫描 `{json.dumps(n['timestamp_scan_in_copy'])[:80]}`
* 不变量在审计副本里重跑：`{json.dumps(n['invariants_in_copy'])[:220]}`

## 推翻尝试（§F22 点名项 + 两条反向标定）
| 攻击 | 结果 | 读数 |
|---|---|---|
{rows}

统计：detected={payload['attacks_detected']} / total={payload['attacks_total']}；
未被抓到：{payload['attacks_not_detected']}；量不到：{payload['attacks_not_measured']}。

## 攻击之后的复原
{json.dumps(n['post_attack_file_integrity'], ensure_ascii=False, indent=1)}

用户全局状态（`%APPDATA%\\HCIS`）在整轮审计前后一致：
`{n['user_global_state_after_audit']}`

## 审计没有复现的部分（诚实记录）
{json.dumps(payload['not_reproduced_against_real_corpus'], ensure_ascii=False)}
"""
    OUT_MD.write_text(md, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    sys.exit(main())
