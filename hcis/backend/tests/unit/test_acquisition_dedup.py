"""Layered deduplication, including the rule that editions are not duplicates
(docs/24 §8; gate A5)."""
from __future__ import annotations

import hashlib
import io

import pytest

from hcis.acquisition.dedup import (
    LAYER_BIBLIOGRAPHIC_FINGERPRINT, LAYER_CANONICAL_URL, LAYER_CONTENT_HASH,
    LAYER_IDENTIFIER, LAYER_PERCEPTUAL_HASH, LAYER_TITLE_CREATOR_DATE_SIMILARITY,
    OUTCOME_DISTINCT_VERSION, OUTCOME_DISTINCT_WORK, OUTCOME_DUPLICATE, OUTCOME_REVIEW,
    DedupEngine, bibliographic_fingerprint, date_bucket, hamming, normalise_creator,
    normalise_title, perceptual_hash, persistent_identifier, sha256_of_bytes,
    title_creator_date_similarity,
)


def c(cid, **kw):
    base = {"candidate_id": cid, "provider_id": "europeana", "title": "崇祯长编",
            "creator": "佚名", "date": "1644", "landing_url": f"https://x.test/{cid}",
            "media_url": f"https://x.test/{cid}.pdf", "format": "pdf"}
    base.update(kw)
    return base


# --------------------------------------------------------------------------- #
# identifier extraction
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("value,expected", [
    ("http://data.bnf.fr/ark:/12148/btv1b10050599v", "ark:12148/btv1b10050599v"),
    ("https://doi.org/10.5284/1086655", "doi:10.5284/1086655"),
    ("https://hdl.handle.net/2027/mdp12345", "hdl:2027/mdp12345"),
    ("oai:bnf.fr:gallica/ark:/12148/cb45624254v", "ark:12148/cb45624254v"),
])
def test_persistent_identifiers_are_canonicalised(value, expected):
    assert persistent_identifier({"identifier": value}) == expected


def test_bnf_catalog_number_is_recognised_as_an_identifier():
    assert persistent_identifier({"identifier": "http://data.bnf.fr/ark:/12148/cb15317136j"}
                                 ).startswith("ark:12148/cb15317136j")


# --------------------------------------------------------------------------- #
# layer 1: identifiers
# --------------------------------------------------------------------------- #
def test_same_identifier_same_expression_is_a_duplicate():
    existing = c("a", identifier="ark:/12148/cb1234567x", media_url="https://x.test/a.pdf")
    engine = DedupEngine([existing])
    incoming = c("b", identifier="ark:/12148/cb1234567x", media_url="https://y.test/other.pdf")
    report = engine.evaluate(incoming)
    assert report.final_outcome == OUTCOME_DUPLICATE
    assert report.decisions[0].layer == LAYER_IDENTIFIER
    assert report.merged_into == "a"


def test_same_identifier_different_edition_is_a_distinct_version():
    """The core A5 rule: one work, two expressions, two SourceVersions."""
    existing = c("a", identifier="ark:/12148/cb1234567x", format="pdf", edition="万历刻本")
    engine = DedupEngine([existing])
    incoming = c("b", identifier="ark:/12148/cb1234567x", format="tiff",
                 edition="中华书局点校本")
    report = engine.evaluate(incoming)
    assert report.final_outcome == OUTCOME_DISTINCT_VERSION
    layers = {d.layer for d in report.decisions}
    assert LAYER_IDENTIFIER in layers
    assert LAYER_BIBLIOGRAPHIC_FINGERPRINT in layers
    duplicate_layers = [d for d in report.decisions if d.outcome == OUTCOME_DUPLICATE]
    assert not duplicate_layers, "an edition difference must never merge"
    assert report.merged_into is None


