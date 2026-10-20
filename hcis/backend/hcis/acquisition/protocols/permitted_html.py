"""Permitted-HTML discovery mixin (docs/24 §3 priority 9 — last resort).

This is the weakest protocol in the stack and it is written to stay weak:

* exactly one document per run by default (``HttpPolicy.max_pages_per_discovery_run``);
* ``crawl_all=True`` is refused, headless browsing is refused;
* only ``<title>``, ``<meta>`` (Dublin Core / og: / citation_), ``<link rel>``, and
  explicitly visible rights sentences are read — no JS execution, no form submission,
  no login, no CAPTCHA;
* a landing page that answers with an interstitial ("Vérification de sécurité",
  "Just a moment…", a login form) is classified as an access control, and HCIS stops
  there rather than trying a second door.

The value of this mixin is *pointers*: for a provider like Academia Sinica IHP whose
systems each have their own access rules (docs/25 §6), the honest output is a
catalogue reference plus a persistent ID and a landing URL — DISCOVERY_ONLY.
"""
from __future__ import annotations

import html
import re
from typing import Any

from hcis.acquisition.http_policy import CrawlScopeError, RobotsDisallowedError, canonical_url
from hcis.core.enums_ext import ComponentHealth, ConnectorProtocol, RightsStatus
from hcis.acquisition.rights import classify_rights

_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
_META_RE = re.compile(r"<meta\b([^>]*)>", re.IGNORECASE)
_LINK_RE = re.compile(r"<link\b([^>]*)>", re.IGNORECASE)
_A_RE = re.compile(r"<a\b([^>]*?)>(.*?)(?:</a>|\Z)", re.IGNORECASE | re.DOTALL)
_ATTR_RE = re.compile(r"([A-Za-z0-9_:.-]+)\s*=\s*(\"([^\"]*)\"|'([^']*)'|([^\s\"'>]+))")
_SCRIPT_RE = re.compile(r"<(script|style|noscript)\b.*?</\1>", re.IGNORECASE | re.DOTALL)
_INTERSTITIAL_RE = re.compile(r"(vérification de sécurité|just a moment|are you a human|"
                              r"captcha|recaptcha|cf-chl|challenge-platform|Enable JavaScript)",
                              re.IGNORECASE)
_LOGIN_HINT_RE = re.compile(r"(?:<form[^>]*(?:action|name)=\"[^\"]*(?:login|signin|auth)|"
                            r"nom=\"(?:login|user|pwd)|登录|connexion requise)", re.IGNORECASE)
_RIGHTS_SENTENCE_RE = re.compile(
    r"([^.]{0,160}(?:copyright|rights reserved|public domain|domaine public|"
    r"allgemeines gemeinfrei|pd\b|cc-by|cc0|creative commons|reproduction|"
    r"usage conditions|conditions d'utilisation|版權|版权|所有權保留|保留所有权利)[^.]{0,160})",
    re.IGNORECASE)


def _attrs(raw: str) -> dict[str, str]:
    out: dict[str, str] = {}
    for match in _ATTR_RE.finditer(raw):
        key = match.group(1).lower()
        value = match.group(3) or match.group(4) or match.group(5) or ""
        out.setdefault(key, html.unescape(value).strip())
    return out


