"""Adversarial items 17, 18, 19 — registered population, climate proxies, XLSX cells.

Gate G8. The three ways structured evidence gets over-read: a tax register taken
for a census, a proxy taken for the variable it hints at, and a cell reference that
cannot be shown to the user.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.core.enums import FactStatus, ObservationType  # noqa: E402
from hcis.domain.models import FactCandidate, Observation, SourceLocation  # noqa: E402
from hcis.domain.models_ext import ProxyInterpretation  # noqa: E402
from hcis.services.observations import (StructuredObservationService,  # noqa: E402
                                       classify_observation, infer_role, is_population_variable)

db = extra.db
runtime_env = extra.runtime_env

CSV = ("year,place,variable,value,unit,definition,observation_type\n"
       "1635,陝西,registered_population,3600000,人,戶籍登記人口（戶部奏銷）,ADMINISTRATIVE\n"
       "1635,陝西,tree_ring_index,-1.2,index,樹輪乾濕代理指標,PROXY\n"
       "1636,開封,grain_price_silver,2.5,兩/石,崇禎年間米價銀折算,DIRECT\n")


@pytest.fixture
def dataset(runtime_env, db):
    path = runtime_env["root"] / "户口與米價.csv"
    path.write_text(CSV, encoding="utf-8")
    from hcis.services.source_vault import SourceVaultService

    imported = SourceVaultService(db).ingest(path, source_type="STRUCTURED_DATASET", language="zh")
    result = extra.run_pipeline(db, imported["source_version_id"], structured=True)
    return {"db": db, "imported": imported, "result": result, "path": path}


def test_registered_population_stays_administrative(dataset):
    session = dataset["db"]
    rows = session.scalars(select(Observation)).all()
    assert rows, dataset["result"]
    by_variable = {r.variable: r for r in rows}
    registered = by_variable["registered_population"]
    assert registered.observation_type == ObservationType.ADMINISTRATIVE.value, registered.__dict__
    assert registered.original_value_json["raw"] == "3600000"
    assert "登記" in (registered.definition or "") or "戶" in (registered.definition or "")
    assert registered.unit_original == "人"
    # the number is never rewritten into a real-population claim
    parsed = registered.parsed_value_json
    assert parsed["conversion_status"] in ("UNIT_RULE_ABSENT", "UNNORMALIZED"), parsed
    assert parsed["value"] == 3600000, parsed
    assert "normalized_range" not in parsed, "no conversion rule means no modern number"
    assert not registered.unit_normalized, registered.unit_normalized


def test_administrative_population_never_becomes_a_verified_fact(dataset):
    session = dataset["db"]
    from hcis.services.epistemics import EpistemicService

    EpistemicService(session).reconstruct_facts()
    for fact in session.scalars(select(FactCandidate)).all():
        assert fact.status != FactStatus.VERIFIED.value, fact.__dict__
    # and no observation silently flips type
    types = {o.variable: o.observation_type for o in session.scalars(select(Observation)).all()}
    assert types["registered_population"] == ObservationType.ADMINISTRATIVE.value, types
    assert ObservationType.ADMINISTRATIVE.value != ObservationType.DIRECT.value


def test_proxy_keeps_a_separate_interpretation_and_stays_a_candidate(dataset):
    session = dataset["db"]
    proxy = session.scalars(select(Observation).where(
        Observation.variable == "tree_ring_index")).one()
    assert proxy.observation_type == ObservationType.PROXY.value
    rows = session.scalars(select(ProxyInterpretation).where(
        ProxyInterpretation.proxy_observation_id == proxy.id)).all()
    assert rows, "a proxy must carry its own interpretation row"
    interpretation = rows[0]
    assert interpretation.target_variable == "climate_moisture_temperature", interpretation.__dict__
    assert interpretation.status == "CANDIDATE", interpretation.status
    assert interpretation.value_json["status"] == "NOT_DERIVED", interpretation.value_json
    assert interpretation.confidence == 0.0
    assert interpretation.assumptions_json, "the assumption must be written down"
    # the proxy observation itself is untouched
    assert proxy.observation_type == ObservationType.PROXY.value
    assert str(proxy.original_value_json["raw"]) == "-1.2"


def test_direct_observation_is_the_allow_path(dataset):
    session = dataset["db"]
    direct = session.scalars(select(Observation).where(
        Observation.variable == "grain_price_silver")).one()
    assert direct.observation_type == ObservationType.DIRECT.value, direct.__dict__
    assert direct.unit_original == "兩/石"
    assert session.query(ProxyInterpretation).count() == 1, "only the proxy gets an interpretation"


def test_classification_refuses_to_promote_a_register_figure():
    """The deny path of the classifier itself, independent of the CSV column."""
    kind, reason = classify_observation("戶部奏銷陝西戶口三百六十萬", "戶", None)
    assert kind == ObservationType.ADMINISTRATIVE.value, (kind, reason)
    kind, reason = classify_observation("樹輪指數反映降水", "index", None)
    assert kind == ObservationType.PROXY.value, (kind, reason)
    kind, reason = classify_observation("斗米銀二兩，人相食", "兩", None)
    assert kind == ObservationType.DIRECT.value, (kind, reason)
    kind, reason = classify_observation("約有衆十餘萬", "人", None)
    assert kind == ObservationType.ESTIMATE.value, (kind, reason)
    # a declared type wins, and only when it is one of the four
    assert classify_observation("任意文字", "人", "PROXY")[0] == ObservationType.PROXY.value
    assert classify_observation("任意文字", "人", "REAL_POPULATION")[0] != "REAL_POPULATION"


def test_population_variable_detector():
    assert is_population_variable("registered_population 戶口") is True
    assert is_population_variable("tree_ring_index") is False


def test_header_inference_maps_roles_and_leaves_unknown_explicit():
    table = {"headers": ["年份", "地點", "戶口", "數值", "單位", "釋義", "奇奇怪怪"],
             "rows": []}
    inferred = StructuredObservationService(None).infer_mapping(table)
    roles = {header: meta["role"] for header, meta in inferred["mapping"].items()}
    assert roles["年份"] == "time", roles
    assert roles["數值"] == "value", roles
    assert roles["奇奇怪怪"] == "unknown", roles
    assert inferred["unresolved_headers"] == ["奇奇怪怪"], inferred
    assert inferred["layout"] == "long"
    assert infer_role("observation_type")[0] == "observation_type"


@pytest.mark.parametrize("sheet_name,expected_cell", [("陝西戶口", "D2"), ("開封米價", "D2")])
def test_xlsx_source_location_resolves_to_sheet_cell(tmp_path, runtime_env, db, sheet_name, expected_cell):
    """Item 19: a spreadsheet row is a source location, addressable to the cell."""
    from openpyxl import Workbook

    session = db
    workbook = Workbook()
    first = workbook.active
    first.title = "陝西戶口"
    first.append(["year", "place", "variable", "value", "unit", "definition"])
    first.append([1635, "陝西", "registered_population", 3600000, "人", "戶籍登記人口"])
    second = workbook.create_sheet("開封米價")
    second.append(["year", "place", "variable", "value", "unit", "definition"])
    second.append([1636, "開封", "grain_price_silver", 2.5, "兩/石", "米價銀折算"])
    path = tmp_path / "結構化 史料.xlsx"
    workbook.save(path)

    from hcis.services.source_vault import SourceVaultService

    imported = SourceVaultService(session).ingest(path, source_type="STRUCTURED_DATASET", language="zh")
    result = extra.run_pipeline(session, imported["source_version_id"], structured=True)
    assert result["status"] in ("SUCCEEDED", "DEGRADED"), result
    observations = session.scalars(select(Observation)).all()
    assert len(observations) >= 2, [o.variable for o in observations]
    for observation in observations:
        location = session.get(SourceLocation, observation.source_location_id)
        assert location.sheet in ("陝西戶口", "開封米價"), location.__dict__
        assert location.row is not None and location.column is not None
        assert location.cell and location.cell.startswith("D"), location.__dict__
        assert location.locator_json["granularity"] == "CELL", location.locator_json
        assert location.quote_hash, "the cell text is hashed so a later drift is detectable"

    service = StructuredObservationService(session)
    cells = {service.cell_of(o.id)["sheet"]: service.cell_of(o.id) for o in observations}
    assert set(cells) == {"陝西戶口", "開封米價"}, cells
    administrative = [o for o in observations if o.observation_type == ObservationType.ADMINISTRATIVE.value]
    assert administrative, [o.observation_type for o in observations]
    assert cells[sheet_name]["cell"] == expected_cell, cells


def test_xlsx_preview_reports_sheets_and_unresolved(tmp_path, runtime_env, db):
    from openpyxl import Workbook

    workbook = Workbook()
    sheet = workbook.active
    sheet.title = "資料"
    sheet.append(["year", "place", "value"])
    sheet.append([1640, "開封", "三萬"])
    path = tmp_path / "預覽.xlsx"
    workbook.save(path)
    from hcis.services.source_vault import SourceVaultService

    imported = SourceVaultService(db).ingest(path, source_type="STRUCTURED_DATASET", language="zh")
    preview = StructuredObservationService(db).preview(imported["source_version_id"])
    assert [s["name"] for s in preview["sheets"]] == ["資料"], preview
    assert preview["sheets"][0]["row_count"] >= 1, preview
    assert preview["table_preview"]["total_rows"] == preview["sheets"][0]["row_count"], preview
    assert len(preview["table_preview"]["header"]) == preview["sheets"][0]["column_count"], preview
    assert {m["variable"] for m in preview["inferred_mapping"]} == set(preview["headers"]), preview
    for column in preview["inferred_mapping"]:
        assert column["status"] in ("INFERRED", "UNKNOWN"), column
        assert column["confidence"] is not None, column
    assert isinstance(preview["quality_report"], list), preview
    assert "ingest_report" in preview, preview
    assert "value" in preview["headers"], preview
    observation = db.scalars(select(Observation)).first()
    assert observation is None or observation.unit_original is not None
    result = extra.run_pipeline(db, imported["source_version_id"], structured=True)
    assert result["status"] in ("SUCCEEDED", "DEGRADED"), result
    row = db.scalars(select(Observation)).one()
    assert row.original_value_json["raw"] == "三萬", row.__dict__
    assert row.parsed_value_json["value"] == 30000, row.parsed_value_json
    cell = StructuredObservationService(db).cell_of(row.id)
    assert cell["cell"] == "C2" and cell["sheet"] == "資料", cell
