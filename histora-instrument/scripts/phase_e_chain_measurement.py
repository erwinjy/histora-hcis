"""Phase E §4: walk the real chain over HTTP and report where it actually breaks.

Chain under measurement:

    ResearchQuestion -> Hypothesis -> Graph -> FactCandidate -> Evidence
                     -> Claim/Observation -> SourceLocation -> Reader

Every hop is a real GET against a running backend, and every id in the report is a row
the database returned. Nothing here substitutes a plausible value when a hop has no
data: an unresolved reference is listed by its real string, and the hop that could not
be walked is named.
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HOPS = ["research_question", "hypothesis", "graph", "fact_candidate", "evidence",
        "claim_or_observation", "source_location", "reader"]


class Api:
    def __init__(self, base: str):
        self.base = base.rstrip("/")
        self.calls = 0
        self.errors: list[dict] = []

    def get(self, path: str) -> tuple[int | None, dict | list | None]:
        self.calls += 1
        url = f"{self.base}{path}"
        try:
            with urllib.request.urlopen(url, timeout=120) as response:
                return response.status, json.loads(response.read().decode())
        except urllib.error.HTTPError as exc:
            body = exc.read().decode(errors="replace")
            try:
                payload = json.loads(body)
            except json.JSONDecodeError:
                payload = {"raw": body[:300]}
            self.errors.append({"path": path, "status": exc.code, "detail": payload})
            return exc.code, payload
        except Exception as exc:  # transport failure is a hop failure, not a crash
            self.errors.append({"path": path, "status": None, "detail": f"{type(exc).__name__}: {exc}"})
            return None, None


def trace(base_url: str, sample_facts: int) -> dict:
    api = Api(base_url)
    out: dict = {"base_url": api.base, "measured_at": datetime.now(timezone.utc).isoformat(),
                 "hops": [{"hop": name, "status": "NOT_ATTEMPTED"} for name in HOPS],
                 "walks": [], "unresolved_refs": [], "break_points": [],
                 "population": {}, "api_errors": []}

    def mark(index: int, **fields) -> None:
        out["hops"][index].update(fields)

    def break_at(index: int, reason: str, **detail) -> None:
        out["hops"][index]["status"] = "BROKEN"
        out["hops"][index]["reason"] = reason
        out["break_points"].append({"hop": out["hops"][index]["hop"], "reason": reason, **detail})

    # hop 1 — ResearchQuestion
    status, questions = api.get("/api/research/questions")
    if status != 200 or not questions:
        break_at(0, f"NO_RESEARCH_QUESTION (status={status})")
        out["api_errors"] = api.errors
        return out
    rows = questions.get("questions") or []
    mark(0, status="OK" if rows else "EMPTY", population=len(rows))
    if not rows:
        break_at(0, "RESEARCH_QUESTION_TABLE_EMPTY")
        out["api_errors"] = api.errors
        return out

    for question in rows:
        rq_id = question["id"]
        walk: dict = {"research_question_id": rq_id,
                      "question": (question.get("question") or "")[:120], "hops": []}

        def record(hop: str, **fields) -> None:
            walk["hops"].append({"hop": hop, **fields})

        # hop 2 — Hypothesis
        status, detail = api.get(f"/api/research/questions/{rq_id}")
        if status != 200:
            record("hypothesis", status="BROKEN", reason=f"QUESTION_DETAIL_{status}")
            out["break_points"].append({"hop": "hypothesis", "research_question_id": rq_id,
                                        "reason": f"QUESTION_DETAIL_{status}"})
            out["walks"].append(walk)
            continue
        hypotheses = (detail.get("hypotheses") or [])
        record("hypothesis", status="OK" if hypotheses else "EMPTY", count=len(hypotheses))
        if hypotheses:
            mark(1, status="OK", population=len(hypotheses))
        evidence_refs = []
        for hypothesis in hypotheses:
            payload = hypothesis.get("evidence") or {}
            for key in ("supporting", "contradicting", "missing"):
                for ref in payload.get(key) or []:
                    evidence_refs.append({"hypothesis_id": hypothesis.get("id"), "relation": key,
                                          "ref": ref})

        # hop 3 — Graph scoped to this question
        query = urllib.parse.urlencode({"research_question_id": rq_id, "hops": 2})
        status, graph = api.get(f"/api/graph?{query}")
        if status != 200:
            record("graph", status="BROKEN", reason=f"GRAPH_{status}")
            out["break_points"].append({"hop": "graph", "research_question_id": rq_id,
                                        "reason": f"GRAPH_{status}"})
        else:
            kinds: dict[str, int] = {}
            fact_ids = []
            for node in graph.get("nodes") or []:
                kind = node.get("kind") or "UNKNOWN"
                kinds[kind] = kinds.get(kind, 0) + 1
                if kind == "FACT_CANDIDATE":
                    fact_ids.append(node.get("ref_id") or node.get("node_id"))
            record("graph", status="OK" if fact_ids else "NO_FACT_CANDIDATE_IN_SUBGRAPH",
                   node_count=graph.get("node_count"), edge_count=graph.get("edge_count"),
                   kinds=kinds, fact_candidates=len(fact_ids),
                   matched=graph.get("matched"), reason=graph.get("reason"))
            if fact_ids:
                mark(2, status="OK", sample_fact_candidates=len(fact_ids))
            else:
                record("graph_fallback", status="NOT_FACT_SEEDED",
                       note="subgraph carried no FACT_CANDIDATE node; facts sampled from the table instead")
            walk["graph_alternative_hypotheses"] = graph.get("alternative_hypothesis_refs") or []
            walk["graph_unresolved_refs"] = graph.get("unresolved_refs") or []
            for ref in walk["graph_unresolved_refs"]:
                out["unresolved_refs"].append({"source": "graph_seed", "research_question_id": rq_id,
                                               **({"ref": ref} if isinstance(ref, str) else ref)})

        # hop 4 — FactCandidate: from the subgraph when it has one, else from the table
        if not fact_ids:
            status, listing = api.get("/api/fact_candidates?limit=%d" % sample_facts)
            fact_ids = [f["id"] for f in (listing or {}).get("facts", [])][:sample_facts] \
                if status == 200 else []
        walked_evidence = 0
        for fact_id in fact_ids[:sample_facts]:
            status, fact = api.get(f"/api/fact_candidates/{fact_id}")
            if status != 200:
                record("fact_candidate", status="BROKEN", fact_id=fact_id, reason=f"FACT_{status}")
                out["break_points"].append({"hop": "fact_candidate", "fact_candidate_id": fact_id,
                                            "reason": f"FACT_{status}"})
                continue
            supporting = fact.get("supporting_evidence") or []
            contradicting = fact.get("contradicting_evidence") or []
            record("fact_candidate", status="OK" if (supporting or contradicting) else "NO_EVIDENCE_LINKED",
                   fact_id=fact_id, statement=(fact.get("statement") or "")[:80],
                   status_value=fact.get("status"), supporting=len(supporting),
                   contradicting=len(contradicting), raw_source_count=fact.get("raw_source_count"),
                   independent_cluster_count=fact.get("independent_cluster_count"))
            if not (supporting or contradicting):
                out["break_points"].append({"hop": "fact_candidate", "fact_candidate_id": fact_id,
                                            "reason": "NO_EVIDENCE_ROW_NAMES_THIS_FACT"})
                continue
            walked_evidence += 1

            # hop 5 — Evidence detail, including the hop that used to be unreachable
            for ref in (supporting + contradicting)[:2]:
                evidence_id = ref.get("evidence_id")
                status, evidence = api.get(f"/api/evidence/{evidence_id}")
                if status != 200:
                    record("evidence", status="BROKEN", evidence_id=evidence_id,
                           reason=f"EVIDENCE_{status}")
                    out["break_points"].append({"hop": "evidence", "evidence_id": evidence_id,
                                                "reason": f"EVIDENCE_{status}"})
                    continue
                origin = evidence.get("origin") or {}
                source = evidence.get("source") or {}
                record("evidence", status="OK" if origin.get("source_location_id") else "UNRESOLVED_LOCUS",
                       evidence_id=evidence_id, evidence_type=evidence["evidence"]["evidence_type"],
                       origin_kind=origin.get("kind"), origin_id=origin.get("id"),
                       source_location_id=origin.get("source_location_id"),
                       unresolved_reason=origin.get("unresolved_reason"),
                       fact_candidate_id=evidence["evidence"]["fact_candidate_id"],
                       locator_label=(source or {}).get("locator_label"),
                       version_id=(source or {}).get("version_id"))
                if not origin.get("source_location_id"):
                    out["break_points"].append({"hop": "evidence", "evidence_id": evidence_id,
                                                "reason": origin.get("unresolved_reason") or "NO_LOCATION"})
                    continue

                # hop 6 — the Claim or Observation the evidence row was built from
                claim_id = evidence["evidence"]["claim_id"]
                observation_id = evidence["evidence"]["observation_id"]
                if claim_id:
                    status, claim = api.get(f"/api/claims/{claim_id}")
                    shape = {"claim_id": claim_id,
                             "status_value": (claim or {}).get("epistemic_status"),
                             "quote": ((claim or {}).get("text") or "")[:80],
                             "source_location_id": (claim or {}).get("source_location_id")}
                elif observation_id:
                    status, claim = api.get(f"/api/datasets/observations/{observation_id}")
                    shape = {"observation_id": observation_id,
                             "status_value": (claim or {}).get("observation_type"),
                             "quote": str((claim or {}).get("original_value"))[:80],
                             "source_location_id": (claim or {}).get("source_location_id")}
                else:
                    status, claim = None, None
                    shape = {"status_value": None, "reason": "EVIDENCE_NAMES_NO_ORIGIN"}
                same_locus = bool(claim) and shape.get("source_location_id") == origin["source_location_id"]
                record("claim_or_observation", status="OK" if same_locus else "MISMATCHED_LOCUS",
                       http_status=status, **shape, locus_agrees_with_evidence=same_locus)
                if not same_locus:
                    out["break_points"].append({"hop": "claim_or_observation", "evidence_id": evidence_id,
                                                **shape, "reason": "ORIGIN_ROW_MISSING_OR_LOCUS_DIFFERS"})
                    continue

                # hop 7 — SourceLocation, with the source's own words
                location_id = origin["source_location_id"]
                status, location = api.get(f"/api/sources/locations/{location_id}")
                if status != 200:
                    record("source_location", status="BROKEN", http_status=status,
                           source_location_id=location_id, reason=f"LOCATION_{status}")
                    out["break_points"].append({"hop": "source_location", "source_location_id": location_id,
                                                "reason": f"LOCATION_{status}"})
                    continue
                text = (location.get("text") or "")
                record("source_location", status="OK" if text else "NO_TEXT_AT_LOCUS",
                       source_location_id=location_id, version_id=(location.get("version") or {}).get("id"),
                       locator_label=(source or {}).get("locator_label"), text_chars=len(text),
                       text_excerpt=text[:80], layer_count=len(location.get("layers") or []),
                       claims_at_locus=len(location.get("claims") or []),
                       bbox=(location.get("location") or {}).get("locator", {}).get("image_region")
                            if isinstance((location.get("location") or {}).get("locator"), dict) else None)
                if not text:
                    out["break_points"].append({"hop": "source_location", "source_location_id": location_id,
                                                "reason": "NO_SEGMENT_OR_LAYER_TEXT"})

                # hop 8 — Reader: the locus must be present in the version's reader payload
                version_id = (location.get("version") or {}).get("id") \
                    or (source or {}).get("version_id")
                if not version_id:
                    record("reader", status="BROKEN", reason="NO_VERSION_ID")
                    out["break_points"].append({"hop": "reader", "source_location_id": location_id,
                                                "reason": "NO_VERSION_ID"})
                    continue
                status, reader = api.get(f"/api/sources/{version_id}/reader")
                if status != 200:
                    record("reader", status="BROKEN", http_status=status, version_id=version_id,
                           reason=f"READER_{status}")
                    out["break_points"].append({"hop": "reader", "source_version_id": version_id,
                                                "reason": f"READER_{status}"})
                    continue
                reader_locations = [item.get("id") for item in (reader.get("locations") or [])]
                present = location_id in reader_locations
                record("reader", status="OK" if present else "LOCUS_NOT_IN_READER",
                       version_id=version_id, location_count=len(reader_locations),
                       layer_count=len(reader.get("layers") or []),
                       source_title=(reader.get("source") or {}).get("title")
                                    or (reader.get("source") or {}).get("canonical_title"),
                       locus_visible=present, interactions_from_evidence=2)
                if not present:
                    out["break_points"].append({"hop": "reader", "source_version_id": version_id,
                                                "source_location_id": location_id,
                                                "reason": "READER_LIST_OMITS_THIS_LOCUS"})
        out["walks"].append(walk)
        if walked_evidence:
            mark(3, status="OK", facts_with_evidence=walked_evidence)

    # a hop is settled by the walks, not by the top-level bookkeeping alone
    for index, name in ((4, "evidence"), (5, "claim_or_observation"), (6, "source_location"),
                        (7, "reader")):
        statuses = [hop["status"] for walk in out["walks"] for hop in walk["hops"]
                    if hop["hop"] == name]
        if not statuses:
            continue
        out["hops"][index] = {"hop": name, "status": "OK" if "OK" in statuses else "BROKEN",
                              "attempts": len(statuses), "ok": statuses.count("OK"),
                              "statuses": sorted(set(statuses))}

    # population numbers, measured not sampled
    listing_key = {"fact_candidates": "facts", "claims": "claims", "coverage": "cells"}
    for name, path in {"fact_candidates": "/api/fact_candidates?limit=1000",
                       "claims": "/api/claims?limit=1000",
                       "coverage": "/api/coverage"}.items():
        status, payload = api.get(path)
        rows = (payload or {}).get(listing_key[name]) if isinstance(payload, dict) else None
        out["population"][name] = {"status": status, "returned": len(rows or []),
                                   "total": (payload or {}).get("total") if isinstance(payload, dict) else None}
    out["api_errors"] = api.errors
    out["http_calls"] = api.calls
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default="http://127.0.0.1:8765")
    parser.add_argument("--sample", type=int, default=5)
    parser.add_argument("--out", default=None)
    args = parser.parse_args()
    result = trace(args.base, args.sample)
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if args.out:
        with open(args.out, "w", encoding="utf-8") as handle:
            handle.write(payload)
    print(payload[:6000])
    walked = sum(1 for w in result["walks"] for h in w["hops"] if h["hop"] == "reader"
                 and h["status"] == "OK")
    print(f"\nREADER_HOPS_OK={walked}  BREAK_POINTS={len(result['break_points'])}  "
          f"UNRESOLVED_REFS={len(result['unresolved_refs'])}  CALLS={result.get('http_calls')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
