"""Structure layer: TextLayers, SourceLocations and Segments.

Everything produced here is derived from vault bytes and is fully rebuildable;
a SourceLocation is precise enough that the UI can jump back to the exact page,
block, paragraph and character range (Gate G3).
"""
from __future__ import annotations

import re
import uuid
from typing import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.enums_ext import ORIGINAL_BEARING_LAYERS, SegmentType, TextLayerType
from hcis.core.ids import det_id
from hcis.domain.models import Segment, SourceLocation, SourceVersion, TextLayer

CJK_SENTENCE_END = "。！？；：夂"
LATIN_SENTENCE_END = ".!?;"
BREAKS = "\n\r"

HEADLINE_RE = re.compile(r"^\s*(卷[第]?[\d一二三四五六七八九十百千〇]+|[^\s]{1,12}[志傳纪表略记記]\s*[一二三四五六七八九十百千〇\d]*|目\s*录|序\s*目?)\s*$")
NOTE_PREFIX_RE = re.compile(r"^\s*(按|注|考異|考异|赞曰|論曰|论曰|史臣曰|臣等按|評曰|评曰)")
QUOTE_RE = re.compile(r"[「『“”\"']")


def segment_text(text: str) -> list[dict]:
    """Split into sentence/segment units keeping absolute character offsets.

    Offsets are what make a Claim traceable to the exact characters it came
    from, so they are computed on the original string, never on a normalized
    copy.
    """
    if not text:
        return []
    segments: list[dict] = []
    cursor = 0
    for line in _iter_lines(text):
        line_start = cursor
        line_text = line["text"]
        cursor = line["end"]
        if not line_text.strip():
            continue
        if HEADLINE_RE.match(line_text.strip()):
            segments.append({"char_start": line_start, "char_end": cursor, "text": line_text,
                             "segment_type": SegmentType.TITLE.value, "page": line["page"],
                             "block_id": line["block_id"]})
            continue
        for piece in _split_sentences(line_text):
            segments.append({"char_start": line_start + piece["start"],
                             "char_end": line_start + piece["end"], "text": piece["text"],
                             "segment_type": _classify_piece(piece["text"]),
                             "page": line["page"], "block_id": line["block_id"]})
    return _merge_trivial(segments)


def _iter_lines(text: str) -> Iterable[dict]:
    start = 0
    page = None
    block = 0
    for index, ch in enumerate(text):
        if ch in BREAKS:
            yield {"text": text[start:index], "start": start, "end": index + 1,
                   "page": page, "block_id": f"b{block}"}
            if ch == "\f":
                page = (page or 0) + 1
            start = index + 1
            block += 1
    if start < len(text):
        yield {"text": text[start:], "start": start, "end": len(text),
               "page": page, "block_id": f"b{block}"}


def _split_sentences(line: str) -> list[dict]:
    out = []
    buf = 0
    for index, ch in enumerate(line):
        if ch in CJK_SENTENCE_END or (ch in LATIN_SENTENCE_END and
                                      (index + 1 == len(line) or line[index + 1] in " \t")):
            out.append({"text": line[buf:index + 1], "start": buf, "end": index + 1})
            buf = index + 1
    if buf < len(line):
        out.append({"text": line[buf:], "start": buf, "end": len(line)})
    return out


def _classify_piece(piece: str) -> str:
    stripped = piece.strip()
    if NOTE_PREFIX_RE.match(stripped):
        return SegmentType.NOTE.value
    if len(QUOTE_RE.findall(stripped)) >= 2:
        return SegmentType.QUOTE.value
    if stripped.count("\t") >= 2:
        return SegmentType.TABLE.value
    return SegmentType.BODY.value


def _merge_trivial(segments: list[dict]) -> list[dict]:
    merged: list[dict] = []
    for seg in segments:
        if merged and len(seg["text"].strip()) < 2 and seg["segment_type"] == SegmentType.BODY.value:
            prev = merged[-1]
            prev["text"] += seg["text"]
            prev["char_end"] = seg["char_end"]
            continue
        merged.append(seg)
    return merged


