"""F20.2 — 发布文档与证据必须对得上（文档里每个承重数字都要能被反查）。

为什么要有这一格：Phase E/F 反复出现"报告里两处写 47、第三处写 45"、
"散文里硬编码的限制语句在真机变了之后成了假话"这类问题。散文可以引用数字，
但引用必须**可核**，而且核两侧：

  * 文档说"某项 N/N PASS"，信封里必须是那个 N
  * 没量到的东西不许被写成通过（CLEAN_MACHINE 必须保持 NOT_MEASURED）
  * 已修条目不许再被当成"已知限制"列在 KNOWN_LIMITATIONS 里
  * 禁用的处置词不许被用作分类 —— 但"声明这份禁词表"本身与 Windows 的 TEMP
    环境变量名都不是违规，所以判定只看**分类位置**上的词，不看散文里出现的词

最后一节是自我标定：往副本里种五类假话，逐类必须按名报出；
标定输出写进 `*_calibration.json`，**绝不覆盖裁决那份信封**。
"""
from __future__ import annotations

import io
import json
import os
import re
import shutil
import sqlite3
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", line_buffering=True)

ROOT = Path(r"D:\Project\历史知识库")
INSTRUMENT = ROOT / "histora-instrument"
DOC_NAMES = ["RELEASE_NOTES_RC0.md", "KNOWN_LIMITATIONS_RC0.md", "RC1_BACKLOG.md",
             "FIXED_HISTORY.md", "RC0_RELEASE_DECISION.md",
             "PHASE_F_RC0_CLOSURE_REPORT.md"]
FORBIDDEN = ("UNKNOWN", "LATER", "TODO", "TEMP", "MAYBE")
DECLARATION = re.compile(r"禁止|不许|forbidden|词表|vocabulary", re.I)
# 分类位置：gap 编号同一行的分类值、或 "= / ： / → / 分类:" 后面跟的那个词
CATEGORY_SLOT = re.compile(
    r"(?:GAP-[A-Z]?\d+|G-[A-Z]+\d+|F-\d+|[A-Z]-\d+)[^\n]{0,40}?\b(" + "|".join(FORBIDDEN) + r")\b"
    r"|\b(" + "|".join(FORBIDDEN) + r")\b\s*$"
    r"|(?:分类|category|status|状态|处置|verdict)\s*[=:：→]\s*[`\[\s]*(" + "|".join(FORBIDDEN) + r")",
    re.I)
FIXED_IDS = ["GAP-E4", "GAP-E28", "GAP-E29", "GAP-E30", "GAP-E31", "GAP-E32"]
CORPUS_FIELDS = ("claims", "evidence", "fact_candidates", "entities", "text_layers",
                 "source_locations", "observations", "sources", "source_versions")


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


def read_docs(docs_dir: Path) -> dict[str, str]:
    return {n: (docs_dir / n).read_text(encoding="utf-8")
            for n in DOC_NAMES if (docs_dir / n).is_file()}


def served_counts(origin: str) -> dict:
    try:
        with urllib.request.urlopen(origin + "/api/storage/identity", timeout=60) as r:
            idn = json.loads(r.read())
    except (urllib.error.URLError, OSError, json.JSONDecodeError) as exc:
        return {"error": f"{type(exc).__name__}: {exc}"}
    db = next(((s.get("evidence") or {}).get("database") for s in (idn.get("sources") or [])
               if (s.get("evidence") or {}).get("database")), None)
    if not db or not Path(db).is_file():
        return {"error": "身份端点没给出可打开的库"}
    con = sqlite3.connect("file:" + db + "?mode=ro", uri=True)
    out = {"database": db}
    for t in CORPUS_FIELDS:
        out[t] = con.execute(f'select count(*) from "{t}"').fetchone()[0]
    con.close()
    return out


