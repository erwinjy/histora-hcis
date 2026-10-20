"""Phase E §26 — 逐键 API 契约检查（对真实后端跑，不用 fixture）。

目的：抓"fixture 形状能渲染、真实 API 形状崩"这一类缺陷。
每个端点声明**必需键**与**允许缺失的键**；缺必需键 = FAIL，
出现未声明的新键 = WARN（提示形状漂移，不静默放过）。
结果写 reports/phase_e_contract_tests.json；有任何 FAIL 则退出码 1。
"""
from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

BASE = os.environ.get("HCIS_URL", "http://127.0.0.1:8765")
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

ROOT = Path(__file__).resolve().parents[1]

# (path, query, 顶层必需键, 列表字段→每项必需键, 允许缺失的每项键)
CASES: list[tuple[str, dict, list[str], dict[str, list[str]], list[str]]] = [
    ("/api/storage/status", {}, ["state", "workspace_id", "components", "problems"], {}, []),
    ("/api/research/questions", {}, ["questions"],
     {"questions": ["id", "question", "status", "scope"]}, []),
    ("/api/claims", {"limit": 3}, ["claims", "banner"],
     {"claims": ["claim_id", "id", "epistemic_status", "confidence", "text",
                 "location_id", "source_version_id", "locator_label", "evidence"]},
     ["source_title", "layer_id"]),
    ("/api/fact_candidates", {"limit": 3}, ["facts"],
     {"facts": ["id", "status", "confidence", "raw_source_count",
                "independent_cluster_count", "hearsay_only"]}, ["method_version"]),
    ("/api/entities", {"limit": 3}, ["entities", "total"],
     {"entities": ["entity_id", "id", "type", "entity_type", "label", "canonical_label",
                   "mentions", "source_count_raw", "source_count_independent", "claims"]},
     ["canonical_entity_id", "confidence"]),
    ("/api/events", {"limit": 3}, ["events"],
     {"events": ["event_id", "id", "label", "event_type", "time_start", "time_end",
                 "places", "participants", "status"]}, ["confidence"]),
    ("/api/timeline", {"limit": 5}, ["events", "total", "unresolved_dropped", "display_rule"],
     {"events": ["item_id", "kind", "label", "ref_id", "time_status", "year",
                 "place", "places", "location_id", "claim_count"]},
     # evidence 只在能解析时才加键 —— 必须允许缺失，且 UI 不得假设它在
     ["evidence", "version_id", "rule_version", "confidence", "normalized_start", "normalized_end"]),
    ("/api/coverage", {"scope_key": "GLOBAL"}, ["cells", "total", "rule", "matched", "scope_key",
                    "known_scopes", "fallback_applied", "note"],
     {"cells": ["id", "dimensions", "source_count_raw", "source_count_independent",
                "claim_count", "observation_count", "coverage_level"]}, []),
    ("/api/gaps", {"status": "OPEN"}, ["gaps"],
     {"gaps": ["id", "gap_type", "description", "severity", "status"]},
     ["dimension", "created_by", "acquisition_query_id"]),
    ("/api/conflicts", {}, ["conflicts"],
     {"conflicts": ["id", "topic", "status", "member_count"]}, []),
    ("/api/variants", {}, ["groups"],
     {"groups": ["id", "locus", "status", "confidence", "detection_method", "readings"]}, []),
    ("/api/independence/clusters", {}, ["clusters", "note"],
     {"clusters": ["id", "scope", "representative", "members"]}, ["confidence"]),
    ("/api/sources", {"limit": 3}, ["sources", "count"],
     {"sources": ["source_id", "source_version_id", "filename", "sha256", "privacy_class",
                  "counts", "authenticity_status", "independence_status"]},
     ["title", "edition", "license", "created_at", "source_type", "language"]),
    ("/api/jobs", {"limit": 3}, ["jobs"],
     {"jobs": ["job_id", "kind", "status", "stage", "stages", "progress",
               "started_at", "finished_at"]},
     ["source_version_id", "error", "blocking_reason", "progress_basis"]),
    ("/api/audit", {"limit": 3}, ["events"],
     {"events": ["entry_id", "at", "actor", "action", "object_ref",
                 "evidence_refs", "evidence_ref_ids"]}, ["object_label", "before", "after", "reason"]),
    ("/api/adjudications", {}, ["adjudications"], {}, []),
    ("/api/derived/status", {}, ["stale", "artifacts", "derived_states", "edges", "layers"],
     {"layers": ["kind", "record_count", "stale", "stale_basis"]}, ["built_at", "upstream_version"]),
    ("/api/research/runs", {}, ["runs"],
     {"runs": ["id", "query", "question_id", "evidence_set_hash", "routing_policy_version",
               "created_at"]}, []),
    ("/api/golden/runs", {}, ["runs"],
     {"runs": ["id", "component", "pass_rate", "decision", "failed", "passed", "hallucinated"]},
     ["from", "to", "run_at"]),
    ("/api/acquisition/providers", {}, ["registry_version", "provider_count", "providers",
                                        "blocked_external", "discovery_only_default"],
     {"providers": ["id", "health"]}, ["measured", "institution", "jurisdiction", "rights_policy"]),
    ("/api/acquisition/candidates", {"limit": 3}, ["count", "candidates"], {}, []),
    ("/api/acquisition/gaps", {"limit": 3}, ["count", "gaps"], {}, []),
    ("/api/external/candidates", {"kind": "PLACE", "limit": 3}, ["count", "items", "epistemic_status"],
     {"items": ["external_candidate_id", "provider_id", "kind", "label", "payload"]},
     ["license", "retrieved_at", "hcis_ref", "match_confidence", "provenance"]),
    ("/model-control/routing", {}, ["policies", "task_classes", "modes"],
     {"policies": ["task_class", "mode", "policy_id", "privacy_requirement",
                   "primary_model_profile_id", "fallback_model_profile_ids"]}, ["seeded_default", "notes"]),
    ("/model-control/summary", {}, ["providers", "models", "local_models", "task_classes"], {}, []),
    ("/model-control/budget", {}, ["policies", "spend"], {}, []),
    ("/models/providers", {}, ["providers"], {}, []),
    ("/models/profiles", {}, ["models"], {}, []),
    ("/models/secrets/status", {}, ["backend", "persistent", "providers_with_secrets", "refs"], {}, []),
    ("/api/system/modules", {}, [], {}, []),
]

