"""NativePyMuPDFAdapter (the parser that must actually work) and the
MinerU -> PyMuPDF -> PaddleOCR fallback chain provenance."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

import fitz

from hcis.adapters.contracts import AdapterHealth
from hcis.adapters.mineru import MinerUAdapter
from hcis.adapters.native_pymupdf import NativePyMuPDFAdapter


@pytest.fixture(scope="module")
def pdf_fixture(tmp_path_factory) -> Path:
    """A real 3-page PDF: CJK+Latin prose, a ruled table, and an image-only page."""
    path = tmp_path_factory.mktemp("pdfs") / "fixture_mixed.pdf"
    doc = fitz.open()
    p1 = doc.new_page(width=595, height=842)
    p1.insert_textbox(fitz.Rect(50, 60, 545, 150),
                      "萬曆十五年，戶部奏北直隸戶口三十六萬四千五百。\n順天府屬州縣共十二處。",
                      fontsize=15, fontname="china-s")
    p1.insert_textbox(fitz.Rect(50, 170, 545, 240),
                      "The Treasury reported 364,500 households in Zhili in 1587.",
                      fontsize=12)
    p2 = doc.new_page(width=595, height=842)
    p2.insert_textbox(fitz.Rect(50, 40, 545, 70), "戶口與稅收統計", fontsize=14, fontname="china-s")
    data = [["年份", "府名", "戶數", "口數", "單位"],
            ["萬曆十五年", "順天府", "364500", "1024300", "戶"],
            ["萬曆十六年", "永平府", "281400", "889100", "戶"],
            ["萬曆十七年", "順天府", "365900", "1027800", "戶"]]
    for r, row in enumerate(data):
        for c, val in enumerate(row):
            rect = fitz.Rect(50 + c * 100, 90 + r * 26, 150 + c * 100, 116 + r * 26)
            p2.draw_rect(rect, color=(0, 0, 0), width=0.6)
            p2.insert_textbox(fitz.Rect(rect.x0 + 3, rect.y0 + 5, rect.x1 - 3, rect.y1 - 2), val,
                              fontsize=10, fontname="china-s")
    doc.new_page(width=595, height=842)  # page 3: intentionally blank -> needs OCR
    doc.save(str(path), deflate=True)
    doc.close()
    return path


@pytest.fixture(scope="module")
def image_only_pdf(tmp_path_factory) -> Path:
    """A PDF whose only content is a scanned image: no embedded text layer."""
    root = tmp_path_factory.mktemp("pdfs2")
    png = root / "scan.png"
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 400, 120))
    pix.set_rect(pix.irect, (255, 255, 255))
    page.insert_image(fitz.Rect(40, 40, 440, 160), pixmap=pix)
    out = root / "image_only.pdf"
    doc.save(str(out))
    doc.close()
    del png
    return out


def test_health_reports_ready_with_version():
    health = NativePyMuPDFAdapter().health()
    assert isinstance(health, AdapterHealth)
    assert health.status == "READY", health.detail
    assert health.version and "." in health.version


def test_real_pdf_parses_pages_blocks_and_reading_order(pdf_fixture):
    result = NativePyMuPDFAdapter().parse(str(pdf_fixture), {"max_pages": 2})
    assert result["ok"], result["diagnostics"]
    assert result["counts"]["pages_parsed"] == 2
    assert result["page_count"] == 3
    page = result["pages"][0]
    assert page["width"] == pytest.approx(595, abs=1)
    assert page["blocks"], "no blocks on a page that certainly has text"
    orders = [b["reading_order"] for b in page["blocks"]]
    assert orders == sorted(orders), "reading order must be monotonic"
    assert any("萬曆十五年" in b["text"] for b in page["blocks"])
    assert any("364,500" in b["text"] for b in page["blocks"])
    # every block must sit inside a real rectangle
    for b in page["blocks"]:
        x0, y0, x1, y1 = b["bbox"]
        assert x1 > x0 and y1 > y0


def test_char_offsets_are_exact_into_the_page_text(pdf_fixture):
    result = NativePyMuPDFAdapter().parse(str(pdf_fixture), {"max_pages": 1})
    page = result["pages"][0]
    text = page["text"]
    for block in page["blocks"]:
        sliced = text[block["char_start"]:block["char_end"]]
        assert sliced == block["text"], (
            f"char offsets do not reconstruct the block: {sliced[:40]!r} != {block['text'][:40]!r}")
    for span in page["spans"]:
        assert text[span["char_start"]:span["char_end"]] == span["text"]
    # offsets are page-relative; the result says so instead of letting a caller
    # compare page 1 offsets with page 2 offsets
    assert page["document_char_start"] is not None


def test_source_locations_carry_the_locked_columns(pdf_fixture):
    result = NativePyMuPDFAdapter().parse(str(pdf_fixture), {"max_pages": 1})
    loc = result["locations"][0]
    for key in ("page", "block_id", "paragraph_id", "char_start", "char_end",
                "sheet", "row", "column", "cell", "quote_hash", "locator_json"):
        assert key in loc
    assert loc["page"] == 1
    assert loc["sheet"] is None and loc["cell"] is None
    assert len(loc["quote_hash"]) == 64
    assert hashlib.sha256(result["pages"][0]["blocks"][0]["text"].encode()).hexdigest() == loc["quote_hash"]
    assert "page_bbox" in loc["locator_json"] and "reading_order" in loc["locator_json"]


def test_tables_are_found_with_cells(pdf_fixture):
    result = NativePyMuPDFAdapter().parse(str(pdf_fixture), {"pages": [2]})
    assert result["counts"]["tables"] >= 1, "a ruled 4x5 table must be detected"
    table = result["tables"][0]
    assert table["row_count"] >= 4 and table["column_count"] >= 5
    assert table["bbox"][2] > table["bbox"][0]
    flat = json.dumps(table["cells"], ensure_ascii=False)
    assert "順天府" in flat and "364500" in flat
    for cell in table["cells"][:5]:
        assert cell["cell_ref"][0].isalpha() and cell["row"] >= 1


def test_image_only_page_is_flagged_not_silently_empty(image_only_pdf):
    result = NativePyMuPDFAdapter().parse(str(image_only_pdf))
    assert result["status"] == "DEGRADED"
    assert result["needs_ocr_pages"] == [1]
    assert result["degraded_reason"]
    assert "OCR" in result["degraded_reason"]
    assert result["counts"]["images"] >= 1
    assert result["pages"][0]["has_embedded_text"] is False


def test_render_page_for_ocr_produces_a_real_png(pdf_fixture, tmp_path):
    adapter = NativePyMuPDFAdapter(dpi=150)
    rendered = adapter.render_page_png(str(pdf_fixture), page=1, dpi=150)
    assert rendered["ok"]
    assert rendered["png_bytes"][:8] == b"\x89PNG\r\n\x1a\n"
    assert rendered["width_px"] > rendered["height_px"] * 0.5
    out = tmp_path / "p1.png"
    file_report = adapter.render_page_to_file(str(pdf_fixture), 1, out, 150)
    assert out.exists() and out.stat().st_size > 500
    assert file_report["derived_png_path"] == str(out)
    bad = adapter.render_page_png(str(pdf_fixture), page=99)
    assert bad["ok"] is False and bad["status"] == "PAGE_OUT_OF_RANGE"


def test_parse_never_writes_into_the_source_directory(pdf_fixture, tmp_path):
    before = sorted(p.name for p in pdf_fixture.parent.iterdir())
    outside = tmp_path / "derived"
    NativePyMuPDFAdapter().parse(str(pdf_fixture), {"artifact_dir": str(outside)})
    after = sorted(p.name for p in pdf_fixture.parent.iterdir())
    assert before == after, "parser artefacts leaked next to the source"
    assert (outside / "parsed" / "pdf").is_dir()
    assert any((outside / "parsed" / "pdf").glob("*.json"))
    assert pdf_fixture.stat().st_size > 0
    # the default run has no artefact directory at all: still nothing lands
    # beside the vault file
    NativePyMuPDFAdapter().parse(str(pdf_fixture))
    assert sorted(p.name for p in pdf_fixture.parent.iterdir()) == before
    assert NativePyMuPDFAdapter().parse(str(pdf_fixture))["immutable_source_untouched"] is True


def test_missing_file_and_encrypted_pdf_report_honestly(tmp_path):
    missing = NativePyMuPDFAdapter().parse(str(tmp_path / "nope.pdf"))
    assert missing["status"] == "FILE_NOT_FOUND" and missing["ok"] is False

    enc = tmp_path / "locked.pdf"
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "secret")
    doc.save(str(enc), encryption=fitz.PDF_ENCRYPT_AES_256, owner_pw="o", user_pw="u")
    doc.close()
    result = NativePyMuPDFAdapter().parse(str(enc))
    assert result["status"] == "BLOCKED_ENCRYPTED"
    assert result["ok"] is False
    assert "never" in result["diagnostics"][0]["detail"].lower() or "password" in result["diagnostics"][0]["detail"].lower()
    # supplying the password is allowed: that is authorisation, not a bypass
    opened = NativePyMuPDFAdapter().parse(str(enc), {"password": "u"})
    assert opened["ok"] is True


# --------------------------------------------------------------------------- #
# fallback chain
# --------------------------------------------------------------------------- #
def test_mineru_health_never_claims_ready_without_resources(tmp_path, monkeypatch):
    monkeypatch.delenv("HCIS_MINERU_PY", raising=False)
    monkeypatch.delenv("HCIS_MINERU_VENV", raising=False)
    monkeypatch.delenv("HCIS_MINERU_CLI", raising=False)
    monkeypatch.setenv("PATH", str(tmp_path))
    adapter = MinerUAdapter(python_executable=None, cli_path=None)
    health = adapter.health()
    assert health.status == "RESOURCES_MISSING", health.detail
    assert "fallback" in (health.detail or "").lower()
    assert "22f5abb" in (health.version or "") or "22f5abb" in (health.detail or "")


def test_mineru_parse_falls_back_and_labels_provenance(pdf_fixture, monkeypatch, tmp_path):
    monkeypatch.delenv("HCIS_MINERU_PY", raising=False)
    monkeypatch.delenv("HCIS_MINERU_VENV", raising=False)
    monkeypatch.delenv("HCIS_MINERU_CLI", raising=False)
    monkeypatch.setenv("PATH", str(tmp_path))
    adapter = MinerUAdapter(python_executable=None, cli_path=None)
    result = adapter.parse(str(pdf_fixture), {"max_pages": 2})
    assert result["used_fallback"] is True
    assert result["requested_adapter"] == "MinerUAdapter"
    assert "NativePyMuPDFAdapter" in result["produced_by"]
    assert result["locked_primary_unavailable"] is True
    # provenance is a fact about who produced the text, not a word in a string:
    # the producer must be the fallback, the requestor must stay MinerU, and the
    # warning must forbid crediting MinerU for these layers.
    assert result["produced_by"] != result["requested_adapter"] == "MinerUAdapter"
    assert result["adapter"] == "NativePyMuPDFAdapter"
    assert "MinerU" in result["provenance_warning"]
    assert "NativePyMuPDFAdapter" in result["provenance_warning"]
    assert result["mineru_status"] == "RESOURCES_MISSING"
    # the fallback still has to produce citable locations
    assert result["locations"] and result["pages"]


def test_mineru_can_be_told_not_to_fall_back(pdf_fixture, monkeypatch, tmp_path):
    monkeypatch.delenv("HCIS_MINERU_PY", raising=False)
    monkeypatch.delenv("HCIS_MINERU_VENV", raising=False)
    monkeypatch.delenv("HCIS_MINERU_CLI", raising=False)
    monkeypatch.setenv("PATH", str(tmp_path))
    result = MinerUAdapter(python_executable=None, cli_path=None).parse(
        str(pdf_fixture), {"fallback": False})
    assert result["ok"] is False
    assert result["status"] == "RESOURCES_MISSING"
    assert result["fallback_chain"] == ["MinerUAdapter", "NativePyMuPDFAdapter", "PaddleOCRAdapter"]


def test_chain_status_lists_every_link(pdf_fixture, monkeypatch, tmp_path):
    monkeypatch.delenv("HCIS_MINERU_PY", raising=False)
    monkeypatch.delenv("HCIS_MINERU_VENV", raising=False)
    monkeypatch.setenv("PATH", str(tmp_path))
    status = MinerUAdapter(python_executable=None, cli_path=None).chain_status()
    assert status["chain"][0] == "MinerUAdapter"
    assert status["locked_primary"]["status"] == "RESOURCES_MISSING"
    assert {f["adapter"] for f in status["fallbacks"]} == {"NativePyMuPDFAdapter", "PaddleOCRAdapter"}
    assert status["effective_parser"] == "NativePyMuPDFAdapter"
    assert status["degraded"] is True


def test_inspect_source_reports_likely_needs_ocr(pdf_fixture, image_only_pdf):
    adapter = NativePyMuPDFAdapter()
    assert adapter.inspect_source(str(pdf_fixture))["pages_with_text_layer"] >= 1
    scanned = adapter.inspect_source(str(image_only_pdf))
    assert scanned["likely_needs_ocr"] is True and scanned["page_count"] == 1
    assert adapter.inspect_source("Z:/nope.pdf")["status"] == "RESOURCES_MISSING" or \
        adapter.inspect_source("Z:/nope.pdf")["ok"] is False
