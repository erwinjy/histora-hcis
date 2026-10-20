"""The six registered official connectors (docs/25, integration/SOURCE_ACQUISITION_CONNECTORS.md).

Every class here satisfies the frozen ``SourceAcquisitionConnector`` protocol in
``hcis.acquisition.contracts`` — ``provider_info``, ``health_check``, ``search``,
``get_item``, ``get_rights``, ``download`` — and every one of them speaks through a
protocol mixin rather than hand-rolled fetching, so the rights gate, robots
respect, pacing and provenance are identical across institutions.

Two failure modes are treated as first-class results rather than as exceptions to
be swallowed:

* :class:`ProviderBlockedError` — the institution refused us (HTTP 403, TLS
  failure, CAPTCHA interstitial, missing credentials). The caller records
  ``JobStatus.BLOCKED_EXTERNAL`` with the measured status code. The connector stays
  implemented; the block is reported.
* an empty result set is always accompanied by the number the provider itself
  reported (``numberOfRecords`` / ``totalResults``) so "we found nothing" can be
  told apart from "we did not look".

``sinica_ihp`` is registered DISCOVERY_ONLY and cannot be promoted by any rights
string: it yields institutional pointers and authority IDs, never downloads.
"""
from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from typing import Any, Iterable

import httpx

from hcis.acquisition.contracts import RightsDecision
from hcis.acquisition.http_policy import RobotsDisallowedError, redact_url
from hcis.acquisition.protocols.iiif import IiifMixin
from hcis.acquisition.protocols.oai_pmh import OaiPmhMixin
from hcis.acquisition.protocols.permitted_html import PermittedHtmlMixin
from hcis.acquisition.protocols.rest_json import RestJsonConnectorBase, normalize_candidate
from hcis.acquisition.protocols.sparql import SparqlError, SparqlMixin, rdf_literal
from hcis.acquisition.protocols.sru import SruError, SruMixin
from hcis.acquisition.rights import classify_rights, decision_to_dict
from hcis.core.enums import AcquisitionMode
from hcis.core.enums_ext import ComponentHealth, ConnectorProtocol, JobStatus, RightsStatus
from hcis.core.versions import build_versions

from .registry import ENV_EUROPEANA_WSKEY, ENV_NPM_API_KEY, ENV_SI_API_KEY, get_provider


class ProviderBlockedError(RuntimeError):
    """The provider refused or was unreachable. Carries the measurement."""

    def __init__(self, provider_id: str, *, http_status: int | None, reason: str,
                 endpoint: str | None = None, detail: dict | None = None):
        super().__init__(f"BLOCKED_EXTERNAL:{provider_id}:HTTP_{http_status}:{reason}")
        self.provider_id = provider_id
        self.http_status = http_status
        self.reason = reason
        self.endpoint = endpoint
        self.detail = detail or {}

    def to_dict(self) -> dict:
        return {"error": "BLOCKED_EXTERNAL", "provider_id": self.provider_id,
                "http_status": self.http_status, "reason": self.reason,
                "endpoint": redact_url(self.endpoint or ""),
                "job_status": JobStatus.BLOCKED_EXTERNAL.value,
                "component_health": ComponentHealth.BLOCKED_EXTERNAL.value,
                "measured_at": datetime.now(timezone.utc).isoformat(),
                "detail": self.detail}


def _terms_of(query: dict) -> list[str]:
    terms = query.get("terms") or query.get("expanded_terms") or []
    if isinstance(terms, str):
        terms = [terms]
    if not terms:
        single = query.get("q") or query.get("query") or query.get("original_query")
        terms = [single] if single else []
    return [str(t).strip() for t in terms if str(t).strip()]


def _limit_of(query: dict, default: int = 10, ceiling: int = 50) -> int:
    try:
        return max(1, min(int(query.get("limit") or default), ceiling))
    except (TypeError, ValueError):
        return default


# --------------------------------------------------------------------------- #
# 1. Library of Congress
# --------------------------------------------------------------------------- #
class LibraryOfCongressConnector(RestJsonConnectorBase, IiifMixin):
    """LoC JSON search + item API; media only where the item's own rights allow."""

    PROVIDER_ID = "loc_us"
    PROTOCOL = ConnectorProtocol.REST_JSON
    RETRIEVAL_METHOD = "LOC_JSON_API"
    CONNECTOR_VERSION = "1.0"

    def __init__(self, definition=None, **kwargs: Any):
        super().__init__(definition or get_provider("loc_us"), **kwargs)

    async def search(self, query: dict) -> list[dict]:
        terms = _terms_of(query) or [query.get("q", "")]
        url = self.endpoint("search")
        params: dict[str, Any] = {"fo": "json", "c": _limit_of(query, 20, 50)}
        if query.get("collection"):
            params["collection"] = query["collection"]
        if query.get("date_filter"):
            params["dates"] = query["date_filter"]
        outcome = await self._try(url, params | {"q": " ".join(terms)},
                                 kind="loc_search")
        payload = outcome.json()
        results = payload.get("results") or []
        candidates = [self._candidate(item, endpoint=url) for item in results]
        self.last_search_meta = {
            "total_records": (payload.get("pagination") or {}).get("of")
            or payload.get("count"),
            "returned": len(candidates),
            "query": " ".join(terms),
        }
        return candidates

    async def get_item(self, external_id: str) -> dict:
        clean = str(external_id).strip("/")
        item_url = self.endpoint("item", external_id=clean)
        url = f"{item_url}?fo=json" if "{" not in item_url else item_url
        outcome = await self._try(url, None, kind="loc_item")
        payload = outcome.json()
        item = payload.get("item") or payload
        candidate = self._candidate(item, endpoint=url)
        resources = payload.get("resource_files") or item.get("resource_files") or []
        media = _first_open_resource(resources) or candidate.get("media_url")
        candidate["media_url"] = media
        candidate["resource_count"] = len(resources) if isinstance(resources, list) else None
        candidate["metadata_url"] = url
        candidate["_loc_raw_payload"] = {k: payload.get(k) for k in
                                         ("item", "rights_advert", "collections",
                                          "resource_files", "tracing_alternatives")
                                         if k in payload}
        return candidate

    def _candidate(self, item: dict, *, endpoint: str) -> dict:
        raw = dict(item)
        identifier = item.get("id") or item.get("item", {}).get("id") if isinstance(item, dict) else None
        raw.setdefault("identifier", identifier or item.get("url"))
        raw.setdefault("persistent_identifier", _link_ark_or_lccn(item))
        raw.setdefault("landing_url", item.get("url") or f"{self.endpoint('base')}/item/{identifier}/")
        raw.setdefault("metadata_url", raw.get("landing_url"))
        raw.setdefault("institutional_collection", _first_or_none(item.get("collection")))
        raw.setdefault("rights", _rights_values(item))
        raw.setdefault("license", item.get("rights_candidate"))
        raw.setdefault("access_condition", item.get("reproduction_number")
                       or item.get("access_advice"))
        raw.setdefault("subjects", item.get("subject") or item.get("location"))
        raw.setdefault("date", item.get("date") or item.get("publication_date"))
        raw.setdefault("language", item.get("language"))
        raw.setdefault("creator", _first_or_none(item.get("creator"))
                       or _first_or_none(item.get("contributor")))
        raw.setdefault("description", _first_or_none(item.get("description")))
        raw.setdefault("format", _first_or_none(item.get("format")))
        raw.setdefault("media_url", _first_open_resource(item.get("resource_files") or []))
        return normalize_candidate(
            raw, provider_id=self.provider_id,
            institution=getattr(self.definition, "institution", None),
            retrieval_method=self.RETRIEVAL_METHOD, protocol=ConnectorProtocol.REST_JSON,
            endpoint=endpoint, external_id=identifier or raw.get("url"),
            connector_version=self.CONNECTOR_VERSION)

    async def _try(self, url: str, params: dict | None, *, kind: str) -> httpx.Response:
        try:
            outcome = await self.request(url, params=params, kind=kind)
        except (RobotsDisallowedError, httpx.HTTPError) as exc:
            raise ProviderBlockedError(self.provider_id, http_status=None,
                                       reason=f"{type(exc).__name__}: {exc}", endpoint=url) from exc
        response = outcome.response
        if response is None:
            raise ProviderBlockedError(self.provider_id, http_status=None,
                                       reason="NO_RESPONSE", endpoint=url)
        if response.status_code >= 400:
            body = response.text[:300]
            raise ProviderBlockedError(
                self.provider_id, http_status=response.status_code, endpoint=url,
                reason=_block_reason(response.status_code, body),
                detail={"body_prefix": body, "content_type": response.headers.get("content-type"),
                        "attempts": outcome.attempts})
        return response

    def json_of(self, response: httpx.Response) -> Any:
        try:
            return response.json()
        except ValueError as exc:
            raise ProviderBlockedError(self.provider_id, http_status=response.status_code,
                                       reason=f"NOT_JSON:{type(exc).__name__}",
                                       endpoint=str(response.request.url)) from exc


