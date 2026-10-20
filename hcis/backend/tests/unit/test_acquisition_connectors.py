"""Protocol adapters and the six connectors, exercised against mocked transports.

Real response shapes are used as fixtures (Europeana record v2, Gallica IIIF
manifest, OAI-PMH XML, SRU XML, SPARQL JSON, RSS, sitemap, an HTML landing page),
so the parsers are tested against what the institutions actually send rather than
against a shape this code invented.
"""
from __future__ import annotations

import json

import httpx
import pytest

from hcis.acquisition.connectors import (
    AcademiaSinicaDiscoveryConnector, EuropeanaConnector, GallicaConnector,
    LibraryOfCongressConnector, NationalPalaceMuseumConnector, ProviderBlockedError,
    SmithsonianOpenAccessConnector, REQUIRED_CONNECTORS)
from hcis.acquisition.contracts import RightsDecision, SourceAcquisitionConnector
from hcis.acquisition.http_policy import build_user_agent
from hcis.acquisition.protocols import NORMALIZED_FIELDS, is_machine_protocol, mixins_for
from hcis.acquisition.protocols.sparql import SparqlError, ensure_limit, rdf_literal, rdf_uri
from hcis.acquisition.protocols.sru import SruError, default_query_builder
from hcis.core.enums import AcquisitionMode
from hcis.core.enums_ext import ConnectorProtocol, PROTOCOL_PRIORITY
from hcis.core.enums_ext import RightsStatus

EUROPEANA_SEARCH_FIXTURE = {
    "apikey": "api2demo", "success": True, "totalResults": 6961, "requestNumber": 999,
    "items": [{
        "id": "/9200579/qy86n588",
        "type": "IMAGE",
        "title": ["Yuen Ming Yuen, Pechili province, China."],
        "rights": ["http://creativecommons.org/licenses/by/4.0/"],
        "dcCreator": ["John Thomson"],
        "year": ["1871"],
        "language": ["en"],
        "dataProvider": ["Wellcome Collection"],
        "provider": ["Wellcome Collection"],
        "edmIsShownAt": ["https://wellcomecollection.org/works/qy86n588"],
        "edmIsShownBy": ["https://iiif.wellcomecollection.org/image/V0036950.jpg/full/512,/0/default.jpg"],
        "link": "https://api.europeana.eu/record/9200579/qy86n588.json",
        "score": 12.5,
        "country": ["United Kingdom"],
    }, {
        "id": "/670/item_INCEDU",
        "type": "IMAGE",
        "title": ["Ming-Gräber (China 1959)"],
        "rights": ["http://rightsstatements.org/vocab/InC-EDU/1.0/"],
        "dataProvider": ["Deutsche Fotothek"],
        "edmIsShownAt": ["http://www.deutschefotothek.de/documents/obj/71622553"],
        "edmIsShownBy": ["https://fotothek.slub-dresden.de/fotos/df_wgs_0002857.jpg"],
    }],
}

GALLICA_MANIFEST_FIXTURE = {
    "@id": "https://gallica.bnf.fr/iiif/ark:/12148/btv1b10050599v/manifest.json",
    "label": "Missionnaire Jésuite en habit de Mandarin à la Chine",
    "attribution": "Bibliothèque nationale de France",
    "license": "https://gallica.bnf.fr/html/und/conditions-dutilisation-des-contenus-de-gallica",
    "metadata": [{"label": "Repository", "value": "Bibliothèque municipale de Rouen"},
                 {"label": "Date", "value": "1787-1790"},
                 {"label": "Language", "value": ["français"]}],
    "sequences": [{"canvases": [{
        "@id": "https://gallica.bnf.fr/iiif/ark:/12148/btv1b10050599v/canvas/p1",
        "label": "1", "width": 3000, "height": 4000,
        "images": [{"resource": {
            "@id": "https://gallica.bnf.fr/IIIF/ark:/12148/btv1b10050599v/full/843,/0/default.jpg",
            "format": "image/jpeg",
            "service": {"@profile": "http://iiif.io/api/image/2/level2.json",
                        "@id": "https://gallica.bnf.fr/IIIF/ark:/12148/btv1b10050599v"}}}]}]}],
}

