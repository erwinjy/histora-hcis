"""Automatic source metadata proposals.

The user should not have to type in what HCIS can read off the material itself;
proposals stay candidates with confidence and provenance until confirmed, and a
new proposal never overwrites a confirmed value (docs/01, F002).
"""
from __future__ import annotations

import re
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.enums_ext import TextLayerType
from hcis.domain.models import AuditEvent, Segment, Source, SourceLocation, SourceVersion, TextLayer
from hcis.core.ids import det_id

VOLUME_RE = re.compile(r"([一二三四五六七八九十百\d]+)\s*(卷|冊|册|帣)")
PAGE_RE = re.compile(r"第\s*(\d+)\s*页|p\.?\s*(\d+)", re.IGNORECASE)
AUTHOR_RE = re.compile(r"(?:撰|著|編|编|纂修|校刊|輯|辑)\s*[：:]?([^，。,；;\s]{2,12})")
DATE_RE = re.compile(r"(萬曆|万历|泰昌|天啟|天启|崇禎|崇祯|弘光|隆武|永曆|永历|康熙|乾隆)元?年?")
CLASS_MARKERS = {"实录": "VERITABLE_RECORDS", "会典": "ADMINISTRATIVE_COMPENDIA",
                 "志": "LOCALGAZETTEER", "通鑑": "CHRONICLE", "鑑": "CHRONICLE",
                 "集": "COLLECTION", "奏疏": "MEMORIAL", "筆記": "NOTEBOOK", "笔记": "NOTEBOOK",
                 "傳": "BIOGRAPHY", "传": "BIOGRAPHY", "圖經": "GEOGRAPHY", "律": "LAW"}


