"""F14 — RC0 desktop build manifest（全部当场计算，不抄历史数字）。

字段来源都是这次构建的字节：
  * artifact 的 bytes / sha256 / mtime
  * Python 与 PyInstaller 版本（当场问解释器，不写死）
  * 前端 bundle 哈希：`histora-instrument/dist/assets/index-*.js` 与**打进包里的**同名文件
    两处各算一次并比较 —— 这就是 F14.2 的新鲜度（不信 mtime，只信内容）
  * 后端包哈希：对 `hcis/backend/hcis/**.py` 逐文件摘要再按路径排序聚合成一个摘要
  * 源码树身份：对整棵非派生树（跳过 node_modules/dist/build/.runtime/__pycache__ 等）
    做 (relpath, sha256) 列表的聚合摘要 + 文件数 + 字节数
  * 子模块数与"必需项齐全"取自 spec 自己的断言输出（缺项时 spec 会 SystemExit）
"""
from __future__ import annotations

import hashlib
import io
import json
import platform
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = Path(r"D:\Project\历史知识库")
DESKTOP = ROOT / "desktop"
EXE = DESKTOP / "dist" / "HCIS" / "HCIS.exe"
UI_SRC = ROOT / "histora-instrument" / "dist"
UI_PKG = DESKTOP / "dist" / "HCIS" / "_internal" / "ui"
BACKEND_PKG = ROOT / "hcis" / "backend" / "hcis"
OUT = DESKTOP / "RC0_DESKTOP_BUILD_MANIFEST.json"
SKIP_DIRS = {"node_modules", "__pycache__", ".venv", "venv", ".git", "dist", "build",
             ".runtime", ".pytest_cache", "playwright-report"}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def file_sha(p: Path) -> str:
    return sha(p.read_bytes())


def tree_digest(root: Path, pattern: str = "**/*.py") -> dict:
    files = sorted(p for p in root.glob(pattern)
                   if not (set(p.relative_to(root).parts) & SKIP_DIRS))
    agg = hashlib.sha256()
    total = 0
    for p in files:
        b = p.read_bytes()
        total += len(b)
        agg.update(p.relative_to(root).as_posix().encode("utf-8"))
        agg.update(sha(b).encode("ascii"))
    return {"files": len(files), "bytes": total, "digest": agg.hexdigest()}


