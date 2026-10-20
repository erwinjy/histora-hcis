"""End-to-end pipelines as resumable stage registries.

Two DAGs from docs/08: the narrative/document path and the structured-dataset
path. Each stage is isolated, reports its own status, and a failure degrades the
job rather than marking it successful or corrupting the source.
"""
from __future__ import annotations

from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.enums_ext import (SegmentType, TaskClass, TextLayerType, WorkerRole)
from hcis.domain.models import (Claim, HistoricalDate, Observation, SourceLocation, SourceVersion,
                                Segment, TextLayer)
from hcis.services.coverage import CoverageEngine
from hcis.services.criticism import CriticismService
from hcis.services.entity_resolution import EntityResolutionService
from hcis.services.epistemics import EpistemicService
from hcis.services.genealogy import GenealogyService
from hcis.services.knowledge import KnowledgeWriter
from hcis.services.observations import StructuredObservationService
from hcis.services.source_vault import SourceVaultService
from hcis.services.structure import StructureService
from hcis.services.variants import VariantDetector
from hcis.workers.engine import JobEngine

NARRATIVE_STAGES = ["PARSE", "OCR", "TEXT_LAYER", "PHILOLOGY", "SEGMENT", "METADATA", "SOURCE_CRITICISM",
                    "ENTITY", "ENTITY_RESOLUTION", "TIME", "PLACE", "EVENT", "CLAIM", "EVIDENCE",
                    "CONFLICT", "FACT", "GENEALOGY", "VARIANT", "COVERAGE", "INDEX"]
STRUCTURED_STAGES = ["PARSE_DATASET", "COLUMN_SEMANTICS", "OBSERVATION", "UNIT_TIME_PLACE",
                     "PROXY_INTERPRETATION", "QUALITY_REPORT", "INDEX"]


def _source_language(db: Session, version: SourceVersion) -> str | None:
    from hcis.domain.models import Source
    source = db.get(Source, version.source_id)
    return source.language if source else None


def _version(db: Session, job, payload) -> SourceVersion:
    version_id = payload.get("source_version_id") or (job.payload_json or {}).get("source_version_id")
    version = db.get(SourceVersion, version_id)
    if version is None:
        raise KeyError(f"job references unknown source version: {version_id}")
    return version


def _blocked_outcome(exc, version: SourceVersion, stage: str) -> dict:
    measured = exc.resolution or {}
    return {"status": "BLOCKED_EXTERNAL", "stage": stage, "reason": exc.code,
            "error": str(exc), "source_version_id": version.id, "sha256": version.sha256,
            "source_present": measured.get("source_present", True),
            "not_deleted_evidence": measured.get("not_deleted_evidence", True),
            "location_count": measured.get("location_count"),
            "unreachable_libraries": len(measured.get("skipped") or [])}


def _stage_bytes(db: Session, version: SourceVersion, stage: str):
    """Resolve a version to readable bytes, or return the stage outcome that says why not.

    A stage whose original lives on an unmounted library must not open the path the
    database remembers and must not report work done: the answer is BLOCKED_EXTERNAL,
    which is neither a source defect nor a success.  (``immutable_path`` is not consulted
    here -- the registry walks SourceVersion -> ContentBlob -> PhysicalLocation.)
    """
    from hcis.storage.vault_registry import BlobError, VaultRegistry

    try:
        path, located = VaultRegistry(db).bytes_path(version)
    except BlobError as exc:
        return None, _blocked_outcome(exc, version, stage)
    return path, {"resolved_via": located["resolved_via"], "stage": stage,
                  "library_id": located.get("library_id"),
                  "relative_path": located.get("relative_path")}


def _bytes_gate(db: Session, version: SourceVersion, stage: str) -> dict | None:
    """Outcome to return instead of running a stage that reads bytes through a service.

    The service resolves the bytes itself; this gate only shapes the status, so an
    offline copy comes back as BLOCKED_EXTERNAL instead of a traceback in the job log.
    """
    path, outcome = _stage_bytes(db, version, stage)
    return None if path is not None else outcome