results: list[dict[str, Any]] = []
fail = 0
warn = 0


def gap_e8_and_cell_evidence(results) -> None:
    """GAP-E8（未知 scope 不许回落全库）+ §7（一格要能落到真实证据行）。"""
    st, body = fetch_status("/api/coverage", {"scope_key": "__no_such_scope__"})
    check("GAP-E8 unknown scope returns zero, not everything",
          st == 200 and body.get("total") == 0 and body.get("fallback_applied") is False,
          f"total={body.get('total')} fallback={body.get('fallback_applied')} "
          f"known={body.get('known_scopes')}")
    st2, all_g = fetch_status("/api/coverage", {"scope_key": "GLOBAL"})
    cells = all_g.get("cells") or []
    check("GAP-E8 known scope still returns its cells", st2 == 200 and bool(cells),
          f"GLOBAL cells={len(cells)}")
    if not cells:
        return
    cell = cells[0]
    st3, ev = fetch_status(f"/api/coverage/{cell['id']}/evidence", {})
    if st3 != 200:
        check("§7 cell→evidence outlet", False, f"HTTP {st3}")
        return
    counts = ev.get("counts") or {}
    cons = ev.get("consistency") or {}
    check("§7 members match the stored cell",
          counts.get("claims") == cell.get("claim_count")
          and counts.get("observations") == cell.get("observation_count")
          and cons.get("in_sync") is True,
          f"claims={counts.get('claims')}/{cell.get('claim_count')} "
          f"obs={counts.get('observations')}/{cell.get('observation_count')} drift={cons.get('drift')}")
    check("§7 why explains the level",
          (ev.get("why") or {}).get("level") == cell.get("coverage_level")
          and bool((ev.get("why") or {}).get("thresholds")),
          f"why={json.dumps(ev.get('why'), ensure_ascii=False)[:120]}")
    bad = []
    for row in (ev.get("evidence") or [])[:5]:
        st4, _d = fetch_status(f"/api/evidence/{row['evidence_id']}", {})
        if st4 != 200:
            bad.append((row["evidence_id"], st4))
    check("§7 every evidence id dereferences", not bad, json.dumps(bad)[:160])
    bad_src = []
    for row in (ev.get("sources") or [])[:3]:
        st5, _s = fetch_status(f"/api/sources/versions/{row['source_version_id']}", {})
        if st5 != 200:
            bad_src.append((row["source_version_id"], st5))
    check("§7 every source version dereferences", not bad_src, json.dumps(bad_src)[:160])


