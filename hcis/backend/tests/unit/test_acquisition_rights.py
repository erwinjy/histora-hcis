"""The rights gate (docs/24 §9; gates A2/A3/A8).

These are the tests that matter most in this engine: they are the difference
between "we found a URL and took it" and "we asked, were told, and obeyed".
"""
from __future__ import annotations

import pytest

from hcis.acquisition.contracts import RightsDecision
from hcis.acquisition.rights import (
    RightsRefusalError, assert_download_permitted, classify_rights, classify_signal,
    decision_to_dict, decision_to_mode, dict_to_decision, rights_signals, summarise,
)
from hcis.core.enums import AcquisitionMode, PrivacyClass
from hcis.core.enums_ext import RightsStatus


def candidate(**overrides) -> dict:
    base = {"candidate_id": "c-1", "provider_id": "europeana", "title": "崇祯长编",
            "landing_url": "https://example.org/item/1",
            "media_url": "https://example.org/item/1/file.pdf", "rights": None}
    base.update(overrides)
    return base


# --------------------------------------------------------------------------- #
# unknown rights are never a permission
# --------------------------------------------------------------------------- #
def test_silence_about_rights_yields_rights_unknown_and_no_download():
    decision = classify_rights(candidate())
    assert decision.rights_status == RightsStatus.RIGHTS_UNKNOWN.value
    assert decision.download_allowed is False
    assert decision_to_mode(decision) in (AcquisitionMode.DISCOVERY_ONLY,
                                         AcquisitionMode.METADATA_AND_LINK)
    assert "RIGHTS_UNKNOWN" in decision.reason or "NO_RIGHTS_METADATA" in decision.reason


def test_vague_prose_is_not_mistaken_for_a_licence():
    decision = classify_rights(candidate(rights="Please contact the reading room staff."))
    assert decision.rights_status == RightsStatus.RIGHTS_UNKNOWN.value
    assert decision.download_allowed is False


def test_unknown_rights_cannot_be_downloaded_even_when_media_is_public():
    decision = classify_rights(candidate(rights="RIGHTS_UNKNOWN",
                                        media_url="https://open.test/file.pdf"))
    assert decision.download_allowed is False
    with pytest.raises(RightsRefusalError):
        assert_download_permitted(decision)


# --------------------------------------------------------------------------- #
# affirmative permissions
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("statement", [
    "http://creativecommons.org/publicdomain/zero/1.0/",
    "http://creativecommons.org/ns#CC0",
    "http://rightsstatements.org/vocab/NoC-US/1.0/",
    "Public Domain Mark 1.0",
    "domaine public",
])
def test_public_domain_grants_download_when_media_is_offered(statement):
    decision = classify_rights(candidate(rights=statement))
    assert decision.rights_status == RightsStatus.PUBLIC_DOMAIN.value
    assert decision.download_allowed is True
    assert decision.redistribution_allowed is True
    assert decision_to_mode(decision) is AcquisitionMode.AUTO_DOWNLOAD


def test_open_licence_grants_download_but_requires_attribution():
    decision = classify_rights(
        candidate(rights="http://creativecommons.org/licenses/by/4.0/legalcode"))
    assert decision.rights_status == RightsStatus.OPEN_LICENSE.value
    assert decision.download_allowed is True
    assert decision.attribution_required is True
    assert decision.license == "CC-BY-4.0"
    assert "DOWNLOAD_ALLOWED" in decision.reason


def test_noncommercial_licence_is_not_a_download_grant():
    decision = classify_rights(candidate(rights="http://creativecommons.org/licenses/by-nc/4.0/"))
    assert decision.download_allowed is False
    assert decision.rights_status == RightsStatus.RESTRICTED.value
    assert decision_to_mode(decision) is AcquisitionMode.BLOCKED_RIGHTS


def test_no_derivatives_licence_is_not_a_download_grant_for_batch_retrieval():
    decision = classify_rights(candidate(rights="CC BY-ND 3.0"))
    assert decision.download_allowed is False


def test_open_licence_without_media_is_metadata_and_link_only():
    decision = classify_rights(candidate(rights="CC0-1.0", media_url=None))
    assert decision.download_allowed is False
    assert "NO_MEDIA_URL" in decision.reason
    assert decision_to_mode(decision) is AcquisitionMode.METADATA_AND_LINK


# --------------------------------------------------------------------------- #
# access control must never be bypassed
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("statement,expected_mode", [
    ("Login required to view this document.", AcquisitionMode.BLOCKED_AUTH),
    ("Institutional subscription required.", AcquisitionMode.BLOCKED_AUTH),
    ("This article is behind a paywall.", AcquisitionMode.BLOCKED_AUTH),
    ("CAPTCHA verification needed for automated requests.", AcquisitionMode.BLOCKED_AUTH),
    ("All rights reserved.", AcquisitionMode.BLOCKED_RIGHTS),
    ("Automated scraping and text/data mining prohibited.", AcquisitionMode.BLOCKED_RIGHTS),
    ("View only — reproduction requires written permission.", AcquisitionMode.BLOCKED_RIGHTS),
])
def test_access_controlled_material_is_never_auto_downloaded(statement, expected_mode):
    decision = classify_rights(candidate(rights=statement))
    assert decision.download_allowed is False, statement
    assert decision_to_mode(decision) is expected_mode
    with pytest.raises(RightsRefusalError):
        assert_download_permitted(decision)


