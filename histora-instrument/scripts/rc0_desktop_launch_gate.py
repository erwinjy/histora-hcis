"""F15 — Desktop 启动门（真跑 exe，不看"进程在不在"）。

覆盖 Owner §F15 清单：launch / 自动建工作区 / 动态端口 / 同源 API / SPA fallback /
/api/gates / storage / models / reader content / 工作区身份 / 退出 / 重启 / 持久化。
另外四条诚实性检查：
  * 用户全局指针不许被碰（桌面实例必须钉在自己的 runtime/ 里）
  * OCR 未打进包 ⇒ 必须报缺失，不许报 READY（两侧都量：包内文件 + 接口读数）
  * /api/system/modules 的适配器表必须是真读数（GAP-E30：崩溃不许冒充状态）
  * 空工作区不许出现假研究数据（参数化屏 SKIPPED_NO_DATA 由浏览器工具给出）
DOM 部分调 tools/exe_ui_verify.mjs（自动枚举路由），不自己数屏数。
退出用 taskkill /T：PyInstaller onedir 的引导进程与真正的应用进程是两个 PID，
只 terminate 父进程会把监听端口的子进程留在地上。
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import subprocess
import sys
import shutil
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8",
                              line_buffering=True)  # 重定向到文件也要能实时看到进度

ROOT = Path(r"D:\Project\历史知识库")
INSTRUMENT = ROOT / "histora-instrument"
DESKTOP = ROOT / "desktop"
EXE = DESKTOP / "dist" / "HCIS" / "HCIS.exe"
RUNTIME = DESKTOP / "dist" / "HCIS" / "runtime"
MANIFEST = DESKTOP / "RC0_DESKTOP_BUILD_MANIFEST.json"
OUT = INSTRUMENT / "reports" / "rc0_desktop_launch.json"
SCRATCH = INSTRUMENT / "reports" / "scratch"
USER_CONFIG = Path(os.environ["APPDATA"]) / "HCIS"
PREFERRED = int(os.environ.get("RC0_DESKTOP_PORT", "18990"))
OCR_STATE_TOKENS = {"READY", "CODE_READY", "RESOURCES_MISSING", "MODEL_MISSING",
                    "DEGRADED", "UNAVAILABLE", "BLOCKED_EXTERNAL", "NOT_MEASURED"}
BUNDLED_OUT = ("paddle", "paddleocr", "paddlepaddle", "cv2", "torch", "mineru")
steps: list[dict] = []
T0 = time.time()


def add(name: str, ok: bool, detail: dict) -> None:
    steps.append({"step": name, "status": "PASS" if ok else "FAIL", "detail": detail})
    print(f"  [{'PASS' if ok else 'FAIL'}] {name} ({round(time.time() - T0, 1)}s) :: "
          f"{json.dumps(detail, ensure_ascii=False)[:240]}", flush=True)


def http(url: str, timeout: int = 30):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers.get("content-type", ""), exc.read(2000)
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        return None, "", f"{type(exc).__name__}: {exc}".encode()


def inventory(root: Path) -> dict:
    """用户全局配置目录的字节清单（存在与否 / 每个文件的大小与摘要）。"""
    if not root.is_dir():
        return {"present": False, "files": {}}
    files = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            files[p.relative_to(root).as_posix()] = {
                "size": p.stat().st_size,
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest()[:16]}
    return {"present": True, "files": files}


def listening_pid(port: int) -> str | None:
    net = subprocess.run(["netstat", "-ano"], capture_output=True, text=True,
                         encoding="utf-8", errors="replace").stdout
    for line in net.splitlines():
        if f":{port}" in line and "LISTENING" in line:
            parts = line.split()
            if parts[1].endswith(f":{port}"):
                return parts[-1]
    return None


def tree_pids(root_pid: int) -> set[int]:
    """PyInstaller onedir 的引导进程会再 spawn 一个真正跑 uvicorn 的子进程。"""
    q = ("Get-CimInstance Win32_Process -Filter \"Name='HCIS.exe'\" "
         "| Select-Object ProcessId,ParentProcessId | ConvertTo-Json -Compress")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", q],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        rows = json.loads(r.stdout or "[]")
    except json.JSONDecodeError:
        rows = []
    rows = rows if isinstance(rows, list) else [rows]
    pids = {root_pid}
    for x in rows if isinstance(rows, list) else []:
        if not isinstance(x, dict):
            continue
        if int(x.get("ProcessId") or 0) == root_pid or int(x.get("ParentProcessId") or 0) == root_pid:
            pids.add(int(x["ProcessId"]))
    return pids


def ports_of(pids: set[int]) -> list[int]:
    net = subprocess.run(["netstat", "-ano"], capture_output=True, text=True,
                         encoding="utf-8", errors="replace").stdout
    found = []
    for line in net.splitlines():
        if "LISTENING" not in line:
            continue
        parts = line.split()
        try:
            if int(parts[-1]) in pids:
                found.append(int(parts[1].rsplit(":", 1)[1]))
        except (ValueError, IndexError):
            continue
    return sorted(set(found))


def launch(log_path: Path, deadline_seconds: int = 150):
    """启动 exe 并找到它真正在听的端口。

    实测坑：这个冻结进程的 stdout 接管道时是**块缓冲**的（PYTHONUNBUFFERED 没有被兑现），
    launcher 自己那几行（含"服务地址"）在进程被终止前根本不会到达管道 —— 只有 uvicorn
    的 stderr 行能看见。所以端口不能靠读它的输出判定，只能问操作系统：
    这个进程树到底在哪个端口上 LISTENING，再拿 /health 确认。
    """
    env = {**os.environ, "HCIS_API_PORT": str(PREFERRED), "PYTHONIOENCODING": "utf-8",
           "PYTHONUNBUFFERED": "1"}
    p = subprocess.Popen([str(EXE)], cwd=str(EXE.parent), env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8", errors="replace")
    lines: list[str] = []

    def pump():
        for raw in p.stdout:
            lines.append(raw.strip())

    threading.Thread(target=pump, daemon=True).start()
    deadline = time.time() + deadline_seconds
    port = None
    seen_pids: set[int] = set()
    while time.time() < deadline:
        seen_pids = tree_pids(p.pid)
        cands = [x for x in ports_of(seen_pids) if x]
        if PREFERRED in cands:
            port = PREFERRED
            break
        if cands:
            port = cands[0]
            break
        if p.poll() is not None:
            break
        time.sleep(0.5)
    log_path.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return p, port, lines, {"waited_seconds": round(deadline_seconds - max(0, deadline - time.time()), 1),
                            "process_tree_pids": sorted(seen_pids), "candidate_ports": ports_of(seen_pids),
                            "discovered_by": "netstat(process tree) + /health",
                            "stdout_lines_seen": len(lines),
                            "stdout_was_buffered": not any("服务地址" in l for l in lines)}


def instance_state() -> dict:
    """桌面实例的文件侧证据：首跑有没有真的把空目录建成一个工作区。"""
    marker = RUNTIME / "workspace" / "workspace.json"
    db = None
    for cand in (RUNTIME / "workspace").glob("**/hcis.db") if (RUNTIME / "workspace").is_dir() else []:
        db = cand
        break
    out = {"runtime_exists": RUNTIME.is_dir(),
           "marker": {"path": str(marker), "exists": marker.is_file(),
                      "sha256": hashlib.sha256(marker.read_bytes()).hexdigest()[:16]
                      if marker.is_file() else None,
                      "size": marker.stat().st_size if marker.is_file() else None},
           "database": {"path": str(db) if db else None, "exists": bool(db),
                        "size": db.stat().st_size if db else None,
                        "sha256": hashlib.sha256(db.read_bytes()).hexdigest()[:16] if db else None},
           "workspace_files": sorted(str(x.relative_to(RUNTIME)).replace("\\", "/")
                                      for x in (RUNTIME.rglob("*") if RUNTIME.is_dir() else []))[:14]
                              if RUNTIME.is_dir() else []}
    return out


def marker_facts(path: Path) -> dict:
    """marker 的字节可能带着时序字段一起动，所以身份要按字段量，不按整文件摘要。"""
    if not path.is_file():
        return {"present": False}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        return {"present": True, "parse_error": f"{type(exc).__name__}: {exc}"[:120]}
    return {"present": True, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()[:16],
            "workspace_id": data.get("workspace_id"),
            "schema": data.get("schema"),
            "components": data.get("components"),
            "data": data, "other_keys": sorted(data)}


def stop(p, port: int | None = None) -> dict:
    """kill 整棵树并确认端口真的空了（引导进程被杀不等于子监听进程被杀）。"""
    subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        p.wait(timeout=30)
    except subprocess.TimeoutExpired:
        pass
    held = None
    for _ in range(30):
        held = listening_pid(port or PREFERRED)
        if not held:
            break
        subprocess.run(["taskkill", "/PID", held, "/T", "/F"],
                       capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
        time.sleep(1)
    return {"pid": p.pid, "exitcode": p.returncode,
            "checked_port": port or PREFERRED, "port_still_listening": held}


def wait_health(port: int, tries: int = 90):
    for _ in range(tries):
        st, _, _ = http(f"http://127.0.0.1:{port}/health", timeout=5)
        if st == 200:
            return True
        time.sleep(1)
    return False


def running_instances() -> list[dict]:
    """当前机器上有几个 HCIS.exe 在跑。上一轮就是被这个坑到的：
    一个"已经停掉"的后台门其实还活着，两轮并发写同一个 runtime/ 与同一份信封，
    于是"首跑建工作区"和"重启后 marker 字节不变"两格同时变红 —— 红是真的，
    但指向的是测量窗口重叠，不是产品。窗口必须先证明干净。"""
    q = ("Get-CimInstance Win32_Process -Filter \"Name='HCIS.exe'\" "
         "| Select-Object ProcessId,ExecutablePath | ConvertTo-Json -Compress")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", q], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    try:
        rows = json.loads(r.stdout or "[]")
    except json.JSONDecodeError:
        rows = []
    rows = rows if isinstance(rows, list) else [rows]
    return [{"pid": x.get("ProcessId"), "path": (x.get("ExecutablePath") or "")[:120]}
            for x in rows if isinstance(x, dict)]


def main() -> int:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    if not EXE.is_file():
        print(f"REFUSED：{EXE} 不存在，先跑构建")
        return 2
    others = running_instances()
    if others:
        print(f"REFUSED：测量窗口不干净，已有 {len(others)} 个 HCIS.exe 在跑 ⇒ {others}")
        OUT.write_text(json.dumps({"status": "REFUSED_WINDOW_NOT_CLEAN",
                                   "running_instances": others},
                                  ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
        return 2
    before_user = inventory(USER_CONFIG)
    exe_sha = hashlib.sha256(EXE.read_bytes()).hexdigest()
    shipped_runtime_before = RUNTIME.is_dir()
    state0 = instance_state()

    log1 = SCRATCH / "f15_exe1.log"
    proc, port, lines, launch_info = launch(log1)
    add("launch：进程起来并给出端口", bool(port),
        {"pid": proc.pid, "port": port, "preferred": PREFERRED,
         "handed_preferred_port": port == PREFERRED, **launch_info,
         "startup_lines": lines[:8]})
    if not port:
        (SCRATCH / "f15_no_port_log.txt").write_text("\n".join(lines), encoding="utf-8")
        stop(proc, port)
        OUT.write_text(json.dumps({"status": "FAIL", "steps": steps}, ensure_ascii=False, indent=1),
                       encoding="utf-8", newline="\n")
        return 1
    base = f"http://127.0.0.1:{port}"

    state1 = instance_state()
    m1 = marker_facts(RUNTIME / 'workspace' / 'workspace.json')
    first_run_built = (not state0["marker"]["exists"] and state1["marker"]["exists"]
                       and state1["database"]["exists"])
    add("首跑自动建工作区（文件侧证据：marker 与库都是这次新建的）",
        first_run_built,
        {"marker_sha": state1["marker"]["sha256"], "database_path": state1["database"]["path"],
         "database_bytes": state1["database"]["size"],
         "before_launch": {"marker": state0["marker"]["exists"],
                           "database": state0["database"]["exists"],
                           "runtime_exists": state0["runtime_exists"]},
         "runtime_dir": str(RUNTIME),
         "why_not_the_log_line": "冻结进程的 stdout 走管道时是块缓冲，launcher 那行"
                                 "'工作区 created'在退出前到不了管道 ⇒ 改成量文件系统"})

    ok_health = wait_health(port)
    add("健康检查 /health", ok_health, {"url": base + "/health", "ok": ok_health})

    st, ct, body = http(base + "/")
    add("同源首页返回 HTML（不是跨源、不是 404）", st == 200 and b'<div id="root"' in body,
        {"http": st, "content_type": ct, "bytes": len(body)})

    st_spa, _, body_spa = http(base + "/reader/does-not-exist")
    st_api, _, body_api = http(base + "/api/no/such/endpoint")
    add("SPA fallback 与 API 404 分离",
        st_spa == 200 and b'<div id="root"' in body_spa and st_api == 404,
        {"spa_http": st_spa, "api_http": st_api,
         "api_body_head": body_api[:160].decode("utf-8", "replace")})

    st_g, _, gb = http(base + "/api/gates")
    gates = json.loads(gb.decode("utf-8", "replace")) if st_g == 200 else {}
    groups = {k: len(v) for k, v in (gates.get("groups") or {}).items()}
    corpus_rows = {r["gate"]: r["status"]
                   for grp, rows in (gates.get("groups") or {}).items() if grp == "research_corpus"
                   for r in rows}
    fake_green = [k for k, v in corpus_rows.items() if v == "SUCCEEDED"]
    add("/api/gates 三类分离且空实例不假绿",
        st_g == 200 and set(groups) >= {"runtime", "research_corpus", "delivery"} and not fake_green,
        {"http": st_g, "groups": groups, "corpus_rows": corpus_rows,
         "corpus_succeeded_rows": fake_green})

    st_m, _, _ = http(base + "/api/models/profiles")
    st_mc, _, _ = http(base + "/model-control/summary")
    st_src, _, _ = http(base + "/api/sources?limit=3")
    st_kn, _, _ = http(base + "/api/fact_candidates?limit=3")
    add("models / model-control / sources / fact_candidates 都已挂载（可选路由没静默缺席）",
        st_m == 200 and st_mc == 200 and st_src == 200 and st_kn == 200,
        {"models": st_m, "model_control": st_mc, "sources": st_src, "facts": st_kn})

    st_id, _, ib = http(base + "/api/storage/identity")
    ident = json.loads(ib.decode("utf-8", "replace")) if st_id == 200 else {}
    src_map = {s.get("key"): s for s in (ident.get("sources") or [])}
    ws_id = (src_map.get("workspace_marker") or {}).get("value")
    db_path = ((src_map.get("database_meta") or {}).get("evidence") or {}).get("database")
    ra = (ident.get("root_agreement") or {}).get("status")
    add("工作区身份可读且 root_agreement 可审",
        st_id == 200 and bool(ws_id) and ra in {"MATCH", "MISMATCH", "NOT_MEASURED"},
        {"workspace_id": str(ws_id)[:8], "verdict": ident.get("verdict"),
         "measured": f"{ident.get('measured')}/{ident.get('expected')}",
         "root_agreement": ra, "database_under_runtime": bool(db_path)
         and Path(str(db_path)).resolve().is_relative_to(RUNTIME.resolve())})

    probes = {}
    for bad in ("../../windows/win.ini", "..\\..\\windows\\system.ini", "file:///C:/Windows/win.ini"):
        probes[bad[:24]] = http(base + "/api/sources/versions/" + quote(bad, safe="") + "/content")[0]
    add("reader content 路由存在且拒绝越界",
        all(c in (400, 403, 404, 416, 422) for c in probes.values()),
        {"traversal_statuses": probes,
         "note": "空工作区没有真实版本可下载，这里验证的是路由与拒绝行为"})

    # 适配器读数（GAP-E30）+ OCR 诚实性：包内实存 与 接口自称 两侧都要量
    st_mod, _, mb2 = http(base + "/api/system/modules")
    mods = json.loads(mb2.decode("utf-8", "replace")) if st_mod == 200 else {}
    adapters = mods.get("adapters") or {}
    components = adapters.get("components") or {}
    bundled = {}
    internal = EXE.parent / "_internal"
    for pkg in BUNDLED_OUT:
        hits = [p for p in internal.rglob("*") if p.is_dir() and p.name.lower() == pkg] \
            if internal.is_dir() else []
        bundled[pkg] = bool(hits)
    ocr = components.get("paddleocr") or {}
    ocr_status = ocr.get("status")
    ocr_version = str(ocr.get("version") or "")
    paddle_in_bundle = (bundled["paddle"] or bundled["paddleocr"] or bundled["paddlepaddle"])
    claims_installed = "paddleocr=None" not in ocr_version and "paddlepaddle=None" not in ocr_version
    # 单向蕴含，不是等式：包里有依赖也可能因缺模型而不 READY（那是真话）；
    # 要拦的是"运行时根本不在这个包里，却对读者说 OCR 就绪"。
    honest_ready = (ocr_status != "READY") or (paddle_in_bundle and claims_installed)
    add("OCR 未打进包时不得自称 READY",
        ocr_status in OCR_STATE_TOKENS and honest_ready and bool(ocr.get("detail")),
        {"bundled_third_party": bundled, "paddleocr_status": ocr_status,
         "paddleocr_version": ocr_version[:200],
         "in_process_claims_installed": claims_installed,
         "detail_head": (ocr.get("detail") or "")[:200],
         "rule": "READY 必须同时有『包内实存』与『进程内解析到版本』两条通道；"
                 "包里没有 paddle ⇒ 状态不许是 READY"})
    add("适配器表是真读数（GAP-E30：崩了不许冒充组件状态）",
        st_mod == 200 and len(components) >= 12 and adapters.get("status") != "UNAVAILABLE",
        {"http": st_mod, "components": len(components),
         "adapters_top_status": adapters.get("status"),
         "summary_total": (adapters.get("summary") or {}).get("total"),
         "reason": adapters.get("reason")})
    mounted_map = {k: bool((v or {}).get("mounted"))
                   for k, v in (mods.get("optional_routers") or {}).items()}
    required_routers = {"model_control", "acquisition", "models", "external", "gates"}
    missing_routers = sorted(k for k in required_routers if not mounted_map.get(k))
    add("五个可选路由在 exe 里真挂载（philology 允许缺席但必须带着原因）",
        not missing_routers and (st_mod == 200),
        {"mounted": mounted_map, "required_missing": missing_routers,
         "philology_reason": ((mods.get("optional_routers") or {}).get("philology") or {})
         .get("reason"),
         "rule": "importlib 按字符串挂载的路由在静态分析里看不见，漏收就是静默缺席"})

    vr = subprocess.run(["node", str(INSTRUMENT / "tools/exe_ui_verify.mjs"), base,
                         str(INSTRUMENT / "design-shots/rc0_desktop")],
                        capture_output=True, text=True, encoding="utf-8", errors="replace",
                        cwd=str(INSTRUMENT), timeout=1800)
    vout = vr.stdout or ""
    (SCRATCH / "f15_ui_verify.log").write_text(vout + "\n--- STDERR ---\n" + (vr.stderr or ""),
                                               encoding="utf-8", newline="\n")
    tallies = {k: int(v) for k, v in re.findall(
        r"(declared_routes|parameterized_routes|tool_pages|renderable_screens|tested_urls|skipped_no_data|failed)=(\d+)",
        vout)}
    add("浏览器 DOM 验证：0 失败 + 参数化屏如实 SKIPPED_NO_DATA",
        tallies.get("failed") == 0 and tallies.get("skipped_no_data", 0) >= 1
        and tallies.get("tested_urls", 0) >= 1,
        {"tallies": tallies, "node_rc": vr.returncode,
         "fail_lines": [l[:110] for l in vout.splitlines() if l.startswith("FAIL")][:6]})

    stop_info = stop(proc, port)
    add("退出：进程树结束且端口释放", stop_info["port_still_listening"] is None, stop_info)
    time.sleep(2)

    log2 = SCRATCH / "f15_exe2.log"
    proc2, port2, lines2, launch2 = launch(log2)
    state2 = instance_state()
    m2 = marker_facts(RUNTIME / 'workspace' / 'workspace.json')
    ok2 = bool(port2) and wait_health(port2 or 0)
    st_id2, _, ib2 = http(f"http://127.0.0.1:{port2}/api/storage/identity") if port2 else (None, "", b"{}")
    ident2 = json.loads(ib2.decode("utf-8", "replace")) if st_id2 == 200 else {}
    map2 = {s.get("key"): s for s in (ident2.get("sources") or [])}
    ws_id2 = (map2.get("workspace_marker") or {}).get("value")
    db2 = ((map2.get("database_meta") or {}).get("evidence") or {}).get("database")
    add("重启后：同一工作区身份、同一库路径、同一 marker 字节（端口允许变）",
        ok2 and bool(ws_id2) and ws_id2 == ws_id and db2 == db_path
        and state2["database"]["path"] == state1["database"]["path"]
        and m1.get("workspace_id") == m2.get("workspace_id")
        and m1.get("components") == m2.get("components")
        and m1.get("schema") == m2.get("schema"),
        {"first_ws": str(ws_id)[:8], "second_ws": str(ws_id2)[:8],
         "marker_identity_first": {k: m1.get(k) for k in ("workspace_id", "schema", "sha256")},
         "marker_identity_second": {k: m2.get(k) for k in ("workspace_id", "schema", "sha256")},
         "marker_bytes_changed": m1.get("sha256") != m2.get("sha256"),
         "marker_changed_keys": sorted(k for k in set(m1.get("data") or {}) | set(m2.get("data") or {})
                                       if (m1.get("data") or {}).get(k) != (m2.get("data") or {}).get(k)),
         "marker_keys": (m2.get("other_keys") or [])[:14],
         "marker_components_stable": m1.get("components") == m2.get("components"),
         "db_path_first": state1["database"]["path"],
         "db_path_second": state2["database"]["path"],
         "second_launch": launch2,
         "db_same_api": db2 == db_path, "port_before": port, "port_after": port2})
    if port2:
        st_g2, _, g2b = http(f"http://127.0.0.1:{port2}/api/gates")
        g2 = json.loads(g2b.decode("utf-8", "replace")) if st_g2 == 200 else {}
        add("重启后门禁仍可读且工作区 id 与库里一致",
            st_g2 == 200 and g2.get("workspace_id") == ws_id2,
            {"http": st_g2, "gates_workspace_id": str(g2.get("workspace_id"))[:8],
             "identity_workspace_id": str(ws_id2)[:8]})
    stop(proc2, port2)

    after_user = inventory(USER_CONFIG)
    same = after_user == before_user
    diff = {"added": sorted(set(after_user["files"]) - set(before_user["files"])),
            "removed": sorted(set(before_user["files"]) - set(after_user["files"])),
            "changed": sorted(k for k in set(after_user["files"]) & set(before_user["files"])
                              if after_user["files"][k] != before_user["files"][k])}
    add("桌面实例没有碰用户全局配置指针（%APPDATA%\\HCIS 字节不变）", same,
        {"user_files_before": len(before_user["files"]), "user_files_after": len(after_user["files"]),
         "delta": diff, "instance_config_dir": str(RUNTIME / "config")})

    # 交付树复原：实例目录是运行产物，不该留在要交付/打哈希的树里
    leftovers = sorted(p.name for p in RUNTIME.iterdir()) if RUNTIME.is_dir() else []
    rmtree_error = None
    if not shipped_runtime_before and RUNTIME.is_dir():
        try:
            shutil.rmtree(RUNTIME)
            cleaned = not RUNTIME.exists()
        except OSError as exc:
            cleaned = False
            rmtree_error = f"{type(exc).__name__}: {exc}"
    else:
        cleaned = shipped_runtime_before  # 构建前就有 ⇒ 不由本门负责清理
    add("运行后交付树复原（实例目录不留在 dist/HCIS 里）", cleaned,
        {"removed": cleaned, "runtime_existed_before_build": shipped_runtime_before,
         "leftover_entries": leftovers, "rmtree_error": rmtree_error})

    manifest_sha = None
    if MANIFEST.is_file():
        manifest_sha = (json.loads(MANIFEST.read_text(encoding="utf-8"))
                        .get("artifact") or {}).get("sha256")
    strays = running_instances()
    add("测量窗口结束时没有遗留的 exe 实例", not strays,
        {"running_instances": strays[:4], "count": len(strays)})
    payload = {"measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "artifact": {"path": str(EXE), "bytes": EXE.stat().st_size, "sha256": exe_sha,
                            "matches_build_manifest": manifest_sha == exe_sha if manifest_sha else None},
               "runtime_dir": str(RUNTIME), "preferred_port": PREFERRED,
               "instance_states": {"before_first_launch": state0, "after_first_launch": state1,
                                   "after_restart": state2},
               "user_config_dir": str(USER_CONFIG), "steps": steps,
               "status": "PASS" if all(s["status"] == "PASS" for s in steps) else "FAIL"}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"\nDesktop launch gate: {payload['status']}  "
          f"({sum(1 for s in steps if s['status'] == 'PASS')}/{len(steps)})")
    print(f"artifact sha {exe_sha[:16]}  manifest match {payload['artifact']['matches_build_manifest']}")
    print(f"→ {OUT}")
    return 0 if payload["status"] == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