# --------------------------------------------------------------------------- parse
def stage_parse(db: Session, job, payload: dict) -> dict:
    version = _version(db, job, payload)
    path, located = _stage_bytes(db, version, "PARSE")
    if path is None:
        return located
    suffix = path.suffix.lower()
    if suffix in (".txt", ".md", ".text", ""):
        content = _read_text(path)
        structure = StructureService(db)
        # language lives on Source, not on the locked SourceVersion row
        language = (version.metadata_json or {}).get("language") or _source_language(db, version) or "lzh"
        result = structure.ingest_plain_text(version.id, content, language=language)
        return {"status": "SUCCEEDED", "parser": "native_text", "segments": result["segments"],
                "layer_id": result["layer_id"], "bytes_resolution": located}
    adapter = _parser_adapter()
    if adapter is None:
        return {"status": "DEGRADED", "reason": "no document parser available", "parser": "NONE"}
    health = adapter.health()
    outcome = adapter.parse(str(path), options={"want_tables": True})
    structure = StructureService(db)
    stats = structure.ingest_parsed_document(version.id, outcome, component=health.status,
                                            component_version=health.version or "unknown")
    status = "SUCCEEDED" if stats.get("layers") else "DEGRADED"
    return {"status": status, "parser": type(adapter).__name__, "parser_health": health.status,
            "fallback_used": health.status != "READY", **stats, "bytes_resolution": located}


def stage_ocr(db: Session, job, payload: dict) -> dict:
    version = _version(db, job, payload)
    path, located = _stage_bytes(db, version, "OCR")
    if path is None:
        return located
    if path.suffix.lower() not in (".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp", ".pdf"):
        return {"status": "SKIPPED", "reason": "not an image or scanned document"}
    adapter = _ocr_adapter()
    if adapter is None:
        return {"status": "DEGRADED", "reason": "OCR adapter unavailable", "ocr": "NONE"}
    health = adapter.health()
    if health.status != "READY":
        return {"status": "DEGRADED", "reason": f"OCR health={health.status}:{health.detail}",
                "ocr": type(adapter).__name__, "ocr_version": health.version}
    vault = SourceVaultService(db)
    recognition = adapter.recognize(str(path), options={"page": payload.get("page")})
    lines = recognition.get("lines") or []
    if not lines:
        vault.record_derived_artifact(version.id, "OCR_RAW", recognition, component="paddleocr",
                                      component_version=health.version, schema_valid=False,
                                      diagnostics={"reason": "no lines recognized"})
        return {"status": "DEGRADED", "reason": "OCR produced no text", "pages": recognition.get("pages", 0)}
    text = recognition.get("text") or "\n".join(line.get("text", "") for line in lines)
    structure = StructureService(db)
    avg_confidence = _mean([line.get("confidence") for line in lines])
    layer = structure.add_text_layer(version.id, text, TextLayerType.OCR.value,
                                    recognition.get("language") or "chi_sim",
                                    page=recognition.get("page"), block_id=recognition.get("block_id"),
                                    generated_by=f"paddleocr@{health.version}",
                                    model_version=recognition.get("model_version"),
                                    confidence=avg_confidence,
                                    locator_extra={"ocr_boxes": [
                                        {"text": line.get("text"), "bbox": line.get("bbox"),
                                         "confidence": line.get("confidence")} for line in lines[:400]],
                                        "ocr_model": recognition.get("model_version"),
                                        "source_image": str(path)})
    segmented = structure.segment_version(version.id, layer["layer_id"], text,
                                          recognition.get("language") or "chi_sim")
    artifact = vault.record_derived_artifact(version.id, "OCR_RAW", recognition, component="paddleocr",
                                            component_version=health.version,
                                            model_version=recognition.get("model_version"), schema_valid=True)
    return {"status": "SUCCEEDED", "pages": recognition.get("pages", 1), "lines": len(lines),
            "mean_confidence": avg_confidence, "layer_id": layer["layer_id"],
            "segments": segmented["total"], "raw_artifact_id": artifact["artifact_id"],
            "ocr_version": health.version}