def check(name: str, ok: bool, detail: str = "") -> None:
    global fail
    results.append({"case": name, "ok": bool(ok), "detail": detail})
    if not ok:
        fail += 1


def fetch(path: str, query: dict) -> tuple[int, Any]:
    url = BASE + path
    if query:
        url += "?" + "&".join(f"{k}={urllib.parse.quote(str(v))}" for k, v in query.items())
    with urllib.request.urlopen(url, timeout=60) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def fetch_status(path: str, query: dict) -> tuple[int | None, Any]:
    """Like fetch, but a 4xx/5xx is a measured status code rather than an exception."""
    try:
        return fetch(path, query)
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, json.loads(exc.read().decode("utf-8"))
        except Exception:  # noqa: BLE001
            return exc.code, None


for path, query, top, lists, optional in CASES:
    label = path + (f"?{query}" if query else "")
    try:
        status, data = fetch(path, query)
    except urllib.error.HTTPError as exc:
        check(label, False, f"HTTP {exc.code}: {exc.read().decode('utf-8','replace')[:160]}")
        continue
    except Exception as exc:  # noqa: BLE001
        check(label, False, f"{type(exc).__name__}: {exc}")
        continue
    if status != 200:
        check(label, False, f"HTTP {status}")
        continue
    if not isinstance(data, dict):
        check(label, False, f"顶层不是对象而是 {type(data).__name__}")
        continue
    missing = [k for k in top if k not in data]
    check(label + " top-keys", not missing, f"缺键 {missing}；实到 {sorted(data)[:12]}")
    seen = set(data)
    extra = sorted(set(top) ^ seen) if top else []
    if extra and top:
        warn += 1
        results.append({"case": label + " extra-keys", "ok": True, "warn": True,
                        "detail": f"未声明的键 {extra}"})
    for key, required in lists.items():
        rows = data.get(key)
        if not isinstance(rows, list):
            check(f"{label} {key}[]", False, f"{key} 不是列表：{type(rows).__name__}")
            continue
        if not rows:
            results.append({"case": f"{label} {key}[]", "ok": True,
                            "detail": "空列表：仅检查形状，不检查内容"})
            continue
        bad = [k for k in required if k not in rows[0]]
        check(f"{label} {key}[] item-keys", not bad,
              f"首行缺键 {bad}；实到 {sorted(rows[0])[:14]}")

# ---- 语义级断言（不只是"键在不在"） ------------------------------------

# 1) 图节点必须带可判定类别（G-G1 修复面）
try:
    _, g = fetch("/api/graph", {})
    kinds = {n.get("kind") for n in g.get("nodes", [])}
    check("graph node kinds are real", "UNKNOWN" not in kinds or not g.get("nodes"),
          f"kinds={sorted(str(k) for k in kinds)[:12]}")
    check("graph is non-empty on real workspace", g.get("node_count", 0) > 0,
          f"node_count={g.get('node_count')}")
