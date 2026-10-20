"""Rights & access gate (docs/24 §9, gate A2/A3/A8).

One job: turn whatever the institution actually returned into a
:class:`~hcis.acquisition.contracts.RightsDecision` that a downloader can be
held to. The rules are asymmetric on purpose.

* ``download_allowed`` is granted only on an **affirmative** permission signal —
  public-domain or open-license metadata, or a documented API/IIIF/OAI media
  grant. Absence of a prohibition is not a permission: a page that says nothing
  about rights is ``RIGHTS_UNKNOWN`` and gets ``download_allowed=False``.
* Anything smelling of access control (login, subscription, paywall, CAPTCHA,
  token restriction, robots prohibition, automation/TDM prohibition) is a hard
  block. HCIS records the candidate as metadata + link and never tries the door
  another way.
* ``analysis_allowed`` is tracked separately from ``download_allowed`` because
  the two are frequently different: "viewable in the reader" is not
  "redistributable", and private/LOCAL_ONLY material is analyable locally while
  never leaving the machine.
* ``policy_source`` is always a concrete string pointing at where the decision
  came from, so an audit can answer "why did you download this?" (docs/24 §16).
"""
from __future__ import annotations

import re
from dataclasses import asdict, replace
from datetime import datetime, timezone
from typing import Any, Iterable

from hcis.core.enums import AcquisitionMode, PrivacyClass
from hcis.core.enums_ext import RightsStatus

from .contracts import RightsDecision

# --------------------------------------------------------------------------- #
# vocabulary
# --------------------------------------------------------------------------- #
# Rights statements that affirmatively grant reuse.
OPEN_LICENSE_PATTERNS = {
    "CC0": "CC0-1.0",
    "CC0-1.0": "CC0-1.0",
    "Creative0": "CC0-1.0",
    "PDM": "PDM-1.0",
    "CC-PDM": "PDM-1.0",
    "CC BY": "CC-BY-4.0",
    "CC-BY-4.0": "CC-BY-4.0",
    "CC BY-SA 4.0": "CC-BY-SA-4.0",
    "CC-BY-SA-4.0": "CC-BY-SA-4.0",
    "CC BY-NC": None,            # NC is not a download grant for batch retrieval
    "GNU FDL": "GFDL-1.3",
    "GPL": None,
    "Public Domain Mark": "PD",
    "PD": "PD",
    "Public Domain": "PD",
    "Domaine public": "PD",
    "Gemeinfrei": "PD",
    "Publiek domein": "PD",
}

PUBLIC_DOMAIN_STATEMENTS = (
    "publicdomain", "public domain", "pubdomain", "domaine public",
    "no known copyright", "noc-us", "noc-kr", "noC-US", "noC-KR",
    "pd", "cc0", "pdm", "pdl", "open access",
)

RESTRICTIVE_STATEMENTS = (
    "rights reserved", "all rights reserved", "in copyright", "restricted",
    "copyright protected", "in-c", "inc", "copyrighte", "réservé",
    "sous licence", "usage soumis",
)

# Access-control markers: any of these makes the object DISCOVERY_ONLY/BLOCKED.
ACCESS_CONTROL_PATTERNS = {
    RightsStatus.LOGIN_REQUIRED: (
        "login required", "log in required", "connexion requise", "registration required",
        "sign in to", "authentication required", "requires login", "after login", "login",
        "登录", "登錄", "需注册", "se connecter"),
    RightsStatus.SUBSCRIPTION_REQUIRED: (
        "subscription required", "institutional subscription", "subscriber access",
        "abonné", "订阅", "訂閱", "accessible sur abonnement"),
    RightsStatus.PAYWALL: ("paywall", "pay wall", "purchase required", "buy this",
                           "article purchase", "付费", "收費", "收费"),
    RightsStatus.CAPTCHA: ("captcha", "recaptcha", "human verification", "are you a robot",
                           "just a moment", "cf-chl", "challenge-platform",
                           "vérification de sécurité"),
    RightsStatus.AUTOMATION_PROHIBITED: (
        "automation prohibited", "no scraping", "scraping", "prohibited from retrieving",
        "text and data mining", "text/data mining", "tdm prohibited", "robots.txt disallow",
        "disallowed by robots", "crawl delay", "noindex,nofollow",
        "automated access", "automated retrieval", "screen scraping", "禁止抓取", "不得批量"),
    RightsStatus.RESTRICTED: (
        "rights reserved", "all rights reserved", "in copyright", "restricted use",
        "view only", "on-site only", "reading room only", "consultation sur place",
        "pas de reproduction", "no reproduction", "personal use only",
        "non commercial", "noncommercial", "nc-nd", "nd-nc"),
}

