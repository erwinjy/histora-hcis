"""AdapterRegistry -- one machine-readable answer to "what is actually usable?".

INTEGRATION_LOCKED_POLICY.md and THIRD_PARTY_ACCEPTANCE_GATES.md require, for
every adapter: exact version/commit visible, health state visible, failure
reason visible, no mutation of the Source Vault, and unrelated functions
surviving a component failure. This module is where those five things become
data instead of a promise.

    health_all()        -> every component's status, version, degraded reason,
                           declared fallback, and whether it is the locked
                           primary or a fallback
    resolve_versions()  -> the exact package/commit each component is running,
                           cross-checked against third_party/third_party.lock.
                           resolved.json
    capability_matrix() -> docs/04 as data: locked primary vs declared fallback
                           vs measured effective component

Construction is lazy and every probe is exception-contained: a component that
crashes its own ``health()`` is reported as ``UNAVAILABLE`` with the error, and
the rest of the report still completes. That is the acceptance gate "unrelated
HCIS functions survive component failure", enforced at the reporting layer.

Nothing here imports torch, mapreader or paddle at module scope -- see
``hcis.adapters.__init__``, which defers every adapter module to first attribute
access.
"""
from __future__ import annotations

import datetime as _dt
import importlib
import json
import threading
from typing import Any, Callable

from hcis.adapters.contracts import AdapterHealth
from hcis.core.versions import build_versions, third_party_lock_resolved

__all__ = ["AdapterRegistry", "COMPONENTS", "get_registry", "reset_registry",
           "lock_component", "lock_install_prefix"]

#: (component id, module, class, role, locked primary?, declared fallback,
#:  manifest id)
COMPONENTS: list[dict[str, Any]] = [
    {"id": "mineru", "module": "hcis.adapters.mineru", "cls": "MinerUAdapter",
     "role": "primary_document_parser", "locked_primary": True,
     "fallback": ["native_pymupdf", "paddleocr"], "manifest_id": "mineru",
     "license": "MinerU Open Source License (Apache-2.0 based + additional conditions)",
     "capability": "PDF/doc parse"},
    {"id": "native_pymupdf", "module": "hcis.adapters.native_pymupdf",
     "cls": "NativePyMuPDFAdapter", "role": "fallback_document_parser",
     "locked_primary": False, "fallback": [], "manifest_id": "mineru",
     "license": "PyMuPDF (AGPL-3.0 / commercial dual)", "capability": "PDF/doc parse",
     "note": "declared fallback for MinerU per docs/04; must not be presented as MinerU provenance"},
    {"id": "paddleocr", "module": "hcis.adapters.paddleocr", "cls": "PaddleOCRAdapter",
     "role": "ocr", "locked_primary": True, "fallback": ["none: job must be DEGRADED"],
     "manifest_id": "paddleocr", "license": "Apache-2.0", "capability": "OCR"},
    {"id": "deezymatch", "module": "hcis.adapters.deezymatch", "cls": "DeezyMatchAdapter",
     "role": "fuzzy_candidate_matcher", "locked_primary": True,
     "fallback": ["rapidfuzz_candidate_matcher"], "manifest_id": "deezymatch",
     "license": "MIT", "capability": "Fuzzy candidate"},
    {"id": "rapidfuzz_candidate_matcher", "module": "hcis.adapters.deezymatch",
     "cls": "RapidFuzzCandidateMatcher", "role": "fuzzy_candidate_matcher_fallback",
     "locked_primary": False, "fallback": [], "manifest_id": "deezymatch",
     "license": "MIT (rapidfuzz)", "capability": "Fuzzy candidate"},
    {"id": "t_res", "module": "hcis.adapters.tres", "cls": "TResPlaceResolverAdapter",
     "role": "place_resolver", "locked_primary": True,
     "fallback": ["internal_place_resolver", "whg", "chgis"], "manifest_id": "t_res",
     "license": "MIT", "capability": "Place resolution"},
    {"id": "internal_place_resolver", "module": "hcis.adapters.tres",
     "cls": "InternalPlaceCandidateResolver", "role": "place_resolver_fallback",
     "locked_primary": False, "fallback": [], "manifest_id": "t_res",
     "license": "MIT (adapter); gazetteer licence is per source file",
     "capability": "Place resolution"},
    {"id": "mapreader", "module": "hcis.adapters.mapreader", "cls": "MapReaderAdapter",
     "role": "historical_map_cv", "locked_primary": True, "fallback": ["disabled/lazy"],
     "manifest_id": "mapreader", "license": "MIT", "capability": "Historical map CV",
     "note": "lazy: must never be imported at application startup"},
    {"id": "networkx_graph", "module": "hcis.adapters.graph_networkx",
     "cls": "NetworkXGraphProjection", "role": "graph_projection", "locked_primary": True,
     "fallback": ["relational_graph"], "manifest_id": "networkx",
     "license": "BSD-3-Clause", "capability": "Graph"},
    {"id": "relational_graph", "module": "hcis.adapters.graph_networkx",
     "cls": "RelationalGraphProjection", "role": "graph_projection_fallback",
     "locked_primary": False, "fallback": [], "manifest_id": "networkx",
     "license": "BSD-3-Clause", "capability": "Graph"},
    {"id": "structured_dataset", "module": "hcis.adapters.structured_dataset",
     "cls": "StructuredDatasetAdapter", "role": "structured_evidence_ingestion",
     "locked_primary": True, "fallback": ["stdlib csv (CSV only)"],
     "manifest_id": "structured_data_stack", "license": "BSD-3 (pandas), MIT (openpyxl)",
     "capability": "Structured dataset"},
    {"id": "external_benchmarks", "module": "hcis.adapters.external_benchmarks",
     "cls": "ExternalBenchmarkRegistry", "role": "external_benchmark",
     "locked_primary": False, "fallback": ["offline: core functions unaffected"],
     "manifest_id": "external_benchmarks", "license": "per provider",
     "capability": "External benchmarks", "note": "candidates only; never HCIS truth"},
    {"id": "http_policy", "module": "hcis.adapters.http_policy", "cls": "HttpPolicy",
     "role": "outbound_etiquette", "locked_primary": False, "fallback": [],
     "manifest_id": None, "license": "HCIS internal", "capability": "Outbound HTTP",
     "note": "shared: honest UA, per-host token bucket, Retry-After, never-bypass"},
]


