"""Protocol adapters for the Source Acquisition Engine.

Priority is fixed by the frozen list in ``hcis.core.enums_ext.PROTOCOL_PRIORITY``
(docs/24 §3): machine protocols first, permitted-HTML discovery last, and never a
headless browser or a full-site crawl.

Mixins are transport-light and policy-heavy: they only parse what
:class:`~hcis.acquisition.protocols.rest_json.RestJsonConnectorBase` fetches, so
rights gating, robots respect, pacing and provenance cannot drift between
protocols.
"""
from __future__ import annotations

from hcis.core.enums_ext import PROTOCOL_PRIORITY, ConnectorProtocol

from .iiif import IiifMixin
from .oai_pmh import OaiPmhError, OaiPmhMixin
from .permitted_html import PermittedHtmlMixin
from .rest_json import (NORMALIZED_FIELDS, RestJsonConnectorBase, lang_aware,
                       normalize_candidate)
from .rss import RssMixin
from .sitemap import SITEMAP_URL_CEILING, SitemapMixin
from .sparql import (SparqlError, SparqlMixin, ensure_limit, rdf_literal, rdf_uri,
                     with_prefixes)
from .sru import SruError, SruMixin, default_query_builder

MIXIN_BY_PROTOCOL: dict[ConnectorProtocol, type] = {
    ConnectorProtocol.REST_JSON: RestJsonConnectorBase,
    ConnectorProtocol.IIIF: IiifMixin,
    ConnectorProtocol.OAI_PMH: OaiPmhMixin,
    ConnectorProtocol.SRU: SruMixin,
    ConnectorProtocol.SPARQL: SparqlMixin,
    ConnectorProtocol.RSS: RssMixin,
    ConnectorProtocol.SITEMAP: SitemapMixin,
    ConnectorProtocol.PERMITTED_HTML: PermittedHtmlMixin,
}


def mixins_for(protocols) -> tuple[type, ...]:
    """Mixin classes for a provider's protocol stack, in priority order.

    ``BULK_DATASET`` has no mixin: a bulk file is fetched through the ordinary
    download path once rights permit, which is a data-handling decision rather
    than a protocol one.
    """
    ordered = sorted({p if isinstance(p, ConnectorProtocol) else ConnectorProtocol(p)
                      for p in protocols}, key=lambda p: PROTOCOL_PRIORITY.index(p))
    return tuple(MIXIN_BY_PROTOCOL[p] for p in ordered if p in MIXIN_BY_PROTOCOL)


def is_machine_protocol(protocol: ConnectorProtocol | str) -> bool:
    return (protocol if isinstance(protocol, ConnectorProtocol)
            else ConnectorProtocol(protocol)) is not ConnectorProtocol.PERMITTED_HTML


__all__ = [
    "NORMALIZED_FIELDS", "RestJsonConnectorBase", "normalize_candidate", "lang_aware",
    "IiifMixin", "OaiPmhMixin", "OaiPmhError", "SruMixin", "SruError", "default_query_builder",
    "SparqlMixin", "SparqlError", "rdf_literal", "rdf_uri", "ensure_limit", "with_prefixes",
    "RssMixin", "SitemapMixin", "SITEMAP_URL_CEILING", "PermittedHtmlMixin",
    "MIXIN_BY_PROTOCOL", "mixins_for", "is_machine_protocol", "PROTOCOL_PRIORITY",
    "ConnectorProtocol",
]
