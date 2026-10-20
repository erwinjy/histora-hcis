"""Phase E §3 前置：抓真实后端的响应形状，作为 API 客户端与逐键契约测试的事实来源。

只读 GET（/api/golden/cases 有 seed 副作用，单独标注后跳过写入风险）。
输出 reports/phase_e_endpoint_shapes.json。
"""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8765"
ROOT = Path(__file__).resolve().parents[1]

ENDPOINTS = [
    "/health", "/api/storage/status", "/api/system/modules",
    "/api/research/questions", "/api/research/runs", "/api/gaps?status=OPEN",
    "/api/coverage?scope_key=GLOBAL", "/api/coverage/certainty",
    "/api/graph", "/api/timeline?limit=5", "/api/search?q=%E9%99%BD&limit=3",
    "/api/sources?limit=3", "/api/entities?limit=3", "/api/claims?limit=3",
    "/api/fact_candidates?limit=3", "/api/events?limit=3", "/api/conflicts",
    "/api/variants", "/api/independence/clusters", "/api/audit?limit=3",
    "/api/adjudications", "/api/derived/status", "/api/jobs?limit=3",
    "/api/acquisition/providers", "/api/acquisition/candidates?limit=3",
    "/api/acquisition/gaps?limit=3", "/api/external/candidates?kind=PLACE&limit=3",
    "/model-control/routing", "/model-control/summary", "/model-control/budget",
    "/models/providers", "/models/profiles", "/models/secrets/status",
]


def shape(value, depth=0):
    if isinstance(value, dict):
        if depth >= 2:
            return {"_keys": sorted(value.keys())}
        return {k: shape(v, depth + 1) for k, v in sorted(value.items())}
    if isinstance(value, list):
        return {"_len": len(value), "_first": shape(value[0], depth + 1) if value else None}
    if isinstance(value, str):
        return value if len(value) <= 60 else value[:57] + "..."
    return value


out = {}
for path in ENDPOINTS:
    url = BASE + path
    try:
        with urllib.request.urlopen(url, timeout=25) as resp:
            code, body = resp.status, resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        code, body = exc.code, exc.read().decode("utf-8", "replace")
    except Exception as exc:  # noqa: BLE001
        out[path] = {"error": f"{type(exc).__name__}: {exc}"}
        continue
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        out[path] = {"status": code, "non_json": body[:120]}
        continue
    entry = {"status": code}
    if isinstance(data, dict):
        entry["top_keys"] = sorted(data.keys())
        for k, v in data.items():
            if isinstance(v, list):
                entry.setdefault("list_keys", {})[k] = {"len": len(v),
                                                        "item_keys": sorted(v[0].keys()) if v and isinstance(v[0], dict) else []}
        entry["shape"] = shape(data)
    out[path] = entry

# 研究问题详情：真实 id 逐个试（这是 GAP-E1 的实测点）
qs = out.get("/api/research/questions", {}).get("shape", {}).get("questions") or {}
ids = [q.get("id") for q in (qs.get("_first") and [qs["_first"]] or []) if isinstance(q, dict)]
real_ids = []
try:
    with urllib.request.urlopen(BASE + "/api/research/questions", timeout=25) as resp:
        real_ids = [q["id"] for q in json.loads(resp.read().decode())["questions"]]
except Exception:  # noqa: BLE001
    real_ids = []
for rid in real_ids[:3]:
    try:
        with urllib.request.urlopen(BASE + f"/api/research/questions/{rid}", timeout=30) as resp:
            data = json.loads(resp.read().decode())
        out[f"/api/research/questions/{rid}"] = {"status": 200, "top_keys": sorted(data),
                                                 "coverage_summary": data.get("coverage_summary"),
                                                 "hypotheses_len": len(data.get("hypotheses") or []),
                                                 "open_gaps": data.get("open_gaps")}
    except urllib.error.HTTPError as exc:
        out[f"/api/research/questions/{rid}"] = {"status": exc.code,
                                                 "body": exc.read().decode("utf-8", "replace")[:300]}

# 作用域图：GAP-E2 的实测点
for rid in real_ids[:2]:
    for hops in (1, 2):
        try:
            with urllib.request.urlopen(BASE + f"/api/graph?research_question_id={rid}&hops={hops}", timeout=40) as resp:
                d = json.loads(resp.read().decode())
            out[f"/api/graph?rq={rid}&hops={hops}"] = {
                "status": 200, "node_count": d.get("node_count"), "edge_count": d.get("edge_count"),
                "seed_count": d.get("seed_count"), "seeds_in_projection": d.get("seeds_in_projection"),
                "unresolved_refs_len": len(d.get("unresolved_refs") or []), "reason": d.get("reason"),
                "kinds": sorted({n.get("kind") for n in (d.get("nodes") or [])})[:12]}
        except urllib.error.HTTPError as exc:
            out[f"/api/graph?rq={rid}&hops={hops}"] = {"status": exc.code}

target = ROOT / "reports" / "phase_e_endpoint_shapes.json"
target.parent.mkdir(exist_ok=True)
target.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
bad = {k: v.get("status") for k, v in out.items() if v.get("status") not in (200, None)}
print("endpoints probed:", len(out), "| non-200:", json.dumps(bad, ensure_ascii=False))
print("research question ids:", real_ids[:5])
print("written:", target)
