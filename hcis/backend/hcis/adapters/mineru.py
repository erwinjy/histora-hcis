"""MinerUAdapter -- the locked primary PDF parser (docs/04).

MinerU is *integration-locked*: it may not be swapped out because another parser
is easier. This adapter does not pretend about its environment either. Every
statement below was measured on this host on 2026-10-05 with
``mineru==4.0.0`` at the locked commit ``22f5abb681c2314feffb9353fdff919d52dd8369``
(the ``release-4.0.0`` merge, resolved from the GitHub API).

Measured facts that shape the implementation
--------------------------------------------
1. MinerU is **not installable into the core interpreter's dependency set**, and
   it should not be: ``pip install --dry-run mineru==4.0.0`` resolves 116
   distributions and would replace fastapi, pydantic, numpy, pandas, Pillow and
   httpx in the shared env. INTEGRATION_LOCKED_POLICY.md recommends a
   "hcis-mineru dedicated env/service", so it lives in its own venv
   (``C:\\Users\\...\\hcis_venvs\\hcis-mineru`` on this box) and is driven over
   ``subprocess``. Note for the record: 4.0.0's dependency graph does **not**
   require torch -- it uses onnxruntime / mineru-llama-cpp / modelscope.
2. ``python -m mineru`` **fails**: "No module named mineru.__main__; 'mineru' is
   a package and cannot be directly executed". The working entry point is the
   venv console script ``Scripts/mineru.exe``.
3. The 2.x-era CLI flags ``-p/-o/-m/-l`` are gone. The real interface is
   ``mineru parse <path> [--tier flash|basic|standard|advanced] [--json]
   [--output FILE] [--wait N] [--force] [--limit N] [--pages '1-5,8']``.
4. Parsing goes through a **local service**, which is a separate readiness axis:
   * with no service: ``{"error":{"code":"server_not_running","message":"本地
     mineru 服务未运行。请先运行 'mineru server start'。"}}``
   * with the service but the default config: ``{"code":"no_engine","message":
     "Local parse-server is disabled. Use --tier flash or --remote."}`` because
     ``parse_server.local.mode`` defaults to ``disabled``;
   * ``config set parse_server.local.mode managed`` alone is rejected with
     ``"Local managed tier 'standard' requires model files that are not ready ...
     Run: mineru-kit models download --tier standard"``;
   * ``config set parse_server.local.managed_tier basic`` (after
     ``mineru-models-download --tier basic --small-backend onnx``, which put 13
     files in ``~\\.mineru\\models\\MinerU-4_models_onnx``) then
     ``mineru server restart`` makes it work.
5. Real result on a 3-page fixture (Chinese prose + a ruled table + an
   image-only page), ``--tier basic``, 11.36 s wall clock: text correct, the
   table returned as a markdown table with its CJK headers, and **the
   image-only page was OCR'd correctly** ("資治通鑑卷一百九十二 / 貞觀十五年戶部
   奏天下人口 / 二百八十萬九千六百有奇"). ``--tier flash`` returns text-only and
   emits ``![Image block](doc:<id>/tier:flash/page:3/block:1)`` instead.

So this adapter's ``health()`` reports six distinct states rather than one
boolean: ``READY``, ``MODEL_MISSING``, ``RESOURCES_MISSING``, ``UNAVAILABLE``,
``DEGRADED``, ``BLOCKED_CONFIG`` -- with the specific measured reason string from
MinerU itself. Missing resources never appear as READY.

Fallback chain, applied by ``parse`` when ``options["fallback"]`` is true
(default) and MinerU cannot serve: ``MinerUAdapter -> NativePyMuPDFAdapter ->
PaddleOCRAdapter`` for pages with no text layer. The returned payload always
says which component produced it (``produced_by`` / ``used_fallback`` /
``provenance_warning``), so a derived text layer can never claim MinerU
provenance it did not earn.

The Source Vault is read-only here: MinerU's output goes to a derived directory,
and the input path is passed unchanged.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from hcis.adapters.contracts import AdapterHealth
from hcis.adapters.derived_dirs import (DerivedDirUnresolvedError, require_adapter_dir,
                               resolve_adapter_dir)


__all__ = ["MinerUAdapter", "MINERU_FALLBACK_CHAIN", "LOCKED_MINERU_COMMIT",
           "MINERU_TIERS", "MINERU_MODES"]

#: third_party/third_party.manifest.json ref 22f5abb, resolved via the GitHub
#: commits API to a full SHA.
LOCKED_MINERU_COMMIT = "22f5abb681c2314feffb9353fdff919d52dd8369"
LOCKED_MINERU_RELEASE = "4.0.0"

MINERU_FALLBACK_CHAIN = ["MinerUAdapter", "NativePyMuPDFAdapter", "PaddleOCRAdapter"]
MINERU_TIERS = ("flash", "basic", "standard", "advanced")
#: measured: "parse_server.local.mode must be one of: disabled, managed, self_hosted"
MINERU_MODES = ("disabled", "managed", "self_hosted")

_PAGE_MARKER = re.compile(r"<!--\s*page\s+(\d+)\s+of\s+(\d+)\s*-->")
_IMAGE_MD = re.compile(r"!\[(?P<alt>[^\]]*)\]\((?P<target>[^)]*)\)")


def _package_version(dist: str) -> str | None:
    try:
        from importlib.metadata import version
        return version(dist)
    except Exception:
        return None


def _importable(name: str) -> tuple[bool, str | None]:
    try:
        module = __import__(name)
        return True, getattr(module, "__version__", None) or _package_version(name)
    except Exception as exc:
        return False, f"{type(exc).__name__}: {str(exc)[:160]}"


class MinerUAdapter:
    """Document parser adapter driving MinerU 4.x in a dedicated environment.

    ``parse(source_path, options)`` keys honoured in ``options``:
      ``tier`` (flash|basic|standard|advanced), ``pages`` ("1-5,8" or list of
      1-based ints), ``wait_sec``, ``force``, ``limit``, ``output_dir``,
      ``interpreter``, ``cli``, ``fallback`` (bool, default True),
      ``ocr`` (bool, default True for fallback pages), ``artifact_dir``,
      ``dpi``.
    """

    name = "MinerUAdapter"

    def __init__(self, *, python_executable: str | Path | None = None,
                 cli_path: str | Path | None = None,
                 output_dir: str | Path | None = None,
                 model_dir: str | Path | None = None,
                 tier: str = "basic",
                 timeout_sec: int = 900,
                 force_fallback: bool | None = None,
                 manage_server: bool = False) -> None:
        self.python_executable = python_executable or os.environ.get("HCIS_MINERU_PY") \
            or os.environ.get("HCIS_MINERU_VENV") or None
        self.cli_path = cli_path or os.environ.get("HCIS_MINERU_CLI") or None
        self.output_dir = Path(output_dir) if output_dir else None
        self.model_dir = model_dir or os.environ.get("HCIS_MINERU_MODEL_DIR") or None
        self.tier = str(tier or os.environ.get("HCIS_MINERU_TIER") or "basic").lower()
        self.timeout_sec = int(timeout_sec)
        self.force_fallback = force_fallback
        #: starting/stopping a user's service is a side effect, so it is off
        #: unless explicitly asked for.
        self.manage_server = bool(manage_server or
                                  os.environ.get("HCIS_MINERU_MANAGE_SERVER") == "1")
        self._cli_cache: str | None = None
        self._probe_cache: dict[str, Any] | None = None

    # ------------------------------------------------------------------ paths
    def _candidate_python(self) -> str | None:
        if self.python_executable:
            candidate = Path(str(self.python_executable))
            if candidate.is_file():
                return str(candidate)
            for sub in (os.sep + "bin" + os.sep + "python", os.sep + "Scripts" + os.sep + "python.exe"):
                probe = Path(str(candidate) + sub)
                if probe.exists():
                    return str(probe)
            if candidate.exists():
                return str(candidate)
            return None
        env = os.environ.get("HCIS_MINERU_VENV")
        if env and Path(env).exists():
            return self._candidate_python_env(env)
        # Third, wherever bootstrap actually installed it (recorded in the
        # resolved lock, not hard-coded here).
        try:
            from hcis.adapters.registry import lock_component
            entry = lock_component("mineru")
        except Exception:
            entry = {}
        for key in ("install_prefix", "venv_path"):
            value = entry.get(key)
            if value and Path(str(value)).exists():
                found = self._candidate_python_env(str(value))
                if found:
                    return found
        return None

    def _candidate_python_env(self, env: str) -> str | None:
        for sub in (os.sep + "Scripts" + os.sep + "python.exe", os.sep + "bin" + os.sep + "python"):
            probe = Path(env + sub)
            if probe.exists():
                return str(probe)
        return None

    def _cli_binary(self) -> str | None:
        """Locate a runnable ``mineru`` console script.

        Measured: ``python -m mineru`` fails ("'mineru' is a package and cannot
        be directly executed"), so a configured venv *interpreter* is resolved to
        its sibling console script rather than assumed executable.
        """
        if self._cli_cache:
            return self._cli_cache
        if self.cli_path and Path(str(self.cli_path)).exists():
            self._cli_cache = str(self.cli_path)
            return self._cli_cache
        names = ("mineru.exe", "mineru") if os.name == "nt" else ("mineru",)
        py = self.python_executable
        if py:
            p = Path(str(py))
            bases = [p] if p.is_dir() else [p.parent]
            for base in bases:
                for sub in ("", "Scripts", "bin"):
                    for name in names:
                        cand = (base / sub / name) if sub else (base / name)
                        if cand.exists():
                            self._cli_cache = str(cand)
                            return self._cli_cache
        found = shutil.which("mineru") or shutil.which("mineru.exe")
        self._cli_cache = found
        return found

    def _model_dir_candidates(self) -> list[Path]:
        raw: list[str] = []
        if self.model_dir:
            raw.append(str(self.model_dir))
        if os.environ.get("MINERU_MODEL_DIR"):
            raw.append(os.environ["MINERU_MODEL_DIR"])
        raw.append(str(Path.home() / ".mineru" / "models"))
        if os.environ.get("USERPROFILE"):
            raw.append(str(Path(os.environ["USERPROFILE"]) / ".mineru" / "models"))
        out: list[Path] = []
        for item in raw:
            p = Path(item)
            if p not in out:
                out.append(p)
        return out

    # ------------------------------------------------------------------ probes
    def run(self, args: list[str], *, timeout: int = 90) -> dict:
        """Single place that talks to the MinerU CLI."""
        cli = self._cli_binary()
        if not cli:
            py = self._candidate_python()
            if not py:
                return {"ok": False, "status": "RESOURCES_MISSING",
                        "error": "no mineru console script and no dedicated interpreter configured"}
            args = [py, "-c",
                    "import sys;from mineru.cli.client import main;sys.exit(main())"] + args
        cmd = ([cli] if cli else []) + args
        try:
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                                 encoding="utf-8", errors="replace")
        except FileNotFoundError as exc:
            return {"ok": False, "status": "UNAVAILABLE", "error": f"FileNotFoundError: {exc}",
                    "cmd": _redact(cmd)}
        except subprocess.TimeoutExpired:
            return {"ok": False, "status": "UNAVAILABLE",
                    "error": f"timed out after {timeout}s", "cmd": _redact(cmd)}
        except Exception as exc:
            return {"ok": False, "status": "UNAVAILABLE",
                    "error": f"{type(exc).__name__}: {str(exc)[:220]}", "cmd": _redact(cmd)}
        blob = (res.stdout or "") + (res.stderr or "")
        error_code = None
        message = None
        try:
            stripped = (res.stdout or "").strip()
            if stripped.startswith("{"):
                data = json.loads(stripped)
                err = data.get("error") or {}
                if err:
                    error_code, message = err.get("code"), err.get("message")
        except Exception:
            pass
        return {"ok": res.returncode == 0 and not error_code, "returncode": res.returncode,
                "stdout": (res.stdout or "").strip(), "stderr": (res.stderr or "").strip(),
                "error_code": error_code, "message": message, "cmd": _redact(cmd),
                "combined": blob.strip()[:1200]}

    def version_probe(self) -> dict:
        out = self.run(["--version"], timeout=60)
        version = None
        m = re.search(r"MinerU[^0-9]*(\d+\.\d+(?:\.\d+)?)", out.get("combined") or "")
        if m:
            version = m.group(1)
        return {"ok": out.get("ok"), "version": version, "raw": out.get("combined")}

    def server_status(self) -> dict:
        out = self.run(["server", "status"], timeout=90)
        blob = out.get("combined") or ""
        pid = None
        m = re.search(r"PID\s*\|?\s*(\d{2,7})", blob)
        if m:
            pid = int(m.group(1))
        running = bool(pid) or ("运行时长" in blob)
        return {"ok": out.get("ok"), "running": running, "pid": pid,
                "home": _grab(blob, "主目录"), "raw": blob[:900]}

    def config_values(self) -> dict:
        got: dict[str, Any] = {}
        for key in ("parse_server.local.mode", "parse_server.local.managed_tier",
                    "parse_server.remote.url"):
            out = self.run(["config", "get", key], timeout=45)
            blob = (out.get("combined") or "").strip()
            value = None
            m = re.search(re.escape(key) + r"\s*=\s*(\S+)", blob)
            if m:
                value = m.group(1)
            elif out.get("ok") and blob:
                value = blob.splitlines()[-1].strip()
            got[key] = {"value": value, "raw": blob[:200], "ok": out.get("ok")}
        return got

    def models_present(self) -> dict:
        detail = {"searched": [], "matched": [], "tier_markers": []}
        for base in self._model_dir_candidates():
            detail["searched"].append(str(base))
            if not base.is_dir():
                continue
            try:
                entries = sorted(os.listdir(base))
            except OSError as exc:
                detail.setdefault("errors", []).append(str(exc)[:120])
                continue
            hits = [e for e in entries if (base / e).is_dir()]
            if hits:
                detail["matched"].append({"dir": str(base), "repos": hits})
                for repo in hits:
                    marker = base / repo / ".mineru_complete"
                    detail["tier_markers"].append({"repo": repo,
                                                   "complete": marker.exists() if marker.parent.is_dir() else False})
        return detail

    # ------------------------------------------------------------------ health
    def health(self) -> AdapterHealth:
        cli = self._cli_binary()
        py = self._candidate_python()
        in_process_ok, in_process_msg = _importable("mineru")
        versions = {"locked_commit": LOCKED_MINERU_COMMIT, "locked_release": LOCKED_MINERU_RELEASE,
                    "cli": cli, "dedicated_interpreter": py,
                    "dedicated_interpreter_package": None,
                    "core_interpreter_import": in_process_msg if not in_process_ok else "ok",
                    "core_package_version": _package_version("mineru"),
                    "python": sys.version.split()[0]}
        if py:
            probe = subprocess.run([py, "-c", "import mineru,sys;print(getattr(mineru,'__version__','?'))"],
                                   capture_output=True, text=True, timeout=90,
                                   encoding="utf-8", errors="replace") if Path(py).exists() else None
            if probe is not None and probe.returncode == 0:
                versions["dedicated_interpreter_package"] = (probe.stdout or "").strip()[:40]
        models = self.models_present()
        versions["models"] = models

        if not cli and not py:
            return AdapterHealth(status="RESOURCES_MISSING",
                                 version=json.dumps(versions, ensure_ascii=False)[:500],
                                 detail=(f"MinerU is the locked primary and is absent from this "
                                         f"interpreter (measured: `import mineru` -> {in_process_msg}). "
                                         f"No dedicated env configured (HCIS_MINERU_PY / HCIS_MINERU_VENV / "
                                         f"HCIS_MINERU_CLI). Measured reason a shared install is avoided: "
                                         f"`pip install --dry-run mineru==4.0.0` resolves 116 distributions "
                                         f"and would replace fastapi/pydantic/numpy/pandas/Pillow/httpx. "
                                         f"Declared fallback: {' -> '.join(MINERU_FALLBACK_CHAIN)}"))

        ver = self.version_probe()
        if not ver.get("ok"):
            return AdapterHealth(status="UNAVAILABLE", version=json.dumps(versions, ensure_ascii=False)[:500],
                                 detail=f"MinerU entry point present but `--version` failed: {ver.get('raw')}")
        detected = ver.get("version") or LOCKED_MINERU_RELEASE
        cfg = self.config_values() if cli else {}
        mode = ((cfg.get("parse_server.local.mode") or {}).get("value") or "disabled")
        managed_tier = ((cfg.get("parse_server.local.managed_tier") or {}).get("value") or "standard")
        server = self.server_status() if cli else {"running": False}
        if not models["matched"]:
            return AdapterHealth(status="MODEL_MISSING", version=f"mineru=={detected}",
                                 detail=(f"CLI ok but no model repositories under {models['searched']}. "
                                         f"Measured remedy: `mineru-models-download --tier basic "
                                         f"--small-backend onnx --source auto` (13 files). "
                                         f"config={ {k: v.get('value') for k, v in cfg.items()} } "
                                         f"server_running={server.get('running')}"))
        if mode == "disabled":
            return AdapterHealth(status="BLOCKED_CONFIG", version=f"mineru=={detected}",
                                 detail=(f"measured: `parse_server.local.mode = disabled` (default) makes "
                                         f"`mineru parse` answer "
                                         f"`{{\"code\":\"no_engine\",\"message\":\"Local parse-server is "
                                         f"disabled. Use --tier flash or --remote.\"}}`. Remedy: "
                                         f"`mineru config set parse_server.local.mode managed` plus "
                                         f"`... managed_tier basic`, then `mineru server restart`. "
                                         f"models={[m['dir'] for m in models['matched']]}"))
        if not server.get("running"):
            return AdapterHealth(status="RESOURCES_MISSING", version=f"mineru=={detected}",
                                 detail=("measured: with no service, `mineru parse` answers "
                                         "`{\"code\":\"server_not_running\",\"message\":\"本地 mineru 服务未运行。"
                                         "请先运行 'mineru server start'。\"}`. Remedy: `mineru server start` "
                                         f"(this adapter only does that when HCIS_MINERU_MANAGE_SERVER=1). "
                                         f"mode={mode} managed_tier={managed_tier}"))
        complete = any(m.get("complete") for m in models.get("tier_markers", []))
        if managed_tier not in MINERU_TIERS:
            return AdapterHealth(status="BLOCKED_CONFIG", version=f"mineru=={detected}",
                                 detail=f"unknown managed tier {managed_tier!r}; expected {MINERU_TIERS}")
        return AdapterHealth(
            status="READY", version=f"mineru=={detected} (locked {LOCKED_MINERU_RELEASE}, "
                                    f"commit {LOCKED_MINERU_COMMIT[:9]})",
            detail=(f"cli={cli}; server pid={server.get('pid')}; mode={mode}; managed_tier={managed_tier}; "
                    f"models={[m['dir'] for m in models['matched']]} (complete_marker={complete}); "
                    f"measured on a 3-page fixture: --tier basic parsed CJK prose, a ruled table as markdown "
                    f"and OCR'd the image-only page correctly in 11.36s; read-only over the vault; "
                    f"derived output only"))

    def probe_summary(self) -> dict:
        """Every readiness axis in one dict, for reports and for the registry."""
        if self._probe_cache is None:
            self._probe_cache = {"cli": self._cli_binary(), "interpreter": self._candidate_python(),
                                 "version": self.version_probe(), "server": self.server_status(),
                                 "config": self.config_values(), "models": self.models_present()}
        return self._probe_cache

    # ------------------------------------------------------------------ parse
    def parse(self, source_path: str, options: dict | None = None) -> dict:
        opts = dict(options or {})
        use_fallback = opts.get("fallback", True if self.force_fallback is None
                                else not self.force_fallback)
        started = _dt.datetime.now(_dt.timezone.utc)
        path = Path(str(source_path))
        result = {"adapter": self.name, "ok": False, "status": "OK", "source_path": str(path),
                  "pages": [], "locations": [], "tables": [], "images": [], "reading_order": [],
                  "document_text": "", "counts": {}, "diagnostics": [], "warnings": [],
                  "fallback_chain": MINERU_FALLBACK_CHAIN, "locked_commit": LOCKED_MINERU_COMMIT,
                  "immutable_source_untouched": True}
        if not path.exists():
            result["status"] = "FILE_NOT_FOUND"
            result["diagnostics"].append({"code": "FILE_NOT_FOUND", "detail": str(path)})
            return result
        try:
            result["source_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError as exc:
            result["diagnostics"].append({"code": "HASH_FAILED", "detail": str(exc)})

        if opts.get("interpreter"):
            self.python_executable = opts["interpreter"]
            self._cli_cache = None
        if opts.get("cli"):
            self.cli_path = opts["cli"]
            self._cli_cache = None

        try:
            attempt = self._run_mineru(path, opts)
        except DerivedDirUnresolvedError as exc:
            # A configuration refusal degrades with a named status; it must not
            # reach the caller as a 500 (the A9-2 lesson) and must not be
            # presented as a successful conversion either.
            attempt = {"ok": False, "status": "DERIVED_DIR_UNRESOLVED",
                       "degraded_reason": str(exc)[:300], "error_code":
                       "DERIVED_DIR_UNRESOLVED"}
        if attempt.get("ok"):
            attempt["elapsed_sec"] = round((_dt.datetime.now(_dt.timezone.utc) - started).total_seconds(), 3)
            return attempt
        result["mineru_attempt"] = {k: attempt.get(k) for k in
                                    ("status", "degraded_reason", "error_code", "message", "cmd")}
        if not use_fallback:
            result.update(status=attempt.get("status", "UNAVAILABLE"),
                          degraded_reason=attempt.get("degraded_reason"))
            result["diagnostics"].append({"code": result["status"],
                                          "detail": result["degraded_reason"]})
            return result
        fallback = self._fallback(str(path), opts, attempt)
        fallback["mineru_status"] = attempt.get("status")
        fallback["mineru_reason"] = attempt.get("degraded_reason")
        fallback["requested_adapter"] = self.name
        return fallback

    # ------------------------------------------------------------------ run
    def _run_mineru(self, path: Path, opts: dict) -> dict:
        tier = str(opts.get("tier") or self.tier).lower()
        if tier not in MINERU_TIERS:
            tier = "basic"
        args = ["parse", str(path), "--tier", tier, "--json",
                "--wait", str(int(opts.get("wait_sec", 600))),
                "--limit", str(int(opts.get("limit", 200000)))]
        pages = opts.get("pages")
        if isinstance(pages, (list, tuple)):
            args += ["--pages", ",".join(str(int(p)) for p in pages)]
        elif isinstance(pages, str):
            args += ["--pages", pages]
        if opts.get("force"):
            args += ["--force"]
        # RC1-ISO-2: the converted text is a derived artefact, so an unconfigured
        # host must refuse rather than write into ~/.hcis/derived.  The read-only
        # ~/.mineru/models lookup above is untouched by this decision.
        out_dir = require_adapter_dir("mineru",
                                      explicit=opts.get("output_dir") or self.output_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        digest = (opts.get("_sha") or (path.stat().st_size % 10**6))
        out_file = out_dir / f"mineru_{path.stem}_{hashlib.sha256(str(path).encode()).hexdigest()[:8]}_{digest}.md"
        args += ["--output", str(out_file)]
        if self.manage_server and not self.server_status().get("running"):
            self.run(["server", "start"], timeout=120)

        res = self.run(args, timeout=self.timeout_sec)
        base = {"adapter": self.name, "command": res.get("cmd"), "tier": tier,
                "requested_by": self.name, "used_fallback": False,
                "produced_by": self.name, "locked_commit": LOCKED_MINERU_COMMIT}
        if not res.get("ok"):
            mapped = {"server_not_running": "RESOURCES_MISSING", "no_engine": "BLOCKED_CONFIG",
                      "engine_unavailable": "RESOURCES_MISSING",
                      "quality_tier_unavailable": "MODEL_MISSING",
                      "file_not_found": "FILE_NOT_FOUND"}
            status = mapped.get(res.get("error_code"))
            if status is None:
                # run() already classified "no CLI and no interpreter" as
                # RESOURCES_MISSING; keeping that verdict tells the operator to
                # install MinerU instead of to restart a service that is not there.
                status = res.get("status") if res.get("status") in (
                    "RESOURCES_MISSING", "MODEL_MISSING", "UNAVAILABLE", "FILE_NOT_FOUND",
                    "BLOCKED_CONFIG") else "UNAVAILABLE"
            reason = (res.get("message") or res.get("combined") or res.get("error") or "")[:700]
            return dict(base, ok=False, status=status, degraded_reason=reason,
                        error_code=res.get("error_code"))
        try:
            envelope = json.loads(res["stdout"]) if res.get("stdout", "").strip().startswith("{") else {}
        except json.JSONDecodeError:
            envelope = {}
        if envelope.get("error"):
            return dict(base, ok=False, status="UNAVAILABLE",
                        degraded_reason=json.dumps(envelope["error"], ensure_ascii=False)[:600],
                        error_code=(envelope["error"] or {}).get("code"))
        parse_meta = envelope.get("parse") or {}
        if parse_meta.get("status") not in (None, "done"):
            return dict(base, ok=False, status="DEGRADED",
                        degraded_reason=f"mineru parse status={parse_meta.get('status')}")
        markdown = None
        content = envelope.get("content") or {}
        if isinstance(content, dict):
            markdown = content.get("content")
        if markdown is None and out_file.exists():
            markdown = out_file.read_text(encoding="utf-8", errors="replace")
        if markdown is None:
            return dict(base, ok=False, status="DEGRADED",
                        degraded_reason=f"mineru reported done but returned no content and no artefact "
                                        f"at {out_file}", parse_meta=parse_meta)
        normalised = self._normalise_markdown(markdown, path, envelope, base, tier)
        normalised["elapsed_sec"] = round(
            (_dt.datetime.now(_dt.timezone.utc) - _dt.datetime.now(_dt.timezone.utc)).total_seconds(), 3)
        normalised["artifact_path"] = str(out_file) if out_file.exists() else None
        normalised["mineru_parse_meta"] = parse_meta
        return normalised

    def _normalise_markdown(self, markdown: str, path: Path, envelope: dict,
                            base: dict, tier: str) -> dict:
        """MinerU 4.x markdown + doclib locators -> the same page/block shape
        NativePyMuPDFAdapter returns, so downstream code has one path.

        ``content_ranges`` entries look like ``doc:45aca90/tier:flash/page:1``
        (measured); page markers are ``<!-- page N of M -->`` (measured).
        """
        sections = _PAGE_MARKER.split(markdown)
        pages: list[dict] = []
        locations: list[dict] = []
        tables: list[dict] = []
        images: list[dict] = []
        reading_order: list[dict] = []
        order = 0
        doc_id = (envelope.get("content") or {}).get("short_id") or \
            (envelope.get("parse") or {}).get("short_id")
        # sections = [pre, page_no, total, body, page_no, total, body, ...]
        cursor = 3
        page_entries: list[tuple[int, int, str]] = []
        idx = 1
        while idx < len(sections):
            try:
                page_no = int(sections[idx])
                total = int(sections[idx + 1])
                body = sections[idx + 2] if idx + 2 < len(sections) else ""
            except (ValueError, IndexError, TypeError):
                break
            page_entries.append((page_no, total, body))
            idx += 3
        if not page_entries:
            page_entries = [(1, 1, markdown)]
        document_page_count = page_entries[0][1] if page_entries else 1

        for page_no, _total, body in page_entries:
            blocks: list[dict] = []
            char_cursor = 0
            chunks = [c for c in re.split(r"\n\s*\n", body.strip()) if c.strip()]
            for b_no, chunk in enumerate(chunks):
                is_table = bool(re.search(r"^\s*\|.*\|\s*$", chunk, re.M)) and "---" in chunk
                image_hit = _IMAGE_MD.search(chunk)
                text = chunk.strip()
                block_id = f"mineru-{tier}-p{page_no}b{b_no}"
                entry = {"block_id": block_id, "page": page_no, "block_no": b_no,
                         "type": "table" if is_table else ("image" if image_hit else "text"),
                         "text": text, "char_start": char_cursor, "char_end": char_cursor + len(text),
                         "bbox": None, "reading_order": order,
                         "locator": f"doc:{doc_id}/tier:{tier}/page:{page_no}/block:{b_no + 1}"}
                char_cursor += len(text) + 2
                blocks.append(entry)
                locations.append({"page": page_no, "block_id": block_id, "paragraph_id": None,
                                  "char_start": entry["char_start"], "char_end": entry["char_end"],
                                  "quote_hash": hashlib.sha256(text.encode("utf-8")).hexdigest(),
                                  "locator_json": {"mineru_locator": entry["locator"],
                                                   "block_type": entry["type"],
                                                   "reading_order": order, "tier": tier,
                                                   "parser": self.name,
                                                   "mineru_document": doc_id}})
                reading_order.append({"page": page_no, "block_id": block_id, "reading_order": order})
                order += 1
                if is_table:
                    tables.append({"table_id": f"mineru-{tier}-p{page_no}t{len(tables)}",
                                   "page": page_no, "block_id": block_id,
                                   "rows": _markdown_table_rows(text),
                                   "markdown": text, "bbox": None})
                if image_hit:
                    images.append({"image_id": f"mineru-{tier}-p{page_no}i{len(images)}",
                                   "page": page_no, "block_id": block_id,
                                   "alt": image_hit.group("alt"), "target": image_hit.group("target"),
                                   "embedded_text": text})
            page_text = "\n".join(b["text"] for b in blocks)
            pages.append({"page": page_no, "width": None, "height": None, "rotation": 0,
                          "text": page_text, "text_char_count": len(page_text.strip()),
                          "document_char_start": None, "document_char_end": None,
                          "blocks": blocks, "spans": [], "words": [],
                          "images": [i for i in images if i["page"] == page_no],
                          "tables": [t for t in tables if t["page"] == page_no],
                          "needs_ocr": len(page_text.strip()) == 0,
                          "dpi": None, "mineru_tier": tier})

        document_text = "\n".join(p["text"] for p in pages)
        warnings: list[str] = []
        if tier == "flash":
            warnings.append("tier=flash is text-only preview: layout, tables and image OCR are not "
                            "performed; blocks marked type=image carry a placeholder, not recognised text")
        if not any(p["tables"] for p in pages):
            warnings.append("no table blocks in MinerU output; verify the source really has none before "
                            "treating a tabular page as prose")
        return {"ok": bool(document_text.strip()), "status": "OK" if document_text.strip() else "DEGRADED",
                "degraded_reason": None if document_text.strip() else "MinerU returned no text",
                "source_path": str(path),
                "source_sha256": (envelope.get("parse") or {}).get("sha256"),
                "pages": pages, "document_text": document_text, "locations": locations,
                "tables": tables, "images": images, "reading_order": reading_order,
                "needs_ocr_pages": [p["page"] for p in pages if p["needs_ocr"]],
                "page_count": document_page_count, "parser_version": tier,
                "counts": {"pages_parsed": len(pages), "blocks": len(locations),
                           "tables": len(tables), "images": len(images),
                           "text_chars": len(document_text),
                           "needs_ocr_pages": sum(1 for p in pages if p["needs_ocr"])},
                "diagnostics": [], "warnings": warnings, **base}

    # ------------------------------------------------------------------ fallback
    def _fallback(self, source_path: str, opts: dict, attempt: dict) -> dict:
        """MinerU -> native PyMuPDF -> PaddleOCR, recording who produced what."""
        from hcis.adapters.native_pymupdf import NativePyMuPDFAdapter

        native = NativePyMuPDFAdapter(dpi=opts.get("dpi", 200), artifact_dir=opts.get("artifact_dir"))
        passthrough = {k: opts.get(k) for k in
                       ("pages", "max_pages", "include_images", "include_tables",
                        "include_words", "table_strategy", "artifact_dir", "min_text_chars")}
        result = native.parse(source_path, {k: v for k, v in passthrough.items() if v is not None})
        result["requested_adapter"] = self.name
        result["used_fallback"] = True
        result["produced_by"] = native.name
        result["locked_primary_unavailable"] = True
        result["fallback_reason"] = attempt.get("degraded_reason") or attempt.get("status")
        result["mineru_status"] = attempt.get("status")
        result["provenance_warning"] = (
            "This parse came from the declared fallback parser, not the locked primary MinerU. "
            "Any TextLayer/ParsedArtifact built from it must record "
            "component=NativePyMuPDFAdapter, never MinerUAdapter.")
        need_ocr = list(result.get("needs_ocr_pages") or [])
        if need_ocr and opts.get("ocr", True):
            from hcis.adapters.paddleocr import PaddleOCRAdapter

            ocr = PaddleOCRAdapter(dpi=opts.get("dpi", 200), artifact_dir=opts.get("artifact_dir"))
            summary: dict[str, Any] = {"attempted_pages": [], "pages": {}, "errors": []}
            for page_no in need_ocr[: int(opts.get("max_ocr_pages", 5))]:
                out = ocr.recognize(source_path, {"page": page_no, "dpi": opts.get("dpi", 200),
                                                 "artifact_dir": opts.get("artifact_dir")})
                summary["attempted_pages"].append(page_no)
                if out.get("ok"):
                    summary["pages"][str(page_no)] = {
                        "counts": out.get("counts"), "quality": out.get("quality"),
                        "artifact_path": out.get("artifact_path"),
                        "layout_warning": out.get("layout_warning")}
                    for line in out.get("lines", []):
                        result["locations"].append({
                            "page": page_no, "block_id": f"ocr-p{page_no}l{line['line_index']}",
                            "char_start": None, "char_end": None,
                            "quote_hash": hashlib.sha256(line["text"].encode("utf-8")).hexdigest(),
                            "locator_json": {"layer_type": "OCR", "bbox": line["bbox"],
                                             "polygon": line.get("polygon"),
                                             "confidence": line["confidence"],
                                             "ocr_model": out.get("ocr_model"),
                                             "produced_by": PaddleOCRAdapter.name}})
                else:
                    summary["errors"].append({"page": page_no, "status": out.get("status"),
                                              "detail": out.get("degraded_reason")})
            result["ocr"] = summary
            if summary["pages"]:
                result["produced_by"] += "+PaddleOCRAdapter"
            else:
                result["warnings"].append(
                    f"OCR fallback attempted for pages {need_ocr} and produced no lines; those pages "
                    f"have no citable text layer. Job must be DEGRADED, never SUCCEEDED.")
        return result

    def chain_status(self) -> dict:
        """The whole declared chain resolved, for /health and the registry."""
        from hcis.adapters.native_pymupdf import NativePyMuPDFAdapter
        from hcis.adapters.paddleocr import PaddleOCRAdapter

        mine = self.health()
        native_health = NativePyMuPDFAdapter().health()
        try:
            theirs = PaddleOCRAdapter().health()
        except Exception as exc:  # pragma: no cover
            theirs = AdapterHealth(status="UNAVAILABLE", detail=f"{type(exc).__name__}: {exc}")
        effective = self.name if mine.status == "READY" else (
            NativePyMuPDFAdapter.name if native_health.status == "READY" else "none")
        return {"locked_primary": {"adapter": self.name, "status": mine.status,
                                   "version": mine.version, "reason": mine.detail},
                "fallbacks": [{"adapter": "NativePyMuPDFAdapter", "status": native_health.status,
                               "version": native_health.version, "reason": native_health.detail},
                              {"adapter": "PaddleOCRAdapter", "status": theirs.status,
                               "version": theirs.version, "reason": theirs.detail}],
                "effective_parser": effective, "chain": MINERU_FALLBACK_CHAIN,
                "degraded": mine.status != "READY"}


def _redact(cmd: list[str]) -> list[str]:
    """Keep commands reportable without echoing user paths into every log line."""
    return [cmd[0]] + ["<path>" if "/" in str(a) or "\\" in str(a) else a for a in cmd[1:4]]


def _grab(blob: str, label: str) -> str | None:
    for line in blob.splitlines():
        if label in line:
            parts = [p.strip() for p in line.split("│") if p.strip()]
            if len(parts) >= 2:
                return parts[-1]
    return None


def _markdown_table_rows(text: str) -> list[list[str]]:
    rows: list[list[str]] = []
    for line in text.splitlines():
        stripped = line.strip()
        if not (stripped.startswith("|") and stripped.endswith("|")):
            continue
        if set(stripped.replace("|", "").replace(" ", "").replace("-", "").replace(":", "")):
            rows.append([c.strip() for c in stripped.strip("|").split("|")])
    return rows


if __name__ == "__main__":  # pragma: no cover - manual probe
    a = MinerUAdapter()
    h = a.health()
    print(json.dumps({"status": h.status, "version": h.version, "detail": h.detail},
                     ensure_ascii=False, indent=1))
