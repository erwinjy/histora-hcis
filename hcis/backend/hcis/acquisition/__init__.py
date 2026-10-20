"""Source Acquisition Engine.

Implements docs/24 (engine), docs/25 (registry), docs/26 (data model) and
docs/27 (acceptance gates A0–A10) against the frozen contract in
``hcis.acquisition.contracts``.

Layering, top to bottom:

``service``       queue + state machine + gap search + vault hand-off
``connectors``    the six registered institutions
``protocols``     how a response is read (REST/IIIF/OAI/SRU/SPARQL/RSS/sitemap/HTML)
``rights``        the decision gate (what may we do with this object?)
``dedup``         layered identity resolution (is this already known?)
``query_planner`` multilingual/alias expansion under the privacy rule
``registry``      who we may talk to, and under what conduct rules
``ratelimit`` / ``http_policy`` — how often, and in what manner

Imported lazily on purpose: the engine reaches out through ``httpx`` and the
database, and an ``__init__`` that eagerly imports all of it would make
``import hcis.acquisition`` depend on network-facing modules and slow down test
collection. Import the module you need.
"""
from __future__ import annotations

__all__ = ["contracts", "rights", "ratelimit", "http_policy", "query_planner", "dedup",
           "registry", "protocols", "connectors", "service"]