# --------------------------------------------------------------------------- #
# 2. Smithsonian Open Access
# --------------------------------------------------------------------------- #
class SmithsonianOpenAccessConnector(RestJsonConnectorBase):
    """Smithsonian Open Access API: CC0-eligible media may download; the rest metadata."""

    PROVIDER_ID = "smithsonian_oa"
    PROTOCOL = ConnectorProtocol.REST_JSON
    RETRIEVAL_METHOD = "SMITHSONIAN_OPENACCESS_API_V1"
    CONNECTOR_VERSION = "1.0"

    def __init__(self, definition=None, *, api_key: str | None = None, **kwargs: Any):
        super().__init__(definition or get_provider("smithsonian_oa"), **kwargs)
        self.api_key = api_key or os.environ.get(ENV_SI_API_KEY) or ""

    async def search(self, query: dict) -> list[dict]:
        terms = _terms_of(query)
        if not self.api_key:
            # Measure the refusal rather than assume it: the endpoint answers 403
            # with API_KEY_INVALID when credentials are absent.
            await self._raise_blocked(self.endpoint("search"),
                                      {"q": " ".join(terms) or "Ming", "rows": 1})
        url = self.endpoint("search")
        params = {"q": " ".join(terms), "rows": _limit_of(query, 20, 50),
                  "api_key": self.api_key}
        if query.get("descriptive_topic"):
            params["descriptive_topic"] = query["descriptive_topic"]
        payload = await self._get_json(url, params)
        rows = ((payload.get("result") or {}).get("rows")) or []
        self.last_search_meta = {"total_records": (payload.get("result") or {}).get("totalCount"),
                                 "returned": len(rows), "query": params["q"]}
        return [self._candidate(row, endpoint=url) for row in rows]

    async def get_item(self, external_id: str) -> dict:
        url = self.endpoint("item", external_id=external_id)
        params = {"api_key": self.api_key} if self.api_key else None
        payload = await self._get_json(url, params)
        row = payload.get("result") or {}
        return self._candidate(row, endpoint=url)

    async def _get_json(self, url: str, params: dict | None) -> dict:
        try:
            return await self.get_json(url, params=params, kind="si_json")
        except httpx.HTTPStatusError as exc:
            raise ProviderBlockedError(self.provider_id, http_status=exc.response.status_code,
                                       endpoint=url,
                                       reason=_block_reason(exc.response.status_code,
                                                            exc.response.text[:300]),
                                       detail={"body_prefix": exc.response.text[:300]}) from exc
        except (httpx.HTTPError, ValueError) as exc:
            raise ProviderBlockedError(self.provider_id, http_status=None, endpoint=url,
                                       reason=f"{type(exc).__name__}: {exc}") from exc

    async def _raise_blocked(self, url: str, params: dict) -> None:
        try:
            outcome = await self.request(url, params=params, kind="si_probe")
            status = outcome.status_code
            body = (outcome.response.text[:300] if outcome.response is not None else "")
        except (RobotsDisallowedError, httpx.HTTPError) as exc:
            raise ProviderBlockedError(self.provider_id, http_status=None, endpoint=url,
                                       reason=f"{type(exc).__name__}: {exc}") from exc
        raise ProviderBlockedError(
            self.provider_id, http_status=status, endpoint=url,
            reason=_block_reason(status or 0, body),
            detail={"body_prefix": body, "auth_type": self.definition.auth_type,
                    "credential_present": False})

    def _candidate(self, row: dict, *, endpoint: str) -> dict:
        descriptive = {d.get("field"): d.get("displayLabel") or d.get("description")
                       for d in (row.get("descriptiveNonVisual") or []) if isinstance(d, dict)}
        media = [m.get("content") for m in (row.get("inlineContent") or {}).get("mediaContent", [])
                 if isinstance(m, dict) and m.get("content")] if row.get("inlineContent") else []
        rights_blob = [v for k, v in descriptive.items()
                       if k and ("right" in k.lower() or "usage" in k.lower()
                                 or "term" in k.lower())]
        raw = {
            "title": descriptive.get("title") or row.get("title"),
            "creator": descriptive.get("creator") or row.get("name"),
            "date": descriptive.get("date") or row.get("date"),
            "description": descriptive.get("description"),
            "subjects": [v for v in (descriptive.get("topic"),) if v],
            "language": descriptive.get("language"),
            "identifier": row.get("guid") or row.get("record_id"),
            "persistent_identifier": row.get("guid"),
            "landing_url": descriptive.get("url") or row.get("url"),
            "media_url": next((m for m in media if isinstance(m, str)), None),
            "metadata_url": endpoint,
            "rights": rights_blob or None,
            "license": row.get("rights") or descriptive.get("copyright"),
            "access_condition": descriptive.get("usage_terms") or descriptive.get("restrictions"),
            "format": row.get("record_type") or descriptive.get("type"),
            "institutional_collection": row.get("unit") or descriptive.get("set_name"),
        }
        return normalize_candidate(
            raw, provider_id=self.provider_id,
            institution=getattr(self.definition, "institution", None),
            collection=row.get("unit"),
            retrieval_method=self.RETRIEVAL_METHOD, protocol=ConnectorProtocol.REST_JSON,
            endpoint=endpoint, external_id=row.get("record_id"),
            connector_version=self.CONNECTOR_VERSION)