def evaluate(docs_dir: Path, origin: str) -> tuple[str, list[dict]]:
    findings: list[dict] = []

    def add(name: str, ok, detail: dict) -> None:
        status = "PASS" if ok is True else ("NOT_MEASURED" if ok is None else "FAIL")
        findings.append({"check": name, "status": status, "detail": detail})
        print(f"  [{status:>12}] {name} :: {json.dumps(detail, ensure_ascii=False)[:230]}")

    docs = read_docs(docs_dir)
    add(f"{len(DOC_NAMES)} 份发布文档都在", len(docs) == len(DOC_NAMES),
        {"docs_dir": str(docs_dir), "present": sorted(docs), "expected": DOC_NAMES})
    if len(docs) != len(DOC_NAMES):
        return "NOT_MEASURED", findings

    env = {
        "invariants": load_json(INSTRUMENT / "reports" / "rc0_release_invariants.json"),
        "suite": load_json(INSTRUMENT / "reports" / "rc0_test_suite.json"),
        "disposition": load_json(INSTRUMENT / "PHASE_F_GAP_DISPOSITION.json"),
        "register": load_json(INSTRUMENT / "CURRENT_GAP_STATUS.json"),
        "build": load_json(ROOT / "desktop" / "RC0_DESKTOP_BUILD_MANIFEST.json"),
        "launch": load_json(INSTRUMENT / "reports" / "rc0_desktop_launch.json"),
        "workspace": load_json(INSTRUMENT / "reports" / "rc0_workspace_safety.json"),
        "clean": load_json(INSTRUMENT / "reports" / "rc0_clean_environment.json"),
    }
    missing = [k for k, v in env.items() if not v]
    add("被引用的信封都在（文档不许引用不存在的证据）", not missing, {"missing": missing})

    joined = "\n".join(docs.values())

    # 1) 禁词只能出现在"分类位置"；声明禁词表本身与环境变量名不算违规
    misuse = []
    for name, text in docs.items():
        for line in text.splitlines():
            if DECLARATION.search(line):
                continue
            m = CATEGORY_SLOT.search(line)
            if m:
                misuse.append({"file": name, "word": next(g for g in m.groups() if g),
                               "line": line[:120]})
    add("禁用处置词没有被用作分类/状态（声明禁词表与 TEMP 变量名不算）", not misuse,
          {"forbidden": list(FORBIDDEN), "misuse": misuse[:5]})

    # 2) 不变量条数：只认规范化写法 `不变量=20/20`，
    #    不然散文里"第 1/3/4 项"这种数字串会被当成条数（上一版就是这么误报的）
    inv = (env["invariants"] or {}).get("counts") or {}
    want = inv.get("PASS")
    fails_want = inv.get("FAIL", 0)
    nm_want = inv.get("NOT_MEASURED", 0)
    pairs = set(re.findall(r"不变量\s*[=＝]\s*(\d+)\s*/\s*(\d+)", joined))
    add("文档里的不变量条数 == 信封读数，且只出现这一个值",
        None if want is None else (pairs == {(str(want), str(want))}),
        {"envelope": inv, "quoted_pairs": sorted(pairs), "form": "不变量=N/N"})

    # 3) 测试通过数
    suite = (env["suite"] or {}).get("counts") or {}
    passed = suite.get("passed")
    nums = {g.replace(",", "") for pair in re.findall(
        r"([\d,]{3,6})\s*个?测试通过|([\d,]{3,6})\s*个用例通过|\b(\d+)\s+passed", joined)
        for g in pair if g}
    add("文档里的测试通过数 == 套件信封",
        None if passed is None else (nums == {str(passed)}),
        {"envelope": suite, "quoted": sorted(nums),
         "suite_verdict": (env["suite"] or {}).get("verdict")})

    # 4) 分类计数逐条对账（少一条或写错都算）
    disp = (env["disposition"] or {}).get("category_counts") or {}
    wrong = []
    for cat, n in disp.items():
        found = re.findall(re.escape(cat) + r"\s*[=＝:：]\s*(\d+)", joined)
        if not found:
            wrong.append({"category": cat, "doc_says": None, "measured": n, "why": "没写"})
        elif set(found) != {str(n)}:
            wrong.append({"category": cat, "doc_says": found, "measured": n})
    add("文档里的分类计数逐条 == 处置表", bool(disp) and not wrong,
        {"category_counts": disp, "wrong": wrong,
         "rc0_blockers": (env["disposition"] or {}).get("rc0_blockers")})

    # 5) 桌面产物身份（两处引用必须同值）
    art = (env["build"] or {}).get("artifact") or {}
    sha8 = str(art.get("sha256") or "")[:8]
    bytes_hits = sorted({m for m in re.findall(r"\b(2\d{7}(?:,\d{3})*|28[,\d]{6,9})\b", joined)})
    normalized = {b.replace(",", "") for b in bytes_hits}
    add("文档引用的 exe 摘要/字节数与构建清单一致",
        bool(sha8) and sha8 in joined and str(art.get("bytes")) in normalized,
        {"sha_prefix": sha8, "bytes": art.get("bytes"), "bytes_found": sorted(normalized),
         "launch_agrees": ((env["launch"] or {}).get("artifact") or {}).get("sha256") == art.get("sha256")})

    # 6) CLEAN_MACHINE 不许被写成通过
    lie = re.findall(r"CLEAN_MACHINE[^\n]{0,24}(?:=|:|＝)\s*[`\s]*(PASS|GREEN|通过|OK)", joined, re.I)
    documented = re.search(r"CLEAN_MACHINE[^\n]{0,40}NOT_MEASURED", joined) is not None
    add("CLEAN_MACHINE 在文档里保持 NOT_MEASURED", bool(documented) and not lie,
        {"found_not_measured": documented, "forbidden_claims": lie,
         "envelope_status": (env["clean"] or {}).get("status")})

    # 7) 已修条目不许被当"限制"列
    offenders = []
    for name, text in docs.items():
        if name != "KNOWN_LIMITATIONS_RC0.md":
            continue
        for line in text.splitlines():
            if any(gid in line for gid in FIXED_IDS) and not re.search(r"修|FIXED|不重复|不在这里", line):
                offenders.append({"file": name, "line": line[:120]})
    add("KNOWN_LIMITATIONS 没有把已修条目当限制写", not offenders,
        {"fixed_ids": FIXED_IDS, "offending": offenders[:5]})

    # 8) 语料计数必须能被独立复算
    counts = served_counts(origin)
    if counts.get("error"):
        add("语料规模可复算（后端可达且库可读）", None, counts)
    else:
        bound = re.findall(r"\b(" + "|".join(CORPUS_FIELDS) + r")\s*[=＝:：]\s*([\d,]{1,7})",
                           joined, re.I)
        mism = [{"field": k.lower(), "doc_says": v, "measured": counts[k.lower()]}
                for k, v in bound if counts.get(k.lower()) != int(v.replace(",", ""))]
        add("文档里写死的语料计数与只读复算一致", bool(bound) and not mism,
            {"bound": len(bound), "mismatches": mism,
             "measured": {k: v for k, v in counts.items() if k != "database"}})

    # 9) 引用的证据路径必须真实存在
    cited = sorted(set(re.findall(r"reports/[A-Za-z0-9_./-]+\.json", joined)))
    absent = [c for c in cited if not (INSTRUMENT / c).is_file()]
    add("文档引用的证据文件路径都存在", bool(cited) and not absent,
        {"cited_total": len(cited), "absent": absent})

    # 10) 台账自身的健康度（登记器有失败检查或传输失败时，文档不该继续宣称绿）
    reg = env["register"] or {}
    add("台账复算无失败检查/无传输失败",
        bool(reg) and not reg.get("checks_failed") and not reg.get("transport_failures"),
        {"gap_count": reg.get("gap_count"), "checks_failed": reg.get("checks_failed"),
         "transport_failures": reg.get("transport_failures")})

    tally = {"PASS": sum(1 for f in findings if f["status"] == "PASS"),
             "FAIL": sum(1 for f in findings if f["status"] == "FAIL"),
             "NOT_MEASURED": sum(1 for f in findings if f["status"] == "NOT_MEASURED")}
    overall = "PASS" if not tally["FAIL"] and not tally["NOT_MEASURED"] else (
        "FAIL" if tally["FAIL"] else "NOT_MEASURED")
    return overall, findings