def source_tree_identity() -> dict:
    agg = hashlib.sha256()
    count = total = 0
    for p in sorted(ROOT.rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(ROOT)
        if set(rel.parts) & SKIP_DIRS or p.suffix in {".pyc", ".log"}:
            continue
        b = p.read_bytes()
        count += 1
        total += len(b)
        agg.update(rel.as_posix().encode("utf-8"))
        agg.update(sha(b).encode("ascii"))
    return {"file_count": count, "total_bytes": total, "digest": agg.hexdigest()}


def build_inputs(exe_mtime: float) -> dict:
    """"这份 exe 是由这些字节打出来的"要说成真话，只能量**打进包的那三摊**。

    整棵工作树的摘要（source_tree_identity）会把 reports/ 里后来生成的信封一起数进来，
    于是它永远不可能在构建之后重放出同一个值 —— 它是"做清单这一刻的工作区身份"，
    不是构建溯源。真正能当溯源用的是：输入里最新的一个是否早于 exe。
    """
    groups = {
        "backend_package": BACKEND_PKG.rglob("*.py"),
        "desktop_launcher_and_spec": DESKTOP.glob("*.py"),
        "desktop_spec": DESKTOP.glob("*.spec"),
        "frontend_dist": UI_SRC.rglob("*"),
    }
    out: dict[str, dict] = {}
    newest = 0.0
    for name, it in groups.items():
        files = [p for p in it if p.is_file()]
        if not files:
            continue
        agg = hashlib.sha256()
        local_newest = 0.0
        total = 0
        for p in sorted(files):
            b = p.read_bytes()
            total += len(b)
            local_newest = max(local_newest, p.stat().st_mtime)
            agg.update(p.relative_to(ROOT).as_posix().encode("utf-8"))
            agg.update(sha(b).encode("ascii"))
        newest = max(newest, local_newest)
        out[name] = {"files": len(files), "bytes": total, "digest": agg.hexdigest(),
                     "newest_mtime_utc": datetime.fromtimestamp(local_newest, timezone.utc)
                     .isoformat(timespec="seconds")}
    verdict = "PASS" if newest and newest <= exe_mtime else "FAIL"
    return {"groups": out,
            "newest_input_mtime_utc": datetime.fromtimestamp(newest, timezone.utc)
            .isoformat(timespec="seconds") if newest else None,
            "exe_mtime_utc": datetime.fromtimestamp(exe_mtime, timezone.utc)
            .isoformat(timespec="seconds"),
            "verdict": verdict,
            "reason": None if verdict == "PASS" else "有构建输入比 exe 新 ⇒ exe 不含那次改动",
            "note": "打进包的只有这三摊；整树摘要只做清单时刻的工作区身份"}


def newest_bundle(d: Path) -> Path | None:
    cands = sorted(d.glob("assets/index-*.js"))
    return cands[-1] if cands else None


try:
    import PyInstaller
    pyi_version = PyInstaller.__version__
except Exception:  # noqa: BLE001
    pyi_version = None

src_bundle = newest_bundle(UI_SRC)
pkg_bundle = newest_bundle(UI_PKG)
manifest = {
    "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "release": "HCIS RC0",
    "artifact": {"path": str(EXE), "exists": EXE.is_file(),
                 "bytes": EXE.stat().st_size if EXE.is_file() else None,
                 "sha256": file_sha(EXE) if EXE.is_file() else None,
                 "mtime_utc": datetime.fromtimestamp(EXE.stat().st_mtime, timezone.utc)
                 .isoformat(timespec="seconds") if EXE.is_file() else None},
    "toolchain": {"python": platform.python_version(),
                  "python_executable": sys.executable,
                  "pyinstaller": pyi_version,
                  "platform": platform.platform()},
    "frontend": {"source_bundle": src_bundle.name if src_bundle else None,
                 "source_sha256": file_sha(src_bundle) if src_bundle else None,
                 "packaged_bundle": pkg_bundle.name if pkg_bundle else None,
                 "packaged_sha256": file_sha(pkg_bundle) if pkg_bundle else None},
    "backend_package": tree_digest(BACKEND_PKG),
    "source_tree": source_tree_identity(),
    "spec_assertion": None,
}
manifest["build_inputs"] = build_inputs(EXE.stat().st_mtime) if EXE.is_file() else {
    "verdict": "FAIL", "reason": "exe 不存在"}
manifest["source_tree"]["semantics"] = (
    "清单时刻的整树身份（含后来生成的 reports/ 信封），不是构建溯源；溯源看 build_inputs")
log = ROOT / "histora-instrument" / "reports" / "scratch" / "f14_pyinstaller.log"
if log.is_file():
    raw = log.read_bytes()
    # 构建日志是重定向出来的，编码跟着控制台代码页走（这台机器是 cp936）。
    # 用 UTF-8 硬读会把 spec 那句中文断言烧成替换符，等于清单里最该读的一行是乱码。
    cands = []
    for enc in ("utf-8", "gbk"):
        try:
            cands.append((enc, raw.decode(enc)))
        except UnicodeDecodeError:
            continue
    # GBK 字节偶尔也能被 UTF-8 解成"合法但错字"的串，所以按"没有替换符且解出了中文"挑
    cands.sort(key=lambda c: ("\ufffd" in c[1], not re.search(r"[\u4e00-\u9fff]", c[1])))
    enc, text = cands[0]
    for line in text.splitlines():
        if "SPEC OK" in line:
            manifest["spec_assertion"] = line.strip()
            manifest["spec_assertion_decoded_from"] = enc

fresh = (src_bundle is not None and pkg_bundle is not None
         and src_bundle.name == pkg_bundle.name and file_sha(src_bundle) == file_sha(pkg_bundle))
manifest["freshness"] = {
    "bundle_name_matches": bool(src_bundle and pkg_bundle
                                and src_bundle.name == pkg_bundle.name),
    "bundle_hash_matches": bool(src_bundle and pkg_bundle
                                and file_sha(src_bundle) == file_sha(pkg_bundle)),
    "stale_bundle_present": bool(pkg_bundle and src_bundle
                                 and pkg_bundle.name != src_bundle.name),
    "verdict": "PASS" if fresh else "FAIL",
    "note": "打进入的 bundle 与刚构建的 bundle 同名同摘要；不同名即说明包里留着上一轮的旧文件",
}
manifest["status"] = ("PASS" if manifest["artifact"]["exists"]
                      and manifest["freshness"]["verdict"] == "PASS"
                      and manifest["build_inputs"]["verdict"] == "PASS"
                      and manifest["spec_assertion"] else "FAIL")
OUT.write_text(json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
print(json.dumps({"artifact": manifest["artifact"]["bytes"], "sha": str(manifest["artifact"]["sha256"])[:16],
                  "python": manifest["toolchain"]["python"], "pyinstaller": pyi_version,
                  "bundle": manifest["frontend"]["packaged_bundle"],
                  "freshness": manifest["freshness"]["verdict"],
                  "build_inputs": manifest["build_inputs"]["verdict"],
                  "newest_input": manifest["build_inputs"].get("newest_input_mtime_utc"),
                  "source_files": manifest["source_tree"]["file_count"],
                  "backend_files": manifest["backend_package"]["files"],
                  "spec": manifest["spec_assertion"], "status": manifest["status"]},
                 ensure_ascii=False, indent=1))
print(f"→ {OUT}")
sys.exit(0 if manifest["status"] == "PASS" else 1)