# --------------------------------------------------------------------------- #
# 3. Europeana
# --------------------------------------------------------------------------- #
class EuropeanaConnector(RestJsonConnectorBase, IiifMixin, OaiPmhMixin, SparqlMixin):
    """Europeana Record/Search API v2 with per-item rights retained (docs/25 §3).

    The registry declares four protocols for this provider (REST_JSON, IIIF,
    OAI-PMH, SPARQL) and the class mixes in exactly those adapters, so a caller
    can switch harvest strategy without a new connector.

    The public ``api2demo`` key is used only when no operator key is configured,
    and the key class is recorded in provenance: results obtained with a demo key
    are rate-limited by Europeana itself, and that has to be visible.
    """

    PROVIDER_ID = "europeana"
    PROTOCOL = ConnectorProtocol.REST_JSON
    RETRIEVAL_METHOD = "EUROPEANA_SEARCH_API_V2"
    CONNECTOR_VERSION = "1.0"

    def __init__(self, definition=None, *, wskey: str | None = None, **kwargs: Any):
        super().__init__(definition or get_provider("europeana"), **kwargs)
        self.wskey = wskey or os.environ.get(ENV_EUROPEANA_WSKEY) or "api2demo"
        self.using_demo_key = self.wskey == "api2demo"

    async def search(self, query: dict) -> list[dict]:
        terms = _terms_of(query) or [query.get("q") or ""]
        expression = " OR ".join(f'"{t}"' for t in terms if t)
        params: dict[str, Any] = {"wskey": self.wskey, "query": expression,
                                 "rows": _limit_of(query, 10, 50),
                                 "profile": "rich"}
        if query.get("type"):
            params["TYPE"] = query["type"]
        for key in ("LANGUAGE", "REUSABILITY", "COLOUR", "THEME"):
            if query.get(key):
                params[key] = query[key]
        url = self.endpoint("search")
        payload = await self._get_json(url, params)
        items = payload.get("items") or []
        self.last_search_meta = {
            "total_records": payload.get("totalResults"),
            "returned": len(items), "query": expression,
            "success": payload.get("success"),
            "request_number": payload.get("requestNumber"),
            "credential": "public demo key" if self.using_demo_key else "operator key",
        }
        return [self._candidate_from_item(item, endpoint=url) for item in items]

    async def get_item(self, external_id: str) -> dict:
        identifier = external_id if external_id.startswith("/") else "/" + external_id.lstrip("/")
        url = self.endpoint("record", external_id=identifier.lstrip("/"))
        params = {"wskey": self.wskey, "profile": "complete"}
        payload = await self._get_json(url, params)
        return self._candidate_from_record(identifier, payload, endpoint=url)

    def _candidate_from_item(self, item: dict, *, endpoint: str) -> dict:
        raw = {
            "title": item.get("title") or item.get("dcTitleLangAware"),
            "creator": item.get("dcCreator") or item.get("dcCreatorLangAware"),
            "date": item.get("year"),
            "description": item.get("dcDescription") or item.get("dcDescriptionLangAware"),
            "subjects": item.get("dcSubjectLangAware"),
            "language": item.get("language") or item.get("dcLanguageLangAware"),
            "identifier": item.get("id"),
            "persistent_identifier": _europeana_pid(item.get("id"), item.get("guid")),
            "landing_url": _first(item.get("edmIsShownAt")) or item.get("guid"),
            "media_url": _first(item.get("edmIsShownBy")),
            "metadata_url": item.get("link") or self.endpoint("record",
                                                             external_id=str(item.get("id", "")).lstrip("/")),
            "rights": item.get("rights"),
            "access_condition": item.get("edmRights") or item.get("dcRights"),
            "format": _first(item.get("dcFormat")) or _mime_hint_from_url(_first(item.get("edmIsShownBy"))),
            "institutional_collection": _first(item.get("dataProvider")),
            "type": item.get("type"),
            "europeana_collection_name": item.get("europeanaCollectionName"),
            "country": _first(item.get("country")),
            "provider": _first(item.get("provider")),
        }
        candidate = normalize_candidate(
            raw, provider_id=self.provider_id,
            institution=_first(item.get("provider")) or getattr(self.definition, "institution", None),
            collection=_first(item.get("dataProvider")),
            retrieval_method=self.RETRIEVAL_METHOD, protocol=ConnectorProtocol.REST_JSON,
            endpoint=endpoint, external_id=item.get("id"), relevance=item.get("score"),
            connector_version=self.CONNECTOR_VERSION)
        candidate["europeana_rights_uris"] = item.get("rights") or []
        candidate["europeana_data_provider"] = _first(item.get("dataProvider"))
        return candidate

    def _candidate_from_record(self, identifier: str, payload: dict, *, endpoint: str) -> dict:
        obj = payload.get("object") or {}
        aggregations = obj.get("aggregations") or []
        provider_agg = next((a for a in aggregations
                             if "/aggregation/provider/" in str(a.get("about", ""))),
                            aggregations[0] if aggregations else {})
        web_resources = provider_agg.get("webResources") or []
        rights = _rights_from_europeana(obj, provider_agg)
        media = provider_agg.get("edmIsShownBy") or provider_agg.get("edmObject") \
            or _first_resource_url(web_resources)
        files = [r for r in web_resources if isinstance(r, dict)
                 and str(r.get("resource", "")).lower().endswith((".pdf", ".jp2", ".jpg",
                                                                  ".jpeg", ".png", ".tif", ".tiff"))]
        raw = {
            "title": obj.get("dcTitleLangAware") or _proxy_labels(obj, "dc:title"),
            "creator": obj.get("dcCreatorLangAware") or _proxy_labels(obj, "dc:creator"),
            "date": obj.get("dcDateLangAware") or _proxy_labels(obj, "dc:date"),
            "description": _proxy_labels(obj, "dc:description"),
            "subjects": _proxy_labels(obj, "dcterms:subject") or [c.get("prefLabel")
                                                                  for c in (obj.get("concepts") or [])],
            "language": obj.get("dcLanguage"),
            "identifier": identifier,
            "persistent_identifier": _europeana_pid(identifier, obj.get("about")),
            "landing_url": provider_agg.get("edmIsShownAt"),
            "media_url": media,
            "metadata_url": endpoint,
            "rights": rights,
            "access_condition": provider_agg.get("edmRights") if isinstance(provider_agg.get("edmRights"),
                                                                          str) else None,
            "format": _first_resource_format(files) or _mime_hint_from_url(media),
            "file_size": _first_resource_size(files),
            "institutional_collection": provider_agg.get("edmDataProvider")
            or obj.get("edmDataProvider"),
            "type": obj.get("type"),
            "web_resource_count": len(web_resources),
            "attribution_snippet": _attribution(web_resources),
        }
        candidate = normalize_candidate(
            raw, provider_id=self.provider_id,
            institution=getattr(self.definition, "institution", None),
            collection=_first_label(provider_agg.get("edmDataProvider")),
            retrieval_method=self.RETRIEVAL_METHOD, protocol=ConnectorProtocol.REST_JSON,
            endpoint=endpoint, external_id=identifier, connector_version=self.CONNECTOR_VERSION)
        candidate["europeana_rights_uris"] = rights
        candidate["europeana_web_resources"] = [
            {"resource": r.get("resource"), "format": r.get("format") or r.get("dcFormat"),
             "rights": r.get("edmRights") or r.get("rights"),
             "size": r.get("dcFormat_extent")} for r in web_resources[:20] if isinstance(r, dict)]
        return candidate

    async def _get_json(self, url: str, params: dict) -> dict:
        try:
            outcome = await self.request(url, params=params, kind="europeana_json")
        except (RobotsDisallowedError, httpx.HTTPError) as exc:
            raise ProviderBlockedError(self.provider_id, http_status=None, endpoint=url,
                                       reason=f"{type(exc).__name__}: {exc}") from exc
        response = outcome.response
        if response is None:
            raise ProviderBlockedError(self.provider_id, http_status=None, endpoint=url,
                                       reason="NO_RESPONSE")
        if response.status_code >= 400:
            raise ProviderBlockedError(self.provider_id, http_status=response.status_code,
                                       endpoint=url,
                                       reason=_block_reason(response.status_code, response.text[:200]),
                                       detail={"body_prefix": response.text[:200],
                                               "attempts": outcome.attempts})
        payload = response.json()
        if payload.get("success") is False:
            raise ProviderBlockedError(self.provider_id, http_status=response.status_code,
                                       endpoint=url,
                                       reason=f"API_FAILURE:{payload.get('message') or payload.get('error')}")
        return payload

    async def download(self, candidate: dict, target_path: str) -> dict:
        """Provider media first; Europeana's own media service as a recorded fallback.

        Third-party hosts sometimes refuse a non-browser agent. Falling back to the
        registered provider's documented media endpoint is legitimate; silently
        retrying with a spoofed agent would not be. The fallback is *recorded* in
        provenance, including why it was needed.

        A ``robots.txt`` refusal is **not** a transport problem and never triggers
        the fallback: re-fetching the same asset from the aggregator because the
        owning host disallowed the path is exactly the bypass gate A3 forbids. The
        verdict is terminal and propagates.
        """
        from urllib.parse import quote

        media_url = candidate.get("media_url")
        try:
            result = await super().download(candidate, target_path)
            result["provenance"]["retrieval_channel"] = "PROVIDER_MEDIA_URL"
            return result
        except RobotsDisallowedError:
            raise
        except httpx.HTTPError as exc:
            reason = f"{type(exc).__name__}: {exc}"
        base = self.endpoint("media")
        fallback = f"{base}?wskey={quote(self.wskey)}&uri={quote(str(media_url), safe='')}&width=1000"
        candidate["_provider_media_attempt"] = {"url": redact_url(str(media_url or "")),
                                                "error": reason}
        candidate["media_url"] = fallback
        result = await super().download(candidate, target_path)
        result["provenance"]["retrieval_channel"] = "EUROPEANA_MEDIA_SERVICE_FALLBACK"
        result["provenance"]["fallback_reason"] = reason
        result["provenance"]["original_media_url"] = redact_url(str(media_url or ""))
        result["provenance"]["provider_media_attempt"] = candidate["_provider_media_attempt"]
        return result


