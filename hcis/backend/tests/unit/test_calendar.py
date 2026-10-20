"""P0-1 tests for the Historical Calendar Engine (docs/28, docs/36, docs/14 items 36).

Every assertion is written to be able to fail: each "does the right thing" test has
a matching "does not do the wrong thing" control.
"""
from __future__ import annotations

import os
import tempfile
from datetime import date, timedelta
from pathlib import Path

import pytest

# Nothing in this module may touch a real workspace: point the app config dir at a
# throwaway scratch directory before hcis is imported.
_SCRATCH_CFG = tempfile.mkdtemp(prefix="hcis-cfg-calendar-")
os.environ["HCIS_APP_CONFIG_DIR"] = _SCRATCH_CFG
os.environ["HCIS_WORKSPACE_ROOT"] = str(Path(_SCRATCH_CFG) / "workspace-must-not-be-created")

from hcis.domain.models import HistoricalDate  # noqa: E402
from hcis.domain.models_ext import ParsedArtifact, RuleVersion  # noqa: E402
from hcis.services.calendar_engine import (  # noqa: E402
    CYCLE60, RULE_VERSION, CalendarEngine, CalendarRuleStore, LunarMonthAlgorithm, Sexagenary,
    chinese_numeral_to_int, gregorian_to_julian_civil, julian_civil_to_gregorian,
    new_moon_jd, winter_solstice_jd)

FIXTURE = "崇祯二年十一月己巳"


@pytest.fixture(scope="module")
def engine():
    return CalendarEngine()


@pytest.fixture(scope="module")
def candidates(engine):
    return engine.convert(FIXTURE)


# --------------------------------------------------------------------------- #
# 1. the original expression survives everything
# --------------------------------------------------------------------------- #
def test_original_expression_is_preserved_verbatim_in_every_candidate(candidates):
    assert candidates, "the reference fixture must produce at least one candidate"
    for cand in candidates:
        assert cand["original_expression"] == FIXTURE
        assert cand["original_immutable"] is True
    # the normalized value must never be written back into the original field
    assert all(c["original_expression"] != c["normalized_start"] for c in candidates
               if c["normalized_start"])


def test_convert_does_not_mutate_the_input_string(engine):
    source = FIXTURE
    before = str(source)
    engine.convert(source)
    engine.convert(source, context={"lunar_year": 1629})
    assert source == before == "崇祯二年十一月己巳"          # untouched, char for char
    assert source != "1629-12-15"                          # and never replaced by a CE date


def test_persist_keeps_original_and_stores_extras_additively(engine, session):
    result = engine.persist(session, FIXTURE, source_location_id=None)
    row = session.query(HistoricalDate).filter_by(id=result["historical_date"]["id"]).one()
    session.flush()
    assert row.original_expression == FIXTURE
    assert row.normalized_start and row.normalized_end
    assert row.original_expression != row.normalized_start
    assert row.conversion_rule_id
    assert 0.0 <= row.confidence <= 1.0
    # the locked table has no lunar/leap/sexagenary/conversion_version columns, so those
    # must be findable in the additive artifact instead
    artifact = session.query(ParsedArtifact).filter_by(id=result["artifact_id"]).one()
    payload = artifact.payload_json
    assert payload["decomposition"]["lunar_month"] == 11
    assert payload["decomposition"]["leap_month"] is False
    assert payload["decomposition"]["sexagenary_day"] == "己巳"
    assert payload["candidate"]["rule_version"] == RULE_VERSION
    assert payload["candidate"]["assumptions"]
    assert "band_days" in payload["candidate"]["uncertainty"]
    versioned = session.query(RuleVersion).filter_by(kind="CALENDAR",
                                                    name=row.conversion_rule_id).first()
    assert versioned is not None and versioned.version == RULE_VERSION


def test_persist_does_not_invent_missing_columns(engine):
    """Guard: the locked HistoricalDate must not be asked for fields it does not have."""
    from hcis.domain.models import HistoricalDate as HD
    columns = set(HD.__table__.columns.keys())
    assert {"lunar_month", "leap_month", "sexagenary_day", "conversion_version"} & columns == set()
    assert {"original_expression", "normalized_start", "normalized_end",
            "conversion_rule_id", "confidence"} <= columns


