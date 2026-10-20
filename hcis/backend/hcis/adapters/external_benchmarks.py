"""External benchmark providers: CBDB / WHG / CHGIS / Seshat (+ Wikidata,
Wikimedia, LoC, Smithsonian).

Read-only by construction. EXTERNAL_BENCHMARK_ADAPTERS.md and docs/10 make the
rule explicit: "All external outputs are candidate/external, never HCIS verified
facts by default." Everything returned here is destined for
``hcis.domain.models_ext.ExternalCandidate`` -- a derived table -- carrying
``provider_id``, ``retrieved_at``, ``license``, upstream ids and provenance. This
module never writes a Claim, FactCandidate, Entity or Observation.

Two further constraints from the manifest:
``"vendor": false`` for every benchmark and "Do not make HCIS dependent on CBDB
for core entity creation" -- so there is no bulk fetch path here at all;
``max_records`` is a hard ceiling and a dataset dump request is refused with
``bulk_denied``.

Measured reachability from this machine (2026-10-05, honest descriptive UA, see
``hcis.adapters.http_policy.MEASURED_HOST_BEHAVIOUR``):

======================================  ==========  ==================================
endpoint                                 result      classification
======================================  ==========  ==================================
www.wikidata.org/w/api.php               200 JSON    AVAILABLE (search + entity)
query.wikidata.org/sparql                200 JSON    AVAILABLE (must pass LIMIT)
en.wikipedia.org/api/rest_v1             200 JSON    AVAILABLE
zh.wikisource.org                        200 HTML    AVAILABLE (robots-governed)
cbdb.fas.harvard.edu/cbdbapi/*           200 + 0 B   BLOCKED_EXTERNAL (empty body, 6 paths tried)
cbdb-api.zhashifang.org                  TLS error   BLOCKED_EXTERNAL
whg.petlibraries.org / .gazeteer.org /   TLS error   BLOCKED_EXTERNAL
  whg.library.pitt.edu / worldhistorical
  gazetteer.org
maps.cga.harvard.edu/chgis/              404         BLOCKED_EXTERNAL
cga.fas.harvard.edu                      TLS error   BLOCKED_EXTERNAL
seshatdatalab.org (+ /api/v1/datasets)   TLS error   BLOCKED_EXTERNAL
www.loc.gov (any path)                   403         BLOCKED_EXTERNAL
api.si.edu                               403         BLOCKED_EXTERNAL
======================================  ==========  ==================================

Blocked means *kept as an adapter and marked DEGRADED*, never worked around and
never silently replaced with cached data: ``health()`` returns
``BLOCKED_EXTERNAL`` with the exact evidence and ``search_*`` returns an empty
candidate list plus the reason, so callers degrade rather than crash. The
offline kill switch ``HCIS_ADAPTERS_DISABLE_NETWORK=1`` short-circuits all of
them, which is how the tests prove the core works with every benchmark
unreachable.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
from pathlib import Path
from typing import Any, Iterable

from hcis.adapters import http_policy
from hcis.adapters.contracts import AdapterHealth

__all__ = ["ExternalBenchmarkRegistry", "WikidataGazetteerProvider",
           "WikidataBiographyProvider", "CbdbBiographyProvider", "WhgGazetteerProvider",
           "ChgisGazetteerProvider", "SeshatHistoricalDatasetProvider",
           "LibraryOfCongressProvider", "SmithsonianProvider", "WikipediaRestProvider",
           "external_candidate_rows"]


def _now() -> _dt.datetime:
    return _dt.datetime.now(_dt.timezone.utc)


class _Provider:
    """Common plumbing: policy-mediated GETs, candidate-only output, hard
    record ceilings, licence capture, and a measured block reason per host."""

    provider_id = "generic"
    provider_kind = "generic"
    license = "unknown - capture per response and preserve attribution"
    base_url = ""
    endpoints: dict[str, str] = {}
    bulk_prohibited = True
    max_records = 25
    requires_api_key = False

    def __init__(self, *, policy: http_policy.HttpPolicy | None = None,
                 api_key_env: str | None = None, max_records: int | None = None,
                 enabled: bool | None = None) -> None:
        self.policy = policy or http_policy.get_policy()
        self.api_key_env = api_key_env or f"HCIS_{self.provider_id.upper()}_API_KEY"
        self.max_records = int(max_records or self.max_records)
        self.enabled = (not http_policy.network_disabled()) if enabled is None else bool(enabled)
        self.calls: list[dict] = []

    # -- helpers ----------------------------------------------------------- #
    def api_key(self) -> str | None:
        return os.environ.get(self.api_key_env) or None

    def _get(self, url: str, *, params: dict | None = None, allow_html: bool = False) -> dict:
        result = self.policy.request("GET", url, params=params,
                                     accept_status=(200,),
                                     allow_html_robots_check=allow_html)
        entry = result.as_dict()
        self.calls.append(entry)
        return {"ok": result.ok, "status_code": result.status_code, "blocked": result.blocked,
                "reason": result.reason, "json": result.json, "text": result.text,
                "headers": result.headers, "attempts": result.attempts,
                "elapsed_sec": result.elapsed_sec}

    def _envelope(self, *, query: Any, status: str, candidates: list[dict],
                  reason: str | None = None, raw_ref: str | None = None,
                  license_note: str | None = None) -> dict:
        return {"provider_id": self.provider_id, "provider_kind": self.provider_kind,
                "adapter": type(self).__name__, "query": query, "status": status,
                "ok": status == "OK", "blocked": None if status == "OK" else status,
                "reason": reason, "candidates": candidates[: self.max_records],
                "candidate_count": len(candidates),
                "returned_count": min(len(candidates), self.max_records),
                "truncated": len(candidates) > self.max_records,
                "retrieved_at": _now().isoformat(),
                "license": license_note or self.license,
                "epistemic_status": "EXTERNAL_CANDIDATE",
                "is_hcis_verified_fact": False,
                "may_be_used_as_truth": False,
                "provenance": {"base_url": self.base_url, "raw_ref": raw_ref,
                               "user_agent": self.policy.user_agent,
                               "policy": self.policy.health()["rate_per_sec"]},
                "bulk_denied": self.bulk_prohibited,
                "calls": list(self.calls)[-4:]}

    def _gate(self) -> dict | None:
        """Short-circuit reasons that do not need a socket."""
        if not self.enabled:
            return self._envelope(query=None, status="BLOCKED_DISABLED", candidates=[],
                                  reason="provider disabled by caller or HCIS_ADAPTERS_DISABLE_NETWORK=1")
        if http_policy.network_disabled():
            return self._envelope(query=None, status="BLOCKED_EXTERNAL", candidates=[],
                                  reason="offline kill switch HCIS_ADAPTERS_DISABLE_NETWORK=1")
        if self.requires_api_key and not self.api_key():
            return self._envelope(query=None, status="BLOCKED_AUTH", candidates=[],
                                  reason=f"no API key in env {self.api_key_env}; never bypassed")
        return None

    # -- contract ---------------------------------------------------------- #
    def search_place(self, query: str, time_context: dict | None = None) -> dict:
        raise NotImplementedError

    def search_person(self, query: str, context: dict | None = None) -> dict:
        raise NotImplementedError

    def describe_dataset(self, dataset_id: str) -> dict:
        raise NotImplementedError

    def health(self) -> AdapterHealth:
        verdict = http_policy.host_verdict(self.base_url) if self.base_url else None
        detail = {
            "provider_id": self.provider_id, "kind": self.provider_kind,
            "base_url": self.base_url, "endpoints": self.endpoints,
            "license": self.license, "max_records": self.max_records,
            "bulk_prohibited": self.bulk_prohibited,
            "requires_api_key": self.requires_api_key,
            "api_key_present": bool(self.api_key()) if self.requires_api_key else None,
            "enabled": self.enabled, "offline_switch": http_policy.network_disabled(),
            "measured": verdict, "recent_calls": self.calls[-3:],
        }
        text = json.dumps(detail, ensure_ascii=False, sort_keys=True)[:900]
        if not self.enabled:
            return AdapterHealth(status="BLOCKED_EXTERNAL", version=self.provider_id,
                                 detail=f"disabled by configuration. {text}")
        if http_policy.network_disabled():
            return AdapterHealth(status="BLOCKED_EXTERNAL", version=self.provider_id,
                                 detail=f"offline kill switch on; no request attempted. {text}")
        if verdict:
            status = verdict["verdict"]
            if status == "BLOCKED_EXTERNAL":
                return AdapterHealth(status="BLOCKED_EXTERNAL", version=self.provider_id,
                                     detail=f"measured block: {verdict['evidence']}. "
                                            f"{verdict['action']}. {text}")
            return AdapterHealth(status="READY", version=self.provider_id,
                                 detail=f"measured allowed with honest UA: {verdict['evidence']}. {text}")
        if self.requires_api_key and not self.api_key():
            return AdapterHealth(status="BLOCKED_EXTERNAL", version=self.provider_id,
                                 detail=f"needs API key env {self.api_key_env}. {text}")
        return AdapterHealth(status="CODE_READY", version=self.provider_id,
                             detail=f"endpoint configured, reachability not yet measured. {text}")


# --------------------------------------------------------------------------- #
# Wikidata -- the one benchmark that is actually reachable from here
# --------------------------------------------------------------------------- #
class WikidataGazetteerProvider(_Provider):
    """``ExternalGazetteerProvider.search_place(query, time_context=None)``.

    Uses the MediaWiki action API (measured 200 with the honest UA) because
    ``query.wikidata.org`` SPARQL is reachable but returns megabytes unless the
    query carries a LIMIT. Returns historical names, ``valid_time`` claims
    (P571/P576/P1317 and P2299-style start/end qualifiers), coordinates and the
    parent administrative unit -- and, critically, marks every geometry
    ``coordinate_status="MODERN_ONLY"`` because Wikidata is a modern KB and
    THIRD_PARTY_ADAPTER_MAP forbids assuming modern coordinates are valid for a
    historical period.
    """

    provider_id = "wikidata"
    provider_kind = "gazetteer"
    license = "CC0 (Wikidata); P1435/P577 statements carry their own references"
    base_url = "https://www.wikidata.org"
    endpoints = {"search": "/w/api.php?action=wbsearchentities",
                 "entities": "/w/api.php?action=wbgetentities",
                 "sparql": "https://query.wikidata.org/sparql"}
    max_records = 15

    def search_place(self, query: str, time_context: dict | None = None) -> dict:
        gate = self._gate()
        if gate:
            return dict(gate, query=query, time_context=time_context)
        search = self._get(f"{self.base_url}/w/api.php", params={
            "action": "wbsearchentities", "search": query, "language": "zh",
            "uselang": "en", "format": "json", "limit": self.max_records, "type": "item"})
        if not search["ok"]:
            return self._envelope(query=query, status=search["blocked"] or "BLOCKED_UNAVAILABLE",
                                  candidates=[], reason=search["reason"],
                                  raw_ref=self.endpoints["search"])
        items = (search["json"] or {}).get("search", []) or []
        ids = [i.get("id") for i in items if i.get("id")]
        detail: dict = {}
        if ids:
            got = self._get(f"{self.base_url}/w/api.php", params={
                "action": "wbgetentities", "ids": "|".join(ids[: self.max_records]),
                "props": "labels|aliases|claims|sitelinks|descriptions",
                "languages": "zh|zh-cn|zh-hant|en|la", "format": "json"})
            if got["ok"]:
                detail = (got["json"] or {}).get("entities", {}) or {}
        candidates = []
        for item in items:
            eid = item.get("id")
            ent = detail.get(eid, {}) if eid else {}
            claims = ent.get("claims", {}) or {}
            labels = {lang: v.get("value") for lang, v in (ent.get("labels") or {}).items()}
            aliases = []
            for lang, values in (ent.get("aliases") or {}).items():
                aliases.extend({"name": v.get("value"), "language": lang} for v in values)
            candidates.append({
                "external_id": eid, "upstream_uri": f"https://www.wikidata.org/wiki/{eid}",
                "label": item.get("label") or labels.get("zh") or labels.get("en"),
                "description": item.get("description") or (ent.get("descriptions") or {}).get(
                    "zh", {}).get("value"),
                "historical_names": ([{"name": item.get("label"), "source": "wikidata_search"}]
                                     if item.get("label") else []) + aliases,
                "valid_time": _wikidata_time(claims),
                "geometry": _wikidata_coord(claims),
                "coordinate_status": "MODERN_ONLY",
                "geometry_warning": "Wikidata coordinates are modern-derived; they are NOT asserted to be "
                                    "valid for the query period. Cross-check against a historical gazetteer "
                                    "(WHG/CHGIS) before making a spatial claim.",
                "parent_admin": _wikidata_parents(claims),
                "instance_of": [_q(c) for c in _claims_values(claims, "P31")],
                "part_of": [_q(c) for c in _claims_values(claims, "P131")],
                "site_links": {k: v.get("title") for k, v in (ent.get("sitelinks") or {}).items()},
                "provider_id": self.provider_id, "provider_kind": self.provider_kind,
                "license": self.license, "epistemic_status": "EXTERNAL_CANDIDATE",
                "is_hcis_verified_fact": False,
            })
        return self._envelope(query=query, status="OK", candidates=candidates,
                              raw_ref=f"{self.endpoints['search']}?search={query!r}",
                              license_note=f"{self.license}; retrieved_at {_now().isoformat()}",
                              reason=None)

    def search_person(self, query: str, context: dict | None = None) -> dict:
        gate = self._gate()
        if gate:
            return dict(gate, query=query)
        search = self._get(f"{self.base_url}/w/api.php", params={
            "action": "wbsearchentities", "search": query, "language": "zh",
            "uselang": "en", "format": "json", "limit": self.max_records, "type": "item"})
        if not search["ok"]:
            return self._envelope(query=query, status=search["blocked"] or "BLOCKED_UNAVAILABLE",
                                  candidates=[], reason=search["reason"])
        out = []
        for item in (search["json"] or {}).get("search", []) or []:
            out.append({"external_id": item.get("id"), "label": item.get("label"),
                        "description": item.get("description"), "aliases": [],
                        "time": None, "places": [], "offices": [],
                        "provider_id": self.provider_id, "provider_kind": "biography",
                        "license": self.license, "epistemic_status": "EXTERNAL_CANDIDATE",
                        "is_hcis_verified_fact": False, "note": "shallow search hit"})
        return self._envelope(query=query, status="OK", candidates=out)

    def describe_dataset(self, dataset_id: str) -> dict:
        return self._envelope(query=dataset_id, status="UNSUPPORTED", candidates=[],
                              reason="Wikidata is a KB, not a variable dataset; use the Seshat provider")


def _claims_values(claims: dict, prop: str) -> list[Any]:
    entry = claims.get(prop)
    if not entry:
        return []
    values = []
    for statement in entry if isinstance(entry, list) else [entry]:
        mainsnak = (statement or {}).get("mainsnak", {}) or {}
        datavalue = mainsnak.get("datavalue") or {}
        values.append(datavalue.get("value"))
    return [v for v in values if v is not None]


def _q(value: Any) -> Any:
    if isinstance(value, dict) and value.get("id"):
        return value["id"]
    return value


def _wikidata_time(claims: dict) -> dict:
    """Carry the *upstream* time claims; do not infer a validity window we were
    not given. Missing valid_time is reported as unknown, not as all-time."""
    start = _claims_values(claims, "P571") or _claims_values(claims, "P1317")
    end = _claims_values(claims, "P576")
    out = {"created": start[:2], "dissolved": end[:2], "source": "wikidata P571/P1317/P576",
           "confidence": "upstream_unreviewed"}
    if not start and not end:
        out["valid_time_unknown"] = True
    return out


def _wikidata_coord(claims: dict) -> dict | None:
    for value in _claims_values(claims, "P625"):
        if isinstance(value, dict) and "latitude" in value:
            return {"latitude": value.get("latitude"), "longitude": value.get("longitude"),
                    "precision": value.get("precision"), "globe": value.get("globe"),
                    "projection_authority": "wikidata_modern"}
    return None


def _wikidata_parents(claims: dict) -> list[dict]:
    out = []
    for prop, label in (("P131", "located in the administrative territorial entity"),
                        ("P150", "contains administrative territorial entity"),
                        ("P1376", "capital of")):
        for value in _claims_values(claims, prop):
            out.append({"relation": prop, "relation_label": label, "qid": _q(value)})
    return out


class WikipediaRestProvider(WikidataGazetteerProvider):
    """Wikimedia REST front door, for source-text and label lookups.

    Measured: 403 for a browser-spoofing UA and for no UA, 200 for the honest
    descriptive UA. Throttled because rapid sequential requests also 403.
    """

    provider_id = "wikimedia_rest"
    provider_kind = "biography"
    base_url = "https://en.wikipedia.org"
    license = "CC BY-SA 4.0 (Wikipedia); attribute per page"
    endpoints = {"summary": "/api/rest_v1/page/summary/{title}"}

    def search_person(self, query: str, context: dict | None = None) -> dict:
        gate = self._gate()
        if gate:
            return dict(gate, query=query)
        title = str(query or "").strip().replace(" ", "_")
        url = f"{self.base_url}/api/rest_v1/page/summary/{title}"
        got = self._get(url, allow_html=False)
        if not got["ok"]:
            return self._envelope(query=query, status=got["blocked"] or "BLOCKED_UNAVAILABLE",
                                  candidates=[], reason=got["reason"], raw_ref=url)
        body = got["json"] or {}
        candidates = [{
            "external_id": body.get("pageid"), "label": body.get("title") or title,
            "aliases": [body.get("displaytitle")] if body.get("displaytitle") else [],
            "description": body.get("description"), "extract": body.get("extract"),
            "time": None, "places": [], "offices": [],
            "upstream_uri": (body.get("content_urls") or {}).get("desktop", {}).get("page"),
            "license": body.get("license", {}).get("attribution", {}).get("licenseName", self.license)
            if isinstance(body.get("license"), dict) else self.license,
            "provider_id": self.provider_id, "epistemic_status": "EXTERNAL_CANDIDATE",
            "is_hcis_verified_fact": False,
        }] if body else []
        return self._envelope(query=query, status="OK", candidates=candidates, raw_ref=url)

    def search_place(self, query: str, time_context: dict | None = None) -> dict:
        return self.search_person(query, {"time_context": time_context})


# --------------------------------------------------------------------------- #
# the blocked ones: kept as adapters, honestly reported
# --------------------------------------------------------------------------- #
class CbdbBiographyProvider(_Provider):
    """CBDB-like ``ExternalBiographyProvider``.

    Measured from this host: ``cbdb-api.zhashifang.org`` fails TLS
    (``UNEXPECTED_EOF_WHILE_READING``) and every ``cbdb.fas.harvard.edu/cbdbapi/*``
    path tried (``api/person?id=``, ``api/person/<id>``, ``api/index.json``,
    ``api/``, ``api/people?chinese_name=``, ``generators.php``) returned HTTP 200
    with **0 bytes** and no content type -- an empty upstream response, not data.
    The adapter therefore reports BLOCKED_EXTERNAL and the pipeline continues
    without it; per the manifest HCIS core entity creation must never depend on
    CBDB.
    """

    provider_id = "cbdb"
    provider_kind = "biography"
    license = "CC BY-NC-SA 4.0 (Harvard China History Program / CBDB); do not redistribute bulk data"
    base_url = "https://cbdb.fas.harvard.edu"
    endpoints = {"person": "/cbdbapi/api/person", "person_by_id": "/cbdbapi/api/person/{id}",
                 "search": "/cbdbapi/api/people", "alt_host": "https://cbdb-api.zhashifang.org/api/v0/person/{id}"}
    max_records = 20

    def search_person(self, query: str, context: dict | None = None) -> dict:
        gate = self._gate()
        if gate:
            return dict(gate, query=query, context=context)
        params = {"q": query, "format": "json", "limit": self.max_records}
        if context:
            for key in ("dynasty", "last_name", "given_name", "year", "year_from", "year_to"):
                if context.get(key):
                    params[key] = context[key]
        got = self._get(f"{self.base_url}/cbdbapi/api/person", params=params)
        if not got["ok"]:
            return self._envelope(query=query, status=got["blocked"] or "BLOCKED_UNAVAILABLE",
                                  candidates=[], reason=got["reason"] or "CBDB unreachable from this network")
        body = got["json"]
        if not body:
            return self._envelope(
                query=query, status="BLOCKED_EXTERNAL", candidates=[],
                reason=f"HTTP {got['status_code']} with an empty body ({len(got['text'] or '')} bytes) and "
                       f"content-type {got['headers'].get('content-type')!r}: upstream returned no data. "
                       f"Recorded as measured on 2026-10-05 across 6 CBDB paths.",
                raw_ref=got.get("url"))
        rows = body if isinstance(body, list) else (body.get("results") or body.get("persons") or [])
        candidates = [self._candidate(row) for row in rows][: self.max_records]
        return self._envelope(query=query, status="OK", candidates=candidates)

    def _candidate(self, row: dict) -> dict:
        return {
            "external_id": row.get("person_id") or row.get("c_personid") or row.get("id"),
            "label": row.get("name_py") or row.get("c_name_zy") or row.get("name"),
            "aliases": [{"name": row.get("c_name_zy"), "kind": "original"},
                        {"name": row.get("name_py"), "kind": "romanised"}],
            "time": {"birth_year": row.get("c_birthyear"), "death_year": row.get("c_deathyear"),
                     "dynasty": row.get("dynasty")},
            "places": [{"name": row.get("c_index_place"), "kind": "registered_place"},
                       {"name": row.get("c_index_birthplace"), "kind": "birthplace"}],
            "offices": row.get("offices") or row.get("c_office") or [],
            "sources": row.get("sources") or row.get("c_source") or [],
            "provider_id": self.provider_id, "provider_kind": self.provider_kind,
            "license": self.license, "epistemic_status": "EXTERNAL_CANDIDATE",
            "is_hcis_verified_fact": False,
            "attribution": "China Biographical Database, Harvard University",
        }

    def describe_dataset(self, dataset_id: str) -> dict:
        return self._envelope(query=dataset_id, status="BLOCKED_EXTERNAL", candidates=[],
                              reason="bulk dataset description not available and bulk download is "
                                     "prohibited (manifest: vendor=false)")


class WhgGazetteerProvider(_Provider):
    """WHG-like ``ExternalGazetteerProvider``.

    Measured: TLS ``UNEXPECTED_EOF_WHILE_READING`` for ``whg.petlibraries.org``,
    ``whg.gazeteer.org``, ``whg.library.pitt.edu`` and
    ``worldhistoricalgazetteer.org`` from this host -- the connection never
    completes, so no HTTP status exists. BLOCKED_EXTERNAL, no workaround.
    """

    provider_id = "whg"
    provider_kind = "gazetteer"
    license = "CC BY 4.0 (World Historical Gazetteer, Penn); preserve attribution"
    base_url = "https://whg.petlibraries.org"
    endpoints = {"place": "/api/places/{id}", "search": "/api/search"}
    max_records = 15

    def search_place(self, query: str, time_context: dict | None = None) -> dict:
        gate = self._gate()
        if gate:
            return dict(gate, query=query, time_context=time_context)
        got = self._get(f"{self.base_url}/api/search",
                        params={"q": query, "rows": self.max_records, "outputformat": "json"})
        status = "OK" if got["ok"] else (got["blocked"] or "BLOCKED_EXTERNAL")
        rows = []
        if got["ok"] and got["json"]:
            data = got["json"]
            docs = data.get("docs") or data.get("response", {}).get("docs") or data.get("results") or []
            rows = [self._candidate(d) for d in docs[: self.max_records]]
        return self._envelope(query=query, status=status, candidates=rows,
                              reason=None if status == "OK" else
                              (got["reason"] or "measured TLS ConnectError from this host; no HTTP status"),
                              time_context=time_context) if status != "OK" else \
            self._envelope(query=query, status=status, candidates=rows)

    def _candidate(self, doc: dict) -> dict:
        return {"external_id": doc.get("id") or doc.get("wid"),
                "label": doc.get("name") or doc.get("geonname"),
                "historical_names": doc.get("names") or [],
                "valid_time": {"start": doc.get("beginyear"), "end": doc.get("endyear"),
                               "source": "whg"},
                "geometry": doc.get("geometry") or doc.get("wkt"),
                "parent_admin": doc.get("parents") or doc.get("adm1name"),
                "provider_id": self.provider_id, "license": self.license,
                "epistemic_status": "EXTERNAL_CANDIDATE", "is_hcis_verified_fact": False,
                "attribution": "World Historical Gazetteer, University of Pennsylvania"}

    def search_person(self, query: str, context: dict | None = None) -> dict:
        return self._envelope(query=query, status="UNSUPPORTED", candidates=[],
                              reason="WHG is a gazetteer, not a biography source")


class ChgisGazetteerProvider(WhgGazetteerProvider):
    """CHGIS: optional external benchmark for historical Chinese geography.

    Measured: ``maps.cga.harvard.edu/chgis/`` -> HTTP 404, ``cga.fas.harvard.edu``
    -> TLS ConnectError. Manifest rule: "Do not redistribute; keep as optional
    user-provided/external dataset" -- so nothing is vendored and a local user
    export is the supported route (``local_dataset_path``).
    """

    provider_id = "chgis"
    base_url = "https://maps.cga.harvard.edu"
    license = "CHGIS data licence (Harvard Yenching): attribution required, redistribution restricted"
    endpoints = {"root": "/chgis/", "place_names": "/chgis/external/chgis_places.json"}

    def __init__(self, *args, local_dataset_path: str | Path | None = None, **kw) -> None:
        super().__init__(*args, **kw)
        self.local_dataset_path = Path(local_dataset_path) if local_dataset_path else \
            (Path(os.environ["HCIS_CHGIS_PATH"]) if os.environ.get("HCIS_CHGIS_PATH") else None)

    def search_place(self, query: str, time_context: dict | None = None) -> dict:
        if self.local_dataset_path and self.local_dataset_path.is_file():
            rows = _read_local_rows(self.local_dataset_path)[: self.max_records]
            matched = [r for r in rows if query in json.dumps(r, ensure_ascii=False)]
            return self._envelope(query=query, status="OK",
                                  candidates=[{**self._candidate(r), "retrieved_from": "local_user_export"}
                                              for r in matched],
                                  reason="served from the user's own CHGIS export; nothing downloaded, "
                                         "nothing redistributed")
        gate = self._gate()
        if gate:
            return dict(gate, query=query, time_context=time_context)
        got = self._get(f"{self.base_url}/chgis/external/chgis_places.json", params={"q": query})
        return self._envelope(query=query,
                              status="OK" if got["ok"] and got["json"] else
                              (got["blocked"] or "BLOCKED_EXTERNAL"),
                              candidates=[self._candidate(r) for r in (got["json"] or [])][: self.max_records]
                              if got["ok"] else [],
                              reason=None if got["ok"] else (
                                  got["reason"] or "measured 404 on maps.cga.harvard.edu/chgis/ and TLS "
                                                   "ConnectError on cga.fas.harvard.edu"))


class SeshatHistoricalDatasetProvider(_Provider):
    """Seshat-like ``ExternalHistoricalDatasetProvider.describe_dataset``.

    Returns *variable definitions, time/place coverage, values with uncertainty,
    source provenance and licence* -- never an HCIS fact. Measured:
    ``seshatdatalab.org`` and ``seshatdatalab.org/api/v1/datasets`` both fail TLS
    from this host. docs/10 also treats Seshat as a V2/V3 methodology benchmark,
    not an RC0 truth store.
    """

    provider_id = "seshat"
    provider_kind = "historical_dataset"
    license = "Seshat Global History Databank: dataset-specific licence; cite per variable"
    base_url = "https://seshatdatalab.org"
    endpoints = {"variables": "/api/v1/variables", "dataset": "/api/v1/datasets/{id}",
                 "sql_alt": "https://seshatdatasafe.uconn.edu/sql/"}
    max_records = 50

    def describe_dataset(self, dataset_id: str) -> dict:
        gate = self._gate()
        if gate:
            return dict(gate, query=dataset_id)
        got = self._get(f"{self.base_url}/api/v1/datasets/{dataset_id}", params={"format": "json"})
        if not got["ok"] or not got["json"]:
            return self._envelope(
                query=dataset_id, status="BLOCKED_EXTERNAL" if not got["ok"] else "EMPTY_RESPONSE",
                candidates=[],
                reason=got["reason"] or "measured TLS ConnectError on seshatdatalab.org from this host; "
                                        "Seshat remains a V2/V3 benchmark, RC0 does not depend on it")
        body = got["json"]
        return self._envelope(query=dataset_id, status="OK", candidates=[{
            "external_id": dataset_id, "variable_definitions": body.get("variables") or [],
            "time_coverage": body.get("time_coverage") or body.get("dates"),
            "place_coverage": body.get("place_coverage") or body.get("polities"),
            "values": body.get("rows") or body.get("values") or [],
            "uncertainty": body.get("uncertainty") or {"basis": "not_reported_by_upstream"},
            "source_provenance": body.get("provenance") or body.get("sources") or [],
            "license": body.get("license") or self.license,
            "epistemic_status": "EXTERNAL_CANDIDATE", "is_hcis_verified_fact": False}],
            raw_ref=f"{self.endpoints['dataset'].format(id=dataset_id)}")

    def search_person(self, query: str, context: dict | None = None) -> dict:
        return self._envelope(query=query, status="UNSUPPORTED", candidates=[])

    def search_place(self, query: str, time_context: dict | None = None) -> dict:
        return self._envelope(query=query, status="UNSUPPORTED", candidates=[])


class LibraryOfCongressProvider(_Provider):
    """Measured: HTTP 403 from ``www.loc.gov`` for every User-Agent including the
    honest descriptive one (5,939-byte denial body). Recorded as
    ``BLOCKED_EXTERNAL``. No UA rotation, no proxy, no retry-as-different-client:
    docs/16 forbids bypassing an access control, so the feature stays DEGRADED."""

    provider_id = "loc"
    provider_kind = "biography"
    base_url = "https://www.loc.gov"
    license = "US Library of Congress: most content unrestricted; catalogue API terms apply"
    endpoints = {"search": "/search/?fo=json", "authorities": "/authors/?fo=json"}

    def search_person(self, query: str, context: dict | None = None) -> dict:
        gate = self._gate()
        if gate:
            return dict(gate, query=query)
        got = self._get(f"{self.base_url}/search/", params={"q": query, "fo": "json", "c": 12})
        return self._envelope(query=query, status="OK" if got["ok"] and got["json"] else
                              (got["blocked"] or "BLOCKED_EXTERNAL"),
                              candidates=[] if not got["ok"] else
                              [self._row(r) for r in (got["json"] or {}).get("results", [])][: self.max_records],
                              reason=got["reason"] or "measured 403 for every UA from this network")

    def _row(self, raw: dict) -> dict:
        return {"external_id": raw.get("id"), "label": raw.get("title"),
                "provider_id": self.provider_id, "epistemic_status": "EXTERNAL_CANDIDATE",
                "is_hcis_verified_fact": False}


class SmithsonianProvider(LibraryOfCongressProvider):
    """Measured: HTTP 403 from ``api.si.edu`` for every UA. Same policy: record,
    do not circumvent, keep the adapter, mark DEGRADED."""

    provider_id = "smithsonian"
    base_url = "https://api.si.edu"
    license = "Smithsonian Terms of Use; open-access records are CC0 where marked"
    requires_api_key = True
    endpoints = {"search": "/openaccess/api/v1.0/search", "content": "/openaccess/api/v1.0/content"}

    def search_person(self, query: str, context: dict | None = None) -> dict:
        gate = self._gate()
        if gate:
            return dict(gate, query=query)
        got = self._get(f"{self.base_url}/openaccess/api/v1.0/search",
                        params={"q": query, "rows": 12, "api_key": self.api_key()})
        return self._envelope(query=query, status="OK" if got["ok"] and got["json"] else
                              (got["blocked"] or "BLOCKED_EXTERNAL"), candidates=[],
                              reason=got["reason"] or "measured 403 from this network regardless of UA")


# --------------------------------------------------------------------------- #
# registry + persistence bridge
# --------------------------------------------------------------------------- #
class ExternalBenchmarkRegistry:
    """Holds every benchmark, reports measured health, and answers
    "does the core still work without you?" with yes."""

    def __init__(self, providers: Iterable[_Provider] | None = None, *,
                 policy: http_policy.HttpPolicy | None = None) -> None:
        self.policy = policy or http_policy.get_policy()
        self.providers: list[_Provider] = list(providers) if providers is not None else [
            WikidataGazetteerProvider(policy=self.policy),
            WikipediaRestProvider(policy=self.policy),
            CbdbBiographyProvider(policy=self.policy),
            WhgGazetteerProvider(policy=self.policy),
            ChgisGazetteerProvider(policy=self.policy),
            SeshatHistoricalDatasetProvider(policy=self.policy),
            LibraryOfCongressProvider(policy=self.policy),
            SmithsonianProvider(policy=self.policy),
        ]

    def by_id(self, provider_id: str) -> _Provider | None:
        return next((p for p in self.providers if p.provider_id == provider_id), None)

    def health_all(self) -> dict:
        out = {}
        for p in self.providers:
            h = p.health()
            out[p.provider_id] = {"kind": p.provider_kind, "status": h.status,
                                 "version": h.version, "detail": h.detail,
                                 "license": p.license, "bulk_prohibited": p.bulk_prohibited,
                                 "max_records": p.max_records}
        return {"providers": out, "network_disabled": http_policy.network_disabled(),
                "available": sorted(k for k, v in out.items() if v["status"] == "READY"),
                "blocked_external": sorted(k for k, v in out.items()
                                           if v["status"] == "BLOCKED_EXTERNAL"),
                "core_depends_on_any_external": False,
                "policy": {"user_agent": self.policy.user_agent,
                           "never_bypass": list(http_policy.NEVER_BYPASS_STATUS.values()),
                           "measured_hosts": http_policy.MEASURED_HOST_BEHAVIOUR}}

    def search_place(self, query: str, time_context: dict | None = None,
                     provider_ids: list[str] | None = None) -> dict:
        return self._fanout("search_place", query, time_context, provider_ids)

    def search_person(self, query: str, context: dict | None = None,
                      provider_ids: list[str] | None = None) -> dict:
        return self._fanout("search_person", query, context, provider_ids)

    def describe_dataset(self, dataset_id: str, provider_ids: list[str] | None = None) -> dict:
        return self._fanout("describe_dataset", dataset_id, None, provider_ids)

    def _fanout(self, method: str, arg: Any, second: Any, provider_ids: list[str] | None) -> dict:
        results = {}
        all_candidates: list[dict] = []
        for p in self.providers:
            if provider_ids and p.provider_id not in provider_ids:
                continue
            fn = getattr(p, method, None)
            if fn is None:
                continue
            try:
                res = fn(arg, second) if method != "describe_dataset" else fn(arg)
            except Exception as exc:  # a dead benchmark must never break a run
                res = {"provider_id": p.provider_id, "status": "ADAPTER_ERROR", "candidates": [],
                       "reason": f"{type(exc).__name__}: {str(exc)[:200]}"}
            results[p.provider_id] = res
            all_candidates.extend(res.get("candidates") or [])
        return {"method": method, "query": arg, "providers": results,
                "candidates": all_candidates, "candidate_count": len(all_candidates),
                "ok": any(r.get("ok") for r in results.values()),
                "epistemic_status": "EXTERNAL_CANDIDATE",
                "is_hcis_verified_fact": False}


def external_candidate_rows(result: dict, *, hcis_ref: str | None = None,
                           match_confidence: float = 0.0) -> list[dict]:
    """Candidate dicts -> ``ExternalCandidate`` row payloads (provider,
    retrieved_at, licence, upstream ids) without touching a truth table."""
    rows: list[dict] = []
    for cand in result.get("candidates") or []:
        retrieved = result.get("retrieved_at")
        retrieved_at = _dt.datetime.fromisoformat(retrieved) if isinstance(retrieved, str) else _now()
        payload = dict(cand)
        rows.append({
            "id": "extcand:" + hashlib.sha256(json.dumps(
                [result.get("provider_id"), payload.get("external_id"), hcis_ref],
                ensure_ascii=False, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:20],
            "provider_id": result.get("provider_id") or payload.get("provider_id") or "unknown",
            "provider_kind": result.get("provider_kind") or payload.get("provider_kind")
            or result.get("provider_id", "unknown"),
            "external_id": str(payload.get("external_id") or payload.get("wid") or "") or None,
            "kind": result.get("provider_kind") or "candidate",
            "label": payload.get("label"),
            "payload_json": payload,
            "license": result.get("license") or payload.get("license"),
            "provenance_json": {"retrieved_at": retrieved, "query": result.get("query"),
                                "provenance": result.get("provenance"),
                                "upstream_uri": payload.get("upstream_uri"),
                                "attribution": payload.get("attribution"),
                                "adapter": result.get("adapter"),
                                "status": result.get("status")},
            "retrieved_at": retrieved_at,
            "hcis_ref": hcis_ref,
            "match_confidence": float(match_confidence),
        })
    return rows


def persist_external_candidates(session, rows: list[dict]) -> int:
    """Write ONLY to the derived ``external_candidates`` table.

    Idempotent by row id: re-running the same query is a re-fetch, not a second
    piece of evidence, and the ids are content-derived — a duplicate INSERT would
    both raise and inflate the candidate count the UI shows.
    """
    from hcis.domain.models_ext import ExternalCandidate

    added = 0
    for row in rows:
        if row.get("id") and session.get(ExternalCandidate, row["id"]) is not None:
            continue
        session.add(ExternalCandidate(**row))
        added += 1
    session.commit()
    return added


def _read_local_rows(path: Path) -> list[dict]:
    text = path.read_text(encoding="utf-8", errors="replace")
    stripped = text.lstrip()
    if stripped[:1] in ("[", "{"):
        data = json.loads(text) if stripped[:1] == "[" else None
        return data if isinstance(data, list) else [data or {}]
    import csv as _csv
    import io

    sep = "\t" if "\t" in text.splitlines()[0] else ","
    return [dict(r) for r in _csv.DictReader(io.StringIO(text), delimiter=sep)]