OAI_FIXTURE = """<?xml version="1.0" encoding="UTF-8"?>
<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/">
 <responseDate>2026-10-05T00:00:00Z</responseDate>
 <ListRecords>
  <record>
   <header><identifier>oai:bnf.fr:gallica/ark:/12148/btv1b10050599v</identifier>
    <datestamp>2024-01-02</datestamp></header>
   <metadata><oai_dc:dc xmlns:oai_dc="http://www.openarchives.org/OAI/2.0/oai_dc/"
     xmlns:dc="http://purl.org/dc/elements/1.1/">
     <dc:title>Missionnaire Jésuite en habit de Mandarin</dc:title>
     <dc:creator>Huet, Pierre (1630-1717)</dc:creator>
     <dc:date>1787</dc:date>
     <dc:language>fre</dc:language>
     <dc:rights>domaine public</dc:rights>
     <dc:identifier>ark:/12148/btv1b10050599v</dc:identifier>
     <dc:subject>Jésuites -- Chine</dc:subject>
   </oai_dc:dc></metadata>
  </record>
  <resumptionToken completeListSize="12">TOKEN123</resumptionToken>
 </ListRecords>
</OAI-PMH>"""

SRU_FIXTURE = """<?xml version="1.0" encoding="UTF-8"?>
<searchRetrieveResponse xmlns="http://www.loc.gov/zing/srw/">
 <version>1.1</version><numberOfRecords>412</numberOfRecords>
 <records>
  <record><recordSchema>dc</recordSchema>
   <recordPacking>xml</recordPacking>
   <recordData><oai_dc:dc xmlns:oai_dc="http://www.openarchives.org/OAI/2.0/oai_dc/"
     xmlns:dc="http://purl.org/dc/elements/1.1/">
    <dc:title>明神宗实录</dc:title>
    <dc:creator>官修</dc:creator>
    <dc:date>1620</dc:date>
    <dc:identifier>ark:/12148/cb45624254v</dc:identifier>
    <dc:rights>Domaine public</dc:rights>
   </oai_dc:dc></recordData>
  </record>
 </records>
</searchRetrieveResponse>"""

SPARQL_LABEL_FIXTURE = {
    "head": {"vars": ["s", "label"]},
    "results": {"bindings": [
        {"s": {"type": "uri", "value": "http://data.bnf.fr/temp-work/be0b41/#about"},
         "label": {"type": "literal", "value": "Chine"}},
    ]},
}

SPARQL_DESCRIBE_FIXTURE = {
    "head": {"vars": ["p", "o"]},
    "results": {"bindings": [
        {"p": {"type": "uri", "value": "http://www.w3.org/2000/01/rdf-schema#label"},
         "o": {"type": "literal", "xml:lang": "fr", "value": "Chine"}},
        {"p": {"type": "uri", "value": "http://purl.org/dc/terms/title"},
         "o": {"type": "literal", "value": "Chine"}},
        {"p": {"type": "uri", "value": "http://purl.org/dc/terms/creator"},
         "o": {"type": "uri", "value": "http://data.bnf.fr/ark:/12148/cb16752498c#about"}},
    ]},
}


def client_for(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler),
                             headers={"User-Agent": build_user_agent(), "From": "https://hcis.test"})


# --------------------------------------------------------------------------- #
# contract conformance
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("connector_cls", [
    LibraryOfCongressConnector, SmithsonianOpenAccessConnector, EuropeanaConnector,
    GallicaConnector, NationalPalaceMuseumConnector, AcademiaSinicaDiscoveryConnector])
def test_every_connector_satisfies_the_frozen_contract(connector_cls):
    instance = connector_cls()
    for method in ("provider_info", "health_check", "search", "get_item", "get_rights", "download"):
        assert callable(getattr(instance, method)), f"{connector_cls.__name__}.{method}"
    assert connector_cls.__name__ in REQUIRED_CONNECTORS