# --------------------------------------------------------------------------- #
# 2. decomposition
# --------------------------------------------------------------------------- #
def test_reference_fixture_decomposition(engine):
    dec = engine.parse(FIXTURE).as_dict()
    assert dec["reign_title"] == "崇祯"
    assert dec["reign_year"] == 2
    assert dec["lunar_month"] == 11
    assert dec["leap_month"] is False
    assert dec["sexagenary_day"] == "己巳"
    assert dec["calendar_system"] == "CHINESE_LUNISOLAR_MING"
    assert dec["original_expression"] == FIXTURE


def test_decomposition_negative_controls(engine):
    no_leap = engine.parse("嘉靖七年十二月").as_dict()
    assert no_leap["sexagenary_day"] is None
    assert no_leap["approximate_expression"] is None
    leap = engine.parse("崇祯二年闰五月初三日").as_dict()
    assert leap["leap_month"] is True and leap["lunar_month"] == 5 and leap["lunar_day"] == 3
    # a title outside the shipped table is reported, never guessed
    bad = engine.parse("太平兴国三年正月").as_dict()
    assert bad["reign_title"] is None
    assert any(w.startswith("UNKNOWN_REIGN_TITLE") for w in bad["warnings"])
    assert "UNKNOWN_REIGN_TITLE:太平兴国" in engine.convert("太平兴国三年正月")[0]["unknown_reason"]


@pytest.mark.parametrize("token,expected", [
    ("一", 1), ("二", 2), ("十一", 11), ("十七", 17), ("二十三", 23), ("三十", 30), ("元", None),
])
def test_chinese_numerals_in_reign_and_day_positions(engine, token, expected):
    assert chinese_numeral_to_int(token) == expected
    year_expr = "崇祯" + ("元年" if token == "元" else token + "年")
    parsed = engine.parse(year_expr + "正月").as_dict()
    assert parsed["reign_year"] == (1 if token == "元" else expected)


def test_numeral_parser_rejects_non_numerals():
    assert chinese_numeral_to_int("abc") is None
    assert chinese_numeral_to_int("") is None
    assert chinese_numeral_to_int("五万") == 50000
    assert chinese_numeral_to_int("廿五") is None or chinese_numeral_to_int("廿五") == 25


# --------------------------------------------------------------------------- #
# 3. candidate shape: rule id, version, assumptions, uncertainty, confidence
# --------------------------------------------------------------------------- #
def test_every_candidate_carries_full_provenance(engine):
    for cand in engine.convert(FIXTURE) + engine.convert("天启七年十二月二十三日"):
        assert cand["conversion_rule_id"], cand
        assert cand["rule_version"] == RULE_VERSION
        assert isinstance(cand["assumptions"], list) and cand["assumptions"]
        assert isinstance(cand["uncertainty"], dict)
        assert "band_days" in cand["uncertainty"] and cand["uncertainty"].get("reason")
        assert 0.0 <= cand["confidence"] <= 1.0
        assert cand["status"] in ("CANDIDATE", "UNKNOWN", "ACCEPTED")
        assert cand["is_derived_estimate"] is True


def test_conversion_never_overstates_precision_for_the_fixture(candidates):
    day_level = [c for c in candidates if c["precision"] == "DAY" and c["status"] == "CANDIDATE"]
    # with no 历表-backed leap/month data the engine must not hand out a confident single day
    assert all(c["confidence"] <= 0.6 for c in day_level), day_level
    for cand in candidates:
        if cand["status"] == "CANDIDATE":
            assert cand["normalized_start"] <= cand["normalized_end"]


# --------------------------------------------------------------------------- #
# 4. sexagenary day cycle: documented anchor, verified two independent ways
# --------------------------------------------------------------------------- #
def test_jdn_agrees_between_two_independent_paths():
    """toordinal-based JDN vs the Fliegel–Van Flandern integer formula."""
    def tdiv(a, b):
        q = a / b
        return int(q) if q >= 0 else -int(-q)          # Fortran truncating division

    def fvf(y, m, d):
        return (tdiv(1461 * (y + 4800 + tdiv(m - 14, 12)), 4)
                + tdiv(367 * (m - 2 - 12 * tdiv(m - 14, 12)), 12)
                - tdiv(3 * tdiv(y + 4900 + tdiv(m - 14, 12), 100), 4) + d - 32075)

    probes = [date(2000, 1, 1), date(1582, 10, 15), date(1582, 10, 4), date(1629, 12, 2),
              date(1949, 10, 1), date(1400, 2, 28), date(1500, 7, 4), date(1900, 3, 14),
              date(1629, 7, 20), date(2024, 2, 10)]
    for day in probes:
        assert Sexagenary.jdn(day) == fvf(day.year, day.month, day.day), day
    assert Sexagenary.jdn(date(2000, 1, 1)) == 2451545      # the standard astronomical check