RIGHTS_KEYS = (
    "rights", "rights_statement", "rightsStatement", "edm_rights", "dc_rights",
    "dc.rights", "license", "licence", "licenses", "access_condition",
    "accessCondition", "accessConditions", "usage_terms", "usageTerms",
    "copyright_statement", "rightsSummary", "terms_of_use", "termsOfUse",
    "use_and_reproduction", "reproduction_rights", "status", "access",
    "rights_type", "copyrightStatus", "oai_rights", "open_access",
)

# Container keys that hold per-object rights in real provider payloads.
NESTED_RIGHTS_KEYS = (
    "accessConditions", "licenses", "webResources", "rights", "aggregations",
    "objects", "edm_isShownBy", "edm_isNextInSequence", "results", "document",
    "item", "record", "resource", "edm", "dc",
)

# Europeana / RightsCore / DPLA / Wikimedia statement URIs → status.
RIGHTS_URI_MAP = {
    "http://creativecommons.org/publicdomain/zero/1.0/": (RightsStatus.PUBLIC_DOMAIN, "CC0-1.0", False),
    "http://creativecommons.org/publicdomain/mark/1.0/": (RightsStatus.PUBLIC_DOMAIN, "PDM-1.0", False),
    "http://creativecommons.org/ns#CC0": (RightsStatus.PUBLIC_DOMAIN, "CC0-1.0", False),
    "http://rightsstatements.org/vocab/PublicDomainMark/1.0/": (RightsStatus.PUBLIC_DOMAIN, "PD", False),
    "http://rightsstatements.org/vocab/NoC-US/1.0/": (RightsStatus.PUBLIC_DOMAIN, "NoC-US", False),
    "http://rightsstatements.org/vocab/NoC-OKLR/1.0/": (RightsStatus.PUBLIC_DOMAIN, "NoC-OKLR", False),
    "http://rightsstatements.org/vocab/NKC/1.0/": (RightsStatus.PUBLIC_DOMAIN, "NKC", False),
    "http://rightsstatements.org/vocab/InC/1.0/": (RightsStatus.RESTRICTED, "InC", True),
    "http://rightsstatements.org/vocab/InC-OW-EU/1.0/": (RightsStatus.RESTRICTED, "InC-OW-EU", True),
    "http://rightsstatements.org/vocab/CNE/1.0/": (RightsStatus.RIGHTS_UNKNOWN, None, True),
    "http://rightsstatements.org/vocab/UND/1.0/": (RightsStatus.RIGHTS_UNKNOWN, None, True),
    "http://rightsstatements.org/vocab/RGD/1.0/": (RightsStatus.RESTRICTED, "RGD", True),
}

_CC_LICENSE_RE = re.compile(
    r"creativecommons\.org/licenses/(?P<kind>by(?:-nc)?(?:-nd)?(?:-sa)?|zero)/(?P<ver>[0-9.]+)",
    re.IGNORECASE)
_ARK_RE = re.compile(r"ark:/\d{5}/\S+", re.IGNORECASE)

STATUS_VALUES = {s.value for s in RightsStatus}


class RightsRefusalError(PermissionError):
    """Raised by ``download()`` when the RightsDecision does not permit it.

    Carries the decision itself so the caller can persist exactly why.
    """

    def __init__(self, message: str, decision: RightsDecision | None = None,
                 detail: dict | None = None):
        super().__init__(message)
        self.decision = decision
        self.detail = detail or {}

    def to_dict(self) -> dict:
        return {"error": "RIGHTS_REFUSAL", "reason": str(self),
                "decision": decision_to_dict(self.decision) if self.decision else None,
                **self.detail}


# --------------------------------------------------------------------------- #
# helpers
# --------------------------------------------------------------------------- #
RIGHTS_KEY_WORDS = ("right", "licen", "usage", "access", "terms", "copyright", "permission",
                    "reutilis", "droits", "condition")

_MAX_SIGNAL_DEPTH = 9


def _looks_like_rights_key(key: str) -> bool:
    lowered = str(key).lower()
    return lowered in {k.lower() for k in RIGHTS_KEYS} or any(
        word in lowered for word in RIGHTS_KEY_WORDS)


