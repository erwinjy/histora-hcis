"""Layered deduplication (docs/24 §8; gate A5).

Six layers, tried in order of decreasing certainty:

1. ``IDENTIFIER`` — persistent identifier / ARK / DOI / Handle / catalog id.
2. ``CANONICAL_URL`` — same document URL after scheme/host/tracking normalisation.
3. ``CONTENT_HASH`` — SHA-256 of the bytes. The only layer that can prove two
   files are the same *file*.
4. ``BIBLIOGRAPHIC_FINGERPRINT`` — normalised title+creator+date+expression.
   Same work, yes — and that is exactly why it must never merge alone.
5. ``PERCEPTUAL_HASH`` — dHash over a decoded thumbnail, when we hold bytes.
6. ``TITLE_CREATOR_DATE_SIMILARITY`` — fuzzy; produces ``REVIEW``, never a merge.

The rule the gate tests is the version rule: **same work, different edition ⇒ not
merged.** A 万历刻本 and a 中华书局点校本 of 《明神宗实录`` are one *Source* with two
*SourceVersions*; collapsing them would erase the distinction between an
impression and an editorial reconstruction — the very thing source criticism
needs. So a bibliographic-fingerprint hit is only ever a *grouping* signal unless
the expression-level signals (edition, format, identifier, content hash) also
agree.
"""
from __future__ import annotations

import hashlib
import io
import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Any, Iterable

from hcis.acquisition.http_policy import canonical_url

# --------------------------------------------------------------------------- #
# vocabulary
# --------------------------------------------------------------------------- #
LAYER_IDENTIFIER = "IDENTIFIER"
LAYER_CANONICAL_URL = "CANONICAL_URL"
LAYER_CONTENT_HASH = "CONTENT_HASH"
LAYER_BIBLIOGRAPHIC_FINGERPRINT = "BIBLIOGRAPHIC_FINGERPRINT"
LAYER_PERCEPTUAL_HASH = "PERCEPTUAL_HASH"
LAYER_TITLE_CREATOR_DATE_SIMILARITY = "TITLE_CREATOR_DATE_SIMILARITY"

LAYER_ORDER = [LAYER_IDENTIFIER, LAYER_CANONICAL_URL, LAYER_CONTENT_HASH,
               LAYER_BIBLIOGRAPHIC_FINGERPRINT, LAYER_PERCEPTUAL_HASH,
               LAYER_TITLE_CREATOR_DATE_SIMILARITY]

OUTCOME_DUPLICATE = "DUPLICATE"
OUTCOME_DISTINCT_VERSION = "DISTINCT_VERSION"
OUTCOME_DISTINCT_WORK = "DISTINCT_WORK"
OUTCOME_REVIEW = "REVIEW"

IDENTITY_CERTAIN = {LAYER_IDENTIFIER, LAYER_CANONICAL_URL, LAYER_CONTENT_HASH}

# fuzzy thresholds for the last layer
SIMILARITY_REVIEW_THRESHOLD = 0.92
SIMILARITY_MATCH_THRESHOLD = 0.985

_ARK_RE = re.compile(r"ark:\s*/?([0-9]{5})/([^\s?#&/]+)", re.IGNORECASE)
_DOI_RE = re.compile(r"\b(10\.\d{4,5}/[^\s\"'<>]+)", re.IGNORECASE)
_HANDLE_RE = re.compile(r"hdl\.handle\.net/([^\s\"'<>]+)", re.IGNORECASE)
_BNF_CB_RE = re.compile(r"\b(cb\d{7,9}[a-z0-9]?)\b", re.IGNORECASE)
_EUROPEANA_ID_RE = re.compile(r"(?:data\.europeana\.eu/item|europeana\.eu/item|"
                              r"record/v2|/item/)\s*/?([0-9]{3,9})[/%/]+([A-Za-z0-9_\-\.]{4,})",
                              re.IGNORECASE)
_CATALOG_RE = re.compile(r"\b((?:OCLC|viaf|dlb|UUAB|btv1b|pt6k|slot|KK0[0-9])[\-:]?[A-Za-z0-9\-]+)",
                         re.IGNORECASE)