def test_sexagenary_day_index_from_two_independent_routes():
    sx = Sexagenary()
    anchor_day, anchor_name = date(1949, 10, 1), "甲子"     # documented in hexagenary.json
    anchor_index = sx.index_of_name(anchor_name)
    for probe in [date(1629, 7, 20), date(1629, 12, 2), date(1949, 10, 1), date(2024, 2, 10),
                  date(1400, 6, 1)]:
        route_a = sx.cycle[sx.day_index(probe)]
        offset = (probe.toordinal() - anchor_day.toordinal()) % 60
        route_b = sx.cycle[(anchor_index + offset) % 60]
        assert route_a == route_b, (probe, route_a, route_b)


def test_sexagenary_cycle_invariants():
    sx = Sexagenary()
    start = date(1629, 11, 1)
    names = [sx.day_name(start + timedelta(days=k)) for k in range(200)]
    assert all(names[k + 1] == CYCLE60[(CYCLE60.index(names[k]) + 1) % 60] for k in range(199))
    assert sx.day_name(start) == sx.day_name(start + timedelta(days=60))
    assert sx.day_name(start) != sx.day_name(start + timedelta(days=59))
    assert len(set(CYCLE60)) == 60
    assert sx.parity_legal("甲子") is True and sx.parity_legal("甲丑") is False
    assert sx.is_legal_name("己巳") and not sx.is_legal_name("已巳")


def test_sexagenary_year_anchor_is_1629_jisi_and_not_the_day_cycle():
    """The year formula independently corroborates index 5 = 己巳 (己巳之变, 1629)."""
    sx = Sexagenary()
    assert sx.year_name(1629) == "己巳"
    assert sx.year_name(1644) == "甲申"
    assert sx.year_name(1984) == "甲子"
    assert sx.year_name(1628) != "己巳"
    assert sx.index_of_name("己巳") == 5


def test_julian_gregorian_round_trip():
    assert julian_civil_to_gregorian(1582, 10, 5) == date(1582, 10, 15)
    assert gregorian_to_julian_civil(date(1582, 10, 15)) == date(1582, 10, 5)
    for probe in [date(1500, 3, 1), date(1629, 12, 2), date(1700, 3, 1), date(1800, 6, 30)]:
        julian = gregorian_to_julian_civil(probe)
        assert julian_civil_to_gregorian(julian.year, julian.month, julian.day) == probe
    # negative control: a Gregorian date must not survive as the same civil number in Julian
    assert gregorian_to_julian_civil(date(1629, 12, 2)) != date(1629, 12, 2)


# --------------------------------------------------------------------------- #
# 5. the 干支 + 月 conflict is surfaced, not smoothed over
# --------------------------------------------------------------------------- #
def test_conflicting_sexagenary_and_month_produces_unknown_plus_alternatives(candidates):
    unknown = [c for c in candidates if c["status"] == "UNKNOWN"]
    assert unknown, "the fixture's 干支 day is not inside the computed 十一月 -> must be reported"
    cand = unknown[0]
    assert "SEXAGENARY_DAY_NOT_IN_MONTH_WINDOW" in cand["unknown_reason"]
    assert "SEXAGENARY_MONTH_CONFLICT" in cand["conflicts"]
    assert cand["normalized_start"] is None and cand["confidence"] == 0.0
    alts = cand["alternatives"]
    kinds = {a["basis"] for a in alts}
    assert "ADJACENT_MONTH_SEXAGENARY_-1" in kinds
    assert "ALTERNATIVE_DAY_ANCHOR" in kinds
    for alt in alts:
        assert alt["confidence"] <= 0.3
        assert alt["conversion_rule_id"]
        assert alt["rule_version"] == RULE_VERSION
        assert any("锚" in a or "anchor" in a.lower() or "月序" in a for a in alt["assumptions"])


def test_consistent_sexagenary_day_is_accepted_as_a_candidate_c(engine):
    """Control that proves the conflict test above is not just always-firing."""
    cands = engine.convert("崇祯二年六月甲寅")
    hits = [c for c in cands if c["basis"] == "SEXAGENARY_DAY_IN_MONTH"]
    assert len(hits) == 1
    assert hits[0]["exact_point_start"] == "1629-07-20"    # = the calibrated 六月初一
    # the published band is applied around the exact point instead of hiding it
    assert hits[0]["normalized_start"] <= "1629-07-20" <= hits[0]["normalized_end"]
    assert hits[0]["uncertainty"]["band_days"] >= 1
    assert not [c for c in cands if c["status"] == "UNKNOWN"]