class PermittedHtmlMixin:
    """Single-document, robots-checked, metadata-only HTML discovery."""

    HTML_RETRIEVAL_METHOD = "PERMITTED_HTML_DISCOVERY"

    async def read_page(self, url: str, *, crawl_all: bool = False, headless: bool = False,
                       max_pages: int = 1) -> dict[str, Any]:
        self.policy.check_scope(crawl_all=crawl_all, headless=headless, max_pages=max_pages)
        if crawl_all or headless:
            # unreachable in practice (check_scope raises first); kept so the
            # invariant is stated in code where a reviewer can see it.
            raise CrawlScopeError("UNREACHABLE_SCOPE_REQUEST")
        client = await self._ensure_client()
        try:
            verdict = await self.robots.assert_allowed(client, url)
        except RobotsDisallowedError as exc:
            return {"url": url, "allowed": False, "reason": "ROBOTS_DISALLOWED",
                    "detail": exc.detail}
        outcome = await self.request(url, kind="permitted_html", check_robots=False,
                                    headers={"Accept": "text/html"})
        response = outcome.response
        if response is None:
            return {"url": url, "allowed": False, "reason": "NO_RESPONSE"}
        body = response.text or ""
        stripped = _SCRIPT_RE.sub(" ", body)
        return {
            "url": url,
            "allowed": True,
            "status": response.status_code,
            "content_type": response.headers.get("content-type"),
            "title": _decode(_TITLE_RE.search(stripped).group(1)) if _TITLE_RE.search(stripped) else None,
            "meta": self.extract_meta(stripped),
            "links": self.extract_links(stripped),
            "anchors": self.extract_anchors(stripped, base=url),
            "rights_sentences": [s.strip() for s in _RIGHTS_SENTENCE_RE.findall(stripped)][:6],
            "interstitial": bool(_INTERSTITIAL_RE.search(body)),
            "login_hint": bool(_LOGIN_HINT_RE.search(body)),
            "bytes": len(response.content),
            "robots": verdict.to_dict(),
        }

    @staticmethod
    def extract_meta(html_text: str) -> dict[str, Any]:
        """Dublin Core, og:, citation_* and ``rel`` declarations."""
        meta: dict[str, Any] = {}
        for match in _META_RE.finditer(html_text):
            attrs = _attrs(match.group(1))
            key = (attrs.get("name") or attrs.get("property") or attrs.get("itemprop")
                   or attrs.get("http-equiv"))
            value = attrs.get("content")
            if not key or not value:
                continue
            lowered = key.lower()
            if lowered.startswith(("dc.", "dcterms.", "og:", "citation_", "prism.",
                                   "eprints.", "dds.", "rights", "license", "copyright")):
                bucket = "rights" if lowered.startswith(("rights", "license", "copyright")) else lowered
                existing = meta.get(bucket)
                if existing is None:
                    meta[bucket] = value
                elif isinstance(existing, list):
                    existing.append(value)
                else:
                    meta[bucket] = [existing, value]
        return meta

    @staticmethod
    def extract_links(html_text: str) -> list[dict[str, str]]:
        """``<link rel=… href=…>`` — IIIF manifests, DC metadata, canonical, alternate."""
        out: list[dict[str, str]] = []
        for match in _LINK_RE.finditer(html_text):
            attrs = _attrs(match.group(1))
            if attrs.get("href"):
                out.append({"rel": attrs.get("rel", "").lower(), "type": attrs.get("type", ""),
                            "href": attrs["href"], "title": attrs.get("title", "")})
        return out

    @staticmethod
    def extract_anchors(html_text: str, *, base: str) -> list[dict[str, str]]:
        out: list[dict[str, str]] = []
        for match in _A_RE.finditer(html_text[:200000]):
            attrs = _attrs(match.group(1))
            href = attrs.get("href")
            if not href or href.startswith(("#", "javascript:", "mailto:")):
                continue
            text = _decode(re.sub(r"<[^>]+>", "", match.group(2)))[:200]
            out.append({"href": href, "text": text, "title": attrs.get("title", "")})
            if len(out) >= 120:
                break
        return out

    # ------------------------------------------------------------------ #
    async def discover(self, url: str, *, relevance: float | None = None) -> dict:
        """Build one candidate from one permitted page."""
        from hcis.acquisition.protocols.rest_json import normalize_candidate

        page = await self.read_page(url)
        meta = page.get("meta") or {}
        links = page.get("links") or []
        rights_strings = list(meta.get("rights") or []) if isinstance(meta.get("rights"), list) \
            else [meta.get("rights")] if meta.get("rights") else []
        rights_strings = [r for r in rights_strings if r] + list(page.get("rights_sentences") or [])
        manifest = next((l["href"] for l in links if "manifest" in (l.get("rel") or "")
                        or "iiif" in (l.get("href") or "")), None)
        canonical = next((l["href"] for l in links if (l.get("rel") or "") == "canonical"), None)
        identifier = (meta.get("citation_doi") or meta.get("dc.identifier")
                      or meta.get("eprints.id_number") or canonical_url(page["url"]))
        raw = {
            "title": page.get("title") or meta.get("og:title") or meta.get("citation_title"),
            "creator": meta.get("citation_author") or meta.get("dc.creator")
            or meta.get("dc:creator"),
            "date": meta.get("citation_date") or meta.get("dc.date") or meta.get("dcterms.created"),
            "description": meta.get("dc.description") or meta.get("og:description"),
            "subjects": meta.get("dc.subject") if isinstance(meta.get("dc.subject"), list)
            else [meta.get("dc.subject")] if meta.get("dc.subject") else [],
            "language": meta.get("dc.language") or meta.get("dcterms.language"),
            "identifier": identifier,
            "persistent_identifier": _ark_or_doi(identifier) or _ark_or_doi(page["url"]),
            "landing_url": page["url"],
            "canonical_url": canonical or canonical_url(page["url"]),
            "metadata_url": manifest or page["url"],
            "manifest_url": manifest,
            "rights": rights_strings or None,
            "format": "text/html",
            "page_status": page.get("status"),
            "interstitial": page.get("interstitial"),
            "login_hint": page.get("login_hint"),
            "robots": page.get("robots"),
            "anchor_count": len(page.get("anchors") or []),
        }
        if not page.get("allowed"):
            raw["access_condition"] = page.get("reason", "ROBOTS_DISALLOWED")
        candidate = normalize_candidate(
            raw, provider_id=self.provider_id,
            institution=getattr(self.definition, "institution", None),
            retrieval_method=self.HTML_RETRIEVAL_METHOD,
            protocol=ConnectorProtocol.PERMITTED_HTML, endpoint=page["url"],
            external_id=identifier, relevance=relevance,
            connector_version=self.CONNECTOR_VERSION)
        candidate["_robots_allowed"] = bool(page.get("allowed"))
        decision = classify_rights(
            candidate, provider=(self.definition.to_dict() if self.definition else None),
            raw_payload=raw, robots_allowed=candidate["_robots_allowed"])
        if page.get("interstitial"):
            candidate["access_condition"] = "PROVIDER_HUMAN_VERIFICATION_INTERSTITIAL"
            candidate["_robots_allowed"] = candidate["_robots_allowed"]
            decision = classify_rights(
                {**candidate, "rights": ["CAPTCHA / human verification interstitial"]},
                provider=(self.definition.to_dict() if self.definition else None),
                robots_allowed=True)
        candidate["rights_decision"] = {"rights_status": decision.rights_status,
                                        "license": decision.license,
                                        "download_allowed": decision.download_allowed,
                                        "analysis_allowed": decision.analysis_allowed,
                                        "redistribution_allowed": decision.redistribution_allowed,
                                        "attribution_required": decision.attribution_required,
                                        "policy_source": decision.policy_source,
                                        "reason": decision.reason}
        from hcis.acquisition.rights import decision_to_mode
        candidate["acquisition_mode"] = decision_to_mode(
            decision, provider_default_mode=(self.definition.default_acquisition_mode.value
                                             if self.definition else None),
            privacy_class=candidate.get("privacy_class")).value
        candidate["_html_page"] = {k: page.get(k) for k in
                                  ("status", "content_type", "bytes", "title")}
        return candidate


def _decode(text: str) -> str:
    cleaned = html.unescape(re.sub(r"\s+", " ", text or "")).strip()
    return cleaned or ""


def _ark_or_doi(value: str | None) -> str | None:
    if not value:
        return None
    match = re.search(r"ark:\s*/?\S+", value, re.IGNORECASE)
    if match:
        return match.group(0).replace(" ", "")
    match = re.search(r"\b10\.\d{4,5}/\S+", value)
    return match.group(0) if match else None
