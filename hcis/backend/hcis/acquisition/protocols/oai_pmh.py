"""OAI-PMH protocol mixin (docs/24 §3 priority 3).

Harvesting metadata — not media — is what OAI-PMH is for, and HCIS uses it that
way: a `GetRecord`/`ListRecords` Dublin Core response gives title, creator, date,
language, identifier and, when the repository states it, ``dc.rights``. The
resumption-token loop is *bounded*: an unbounded harvest loop is how a metadata
request turns into the bulk crawl the provider did not agree to.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from typing import Any

from hcis.core.enums_ext import ConnectorProtocol

OAI_NS = "http://www.openarchives.org/OAI/2.0/"
DC_NS = "http://purl.org/dc/elements/1.1/"
OWL_NS = "http://www.w3.org/2001/XMLSchema-instance"

_NS = {"oai": OAI_NS, "dc": DC_NS, "xsi": OWL_NS}
MAX_RESUMPTION_PAGES_DEFAULT = 5


class OaiPmhError(RuntimeError):
    pass


class OaiPmhMixin:
    """Metadata harvesting over OAI-PMH, with a hard page ceiling.

    Class-level budget instead of an ``__init__`` hook: connectors compose several
    mixins, and a mixin that swallows a constructor argument silently breaks the
    whole chain.
    """

    OAI_RETRIEVAL_METHOD = "OAI_PMH_METADATA_HARVEST"
    oai_page_budget = MAX_RESUMPTION_PAGES_DEFAULT

    # ------------------------------------------------------------------ #
    @staticmethod
    def _clean_tag(tag: str) -> str:
        return re.sub(r"^\{.*\}", "", tag)

    @classmethod
    def parse_document(cls, text: str) -> ET.Element:
        root = ET.fromstring(text)
        error = root.find("oai:error", _NS)
        if error is not None:
            code = error.get("code") or root.findtext("oai:error/oai:errorCode", "", _NS)
            message = (error.text or "").strip()
            if code == "noRecordsMatch":
                return root
            raise OaiPmhError(f"OAI_ERROR:{code}:{message}")
        return root

    @classmethod
    def _header(cls, record: ET.Element) -> dict[str, Any]:
        header = record.find("oai:header", _NS)
        if header is None:
            return {}
        return {
            "identifier": (header.findtext("oai:identifier", "", _NS) or "").strip(),
            "datestamp": (header.findtext("oai:datestamp", "", _NS) or "").strip(),
            "set_specs": [s.text.strip() for s in header.findall("oai:setSpec", _NS) if s.text],
            "status": header.get("status"),
        }


    @classmethod
    def _dc_metadata(cls, record: ET.Element) -> dict[str, Any]:
        """Dublin Core with repeated elements preserved as lists."""
        metadata: dict[str, Any] = {}
        payload = record.find("oai:metadata", _NS)
        if payload is None:
            return metadata
        for element in payload.iter():
            tag = cls._clean_tag(element.tag)
            if tag in ("rdf", "Description", "about"):
                continue
            text = (element.text or "").strip()
            if not text:
                continue
            attributes = {}
            language = element.get("{http://www.w3.org/XML/1998/namespace}lang")
            if language:
                attributes["lang"] = language
            value = {"text": text, **attributes} if attributes else text
            if tag in metadata:
                existing = metadata[tag]
                metadata[tag] = (existing if isinstance(existing, list) else [existing]) + [value]
            else:
                metadata[tag] = value
        return metadata

    @classmethod
    def records_from_document(cls, document: ET.Element) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for record in document.iter():
            if cls._clean_tag(record.tag) != "record":
                continue
            header = cls._header(record)
            metadata = cls._dc_metadata(record)
            if not header and not metadata:
                continue
            out.append({"header": header, "metadata": metadata})
        return out

    @classmethod
    def resumption_token(cls, document: ET.Element) -> str | None:
        for element in document.iter():
            if cls._clean_tag(element.tag) == "resumptionToken":
                text = (element.text or "").strip()
                if text:
                    return text
        return None

    def build_url(self, *, verb: str = "ListRecords", set_: str | None = None,
                  metadata_prefix: str = "oai_dc", identifier: str | None = None,
                  from_: str | None = None, until: str | None = None,
                  resumption_token_value: str | None = None,
                  query: str | None = None) -> tuple[str, dict[str, str]]:
        base = self.definition.endpoints.get("oai_pmh") if self.definition else None
        if not base:
            raise KeyError(f"provider {self.provider_id} declares no oai_pmh endpoint")
        params: dict[str, str] = {"verb": verb, "metadataPrefix": metadata_prefix}
        if resumption_token_value:
            params = {"verb": verb, "resumptionToken": resumption_token_value}
        if set_:
            params["set"] = set_
        if identifier:
            params["identifier"] = identifier
        if from_:
            params["from"] = from_
        if until:
            params["until"] = until
        if query:
            params["query"] = query
        return base, params

    async def identify(self) -> dict:
        url, params = self.build_url(verb="Identify")
        params = {"verb": "Identify"}
        outcome = await self.request(url, params=params, kind="oai_identify")
        response = outcome.response
        if response is None or response.status_code >= 400:
            raise OaiPmhError(f"OAI_IDENTIFY_FAILED:{response.status_code if response else None}")
        document = self.parse_document(response.text)
        info: dict[str, Any] = {}
        for element in document.iter():
            tag = self._clean_tag(element.tag)
            if tag in ("repositoryName", "baseURL", "adminEmail", "earliestDatestamp",
                       "deletedRecord", "granularity", "description"):
                info[tag] = (element.text or "").strip() or info.get(tag)
        info["endpoint"] = url
        return info

    async def list_records(self, *, query: str | None = None, set_: str | None = None,
                          metadata_prefix: str = "oai_dc",
                          max_pages: int | None = None, from_: str | None = None,
                          until: str | None = None) -> list[dict[str, Any]]:
        """Bounded harvest. Returns raw ``{header, metadata}`` records."""
        budget = max_pages or self.oai_page_budget
        url, params = self.build_url(verb="ListRecords", set_=set_,
                                     metadata_prefix=metadata_prefix, from_=from_, until=until,
                                     query=query)
        collected: list[dict[str, Any]] = []
        page = 0
        token: str | None = None
        while page < budget:
            outcome = await self.request(url, params=params, kind="oai_list_records")
            response = outcome.response
            if response is None or response.status_code >= 400:
                break
            document = self.parse_document(response.text)
            collected.extend(self.records_from_document(document))
            token = self.resumption_token(document)
            page += 1
            if not token:
                break
            url_target, params = self.build_url(verb="ListRecords", resumption_token_value=token)
            url = url_target
        if token and page >= budget:
            self.note(f"OAI_RESUMPTION_TRUNCATED_AT_PAGE_{budget}: the provider offered more "
                      "records; the harvest stopped at the page budget instead of continuing "
                      "until the resumption token ran out")
        return collected

    async def get_record(self, identifier: str, *, metadata_prefix: str = "oai_dc") -> dict[str, Any] | None:
        url, params = self.build_url(verb="GetRecord", identifier=identifier,
                                     metadata_prefix=metadata_prefix)
        outcome = await self.request(url, params=params, kind="oai_get_record")
        response = outcome.response
        if response is None or response.status_code >= 400:
            return None
        document = self.parse_document(response.text)
        records = self.records_from_document(document)
        return records[0] if records else None

    # ------------------------------------------------------------------ #
    def candidate_from_oai(self, record: dict[str, Any], *, endpoint: str | None = None,
                          relevance: float | None = None) -> dict:
        from hcis.acquisition.protocols.rest_json import normalize_candidate

        metadata = record.get("metadata") or {}
        header = record.get("header") or {}

        def texts(key: str) -> list[str]:
            value = metadata.get(key)
            if value is None:
                return []
            items = value if isinstance(value, list) else [value]
            out = []
            for item in items:
                out.append(item["text"] if isinstance(item, dict) else str(item))
            return out

        identifier = header.get("identifier") or (texts("identifier") or [None])[0]
        ark = next((t for t in texts("identifier") if "ark:" in t), None) or identifier
        raw = {
            "title": texts("title"),
            "creator": texts("creator"),
            "date": texts("date"),
            "description": texts("description"),
            "subjects": texts("subject"),
            "language": texts("language"),
            "identifier": identifier,
            "persistent_identifier": ark,
            "rights": texts("rights"),
            "license": texts("rights"),
            "format": texts("format"),
            "landing_url": (texts("identifier") or [None])[0],
            "metadata_url": endpoint,
            "publisher": texts("publisher"),
            "type": texts("type"),
            "institutional_collection": (texts("isPartOf") or [None])[0],
        }
        return normalize_candidate(
            raw, provider_id=self.provider_id,
            institution=getattr(self.definition, "institution", None),
            retrieval_method=self.OAI_RETRIEVAL_METHOD,
            protocol=ConnectorProtocol.OAI_PMH, endpoint=endpoint,
            external_id=header.get("identifier") or identifier, relevance=relevance,
            connector_version=self.CONNECTOR_VERSION)
