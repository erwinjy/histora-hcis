"""校准反伪造扫描器自身：每个方向都要能动。

动机（真实事故）：ENDPOINT_LITERAL 原先用"前两段前缀"比对，
`GET /api/research/questions/{id}` 被 client.ts 里的
`/api/research/hypotheses/{id}/evidence` 顶过去 —— 16 条标签"全部核验通过"
是量具造的假信号；改成段集相等后又因为把绝对路径开头的空段当通配，
16 条全判不可核验。两个方向都必须能被这条校准抓住，否则门禁等于恒真或恒假。

运行：python scripts/calibrate_anti_fabrication_scan.py
"""
from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("scan", HERE / "ui_anti_fabrication_scan.py")
scan = importlib.util.module_from_spec(spec)
spec.loader.exec_module(scan)

CLIENT_PATHS = scan.client_paths()
checks: list[tuple[str, bool, str]] = []


def check(name: str, got, want, note="") -> None:
    ok = got == want
    checks.append((name, ok, f"got={got!r} want={want!r} {note}"))


# ---------------------------------------------------------------- 段切分本身
check("segs: 绝对路径开头空段不截断", scan._segs("/api/timeline"),
      ("api", "timeline"))
check("segs: 花括号通配截断", scan._segs("/api/fact_candidates/{id}"),
      ("api", "fact_candidates"))
check("segs: 模板插值截断", scan._segs("/api/research/questions/${encodeURIComponent(id)}"),
      ("api", "research", "questions"))
check("segs: query 切掉", scan._segs("/api/entities?entity_type=PER"),
      ("api", "entities"))
check("segs: 首段即通配", scan._segs("/api/{object}/{id}"), ("api",))

# ---------------------------------------------------------- 标签核验：真/假两侧
REAL = "ref: 'GET /api/fact_candidates/{id}'"
check("label 正向：真实调用存在 → 通过", scan.label_verified(REAL, CLIENT_PATHS)[0], True)

BOGUS = "ref: 'GET /api/no_such_endpoint/{id}'"
ok, unverified, _ = scan.label_verified(BOGUS, CLIENT_PATHS)
check("label 反向：不存在的端点 → 不通过", ok, False, f"unverified={unverified}")

# 关键差分：这条必须"不通过"。它就是曾经造假信号的那次混淆。
CONFUSE = "ref: 'GET /api/research/questions/{id}'"
ok, unv, matched = scan.label_verified(CONFUSE, CLIENT_PATHS)
check("label 差分：questions 不许被 hypotheses 顶过去", ok, True,
      f"matched={matched} unv={unv}")
check("label 差分：命中的必须是同一段集的 client 调用",
      any("/api/research/questions" in m for m in matched)
      and not any("hypotheses" in m for m in matched), True, f"matched={matched}")

MULTI = "ref: 'GET /api/graph?research_question_id=… 或 GET /api/nope/{id}'"
ok, unv, _ = scan.label_verified(MULTI, CLIENT_PATHS)
check("label 多段：其中一段假 → 整条不通过", ok, False, f"unv={unv}")

MULTI_OK = "ref: 'GET /api/graph?research_question_id=… 或 GET /api/timeline' 一致"
check("label 多段：两段都真 → 通过", scan.label_verified(MULTI_OK, CLIENT_PATHS)[0], True)

BOTH_FAKE = "ref: 'GET /api/nope1/{id} 或 GET /api/nope2'"
ok, unv, _ = scan.label_verified(BOTH_FAKE, CLIENT_PATHS)
check("label 多段：两段都假 → 两条都列出来", (ok, len(unv)), (False, 2), f"unv={unv}")

# ------------------------------------------------------ FAIL 级规则要能真抓到
def re_hit(pattern: str, line: str) -> bool:
    import re
    return bool(re.search(pattern, line))