except Exception as exc:  # noqa: BLE001
    check("graph", False, str(exc))

# 1b) 每个节点还要带"知识路由认识的裸行 id"，否则球上点开就是 404
DEREF = {"FACT_CANDIDATE": "/api/fact_candidates/", "CLAIM": "/api/claims/",
         "EVIDENCE": "/api/evidence/"}
try:
    _, g = fetch("/api/graph", {})
    missing = [n.get("node_id") for n in g.get("nodes", []) if "ref_id" not in (n or {})]
    check("graph nodes expose ref_id", not missing, f"缺 ref_id 的节点={missing[:3]}")
    dereferenced = 0
    failures: list[str] = []
    for node in g.get("nodes", []):
        prefix = DEREF.get(node.get("kind"))
        if not prefix:
            continue
        status, _ = fetch_status(f"{prefix}{node.get('ref_id')}", {})
        if status == 200:
            dereferenced += 1
        else:
            failures.append(f"{node.get('kind')}:{node.get('ref_id')}->{status}")
        if dereferenced + len(failures) >= 12:
            break
    check("graph ref_id resolves against knowledge routes", dereferenced > 0 and not failures,
          f"解析成功={dereferenced} 失败={failures[:5]}")
except Exception as exc:  # noqa: BLE001
    check("graph ref_id dereferenceable", False, str(exc))

# 1c) Evidence 详情端点（Phase E 补的 Level B 只读路径）
try:
    _, g = fetch("/api/graph", {})
    evidence_ids = [n.get("ref_id") for n in g.get("nodes", []) if n.get("kind") == "EVIDENCE"]
    if not evidence_ids:
        _, facts = fetch("/api/fact_candidates", {"limit": 5})
        for fact in facts.get("facts", []):
            _, detail = fetch(f"/api/fact_candidates/{fact['id']}", {})
            evidence_ids += [r["evidence_id"] for r in (detail.get("supporting_evidence") or [])
                             if r.get("evidence_id")]
    checked = 0
    problems: list[str] = []
    required = {"id", "evidence_type", "confidence", "claim_id", "observation_id",
                "fact_candidate_id", "source_relation_id", "created_at"}
    for evidence_id in evidence_ids[:8]:
        status, d = fetch_status(f"/api/evidence/{evidence_id}", {})
        if status != 200:
            problems.append(f"{evidence_id}->{status}")
            continue
        if not required.issubset(set(d.get("evidence") or {})):
            problems.append(f"{evidence_id} 缺键 {sorted(required - set(d.get('evidence') or {}))}")
            continue
        origin = d.get("origin") or {}
        source = d.get("source")
        if origin.get("source_location_id"):
            # 有位置就必须给得出位置标签与版本，否则 Evidence→原文这一跳仍然断
            if not (source or {}).get("locator_label") or not (source or {}).get("version_id"):
                problems.append(f"{evidence_id} 有 location 但 source 不完整")
            elif not (source or {}).get("original_text"):
                problems.append(f"{evidence_id} 原文为空（该位置没有 segment/layer 文本）")
        elif not origin.get("unresolved_reason"):
            problems.append(f"{evidence_id} 解析不到位置却没有声明原因")
        checked += 1
    check("GET /api/evidence/{id} serves real rows", checked > 0 and not problems,
          f"检查={checked} 问题={problems[:6]}" if problems else f"检查={checked}")
    status, _ = fetch_status("/api/evidence/no-such-evidence-id", {})
    check("GET /api/evidence/{id} 404s honestly", status == 404, f"status={status}")
except Exception as exc:  # noqa: BLE001
    check("evidence detail", False, str(exc))