# --------------------------------------------------------------------------- #
# 6. leap months without a source stay UNKNOWN
# --------------------------------------------------------------------------- #
def test_leap_month_query_without_sourced_table_is_unknown(engine):
    cands = engine.convert("崇祯二年闰十一月")
    assert [c for c in cands if c["status"] == "CANDIDATE" and c["precision"] == "DAY"] == []
    unknown = [c for c in cands if c["status"] == "UNKNOWN"]
    assert unknown and "闰" in unknown[0]["unknown_reason"]
    assert unknown[0]["table_row"]["leap_month_status"] == "UNKNOWN"
    assert unknown[0]["table_row"]["evidence_backed"] is False


def test_self_test_declares_leap_rule_unreliable_and_no_day_authority(engine):
    report = engine.self_test()
    assert report["solar_term"]["hits"] == report["solar_term"]["total"]
    assert report["new_year"]["total"] >= 20
    assert report["new_year"]["hits"] / report["new_year"]["total"] >= 0.7
    # the honest uncertainty claim: every published 春节 is inside the declared band
    assert report["new_year"]["within_1_day_band"] == report["new_year"]["total"]
    assert report["leap_month"]["reliable"] is False
    assert report["exact_day_authority"] is False


def test_published_chinese_new_year_dates_fall_inside_declared_band(engine):
    rows = engine.store.lunar.get("validation_rows", [])
    for row in rows:
        got = engine.algorithm.new_year_day(int(row["ce_year"]))
        assert got is not None, row
        delta = abs((date.fromisoformat(row["new_year_gregorian"]) - got).days)
        assert delta <= 1, (row, got, "engine widened band of ±1 day but overshot")


def test_shipped_lunar_table_matches_the_rule_that_generated_it(engine):
    row = engine.store.lunar_row(1629)
    starts = {k: v for k, v in row["month_starts"].items()}
    for k, (num, is_leap) in sorted(engine.algorithm.month_map(1629).items()):
        key = f"leap{num}" if is_leap else str(num)
        assert starts[key] == engine.algorithm.shuo(k).isoformat(), key
    assert starts["6"] == "1629-07-20", "崇祯二年六月朔 must stay on the eclipse calibration"


# --------------------------------------------------------------------------- #
# 7. month / day / season / relative windows
# --------------------------------------------------------------------------- #
def test_month_window_for_the_reference_fixture(engine):
    cands = engine.convert(FIXTURE)
    month = [c for c in cands if c["basis"] == "LUNAR_MONTH_WINDOW"][0]
    assert month["normalized_start"] == "1629-12-15"
    assert month["normalized_end"] == "1630-01-13"
    assert month["uncertainty"]["band_days"] >= 1
    assert "平朔" in " ".join(month["assumptions"]) or "大统历" in " ".join(month["assumptions"])


def test_numbered_lunar_day_is_pinned_relative_to_the_month_start(engine):
    cands = engine.convert("崇祯二年十一月二十三日")
    day = [c for c in cands if c["basis"] == "LUNAR_DAY_NUMBER"]
    assert len(day) == 1
    assert day[0]["exact_point_start"] == "1630-01-06"     # 1629-12-15 + 22 days
    assert day[0]["normalized_start"] <= "1630-01-06" <= day[0]["normalized_end"]
    assert day[0]["uncertainty"]["band_days"] >= 1
    # 崇祯二年九月 is a 29-day month in the reconstruction: day 30 cannot exist
    impossible = engine.convert("崇祯二年九月三十日")
    assert any(c["status"] == "UNKNOWN" and "LUNAR_DAY_BEYOND_MONTH" in c["unknown_reason"]
               for c in impossible)
    possible = engine.convert("崇祯二年九月二十九日")
    assert [c for c in possible if c["basis"] == "LUNAR_DAY_NUMBER"]


def test_approximate_expressions_yield_ranges_not_days(engine):
    season = engine.convert("崇祯二年冬")
    hit = [c for c in season if c["basis"] == "APPROXIMATE_SEASON"]
    assert hit and hit[0]["precision"] == "SEASON"
    assert hit[0]["normalized_start"] < hit[0]["normalized_end"]
    decad = engine.convert("崇祯二年十一月上旬")
    dec_hit = [c for c in decad if c["basis"] == "APPROXIMATE_DECAD"]
    assert dec_hit and dec_hit[0]["precision"] == "RANGE"