class StructureService:
    def __init__(self, db: Session):
        self.db = db

    def version_location(self, source_version_id: str) -> SourceLocation:
        loc_id = det_id("loc-version", source_version_id)
        loc = self.db.get(SourceLocation, loc_id)
        if loc is None:
            loc = SourceLocation(id=loc_id, source_version_id=source_version_id,
                                 block_id="whole-version", locator_json={"granularity": "VERSION"})
            self.db.add(loc)
            self.db.commit()
        return loc

    def add_text_layer(self, source_version_id: str, content: str, layer_type: str,
                       language: str, *, page: int | None = None, block_id: str | None = None,
                       char_start: int | None = None, char_end: int | None = None,
                       parent_layer_id: str | None = None, generated_by: str | None = None,
                       model_version: str | None = None, confidence: float | None = None,
                       locator_extra: dict | None = None) -> dict:
        loc_id = det_id("loc", source_version_id, page, block_id, char_start, char_end)
        loc = self.db.get(SourceLocation, loc_id)
        source_bearing = layer_type in {t.value for t in ORIGINAL_BEARING_LAYERS}
        if loc is None:
            payload = {"granularity": ("PAGE_BLOCK" if block_id else ("PAGE" if page else "VERSION"))}
            if char_start is not None:
                payload["char_offsets"] = [char_start, char_end]
            if locator_extra:
                payload.update(locator_extra)
            loc = SourceLocation(id=loc_id, source_version_id=source_version_id, page=page,
                                 block_id=block_id, paragraph_id=block_id, char_start=char_start,
                                 char_end=char_end,
                                 quote_hash=_quote_hash(content) if source_bearing else None,
                                 locator_json=payload)
            self.db.add(loc)
            self.db.flush()
        elif source_bearing and not loc.quote_hash:
            # Only a transcription defines what the source actually says at this
            # locus. A translation/explanation layer shares the location (it is a
            # reading *of* that span) but must never leave its own words recorded
            # as the locus quote.
            loc.quote_hash = _quote_hash(content)
            self.db.flush()
        layer_id = det_id("layer", source_version_id, layer_type, language, loc_id,
                          (generated_by or ""), (model_version or ""))
        layer = self.db.get(TextLayer, layer_id)
        if layer is None:
            layer = TextLayer(id=layer_id, source_location_id=loc_id, parent_layer_id=parent_layer_id,
                              layer_type=layer_type, language=language, script=script_for(content),
                              content=content, generated_by=generated_by, model_version=model_version,
                              confidence=confidence)
            self.db.add(layer)
            self.db.commit()
        return {"location_id": loc_id, "layer_id": layer_id}

    def segment_version(self, source_version_id: str, layer_id: str, content: str,
                        language: str = "lzh") -> dict:
        """Materialize Segments (with per-segment SourceLocation) from a text
        layer. Idempotent: re-running on unchanged content changes nothing."""
        layer = self.db.get(TextLayer, layer_id)
        if layer is None:
            raise KeyError(f"unknown text layer: {layer_id}")
        version = self.db.get(SourceVersion, source_version_id)
        if version is None:
            raise KeyError(f"unknown source version: {source_version_id}")
        created = updated = 0
        pieces = segment_text(content)
        for index, piece in enumerate(pieces):
            seg_id = det_id("seg", source_version_id, layer_id, piece["char_start"], piece["char_end"])
            loc = self.add_text_layer(source_version_id, piece["text"], layer.layer_type, language,
                                      page=piece.get("page"), block_id=piece.get("block_id"),
                                      char_start=piece["char_start"], char_end=piece["char_end"],
                                      parent_layer_id=layer_id, generated_by=layer.generated_by,
                                      model_version=layer.model_version, confidence=layer.confidence)
            existing = self.db.get(Segment, seg_id)
            metadata = {"piece_index": index, "layer_id": layer_id,
                        "char_start": piece["char_start"], "char_end": piece["char_end"]}
            if existing is None:
                self.db.add(Segment(id=seg_id, source_location_id=loc["location_id"], text_layer_id=layer_id,
                                    segment_type=piece["segment_type"], content=piece["text"],
                                    metadata_json=metadata))
                created += 1
            elif existing.content != piece["text"] or existing.segment_type != piece["segment_type"]:
                existing.content = piece["text"]
                existing.segment_type = piece["segment_type"]
                existing.metadata_json = metadata
                updated += 1
        self.db.commit()
        return {"segments_created": created, "segments_updated": updated, "total": len(pieces)}

    def ingest_parsed_document(self, source_version_id: str, parse_result: dict,
                              component: str, component_version: str | None) -> dict:
        """Consume the normalized DocumentParserAdapter output: pages with
        blocks in reading order, optional tables, optional page images."""
        language = parse_result.get("language") or "zho"
        stats = {"pages": 0, "blocks": 0, "layers": 0, "images": 0}
        page_iter = parse_result.get("pages") or [{"page": parse_result.get("page", 1),
                                                  "blocks": [{"block_id": "b0",
                                                              "text": parse_result.get("text", "")}]}]
        full_text_parts: list[str] = []
        for page in page_iter:
            page_no = page.get("page")
            stats["pages"] += 1
            blocks = page.get("blocks") or []
            ordered = sorted(blocks, key=lambda b: (b.get("reading_order", 0),
                                                    b.get("block_id") or ""))
            for block in ordered:
                text = block.get("text") or ""
                if not text.strip():
                    continue
                stats["blocks"] += 1
                full_text_parts.append(text)
                extra = {"parser": component, "parser_version": component_version}
                if block.get("bbox"):
                    extra["image_region"] = {"bbox": block["bbox"], "coordinate_space":
                                             block.get("coordinate_space", "PDF_POINTS")}
                if block.get("table_cells"):
                    extra["table_cells"] = block["table_cells"]
                self.add_text_layer(source_version_id, text, TextLayerType.TRANSCRIPTION.value,
                                    language, page=page_no, block_id=block.get("block_id") or f"b{stats['blocks']}",
                                    generated_by=f"{component}@{component_version}",
                                    confidence=block.get("confidence"), locator_extra=extra)
                stats["layers"] += 1
            for image in page.get("images") or []:
                stats["images"] += 1
                self.add_text_layer(source_version_id, image.get("text") or "",
                                    TextLayerType.ORIGINAL_IMAGE.value, "und",
                                    page=page_no, block_id=image.get("block_id"),
                                    generated_by=f"{component}@{component_version}",
                                    locator_extra={"image_ref": image.get("path") or image.get("ref"),
                                                   "bbox": image.get("bbox")})
        combined = "\n".join(full_text_parts)
        version_layer = None
        if combined.strip():
            version_layer = self.add_text_layer(source_version_id, combined,
                                                TextLayerType.TRANSCRIPTION.value, language,
                                                generated_by=f"{component}@{component_version}",
                                                locator_extra={"assembled_from": "page_blocks"})
            segmented = self.segment_version(source_version_id, version_layer["layer_id"], combined, language)
            stats["segments"] = segmented["total"]
        stats["document_layer_id"] = version_layer["layer_id"] if version_layer else None
        return stats

    def ingest_plain_text(self, source_version_id: str, content: str, language: str = "lzh",
                          layer_type: str = TextLayerType.TRANSCRIPTION.value,
                          generated_by: str = "NATIVE_TEXT") -> dict:
        layer = self.add_text_layer(source_version_id, content, layer_type, language,
                                    generated_by=generated_by)
        segmented = self.segment_version(source_version_id, layer["layer_id"], content, language)
        return {"layer_id": layer["layer_id"], "location_id": layer["location_id"],
                "segments": segmented["total"]}

    def layers_for_location(self, location_id: str) -> list[dict]:
        rows = self.db.scalars(select(TextLayer).where(TextLayer.source_location_id == location_id)).all()
        return [self._layer_dict(r) for r in rows]

    def trace_to_original(self, layer_id: str) -> list[dict]:
        """Walk the parent chain so a translation-derived Claim can always name
        the layer it ultimately rests on (P0-3, adversarial item 38)."""
        chain: list[dict] = []
        seen: set[str] = set()
        current = self.db.get(TextLayer, layer_id)
        while current is not None and current.id not in seen:
            seen.add(current.id)
            chain.append(self._layer_dict(current))
            if current.parent_layer_id is None:
                break
            current = self.db.get(TextLayer, current.parent_layer_id)
        return chain

    def delete_derived_for_version(self, source_version_id: str) -> dict:
        """Derived deletion must never touch vault bytes or Source/SourceVersion
        rows — that is Gate G2's guarantee, exercised here.

        The delete order is explicit because foreign keys are enforced: derived
        rows reference each other (evidence→claims, claims→source_locations,
        segments→text_layers, text_layers→text_layers), so parents can only go
        once every child that points at them is gone.
        """
        from pathlib import Path as _Path
        from sqlalchemy import text as sa_text
        from hcis.domain.models import Claim, Observation, Source, SourceVersion

        params = {"v": source_version_id}
        loc_sub = "SELECT id FROM source_locations WHERE source_version_id = :v"

        def rows_at(table: str) -> str:
            return f"SELECT id FROM {table} WHERE source_location_id IN ({loc_sub})"

        claims_sub = rows_at("claims")
        # EventCandidate and FactCandidate have no locus column (locked schema),
        # so their scope is the DependencyEdge the writer recorded for them.
        edge_pool = ("SELECT de.derived_ref FROM dependency_edges de"
                     " WHERE de.derived_ref IN ({pool})"
                     f" AND (de.upstream_ref IN ({loc_sub}) OR de.upstream_ref IN ({claims_sub})"
                     "     OR de.upstream_ref = :v)")
        events_sub = ("SELECT id FROM event_candidates WHERE id IN ("
                      + edge_pool.format(pool="SELECT id FROM event_candidates") + ")")
        facts_sub = ("SELECT id FROM fact_candidates WHERE id IN ("
                     + edge_pool.format(pool="SELECT id FROM fact_candidates") + ")")
        refs_union = " UNION ".join([
            loc_sub, rows_at("text_layers"), rows_at("segments"), claims_sub,
            rows_at("observations"), rows_at("textual_variants"), rows_at("historical_dates"),
            rows_at("historical_quantities"), rows_at("entity_mentions"), events_sub, facts_sub])

        counts: dict[str, int] = {}
        # Children before parents, and the bookkeeping rows (derived_states,
        # dependency_edges) go while the rows they describe still exist so their
        # scope can be a subquery. Scoping is *always* a subquery on the version:
        # an IN-list of ids would hit SQLite's bound-parameter ceiling on a
        # 10k-segment volume.
        ordered = [
            ("proxy_interpretations",
             f"DELETE FROM proxy_interpretations WHERE proxy_observation_id IN ({rows_at('observations')})"),
            ("text_normalization_candidates",
             f"DELETE FROM text_normalization_candidates WHERE source_location_id IN ({loc_sub})"),
            ("event_candidates", f"DELETE FROM event_candidates WHERE id IN ({events_sub})"),
            ("fact_candidates", f"DELETE FROM fact_candidates WHERE id IN ({facts_sub})"),
            ("evidence",
             f"DELETE FROM evidence WHERE claim_id IN ({claims_sub})"
             f" OR observation_id IN ({rows_at('observations')})"
             f" OR fact_candidate_id IN ({facts_sub})"),
            ("derived_states", f"DELETE FROM derived_states WHERE derived_ref IN ({refs_union})"),
            ("dependency_edges",
             f"DELETE FROM dependency_edges WHERE derived_ref IN ({refs_union})"
             f" OR upstream_ref IN ({refs_union}) OR upstream_ref = :v"),
            ("claims", f"DELETE FROM claims WHERE source_location_id IN ({loc_sub})"),
            ("observations", f"DELETE FROM observations WHERE source_location_id IN ({loc_sub})"),
            ("textual_variants", f"DELETE FROM textual_variants WHERE source_location_id IN ({loc_sub})"),
            ("historical_dates", f"DELETE FROM historical_dates WHERE source_location_id IN ({loc_sub})"),
            ("historical_quantities",
             f"DELETE FROM historical_quantities WHERE source_location_id IN ({loc_sub})"),
            ("entity_mentions", f"DELETE FROM entity_mentions WHERE source_location_id IN ({loc_sub})"),
            ("segments", f"DELETE FROM segments WHERE source_location_id IN ({loc_sub})"),
        ]
        for label, statement in ordered:
            counts[label] = self.db.execute(sa_text(statement), params).rowcount or 0
        # text_layers reference each other, so the parent links go first
        self.db.execute(sa_text(f"UPDATE text_layers SET parent_layer_id = NULL "
                                f"WHERE source_location_id IN ({loc_sub})"), params)
        counts["text_layers"] = self.db.execute(sa_text(
            f"DELETE FROM text_layers WHERE source_location_id IN ({loc_sub})"), params).rowcount or 0
        counts["source_locations"] = self.db.execute(sa_text(
            "DELETE FROM source_locations WHERE source_version_id = :v"), params).rowcount or 0
        # a group anchored here is gone; a group that just lost its last reading
        # carries no information either, and must not linger as an empty shell
        counts["variant_groups"] = self.db.execute(sa_text(
            "DELETE FROM variant_groups WHERE anchor_source_version_id = :v OR NOT EXISTS "
            "(SELECT 1 FROM textual_variants tv WHERE tv.variant_group_id = variant_groups.id)"),
            params).rowcount or 0
        counts["parsed_artifacts"] = self.db.execute(sa_text(
            "DELETE FROM parsed_artifacts WHERE source_version_id = :v"), params).rowcount or 0
        counts["dataset_ingest_reports"] = self.db.execute(sa_text(
            "DELETE FROM dataset_ingest_reports WHERE source_version_id = :v"), params).rowcount or 0
        self.db.commit()
        # Are the originals still there?  Answered from the library registry, not from
        # the path the version row remembers: a second copy on another library counts,
        # and an unmounted library is reported as OFFLINE rather than as bytes lost.
        from hcis.storage.vault_registry import VaultRegistry

        registry = VaultRegistry(self.db)
        digest = self.db.scalar(sa_text("SELECT sha256 FROM source_versions WHERE id = :v"), params)
        blob = registry.blob_for_sha(digest) if digest else None
        copies = registry.locations_for(blob["blob_id"]) if blob else []
        vault = [c["absolute_path"] for c in copies if c.get("absolute_path")]
        if not vault:
            # L2.1-LEGACY-READER: no blob was ever recorded for this version (a row from
            # before the tables existed), so the column is the only address it has.
            vault = [row[0] for row in self.db.execute(sa_text(
                "SELECT immutable_path FROM source_versions WHERE id = :v"), params).all()]
            present = all(_Path(v).exists() for v in vault)
            offline = False
        else:
            measured = registry.resolve_readable(sha256=digest)
            present = measured["status"] == "ONLINE"
            offline = measured["status"] == "CONTENT_OFFLINE"
        kept = {
            "source_versions": 1 if self.db.get(SourceVersion, source_version_id) is not None else 0,
            "sources": self.db.query(Source).count(),
            "claims": self.db.query(Claim).count(),
            "observations": self.db.query(Observation).count(),
        }
        return {"source_version_id": source_version_id, "deleted": counts, "kept": kept,
                "vault_paths": vault, "vault_bytes_present": present,
                "vault_bytes_offline": offline,
                "physical_copies": len(copies),
                "note": ("bytes reachable from a registered library" if present else
                         ("a registered library is offline; the source is not deleted" if offline
                          else "no reachable copy of the original bytes"))}

    @staticmethod
    def _layer_dict(row: TextLayer) -> dict:
        return {"layer_id": row.id, "layer_type": row.layer_type, "language": row.language,
                "script": row.script, "parent_layer_id": row.parent_layer_id,
                "source_location_id": row.source_location_id, "generated_by": row.generated_by,
                "model_version": row.model_version, "confidence": row.confidence,
                "content": row.content}


def script_for(text: str) -> str:
    if re.search(r"[\u4e00-\u9fff]", text or ""):
        return "Han"
    if re.search(r"[\u1800-\u18aa]", text or ""):
        # Manchu is written with the Mongolian script block (U+1800..U+18AA);
        # the narrow vertical-forms range missed every real Manchu letter.
        return "Manchu"
    if re.search(r"[ぁ-んァ-ン]", text or ""):
        return "Kana"
    if re.search(r"[가-힯]", text or ""):
        return "Hangul"
    if re.search(r"[A-Za-z0-9]", text or ""):
        return "Latin"
    return "Unknown"


def _quote_hash(text: str | None) -> str | None:
    if not text:
        return None
    import hashlib
    normalized = re.sub(r"\s+", "", text)
    return hashlib.sha256(normalized.encode("utf-8")).hexdigest()


def new_layer_id() -> str:
    return str(uuid.uuid4())