def _walk(node: Any, *, rights_context: bool, depth: int, out: list[str]) -> None:
    """Collect rights statements from a provider payload.

    Only strings that sit under a rights-shaped key — or that themselves read like
    a rights statement — are collected, so a provider's ``description`` field can
    never be mistaken for a licence by this function alone.
    """
    if depth > _MAX_SIGNAL_DEPTH or node is None:
        return
    if isinstance(node, str):
        text = node.strip()
        if not text:
            return
        if rights_context or _looks_like_rights_statement(text):
            out.append(text)
        return
    if isinstance(node, bool) or isinstance(node, (int, float)):
        return
    if isinstance(node, dict):
        for key, value in node.items():
            _walk(value, rights_context=rights_context or _looks_like_rights_key(key),
                  depth=depth + 1, out=out)
        return
    if isinstance(node, (list, tuple, set)):
        for item in node:
            _walk(item, rights_context=rights_context, depth=depth + 1, out=out)


_RIGHTS_STATEMENT_HINTS = ("rights", "licen", "copyright", "public domain", "domaine public",
                          "cc-by", "cc0", "creative commons", "pd", "©", "©",
                          "robots", "captcha", "login", "subscription", "paywall",
                          "rightsstatements.org", "creativecommons.org", "open access")


def _looks_like_rights_statement(text: str) -> bool:
    lowered = text.lower()
    if lowered.startswith(("http://", "https://")) and any(
            hint in lowered for hint in ("rightsstatements.org", "creativecommons.org",
                                        "publicdomain", "licence", "license", "copyright",
                                        "openaccess", "conditions", "terms")):
        return True
    return any(hint in lowered for hint in ("rights reserved", "public domain", "domaine public",
                                           "all rights", "no known copyright",
                                           "in copyright", "cc0", "cc by", "cc-by",
                                           "creative commons", "copyright", "usage terms",
                                           "conditions d'utilisation", "保留", "版权", "版權"))


def rights_signals(candidate: dict, raw_payload: dict | None = None) -> list[str]:
    signals: list[str] = []
    for source in (candidate, raw_payload or {}):
        if isinstance(source, dict):
            _walk(source, rights_context=False, depth=0, out=signals)
    deduped: list[str] = []
    for sig in signals:
        if sig not in deduped:
            deduped.append(sig)
    return deduped


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip().lower()


def match_cc_license(text: str) -> tuple[str | None, bool, bool]:
    """Return (license id, attribution_required, noncommercial_or_noderivs)."""
    m = _CC_LICENSE_RE.search(text)
    if not m:
        return None, False, False
    kind = m.group("kind").lower()
    version = m.group("ver")
    if kind == "zero":
        return f"CC0-{version}", False, False
    restricted = ("nc" in kind) or ("nd" in kind)
    return f"CC-{kind.upper()}-{version}".replace("BY-", "BY-"), True, restricted


