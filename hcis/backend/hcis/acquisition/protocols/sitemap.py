"""Sitemap protocol mixin (docs/24 §3 priority 8).

A sitemap is a *list of documents an institution offers*, which is legitimate
discovery — and the classic starting point for the site crawl that docs/24 §3
forbids. So this mixin is deliberately small and deliberately bounded:

* the URL set is capped (``max_urls``), never "everything";
* every candidate URL is robots-checked before it is requested, and each URL is
  only kept as a *pointer* unless rights metadata says otherwise;
* a sitemap that yields more URLs than the ceiling is reported as truncated, so
  an operator sees the scope decision instead of wondering why coverage is thin.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Any

from hcis.acquisition.http_policy import RobotsDisallowedError, canonical_url, redact_url
from hcis.core.enums_ext import ConnectorProtocol
from hcis.acquisition.rights import classify_rights


def strip_ns(tag: str) -> str:
    return re.sub(r"^\{.*\}", "", tag)


SITEMAP_URL_CEILING = 200


class SitemapMixin:
    """Enumerate offered documents from a sitemap, within a hard ceiling."""

    SITEMAP_RETRIEVAL_METHOD = "SITEMAP_DISCOVERY"
    sitemap_url_ceiling = SITEMAP_URL_CEILING

    async def fetch_sitemap(self, url: str | None = None, *, max_urls: int | None = None) -> dict[str, Any]:
        target = url or (self.definition.endpoints.get("sitemap") if self.definition else None)
        if not target:
            raise KeyError(f"provider {self.provider_id} declares no sitemap endpoint")
        ceiling = min(max_urls or self.sitemap_url_ceiling, self.sitemap_url_ceiling)
        outcome = await self.request(target, kind="sitemap",
                                    headers={"Accept": "application/xml, text/xml"})
        response = outcome.response
        if response is None or response.status_code >= 400:
            raise ValueError(f"SITEMAP_HTTP_{response.status_code if response else 'NONE'}")
        document = ET.fromstring(response.text)
        entries = self.parse(document)
        truncated = len(entries) > ceiling
        return {"entries": entries[:ceiling], "total_in_sitemap": len(entries),
                "ceiling": ceiling, "truncated": truncated,
                "endpoint": redact_url(target)}

    @staticmethod
    def parse(document: ET.Element) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        tags = {strip_ns(element.tag) for element in document.iter()}
        is_index = "sitemap" in tags and "url" not in tags
        for element in document.iter():
            tag = strip_ns(element.tag)
            if tag not in ("url", "sitemap"):
                continue
            record: dict[str, Any] = {}
            for child in element:
                key = strip_ns(child.tag)
                text = (child.text or "").strip()
                if text:
                    record[key] = text
            if record.get("loc"):
                record["kind"] = "index" if is_index else "url"
                out.append(record)
        return out

    async def candidates_from_sitemap(self, *, url: str | None = None,
                                     max_urls: int = 25, robots_check: bool = True) -> list[dict]:
        """Turn sitemap entries into discovery-only candidates.

        A sitemap tells us a document exists; it does not tell us we may fetch it.
        So the candidate arrives with no ``media_url`` grant and gets classified by
        the ordinary rights gate — which will say RIGHTS_UNKNOWN, and RIGHTS_UNKNOWN
        means metadata and link only.
        """
        from hcis.acquisition.protocols.rest_json import normalize_candidate

        payload = await self.fetch_sitemap(url, max_urls=max_urls)
        client = await self._ensure_client()
        candidates: list[dict] = []
        for entry in payload["entries"]:
            loc = entry.get("loc") or ""
            if robots_check:
                try:
                    verdict = await self.robots.assert_allowed(client, loc)
                except RobotsDisallowedError:
                    candidates.append(self._rejected_candidate(loc, reason="ROBOTS_DISALLOWED",
                                                              entry=entry))
                    continue
            else:
                verdict = None
            raw = {
                "title": _title_from_url(loc),
                "landing_url": loc,
                "canonical_url": canonical_url(loc),
                "metadata_url": loc,
                "identifier": loc,
                "lastmod": entry.get("lastmod"),
                "changefreq": entry.get("changefreq"),
                "priority": entry.get("priority"),
                "source_kind": "SITEMAP_ENTRY",
            }
            candidate = normalize_candidate(
                raw, provider_id=self.provider_id,
                institution=getattr(self.definition, "institution", None),
                retrieval_method=self.SITEMAP_RETRIEVAL_METHOD,
                protocol=ConnectorProtocol.SITEMAP, endpoint=loc, external_id=loc,
                connector_version=self.CONNECTOR_VERSION)
            if verdict is not None:
                candidate["_robots_allowed"] = verdict.allowed
                candidate["_robots_verdict"] = verdict.to_dict()
            # A2: a candidate is never stored without a rights decision, even when
            # the only thing we know is that a sitemap told us the URL exists.
            decision = classify_rights(candidate,
                                       provider=(self.definition.to_dict()
                                                 if self.definition else None),
                                       robots_allowed=candidate.get("_robots_allowed"))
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
                                                 if self.definition else None)).value
            candidates.append(candidate)
        if payload["truncated"]:
            self.note(f"SITEMAP_TRUNCATED_AT_{payload['ceiling']}_OF_"
                      f"{payload['total_in_sitemap']}: the sitemap offered more documents than "
                      "HCIS's per-run ceiling; the rest were not enumerated")
        return candidates

    def _rejected_candidate(self, loc: str, *, reason: str, entry: dict) -> dict:
        from hcis.acquisition.protocols.rest_json import normalize_candidate

        candidate = normalize_candidate(
            {"title": _title_from_url(loc), "landing_url": loc, "identifier": loc,
             "source_kind": "SITEMAP_ENTRY_REJECTED"},
            provider_id=self.provider_id,
            institution=getattr(self.definition, "institution", None),
            retrieval_method=self.SITEMAP_RETRIEVAL_METHOD,
            protocol=ConnectorProtocol.SITEMAP, endpoint=loc, external_id=loc,
            connector_version=self.CONNECTOR_VERSION)
        candidate["_robots_allowed"] = False
        decision = classify_rights(candidate, provider=(self.definition.to_dict()
                                                       if self.definition else None),
                                  robots_allowed=False)
        candidate["rights_decision"] = {"rights_status": decision.rights_status,
                                        "download_allowed": decision.download_allowed,
                                        "reason": f"{reason}: {decision.reason}"}
        candidate["acquisition_mode"] = "DISCOVERY_ONLY"
        return candidate


def _title_from_url(url: str) -> str:
    tail = re.split(r"[?#]", url.rstrip("/"))[-1]
    tail = tail.split("/")[-1] or url
    return re.sub(r"\.[A-Za-z0-9]{1,5}$", "", tail).replace("_", " ").strip() or url
