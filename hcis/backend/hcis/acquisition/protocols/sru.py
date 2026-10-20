"""SRU/SRW protocol mixin (docs/24 §3 priority 4).

Library catalogues speak SRU. The wire format is XML with a namespace that moves
between versions (1.1 uses ``http://www.loc.gov/z39.50/0212/sru``; 2.0 uses
``.../sru/2.0``), so parsing ignores namespaces rather than hard-coding one.

Query syntax is provider-specific enough that the mixin takes a ``query_builder``
callback instead of guessing: Gallica wants ``dc.title all "…"`` while other
endpoints want ``dc.title exact "…"`` or CQL. Getting this wrong is not a crash —
it is silently zero results, which is the worst possible failure for a research
tool, so ``numberOfRecords`` is always reported alongside the parsed records.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Any, Callable

from hcis.core.enums_ext import ConnectorProtocol

SRU_NS_11 = "http://www.loc.gov/zing/srw/"
SRU_NS_20 = "http://www.loc.gov/sru/2.0"
DC_NS = "http://purl.org/dc/elements/1.1/"
MARCSRC_NS = "http://www.loc.gov/MARC21/slim"


class SruError(RuntimeError):
    pass


def strip_ns(tag: str) -> str:
    return re.sub(r"^\{.*\}", "", tag)


def findall_local(root: ET.Element, name: str) -> list[ET.Element]:
    return [element for element in root.iter() if strip_ns(element.tag) == name]


def first_local(root: ET.Element, name: str) -> ET.Element | None:
    for element in root.iter():
        if strip_ns(element.tag) == name:
            return element
    return None


def default_query_builder(term: str, index: str = "dc.title", relation: str = "all",
                         schema: str = "dc") -> str:
    """Escape quotes so a stray ``"`` cannot alter the query structure."""
    safe = str(term).replace('"', "'").strip()
    return f'{index} {relation} "{safe}"'