def stage_text_layer(db: Session, job, payload: dict) -> dict:
    """Materialize a NORMALIZED_TEXT layer for each OCR layer with an explicit
    parent link, so normalization is derived data and never touches the source."""
    from sqlalchemy import select
    from hcis.domain.models import SourceLocation, TextLayer
    from hcis.services import engines
    version = _version(db, job, payload)
    layers = db.scalars(select(TextLayer).join(SourceLocation,
                          SourceLocation.id == TextLayer.source_location_id).where(
        SourceLocation.source_version_id == version.id,
        TextLayer.layer_type == TextLayerType.OCR.value)).all()
    if not layers:
        return {"status": "SKIPPED", "reason": "no OCR layer present", "normalized_layers": 0}
    produced, notes = 0, []
    for layer in layers:
        outcome = engines.normalize_layer_to_derived(db, layer)
        if outcome.get("status") == "SUCCEEDED":
            produced += 1
        else:
            notes.append({"layer_id": layer.id, "status": outcome.get("status"),
                          "reason": outcome.get("reason")})
    if not produced:
        return {"status": "DEGRADED", "ocr_layers": len(layers), "normalized_layers": 0,
                "notes": notes[:6]}
    return {"status": "SUCCEEDED", "ocr_layers": len(layers), "normalized_layers": produced,
            "notes": notes[:6]}


def stage_philology(db: Session, job, payload: dict) -> dict:
    from hcis.services import engines
    version = _version(db, job, payload)
    return engines.annotate_version(db, version.id)


def stage_segment(db: Session, job, payload: dict) -> dict:
    version = _version(db, job, payload)
    structure = StructureService(db)
    layers = db.scalars(select(TextLayer).join(SourceLocation,
                          SourceLocation.id == TextLayer.source_location_id).where(
        SourceLocation.source_version_id == version.id)).all()
    total = 0
    for layer in layers:
        if not layer.content:
            continue
        existing = db.query(Segment).filter(Segment.text_layer_id == layer.id).count()
        if existing:
            total += existing
            continue
        # A layer that exists to *carry* one segment shares that segment's own
        # locus; re-segmenting it would mint a second segment per reading on every
        # re-run instead of stopping at the readings the analyst supplied.
        carrier = db.query(Segment).filter(
            Segment.source_location_id == layer.source_location_id).count()
        if carrier:
            continue
        total += structure.segment_version(version.id, layer.id, layer.content,
                                           layer.language or "lzh")["total"]
    return {"status": "SUCCEEDED", "segments": total, "layers": len(layers)}


def stage_metadata(db: Session, job, payload: dict) -> dict:
    version = _version(db, job, payload)
    MetadataService = _optional("hcis.services.metadata", "MetadataService")
    if MetadataService is None:
        return {"status": "DEGRADED", "reason": "metadata service unavailable"}
    result = MetadataService(db).propose(version.id)
    return {"status": "SUCCEEDED", **result}


def stage_source_criticism(db: Session, job, payload: dict) -> dict:
    version = _version(db, job, payload)
    result = CriticismService(db).assess(version.id)
    return {"status": "SUCCEEDED", **result}


def stage_entity(db: Session, job, payload: dict) -> dict:
    version = _version(db, job, payload)
    counts = KnowledgeWriter(db).extract_version(
        version.id, job_id=job.id, model_info=payload.get("model_info"),
        skip_kinds={TaskClass.EVENT_EXTRACTION.value, TaskClass.CLAIM_EXTRACTION.value,
                    TaskClass.TIME_NORMALIZATION.value})
    out = {"status": "SUCCEEDED", **{k: v for k, v in counts.items() if isinstance(v, int)}}
    if counts.get("errors"):
        out["status"] = "DEGRADED"
        out["segment_errors"] = counts["errors"][:10]
    return out


def stage_entity_resolution(db: Session, job, payload: dict) -> dict:
    result = EntityResolutionService(db).resolve_mentions()
    return {"status": "SUCCEEDED", **result}