_PUNCT_RE = re.compile(r"[\s\u3000]+|[，。、；：！？《》「」『』“”‘’（）(){}\[\]<>«»,.;:!?/'\"`~@#$%^&*_+=|\\-]")


# --------------------------------------------------------------------------- #
# normalisation
# --------------------------------------------------------------------------- #
def normalise_title(text: str | None) -> str:
    if not text:
        return ""
    stripped = re.sub(r"^\s*[《【\[]|[》】\]]\s*$", "", str(text))
    decomposed = unicodedata.normalize("NFKC", stripped)
    collapsed = _PUNCT_RE.sub("", decomposed)
    return collapsed.casefold()


def normalise_creator(text: str | None) -> str:
    """Family/given order insensitive, dates and honorifics stripped."""
    if not text:
        return ""
    base = unicodedata.normalize("NFKC", str(text)).casefold()
    base = re.sub(r"\(.*?\)", "", base)
    base = re.sub(r"\b(fl|active|circa|ca|c|d|born|died|m\.|b)\.?\s", " ", base)
    base = _PUNCT_RE.sub(" ", base)
    tokens = sorted(t for t in base.split() if t and len(t) > 1)
    return " ".join(tokens)


def date_bucket(text: Any) -> str:
    """Coarse year bucket; unknown dates stay 'unknown' rather than becoming 0."""
    if text is None:
        return "unknown"
    if isinstance(text, (list, tuple)):
        text = text[0] if text else None
    # range alternative first: "崇祯年间 (1628-1644)" is a span, not the year 1628
    match = re.search(r"([0-9]{1,4}\s*[-–—~至]\s*[0-9]{1,4}|1[0-9]{3}|20[0-9]{2})", str(text))
    if not match:
        return "unknown"
    token = match.group(1)
    years = re.findall(r"(1[0-9]{3}|20[0-9]{2})", token)
    if len(years) >= 2:
        return f"{years[0]}-{years[-1]}"
    return years[0] if years else "unknown"


def expression_key(candidate: dict) -> str:
    """What makes this impression *this* copy: edition, format, carrier, volume."""
    parts = []
    for key in ("edition", "format", "carrier", "volume", "issue", "state",
                "print_run", "media_type", "mimetype", "file_format"):
        value = candidate.get(key)
        if value:
            parts.append(f"{key}={str(value).strip().casefold()}")
    media = candidate.get("media_url")
    if media:
        ext = re.search(r"\.([A-Za-z0-9]{2,5})(?:\?|$)", str(media))
        if ext:
            parts.append(f"ext={ext.group(1).lower()}")
    return "|".join(sorted(parts))


def persistent_identifier(candidate: dict) -> str | None:
    """Single strongest identifier for this record, in canonical form."""
    raw_fields = [candidate.get("persistent_identifier"), candidate.get("identifier"),
                  candidate.get("landing_url"), candidate.get("metadata_url"),
                  candidate.get("external_id"), candidate.get("id")]
    for raw in raw_fields:
        if not raw:
            continue
        text = str(raw)
        ark = _ARK_RE.search(text)
        if ark:
            return f"ark:{ark.group(1)}/{ark.group(2)}"
        doi = _DOI_RE.search(text)
        if doi:
            return f"doi:{doi.group(1).rstrip('.,)')}".lower()
        handle = _HANDLE_RE.search(text)
        if handle:
            return f"hdl:{handle.group(1)}".lower()
        cb = _BNF_CB_RE.search(text)
        if cb:
            return f"bnffr:{cb.group(1).lower()}"
        eu = _EUROPEANA_ID_RE.search(text)
        if eu:
            return f"europeana:{eu.group(1)}/{eu.group(2)}"
        cat = _CATALOG_RE.search(text)
        if cat:
            return f"catalog:{cat.group(1).lower()}"
    return None


def sha256_of_bytes(data: bytes | None) -> str | None:
    if not data:
        return None
    return hashlib.sha256(data).hexdigest()


