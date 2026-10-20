"""Unit: epistemic status classification order and the locked auto-verify guard.

Docs/18 + Gate G4. The classification order is the whole safety property: a
sentence that both hearsays and hedges must not fall through to ASSERTED, and the
guard that stops a source assertion becoming a VERIFIED fact must be False for
every status, always.
"""
from __future__ import annotations

import pytest

from hcis.core.enums import ClaimEpistemicStatus, FactStatus
from hcis.services.epistemic import claim_can_auto_verify, minimum_fact_status_for_claim
from hcis.services.extraction import classify_epistemic_status


def status_of(text: str) -> str:
    return classify_epistemic_status(text)[0]


# --------------------------------------------------------------------------- #
# the guard itself
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("status", [s.value for s in ClaimEpistemicStatus])
def test_no_epistemic_status_can_auto_verify(status):
    """HARD RULE: a source assertion never becomes a VERIFIED fact by itself."""
    assert claim_can_auto_verify(status) is False, status


def test_hearsay_specific_guard():
    assert claim_can_auto_verify(ClaimEpistemicStatus.RUMORED.value) is False
    assert claim_can_auto_verify(ClaimEpistemicStatus.REPORTED.value) is False


def test_minimum_ceiling_for_hearsay_is_unknown_and_for_the_rest_possible():
    assert minimum_fact_status_for_claim(ClaimEpistemicStatus.RUMORED.value) == FactStatus.UNKNOWN
    assert minimum_fact_status_for_claim(ClaimEpistemicStatus.UNCERTAIN.value) == FactStatus.UNKNOWN
    assert minimum_fact_status_for_claim(ClaimEpistemicStatus.REPORTED.value) == FactStatus.POSSIBLE
    assert minimum_fact_status_for_claim(ClaimEpistemicStatus.ASSERTED.value) == FactStatus.POSSIBLE
    # nothing in the vocabulary may map to VERIFIED here
    for status in ClaimEpistemicStatus:
        assert minimum_fact_status_for_claim(status.value) != FactStatus.VERIFIED


# --------------------------------------------------------------------------- #
# marker classification, both directions
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("text,expected", [
    ("或云其已死", ClaimEpistemicStatus.RUMORED),
    ("相傳城中食盡", ClaimEpistemicStatus.RUMORED),
    ("傳聞賊首已降", ClaimEpistemicStatus.RUMORED),
    ("聞賊衆十萬", ClaimEpistemicStatus.REPORTED),
    ("戶部奏稱陝西大旱", ClaimEpistemicStatus.REPORTED),
    ("疏稱其可斬者九", ClaimEpistemicStatus.REPORTED),
    ("賊勢未必可慮", ClaimEpistemicStatus.UNCERTAIN),
    ("未可知也", ClaimEpistemicStatus.UNCERTAIN),
    ("此說妄耳", ClaimEpistemicStatus.DENIED),
    ("豈有此理", ClaimEpistemicStatus.DENIED),
    ("予親見其入城", ClaimEpistemicStatus.ASSERTED),
    ("史臣曰：崇焕無可赦之罪", ClaimEpistemicStatus.ASSERTED),
    ("城陷之三日官庫火", ClaimEpistemicStatus.ASSERTED),
])
def test_markers_classify_as_documented(text, expected):
    assert status_of(text) == expected.value, text


def test_rumor_beats_report_and_doubt_and_denial():
    """Order: rumor > report > doubt > denial > assertion."""
    mixed = "或云賊衆已至，聞于道路，恐未必然，非實事也"
    assert status_of(mixed) == ClaimEpistemicStatus.RUMORED.value, mixed


def test_report_beats_doubt_and_denial():
    assert status_of("聞賊未必可慮，非實事也") == ClaimEpistemicStatus.REPORTED.value
    assert status_of("據報城破，恐未必然") == ClaimEpistemicStatus.REPORTED.value


def test_doubt_beats_denial():
    assert status_of("恐非實事") == ClaimEpistemicStatus.UNCERTAIN.value


def test_hearsay_marker_provenance_is_recorded_not_dropped():
    status, rationale, markers = classify_epistemic_status("或云其已死，未可知也")
    assert status == ClaimEpistemicStatus.RUMORED.value
    assert "或云" in markers
    assert rationale, "the reason must be stored so the UI can explain the status"


def test_plain_declarative_is_asserted_but_still_cannot_verify():
    """The allow path of the classifier and the deny path of the guard at once."""
    text = "十七年三月京师陷"
    assert status_of(text) == ClaimEpistemicStatus.ASSERTED.value
    assert claim_can_auto_verify(status_of(text)) is False
