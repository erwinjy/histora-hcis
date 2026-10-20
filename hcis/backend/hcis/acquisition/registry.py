"""Official source registry (docs/24 §4, docs/25, docs/26, gate A0).

The registry is the answer to "which institutions may HCIS talk to, how, and
under what conduct rules". Each entry carries everything a later audit needs to
reconstruct the decision: institution and jurisdiction, connector class and
protocol stack, endpoints, auth requirement, published rate limits, rights policy
URL, default acquisition mode, languages, source categories, connector version
and the last date the interface was *verified by measurement*.

Two rules are structural here, not aspirational:

* ``sinica_ihp`` defaults to ``DISCOVERY_ONLY`` (docs/25 §6). Its systems have
  different licensing models and no bulk-download grant, so a permissive rights
  string on one record can never promote the provider — ``rights.decision_to_mode``
  respects this provider default.
* The verified status is data, not opinion. Entries that could not be reached
  keep ``BLOCKED_EXTERNAL`` plus the measured HTTP status and timestamp; they are
  neither deleted nor silently downgraded to "no results".

The bundle ships ``config/source_provider_registry.json``; it is read when
present (env ``HCIS_PROVIDER_REGISTRY`` overrides) so an operator can add a
provider without touching code, and the built-in definitions below are the
fallback the tests rely on.
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from hcis.core.enums import AcquisitionMode
from hcis.core.enums_ext import (
    ComponentHealth, ConnectorProtocol, JobStatus, PROTOCOL_PRIORITY, ProviderStatus,
    RightsStatus,
)
from hcis.core.versions import build_versions

REGISTRY_VERSION = "1.1"
BUNDLE_REGISTRY_RELPATH = Path("spec_extracted/HCIS_RC0_FINAL_ARCHITECTURE_FREEZE_BUNDLE_v1.7"
                              "/config/source_provider_registry.json")
ENV_REGISTRY_PATH = "HCIS_PROVIDER_REGISTRY"
ENV_EUROPEANA_WSKEY = "HCIS_EUROPEANA_WSKEY"
ENV_SI_API_KEY = "HCIS_SMITHSONIAN_API_KEY"
ENV_NPM_API_KEY = "HCIS_NPM_API_KEY"

# Today's measured reality on this network (2026-10-05, see
# .scratch/acquisition/acquisition_evidence.json). These are *observations*, not
# code failures: a provider blocked here stays implemented and reports the block.
MEASURED_BASELINE: dict[str, dict[str, Any]] = {
    "loc_us": {"status": ProviderStatus.BLOCKED_PRIVACY_POLICY.value,
               "health": ComponentHealth.BLOCKED_EXTERNAL.value,
               "http_status": 403,
               "detail": "www.loc.gov search/collections JSON API returns an HTTP 403 "
                         "Cloudflare 'Just a moment...' challenge to the honest client UA; "
                         "root HTML page returns 200. Bypassing the challenge is forbidden "
                         "(gate A3), so the connector reports BLOCKED_EXTERNAL.",
               "measured_at": "2026-10-05T03:03:32Z"},
    "smithsonian_oa": {"status": ProviderStatus.AUTH_ERROR.value,
                       "health": ComponentHealth.BLOCKED_EXTERNAL.value,
                       "http_status": 403,
                       "detail": "api.si.edu answers HTTP 403 {'error': {'code': "
                                 "'API_KEY_INVALID'}}: reachable, but requires credentials "
                                 "this installation does not hold.",
                       "measured_at": "2026-10-05T03:03:36Z"},
    "npm_tw": {"status": ProviderStatus.UNAVAILABLE.value,
               "health": ComponentHealth.BLOCKED_EXTERNAL.value,
               "http_status": None,
               "detail": "openapi.npm.gov.tw and client.npm.edu.tw are unreachable from this "
                         "network (TLS handshake failure: SSL UNEXPECTED_EOF_WHILE_READING); "
                         "additionally the Open API requires an issued api_key.",
               "measured_at": "2026-10-05T03:03:40Z"},
}


@dataclass(frozen=True)
class ProviderDefinition:
    """One institution, exactly as docs/24 §4 and docs/26 require."""

    provider_id: str
    name: str
    institution: str
    jurisdiction: str
    connector_class: str
    protocols: tuple[ConnectorProtocol, ...]
    endpoints: dict[str, str]
    auth_type: str
    rate_limit: dict[str, Any]
    rights_policy_url: str
    default_acquisition_mode: AcquisitionMode
    languages: tuple[str, ...]
    source_categories: tuple[str, ...]
    search_capable: bool = True
    media_capable: bool = True
    connector_version: str = "1.0"
    status: str = ProviderStatus.READY.value
    health: str = ComponentHealth.CODE_READY.value
    last_verified_at: str | None = None
    measured: dict[str, Any] = field(default_factory=dict)
    notes: str = ""
    http_policy: dict[str, Any] = field(default_factory=dict)

    # ------------------------------------------------------------------ #
    def to_dict(self) -> dict:
        return {
            "provider_id": self.provider_id,
            "id": self.provider_id,
            "name": self.name,
            "institution": self.institution,
            "jurisdiction": self.jurisdiction,
            "connector": self.connector_class,
            "connector_type": self.primary_protocol,
            "connector_version": self.connector_version,
            "protocols": [p.value for p in self.protocols],
            "endpoints": self.endpoints,
            "base_endpoint": self.endpoints.get("base"),
            "auth_requirement": self.auth_type,
            "rate_limit": self.rate_limit,
            "rights_policy_url": self.rights_policy_url,
            "default_acquisition_mode": self.default_acquisition_mode.value,
            "supported_languages": list(self.languages),
            "source_categories": list(self.source_categories),
            "search_capability": self.search_capable,
            "media_capability": self.media_capable,
            "status": self.status,
            "health": self.health,
            "last_verified_at": self.last_verified_at,
            "measured": self.measured,
            "notes": self.notes,
            "http_policy": self.http_policy,
        }

    @property
    def primary_protocol(self) -> str:
        return self.protocols[0].value

    def protocol_order(self) -> list[ConnectorProtocol]:
        """Provider-supported protocols, sorted by the frozen priority list."""
        return sorted(self.protocols, key=lambda p: PROTOCOL_PRIORITY.index(p))

    def endpoint_for(self, key: str) -> str | None:
        return self.endpoints.get(key)

    def missing_endpoint_keys(self, required: Iterable[str]) -> list[str]:
        return [k for k in required if not self.endpoints.get(k)]

    def credential_present(self) -> bool:
        if self.auth_type in ("none", "none_or_service_specific"):
            return True
        env = {"api_key_europeana": ENV_EUROPEANA_WSKEY,
               "api_key_smithsonian": ENV_SI_API_KEY,
               "api_key_npm": ENV_NPM_API_KEY}.get(self.auth_type)
        return bool(env and os.environ.get(env))


CP = ConnectorProtocol


PROVIDERS: dict[str, ProviderDefinition] = {
    "loc_us": ProviderDefinition(
        provider_id="loc_us",
        name="Library of Congress",
        institution="Library of Congress (United States)",
        jurisdiction="US",
        connector_class="LibraryOfCongressConnector",
        protocols=(CP.REST_JSON, CP.IIIF),
        endpoints={"base": "https://www.loc.gov",
                   "search": "https://www.loc.gov/search/",
                   "item": "https://www.loc.gov/item/{external_id}/",
                   "iiif_manifest": "https://iiif.loc.gov/info/{external_id}/manifest.json"},
        auth_type="none",
        rate_limit={"requests_per_second": 1.0, "requests_per_minute": 20, "concurrency": 2},
        rights_policy_url="https://www.loc.gov/legal/",
        default_acquisition_mode=AcquisitionMode.METADATA_AND_LINK,
        languages=("en", "zh", "fr", "de", "ja"),
        source_categories=("books", "manuscripts", "maps", "photos", "newspapers",
                          "printed matter", "web archives"),
        connector_version="1.0",
        status=MEASURED_BASELINE["loc_us"]["status"],
        health=MEASURED_BASELINE["loc_us"]["health"],
        measured=dict(MEASURED_BASELINE["loc_us"],
                     verified_by="hcis.acquisition measurement on this host"),
        notes="LoC rights vary per item and per collection; item-level 'rights' and "
              "'rights_candidate' fields are the only admissible basis (docs/25 §1).",
    ),
    "smithsonian_oa": ProviderDefinition(
        provider_id="smithsonian_oa",
        name="Smithsonian Open Access",
        institution="Smithsonian Institution (United States)",
        jurisdiction="US",
        connector_class="SmithsonianOpenAccessConnector",
        protocols=(CP.REST_JSON, CP.BULK_DATASET),
        endpoints={"base": "https://www.si.edu/openaccess",
                   "search": "https://api.si.edu/openaccess/api/v1.0/content/search",
                   "entity_search": "https://api.si.edu/openaccess/api/v1.0/entities/search",
                   "item": "https://api.si.edu/openaccess/api/v1.0/content/{external_id}",
                   "bulk_metadata": "https://github.com/Smithsonian/open-data-staging"},
        auth_type="api_key_smithsonian",
        rate_limit={"requests_per_second": 1.0, "requests_per_minute": 20, "concurrency": 2},
        rights_policy_url="https://www.si.edu/termsofuse",
        default_acquisition_mode=AcquisitionMode.METADATA_AND_LINK,
        languages=("en",),
        source_categories=("museum objects", "research datasets", "photographs",
                          "ethnography", "natural history"),
        connector_version="1.0",
        status=MEASURED_BASELINE["smithsonian_oa"]["status"],
        health=MEASURED_BASELINE["smithsonian_oa"]["health"],
        measured=dict(MEASURED_BASELINE["smithsonian_oa"]),
        notes="CC0-eligible objects may auto-download per returned 'rights' and "
              "'contentInfo' media; restricted objects are metadata only (docs/25 §2).",
    ),
    "europeana": ProviderDefinition(
        provider_id="europeana",
        name="Europeana",
        institution="Europeana (EU aggregation of European cultural institutions)",
        jurisdiction="EU",
        connector_class="EuropeanaConnector",
        protocols=(CP.REST_JSON, CP.IIIF, CP.OAI_PMH, CP.SPARQL),
        endpoints={"base": "https://www.europeana.eu",
                   "search": "https://api.europeana.eu/record/v2/search.json",
                   "record": "https://api.europeana.eu/record/v2/{external_id}.json",
                   "media": "https://api.europeana.eu/thumbnail/v2/url.json",
                   "oai_pmh": "https://api.europeana.eu/oai-pmh/record",
                   "sparql": "https://sparql.europeana.eu/",
                   "iiif_manifest": "https://iiif.europeana.eu/presentation/{external_id}/manifest"},
        auth_type="api_key_europeana",
        rate_limit={"requests_per_second": 2.0, "requests_per_minute": 60, "concurrency": 3},
        rights_policy_url="https://pro.europeana.eu/resources/apis/terms-of-use",
        default_acquisition_mode=AcquisitionMode.METADATA_AND_LINK,
        languages=("en", "fr", "de", "it", "es", "nl", "zh", "la", "grc"),
        source_categories=("aggregated cultural heritage", "prints", "maps", "photographs",
                          "manuscripts", "newspapers", "3D", "audiovisual"),
        connector_version="1.0",
        status=ProviderStatus.READY.value,
        health=ComponentHealth.READY.value,
        last_verified_at="2026-10-05T03:02:00Z",
        measured={"http_status": 200, "verified_endpoint": "record/v2/search.json",
                  "credential": "public demo key (env HCIS_EUROPEANA_WSKEY overrides)"},
        notes="Metadata aggregation: per-item rights come from the upstream provider and "
              "MUST be retained item by item (docs/25 §3).",
    ),
    "bnf_gallica": ProviderDefinition(
        provider_id="bnf_gallica",
        name="Bibliothèque nationale de France — Gallica",
        institution="Bibliothèque nationale de France (France)",
        jurisdiction="FR",
        connector_class="GallicaConnector",
        protocols=(CP.SPARQL, CP.SRU, CP.IIIF, CP.OAI_PMH, CP.BULK_DATASET),
        endpoints={"base": "https://gallica.bnf.fr",
                   "sparql": "https://data.bnf.fr/sparql",
                   "sru": "https://gallica.bnf.fr/services/engine/search/sru/",
                   "oai_pmh": "https://gallica.bnf.fr/oai2/OAI/",
                   "ark": "https://gallica.bnf.fr/ark:/12148/{external_id}",
                   "iiif_manifest": "https://gallica.bnf.fr/iiif/ark:/12148/{external_id}/manifest.json",
                   "iiif_image": "https://gallica.bnf.fr/iiif/ark:/12148/{external_id}",
                   "data_dump": "https://gallica.bnf.fr/services/OAI/DocURL"},
        auth_type="none_or_service_specific",
        rate_limit={"requests_per_second": 1.0, "requests_per_minute": 30, "concurrency": 2},
        rights_policy_url="https://gallica.bnf.fr/edit/und/conditions-dutilisation-des-contenus-de-gallica",
        default_acquisition_mode=AcquisitionMode.METADATA_AND_LINK,
        languages=("fr", "la", "zh", "grc", "it", "es"),
        source_categories=("digitised printed books", "manuscripts", "maps", "prints",
                          "photographs", "authority records", "linked open data"),
        connector_version="1.0",
        status=ProviderStatus.DEGRADED.value,
        health=ComponentHealth.DEGRADED.value,
        last_verified_at="2026-10-05T03:07:00Z",
        measured={"http_status": 200, "verified_endpoint": "data.bnf.fr/sparql",
                  "blocked_endpoint": "gallica.bnf.fr SRU/IIIF returns an HTTP 200 "
                                      "'Gallica | Vérification de sécurité' interstitial "
                                      "(access control) instead of SRU XML"},
        notes="Gallica/BnF usage conditions and per-resource rights are always preserved "
              "(docs/25 §4). data.bnf.fr SPARQL is the verified machine interface here.",
    ),
    "npm_tw": ProviderDefinition(
        provider_id="npm_tw",
        name="National Palace Museum (Taiwan) Open Data",
        institution="National Palace Museum (Taiwan)",
        jurisdiction="TW",
        connector_class="NationalPalaceMuseumConnector",
        protocols=(CP.REST_JSON,),
        endpoints={"base": "https://openapi.npm.gov.tw",
                   "search": "https://openapi.npm.gov.tw/openapi/v1/collections",
                   "item": "https://openapi.npm.gov.tw/openapi/v1/collections/{external_id}",
                   "fallback_base": "https://client.npm.edu.tw",
                   "fallback_search": "https://client.npm.edu.tw/openapi/v1/collections"},
        auth_type="api_key_npm",
        rate_limit={"requests_per_second": 1.0, "requests_per_minute": 20, "concurrency": 2},
        rights_policy_url="https://far.npm.gov.tw/FineArt/eBook/about.jsp",
        default_acquisition_mode=AcquisitionMode.METADATA_AND_LINK,
        languages=("zh-Hant", "zh-Hans", "en"),
        source_categories=("painting and calligraphy", "antiquities", "books", "imperial collections"),
        connector_version="1.0",
        status=MEASURED_BASELINE["npm_tw"]["status"],
        health=MEASURED_BASELINE["npm_tw"]["health"],
        measured=dict(MEASURED_BASELINE["npm_tw"]),
        notes="API access does not imply every media object is redistributable; returned "
              "rights/access fields are stored verbatim (docs/25 §5).",
    ),
    "sinica_ihp": ProviderDefinition(
        provider_id="sinica_ihp",
        name="Academia Sinica / Institute of History and Philology",
        institution="Institute of History and Philology, Academia Sinica (Taiwan)",
        jurisdiction="TW",
        connector_class="AcademiaSinicaDiscoveryConnector",
        protocols=(CP.PERMITTED_HTML, CP.REST_JSON),
        endpoints={"base": "https://www1.ihp.sinica.edu.tw",
                   "hanchi": "https://hanchi.ihp.sinica.edu.tw",
                   "mingqingshilu": "https://pingli.ihp.sinica.edu.tw",
                   "discovery": "https://www1.ihp.sinica.edu.tw/wri/"},
        auth_type="service_specific",
        rate_limit={"requests_per_second": 0.5, "requests_per_minute": 10, "concurrency": 1},
        rights_policy_url="https://www1.ihp.sinica.edu.tw/wri/wri_bub/bs/html/help.htm",
        default_acquisition_mode=AcquisitionMode.DISCOVERY_ONLY,
        languages=("zh-Hant", "zh-Hans", "en"),
        source_categories=("Ming and Qing Veritable Records search", "Hanji full text",
                          "historical person authority", "digital culture databases"),
        media_capable=False,
        connector_version="1.0",
        status=ProviderStatus.READY.value,
        health=ComponentHealth.CODE_READY.value,
        last_verified_at="2026-10-05T03:04:00Z",
        measured={"http_status": 404, "verified_endpoint": "hanchi.ihp.sinica.edu.tw reachable "
                                                           "(HTTP 200 on documented entry paths); "
                                                           "one probed legacy path returned 404"},
        notes="DISCOVERY_ONLY by default: several systems with different access models, no "
              "bulk-crawl or download permission assumed (docs/25 §6). User-authorized "
              "downloads are ingested through the ordinary vault path.",
    ),
    # ------------------------------------------------------------------ #
    # Supplemental registry entry, used as a third live probe surface.
    # Kept OUT of the six required connectors' provider ids; it is an aggregator
    # of media rather than a memory institution, so its default mode is
    # metadata-and-link and its downloads require an explicit free licence on the
    # file itself.
    "commons_media": ProviderDefinition(
        provider_id="commons_media",
        name="Wikimedia Commons (supplementary media index)",
        institution="Wikimedia Foundation",
        jurisdiction="US",
        connector_class="CommonsMediaConnector",
        protocols=(CP.REST_JSON,),
        endpoints={"base": "https://commons.wikimedia.org",
                   "search": "https://commons.wikimedia.org/w/api.php",
                   "item": "https://commons.wikimedia.org/w/api.php",
                   "media": "https://upload.wikimedia.org"},
        auth_type="none",
        rate_limit={"requests_per_second": 0.5, "requests_per_minute": 20, "concurrency": 1},
        rights_policy_url="https://commons.wikimedia.org/wiki/Commons:Reusing_content_outside_Wikimedia",
        default_acquisition_mode=AcquisitionMode.METADATA_AND_LINK,
        languages=("en", "zh", "fr", "de", "la"),
        source_categories=("digitised images", "scanned books", "photographs"),
        connector_version="1.0",
        status=ProviderStatus.READY.value,
        health=ComponentHealth.READY.value,
        last_verified_at="2026-10-05T03:03:25Z",
        measured={"http_status": 200, "verified_endpoint": "w/api.php list=search",
                  "note": "403 to browser-spoofed UAs; 200 with the honest UA + contact URL"},
        notes="Supplementary provider outside docs/25's initial set; registered because the "
              "interface was verified by measurement rather than assumed.",
    ),
}


# --------------------------------------------------------------------------- #
# loading / merging
# --------------------------------------------------------------------------- #
def bundle_registry_path() -> Path | None:
    override = os.environ.get(ENV_REGISTRY_PATH)
    if override:
        path = Path(override)
        return path if path.exists() else None
    for anchor in (Path(__file__).resolve().parents[3], Path.cwd()):
        candidate = anchor / BUNDLE_REGISTRY_RELPATH
        if candidate.exists():
            return candidate
    return None


def load_bundle_registry() -> dict[str, Any]:
    path = bundle_registry_path()
    if not path:
        return {"status": "ABSENT", "providers": []}
    try:
        return {"status": "LOADED", "path": str(path),
                **json.loads(path.read_text(encoding="utf-8"))}
    except (json.JSONDecodeError, OSError) as exc:
        return {"status": "ERROR", "path": str(path), "reason": str(exc), "providers": []}


def merge_bundle(definition: ProviderDefinition, entry: dict) -> ProviderDefinition:
    """Bundle JSON is authoritative for endpoints/status text; code owns semantics."""
    updates: dict[str, Any] = {}
    if entry.get("base") and entry["base"] != definition.endpoints.get("base"):
        endpoints = dict(definition.endpoints)
        endpoints["base"] = entry["base"]
        updates["endpoints"] = endpoints
    if entry.get("name"):
        updates["name"] = entry["name"]
    if entry.get("connector") and entry["connector"] != definition.connector_class:
        updates["notes"] = (definition.notes + f" | bundle connector: {entry['connector']}").strip(" |")
    return _replace(definition, **updates)


def _replace(definition: ProviderDefinition, **updates: Any) -> ProviderDefinition:
    from dataclasses import replace
    return replace(definition, **updates)


def get_provider(provider_id: str) -> ProviderDefinition | None:
    return PROVIDERS.get(provider_id)


def list_providers(*, include_blocked: bool = True) -> list[ProviderDefinition]:
    items = list(PROVIDERS.values())
    if not include_blocked:
        items = [p for p in items if p.health not in (ComponentHealth.BLOCKED_EXTERNAL.value,)]
    return items


def registry_snapshot(*, refresh_from_bundle: bool = True) -> dict:
    """A0 evidence: the registry, its provenance and its measured state."""
    bundle = load_bundle_registry() if refresh_from_bundle else {"status": "SKIPPED"}
    merged = []
    for definition in PROVIDERS.values():
        entry = next((p for p in (bundle.get("providers") or [])
                      if p.get("id") == definition.provider_id), None)
        merged.append((merge_bundle(definition, entry) if entry else definition).to_dict())
    return {
        "registry_version": REGISTRY_VERSION,
        "bundle_registry": {k: bundle.get(k) for k in ("status", "path", "registry_version",
                                                     "last_reviewed")},
        "provider_count": len(merged),
        "protocols_in_use": sorted({p for d in merged for p in d["protocols"]}),
        "blocked_external": [d["provider_id"] for d in merged
                             if d["health"] == ComponentHealth.BLOCKED_EXTERNAL.value],
        "discovery_only_default": [d["provider_id"] for d in merged
                                   if d["default_acquisition_mode"] == AcquisitionMode.DISCOVERY_ONLY.value],
        "providers": merged,
        "build_versions": build_versions(),
    }


def record_verification(provider_id: str, *, status_code: int | None, endpoint: str,
                        note: str = "", healthy: bool = True) -> ProviderDefinition:
    """Fold a measurement back into the in-process registry.

    The registry is what connectors consult, so an observed 403 has to become
    visible state rather than a log line nobody reads.
    """
    definition = PROVIDERS.get(provider_id)
    if definition is None:
        raise KeyError(f"unknown provider: {provider_id}")
    measured = dict(definition.measured)
    measured.update({"http_status": status_code, "verified_endpoint": endpoint,
                     "verified_at": datetime.now(timezone.utc).isoformat(), "note": note})
    health = (ComponentHealth.READY.value if healthy else ComponentHealth.BLOCKED_EXTERNAL.value)
    status = (ProviderStatus.READY.value if healthy else ProviderStatus.UNAVAILABLE.value)
    PROVIDERS[provider_id] = _replace(definition, measured=measured, health=health, status=status,
                                      last_verified_at=measured["verified_at"])
    return PROVIDERS[provider_id]


# --------------------------------------------------------------------------- #
# protocol selection (gate A1: API first, HTML last)
# --------------------------------------------------------------------------- #
def preferred_protocol(definition: ProviderDefinition) -> ConnectorProtocol:
    return definition.protocol_order()[0]


def html_discovery_is_last_resort(definition: ProviderDefinition) -> bool:
    order = definition.protocol_order()
    return bool(order) and order[-1] is CP.PERMITTED_HTML and CP.PERMITTED_HTML in definition.protocols


def assert_api_first(definition: ProviderDefinition, chosen: ConnectorProtocol) -> None:
    """Gate A1 in code: an HTML protocol may not be chosen while a machine
    protocol is available on the same provider."""
    machine = [p for p in definition.protocol_order() if p is not CP.PERMITTED_HTML]
    if chosen is CP.PERMITTED_HTML and machine:
        raise ValueError(
            f"PROTOCOL_PRIORITY_VIOLATION:{definition.provider_id} supports "
            f"{[p.value for p in machine]} but {chosen.value} was chosen")


def protocol_rank(protocol: ConnectorProtocol | str) -> int:
    value = protocol if isinstance(protocol, ConnectorProtocol) else ConnectorProtocol(protocol)
    return PROTOCOL_PRIORITY.index(value)


# --------------------------------------------------------------------------- #
# persistence into the locked SourceProvider table
# --------------------------------------------------------------------------- #
PROVIDER_TABLE_COLUMNS = ("id", "name", "connector_type", "endpoints_json",
                          "rights_policy_url", "default_acquisition_mode", "status")


def sync_to_db(session, *, definitions: Iterable[ProviderDefinition] | None = None) -> dict:
    """Upsert provider rows.

    The locked table has no institution/rate-limit columns, so those fields are
    carried inside ``endpoints_json`` rather than by editing a locked schema —
    the additive-tables route was unnecessary and would have hidden the registry
    next to the wrong object.
    """
    from hcis.domain.models import SourceProvider

    created = updated = 0
    for definition in (definitions or PROVIDERS.values()):
        payload = definition.to_dict()
        endpoints_blob = {
            "endpoints": definition.endpoints,
            "institution": definition.institution,
            "jurisdiction": definition.jurisdiction,
            "protocols": [p.value for p in definition.protocols],
            "rate_limit": definition.rate_limit,
            "supported_languages": list(definition.languages),
            "source_categories": list(definition.source_categories),
            "connector_version": definition.connector_version,
            "health": definition.health,
            "last_verified_at": definition.last_verified_at,
            "measured": definition.measured,
            "notes": definition.notes,
            "search_capability": definition.search_capable,
            "media_capability": definition.media_capable,
            "registry_version": REGISTRY_VERSION,
        }
        row = session.get(SourceProvider, definition.provider_id)
        if row is None:
            session.add(SourceProvider(
                id=definition.provider_id, name=definition.name,
                connector_type=definition.primary_protocol,
                endpoints_json=endpoints_blob,
                rights_policy_url=definition.rights_policy_url,
                default_acquisition_mode=definition.default_acquisition_mode.value,
                status=definition.status))
            created += 1
        else:
            row.name = definition.name
            row.connector_type = definition.primary_protocol
            row.endpoints_json = endpoints_blob
            row.rights_policy_url = definition.rights_policy_url
            row.default_acquisition_mode = definition.default_acquisition_mode.value
            row.status = definition.status
            updated += 1
    session.commit()
    return {"created": created, "updated": updated,
            "total": created + updated, "registry_version": REGISTRY_VERSION}


def read_provider_row(session, provider_id: str) -> dict:
    """Registry view of a stored row, so a stale DB row cannot contradict code."""
    from hcis.domain.models import SourceProvider

    row = session.get(SourceProvider, provider_id)
    if row is None:
        return {"provider_id": provider_id, "status": "NOT_SYNCED"}
    return {"id": row.id, "name": row.name, "connector_type": row.connector_type,
            "default_acquisition_mode": row.default_acquisition_mode,
            "rights_policy_url": row.rights_policy_url, "status": row.status,
            **(row.endpoints_json or {})}


# --------------------------------------------------------------------------- #
# connector construction
# --------------------------------------------------------------------------- #
def connector_for(provider_id: str, *, http_client=None, policy_http=None):
    """Instantiate the connector class the registry names, bound to its definition."""
    definition = PROVIDERS.get(provider_id)
    if definition is None:
        raise KeyError(f"unknown provider: {provider_id}")
    from . import connectors

    cls = getattr(connectors, definition.connector_class, None)
    if cls is None:
        raise AttributeError(f"connector class not implemented: {definition.connector_class}")
    return cls(definition=definition, http_client=http_client, policy=policy_http)


def connector_ids() -> list[str]:
    return sorted(PROVIDERS)


def blocked_external_summary() -> dict:
    """For the release note: which providers are blocked and with what evidence."""
    out = {}
    for definition in PROVIDERS.values():
        if definition.health == ComponentHealth.BLOCKED_EXTERNAL.value:
            out[definition.provider_id] = {
                "http_status": definition.measured.get("http_status"),
                "reason": definition.measured.get("detail") or definition.measured.get("note"),
                "measured_at": definition.measured.get("verified_at") or definition.last_verified_at,
                "job_status": JobStatus.BLOCKED_EXTERNAL.value,
                "rights_status": RightsStatus.RIGHTS_UNKNOWN.value,
            }
    return out