# --------------------------------------------------------------------------- #
# 4. BnF Gallica
# --------------------------------------------------------------------------- #
class GallicaConnector(RestJsonConnectorBase, SparqlMixin, SruMixin, IiifMixin, OaiPmhMixin):
    """BnF: data.bnf.fr SPARQL for authority/linked data, Gallica SRU + IIIF for objects.

    Protocol priority is honoured on the wire: SRU (priority 4) is attempted before
    SPARQL (priority 5). When Gallica answers the SRU request with a human
    verification page instead of SRU XML, that is recorded as an access-control
    block and the search degrades to the machine interface that actually answers —
    never to HTML crawling.
    """

    PROVIDER_ID = "bnf_gallica"
    PROTOCOL = ConnectorProtocol.SRU
    RETRIEVAL_METHOD = "BNF_DATA_SPARQL+GALLICA_SRU"
    CONNECTOR_VERSION = "1.0"

    GALLICA_ARK_PREFIX = "ark:/12148/"

    def __init__(self, definition=None, **kwargs: Any):
        super().__init__(definition or get_provider("bnf_gallica"), **kwargs)
        self.sru_blocked: dict | None = None
        self.last_search_meta: dict = {}

    async def search(self, query: dict) -> list[dict]:
        terms = _terms_of(query) or [query.get("q") or ""]
        index = query.get("index") or "dc.title"
        candidates: list[dict] = []
        for term in terms[:3]:
            try:
                result = await self.search_sru(term, index=index,
                                              maximum_records=_limit_of(query, 10, 20))
                candidates.extend(self.candidate_from_sru(r, endpoint=result["diagnostics"]["endpoint"])
                                  for r in result["records"])
                self.last_search_meta = {"protocol": "SRU", "term": term,
                                         "total_records": result["numberOfRecords"],
                                         "returned": len(result["records"])}
                if candidates:
                    break
            except (SruError, httpx.HTTPError, ValueError) as exc:
                self.sru_blocked = {"term": term, "reason": str(exc),
                                    "measured_at": datetime.now(timezone.utc).isoformat(),
                                    "endpoint": self.definition.endpoints.get("sru"),
                                    "interpretation": "SRU endpoint answers with a human-verification "
                                                      "document, not SRU XML: access control (gate A3)"}
                continue
        if not candidates:
            candidates = await self._sparql_search(terms)
        return candidates

    async def _sparql_search(self, terms: list[str]) -> list[dict]:
        collected: list[dict] = []
        for term in terms[:4]:
            try:
                result = await self.run_query(self.label_query(term), limit=5)
            except (SparqlError, httpx.HTTPError, ValueError) as exc:
                self.last_error = {"reason": f"SPARQL:{type(exc).__name__}: {exc}"}
                continue
            bindings = result["bindings"]
            if not bindings:
                self.last_search_meta = {"protocol": "SPARQL", "term": term,
                                         "total_records": 0, "returned": 0,
                                         "sent_query": result.get("sent_query"),
                                         "note": "authority label not found verbatim; "
                                                 "expansion terms should be tried"}
                continue
            endpoint = result["endpoint"]
            resolved = [uri for uri in (self.value_of(b, "s") for b in bindings[:5]) if uri]
            if not resolved:
                self.last_search_meta = {"protocol": "SPARQL", "term": term,
                                         "total_records": len(bindings), "returned": 0,
                                         "sent_query": result.get("sent_query"),
                                         "note": "bindings returned no subject URI"}
                continue
            for uri in resolved[:3]:
                detail = await self.run_query(self.describe_query(uri), limit=60)
                collected.append(self.build_candidate_from_describe(uri, detail["bindings"],
                                                                   endpoint=endpoint))
            self.last_search_meta = {"protocol": "SPARQL", "term": term,
                                     "total_records": len(bindings), "returned": len(collected),
                                     "sent_query": result.get("sent_query")}
            if collected:
                break
        if not collected:
            self.last_search_meta.setdefault("note", "NO_MACHINE_INTERFACE_RESULT")
        return collected

    async def get_item(self, external_id: str) -> dict:
        ark = external_id if external_id.startswith("12148/") else \
            external_id.replace(self.GALLICA_ARK_PREFIX, "")
        manifest_url = self.endpoint("iiif_manifest", external_id=ark)
        try:
            manifest = await self.get_manifest(manifest_url)
        except (httpx.HTTPError, ValueError, KeyError) as exc:
            raise ProviderBlockedError(self.provider_id, http_status=None,
                                       endpoint=manifest_url,
                                       reason=f"IIIF_MANIFEST_UNAVAILABLE:{type(exc).__name__}: {exc}") from exc
        candidate = await self.manifest_candidate(manifest, endpoint=manifest_url,
                                                 external_id=ark)
        candidate["metadata_url"] = ("http://oai.bnf.fr/oai2/OAIHandler?verb=GetRecord"
                                     "&metadataPrefix=oai_dc&identifier=oai:bnf.fr:gallica/"
                                     f"{self.GALLICA_ARK_PREFIX}{ark}")
        candidate["landing_url"] = self.endpoint("ark", external_id=ark)
        candidate["ark"] = f"{self.GALLICA_ARK_PREFIX}{ark}"
        canvases = self.canvases(manifest)
        if canvases:
            service = canvases[0].get("image_service")
            candidate["media_url"] = (self.image_render(service) if service
                                      else canvases[0].get("image_resource"))
        candidate["iiif_canvas_count"] = len(canvases)
        return candidate

    async def sparql_authority(self, term: str) -> dict:
        """Direct authority lookup, exposed for the entity-resolution work later."""
        listing = await self.run_query(self.label_query(term), limit=5)
        out = []
        for binding in listing["bindings"][:3]:
            uri = self.value_of(binding, "s")
            detail = await self.run_query(self.describe_query(uri), limit=60)
            out.append(self.build_candidate_from_describe(uri, detail["bindings"],
                                                         endpoint=listing["endpoint"]))
        return {"term": term, "sent_query": listing["sent_query"],
                "http_status": listing["http_status"], "candidates": out}


