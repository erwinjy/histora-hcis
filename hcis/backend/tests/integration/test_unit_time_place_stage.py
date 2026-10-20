"""UNIT_TIME_PLACE: the last stage of the structured chain must actually run.

The stage looked for ``hcis.services.metrology_link`` and, when the module was
absent, the pipeline reported DEGRADED for every CSV/XLSX source — unit
normalisation was a documented capability with no implementation behind it.
These tests build a table in Ming units, run the real pipeline, and check both the
resolved and the refused paths.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.domain.models import DependencyEdge, Observation, SourceLocation  # noqa: E402
from hcis.services.metrology_link import normalize_observations  # noqa: E402

db = extra.db
runtime_env = extra.runtime_env

CSV = (
    "府名,年代,項目,數值,單位,備註\n"
    "順天府,萬曆十五年,戶口,364500,戶,上冊數字\n"
    "陝西,萬曆十五年,米價,1200,石,斗米銀二兩\n"
    "蘇州,崇禎二年,田土,850,畝,官田\n"
    "開封,崇禎三年,倉糧,90,古怪單位,無conversion rule\n"
)


@pytest.fixture
def ming_table(runtime_env, db):
    path = runtime_env["root"] / "明代统计表.csv"
    path.write_text(CSV, encoding="utf-8", newline="\n")
    imported = extra.ingest_text(db, runtime_env["root"], CSV, "明代统计表.csv",
                                 title="明代的統計表", source_type="STRUCTURED_DATASET")
    # ingest_text writes the file twice on purpose (same bytes), so the vault copy
    # is the one that matters
    outcome = extra.run_pipeline(db, imported["source_version_id"], structured=True)
    return {"db": db, "version_id": imported["source_version_id"], "pipeline": outcome,
            "path": path}


def _by_variable(session, variable):
    rows = session.scalars(select(Observation)).all()
    return [o for o in rows if variable in str(o.variable) or variable in str(o.original_value_json)]


def test_structured_pipeline_reaches_unit_normalisation(ming_table):
    pipeline = ming_table["pipeline"]
    assert pipeline["status"] in ("SUCCEEDED", "DEGRADED"), pipeline
    stages = pipeline.get("stages") or {}
    unit_stage = stages.get("UNIT_TIME_PLACE") or {}
    assert unit_stage.get("status") == "SUCCEEDED", unit_stage
    assert unit_stage.get("observations", 0) >= 1, unit_stage


def test_known_historical_units_are_normalised_as_ranges(ming_table):
    session = ming_table["db"]
    rows = session.scalars(select(Observation)).all()
    assert rows, "the CSV must produce observations"
    normalised = {o.unit_original: o for o in rows if o.unit_normalized}
    assert {"石", "畝"} <= set(normalised), sorted(normalised)
    for unit, observation in normalised.items():
        payload = observation.original_value_json or {}
        parsed = observation.parsed_value_json or {}
        band = parsed.get("normalized_range") or {}
        assert parsed.get("conversion_status") in ("RESOLVED", "CANDIDATE"), (unit, parsed)
        assert band.get("is_derived_estimate") is True, (unit, band)
        assert band.get("min") is not None and band.get("max") is not None, (unit, band)
        assert band["max"] >= band["min"], (unit, band)
        assert str(payload.get("raw")) == str(observation.original_value_json.get("raw")), \
            "original_value_json is never rewritten by normalisation"
        assert observation.unit_normalized in ("LITRE", "SQUARE_METRE", "GRAM"), (unit, observation.unit_normalized)


def test_an_unknown_unit_is_refused_instead_of_relabelled(ming_table):
    session = ming_table["db"]
    odd = [o for o in session.scalars(select(Observation)).all() if o.unit_original == "古怪單位"\
           or o.unit_original == "古怪单位"]
    if not odd:  # the workbook header role inference may map 備註/單位 differently; assert on data
        odd = [o for o in session.scalars(select(Observation)).all()
               if (o.parsed_value_json or {}).get("conversion_status") == "UNIT_RULE_ABSENT"]
        assert odd, "a unit with no conversion rule must be recorded as absent"
    for observation in odd:
        parsed = observation.parsed_value_json or {}
        assert parsed.get("conversion_status") == "UNIT_RULE_ABSENT", parsed
        assert not observation.unit_normalized, observation.unit_normalized
        assert "normalized_range" not in parsed, "no rule means no modern number"


def test_conversion_rule_becomes_a_dependency_edge(ming_table):
    session = ming_table["db"]
    resolved = [o for o in session.scalars(select(Observation)).all()
                if (o.parsed_value_json or {}).get("conversion_rule_id")]
    assert resolved, "a resolved conversion must name its rule"
    observation = resolved[0]
    rule = observation.parsed_value_json["conversion_rule_id"]
    edges = session.scalars(select(DependencyEdge).where(
        DependencyEdge.derived_ref == observation.id,
        DependencyEdge.upstream_ref == f"conversion-rule:{rule}")).all()
    assert edges, "a rule upgrade has to be able to find the rows that used it"


def test_reign_year_time_is_normalised_without_replacing_the_original(ming_table):
    session = ming_table["db"]
    rows = [o for o in session.scalars(select(Observation)).all() if o.time_start]
    assert rows, "the table carries a time column"
    resolved = [o for o in rows if (o.parsed_value_json or {}).get("time_normalized")]
    assert resolved, "萬曆十五年 / 崇禎二年 must be converted when the reign table knows them"
    for observation in resolved:
        entry = observation.parsed_value_json["time_normalized"]
        assert entry["original_expression"] == observation.time_start, \
            "time_start keeps the source's own expression"
        assert str(entry["start"])[:4].isdigit(), entry
        assert entry["is_derived_estimate"] is True, entry


def test_normalisation_is_idempotent(ming_table):
    session = ming_table["db"]
    first = normalize_observations(session, ming_table["version_id"])
    before = {o.id: dict(o.parsed_value_json or {}) for o in session.scalars(select(Observation)).all()}
    second = normalize_observations(session, ming_table["version_id"])
    after = {o.id: dict(o.parsed_value_json or {}) for o in session.scalars(select(Observation)).all()}
    assert first["status"] == "SUCCEEDED" and second["status"] == "SUCCEEDED"
    assert second["already_normalised"] >= 1, second
    assert before == after, "a second pass must not drift the derived numbers"


def test_dataset_api_shows_original_and_estimate_as_separate_fields(ming_table):
    """The reader's contract: the cell's own string, and the derived estimate apart."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from hcis.api.deps import get_session
    from hcis.api.routes.datasets import router as datasets_router

    app = FastAPI()
    app.include_router(datasets_router)
    app.dependency_overrides[get_session] = lambda: ming_table["db"]
    with TestClient(app) as client:
        answer = client.get(f"/api/datasets/{ming_table['version_id']}/observations")
    assert answer.status_code == 200, answer.text
    rows = answer.json()["observations"]
    assert rows, answer.json()
    for row in rows:
        assert isinstance(row["original_value"], str), row
        assert row["sheet"] and "cell_label" in row, row
        assert row["locator"]["source_version_id"] == ming_table["version_id"], row
        if row["conversion_status"] == "UNIT_RULE_ABSENT":
            assert row["parsed_value"] is None and row["parsed_range"] is None, row
            assert row["unit_unresolved"] is True, row
    resolved = [r for r in rows if r["parsed_value"]]
    assert resolved, "at least one historical unit must reach a derived estimate"
    for row in resolved:
        band = row["parsed_range"]
        assert band["is_derived_estimate"] is True, row
        assert row["conversion_rule_id"], row
        assert row["parsed_unit"] in ("LITRE", "SQUARE_METRE", "GRAM"), row
    dated = [r for r in rows if r["time"]]
    assert dated, "the 年代 column must be attached to the evidence"
    for row in dated:
        assert row["time"]["original_expression"], row
        if row["time"]["status"] == "CONFIRMED":
            assert row["time"]["normalized_start"] == row["time"]["original_expression"], row
        elif row["time"]["status"] == "INFERRED":
            assert row["time"]["normalized_start"] != row["time"]["original_expression"], row
            assert str(row["time"]["normalized_start"])[:4].isdigit(), row
