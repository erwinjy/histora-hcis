"""REST/JSON protocol base: transport, download and candidate normalization.

Every connector in this engine inherits its network behaviour from
:class:`RestJsonConnectorBase`. The reason is a policy reason, not a DRY reason:
rights gating, robots respect, rate limiting and provenance recording must be
identical whichever protocol a provider happens to speak, so there is exactly one
place that touches the network. The protocol mixins (IIIF, OAI-PMH, SRU, SPARQL,
RSS, sitemap, permitted HTML) only differ in *how they read a response*.
"""
from __future__ import annotations

import hashlib
import json
import re
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

import httpx

from hcis.acquisition import ratelimit
from hcis.acquisition.contracts import RightsDecision
from hcis.acquisition.http_policy import (
    DownloadTooLargeError, HttpPolicy, MediaTypeNotAllowedError, RobotsDisallowedError,
    RobotsPolicy, build_user_agent, canonical_url, redact_url,
)
from hcis.acquisition.rights import (
    RightsRefusalError, assert_download_permitted, classify_rights, decision_to_dict,
)
from hcis.core.enums import AcquisitionMode
from hcis.core.enums_ext import ComponentHealth, ConnectorProtocol, JobStatus, RightsStatus
from hcis.core.versions import build_versions

from ..contracts import SourceAcquisitionConnector  # noqa: F401  (documentation of intent)

NORMALIZED_FIELDS = (
    "provider_id", "institutional_collection", "title", "creator", "date", "description",
    "subjects", "language", "identifier", "persistent_identifier", "landing_url",
    "media_url", "metadata_url", "rights", "license", "access_condition", "format",
    "file_size", "relevance", "duplicate_status", "retrieval_method",
)

_TITLE_TAG_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)


# --------------------------------------------------------------------------- #
# normalization (docs/24 §6)
# --------------------------------------------------------------------------- #
def _first(value: Any) -> Any:
    if isinstance(value, (list, tuple)):
        return _first(value[0]) if value else None
    return value


def lang_aware(value: Any, prefer: Iterable[str] = ("zh", "fr", "en", "de", "def")) -> str | None:
    """Pick one string out of a ``{"de": [...], "en": [...]}`` catalogue field."""
    if value is None:
        return None
    if isinstance(value, dict):
        for lang in prefer:
            if lang in value:
                return _first(value[lang])
        for key in value:
            return _first(value[key])
        return None
    return _first(value)