# --------------------------------------------------------------------------- #
# 5. National Palace Museum
# --------------------------------------------------------------------------- #
class NationalPalaceMuseumConnector(RestJsonConnectorBase):
    """NPM Open Data API. Key-gated; network reachability is measured, not assumed."""

    PROVIDER_ID = "npm_tw"
    PROTOCOL = ConnectorProtocol.REST_JSON
    RETRIEVAL_METHOD = "NPM_OPENAPI_V1"
    CONNECTOR_VERSION = "1.0"

    def __init__(self, definition=None, *, api_key: str | None = None, **kwargs: Any):
        super().__init__(definition or get_provider("npm_tw"), **kwargs)
        self.api_key = api_key or os.environ.get(ENV_NPM_API_KEY) or ""

    async def search(self, query: dict) -> list[dict]:
        terms = _terms_of(query)
        url = self.endpoint("search")
        params = {"limit": _limit_of(query, 20, 50), "offset": 0}
        if self.api_key:
            params["apikey"] = self.api_key
        if query.get("q"):
            params["q"] = query["q"]
        elif terms:
            params["name"] = terms[0]
        outcome = await self.request(url, params=params, kind="npm_search")
        response = outcome.response
        if response is None or response.status_code >= 400:
            raise ProviderBlockedError(
                self.provider_id, http_status=response.status_code if response else None,
                endpoint=url,
                reason=_block_reason(response.status_code if response else 0,
                                     response.text[:200] if response else "")
                or "TLS/connection failure",
                detail={"credential_present": bool(self.api_key),
                        "auth_type": self.definition.auth_type,
                        "attempts": outcome.attempts})
        payload = response.json()
        records = payload.get("Data") or payload.get("data") or payload.get("result") or []
        if isinstance(records, dict):
            records = records.get("results") or []
        self.last_search_meta = {"total_records": payload.get("Total") or payload.get("total"),
                                 "returned": len(records)}
        return [self._candidate(r, endpoint=url) for r in records if isinstance(r, dict)]

    async def get_item(self, external_id: str) -> dict:
        url = self.endpoint("item", external_id=external_id)
        params = {"apikey": self.api_key} if self.api_key else None
        outcome = await self.request(url, params=params, kind="npm_item")
        response = outcome.response
        if response is None or response.status_code >= 400:
            raise ProviderBlockedError(self.provider_id,
                                       http_status=response.status_code if response else None,
                                       endpoint=url, reason="ITEM_UNAVAILABLE",
                                       detail={"credential_present": bool(self.api_key)})
        return self._candidate(response.json(), endpoint=url)

    def _candidate(self, record: dict, *, endpoint: str) -> dict:
        raw = {
            "title": record.get("Name") or record.get("name") or record.get("title"),
            "creator": record.get("Author") or record.get("creator"),
            "date": record.get("Date") or record.get("dynasty"),
            "description": record.get("Description") or record.get("description"),
            "subjects": record.get("Classification") or record.get("subjects"),
            "language": "zh-Hant",
            "identifier": record.get("Id") or record.get("id") or record.get("uid"),
            "persistent_identifier": record.get("SystemId") or record.get("id"),
            "landing_url": record.get("Url") or record.get("url"),
            "media_url": record.get("ImageURL") or record.get("image") or record.get("Thumbnail"),
            "metadata_url": endpoint,
            "rights": record.get("Copyright") or record.get("rights")
            or "國立歷史文物藝術資料之授權以 NPM 公告為準",
            "license": record.get("License"),
            "access_condition": record.get("AccessCondition") or record.get("visit_condition"),
            "format": record.get("Type") or record.get("format"),
            "institutional_collection": "National Palace Museum",
        }
        return normalize_candidate(
            raw, provider_id=self.provider_id,
            institution=getattr(self.definition, "institution", None),
            collection="National Palace Museum",
            retrieval_method=self.RETRIEVAL_METHOD, protocol=ConnectorProtocol.REST_JSON,
            endpoint=endpoint, external_id=raw["identifier"],
            connector_version=self.CONNECTOR_VERSION)


