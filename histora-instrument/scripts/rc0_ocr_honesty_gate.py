"""F16 — OCR 打包诚实性（分别记录每个实例的真相，不合并成一个绿灯）。

要回答的问题只有一个：RC0 交付的那个 exe 里到底能不能跑 OCR，
以及产品/文档/门禁**说的是不是同一件事**。

四类读数，各自独立：
  1. 构建意图：desktop/HCIS.spec 里 excludes 名单（权威来源，不是我记住的词）
  2. 包内实存：dist/HCIS/_internal 里那些包到底在不在
  3. 运行期自述：exe 实例与源码实例各自的 adapters.paddleocr 读数 + 门禁那一格
  4. 对外说法：随包/随仓库的文档与前端文案里，有没有"这个 exe 支持 OCR"这一类话
外加 stage_ocr 的退让分支测试（tests/integration/test_phase_f_ocr_degradation.py）。

诚实性判据（双向）：
  * 包内没有 paddle ⇒ 该实例的 OCR 状态不许是 READY；文档里不许有裸的"OCR 可用"说法
  * 源码实例里 paddle 确实在 ⇒ 它报 READY 是真话，**不许被这条检查误伤**，
    也不许拿它给 exe 实例背书（两行读数必须同时出现在结论里）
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
import threading
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = Path(r"D:\Project\历史知识库")
INSTRUMENT = ROOT / "histora-instrument"
DESKTOP = ROOT / "desktop"
EXE = DESKTOP / "dist" / "HCIS" / "HCIS.exe"
SHIPPED_RUNTIME = DESKTOP / "dist" / "HCIS" / "runtime"
INTERNAL = EXE.parent / "_internal"
SPEC = DESKTOP / "HCIS.spec"
BACKEND = ROOT / "hcis" / "backend"
OUT = INSTRUMENT / "reports" / "rc0_ocr_honesty.json"
SCRATCH = INSTRUMENT / "reports" / "scratch"
INSTANCE = SCRATCH / "rc0_ocr_instance"
OCR_PORT = int(os.environ.get("RC0_OCR_PORT", "18996"))
DEV_BASE = os.environ.get("RC0_DEV_BASE", "http://127.0.0.1:18993")
findings: list[dict] = []


def rec(name: str, ok, detail: dict) -> None:
    status = "PASS" if ok is True else ("NOT_MEASURED" if ok is None else "FAIL")
    findings.append({"check": name, "status": status, "detail": detail})
    print(f"  [{status:>12}] {name} :: {json.dumps(detail, ensure_ascii=False)[:230]}")


def http_json(url: str, timeout: int = 60):
    """返回 (status, body, transport_error) —— 传输失败绝不能被当成'它说不行'。"""
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8", "replace")), None
    except urllib.error.HTTPError as exc:
        try:
            body = json.loads(exc.read().decode("utf-8", "replace"))
        except Exception:  # noqa: BLE001
            body = None
        return exc.code, body, None
    except (urllib.error.URLError, OSError, TimeoutError, json.JSONDecodeError) as exc:
        return None, None, f"{type(exc).__name__}: {exc}"


def spec_excludes() -> list[str]:
    text = SPEC.read_text(encoding="utf-8")
    m = re.search(r'for _heavy in \(([^)]*)\)', text)
    names = re.findall(r'"([A-Za-z0-9_]+)"', m.group(1)) if m else []
    base = re.findall(r'^excludes = \[([^\]]*)\]', text, re.M)
    return sorted(set(names + re.findall(r'"([A-Za-z0-9_]+)"', base[0] if base else "")))


def bundle_presence(tokens: list[str]) -> dict:
    out = {}
    for tok in tokens:
        dirs = [p for p in INTERNAL.rglob("*") if p.is_dir() and p.name.lower() == tok.lower()]
        files = [p for p in INTERNAL.rglob("*")
                 if p.is_file() and p.name.lower().startswith(tok.lower() + ".")]
        out[tok] = {"dirs": len(dirs), "files": len(files),
                    "sample": [str(x.relative_to(INTERNAL))[:60] for x in (dirs + files)[:2]]}
    return out


def adapter_reading(base: str) -> dict:
    st, mods, terr = http_json(f"{base}/api/system/modules")
    if terr or st != 200 or not isinstance(mods, dict):
        return {"reachable": False, "http": st, "transport": terr}
    adapters = mods.get("adapters") or {}
    comp = (adapters.get("components") or {}).get("paddleocr") or {}
    st_g, gates, gt = http_json(f"{base}/api/gates")
    row = None
    if isinstance(gates, dict):
        for rows in (gates.get("groups") or {}).values():
            for r in rows:
                if r.get("gate") == "adapters":
                    row = {"status": r.get("status"), "reason": (r.get("reason") or "")[:180]}
    return {"reachable": True, "http": st, "adapters_top_status": adapters.get("status"),
            "components": len((adapters.get("components") or {})),
            "paddleocr_status": comp.get("status"),
            "paddleocr_version": (comp.get("version") or "")[:200],
            "paddleocr_detail": (comp.get("detail") or "")[:240],
            "gates_adapters_row": row, "gates_transport": gt}


CLAIM = re.compile(r"(OCR|光学字符识别|文字识别)[^。\n]{0,28}"
                   r"(可用|已就绪|已支持|支持内置|自带|已打包|已接入|已启用|available|ready|supported|bundled|included)",
                   re.I)
# 附近的否定语境：审计/测试文档里"假 OCR READY 被拦下""不得自称 READY"这类句子
# 是在描述防护生效，不是能力声称；把它算成违规会让门去逼作者改写事实。
NEGATIVE = re.compile(r"未|不|无|没|缺|排除|需要|请用|仅|尚未|假|拦下|拒|不许|不得|禁止|"                      r"NOT|not|without|excluded|missing|rejected|caught", re.I)
DOC_GLOBS = ["hcis/docs/*.md", "desktop/*.md", "histora-instrument/README.md",
             "histora-instrument/*.md", "hcis/README.md", "README.md"]


def doc_claims(extra: list[Path] | None = None) -> dict:
    targets: list[Path] = []
    for pattern in DOC_GLOBS:
        targets += sorted(ROOT.glob(pattern))
    targets += list(extra or [])
    hits = []
    scanned = []
    for p in targets:
        if not p.is_file():
            continue
        scanned.append(p.relative_to(ROOT).as_posix())
        text = p.read_text(encoding="utf-8", errors="replace")
        for m in CLAIM.finditer(text):
            # 否定语境只认"同一行"。±N 字符的窗口会跨行借词：上一版把
            # 文件标题里的"假文档"当成对正文里"文字识别可用"的否定，
            # 于是植入的假声称被判成已限定 ⇒ 校准直接失效。
            line = text[text.rfind("\n", 0, m.start()) + 1:text.find("\n", m.end()) + 1]
            hits.append({"file": p.relative_to(ROOT).as_posix(),
                         "claim": m.group(0)[:90],
                         "line": line.strip()[:120],
                         "qualified_nearby": bool(NEGATIVE.search(line))})
    return {"files_scanned": len(scanned), "scanned": scanned[:24],
            "unqualified_claims": [h for h in hits if not h["qualified_nearby"]],
            "qualified_mentions": len([h for h in hits if h["qualified_nearby"]])}


def tree_pids(root_pid: int) -> set[int]:
    q = ("Get-CimInstance Win32_Process -Filter \"Name='HCIS.exe'\" "
         "| Select-Object ProcessId,ParentProcessId | ConvertTo-Json -Compress")
    r = subprocess.run(["powershell", "-NoProfile", "-Command", q], capture_output=True,
                       text=True, encoding="utf-8", errors="replace")
    try:
        rows = json.loads(r.stdout or "[]")
    except json.JSONDecodeError:
        rows = []
    rows = rows if isinstance(rows, list) else [rows]
    pids = {root_pid}
    for x in rows:
        if isinstance(x, dict) and (int(x.get("ProcessId") or 0) == root_pid
                                    or int(x.get("ParentProcessId") or 0) == root_pid):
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


def launch(port: int, deadline_seconds: int = 150):
    """与 F15 同一实现：冻结进程的 stdout 走管道是块缓冲的，读它等不到端口，
    而且不调度读它还会把管道写满把子进程堵住。所以后台抽干 + 问操作系统端口。"""
    INSTANCE.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "HCIS_API_PORT": str(port), "PYTHONIOENCODING": "utf-8",
           "PYTHONUNBUFFERED": "1",
           "HCIS_APP_CONFIG_DIR": str(INSTANCE / "config"),
           "HCIS_WORKSPACE_ROOT": str(INSTANCE / "workspace")}
    p = subprocess.Popen([str(EXE)], cwd=str(EXE.parent), env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                         encoding="utf-8", errors="replace")
    lines: list[str] = []

    def pump():
        for raw in p.stdout:
            lines.append(raw.strip())

    threading.Thread(target=pump, daemon=True).start()
    deadline = time.time() + deadline_seconds
    got = None
    while time.time() < deadline:
        cands = ports_of(tree_pids(p.pid))
        if port in cands:
            got = port
            break
        if cands:
            got = cands[0]
            break
        if p.poll() is not None:
            break
        time.sleep(0.5)
    (SCRATCH / "f16_exe.log").write_text("\n".join(lines), encoding="utf-8", newline="\n")
    return p, got


def stop(p: subprocess.Popen, port: int) -> dict:
    subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"],
                   capture_output=True, text=True, encoding="utf-8", errors="replace")
    held = None
    for _ in range(20):
        net = subprocess.run(["netstat", "-ano"], capture_output=True, text=True,
                             encoding="utf-8", errors="replace").stdout
        held = next((l.split()[-1] for l in net.splitlines()
                     if f":{port}" in l and "LISTENING" in l), None)
        if not held:
            break
        subprocess.run(["taskkill", "/PID", held, "/T", "/F"], capture_output=True)
        time.sleep(1)
    return {"port_still_listening": held}


def ocr_tests() -> dict:
    r = subprocess.run([sys.executable, "-m", "pytest",
                        "tests/integration/test_phase_f_ocr_degradation.py",
                        "tests/integration/test_phase_f_modules_adapters_honesty.py",
                        "-p", "no:cacheprovider", "-q", "--no-header"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       cwd=str(BACKEND), timeout=600,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    out = r.stdout or ""
    m = re.search(r"(\d+) passed", out)
    f = re.search(r"(\d+) (?:failed|error)", out)
    return {"rc": r.returncode, "passed": int(m.group(1)) if m else None,
            "failed": int(f.group(1)) if f else 0,
            "tail": out.strip().splitlines()[-1][:160] if out.strip() else ""}


def main() -> int:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    if not EXE.is_file():
        print("REFUSED：exe 不存在，先构建")
        return 2

    tokens = spec_excludes()
    heavy = [t for t in tokens if t in {"paddle", "paddleocr", "cv2", "torch", "transformers",
                                        "scipy", "sklearn", "mineru"}]
    rec("构建意图：spec 明确排除了 OCR 运行时", bool(heavy) and "paddleocr" in heavy,
        {"excluded_from_spec": tokens, "ocr_relevant": heavy,
         "source": str(SPEC.relative_to(ROOT))})

    presence = bundle_presence(tokens + ["mineru"])
    absent = all(v["dirs"] == 0 and v["files"] == 0 for k, v in presence.items()
                 if k in {"paddle", "paddleocr", "cv2", "torch"})
    rec("包内实存：被排除的 OCR 运行时确实不在 _internal 里", absent,
        {"checked": {k: {"dirs": v["dirs"], "files": v["files"]}
                     for k, v in presence.items() if k in {"paddle", "paddleocr", "cv2", "torch"}},
         "_internal_files_total": sum(1 for _ in INTERNAL.rglob("*"))})

    proc, port = launch(OCR_PORT)
    exe_reading = adapter_reading(f"http://127.0.0.1:{port}") if port else {"reachable": False}
    rec("exe 实例可读（OCR 自述采到真读数）", exe_reading.get("reachable") is True,
        {"port": port, "http": exe_reading.get("http"), "transport": exe_reading.get("transport")})
    status = exe_reading.get("paddleocr_status")
    rec("exe 实例不许自称 OCR READY",
        None if not exe_reading.get("reachable") else (status != "READY"),
        {"paddleocr_status": status, "version_head": exe_reading.get("paddleocr_version"),
         "detail_head": (exe_reading.get("paddleocr_detail") or "")[:200],
         "gates_adapters_row": exe_reading.get("gates_adapters_row")})

    dev_reading = adapter_reading(DEV_BASE)
    rec("源码实例读数可对照（两边各说各的，不合并）",
        dev_reading.get("reachable") is True and exe_reading.get("reachable") is True,
        {"dev_base": DEV_BASE, "exe_status": status,
         "dev_status": dev_reading.get("paddleocr_status"),
         "dev_version_head": (dev_reading.get("paddleocr_version") or "")[:120],
         "rule": "exe 与源码检出是两个实例：谁也不能替另一个作证"})

    docs = doc_claims()
    rec("文档/README 没有裸的'这个包 OCR 可用'说法", not docs["unqualified_claims"],
        {"files_scanned": docs["files_scanned"],
         "unqualified_claims": docs["unqualified_claims"][:6],
         "qualified_mentions": docs["qualified_mentions"]})

    # 红校准：往临时副本里种一条裸声称，扫描器必须按名报出来（否则上面那格是蒙布）
    planted = SCRATCH / "f16_planted_claim.md"
    planted.write_text("# 假文档\n\n本桌面包已内置 OCR，文字识别可用。\n", encoding="utf-8",
                       newline="\n")
    probe = doc_claims(extra=[planted])
    named = [h for h in probe["unqualified_claims"] if h["file"].endswith("f16_planted_claim.md")]
    planted_ok = bool(named) and len(probe["unqualified_claims"]) == len(named) + len(
        docs["unqualified_claims"])
    planted.unlink(missing_ok=True)
    rec("红校准：植入的裸 OCR 声称会被按名报出（扫描器有牙）", planted_ok,
        {"planted_detected": named[:2], "extra_total": len(probe["unqualified_claims"]),
         "baseline_total": len(docs["unqualified_claims"]),
         "removed_after_calibration": not planted.exists()})

    tests = ocr_tests()
    rec("OCR 退让分支与适配器诚实性有自动化测试（且不是 0 个）",
        tests["rc"] == 0 and (tests["passed"] or 0) >= 5 and tests["failed"] == 0, tests)

    stop(proc, port or OCR_PORT)

    # GAP-E32 的护栏：这一格自己测的就是"覆盖有没有兑现"，所以量具也不许
    # 把实例状态留在要交付/要打哈希的树里（上一轮就是这样长出一个真工作区的）
    shipped_had_runtime = SHIPPED_RUNTIME.is_dir()
    leftovers = sorted(x.name for x in SHIPPED_RUNTIME.iterdir()) if shipped_had_runtime else []
    cleaned = True
    rmtree_error = None
    if shipped_had_runtime:
        try:
            shutil.rmtree(SHIPPED_RUNTIME)
            cleaned = not SHIPPED_RUNTIME.exists()
        except OSError as exc:
            cleaned = False
            rmtree_error = f"{type(exc).__name__}: {exc}"[:200]
    rec("门没有在交付树里留下实例目录（desktop/dist/HCIS/runtime）", cleaned,
        {"runtime_was_present_in_shipped_tree": shipped_had_runtime,
         "entries_before_removal": leftovers[:8], "removed": cleaned,
         "rmtree_error": rmtree_error})

    counts = {"PASS": sum(1 for f in findings if f["status"] == "PASS"),
              "FAIL": sum(1 for f in findings if f["status"] == "FAIL"),
              "NOT_MEASURED": sum(1 for f in findings if f["status"] == "NOT_MEASURED")}
    overall = "PASS" if counts["FAIL"] == 0 and counts["NOT_MEASURED"] == 0 else (
        "FAIL" if counts["FAIL"] else "NOT_MEASURED")
    payload = {"measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "artifact": {"path": str(EXE), "sha256": hashlib.sha256(EXE.read_bytes()).hexdigest(),
                            "bytes": EXE.stat().st_size},
               "capabilities_by_instance": {
                   "desktop_rc0_exe": {"ocr": status,
                                       "basis": "包内无 paddle/paddleocr（本次实测目录数 0）"},
                   "source_checkout_dev": {"ocr": dev_reading.get("paddleocr_status"),
                                           "basis": "本机装了 paddle/paddleocr 才有这个读数"}},
               "must_not_be_merged": True,
               "spec_excluded": tokens, "bundle_presence": presence,
               "exe_reading": exe_reading, "dev_reading": dev_reading,
               "doc_scan": {k: docs[k] for k in ("files_scanned", "unqualified_claims",
                                                  "qualified_mentions")},
               "tests": tests, "findings": findings, "tally": counts, "status": overall}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"\nOCR honesty gate: {overall}  {counts}")
    print(f"→ {OUT}")
    return 0 if overall == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