def classify_signal(signal: str) -> tuple[RightsStatus | None, str | None, bool, bool, str | None]:
    """Classify one returned string.

    Returns (status, license, attribution_required, download_grant, note).
    ``download_grant`` is True only for an affirmative public-domain/open licence.
    """
    text = signal.strip()
    low = _normalise(text)

    # 1. exact statement URIs (RightsCore / Europeana / DPLA)
    for uri, (status, licence, restricted) in RIGHTS_URI_MAP.items():
        if uri.lower().rstrip("/") in low.rstrip("/"):
            return (status, licence, status is RightsStatus.PUBLIC_DOMAIN and False,
                    status is RightsStatus.PUBLIC_DOMAIN and not restricted,
                    f"rights_statement_uri:{uri}")
    if "rightsstatements.org/vocab/" in low:
        # Parse the vocabulary code out of the URI instead of treating every
        # unmapped statement as unknown: InC-EDU is a restriction, not silence.
        code_match = re.search(r"rightsstatements\.org/vocab/([A-Za-z\-]+)/1\.0", low)
        code = code_match.group(1) if code_match else ""
        if code.startswith(("NoC", "NKC", "PubDomain", "PD")):
            return (RightsStatus.PUBLIC_DOMAIN, code, False, True,
                    f"rights_statement_uri:publicdomain:{code}")
        if code in {"CNE", "UND"}:
            return RightsStatus.RIGHTS_UNKNOWN, code, False, False, f"undetermined:{code}"
        if code:
            return (RightsStatus.RESTRICTED, code, True, False,
                    f"in_copyright_variant:{code}")
        return RightsStatus.RIGHTS_UNKNOWN, None, False, False, "unmapped_rightsstatements_uri"


    # 2. access-control markers beat licence words: a CC note behind a login is
    #    still not something we may fetch.
    for status, markers in ACCESS_CONTROL_PATTERNS.items():
        for marker in markers:
            if marker.lower() in low:
                return status, None, False, False, f"access_control_marker:{marker}"

    # 3. Creative Commons (and CC0) by URI or by name
    licence, attribution, nc_nd = match_cc_license(text)
    if licence:
        if nc_nd:
            return (RightsStatus.RESTRICTED, licence, True, False,
                    "cc_noncommercial_or_noderivs:download not granted by licence")
        if licence.startswith("CC0"):
            return RightsStatus.PUBLIC_DOMAIN, licence, False, True, "cc0"
        return RightsStatus.OPEN_LICENSE, licence, True, True, "open_cc_license"

    # 4. plain public-domain wording
    for marker in PUBLIC_DOMAIN_STATEMENTS:
        if marker.lower() in low:
            return RightsStatus.PUBLIC_DOMAIN, OPEN_LICENSE_PATTERNS.get(text, "PD"), False, True, \
                f"public_domain_wording:{marker}"

    # 5. plain restrictive wording
    for marker in RESTRICTIVE_STATEMENTS:
        if marker.lower() in low:
            return RightsStatus.RESTRICTED, None, True, False, f"restrictive_wording:{marker}"

    # 6. Gallica-style "proprietary rights" free-form note: unknown, not restrictive
    if low in {"none", "n/a", "na", "unknown", "undetermined", "?", "à déterminer"}:
        return RightsStatus.RIGHTS_UNKNOWN, None, False, False, "explicit_unknown"
    if len(low) >= 3:
        return RightsStatus.RIGHTS_UNKNOWN, None, False, False, "unclassified_rights_text"
    return RightsStatus.RIGHTS_UNKNOWN, None, False, False, "no_signal"


def rank_status(status: RightsStatus) -> int:
    """Permissiveness order; the *most restrictive* signal governs the object."""
    order = {
        RightsStatus.PUBLIC_DOMAIN: 0,
        RightsStatus.OPEN_LICENSE: 1,
        RightsStatus.RIGHTS_UNKNOWN: 2,
        RightsStatus.RESTRICTED: 3,
        RightsStatus.AUTOMATION_PROHIBITED: 4,
        RightsStatus.CAPTCHA: 5,
        RightsStatus.PAYWALL: 6,
        RightsStatus.SUBSCRIPTION_REQUIRED: 7,
        RightsStatus.LOGIN_REQUIRED: 8,
    }
    return order[status]


# --------------------------------------------------------------------------- #
# the decision
# --------------------------------------------------------------------------- #
def default_policy_source(candidate: dict, provider: dict | None) -> str:
    for key in ("rights_policy_url", "policy_source", "policy_url", "terms_url"):
        value = (provider or {}).get(key) or candidate.get(key)
        if value:
            return str(value)
    for sig in rights_signals(candidate):
        if sig.lower().startswith(("http://", "https://")):
            return sig
    landing = candidate.get("landing_url") or candidate.get("id")
    return f"provider_returned_metadata:{landing or 'no_policy_url'}"