def stage_time(db: Session, job, payload: dict) -> dict:
    version = _version(db, job, payload)
    counts = KnowledgeWriter(db).extract_version(version.id, job_id=job.id,
                                                 skip_kinds={TaskClass.ENTITY_EXTRACTION.value,
                                                             TaskClass.EVENT_EXTRACTION.value,
                                                             TaskClass.CLAIM_EXTRACTION.value})
    # an idempotent re-run writes nothing new; judging the stage by the write count
    # alone reported "no historical dates recognised" on a version that has them
    recorded = db.query(HistoricalDate).join(
        SourceLocation, SourceLocation.id == HistoricalDate.source_location_id).filter(
        SourceLocation.source_version_id == version.id).count()
    return {"status": "SUCCEEDED" if recorded else "DEGRADED",
            "dates": counts["dates"], "dates_recorded": recorded,
            "unresolved_time": counts["unresolved_time"],
            "reason": None if recorded else "no historical dates recognised"}


def stage_place(db: Session, job, payload: dict) -> dict:
    version = _version(db, job, payload)
    PlaceResolutionService = _optional("hcis.services.place_resolution", "PlaceResolutionService")
    if PlaceResolutionService is None:
        return {"status": "DEGRADED", "reason": "place resolver unavailable"}
    result = PlaceResolutionService(db).resolve_version(version.id)
    return {"status": "SUCCEEDED", **result}


def stage_event(db: Session, job, payload: dict) -> dict:
    version = _version(db, job, payload)
    counts = KnowledgeWriter(db).extract_version(version.id, job_id=job.id,
                                                 skip_kinds={TaskClass.ENTITY_EXTRACTION.value,
                                                             TaskClass.CLAIM_EXTRACTION.value,
                                                             TaskClass.TIME_NORMALIZATION.value})
    return {"status": "SUCCEEDED", "events": counts["events"]}


def stage_claim(db: Session, job, payload: dict) -> dict:
    version = _version(db, job, payload)
    counts = KnowledgeWriter(db).extract_version(version.id, job_id=job.id,
                                                 model_info=payload.get("model_info"),
                                                 skip_kinds={TaskClass.ENTITY_EXTRACTION.value,
                                                             TaskClass.EVENT_EXTRACTION.value,
                                                             TaskClass.TIME_NORMALIZATION.value})
    return {"status": "SUCCEEDED", **{k: v for k, v in counts.items() if isinstance(v, int)}}


def stage_evidence(db: Session, job, payload: dict) -> dict:
    version = _version(db, job, payload)
    epistemic = EpistemicService(db)
    location_ids = list(db.scalars(select(SourceLocation.id).where(
        SourceLocation.source_version_id == version.id)).all())
    claims = db.scalars(select(Claim).where(Claim.source_location_id.in_(location_ids))).all()
    for claim in claims:
        epistemic.link_claim_evidence(claim.id, confidence=claim.confidence)
    return {"status": "SUCCEEDED", "claims_linked": len(claims)}


def stage_conflict(db: Session, job, payload: dict) -> dict:
    result = EpistemicService(db).detect_conflicts()
    return {"status": "SUCCEEDED", **result}


def stage_fact(db: Session, job, payload: dict) -> dict:
    result = EpistemicService(db).reconstruct_facts()
    return {"status": "SUCCEEDED", **result}


def stage_genealogy(db: Session, job, payload: dict) -> dict:
    result = GenealogyService(db).analyze()
    return {"status": "SUCCEEDED" if result["relations_created"] or result["pairs_compared"] else "DEGRADED",
            **result}


def stage_variant(db: Session, job, payload: dict) -> dict:
    versions = list(db.scalars(select(SourceVersion.id)).all())
    detector = VariantDetector(db)
    out = {"variant_groups": 0, "variants": 0, "ocr_error_candidates": 0, "pairs": 0}
    for index, left in enumerate(versions):
        for right in versions[index + 1:]:
            result = detector.detect(left, right)
            out["pairs"] += 1
            for key in ("variant_groups", "variants", "ocr_error_candidates"):
                out[key] += result[key]
    if out["pairs"] == 0:
        return {"status": "DEGRADED", "reason": "variant detection needs two source versions", **out}
    return {"status": "SUCCEEDED", **out}


