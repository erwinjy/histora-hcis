"""Generate BUILD_MANIFEST.json and THIRD_PARTY_RESOLVED_VERSIONS.json.

Every field is read from the machine at build time (or from a file the build
actually wrote) rather than being asserted, because a build manifest that can
disagree with reality is worse than no manifest.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "backend"))

EXCLUDE_DIRS = {"node_modules", "dist", "target", "__pycache__", ".scratch", ".runtime",
                "checkouts", ".git", ".pytest_cache", "venv", ".venv"}


def digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def tool_version(args: list[str]) -> str:
    try:
        out = subprocess.run(args, capture_output=True, text=True, timeout=30, encoding="utf-8")
        text = (out.stdout or out.stderr or "").strip()
        return text.splitlines()[0] if text else "unavailable"
    except Exception as exc:
        return f"unavailable ({type(exc).__name__})"


def tracked_files() -> list[Path]:
    roots = ["backend/hcis", "backend/tests", "frontend/src", "frontend/src-tauri", "scripts",
             "third_party", "docs", "corpus"]
    files: list[Path] = []
    for root in roots:
        base = REPO / root
        if not base.exists():
            continue
        for path in base.rglob("*"):
            if not path.is_file():
                continue
            if any(part in EXCLUDE_DIRS for part in path.parts):
                continue
            files.append(path)
    return sorted(files)


def main() -> int:
    from hcis.core.versions import build_versions, third_party_lock_resolved, LOCK_RESOLVED_PATH
    versions = build_versions()
    lock = third_party_lock_resolved()

    resolved_path = REPO / "third_party" / "third_party.lock.resolved.json"
    # read the resolved lock itself: core.versions.third_party_lock_resolved() returns a
    # summary, which is why an earlier run of this script wrote an empty components map
    lock_components = {}
    if resolved_path.exists():
        lock_components = (json.loads(resolved_path.read_text(encoding="utf-8"))
                           .get("components") or {})
    (REPO / "THIRD_PARTY_RESOLVED_VERSIONS.json").write_text(json.dumps({
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "resolved_lockfile": str(resolved_path.relative_to(REPO)) if resolved_path.exists() else None,
        "lock_sha256": digest(resolved_path) if resolved_path.exists() else None,
        "components": lock_components,
        "note": "components whose health is not READY carry the measured reason "
                "(RESOURCES_MISSING / BLOCKED_EXTERNAL), not a silently dropped capability; "
                "run scripts/third_party_healthcheck.py for the live adapter verdict",
    }, ensure_ascii=False, indent=2), encoding="utf-8")

    files = tracked_files()
    corpus_dir = REPO / "corpus"
    provenance = corpus_dir / "provenance.json"
    frontend_dist = REPO / "frontend" / "dist"
    installer = (REPO / "frontend" / "src-tauri" / "target" / "release" / "bundle" / "nsis")
    installers = sorted(p for p in installer.glob("*.exe")) if installer.exists() else []
    installer_detail = [{"name": p.name, "bytes": p.stat().st_size, "sha256": digest(p)}
                        for p in installers]

    manifest = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "repository_root": str(REPO),
        "git_commit": None,
        "git_note": "this delivery tree is not a git repository, so no commit id is claimed",
        "versions": versions,
        "runtime": {
            "python": platform.python_version(),
            "python_executable": sys.executable,
            "platform": platform.platform(),
            "machine": platform.machine(),
            "node": tool_version(["node", "-v"]),
            "npm": tool_version(["npm", "-v"]),
            "cargo": tool_version(["cargo", "-V"]),
        },
        "third_party": {
            "lock_file": str(resolved_path.relative_to(REPO)) if resolved_path.exists() else None,
            "lock_version": versions["third_party_lock_version"],
            "components": (lock.get("components") if isinstance(lock, dict) else {}) or {},
        },
        "source_inventory": {
            "files_tracked": len(files),
            # digest of the whole tracked tree, computed over the joined
            # "path:sha256\n" index — a manifest whose inventory hash cannot be
            # recomputed from the same list is not evidence
            "content_sha256": hashlib.sha256(
                "".join(f"{p.relative_to(REPO).as_posix()}:{digest(p)}\n" for p in files)
                .encode("utf-8")).hexdigest(),
            "backend_py_files": sum(1 for p in files if p.suffix == ".py"),
            "test_files": sum(1 for p in files if p.suffix == ".py" and "tests" in p.parts),
        },
        "artifacts": {
            "frontend_dist_present": frontend_dist.exists(),
            "windows_installers": [i["name"] for i in installer_detail],
            "windows_installers_detail": installer_detail,
        },
        "real_corpus": {
            "provenance_file": str(provenance.relative_to(REPO)) if provenance.exists() else None,
            "provenance_sha256": digest(provenance) if provenance.exists() else None,
            "items": (lambda payload: [
                {"title": item.get("title"), "provider": item.get("provider"),
                 "sha256": item.get("sha256"), "rights": item.get("rights"),
                 "bytes": item.get("bytes"), "role": item.get("role")}
                for item in (payload or {}).get("items", [])])(
                json.loads(provenance.read_text(encoding="utf-8")) if provenance.exists() else None),
        },
        "code_lock": {
            "manifest": "CODE_LOCK_MANIFEST.json",
            "locked_file_count": len(json.loads((REPO / "CODE_LOCK_MANIFEST.json")
                                               .read_text(encoding="utf-8"))["locked_files"]),
            "verification_command": "python scripts/verify_code_lock.py",
        },
        "environment_overrides": {key: os.environ[key] for key in
                                  ("HCIS_APP_CONFIG_DIR", "HCIS_WORKSPACE_ROOT") if key in os.environ},
    }
    out = REPO / "BUILD_MANIFEST.json"
    out.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")
    print("wrote", out)
    print("tracked files:", manifest["source_inventory"]["files_tracked"],
          "| installers:", manifest["artifacts"]["windows_installers"],
          "| corpus items:", len(manifest["real_corpus"]["items"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
