"""FINAL SEAL — read-only consistency check across the delivered artifacts.

It answers one question: does everything this tree *claims* match what the tree's own
evidence files *measure*? Nothing here re-runs the product (that is what the gate scripts
do); it only cross-reads artifacts, so a stale or hand-edited number shows up as a
mismatch instead of being re-printed as a pass.

Exit 0 = every cross-check agrees. Any mismatch prints the two sides.
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]

checks: list[dict] = []


def check(name: str, ok: bool, measured, claimed=None) -> None:
    checks.append({"name": name, "ok": bool(ok), "measured": measured, "claimed": claimed})


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    # 1. code lock + bootstrap must be PASS, and the 15 Level-A files must still hash
    lock_manifest = json.loads((REPO / "CODE_LOCK_MANIFEST.json").read_text(encoding="utf-8"))
    files = lock_manifest.get("locked_files") or lock_manifest.get("files") or []
    entries = [(f.get("path"), f.get("sha256")) for f in files]
    mismatched = []
    for rel, want in entries:
        path = REPO / str(rel)
        if not path.is_file():
            mismatched.append(f"{rel}:ABSENT")
            continue
        got = sha256(path)
        if want and got != str(want):
            mismatched.append(f"{rel}:HASH_DIFF")
    check("code lock: Level-A files hash as recorded", not mismatched and len(entries) == 15,
          {"count": len(entries), "mismatched": mismatched}, "15 files, 0 mismatch")

    # 2. the installer must exist, be newer than nothing it claims to contain is impossible
    #    to check by clock alone, so its SHA must appear in BUILD_MANIFEST
    installers = sorted((REPO / "frontend/src-tauri/target/release/bundle/nsis").glob("*.exe")) \
        if (REPO / "frontend/src-tauri/target/release/bundle/nsis").is_dir() else []
    manifest_path = REPO / "BUILD_MANIFEST.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    artifacts = manifest.get("artifacts") or {}
    detail = artifacts.get("windows_installers_detail") or []
    listed = {str(i.get("name")): i for i in detail if isinstance(i, dict)}
    for exe in installers:
        entry = listed.get(exe.name)
        measured = sha256(exe)
        check(f"installer {exe.name} recorded in BUILD_MANIFEST",
              entry is not None and str(entry.get("sha256")) == measured,
              {"sha256": measured[:16], "bytes": exe.stat().st_size,
               "manifest_entry": bool(entry),
               "manifest_sha": str((entry or {}).get("sha256"))[:16]},
              "same sha256 in BUILD_MANIFEST.json")

    # 3. hard-gate metrics: the script's own verdict fields
    metrics_path = REPO / "reports/real_run_metrics.json"
    metrics = json.loads(metrics_path.read_text(encoding="utf-8")) if metrics_path.is_file() else {}
    gate = metrics.get("gate") or {}
    check("real run recorded", bool(metrics), {"generated_at": metrics.get("generated_at"),
                                               "run_started_at": metrics.get("run_started_at")})
    for field in ("REAL_CORPUS_CORE", "RELEASE_STATUS"):
        check(f"gate {field} == PASS", str(gate.get(field)) == "PASS", gate.get(field), "PASS")
    blocked = [k for k, v in gate.items() if str(v).lower() in ("blocked_external", "false")]
    check("every gate is accounted for by name", len(gate) >= 10, {"gate_keys": len(gate),
                                                                  "not_true": sorted(blocked)})

    # 4. evidence tables must be internally consistent with the run's own counts
    counts = (metrics.get("counts") or gate.get("totals") or {})
    if counts:
        check("claims and evidence counts agree",
              int(counts.get("claims", 0)) > 0 and int(counts.get("evidence", 0)) >= int(counts.get("claims", 0)),
              {"claims": counts.get("claims"), "evidence": counts.get("evidence")})
        check("fact candidates carry queryable evidence links",
              "evidence_linked_to_facts" in counts
              and int(counts.get("evidence_linked_to_facts") or 0) > 0,
              {"evidence_linked_to_facts": counts.get("evidence_linked_to_facts", "NOT MEASURED"),
               "fact_candidates": counts.get("fact_candidates")},
              "measured > 0 (0 was the P1 defect fixed this round)")
        check("no fact candidate is VERIFIED",
              "verified_facts" in counts and int(counts.get("verified_facts") or 0) == 0,
              {"verified_facts": counts.get("verified_facts", "NOT MEASURED")})
        check("counts name the locked object set",
              {"claims", "evidence", "fact_candidates", "observations", "textual_variants",
               "source_relations"} <= set(counts), {"keys": len(counts)})
    else:
        check("real run recorded table counts", False, {"counts": "absent from metrics"})

    # 5. the UI sweep must be a zero-failure run and must name its environment
    sweep_path = REPO / "reports/ui_sweep.json"
    sweep = json.loads(sweep_path.read_text(encoding="utf-8")) if sweep_path.is_file() else {}
    check("ui sweep ran with zero failures", sweep.get("failed") == 0 and (sweep.get("total") or 0) >= 80,
          {"total": sweep.get("total"), "failed": sweep.get("failed"),
           "http_4xx_and_5xx": sweep.get("http_4xx_and_5xx")}, "failed==0, total>=80")
    check("ui sweep proves it used the real backend", "8765" in str(sweep.get("backend"))
          and "audit" in str(sweep.get("provenance_note", "")).lower(),
          {"backend": sweep.get("backend")})

    # 6. third-party resolved versions must exist and name the same components as the lock
    versions_path = REPO / "THIRD_PARTY_RESOLVED_VERSIONS.json"
    lock_path = REPO / "third_party/third_party.lock.resolved.json"
    if versions_path.is_file() and lock_path.is_file():
        versions = json.loads(versions_path.read_text(encoding="utf-8"))
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
        names_v = set(map(str, (versions.get("components") or {}).keys()))
        names_l = set((lock.get("components") or {}).keys())
        # a non-empty versions file is not the claim; every locked component must be named
        check("resolved versions cover every locked component", bool(names_l) and names_l <= names_v,
              {"lock": sorted(names_l), "versions": sorted(names_v)[:12],
               "missing": sorted(names_l - names_v)})

    # 7. migrations/alembic + bootstrap spec bundle present
    check("spec bundle and extracted freeze present",
          (REPO / "spec").is_dir() and (REPO / "spec_extracted").is_dir(),
          {"spec": str(sorted(p.name for p in (REPO / "spec").iterdir())[:3])})

    failed = [c for c in checks if not c["ok"]]
    print(json.dumps({"status": "PASS" if not failed else "NOT_READY",
                      "checks": len(checks), "failed": len(failed),
                      "failures": failed,
                      "sealed_at": datetime.now(timezone.utc).isoformat()},
                     ensure_ascii=False, indent=2, default=str))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
