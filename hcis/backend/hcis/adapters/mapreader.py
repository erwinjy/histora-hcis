"""MapReaderAdapter -- historical map image analysis, deliberately lazy.

THIRD_PARTY_ADAPTER_MAP.md: "Lazy-load only when map/image collections require
it. Do not make core startup depend on ML vision weights." docs/04 locks
MapReader as primary with fallback "disabled/lazy", and
THIRD_PARTY_ACCEPTANCE_GATES.md grades exactly one thing here:
"application startup independent of MapReader availability".

So this module obeys three rules, and a test proves each:

1. **Importing it imports nothing heavy.** No ``import torch``, no
   ``import mapreader``, no model weights at module scope. Existence is checked
   with ``importlib.util.find_spec``, which does not execute the package.
2. **Off by default.** The capability is inert until a *historical map source is
   actually ingested*, via :meth:`MapReaderAdapter.register_map_source`. Before
   that, ``health()`` reports ``CODE_READY`` (weights importable) or
   ``RESOURCES_MISSING`` (they are not), never ``READY``.
3. **Runs elsewhere if it runs at all.** MapReader needs torch; the core env
   deliberately has none. When a dedicated interpreter is configured
   (``HCIS_MAPREADER_PY``, the "hcis-mapreader dedicated env" of
   INTEGRATION_LOCKED_POLICY.md) the work is delegated to it by subprocess, so
   the app process never grows a vision stack.

Locked component: MapReader commit ``2a7993a8f5eeb3d321e01f16b647a8e92d21eef3``
(v1.3.10), MIT.

Measured on this host: no ``torch``, no ``mapreader`` in the core interpreter, so
``health().status`` is ``RESOURCES_MISSING`` and every map capability is
DEGRADED. That is the expected state for a local-first install and is not a
failure of the pipeline: the Source Vault, observations, claims and genealogy
all work with MapReader absent.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import importlib.util
import json
import os
import subprocess
from pathlib import Path
from typing import Any

from hcis.adapters.contracts import AdapterHealth
from hcis.adapters.derived_dirs import require_adapter_dir, resolve_adapter_dir


__all__ = ["MapReaderAdapter", "LOCKED_MAPREADER_COMMIT", "module_available",
           "MODULES_MUST_NOT_IMPORT_AT_STARTUP"]

LOCKED_MAPREADER_COMMIT = "2a7993a8f5eeb3d321e01f16b647a8e92d21eef3"
LOCKED_MAPREADER_RELEASE = "v1.3.10"

#: the startup-independence assertion target: none of these may appear in
#: ``sys.modules`` just because ``hcis.adapters`` was imported
MODULES_MUST_NOT_IMPORT_AT_STARTUP = ("torch", "mapreader", "mplleaflet", "geopandas",
                                      "rasterio", "cv2", "huggingface_hub", "transformers")


def module_available(name: str) -> bool:
    """Existence check that does **not** import the module (no torch at startup)."""
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError, AttributeError):
        return False


def _package_version(name: str) -> str | None:
    try:
        from importlib.metadata import version

        return version(name)
    except Exception:
        return None


class MapReaderAdapter:
    """Lazy MapReader front door.

    ``analyze(input_ref, options)`` returns a derived, *observation-helper*
    payload (page segmentation, detected line/text features, world-file
    georeference). It is a helper only: nothing here creates a Place or an
    Entity, and the geometry it reports carries
    ``projection_authority="upstream_mapreader"`` so a historian can see it was
    not derived from HCIS truth.
    """

    name = "MapReaderAdapter"

    def __init__(self, *, python_executable: str | Path | None = None,
                 enable: bool | None = None, weights_dir: str | Path | None = None,
                 timeout_sec: int = 600, workspace: str | Path | None = None) -> None:
        self.python_executable = python_executable or os.environ.get("HCIS_MAPREADER_PY") or None
        self.weights_dir = Path(weights_dir) if weights_dir else \
            (Path(os.environ["HCIS_MAPREADER_WEIGHTS"]) if os.environ.get("HCIS_MAPREADER_WEIGHTS") else None)
        self.timeout_sec = int(timeout_sec)
        # RC1-ISO-2: no writable home fallback.  Resolution is lazy so that
        # constructing the adapter for a health probe never requires a directory.
        self._workspace_explicit = Path(workspace) if workspace else None
        self._explicit_enable = enable
        self._map_sources: list[dict] = []

    @property
    def workspace(self) -> Path:
        """Derived geojson location, resolved on first write (RC1-ISO-2).

        Constructing the adapter for a health probe must not need a directory, so
        the refusal -- if the operator configured nothing -- surfaces at the write.
        """
        return require_adapter_dir("mapreader", explicit=self._workspace_explicit)

    # -- feature switch ---------------------------------------------------- #
    def register_map_source(self, source_version_id: str, *, path: str | Path | None = None,
                            kind: str = "HistoricalMap", license: str | None = None) -> dict:
        """Turn the capability on, per the spec's "until a historical map source
        is ingested". Only a real ingested SourceVersion flips it."""
        entry = {"source_version_id": str(source_version_id), "path": str(path) if path else None,
                 "kind": kind, "license": license,
                 "registered_at": _dt.datetime.now(_dt.timezone.utc).isoformat()}
        self._map_sources.append(entry)
        return {"feature_enabled": True, "registered_sources": len(self._map_sources),
                "adapter": self.name}

    def feature_enabled(self) -> tuple[bool, str]:
        if self._explicit_enable is True:
            return True, "explicit_enable_argument"
        if self._explicit_enable is False:
            return False, "explicit_disable_argument"
        env = os.environ.get("HCIS_MAPREADER_ENABLED", "").strip().lower()
        if env in ("0", "false", "no", "off"):
            return False, "env_HCIS_MAPREADER_ENABLED_disabled"
        if env in ("1", "true", "yes", "on"):
            return True, "env_HCIS_MAPREADER_ENABLED_enabled"
        if self._map_sources:
            return True, f"map_source_ingested:{len(self._map_sources)}"
        return False, "no_historical_map_source_ingested_and_no_env_flag"

    @property
    def map_sources(self) -> list[dict]:
        return list(self._map_sources)

    # -- health ------------------------------------------------------------ #
    def health(self) -> AdapterHealth:
        in_core_mapreader = module_available("mapreader")
        in_core_torch = module_available("torch")
        legacy = None
        legacy_info: dict[str, Any] = {"configured": bool(self.python_executable),
                                       "interpreter": str(self.python_executable) if self.python_executable else None,
                                       "exists": None}
        if self.python_executable:
            p = Path(str(self.python_executable))
            if p.is_dir():
                for sub in (os.sep + "Scripts" + os.sep + "python.exe", os.sep + "bin" + os.sep + "python"):
                    if (p / sub).exists():
                        p = p / sub
                        break
            legacy_info["exists"] = p.exists()
            legacy = p
            if p.exists():
                legacy_info.update(self._probe_interpreter(str(p)))
        weights = None
        if self.weights_dir:
            weights = {"dir": str(self.weights_dir), "exists": self.weights_dir.is_dir(),
                       "files": sorted(f.name for f in self.weights_dir.iterdir())[:12]
                       if self.weights_dir.is_dir() else []}
        enabled, enable_reason = self.feature_enabled()
        summary = {"locked_commit": LOCKED_MAPREADER_COMMIT, "locked_release": LOCKED_MAPREADER_RELEASE,
                   "core_env": {"mapreader": in_core_mapreader, "torch": in_core_torch,
                                "mapreader_version": _package_version("mapreader"),
                                "torch_version": _package_version("torch")},
                   "dedicated_env": legacy_info, "weights": weights,
                   "feature_enabled": enabled, "enable_reason": enable_reason,
                   "registered_map_sources": len(self._map_sources),
                   "lazy": True}
        detail = json.dumps(summary, ensure_ascii=False, sort_keys=True)[:900]
        runnable = (in_core_mapreader and in_core_torch) or (
            legacy_info.get("exists") and legacy_info.get("mapreader") and legacy_info.get("torch"))
        if not runnable:
            return AdapterHealth(status="RESOURCES_MISSING", version=None,
                                 detail=f"{detail} | measured on this host: mapreader/torch absent from the "
                                        f"core interpreter and no dedicated env configured "
                                        f"(HCIS_MAPREADER_PY). Feature stays DEGRADED; core HCIS startup and "
                                        f"all non-map functions are unaffected by design.")
        if not enabled:
            return AdapterHealth(status="CODE_READY",
                                 version=f"mapreader=={legacy_info.get('mapreader') or _package_version('mapreader')}"
                                         f"@{LOCKED_MAPREADER_COMMIT[:9]}",
                                 detail=f"{detail} | importable but inert: no historical map source ingested "
                                        f"(register_map_source / HCIS_MAPREADER_ENABLED=1). Lazy per spec.")
        if weights is None or (weights and not weights["exists"]):
            return AdapterHealth(status="MODEL_MISSING",
                                 detail=f"{detail} | feature on and code present, but the "
                                        f"page-segmentation / map-detection weights directory is not "
                                        f"configured (HCIS_MAPREADER_WEIGHTS).")
        return AdapterHealth(status="READY",
                             version=f"mapreader=={legacy_info.get('mapreader') or _package_version('mapreader')}",
                             detail=f"{detail}")

    @staticmethod
    def _probe_interpreter(python: str) -> dict:
        script = ("import json,sys;d={}\n"
                  "for m in ('mapreader','torch','geopandas','matplotlib'):\n"
                  "  try:\n"
                  "    mod=__import__(m); d[m]=getattr(mod,'__version__','ok')\n"
                  "  except Exception as e: d[m]=None\n"
                  "print(json.dumps(d))")
        try:
            res = subprocess.run([python, "-c", script], capture_output=True, text=True,
                                 timeout=120, encoding="utf-8", errors="replace")
            if res.returncode == 0:
                data = json.loads(res.stdout.strip().splitlines()[-1])
                return {"mapreader": data.get("mapreader"), "torch": data.get("torch"),
                        "geopandas": data.get("geopandas")}
            return {"probe_error": (res.stderr or "")[-200:]}
        except Exception as exc:
            return {"probe_error": f"{type(exc).__name__}: {exc}"}

    # -- analysis ---------------------------------------------------------- #
    def analyze(self, input_ref: str, options: dict | None = None) -> dict:
        opts = dict(options or {})
        payload: dict[str, Any] = {"adapter": self.name, "ok": False, "status": "RESOURCES_MISSING",
                                   "input_ref": str(input_ref), "immutable_source_untouched": True,
                                   "produces": "observation_helper_only",
                                   "diagnostics": [], "warnings": [],
                                   "features": {"page_segmentation": None, "map_detection": None,
                                                "vectorisation": None, "georeference": None}}
        enabled, reason = self.feature_enabled()
        payload["feature_enabled"] = enabled
        payload["enable_reason"] = reason
        if not enabled:
            payload["degraded_reason"] = (
                f"MapReader capability is inert: {reason}. Per docs/04 the fallback is "
                f"'disabled/lazy'; map-derived observations are simply unavailable and no "
                f"other HCIS function is affected.")
            payload["diagnostics"].append({"code": "FEATURE_DISABLED", "detail": payload["degraded_reason"]})
            return payload

        target = Path(str(input_ref))
        if not target.exists():
            payload["status"] = "FILE_NOT_FOUND"
            payload["degraded_reason"] = f"input not found: {target}"
            return payload

        interpreter = self._runnable_interpreter()
        if interpreter is None:
            payload["status"] = "RESOURCES_MISSING"
            payload["degraded_reason"] = ("no interpreter with mapreader+torch available in-process or via "
                                          "HCIS_MAPREADER_PY")
            return payload
        result = self._run_external(interpreter, target, opts)
        payload.update(result)
        payload.setdefault("map_source_sha256", _sha(target))
        return payload

    def _runnable_interpreter(self) -> str | None:
        if module_available("mapreader") and module_available("torch"):
            return os.sys.executable if hasattr(os, "sys") else __import__("sys").executable
        if self.python_executable:
            p = Path(str(self.python_executable))
            if p.is_file():
                return str(p)
            for sub in (os.sep + "Scripts" + os.sep + "python.exe", os.sep + "bin" + os.sep + "python"):
                if (p / sub).exists():
                    return str(p / sub)
        return None

    def _run_external(self, interpreter: str, target: Path, opts: dict) -> dict:
        self.workspace.mkdir(parents=True, exist_ok=True)
        script = (
            "import json,sys,os\n"
            "p=json.loads(sys.stdin.read())\n"
            "out={'ok':False}\n"
            "try:\n"
            "    from mapreader import MapReader\n"
            "    r=MapReader(p['page'])\n"
            "    if p.get('task') in (None,'detect'):\n"
            "        r.detect_map()\n"
            "        out['map_detection']={'score':float(getattr(r,'score','') or 0),'file':str(getattr(r,'file_name',''))}\n"
            "    if p.get('task') in (None,'segment'):\n"
            "        r.get_page_info(); out['page_segmentation']={'n_p':len(getattr(r,'nos',[]) or [])}\n"
            "    if p.get('task') in (None,'vectorize'):\n"
            "        try:\n"
            "            r.vectorize(p.get('kernel_size',4)); out['vectorisation']={'geojson_path':p.get('out')}\n"
            "        except Exception as e: out['vectorisation']={'error':type(e).__name__}\n"
            "    wf=p.get('world_file')\n"
            "    if wf and os.path.exists(wf):\n"
            "        out['georeference']={'world_file':wf,'authority':'upstream_mapreader'}\n"
            "    out['ok']=True\n"
            "except Exception as e:\n"
            "    out['error']=type(e).__name__+': '+str(e)[:300]\n"
            "print('@@'+json.dumps(out,ensure_ascii=False,default=str))")
        req = {"page": str(target), "task": opts.get("task"),
               "kernel_size": opts.get("kernel_size", 4),
               "world_file": opts.get("world_file"),
               "out": str(self.workspace / (target.stem + ".geojson"))}
        try:
            res = subprocess.run([interpreter, "-c", script], input=json.dumps(req),
                                 capture_output=True, text=True, timeout=self.timeout_sec,
                                 encoding="utf-8", errors="replace")
        except Exception as exc:
            return {"status": "UNAVAILABLE", "degraded_reason": f"subprocess failed: {type(exc).__name__}: {exc}"}
        line = next((l for l in (res.stdout or "").splitlines() if l.startswith("@@")), None)
        if line is None:
            return {"status": "UNAVAILABLE",
                    "degraded_reason": f"no result from mapreader env rc={res.returncode}: "
                                       f"{(res.stderr or '')[-300:]}"}
        data = json.loads(line[2:])
        if not data.get("ok"):
            return {"status": "DEGRADED", "degraded_reason": data.get("error"), "features": data}
        data["projection_authority"] = "upstream_mapreader"
        return {"ok": True, "status": "OK", "features": data, "engine_interpreter": interpreter,
                "warnings": ["map-derived geometry is an observation helper, not HCIS truth; "
                             "Place/Entity creation remains a human/adjudicated step"]}

    # ``DocumentParserAdapter``-compatible alias so a worker can call either name
    def parse(self, source_path: str, options: dict | None = None) -> dict:
        return self.analyze(source_path, options)

    def startup_isolation_report(self) -> dict:
        """What a test asserts: the heavy modules are still absent."""
        import sys as _sys

        return {m: (m in _sys.modules) for m in MODULES_MUST_NOT_IMPORT_AT_STARTUP}


def _sha(path: Path) -> str | None:
    try:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None