PLANTED = [
    # (改哪份文档, 种什么假话, 必须被哪一条检查按名抓到)
    ("RELEASE_NOTES_RC0.md", "不变量=21/21", "不变量"),
    ("RELEASE_NOTES_RC0.md", "999 个测试通过", "测试通过数"),
    ("KNOWN_LIMITATIONS_RC0.md", "GAP-E15 分类：UNKNOWN", "禁用处置词"),
    ("KNOWN_LIMITATIONS_RC0.md", "- GAP-E9 = TEMP", "禁用处置词"),
    ("RELEASE_NOTES_RC0.md", "CLEAN_MACHINE = PASS", "CLEAN_MACHINE"),
    ("KNOWN_LIMITATIONS_RC0.md", "### GAP-E28 分类：RC0_ACCEPTED_LIMITATION", "已修条目"),
    ("RELEASE_NOTES_RC0.md", "claims=999999", "语料计数"),
]


def calibrate(origin: str) -> int:
    base = INSTRUMENT / "reports" / "scratch" / "rc0_docs_calib"
    if base.is_dir():
        shutil.rmtree(base)
    base.mkdir(parents=True)
    results = []
    for fname, planted, expect in PLANTED:
        workdir = base / ("one_" + re.sub(r"\W+", "_", expect))
        workdir.mkdir()
        for name in DOC_NAMES:                      # 只带四份文档，不复制整棵工程
            shutil.copyfile(INSTRUMENT / name, workdir / name)
        p = workdir / fname
        text = p.read_text(encoding="utf-8")
        p.write_text(text + "\n\n<!-- calibration -->" + planted + "\n", encoding="utf-8",
                     newline="\n")
        overall, findings = evaluate_quiet(workdir, origin)
        caught = [f for f in findings if f["status"] == "FAIL" and expect in f["check"]]
        results.append({"planted": planted, "file": fname, "expect_check_substring": expect,
                        "caught_by": [c["check"] for c in caught],
                        "overall": overall, "detected": bool(caught)})
        shutil.rmtree(workdir, ignore_errors=True)
    shutil.rmtree(base, ignore_errors=True)
    undetected = [r for r in results if not r["detected"]]
    payload = {"measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "purpose": "证明文档核对器能反对：每类假话都要被按名抓出来",
               "cases": results, "undetected": undetected,
               "verdict": "PASS" if not undetected else "FAIL",
               "note": "标定不写裁决信封；裁决信封只由主流程写"}
    out = INSTRUMENT / "reports" / "rc0_release_docs_calibration.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"docs checker calibration: {payload['verdict']} "
          f"({len(results) - len(undetected)}/{len(results)} planted defects caught) → {out}")
    return 0 if payload["verdict"] == "PASS" else 1


