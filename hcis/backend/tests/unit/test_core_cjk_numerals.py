"""Unit: CJK numeral parsing (adversarial item 4/7 support, docs/07, docs/29).

Bidirectional by construction: every value the parser must produce is asserted,
and every string that must NOT be turned into a number is asserted too. A numeral
parser that only has pass-cases would happily read 萬曆 as 10000.
"""
from __future__ import annotations

import pytest

from hcis.services.extraction import parse_cjk_number, extract_quantity, _split_ambiguity_liang


@pytest.mark.parametrize("raw,expected", [
    ("一", 1),
    ("二", 2),
    ("十", 10),
    ("十五", 15),
    ("二十", 20),
    ("二十七", 27),
    ("一百", 100),
    ("一百二十", 120),
    ("一千二百三十", 1230),
    ("二萬", 20000),          # place value must multiply the accumulated section
    ("三萬", 30000),
    ("五万", 50000),          # simplified variant carries the same weight
    ("十萬", 100000),         # bare 十 before a unit means "one times ten"
    ("百萬", 1000000),        # 百 accumulated then scaled by 萬
    ("三百萬", 3000000),
    ("二千五百", 2500),
])
def test_cjk_numerals_parse(raw, expected):
    assert parse_cjk_number(raw) == expected, raw


@pytest.mark.parametrize("not_a_number", [
    "萬曆",        # a reign title, not 10000 — the classic misread
    "崇禎",
    "三萬曆",
    "年月",
    "人口",
    "",
    "   ",
    "abc",
])
def test_non_numerals_are_refused_not_guessed(not_a_number):
    assert parse_cjk_number(not_a_number) is None, not_a_number


def test_zero_like_expressions_do_not_become_a_count():
    """〇/零 must not silently turn into a quantity of 0 that reads as 'no troops'."""
    assert parse_cjk_number("〇") is None
    assert parse_cjk_number("零") is None


def test_two_is_never_read_as_a_tael_unit_when_it_is_the_number():
    assert _split_ambiguity_liang("二", None) == ("二", None)


def test_trailing_liang_after_a_place_value_is_the_unit_not_the_digit_two():
    assert _split_ambiguity_liang("二萬兩", None) == ("二萬", "兩")
    assert _split_ambiguity_liang("三千兩", None) == ("三千", "兩")


def test_quantity_extraction_keeps_original_text_and_splits_unit():
    """The source characters survive: 三千石 is 3000 with unit 石, not a float guess."""
    found = extract_quantity("米三千石")
    assert found, "a grain measure must yield a quantity"
    payload = found[0].payload
    assert payload["original_value"] == "三千石"
    assert payload["parsed_value"] == 3000
    assert payload["original_unit"] == "石"
    assert payload["quantity_type"] == "GRAIN"


def test_flattering_strength_is_flagged_but_never_rewritten():
    """號稱百萬 is recorded as the number the source wrote, tagged as self-reported."""
    found = extract_quantity("賊衆十萬，號稱百萬")
    payloads = [item.payload for item in found]
    assert any(p["parsed_value"] == 1000000 and p["in_flattering_context"] for p in payloads), payloads
    assert any(p["parsed_value"] == 100000 for p in payloads), payloads
    for payload in payloads:
        assert payload["parsed_value"] > 0, "no inflation, no deflation, only what was written"


def test_army_size_and_grain_volume_are_not_the_same_quantity_type():
    troops = extract_quantity("三萬騎圍開封")
    grain = extract_quantity("米三千石")
    assert troops[0].payload["quantity_type"] == "MILITARY_STRENGTH", troops[0].payload
    assert grain[0].payload["quantity_type"] == "GRAIN", grain[0].payload
