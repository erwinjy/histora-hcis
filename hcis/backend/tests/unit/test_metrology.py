"""P0-2 tests for the Historical Metrology / Currency Engine (docs/29, docs/36, docs/14 item 37).

The trap this engine exists to avoid: treating a historical unit as a modern constant.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

import pytest

_SCRATCH_CFG = tempfile.mkdtemp(prefix="hcis-cfg-metrology-")
os.environ["HCIS_APP_CONFIG_DIR"] = _SCRATCH_CFG
os.environ["HCIS_WORKSPACE_ROOT"] = str(Path(_SCRATCH_CFG) / "workspace-must-not-be-created")

from hcis.domain.models import HistoricalQuantity  # noqa: E402
from hcis.domain.models_ext import ParsedArtifact  # noqa: E402
from hcis.services.metrology import (  # noqa: E402
    RULE_VERSION, MetrologyEngine, parse_chinese_number)


@pytest.fixture(scope="module")
def engine():
    return MetrologyEngine()


# --------------------------------------------------------------------------- #
# 1. originals are immutable, normalized numbers are labelled as estimates
# --------------------------------------------------------------------------- #
def test_original_value_and_unit_are_immutable(engine):
    rec = engine.normalize(50000, "石", time="崇祯二年", place="京师")
    assert rec["original_value_json"]["value"] == 50000
    assert rec["original_value_json"]["unit"] == "石"
    assert rec["original_unit"] == "石"
    assert rec["original_immutable"] is True
    assert rec["is_derived_estimate"] is True
    assert rec["normalized_range_json"]["not_original_evidence"] is True
    assert rec["rule_version"] == RULE_VERSION
    assert rec["conversion_rule_id"]
    assert 0.0 <= rec["confidence"] <= 1.0
    # negative control: nothing in the record pretends the normalized number IS the source
    assert rec["normalized_range_json"]["unit"] != "石"


def test_persist_writes_locked_columns_and_keeps_original(engine, session):
    rec = engine.normalize_expression("米五万石", target_unit="LITRE", time="崇祯二年")
    result = engine.persist(session, rec)
    row = session.query(HistoricalQuantity).filter_by(id=result["historical_quantity"]["id"]).one()
    assert row.original_unit == "石"
    assert row.original_value_json["value"] == 50000
    assert row.original_value_json["raw_expression"] == "米五万石"
    assert row.normalized_range_json["is_derived_estimate"] is True
    assert row.normalized_range_json["rule_version"] == RULE_VERSION
    assert "band" in str(row.normalized_range_json["uncertainty"]) or row.normalized_range_json["min"]
    assert row.conversion_rule_id
    artifact = session.query(ParsedArtifact).filter_by(id=result["artifact_id"]).one()
    assert artifact.kind == "METROLOGY_NORMALIZATION"
    assert artifact.payload_json["original_unit"] == "石"


def test_locked_quantity_table_has_no_invented_columns():
    columns = set(HistoricalQuantity.__table__.columns.keys())
    assert {"original_value_json", "original_unit", "quantity_type", "normalized_range_json",
            "normalized_unit", "conversion_rule_id"} <= columns
    assert {"uncertainty", "confidence", "valid_time", "valid_place"} & columns == set()


# --------------------------------------------------------------------------- #
# 2. exchange ratios are historical data, never a global constant
# --------------------------------------------------------------------------- #
def test_silver_copper_ratio_is_time_scoped(engine):
    """docs/14 item 37: the same unit at two different periods -> different ranges."""
    wanli = engine.exchange(1, "银两", "铜钱", time="万历十年", place="京师")
    chongzhen = engine.exchange(1, "银两", "铜钱", time="崇祯二年", place="京师")
    assert wanli["status"] == "CANDIDATE" and chongzhen["status"] == "CANDIDATE"
    assert wanli["conversion_rule_id"] != chongzhen["conversion_rule_id"]
    w, c = wanli["normalized_range_json"], chongzhen["normalized_range_json"]
    assert (w["min"], w["expected"], w["max"]) != (c["min"], c["expected"], c["max"])
    assert w["expected"] < c["expected"] and w["max"] < c["max"]     # 崇祯钱价更贱
    assert w["min"] < c["min"]
    assert wanli["rate_scope"]["time_start"] != chongzhen["rate_scope"]["time_start"]
    qianlong = engine.exchange(1, "银两", "铜钱", time="1780")
    daoguang = engine.exchange(1, "银两", "铜钱", time="1840")
    assert qianlong["normalized_range_json"]["max"] < daoguang["normalized_range_json"]["min"]
    # a place/year with no scoped row stays UNKNOWN instead of averaging
    assert engine.exchange(1, "银两", "铜钱", time="崇祯二年", place="福建")["status"] == "UNKNOWN"


def test_silver_copper_ratio_is_place_scoped_in_the_same_year(engine):
    southeast = engine.exchange(10, "银两", "铜钱", time="万历十年", place="福建")
    beijing = engine.exchange(10, "银两", "铜钱", time="万历十年", place="京师")
    assert southeast["conversion_rule_id"] != beijing["conversion_rule_id"]
    assert southeast["normalized_range_json"]["expected"] < beijing["normalized_range_json"]["expected"]
    assert beijing["rate_scope"]["place"] != southeast["rate_scope"]["place"]
    assert southeast["normalized_range_json"]["min"] < beijing["normalized_range_json"]["min"]


def test_exchange_without_time_is_refused_not_defaulted(engine):
    rec = engine.exchange(1, "银两", "铜钱", time=None, place="京师")
    assert rec["status"] == "UNKNOWN"
    assert "EXCHANGE_REQUIRES_TIME" in rec["unknown_reason"]
    assert rec["normalized_range_json"]["expected"] is None
    assert rec["confidence"] == 0.0
    # a place with no scoped rate row is also refused instead of averaged
    nowhere = engine.exchange(1, "银两", "铜钱", time="万历十年", place="吕宋")
    assert nowhere["status"] == "UNKNOWN"
    assert "NO_TIME_PLACE_SCOPED_RATE" in nowhere["unknown_reason"]


def test_no_constant_ratio_lives_in_the_engine(engine):
    attrs = {k.lower() for k in vars(engine)} | {k.lower() for k in dir(MetrologyEngine)}
    forbidden = {"ratio", "silver_copper_ratio", "fixed_ratio", "default_ratio", "constant"}
    assert not (attrs & forbidden), attrs & forbidden
    assert engine.rate_scopes("银两", "铜钱"), "ratios must exist as scoped rows"
    for row in engine.rates:
        assert row.get("time_start") or row.get("uncertainty"), row["id"]
        assert row.get("evidence_refs") or row.get("basis"), row["id"]
        assert row["status"] in ("CANDIDATE", "UNKNOWN")


def test_gold_silver_ratio_differs_by_place_in_the_same_era(engine):
    china = engine.exchange(1, "黄金", "银两", time="1550", place="明")
    europe = engine.exchange(1, "黄金", "银两", time="1580", place="欧洲/马尼拉")
    assert china["status"] == "CANDIDATE" and europe["status"] == "CANDIDATE"
    assert china["normalized_range_json"]["max"] < europe["normalized_range_json"]["min"]


def test_baochao_depreciation_is_two_different_scoped_rows(engine):
    early = engine.exchange(1, "宝钞", "银两", time="洪武十年", place="南京")
    late = engine.exchange(1, "宝钞", "银两", time="宣德五年", place="南京")
    assert early["status"] == CANDIDATE_STATUS and late["status"] == CANDIDATE_STATUS
    assert early["normalized_range_json"]["expected"] > late["normalized_range_json"]["expected"] * 5
    dead = engine.exchange(1, "宝钞", "银两", time="1500", place="南京")
    assert dead["status"] == "UNKNOWN"


CANDIDATE_STATUS = "CANDIDATE"


# --------------------------------------------------------------------------- #
# 3. 石: the 大石/小石 and 荒/熟 traps
# --------------------------------------------------------------------------- #
def test_small_and_large_shi_give_different_ranges(engine):
    big = engine.normalize(1, "石", target_unit="LITRE", time="崇祯二年",
                           context="GRANARY_OFFICIAL_大石")
    small = engine.normalize(1, "石", target_unit="LITRE", time="崇祯二年",
                             context="PRIVATE_SMALL_小石")
    assert big["conversion_rule_id"] != small["conversion_rule_id"]
    assert big["normalized_range_json"]["expected"] > small["normalized_range_json"]["expected"]
    assert small["normalized_range_json"]["max"] <= big["normalized_range_json"]["expected"] + 1e-9


def test_unqualified_shi_surfaces_ambiguity_instead_of_resolving_it(engine):
    vague = engine.normalize(1, "石", target_unit="LITRE", time="崇祯二年")
    assert "AMBIGUOUS_UNIT_CONTEXT" in " ".join(vague["assumptions"])
    assert "AMBIGUOUS_CONVERSION" in " ".join(vague["assumptions"])
    assert len(vague["conversion_rule_ids"]) > 1
    big = engine.normalize(1, "石", target_unit="LITRE", time="崇祯二年",
                           context="GRANARY_OFFICIAL_大石")
    assert vague["normalized_range_json"]["min"] <= big["normalized_range_json"]["min"]
    assert vague["normalized_range_json"]["max"] >= big["normalized_range_json"]["max"]
    assert vague["confidence"] < big["confidence"]


def test_wet_dry_condition_changes_the_normalization(engine):
    dry = engine.normalize(100, "石", target_unit="KILOGRAM", time="崇祯二年", condition="熟")
    wet = engine.normalize(100, "石", target_unit="KILOGRAM", time="崇祯二年", condition="荒")
    assert dry["conversion_rule_id"] != wet["conversion_rule_id"]
    assert dry["normalized_range_json"]["expected"] > wet["normalized_range_json"]["expected"]
    unspecified = engine.normalize(100, "石", target_unit="KILOGRAM", time="崇祯二年")
    assert "CONDITION_UNSPECIFIED" in " ".join(unspecified["assumptions"])
    assert unspecified["confidence"] < dry["confidence"]


def test_decimal_ladder_is_exact_but_absolute_size_is_not(engine):
    ladder = engine.normalize(1, "石", target_unit="斗", time="崇祯二年")
    assert ladder["normalized_range_json"]["min"] == ladder["normalized_range_json"]["max"] == 10.0
    anchor = engine.normalize(1, "石", target_unit="LITRE", time="崇祯二年",
                              context="GRANARY_OFFICIAL_大石")
    assert anchor["normalized_range_json"]["min"] < anchor["normalized_range_json"]["max"]


def test_unit_without_a_sourced_ratio_stays_unknown(engine):
    rec = engine.normalize(1, "漕斤", target_unit="GRAM", time="崇祯二年")
    assert rec["status"] == "UNKNOWN"
    assert "漕斤" in rec["unknown_reason"] or "CV_CAO_JIN_TO_GRAM" in rec["unknown_reason"]
    assert any("RULE_DECLARED_UNKNOWN" in a for a in rec["assumptions"])
    assert rec["normalized_range_json"]["expected"] is None
    # negative control: a defined unit in the same family does normalize
    assert engine.normalize(1, "司马斤", target_unit="GRAM", time="1700",
                            place="广东")["status"] == "CANDIDATE"


def test_unknown_unit_is_refused(engine):
    assert engine.normalize(3, "担", time="1600")["status"] == "UNKNOWN"
    assert "UNIT_NOT_DEFINED" in engine.normalize(3, "担", time="1600")["unknown_reason"]


# --------------------------------------------------------------------------- #
# 4. time/place scoping is enforced, not decorative
# --------------------------------------------------------------------------- #
def test_rules_outside_the_requested_time_are_excluded(engine):
    ming = engine.matching_rules("两", "GRAM", time="崇祯二年", place="京师")
    assert [r["id"] for r in ming] == ["CV_QIAN_MING_TO_GRAM"]
    qing = engine.matching_rules("库平两", "GRAM", time="1890", place="上海")
    assert [r["id"] for r in qing] == ["CV_KUOPING_TO_GRAM"]
    assert engine.matching_rules("关平两", "GRAM", time="崇祯二年") == []
    assert engine.matching_rules("两", "GRAM", time="1930") == []


def test_regionally_unrelated_rule_is_flagged_and_penalised(engine):
    """A rule scoped to another region may only survive as a last resort, visibly."""
    notes_penalised: list[str] = []
    hits = engine.matching_rules("司马斤", "GRAM", time="1700", place="京师", notes=notes_penalised)
    assert hits and all(h.get("_place_penalty") for h in hits)
    assert any("PLACE_SCOPE_UNRELATED_FALLBACK" in n for n in notes_penalised)
    notes_clean: list[str] = []
    good = engine.matching_rules("司马斤", "GRAM", time="1700", place="广东", notes=notes_clean)
    assert good and not any(h.get("_place_penalty") for h in good)
    assert not any("PLACE_SCOPE_UNRELATED_FALLBACK" in n for n in notes_clean)
    penalised = engine.normalize(1, "司马斤", target_unit="GRAM", time="1700", place="京师")
    matched = engine.normalize(1, "司马斤", target_unit="GRAM", time="1700", place="广东")
    assert penalised["confidence"] < matched["confidence"]
    # a regionally unrelated currency rate is discarded outright, not blended
    assert engine.matching_rules("石", "LITRE", time="崇祯二年", place="京师", notes=[]) and            engine.exchange(1, "银两", "铜钱", time="万历十年", place="吕宋")["status"] == "UNKNOWN"


def test_multi_hop_chain_is_flagged_and_penalised(engine):
    direct = engine.normalize(1, "亩", target_unit="SQUARE_METRE", time="万历十年")
    chained = engine.normalize(1, "顷", target_unit="SQUARE_METRE", time="万历十年")
    assert chained["conversion_chain"] == ["顷", "亩", "SQUARE_METRE"]
    assert chained["uncertainty"]["kind"] == "COMPOUND_CHAIN"
    assert chained["confidence"] < direct["confidence"]
    assert len(chained["conversion_rule_ids"]) == 2
    assert chained["normalized_range_json"]["min"] * 100 <= chained["normalized_range_json"]["max"] * 101


# --------------------------------------------------------------------------- #
# 5. parsing and unit cards
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("text,value,unit", [
    ("米五万石", 50000, "石"),
    ("银一百两", 100, "两"),
    ("漕粮三万二千石", 32000, "石"),
    ("地五十亩", 50, "亩"),
    ("盐二千引", 2000, "引"),
    ("钱三万贯", 30000, "贯"),
])
def test_quantity_parsing_keeps_the_original_text(engine, text, value, unit):
    parsed = engine.parse_quantity(text)
    assert parsed["numeric_value"] == value, parsed
    assert parsed["unit"] == unit, parsed
    assert parsed["original_text"] == text


def test_quantity_parsing_rejects_junk(engine):
    parsed = engine.parse_quantity("全无数字的一句")
    assert parsed["numeric_value"] is None                 # 『一句』 is not a unit
    assert "NO_PARSEABLE_QUANTITY" in parsed["warnings"]
    assert parsed["unresolved_candidate"] is not None
    assert engine.normalize_expression("全无数字的一句", time="1600")["status"] == "UNKNOWN"
    assert parse_chinese_number("abc") is None
    assert parse_chinese_number("五万") == 50000
    assert parse_chinese_number("壹佰陆拾") == 160


def test_unit_cards_carry_the_required_dimensions(engine):
    required = {"unit_name", "quantity_type", "valid_time_start", "valid_time_end",
                "institutional_context", "official_or_practical", "definition", "evidence_refs",
                "verification_status", "confidence"}
    for card in engine.units:
        missing = sorted(f for f in required if card.raw.get(f) in (None, ""))
        assert not missing, (card.name, missing)
        assert card.raw["evidence_refs"], card.name
        assert 0.0 < card.confidence <= 1.0 or card.no_conversion_reason, card.name
    shi = engine.unit_cards("石")
    assert len(shi) == 2, "小石/大石 must be two separate unit cards"
    assert {c.institutional_context for c in shi} == {"GRANARY_OFFICIAL_大石", "PRIVATE_SMALL_小石"}
    assert all(c.valid_time_start and c.valid_time_end for c in shi)


def test_coverage_reports_only_candidate_status(engine):
    cov = engine.coverage()
    assert cov["all_rules_candidate"] is True and cov["all_rates_candidate"] is True
    assert "CV_CAO_JIN_TO_GRAM" in cov["rules_declared_unknown"]
    assert cov["units"] >= 20 and cov["rules"] >= 25 and cov["rates"] >= 12
    for rule in engine.rules:
        if rule.get("factor_expected") is not None:
            assert rule["factor_min"] <= rule["factor_expected"] <= rule["factor_max"], rule["id"]
        assert rule.get("evidence") or rule.get("basis"), rule["id"]
        assert rule.get("status") in ("CANDIDATE", "UNKNOWN")
        assert rule.get("version")