# 1d) 读侧发出的每一个 evidence_id 都必须是真行（或显式 null）——UI 的 Inspector 深链靠它
try:
    collected: list[tuple[str, str | None]] = []

    def harvest(where: str, node) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "evidence_id":
                    collected.append((where, value))
                else:
                    harvest(where, value)
        elif isinstance(node, list):
            for item in node:
                harvest(where, item)

    for path, query in (("/api/claims", {"limit": 8}), ("/api/fact_candidates", {"limit": 8})):
        status, payload = fetch(path, query)
        harvest(path, payload)
    _, one_fact = fetch("/api/fact_candidates", {"limit": 1})
    if one_fact.get("facts"):
        _, detail = fetch(f"/api/fact_candidates/{one_fact['facts'][0]['id']}", {})
        harvest("/api/fact_candidates/{id}", detail)
    _, entities = fetch("/api/entities", {"limit": 3})
    for row in entities.get("entities", [])[:2]:
        _, ed = fetch(f"/api/entities/{row['id']}", {})
        harvest("/api/entities/{id}", ed)

    synthetic = [(w, v) for w, v in collected if isinstance(v, str) and ":" in v]
    checked = 0
    dead: list[str] = []
    for where, value in collected:
        if not isinstance(value, str) or not value:
            continue
        checked += 1
        status, _ = fetch_status(f"/api/evidence/{value}", {})
        if status != 200:
            dead.append(f"{where}={value}->{status}")
    check("read-side evidence ids are real rows", bool(collected) and not synthetic and not dead,
          f"采样={len(collected)} 可解析={checked} 编造前缀={synthetic[:3]} 死链={dead[:4]}"
          if (synthetic or dead) else f"采样={len(collected)}，全部可解析或显式为 null")
except Exception as exc:  # noqa: BLE001
    check("read-side evidence ids", False, str(exc))

# 2) 研究问题详情不得 500（GAP-E1 修复面，真实数据）
try:
    _, qs = fetch("/api/research/questions", {})
    ids = [q["id"] for q in qs.get("questions", [])]
    if not ids:
        results.append({"case": "GAP-E1 question detail", "ok": True,
                        "detail": "NOT_EXERCISED：本工作区没有研究问题，无法证明修复"})
    for rid in ids[:3]:
        _, d = fetch(f"/api/research/questions/{rid}", {})
        cs = d.get("coverage_summary")
        check(f"GAP-E1 question detail {rid[:8]}", isinstance(cs, dict),
              f"coverage_summary={type(cs).__name__}; hypotheses={len(d.get('hypotheses') or [])}")
        # 计数一致性：coverage_summary 目前统计的是**全库 cell**，不是该问题作用域内的
        # cell（GAP-E24）。所以只能与全量分布比，不能与某个 scope_key 的子集比。
        # coverage_summary 统计的是**所有 scope** 的 cell（GAP-E24），所以对照值
        # 必须是各已知 scope 之和 —— 拿 GLOBAL 一档比会假红/假绿两头的错。
        _, known = fetch("/api/coverage", {"scope_key": "GLOBAL"})
        scopes = known.get("known_scopes") or ["GLOBAL"]
        cov = {"total": 0, "cells": []}
        for sc in scopes:
            _, part = fetch("/api/coverage", {"scope_key": sc})
            cov["total"] += part.get("total", 0)
            cov["cells"] += part.get("cells", [])
        total_cells = cov.get("total", 0)
        levels: dict[str, int] = {}
        for cell in cov.get("cells", []):
            levels[cell["coverage_level"]] = levels.get(cell["coverage_level"], 0) + 1
        check(f"GAP-E1 counts consistent {rid[:8]}",
              bool(cs) and sum(cs.values()) == total_cells,
              f"summary 合计={sum(cs.values())} 全库 cell={total_cells} 分布={cs}")
        scope_place = (d.get("scope_json") or {}).get("place")
        if scope_place and any(v != total_cells for v in cs.values()):
            results.append({"case": f"GAP-E24 scope not applied {rid[:8]}", "ok": True, "warn": True,
                            "detail": f"coverage_summary 未按问题作用域({scope_place})过滤，统计的是全库"})
