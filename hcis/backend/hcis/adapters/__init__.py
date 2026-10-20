"""HCIS third-party adapter layer (Level C implementation area).

Every adapter here satisfies the frozen protocols in
``hcis.adapters.contracts`` -- which is a HARD-LOCKED file and is not modified by
this package.

**This ``__init__`` is lazy on purpose.** THIRD_PARTY_ADAPTER_MAP.md says
MapReader must not make "core startup depend on ML vision weights", and
THIRD_PARTY_ACCEPTANCE_GATES.md grades "application startup independent of
MapReader availability". Importing the adapter *modules* is cheap, but two of
them can transitively reach paddle/torch the moment a name is bound, so the
adapters are resolved on first attribute access (PEP 562) instead of at
``import hcis.adapters`` time. A test asserts that
``torch``/``mapreader``/``paddle``/``paddleocr`` are absent from
``sys.modules`` after ``import hcis.adapters`` and after registry construction.

Direct module imports remain available for callers that want them::

    from hcis.adapters.structured_dataset import StructuredDatasetAdapter
"""
from __future__ import annotations

from typing import Any

__all__ = [
    "AdapterHealth", "DocumentParserAdapter", "OCRAdapter", "StructuredDatasetAdapter",
    "EntityCandidateMatcher", "PlaceResolver", "GraphProjection",
    "MinerUAdapter", "NativePyMuPDFAdapter", "NativePdfAdapter", "PaddleOCRAdapter",
    "DeezyMatchAdapter", "RapidFuzzCandidateMatcher", "TResPlaceResolverAdapter",
    "InternalPlaceCandidateResolver", "MapReaderAdapter", "NetworkXGraphProjection",
    "RelationalGraphProjection", "StructuredDatasetAdapter", "ExternalBenchmarkRegistry",
    "HttpPolicy", "AdapterRegistry", "COMPONENTS", "get_registry", "reset_registry",
    "get_policy", "LAZY_ADAPTER_MODULES", "lazy_module_names",
]

#: name -> (module, attribute). Nothing outside this table is imported eagerly.
_LAZY: dict[str, tuple[str, str]] = {
    "MinerUAdapter": ("hcis.adapters.mineru", "MinerUAdapter"),
    "NativePyMuPDFAdapter": ("hcis.adapters.native_pymupdf", "NativePyMuPDFAdapter"),
    "NativePdfAdapter": ("hcis.adapters.native_pymupdf", "NativePdfAdapter"),
    "PaddleOCRAdapter": ("hcis.adapters.paddleocr", "PaddleOCRAdapter"),
    "DeezyMatchAdapter": ("hcis.adapters.deezymatch", "DeezyMatchAdapter"),
    "RapidFuzzCandidateMatcher": ("hcis.adapters.deezymatch", "RapidFuzzCandidateMatcher"),
    "TResPlaceResolverAdapter": ("hcis.adapters.tres", "TResPlaceResolverAdapter"),
    "InternalPlaceCandidateResolver": ("hcis.adapters.tres", "InternalPlaceCandidateResolver"),
    "MapReaderAdapter": ("hcis.adapters.mapreader", "MapReaderAdapter"),
    "NetworkXGraphProjection": ("hcis.adapters.graph_networkx", "NetworkXGraphProjection"),
    "RelationalGraphProjection": ("hcis.adapters.graph_networkx", "RelationalGraphProjection"),
    "ExternalBenchmarkRegistry": ("hcis.adapters.external_benchmarks", "ExternalBenchmarkRegistry"),
    "AdapterRegistry": ("hcis.adapters.registry", "AdapterRegistry"),
    "COMPONENTS": ("hcis.adapters.registry", "COMPONENTS"),
    "get_registry": ("hcis.adapters.registry", "get_registry"),
    "reset_registry": ("hcis.adapters.registry", "reset_registry"),
    "HttpPolicy": ("hcis.adapters.http_policy", "HttpPolicy"),
    "get_policy": ("hcis.adapters.http_policy", "get_policy"),
}

# `StructuredDatasetAdapter` is the protocol name in contracts and also the
# concrete class name; the concrete class is what callers want, and importing it
# is cheap (pandas/openpyxl are lazy inside the adapter), so it is lazy too.
_LAZY["StructuredDatasetAdapterConcrete"] = ("hcis.adapters.structured_dataset",
                                            "StructuredDatasetAdapter")

#: modules that must NOT be pulled in by ``import hcis.adapters``
LAZY_ADAPTER_MODULES = ("torch", "mapreader", "paddle", "paddleocr", "geopandas",
                        "huggingface_hub", "transformers", "DeezyMatch", "t_res")


def lazy_module_names() -> list[str]:
    """Which heavy modules this package promises to import lazily."""
    return list(LAZY_ADAPTER_MODULES)


def __getattr__(name: str) -> Any:
    # the frozen protocol names and AdapterHealth come straight from contracts
    if name in ("AdapterHealth", "DocumentParserAdapter", "OCRAdapter", "EntityCandidateMatcher",
                "PlaceResolver", "GraphProjection"):
        from hcis.adapters import contracts
        return getattr(contracts, name)
    if name == "StructuredDatasetAdapter":
        # protocol *and* concrete class share the name; hand back the concrete
        # adapter, which satisfies the protocol structurally.
        from hcis.adapters.structured_dataset import StructuredDatasetAdapter as _Concrete
        return _Concrete
    if name in _LAZY:
        import importlib
        module_name, attr = _LAZY[name]
        value = getattr(importlib.import_module(module_name), attr)
        globals()[name] = value
        return value
    raise AttributeError(f"module 'hcis.adapters' has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(list(__all__) + list(_LAZY)))