# --------------------------------------------------------------------------- #
# 6. Academia Sinica IHP — discovery only
# --------------------------------------------------------------------------- #
class AcademiaSinicaDiscoveryConnector(RestJsonConnectorBase, PermittedHtmlMixin):
    """IHP databases: pointers, authority IDs and links — never bulk retrieval.

    Each system has its own access model and none publishes a bulk-download grant,
    so the connector's job is to produce the *reference* an researcher can follow
    (docs/25 §6). Search is expressed as the institution's own documented query
    URL with the planner's minimal terms embedded, which keeps the privacy rule
    intact: only search terms leave the machine, never source text.
    """

    PROVIDER_ID = "sinica_ihp"
    PROTOCOL = ConnectorProtocol.PERMITTED_HTML
    RETRIEVAL_METHOD = "OFFICIAL_LANDING_LINK_DISCOVERY"
    CONNECTOR_VERSION = "1.0"

    SYSTEMS = (
        {"key": "mingqing_shilu", "name": "明qing实录（中研院史語所檢索系統）",
         "url": "https://pingli.ihp.sinica.edu.tw/searched/lit/ill/skhw/msl-u",
         "categories": ("veritable records", "official narrative"),
         "note": "Retrieval system only: it does not substitute for a local immutable "
                 "SourceVersion (docs/reference ERA_01 §四)"},
        {"key": "hanji", "name": "漢籍全文資料庫 (Hanji full-text database)",
         "url": "https://hanchi.ihp.sinica.edu.tw/hanji/daily-bin/htm-bin-hanthv",
         "categories": ("full text", "collected works"),
         "note": "Full text is served through the IHP interface under its own terms"},
        {"key": "person_authority", "name": "中國人名權威資料 (CBDB-linked person authority)",
         "url": "https://isshosys.ihp.sinica.edu.tw/namesAuthoritySYS_eng.jsp",
         "categories": ("authority file", "persons", "aliases"),
         "note": "Authority IDs are the reason to link here rather than copy names"},
        {"key": "calendar", "name": "兩千年中西曆轉換 (Chinese-Western calendar conversion)",
         "url": "https://calendrical.ihp.sinica.edu.tw",
         "categories": ("calendar", "date conversion"),
         "note": "Used by the Historical Calendar Engine as an external benchmark"},
    )

    def __init__(self, definition=None, **kwargs: Any):
        super().__init__(definition or get_provider("sinica_ihp"), **kwargs)

    async def search(self, query: dict) -> list[dict]:
        terms = _terms_of(query) or [query.get("q") or ""]
        candidates: list[dict] = []
        for system in self.SYSTEMS:
            landing = _with_query(system["url"], terms)
            raw = {
                "title": f"{system['name']}：{'、'.join(terms[:3])}",
                "creator": "Academia Sinica Institute of History and Philology",
                "date": None,
                "description": system["note"],
                "subjects": list(system["categories"]) + terms[:4],
                "language": "zh-Hant",
                "identifier": landing,
                "persistent_identifier": None,
                "landing_url": landing,
                "media_url": None,
                "metadata_url": landing,
                "rights": None,
                "access_condition": "Institutional access terms of the individual IHP system; "
                                    "no bulk retrieval or automated download is assumed",
                "format": "text/html",
                "institutional_collection": "Academia Sinica IHP digital culture databases",
                "ihp_system_key": system["key"],
            }
            candidate = normalize_candidate(
                raw, provider_id=self.provider_id,
                institution=getattr(self.definition, "institution", None),
                collection="IHP digital culture databases",
                retrieval_method=self.RETRIEVAL_METHOD,
                protocol=ConnectorProtocol.PERMITTED_HTML, endpoint=landing,
                external_id=system["key"], connector_version=self.CONNECTOR_VERSION)
            candidate["acquisition_mode"] = AcquisitionMode.DISCOVERY_ONLY.value
            candidates.append(candidate)
        self.last_search_meta = {"protocol": "LANDING_LINK_DISCOVERY",
                                "returned": len(candidates), "terms": terms,
                                "note": "no provider search API is available; discovery is "
                                        "by documented institutional entry points"}
        return candidates

    async def get_item(self, external_id: str) -> dict:
        system = next((s for s in self.SYSTEMS if s["key"] == external_id), None)
        if system is None:
            raise KeyError(f"unknown IHP system: {external_id}")
        candidates = await self.search({"terms": [], "limit": 1})
        return next((c for c in candidates if c.get("ihp_system_key") == external_id), candidates[0])

    async def get_rights(self, candidate: dict) -> RightsDecision:
        decision = classify_rights(candidate, provider=self.definition.to_dict(),
                                   raw_payload=candidate)
        # Provider default is DISCOVERY_ONLY: download is never granted here, whatever
        # a single record's rights string might suggest (docs/25 §6).
        return RightsDecision(RightsStatus.RIGHTS_UNKNOWN.value, None, False,
                              decision.analysis_allowed, False, None,
                              self.definition.rights_policy_url,
                              f"PROVIDER_DISCOVERY_ONLY:{self.provider_id} systems have differing "
                              f"access and licensing models; HCIS stores metadata and links and "
                              f"ingests only user-authorised downloads. {decision.reason}")

    async def download(self, candidate: dict, target_path: str) -> dict:
        decision = await self.get_rights(candidate)
        from hcis.acquisition.rights import RightsRefusalError
        raise RightsRefusalError(
            f"DOWNLOAD_FORBIDDEN:provider {self.provider_id} is DISCOVERY_ONLY "
            f"(docs/25 §6); no bulk crawling or download permission is assumed",
            decision, {"candidate_id": candidate.get("candidate_id"),
                       "landing_url": candidate.get("landing_url")})

    async def health_check(self) -> dict:
        """Measure each documented entry point; report what came back."""
        results = []
        for system in self.SYSTEMS:
            try:
                outcome = await self.request(system["url"], kind="ihp_probe", check_robots=True)
                results.append({"system": system["key"], "url": redact_url(system["url"]),
                                "status": outcome.status_code,
                                "attempts": outcome.attempts})
            except (RobotsDisallowedError, httpx.HTTPError) as exc:
                results.append({"system": system["key"], "url": redact_url(system["url"]),
                                "status": None, "error": f"{type(exc).__name__}: {exc}"})
        reachable = [r for r in results if r.get("status") and r["status"] < 500]
        return {"provider_id": self.provider_id,
                "status": ComponentHealth.CODE_READY.value,
                "acquisition_mode": AcquisitionMode.DISCOVERY_ONLY.value,
                "systems": results,
                "reachable_count": len(reachable),
                "download_permitted": False,
                "measured_at": datetime.now(timezone.utc).isoformat(),
                "note": "Discovery-only: HTTP status of the institutional entry points is "
                        "measured, and no automated retrieval is attempted"}


