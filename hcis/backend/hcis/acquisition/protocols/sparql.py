"""SPARQL / Linked Open Data protocol mixin (docs/24 §3 priority 5).

Linked data is how an institution publishes its *authority* layer: who this
person is, what the controlled subject heading is, which ARK identifies the
record. That is exactly what a query planner needs and what a bare keyword
search cannot give.

Guards that are not optional here:

* a SELECT is always wrapped with a LIMIT — an unbounded query is a denial of
  service against a public endpoint;
* the endpoint is asked for ``application/sparql-results+json`` and HTML back is
  treated as an access-control/redirect failure, not as "no bindings";
* user-supplied terms are inserted through :func:`rdf_literal` / :func:`rdf_uri`
  so a quote in a search term cannot rewrite the query.
"""
from __future__ import annotations

import re
import urllib.parse
from typing import Any, Iterable

from hcis.core.enums_ext import ConnectorProtocol

DEFAULT_PREFIXES = {
    "rdfs": "http://www.w3.org/2000/01/rdf-schema#",
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "skos": "http://www.w3.org/2004/02/skos/core#",
    "dcterms": "http://purl.org/dc/terms/",
    "owl": "http://www.w3.org/2002/07/owl#",
    "frbroo": "http://erms.bnf.fr/frbr/frbr#",
    "rdaw": "http://rdaregistry.info/Elements/w/",
    "bdont": "http://data.bnf.fr/ontology/bnf-onto/",
}

MAX_LIMIT = 500
_SAFETY_LIMIT_RE = re.compile(r"\bLIMIT\s+(\d+)", re.IGNORECASE)


class SparqlError(RuntimeError):
    pass


def rdf_literal(text: str, language: str | None = None) -> str:
    """Escape a Python string into a safe RDF literal."""
    escaped = str(text).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")
    return f'"{escaped}"@{language}' if language else f'"{escaped}"'


def rdf_uri(url: str) -> str:
    cleaned = re.sub(r"[\s\"'<>{}|^`\[\]\\]", "", str(url))
    if not re.match(r"^https?://", cleaned):
        raise ValueError(f"NOT_AN_HTTP_URI:{cleaned[:60]}")
    return f"<{cleaned}>"


def with_prefixes(query: str, prefixes: dict[str, str] | None = None) -> str:
    """Add the PREFIX declarations a query needs, without duplicating any."""
    merged = dict(DEFAULT_PREFIXES)
    merged.update(prefixes or {})
    body = query.strip()
    declared = {re.match(r"PREFIX\s+([A-Za-z0-9_]*):", line).group(1)
                for line in body.splitlines()
                if line.strip().upper().startswith("PREFIX")
                and re.match(r"PREFIX\s+([A-Za-z0-9_]*):", line.strip())}
    needed = [f"PREFIX {p}: <{u}>" for p, u in merged.items()
              if p not in declared and f"{p}:" in body]
    return "\n".join(needed + [body])


def ensure_limit(query: str, limit: int = 50) -> str:
    """Bound the query. A SELECT without LIMIT is refused, not silently allowed."""
    if not re.search(r"\bSELECT\b", query, re.IGNORECASE):
        raise SparqlError("ONLY_SELECT_QUERIES_ARE_ALLOWED:DESCRIBE/CONSTRUCT/UPDATE are refused")
    if re.search(r"\bINSERT\b|\bDELETE\b|\bCLEAR\b|\bLOAD\b", query, re.IGNORECASE):
        raise SparqlError("SPARQL_UPDATE_FORBIDDEN")
    match = _SAFETY_LIMIT_RE.search(query)
    if match:
        current = int(match.group(1))
        if current > MAX_LIMIT:
            raise SparqlError(f"LIMIT_TOO_LARGE:{current}>{MAX_LIMIT}")
        return query
    clipped = query.rstrip().rstrip(";")
    return f"{clipped}\nLIMIT {min(max(1, int(limit)), MAX_LIMIT)}"