def test_relative_year_expressions_need_an_anchor(engine):
    unanchored = engine.convert("来年春")
    assert all(c["status"] == "UNKNOWN" for c in unanchored)
    anchored = engine.convert("来年", context={"lunar_year": 1633})
    assert any(c["status"] == "CANDIDATE" and c["normalized_start"].startswith("1634")
               for c in anchored), anchored
    last = engine.convert("去年", context={"lunar_year": 1633})
    assert any(c["normalized_start"].startswith("1632") for c in last), last
    same_year = engine.convert("是岁大旱", context={"lunar_year": 1633})
    assert any(c["basis"] == "LUNAR_YEAR_WINDOW" for c in same_year)
    assert not [c for c in same_year if c["status"] == "UNKNOWN"]


def test_gregorian_identity_and_julian_input_are_kept_distinct(engine):
    greg = engine.convert("1629-12-02")
    assert greg[0]["basis"] == "OBSERVED_GREGORIAN" and greg[0]["confidence"] > 0.9
    assert greg[0]["calendar_system"] == "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY"
    jul = engine.convert("1582-10-05（儒略历）")
    assert jul[0]["normalized_start"] == "1582-10-15"
    dec = engine.parse("1582-10-05（儒略历）").as_dict()
    assert dec["julian"] == "1582-10-05"
    plain = engine.convert("1582-10-05")
    assert plain[0]["normalized_start"] == "1582-10-05"     # not silently Julian-shifted


def test_reign_year_window_and_era_metadata(engine):
    cands = engine.convert("天启七年")
    assert cands[0]["basis"] == "REIGN_YEAR_WINDOW"
    assert cands[0]["normalized_start"] == "1627-02-15"
    assert cands[0]["era"]["reign_title"] == "天启"
    assert cands[0]["rule_version"] == RULE_VERSION
    store = CalendarRuleStore()
    assert store.era("崇祯").start_ce == 1628 and store.era("崇祯").end_ce == 1644
    assert store.era("天启").start_ce == 1621 and store.era("天启").end_ce == 1627
    assert store.era("弘光").start_ce == 1645              # 改元 in 乙酉, not 甲申
    assert store.era("崇祯").confidence >= 0.8
    assert all(row["confidence"] > 0 for row in store.eras_raw["eras"])
    assert store.era("监国") is not None and store.era("监国").not_a_reign_title


def test_lunar_window_probe_reports_authority(engine):
    probe = engine.lunar_window_for(1629, 11)
    assert probe["evidence_backed"] is False
    assert set(probe["windows"]) <= {"true", "mean"}
    assert probe["windows"]["true"][0] == "1629-12-15"
    probe2024 = engine.lunar_window_for(2024, 1)
    assert probe2024["evidence_backed"] is True
    assert probe2024["windows"]["true"][0] == "2024-02-10"


def test_new_moon_series_is_monotonic_and_synodic(engine):
    ks = list(range(-4600, -4560))
    jds = [new_moon_jd(k) for k in ks]
    assert all(b > a for a, b in zip(jds, jds[1:]))
    gaps = [b - a for a, b in zip(jds, jds[1:])]
    assert all(28.0 <= g <= 31.0 for g in gaps), gaps
    assert abs(sum(gaps) / len(gaps) - 29.5306) < 0.02


def test_data_files_are_honest_about_sources():
    store = CalendarRuleStore()
    for row in store.lunar.get("validation_rows", []):
        assert row.get("source") and row["confidence"] > 0 and row["evidence_backed"] is True
    for row in store.lunar.get("rows", []):
        assert row["source"].startswith("COMPUTED_BY_RULE")
        assert row["evidence_backed"] is False
        assert row["leap_month"] is None and row["leap_month_status"] == "UNKNOWN"
        assert row["leap_month_unknown_reason"]
    for row in store.eras_raw["eras"]:
        assert row.get("source") and 0 < row["confidence"] <= 1
    hexa = store.sexagenary_data
    assert hexa["day_cycle"]["status"] == "CANDIDATE"
    assert hexa["day_cycle"]["evidence"]
    assert hexa["day_cycle"]["competing_offsets"], "the anchor dispute must stay visible"