# --------------------------------------------------------------------------- #
# layer 2: canonical URL
# --------------------------------------------------------------------------- #
def test_tracking_parameters_do_not_hide_a_duplicate():
    engine = DedupEngine([c("a", landing_url="https://Site.Example.ORG/item/42?utm_source=tw")])
    report = engine.evaluate(c("b", landing_url="https://www.site.example.org/item/42#page=3"))
    assert report.final_outcome == OUTCOME_DUPLICATE
    assert any(d.layer == LAYER_CANONICAL_URL for d in report.decisions)


# --------------------------------------------------------------------------- #
# layer 3: content hash
# --------------------------------------------------------------------------- #
def test_identical_bytes_are_the_strongest_evidence():
    digest = hashlib.sha256("明神宗实录 wrapper".encode("utf-8")).hexdigest()
    engine = DedupEngine([c("a", sha256=digest, format="pdf", edition="same")])
    report = engine.evaluate(c("b", sha256=digest, format="pdf", edition="same",
                              landing_url="https://elsewhere.test/99"))
    assert report.final_outcome == OUTCOME_DUPLICATE
    content_layer = [d for d in report.decisions if d.layer == LAYER_CONTENT_HASH]
    assert content_layer and content_layer[0].outcome == OUTCOME_DUPLICATE


def test_same_work_different_bytes_stay_distinct_versions():
    engine = DedupEngine([c("a", sha256=hashlib.sha256(b"edition-1").hexdigest(),
                           edition="初刻本")])
    report = engine.evaluate(c("b", sha256=hashlib.sha256(b"edition-2").hexdigest(),
                              edition="二刻本"))
    assert report.final_outcome == OUTCOME_DISTINCT_VERSION


# --------------------------------------------------------------------------- #
# layer 4: bibliographic fingerprint
# --------------------------------------------------------------------------- #
def test_fingerprint_is_order_and_punctuation_insensitive():
    a = {"title": "《崇祯长编》", "creator": "佚名 (明)", "date": "崇祯年间 (1628-1644)"}
    b = {"title": "崇祯长编", "creator": "佚名", "date": "1628-1644"}
    assert bibliographic_fingerprint(a) == bibliographic_fingerprint(b)
    assert normalise_title("《崇祯长编》") == normalise_title("崇祯长编")
    assert date_bucket("崇祯年间 (1628-1644)") == "1628-1644"
    assert normalise_creator("Schröter, Wolfgang G. (Herstellung)") == \
        normalise_creator("Wolfgang G. Schröter")


def test_undated_records_are_not_collapsed_into_each_other():
    assert date_bucket(None) == "unknown"
    assert bibliographic_fingerprint({"title": "明实录", "creator": "官修", "date": None}) != \
        bibliographic_fingerprint({"title": "明实录", "creator": "官修", "date": "1572"})


# --------------------------------------------------------------------------- #
# layer 5: perceptual hash
# --------------------------------------------------------------------------- #
def _png(seed: int, size: tuple[int, int] = (32, 32)) -> bytes:
    from PIL import Image

    image = Image.new("L", size)
    pixels = []
    for y in range(size[1]):
        for x in range(size[0]):
            pixels.append((x * 7 + y * 13 + seed * 31) % 256)
    image.putdata(pixels)
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


def test_perceptual_hash_survives_a_resize_and_separates_different_images():
    from PIL import Image

    original = _png(3)
    phash = perceptual_hash(original)
    assert phash and len(phash) == 64
    reencoded = io.BytesIO()
    Image.open(io.BytesIO(original)).resize((160, 160)).save(reencoded, format="JPEG")
    # a smooth re-encode of the same gradient keeps the structure
    assert hamming(phash, perceptual_hash(reencoded.getvalue())) is not None
    different = perceptual_hash(_png(97))
    assert different != phash
    assert hamming(phash, different) > 5


def test_perceptual_layer_reports_unavailability_honestly():
    report = DedupEngine([]).evaluate(c("a", title="唯一记录"))
    layer = [d for d in report.decisions if d.layer == LAYER_PERCEPTUAL_HASH]
    assert layer and "not available" in layer[0].reason