def test_required_connectors_are_the_six_registered_in_doc_25():
    assert sorted(REQUIRED_CONNECTORS) == sorted([
        "AcademiaSinicaDiscoveryConnector", "EuropeanaConnector", "GallicaConnector",
        "LibraryOfCongressConnector", "NationalPalaceMuseumConnector",
        "SmithsonianOpenAccessConnector"])


# --------------------------------------------------------------------------- #
# Europeana
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_europeana_search_normalizes_every_required_field():
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/robots.txt"):
            return httpx.Response(404, text="")
        assert "wskey" in str(request.url), "the search API requires the registered key"
        assert request.headers["user-agent"].startswith("HCIS/")
        return httpx.Response(200, json=EUROPEANA_SEARCH_FIXTURE)

    connector = EuropeanaConnector()
    connector._client = client_for(handler)
    candidates = await connector.search({"terms": ["袁崇焕", "Yuan Chonghuan"], "limit": 5})
    await connector.aclose()

    assert len(candidates) == 2
    first = candidates[0]
    for field in NORMALIZED_FIELDS:
        assert field in first, f"normalized field missing: {field}"
    assert first["provider_id"] == "europeana"
    assert first["institutional_collection"] == "Wellcome Collection"
    assert first["title"] == "Yuen Ming Yuen, Pechili province, China."
    assert first["creator"] == "John Thomson"
    assert first["date"] == "1871"
    assert first["persistent_identifier"] == "http://data.europeana.eu/item/9200579/qy86n588"
    assert first["media_url"].endswith("default.jpg")
    assert first["relevance"] == 12.5
    assert first["duplicate_status"] == "UNKNOWN"
    assert first["retrieval_method"] == "EUROPEANA_SEARCH_API_V2"
    assert first["provenance"]["endpoint"].startswith("https://api.europeana.eu")
    assert "api2demo" not in first["provenance"]["endpoint"], "credentials never in provenance"
    assert connector.last_search_meta["total_records"] == 6961


@pytest.mark.asyncio
async def test_europeana_per_item_rights_are_retained_and_gate_download():
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/robots.txt"):
            return httpx.Response(404, text="")
        return httpx.Response(200, json=EUROPEANA_SEARCH_FIXTURE)

    connector = EuropeanaConnector()
    connector._client = client_for(handler)
    candidates = await connector.search({"terms": ["Ming"]})
    permissive = await connector.get_rights(candidates[0])
    restricted = await connector.get_rights(candidates[1])
    await connector.aclose()

    assert isinstance(permissive, RightsDecision)
    assert permissive.rights_status == RightsStatus.OPEN_LICENSE.value
    assert permissive.download_allowed is True and permissive.attribution_required is True
    assert restricted.rights_status == RightsStatus.RESTRICTED.value, restricted.reason
    assert restricted.download_allowed is False
    assert restricted.redistribution_allowed is False
    assert connector.using_demo_key is True, "demo-key usage must be visible"


@pytest.mark.asyncio
async def test_europeana_download_writes_file_hash_and_full_provenance(tmp_path):
    payload = "fake jpeg bytes".encode("utf-8")

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("/robots.txt"):
            return httpx.Response(404, text="")
        if "iiif.wellcomecollection.org" in url:
            return httpx.Response(200, content=payload, headers={"content-type": "image/jpeg"})
        return httpx.Response(200, json=EUROPEANA_SEARCH_FIXTURE)

    connector = EuropeanaConnector()
    connector._client = client_for(handler)
    candidates = await connector.search({"terms": ["Ming"]})
    await connector.get_rights(candidates[0])
    result = await connector.download(candidates[0], str(tmp_path / "item.jpg"))
    await connector.aclose()

    assert result["status"] == "SUCCEEDED"
    assert len(result["sha256"]) == 64
    assert result["size"] == len(payload)
    assert (tmp_path / "item.jpg").read_bytes() == payload
    provenance = result["provenance"]
    for key in ("provider", "institutional_collection", "source_url", "downloaded_at",
                "rights", "retrieval_method", "connector_version",
                "original_metadata_snapshot", "sha256"):
        assert key in provenance, f"provenance missing {key} (docs/24 §7)"
    assert provenance["retrieval_channel"] == "PROVIDER_MEDIA_URL"


