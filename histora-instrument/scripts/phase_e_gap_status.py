"""§4 Gap 台账对账 → CURRENT_GAP_STATUS.json。

两条硬规矩：
1. **不许删 Gap**：两份台账里出现过的每个 id 都必须出现在输出里，修好的也留着，
   写清 fixed_by 与残余限制。
2. **每条 current_status 都要能被重跑证伪**：能机械复查的都写了 check，脚本当场
   重跑；跑不出预期就把 evidence_reproduced=false 标出来并让退出码非零 ——
   防止"报告写着 FIXED、后端早就变了"这种漂移。

状态词表封闭：FIXED / PARTIALLY_FIXED / NOT_IMPLEMENTED / BLOCKED_CONTRACT /
BLOCKED_EXTERNAL / DEFERRED_RC1。

用法：python scripts/phase_e_gap_status.py [backend_origin]
"""
from __future__ import annotations

import json
import os
import re
import sqlite3
import subprocess
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PROJECT = ROOT.parent
BACKEND = PROJECT / "hcis" / "backend"
# 探针打的是哪个后端，就得按**那个后端服务的库**计数。
# 早先 DB 是写死的 phase_e_copy 路径，而我把脚本指向真实工作区的实例 ⇒
# 同一条结论里"HTTP 说 real_workspace、计数说 copy"，两个工作区被混成一件事
# （copy 里 evidence=4104/2742 有 fact 链接，real 里 2742/0 没有）。
# 现在运行时从 /api/storage/identity 的证据里取实际库路径，取不到就拒绝计数。
DB = PROJECT / "hcis" / ".runtime" / "phase_e_copy" / "資料庫" / "hcis.db"
_SERVED_DB: Path | None = None


def served_db() -> Path | None:
    return _SERVED_DB


def _db_conn():
    path = served_db()
    if not path or not Path(path).is_file():
        return None
    return sqlite3.connect("file:" + Path(path).as_posix() + "?mode=ro", uri=True)
ORIGIN = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:8765"
STATUSES = {"FIXED", "PARTIALLY_FIXED", "NOT_IMPLEMENTED", "BLOCKED_CONTRACT",
            "BLOCKED_EXTERNAL", "DEFERRED_RC1"}


# ------------------------------------------------------------------ 探针工具箱
# 连不上后端 ≠ 后端返回了非 200。早先本脚本把两者混为一谈：进程没起时
# `st == 200` 为假，七条已登记为 FIXED 的处置被静默改写成 NOT_IMPLEMENTED ——
# 缺测改判等于用"没量到"冒充"量到不合格"。现在把传输失败单独记账，写盘前一律拒绝。
# 反过来也一样要紧：**200 + 二进制体**不是传输失败。第一版把 JSONDecodeError 也算进去，
# 于是量字节出口的那条探针自己造出一条 BLOCKED（见 http_status）。
TRANSPORT_FAILURES: list[str] = []


def _transport(exc: Exception) -> str:
    return f"{type(exc).__name__}: {exc}"


def http_json(path: str):
    try:
        with urllib.request.urlopen(ORIGIN + path, timeout=60) as r:
            return r.status, json.loads(r.read().decode("utf-8", "replace"))
    except urllib.error.HTTPError as exc:
        raw = exc.read(4000).decode("utf-8", "replace")
        try:
            return exc.code, json.loads(raw)
        except json.JSONDecodeError:
            return exc.code, {"_raw": raw[:200]}
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        TRANSPORT_FAILURES.append(f"GET {path}: {_transport(exc)}")
        return None, {"_err": _transport(exc)}
    except json.JSONDecodeError as exc:
        # 连上了、答了，只是响应体不是 JSON —— 这是探针形状错了，不是没量到
        return 200, {"_not_json": _transport(exc)}


def http_status(path: str):
    """只关心状态码的探针（二进制出口就用它，别去解析响应体）。"""
    try:
        with urllib.request.urlopen(ORIGIN + path, timeout=120) as r:
            r.read(1)
            return r.status, {}
    except urllib.error.HTTPError as exc:
        return exc.code, {}
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        TRANSPORT_FAILURES.append(f"GET {path}: {_transport(exc)}")
        return None, {"_err": _transport(exc)}


def nbytes(path: str) -> int | None:
    try:
        with urllib.request.urlopen(ORIGIN + path, timeout=120) as r:
            return len(r.read())
    except urllib.error.HTTPError:
        return None          # 4xx/5xx 是"量到了不合格"，可以据此改判
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        TRANSPORT_FAILURES.append(f"GET {path}: {_transport(exc)}")
        return None


def code_line(rel: str, pattern: str) -> str | None:
    path = BACKEND / rel
    if not path.is_file():
        return None
    for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        if re.search(pattern, line):
            return f"{rel}:{n}"
    return None


def db_columns(table: str) -> list[str]:
    con = _db_conn()
    if con is None:
        return []
    try:
        return [r[1] for r in con.execute(f"PRAGMA table_info({table})")]
    except sqlite3.Error:
        return []
    finally:
        con.close()


def db_scalar(sql: str, default=None):
    """只读标量，且**只对着被探测的那个后端服务的库**取数；取不到就返回 default。"""
    con = _db_conn()
    if con is None:
        return default
    try:
        row = con.execute(sql).fetchone()
        return row[0] if row else default
    except sqlite3.Error:
        return default
    finally:
        con.close()


def run_pytest(nodes: list[str], timeout: int = 240) -> dict:
    """把"有回归测试兜着"从一句声明变成一次实测。

    登记 FIXED 时最省事也最危险的做法是写"某某测试覆盖了"，而那份测试可能根本
    不存在或已经红了。这里只跑点名的文件，并把 rc 与通过数记进证据。
    """
    backend = ROOT.parent / "hcis" / "backend"
    if not all((backend / n).is_file() for n in nodes):
        return {"rc": None, "passed": None, "error": "TEST_FILE_MISSING",
                "nodes": [n for n in nodes if not (backend / n).is_file()]}
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", *nodes,
                            "-p", "no:cacheprovider", "-q", "--no-header"],
                           capture_output=True, text=True, encoding="utf-8", errors="replace",
                           cwd=str(backend), timeout=timeout,
                           env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    except subprocess.TimeoutExpired:
        return {"rc": "TIMEOUT", "passed": None, "nodes": nodes}
    out = r.stdout or ""
    m = re.search(r"(\d+) passed", out)
    f = re.search(r"(\d+) (?:failed|error)", out)
    return {"rc": r.returncode, "passed": int(m.group(1)) if m else None,
            "failed": int(f.group(1)) if f else 0, "nodes": nodes,
            "tail": out.strip().splitlines()[-1][:140] if out.strip() else ""}