# --------------------------------------------------------------------------- #
# supplementary registered provider: Wikimedia Commons media index
# --------------------------------------------------------------------------- #
class CommonsMediaConnector(RestJsonConnectorBase):
    """MediaWiki API for file-level licence metadata (supplementary provider).

    Commons answers 403 to browser-spoofed agents and 200 to an honest one; that is
    the entire reason the UA policy exists in this engine. Licence information comes
    from ``extmetadata`` — UsageTerms/License/CopyrightYear — never inferred from a
    thumbnail being reachable.
    """

    PROVIDER_ID = "commons_media"
    PROTOCOL = ConnectorProtocol.REST_JSON
    RETRIEVAL_METHOD = "MEDIAWIKI_API_QUERY"
    CONNECTOR_VERSION = "1.0"

    async def provider_info(self) -> dict:
        info = await super().provider_info()
        info.update({"api_family": "MediaWiki", "rights_field": "extmetadata.UsageTerms",
                     "note": "Supplementary media index registered after measurement; "
                             "not part of docs/25's initial six"})
        return info

    async def search(self, query: dict) -> list[dict]:
        terms = _terms_of(query) or [query.get("q") or ""]
        url = self.endpoint("search")
        params = {"action": "query", "list": "search", "srsearch": " ".join(terms),
                  "srlimit": _limit_of(query, 10, 20), "srnamespace": 6, "format": "json"}
        payload = await self._get_json(url, params)
        hits = ((payload.get("query") or {}).get("search")) or []
        self.last_search_meta = {"total_records": (payload.get("query") or {}).get("searchinfo", {})
                                 .get("totalhits"), "returned": len(hits)}
        titles = [h.get("title") for h in hits if h.get("title")]
        if not titles:
            return []
        info = await self._get_json(url, {"action": "query", "titles": "|".join(titles[:10]),
                                          "prop": "imageinfo",
                                          "iiprop": "url|extmetadata|size|mime|mediatype",
                                          "format": "json"})
        pages = ((info.get("query") or {}).get("pages")) or {}
        return [self._candidate(t, p, endpoint=url) for t, p in pages.items()
                if p.get("imageinfo")]

    async def get_item(self, external_id: str) -> dict:
        url = self.endpoint("search")
        title = external_id if external_id.startswith("File:") else f"File:{external_id}"
        payload = await self._get_json(url, {"action": "query", "titles": title,
                                             "prop": "imageinfo",
                                             "iiprop": "url|extmetadata|size|mime|mediatype",
                                             "format": "json"})
        pages = ((payload.get("query") or {}).get("pages")) or {}
        for key, page in pages.items():
            if page.get("imageinfo"):
                return self._candidate(key, page, endpoint=url)
        raise KeyError(f"commons file not found: {title}")

    async def _get_json(self, url: str, params: dict) -> dict:
        try:
            outcome = await self.request(url, params=params, kind="commons_api")
        except (RobotsDisallowedError, httpx.HTTPError) as exc:
            raise ProviderBlockedError(self.provider_id, http_status=None, endpoint=url,
                                       reason=f"{type(exc).__name__}: {exc}") from exc
        response = outcome.response
        if response is None or response.status_code >= 400:
            raise ProviderBlockedError(self.provider_id,
                                       http_status=response.status_code if response else None,
                                       endpoint=url,
                                       reason=_block_reason(response.status_code if response else 0,
                                                            response.text[:200] if response else ""))
        return response.json()

    def _candidate(self, title: str, page: dict, *, endpoint: str) -> dict:
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}

        def field(name: str) -> str | None:
            entry = meta.get(name) or {}
            value = entry.get("value")
            if isinstance(value, str):
                return re.sub(r"<[^>]+>", " ", value).strip() or None
            return None

        raw = {
            "title": title.replace("File:", ""),
            "description": field("ImageDescription"),
            "creator": field("Artist") or field("Author"),
            "date": field("DateTime") or field("DateTimeOriginal"),
            "rights": [field("UsageTerms"), field("License")],
            "license": field("License"),
            "access_condition": field("Permissions"),
            "language": field("Language"),
            "identifier": info.get("url"),
            "persistent_identifier": None,
            "landing_url": info.get("descriptionurl") or f"https://commons.wikimedia.org/wiki/{title}",
            "media_url": info.get("url"),
            "metadata_url": endpoint,
            "format": info.get("mime"),
            "file_size": info.get("size"),
            "institutional_collection": "Wikimedia Commons",
            "categories": field("Categories"),
            "attribution_snippet": field("Attribution"),
            "width": info.get("width"), "height": info.get("height"),
        }
        candidate = normalize_candidate(
            {k: v for k, v in raw.items() if v not in (None, [], "")},
            provider_id=self.provider_id,
            institution=getattr(self.definition, "institution", None),
            collection="Wikimedia Commons",
            retrieval_method=self.RETRIEVAL_METHOD, protocol=ConnectorProtocol.REST_JSON,
            endpoint=endpoint, external_id=title, connector_version=self.CONNECTOR_VERSION)
        candidate["commons_title"] = title
        return candidate


# --------------------------------------------------------------------------- #
# shared helpers
# --------------------------------------------------------------------------- #
def _first(value: Any) -> Any:
    if isinstance(value, (list, tuple)):
        return _first(value[0]) if value else None
    return value


def _first_label(value: Any) -> Any:
    if isinstance(value, dict):
        return _first(value.get("def") or value.get("en") or list(value.values()))
    return _first(value)


def _first_or_none(value: Any) -> Any:
    if isinstance(value, list):
        return _first(value)
    if isinstance(value, dict):
        return _first(list(value.values()))
    return value