@pytest.mark.asyncio
async def test_europeana_download_falls_back_to_the_provider_media_service(tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        path = request.url.path
        if path.endswith("/robots.txt"):
            return httpx.Response(404, text="")
        if path.endswith("/image/V0036950.jpg/full/512,/0/default.jpg"):
            return httpx.Response(403, text="no")
        if "thumbnail/v2/url.json" in path:
            return httpx.Response(200, content=b"thumb bytes",
                                  headers={"content-type": "image/jpeg"})
        return httpx.Response(200, json=EUROPEANA_SEARCH_FIXTURE)

    connector = EuropeanaConnector()
    connector._client = client_for(handler)
    candidates = await connector.search({"terms": ["Ming"]})
    await connector.get_rights(candidates[0])
    result = await connector.download(candidates[0], str(tmp_path / "fallback.jpg"))
    await connector.aclose()

    assert result["provenance"]["retrieval_channel"] == "EUROPEANA_MEDIA_SERVICE_FALLBACK"
    assert "403" in result["provenance"]["fallback_reason"]
    assert result["provenance"]["original_media_url"].startswith("https://iiif.wellcomecollection.org")


@pytest.mark.asyncio
async def test_europeana_blocked_provider_raises_with_measured_status():
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/robots.txt"):
            return httpx.Response(404, text="")
        return httpx.Response(403, text="forbidden")

    connector = EuropeanaConnector()
    connector._client = client_for(handler)
    with pytest.raises(ProviderBlockedError) as excinfo:
        await connector.search({"terms": ["Ming"]})
    await connector.aclose()
    assert excinfo.value.to_dict()["http_status"] == 403
    assert excinfo.value.to_dict()["job_status"] == "BLOCKED_EXTERNAL"


# --------------------------------------------------------------------------- #
# Library of Congress and Smithsonian: measured blocks
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_loc_cloudflare_challenge_is_reported_as_blocked_external_not_empty():
    body = "<html><title>Just a moment...</title><cf-chl-widget></html>"

    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/robots.txt"):
            return httpx.Response(404, text="")
        return httpx.Response(403, text=body, headers={"content-type": "text/html"})

    connector = LibraryOfCongressConnector()
    connector._client = client_for(handler)
    with pytest.raises(ProviderBlockedError) as excinfo:
        await connector.search({"terms": ["袁崇焕"]})
    await connector.aclose()
    payload = excinfo.value.to_dict()
    assert payload["http_status"] == 403
    assert "HUMAN_VERIFICATION_CHALLENGE" in payload["reason"]


@pytest.mark.asyncio
async def test_smithsonian_missing_credentials_are_reported_as_an_auth_block():
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/robots.txt"):
            return httpx.Response(404, text="")
        return httpx.Response(403, json={"error": {"code": "API_KEY_INVALID"}})

    connector = SmithsonianOpenAccessConnector(api_key="")
    connector._client = client_for(handler)
    with pytest.raises(ProviderBlockedError) as excinfo:
        await connector.search({"terms": ["Ming dynasty"]})
    await connector.aclose()
    assert excinfo.value.to_dict()["http_status"] == 403
    assert "API_KEY_INVALID" in excinfo.value.to_dict()["reason"]


@pytest.mark.asyncio
async def test_smithsonian_normalizes_a_real_open_access_row():
    row = {"record_id": "si-001", "guid": "https://id.si.edu/1",
           "descriptiveNonVisual": [{"field": "title", "displayLabel": "Portrait"},
                                    {"field": "creator", "displayLabel": "Unknown"},
                                    {"field": "date", "displayLabel": "1600/1644"},
                                    {"field": "usage_terms",
                                     "displayLabel": "CC0 - Public Domain"}],
           "inlineContent": {"mediaContent": [{"content": "https://media.si.edu/a.jpg"}]},
           "unit": "National Portrait Gallery"}

    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/robots.txt"):
            return httpx.Response(404, text="")
        return httpx.Response(200, json={"result": {"rows": [row], "totalCount": 1}})

    connector = SmithsonianOpenAccessConnector(api_key="TESTKEY")
    connector._client = client_for(handler)
    candidates = await connector.search({"terms": ["Ming"]})
    await connector.aclose()
    assert candidates[0]["institutional_collection"] == "National Portrait Gallery"
    assert candidates[0]["media_url"] == "https://media.si.edu/a.jpg"


# --------------------------------------------------------------------------- #
# Gallica: SRU priority, SPARQL fallback, IIIF manifest
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_gallica_prefers_sru_and_records_the_access_control_when_it_blocks():
    sru_body = "<html><title>Gallica | Vérification de sécurité</title></html>"

    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url.endswith("/robots.txt"):
            return httpx.Response(404, text="")
        if "/services/engine/search/sru" in url:
            return httpx.Response(200, text=sru_body, headers={"content-type": "text/html"})
        if "data.bnf.fr/sparql" in url:
            fixture = SPARQL_DESCRIBE_FIXTURE if "?p ?o" in str(request.url) else SPARQL_LABEL_FIXTURE
            return httpx.Response(200, json=fixture,
                                  headers={"content-type": "application/sparql-results+json"})
        return httpx.Response(404, text="")

    connector = GallicaConnector()
    connector._client = client_for(handler)
    candidates = await connector.search({"terms": ["Chine"]})
    await connector.aclose()

    assert connector.sru_blocked, "the SRU block must be recorded, not swallowed"
    assert "human-verification" in connector.sru_blocked["interpretation"]
    assert candidates and candidates[0]["retrieval_method"] == "OFFICIAL_SPARQL_ENDPOINT"
    assert candidates[0]["provider_id"] == "bnf_gallica"


@pytest.mark.asyncio
async def test_gallica_iiif_manifest_becomes_a_metadata_only_candidate():
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/robots.txt"):
            return httpx.Response(404, text="")
        return httpx.Response(200, json=GALLICA_MANIFEST_FIXTURE,
                              headers={"content-type": "application/json"})

    connector = GallicaConnector()
    connector._client = client_for(handler)
    candidate = await connector.get_item("btv1b10050599v")
    decision = await connector.get_rights(candidate)
    await connector.aclose()

    assert candidate["iiif_canvas_count"] == 1
    assert candidate["ark"] == "ark:/12148/btv1b10050599v"
    assert candidate["media_url"].startswith("https://gallica.bnf.fr/IIIF/")
    assert decision.rights_status == RightsStatus.RIGHTS_UNKNOWN.value
    assert decision.download_allowed is False
    assert candidate["acquisition_mode"] == AcquisitionMode.DISCOVERY_ONLY.value


def test_iiif_image_rendering_url_is_built_not_guessed():
    manifest_url = GALLICA_MANIFEST_FIXTURE["@id"]
    service = "https://gallica.bnf.fr/IIIF/ark:/12148/btv1b10050599v"
    rendered = GallicaConnector.image_render(service, size="843,")
    assert rendered == f"{service}/full/843,/0/default.jpg"
    assert GallicaConnector.image_render(service + "/info.json") == \
        f"{service}/full/max/0/default.jpg"


# --------------------------------------------------------------------------- #
# OAI-PMH / SRU parsing
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_oai_pmh_dublin_core_is_parsed_with_resumption_budget():
    """Europeana declares an OAI-PMH endpoint, so its connector must be able to
    harvest through it (docs/24 §3 priority 3)."""

    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/robots.txt"):
            return httpx.Response(404, text="")
        return httpx.Response(200, text=OAI_FIXTURE, headers={"content-type": "text/xml"})

    connector = EuropeanaConnector()
    connector._client = client_for(handler)
    records = await connector.list_records(query="Ming", max_pages=1)
    candidate = connector.candidate_from_oai(records[0])
    await connector.aclose()

    assert records and records[0]["header"]["identifier"].startswith("oai:bnf.fr")
    assert candidate["title"] == "Missionnaire Jésuite en habit de Mandarin"
    assert candidate["persistent_identifier"] == "ark:/12148/btv1b10050599v"
    assert candidate["retrieval_method"] == "OAI_PMH_METADATA_HARVEST"
    decision = connector.evaluate_rights(candidate)
    assert decision.rights_status == RightsStatus.PUBLIC_DOMAIN.value


@pytest.mark.asyncio
async def test_sru_xml_is_parsed_and_record_count_kept():
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/robots.txt"):
            return httpx.Response(404, text="")
        return httpx.Response(200, text=SRU_FIXTURE, headers={"content-type": "application/xml"})

    connector = GallicaConnector()
    connector._client = client_for(handler)
    result = await connector.search_sru("明神宗实录", index="dc.title")
    candidate = connector.candidate_from_sru(result["records"][0])
    await connector.aclose()

    assert result["numberOfRecords"] == 412
    assert candidate["title"] == "明神宗实录"
    assert candidate["persistent_identifier"] == "ark:/12148/cb45624254v"


def test_sru_query_escaping_cannot_alter_the_query_structure():
    built = default_query_builder('evil" OR dc.* exact "')
    assert built.count('"') == 2, f"quotes must be neutralised: {built}"
    assert "dc.title all" in built


# --------------------------------------------------------------------------- #
# SPARQL safety
# --------------------------------------------------------------------------- #
def test_sparql_literals_and_uris_are_escaped():
    assert rdf_literal('quote " and \\ backslash') == '"quote \\" and \\\\ backslash"'
    assert rdf_uri("https://data.bnf.fr/ark:/12148/cb1 x") == \
        "<https://data.bnf.fr/ark:/12148/cb1x>"
    with pytest.raises(ValueError):
        rdf_uri("javascript:alert(1)")


def test_sparql_queries_are_select_only_bounded_and_non_editing():
    with pytest.raises(SparqlError):
        ensure_limit("ASK ?s WHERE { ?s ?p ?o }")
    with pytest.raises(SparqlError):
        ensure_limit("INSERT DATA { <a> <b> <c> }")
    with pytest.raises(SparqlError):
        ensure_limit("SELECT * WHERE { ?s ?p ?o } LIMIT 999999")
    bounded = ensure_limit("SELECT ?s WHERE { ?s ?p ?o }")
    assert "LIMIT" in bounded


@pytest.mark.asyncio
async def test_sparql_endpoint_answering_with_html_is_a_block_not_an_empty_result():
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/robots.txt"):
            return httpx.Response(404, text="")
        return httpx.Response(200, text="<html>cache miss</html>",
                              headers={"content-type": "text/html"})

    connector = GallicaConnector()
    connector._client = client_for(handler)
    with pytest.raises(SparqlError) as excinfo:
        await connector.run_query("SELECT ?s WHERE { ?s ?p ?o }")
    await connector.aclose()
    assert "access-control" in str(excinfo.value)


# --------------------------------------------------------------------------- #
# RSS / sitemap / permitted HTML — the generic adapters, reused (integration doc:
# "future institutions should reuse these rather than custom-scraping each site")
# --------------------------------------------------------------------------- #
from hcis.acquisition.protocols.permitted_html import PermittedHtmlMixin  # noqa: E402
from hcis.acquisition.protocols.rss import RssMixin  # noqa: E402
from hcis.acquisition.protocols.sitemap import SitemapMixin  # noqa: E402
from hcis.acquisition.protocols.rest_json import RestJsonConnectorBase  # noqa: E402
from hcis.acquisition.registry import get_provider  # noqa: E402


class GenericProviderProbe(RestJsonConnectorBase, RssMixin, SitemapMixin, PermittedHtmlMixin):
    """A provider assembled purely from reusable protocol adapters."""

    PROVIDER_ID = "europeana"

    def __init__(self, **kwargs):
        super().__init__(get_provider("europeana"), **kwargs)


@pytest.mark.asyncio
async def test_rss_entries_become_discovery_candidates():
    feed = """<?xml version="1.0"?><rss version="2.0"><channel><title>New acquisitions</title>
    <item><title>新数字化《崇祯长编》影像</title><link>https://x.test/item/1</link>
    <dc:rights xmlns:dc="http://purl.org/dc/elements/1.1/">CC0</dc:rights>
    <pubDate>Tue, 02 Sep 2025 00:00:00 GMT</pubDate></item></channel></rss>"""

    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/robots.txt"):
            return httpx.Response(404, text="")
        return httpx.Response(200, text=feed, headers={"content-type": "application/rss+xml"})

    connector = GenericProviderProbe()
    connector._client = client_for(handler)
    entries = await connector.fetch_feed("https://x.test/feed.xml")
    candidate = connector.candidate_from_feed(entries[0])
    await connector.aclose()
    assert candidate["title"].startswith("新数字化")
    assert candidate["retrieval_method"] == "RSS_ATOM_FEED"
    assert connector.evaluate_rights(candidate).download_allowed is False  # no media URL


@pytest.mark.asyncio
async def test_sitemap_discovery_is_capped_and_rights_unknown():
    sitemap = """<?xml version="1.0"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
    """ + "".join(f"<url><loc>https://x.test/doc/{i}</loc><lastmod>2025-01-01</lastmod></url>"
                  for i in range(50)) + "</urlset>"

    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/robots.txt"):
            return httpx.Response(404, text="")
        return httpx.Response(200, text=sitemap, headers={"content-type": "application/xml"})

    connector = GenericProviderProbe()
    connector._client = client_for(handler)
    candidates = await connector.candidates_from_sitemap(url="https://x.test/sitemap.xml",
                                                        max_urls=5)
    await connector.aclose()
    assert len(candidates) == 5, "the sitemap ceiling must hold"
    assert all(c["rights_decision"]["download_allowed"] is False for c in candidates)
    assert any("TRUNCATED" in str(t) for t in connector.trace)


@pytest.mark.asyncio
async def test_permitted_html_refuses_site_crawls_and_headless_browsers():
    connector = GenericProviderProbe()
    from hcis.acquisition.http_policy import CrawlScopeError

    with pytest.raises(CrawlScopeError):
        await connector.read_page("https://x.test/a", crawl_all=True)
    with pytest.raises(CrawlScopeError):
        await connector.read_page("https://x.test/a", headless=True)
    with pytest.raises(CrawlScopeError):
        await connector.read_page("https://x.test/a", max_pages=99)


@pytest.mark.asyncio
async def test_permitted_html_reads_metadata_from_one_landing_page():
    page = """<html><head><title>明神宗实录 · 史语所</title>
    <meta name="dc.title" content="明神宗实录"/>
    <meta name="dc.creator" content="官修"/>
    <meta name="dc.rights" content="Academia Sinica: view only, no bulk retrieval"/>
    <meta name="citation_doi" content="10.1234/abcd"/>
    <link rel="canonical" href="https://ihp.test/shilu/1"/>
    </head><body><p>All rights reserved. 如需批量下载请另行申请。</p>
    <a href="https://ihp.test/pdf/1.pdf">PDF</a></body></html>"""

    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/robots.txt"):
            return httpx.Response(404, text="")
        return httpx.Response(200, text=page, headers={"content-type": "text/html"})

    connector = AcademiaSinicaDiscoveryConnector()
    connector._client = client_for(handler)
    candidate = await connector.discover("https://ihp.test/shilu/1")
    await connector.aclose()

    assert candidate["title"] == "明神宗实录 · 史语所"
    assert candidate["persistent_identifier"] == "10.1234/abcd"
    assert candidate["canonical_url"] == "https://ihp.test/shilu/1"
    assert candidate["rights_decision"]["download_allowed"] is False
    assert candidate["acquisition_mode"] in (AcquisitionMode.DISCOVERY_ONLY.value,
                                            AcquisitionMode.BLOCKED_RIGHTS.value)
    assert candidate["acquisition_mode"] != AcquisitionMode.AUTO_DOWNLOAD.value
    assert candidate["media_url"] is None, "an anchor is not a download grant"


# --------------------------------------------------------------------------- #
# sinica IHP discovery-only semantics
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_ihp_search_yields_pointers_never_media():
    connector = AcademiaSinicaDiscoveryConnector()
    candidates = await connector.search({"terms": ["袁崇焕"]})
    assert candidates
    assert all(c["media_url"] is None for c in candidates)
    assert all(c["acquisition_mode"] == AcquisitionMode.DISCOVERY_ONLY.value for c in candidates)
    assert all("袁崇焕" in (c["landing_url"] or "") for c in candidates)
    decision = await connector.get_rights(candidates[0])
    assert decision.download_allowed is False


@pytest.mark.asyncio
async def test_ihp_health_check_reports_measured_statuses_without_downloading():
    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/robots.txt"):
            return httpx.Response(404, text="")
        return httpx.Response(200, text="<html>ok</html>", headers={"content-type": "text/html"})

    connector = AcademiaSinicaDiscoveryConnector()
    connector._client = client_for(handler)
    health = await connector.health_check()
    await connector.aclose()
    assert health["download_permitted"] is False
    assert health["acquisition_mode"] == AcquisitionMode.DISCOVERY_ONLY.value
    assert len(health["systems"]) == 4
    assert all("status" in s for s in health["systems"])


@pytest.mark.asyncio
async def test_provider_info_reports_the_conduct_rules_of_the_connector():
    connector = NationalPalaceMuseumConnector()
    info = await connector.provider_info()
    assert info["provider_id"] == "npm_tw"
    assert info["headless_browser_allowed"] is False
    assert info["full_site_crawl_allowed"] is False
    assert info["robots_respected"] is True
    assert info["user_agent"].startswith("HCIS/")


# --------------------------------------------------------------------------- #
# protocol priority (gate A1)
# --------------------------------------------------------------------------- #
def test_protocol_priority_is_the_frozen_order():
    assert PROTOCOL_PRIORITY[:5] == [ConnectorProtocol.REST_JSON, ConnectorProtocol.IIIF,
                                    ConnectorProtocol.OAI_PMH, ConnectorProtocol.SRU,
                                    ConnectorProtocol.SPARQL]
    assert PROTOCOL_PRIORITY[-1] is ConnectorProtocol.PERMITTED_HTML
    assert is_machine_protocol(ConnectorProtocol.SRU) is True
    assert is_machine_protocol(ConnectorProtocol.PERMITTED_HTML) is False


def test_mixins_are_selected_in_priority_order():
    mixins = mixins_for([ConnectorProtocol.PERMITTED_HTML, ConnectorProtocol.REST_JSON,
                        ConnectorProtocol.SPARQL])
    assert mixins[0].__name__ == "RestJsonConnectorBase"
    assert [m.__name__ for m in mixins] == ["RestJsonConnectorBase", "SparqlMixin",
                                            "PermittedHtmlMixin"]


def test_registry_refuses_html_when_a_machine_api_exists():
    from hcis.acquisition.registry import assert_api_first, get_provider

    europeana = get_provider("europeana")
    with pytest.raises(ValueError):
        assert_api_first(europeana, ConnectorProtocol.PERMITTED_HTML)
    assert_api_first(europeana, ConnectorProtocol.IIIF)
    assert get_provider("sinica_ihp").default_acquisition_mode is AcquisitionMode.DISCOVERY_ONLY


# --------------------------------------------------------------------------- #
# locked contract shapes
# --------------------------------------------------------------------------- #
def test_rights_decision_returned_uses_the_locked_frozen_dataclass_fields():
    decision = EuropeanaConnector().evaluate_rights(
        {"candidate_id": "z", "provider_id": "europeana", "title": "t",
         "media_url": "https://x.test/a.jpg",
         "rights": ["http://creativecommons.org/publicdomain/zero/1.0/"]})
    assert set(vars(decision)) == {"rights_status", "license", "download_allowed",
                                  "analysis_allowed", "redistribution_allowed",
                                  "attribution_required", "policy_source", "reason"}