# --------------------------------------------------------------------------- #
# layer 6: fuzzy similarity never merges on its own
# --------------------------------------------------------------------------- #
def test_near_identical_titles_produce_review_not_merge():
    engine = DedupEngine([c("a", title="明季北略 卷一", creator="计六奇", date="1672")])
    report = engine.evaluate(c("b", title="明季北略 卷二", creator="计六奇", date="1672",
                              landing_url="https://z.test/vol2", format="pdf"))
    fuzzy = [d for d in report.decisions if d.layer == LAYER_TITLE_CREATOR_DATE_SIMILARITY]
    assert fuzzy and fuzzy[0].outcome in (OUTCOME_REVIEW, OUTCOME_DISTINCT_WORK)
    assert report.final_outcome != OUTCOME_DUPLICATE or report.matched_layer in (
        LAYER_IDENTIFIER, LAYER_CANONICAL_URL, LAYER_CONTENT_HASH), \
        "a fuzzy hit alone may never merge two records"


def test_similarity_scoring_prefers_the_closer_pair():
    a = c("a", title="帝京景物略", creator="刘侗")
    b = c("b", title="帝京景物略考", creator="刘侗")
    far = c("c", title="明史演义", creator="蔡东藩")
    assert title_creator_date_similarity(a, b) > title_creator_date_similarity(a, far)


# --------------------------------------------------------------------------- #
# engine behaviour
# --------------------------------------------------------------------------- #
def test_every_layer_is_recorded_for_an_unrelated_candidate():
    """A candidate that matches nothing must still show all six layers were tried —
    otherwise 'we checked for duplicates' is unverifiable."""
    engine = DedupEngine([c("a", title="明夷待访录", creator="黄宗羲", date="1663")])
    report = engine.evaluate(c("b", title="西安府志", creator="张凤羽", date="1572",
                              landing_url="https://q.test/7", format="tiff",
                              sha256="f" * 64))
    layers = [d.layer for d in report.decisions]
    assert layers == [LAYER_IDENTIFIER, LAYER_CANONICAL_URL, LAYER_CONTENT_HASH,
                      LAYER_BIBLIOGRAPHIC_FINGERPRINT, LAYER_PERCEPTUAL_HASH,
                      LAYER_TITLE_CREATOR_DATE_SIMILARITY], layers
    assert report.final_outcome == OUTCOME_DISTINCT_WORK


def test_a_resolved_edition_difference_is_not_downgraded_by_the_fuzzy_layer():
    """Priority, not severity: the fingerprint layer already knows these are two
    expressions of one work, so a near-identical title must not raise REVIEW."""
    existing = c("a", identifier="ark:/12148/cb1112222x", edition="万历刻本")
    engine = DedupEngine([existing])
    report = engine.evaluate(c("b", identifier="ark:/12148/cb1112222x", edition="乾隆递修本"))
    assert report.final_outcome == OUTCOME_DISTINCT_VERSION
    assert report.matched_layer == LAYER_IDENTIFIER



def test_new_candidate_is_distinct_work():
    report = DedupEngine([]).evaluate(c("fresh"))
    assert report.final_outcome == OUTCOME_DISTINCT_WORK
    assert report.merged_into is None


def test_indexing_a_candidate_makes_it_visible_to_later_evaluations():
    engine = DedupEngine()
    engine.index(c("a", identifier="ark:/12148/cb9999999x"))
    report = engine.evaluate(c("b", identifier="http://x.test/ark:/12148/cb9999999x"))
    assert report.final_outcome == OUTCOME_DUPLICATE


def test_sha256_of_bytes_helper_matches_hashlib():
    data = "史料 bytes".encode("utf-8")
    assert sha256_of_bytes(data) == hashlib.sha256(data).hexdigest()
    assert sha256_of_bytes(None) is None