def _mime_hint_from_url(url: Any) -> str | None:
    if not isinstance(url, str):
        return None
    match = re.search(r"\.([A-Za-z0-9]{2,5})(?:\?|$)", url)
    return match.group(1).lower() if match else None


def _rights_values(item: dict) -> list[str]:
    out: list[str] = []
    for key in ("rights", "rights_advert", "rights_candidate", "reproduction_number",
                "access_advice", "usage_rights"):
        value = item.get(key)
        if isinstance(value, list):
            out.extend(str(v) for v in value if v)
        elif value:
            out.append(str(value))
    return out


def _link_ark_or_lccn(item: dict) -> str | None:
    for key in ("id", "url", "identifier"):
        value = item.get(key)
        if isinstance(value, str):
            match = re.search(r"(ark:\s*/?\S+|info:lccn/\S+|lccn/\S+)", value, re.IGNORECASE)
            if match:
                return match.group(1).replace(" ", "")
    return None


def _first_open_resource(resources: Iterable[dict]) -> str | None:
    for entry in resources or []:
        if not isinstance(entry, dict):
            continue
        url = entry.get("url") or entry.get("image")
        if url and str(url).lower().endswith((".pdf", ".jpg", ".jpeg", ".png", ".tif", ".tiff",
                                             ".jp2")):
            return str(url)
    return None


def _rights_from_europeana(obj: dict, provider_agg: dict) -> list[str]:
    out: list[str] = []
    for source in (obj, provider_agg):
        for key in ("rights", "edmRights", "dcRights"):
            value = source.get(key)
            if isinstance(value, dict):
                value = list(value.values())
            if isinstance(value, str) and value:
                out.append(value)
            elif isinstance(value, list):
                out.extend(str(v) for v in value if v)
    for resource in provider_agg.get("webResources") or []:
        if isinstance(resource, dict):
            for key in ("edmRights", "rights", "license"):
                if resource.get(key):
                    value = resource[key]
                    out.extend(str(v) for v in value if v) if isinstance(value, list) else out.append(str(value))
    return list(dict.fromkeys(out))


def _first_resource_url(web_resources: list) -> str | None:
    for resource in web_resources:
        if isinstance(resource, dict) and resource.get("resource"):
            return str(resource["resource"])
    return None


def _first_resource_format(web_resources: list) -> str | None:
    for resource in web_resources:
        if isinstance(resource, dict):
            fmt = resource.get("format") or resource.get("dcFormat")
            if fmt:
                return _first_label(fmt)
    return None


def _first_resource_size(web_resources: list) -> int | None:
    for resource in web_resources:
        if isinstance(resource, dict):
            extent = resource.get("dcFormat_extent") or resource.get("extent")
            if isinstance(extent, str):
                match = re.search(r"([\d\s,\.]+)\s*(MB|KB|bytes)", extent, re.IGNORECASE)
                if match:
                    number = float(match.group(1).replace(",", "").replace(" ", "") or 0)
                    unit = match.group(2).lower()
                    factor = {"kb": 1024, "mb": 1024 ** 2, "bytes": 1}[unit]
                    return int(number * factor)
    return None


def _attribution(web_resources: list) -> str | None:
    for resource in web_resources:
        if isinstance(resource, dict) and resource.get("textAttributionSnippet"):
            return str(resource["textAttributionSnippet"])[:400]
    return None


def _proxy_labels(obj: dict, predicate: str) -> list[str]:
    """Europeana 'complete' profiles put descriptive data in proxies/aggregations."""
    out: list[str] = []
    for key in ("proxies", "aggregations", "providedCHOs", "concepts"):
        for entry in obj.get(key) or []:
            if isinstance(entry, dict):
                value = entry.get(predicate)
                if value is None:
                    continue
                if isinstance(value, dict):
                    for bucket in value.values():
                        out.extend(str(v) for v in bucket if v) if isinstance(bucket, list) \
                            else out.append(str(bucket))
                elif isinstance(value, list):
                    out.extend(str(v) for v in value if v)
                else:
                    out.append(str(value))
            if len(out) > 12:
                break
    return list(dict.fromkeys(out))


def _europeana_pid(identifier: Any, guid: Any) -> str | None:
    text = str(identifier or guid or "")
    match = re.search(r"(/(\d{3,9})/([A-Za-z0-9_\-\.]+))", text)
    if match:
        return f"http://data.europeana.eu/item{match.group(1)}"
    return None


def _with_query(url: str, terms: list[str]) -> str:
    joined = "+".join("+".join(t.split()) for t in terms[:3]) or ""
    separator = "&" if "?" in url else "?"
    return f"{url}{separator}q={joined}" if joined else url


def _block_reason(status: int, body: str) -> str:
    text = (body or "")[:600]
    if status in (401, 403):
        if re.search(r"(just a moment|cf-chl|challenge-platform|attention required)", text, re.IGNORECASE):
            return (f"HTTP_{status}:HUMAN_VERIFICATION_CHALLENGE (access control; HCIS does "
                    "not solve challenges or spoof agents — gate A3)")
        if "API_KEY_INVALID" in text:
            return "HTTP_403:API_KEY_INVALID (credentials required; none configured for this installation)"
        return f"HTTP_{status}:FORBIDDEN"
    if status == 429:
        return "HTTP_429:RATE_LIMITED"
    if status in (404, 410):
        return f"HTTP_{status}:NOT_FOUND"
    if status >= 500:
        return f"HTTP_{status}:PROVIDER_ERROR"
    return f"HTTP_{status}"


CONNECTORS: dict[str, type[RestJsonConnectorBase]] = {
    "loc_us": LibraryOfCongressConnector,
    "smithsonian_oa": SmithsonianOpenAccessConnector,
    "europeana": EuropeanaConnector,
    "bnf_gallica": GallicaConnector,
    "npm_tw": NationalPalaceMuseumConnector,
    "sinica_ihp": AcademiaSinicaDiscoveryConnector,
    "commons_media": CommonsMediaConnector,
}

REQUIRED_CONNECTORS = ("LibraryOfCongressConnector", "SmithsonianOpenAccessConnector",
                      "EuropeanaConnector", "GallicaConnector",
                      "NationalPalaceMuseumConnector", "AcademiaSinicaDiscoveryConnector")


def build_all() -> dict[str, RestJsonConnectorBase]:
    return {provider: cls() for provider, cls in CONNECTORS.items()}


__all__ = ["ProviderBlockedError", "LibraryOfCongressConnector",
           "SmithsonianOpenAccessConnector", "EuropeanaConnector", "GallicaConnector",
           "NationalPalaceMuseumConnector", "AcademiaSinicaDiscoveryConnector",
           "CommonsMediaConnector", "CONNECTORS", "REQUIRED_CONNECTORS", "build_all"]
