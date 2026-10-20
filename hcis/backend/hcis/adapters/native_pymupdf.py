"""NativePyMuPDFAdapter -- the parser that must actually work on a real PDF.

Per docs/04 MinerU is the *locked primary* PDF parser and this adapter is its
declared fallback, but that makes it more important, not less: it is the only
parser guaranteed to run on this machine, and the epistemic pipeline cannot
produce a citable ``SourceLocation`` unless it does.

What it returns is designed around the locked ``SourceLocation`` columns
(``page, block_id, paragraph_id, char_start, char_end, sheet, row, column, cell,
quote_hash, locator_json``):

* every block gets a stable ``block_id`` and a *reading-order index*, so a
  citation survives re-parsing;
* every span carries absolute ``char_start`` / ``char_end`` into that page's own
  text (page-relative offsets are documented in the result so nobody compares
  offsets across pages);
* word boxes come from ``get_text("words")`` and image / table bounding boxes go
  into ``locator_json`` -- the vault is never written to, only derived artefacts;
* an image-only page is reported as ``needs_ocr`` with the chain
  MinerU -> here -> PaddleOCR made explicit, instead of returning empty text and
  letting a job claim success.

PyMuPDF (``import fitz``) is the only dependency; if it is missing ``health()``
reports ``RESOURCES_MISSING`` and ``parse`` returns a DEGRADED payload rather
than raising, because a worker must be able to fall back without crashing.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
from pathlib import Path
from typing import Any

from hcis.adapters.contracts import AdapterHealth

__all__ = ["NativePyMuPDFAdapter", "NativePdfAdapter", "PROSE_SEPARATORS"]

PROSE_SEPARATORS = "\n\r\t "
_DEFAULT_DPI = 200


def _fitz():
    try:
        import fitz  # PyMuPDF
        return fitz
    except Exception:  # pragma: no cover - depends on host
        return None


def _version_of(fitz_module) -> str:
    for attr in ("__version__", "VersionBind", "version", "pymupdf_version"):
        value = getattr(fitz_module, attr, None)
        if value:
            return str(value)
    try:
        from importlib.metadata import version
        return f"PyMuPDF=={version('pymupdf')}"
    except Exception:
        return "PyMuPDF:unknown"


def _clean(text: str) -> str:
    return (text or "").replace("\x00", "")


def _bbox(bbox) -> list[float]:
    try:
        x0, y0, x1, y1 = list(bbox)[:4]
        return [round(float(x0), 2), round(float(y0), 2), round(float(x1), 2), round(float(y1), 2)]
    except Exception:
        return [0.0, 0.0, 0.0, 0.0]


def sha256_text(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


class NativePyMuPDFAdapter:
    """``DocumentParserAdapter`` over PyMuPDF.

    ``parse(source_path, options)`` keys honoured in ``options``:
      ``pages`` (list of 1-based page numbers), ``max_pages`` (int),
      ``dpi`` (int, for raster pages handed to OCR), ``include_images`` (bool,
      default True), ``include_tables`` (bool, default True),
      ``include_words`` (bool, default True), ``table_strategy`` ("lines_strict"
      | "lines" | "fast", default "lines"), ``artifact_dir`` (Path-like: derived
      JSON artefact is written there -- never into the Source Vault),
      ``sort_reading_order`` (bool, default True), ``min_block_chars`` (int).
    """

    name = "NativePyMuPDFAdapter"

    def __init__(self, *, dpi: int = _DEFAULT_DPI, max_pages: int | None = None,
                 table_strategy: str = "lines", artifact_dir: str | Path | None = None) -> None:
        self.dpi = int(dpi)
        self.max_pages = max_pages
        self.table_strategy = table_strategy
        self.artifact_dir = Path(artifact_dir) if artifact_dir else None

    # -- contract ---------------------------------------------------------- #
    def health(self) -> AdapterHealth:
        fitz = _fitz()
        if fitz is None:
            return AdapterHealth(status="RESOURCES_MISSING", version=None,
                                 detail="PyMuPDF (import fitz) is not installed; PDF parsing unavailable")
        version = _version_of(fitz)
        try:
            # a real capability probe, not a version string: can we open a doc?
            doc = fitz.open()
            page = doc.new_page(width=100, height=100)
            page.insert_text((10, 20), "probe")
            ok = "probe" in page.get_text()
            table_probe = hasattr(page, "find_tables")
            doc.close()
        except Exception as exc:
            return AdapterHealth(status="DEGRADED", version=version,
                                 detail=f"PyMuPDF imported but self-probe failed: {type(exc).__name__}: {exc}")
        if not ok:
            return AdapterHealth(status="DEGRADED", version=version, detail="text extraction probe returned no text")
        if not table_probe:
            return AdapterHealth(status="DEGRADED", version=version,
                                 detail="page.find_tables() absent in this PyMuPDF build; tables degraded")
        return AdapterHealth(status="READY", version=version,
                             detail=f"read-only PDF parser; tables=find_tables; dpi={self.dpi}")

    def parse(self, source_path: str, options: dict | None = None) -> dict:
        return self._parse(source_path, options or {})

    # -- implementation ---------------------------------------------------- #
    def _parse(self, source_path: str, opts: dict) -> dict:
        started = _dt.datetime.now(_dt.timezone.utc)
        path = Path(source_path)
        result: dict[str, Any] = {
            "adapter": self.name,
            "adapter_version": None,
            "source_path": str(path),
            "source_sha256": None,
            "ok": False,
            "status": "OK",
            "pages": [],
            "document_text": "",
            "locations": [],
            "tables": [],
            "images": [],
            "reading_order": [],
            "needs_ocr_pages": [],
            "fallback_chain": ["MinerUAdapter", "NativePyMuPDFAdapter", "PaddleOCRAdapter"],
            "diagnostics": [],
            "warnings": [],
            "counts": {},
        }
        fitz = _fitz()
        if fitz is None:
            result["status"] = "RESOURCES_MISSING"
            result["diagnostics"].append({"code": "RESOURCES_MISSING",
                                          "detail": "PyMuPDF not installed; use MinerUAdapter or acquire the parser"})
            return result
        result["adapter_version"] = _version_of(fitz)

        if not path.exists():
            result["status"] = "FILE_NOT_FOUND"
            result["diagnostics"].append({"code": "FILE_NOT_FOUND", "detail": str(path)})
            return result
        try:
            result["source_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
        except OSError as exc:
            result["diagnostics"].append({"code": "HASH_FAILED", "detail": str(exc)})

        try:
            doc = fitz.open(str(path))
        except Exception as exc:
            result["status"] = "OPEN_FAILED"
            result["diagnostics"].append({"code": "OPEN_FAILED",
                                          "detail": f"{type(exc).__name__}: {exc}"})
            return result

        try:
            if doc.is_encrypted:
                try:
                    decrypted = doc.authenticate(opts.get("password") or "")
                except Exception as exc:
                    decrypted = False
                    result["warnings"].append(f"authenticate raised {type(exc).__name__}")
                if not decrypted:
                    result["status"] = "BLOCKED_ENCRYPTED"
                    result["diagnostics"].append({
                        "code": "BLOCKED_ENCRYPTED",
                        "detail": "PDF requires a password. Never bypassed: no password guessing, "
                                  "no DRM removal (docs/16). Job must be DEGRADED."})
                    doc.close()
                    return result

            meta = {}
            try:
                meta = {k: v for k, v in (doc.metadata or {}).items()
                        if isinstance(v, (str, int, float)) and k in
                        ("title", "author", "subject", "keywords", "creationDate",
                         "modDate", "producer", "creator", "format")}
            except Exception:
                pass
            result["metadata"] = meta
            result["page_count"] = doc.page_count

            wanted = opts.get("pages")
            max_pages = opts.get("max_pages", self.max_pages)
            include_images = bool(opts.get("include_images", True))
            include_tables = bool(opts.get("include_tables", True))
            include_words = bool(opts.get("include_words", True))
            sort_ro = bool(opts.get("sort_reading_order", True))
            table_strategy = opts.get("table_strategy", self.table_strategy)
            min_block_chars = int(opts.get("min_block_chars", 0))

            total_text_chars = 0
            image_total = 0
            table_total = 0

            for idx in range(doc.page_count):
                page_no = idx + 1
                if wanted and page_no not in {int(p) for p in wanted}:
                    continue
                if max_pages and len(result["pages"]) >= int(max_pages):
                    result["warnings"].append(f"max_pages={max_pages} reached; pages beyond are not parsed")
                    break

                page = doc.load_page(idx)
                page_text, blocks, spans_flat = self._page_text(fitz, page, sort_ro, min_block_chars)
                char_offset_base = total_text_chars
                total_text_chars += len(page_text) + (1 if page_text else 0)

                words = []
                if include_words:
                    try:
                        for w in page.get_text("words"):
                            x0, y0, x1, y1, wtext, wno, bno, lno = w[:8]
                            words.append({"word": _clean(str(wtext)), "word_no": int(wno),
                                          "block_no": int(bno), "line_no": int(lno),
                                          "bbox": [round(float(x0), 2), round(float(y0), 2),
                                                   round(float(x1), 2), round(float(y1), 2)]})
                    except Exception as exc:
                        result["warnings"].append(f"page {page_no}: words failed {type(exc).__name__}")

                page_images = []
                if include_images:
                    page_images = self._page_images(fitz, doc, page, page_no)
                    image_total += len(page_images)

                page_tables = []
                if include_tables:
                    page_tables = self._page_tables(fitz, page, page_no, table_strategy)
                    table_total += len(page_tables)

                rotation = int(getattr(page, "rotation", 0) or 0)
                rect = page.rect
                text_char_count = len(page_text.strip())
                needs_ocr = text_char_count < max(1, int(opts.get("min_text_chars", 8))) and (
                    bool(page_images) or rect.get_area() > 0)

                page_entry = {
                    "page": page_no,
                    "width": round(float(rect.width), 2), "height": round(float(rect.height), 2),
                    "rotation": rotation,
                    "text": page_text,
                    "text_char_count": text_char_count,
                    "document_char_start": char_offset_base,
                    "document_char_end": char_offset_base + len(page_text),
                    "blocks": blocks,
                    "spans": spans_flat,
                    "words": words,
                    "images": page_images,
                    "tables": page_tables,
                    "needs_ocr": needs_ocr,
                    "has_embedded_text": text_char_count > 0,
                    "dpi": int(opts.get("dpi", self.dpi)),
                }
                result["pages"].append(page_entry)
                if needs_ocr:
                    result["needs_ocr_pages"].append(page_no)

                for b in blocks:
                    result["locations"].append({
                        "page": page_no, "block_id": b["block_id"], "paragraph_id": b.get("paragraph_id"),
                        "char_start": b["char_start"], "char_end": b["char_end"],
                        "sheet": None, "row": None, "column": None, "cell": None,
                        "quote_hash": sha256_text(b["text"]),
                        "locator_json": {"page_bbox": b["bbox"], "reading_order": b["reading_order"],
                                         "block_type": b["type"], "page_size": [page_entry["width"], page_entry["height"]],
                                         "page_rotation": rotation, "dpi": page_entry["dpi"],
                                         "span_count": len(b.get("spans", [])),
                                         "font_names": sorted({s["font"] for s in b.get("spans", []) if s.get("font")}),
                                         "image_bbox_list": [im["bbox"] for im in page_images],
                                         "table_bbox_list": [t["bbox"] for t in page_tables],
                                         "word_boxes": [w["bbox"] for w in words][:400] if b.get("from_words") else None,
                                         "parser": self.name, "parser_version": result["adapter_version"]},
                    })
                for t in page_tables:
                    result["tables"].append(dict(t))
                for im in page_images:
                    result["images"].append(dict(im))
                for order, b in enumerate(blocks):
                    result["reading_order"].append({"page": page_no, "block_id": b["block_id"],
                                                    "reading_order": b["reading_order"],
                                                    "bbox": b["bbox"], "chars": len(b["text"])})

            result["document_text"] = "\n".join(p["text"] for p in result["pages"])
            result["counts"] = {
                "pages_parsed": len(result["pages"]),
                "document_pages": result.get("page_count", 0),
                "blocks": sum(len(p["blocks"]) for p in result["pages"]),
                "spans": sum(len(p["spans"]) for p in result["pages"]),
                "words": sum(len(p["words"]) for p in result["pages"]),
                "tables": table_total,
                "images": image_total,
                "text_chars": len(result["document_text"]),
                "locations": len(result["locations"]),
                "needs_ocr_pages": len(result["needs_ocr_pages"]),
            }
            result["ok"] = result["counts"]["text_chars"] > 0 or image_total > 0
            if not result["ok"]:
                result["status"] = "DEGRADED"
                result["diagnostics"].append({"code": "NO_CONTENT",
                                              "detail": "no extractable text and no images: empty or unsupported PDF"})
            elif result["needs_ocr_pages"]:
                result["status"] = "DEGRADED"
                result["degraded_reason"] = (
                    f"{len(result['needs_ocr_pages'])} page(s) carry no embedded text layer; "
                    f"OCR (PaddleOCRAdapter) required for citable text. Pages: {result['needs_ocr_pages'][:20]}")
                result["diagnostics"].append({"code": "NEEDS_OCR", "detail": result["degraded_reason"]})
        finally:
            try:
                doc.close()
            except Exception:
                pass

        result["elapsed_sec"] = round((_dt.datetime.now(_dt.timezone.utc) - started).total_seconds(), 3)
        result["immutable_source_untouched"] = True
        if opts.get("artifact_dir") or self.artifact_dir:
            result["artifact_path"] = self._write_artifact(
                path, result, Path(opts.get("artifact_dir") or self.artifact_dir))
        return result

    # -- page internals ---------------------------------------------------- #
    @staticmethod
    def _intra_block_offset(base: int, pieces: list[str], line_parts: list[str]) -> int:
        """Absolute char index inside the page text for a span of the current line.

        The block text joins its lines with "\\n", so every earlier line costs one
        separator more than its own length; ignoring that shifts every span after
        the first line one character to the left and breaks quote reconstruction.
        """
        joined = sum(len(p) for p in pieces) + (len(pieces) if pieces else 0)
        return base + joined + sum(len(x) for x in line_parts)

    def _page_text(self, fitz, page, sort_ro: bool, min_block_chars: int):
        """Blocks in reading order with absolute page char offsets per span."""
        try:
            data = page.get_text("dict", sort=sort_ro)
        except Exception:
            data = {"blocks": []}
        blocks: list[dict] = []
        spans_flat: list[dict] = []
        offset = 0
        order = 0
        for blk_no, block in enumerate(data.get("blocks", [])):
            btype = block.get("type")
            if btype == 1:      # image block
                continue
            lines = block.get("lines", [])
            if not lines:
                continue
            # vertical CJK pages: PyMuPDF keeps each column as a "line" group;
            # we join intra-block separators but never join across blocks.
            pieces: list[str] = []
            block_spans: list[dict] = []
            for line_no, line in enumerate(lines):
                line_text_parts = []
                for span_no, span in enumerate(line.get("spans", [])):
                    raw = _clean(span.get("text", ""))
                    if not raw.strip() and not raw:
                        continue
                    start = self._intra_block_offset(offset, pieces, line_text_parts)
                    end = start + len(raw)
                    entry = {"block_id": f"p{getattr(page, 'number', 0) + 1}b{blk_no}",
                             "block_no": blk_no, "line_no": line_no, "span_no": span_no,
                             "text": raw, "char_start": start, "char_end": end,
                             "bbox": _bbox(span.get("bbox")), "font": span.get("font"),
                             "size": round(float(span.get("size", 0) or 0), 2),
                             "flags": int(span.get("flags", 0) or 0),
                             "color": int(span.get("color", 0) or 0),
                             "direction": [round(float(x), 3) for x in (line.get("dir") or (1, 0))]}
                    block_spans.append(entry)
                    spans_flat.append(entry)
                    line_text_parts.append(raw)
                if line_text_parts:
                    pieces.append("".join(line_text_parts))
            if not pieces:
                continue
            text = "\n".join(pieces)
            if len(text.strip()) < min_block_chars:
                continue
            block_id = f"p{getattr(page, 'number', 0) + 1}b{blk_no}"
            blocks.append({"block_id": block_id, "block_no": blk_no, "type": "text",
                           "bbox": _bbox(block.get("bbox")), "text": text,
                           "char_start": offset, "char_end": offset + len(text),
                           "reading_order": order, "spans": block_spans,
                           "line_count": len(pieces),
                           "paragraph_id": f"{block_id}#para0",
                           "direction": [round(float(x), 3) for x in (lines[0].get("dir") or (1, 0))],
                           "from_words": False})
            offset += len(text) + 1
            order += 1
        return "\n".join(b["text"] for b in blocks), blocks, spans_flat

    def _page_images(self, fitz, doc, page, page_no: int) -> list[dict]:
        out: list[dict] = []
        try:
            listed = page.get_images(full=True)
        except Exception:
            return out
        for entry in listed:
            xref = entry[0]
            try:
                rects = page.get_image_rects(xref)
            except Exception:
                rects = []
            smask = entry[1] if len(entry) > 1 else 0
            info: dict[str, Any] = {"xref": int(xref), "page": page_no,
                                    "width_px": int(entry[2]), "height_px": int(entry[3]),
                                    "bpc": entry[5], "colorspace": entry[6],
                                    "name": entry[7], "has_smask": bool(smask)}
            if rects:
                info["bbox"] = _bbox(rects[0].rect if hasattr(rects[0], "rect") else rects[0])
                info["instance_count"] = len(rects)
            else:
                info["bbox"] = None
            try:
                pix = fitz.Pixmap(doc, xref)
                info["pixel_size"] = [pix.width, pix.height]
                info["n"] = pix.n
                info["alpha"] = bool(pix.alpha)
                info["colorspace_name"] = pix.colorspace.name if pix.colorspace else None
                if info["bbox"] is None:
                    info["bbox"] = [0.0, 0.0, float(pix.width), float(pix.height)]
            except Exception as exc:
                info["decode_error"] = f"{type(exc).__name__}: {str(exc)[:120]}"
            out.append(info)
        return out

    def _page_tables(self, fitz, page, page_no: int, strategy: str) -> list[dict]:
        try:
            finder = page.find_tables(strategy=strategy)
        except TypeError:
            try:
                finder = page.find_tables()
            except Exception:
                return []
        except Exception:
            return []
        out: list[dict] = []
        try:
            tables = list(finder.tables)
        except Exception:
            return out
        for t_no, table in enumerate(tables):
            rows: list[list[Any]] = []
            try:
                rows = [[("" if c is None else str(c)) for c in row] for row in table.extract()]
            except Exception as exc:
                out.append({"table_id": f"p{page_no}t{t_no}", "page": page_no,
                            "extract_error": type(exc).__name__})
                continue
            header = rows[0] if rows else []
            cells = [{"cell_ref": f"{chr(65 + ci)}{ri + 1}", "row": ri + 1, "column": ci + 1,
                      "text": cell}
                     for ri, row in enumerate(rows) for ci, cell in enumerate(row) if cell]
            out.append({"table_id": f"p{page_no}t{t_no}", "page": page_no,
                        "bbox": _bbox(table.bbox), "row_count": len(rows),
                        "column_count": max((len(r) for r in rows), default=0),
                        "header": header, "rows": rows[:60],
                        "cell_count": len(cells),
                        "cells": cells[:400],
                        "cells_outside": max(0, len(cells) - 400),
                        "strategy": strategy})
        return out

    # -- derived artefacts ------------------------------------------------- #
    def _write_artifact(self, source: Path, result: dict, artifact_dir: Path) -> str | None:
        """Write the parser output *outside* the vault; returns the path."""
        try:
            artifact_dir.mkdir(parents=True, exist_ok=True)
            target = artifact_dir / "parsed" / "pdf"
            target.mkdir(parents=True, exist_ok=True)
            digest = (result.get("source_sha256") or sha256_text(str(source)))[:16]
            payload = {k: v for k, v in result.items() if k != "document_text"}
            out = target / f"{source.stem}_{digest}.json"
            out.write_text(json.dumps(payload, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
            return str(out)
        except Exception as exc:
            result["warnings"].append(f"artifact write failed: {type(exc).__name__}: {exc}")
            return None

    # -- OCR bridge -------------------------------------------------------- #
    def render_page_png(self, source_path: str, page: int = 1, dpi: int | None = None) -> dict:
        """Render one page to PNG bytes so PaddleOCRAdapter can consume a PDF.

        Returns ``{ok, png_bytes, width_px, height_px, page, dpi}``; never writes
        to the vault (a derived path is optional via ``out_path``).
        """
        fitz = _fitz()
        if fitz is None:
            return {"ok": False, "status": "RESOURCES_MISSING", "detail": "PyMuPDF not installed"}
        use_dpi = int(dpi or self.dpi)
        path = Path(source_path)
        if not path.exists():
            return {"ok": False, "status": "FILE_NOT_FOUND", "detail": str(path)}
        try:
            doc = fitz.open(str(path))
            try:
                idx = int(page) - 1
                if idx < 0 or idx >= doc.page_count:
                    return {"ok": False, "status": "PAGE_OUT_OF_RANGE",
                            "detail": f"page {page} not in 1..{doc.page_count}"}
                p = doc.load_page(idx)
                zoom = use_dpi / 72.0
                pix = p.get_pixmap(matrix=fitz.Matrix(zoom, zoom), alpha=False)
                payload = {"ok": True, "png_bytes": pix.tobytes("png"), "page": int(page),
                           "dpi": use_dpi, "width_px": pix.width, "height_px": pix.height,
                           "width_pt": round(float(p.rect.width), 2),
                           "height_pt": round(float(p.rect.height), 2),
                           "page_to_px_scale": round(zoom, 6)}
            finally:
                doc.close()
        except Exception as exc:
            return {"ok": False, "status": "RENDER_FAILED",
                    "detail": f"{type(exc).__name__}: {str(exc)[:200]}"}
        return payload

    def render_page_to_file(self, source_path: str, page: int, out_path: str | Path,
                            dpi: int | None = None) -> dict:
        rendered = self.render_page_png(source_path, page, dpi)
        if not rendered.get("ok"):
            return rendered
        target = Path(out_path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(rendered.pop("png_bytes"))
        rendered["derived_png_path"] = str(target)
        return rendered

    def inspect_source(self, source_path: str) -> dict:
        """Cheap pre-flight: page count, text presence, encryption, size."""
        fitz = _fitz()
        path = Path(source_path)
        if fitz is None or not path.exists():
            return {"ok": False, "status": "RESOURCES_MISSING" if fitz is None else "FILE_NOT_FOUND"}
        try:
            doc = fitz.open(str(path))
        except Exception as exc:
            return {"ok": False, "status": "OPEN_FAILED", "detail": str(exc)[:200]}
        try:
            text_pages = 0
            for i in range(min(doc.page_count, 12)):
                if doc.load_page(i).get_text().strip():
                    text_pages += 1
            sampled = min(doc.page_count, 12)
            return {"ok": True, "page_count": doc.page_count, "bytes": path.stat().st_size,
                    "is_encrypted": bool(doc.is_encrypted), "metadata_format": (doc.metadata or {}).get("format"),
                    "sampled_pages": sampled, "pages_with_text_layer": text_pages,
                    "likely_needs_ocr": doc.page_count > 0 and text_pages == 0,
                    "has_toc": bool(doc.get_toc())}
        finally:
            doc.close()


# backwards-friendly alias; the integration matrix calls this capability
# "Native/PyMuPDF" and some call sites spell the class ``NativePdfAdapter``.
NativePdfAdapter = NativePyMuPDFAdapter