def classify_rights(candidate: dict, *, provider: dict | None = None,
                    raw_payload: dict | None = None,
                    robots_allowed: bool | None = None,
                    media_explicitly_offered: bool | None = None,
                    checked_at: datetime | None = None) -> RightsDecision:
    """Derive the decision from returned metadata only."""
    provider = provider or {}
    signals = rights_signals(candidate, raw_payload)
    policy_source = default_policy_source(candidate, provider)
    checked = checked_at or datetime.now(timezone.utc)

    if robots_allowed is False:
        return RightsDecision(
            rights_status=RightsStatus.AUTOMATION_PROHIBITED.value,
            license=None, download_allowed=False, analysis_allowed=None,
            redistribution_allowed=False, attribution_required=None,
            policy_source=policy_source,
            reason=(f"robots.txt disallows this path for '{provider.get('connector', 'HCIS')}'; "
                    "docs/24 §2 forbids bypassing robots policy"))

    classified = [classify_signal(s) for s in signals if s]
    if not classified:
        return RightsDecision(
            rights_status=RightsStatus.RIGHTS_UNKNOWN.value, license=None,
            download_allowed=False, analysis_allowed=None, redistribution_allowed=None,
            attribution_required=None, policy_source=policy_source,
            reason=("NO_RIGHTS_METADATA:returned record carries no rights/license/access "
                    "statement; default is discovery + metadata only (docs/24 §9)"))

    # most restrictive wins
    worst = max(classified, key=lambda c: rank_status(c[0]))
    status, licence, attribution, download_grant, note = worst
    notes = [c[4] for c in classified]

    # licence/attribution aggregation: an explicit grant governs *unclassifiable
    # prose* — never an access control. A public-domain note sitting next to
    # "accessible after login" is still behind a door we must not open (gate A3).
    permissive = [c for c in classified if c[3]]
    if permissive and status is RightsStatus.RIGHTS_UNKNOWN:
        best = min(permissive, key=lambda c: rank_status(c[0]))
        status, licence, attribution, download_grant, note = best
        notes.append("explicit_grant_over_unclassified_text")

    has_media = bool(candidate.get("media_url"))
    if media_explicitly_offered is None:
        media_explicitly_offered = bool(candidate.get("retrieval_method_media_offered", True))

    download_allowed = bool(
        download_grant
        and status in (RightsStatus.PUBLIC_DOMAIN, RightsStatus.OPEN_LICENSE)
        and has_media and media_explicitly_offered)

    analysis_allowed: bool | None
    if status in (RightsStatus.PUBLIC_DOMAIN, RightsStatus.OPEN_LICENSE):
        analysis_allowed = True
    elif status in (RightsStatus.RESTRICTED, RightsStatus.LOGIN_REQUIRED,
                    RightsStatus.SUBSCRIPTION_REQUIRED, RightsStatus.PAYWALL):
        # "view only" still permits analysis of material the user lawfully holds.
        analysis_allowed = True if status != RightsStatus.RESTRICTED else None
    elif status is RightsStatus.AUTOMATION_PROHIBITED:
        analysis_allowed = None
    else:
        analysis_allowed = None

    redistribution_allowed: bool | None
    if status is RightsStatus.PUBLIC_DOMAIN:
        redistribution_allowed = True
    elif status is RightsStatus.OPEN_LICENSE:
        redistribution_allowed = licence is not None and "CC-BY" in (licence or "")
    elif rank_status(status) >= rank_status(RightsStatus.RESTRICTED):
        redistribution_allowed = False
    else:
        redistribution_allowed = None

    if attribution is None:
        attribution_required = None
    else:
        attribution_required = bool(attribution) or bool(licence and "BY" in licence)

    if status is RightsStatus.RIGHTS_UNKNOWN:
        download_allowed = False   # A2, stated twice on purpose: it is the invariant.

    reason = _build_reason(status, download_allowed, note, signals, has_media,
                           media_explicitly_offered, checked)
    return RightsDecision(
        rights_status=status.value,
        license=licence,
        download_allowed=download_allowed,
        analysis_allowed=analysis_allowed,
        redistribution_allowed=redistribution_allowed,
        attribution_required=attribution_required,
        policy_source=policy_source,
        reason=reason,
    )


def _build_reason(status: RightsStatus, download_allowed: bool, note: str,
                  signals: list[str], has_media: bool, media_offered: bool,
                  checked: datetime) -> str:
    evidence = " | ".join(signals[:3]) if signals else "no returned rights text"
    base = (f"status={status.value} basis={note} returned_rights='{evidence}'"
            f" policy_checked_at={checked.isoformat()}")
    if download_allowed:
        return f"DOWNLOAD_ALLOWED: affirmative permission in returned metadata. {base}"
    if not has_media:
        return f"NO_MEDIA_URL: metadata + link only. {base}"
    if not media_offered:
        return f"MEDIA_NOT_OFFERED_BY_PROVIDER: {base}"
    if status is RightsStatus.RIGHTS_UNKNOWN:
        return f"RIGHTS_UNKNOWN:download forbidden without an explicit grant (gate A2). {base}"
    if rank_status(status) >= rank_status(RightsStatus.RESTRICTED):
        return f"ACCESS_CONTROLLED:never auto-download; stored as discovery only (gate A3). {base}"
    return f"DOWNLOAD_NOT_GRANTED: {base}"


def decision_to_dict(decision: RightsDecision | None) -> dict:
    if decision is None:
        return {}
    payload = asdict(decision)
    return payload


