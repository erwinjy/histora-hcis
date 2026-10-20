"""RSS / Atom protocol mixin (docs/24 §3 priority 7).

Feeds are how an institution announces *new* material — new digitised collections,
new open-data releases, new catalogue records. That makes them the natural
transport for the source-watch hook (docs/24 §13), not for the main corpus search.

Parsed with ``xml.etree``: no feed-parser dependency is installed on this host,
and adding one is not worth it for a format this narrow. Unknown extensions are
kept in ``raw`` rather than dropped, because a provider's own namespaced field is
often where the rights statement lives.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Any

from hcis.core.enums_ext import ConnectorProtocol

ATOM_NS = "http://www.w3.org/2005/Atom"


def strip_ns(tag: str) -> str:
    return re.sub(r"^\{.*\}", "", tag)


class RssMixin:
    """Read RSS 2.0 and Atom feeds as candidate announcements."""

    RSS_RETRIEVAL_METHOD = "RSS_ATOM_FEED"

    async def fetch_feed(self, url: str | None = None) -> list[dict[str, Any]]:
        target = url or (self.definition.endpoints.get("feed") if self.definition else None)
        if not target:
            raise KeyError(f"provider {self.provider_id} declares no RSS/Atom endpoint")
        outcome = await self.request(target, kind="rss_feed",
                                    headers={"Accept": "application/rss+xml, application/atom+xml, "
                                                       "application/xml, text/xml"})
        response = outcome.response
        if response is None or response.status_code >= 400:
            raise ValueError(f"FEED_HTTP_{response.status_code if response else 'NONE'}:{target}")
        document = ET.fromstring(response.text)
        return self.parse_feed(document)

    @staticmethod
    def parse_feed(document: ET.Element) -> list[dict[str, Any]]:
        entries: list[dict[str, Any]] = []
        for element in document.iter():
            tag = strip_ns(element.tag)
            if tag not in ("item", "entry"):
                continue
            fields: dict[str, Any] = {}
            for child in element:
                key = strip_ns(child.tag)
                text = (child.text or "").strip()
                if not text and child.get("href"):
                    text = child.get("href")
                if not text:
                    continue
                if key in fields:
                    existing = fields[key]
                    fields[key] = (existing if isinstance(existing, list) else [existing]) + [text]
                else:
                    fields[key] = text
            entries.append(fields)
        return entries

    def candidate_from_feed(self, entry: dict[str, Any], *, endpoint: str | None = None,
                           relevance: float | None = None) -> dict:
        from hcis.acquisition.protocols.rest_json import normalize_candidate

        link = entry.get("link")
        if isinstance(link, list):
            link = link[0]
        raw = {
            "title": entry.get("title") or entry.get("summary"),
            "description": entry.get("description") or entry.get("summary") or entry.get("content"),
            "creator": entry.get("author") or entry.get("creator"),
            "date": entry.get("pubDate") or entry.get("published") or entry.get("updated")
            or entry.get("dc:date"),
            "subjects": entry.get("category") or entry.get("categories"),
            "identifier": entry.get("guid") or entry.get("id") or link,
            "landing_url": link,
            "metadata_url": entry.get("id") or link,
            "rights": entry.get("rights") or entry.get("dc:rights") or entry.get("license"),
            "format": "text/html",
        }
        return normalize_candidate(
            raw, provider_id=self.provider_id,
            institution=getattr(self.definition, "institution", None),
            retrieval_method=self.RSS_RETRIEVAL_METHOD,
            protocol=ConnectorProtocol.RSS, endpoint=endpoint,
            external_id=raw["identifier"], relevance=relevance,
            connector_version=self.CONNECTOR_VERSION)
