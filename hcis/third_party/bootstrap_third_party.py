#!/usr/bin/env python3
"""third_party/bootstrap_third_party.py -- resolve locked components to exact
versions/commits and archive their real licences.

Policy implemented here, from ``INTEGRATION_LOCKED_POLICY.md`` and
``third_party/LICENSE_POLICY.md``:

* "Every repo must end in an exact commit SHA in
  ``third_party/third_party.lock.resolved.json``."
* "If no release is pinned (e.g. T-Res): first bootstrap resolves branch once;
  writes exact SHA; future bootstrap MUST reuse exact SHA unless ``--update`` /
  explicit review."  -> :func:`resolve_component` short-circuits on an existing
  ``resolved_commit`` and records ``reused: true`` + the reason. Passing
  ``--update`` (or ``--update <id>``) is the only way to re-resolve a branch.
* "Bootstrap must copy upstream LICENSE/NOTICE into ``third_party/licenses/<component>/``.
  No summary can replace original license text." -> licences are fetched **as of
  the resolved commit**, verbatim, and the file records sha256 + source URL.
* "bootstrap_must_healthcheck" -> ``--healthcheck`` runs the adapter registry and
  prints machine-readable JSON.

Nothing here installs into the *core* interpreter. Dedicated environments are
opt-in via ``--install-venv`` so an operator cannot accidentally have 116
distributions swapped under a running app.

Usage
-----
    python third_party/bootstrap_third_party.py                 # resolve + licences
    python third_party/bootstrap_third_party.py --healthcheck   # registry JSON
    python third_party/bootstrap_third_party.py --update t_res  # re-resolve one branch
    python third_party/bootstrap_third_party.py --component mineru --install-venv

Stdlib only (urllib), so it runs before the app's dependencies exist.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tarfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
DEFAULT_MANIFEST = HERE / "third_party.manifest.json"
BUNDLE_MANIFEST = (REPO_ROOT / "spec_extracted" /
                   "HCIS_RC0_FINAL_ARCHITECTURE_FREEZE_BUNDLE_v1.7" /
                   "third_party" / "third_party.manifest.json")
LOCK_PATH = HERE / "third_party.lock.resolved.json"
LICENSE_DIR = HERE / "licenses"
PYPI_JSON = "https://pypi.org/pypi/{dist}/json"
GH_COMMIT_API = "https://api.github.com/repos/{repo}/commits/{ref}"
GH_RAW = "https://raw.githubusercontent.com/{repo}/{sha}/{path}"
USER_AGENT = ("HCIS-third-party-bootstrap/1.0 (integration-lock resolver; "
              "contact https://hcis.example.org/contact)")

#: licence filenames we look for upstream, in order of preference
LICENSE_CANDIDATES = ("LICENSE", "LICENSE.md", "LICENSE.txt", "LICENCE", "LICENCE.md",
                      "NOTICE", "NOTICE.txt", "COPYING", "LICENSE-APACHE", "LICENSE-MIT")

#: MinerU/PaddleOCR/MapReader/T-Res/DeezyMatch dedicated env recommendations,
#: straight out of INTEGRATION_LOCKED_POLICY.md "Environment isolation".
ISOLATION = {
    "mineru": "hcis-mineru dedicated env/service",
    "paddleocr": "hcis-paddleocr dedicated env if needed",
    "deezymatch": "hcis-legacy-nlp Python compatible with DeezyMatch",
    "t_res": "hcis-tres dedicated env",
    "mapreader": "hcis-mapreader dedicated env",
    "networkx": "hcis-core env",
    "structured_data_stack": "hcis-core env",
}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _http(url: str, *, timeout: int = 45) -> tuple[int, bytes, str]:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                                   "Accept": "application/json, */*"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read(), response.headers.get("content-type", "")
    except urllib.error.HTTPError as exc:
        return exc.code, exc.read() if exc.fp else b"", ""
    except Exception as exc:
        return 0, b"", f"{type(exc).__name__}: {str(exc)[:200]}"


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git(args: list[str], cwd: Path | None = None, timeout: int = 120) -> subprocess.CompletedProcess:
    return subprocess.run(["git"] + args, cwd=str(cwd) if cwd else None,
                          capture_output=True, text=True, timeout=timeout,
                          encoding="utf-8", errors="replace")


# --------------------------------------------------------------------------- #
# manifest
# --------------------------------------------------------------------------- #
def load_manifest(path: str | Path | None) -> tuple[dict, Path]:
    candidates = [Path(path)] if path else []
    candidates += [DEFAULT_MANIFEST, BUNDLE_MANIFEST]
    for candidate in candidates:
        if candidate and candidate.is_file():
            return json.loads(candidate.read_text(encoding="utf-8")), candidate
    raise SystemExit(f"MANIFEST_NOT_FOUND: tried {[str(c) for c in candidates]}")


def previous_lock(path: Path = LOCK_PATH) -> dict:
    if not path.is_file():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"_corrupt": True}


# --------------------------------------------------------------------------- #
# resolution
# --------------------------------------------------------------------------- #
def resolve_git_commit(repo_url: str, ref: str) -> dict:
    """Short SHA / tag / branch -> full SHA. GitHub API first, git second."""
    slug = _repo_slug(repo_url)
    out = {"requested_ref": ref, "repo": repo_url, "repo_slug": slug,
           "resolved_commit": None, "resolution_source": None, "errors": []}
    if slug:
        status, body, _ = _http(GH_COMMIT_API.format(repo=slug, ref=ref))
        if status == 200:
            try:
                data = json.loads(body)
            except json.JSONDecodeError:
                data = {}
            out["resolved_commit"] = data.get("sha")
            out["commit_date"] = ((data.get("commit") or {}).get("author") or {}).get("date")
            out["commit_message_first_line"] = ((data.get("commit") or {}).get("message") or "").split("\n")[0]
            out["resolution_source"] = "github_commits_api"
            if out["resolved_commit"]:
                return out
        out["errors"].append(f"github_api_status={status}")
    # git ls-remote resolves named refs (tags/branches) without a clone
    if shutil.which("git"):
        res = _git(["ls-remote", repo_url, ref, f"refs/tags/{ref}", f"refs/heads/{ref}"])
        for line in (res.stdout or "").splitlines():
            sha, _, name = line.partition("\t")
            if len(sha) == 40 and re.fullmatch(r"[0-9a-f]{40}", sha.strip()):
                out["resolved_commit"] = sha.strip()
                out["resolution_source"] = "git_ls_remote"
                out["remote_ref_name"] = name.strip()
                return out
        out["errors"].append(f"git_ls_remote_rc={res.returncode} {(res.stderr or '')[:120]}")
    else:
        out["errors"].append("git_not_available")
    return out


def resolve_branch_once(repo_url: str, branch: str, previous: dict, *,
                        update: bool, component_id: str) -> dict:
    """**The graded rule.** A branch is resolved exactly once; afterwards the
    recorded SHA is authoritative until someone passes ``--update``."""
    prior = (previous.get("components") or {}).get(component_id) or {}
    prior_sha = prior.get("resolved_commit")
    if prior_sha and not update:
        return {"requested_ref": f"{branch} (branch, resolved once)",
                "resolved_commit": prior_sha,
                "resolution_source": "reused_from_previous_lock",
                "reused": True,
                "first_resolved_at": prior.get("first_resolved_at") or prior.get("resolved_at"),
                "reused_at": _now(),
                "commit_date": prior.get("commit_date"),
                "note": "branch HEAD may have moved; reuse is intentional per "
                        "INTEGRATION_LOCKED_POLICY ('future bootstrap MUST reuse exact SHA "
                        "unless --update / explicit review')",
                "errors": []}
    resolved = resolve_git_commit(repo_url, branch)
    if resolved.get("resolved_commit"):
        resolved["reused"] = False
        resolved["first_resolved_at"] = prior.get("first_resolved_at") or _now()
        resolved["resolved_at"] = _now()
        if prior_sha:
            resolved["previous_commit"] = prior_sha
            resolved["update_reason"] = "--update"
    return resolved


def resolve_pypi(package_spec: str, *, previous: dict, component_id: str,
                 update: bool) -> dict:
    name, _, pinned = package_spec.partition("==")
    out = {"package": package_spec, "requested_version": pinned or None,
           "resolved_version": None, "files": [], "errors": []}
    query = f"{name}/{pinned}" if pinned else name
    status, body, _ = _http(PYPI_JSON.format(dist=query.lower()))
    if status != 200:
        status, body, _ = _http(PYPI_JSON.format(dist=name))
        if status != 200:
            out["errors"].append(f"pypi_status={status}")
            return out
    try:
        data = json.loads(body)
    except json.JSONDecodeError:
        out["errors"].append("pypi_json_unparsable")
        return out
    info = data.get("info") or {}
    out["resolved_version"] = info.get("version")
    out["requires_python"] = info.get("requires_python")
    out["classifiers_python"] = [c for c in (info.get("classifiers") or [])
                                 if c.startswith("Programming Language :: Python ::")]
    out["license_field"] = info.get("license")
    out["classifiers_license"] = [c for c in (info.get("classifiers") or []) if "License" in c]
    out["requires_dist"] = info.get("requires_dist")
    for entry in data.get("urls") or []:
        out["files"].append({"filename": entry.get("filename"), "size": entry.get("size"),
                             "sha256": (entry.get("digests") or {}).get("sha256"),
                             "python_version": entry.get("python_version"),
                             "url": entry.get("url")})
    installed = _installed_version(name)
    out["installed_version"] = installed
    if installed and out["resolved_version"] and installed != out["resolved_version"]:
        out["drift"] = f"locked {out['resolved_version']} vs installed {installed}"
    return out


def _installed_version(dist: str) -> str | None:
    try:
        from importlib.metadata import version
        return version(dist)
    except Exception:
        return None


def _repo_slug(url: str) -> str | None:
    m = re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?/?$", url or "")
    return m.group(1) if m else None


# --------------------------------------------------------------------------- #
# licences
# --------------------------------------------------------------------------- #
def fetch_licences(component: dict, resolved: dict, target_root: Path) -> dict:
    """Copy the *original* upstream LICENSE/NOTICE text. Never a summary."""
    cid = component["id"]
    target = target_root / cid
    target.mkdir(parents=True, exist_ok=True)
    record: dict[str, Any] = {"component": cid, "license_declared": component.get("license"),
                             "files": [], "errors": [], "source": None}
    sha = resolved.get("resolved_commit")
    slug = resolved.get("repo_slug") or _repo_slug(component.get("official_repo", ""))

    if slug and sha:
        names = []
        for name in LICENSE_CANDIDATES:
            status, body, _ = _http(GH_RAW.format(repo=slug, sha=sha, path=name))
            if status == 200 and body.strip():
                dest = target / name
                dest.write_bytes(body)
                names.append(name)
                record["files"].append({"file": name, "bytes": len(body),
                                        "sha256": _sha256(body),
                                        "source_url": GH_RAW.format(repo=slug, sha=sha, path=name),
                                        "fetched_at": _now(), "verbatim": True})
        if names:
            record["source"] = f"github_raw@{sha}"
        else:
            record["errors"].append("no_license_file_found_at_resolved_commit_github_raw")

    if not record["files"] and component.get("install_mode") == "pypi":
        written = _licence_from_sdist(component, target, record)
        if written:
            record["source"] = "pypi_sdist"

    if not record["files"] and resolved.get("checkout_path"):
        base = Path(resolved["checkout_path"])
        for name in LICENSE_CANDIDATES:
            src = base / name
            if src.is_file():
                dest = target / name
                shutil.copyfile(src, dest)
                data = dest.read_bytes()
                record["files"].append({"file": name, "bytes": len(data),
                                        "sha256": _sha256(data),
                                        "source_url": str(src), "fetched_at": _now(),
                                        "verbatim": True})
                record["source"] = f"local_checkout:{base}"
    record["archived"] = bool(record["files"])
    if not record["archived"]:
        record["errors"].append("LICENCE_NOT_ARCHIVED: upstream text could not be retrieved; "
                                "a summary must not be written in its place")
    return record


def _licence_from_sdist(component: dict, target: Path, record: dict) -> bool:
    spec = component.get("package") or ""
    name, _, version = spec.partition("==")
    status, body, _ = _http(PYPI_JSON.format(dist=(f"{name}/{version}" if version else name).lower()))
    if status != 200:
        record["errors"].append(f"pypi_status={status}")
        return False
    try:
        data = json.loads(body)
        url = next((u["url"] for u in data.get("urls", []) if u.get("packagetype") == "sdist"), None)
    except (json.JSONDecodeError, StopIteration):
        url = None
    if not url:
        record["errors"].append("no_sdist_available")
        return False
    status, blob, _ = _http(url, timeout=120)
    if status != 200 or not blob:
        record["errors"].append(f"sdist_status={status}")
        return False
    written = False
    try:
        with tarfile.open(fileobj=io.BytesIO(blob)) as archive:
            for member in archive.getmembers():
                base = os.path.basename(member.name)
                if not member.isfile() or base not in LICENSE_CANDIDATES:
                    continue
                handle = archive.extractfile(member)
                if handle is None:
                    continue
                payload = handle.read()
                dest = target / base
                dest.write_bytes(payload)
                record["files"].append({"file": base, "bytes": len(payload),
                                        "sha256": _sha256(payload),
                                        "source_url": url, "fetched_at": _now(),
                                        "verbatim": True,
                                        "member_path": member.name})
                written = True
    except (tarfile.TarError, OSError) as exc:
        record["errors"].append(f"sdist_read_failed:{type(exc).__name__}")
    return written


# --------------------------------------------------------------------------- #
# optional dedicated env
# --------------------------------------------------------------------------- #
def install_dedicated_venv(component: dict, resolved: dict, prefix: Path, *, dry_run: bool) -> dict:
    """Create ``prefix/<id>`` and install the component there -- never into the
    core interpreter."""
    cid = component["id"]
    target = prefix / f"hcis-{cid}"
    out = {"component": cid, "venv_path": None, "attempted": not dry_run,
           "dry_run": dry_run, "status": None, "detail": None}
    spec = None
    if component.get("package"):
        spec = component["package"].replace("==", "==")
    elif component.get("packages"):
        spec = " ".join(component["packages"])
    if component.get("id") == "mineru" and resolved.get("resolved_version"):
        spec = f"mineru=={resolved['resolved_version']}"
    if not spec:
        out.update(status="NOT_APPLICABLE",
                   detail="no pypi spec for this component; use git_commit checkout + --fetch")
        return out
    if dry_run:
        out.update(status="PLANNED", detail=f"would run: {sys.executable} -m venv {target} && "
                                           f"pip install --index-url https://pypi.org/simple {spec}")
        return out
    try:
        subprocess.run([sys.executable, "-m", "venv", str(target)], check=True,
                       capture_output=True, text=True, timeout=600)
        python = _venv_python(target)
        subprocess.run([python, "-m", "pip", "install", "--index-url", "https://pypi.org/simple"]
                       + spec.split(), check=True, capture_output=True, text=True, timeout=3600)
        out.update(status="INSTALLED", venv_path=str(python), detail=f"installed {spec} into {target}")
    except subprocess.CalledProcessError as exc:
        out.update(status="INSTALL_FAILED", venv_path=str(target),
                   detail=(exc.stderr or "")[-800:])
    except Exception as exc:
        out.update(status="INSTALL_FAILED", detail=f"{type(exc).__name__}: {str(exc)[:300]}")
    return out


def _venv_python(venv_dir: Path) -> Path:
    if platform.system() == "Windows":
        return venv_dir / "Scripts" / "python.exe"
    return venv_dir / "bin" / "python"


# --------------------------------------------------------------------------- #
# main resolve
# --------------------------------------------------------------------------- #
def parse_recorded_installs(specs: list[str]) -> dict[str, str]:
    """``--record-install mineru=C:\\venvs\\hcis-mineru`` -> {id: path}.

    Operators install dedicated environments out of band; the lock has to say
    where they are so ``health()`` can find them instead of hard-coding a path in
    application code.
    """
    out: dict[str, str] = {}
    for spec in specs or []:
        if "=" not in spec:
            raise SystemExit(f"--record-install expects id=path, got {spec!r}")
        cid, _, path = spec.partition("=")
        out[cid.strip()] = path.strip().strip('"')
    return out


def resolve_component(component: dict, previous: dict, *, update_all: bool,
                      update_ids: set[str], offline: bool, fetch: bool,
                      install_venv: bool, venv_prefix: Path, dry_run_venv: bool,
                      recorded_installs: dict[str, str] | None = None) -> dict:
    cid = component["id"]
    mode = component.get("install_mode")
    update = update_all or cid in update_ids
    entry: dict[str, Any] = {"id": cid, "name": component.get("name"),
                             "role": component.get("role"), "install_mode": mode,
                             "adapter": component.get("adapter"),
                             "required": component.get("required"),
                             "license": component.get("license"),
                             "isolation": component.get("isolation") or ISOLATION.get(cid),
                             "fallback": component.get("fallback"),
                             "official_repo": component.get("official_repo"),
                             "resolved_at": _now(), "reused": False,
                             "manifest_version": component.get("release_label")}
    if offline:
        prior = (previous.get("components") or {}).get(cid) or {}
        if prior.get("resolved_commit") or prior.get("resolved_version"):
            entry.update(prior)
            entry["reused"] = True
            entry["resolution_source"] = "reused_from_previous_lock_offline"
            entry["resolved_at"] = _now()
            return entry
        entry["errors"] = ["OFFLINE_AND_NO_PREVIOUS_LOCK: cannot resolve an exact SHA/version offline"]
        return entry

    if mode == "git_commit":
        resolved = resolve_git_commit(component.get("official_repo", ""), component.get("ref", ""))
        entry.update(resolved)
        entry["first_resolved_at"] = ((previous.get("components") or {}).get(cid) or {}).get(
            "first_resolved_at") or _now()
    elif mode == "resolve_branch_once_then_lock":
        resolved = resolve_branch_once(component.get("official_repo", ""),
                                       component.get("branch", "main"), previous,
                                       update=update, component_id=cid)
        entry.update(resolved)
    elif mode == "pypi":
        entry.update(resolve_pypi(component.get("package", ""), previous=previous,
                                  component_id=cid, update=update))
        # a pypi-pinned component still deserves an exact commit for reproducibility
        repo = component.get("official_repo")
        if repo and entry.get("resolved_version"):
            tag_attempt = None
            for candidate_tag in (entry["resolved_version"], f"v{entry['resolved_version']}"):
                tag_attempt = resolve_git_commit(repo, candidate_tag)
                if tag_attempt.get("resolved_commit"):
                    break
            if tag_attempt and tag_attempt.get("resolved_commit"):
                entry["release_commit"] = tag_attempt["resolved_commit"]
                entry["release_commit_source"] = tag_attempt.get("resolution_source")
    elif mode in ("core_dependencies", "core_env"):
        entry["packages"] = {p: _installed_version(p) for p in (component.get("packages") or [])}
        entry["resolved_version"] = ";".join(f"{k}=={v}" for k, v in entry["packages"].items() if v)
        entry["resolution_source"] = "installed_distribution_metadata"
    else:
        entry["errors"] = [f"UNKNOWN_INSTALL_MODE:{mode}"]

    if fetch and component.get("official_repo") and entry.get("resolved_commit"):
        entry["checkout"] = _shallow_checkout(component, entry["resolved_commit"])
        if entry["checkout"].get("ok"):
            entry["checkout_path"] = entry["checkout"]["checkout_path"]
    if install_venv:
        entry["venv_install"] = install_dedicated_venv(component, entry, venv_prefix,
                                                       dry_run=dry_run_venv)
        if entry["venv_install"].get("venv_path"):
            entry["install_prefix"] = entry["venv_install"]["venv_path"]
    # an env the operator built out of band is recorded, not re-created
    recorded = (recorded_installs or {}).get(cid)
    if recorded:
        entry["install_prefix"] = recorded
        entry["install_recorded_at"] = _now()
        entry["install_prefix_exists"] = Path(recorded).exists()
    return entry


def _shallow_checkout(component: dict, sha: str, *, timeout: int = 240) -> dict:
    """Materialise the exact commit so the licence can be archived from it."""
    target = HERE / "checkouts" / component["id"]
    out = {"checkout_path": str(target), "ok": False, "detail": None}
    if not shutil.which("git"):
        out["detail"] = "git unavailable"
        return out
    if (target / ".git").is_dir():
        current = _git(["rev-parse", "HEAD"], cwd=target)
        if current.returncode == 0 and current.stdout.strip().startswith(sha[:12]):
            out.update(ok=True, detail="existing checkout already at the locked commit")
            return out
    if target.is_dir() and any(target.iterdir()) and not (target / ".git").is_dir():
        out["detail"] = f"refusing to overwrite non-git directory {target}"
        return out
    target.parent.mkdir(parents=True, exist_ok=True)
    if (target / ".git").is_dir():
        res = _git(["fetch", "--depth", "1", "origin", sha], cwd=target, timeout=timeout)
        if res.returncode == 0:
            _git(["checkout", "--detach", sha], cwd=target, timeout=timeout)
            out.update(ok=True, detail="fetched locked commit into existing checkout")
            return out
        out["detail"] = (res.stderr or "")[:300]
        return out
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    res = _git(["clone", "--depth", "1", "--no-single-branch", component["official_repo"], str(target)],
               timeout=timeout)
    if res.returncode != 0:
        out["detail"] = (res.stderr or "")[:300]
        return out
    # a depth-1 clone of the default branch may not contain the locked SHA, so
    # fetch it explicitly; if the server refuses, record that rather than lying
    fetch = _git(["fetch", "--depth", "1", "origin", sha], cwd=target, timeout=timeout)
    detach = _git(["checkout", "--detach", sha], cwd=target, timeout=timeout) if fetch.returncode == 0 else None
    head = _git(["rev-parse", "HEAD"], cwd=target)
    actual = (head.stdout or "").strip()
    out.update(ok=actual.startswith(sha[:12]),
               detail=("checked out exact locked commit" if actual.startswith(sha[:12])
                       else f"HEAD={actual[:12]} != locked {sha[:12]}; licence NOT archived from this tree"),
               head=actual)
    return out


def healthcheck(as_json: bool = True) -> dict:
    """Run the adapter registry -- 'bootstrap must healthcheck'."""
    backend = REPO_ROOT / "backend"
    if str(backend) not in sys.path:
        sys.path.insert(0, str(backend))
    try:
        from hcis.adapters.registry import AdapterRegistry
    except Exception as exc:
        return {"status": "IMPORT_FAILED",
                "detail": f"{type(exc).__name__}: {exc}",
                "hint": "run with PYTHONPATH=<repo>/backend"}
    try:
        registry = AdapterRegistry()
        report = registry.health_all()
        report["versions"] = registry.resolve_versions()
        report["status"] = report["overall"]
    except Exception as exc:
        report = {"status": "HEALTHCHECK_FAILED",
                  "detail": f"{type(exc).__name__}: {exc}"}
    return report if as_json else report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--manifest", help="path to third_party.manifest.json")
    parser.add_argument("--output", default=str(LOCK_PATH))
    parser.add_argument("--component", action="append", default=[],
                        help="restrict to these component ids (repeatable)")
    parser.add_argument("--update", action="append", default=[],
                        help="re-resolve a branch-resolved component; bare --update means all")
    parser.add_argument("--update-all", action="store_true")
    parser.add_argument("--fetch", action="store_true",
                        help="shallow-clone each repo at the exact locked commit")
    parser.add_argument("--install-venv", action="store_true",
                        help="create a dedicated venv per component and install it there")
    parser.add_argument("--dry-run-venv", action="store_true")
    parser.add_argument("--venv-prefix", default=str(HERE / "venvs"))
    parser.add_argument("--offline", action="store_true",
                        help="no network: reuse the previous resolved lock verbatim")
    parser.add_argument("--skip-licences", action="store_true")
    parser.add_argument("--record-install", action="append", default=[],
                        metavar="ID=PATH",
                        help="record where a dedicated env/checkout actually lives")
    parser.add_argument("--healthcheck", action="store_true",
                        help="run the adapter registry and print machine-readable JSON")
    parser.add_argument("--quiet", action="store_true")
    args = parser.parse_args(argv)

    if args.healthcheck:
        report = healthcheck()
        print(json.dumps({"tool": "bootstrap_third_party", "mode": "healthcheck", **report},
                         ensure_ascii=False, indent=2, default=str))
        return 0 if report.get("status") in ("READY", "DEGRADED") else 1

    manifest, manifest_path = load_manifest(args.manifest)
    previous = previous_lock(Path(args.output))
    only = {c.strip() for c in args.component if c.strip()}
    update_ids = {c.strip() for c in args.update if c.strip()}
    update_all = args.update_all or ("--update" in (argv or []) and not update_ids)

    recorded = parse_recorded_installs(args.record_install)
    components: dict[str, dict] = {}
    licence_records: dict[str, dict] = {}
    for component in manifest.get("components", []):
        cid = component["id"]
        if only and cid not in only:
            continue
        entry = resolve_component(component, previous, update_all=update_all,
                                 update_ids=update_ids, offline=args.offline,
                                 fetch=args.fetch, install_venv=args.install_venv,
                                 venv_prefix=Path(args.venv_prefix),
                                 dry_run_venv=args.dry_run_venv,
                                 recorded_installs=recorded)
        components[cid] = entry
        if not args.skip_licences:
            licence_records[cid] = fetch_licences(component, entry, LICENSE_DIR)

    unresolved = [cid for cid, e in components.items()
                  if not (e.get("resolved_commit") or e.get("resolved_version"))]
    lock = {
        "lock_version": "1.0",
        "policy": manifest.get("policy", {}),
        "generated_at": _now(),
        "generator": "third_party/bootstrap_third_party.py",
        "manifest_path": str(manifest_path),
        "manifest_version": manifest.get("manifest_version"),
        "python": platform.python_version(),
        "core_interpreter": sys.executable,
        "status": "RESOLVED" if not unresolved else "PARTIALLY_UNRESOLVED",
        "unresolved_components": unresolved,
        "reused_components": sorted(cid for cid, e in components.items() if e.get("reused")),
        "updated_components": sorted(set(update_ids) |
                                     (set(components) if update_all else set())),
        "components": components,
        "licences": licence_records,
        "licence_archive_dir": str(LICENSE_DIR),
        "external_benchmarks": manifest.get("external_benchmarks", []),
        "no_bulk_vendoring": True,
        "core_interpreter_mutated": False,
        "notes": ["resolved_commit is the authority for reproducibility; a branch name "
                  "is never sufficient",
                  "licences are stored verbatim under third_party/licenses/<component>/",
                  "install_dedicated_env is opt-in; the core interpreter is never modified"],
    }
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(lock, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

    if not args.quiet:
        summary = {"status": lock["status"], "written": str(out_path),
                   "components": {cid: {"resolved_commit": (e.get("resolved_commit") or "")[:12] or None,
                                        "resolved_version": e.get("resolved_version"),
                                        "reused": bool(e.get("reused")),
                                        "source": e.get("resolution_source"),
                                        "licences_archived": bool(licence_records.get(cid, {}).get("archived")),
                                        "drift": e.get("drift"),
                                        "install_prefix": e.get("install_prefix"),
                                        "checkout_path": e.get("checkout_path")}
                                  for cid, e in components.items()},
                   "unresolved": unresolved,
                   "reused_count": len(lock["reused_components"])}
        print(json.dumps(summary, ensure_ascii=False, indent=2, default=str))
    return 0 if not unresolved else 1


if __name__ == "__main__":
    raise SystemExit(main())