BAD_LINES = {
    "FAKE_SHA": "sha: 'a1b2c3.…99aa'",
    "FAKE_CONFIDENCE": "confidence: 0.93,",
    "FAKE_OCR_CONF": "conf 0.9868",
    "FAKE_LOCATOR": "'p.7 · block 3'",
    "FAKE_LOCATOR2": "char 120–180",
    "SYNTH_HISTORY": "const n = fnv(seed);",
    "HARDCODED_WORKSPACE": "workspace_id: '9f3c21ab-0000'",
    "DEFAULT_ZERO_FALLBACK": "mentions ?? 0",
    "FAKE_TIMESTAMP": "'2026-03-01 12:04'",
    "MOCK_TAG": "kind: 'mock',",
    "FIXED_FACT_ID": "'RUN-7f3a'",
    "ENDPOINT_LITERAL": "ref: 'GET /api/nope'",
}
RULE_MAP = {n: (pat, sev) for n, pat, sev, _ in scan.RULES}
for rule, line in BAD_LINES.items():
    pat, sev = RULE_MAP[rule]
    check(f"可抓到：{rule}", re_hit(pat, line), True, f"line={line}")
    expected_sev = "WARN" if rule in {"MOCK_TAG", "FIXED_FACT_ID", "ENDPOINT_LITERAL"} else "FAIL"
    check(f"severity={expected_sev}：{rule}", sev, expected_sev)
    # 反向：把这条规则单独抹掉后，同一行不该再被判成该规则
    check(f"差分：换一行就不该命中 {rule}",
          re_hit(pat, "const nothing_here = true;"), False)

CLEAN_LINES = [
    "const x = data.mentions ?? null;",
    "year: node.year_usable_evidence === undefined ? null : node.year,",
    "sha: version.sha256,",
    "confidence: layer.confidence,",
    "locator: loc.page + '·' + loc.block_id,",
    "count: payload.total_count,",
]
for line in CLEAN_LINES:
    fired = [n for n, (pat, sev) in RULE_MAP.items() if sev == "FAIL" and re_hit(pat, line)]
    check(f"不误伤真实写法：{line[:38]}", fired, [])

# ---------------------------------------- 真 src 必须真的被扫到（不是恒零报告）
found_any = False
for p in sorted(scan.SRC.rglob("*.ts*")):
    if scan.allowed(p.relative_to(scan.SRC).as_posix()):
        continue
    if p.read_text(encoding="utf-8").strip():
        found_any = True
        break
check("扫描源非空：src 里确有文件可读", found_any, True)
check("对照源非空：client.ts 确有请求路径", len(CLIENT_PATHS) > 20, True,
      f"n={len(CLIENT_PATHS)}")

with tempfile.TemporaryDirectory() as td:
    root = Path(td)
    (root / "src" / "api").mkdir(parents=True)
    (root / "src" / "api" / "client.ts").write_text(
        "const u = `/api/timeline`;\nconst v = `/api/fact_candidates/${encodeURIComponent(id)}`;\n",
        encoding="utf-8")
    check("真实 client.ts：/api/timeline 判通过（对照）",
          scan.label_verified("ref: 'GET /api/timeline'", scan.client_paths())[0], True)
    check("真实 client.ts：相近但不存在的端点判不通过",
          scan.label_verified("ref: 'GET /api/timelineX'", scan.client_paths())[0], False)
    check("对照源为空时必须不通过（不是恒真）",
          scan.label_verified("ref: 'GET /api/timeline'", [])[0], False)

failed = [c for c in checks if not c[1]]
for name, ok, note in checks:
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else f" :: {note}"))
print(f"calibration checks={len(checks)} passed={len(checks) - len(failed)} failed={len(failed)}")
out = HERE.parent / "reports" / "phase_e_scan_calibration.json"
out.write_text(json.dumps({"checks": len(checks), "passed": len(checks) - len(failed),
                            "failed": len(failed),
                            "detail": [{"name": n, "ok": o, "note": t} for n, o, t in checks]},
                           ensure_ascii=False, indent=1), encoding="utf-8")
print(f"report → {out}")
sys.exit(1 if failed else 0)