def stage_coverage(db: Session, job, payload: dict) -> dict:
    result = CoverageEngine(db).compute(scope_key=payload.get("scope_key") or "GLOBAL")
    return {"status": "SUCCEEDED", **result}


def stage_index(db: Session, job, payload: dict) -> dict:
    from hcis.core.db import get_engine
    from hcis.derived import fts
    rebuild = fts.rebuild(get_engine())
    graph = None
    try:
        from hcis.adapters.graph_networkx import NetworkXGraphProjection
        graph = NetworkXGraphProjection(db).rebuild()
    except Exception as exc:
        graph = {"status": "DEGRADED", "reason": str(exc)[:120]}
    status = "SUCCEEDED" if rebuild.get("status") in ("REBUILT", "READY", "SQL_FALLBACK") else "DEGRADED"
    return {"status": status, "fts": rebuild, "graph": graph}


# ------------------------------------------------------------------- structured DAG
def stage_parse_dataset(db: Session, job, payload: dict) -> dict:
    version = _version(db, job, payload)
    blocked = _bytes_gate(db, version, "PARSE_DATASET")
    if blocked:
        return blocked
    service = StructuredObservationService(db)
    preview = service.preview(version.id)
    return {"status": "SUCCEEDED", "sheets": preview["sheets"], "headers": preview["headers"],
            "layout": preview["layout"]}


def stage_column_semantics(db: Session, job, payload: dict) -> dict:
    version = _version(db, job, payload)
    blocked = _bytes_gate(db, version, "COLUMN_SEMANTICS")
    if blocked:
        return blocked
    preview = StructuredObservationService(db).preview(version.id)
    unresolved = preview["unresolved_headers"]
    return {"status": "SUCCEEDED" if not unresolved else "DEGRADED",
            "inferred_mapping": preview["inferred_mapping"], "unresolved_headers": unresolved,
            "note": "user correction is optional; inference never blocks ingestion"}


def stage_observation(db: Session, job, payload: dict) -> dict:
    version = _version(db, job, payload)
    blocked = _bytes_gate(db, version, "OBSERVATION")
    if blocked:
        return blocked
    result = StructuredObservationService(db).ingest(version.id, mapping=payload.get("mapping"))
    return {"status": result["status"], **{k: v for k, v in result.items()
                                           if k in ("observations", "rows", "parse_errors",
                                                    "administrative", "proxy", "estimate", "direct",
                                                    "unresolved_time", "unresolved_place", "unresolved_unit",
                                                    "duplicate_candidates", "report_id")}}


def stage_unit_time_place(db: Session, job, payload: dict) -> dict:
    version = _version(db, job, payload)
    normalize_observations = _optional("hcis.services.metrology_link", "normalize_observations")
    if normalize_observations is None:
        return {"status": "DEGRADED", "reason": "metrology normalization unavailable"}
    result = normalize_observations(db, version.id)
    return {"status": "SUCCEEDED", **result}


def stage_proxy_interpretation(db: Session, job, payload: dict) -> dict:
    version = _version(db, job, payload)
    location_ids = list(db.scalars(select(SourceLocation.id).where(
        SourceLocation.source_version_id == version.id)).all())
    proxies = db.scalars(select(Observation).where(Observation.source_location_id.in_(location_ids),
                                                   Observation.observation_type == "PROXY")).all()
    return {"status": "SUCCEEDED", "proxy_observations": len(proxies),
            "note": "proxy interpretations stay candidates; they are never rewritten into direct facts"}


def stage_quality_report(db: Session, job, payload: dict) -> dict:
    version = _version(db, job, payload)
    preview = StructuredObservationService(db).preview(version.id)
    return {"status": "SUCCEEDED", "observation_count": preview["observation_count"],
            "unresolved": preview["unresolved"], "quality": preview["quality_report"]}


def _optional(module_name: str, attribute: str):
    """A stage whose collaborator is missing degrades visibly instead of
    crashing the whole job."""
    import importlib
    try:
        return getattr(importlib.import_module(module_name), attribute)
    except Exception:
        return None


