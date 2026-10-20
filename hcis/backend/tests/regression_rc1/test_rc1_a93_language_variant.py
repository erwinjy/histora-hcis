"""RC1-ACQ-A9-3 regression: script-variant classification must not guess.

The observed defect: a simplified subject ("崇祯陕西粮价") was stored as
``acquisition_queries.language = zh-Hant``.  The old rule read
``to_simplified(text)`` alone, so "simplification changed nothing" was taken as
evidence of Traditional -- which is exactly backwards for text that is already
simplified, and also wrong for neutral text.

Owner decision 2026-10-12: classify simplified vs traditional from variant
markers, and when the evidence is absent, mixed, or contradicted, fall back to
the general tag ``zh`` rather than picking a variant.
"""
from __future__ import annotations

import pytest

from hcis.acquisition.query_planner import _detect_language

CASES = [
    # (text, expected, why)
    ("崇祯陕西粮价", "zh-Hans", "already-simplified subject: 祯 is a simplified-only form"),
    ("崇禎陝西糧價", "zh-Hant", "traditional-only forms 禎/陝/糧/價 present"),
    ("赈济灾民", "zh-Hans", "赈/济/灾 simplified-only forms"),
    ("賑濟災民", "zh-Hant", "賑/濟/災 traditional-only forms"),
    ("崇祯賑济", "zh", "mixed variant evidence must not resolve to one script"),
    ("一年", "zh", "no variant-bearing char: neutral CJK is not proof of Traditional"),
    ("陕西", "zh-Hans", "陕 is simplified-only even with the sparse table"),
    ("Epidemic of 1631", "en", "latin path unchanged"),
    ("", "und", "nothing to classify"),
]


@pytest.mark.parametrize("text,expected,why", CASES)
def test_language_variant_classification(text, expected, why):
    assert _detect_language(text) == expected, why


def test_ambiguous_script_never_becomes_a_variant_claim():
    """The refusal direction matters: uncertain must not default to zh-Hant.

    Under the old rule every simplified or neutral string landed on zh-Hant, so a
    test that only checked 'does it return something' would have stayed green.
    """
    for text in ("一年", "民变", "崇祯", "陝西"):
        got = _detect_language(text)
        assert got in {"zh", "zh-Hans", "zh-Hant"}, text
        if got == "zh-Hant":
            assert any(ch in text for ch in "禎陝糧價賑濟災"), (text, got)


def test_neutral_terms_do_not_claim_a_script():
    """A term with no variant-bearing character is reported as general zh."""
    assert _detect_language("万历") != "zh-Hant"
    assert _detect_language("十年") == "zh"