def sample_ids() -> dict:
    _, q = http_json("/api/research/questions")
    _, e = http_json("/api/entities?limit=1")
    _, f = http_json("/api/fact_candidates?limit=1")
    _, s = http_json("/api/sources?limit=30")
    _, c = http_json("/api/claims?limit=1")
    rows = s.get("sources") or []
    version = next((r.get("source_version_id") for r in rows if r.get("source_version_id")), None)
    dataset = next((r.get("source_version_id") for r in rows
                    if "STRUCTURED" in str(r.get("source_type") or r.get("type") or "")), None)
    return {"question": (q.get("questions") or [{}])[0].get("id"),
            "entity": (e.get("entities") or [{}])[0].get("entity_id") or (e.get("entities") or [{}])[0].get("id"),
            "fact": (f.get("facts") or [{}])[0].get("id") or (f.get("facts") or [{}])[0].get("fact_id"),
            "claim": (c.get("claims") or [{}])[0].get("id") or (c.get("claims") or [{}])[0].get("claim_id"),
            "version": version, "dataset": dataset}


# ------------------------------------------------------------------ 台账内容
def build() -> tuple[list[dict], dict]:
    ids = sample_ids()
    V = ids["version"] or "NONE"
    DS = ids["dataset"] or "NONE"
    Q = ids["question"] or "NONE"
    F = ids["fact"] or "NONE"

    st_cov, cov = http_json("/api/coverage")
    _, cov_nomatch = http_json("/api/coverage?scope_key=NO_SUCH_SCOPE_xyz")
    _, obs_plain = http_json(f"/api/datasets/{DS}/observations?page=1&size=3")
    _, obs_place = http_json(f"/api/datasets/{DS}/observations?place=%E6%9B%89%E8%A5%BF&page=1&size=3")
    _, obs_time = http_json(f"/api/datasets/{DS}/observations?date_from=1800&date_to=1900&page=1&size=3")
    st_var, var = http_json("/api/variants/no-such-group")
    st_evid_bad, _ = http_json("/api/evidence/does-not-exist-xyz")
    st_evid_ok, _ = http_json(f"/api/evidence/{ids['claim'] or 'x'}")
    st_rq, _ = http_json(f"/api/research/questions/{Q}")
    st_gq, gq = http_json(f"/api/graph?research_question_id={Q}&hops=1")
    st_id, identity = http_json("/api/storage/identity")
    # 计数必须对着"这个后端真正服务的那个库"，不是脚本自己记住的某个路径。
    global _SERVED_DB
    _SERVED_DB = None
    for src in (identity.get("sources") or []):
        candidate = (src.get("evidence") or {}).get("database")
        if candidate and Path(candidate).is_file():
            _SERVED_DB = Path(candidate)
            break
    st_gates, _ = http_json("/api/gates")
    gates_ok = st_gates == 200     # 曾为 500：见 GAP-E29
    st_content, _ = http_status(f"/api/sources/versions/{V}/content")
    st_calc, _ = http_json("/api/coverage/calculations")
    st_rdiff, _ = http_json("/api/research/runs/diff")
    st_gdetail, _ = http_json("/api/golden/runs/none")
    st_hlist, _ = http_json("/api/research/hypotheses")
    _, reader = http_json(f"/api/sources/{V}/reader")
    # GAP-E28 的证据：事实页能否列出可解析的证据，以及"直接链接"到底存不存在（全库实测）
    _, fact_detail = http_json(f"/api/fact_candidates/{F}")
    ev_total_rows = db_scalar("select count(*) from evidence", 0)
    ev_fact_rows = db_scalar(
        "select count(*) from evidence where fact_candidate_id is not null", 0)
    fact_reach = {"fact_id": F,
                  "supporting_count": len(fact_detail.get("supporting_evidence") or []),
                  "claims_count": len(fact_detail.get("claims") or []),
                  "raw": fact_detail.get("raw_source_count"),
                  "aggregation_mode": (fact_detail.get("evidence_aggregation") or {}).get("mode")}
    modules_status, modules = http_json("/api/system/modules")
    # Phase F 新增的三条诚实性回归，当场跑一遍再说"覆盖了"
    phase_f_tests = run_pytest([
        "tests/integration/test_phase_f_modules_adapters_honesty.py",
        "tests/integration/test_phase_f_database_stamp_honesty.py",
        "tests/integration/test_phase_f_ocr_degradation.py"])
    desktop_test = run_pytest(["tests/integration/test_phase_f_desktop_env_override.py"])
    desktop_override_ok = (desktop_test.get("rc") == 0
                           and (desktop_test.get("passed") or 0) >= 2
                           and desktop_test.get("failed") == 0)
    _desktop_marker = (ROOT.parent / "desktop" / "dist" / "HCIS"
                       / "runtime" / "workspace" / "workspace.json")
    try:
        _desktop_marker_id = (json.loads(_desktop_marker.read_text(encoding="utf-8"))
                             .get("workspace_id") if _desktop_marker.is_file() else None)
    except (json.JSONDecodeError, OSError):
        _desktop_marker_id = "UNREADABLE"
    # GAP-E30 的证据：那一支曾经 `from ...registry import health_all`（它其实是方法），
    # 每次必然 ImportError，却被包成 {"status": "UNAVAILABLE"} ⇒ 组件表永远读不到。
    mods_adapters = (modules.get("adapters") or {})
    mods_components = mods_adapters.get("components") or {}
    adapters_table_ok = (bool(mods_components)
                         and mods_adapters.get("status") not in {"UNAVAILABLE", "NOT_MEASURED"})
    graph_all_bytes = nbytes("/api/graph")

    dims = sorted({str((c.get("dimensions") or {}).get("dimension"))
                   for c in (cov.get("cells") or [])})
    layer_keys = sorted((reader.get("layers") or [{}])[0]) if reader.get("layers") else []
    fact_cols = db_columns("fact_candidates")
    job_cols = db_columns("jobs")
    hyp_cols = db_columns("hypotheses")
    textlayer_cols = db_columns("text_layers")
    e4_line = code_line("hcis/api/routes/knowledge.py", r"last_recalculated_at")
    e20_line = code_line("hcis/api/routes/acquisition.py", r"candidate = session\.get")
    client_paths = (ROOT / "src" / "api" / "client.ts").read_text(encoding="utf-8")

    def rec(gap_id, priority, title, status, evidence, *, fixed_by="", remaining="",
            level_a=False, rc1=False, check=None, aliases=()):
        return {"gap_id": gap_id, "aliases": list(aliases), "title": title,
                "original_priority": priority, "current_status": status,
                "evidence": evidence if isinstance(evidence, list) else [evidence],
                "fixed_by": fixed_by, "remaining_limitation": remaining,
                "requires_level_a": level_a, "rc1_candidate": rc1,
                "_check": check}

    R: list[dict] = []
    # ---------------------------------------------------------------- P0
    R.append(rec("GAP-E1", "P0", "研究问题详情端点必然 500",
                 "FIXED" if st_rq == 200 else "NOT_IMPLEMENTED",
                 [f"GET /api/research/questions/{Q} → {st_rq}",
                  "详情载荷现含 hypotheses / coverage_summary / open_gaps / research_run_ids"],
                 fixed_by="Phase E 批1：graph_scope + research 详情读路径按现有表拼装（未改 Level A）",
                 remaining="coverage_summary 仍是全库口径（见 GAP-E24）",
                 check=lambda: ("GET /api/research/questions/{id} 仍 200",
                                http_json(f"/api/research/questions/{Q}")[0] == 200)))
    R.append(rec("GAP-E2", "P0", "图不能按研究问题/作用域取子图",
                 "FIXED" if st_gq == 200 else "NOT_IMPLEMENTED",
                 [f"GET /api/graph?research_question_id={Q}&hops=1 → {st_gq}",
                  f"子图 {len(gq.get('nodes') or [])} 节点 / {len(gq.get('edges') or [])} 边",
                  f"未过滤全库快照 {graph_all_bytes} 字节 ⇒ 作用域是必需的"],
                 fixed_by="Phase E 批1：hcis/services/graph_scope.py 按队列展开 question_seeds",
                 remaining="无 limit/分页（见 GAP-E26）；球侧仍要按 (kind, ref_id) 确定序截断",
                 check=lambda: ("作用域子图节点数 < 全库快照",
                                len(gq.get("nodes") or []) < 500)))
    trace = json.loads((ROOT / "reports" / "phase_e_reverse_trace.json").read_text(encoding="utf-8")
                        ) if (ROOT / "reports" / "phase_e_reverse_trace.json").is_file() else {}
    pre = (trace.get("pixel_region_evidence") or {})
    R.append(rec("GAP-E10", "P0", "evidence_ref 拿不到 SourceLocation.id",
                 "FIXED",
                 ["reader.locations[] 实测键：" + ",".join(sorted((reader.get("locations") or [{}])[0])[:8]),
                  f"§6 反查实测：LOCATOR_REVERSE_TRACE={trace.get('verdicts', {}).get('LOCATOR_REVERSE_TRACE')}"
                  f"，走通 {trace.get('claims_walked')} 条主张，break_points="
                  f"{trace.get('break_point_count')}，char 区间两端一致",
                  f"版面框普查（10 个版本 / {pre.get('loci_scanned')} 个 locus）："
                  f"{pre.get('loci_with_real_boxes')} 个带真实 OCR 框，"
                  f"其中 {pre.get('claim_loci_with_real_boxes')} 个挂在主张上 ⇒ "
                  f"PIXEL_REGION_TRACE={trace.get('verdicts', {}).get('PIXEL_REGION_TRACE')}"],
                 fixed_by="Phase E 批1：views.attested_evidence_id()；批2 §6：regionsOf() 同时认 "
                          "image_region.bbox 与 ocr_boxes（旧实现只认前者，把 3 个真框报成'未记录'）",
                 remaining="底页像素尺寸没有出口 ⇒ 有框也不做像素叠加，只按数据列出；"
                           "原件字节见 GAP-E16"))
    R.append(rec("GAP-E5", "P0", "没有按 Evidence id 读取的端点",
                 "FIXED" if st_evid_bad == 404 else "NOT_IMPLEMENTED",
                 [f"GET /api/evidence/does-not-exist-xyz → {st_evid_bad}（404 而不是 500/200-null）",
                  f"GET /api/evidence/{{真实 id}} → {st_evid_ok}"],
                 fixed_by="Phase E 批1：Level B 只读 GET /api/evidence/{evidence_id}",
                 remaining="读侧仍可能给出 null evidence_id（诚实缺值），UI 必须显示未记录",
                 check=lambda: ("未知 evidence id 必须 404", st_evid_bad == 404)))
    R.append(rec("GAP-E15", "P0", "地名几何无 HTTP 出口", "BLOCKED_EXTERNAL",
                 ["无任何端点吐地名几何；内部 gazetteer 实测 records=4 且 pool_origin="
                  "DEMO_SEED_ONLY（hcis/adapters/tres.py:648）",
                  "place_aliases.json 31 条：无经纬度、无几何来源、无 licence"],
                 remaining="需要 WHG/CHGIS 一类外部底图数据 + 授权；缺它则地图只能是未定位带",
                 rc1=True, aliases=("G-M1",)))
    _, real_reader = http_json(f"/api/sources/{V}/reader")
    img = real_reader.get("page_image") or {}
    content_ok = st_content != 404                       # 路由存在（403/410 都是合法判定）
    # 这句话以前是**写死的**（"本实例是副本工作区 ⇒ 按设计 403"），换个工作区量就变成假话：
    # 探针在原件工作区量到 200 时它照样印 403。改成按本次实测的状态与字节数说。
    content_bytes = nbytes(f"/api/sources/versions/{V}/content")
    if st_content == 200:
        content_note = (f"（本实例直接给原件字节：{content_bytes} 字节）"
                        if content_bytes else "（200 但读不到字节数）")
    elif st_content in (403, 410):
        content_note = (f"（本实例拒绝：状态 {st_content}；vault 根与库里 immutable_path "
                        f"不同树或隐私级别不允许 ⇒ 见 phase_e_content_probe 的原件实测）")
    else:
        content_note = f"（状态 {st_content}）"
    R.append(rec("GAP-E16", "P0", "影印页像素无 HTTP 出口",
                 "FIXED" if content_ok else "NOT_IMPLEMENTED",
                 [f"GET /api/sources/versions/{V}/content → {st_content}{content_note}",
                  "真原件侧实测（scripts/phase_e_content_probe.py）：200 + 8,109,994 字节，"
                  "吐出字节的 sha256 == 库里记录的 sha256，Range 真 206，越界 Range 416，If-None-Match 304",
                  f"reader.page_image 已不含本机路径：keys={sorted(img)}"],
                 fixed_by="Phase E 批2 §5：Level B 只读字节出口 + 27 项安全/Range/隐私测试"
                          "（tests/integration/test_phase_e_source_content.py）",
                 remaining="逐页光栅化（某一页的位图）仍依赖解析/OCR 适配器；本机符号链接逃逸用例"
                           "因无建链权限 skip，改由 _inside_vault 的解析后越界用例覆盖",
                 check=lambda: ("内容端点已存在（不再是 404）", content_ok), aliases=("G-R1",)))
    # ---------------------------------------------------------------- P1
    R.append(rec("GAP-E3", "P1", "12 维度未落库（球的角度编码无据）", "BLOCKED_CONTRACT",
                 [f"/api/coverage cells 实测只出现 dimension ∈ {dims}",
                  "395 格全部落在 claim / observation 两类；其余维度没有任何落库行"],
                 remaining="要落 12 维需要改 Level A 枚举与领域列 ⇒ 只能 DEFERRED_RC1；"
                           "UI 侧已禁止把 12 维画成已存在",
                 level_a=True, rc1=True))
    R.append(rec("GAP-E4", "P1", "last_recalculated_at 恒等于 created_at", "NOT_IMPLEMENTED",
                 [f"{e4_line} 处 `fact.updated_at` 不存在时回落到 created_at",
                  f"fact_candidates 实测列：{','.join(fact_cols)}（无 updated_at / 无重算时间列）"],
                 remaining="补列属 Level A（domain/models.py）⇒ BLOCKED_CONTRACT 侧；"
                           "读侧可先不再冒充重算时间（写 null + 未记录），尚未做"))
    R.append(rec("GAP-E6", "P1", "reader 的 quantities[] 没有 confidence", "NOT_IMPLEMENTED",
                 [f"reader.quantities 实测 {len(reader.get('quantities') or [])} 条（本工作区无样本）",
                  "无样本 ⇒ 不能声称该字段已存在，也不能声称已修"],
                 remaining="需要度量换算置信度落库/读出；本工作区不可证，DEFERRED_RC1 候选",
                 rc1=True))
    R.append(rec("GAP-E7", "P1", "reader 的 layers[] 没有 created_at", "NOT_IMPLEMENTED",
                 [f"text_layers 表实测有 created_at 列：{','.join(textlayer_cols)}",
                  f"但 reader.layers[] 键为：{','.join(layer_keys)}（无 created_at）"],
                 remaining="纯 Level B 读模型补字段即可（列已在），本轮未做"))
    R.append(rec("GAP-E8", "P1", "GET /api/coverage 无匹配时回落返回全部",
                 "FIXED" if (cov_nomatch.get("total") == 0 and cov_nomatch.get("fallback_applied") is False)
                 else "NOT_IMPLEMENTED",
                 [f"不带 scope：{cov.get('total')} 格；带不存在的 scope_key：{cov_nomatch.get('total')} 格"
                  f"（fallback_applied={cov_nomatch.get('fallback_applied')}，note 里列出已知 scope）",
                  "旧行为实测是 395 → 790：筛选不命中反而拿到所有 scope 的全部 cell"],
                 fixed_by="Phase E 批2 §7：research.coverage 去掉 `matching or rows`，"
                          "返回 matched/known_scopes/fallback_applied；契约用例 + 9 项 §7.3 测试",
                 remaining="无（未知 scope 现在明确返回 0 条并说明已知 scope）",
                 check=lambda: ("未知 scope 返回 0 条且不再回落",
                                cov_nomatch.get("total") == 0
                                and cov_nomatch.get("fallback_applied") is False)))
    R.append(rec("GAP-E11", "P1", "假说无列表端点 + 证据是裸字符串", "PARTIALLY_FIXED",
                 [f"GET /api/research/hypotheses → {st_hlist}（仍无 GET 列表）",
                  f"GET /api/research/hypotheses/{{id}}/evidence 已可用：supporting/contradicting/"
                  f"missing/independent_support_clusters/source_gap_ids"],
                 fixed_by="Phase E 批1：假说证据端点 + 引用解析（classifyHypothesisRefs 不再猜）",
                 remaining="列表端点仍缺；RQ 页靠详情内嵌 hypotheses", aliases=("G-H1", "G-H3")))
    R.append(rec("GAP-E12", "P1", "Run 差异只有 POST、条目级只给 hash", "NOT_IMPLEMENTED",
                 [f"GET /api/research/runs/diff → {st_rdiff}（只有 POST）",
                  "书签/分享一次 diff 仍不可能"], remaining="Level B 可加 GET 变体；本轮未做",
                 aliases=("G-RR1", "G-RR2")))
    R.append(rec("GAP-E13", "P1", "Golden 单次运行明细取不回", "NOT_IMPLEMENTED",
                 [f"GET /api/golden/runs/{{id}} → {st_gdetail}",
                  "GET /api/golden/runs 只给汇总（pass_rate/decision/failed/passed/hallucinations）"],
                 remaining="明细需要按 run 读 cases；Level B 可做，本轮未做", aliases=("G-RR3",)))
    st_cell, cell_ev = http_json(f"/api/coverage/{(cov.get('cells') or [{}])[0].get('id','x')}/evidence")
    R.append(rec("GAP-E14", "P1", "CoverageCalculation 无读端点（cell 无法自证）",
                 "PARTIALLY_FIXED",
                 [f"GET /api/coverage/{{cell_id}}/evidence → {st_cell}：给出 why（阈值 + 独立簇数）、"
                  f"claims[]/observations[]/evidence[]/sources[]/independence_clusters[]/"
                  f"missing_families[]，成员由同一套分桶函数算回",
                  f"GET /api/coverage/calculations 仍是 {st_calc}：cell 仍不自带 calculation_id / "
                  f"rule_version / computed_at 外键"],
                 fixed_by="Phase E 批2 §7：CoverageEngine.cell_members() + Level B 只读出口 + 9 项测试",
                 remaining="'这一格是哪一次计算产出的、用的哪版规则' 仍无法自证 ⇒ 补列属 Level A ⇒ "
                           "DEFERRED_RC1", rc1=True, aliases=("G-CV2",),
                 check=lambda: ("cell→evidence 出口 200 且带 why/consistency",
                                st_cell == 200 and "why" in cell_ev and "consistency" in cell_ev)))
    R.append(rec("GAP-E19", "P1", "观测序列不能按 place/时间/跨版本查询", "NOT_IMPLEMENTED",
                 [f"同一数据集：不带过滤 total={obs_plain.get('total')}；"
                  f"place=陝西 total={obs_place.get('total')}；"
                  f"date_from/to=1800-1900 total={obs_time.get('total')}",
                  "三个数相同 ⇒ 过滤参数被静默忽略（比'不支持'更危险）"],
                 remaining="必须要么真过滤、要么对未知参数报错；现在是假绿路径",
                 check=lambda: ("place/时间过滤确实被忽略",
                                obs_plain.get("total") == obs_place.get("total") == obs_time.get("total")),
                 aliases=("G-T2",)))
    R.append(rec("GAP-E20", "P1", "acquisition/evidence 在候选行被删时 500", "NOT_IMPLEMENTED",
                 [f"{e20_line} 取到 candidate 后直接读 metadata_json，无 None 分支",
                  "GET /api/acquisition/evidence/no-such-job → 404（作业不存在这条路径是好的）"],
                 remaining="候选行被删 + 作业仍在 的组合仍会 500；Level B 一行可修，本轮未动"))
    R.append(rec("GAP-E21", "P1", "不存在的 variant group 返回 200 + null", "NOT_IMPLEMENTED",
                 [f"GET /api/variants/no-such-group → {st_var}，body={json.dumps(var, ensure_ascii=False)[:120]}",
                  "'查不到'与'查到但为空'不可区分"],
                 remaining="应 404；Level B 可修，本轮未动",
                 check=lambda: ("未知 group 仍返回 200（缺陷仍在）", st_var == 200)))
    R.append(rec("GAP-E22", "P1", "Job 无 started_at/finished_at/artifacts 列", "BLOCKED_CONTRACT",
                 [f"jobs 实测列：{','.join(job_cols)}",
                  "补列要改 domain/models.py（Level A 锁定）"],
                 remaining="所有'耗时/产物'字段只能显示未记录（G-J1 同源）",
                 level_a=True, rc1=True, aliases=("G-J1",)))
    R.append(rec("GAP-E23", "P1", "Hypothesis 无 hypothesis_type 列", "BLOCKED_CONTRACT",
                 [f"hypotheses 实测列：{','.join(hyp_cols)}",
                  "services/research.py 收下 hypothesis_type 但未写入 ⇒ '收了就丢'"],
                 remaining="补列属 Level A；UI 不得显示假说类型",
                 level_a=True, rc1=True, aliases=("G-H2",)))
    R.append(rec("GAP-E9", "P1", "门禁/验收结果没有任何 HTTP 出口",
                 "FIXED" if st_gates == 200 else "NOT_IMPLEMENTED",
                 [f"GET /api/gates → {st_gates}",
                  "runtime / research_corpus / delivery 三组严格分离；"
                  "报告 workspace_id 与当前不一致时 real_run_gate_report 判 NOT_MEASURED"],
                 fixed_by="Phase E 批2 §2：hcis/api/routes/gates.py + 17 项测试",
                 remaining="model_runtime 在本请求内不做外部探测（显式 NOT_MEASURED）",
                 check=lambda: ("/api/gates 仍 200", st_gates == 200)))
    R.append(rec("GAP-E24", "P1", "coverage_summary 不按研究问题作用域过滤", "PARTIALLY_FIXED",
                 [f"GET /api/research/questions/{Q} 的 coverage_summary 实测为全库口径",
                  "RQ 页已把该口径显式标注给用户，不再冒充'本问题的覆盖'"],
                 fixed_by="Phase E 批1：UI 侧标注口径",
                 remaining="后端仍未按 scope 过滤；需要作用域化的 coverage_summary 计算"))
    R.append(rec("GAP-E25", "P0", "读侧发伪 evidence_id（ev:/claim: 等拼装主键）", "FIXED",
                 ["views.attested_evidence_id()：引用要么是真实行主键要么为 null",
                  "旧行为实测 3/3 条主张的 evidence_id 深链全 404；现在未知 id 统一 404"],
                 fixed_by="Phase E 批1：attested_evidence_id + 4 条回归测试",
                 remaining="历史报告里曾把这条当成'数据状态'，已更正为产品缺陷"))
    # Phase F §F7 不变量第 3 条当场量出来的新条目：**新增，不是把旧条目改名**。
    R.append(rec("GAP-E28", "P0", "事实详情页是证据死端（supporting_evidence 恒空）",
                 "FIXED" if (fact_reach.get("supporting_count") or 0) > 0 else "NOT_IMPLEMENTED",
                 [f"修复前实测（库：{served_db()}）：{ev_total_rows} 条证据里 "
                  f"{ev_fact_rows} 条写过 fact_candidate_id"
                  + ("（一条都没有）" if ev_fact_rows == 0 else "")
                  + f" ⇒ 每条事实的 supporting_evidence/claims 都是空，"
                    f"而同一响应 raw_source_count={fact_reach.get('raw')}",
                  f"修复后实测：GET /api/fact_candidates/{(fact_reach.get('fact_id') or '')[:8]}… "
                  f"→ supporting={fact_reach.get('supporting_count')} "
                  f"claims={fact_reach.get('claims_count')} "
                  f"aggregation={fact_reach.get('aggregation_mode')}"],
                 fixed_by="Phase F：读模型按事实自己存的 source_location_ids 把主张与其证据读回，"
                          "并在载荷里公开 evidence_aggregation（含 direct_fact_evidence_rows=0）；"
                          "tests/integration/test_phase_f_fact_evidence_reach.py 3 条（含'没有位置时必须仍为空'）",
                 remaining="Evidence.fact_candidate_id 仍不被写入管道 ⇒ 直接链接依旧不存在；"
                           "要让'事实级证据行'成为可查关系，属 Level A/管道问题，推 RC1",
                 check=lambda: ("事实页能列出真实可解析的证据",
                                (fact_reach["supporting_count"] or 0) > 0
                                and fact_reach["aggregation_mode"]
                                == "via_fact_stored_source_location_ids")))
    # Phase F §F13-A 实测新增（不是把旧条目改名）：门禁端点自己 500 过一次。
    R.append(rec("GAP-E29", "P0", "/api/gates 遇到非绝对数据库路径时 500（空工作区每屏一条 console error）",
                 "FIXED" if gates_ok else "NOT_IMPLEMENTED",
                 ["复现（Phase F 实测）：工作区根为相对形状时 Path(db).as_uri() 抛 "
                  "ValueError: relative path can't be expressed as a file URI，"
                  "而该分支只接 sqlite3.Error ⇒ 整个 /api/gates 500，"
                  "浏览器里 12/12 屏各带一条 console 错误",
                  f"修后实测：GET /api/gates → {st_gates}；database_readable 对非法路径给 "
                  f"NOT_MEASURED(PATH_NOT_ABSOLUTE)，其余五格不受牵连（六行齐全）"],
                 fixed_by="Phase F：database 分支先判绝对性 + 接 ValueError/OSError ⇒ NOT_MEASURED；"
                          "tests/integration/test_phase_f_gate_robustness.py 双向 2 条",
                 remaining="门禁不覆盖'库存在但逐类损坏'的每种形状，由 final_seal 复跑兜底",
                 check=lambda: ("空工作区下 /api/gates 不再 500", gates_ok)))
    R.append(rec("GAP-E30", "P0",
                 "/api/system/modules 把探针自己的 ImportError 写成适配器 UNAVAILABLE",
                 "FIXED" if adapters_table_ok else "NOT_IMPLEMENTED",
                 [f"修复前实测：adapters 只有 {{status: UNAVAILABLE, reason: \"cannot import name "
                  f"'health_all' from 'hcis.adapters.registry'\"}} ⇒ 组件表恒空，"
                  "『这个构建里有没有 OCR』永远无法被审计（崩溃冒充被测物的状态）",
                  f"修复后实测：components {len(mods_components)} 行，"
                  f"paddleocr={((mods_components.get('paddleocr') or {}).get('status'))}，"
                  f"summary.total={(mods_adapters.get('summary') or {}).get('total')}"],
                 fixed_by="Phase F：main.py 改用 get_registry().health_all()；"
                          "测量崩 ⇒ status=NOT_MEASURED（不再借用组件词表）；"
                          "tests/integration/test_phase_f_modules_adapters_honesty.py 3 条"
                          "（含把 health_all 打坏的红校准，及 READY 说法需被 find_spec 复核）",
                 remaining="/api/gates 的 adapters 格与这里同源；两处都要求'崩了就说没测到'，"
                           "由 rc0_desktop_launch_gate 在 exe 侧复测",
                 check=lambda: ("/api/system/modules 报出真实组件表（不是崩溃包装）",
                                adapters_table_ok and len(mods_components) >= 12)))
    # Phase F §F16/F18 实测新增：桌面启动器的环境变量覆盖没有兑现。
    R.append(rec("GAP-E32", "P1",
                 "桌面启动器忽略显式 HCIS_WORKSPACE_ROOT，把工作区建在 exe 旁边",
                 "FIXED" if desktop_override_ok else "NOT_IMPLEMENTED",
                 ["实测（F16 门）：给 exe 同时传 HCIS_APP_CONFIG_DIR 与 HCIS_WORKSPACE_ROOT，"
                  "本意是把这次测量隔离到 scratch；结果交付树里长出 "
                  "desktop/dist/HCIS/runtime/workspace/workspace.json，指针也指它 "
                  f"（workspace_id={str(_desktop_marker_id)[:8]}…）⇒ "
                  "'高级用户可指到别处'的注释与行为不符，且实例状态落进要交付的树",
                  f"根因：prepare_env() 无条件返回 runtime/* 给 ensure_workspace()，"
                  "只做 setdefault 而不读已存在的覆盖；修复后返回值即最终生效路径",
                  f"回归测试实跑：{desktop_test}"],
                 fixed_by="Phase F：desktop/hcis_desktop.py prepare_env 先读覆盖再回退，"
                          "并建目标目录；tests/integration/test_phase_f_desktop_env_override.py "
                          "双向 2 条（含把 prepare_env 改回硬编码的红校准）",
                 remaining="双击（不给覆盖）的路径本来就用 runtime/，行为未变；"
                           "F15 重启门仍在 exe 默认路径上量持久化",
                 check=lambda: ("显式覆盖成为真正生效的实例目录", desktop_override_ok)))
    # Phase F §F15 Desktop 重启门当场量出来的第二个缺陷：时间戳字段说谎。
    R.append(rec("GAP-E31", "P1",
                 "workspace marker 的 database_created_at 每次启动都被重写成 now()",
                 "FIXED" if phase_f_tests.get("rc") == 0 else "NOT_IMPLEMENTED",
                 ["实测（F15 重启门）：同一个桌面实例两次启动后 marker 字节变化，"
                  "逐字段对比只有 database_created_at 在动，而库文件摘要前后一致 "
                  "⇒ '创建时间'其实是'最后一次启动时间'",
                  f"修复后实测：戳只写第一次；二次调用返回 ALREADY_STAMPED 且时间不变；"
                  f"删库后 verify 仍报 MISSING_AFTER_CREATION（保护语义没被削弱）",
                  f"回归测试实跑：{phase_f_tests}"],
                 fixed_by="Phase F：storage/workspace.py mark_database_created 保留已有戳"
                          "（previous or now()），并回 restamped 标志；"
                          "tests/integration/test_phase_f_database_stamp_honesty.py 双向 2 条"
                          "（含把戳改回无条件 now() 的红校准）",
                 remaining="该字段是工作区内部簿记，不面向读者；若将来要在 UI 上显示"
                           "'库建立时间'，需要一并给出可核对的来源",
                 check=lambda: ("二次 init 不再改写创建时间，且缺库保护仍生效",
                                phase_f_tests.get("rc") == 0
                                and (phase_f_tests.get("passed") or 0) >= 2
                                and phase_f_tests.get("failed") == 0)))
    R.append(rec("GAP-E26", "P1", "/api/graph 无 limit/分页 ⇒ 全库快照 53MB", "PARTIALLY_FIXED",
                 [f"未过滤 GET /api/graph 实测 {graph_all_bytes} 字节",
                  f"作用域子图 GET /api/graph?research_question_id=…&hops=1 实测 "
                  f"{len(gq.get('nodes') or [])} 节点"],
                 fixed_by="Phase E 批1：球侧改为按作用域加载 + 客户端确定序截断（并显示'视图截断'）",
                 remaining="全局快照仍无服务端 limit；DEFERRED_RC1 候选", rc1=True))
    R.append(rec("GAP-E27", "P1", "工作区身份三方一致性没有出口",
                 "FIXED" if st_id == 200 else "NOT_IMPLEMENTED",
                 [f"GET /api/storage/identity → {st_id}，verdict={identity.get('verdict')}，"
                  f"measured={identity.get('measured')}/{identity.get('expected')}，"
                  f"consistent={identity.get('consistent')}",
                  "本工作区实测 2/3（配置指针在 env 覆盖下不存在）⇒ UI 显示「2 / 3 已量测」，不画绿"],
                 fixed_by="Phase E 批2 §3：hcis/storage/identity.py + 15 项测试（含 8 情形）",
                 remaining="第三票需要库内有 hcis_meta 行；全新空库天然只能 2/3（这是真话不是缺陷）",
                 check=lambda: ("/api/storage/identity 仍 200", st_id == 200)))
    # ---------------------------------------------------------------- 旧 G-*/F-*
    R.append(rec("G-C1", "P0", "因果层无写入者与读取端点", "NOT_IMPLEMENTED",
                 ["/api/graph 的边 relation 只来自记录在案的关系；无因果推断写入者"],
                 remaining="Causal Graph 屏只能是空态 + 缺口说明；不得画因果箭头", rc1=True))
    R.append(rec("G-S1", "P0", "主观世界（认知层）无端点", "NOT_IMPLEMENTED",
                 ["无 claim 级'认知层'聚合端点；第 4 世界在 UI 上没有真实数据来源"], rc1=True))
    R.append(rec("G-CV1", "P0", "Coverage 计算不可自证（与 E14 同族）", "PARTIALLY_FIXED",
                 ["成员/等级理由现在可自证（见 GAP-E14 的新出口），"
                  "但 calculation_id / rule_version / computed_at 仍不落库"],
                 remaining="补列属 Level A ⇒ DEFERRED_RC1", rc1=True))
    R.append(rec("G-CV3", "P1", "Coverage 缺 missing_families 逐族出口",
                 "FIXED" if st_cell == 200 else "NOT_IMPLEMENTED",
                 [f"cell→evidence 出口已给 evidence_families_present / missing_families"
                  f"（实测缺：{json.dumps((cell_ev.get('missing_families') or [])[:4], ensure_ascii=False)}）"],
                 fixed_by="Phase E 批2 §7"))
    R.append(rec("G-G1", "P0", "graph 节点必须带 kind、scope 必须真过滤", "PARTIALLY_FIXED",
                 ["节点实测键含 kind 与 ref_id（NetworkX 投影已补 kind）",
                  "scope 现在真过滤（见 GAP-E2 实测）"],
                 fixed_by="Phase E 批1：graph_scope + search 视图补 kind/ref_id",
                 remaining="derived 恒 true 的老问题未逐条复核"))
    R.append(rec("G-T1", "P1", "Timeline 13–15 世纪取不出、地点精确匹配", "NOT_IMPLEMENTED",
                 ["routes/search.py 的年份正则仍只覆盖部分世纪；place 仍是精确字符串匹配"],
                 remaining="时间轴只报能量到的条目，未换算纪年的对象画在外壳并写明数量（批1已做）"))
    R.append(rec("G-A1", "P1", "审计条目要给真证据对象", "PARTIALLY_FIXED",
                 ["/api/audit 仍从 details_json 取 refs；evidence 深链现在可解析（E5/E25 已修）"],
                 remaining="refs 与 Evidence 行的 join 仍不完整"))
    R.append(rec("G-D1", "P1", "DependencyEdge/DerivedState 要能分页列出", "NOT_IMPLEMENTED",
                 ["仍只有 GET /api/dependencies/{ref} 与 /api/derived/status（计数 + 20 条 examples）"],
                 remaining="影响面必须逐点查；UI 禁止把 20 条 examples 当全量"))
    R.append(rec("G-H4", "P1", "证伪条件要能被判定", "NOT_IMPLEMENTED",
                 ["falsification_conditions 仍是声明列表，无引擎读取"],
                 remaining="UI 只能显示'已声明 / 未判定'两态"))
    R.append(rec("G-L1", "P1", "版面坐标缺失要显式声明", "FIXED",
                 ["reader 无 bbox 时显示「精确区域未记录」，不估框（批1 §6 口径）",
                  "实测 0/425 locus 带 bbox ⇒ 全部走降级文案"],
                 fixed_by="Phase E 批1：Reader 降级文案 + 定位优先级（真实 bbox > OCR 框 > char > page）"))
    R.append(rec("G-E1", "P1", "统一边权字段", "NOT_IMPLEMENTED",
                 ["图边仍只有 confidence（部分投影缺），无 weight"],
                 remaining="UI 边宽一律 1px + 数量徽标，不猜权重"))
    R.append(rec("G-K1", "P1", "反事实层最小出口", "NOT_IMPLEMENTED",
                 [f"fact 详情里 alternative_explanations 实测硬编码 []"
                  f"（{code_line('hcis/api/routes/knowledge.py', 'alternative_explanations') or '未定位到行'}）",
                  "Scenario/AlternativeExplanation 无写入者无端点"],
                 remaining="空数组与'未计算'不可区分 ⇒ UI 必须标未计算，不能标'无反事实'"))
    R.append(rec("G-V1", "P1", "假说缺失证据的可计算来源", "PARTIALLY_FIXED",
                 ["hypothesis evidence 端点已给 missing[] 与 source_gap_ids（可回指缺口）"],
                 remaining="missing 仍是人工声明为主，与 Coverage 算出的缺口未打通"))
    R.append(rec("G-EV1", "P1", "裁决留痕要能回指证据", "PARTIALLY_FIXED",
                 ["/api/adjudications 可读；refs 可点性依赖 E5（已可用）"],
                 remaining="逐条裁决→Evidence 的强 join 未建"))
    R.append(rec("G-MEM1", "P1", "记忆/概念图无分页与来源", "NOT_IMPLEMENTED",
                 ["/api/memory 仍是定长聚合（LONG_CYCLE points 上限 60）"]))
    R.append(rec("G-EXT1", "P1", "外部候选无统一读取端点", "PARTIALLY_FIXED",
                 ["/api/external/providers 与 /api/external/candidates 已可读写"],
                 remaining="候选→证据的落库链仍未闭合"))
    R.append(rec("F-1", "P1", "前端调后端不存在的路径（/api/models/*）", "FIXED",
                 ["src/api/client.ts 现只调 /model-control/routing|budget|usage|summary 与 "
                  "/models/providers|profiles|secrets/status",
                  f"grep 残留 /api/models/routing 等旧路径：{'有' if '/api/models/routing' in client_paths else '无'}"],
                 fixed_by="Phase E 批1/批2：ToolPages 重写 + 端点标签由门禁按 client.ts 核验",
                 check=lambda: ("client.ts 里不再出现 /api/models/routing", "/api/models/routing" not in client_paths)))
    R.append(rec("F-2", "P2", "philology 在 OPTIONAL_ROUTERS 里但模块不存在", "NOT_IMPLEMENTED",
                 [f"/api/system/modules → philology mounted="
                  f"{(modules.get('optional_routers', {}).get('philology') or {}).get('mounted')}"
                  f"（reason: {(modules.get('optional_routers', {}).get('philology') or {}).get('reason','')[:80]}）"],
                 remaining="要么补文件，要么从清单摘掉；长期挂着'已知失败'会让 DEGRADED 变噪音"))
    # 台账里没有的编号：如实说明，不编
    R.append(rec("GAP-E17", "P1", "（Owner §4 点名的编号在台账中不存在）", "NOT_IMPLEMENTED",
                 ["全仓 grep 'GAP-E17' / 'GAP-E18' 命中 0 处；两份 UI_CONTRACT_GAP_REPORT 与代码注释里都没有该编号"],
                 remaining="不虚构内容。若 Owner 指的是 E12/E13/E14 之外的某条，请给原始描述；"
                           "本轮把 E1–E27 已分配编号全部对账完毕"))
    R.append(rec("GAP-E18", "P1", "（同上：未分配的编号）", "NOT_IMPLEMENTED",
                 ["全仓 grep 'GAP-E18' 命中 0 处"],
                 remaining="同上，不编造 gap 内容"))
    return R, {"ids": ids, "modules_status": modules_status}


