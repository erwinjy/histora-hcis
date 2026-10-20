"""F18 — 干净环境：能测的都测，测不到的明确留着 NOT_MEASURED。

Owner §F18.1 的硬规则：**不是物理全新的 Windows 主机，就不许写 CLEAN_MACHINE = PASS。**
本机装了 Python、Node、paddle、开发用的工作区与指针 —— 这一条永远不成立，
所以这份信封的第一行就是 NOT_MEASURED，并写清要什么才算量到。

在这条约束下还能诚实测量的有两件：

  A. 可搬迁性（relocation proxy）：把整棵 dist/HCIS 复制到项目之外（临时目录），
     用**洗净的环境变量**启动它（没有 PYTHONPATH、没有 HCIS_*、
     APPDATA/USERPROFILE/TEMP 全指向一个空目录），看它是否
     起来 / 自建实例 / 同源吐 UI / 可选路由齐全 / 不往假 APPDATA 里写东西。
  B. 包内自足性：扫包内文本与 exe 二进制里有没有把开发机的绝对路径
     （D:\\Project\\历史知识库、C:\\Users\\手艺人）烧进去 ——
     那些在别的机器上就是"我这能跑你那不能"的根。

两件都过也只说明"这台机器上没有任何开发环境依赖会被用到"，
不等于"新装 Windows 上一定成"；结论字段分开写，不合并。
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", line_buffering=True)

ROOT = Path(r"D:\Project\历史知识库")
INSTRUMENT = ROOT / "histora-instrument"
SRC_TREE = ROOT / "desktop" / "dist" / "HCIS"
OUT = INSTRUMENT / "reports" / "rc0_clean_environment.json"
SCRATCH = INSTRUMENT / "reports" / "scratch"
CLEAN_PORT = int(os.environ.get("RC0_CLEAN_PORT", "18997"))
findings: list[dict] = []
DEV_STRINGS = [str(ROOT), str(Path.home()), "HCIS_WORKSPACE_ROOT="]


def rec(name: str, ok, detail: dict) -> None:
    status = "PASS" if ok is True else ("NOT_MEASURED" if ok is None else "FAIL")
    findings.append({"check": name, "status": status, "detail": detail})
    print(f"  [{status:>12}] {name} :: {json.dumps(detail, ensure_ascii=False)[:240]}")


def http(url: str, timeout: int = 25):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read(1500)
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        return None, f"{type(exc).__name__}: {exc}".encode()


def inventory(root: Path) -> dict:
    if not root.is_dir():
        return {"present": False, "files": {}}
    files = {}
    for p in sorted(root.rglob("*")):
        if p.is_file():
            files[p.relative_to(root).as_posix()] = {
                "size": p.stat().st_size,
                "sha256": hashlib.sha256(p.read_bytes()).hexdigest()[:16]}
    return {"present": True, "files": files}


def copy_tree(src: Path, dst: Path) -> dict:
    """用 robocopy 复制：手写递归在长路径/中文路径下会静默少拷（本机踩过）。"""
    t0 = time.time()
    r = subprocess.run(["robocopy", str(src), str(dst), "/E", "/NFL", "/NDL", "/NJH", "/NJS",
                        "/R:1", "/W:1"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace",
                       env={**os.environ, "MSYS_NO_PATHCONV": "1"})
    bytes_moved = None
    for line in (r.stdout or "").splitlines():
        m = re.search(r"(\d[\d,]*)\s+bytes", line.lower())
        if m:
            bytes_moved = int(m.group(1).replace(",", ""))
            break
    src_files = [p for p in src.rglob("*") if p.is_file()]
    dst_files = [p for p in dst.rglob("*") if p.is_file()]
    return {"robocopy_rc": r.returncode, "seconds": round(time.time() - t0, 1),
            "src_files": len(src_files), "dst_files": len(dst_files),
            "src_bytes": sum(p.stat().st_size for p in src_files),
            "dst_bytes": sum(p.stat().st_size for p in dst_files),
            "log_tail": [l for l in (r.stdout or "").splitlines() if l.strip()][-3:]}


def tree_signature(root: Path, sample: int = 40) -> dict:
    """两份树是否等价，用逐文件摘要的抽样比较（全量太慢，抽样能抓出漏拷的目录）。"""
    files = sorted(p for p in root.rglob("*") if p.is_file())
    agg = hashlib.sha256()
    for p in files:
        agg.update(p.relative_to(root).as_posix().encode("utf-8"))
        agg.update(f"{p.stat().st_size}".encode("ascii"))
    step = max(1, len(files) // sample)
    digests = {}
    for p in files[::step]:
        digests[p.relative_to(root).as_posix()] = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
    return {"files": len(files), "structure_digest": agg.hexdigest()[:24],
            "sampled": len(digests), "sample_digests": digests}


def launch(env: dict, cwd: Path):
    """输出落到文件而不是管道：没人抽干的管道写满后会把子进程堵死，
    症状恰好是'程序没起来'，而真因在量具。"""
    log = (SCRATCH / "f18_exe.log").open("ab")
    p = subprocess.Popen([str(cwd / "HCIS.exe")], cwd=str(cwd), env=env,
                         stdout=log, stderr=subprocess.STDOUT)
    return p


def listening_ports_for(pid: int) -> list[int]:
    net = subprocess.run(["netstat", "-ano"], capture_output=True, text=True,
                         encoding="utf-8", errors="replace").stdout
    kids = {pid}
    q = ("Get-CimInstance Win32_Process -Filter \"Name='HCIS.exe'\" "
         "| Select-Object ProcessId,ParentProcessId | ConvertTo-Json -Compress")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", q], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    try:
        rows = json.loads(r.stdout or "[]")
        rows = rows if isinstance(rows, list) else [rows]
        for x in rows:
            if isinstance(x, dict) and int(x.get("ParentProcessId") or 0) == pid:
                kids.add(int(x["ProcessId"]))
    except json.JSONDecodeError:
        pass
    ports = []
    for line in net.splitlines():
        if "LISTENING" not in line:
            continue
        parts = line.split()
        try:
            if int(parts[-1]) in kids:
                ports.append(int(parts[1].rsplit(":", 1)[1]))
        except (ValueError, IndexError):
            continue
    return sorted(set(ports))


def wait_port(pid: int, seconds: int = 150) -> int | None:
    deadline = time.time() + seconds
    while time.time() < deadline:
        ports = listening_ports_for(pid)
        if ports:
            return ports[0]
        time.sleep(1)
    return None


def scan_baked_paths(tree: Path) -> dict:
    hits = []
    scanned = 0
    for p in tree.rglob("*"):
        if not p.is_file():
            continue
        if p.suffix.lower() not in {".py", ".json", ".txt", ".js", ".css", ".html",
                                    ".spec", ".bat", ".cmd", ".md"}:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        scanned += 1
        for needle in DEV_STRINGS:
            if needle and needle in text:
                hits.append({"file": p.relative_to(tree).as_posix(), "needle": needle})
    exe = tree / "HCIS.exe"
    exe_hit = []
    if exe.is_file():
        blob = exe.read_bytes()
        for needle in (str(ROOT).encode("utf-8"), str(ROOT).encode("gbk", "ignore"),
                       str(Path.home()).encode("utf-8"), str(Path.home()).encode("gbk", "ignore")):
            if needle and needle in blob:
                exe_hit.append(needle.decode("utf-8", "replace"))
    return {"text_files_scanned": scanned, "text_hits": hits[:10], "text_hit_count": len(hits),
            "exe_binary_hits": sorted(set(exe_hit))}


def main() -> int:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    if not SRC_TREE.is_dir():
        print("REFUSED：没有 dist/HCIS，先构建")
        return 2

    rec("CLEAN_MACHINE 判定", None, {
        "value": "NOT_MEASURED",
        "why": "本机就是开发机：装有 Python 3.13 / Node / paddle / Playwright chromium，"
               "且已有真实工作区与 %APPDATA%\\HCIS 指针。§F18.1 规定"
               "不是物理全新的 Windows 主机就不许写 PASS。",
        "what_would_make_it_measured": [
            "一台没装过 Python/Node/本项目依赖的全新 Windows 实机（或独立 VM 镜像）",
            "在该机上只放安装物，不做任何环境变量预处理，双击 exe 走完整验收",
            "记录该机 Windows 版本、是否有管理员权限、 Defender/SDConfig 拦截情况"]})

    src_runtime = SRC_TREE / "runtime"
    src_had_runtime = src_runtime.is_dir()
    rec("被复制的交付树里没有上一轮留下的实例目录（否则量的是拷贝出来的旧工作区）",
        not src_had_runtime,
        {"runtime_present": src_had_runtime,
         "entries": sorted(x.name for x in src_runtime.iterdir())[:8] if src_had_runtime else [],
         "why_it_matters": "F18 要证明的是『全新环境首跑』；复制一棵已经带工作区的树进去，"
                           "拿到的 workspace_id 就是上一轮留下的，『干净』是假的"})

    reloc = Path(os.environ.get("TEMP", str(Path.cwd()))) / "rc0_clean_relocated" / "HCIS"
    if reloc.exists():
        shutil.rmtree(reloc, ignore_errors=True)
    copy = copy_tree(SRC_TREE, reloc)
    src_sig = tree_signature(SRC_TREE)
    dst_sig = tree_signature(reloc)
    rec("复制完整性：整棵树搬到项目之外（robocopy，逐文件抽样摘要核对）",
        copy["robocopy_rc"] in (0, 1, 2, 3) and src_sig["files"] == dst_sig["files"]
        and src_sig["structure_digest"] == dst_sig["structure_digest"]
        and all(dst_sig["sample_digests"][k] == v for k, v in src_sig["sample_digests"].items()
                if k in dst_sig["sample_digests"]),
        {"copy": {k: copy[k] for k in ("robocopy_rc", "seconds", "src_files", "dst_files",
                                        "src_bytes", "dst_bytes")},
         "src_sample": src_sig["sampled"], "dst_sample": dst_sig["sampled"],
         "dst_missing_from_sample": sorted(set(src_sig["sample_digests"])
                                           - set(dst_sig["sample_digests"]))})

    fake_profile = reloc.parent / "fake_profile"
    for sub in ("AppData_Roaming", "AppData_Local", "Temp", "Documents"):
        (fake_profile / sub).mkdir(parents=True, exist_ok=True)
    before_fake = inventory(fake_profile)
    env = {
        "SystemRoot": os.environ.get("SystemRoot", r"C:\Windows"),
        "WINDIR": os.environ.get("WINDIR", r"C:\Windows"),
        "COMSPEC": os.environ.get("COMSPEC", r"C:\Windows\System32\cmd.exe"),
        "PATH": r"C:\Windows\System32;C:\Windows",       # 没有任何 dev 工具
        "PATHEXT": ".COM;.EXE;.BAT",
        "PYTHONPATH": "",                                  # 关键：不靠源码树
        "PYTHONHOME": "",
        "USERPROFILE": str(fake_profile),
        "APPDATA": str(fake_profile / "AppData_Roaming"),
        "LOCALAPPDATA": str(fake_profile / "AppData_Local"),
        "TEMP": str(fake_profile / "Temp"),
        "TMP": str(fake_profile / "Temp"),
        "HCIS_API_PORT": str(CLEAN_PORT),
        "PYTHONIOENCODING": "utf-8",
    }
    env = {k: v for k, v in env.items() if v != "" or k.startswith("PYTHON")}
    p = launch(env, reloc)
    port = wait_port(p.pid)
    base = f"http://127.0.0.1:{port}" if port else None
    healthy = port is not None and http(base + "/health")[0] == 200 if port else False
    rec("搬迁后的 exe 在无开发环境变量的条件下能起来（/health 200）",
        healthy, {"port": port, "clean_port_requested": CLEAN_PORT,
                  "pid": p.pid, "env_scrubbed": ["PYTHONPATH", "HCIS_*", "APPDATA",
                                                 "USERPROFILE", "PATH"],
                  "path_value": env["PATH"]})
    if not healthy:
        (SCRATCH / "f18_dead.log").write_text(str(port), encoding="utf-8")
    else:
        st, body = http(base + "/")
        rec("搬迁后的 exe 仍同源吐 UI（不依赖 D 盘的开发目录）",
            st == 200 and b'<div id="root"' in body, {"http": st, "bytes": len(body)})
        st, body = http(base + "/api/system/modules")
        mods = json.loads(body.decode("utf-8", "replace")) if st == 200 else {}
        mounted = {k: v.get("mounted") for k, v in (mods.get("optional_routers") or {}).items()}
        rec("可选路由在纯净环境里仍按名挂载（importlib 的字符串挂载没静默失败）",
            bool(mounted) and all(v is True for k, v in mounted.items()
                                  if k in ("gates", "models", "model_control")),
            {"mounted": mounted,
             "adapters_components": len(((mods.get("adapters") or {}).get("components") or {})),
             "philology": mounted.get("philology")})
        st, body = http(base + "/api/gates")
        gates = json.loads(body.decode("utf-8", "replace")) if st == 200 else {}
        rec("搬迁后的实例可读门禁且没有假绿的研究数据格", st == 200 and bool(gates.get("groups")),
            {"http": st, "groups": {k: len(v) for k, v in (gates.get("groups") or {}).items()},
             "workspace_id": str(gates.get("workspace_id"))[:8]})
        inst = reloc / "runtime"
        rec("实例目录落在搬迁后的树旁边（而不是假 APPDATA 里）",
            inst.is_dir() and (inst / "workspace" / "workspace.json").is_file(),
            {"instance_dir": str(inst),
             "marker_present": (inst / "workspace" / "workspace.json").is_file()})
    subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True)
    time.sleep(2)

    after_fake = inventory(fake_profile)
    created = sorted(set(after_fake["files"]) - set(before_fake["files"]))

    def bucket(name: str) -> str:
        parts = name.split("/")
        head = parts[0]
        if "Microsoft" in name or "/Packages/" in name:
            return "windows_or_browser"      # Windows/Edge/OneAuth 自己的簿记
        if head in ("Temp",) or "/Temp/" in name:
            return "scratch_temp"            # 被指到假目录的临时区
        if head in ("AppData_Roaming", "AppData_Local") and "HCIS" in name:
            return "hcis_config"             # 真正要拦的那一类
        return "unattributed"

    buckets: dict[str, list[str]] = {}
    for name in created:
        buckets.setdefault(bucket(name), []).append(name)
    app_written = buckets.get("hcis_config", []) + buckets.get("unattributed", [])
    rec("桌面应用没有把配置写进（假的）用户目录，只落在自己树旁",
        not app_written,
        {"created_total": len(created),
         "by_bucket": {k: len(v) for k, v in buckets.items()},
         "app_written_samples": app_written[:8],
         "windows_or_browser_samples": (buckets.get("windows_or_browser") or [])[:3],
         "why_this_is_the_right_side": "Windows/Edge 在被 webbrowser.open 唤起时会在"
                                       "LOCALAPPDATA 下建自己的 IdentityCache/OneAuth 结构；"
                                       "把系统噪声算成产品的错，等于让量具替缺陷作证。"
                                       "要拦的是 HCIS 自己的配置/工作区落点。"})

    baked = scan_baked_paths(reloc)
    rec("包内没有把开发机的绝对路径烧进去", not baked["text_hits"] and not baked["exe_binary_hits"],
        baked)

    shutil.rmtree(reloc.parent, ignore_errors=True)
    rec("临时搬迁副本已清理（不留在系统 Temp 里）", not reloc.parent.exists(),
        {"removed": str(reloc.parent)})

    counts = {"PASS": sum(1 for f in findings if f["status"] == "PASS"),
              "FAIL": sum(1 for f in findings if f["status"] == "FAIL"),
              "NOT_MEASURED": sum(1 for f in findings if f["status"] == "NOT_MEASURED")}
    overall = "PARTIAL" if counts["FAIL"] == 0 else "FAIL"
    payload = {"measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "CLEAN_MACHINE": "NOT_MEASURED",
               "clean_machine_reason": findings[0]["detail"],
               "relocation_proxy": {"source_tree": str(SRC_TREE), "target": str(reloc),
                                    "copy": copy, "src_signature": src_sig["structure_digest"],
                                    "dst_signature": dst_sig["structure_digest"]},
               "scrubbed_env_keys": sorted(env),
               "findings": findings, "tally": counts,
               "status": overall,
               "forbidden": ["把 NOT_MEASURED 写成 PASS", "拿'本机可搬迁'冒充'全新机器可用'"]}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"\nClean-environment gate: {overall}（CLEAN_MACHINE=NOT_MEASURED）  {counts}")
    print(f"→ {OUT}")
    return 0 if overall == "PARTIAL" else 1


if __name__ == "__main__":
    sys.exit(main())
