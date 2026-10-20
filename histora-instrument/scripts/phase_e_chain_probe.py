"""Row-level counts for the evidence chain, read straight from a workspace database.

Used to say where the ResearchQuestion -> ... -> Reader chain actually breaks in a
given workspace, before any HTTP call is made. Opens the file read-only.
"""
from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

QUERIES = {
    "sources": "SELECT COUNT(*) FROM sources",
    "source_versions": "SELECT COUNT(*) FROM source_versions",
    "source_locations": "SELECT COUNT(*) FROM source_locations",
    "claims": "SELECT COUNT(*) FROM claims",
    "observations": "SELECT COUNT(*) FROM observations",
    "fact_candidates": "SELECT COUNT(*) FROM fact_candidates",
    "evidence_rows": "SELECT COUNT(*) FROM evidence",
    "evidence_with_fact_ref": "SELECT COUNT(*) FROM evidence WHERE fact_candidate_id IS NOT NULL",
    "evidence_with_claim_ref": "SELECT COUNT(*) FROM evidence WHERE claim_id IS NOT NULL",
    "evidence_with_observation_ref": "SELECT COUNT(*) FROM evidence WHERE observation_id IS NOT NULL",
    "facts_with_evidence": ("SELECT COUNT(DISTINCT fact_candidate_id) FROM evidence "
                            "WHERE fact_candidate_id IS NOT NULL"),
    "research_questions": "SELECT COUNT(*) FROM research_questions",
    "hypotheses": "SELECT COUNT(*) FROM hypotheses",
    "coverage_cells": "SELECT COUNT(*) FROM coverage_cells",
    "conflict_groups": "SELECT COUNT(*) FROM conflict_groups",
    "textual_variants": "SELECT COUNT(*) FROM textual_variants",
    "text_layers": "SELECT COUNT(*) FROM text_layers",
    "source_relations": "SELECT COUNT(*) FROM source_relations",
    "historical_dates": "SELECT COUNT(*) FROM historical_dates",
    "historical_quantities": "SELECT COUNT(*) FROM historical_quantities",
}

# every hypothesis evidence array that names at least one ref, so the RQ hop can be
# measured against rows rather than counts
HYPOTHESIS_EVIDENCE = ("SELECT id, evidence_json FROM hypotheses ORDER BY created_at "
                       "LIMIT 200")


def survey(database: Path) -> dict:
    connection = sqlite3.connect(f"file:{database.as_posix()}?mode=ro", uri=True)
    out = {}
    try:
        for name, sql in QUERIES.items():
            try:
                out[name] = connection.execute(sql).fetchone()[0]
            except sqlite3.Error as exc:
                out[name] = f"QUERY_ERROR:{type(exc).__name__}"
        linked = 0
        total = 0
        for _, raw in connection.execute(HYPOTHESIS_EVIDENCE).fetchall():
            payload = json.loads(raw or "{}")
            for key in ("supporting", "contradicting", "missing"):
                for ref in payload.get(key) or []:
                    total += 1
                    for table, column in (("claims", "id"), ("observations", "id"),
                                          ("evidence", "id"), ("fact_candidates", "id")):
                        if connection.execute(f"SELECT 1 FROM {table} WHERE {column} = ?",
                                              (str(ref),)).fetchone():
                            linked += 1
                            break
        out["hypothesis_refs_total"] = total
        out["hypothesis_refs_resolvable"] = linked
    finally:
        connection.close()
    return out


if __name__ == "__main__":
    print(json.dumps(survey(Path(sys.argv[1])), ensure_ascii=False, indent=2))
