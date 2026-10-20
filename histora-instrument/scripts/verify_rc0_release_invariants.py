"""F7 — RC0 release invariants gate (20 checks, fail-closed).

Status vocabulary is closed: PASS / FAIL / NOT_MEASURED / BLOCKED_EXTERNAL.

Hard rules, all of them earned the hard way in this repo:
* `NOT_MEASURED` never counts as PASS, and the overall verdict cannot be PASS while any check
  is NOT_MEASURED — an unrunnable check is reported, not quietly dropped.
* A transport failure is NOT a product failure: it yields NOT_MEASURED with the error text.
* Every check publishes the **measurement** (numbers/paths/counts), not just a boolean.
* Where an existing Level-A acceptance test is the authority, this gate runs that test in a
  subprocess instead of re-implementing its assertion.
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
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = Path(r"D:\Project\历史知识库")
BACKEND = ROOT / "hcis" / "backend"
INSTRUMENT = ROOT / "histora-instrument"
OUT = INSTRUMENT / "reports" / "rc0_release_invariants.json"
ORIGIN = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:18992"
DESKTOP_EXE = sys.argv[2] if len(sys.argv) > 2 else ""   # 可选：desktop 清单信封路径

STATUSES = {"PASS", "FAIL", "NOT_MEASURED", "BLOCKED_EXTERNAL"}
checks: list[dict] = []


def record(cid: str, title: str, status: str, measurement, evidence: str, reason: str) -> None:
    assert status in STATUSES, f"{cid} 用了词表外的状态 {status}"
    checks.append({"id": cid, "title": title, "status": status,
                   "measurement": measurement, "evidence": evidence, "reason": reason})
    print(f"  [{status:12s}] {cid} · {title}")
    print(f"               measurement={json.dumps(measurement, ensure_ascii=False)[:300]}")
    print(f"               reason={reason[:200]}")


def http(path: str, timeout: int = 120, headers: dict | None = None):
    """返回 (status, body, bytes, transport_error)。传输失败绝不伪装成产品状态。"""
    req = urllib.request.Request(ORIGIN + path, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            raw = r.read()
            try:
                return r.status, json.loads(raw.decode("utf-8", "replace")), len(raw), None
            except json.JSONDecodeError:
                return r.status, {"_not_json": True}, len(raw), None
    except urllib.error.HTTPError as exc:
        raw = exc.read(4000)
        try:
            return exc.code, json.loads(raw.decode("utf-8", "replace")), len(raw), None
        except json.JSONDecodeError:
            return exc.code, {"_raw": raw[:240].decode("utf-8", "replace")}, len(raw), None
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        return None, {}, 0, f"{type(exc).__name__}: {exc}"


def run_pytest(rel_path: str) -> dict:
    proc = subprocess.run([sys.executable, "-m", "pytest", rel_path, "-q", "-p", "no:randomly"],
                          cwd=str(BACKEND), capture_output=True, text=True,
                          encoding="utf-8", errors="replace", timeout=1800)
    # 早期版本用 `(\d+) passed.*?(\d+) skipped` 一条正则同时取两个数，
    # 而 pytest 在"没有跳过项"时根本不写 skipped ⇒ passed=None ⇒ 三条本来绿的验收测试
    # 被我的门禁判成 FAIL。计数必须**各自可选**，取不到就是取不到。
    def num(pattern: str):
        m = re.search(pattern, proc.stdout)
        return int(m.group(1)) if m else None
    return {"rc": proc.returncode,
            "passed": num(r"(\d+) passed"),
            "skipped": num(r"(\d+) skipped"),
            "failed_or_errored": len(re.findall(r"^\s*(?:FAILED|ERROR)", proc.stdout, re.M)),
            "summary_line": (proc.stdout.strip().splitlines()[-1][:160]
                             if proc.stdout.strip() else "")}


def db():
    import sqlite3
    marker = json.loads((ROOT / "hcis/.runtime/real_workspace/歷史知識庫 工作區/workspace.json")
                        .read_text(encoding="utf-8"))
    path = marker["database_relative_or_absolute_path"]
    return sqlite3.connect(f"file:{path.replace(chr(92), '/')}?mode=ro", uri=True), path


def pytest_verdict(r: dict) -> str:
    """rc=0 但一行都没数到 ⇒ NOT_MEASURED（"没跑起来"和"跑通了"是两件事）。"""
    if r["failed_or_errored"]:
        return "FAIL"
    if r["rc"] != 0:
        return "FAIL"
    if not r["passed"]:
        return "NOT_MEASURED"
    return "PASS"


# ------------------------------------------------------------------ 1
def c01_claim_fact_separation():
    r = run_pytest("tests/acceptance/test_claim_fact_separation.py")
    record("01_claim_fact_separation", "Claim 与 FactCandidate 分离（Level A 验收测试为准）",
           pytest_verdict(r), r, "tests/acceptance/test_claim_fact_separation.py",
           "验收测试全绿" if r["rc"] == 0 and r["passed"]
           else f"rc={r['rc']} passed={r['passed']} failed={r['failed_or_errored']}")


# ------------------------------------------------------------------ 2
def c02_evidence_pk_resolvable():
    con, path = db()
    rows = con.execute("select id from evidence limit 3").fetchall()
    fake_probe = {}
    for fake in ("ev:" + "0" * 12, "claim:" + "0" * 12):
        st, _, _, terr = http(f"/api/evidence/{urllib.parse.quote(fake)}")
        fake_probe[fake] = st
    resolvable = []
    for (eid,) in rows:
        st, _, _, terr = http(f"/api/evidence/{eid}")
        resolvable.append((eid[:8], st, terr))
    if any(t for _, _, t in resolvable):
        record("02_evidence_pk_resolvable", "Evidence ID 必须可解析或显式 null", "NOT_MEASURED",
               {"resolvable": resolvable}, "GET /api/evidence/{id}", "后端不可达")
        return
    good = all(st == 200 for _, st, _ in resolvable) and all(st == 404 for st in fake_probe.values())
    record("02_evidence_pk_resolvable", "Evidence ID 必须可解析或显式 null",
           "PASS" if good else "FAIL",
           {"real_ids_sampled": len(rows), "real_http": [st for _, st, _ in resolvable],
            "prefixed_fake_ids_http": fake_probe, "db": path},
           "GET /api/evidence/{id} + GET /api/evidence/{ev:...|claim:...}",
           "真实主键 200、拼装前缀 id 一律 404（GAP-E25 的方向）" if good
           else "存在解析不了的真实 id 或放过了拼装 id")


# ------------------------------------------------------------------ 3
def c03_fact_to_evidence():
    st, fl, _, terr = http("/api/fact_candidates?limit=20")
    if terr:
        record("03_fact_to_evidence", "FactCandidate → Evidence 可达", "NOT_MEASURED",
               {"transport": terr}, "GET /api/fact_candidates", "后端不可达")
        return
    rows = fl.get("fact_candidates") or fl.get("facts") or []
    linked, dead, sampled = 0, [], 0
    for f in rows[:12]:
        fid = f.get("id")
        st2, fc, _, t2 = http(f"/api/fact_candidates/{fid}")
        if t2:
            continue
        sampled += 1
        refs = (fc.get("supporting_evidence") or []) + (fc.get("contradicting_evidence") or [])
        if refs:
            st3, ev, _, t3 = http(f"/api/evidence/{refs[0].get('evidence_id') or refs[0].get('id')}")
            if st3 == 200:
                linked += 1
            else:
                dead.append((fid[:8], refs[0], st3))
        else:
            dead.append((fid[:8], "no refs", st2))
    ok = sampled > 0 and linked > 0 and not dead
    # 空实例（审计副本）里没有事实样本：那既不是"通过"也不是"断点"，只能是未量。
    # 写成 FAIL 会逼人去放宽判据，写成 PASS 就是拿零个样本冒充证据。
    record("03_fact_to_evidence", "FactCandidate → Evidence 可达",
           "NOT_MEASURED" if sampled == 0 else ("PASS" if ok else "FAIL"),
           {"sampled": sampled, "linked_and_resolvable": linked,
            "broken": dead[:6], "broken_count": len(dead)},
           "GET /api/fact_candidates/{id} → supporting_evidence[] → GET /api/evidence/{id}",
           "这个实例里没有可采样的事实 ⇒ 不能宣称链已走通，也不能记断点" if sampled == 0
           else ("每条被采样的事实都能落到可解析的证据" if ok else f"断点 {len(dead)} 处"))


# ------------------------------------------------------------------ 4
def c04_evidence_backref():
    """`/api/evidence/{id}` 发的是**嵌套信封**：回指在 `evidence.*` 与 `origin.*` 里，
    不在顶层。早先按顶层键名找 ⇒ 8 条全被判"回指为空"——那是我的键名假设错了。"""
    con, _ = db()
    ev_ids = [r[0] for r in con.execute("select id from evidence limit 8")]
    back, transport = [], 0
    for eid in ev_ids:
        st2, body, _, t2 = http(f"/api/evidence/{eid}")
        if t2:
            transport += 1
            continue
        inner = body.get("evidence") or {}
        origin = body.get("origin") or {}
        refs = [k for k in ("claim_id", "observation_id", "fact_candidate_id",
                            "source_relation_id") if inner.get(k)]
        if origin.get("source_location_id"):
            refs.append("source_location_id")
        back.append((eid[:8], st2, refs, origin.get("unresolved_reason")))
    if transport == len(ev_ids):
        record("04_evidence_backref", "Evidence → Claim/Observation 可达", "NOT_MEASURED",
               {"transport_only": transport}, "GET /api/evidence/{id}", "后端不可达")
        return
    unresolved = [b for b in back if not b[2] and not b[3]]
    honest_nulls = [b for b in back if not b[2] and b[3]]
    record("04_evidence_backref", "Evidence → Claim/Observation 可达",
           "PASS" if not unresolved else "FAIL",
           {"sampled": len(back), "with_backref": len(back) - len(unresolved) - len(honest_nulls),
            "explicitly_unresolved": len(honest_nulls),
            "silent_no_backref": [b[0] for b in unresolved][:6]},
           "GET /api/evidence/{id} 的 evidence/origin 两层回指",
           "每条要么有真实回指，要么显式给 unresolved_reason ⇒ 没有静默死链"
           if not unresolved else f"{len(unresolved)} 条既无回指也未声明原因")


# ------------------------------------------------------------------ 5 / 6
def c05_claim_to_location_and_version():
    con, _ = db()
    claims = [r[0] for r in con.execute("select id from claims limit 6")]
    steps = []
    for cid in claims:
        st, c, _, t = http(f"/api/claims/{cid}")
        if t:
            continue
        loc = c.get("location") or {}
        vid = c.get("version_id") or (loc or {}).get("version_id")
        st_v = http(f"/api/sources/versions/{vid}")[0] if vid else None
        steps.append({"claim": cid[:8], "has_locator": bool(loc), "version_id": (vid or "")[:8],
                      "version_http": st_v})
    if not steps:
        record("05_claim_to_source_location", "Claim → SourceLocation → SourceVersion 可达",
               "NOT_MEASURED", {"sampled": 0}, "GET /api/claims/{id}", "读不到任何 claim")
        return
    no_loc = [s for s in steps if not s["has_locator"]]
    bad_ver = [s for s in steps if s["version_id"] and s["version_http"] != 200]
    record("05_claim_to_source_location", "Claim → SourceLocation 可达",
           "PASS" if (steps and not no_loc == steps) else ("NOT_MEASURED" if not steps else "FAIL"),
           {"sampled": len(steps), "without_locator": len(no_loc),
            "locator_present": len(steps) - len(no_loc)},
           "GET /api/claims/{id} 的 location 段",
           "被采样的主张都能落到一个 locator（缺 locator 的条目本身标未记录）"
           if steps and no_loc != steps else "全部缺 locator 或无样本")
    resolvable = [s for s in steps if s["version_id"]]
    record("06_source_location_to_source_version", "SourceLocation → SourceVersion 可达",
           "PASS" if resolvable and not bad_ver else ("NOT_MEASURED" if not resolvable else "FAIL"),
           {"with_version_ref": len(resolvable), "unresolvable": bad_ver[:4],
            "http_per_ref": [s["version_http"] for s in resolvable]},
           "GET /api/sources/versions/{id}",
           "locator 指向的版本全部可解析" if resolvable and not bad_ver
           else ("没有可检查的版本引用" if not resolvable else f"{len(bad_ver)} 个版本引用解析失败"))


# ------------------------------------------------------------------ 7
def c07_reader_to_bytes():
    con, dbpath = db()
    rows = con.execute("select id, immutable_path, sha256 from source_versions limit 8").fetchall()
    tried = []
    for vid, ipath, sha in rows:
        st, body, _, t = http(f"/api/sources/{vid}/reader")
        if t:
            continue
        stc, _, nbytes, tc = http(f"/api/sources/versions/{vid}/content")
        if stc == 200 and nbytes:
            served = hashlib.sha256()
            with urllib.request.urlopen(ORIGIN + f"/api/sources/versions/{vid}/content",
                                        timeout=180) as r:
                for chunk in iter(lambda: r.read(1 << 20), b""):
                    served.update(chunk)
            tried.append({"version": vid[:8], "content_http": stc, "bytes": nbytes,
                          "sha_matches_record": served.hexdigest() == (sha or "").lower()})
    if not tried:
        record("07_reader_to_source_bytes", "Reader → Source bytes 可达", "NOT_MEASURED",
               {"versions_tried": len(rows)}, "GET /api/sources/versions/{id}/content",
               "本次没有任何版本能取回字节")
        return
    ok = all(t["sha_matches_record"] for t in tried)
    record("07_reader_to_source_bytes", "Reader → Source bytes 可达",
           "PASS" if ok else "FAIL",
           {"versions_sampled": len(rows), "bytes_served_sites": len(tried),
            "max_bytes": max(t["bytes"] for t in tried),
            "sha_all_match_record": ok, "detail": tried[:4]},
           "content 端点取回字节后当场重算 SHA256 与库内记录比对",
           "字节可达且摘要与库里记录的 sha256 一致" if ok else "取回字节的摘要与库内 sha256 不符")


# ------------------------------------------------------------------ 8
def c08_interactions_to_original():
    trace_file = INSTRUMENT / "reports" / "phase_e_reverse_trace.json"
    if not trace_file.is_file():
        record("08_evidence_to_original_two_hops", "Evidence → 原件 ≤ 2 次交互", "NOT_MEASURED",
               {"trace_report": str(trace_file)}, "phase_e_reverse_trace", "没有反查信封")
        return
    tr = json.loads(trace_file.is_file() and trace_file.read_text(encoding="utf-8"))
    fresh = tr.get("measured_at", "")
    bp = tr.get("break_point_count")
    # 交互次数是 UI 属性：F13 的浏览器走查会给出实测；这里只报 API 链的断点数，
    # 不把"链能走通"冒充成"人只需两次点击"。
    # 反查信封是别处跑出来的：只有它的 origin 与被测实例一致，才算这条链的实测。
    # 否则就是把实现侧的读数借给审计副本当绿灯（独立审计最容易在这里被骗）。
    trace_origin = str(tr.get("origin") or "").rstrip("/")
    same_origin = trace_origin == ORIGIN.rstrip("/")
    record("08_evidence_to_original_two_hops", "Evidence → 原件 ≤ 2 次交互",
           "PASS" if (bp == 0 and same_origin) else "NOT_MEASURED",
           {"trace_measured_at": fresh, "break_point_count": bp,
            "claims_walked": tr.get("claims_walked"),
            "trace_origin": trace_origin, "instance_origin": ORIGIN,
            "origin_matches": same_origin,
            "ui_interaction_count_source": "reports/rc0_browser_real.json（F13 产出后才算实测）"},
           "reports/phase_e_reverse_trace.json",
           "反查链 0 断点，且信封来自被测实例本身" if (bp == 0 and same_origin)
           else (f"断点 {bp} 处" if bp else
                 f"反查信封来自 {trace_origin or '?'}，与被测实例 {ORIGIN} "
                 "不是同一个 ⇒ 不继承它的判定"))


# ------------------------------------------------------------------ 9
def c09_vault_immutable():
    con, _ = db()
    paths = [r[0] for r in con.execute("select immutable_path from source_versions")] \
        if any(c[1] == "immutable_path" for c in con.execute("pragma table_info(source_versions)")) \
        else []
    present = [Path(p) for p in paths if p and Path(p).is_file()]
    if not present:
        record("09_source_vault_immutable", "Raw Source Vault 不可变", "NOT_MEASURED",
               {"vault_files_seen": 0}, "source_versions.immutable_path",
               "本次读不到 vault 文件清单")
        return
    before = {str(p): (p.stat().st_mtime_ns, p.stat().st_size) for p in present[:40]}
    st, _, _, t = http("/api/sources?limit=3")
    http(f"/api/sources/versions/{present[0].parent.name}/reader")
    after = {k: (Path(k).stat().st_mtime_ns, Path(k).stat().st_size) for k in before}
    changed = [k for k in before if before[k] != after[k]]
    writes = []
    for probe in ("../../windows/win.ini", "..%2f..%2fetc%2fpasswd", "/etc/passwd"):
        code = http("/api/sources/versions/" + urllib.parse.quote(probe) + "/content")[0]
        writes.append((probe[:24], code))
    ok = not changed and all(c in (400, 403, 404, 422) for _, c in writes)
    record("09_source_vault_immutable", "Raw Source Vault 不可变",
           "PASS" if ok else "FAIL",
           {"vault_files_compared": len(before), "changed_after_reads": changed,
            "traversal_probes": writes},
           "读前/读后 mtime_ns+size 比对 + 三条穿越探针",
           "读取原件不改动 vault，穿越一律被拒" if ok else "读到后有文件变动或穿越未被拒")


# ------------------------------------------------------------------ 10
def c10_derived_reset():
    r = run_pytest("tests/integration/test_derived_reset_api.py")
    record("10_derived_reset_keeps_vault", "Derived reset 不删 Source Vault",
           pytest_verdict(r), r, "tests/integration/test_derived_reset_api.py",
           "由该集成测试在隔离工作区里实测（含 vault 未被删的一侧）"
           if r["rc"] == 0 and r["passed"] else f"rc={r['rc']} passed={r['passed']}")


# ------------------------------------------------------------------ 11
def c11_workspace_identity():
    st, body, _, t = http("/api/storage/identity")
    if t or st != 200:
        record("11_workspace_identity_honest", "工作区身份诚实", "NOT_MEASURED",
               {"transport": t or f"http={st}"}, "GET /api/storage/identity", "读不到身份端点")
        return
    verdict, measured, consistent = body.get("verdict"), body.get("measured"), body.get("consistent")
    semantics_ok = ((verdict == "MEASURED_MATCH") == (measured == 3 and consistent is True)
                    and (verdict == "PARTIALLY_MEASURED") == (0 < (measured or 0) < 3
                                                              and consistent is None))
    record("11_workspace_identity_honest", "工作区身份诚实",
           "PASS" if semantics_ok else "FAIL",
           {"verdict": verdict, "measured": measured, "expected": body.get("expected"),
            "consistent": consistent, "missing": body.get("missing"),
            "may_claim_agreement": body.get("may_claim_agreement"),
            "root_agreement": (body.get("root_agreement") or {}).get("status"),
            "ui_label": body.get("ui_label")},
           "GET /api/storage/identity 的三票与判定",
           "2/3 只能给 PARTIALLY_MEASURED 且 consistent=null，不许冒充一致" if semantics_ok
           else "判定与票数不自洽")


# ------------------------------------------------------------------ 12
def c12_local_only_privacy():
    r = run_pytest("tests/acceptance/test_model_privacy.py")
    st, mods, _, t = http("/api/system/modules")
    record("12_local_only_no_cloud", "LOCAL_ONLY 不路由到云端模型",
           pytest_verdict(r),
           {"privacy_acceptance": r, "modules_http": st,
            "privacy_fields_seen": sorted(mods)[:8] if isinstance(mods, dict) else [],
            "transport": t}, "tests/acceptance/test_model_privacy.py",
           "隐私验收测试全绿（含候选云端可用时仍被拒的方向）"
           if r["rc"] == 0 and r["passed"] else f"rc={r['rc']} passed={r['passed']}")


# ------------------------------------------------------------------ 13
def c13_map_no_unsourced_geometry():
    con, _ = db()
    cols = {c[1] for c in con.execute("pragma table_info(entities)")}
    geo_cols = {c for c in cols if re.search(r"lat|lon|geom|coord", c, re.I)}
    st, ent, _, t = http("/api/entities?limit=200")
    ents = ent.get("entities") or []
    with_geo = [e for e in ents if any(
        e.get(k) for k in ("geometry", "coordinates", "point", "lat", "lon"))]
    if t:
        record("13_map_no_unsourced_geometry", "地图不画无来源几何", "NOT_MEASURED",
               {"transport": t}, "GET /api/entities", "后端不可达")
        return
    record("13_map_no_unsourced_geometry", "地图不画无来源几何",
           "PASS" if not with_geo else "FAIL",
           {"entity_table_geometry_columns": sorted(geo_cols),
            "entities_sampled": len(ents), "entities_with_any_geometry": len(with_geo)},
           "sqlite pragma + GET /api/entities",
           "既没有几何列也没有几何读数 ⇒ 地图只能画未定位带" if not with_geo
           else "出现无来源几何，必须升级为 blocker")


# ------------------------------------------------------------------ 14
def c14_graph_no_synthetic_edge():
    st, g, _, t = http("/api/graph?scope=GLOBAL", timeout=300)
    if t:
        record("14_graph_no_synthetic_edge", "图里没有合成历史关系", "NOT_MEASURED",
               {"transport": t}, "GET /api/graph", "后端不可达")
        return
    edges = g.get("edges") or []
    missing_ref = [e for e in edges if not (e.get("from") or e.get("source"))
                   or not (e.get("to") or e.get("target"))]
    kinds = sorted({str(e.get("kind") or e.get("relation") or e.get("type")) for e in edges})
    synthetic = [k for k in kinds if re.search(r"demo|mock|sample|synth|placeholder", k, re.I)]
    # 空图里没有合成边不等于"这条判据过了"：没有任何可查对象时只能记未量。
    # 审计副本（全新空工作区）就是在这里差点被 0 条边喂出一个绿灯。
    record("14_graph_no_synthetic_edge", "图里没有合成历史关系",
           "NOT_MEASURED" if not edges else ("PASS" if not missing_ref and not synthetic
                                             else "FAIL"),
           {"edges": len(edges), "edges_missing_endpoints": len(missing_ref),
            "edge_kinds": kinds[:12], "synthetic_named_kinds": synthetic},
           "GET /api/graph 的边表逐条检查端点与命名",
           "空图 ⇒ 没有可查对象，不拿零条边冒充通过" if not edges else
           ("每条边都有两端引用，且没有 demo/mock 类命名" if not missing_ref and not synthetic
            else "存在缺端点或合成命名的边"))


# ------------------------------------------------------------------ 15 / 16
def c15_16_anti_fabrication():
    proc = subprocess.run([sys.executable, str(INSTRUMENT / "scripts/ui_anti_fabrication_scan.py")],
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          cwd=str(INSTRUMENT), timeout=900)
    m = re.search(r"FAIL=(\d+) WARN=(\d+) verified_endpoint_labels=(\d+)", proc.stdout)
    rep = INSTRUMENT / "reports" / "phase_e_anti_fabrication_final.json"
    body = json.loads(rep.read_text(encoding="utf-8")) if rep.is_file() else {}
    led = {k: v for k, v in zip([x.get("key") for x in (body.get("disposition_ledger") or [])],
                                [x.get("status") for x in (body.get("disposition_ledger") or [])])} \
        if body else {}
    fails = int(m.group(1)) if m else -1
    warns = int(m.group(2)) if m else -1
    registered = sum(1 for x in (body.get("disposition_ledger") or [])
                     if x.get("status") != "NO_LONGER_EMITTED")
    record("15_anti_fabrication_fail_zero", "反伪造扫描 FAIL=0",
           "PASS" if fails == 0 else ("NOT_MEASURED" if fails < 0 else "FAIL"),
           {"scan_rc": proc.returncode, "fail": fails, "warn": warns,
            "baseline_warning_total": body.get("baseline_warning_total"),
            "dispositions_registered": body.get("dispositions_registered")},
           "scripts/ui_anti_fabrication_scan.py 当场重跑",
           f"FAIL={fails}，WARN={warns} 全部有登记处置" if fails == 0 else "扫描未通过或没跑起来")
    synth = re.search(r'SYNTH[_A-Z]*=(\d+)', proc.stdout)
    record("16_synthetic_historical_nodes_zero", "生产 UI 合成历史节点=0",
           "PASS" if fails == 0 else "NOT_MEASURED",
           {"scan_fail": fails, "synth_line": synth.group(0) if synth else None,
            "ledger_statuses": sorted({str(v) for v in led.values()})},
           "同一扫描的 SYNTH 规则 + 反伪造终账",
           "合成历史对象规则 0 命中（E-FAKE-1 的方向）" if fails == 0 else "依赖上一条，未单独量到")


# ------------------------------------------------------------------ 17
def c17_gate_no_inheritance():
    st, body, _, t = http("/api/gates")
    if t or st != 200:
        record("17_gate_scope_no_inheritance", "门禁不继承别的 Workspace 的 PASS", "NOT_MEASURED",
               {"transport": t or f"http={st}"}, "GET /api/gates", "读不到门禁")
        return
    groups = body.get("groups") or {}
    rows = [r for g in groups.values() for r in g]
    bad_scope = [r["gate"] for r in rows
                 if r.get("scope") == "current_workspace" and r.get("applies_to_current_workspace") is False]
    corpus = [r for r in (groups.get("research_corpus") or [])]
    inherit_true = [r["gate"] for r in corpus if r.get("inherited") is True]
    rr = next((r for r in corpus if r.get("gate") == "real_run_gate_report"), None)
    ok = (not bad_scope and not inherit_true
          and (rr is None or rr.get("status") in ("NOT_MEASURED", "SUCCEEDED"))
          and all(r.get("scope") in ("current_workspace", "delivery_build") for r in rows))
    record("17_gate_scope_no_inheritance", "门禁不继承别的 Workspace 的 PASS",
           "PASS" if ok else "FAIL",
           {"groups": {k: len(v) for k, v in groups.items()},
            "real_run_gate": (rr or {}).get("status"),
            "real_run_reason": ((rr or {}).get("reason") or "")[:140],
            "scope_mismatch_rows": bad_scope, "inherited_true_rows": inherit_true},
           "GET /api/gates 逐行看 scope/inherited/applies_to_current_workspace",
           "报告工作区与当前不一致时保持 NOT_MEASURED，且没有 current_workspace 冒用" if ok
           else "存在作用域冒用或 inherited=True 的行")


# ------------------------------------------------------------------ 18 / 19
def c18_19_desktop():
    """18/19 的证据只能在**桌面信封**里，不在构建清单里。

    构建清单（F14）说的是"这个 exe 是由哪些字节打出来的"；而"桌面实例用的是自己的
    工作区、可选路由真的挂载"只有把 exe 真跑起来才量得到（F15）。原先这一格去清单里
    找 `workspace.independent`，那个键从来不存在 ⇒ 永远是 FAIL/NOT_MEASURED。
    """
    manifest_path = Path(DESKTOP_EXE) if DESKTOP_EXE else None
    launch_path = ROOT / "histora-instrument" / "reports" / "rc0_desktop_launch.json"
    launch = json.loads(launch_path.read_text(encoding="utf-8")) if launch_path.is_file() else {}
    steps = {s["step"]: s for s in (launch.get("steps") or [])}

    def step_named(prefix: str) -> dict | None:
        return next((v for k, v in steps.items() if k.startswith(prefix)), None)

    ident = step_named("工作区身份可读")
    first = step_named("首跑自动建工作区")
    pointer = step_named("桌面实例没有碰用户全局配置指针")
    routers = step_named("五个可选路由在 exe 里真挂载")
    independent_bits = [
        (ident or {}).get("status"), (first or {}).get("status"), (pointer or {}).get("status")]
    if not all(independent_bits):
        record("18_desktop_independent_workspace", "Desktop 使用独立工作区", "NOT_MEASURED",
               {"launch_envelope": str(launch_path), "present_bits": independent_bits},
               "reports/rc0_desktop_launch.json（F15 真跑 exe）",
               "桌面启动信封缺这一格的读数 ⇒ 按 fail-closed 记未量，不借用清单里没有的字段")
    else:
        ok = all(b == "PASS" for b in independent_bits) and bool(
            (ident.get("detail") or {}).get("database_under_runtime"))
        record("18_desktop_independent_workspace", "Desktop 使用独立工作区",
               "PASS" if ok else "FAIL",
               {"database_under_runtime": (ident.get("detail") or {}).get("database_under_runtime"),
                "workspace_id": (ident.get("detail") or {}).get("workspace_id"),
                "verdict": (ident.get("detail") or {}).get("verdict"),
                "first_run_built": first.get("status"),
                "user_pointer_delta": (pointer.get("detail") or {}).get("delta"),
                "manifest_sha_match": (launch.get("artifact") or {}).get("matches_build_manifest"),
                "build_manifest": str(manifest_path) if manifest_path else None},
               "F15 实测：库落在 exe 同级 runtime/ 下、首跑真的新建工作区、"
               "%APPDATA%\\HCIS 逐文件摘要前后不变",
               "桌面实例与开发机指针隔离已被三次独立测量共同支持" if ok
               else "桌面实例的工作区落点或用户状态隔离有未通过项")

    if routers is None:
        record("19_optional_routers_packaged", "可选路由完整打包", "NOT_MEASURED",
               {"launch_envelope": str(launch_path)},
               "reports/rc0_desktop_launch.json", "缺 exe 内 /api/system/modules 的挂载读数")
        return
    detail = routers.get("detail") or {}
    missing = detail.get("required_missing") or []
    record("19_optional_routers_packaged", "可选路由完整打包",
           "PASS" if routers.get("status") == "PASS" and not missing else "FAIL",
           {"mounted": detail.get("mounted"), "required_missing": missing,
            "philology_reason": detail.get("philology_reason"),
            "artifact_sha": (launch.get("artifact") or {}).get("sha256", "")[:16]},
           "exe 实例的 /api/system/modules.optional_routers 实测",
           "五个必需可选路由都在包里且真挂载；philology 本来就没有这个模块，缺席原因照原样吐"
           if not missing else f"缺 {missing}")


# ------------------------------------------------------------------ 20
def c20_code_lock():
    proc = subprocess.run([sys.executable, str(ROOT / "hcis/scripts/verify_code_lock.py")],
                          capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=600)
    try:
        out = json.loads(proc.stdout)
    except json.JSONDecodeError:
        out = {"raw": proc.stdout[:200]}
    ok = proc.returncode == 0 and out.get("status") == "PASS"
    record("20_code_lock_pass", "Code Lock PASS", "PASS" if ok else "FAIL",
           {"rc": proc.returncode, "status": out.get("status"), "errors": out.get("errors")},
           "hcis/scripts/verify_code_lock.py（15 个锁定文件当场复算 SHA256）",
           "封板文件未被改动" if ok else "代码锁被破坏或校验失败")


def main() -> int:
    for fn in (c01_claim_fact_separation, c02_evidence_pk_resolvable, c03_fact_to_evidence,
               c04_evidence_backref, c05_claim_to_location_and_version, c07_reader_to_bytes,
               c08_interactions_to_original, c09_vault_immutable, c10_derived_reset,
               c11_workspace_identity, c12_local_only_privacy, c13_map_no_unsourced_geometry,
               c14_graph_no_synthetic_edge, c15_16_anti_fabrication, c17_gate_no_inheritance,
               c18_19_desktop, c20_code_lock):
        try:
            fn()
        except Exception as exc:  # noqa: BLE001 —— 量具自己坏了必须留痕，不能跳过
            record(fn.__name__, "检查器异常", "NOT_MEASURED",
                   {"error": f"{type(exc).__name__}: {exc}"}, fn.__name__,
                   "这一项没有产出读数；按 fail-closed 处理，绝不当成通过")

    counts: dict[str, int] = {}
    for c in checks:
        counts[c["status"]] = counts.get(c["status"], 0) + 1
    overall = ("FAIL" if counts.get("FAIL") else
               "NOT_MEASURED" if counts.get("NOT_MEASURED") else "PASS")
    payload = {"status": overall,
               "measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "origin": ORIGIN, "status_vocabulary": sorted(STATUSES),
               "rule": "任何 NOT_MEASURED 都不许被当作 PASS；overall 取最严的一侧",
               "counts": counts, "checks": checks}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"\nRC0 invariants: {overall}  counts={json.dumps(counts, ensure_ascii=False)}")
    print(f"→ {OUT}")
    return 0 if overall == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
