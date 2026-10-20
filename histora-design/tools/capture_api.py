"""Capture real API responses for the Histora UI redesign.

Every number the redesigned screens show must be traceable to a file written
here; anything absent from this capture is not displayable as research data.
"""
import json
import urllib.parse
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8765"
OUT = Path(__file__).resolve().parent / "api-capture"
OUT.mkdir(parents=True, exist_ok=True)

LOG = []


def get(path, name=None):
    url = BASE + path
    try:
        with urllib.request.urlopen(url, timeout=90) as r:
            body = r.read().decode("utf-8")
            status = r.status
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")
        status = e.code
    except Exception as e:  # noqa: BLE001
        LOG.append({"path": path, "status": "EXC", "error": repr(e)})
        return None
    data = json.loads(body) if body.strip().startswith(("{", "[")) else {"raw": body[:400]}
    key = name or path.strip("/").replace("/", "_").replace("?", "_").replace("&", "_")[:70]
    (OUT / f"{key}.json").write_text(
        json.dumps({"_request": path, "_status": status, "body": data}, ensure_ascii=False, indent=1),
        encoding="utf-8", newline="\n")
    LOG.append({"path": path, "status": status, "file": key + ".json",
                "keys": list(data)[:9] if isinstance(data, dict) else f"list[{len(data)}]"})
    return data


# ---- identity / infra -------------------------------------------------------
get("/health")
get("/api/app/version")
get("/api/system/modules")
get("/api/storage/status")
get("/api/sources", "sources")
get("/api/search?q=%E5%B3%B1&limit=8", "search_sha")
get("/api/graph?scope=global", "graph_global")
get("/api/coverage", "coverage")
get("/api/gaps?status=OPEN", "gaps_open")
get("/api/independence/clusters", "clusters")
get("/api/audit", "audit")
get("/api/derived/status", "derived_status")
get("/api/entities", "entities")
get("/api/events", "events")
get("/api/claims", "claims")
get("/api/fact_candidates", "facts")
get("/api/conflicts", "conflicts")
get("/api/variants", "variants")
get("/api/research/questions", "questions")
get("/api/research/runs", "runs")
get("/api/memory", "memory")
get("/api/raw-outputs", "raw_outputs")
get("/api/golden/cases", "golden_cases")
get("/api/search/status", "search_status")
get("/model-control/summary", "model_control_summary")
get("/model-control/routing", "model_control_routing")
get("/model-control/usage?scope=all", "model_control_usage")
get("/api/models/providers", "models_providers")
get("/api/models/profiles", "models_profiles")
get("/api/acquisition/providers", "acq_providers")
get("/api/acquisition/candidates", "acq_candidates")
get("/api/acquisition/limits", "acq_limits")

# ---- real ids from the list envelopes --------------------------------------
sources = (get("/api/sources").get("sources") or [])
claims = (get("/api/claims").get("claims") or [])
facts = (get("/api/fact_candidates").get("facts") or [])
ents = (get("/api/entities").get("entities") or [])
evs = (get("/api/events").get("events") or [])
cfls = (get("/api/conflicts").get("conflicts") or [])
runs = (get("/api/research/runs").get("runs") or [])
qs = (get("/api/research/questions").get("questions") or [])
print(f"sources={len(sources)} claims={len(claims)} facts={len(facts)} "
      f"entities={len(ents)} events={len(evs)} conflicts={len(cfls)} runs={len(runs)} q={len(qs)}")

# ---- deep links keyed on real identifiers ----------------------------------
if sources:
    s0 = sources[0]
    sid = s0.get("source_id") or s0.get("id")
    sv = s0.get("source_version_id") or s0.get("version_id")
    get(f"/api/sources/{urllib.parse.quote(str(sid))}", "source_detail")
    get(f"/api/sources/versions/{urllib.parse.quote(str(sv))}", "version_detail")
    get(f"/api/sources/{urllib.parse.quote(str(sv))}/reader", "reader_first")
    get(f"/api/sources/{urllib.parse.quote(str(sv))}/fixity", "fixity")
    get(f"/api/genealogy/{urllib.parse.quote(str(sid))}", "genealogy_source")
    # reader for every version so we can pick one with a real page image + layers
    for i, s in enumerate(sources[:10]):
        v = s.get("source_version_id")
        if v:
            get(f"/api/sources/{urllib.parse.quote(str(v))}/reader", f"reader_{i}")
    for i, s in enumerate(sources[:10]):
        v = s.get("source_version_id")
        if v:
            get(f"/api/datasets/{urllib.parse.quote(str(v))}", f"dataset_{i}")
for scope in ("global", "time:1627-1644", "era:1627-1644", "place:%E4%BA%AC%E5%B8%AB"):
    get(f"/api/genealogy/{scope}", "genealogy_" + scope.split(":")[0])
if claims:
    cid = claims[0].get("claim_id") or claims[0].get("id")
    get(f"/api/claims/{urllib.parse.quote(str(cid))}", "claim_detail")
    loc = claims[0].get("location_id")
    if loc:
        get(f"/api/sources/locations/{urllib.parse.quote(str(loc))}", "location")
if facts:
    fid = facts[0].get("id")
    get(f"/api/fact_candidates/{urllib.parse.quote(str(fid))}", "fact_detail")
if ents:
    eid = ents[0].get("id")
    get(f"/api/entities/{urllib.parse.quote(str(eid))}", "entity_detail")
    get(f"/api/entities/{urllib.parse.quote(str(eid))}/candidates", "entity_candidates")
if evs:
    get(f"/api/events/{urllib.parse.quote(str(evs[0].get('id')))}", "event_detail")
if cfls:
    get(f"/api/conflicts/{urllib.parse.quote(str(cfls[0].get('id')))}", "conflict_detail")
if qs:
    get(f"/api/research/questions/{urllib.parse.quote(str(qs[0].get('id')))}", "question_detail")
if len(runs) >= 2:
    get(f"/api/research/runs/{urllib.parse.quote(str(runs[0].get('id')))}", "run_detail")

# ---- timeline at the scales the UI needs -----------------------------------
for q in ("?from=1627&to=1644", "?from=1600&to=1700", "?place=%E4%BA%AC%E5%B8%AB"):
    get("/api/timeline" + q, "timeline_" + q.strip("?").replace("=", "").replace("&", "_"))

(OUT / "_index.json").write_text(json.dumps(LOG, ensure_ascii=False, indent=1),
                                 encoding="utf-8", newline="\n")
bad = [r for r in LOG if r["status"] not in (200, "EXC") or r["status"] == "EXC"]
print(f"captured={len(LOG)} non200={len(bad)}")
for b in bad[:40]:
    print("  ", b["status"], b["path"], str(b.get("error", ""))[:90])