except urllib.error.HTTPError as exc:
    check("GAP-E1 question detail", False, f"HTTP {exc.code}")
except Exception as exc:  # noqa: BLE001
    check("GAP-E1 question detail", False, f"{type(exc).__name__}: {exc}")

gap_e8_and_cell_evidence(results)

# 3) 作用域图必须是真过滤（GAP-E2）
try:
    _, un = fetch("/api/graph", {})
    if ids:
        _, sc = fetch(f"/api/graph", {"research_question_id": ids[0], "hops": 1})
        check("GAP-E2 scope really filters",
              sc.get("scope_applied") is True and sc.get("node_count", 0) < un.get("node_count", 0),
              f"scoped={sc.get('node_count')} unscoped={un.get('node_count')} "
              f"seeds={sc.get('seeds_in_projection')}/{sc.get('seed_count')} "
              f"unresolved={len(sc.get('unresolved_refs') or [])}")
        check("GAP-E2 no dangling edges",
              all(e["source"] in {n["node_id"] for n in sc["nodes"]} and
                  e["target"] in {n["node_id"] for n in sc["nodes"]} for e in sc.get("edges", [])),
              f"edges={sc.get('edge_count')}")
    else:
        results.append({"case": "GAP-E2", "ok": True, "detail": "NOT_EXERCISED：无研究问题"})
except Exception as exc:  # noqa: BLE001
    check("GAP-E2", False, str(exc))

# 4) 主链可达性：FactCandidate → Evidence → Claim → SourceLocation → Reader（§8/§9）
try:
    _, facts = fetch("/api/fact_candidates", {"limit": 5})
    chain = {"attempted": 0, "full_chain": 0, "sampled": 0, "broken_at": {}}
    for f in facts.get("facts", [])[:40]:
        chain["sampled"] += 1
        _, d = fetch(f"/api/fact_candidates/{f['id']}", {})
        ev = [e for e in (d.get("supporting_evidence") or []) if e]
        if not ev:
            chain["broken_at"]["no_evidence"] = chain["broken_at"].get("no_evidence", 0) + 1
            continue
        v = ev[0].get("version_id")
        if not v:
            chain["broken_at"]["no_version_id"] = chain["broken_at"].get("no_version_id", 0) + 1
            continue
        _, reader = fetch(f"/api/sources/{v}/reader", {"page": 1})
        if "version" not in reader or "locations" not in reader:
            chain["broken_at"]["reader_shape"] = chain["broken_at"].get("reader_shape", 0) + 1
            continue
        chain["attempted"] += 1
        chain["full_chain"] += 1
    # 0 条链接是**数据状态**，不是代码缺陷：必须报成 BLOCKED，不能因为"没样本"就算通过
    check("§8 chain fact→evidence→reader", chain["attempted"] > 0,
          f"抽样 {chain['sampled']} 个 FactCandidate，走通 {chain['full_chain']}；"
          f"断点分布 {chain['broken_at']} —— 若 no_evidence 占满，则该工作区缺 fact↔evidence 链接（数据状态）")
except Exception as exc:  # noqa: BLE001
    check("§8 chain", False, str(exc))

out = ROOT / "reports" / "phase_e_contract_tests.json"
out.parent.mkdir(exist_ok=True)
out.write_text(json.dumps({"base": BASE, "failures": fail, "warnings": warn,
                           "total_cases": len(results), "results": results},
                          ensure_ascii=False, indent=1), encoding="utf-8")
for r in results:
    if not r["ok"] or r.get("warn"):
        print(("FAIL " if not r["ok"] else "WARN ") + r["case"] + " :: " + r.get("detail", ""))
print(f"contract cases={len(results)} failures={fail} warnings={warn} → {out}")
sys.exit(1 if fail else 0)
