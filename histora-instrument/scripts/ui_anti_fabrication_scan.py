"""Phase E §27/§25 — 反伪造扫描（release gate）。

三条硬规则：
1. 生产 src 里不得存在"与真实研究结果混淆"的伪造值 —— 命中 FAIL 级即退出码 1。
2. 端点标签不再"见字面量就 WARN"：必须能在 api/client.ts 里找到对应的真实调用路径，
   否则才算问题（标签与实际调用脱节才是这条规则要防的东西）。核验通过的不算 finding。
3. 剩下的 WARN 必须逐条有 disposition（VISUAL_LAYOUT_ONLY / EXPLICIT_UNKNOWN /
   TEST_OR_FIXTURE_ONLY / REAL_BACKEND_VALUE），缺一条即退出码 1 ——
   "暂时保留 / 看起来没问题"因此无法通过门禁。

登记表在 scripts/anti_fabrication_dispositions.json；输出 reports/phase_e_anti_fabrication_final.json。
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
CLIENT = SRC / "api" / "client.ts"
DISPOSITION_FILE = Path(__file__).resolve().parent / "anti_fabrication_dispositions.json"

ALLOW = {
    "components/ui": "shadcn registry 生成码，非本项目数据",
    "api/client.ts": "端点路径常量属于客户端定义，不是伪造的研究值",
}

RULES = [
    ("FAKE_CONFIDENCE", r"(?<![\w.])confidence\s*[:=]\s*0?\.\d+", "FAIL",
     "硬编码置信度：必须来自后端字段"),
    ("FAKE_OCR_CONF", r"conf\s*[0-9]\.\d{3,}", "FAIL", "硬编码 OCR 置信：应取 layers[].confidence"),
    ("FAKE_SHA", r"[0-9a-f]{6,8}[.…]{1,2}[0-9a-f]{2,6}\b", "FAIL", "伪造/截断的 sha256"),
    ("FAKE_LOCATOR", r"p\.\d+\s*·\s*block\s*\d+", "FAIL", "伪造 locator：必须来自 SourceLocation"),
    ("FAKE_LOCATOR2", r"char\s+\d+[–-]\d+", "FAIL", "伪造字符区间"),
    ("FAKE_COUNT", r"共\s*[\d,]{2,}\s*(条|个)", "FAIL", "写死的研究计数：应取端点值"),
    ("FAKE_TIMESTAMP", r"20\d\d-\d\d-\d\d\s*\d\d:\d\d", "FAIL", "写死的时间戳"),
    ("FAKE_MODEL_ID", r"ollama/[a-z0-9.:_-]+", "WARN", "模型标识应来自 /models/profiles，不要拼字符串"),
    ("SYNTH_HISTORY", r"\bfnv\(|Math\.random\(", "FAIL",
     "运行时合成历史对象：Owner 已升格为 release gate，生产 UI 不得存在"),
    ("MOCK_TAG", r"kind:\s*['\"]mock['\"]", "WARN", "仍标记为 mock 的读数：接真数据后应清零"),
    ("DEMO_WORD", r"\bDEMO_|demo seed\b", "WARN", "出现 DEMO 字样，须确认是否为后端原词"),
    ("ENDPOINT_LITERAL", r"ref:\s*['\"](GET|POST) /", "WARN",
     "端点标签找不到对应的真实调用：标签与实际调用脱节"),
    ("HARDCODED_WORKSPACE", r"workspace[_ ]id['\"]?\s*[:=]\s*['\"][0-9a-f-]{6,}", "FAIL",
     "写死 workspace id：必须取 /api/storage/status"),
    ("FIXED_FACT_ID", r"['\"](?:CL|F0|N|D|X|CG|ADJ|RUN|GC|JOB|ACQ)-[0-9A-Za-z]+['\"]", "WARN",
     "像固定研究 ID 的字面量：确认是否来自后端"),
    ("DEFAULT_ZERO_FALLBACK", r"(?:confidence|count|mentions|clusters|total)\s*\?\?\s*0\b", "FAIL",
     "把缺失值当 0：会让'未记录'看起来像'零条证据'"),
]

ALLOWED_CATEGORIES = {"VISUAL_LAYOUT_ONLY", "EXPLICIT_UNKNOWN", "TEST_OR_FIXTURE_ONLY",
                      "REAL_BACKEND_VALUE"}


def allowed(rel: str) -> bool:
    return any(rel.startswith(prefix) for prefix in ALLOW)


def client_paths() -> list[str]:
    """api/client.ts 里真实出现过的请求路径 —— 端点标签的对照源。"""
    if not CLIENT.exists():
        return []
    text = CLIENT.read_text(encoding="utf-8")
    found = re.findall(r"[`'\"](/(?:api|models|model-control|health)[^`'\"?]*)", text)
    return [p.rstrip("/") for p in found]


def _segs(path: str) -> tuple[str, ...]:
    """把路径切成"具体段"，遇到通配/模板就截断。

    /api/research/questions/{id} → ('api','research','questions')
    /api/research/questions/${encodeURIComponent(id)} → 同上
    /api/{object}/{id} → ('api',)
    """
    out = []
    for s in path.split("?")[0].split("/"):
        if not s:
            continue  # 绝对路径开头的空段不是通配，不能提前截断
        if s.startswith(("{", "$", "…")):
            break
        out.append(s)
    return tuple(out)


def _norm_paths(paths: list[str]) -> dict[tuple[str, ...], str]:
    """client.ts 的请求路径按具体段建索引；同一段集只留一个代表串。"""
    index: dict[tuple[str, ...], str] = {}
    for p in paths:
        segs = _segs(p)
        if segs:
            index.setdefault(segs, p)
    return index


def label_verified(ref: str, paths: list[str]) -> tuple[bool, list[str], list[str]]:
    """标签里**每一个** `GET/POST <path>` 都要在 client.ts 找到同一段集的真实调用。

    两条校准出来的教训：
    1. 段集必须完全相等，不能前缀包含 —— 早期版本用"前两段前缀"比对，
       `GET /api/research/questions/{id}` 会被 `/api/research/hypotheses/...`
       顶过去，16 条标签"全部通过"是量具自造的假信号。
    2. 用 finditer 扫整条，不能只取第一个 —— 一行里写两个端点时，
       只核验前者会让后者（哪怕是编的）蒙混过关。
    一条标签若出现"通配紧跟段首"（`/api/{object}/{id}`）这类无法核验的写法，
    判不可核验（fail-closed），留在 WARN 里等 disposition。
    """
    index = _norm_paths(paths)
    found = list(re.finditer(r"(?:GET|POST)\s+(/[^\s'\"]+)", ref))
    if not found:
        return False, [ref.strip()[:120]], []
    unverified: list[str] = []
    matched: list[str] = []
    for m in found:
        segs = _segs(m.group(1))
        if len(segs) < 2:
            unverified.append(f"{m.group(0).strip()} <无可核验的具体路径段>")
            continue
        hit = index.get(segs)
        if hit is None:
            unverified.append(m.group(0).strip())
        else:
            matched.append(f"/{'/'.join(segs)} ⇒ client {hit}")
    return (not unverified), unverified, matched


def key_of(finding: dict) -> str:
    """登记键 = 规则 + 文件，不含行号。

    带行号的键会在任何一次代码移动后集体失效，于是"缺 disposition"的报错
    变成噪声（噪声会让人开始忽略门禁）。规则/文件仍然是精确匹配：
    新文件里冒出的 WARN 必须新登记一条，绕不过去。
    """
    return f"{finding['rule']}|{finding['file']}"


def main() -> int:
    paths = client_paths()
    registered: list[dict] = []
    baseline = None
    if DISPOSITION_FILE.exists():
        baseline = json.loads(DISPOSITION_FILE.read_text(encoding="utf-8"))
        registered = list(baseline.get("items", []))
    else:
        print(f"NOTE 登记表不存在：{DISPOSITION_FILE} —— 所有 WARN 都会被算作缺 disposition")
    # 一个 (规则, 文件) 可以对应多条基线条目（Views.tsx 里就有 7 条端点标签），
    # 所以按键建**列表**索引；单值 dict 会让同键条目互相覆盖，19 条就剩 9 条了。
    by_key: dict[str, list[dict]] = {}
    for item in registered:
        by_key.setdefault(item["key"], []).append(item)
    dispositions = by_key

    findings: list[dict] = []
    verified_labels: list[dict] = []
    scanned = 0
    for path in sorted(SRC.rglob("*.ts*")):
        rel = path.relative_to(SRC).as_posix()
        if allowed(rel):
            continue
        scanned += 1
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            code = line.strip()
            if code.startswith(("//", "*", "/*")):
                continue
            for name, pattern, severity, why in RULES:
                if not re.search(pattern, line):
                    continue
                finding = {"rule": name, "severity": severity, "file": rel,
                           "line": lineno, "why": why, "text": line.strip()[:160]}
                if name == "ENDPOINT_LITERAL":
                    ok, unverified, matched = label_verified(line, paths)
                    if ok:
                        verified_labels.append({"file": rel, "line": lineno,
                                                "label": line.strip()[:120],
                                                "matched_calls": matched})
                        continue
                    finding["why"] = f"{why}；未对上的段：{unverified}"
                findings.append(finding)

    fails = [f for f in findings if f["severity"] == "FAIL"]
    warns = [f for f in findings if f["severity"] == "WARN"]

    live_keys = {key_of(f) for f in findings}
    verified_keys = {key_of({"rule": "ENDPOINT_LITERAL", "file": v["file"], "line": v["line"]})
                     for v in verified_labels}
    missing, bad_category = [], []
    for finding in warns:
        bucket = dispositions.get(key_of(finding))
        record = bucket[0] if bucket else None
        if not record:
            missing.append(key_of(finding))
            finding["disposition"] = None
            continue
        if record["category"] not in ALLOWED_CATEGORIES:
            bad_category.append((key_of(finding), record["category"]))
        finding["disposition"] = record

    for finding in fails:
        finding["disposition"] = None

    # 登记表允许保留"已经不再出现"的条目（伪造值被删掉后，那一条的处置记录
    # 仍然要看得见），但要单独列出来，避免靠删条目冒充清零。
    ledger = []
    stale, registered_bad = [], []
    for item in registered:
        if item["key"] in live_keys:
            status = "PRESENT_AND_DISPOSITIONED"
        elif item["key"] in verified_keys:
            status = "LABEL_NOW_VERIFIED"
        else:
            status = "NO_LONGER_EMITTED"
            stale.append(item["key"])
        if item.get("category") not in ALLOWED_CATEGORIES:
            registered_bad.append((item["key"], item.get("category")))
        ledger.append({"key": item["key"],
                       "baseline_index": item.get("baseline_index"),
                       "rule": item.get("rule"),
                       "file": item.get("file"),
                       "line": item.get("line"),
                       "value": item.get("value"),
                       "category": item.get("category"),
                       "disposition": item.get("disposition"),
                       "resolution": item.get("resolution"),
                       "evidence": item.get("evidence"),
                       "current_anchor": item.get("current_anchor"),
                       "status": status})
    ledger.sort(key=lambda x: (x["baseline_index"] is None, x["baseline_index"], x["key"]))

    status_counts: dict[str, int] = {}
    for row in ledger:
        status_counts[row["status"]] = status_counts.get(row["status"], 0) + 1

    out = ROOT / "reports" / "phase_e_anti_fabrication_final.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({
        "scanned_files": scanned, "rules": len(RULES),
        "failures": len(fails), "warnings": len(warns),
        "verified_endpoint_labels": len(verified_labels),
        "warnings_missing_disposition": missing,
        "warnings_bad_category": bad_category,
        "baseline_warning_total": (baseline or {}).get("baseline_warning_total"),
        "dispositions_registered": len(registered),
        "disposition_status_counts": status_counts,
        "dispositions_no_longer_emitted": sorted(stale),
        "dispositions_bad_category_registered": registered_bad,
        "disposition_ledger": ledger,
        "verified_labels": verified_labels,
        "findings": findings,
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    for f in fails[:40]:
        print(f"FAIL {f['rule']} {f['file']}:{f['line']} :: {f['text']}")
    for k in missing:
        print(f"WARN-without-disposition {k}")
    for k, cat in bad_category:
        print(f"WARN-bad-category {k} :: {cat}")
    for k, cat in registered_bad:
        print(f"REGISTERED-bad-category {k} :: {cat}")
    by_rule: dict[str, int] = {}
    for f in findings:
        by_rule[f["rule"]] = by_rule.get(f["rule"], 0) + 1
    print(f"scanned={scanned} files | FAIL={len(fails)} WARN={len(warns)} "
          f"verified_endpoint_labels={len(verified_labels)} | by-rule={json.dumps(by_rule)}")
    print(f"ledger registered={len(registered)} status={json.dumps(status_counts)} "
          f"baseline_total={(baseline or {}).get('baseline_warning_total')}")
    print(f"report → {out}")
    if fails or missing or bad_category or registered_bad:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