def test_a_public_domain_note_behind_a_login_stays_blocked():
    """The most restrictive signal governs, even next to a permissive one."""
    decision = classify_rights(candidate(
        rights=["CC0-1.0", "Accessible after login only"]))
    assert decision.download_allowed is False
    assert decision.rights_status == RightsStatus.LOGIN_REQUIRED.value


def test_an_explicit_grant_governs_unclassifiable_prose():
    """'CC0' plus a sentence we cannot classify is still a grant — the prose is
    noise, not a restriction."""
    decision = classify_rights(candidate(
        rights=["CC0-1.0", "Sheets folded and stained, see curator notes."]))
    assert decision.rights_status == RightsStatus.PUBLIC_DOMAIN.value
    assert decision.download_allowed is True


def test_robots_disallowal_is_a_hard_block_regardless_of_licence():
    decision = classify_rights(candidate(rights="CC0-1.0"), robots_allowed=False)
    assert decision.rights_status == RightsStatus.AUTOMATION_PROHIBITED.value
    assert decision.download_allowed is False
    assert "robots" in decision.reason


def test_provider_policy_default_discovery_only_is_not_promoted():
    decision = classify_rights(candidate(rights="CC0-1.0"))
    mode = decision_to_mode(decision, provider_default_mode=AcquisitionMode.DISCOVERY_ONLY.value)
    assert mode is AcquisitionMode.DISCOVERY_ONLY


# --------------------------------------------------------------------------- #
# signal extraction and the decision object
# --------------------------------------------------------------------------- #
def test_nested_provider_payload_rights_are_found():
    payload = {"aggregations": {"edmProvidedCHO": {"webResources": [
        {"about": "https://x.test/a.pdf", "rights": "http://rightsstatements.org/vocab/InC/1.0/"}]}}}
    signals = rights_signals({"rights": None}, payload)
    assert any("rightsstatements.org" in s for s in signals)


def test_decision_is_frozen_and_roundtrips_through_json():
    decision = classify_rights(candidate(rights="CC0-1.0"))
    payload = decision_to_dict(decision)
    restored = dict_to_decision(payload)
    assert restored == decision
    with pytest.raises(Exception):
        restored.download_allowed = True  # frozen dataclass (locked contract)


def test_decision_without_evidence_is_missing_not_assumed():
    decision = classify_rights(candidate())
    assert decision.policy_source  # docs/24 §9: policy_source is always stated
    assert decision.analysis_allowed is None
    assert summarise(decision)["rights_status"] == RightsStatus.RIGHTS_UNKNOWN.value


@pytest.mark.parametrize("statement,expected", [
    ("CC0", "CC0-1.0"),
    ("http://creativecommons.org/licenses/by-sa/4.0/", "CC-BY-SA-4.0"),
])
def test_licence_identifiers_are_extracted(statement, expected):
    status, licence, attribution, grant, note = classify_signal(statement)
    assert licence == expected
    assert grant is True


# --------------------------------------------------------------------------- #
# private material
# --------------------------------------------------------------------------- #
def test_local_only_material_is_analysable_but_never_redistributable():
    from hcis.acquisition.rights import annotate_private_analysis

    decision = classify_rights(candidate(rights="CC BY 4.0"))
    private = annotate_private_analysis(decision, PrivacyClass.LOCAL_ONLY.value)
    assert private.analysis_allowed is True
    assert private.redistribution_allowed is False
    assert "USER_LOCAL_ONLY_POLICY" in private.policy_source
    assert "example.org" in private.policy_source, "the institution's own statement is kept"


# --------------------------------------------------------------------------- #
# the download gate itself
# --------------------------------------------------------------------------- #
def test_download_refuses_without_any_decision():
    with pytest.raises(RightsRefusalError) as excinfo:
        assert_download_permitted(None, candidate=candidate())
    assert "NO_RIGHTS_DECISION" in str(excinfo.value)
    assert excinfo.value.to_dict()["error"] == "RIGHTS_REFUSAL"


@pytest.mark.asyncio
async def test_europeana_connector_refuses_to_download_restricted_item():
    from hcis.acquisition.connectors import EuropeanaConnector

    connector = EuropeanaConnector()
    item = {"/9200579/restricted": None}
    candidate_row = {"candidate_id": "x", "provider_id": "europeana",
                    "title": " Ming bronze", "media_url": "https://x.test/a.jpg",
                    "rights": ["http://rightsstatements.org/vocab/InC/1.0/"]}
    decision = await connector.get_rights(candidate_row)
    assert decision.download_allowed is False
    with pytest.raises(RightsRefusalError):
        await connector.download(candidate_row, "C:/does/not/exist.bin")
    assert item  # documents the shape under test


@pytest.mark.asyncio
async def test_discovery_only_provider_download_is_refused_even_with_permissive_text():
    from hcis.acquisition.connectors import AcademiaSinicaDiscoveryConnector

    connector = AcademiaSinicaDiscoveryConnector()
    row = {"candidate_id": "y", "provider_id": "sinica_ihp", "title": "明实录",
           "media_url": "https://ihp.test/some.txt",
           "rights": ["CC0-1.0"]}
    decision = await connector.get_rights(row)
    assert decision.download_allowed is False
    assert "PROVIDER_DISCOVERY_ONLY" in decision.reason
    with pytest.raises(RightsRefusalError):
        await connector.download(row, "C:/nope.bin")