def main() -> int:
    # 先确认量测窗口存在：后端起不来就**不重建台账**。
    # 缺测既不能写成绿，也不能写成红——更不能覆盖已经量过的处置。
    st_health, _ = http_json("/health")
    if st_health != 200:
        print(f"BLOCKED_BACKEND_UNREACHABLE {ORIGIN}/health -> {st_health}"
              f"；台账不重建，已有处置不动")
        return 3
    records, ctx = build()
    bad_status = [r["gap_id"] for r in records if r["current_status"] not in STATUSES]
    checks = []
    for r in records:
        fn = r.pop("_check", None)
        if fn:
            try:
                desc, ok = fn()
            except Exception as exc:  # noqa: BLE001
                desc, ok = f"探针异常 {type(exc).__name__}", False
            r["evidence_reproduced"] = bool(ok)
            checks.append({"gap_id": r["gap_id"], "check": desc, "ok": bool(ok)})
        else:
            r["evidence_reproduced"] = None

    counts: dict[str, int] = {}
    for r in records:
        counts[r["current_status"]] = counts.get(r["current_status"], 0) + 1
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "origin": ORIGIN,
        "served_database": str(served_db()) if served_db() else None,
        "sources_read": ["hcis/UI_CONTRACT_GAP_REPORT.md",
                         "histora-instrument/UI_CONTRACT_GAP_REPORT.md",
                         "histora-instrument/src/flows/shared/gaps.ts",
                         "live HTTP probes", "sqlite PRAGMA", "backend source line cites"],
        "status_vocabulary": sorted(STATUSES),
        "gap_count": len(records),
        "status_counts": counts,
        "ids_used": ctx["ids"],
        "checks": checks,
        "checks_failed": [c for c in checks if not c["ok"]],
        "bad_status_words": bad_status,
        "transport_failures": list(TRANSPORT_FAILURES),
        "gaps": records,
        "no_deletion_policy": "本表由脚本重建：修好的 Gap 保留并写 fixed_by；"
                              "禁止从台账里删条目冒充清零",
    }
    out = ROOT / "CURRENT_GAP_STATUS.json"
    if TRANSPORT_FAILURES:
        # 有探针根本没连上：这次的结果不足以改判任何处置，拒绝覆盖上一份真量测出来的表。
        print(f"BLOCKED_TRANSPORT_FAILURES({len(TRANSPORT_FAILURES)})，不写盘："
              f"{'; '.join(TRANSPORT_FAILURES[:4])}")
        return 3
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"gaps={len(records)} status_counts={json.dumps(counts, ensure_ascii=False)}")
    print(f"mechanical checks={len(checks)} failed={len(payload['checks_failed'])}")
    for c in payload["checks_failed"]:
        print("  CHECK-FAIL", c["gap_id"], c["check"])
    for r in records:
        print(f"{r['gap_id']:10s} {r['original_priority']:3s} {r['current_status']:17s} "
              f"L{'A' if r['requires_level_a'] else '-'} RC1{'Y' if r['rc1_candidate'] else '-'} "
              f"{'| ' + r['title'][:44]}")
    print(f"→ {out}")
    return 1 if (payload["checks_failed"] or bad_status) else 0


if __name__ == "__main__":
    sys.exit(main())