def perceptual_hash(data: bytes | None) -> str | None:
    """64-bit dHash of a decoded image, or None when undecodable.

    Recorded as ``None`` rather than guessed: an unavailable layer must be
    visibly unavailable in the audit, not silently "different".
    """
    if not data:
        return None
    try:
        from PIL import Image, ImageOps
    except Exception:
        return None
    try:
        with Image.open(io.BytesIO(data)) as im:
            grey = ImageOps.grayscale(im)
            small = grey.resize((9, 8), Image.LANCZOS)
            pixels = list(small.getdata())
    except Exception:
        return None
    bits = []
    for row in range(8):
        for col in range(8):
            left = pixels[row * 9 + col]
            right = pixels[row * 9 + col + 1]
            bits.append("1" if left > right else "0")
    return "".join(bits)


def hamming(a: str | None, b: str | None) -> int | None:
    if not a or not b or len(a) != len(b):
        return None
    return sum(c1 != c2 for c1, c2 in zip(a, b))


def bibliographic_fingerprint(candidate: dict) -> str:
    """sha256 over the *descriptive* identity, excluding expression details."""
    payload = "|".join([
        normalise_title(candidate.get("title")),
        normalise_creator(candidate.get("creator")),
        date_bucket(candidate.get("date")),
    ])
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def title_creator_date_similarity(a: dict, b: dict) -> float:
    t = SequenceMatcher(None, normalise_title(a.get("title")),
                        normalise_title(b.get("title"))).ratio()
    c = SequenceMatcher(None, normalise_creator(a.get("creator")),
                        normalise_creator(b.get("creator"))).ratio()
    da = date_bucket(a.get("date"))
    db = date_bucket(b.get("date"))
    date_score = 1.0 if da == db else (0.5 if "unknown" in (da, db) else 0.0)
    return round(0.55 * t + 0.25 * c + 0.20 * date_score, 4)


# --------------------------------------------------------------------------- #
# decisions
# --------------------------------------------------------------------------- #
@dataclass
class DedupOutcome:
    layer: str
    outcome: str
    matched_candidate_id: str | None = None
    matched_source_version_id: str | None = None
    fingerprint: str | None = None
    evidence: dict = field(default_factory=dict)
    reason: str = ""

    def to_dict(self) -> dict:
        return {"layer": self.layer, "outcome": self.outcome,
                "matched_candidate_id": self.matched_candidate_id,
                "matched_source_version_id": self.matched_source_version_id,
                "fingerprint": self.fingerprint,
                "evidence": self.evidence, "reason": self.reason}


@dataclass
class DedupReport:
    """All layers that were evaluated, not just the first hit.

    Keeping the whole trace is what makes "why did you call these two the same
    thing?" answerable six months later.
    """

    candidate_id: str | None
    decisions: list[DedupOutcome] = field(default_factory=list)
    final_outcome: str = OUTCOME_DISTINCT_WORK
    matched_layer: str | None = None
    merged_into: str | None = None

    def add(self, outcome: DedupOutcome) -> DedupOutcome:
        self.decisions.append(outcome)
        return outcome

    @property
    def is_duplicate(self) -> bool:
        return self.final_outcome == OUTCOME_DUPLICATE

    @property
    def is_distinct_version(self) -> bool:
        return self.final_outcome == OUTCOME_DISTINCT_VERSION

    def to_dict(self) -> dict:
        return {"candidate_id": self.candidate_id, "final_outcome": self.final_outcome,
                "matched_layer": self.matched_layer, "merged_into": self.merged_into,
                "duplicate_status": self.final_outcome,
                "decisions": [d.to_dict() for d in self.decisions]}


