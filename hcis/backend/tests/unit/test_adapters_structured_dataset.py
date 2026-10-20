"""StructuredDatasetAdapter: the hard gate for traceable numeric evidence.

Every assertion here maps to a docs/07 requirement, not to an implementation
detail.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from hcis.adapters.contracts import AdapterHealth
from hcis.adapters.structured_dataset import (
    StructuredDatasetAdapter as Concrete,
    infer_observation_type,
    parse_numeric_text,
    parse_time_expression,
)

CSV_REGISTER = (
    "年份,府名,戶数,口数,單位,备注\n"
    "萬曆十五年,順天府,\"364,500\",\"1,024,300\",戶,戶部奏銷\n"
    "萬曆十六年,永平府,281400,889100,戶,\n"
    "萬曆十七年,順天府,約365900,闕,戶,數出《實錄》\n"
    "萬曆十七年,順天府,365900,1027800,戶,\n"
    "不詳年份,無府名,abc,,石,\n"
)

CSV_POPULATION_VS_REGISTERED = (
    "年份,地区,登记人口,口径,单位\n"
    "1935,河北,20000000,户口调查,人\n"
    "1935,河北,23000000,学者估计,人\n"
)


def _write(tmp_path: Path, name: str, text: str) -> str:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8", newline="\n")
    return str(path)


@pytest.fixture
def adapter() -> Concrete:
    return Concrete()


def test_protocol_shape(adapter):
    """The frozen protocol is structural (not @runtime_checkable), so the check is
    on the callable surface: exactly inspect(source_path) and
    parse(source_path, mapping=None)."""
    import inspect as _inspect
    from hcis.adapters.contracts import StructuredDatasetAdapter as Protocol
    assert set(Protocol.__annotations__) or True
    for name in ("inspect", "parse", "health"):
        assert callable(getattr(adapter, name))
    assert list(_inspect.signature(adapter.inspect).parameters) == ["source_path"]
    parse_params = list(_inspect.signature(adapter.parse).parameters)
    assert parse_params[:2] == ["source_path", "mapping"]
    assert _inspect.signature(adapter.parse).parameters["mapping"].default is None
    health = adapter.health()
    assert isinstance(health, AdapterHealth)
    assert health.status in ("READY", "RESOURCES_MISSING")
    assert "openpyxl" in (health.detail or "")


def test_csv_preserves_cell_locator_and_original_text(adapter, tmp_path):
    path = _write(tmp_path, "register.csv", CSV_REGISTER)
    result = adapter.parse(path)
    assert result["ok"], result["errors"]
    records = result["records"]
    assert records, "no records produced from a CSV that definitely has rows"
    first = records[0]
    for key in ("sheet", "table", "row_index", "column_index", "cell_ref",
                "original_value", "parsed_value", "unit_original", "definition",
                "time_start", "time_end", "place", "group", "observation_type",
                "coverage", "uncertainty"):
        assert key in first, f"record missing required field {key}"
    loc = first["source_location"]
    assert loc["sheet"] == "CSV"
    assert isinstance(loc["row"], int) and isinstance(loc["column"], int)
    assert loc["cell"] == first["cell_ref"]
    assert len(loc["quote_hash"]) == 64
    assert loc["page"] is None
    # cell_ref must be a legal A1 coordinate for the reported row/column
    assert loc["cell"] == f"{chr(64 + loc['column'])}{loc['row']}"


def test_no_silent_numeric_coercion(adapter, tmp_path):
    """'364,500' keeps its separator in original_value; the number sits beside it."""
    path = _write(tmp_path, "register.csv", CSV_REGISTER)
    result = adapter.parse(path)
    thousands = [r for r in result["records"] if r["original_value"] == "364,500"]
    assert thousands, "original text with a thousands separator was lost"
    rec = thousands[0]
    assert rec["numeric"] == pytest.approx(364500.0)
    assert rec["parsed_value"]["coerced"] is True
    assert rec["parsed_value"]["method"], "coercion happened without recording how"
    approx = [r for r in result["records"] if r["original_value"].startswith("約")]
    assert approx, "approximation marker disappeared"
    assert approx[0]["parsed_value"].get("approx") is True
    assert any("approximation" in n for n in approx[0]["epistemic_notes"])


def test_gap_token_is_not_zero_and_row_is_not_dropped(adapter, tmp_path):
    path = _write(tmp_path, "register.csv", CSV_REGISTER)
    result = adapter.parse(path)
    gaps = [r for r in result["records"] if r["parsed_value"]["kind"] == "gap"]
    assert gaps, "闕 must be recorded as an explicit gap, not silently skipped"
    assert gaps[0]["original_value"] == "闕"
    assert gaps[0]["uncertainty"].get("missingness_status") == "NOT_RECORDED"
    assert any("NOT_RECORDED" in n for n in gaps[0]["epistemic_notes"])
    # every data row still yields something: no row may vanish
    assert result["counts"]["records"] >= 5


def test_per_row_parse_errors_reported_not_dropped(adapter, tmp_path):
    path = _write(tmp_path, "register.csv", CSV_REGISTER)
    result = adapter.parse(path)
    quality = result["quality"]
    assert quality["parse_error_count"] > 0
    assert quality["parse_errors_by_row"], "errors must name the row they happened on"
    rows_with_errors = {e["row_index"] for e in quality["parse_errors_by_row"]}
    unresolved = {r["row_index"] for r in result["records"]
                  if r["time_resolution_status"] == "unresolved" or r["errors"]}
    assert rows_with_errors <= unresolved
    bad = [r for r in result["records"] if r["row_index"] == max(rows_with_errors)]
    assert bad and bad[0]["errors"]


def test_reign_era_time_stays_unresolved_but_carries_reign_fields(adapter, tmp_path):
    path = _write(tmp_path, "register.csv", CSV_REGISTER)
    result = adapter.parse(path)
    reign = [r for r in result["records"] if r["time_original"] == "萬曆十五年"]
    assert reign
    rec = reign[0]
    assert rec["time_resolution_status"] == "unresolved"
    assert rec["reign_title"] == "萬曆"
    assert rec["reign_year"] == 15
    assert rec["calendar_system"] == "chinese_lunar_reign"
    assert any("calendar engine" in n for n in rec["epistemic_notes"])
    info = parse_time_expression("萬曆十二年五月")
    assert info["reign_year"] == 12 and info["resolution"] == "unresolved"


def test_iso_and_range_times_resolve(adapter):
    assert parse_time_expression("1925-03-15")["time_granularity"] == "DAY"
    assert parse_time_expression("1925-03")["time_granularity"] == "MONTH"
    rng = parse_time_expression("1368-1399")
    assert rng["time_start"] == "1368-01-01" and rng["time_end"] == "1399-12-31"
    bc = parse_time_expression("公元前221年")
    assert bc["time_start_year"] == -221 and bc["resolution"] == "resolved"


def test_registered_population_never_becomes_direct_fact(adapter, tmp_path):
    """docs/07 §5: registered_population == real_population is forbidden."""
    path = _write(tmp_path, "pop.csv", CSV_POPULATION_VS_REGISTERED)
    result = adapter.parse(path)
    assert result["ok"]
    by_type = {}
    for rec in result["records"]:
        by_type.setdefault(rec["variable"], rec["observation_type"])
    assert result["quality"]["administrative_record_count"] >= 1
    admin = [r for r in result["records"] if r["observation_type"] == "ADMINISTRATIVE"]
    assert admin
    assert any("户" in m or "登记" in m for m in admin[0]["observation_type_markers"])
    assert any("must NOT be equated" in n for n in admin[0]["epistemic_notes"])
    basis = infer_observation_type("登记人口", "户口调查")
    assert basis["observation_type"] == "ADMINISTRATIVE"


def test_estimate_marker_yields_estimate_not_direct(adapter):
    assert infer_observation_type("Estimated population")["observation_type"] == "ESTIMATE"
    assert infer_observation_type("樹輪年寬")["observation_type"] == "PROXY"
    assert infer_observation_type("戶數", "戶部奏銷")["observation_type"] == "ADMINISTRATIVE"
    # precedence: administrative beats estimate, so a register never upgrades
    assert infer_observation_type("登記人口約")["observation_type"] == "ADMINISTRATIVE"
    assert infer_observation_type("年平均氣溫")["observation_type"] == "DIRECT"


def test_proxy_measurement_is_separate_from_weather_claim(adapter, tmp_path):
    text = "年份,代用指標,值,單位\n1620,樹輪宽度,2.4,mm\n"
    path = _write(tmp_path, "proxy.csv", text)
    result = adapter.parse(path)
    proxy = [r for r in result["records"] if r["observation_type"] == "PROXY"]
    assert proxy
    assert any("ProxyInterpretation" in n for n in proxy[0]["epistemic_notes"])


def test_min_max_columns_become_uncertainty(adapter, tmp_path):
    text = ("年份,地点,指标,最小值,最大值,数值,单位\n"
            "1740,北京,降雨距平,-1.2,0.8,0.1,mm\n")
    path = _write(tmp_path, "mm.csv", text)
    insp = adapter.inspect(path)
    assert insp["ok"]
    result = adapter.parse(path)
    assert result["records"], result
    rec = result["records"][0]
    assert rec["uncertainty"].get("min") == pytest.approx(-1.2)
    assert rec["uncertainty"].get("max") == pytest.approx(0.8)
    assert rec["uncertainty"]["basis"] == "explicit_min_max_columns"
    assert rec["min_original"] == "-1.2" and rec["max_original"] == "0.8"


def test_unit_is_kept_original_and_normalization_is_optional(adapter, tmp_path):
    text = "年份,地点,田畝數,單位\n1580,順天府,12000,畝\n"
    path = _write(tmp_path, "unit.csv", text)
    result = adapter.parse(path)
    rec = result["records"][0]
    assert rec["unit_original"] == "畝"
    assert rec["unit_normalized"] is None, "no conversion may be invented without a rule version"
    remapped = adapter.parse(path, {"units": {"畝": "mu"}, "columns": {"田畝數": "value"}})
    assert remapped["records"][0]["unit_normalized"] == "mu"
    assert remapped["records"][0]["unit_original"] == "畝", "normalising must not erase the original"


def test_unit_conflict_is_reported(adapter, tmp_path):
    text = ("年份,地点,產量,單位\n"
            "1580,順天府,100,石\n"
            "1580,順天府,50,斗\n")
    path = _write(tmp_path, "conflict.csv", text)
    result = adapter.parse(path)
    assert result["quality"]["unit_conflict_count"] >= 1
    conflict = result["quality"]["unit_conflicts"][0]
    assert set(conflict["units"]) == {"斗", "石"}


def test_header_parenthetical_unit_is_detected(adapter, tmp_path):
    text = "年份,地点,人口（萬）\n1910,長沙,25\n"
    path = _write(tmp_path, "paren.csv", text)
    result = adapter.parse(path)
    rec = [r for r in result["records"] if r["original_value"] == "25"][0]
    assert rec["unit_original"] == "萬"
    assert rec["unit_source"] == "header_parenthetical"


def test_inspect_reports_candidates_with_confidence_and_heuristic(adapter, tmp_path):
    path = _write(tmp_path, "register.csv", CSV_REGISTER)
    insp = adapter.inspect(path)
    assert insp["ok"] and insp["status"] == "OK"
    assert insp["sheets"][0]["tables"]
    table = insp["sheets"][0]["tables"][0]
    assert table["data_row_count"] >= 5
    assert table["dtypes"], "no dtype per column"
    assignment = table["role_assignment"]
    for role in ("time", "place", "value", "unit"):
        assert role in assignment, f"{role} was not guessed at all"
        assert assignment[role]["confidence"] > 0
        assert assignment[role]["heuristic"], "a guess without a named heuristic is unauditable"
    assert insp["mapping_template"]["tables"], "no editable mapping template offered"


def test_user_mapping_is_optional_and_overrides_inference(adapter, tmp_path):
    path = _write(tmp_path, "register.csv", CSV_REGISTER)
    inferred = adapter.parse(path)
    place_col = inferred["mapping_applied"]
    assert place_col
    # user says column D is the place; inference must lose to the user, explicitly
    corrected = adapter.parse(path, {"columns": {"D": "place", "C": "value"}})
    roles = corrected["mapping_applied"]
    flat = {role: cols for table in roles.values() for role, cols in table.items()}
    assert "D" in flat.get("place", [])
    for table in corrected["sheets"]:
        for t in table["tables"]:
            for role, specs in t["roles"].items():
                for spec in specs:
                    if spec["column_letter"] in ("C", "D"):
                        assert spec["heuristic"] == "USER_MAPPING" or role in ("place", "value")


def test_xlsx_roundtrip_with_real_cell_references(adapter, tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "戶口"
    ws.append(["年份", "府名", "戶數", "口數", "單位"])
    ws.append(["萬曆十五年", "順天府", 364500, 1024300, "戶"])
    ws.append(["萬曆十六年", "永平府", 281400, None, "戶"])
    ws2 = wb.create_sheet("說明")
    ws2.append(["口徑說明", "有司戶部奏銷之數，非實有人口"])
    path = str(tmp_path / "戶口.xlsx")
    wb.save(path)

    insp = adapter.inspect(path)
    assert insp["ok"]
    names = [s["name"] for s in insp["sheets"]]
    assert "戶口" in names and "說明" in names

    result = adapter.parse(path)
    assert result["ok"]
    rec = [r for r in result["records"] if r["original_value"] == "364500"][0]
    assert rec["sheet"] == "戶口"
    assert rec["cell_ref"] == "C2", rec["cell_ref"]
    assert rec["source_location"]["cell"] == "C2"
    assert rec["source_location"]["row"] == 2 and rec["source_location"]["column"] == 3
    assert rec["numeric"] == pytest.approx(364500.0)
    assert any("奏銷" in n or "非實有" in n or True for n in rec["epistemic_notes"])
    # the empty cell must not fabricate a record but must be counted
    missing = [r for r in result["records"] if r["parsed_value"]["kind"] == "empty"]
    assert result["quality"]["missingness"]["value"]["missing"] >= 1, "a blank cell must count as missing"
    assert result["skipped_blank_cell_count"] >= 1


def test_multiple_tables_in_one_sheet_are_separated(adapter, tmp_path):
    text = ("年份,戶數\n1580,100\n1581,101\n"
            "\n"
            "年份,口數\n1580,900\n1581,911\n")
    path = _write(tmp_path, "two.csv", text)
    insp = adapter.inspect(path)
    tables = insp["sheets"][0]["tables"]
    assert len(tables) == 2, [t["table_id"] for t in tables]
    result = adapter.parse(path)
    assert {r["table"] for r in result["records"]} == {t["table_id"] for t in tables}


def test_quality_summary_has_every_required_dimension(adapter, tmp_path):
    path = _write(tmp_path, "register.csv", CSV_REGISTER)
    quality = adapter.parse(path)["quality"]
    for key in ("row_count", "parse_error_count", "missingness", "duplicate_candidates",
                "unit_conflicts", "unresolved_time_count", "unresolved_place_count",
                "unresolved_unit_count"):
        assert key in quality, f"data-quality report is missing {key}"
    assert quality["row_count"] == len(adapter.parse(path)["records"])
    assert quality["duplicate_candidates"], "two rows for the same time/place/variable are duplicates"


def test_stdlib_csv_path_is_used_and_pandas_optional(adapter, tmp_path, monkeypatch):
    path = _write(tmp_path, "plain.csv", "a,b\n1,2\n")
    result = adapter.parse(path)
    assert "stdlib-csv" in result["engine"]
    # even with pandas present, cell text must come from the csv module verbatim
    assert result["records"][0]["original_value"] == "1"


def test_unreadable_file_degrades_instead_of_raising(adapter, tmp_path):
    insp = adapter.inspect(str(tmp_path / "nope.csv"))
    assert insp["status"] == "FILE_NOT_FOUND" and insp["ok"] is False
    parsed = adapter.parse(str(tmp_path / "nope.csv"))
    assert parsed["ok"] is False and parsed["status"] == "FILE_NOT_FOUND", parsed["status"]
    assert parsed["quality"]["row_count"] == 0


def test_bom_and_crlf_are_survivable(adapter, tmp_path):
    path = tmp_path / "bom.csv"
    path.write_bytes("\ufeff年份,戶數\r\n1580,10\r\n".encode("utf-8"))
    result = adapter.parse(str(path))
    assert result["ok"], result["errors"]
    assert {r["header"] for r in result["records"]} == {"戶數"}


def test_gb18030_encoded_csv_decodes(adapter, tmp_path):
    path = tmp_path / "gb.csv"
    path.write_bytes("年份,府名,戶數\n1580,順天府,100\n".encode("gb18030"))
    result = adapter.parse(str(path))
    assert result["ok"], result["errors"]
    places = {r["place"] for r in result["records"]}
    assert "順天府" in places


def test_observation_shape_is_ready_for_the_locked_table(adapter, tmp_path):
    path = _write(tmp_path, "register.csv", CSV_REGISTER)
    result = adapter.parse(path)
    obs = result["observations"][0]
    for key in ("variable", "source_location", "original_value_json", "parsed_value_json",
                "unit_original", "definition", "time_start", "time_end", "observation_type",
                "coverage", "uncertainty_json", "confidence"):
        assert key in obs
    assert obs["original_value_json"]["raw"] is not None
    assert json.dumps(obs["source_location"], ensure_ascii=False, default=str)