class MetadataService:
    def __init__(self, db: Session):
        self.db = db

    def propose(self, source_version_id: str) -> dict:
        version = self.db.get(SourceVersion, source_version_id)
        if version is None:
            raise KeyError(source_version_id)
        source = self.db.get(Source, version.source_id)
        text = self._text(source_version_id)
        filename = version.filename or ""
        proposals: dict[str, dict] = {}
        if not (version.metadata_json or {}).get("confirmed", {}).get("canonical_title"):
            title = self._title(source, version, text)
            if title:
                proposals["canonical_title"] = {"value": title["value"], "confidence": title["confidence"],
                                                "method": title["method"]}
        document_type = self._document_type(filename, text, version)
        if document_type:
            proposals["document_type"] = document_type
        author = self._author(text)
        if author:
            proposals["author"] = author
        period = self._period(text)
        if period:
            proposals["content_period"] = period
        volumes = self._volumes(text)
        if volumes:
            proposals["volume_count"] = volumes
        pages = self._pages(source_version_id)
        if pages:
            proposals["page_count"] = pages
        proposals.update(self._digital_flags(source_version_id))

        metadata = dict(version.metadata_json or {})
        confirmed = dict(metadata.get("confirmed") or {})
        applied = []
        for field, proposal in proposals.items():
            if field in confirmed:
                continue
            metadata.setdefault("proposed", {})[field] = proposal
            applied.append(field)
        metadata["proposed"] = metadata.get("proposed", {})
        metadata["confirmed"] = confirmed
        version.metadata_json = metadata
        if "canonical_title" in applied and source is not None:
            source.canonical_title = proposals["canonical_title"]["value"]
        self.db.add(AuditEvent(id=det_id("audit", "metadata", source_version_id),
                               event_type="METADATA_PROPOSED", actor="SYSTEM",
                               object_ref=source_version_id,
                               details_json={"applied": applied, "skipped_confirmed": sorted(
                   set(proposals) - set(applied))}))
        self.db.commit()
        return {"proposed_fields": applied, "skipped_user_confirmed": sorted(set(proposals) - set(applied)),
                "proposals": {k: proposals[k] for k in applied}}

    # ------------------------------------------------------------------ heuristics
    def _text(self, source_version_id: str) -> str:
        rows = self.db.scalars(select(Segment.content).join(
            SourceLocation, SourceLocation.id == Segment.source_location_id).where(
            SourceLocation.source_version_id == source_version_id,
            Segment.segment_type.in_(["TITLE", "BODY", "NOTE"])).limit(400)).all()
        return "\n".join(rows)

    @staticmethod
    def _title(source: Source | None, version: SourceVersion, text: str) -> dict | None:
        if source and source.canonical_title and source.canonical_title != version.filename:
            return {"value": source.canonical_title, "confidence": 0.9, "method": "source_record"}
        head = text[:120]
        match = re.search(r"《([^》]{2,20})》", head) or re.search(r"^([^\s，。；]{2,16})", head)
        if match:
            return {"value": match.group(1), "confidence": 0.55, "method": "opening_line"}
        stem = re.sub(r"[_\-]?(lzh|zho|zh|en|[\d]{4,8}).*$", "", Path(version.filename).stem)
        return {"value": stem, "confidence": 0.35, "method": "filename"} if stem else None

    @staticmethod
    def _document_type(filename: str, text: str, version: SourceVersion) -> dict | None:
        combined = f"{filename} {text[:400]} {version.edition or ''}"
        for marker, doc_type in CLASS_MARKERS.items():
            if marker in combined:
                return {"value": doc_type, "confidence": 0.5, "method": f"marker:{marker}"}
        mime = (version.mime_type or "").lower()
        if "spreadsheet" in mime or "csv" in mime:
            return {"value": "STRUCTURED_DATASET", "confidence": 0.85, "method": "mime"}
        if "pdf" in mime:
            return {"value": "SCANNED_DOCUMENT", "confidence": 0.6, "method": "mime"}
        return None

    @staticmethod
    def _author(text: str) -> dict | None:
        match = AUTHOR_RE.search(text or "")
        return {"value": match.group(1), "confidence": 0.45, "method": "attribution_phrase"} if match else None

    @staticmethod
    def _period(text: str) -> dict | None:
        hits = sorted({m.group(1) for m in DATE_RE.finditer(text or "")})
        return {"value": hits, "confidence": 0.5, "method": "reign_title_mentions"} if hits else None

    @staticmethod
    def _volumes(text: str) -> dict | None:
        found = {m.group(0) for m in VOLUME_RE.finditer(text or "")}
        return {"value": sorted(found)[:12], "count": len(found), "confidence": 0.4,
                "method": "volume_marker"} if found else None

    def _pages(self, source_version_id: str) -> dict | None:
        pages = set(self.db.scalars(select(SourceLocation.page).where(
            SourceLocation.source_version_id == source_version_id,
            SourceLocation.page.is_not(None))).all())
        return {"value": len(pages), "confidence": 0.95, "method": "distinct_page_locations"} if pages else None

    def _digital_flags(self, source_version_id: str) -> dict:
        layer_types = set(self.db.scalars(select(TextLayer.layer_type).join(
            SourceLocation, SourceLocation.id == TextLayer.source_location_id).where(
            SourceLocation.source_version_id == source_version_id)).all())
        out = {}
        if TextLayerType.OCR.value in layer_types:
            out["ocr_available"] = {"value": True, "confidence": 0.99, "method": "layer_present"}
        if TextLayerType.ORIGINAL_IMAGE.value in layer_types:
            out["image_available"] = {"value": True, "confidence": 0.99, "method": "layer_present"}
        confidences = list(self.db.scalars(select(TextLayer.confidence).join(
            SourceLocation, SourceLocation.id == TextLayer.source_location_id).where(
            SourceLocation.source_version_id == source_version_id,
            TextLayer.layer_type == TextLayerType.OCR.value)).all())
        clean = [c for c in confidences if isinstance(c, (int, float))]
        if clean:
            mean = sum(clean) / len(clean)
            out["ocr_quality"] = {"value": round(mean, 4), "confidence": 0.8,
                                  "method": "mean_line_confidence",
                                  "note": "low values on woodblock print are expected and are not "
                                          "corrected by editing the source"}
        return out