def registry_narrative() -> dict:
    return _registry(NARRATIVE_STAGES, {
        "PARSE": (WorkerRole.DOCUMENT_PARSER, stage_parse),
        "OCR": (WorkerRole.OCR, stage_ocr),
        "TEXT_LAYER": (WorkerRole.TEXT_LAYER, stage_text_layer),
        "PHILOLOGY": (WorkerRole.PHILOLOGY, stage_philology),
        "SEGMENT": (WorkerRole.STRUCTURE, stage_segment),
        "METADATA": (WorkerRole.METADATA, stage_metadata),
        "SOURCE_CRITICISM": (WorkerRole.SOURCE_CRITICISM, stage_source_criticism),
        "ENTITY": (WorkerRole.ENTITY, stage_entity),
        "ENTITY_RESOLUTION": (WorkerRole.ENTITY_RESOLVER, stage_entity_resolution),
        "TIME": (WorkerRole.TEMPORAL, stage_time),
        "PLACE": (WorkerRole.PLACE_RESOLVER, stage_place),
        "EVENT": (WorkerRole.EVENT, stage_event),
        "CLAIM": (WorkerRole.CLAIM, stage_claim),
        "EVIDENCE": (WorkerRole.EVIDENCE, stage_evidence),
        "CONFLICT": (WorkerRole.CONFLICT, stage_conflict),
        "FACT": (WorkerRole.EVIDENCE, stage_fact),
        "GENEALOGY": (WorkerRole.SOURCE_GENEALOGY, stage_genealogy),
        "VARIANT": (WorkerRole.VARIANT_DETECTOR, stage_variant),
        "COVERAGE": (WorkerRole.EVIDENCE_COVERAGE, stage_coverage),
        "INDEX": (WorkerRole.INDEX_GRAPH, stage_index),
    })


def registry_structured() -> dict:
    return _registry(STRUCTURED_STAGES, {
        "PARSE_DATASET": (WorkerRole.STRUCTURED_DATASET, stage_parse_dataset),
        "COLUMN_SEMANTICS": (WorkerRole.STRUCTURED_DATASET, stage_column_semantics),
        "OBSERVATION": (WorkerRole.OBSERVATION, stage_observation),
        "UNIT_TIME_PLACE": (WorkerRole.HISTORICAL_METROLOGY, stage_unit_time_place),
        "PROXY_INTERPRETATION": (WorkerRole.OBSERVATION, stage_proxy_interpretation),
        "QUALITY_REPORT": (WorkerRole.OBSERVATION, stage_quality_report),
        "INDEX": (WorkerRole.INDEX_GRAPH, stage_index),
    })


def _registry(order: list[str], impl: dict) -> dict:
    return {stage: impl[stage] for stage in order if stage in impl}


def _parser_adapter():
    try:
        from hcis.adapters.registry import get_adapter
        for name in ("mineru", "native_pymupdf"):
            adapter = get_adapter(name)
            if adapter is not None:
                return adapter
    except Exception:
        pass
    try:
        from hcis.adapters.native_pymupdf import PyMuPDFDocumentParser
        return PyMuPDFDocumentParser()
    except Exception:
        return None


def _ocr_adapter():
    try:
        from hcis.adapters.registry import get_adapter
        adapter = get_adapter("paddleocr")
        if adapter is not None:
            return adapter
    except Exception:
        pass
    try:
        from hcis.adapters.paddleocr import PaddleOCRAdapter
        return PaddleOCRAdapter()
    except Exception:
        return None


def _read_text(path: Path) -> str:
    for encoding in ("utf-8", "utf-8-sig", "gb18030", "cp936", "latin-1"):
        try:
            return path.read_text(encoding=encoding)
        except UnicodeDecodeError:
            continue
    return path.read_bytes().decode("utf-8", errors="replace")


def _mean(values) -> float | None:
    clean = [v for v in values if isinstance(v, (int, float))]
    return round(sum(clean) / len(clean), 4) if clean else None