def normalize_candidate(raw: dict, *, provider_id: str, institution: str | None = None,
                       collection: str | None = None, retrieval_method: str,
                       protocol: str | ConnectorProtocol = ConnectorProtocol.REST_JSON,
                       endpoint: str | None = None, external_id: str | None = None,
                       relevance: float | None = None,
                       retrieved_at: datetime | None = None,
                       connector_version: str = "1.0",
                       candidate_id: str | None = None) -> dict:
    """Project provider-shaped JSON onto the frozen HCIS candidate shape."""
    retrieved = retrieved_at or datetime.now(timezone.utc)
    # Catalogue fields arrive as lists, language-keyed dicts or bare strings; a
    # normalized candidate must be readable by the pipeline, so single-valued text
    # fields are reduced here and never left as a Python list.
    title = _text(raw.get("title") or raw.get("dcTitleLangAware") or raw.get("label")
                  or raw.get("dcTitle") or raw.get("name") or raw.get("caption"))
    subjects = raw.get("subjects") or raw.get("dcSubjectLangAware") \
        or raw.get("dcSubject") or raw.get("keywords") or raw.get("tags")
    if isinstance(subjects, dict):
        subjects = [s for s in (_first(v) for v in subjects.values()) if s]
    if isinstance(subjects, str):
        subjects = [s.strip() for s in re.split(r"[;｜|,，]", subjects) if s.strip()]
    landing = raw.get("landing_url") or raw.get("edmIsShownAt") or raw.get("edm_is_shown_at") \
        or raw.get("guid") or raw.get("url") or raw.get("about") or raw.get("id")
    if isinstance(landing, list):
        landing = _first(landing)
    media = raw.get("media_url") or raw.get("edmIsShownBy") or raw.get("edm_is_shown_by") \
        or raw.get("edmObject") or raw.get("format_url") or raw.get("link_to_resource")
    if isinstance(media, list):
        media = _first(media)
    identifier = raw.get("identifier") or raw.get("id") or external_id
    if isinstance(identifier, list):
        identifier = _first(identifier)
    date_value = raw.get("date") or raw.get("year") or raw.get("dcDate") or raw.get("issued") \
        or raw.get("timestamp_update")
    rights_value = raw.get("rights") or raw.get("edmRights") or raw.get("dcRights") \
        or raw.get("rights_statement") or raw.get("access_rights")
    if isinstance(rights_value, dict):
        rights_value = lang_aware(rights_value)
    license_value = raw.get("license") or raw.get("dcLicense") or raw.get("licenses")
    access_condition = raw.get("access_condition") or raw.get("accessCondition") \
        or raw.get("terms_of_use") or raw.get("usage_terms")
    file_size = raw.get("file_size") or raw.get("dcFormat_extent") or raw.get("size")
    if isinstance(file_size, str) and file_size.isdigit():
        file_size = int(file_size)
    score = relevance if relevance is not None else raw.get("score")
    normalized = {
        "candidate_id": candidate_id or str(uuid.uuid4()),
        "provider_id": provider_id,
        "institutional_collection": _text(collection or raw.get("dataProvider")
                                          or raw.get("institution") or institution),
        "title": title,
        "creator": _text(raw.get("creator") or lang_aware(raw.get("dcCreatorLangAware"),
                                                          ("def", "en"))
                         or _first(raw.get("dcCreator")) or raw.get("author")),
        "date": _text(_first(date_value)),
        "description": _text(raw.get("description") or lang_aware(raw.get("dcDescriptionLangAware"),
                                                                  ("zh", "fr", "en", "def"))
                             or _first(raw.get("dcDescription")) or raw.get("note")),
        "subjects": [s for s in map(_clean, _as_list(subjects)) if s][:24],
        "language": _text(_first(raw.get("language") or raw.get("dcLanguage")
                                 or _first(raw.get("edmLanguage")))),
        "identifier": _text(identifier),
        "external_id": _text(external_id or identifier),
        "persistent_identifier": _text(raw.get("persistent_identifier") or raw.get("ark")
                                       or raw.get("doi") or raw.get("handle")),
        "landing_url": _text(landing),
        "media_url": _text(media),
        "metadata_url": _text(raw.get("metadata_url") or raw.get("link") or landing),
        "canonical_url": canonical_url(_text(landing) or _text(media) or "") or None,
        "rights": _text(_first(rights_value)) if not isinstance(rights_value, list)
        else [r for r in map(_clean, _as_list(rights_value)) if r],
        "license": _text(_first(license_value)),
        "access_condition": _text(_first(access_condition)),
        "format": _text(_first(raw.get("format") or raw.get("dcFormat")
                               or raw.get("type"))) or _mime_hint(_text(media)),
        "file_size": file_size if isinstance(file_size, int) else None,
        "relevance": round(float(score), 4) if isinstance(score, (int, float)) else None,
        "duplicate_status": "UNKNOWN",
        "retrieval_method": str(retrieval_method),
        "retrieval_protocol": protocol.value if isinstance(protocol, ConnectorProtocol) else str(protocol),
        "acquisition_mode": None,
        "rights_decision": None,
        "provenance": {
            "provider_id": provider_id,
            "institution": institution,
            "endpoint": redact_url(endpoint or "") if endpoint else None,
            "retrieved_at": retrieved.isoformat(),
            "connector_version": connector_version,
            "retrieval_method": str(retrieval_method),
            "build_versions": build_versions(),
        },
        "raw": raw if isinstance(raw, dict) else {"value": str(raw)},
    }

    for extra in ("edition", "volume", "carrier", "shelfmark", "repository",
                  "source_url", "manifest_url", "attribution_snippet", "score", "type",
                  "europeana_collection_name", "country", "dataProvider", "provider"):
        if raw.get(extra) is not None and extra not in normalized:
            normalized[extra] = _first(raw[extra])
    return normalized


def _clean(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, str):
        text = re.sub(r"\s+", " ", value).strip()
        return text or None
    return value


def _text(value: Any) -> str | None:
    """Reduce a catalogue value (list / dict / scalar) to single-line text."""
    return _clean(_first(value))


def _as_list(value: Any) -> list:
    if value is None:
        return []
    if isinstance(value, (list, tuple)):
        return list(value)
    return [value]


def _mime_hint(media_url: str | None) -> str | None:
    if not media_url:
        return None
    ext = re.search(r"\.([A-Za-z0-9]{2,5})(?:\?|$)", media_url)
    return ext.group(1).lower() if ext else None