class SruMixin:
    """Search-and-retrieve over SRU 1.1/2.0."""

    SRU_RETRIEVAL_METHOD = "SRU_CATALOG_SEARCH"

    def sru_url(self, *, query: str, record_schema: str = "dc",
               maximum_records: int = 20, start_record: int = 1,
               version: str = "1.1") -> tuple[str, dict[str, str]]:
        base = self.definition.endpoints.get("sru") if self.definition else None
        if not base:
            raise KeyError(f"provider {self.provider_id} declares no sru endpoint")
        params = {
            "version": version,
            "operation": "searchRetrieve",
            "query": query,
            "recordSchema": record_schema,
            "maximumRecords": str(max(1, min(int(maximum_records), 100))),
            "startRecord": str(max(1, int(start_record))),
        }
        return base, params

    async def search_sru(self, term: str, *, index: str = "dc.title", relation: str = "all",
                        record_schema: str = "dc", maximum_records: int = 20,
                        start_record: int = 1,
                        query_builder: Callable[[str], str] | None = None) -> dict[str, Any]:
        query = (query_builder or (lambda t: default_query_builder(t, index, relation)))(term)
        url, params = self.sru_url(query=query, record_schema=record_schema,
                                  maximum_records=maximum_records, start_record=start_record)
        outcome = await self.request(url, params=params, kind="sru_search",
                                    headers={"Accept": "application/xml, text/xml"})
        response = outcome.response
        if response is None:
            raise SruError("SRU_NO_RESPONSE")
        diagnostics = {"http_status": response.status_code, "endpoint": url, "query": query}
        if response.status_code >= 400:
            raise SruError(f"SRU_HTTP_{response.status_code}")
        body = response.text.lstrip()
        content_type = (response.headers.get("content-type") or "").lower()
        if "html" in content_type or not body.startswith("<"):
            # An HTML document where SRU XML was promised is an access control (a
            # security-check interstitial), not an empty result set. Detect it by the
            # declared media type as well as by shape, because an interstitial page
            # can still happen to parse as XML.
            raise SruError(
                f"SRU_NOT_XML:provider answered content-type '{content_type}' instead of "
                "SRU XML (human-verification interstitial or error page)")
        document = ET.fromstring(body)
        root_tag = strip_ns(document.tag)
        if root_tag != "searchRetrieveResponse":
            raise SruError(f"SRU_UNEXPECTED_ROOT:{root_tag}")
        records = self.parse_records(document)
        return {"records": records,
                "numberOfRecords": self.number_of_records(document),
                "diagnostics": diagnostics,
                "next_start_record": self._next_start(document, start_record, len(records))}

    @staticmethod
    def number_of_records(document: ET.Element) -> int | None:
        element = first_local(document, "numberOfRecords")
        if element is None or not (element.text or "").strip():
            return None
        try:
            return int(element.text.strip())
        except ValueError:
            return None

    @staticmethod
    def _next_start(document: ET.Element, start: int, count: int) -> int | None:
        if count == 0:
            return None
        total = SruMixin.number_of_records(document)
        if total is not None and start + count > total:
            return None
        return start + count

    @staticmethod
    def parse_records(document: ET.Element) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for record in findall_local(document, "record"):
            data = first_local(record, "recordData")
            payload: dict[str, Any] = {}
            if data is not None:
                for child in data.iter():
                    tag = strip_ns(child.tag)
                    text = (child.text or "").strip()
                    if not text or tag in ("recordData", "oai_dc", "DC", "marc:record"):
                        continue
                    if tag in payload:
                        existing = payload[tag]
                        payload[tag] = (existing if isinstance(existing, list) else [existing]) + [text]
                    else:
                        payload[tag] = text
                identifier = None
                for child in data.iter():
                    for key, value in child.attrib.items():
                        if key.endswith("about") or strip_ns(key) == "about":
                            identifier = value
                            break
                    if identifier:
                        break
                if identifier:
                    payload.setdefault("about", identifier)
            header = first_local(record, "recordHeader")
            if header is not None:
                for child in header:
                    text = (child.text or "").strip()
                    if text:
                        payload.setdefault(strip_ns(child.tag), text)
            out.append(payload)
        return out

    def candidate_from_sru(self, record: dict[str, Any], *, relevance: float | None = None,
                          endpoint: str | None = None) -> dict:
        from hcis.acquisition.protocols.rest_json import normalize_candidate

        def texts(key: str) -> list[str]:
            value = record.get(key)
            if value is None:
                return []
            return value if isinstance(value, list) else [str(value)]

        identifier = (texts("identifier") or texts("id") or texts("about") or [None])[0]
        ark_source = " ".join(filter(None, texts("identifier") + texts("about")
                                    + texts("handle")))
        raw = {
            "title": texts("title"),
            "creator": texts("creator") or texts("author"),
            "date": texts("date"),
            "description": texts("description") or texts("abstract"),
            "subjects": texts("subject") or texts("keywords"),
            "language": texts("language"),
            "identifier": identifier,
            "persistent_identifier": (re.search(r"ark:\s*/?\S+", ark_source).group(0).replace(" ", "")
                                      if re.search(r"ark:\s*/?\S+", ark_source) else identifier),
            "rights": texts("rights") or texts("accessRestrictions"),
            "license": texts("rights"),
            "format": texts("format"),
            "publisher": texts("publisher"),
            "type": texts("type"),
            "landing_url": texts("about") or identifier,
            "metadata_url": endpoint,
        }
        return normalize_candidate(
            raw, provider_id=self.provider_id,
            institution=getattr(self.definition, "institution", None),
            retrieval_method=self.SRU_RETRIEVAL_METHOD,
            protocol=ConnectorProtocol.SRU, endpoint=endpoint,
            external_id=identifier, relevance=relevance,
            connector_version=self.CONNECTOR_VERSION)