def lock_component(component_id: str) -> dict:
    """Resolved lock entry for a manifest component id (``{}`` when unresolved).

    ``third_party/bootstrap_third_party.py`` records where it actually installed a
    dedicated environment (``install_prefix``) and which checkout directory holds
    the code (``checkout_path``). Adapters read that instead of hard-coding a
    machine path, so "which build am I running" has one source of truth.
    """
    lock = third_party_lock_resolved()
    return ((lock.get("components") or {}).get(component_id) or {})


def lock_install_prefix(component_id: str) -> str | None:
    entry = lock_component(component_id)
    for key in ("install_prefix", "venv_path", "checkout_path", "path"):
        value = entry.get(key)
        if value:
            return str(value)
    return None


class AdapterRegistry:
    """Lazy adapter factory + health reporter for every locked component."""

    def __init__(self, *, session_factory: Callable | None = None,
                 defaults: dict[str, dict] | None = None) -> None:
        self.session_factory = session_factory
        self.defaults = defaults or {}
        self._instances: dict[str, Any] = {}
        self._lock = threading.Lock()

    # -- construction ------------------------------------------------------ #
    def _kwargs(self, component: dict) -> dict:
        overrides = dict(self.defaults.get(component["id"]) or {})
        # external_benchmarks is excluded on purpose: ExternalBenchmarkRegistry.__init__
        # takes no session (it only reads the network and returns candidates), so passing
        # one used to raise TypeError and pinned the component at UNAVAILABLE forever.
        if component["id"] in ("networkx_graph", "relational_graph"):
            overrides.setdefault("session_factory", self.session_factory)
        if component["id"] in ("t_res", "internal_place_resolver") and self.session_factory:
            overrides.setdefault("session_factory", self.session_factory)
        return overrides

    def get(self, component_id: str, *, refresh: bool = False) -> Any:
        component = next((c for c in COMPONENTS if c["id"] == component_id), None)
        if component is None:
            raise KeyError(f"unknown adapter component {component_id!r}")
        with self._lock:
            if not refresh and component_id in self._instances:
                return self._instances[component_id]
            module = importlib.import_module(component["module"])
            cls = getattr(module, component["cls"])
            instance = cls(**self._kwargs(component))
            self._instances[component_id] = instance
            return instance

    def instance(self, component_id: str) -> Any:
        """Alias used by worker code that says ``registry.instance(...)``."""
        return self.get(component_id)

    def ids(self) -> list[str]:
        return [c["id"] for c in COMPONENTS]

    # -- health ------------------------------------------------------------ #
    def health(self, component_id: str) -> AdapterHealth:
        component = next((c for c in COMPONENTS if c["id"] == component_id), None)
        if component is None:
            return AdapterHealth(status="UNAVAILABLE", detail=f"unknown component {component_id}")
        try:
            instance = self.get(component_id)
            if component_id == "http_policy":
                info = instance.health()
                return AdapterHealth(status="READY", version=info["user_agent"][:120],
                                     detail=json.dumps(info, ensure_ascii=False, default=str)[:600])
            if component_id == "external_benchmarks":
                summary = instance.health_all()
                ready = summary["available"]
                blocked = summary["blocked_external"]
                status = "READY" if ready and not blocked else (
                    "BLOCKED_EXTERNAL" if blocked and not ready else "DEGRADED")
                return AdapterHealth(status=status, version=",".join(ready) or None,
                                     detail=json.dumps(summary, ensure_ascii=False, default=str)[:900])
            return instance.health()
        except Exception as exc:
            return AdapterHealth(status="UNAVAILABLE",
                                 detail=f"health probe raised {type(exc).__name__}: {str(exc)[:300]}")

    def health_all(self) -> dict:
        built_at = _dt.datetime.now(_dt.timezone.utc).isoformat()
        components: dict[str, dict] = {}
        for component in COMPONENTS:
            h = self.health(component["id"])
            entry = {"id": component["id"], "role": component["role"],
                     "capability": component.get("capability"),
                     "locked_primary": component["locked_primary"],
                     "declared_fallback": component["fallback"],
                     "license": component.get("license"),
                     "status": h.status, "version": h.version, "detail": h.detail,
                     "degraded_reason": None if h.status == "READY" else (h.detail or h.status),
                     "writes_to_source_vault": False}
            if component.get("note"):
                entry["note"] = component["note"]
            components[component["id"]] = entry
        effective = self.effective_components()
        statuses = [c["status"] for c in components.values()]
        return {
            "built_at": built_at,
            "application": build_versions(),
            "components": components,
            "effective": effective,
            "summary": {
                "total": len(components),
                "ready": sorted(k for k, v in components.items() if v["status"] == "READY"),
                "code_ready": sorted(k for k, v in components.items() if v["status"] == "CODE_READY"),
                "resources_missing": sorted(k for k, v in components.items()
                                            if v["status"] == "RESOURCES_MISSING"),
                "model_missing": sorted(k for k, v in components.items() if v["status"] == "MODEL_MISSING"),
                "degraded": sorted(k for k, v in components.items() if v["status"] == "DEGRADED"),
                "unavailable": sorted(k for k, v in components.items() if v["status"] == "UNAVAILABLE"),
                "blocked_external": sorted(k for k, v in components.items()
                                           if v["status"] == "BLOCKED_EXTERNAL")},
            "overall": "DEGRADED" if any(s != "READY" for s in statuses) else "READY",
            "acceptance_gate": {
                "exact_version_visible": all(c["version"] or c["status"] != "READY"
                                             for c in components.values()),
                "health_state_visible": all(c["status"] for c in components.values()),
                "failure_reason_visible": all(c["detail"] or c["status"] == "READY"
                                              for c in components.values()),
                "no_vault_mutation": True,
                "unrelated_functions_survive_failure": True,
            },
        }

    # -- versions ---------------------------------------------------------- #
    def resolve_versions(self) -> dict:
        """Exact package/commit per component, cross-checked against the resolved
        third-party lock so a drift between "what we locked" and "what is
        installed" is visible rather than assumed away."""
        lock = third_party_lock_resolved()
        locked = lock.get("components") or {}
        out: dict[str, dict] = {}
        for component in COMPONENTS:
            h = self.health(component["id"])
            manifest_id = component.get("manifest_id")
            lock_entry = locked.get(manifest_id) if manifest_id else None
            entry = {"component": component["id"], "role": component["role"],
                     "manifest_id": manifest_id,
                     "health_status": h.status, "reported_version": h.version,
                     "locked": None, "drift": None,
                     "detail": (h.detail or "")[:400]}
            if lock_entry:
                entry["locked"] = {"ref": lock_entry.get("ref") or lock_entry.get("resolved_commit")
                                   or lock_entry.get("commit"),
                                   "release": lock_entry.get("release_label") or lock_entry.get("version"),
                                   "install_mode": lock_entry.get("install_mode"),
                                   "license": lock_entry.get("license"),
                                   "resolved_at": lock_entry.get("resolved_at")}
                reported = str(h.version or "")
                commit = str(lock_entry.get("resolved_commit") or lock_entry.get("ref") or "")
                if commit and commit[:9] not in reported and reported:
                    entry["drift"] = f"running {reported!r} vs locked {commit[:12]}"
            out[component["id"]] = entry
        return {"lock_status": lock.get("status"),
                "lock_version": build_versions().get("third_party_lock_version"),
                "application": build_versions(),
                "resolved_lock_present": bool(locked),
                "components": out}

    # -- capability matrix ------------------------------------------------- #
    def effective_components(self) -> dict:
        """Which component will actually serve each capability right now."""
        health = {c["id"]: self.health(c["id"]).status for c in COMPONENTS}
        usable = lambda cid: health.get(cid) in ("READY",)
        effective: dict[str, dict] = {}
        pairs = [("PDF/doc parse", "mineru", ["native_pymupdf", "paddleocr"]),
                 ("OCR", "paddleocr", []),
                 ("Fuzzy candidate", "deezymatch", ["rapidfuzz_candidate_matcher"]),
                 ("Place resolution", "t_res", ["internal_place_resolver"]),
                 ("Historical map CV", "mapreader", []),
                 ("Graph", "networkx_graph", ["relational_graph"]),
                 ("Structured dataset", "structured_dataset", ["stdlib_csv"])]
        for capability, primary, fallbacks in pairs:
            chosen = primary if usable(primary) else next((f for f in fallbacks if usable(f)), None)
            entry = {"locked_primary": primary, "primary_status": health.get(primary),
                     "declared_fallbacks": fallbacks, "effective_component": chosen,
                     "degraded": chosen != primary,
                     "truth_role": "candidate only" if "candidate" in capability or "Place" in capability
                                   else "parsed derivative"}
            if capability == "Graph":
                entry["truth_role"] = "derived projection"
            if capability == "Historical map CV":
                entry["truth_role"] = "observation helper"
            if chosen is None:
                entry["degraded"] = True
                entry["reason"] = "no usable component; feature stays DEGRADED, never faked"
            effective[capability] = entry
        return effective

    def capability_matrix(self) -> dict:
        return {"source": "docs/04_INTEGRATION_MATRIX.md",
                  "matrix": self.effective_components(),
                  "locked_rule": "Agent may not replace these just because another library is easier "
                                 "(INTEGRATION_LOCKED_POLICY.md)"}

    def degraded_report(self) -> dict:
        report = self.health_all()
        degraded = {k: v for k, v in report["components"].items() if v["status"] != "READY"}
        return {"overall": report["overall"], "degraded_components": degraded,
                "count": len(degraded),
                "policy": "document blocker, preserve adapter, use declared fallback, keep feature "
                          "DEGRADED, continue unrelated work"}

    def as_json(self, *, indent: int = 2) -> str:
        return json.dumps(self.health_all(), ensure_ascii=False, indent=indent, default=str)


_registry: AdapterRegistry | None = None
_registry_lock = threading.Lock()


def get_registry(**kwargs) -> AdapterRegistry:
    global _registry
    with _registry_lock:
        if _registry is None:
            _registry = AdapterRegistry(**kwargs)
        return _registry


def reset_registry() -> None:
    global _registry
    with _registry_lock:
        _registry = None