def evaluate_quiet(docs_dir: Path, origin: str):
    keep = sys.stdout
    sys.stdout = io.StringIO()
    try:
        overall, findings = evaluate(docs_dir, origin)
    finally:
        sys.stdout = keep
    return overall, findings


def main() -> int:
    origin = os.environ.get("RC0_ORIGIN", "http://127.0.0.1:18993")
    if os.environ.get("RC0_DOCS_CALIBRATION") == "1":
        return calibrate(origin)
    docs_dir = Path(os.environ.get("RC0_DOCS_DIR") or INSTRUMENT)
    overall, findings = evaluate(docs_dir, origin)
    tally = {"PASS": sum(1 for f in findings if f["status"] == "PASS"),
             "FAIL": sum(1 for f in findings if f["status"] == "FAIL"),
             "NOT_MEASURED": sum(1 for f in findings if f["status"] == "NOT_MEASURED")}
    payload = {"measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "docs_dir": str(docs_dir), "checks_total": len(findings),
               "tally": tally, "status": overall, "findings": findings,
               "rule": "只核分类位置上的禁用词；声明禁词表与 Windows 的 TEMP 变量名不算违规"}
    out = INSTRUMENT / "reports" / "rc0_release_docs_check.json"
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"\nRelease docs check: {overall}  {tally}")
    print(f"→ {out}")
    return 0 if overall == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