class SparqlMixin:
    """Query a SPARQL endpoint and normalize bindings into candidates.

    No ``__init__``: providers that also mix in OAI/SRU/IIIF must keep one working
    constructor (see :class:`~hcis.acquisition.protocols.rest_json.RestJsonConnectorBase`).
    """

    SPARQL_RETRIEVAL_METHOD = "OFFICIAL_SPARQL_ENDPOINT"
    #: extra PREFIX bindings a connector may declare as a class attribute
    sparql_prefixes: dict[str, str] = {}

    def sparql_url(self, query: str, *, limit: int = 50) -> tuple[str, dict[str, str]]:
        base = self.definition.endpoints.get("sparql") if self.definition else None
        if not base:
            raise KeyError(f"provider {self.provider_id} declares no sparql endpoint")
        final = ensure_limit(with_prefixes(query, self.sparql_prefixes), limit)
        return base, {"query": final}

    async def run_query(self, query: str, *, limit: int = 50, method: str = "GET") -> dict[str, Any]:
        """Execute a SELECT and return ``{bindings, query, sent_query, http_status}``."""
        url, params = self.sparql_url(query, limit=limit)
        headers = {"Accept": "application/sparql-results+json"}
        if method.upper() == "POST":
            outcome = await self.request(url, method="POST",
                                         data=urllib.parse.urlencode(params),
                                         headers={**headers,
                                                  "Content-Type": "application/x-www-form-urlencoded"},
                                         kind="sparql_post")
        else:
            outcome = await self.request(url, params=params, kind="sparql_get", headers=headers)
        response = outcome.response
        if response is None:
            raise SparqlError("SPARQL_NO_RESPONSE")
        content_type = (response.headers.get("content-type") or "")
        if response.status_code >= 400:
            raise SparqlError(f"SPARQL_HTTP_{response.status_code}:{content_type}")
        if "json" not in content_type:
            raise SparqlError(
                f"SPARQL_NOT_JSON:{content_type} — endpoint answered with a document, "
                "which usually means an access-control interstitial rather than an empty result")
        payload = response.json()
        bindings = ((payload.get("results") or {}).get("bindings")) or []
        return {"bindings": bindings,
                "head": ((payload.get("head") or {}).get("vars")) or [],
                "sent_query": params["query"],
                "http_status": response.status_code,
                "endpoint": url}

    @staticmethod
    def value_of(binding: dict, key: str) -> Any:
        cell = binding.get(key)
        if not isinstance(cell, dict):
            return None
        if "value" not in cell:
            return None
        if cell.get("type") == "bnode":
            return f"_:{cell['value']}"
        return cell["value"]

    @staticmethod
    def language_of(binding: dict, key: str) -> str | None:
        cell = binding.get(key) or {}
        return cell.get("xml:lang") or cell.get("lang")

    @staticmethod
    def literal_text(value: Any, *, language: str | None = None) -> str:
        return f"{value}@{language}" if language else str(value)

    # ------------------------------------------------------------------ #
    def label_query(self, label: str, *, subject_var: str = "s") -> str:
        """Exact-label lookup: index-friendly, so a large endpoint stays responsive."""
        return (f"SELECT ?{subject_var} ?label WHERE {{ "
                f"?{subject_var} rdfs:label ?label . "
                f"FILTER(?label = {rdf_literal(label)}) }} LIMIT 5")

    def describe_query(self, uri: str, *, limit: int = 120) -> str:
        return f"SELECT ?p ?o WHERE {{ {rdf_uri(uri)} ?p ?o }} LIMIT {min(limit, MAX_LIMIT)}"

    def build_candidates_from_bindings(self, bindings: list[dict], *,
                                       uri_var: str = "s", label_var: str | None = None,
                                       endpoint: str | None = None,
                                       relevance: float | None = None) -> list[dict]:
        from hcis.acquisition.protocols.rest_json import normalize_candidate

        out: list[dict] = []
        for binding in bindings:
            uri = self.value_of(binding, uri_var)
            if not uri:
                continue
            label = self.value_of(binding, label_var) if label_var else None
            raw = {
                "title": label or uri.rstrip("/").split("/")[-1],
                "identifier": uri,
                "persistent_identifier": _ark(uri),
                "landing_url": uri if uri.startswith("http") else None,
                "metadata_url": uri if uri.startswith("http") else None,
                "language": self.language_of(binding, label_var or ""),
                "label_bindings": {k: self.value_of(binding, k) for k in binding},
            }
            out.append(normalize_candidate(
                raw, provider_id=self.provider_id,
                institution=getattr(self.definition, "institution", None),
                retrieval_method=self.SPARQL_RETRIEVAL_METHOD,
                protocol=ConnectorProtocol.SPARQL, endpoint=endpoint,
                external_id=uri, relevance=relevance,
                connector_version=self.CONNECTOR_VERSION))
        return out

    def build_candidate_from_describe(self, uri: str, bindings: list[dict], *,
                                     endpoint: str | None = None) -> dict:
        """Collapse a ``<uri> ?p ?o`` result into one normalized candidate."""
        from hcis.acquisition.protocols.rest_json import normalize_candidate

        def collect(suffix: str) -> list[str]:
            return [str(self.value_of(b, "o")) for b in bindings
                    if str(self.value_of(b, "p") or "").endswith(suffix)]

        titles = collect("#label") or collect("/title") or collect("title")
        creators = collect("#creator") or collect("/creator")
        dates = collect("Date") or collect("/date")
        subjects = collect("Subject") or collect("/subject")
        descriptions = collect("description") or collect("note")
        languages = collect("language")
        rights = [v for v in (collect("rights") + collect("license") + collect("utilisation"))
                  if v]
        types = collect("#type") or collect("/type")
        raw = {
            "title": titles[:1] or [uri.rstrip("/").split("/")[-1]],
            "creator": creators[:3],
            "date": dates[:2],
            "description": descriptions[:3],
            "subjects": subjects[:8],
            "language": languages[:2],
            "identifier": uri,
            "persistent_identifier": _ark(uri),
            "landing_url": uri,
            "metadata_url": uri,
            "rights": rights or None,
            "type": types[:3],
            "predicate_count": len(bindings),
            "predicates": sorted({str(self.value_of(b, "p")) for b in bindings})[:40],
        }
        return normalize_candidate(
            raw, provider_id=self.provider_id,
            institution=getattr(self.definition, "institution", None),
            retrieval_method=self.SPARQL_RETRIEVAL_METHOD,
            protocol=ConnectorProtocol.SPARQL, endpoint=endpoint or uri,
            external_id=uri, connector_version=self.CONNECTOR_VERSION)


def _ark(uri: str) -> str | None:
    match = re.search(r"ark:\s*/?([0-9]{5}/[A-Za-z0-9\-#]+)", uri or "", re.IGNORECASE)
    return match.group(0).replace(" ", "") if match else None


def terms_to_rdf_values(terms: Iterable[str]) -> str:
    """``VALUES ?label { "a" "b" }`` — one request instead of N, with escaping."""
    literals = " ".join(rdf_literal(t) for t in terms if t)
    return f"VALUES ?label {{ {literals} }}"
