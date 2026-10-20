"""Build the real-data payload the five visual directions render from.

Every value written here is read from the live backend; nothing is invented.
Anything the backend does not provide is recorded as null and must render as
an explicit refusal state in the mockups.
"""
from __future__ import annotations

import json
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8765"
OUT = Path(__file__).resolve().parents[1] / "mockups"
OUT.mkdir(parents=True, exist_ok=True)
CAP = Path(__file__).resolve().parent / "api-capture"


def get(path):
    with urllib.request.urlopen(BASE + path, timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))


def cap(name):
    return json.loads((CAP / name).read_text(encoding="utf-8"))["body"]


def has_cjk(s):
    return any("一" <= c <= "鿿" for c in (s or ""))


d = {}

# ---- system truth (never decorative) ---------------------------------------
d["health"] = get("/health")
d["modules"] = get("/api/system/modules")
d["storage"] = get("/api/storage/status")
g = get("/api/graph?scope=GLOBAL")
d["graph_meta"] = {k: g.get(k) for k in ("scope", "node_count", "edge_count", "derived_at",
                                         "rebuild_required", "projection_engine",
                                         "snapshot_status", "truth_counts", "derived_only", "note")}

# ---- the research question actually in the library -------------------------
qs = get("/api/research/questions")["questions"]
d["question"] = qs[0] if qs else None
d["runs"] = get("/api/research/runs")["runs"]
d["coverage"] = get("/api/coverage")
d["clusters"] = get("/api/independence/clusters")
d["conflicts_head"] = get("/api/conflicts")["conflicts"][:6]
d["gaps"] = get("/api/gaps?status=OPEN")
d["derived_layers"] = cap("derived_status.json")["layers"]
d["audit_sample"] = get("/api/audit")["events"][:8]
d["memory_sample"] = (get("/api/memory").get("memories") or [])[:3]
d["acq"] = {"providers": get("/api/acquisition/providers"), "limits": get("/api/acquisition/limits")}
d["timeline"] = {k: cap("timeline_from1627_to1644.json")[k]
                 for k in ("total", "unresolved_dropped", "display_rule")}
d["timeline_head"] = cap("timeline_from1627_to1644.json")["events"][:12]

# ---- source versions: the witnesses ----------------------------------------
srcs = get("/api/sources")["sources"]
d["sources"] = [{k: s.get(k) for k in ("source_id", "source_version_id", "title", "source_type",
                                       "language", "sha256", "privacy_class", "license",
                                       "edition", "counts", "authenticity_status",
                                       "independence_status", "created_at")} for s in srcs]

# ---- facsimile geometry: real bboxes from the OCR run ----------------------
harv = cap("reader_0.json")
d["facsimile"] = {
    "version": harv["version"]["id"],
    "filename": harv["version"]["filename"],
    "page_image": harv.get("page_image"),
    "layer_types": harv.get("layer_types_available"),
    "locations": [l for l in (harv.get("locations") or [])
                  if (l.get("locator") or {}).get("ocr_boxes")][:8],
    "ocr_lines": (harv.get("layers") or [])[:14],
    "segments": (harv.get("segments") or [])[:8],
    "criticism": harv.get("criticism"),
    "genealogy": {k: (harv.get("genealogy") or {}).get(k) for k in
                  ("status", "scope_key", "raw_source_count", "independent_cluster_count")},
}

# ---- paper pane: a narrative version with real claims/dates/quantities -----
mj = cap("reader_9.json")  # 明季北略 卷01: 439 claims, 17 dates, 369 quantities, 35 variants
d["paper"] = {
    "version": mj["version"],
    "layer_types": mj.get("layer_types_available"),
    "layers": (mj.get("layers") or [])[:10],
    "segments": (mj.get("segments") or [])[:12],
    "claims": [c for c in (mj.get("claims") or []) if has_cjk(str(c.get("object") or ""))][:8],
    "dates": (mj.get("dates") or [])[:8],
    "quantities": (mj.get("quantities") or [])[:8],
    "variants": (mj.get("variants") or [])[:6],
    "genealogy": {k: (mj.get("genealogy") or {}).get(k) for k in
                  ("status", "raw_source_count", "independent_cluster_count")},
}