# --------------------------------------------------------------------------- #
# transport base
# --------------------------------------------------------------------------- #
class RestJsonConnectorBase:
    """Base for every connector: policy, pacing, robots, rights, provenance."""

    PROVIDER_ID: str = ""
    PROTOCOL: ConnectorProtocol = ConnectorProtocol.REST_JSON
    RETRIEVAL_METHOD: str = "OFFICIAL_REST_JSON_API"
    CONNECTOR_VERSION: str = "1.0"

    def __init__(self, definition: Any = None, *, http_client: httpx.AsyncClient | None = None,
                 policy: HttpPolicy | None = None, limiter: ratelimit.RateLimiter | None = None,
                 owns_client: bool | None = None, **kwargs: Any):
        super().__init__()
        self.definition = definition
        self.last_search_meta: dict[str, Any] = {}
        self.policy = policy or (HttpPolicy.for_provider(definition.to_dict() if definition else None)
                                 if definition else HttpPolicy(user_agent=build_user_agent()))
        self._client = http_client
        self._owns_client = (http_client is None) if owns_client is None else owns_client
        self.limiter = limiter or ratelimit.limiter_for(
            self.provider_id,
            (definition.rate_limit if definition else None) or ratelimit.RateLimitConfig())
        self.robots = RobotsPolicy(self.policy)
        self.trace: list[dict] = []
        self.last_error: dict | None = None

    # ------------------------------------------------------------------ #
    # identity / plumbing
    # ------------------------------------------------------------------ #
    @property
    def provider_id(self) -> str:
        return self.PROVIDER_ID or (getattr(self.definition, "provider_id", "") or "")

    @property
    def protocol(self) -> ConnectorProtocol:
        """The protocol the registry says this provider speaks first."""
        primary = getattr(self.definition, "primary_protocol", None)
        if primary:
            return ConnectorProtocol(primary)
        return self.PROTOCOL

    async def _ensure_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(**self.policy.client_kwargs())
        return self._client

    async def aclose(self) -> None:
        if self._client is not None and self._owns_client:
            await self._client.aclose()
            self._client = None

    async def __aenter__(self) -> "RestJsonConnectorBase":
        await self._ensure_client()
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    def endpoint(self, key: str, **kwargs: Any) -> str:
        template = (self.definition.endpoints.get(key) if self.definition else None) or ""
        if not template:
            raise KeyError(f"provider {self.provider_id} declares no endpoint '{key}'")
        for name, value in kwargs.items():
            template = template.replace("{" + name + "}", str(value))
        return template

    # ------------------------------------------------------------------ #
    # request pipeline
    # ------------------------------------------------------------------ #
    async def request(self, url: str, *, method: str = "GET", params: dict | None = None,
                      headers: dict | None = None, kind: str = "search",
                      check_robots: bool = True, stream: bool = False,
                      content: bytes | None = None,
                      data: dict | None = None) -> ratelimit.RequestOutcome:
        client = await self._ensure_client()
        if check_robots:
            await self.robots.assert_allowed(client, url, method=method)
        merged_headers = self.policy.request_headers(headers)
        kwargs: dict[str, Any] = {"params": params, "headers": merged_headers}
        if data is not None:
            kwargs["data"] = data
        if content is not None:
            kwargs["content"] = content
        outcome = await ratelimit.request(client, method, url, limiter=self.limiter,
                                          stream=stream, **kwargs)
        self.trace.append({"kind": kind, "url": redact_url(url), "status": outcome.status_code,
                           "attempts": outcome.attempts, "bytes": (
                               len(outcome.response.content) if (
                                   outcome.response is not None and not stream) else None),
                           "elapsed_wait": round(outcome.waited_seconds, 3)})
        if outcome.status_code and outcome.status_code >= 400:
            self.last_error = {"url": redact_url(url), "status": outcome.status_code,
                               "kind": kind}
        return outcome

    async def get_json(self, url: str, *, params: dict | None = None,
                       kind: str = "search", headers: dict | None = None) -> Any:
        outcome = await self.request(url, params=params, kind=kind, headers=headers)
        response = outcome.response
        if response is None:
            raise httpx.HTTPError(f"no response from {redact_url(url)}")
        if response.status_code >= 400:
            raise httpx.HTTPStatusError(
                f"HTTP {response.status_code} from {redact_url(url)}",
                request=response.request, response=response)
        try:
            return response.json()
        except (json.JSONDecodeError, ValueError) as exc:
            raise ValueError(
                f"NOT_JSON:{redact_url(url)}:{type(exc).__name__}") from exc

    # ------------------------------------------------------------------ #
    # contract surface
    # ------------------------------------------------------------------ #
    async def provider_info(self) -> dict:
        definition = self.definition
        if definition is None:
            return {"provider_id": self.provider_id, "connector": type(self).__name__,
                    "protocol": self.PROTOCOL.value, "registered": False}
        info = definition.to_dict()
        info.update({"connector": type(self).__name__,
                     "protocol": self.PROTOCOL.value,
                     "retrieval_method": self.RETRIEVAL_METHOD,
                     "connector_version": self.CONNECTOR_VERSION,
                     "user_agent": self.policy.user_agent,
                     "robots_respected": self.policy.respect_robots,
                     "headless_browser_allowed": self.policy.allow_headless_browser,
                     "full_site_crawl_allowed": self.policy.allow_full_site_crawl})
        return info

    async def health_check(self) -> dict:
        """Reach the documented endpoint once and report what was measured."""
        probe_key = "search" if self.definition and self.definition.endpoints.get("search") else "base"
        url = ""
        try:
            url = self.endpoint(probe_key)
        except KeyError:
            url = (self.definition.endpoints.get("base") if self.definition else "") or ""
        if not url:
            return {"provider_id": self.provider_id, "status": ComponentHealth.UNAVAILABLE.value,
                    "reason": "NO_ENDPOINT_REGISTERED"}
        # A search endpoint that is probed without its required parameter answers
        # 400 "missing query", which is our malformed request, not the provider
        # blocking us: the probe must be a valid minimal request.
        probe_params = {"limit": 1, "rows": 1, "ps": 1, "c": 1}
        if probe_key == "search":
            probe_params["query"] = "*"
        started = time.time()
        try:
            outcome = await self.request(url, params=probe_params,
                                         kind="health", check_robots=True)
            status = outcome.status_code
        except (RobotsDisallowedError, ratelimit.RateLimitExhaustedError,
                httpx.HTTPError) as exc:
            self.last_error = {"reason": f"{type(exc).__name__}: {exc}", "url": redact_url(url)}
            return {"provider_id": self.provider_id,
                    "status": ComponentHealth.BLOCKED_EXTERNAL.value,
                    "job_status": JobStatus.BLOCKED_EXTERNAL.value,
                    "reason": type(exc).__name__, "detail": str(exc),
                    "http_status": None, "endpoint": redact_url(url),
                    "measured_at": datetime.now(timezone.utc).isoformat(),
                    "trace": self.trace[-3:]}
        healthy = status is not None and status < 400
        body_prefix = ""
        if outcome.response is not None:
            body_prefix = outcome.response.text[:400]
        captcha_like = bool(re.search(r"(just a moment|vérification de sécurité|captcha|"
                                      r"challenge-platform|cf-chl)", body_prefix, re.IGNORECASE))
        health = (ComponentHealth.READY if healthy and not captcha_like
                  else ComponentHealth.BLOCKED_EXTERNAL)
        result = {
            "provider_id": self.provider_id,
            "status": health.value,
            "http_status": status,
            "endpoint": redact_url(url),
            "elapsed_ms": int((time.time() - started) * 1000),
            "attempts": outcome.attempts,
            "measured_at": datetime.now(timezone.utc).isoformat(),
            "user_agent": self.policy.user_agent,
            "evidence": {"content_type": (outcome.response.headers.get("content-type")
                                          if outcome.response is not None else None),
                         "body_prefix": body_prefix[:200]},
        }
        if captcha_like:
            result.update({"rights_status": RightsStatus.CAPTCHA.value,
                           "acquisition_mode": AcquisitionMode.BLOCKED_AUTH.value,
                           "reason": "PROVIDER_ACCESS_CONTROL_INTERSTITIAL: the endpoint answers "
                                     "with a human-verification page; HCIS does not solve "
                                     "CAPTCHAs (gate A3)"})
        if not healthy and status in (401, 403):
            result.update({"job_status": JobStatus.BLOCKED_EXTERNAL.value,
                           "reason": result.get("reason") or f"HTTP_{status}"})
        if not healthy and status in (400, 405, 422) and not captcha_like:
            # The endpoint is alive and answered — it refused our request shape.
            # Labelling that BLOCKED_EXTERNAL would blame the provider for our own
            # probe and hide a client bug.
            result.update({"status": ComponentHealth.DEGRADED.value,
                           "reason": f"PROBE_REQUEST_REFUSED_HTTP_{status}",
                           "detail": body_prefix[:200]})
        return result

    async def search(self, query: dict) -> list[dict]:  # pragma: no cover - overridden
        raise NotImplementedError

    async def get_item(self, external_id: str) -> dict:  # pragma: no cover - overridden
        raise NotImplementedError

    def evaluate_rights(self, candidate: dict, *, raw_payload: dict | None = None,
                        robots_allowed: bool | None = None) -> RightsDecision:
        provider = self.definition.to_dict() if self.definition else None
        decision = classify_rights(
            candidate, provider=provider, raw_payload=raw_payload or candidate.get("raw"),
            robots_allowed=robots_allowed)
        if provider and provider.get("default_acquisition_mode") == AcquisitionMode.DISCOVERY_ONLY.value:
            decision = RightsDecision(
                decision.rights_status, decision.license, False, decision.analysis_allowed,
                decision.redistribution_allowed, decision.attribution_required,
                decision.policy_source,
                f"PROVIDER_DISCOVERY_ONLY_DEFAULT: {provider['provider_id']} is registered "
                f"DISCOVERY_ONLY (docs/25 §6); download is never auto-granted. {decision.reason}")
        candidate["rights_decision"] = decision_to_dict(decision)
        candidate["acquisition_mode"] = decision_to_mode_for(candidate, decision, provider)
        return decision

    async def get_rights(self, candidate: dict) -> RightsDecision:
        """Contract method: enrich with item-level metadata first, then decide."""
        await self._enrich_for_rights(candidate)
        robots_allowed = candidate.get("_robots_allowed")
        return self.evaluate_rights(candidate, robots_allowed=robots_allowed)

    async def _enrich_for_rights(self, candidate: dict) -> None:
        """Hook: connectors fetch full item/manifest metadata here when the search
        result does not carry enough rights information."""
        return None

    # ------------------------------------------------------------------ #
    # download
    # ------------------------------------------------------------------ #
    async def download(self, candidate: dict, target_path: str) -> dict:
        """Fetch one object into ``target_path`` — or refuse, explicitly.

        Order is fixed: rights decision → access control → robots → media-type and
        byte ceilings → write → hash. A candidate without an evaluated decision is
        refused even if its media URL looks open (gate A2).
        """
        decision = self._decision_from(candidate)
        assert_download_permitted(decision, candidate=candidate,
                                 provider=(self.definition.to_dict() if self.definition else None))
        media_url = candidate.get("media_url") or candidate.get("source_url")
        if not media_url:
            raise RightsRefusalError(
                "NO_MEDIA_URL:candidate carries no media address to fetch", decision,
                {"candidate_id": candidate.get("candidate_id")})
        robots_allowed = candidate.get("_robots_allowed")
        if robots_allowed is None:
            client = await self._ensure_client()
            verdict = await self.robots.check(client, media_url)
            robots_allowed = verdict.allowed
            candidate["_robots_verdict"] = verdict.to_dict()
            if not verdict.allowed:
                raise RobotsDisallowedError(
                    f"ROBOTS_DISALLOWED_AT_DOWNLOAD_TIME:{redact_url(media_url)}",
                    {"verdict": verdict.to_dict()})
        size_cap = self.policy.max_download_bytes
        data = await self._fetch_media(media_url, max_bytes=size_cap,
                                      expected_type=candidate.get("format"))
        content_type = (getattr(self, "_last_media_content_type", None) or "")
        mime = self.policy.check_media_type(content_type or _mime_hint(media_url))
        digest = hashlib.sha256(data).hexdigest()
        path = Path(target_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        # PHASE L3.2: bytes land on ``<name>.part`` and are renamed only once the size
        # on disk matches the size that was fetched.  Writing straight to the final name
        # meant that a process killed -- or a disk that filled -- mid-write left a file
        # that read as a completed acquisition, because the name was the only thing a
        # later reader had to go by.
        part = path.parent / (path.name + ".part")
        with part.open("wb") as fh:
            fh.write(data)
            fh.flush()
            import os
            os.fsync(fh.fileno())
        written = part.stat().st_size
        if written != len(data):
            raise RuntimeError(f"STAGED_SIZE_MISMATCH:{written}!={len(data)}")
        os.replace(part, path)
        provenance = self.build_provenance(candidate, decision, media_url, digest=digest,
                                          bytes_written=written, mime_type=mime)
        return {"status": "SUCCEEDED", "path": str(path), "sha256": digest,
                "size": written, "mime_type": mime,
                "rights_decision": decision_to_dict(decision),
                "provenance": provenance, "trace": self.trace[-8:],
                "robots": candidate.get("_robots_verdict")}

    async def _fetch_media(self, url: str, *, max_bytes: int,
                          expected_type: str | None = None) -> bytes:
        client = await self._ensure_client()
        outcome = await ratelimit.request(client, "GET", url, limiter=self.limiter, stream=True)
        response = outcome.response
        if response is None or response.status_code >= 400:
            status = response.status_code if response is not None else None
            raise httpx.HTTPError(
                f"HTTP {status} while fetching media {redact_url(url)}")
        declared = response.headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > max_bytes:
            await response.aclose()
            raise DownloadTooLargeError(
                f"CONTENT_LENGTH_TOO_LARGE:{declared}>{max_bytes}",
                {"url": redact_url(url)})
        buffer = bytearray()
        async for chunk in response.aiter_bytes():
            buffer.extend(chunk)
            if len(buffer) > max_bytes:
                await response.aclose()
                raise DownloadTooLargeError(
                    f"STREAM_EXCEEDED_CEILING:{len(buffer)}>{max_bytes}",
                    {"url": redact_url(url)})
        content_type = (response.headers.get("content-type") or "").split(";")[0].strip().lower()
        self._last_media_content_type = content_type
        await response.aclose()
        return bytes(buffer)

    def _decision_from(self, candidate: dict) -> RightsDecision | None:
        from hcis.acquisition.rights import dict_to_decision
        payload = candidate.get("rights_decision")
        if isinstance(payload, dict) and payload:
            return dict_to_decision(payload)
        if isinstance(payload, RightsDecision):
            return payload
        return None

    def build_provenance(self, candidate: dict, decision: RightsDecision, media_url: str,
                        *, digest: str, bytes_written: int, mime_type: str) -> dict:
        """Everything docs/24 §7 and §16 require, in one record."""
        definition = self.definition
        return {
            "provider": self.provider_id,
            "institution": getattr(definition, "institution", None) or candidate.get("institution"),
            "institutional_collection": candidate.get("institutional_collection"),
            "source_url": redact_url(media_url),
            "source_url_full": media_url,
            "landing_url": candidate.get("landing_url"),
            "persistent_identifier": candidate.get("persistent_identifier") or candidate.get("identifier"),
            "external_id": candidate.get("external_id"),
            "downloaded_at": datetime.now(timezone.utc).isoformat(),
            "rights": _decision_summary(decision),
            "retrieval_method": self.RETRIEVAL_METHOD,
            "retrieval_protocol": self.PROTOCOL.value,
            "connector": type(self).__name__,
            "connector_version": self.CONNECTOR_VERSION,
            "registry_version": getattr(definition, "connector_version", "1.0") if definition else "1.0",
            "original_metadata_snapshot": candidate.get("raw") or {
                k: candidate.get(k) for k in ("title", "creator", "date", "rights", "license")},
            "sha256": digest,
            "bytes": bytes_written,
            "mime_type": mime_type,
            "user_agent": self.policy.user_agent,
            "robots": candidate.get("_robots_verdict"),
            "request_trace": [
                {"url": t.get("url"), "status": t.get("status"), "attempts": t.get("attempts")}
                for t in self.trace[-8:]],
            "build_versions": build_versions(),
            "query_context": candidate.get("query_context"),
            "why_searched": candidate.get("why_searched"),
        }

    # ------------------------------------------------------------------ #
    # helpers used by mixins
    # ------------------------------------------------------------------ #
    def note(self, message: str) -> dict:
        entry = {"provider_id": self.provider_id, "note": message,
                 "at": datetime.now(timezone.utc).isoformat()}
        self.trace.append(entry)
        return entry


def _decision_summary(decision: RightsDecision) -> dict:
    return {"rights_status": decision.rights_status, "license": decision.license,
            "download_allowed": decision.download_allowed,
            "analysis_allowed": decision.analysis_allowed,
            "redistribution_allowed": decision.redistribution_allowed,
            "attribution_required": decision.attribution_required,
            "policy_source": decision.policy_source, "reason": decision.reason}


def decision_to_mode_for(candidate: dict, decision: RightsDecision, provider: dict | None) -> str:
    from hcis.acquisition.rights import decision_to_mode
    mode = decision_to_mode(decision,
                            provider_default_mode=(provider or {}).get("default_acquisition_mode"),
                            privacy_class=candidate.get("privacy_class"))
    return mode.value


__all__ = ["RestJsonConnectorBase", "normalize_candidate", "NORMALIZED_FIELDS", "lang_aware"]