class DedupEngine:
    """Index of everything already known, queried layer by layer."""

    def __init__(self, existing: Iterable[dict] = (), *,
                 review_threshold: float = SIMILARITY_REVIEW_THRESHOLD,
                 match_threshold: float = SIMILARITY_MATCH_THRESHOLD,
                 max_similarity_checks: int = 200):
        self.review_threshold = review_threshold
        self.match_threshold = match_threshold
        self.max_similarity_checks = max_similarity_checks
        self.by_identifier: dict[str, str] = {}
        self.by_url: dict[str, str] = {}
        self.by_hash: dict[str, str] = {}
        self.by_fingerprint: dict[str, list[str]] = {}
        self.by_phash: dict[str, str] = {}
        self.candidates: dict[str, dict] = {}
        for candidate in existing:
            self.index(candidate)

    # ------------------------------------------------------------------ #
    def index(self, candidate: dict) -> str | None:
        cid = candidate.get("candidate_id") or candidate.get("id")
        if not cid:
            return None
        self.candidates[cid] = candidate
        pid = persistent_identifier(candidate)
        if pid:
            self.by_identifier.setdefault(pid, cid)
        for key in ("canonical_url", "landing_url", "media_url", "metadata_url"):
            value = candidate.get(key)
            if value:
                self.by_url.setdefault(canonical_url(str(value)), cid)
        digest = candidate.get("sha256") or candidate.get("content_hash")
        if digest:
            self.by_hash[str(digest)] = cid
        self.by_fingerprint.setdefault(bibliographic_fingerprint(candidate), []).append(cid)
        ph = candidate.get("perceptual_hash")
        if ph:
            self.by_phash.setdefault(str(ph), cid)
        return cid

    # ------------------------------------------------------------------ #
    def evaluate(self, candidate: dict) -> DedupReport:
        report = DedupReport(candidate.get("candidate_id") or candidate.get("id"))
        cid = report.candidate_id
        fingerprint = bibliographic_fingerprint(candidate)
        report.fingerprint = fingerprint

        # 1. persistent identifier -------------------------------------------------
        pid = persistent_identifier(candidate)
        if pid and pid in self.by_identifier and self.by_identifier[pid] != cid:
            other = self.candidates[self.by_identifier[pid]]
            outcome = OUTCOME_DUPLICATE if _same_expression(candidate, other) else OUTCOME_DISTINCT_VERSION
            report.add(DedupOutcome(LAYER_IDENTIFIER, outcome, matched_candidate_id=other.get("candidate_id"),
                                    matched_source_version_id=other.get("source_version_id"),
                                    fingerprint=fingerprint,
                                    evidence={"identifier": pid,
                                              "other_identifier": persistent_identifier(other),
                                              "this_expression": expression_key(candidate),
                                              "other_expression": expression_key(other)},
                                    reason=_identity_reason(pid, outcome, self.candidates[self.by_identifier[pid]])))
            if outcome == OUTCOME_DUPLICATE:
                return _finalise(report, LAYER_IDENTIFIER, other.get("candidate_id"))
        else:
            report.add(DedupOutcome(LAYER_IDENTIFIER, OUTCOME_DISTINCT_WORK, fingerprint=fingerprint,
                                    evidence={"identifier": pid},
                                    reason="no persistent identifier match"
                                    if pid else "provider returned no persistent identifier"))

        # 2. canonical URL ---------------------------------------------------------
        urls = [candidate.get(key) for key in ("canonical_url", "landing_url", "media_url", "metadata_url")]
        hit = None
        for url in filter(None, urls):
            key = canonical_url(str(url))
            owner = self.by_url.get(key)
            if owner and owner != cid:
                hit = (key, owner)
                break
        if hit:
            other = self.candidates[hit[1]]
            outcome = OUTCOME_DUPLICATE if _same_expression(candidate, other) else OUTCOME_DISTINCT_VERSION
            report.add(DedupOutcome(LAYER_CANONICAL_URL, outcome, matched_candidate_id=other.get("candidate_id"),
                                    matched_source_version_id=other.get("source_version_id"),
                                    fingerprint=fingerprint,
                                    evidence={"canonical_url": hit[0],
                                              "other_expression": expression_key(other)},
                                    reason=f"same canonical URL as candidate {hit[1]}: {outcome}"))
            if outcome == OUTCOME_DUPLICATE:
                return _finalise(report, LAYER_CANONICAL_URL, other.get("candidate_id"))
        else:
            report.add(DedupOutcome(LAYER_CANONICAL_URL, OUTCOME_DISTINCT_WORK, fingerprint=fingerprint,
                                    evidence={"checked_urls": [u for u in urls if u]},
                                    reason="no canonical URL match"))

        # 3. SHA-256 ---------------------------------------------------------------
        digest = candidate.get("sha256") or candidate.get("content_hash")
        if digest:
            owner = self.by_hash.get(str(digest))
            if owner and owner != cid:
                other = self.candidates[owner]
                report.add(DedupOutcome(LAYER_CONTENT_HASH, OUTCOME_DUPLICATE,
                                        matched_candidate_id=other.get("candidate_id"),
                                        matched_source_version_id=other.get("source_version_id"),
                                        fingerprint=fingerprint,
                                        evidence={"sha256": str(digest)},
                                        reason="identical bytes: same file, must not be stored twice (gate A5)"))
                return _finalise(report, LAYER_CONTENT_HASH, owner)
            report.add(DedupOutcome(LAYER_CONTENT_HASH, OUTCOME_DISTINCT_WORK, fingerprint=fingerprint,
                                    evidence={"sha256": str(digest)}, reason="no content-hash match"))
        else:
            report.add(DedupOutcome(LAYER_CONTENT_HASH, OUTCOME_DISTINCT_WORK, fingerprint=fingerprint,
                                    evidence={}, reason="no bytes available (metadata-only candidate)"))

        # 4. bibliographic fingerprint — grouping, never blind merging --------------
        siblings = [o for o in self.by_fingerprint.get(fingerprint, []) if o != cid]
        if siblings:
            same_expr = [o for o in siblings
                         if _same_expression(candidate, self.candidates[o])]
            if same_expr:
                other = self.candidates[same_expr[0]]
                report.add(DedupOutcome(LAYER_BIBLIOGRAPHIC_FINGERPRINT, OUTCOME_DUPLICATE,
                                        matched_candidate_id=other.get("candidate_id"),
                                        fingerprint=fingerprint,
                                        evidence={"expression": expression_key(candidate),
                                                  "siblings": same_expr},
                                        reason="same descriptive identity AND same expression"))
                return _finalise(report, LAYER_BIBLIOGRAPHIC_FINGERPRINT, same_expr[0])
            report.add(DedupOutcome(LAYER_BIBLIOGRAPHIC_FINGERPRINT, OUTCOME_DISTINCT_VERSION,
                                    matched_candidate_id=siblings[0],
                                    fingerprint=fingerprint,
                                    evidence={"siblings": siblings,
                                              "this_expression": expression_key(candidate),
                                              "other_expressions": [expression_key(self.candidates[o])
                                                                    for o in siblings]},
                                    reason=("same work, different expression: kept as a separate "
                                            "SourceVersion of one Source — merging would erase the "
                                            "edition distinction (gate A5)")))
        else:
            report.add(DedupOutcome(LAYER_BIBLIOGRAPHIC_FINGERPRINT, OUTCOME_DISTINCT_WORK,
                                    fingerprint=fingerprint, reason="no bibliographic match"))

        # 5. perceptual hash -------------------------------------------------------
        ph = candidate.get("perceptual_hash")
        if ph:
            exact = self.by_phash.get(str(ph))
            if exact and exact != cid:
                other = self.candidates[exact]
                outcome = (OUTCOME_DUPLICATE if _same_expression(candidate, other)
                           else OUTCOME_DISTINCT_VERSION)
                report.add(DedupOutcome(LAYER_PERCEPTUAL_HASH, outcome,
                                        matched_candidate_id=other.get("candidate_id"),
                                        fingerprint=fingerprint,
                                        evidence={"phash": ph},
                                        reason="identical image dHash"))
                if outcome == OUTCOME_DUPLICATE:
                    return _finalise(report, LAYER_PERCEPTUAL_HASH, exact)
            else:
                near = self._nearest_phash(str(ph))
                if near:
                    report.add(DedupOutcome(LAYER_PERCEPTUAL_HASH, OUTCOME_REVIEW,
                                            matched_candidate_id=near[0], fingerprint=fingerprint,
                                            evidence={"phash": ph, "other_phash": near[1],
                                                      "hamming": near[2]},
                                            reason="near-duplicate image (different crop/scan): needs review"))
                else:
                    report.add(DedupOutcome(LAYER_PERCEPTUAL_HASH, OUTCOME_DISTINCT_WORK,
                                           fingerprint=fingerprint, evidence={"phash": ph},
                                           reason="no perceptual match"))
        else:
            report.add(DedupOutcome(LAYER_PERCEPTUAL_HASH, OUTCOME_DISTINCT_WORK,
                                    fingerprint=fingerprint,
                                    reason="layer not available: no image bytes decoded"))

        # 6. fuzzy title/creator/date ---------------------------------------------
        best = None
        for other_id, other in list(self.candidates.items())[: self.max_similarity_checks]:
            if other_id == cid:
                continue
            score = title_creator_date_similarity(candidate, other)
            if best is None or score > best[1]:
                best = (other_id, score, other)
        if best and best[1] >= self.review_threshold:
            outcome = OUTCOME_REVIEW
            report.add(DedupOutcome(LAYER_TITLE_CREATOR_DATE_SIMILARITY, outcome,
                                    matched_candidate_id=best[0], fingerprint=fingerprint,
                                    evidence={"similarity": best[1],
                                              "other_title": best[2].get("title"),
                                              "other_creator": best[2].get("creator"),
                                              "other_date": best[2].get("date")},
                                    reason=("fuzzy bibliographic similarity "
                                            f"{best[1]:.3f} — flagged for review, never auto-merged")))
        else:
            report.add(DedupOutcome(LAYER_TITLE_CREATOR_DATE_SIMILARITY, OUTCOME_DISTINCT_WORK,
                                    fingerprint=fingerprint,
                                    evidence={"best_similarity": best[1] if best else None},
                                    reason="no fuzzy match above threshold"))
        return _finalise(report, None, None)

    def _nearest_phash(self, phash: str, max_distance: int = 5):
        best = None
        for other_phash, owner in self.by_phash.items():
            dist = hamming(phash, other_phash)
            if dist is None:
                continue
            if dist <= max_distance and (best is None or dist < best[2]):
                best = (owner, other_phash, dist)
        return best


