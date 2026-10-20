"""PaddleOCRAdapter -- locked primary OCR (docs/04), behind the frozen
``OCRAdapter`` protocol.

Importing this module imports *nothing* heavy: ``paddleocr`` pulls in paddle and
takes seconds, so it is imported only when ``recognize()`` or ``health()``
actually needs the engine. ``hcis.adapters`` therefore stays importable on a
machine with no OCR installed.

Real behaviour measured on this host (2026-10-05) with paddleocr==3.7.0 /
paddlepaddle==3.1.1, lang="ch", PP-OCRv6_medium_det + PP-OCRv6_medium_rec:

1. **Model download works.** The default model hoster is reachable; models land
   in ``<PADDLE_PDX_CACHE_HOME>/official_models/PP-OCRv6_medium_{det,rec}``
   (default home ``~/.paddlex``).
2. **Paddle's C++ inference cannot open a non-ASCII model path.** With the
   default home under ``C:\\Users\\手艺人\\.paddlex`` every run dies with
   ``RuntimeError: (NotFound) Cannot open file ...\\inference.json`` even though
   the file exists. The adapter therefore redirects the cache home to an
   ASCII-only directory before constructing the engine, and reports which
   directory it used in ``health().detail``. This is a genuine environment
   constraint of the locked component, not a configuration preference.
3. **Quality by source type**, so nobody has to guess:
   * clean printed Chinese (楷体 render, 3 lines) -> 3/3 lines exact,
     confidence 0.995-0.999;
   * genuine 四庫全書 woodblock page (4592x3448, 皇明名臣經濟錄) -> 198 lines with
     boxes and confidences 0.59-0.998; the numeric registers came through
     essentially correctly (``户五十八萬九千二百九十六口五百一十六萬六``,
     ``夏秋二税共米麥二百四十一萬四千四百七十七``) -- usable, *but*
   * **reading order is wrong on vertical right-to-left pages**: PaddleOCR joins
     glyphs across adjacent columns, so the line sequence must not be treated as
     text order. ``recognize()`` flags this in ``warnings`` and
     ``layout_warning.vertical_cjk_suspected``.
   * genuine 永樂大典 manuscript crop (19 lines) -> fragmented, confidence
     0.16-0.99 and mostly wrong (``從人``, ``疑步``, ``火帝``). **Classical
     cursive manuscript OCR is poor with this build.** The pipeline must route
     such pages to transcription/philology, not pretend otherwise. OCR output is
     stored in ``ParsedArtifact``/``TextLayer(layer_type=OCR)`` only, never in a
     transcription-bearing layer (docs/30).

Because of (3), ``confidence_threshold`` and ``low_confidence_line_count`` are
returned rather than silently filtering: dropping a low-confidence line is how a
wrong reading becomes invisible.

The Source Vault is read-only to this adapter: PDF pages are rendered into a
derived scratch directory, never beside the source.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import subprocess
import sys
import threading
from pathlib import Path
from typing import Any

from hcis.adapters.contracts import AdapterHealth
from hcis.adapters.derived_dirs import (require_adapter_dir,
                               resolve_adapter_dir)

__all__ = ["PaddleOCRAdapter", "ascii_safe_cache_home", "resolve_paddle_versions"]

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg", ".tif", ".tiff", ".bmp", ".webp", ".gif"}
PDF_SUFFIXES = {".pdf"}

_ENGINE_LOCK = threading.Lock()


def resolve_paddle_versions() -> dict:
    """Exact package versions, without importing paddle (cheap and safe)."""
    out: dict[str, Any] = {"paddleocr": None, "paddlepaddle": None, "python": sys.version.split()[0]}
    from importlib.metadata import PackageNotFoundError, version
    for dist, key in (("paddleocr", "paddleocr"), ("paddlepaddle", "paddlepaddle")):
        try:
            out[key] = version(dist)
        except (PackageNotFoundError, Exception):
            out[key] = None
    return out


def ascii_safe_cache_home(explicit: str | Path | None = None) -> tuple[str, str, bool]:
    """Pick a model cache directory Paddle's C++ loader can actually open.

    Returns ``(path, reason, needed_redirect)``. Priority: explicit option ->
    ``HCIS_PADDLE_CACHE_DIR`` -> existing ASCII ``PADDLE_PDX_CACHE_HOME`` ->
    first writable ASCII candidate. A home containing non-ASCII characters (this
    box: ``C:\\Users\\手艺人``) is redirected, because paddle_inference raises
    ``NotFound`` on it for files that demonstrably exist.
    """
    candidates: list[tuple[str, str]] = []
    if explicit:
        candidates.append((str(explicit), "explicit_option"))
    env_dir = os.environ.get("HCIS_PADDLE_CACHE_DIR")
    if env_dir:
        candidates.append((env_dir, "env_HCIS_PADDLE_CACHE_DIR"))
    current = os.environ.get("PADDLE_PDX_CACHE_HOME")
    if current:
        candidates.append((current, "env_PADDLE_PDX_CACHE_HOME"))
    # RC1-ISO-2: the PaddleX cache used to default to ~/.paddlex, so an
    # unconfigured run created and filled a directory inside the user's home.
    # The shared resolver's tiers come next; when nothing is configured the
    # machine-wide and temporary locations below are tried instead.
    resolved = resolve_adapter_dir("paddleocr")
    if resolved is not None:
        candidates.append((str(resolved), "resolver_adapter_derived"))
    os_home = os.path.expanduser("~")  # read-only: only compared for ASCII-ness
    for base in (os.environ.get("SystemDrive", "C:"), "C:"):
        candidates.append((str(Path(base) / "\\Users\\Public\\hcis_paddlex"), "public_fallback"))
    candidates.append((str(Path(os.environ.get("TEMP") or "." ) / "hcis_paddlex"), "temp_fallback"))

    for path, reason in candidates:
        try:
            p = Path(path)
            p.mkdir(parents=True, exist_ok=True)
            probe = p / ".hcis_write_probe"
            probe.write_text("x", encoding="utf-8")
            probe.unlink(missing_ok=True)
        except Exception:
            continue
        is_ascii = path.isascii()
        if is_ascii:
            redirected = reason != "env_PADDLE_PDX_CACHE_HOME"
            return str(p.resolve()), reason, redirected or not os_home.isascii()
    # Nothing ASCII and writable: fall back to TEMP -- never to the user's home --
    # and let health() report the exact failure rather than pretending OCR works.
    return str(Path(os.environ.get("TEMP") or ".") / "hcis_paddlex"),         "temp_fallback_unchecked", True


def _model_dirs(cache_home: str | Path) -> dict[str, Any]:
    home = Path(cache_home)
    official = home / "official_models"
    found: dict[str, Any] = {"cache_home": str(home), "official_models_dir": str(official),
                             "present": [], "missing_expected": []}
    if official.is_dir():
        try:
            found["present"] = sorted(p.name for p in official.iterdir() if p.is_dir())
        except OSError:
            found["present"] = []
    return found


class PaddleOCRAdapter:
    """OCR through the locked contract.

    ``recognize(input_ref, options)`` accepts:

    * an image path (png/jpg/tiff/bmp/webp/gif),
    * a PDF path (``options["page"]`` selects a 1-based page; rendered at
      ``options["dpi"]``, default 200, into a derived directory),
    * ``{"image": path}`` / ``{"pdf": path, "page": n}`` /
      ``{"png_bytes": b"..."}``,
    * raw ``bytes`` (a PNG/JPEG).

    ``options`` also honours ``cache_dir``, ``lang``, ``models`` (explicit model
    names), ``use_doc_preprocessor``, ``use_textline_orientation``,
    ``confidence_threshold`` (report-only), ``return_word_box`` (default True),
    ``artifact_dir`` (write derived JSON), ``max_pages``.
    """

    name = "PaddleOCRAdapter"

    def __init__(self, *, cache_dir: str | Path | None = None, lang: str = "ch",
                 dpi: int = 200, artifact_dir: str | Path | None = None,
                 use_doc_preprocessor: bool = False,
                 use_textline_orientation: bool = False,
                 text_detection_model_name: str | None = None,
                 text_recognition_model_name: str | None = None,
                 return_word_box: bool = True,
                 auto_redirect_cache_home: bool = True) -> None:
        self.lang = lang
        self.dpi = int(dpi)
        self.artifact_dir = Path(artifact_dir) if artifact_dir else None
        self.use_doc_preprocessor = bool(use_doc_preprocessor)
        self.use_textline_orientation = bool(use_textline_orientation)
        self.text_detection_model_name = text_detection_model_name
        self.text_recognition_model_name = text_recognition_model_name
        self.return_word_box = bool(return_word_box)
        self._explicit_cache_dir = cache_dir
        self._auto_redirect = auto_redirect_cache_home
        self._engine = None
        self._engine_error: str | None = None
        self._engine_cache_home: str | None = None
        self._engine_build_sec: float | None = None
        self._lock = threading.Lock()
        self._resolved_cache_home: str | None = None

    # -- cache home -------------------------------------------------------- #
    def cache_home(self) -> tuple[str, str, bool]:
        if self._resolved_cache_home:
            return self._resolved_cache_home, "previously_resolved", True
        path, reason, redirected = ascii_safe_cache_home(
            self._explicit_cache_dir if self._explicit_cache_dir else
            (None if self._auto_redirect else os.environ.get("PADDLE_PDX_CACHE_HOME")))
        self._resolved_cache_home = path
        return path, reason, redirected

    # -- engine ------------------------------------------------------------ #
    def _ensure_engine(self):
        with self._lock:
            if self._engine is not None:
                return self._engine, None
            # The cache home MUST be redirected before ``import paddleocr``:
            # paddlex resolves its default model directory at import time, so a
            # later os.environ write is ignored by the already-imported module.
            home, reason, redirected = self.cache_home()
            if redirected and self._auto_redirect:
                os.environ["PADDLE_PDX_CACHE_HOME"] = home
            if os.environ.get("HCIS_PADDLE_DISABLE_SOURCE_CHECK", "1") == "1":
                os.environ.setdefault("PADDLE_PDX_DISABLE_MODEL_SOURCE_CHECK", "True")
            try:
                import paddleocr  # heavy import is deliberate: lazy only
            except Exception as exc:
                self._engine_error = f"{type(exc).__name__}: {str(exc)[:200]}"
                return None, self._engine_error
            kwargs: dict[str, Any] = {"lang": self.lang,
                                      "use_doc_orientation_classify": False,
                                      "use_doc_unwarping": self.use_doc_preprocessor,
                                      "use_textline_orientation": self.use_textline_orientation,
                                      "return_word_box": self.return_word_box}
            if self.text_detection_model_name:
                kwargs["text_detection_model_name"] = self.text_detection_model_name
            if self.text_recognition_model_name:
                kwargs["text_recognition_model_name"] = self.text_recognition_model_name
            started = _dt.datetime.now(_dt.timezone.utc)
            try:
                self._engine = paddleocr.PaddleOCR(**kwargs)
                self._engine_cache_home = home
                self._engine_build_sec = round(
                    (_dt.datetime.now(_dt.timezone.utc) - started).total_seconds(), 2)
                self._engine_error = None
                return self._engine, None
            except Exception as exc:
                detail = f"{type(exc).__name__}: {str(exc)[:400]}"
                # The exact failure we measured: a model path that exists but
                # cannot be opened, because the path is not ASCII.
                if "NotFound" in detail and "Cannot open file" in detail and not home.isascii():
                    detail += " | NON_ASCII_MODEL_CACHE_PATH (see ascii_safe_cache_home)"
                self._engine_error = detail
                return None, detail

    # -- contract: health -------------------------------------------------- #
    def health(self) -> AdapterHealth:
        versions = resolve_paddle_versions()
        home, reason, redirected = self.cache_home()
        models = _model_dirs(os.environ.get("PADDLE_PDX_CACHE_HOME") or home)
        base = (f"paddleocr={versions['paddleocr']} paddlepaddle={versions['paddlepaddle']} "
                f"python={versions['python']}; cache_home={home} ({reason}"
                f"{'; redirected for ASCII path' if redirected else ''}); "
                f"models={','.join(models['present']) or 'none'}")
        if versions["paddleocr"] is None or versions["paddlepaddle"] is None:
            missing = [k for k in ("paddleocr", "paddlepaddle") if versions[k] is None]
            return AdapterHealth(status="RESOURCES_MISSING", version=json.dumps(versions),
                                 detail=f"{base} | missing packages: {','.join(missing)}; "
                                        f"declared fallback = no OCR, job must be DEGRADED")
        if not models["present"]:
            return AdapterHealth(status="MODEL_MISSING", version=json.dumps(versions),
                                 detail=f"{base} | no models under {models['official_models_dir']}; "
                                        f"first recognize() will download from the model hoster")
        engine, error = self._ensure_engine()
        if engine is None:
            status = "DEGRADED" if "NotFound" in (error or "") else "RESOURCES_MISSING"
            return AdapterHealth(status=status, version=json.dumps(versions),
                                 detail=f"{base} | engine construction failed: {error}")
        try:
            import paddle
            paddle_version = getattr(paddle, "__version__", None)
            device = None
            try:
                device = paddle.device.get_device()
            except Exception:
                device = "cpu(default)"
        except Exception:
            paddle_version, device = versions["paddlepaddle"], "unknown"
        model_names = {"det": self.text_detection_model_name or "PP-OCRv6_medium_det(default)",
                       "rec": self.text_recognition_model_name or "PP-OCRv6_medium_rec(default)"}
        return AdapterHealth(
            status="READY",
            version=(f"paddleocr=={versions['paddleocr']},paddlepaddle=={versions['paddlepaddle']},"
                     f"paddle=={paddle_version},models={model_names['det']}+{model_names['rec']}"),
            detail=f"{base}; engine built in {self._engine_build_sec}s on device={device}; "
                   f"read-only over source; derived artefacts only")

    # -- contract: recognize ----------------------------------------------- #
    def recognize(self, input_ref: Any, options: dict | None = None) -> dict:
        opts = dict(options or {})
        started = _dt.datetime.now(_dt.timezone.utc)
        result: dict[str, Any] = {
            "adapter": self.name, "ok": False, "status": "OK",
            "input_ref": str(input_ref), "source_sha256": None,
            "page": opts.get("page"), "dpi": int(opts.get("dpi", self.dpi)),
            "lines": [], "text": "", "word_boxes": [],
            "ocr_model": None, "ocr_version": None, "pipeline_params": None,
            "counts": {}, "warnings": [], "diagnostics": [],
            "layout_warning": {"vertical_cjk_suspected": False, "detail": None},
            "immutable_source_untouched": True,
            "fallback_chain": ["PaddleOCRAdapter", "MinerUAdapter",
                               "embedded PDF text layer (NativePyMuPDFAdapter)", "no OCR -> DEGRADED job"],
        }
        versions = resolve_paddle_versions()
        result["ocr_version"] = versions

        if versions["paddleocr"] is None or versions["paddlepaddle"] is None:
            result["status"] = "RESOURCES_MISSING"
            result["degraded_reason"] = (f"paddleocr/paddlepaddle not importable: {versions}. "
                                         f"Declared fallback: no OCR -> job DEGRADED, never fake success.")
            result["diagnostics"].append({"code": "RESOURCES_MISSING", "detail": result["degraded_reason"]})
            return result

        # 1. resolve the thing to OCR into a file path paddle can read
        prepared = self._prepare_input(input_ref, opts)
        if not prepared.get("ok"):
            result.update(status=prepared.get("status", "INPUT_UNREADABLE"),
                          degraded_reason=prepared.get("detail"), ok=False)
            result["diagnostics"].append({"code": prepared.get("status", "INPUT_UNREADABLE"),
                                          "detail": prepared.get("detail")})
            return result
        target = prepared["path"]
        result["input_ref"] = str(prepared.get("original", target))
        result["derived_render_path"] = prepared.get("derived_path")
        result["page"] = prepared.get("page")
        result["dpi"] = prepared.get("dpi")
        try:
            result["source_sha256"] = hashlib.sha256(Path(str(input_ref)).read_bytes()).hexdigest()
        except Exception:
            pass

        # 2. engine
        engine, error = self._ensure_engine()
        if engine is None:
            result["status"] = "DEGRADED" if "NotFound" in (error or "") else "RESOURCES_MISSING"
            result["degraded_reason"] = f"OCR engine unavailable: {error}"
            result["diagnostics"].append({"code": "ENGINE_UNAVAILABLE", "detail": error})
            return result

        # 3. run
        threshold = float(opts.get("confidence_threshold", 0.0) or 0.0)
        try:
            raw = list(engine.predict(str(target)))
        except Exception as exc:
            result["status"] = "DEGRADED"
            result["degraded_reason"] = f"predict() raised {type(exc).__name__}: {str(exc)[:300]}"
            result["diagnostics"].append({"code": "PREDICT_FAILED", "detail": result["degraded_reason"]})
            return result

        lines: list[dict] = []
        per_page: list[dict] = []
        for page_pos, res in enumerate(raw):
            payload = self._unwrap(res)
            rec_texts = payload.get("rec_texts") or []
            rec_scores = payload.get("rec_scores") or []
            polys = payload.get("rec_polys") or payload.get("dt_polys") or []
            boxes = payload.get("rec_boxes") or []
            angles = payload.get("textline_orientation_angles") or []
            words = payload.get("text_word") or []
            word_boxes = payload.get("text_word_boxes") or []
            page_index = payload.get("page_index")
            page_lines: list[dict] = []
            for i, text in enumerate(rec_texts):
                score = float(rec_scores[i]) if i < len(rec_scores) else None
                poly = polys[i] if i < len(polys) else None
                box = boxes[i] if i < len(boxes) else None
                rect = self._poly_to_rect(poly) if poly is not None else (
                    [int(v) for v in list(box)[:4]] if box is not None and len(list(box)) >= 4 else None)
                entry = {"line_index": len(lines), "page_index": page_index,
                         "page_position": page_pos, "text": str(text),
                         "confidence": round(score, 6) if score is not None else None,
                         "bbox": rect,
                         "polygon": [[int(round(float(p[0]))), int(round(float(p[1])))] for p in poly]
                         if poly is not None and hasattr(poly, "__iter__") and len(poly) else None,
                         "textline_orientation_angle": (float(angles[i]) if i < len(angles) else None),
                         "below_threshold": bool(score is not None and score < threshold),
                         "chars": len(str(text))}
                if i < len(words):
                    w = words[i]
                    entry["words"] = list(w) if isinstance(w, (list, tuple)) else [str(w)]
                if i < len(word_boxes):
                    wb = word_boxes[i]
                    try:
                        entry["word_boxes"] = [[int(v) for v in list(b)[:4]] for b in wb]
                    except Exception:
                        entry["word_boxes"] = None
                lines.append(entry)
                page_lines.append(entry)
            per_page.append({"page_index": page_index, "line_count": len(page_lines), "lines": page_lines})
            result["pipeline_params"] = payload.get("text_det_params") or result.get("pipeline_params")
            result["text_type"] = payload.get("text_type")

        result["lines"] = lines
        result["pages"] = [{"page_index": p["page_index"], "line_count": p["line_count"]} for p in per_page]
        result["text"] = "\n".join(l["text"] for l in lines)
        result["word_boxes"] = [{"line_index": l["line_index"], "word_boxes": l.get("word_boxes")}
                                for l in lines if l.get("word_boxes")]
        result["ocr_model"] = {"det": self.text_detection_model_name or "PP-OCRv6_medium_det(default)",
                              "rec": self.text_recognition_model_name or "PP-OCRv6_medium_rec(default)",
                              "lang": self.lang, "use_textline_orientation": self.use_textline_orientation,
                              "use_doc_unwarping": self.use_doc_preprocessor,
                              "cache_home": self._engine_cache_home or self.cache_home()[0]}
        scores = [l["confidence"] for l in lines if l["confidence"] is not None]
        conf_mean = round(sum(scores) / len(scores), 4) if scores else None
        low = sum(1 for s in scores if s < 0.6)
        result["counts"] = {"pages": len(per_page), "lines": len(lines),
                            "chars": sum(l["chars"] for l in lines),
                            "words": sum(len(l.get("words") or []) for l in lines),
                            "word_box_lines": len(result["word_boxes"]),
                            "below_threshold": sum(1 for l in lines if l["below_threshold"]),
                            "low_confidence_line_count": low}
        result["quality"] = {"mean_confidence": conf_mean,
                             "min_confidence": round(min(scores), 4) if scores else None,
                             "max_confidence": round(max(scores), 4) if scores else None,
                             "low_confidence_ratio": round(low / max(len(scores), 1), 4),
                             "usable_for_transcription_candidate": bool(conf_mean is not None and conf_mean >= 0.9)}

        # 4. honest layout diagnosis (measured: vertical CJK breaks ordering)
        order_flags = self._reading_order_diagnostic(lines)
        if order_flags:
            result["warnings"].extend(order_flags)
            result["layout_warning"] = {"vertical_cjk_suspected": True, "detail": "; ".join(order_flags)}
        if conf_mean is not None and conf_mean < 0.75:
            result["warnings"].append(
                f"mean OCR confidence {conf_mean} < 0.75: treat as OCR_ERROR_CANDIDATE material only, "
                f"do not create a transcription-bearing TextLayer from it")
        result["epistemic_note"] = (
            "OCR text is a derived layer. It never overwrites the vault and must not be stored as an "
            "ORIGINAL_BEARING layer (hcis.core.enums_ext.ORIGINAL_BEARING_LAYERS = {TRANSCRIPTION}).")

        if not lines:
            result["status"] = "DEGRADED"
            result["degraded_reason"] = "no text lines detected (blank page, or script/model mismatch)"
            result["diagnostics"].append({"code": "NO_LINES", "detail": result["degraded_reason"]})
        else:
            result["ok"] = True
        result["elapsed_sec"] = round((_dt.datetime.now(_dt.timezone.utc) - started).total_seconds(), 3)
        result["engine_build_sec"] = self._engine_build_sec

        # 5. derived artefact persistence
        artifact_dir = opts.get("artifact_dir") or self.artifact_dir
        if artifact_dir:
            result["artifact_path"] = self._write_artifact(Path(target), result, Path(artifact_dir))
        return result

    # -- helpers ----------------------------------------------------------- #
    @staticmethod
    def _unwrap(res) -> dict:
        """Normalise a PaddleX Result into the raw dict of arrays."""
        for attr in ("json", "res"):
            holder = getattr(res, attr, None)
            if isinstance(holder, dict):
                inner = holder.get("res")
                return inner if isinstance(inner, dict) else holder
        if isinstance(res, dict):
            inner = res.get("res")
            return inner if isinstance(inner, dict) else res
        return {}

    @staticmethod
    def _poly_to_rect(poly) -> list[int]:
        xs, ys = [], []
        try:
            for point in poly:
                xs.append(float(point[0]))
                ys.append(float(point[1]))
        except Exception:
            return [0, 0, 0, 0]
        if not xs:
            return [0, 0, 0, 0]
        return [int(round(min(xs))), int(round(min(ys))), int(round(max(xs))), int(round(max(ys)))]

    @staticmethod
    def _reading_order_diagnostic(lines: list[dict]) -> list[str]:
        """Flag the vertical right-to-left failure we measured on real scans."""
        flags: list[str] = []
        boxes = [l["bbox"] for l in lines if l.get("bbox")]
        if len(boxes) >= 4:
            tall = sum(1 for b in boxes if (b[3] - b[1]) > 1.6 * max(1, (b[2] - b[0])))
            if tall / len(boxes) > 0.3:
                flags.append(
                    f"{tall}/{len(boxes)} line boxes are taller than wide: vertical CJK layout. "
                    f"PaddleOCR orders lines top-to-bottom/left-to-right and joins glyphs across "
                    f"adjacent columns, so line_index is NOT text reading order; re-columnise "
                    f"(e.g. by x-band) before any textual claim, or use MinerU/table layout output.")
            # a line whose bbox sits between two other lines' x ranges while its
            # index jumps is the observed symptom
            xs = sorted((b[0] + b[2]) / 2 for b in boxes)
            spread = (xs[-1] - xs[0]) / max(1.0, len(xs))
            if spread < 12:
                flags.append("line centres cluster in narrow x bands: single-column vertical strip; "
                             "line_index order must be verified against polygon coordinates")
        wide_overshoot = sum(1 for l in lines if l.get("bbox") and
                             (l["bbox"][2] - l["bbox"][0]) > 3 * max(1, l["bbox"][3] - l["bbox"][1])
                             and len(l["text"]) > 20)
        if wide_overshoot:
            flags.append(f"{wide_overshoot} long horizontal-looking lines detected on a page whose lines "
                         f"are mostly vertical: probable cross-column glyph merging")
        return flags

    def _prepare_input(self, input_ref: Any, opts: dict) -> dict:
        """Return {ok, path, page, dpi, derived_path, original} without ever
        writing next to the source."""
        dpi = int(opts.get("dpi", self.dpi))
        if isinstance(input_ref, dict):
            if input_ref.get("png_bytes") or input_ref.get("image_bytes"):
                blob = input_ref.get("png_bytes") or input_ref.get("image_bytes")
                return self._bytes_to_derived(blob, dpi, opts)
            inner = input_ref.get("image") or input_ref.get("path") or input_ref.get("file")
            page = input_ref.get("page") or opts.get("page")
            if inner is None and input_ref.get("pdf"):
                inner, page = input_ref["pdf"], page or 1
            if inner is None:
                return {"ok": False, "status": "INPUT_UNREADABLE",
                        "detail": f"dict input has no image/pdf/path key: {list(input_ref)}"}
            return self._prepare_input(str(inner), {**opts, "page": page, "dpi": dpi})

        if isinstance(input_ref, (bytes, bytearray)):
            return self._bytes_to_derived(bytes(input_ref), dpi, opts)

        path = Path(str(input_ref))
        if not path.exists():
            return {"ok": False, "status": "FILE_NOT_FOUND", "detail": str(path)}
        suffix = path.suffix.lower()
        if suffix in IMAGE_SUFFIXES:
            return {"ok": True, "path": str(path), "page": None, "dpi": None,
                    "original": str(path), "input_kind": "image"}
        if suffix == ".tif":
            # paddle reads tiff, but Pillow is our declared escape hatch
            return {"ok": True, "path": str(path), "page": None, "dpi": dpi,
                    "original": str(path), "input_kind": "image"}
        if suffix in PDF_SUFFIXES:
            page = int(opts.get("page") or 1)
            from hcis.adapters.native_pymupdf import NativePyMuPDFAdapter

            parser = NativePyMuPDFAdapter(dpi=dpi)
            scratch = Path(opts.get("derived_dir") or self._derived_root(path))
            out = scratch / f"{path.stem}_p{page}_{dpi}dpi.png"
            rendered = parser.render_page_to_file(str(path), page, out, dpi)
            if not rendered.get("ok"):
                return {"ok": False, "status": rendered.get("status", "RENDER_FAILED"),
                        "detail": rendered.get("detail")}
            return {"ok": True, "path": str(out), "page": page, "dpi": dpi,
                    "original": str(path), "input_kind": "pdf_rendered",
                    "derived_path": str(out),
                    "render": {k: rendered[k] for k in ("width_px", "height_px", "page_to_px_scale",
                                                        "width_pt", "height_pt") if k in rendered}}
        # last resort: let paddle try, but say what we are doing
        return {"ok": True, "path": str(path), "page": None, "dpi": dpi,
                "original": str(path), "input_kind": "unknown_suffix",
                "note": f"unrecognised suffix {suffix!r}; passing directly to PaddleOCR"}

    def _bytes_to_derived(self, blob: bytes, dpi: int, opts: dict) -> dict:
        root = Path(opts.get("derived_dir") or self._derived_root(None))
        digest = hashlib.sha256(blob).hexdigest()[:16]
        out = root / f"input_{digest}.png"
        try:
            out.write_bytes(blob)
        except OSError as exc:
            return {"ok": False, "status": "DERIVED_WRITE_FAILED", "detail": str(exc)}
        return {"ok": True, "path": str(out), "page": None, "dpi": dpi, "original": f"bytes:{digest}",
                "input_kind": "bytes", "derived_path": str(out)}

    @staticmethod
    def _derived_root(source: Path | None) -> str:
        """PHASE L1: one resolver, no per-adapter improvisation.

        The old order wrote ``<source>.parent/_hcis_derived/ocr`` -- i.e. derived
        output *beside the immutable vault bytes* (polluting the layer whose whole
        promise is that nothing is added there) -- and then fell back to the
        system temp directory.  Both are gone: the derived library answers, or the
        write refuses by name.
        """
        root = require_adapter_dir("paddleocr", extra_env=("HCIS_PADDLE_DERIVED_DIR",))
        root.mkdir(parents=True, exist_ok=True)
        return str(root)

    def _write_artifact(self, target: Path, result: dict, artifact_dir: Path) -> str | None:
        try:
            out = artifact_dir / "parsed" / "ocr"
            out.mkdir(parents=True, exist_ok=True)
            digest = (result.get("source_sha256") or hashlib.sha256(str(target).encode()).hexdigest())[:16]
            payload = {k: v for k, v in result.items() if k != "word_boxes"}
            path = out / f"{target.stem}_{digest}.json"
            path.write_text(json.dumps(payload, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
            result["artifact_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
            return str(path)
        except Exception as exc:
            result["warnings"].append(f"artifact write failed: {type(exc).__name__}: {exc}")
            return None

    # -- payloads for the persistence layer -------------------------------- #
    def to_parsed_artifact_payload(self, result: dict, *, source_version_id: str | None = None,
                                  artifact_path: str | None = None) -> dict:
        """Ready-to-insert shape for ``hcis.domain.models_ext.ParsedArtifact`` --
        kept out of the truth tables on purpose."""
        return {
            "source_version_id": source_version_id,
            "kind": "OCR",
            "storage_path": artifact_path or result.get("artifact_path"),
            "sha256": result.get("artifact_sha256") or result.get("source_sha256"),
            "payload_json": {k: result.get(k) for k in
                             ("page", "dpi", "counts", "quality", "ocr_model", "layout_warning", "text")},
            "diagnostics_json": {"status": result.get("status"),
                                 "degraded_reason": result.get("degraded_reason"),
                                 "diagnostics": result.get("diagnostics"),
                                 "warnings": result.get("warnings")},
            "component": self.name,
            "component_version": (result.get("ocr_version") or {}).get("paddleocr"),
            "model_version": json.dumps(result.get("ocr_model") or {}, ensure_ascii=False, sort_keys=True)[:200],
            "schema_valid": True,
        }

    def to_text_layer_rows(self, result: dict, *, language: str = "zh") -> list[dict]:
        """One TextLayer-shaped row per OCR line. ``layer_type`` is always OCR."""
        rows = []
        for line in result.get("lines", []):
            rows.append({"layer_type": "OCR", "language": language, "script": "Hani",
                         "content": line["text"], "confidence": line["confidence"],
                         "generated_by": self.name,
                         "model_version": json.dumps(result.get("ocr_model") or {}, ensure_ascii=False)[:120],
                         "locator_json": {"page": line.get("page_index"), "bbox": line.get("bbox"),
                                          "polygon": line.get("polygon"), "line_index": line["line_index"],
                                          "words": line.get("words"), "word_boxes": line.get("word_boxes")}})
        return rows