def dict_to_decision(payload: dict | None) -> RightsDecision | None:
    if not payload:
        return None
    fields = {f for f in RightsDecision.__dataclass_fields__}
    clean = {k: v for k, v in payload.items() if k in fields}
    clean.setdefault("rights_status", RightsStatus.RIGHTS_UNKNOWN.value)
    clean.setdefault("license", None)
    clean.setdefault("download_allowed", False)
    clean.setdefault("analysis_allowed", None)
    clean.setdefault("redistribution_allowed", None)
    clean.setdefault("attribution_required", None)
    clean.setdefault("policy_source", None)
    clean.setdefault("reason", "MISSING_REASON")
    return RightsDecision(**clean)


# --------------------------------------------------------------------------- #
# mode selection
# --------------------------------------------------------------------------- #
_AUTH_STATUSES = {RightsStatus.LOGIN_REQUIRED, RightsStatus.SUBSCRIPTION_REQUIRED,
                  RightsStatus.PAYWALL, RightsStatus.CAPTCHA}


def decision_to_mode(decision: RightsDecision, *, provider_default_mode: str | None = None,
                     has_metadata: bool = True, privacy_class: str | None = None) -> AcquisitionMode:
    """Map a rights decision onto the locked ``AcquisitionMode`` enum.

    A provider whose default is DISCOVERY_ONLY (sinica_ihp) never gets promoted to
    AUTO_DOWNLOAD by a permissive rights string — the institution's own conduct
    rule outranks the licence (docs/25 §6).
    """
    status = RightsStatus(decision.rights_status)
    if status in _AUTH_STATUSES:
        return AcquisitionMode.BLOCKED_AUTH
    if status in (RightsStatus.RESTRICTED, RightsStatus.AUTOMATION_PROHIBITED):
        return AcquisitionMode.BLOCKED_RIGHTS
    if provider_default_mode == AcquisitionMode.DISCOVERY_ONLY.value:
        return AcquisitionMode.DISCOVERY_ONLY
    if decision.download_allowed:
        return AcquisitionMode.AUTO_DOWNLOAD
    if status is RightsStatus.RIGHTS_UNKNOWN:
        return AcquisitionMode.DISCOVERY_ONLY
    return AcquisitionMode.METADATA_AND_LINK


def assert_download_permitted(decision: RightsDecision | None, *, candidate: dict | None = None,
                              provider: dict | None = None) -> None:
    """The one gate every download path must pass through."""
    if decision is None:
        raise RightsRefusalError(
            "NO_RIGHTS_DECISION:gate A2 — download requires an evaluated RightsDecision first",
            decision, {"candidate_id": (candidate or {}).get("candidate_id")})
    if not decision.download_allowed:
        raise RightsRefusalError(
            f"DOWNLOAD_FORBIDDEN:rights_status={decision.rights_status} — {decision.reason}",
            decision, {"policy_source": decision.policy_source,
                       "candidate_id": (candidate or {}).get("candidate_id"),
                       "media_url": (candidate or {}).get("media_url")})
    if rank_status(RightsStatus(decision.rights_status)) >= rank_status(RightsStatus.RESTRICTED):
        raise RightsRefusalError(
            f"ACCESS_CONTROL_MUST_NOT_BE_BYPASSED:{decision.rights_status}", decision,
            {"hint": "HCIS never works around login, paywall, CAPTCHA, robots or rate limits"})


def is_private(privacy_class: str | None) -> bool:
    return privacy_class in (PrivacyClass.LOCAL_ONLY.value, PrivacyClass.LOCAL_ONLY)


def annotate_private_analysis(decision: RightsDecision, privacy_class: str | None) -> RightsDecision:
    """Private material stays analysable locally but is never redistributable.

    The original policy source is kept and the local rule is appended to it: a
    later reader must be able to see both what the institution said and what the
    user's own privacy class added.
    """
    if not is_private(privacy_class):
        return decision
    source = decision.policy_source or "provider_metadata"
    return replace(decision,
                   redistribution_allowed=False,
                   analysis_allowed=True,
                   policy_source=f"{source} + USER_LOCAL_ONLY_POLICY",
                   reason=(f"LOCAL_ONLY:analysed locally, never sent out or redistributed. "
                           f"{decision.reason}"))



def summarise(decision: RightsDecision) -> dict:
    """Compact form for API responses / audit rows."""
    return {
        "rights_status": decision.rights_status,
        "license": decision.license,
        "download_allowed": decision.download_allowed,
        "analysis_allowed": decision.analysis_allowed,
        "redistribution_allowed": decision.redistribution_allowed,
        "attribution_required": decision.attribution_required,
        "policy_source": decision.policy_source,
        "reason": decision.reason,
    }


def iter_known_statuses() -> Iterable[str]:
    return sorted(STATUS_VALUES)