def _same_expression(a: dict, b: dict) -> bool:
    """Two records describe the same *expression* only if edition/format agree and,
    when both carry a content hash, the bytes agree."""
    ea, eb = expression_key(a), expression_key(b)
    ha, hb = a.get("sha256") or a.get("content_hash"), b.get("sha256") or b.get("content_hash")
    if ha and hb:
        return ha == hb and ea == eb
    return ea == eb


def _identity_reason(pid: str, outcome: str, other: dict) -> str:
    if outcome == OUTCOME_DUPLICATE:
        return f"same persistent identifier {pid} and same expression as another candidate"
    return (f"same persistent identifier {pid} but different expression "
            f"({expression_key(other)}) — recorded as a distinct version of the same work")


def _finalise(report: DedupReport, layer: str | None, merged_into: str | None) -> DedupReport:
    """Resolve the report.

    If a *certain* layer already produced a duplicate, that verdict is final and
    short-circuited in :meth:`DedupEngine.evaluate`. Otherwise the answer comes
    from the highest-priority layer that found anything at all: certainty order,
    not severity order. A fuzzy title hit must not escalate a resolved
    bibliographic-fingerprint verdict into ``REVIEW`` — that would turn "we know
    this is a second edition" into "we have no idea".
    """
    if layer in IDENTITY_CERTAIN and report.decisions and \
            report.decisions[-1].outcome == OUTCOME_DUPLICATE:
        report.final_outcome = OUTCOME_DUPLICATE
        report.matched_layer = layer
        report.merged_into = merged_into
        return report
    for candidate_layer in LAYER_ORDER:
        for decision in report.decisions:
            if decision.layer == candidate_layer and decision.outcome != OUTCOME_DISTINCT_WORK:
                report.final_outcome = decision.outcome
                report.matched_layer = decision.layer
                report.merged_into = decision.matched_candidate_id \
                    if decision.outcome == OUTCOME_DUPLICATE else None
                return report
    report.final_outcome = OUTCOME_DISTINCT_WORK
    report.matched_layer = None
    report.merged_into = None
    return report


def candidate_duplicate_status(report: DedupReport) -> str:
    """The normalised ``duplicate status`` field of a candidate (docs/24 §6)."""
    return report.final_outcome