# ---- real claim rows with CJK text, filtered to the question's stage -------
claims = get("/api/claims")["claims"]
kw = ["京師", "戒嚴", "賊", "兵", "旱", "饑", "流", "虜", "牆子嶺"]
d["claims_relevant"] = [c for c in claims if any(k in (c.get("text") or "") for k in kw)][:26]
d["claims_any"] = [c for c in claims if has_cjk(c.get("text"))][:14]
cid = (d["claims_relevant"] or d["claims_any"] or claims)[0]["claim_id"]
d["claim_detail"] = get(f"/api/claims/{urllib.parse.quote(str(cid))}")

# ---- the numeric dispute the question is about -----------------------------
facts = get("/api/fact_candidates")["facts"]
d["facts_head"] = facts[:10]
big = [f for f in facts if str(f.get("id")) ]
fid = big[0]["id"]
d["fact_detail"] = get(f"/api/fact_candidates/{urllib.parse.quote(str(fid))}")

# ---- entities: real labels for the sphere ----------------------------------
ents = get("/api/entities")["entities"]
d["entities_head"] = ents[:40]
byname = {e.get("label"): e for e in ents}
center = None
for probe in ("袁崇焕", "袁崇煥", "崇禎", "京師", "李自成"):
    if probe in byname:
        center = byname[probe]
        break
if center is None:
    cands = [e for e in ents if e.get("type") == "PERSON" and has_cjk(e.get("label"))]
    center = cands[0] if cands else ents[0]
d["center_entity"] = center
nb = get(f"/api/graph?node=entity:{center['id']}")
d["neighborhood"] = {"scope": nb.get("scope"), "nodes": (nb.get("nodes") or [])[:60],
                     "edges": (nb.get("edges") or [])[:80],
                     "node_count": nb.get("node_count"), "edge_count": nb.get("edge_count"),
                     "snapshot_status": nb.get("snapshot_status"),
                     "projection_engine": nb.get("projection_engine")}
d["entity_detail"] = get(f"/api/entities/{urllib.parse.quote(str(center['id']))}")

# ---- variant group with real readings --------------------------------------
var = get("/api/variants")["groups"]
d["variant_group"] = var[0] if var else None

# ---- observations: real structured dataset rows ----------------------------
wb = next((s for s in srcs if s.get("source_type") == "STRUCTURED_DATASET"), None)
if wb:
    vid = wb["source_version_id"]
    ds = get(f"/api/datasets/{vid}")
    d["dataset"] = {k: ds.get(k) for k in ("sheets", "headers", "inferred_mapping", "layout",
                                           "unresolved_headers", "observation_count",
                                           "unresolved", "quality_report")}
    obs = get(f"/api/datasets/{vid}/observations?page=1&size=8")
    d["observations"] = obs.get("observations")

js = "window.HISTORA_DATA = " + json.dumps(d, ensure_ascii=False, indent=1) + ";"
(OUT / "data.js").write_text(js, encoding="utf-8", newline="\n")
print("wrote", OUT / "data.js", len(js), "bytes")
print("center entity:", center.get("label"), center.get("type"))
print("neighborhood:", d["neighborhood"]["node_count"], "nodes", d["neighborhood"]["edge_count"], "edges")
print("relevant claims:", len(d["claims_relevant"]), "| fact:", d["fact_detail"]["fact"]["id"][:8],
      "raw", d["fact_detail"].get("source_count_raw"), "indep", d["fact_detail"].get("independent_source_clusters"))
print("genealogy raw/indep:", d["facsimile"]["genealogy"], d["paper"]["genealogy"])
