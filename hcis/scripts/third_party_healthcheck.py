"""Third-party readiness as measured data — the command docs/INSTALL_AND_RUN.md §7 promises.

Two facts are reported side by side and neither is allowed to stand in for the other:

1. what the *source* pins say (`third_party/third_party.lock.resolved.json`: pinned commit,
   whether the upstream checkout actually happened on this machine, archived licence);
2. what the *adapters* say right now (`AdapterRegistry.health_all()`: READY / CODE_READY /
   RESOURCES_MISSING / BLOCKED_EXTERNAL / UNAVAILABLE, with the measured reason).

The exit code answers one question only: is every **required** role served, either by its
locked primary or by the fallback declared for it in docs/04? A primary that is honestly
`RESOURCES_MISSING` while its declared fallback is `READY` therefore passes — and still
appears in `blockers`, because "the role is covered" is not the same claim as "the locked
component ran".
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))

LOCK_PATH = REPO / "third_party" / "third_party.lock.resolved.json"
LICENSE_DIR = REPO / "third_party" / "licenses"

SERVING = {"READY", "CODE_READY"}


def lock_components() -> dict:
    if not LOCK_PATH.is_file():
        return {}
    data = json.loads(LOCK_PATH.read_text(encoding="utf-8"))
    return data.get("components") or {}


def main() -> int:
    from hcis.adapters.registry import COMPONENTS, get_registry

    report = get_registry().health_all()
    components = report["components"]
    lock = lock_components()

    merged: dict[str, dict] = {}
    for spec in COMPONENTS:
        cid = spec["id"]
        live = components.get(cid) or {}
        pinned = lock.get(spec.get("manifest_id") or "") or {}
        checkout = pinned.get("checkout") or {}
        merged[cid] = {
            "role": spec["role"],
            "locked_primary": spec["locked_primary"],
            "declared_fallback": spec["fallback"],
            "adapter_status": live.get("status"),
            "version": live.get("version"),
            "detail": live.get("detail"),
            "pinned_commit": (pinned.get("resolved_commit") or pinned.get("commit") or ""),
            "upstream_source_on_this_machine": (bool(checkout["ok"]) if checkout else None),
            "upstream_clone_note": (None if not checkout else
                                    ("cloned" if checkout.get("ok") else
                                     str(checkout.get("detail") or "")[-160:])),
            "licence_archived": (LICENSE_DIR / str(spec.get("manifest_id"))).is_dir(),
            "required_by_lock": bool(pinned.get("required")) if pinned else None,
        }

    blockers: list[dict] = []
    for spec in COMPONENTS:
        if not spec["locked_primary"]:
            continue
        pinned = lock.get(spec.get("manifest_id") or "") or {}
        if not pinned.get("required"):
            continue
        cid = spec["id"]
        if merged[cid]["adapter_status"] in SERVING:
            continue
        covered_by = [fb for fb in spec["fallback"]
                      if merged.get(fb, {}).get("adapter_status") in SERVING]
        merged[cid]["role_coverage"] = ("COVERED_BY_DECLARED_FALLBACK" if covered_by else "NOT_COVERED")
        if not covered_by:
            blockers.append({"component": cid, "role": spec["role"],
                             "status": merged[cid]["adapter_status"],
                             "reason": merged[cid]["detail"]})
        else:
            blockers.append({"component": cid, "role": spec["role"],
                             "status": merged[cid]["adapter_status"],
                             "reason": merged[cid]["detail"],
                             "role_still_served_by": covered_by})

    for spec in COMPONENTS:
        merged[spec["id"]].setdefault(
            "role_coverage", "SERVED" if merged[spec["id"]]["adapter_status"] in SERVING
            else "NOT_SERVING")

    verdict = "PASS" if not [b for b in blockers if "role_still_served_by" not in b] else "FAIL"
    out = {
        "status": verdict,
        "measured_at": report["built_at"],
        "application": report["application"],
        "registry_overall": report["overall"],
        "summary": report["summary"],
        "acceptance_gate": report["acceptance_gate"],
        "components": merged,
        "required_role_blockers": blockers,
        "reading": ("adapter_status is what this machine can do now; upstream_source_on_this_machine "
                    "is whether the pinned upstream source was actually fetched here; neither one "
                    "substitutes for the other"),
    }
    print(json.dumps(out, ensure_ascii=False, indent=2, default=str))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
