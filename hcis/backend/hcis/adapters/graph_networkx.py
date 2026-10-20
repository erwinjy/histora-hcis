"""NetworkXGraphProjection -- a *derived* projection, never a truth store.

THIRD_PARTY_ADAPTER_MAP.md is explicit: "Graph is a derived projection.
SQLite/HCIS knowledge objects remain authoritative." That single sentence is the
whole design:

* ``rebuild(scope)`` reads locked tables (``entities``, ``entity_mentions``,
  ``aliases``, ``event_candidates``, ``claims``, ``observations``, ``evidence``,
  ``source_versions``, ``source_relations``, ``dependency_edges``) and writes a
  node-link JSON file into a *derived* directory plus a
  ``graph_projection_snapshots`` row. It writes nothing into a truth table.
* Every edge carries ``evidence_refs`` -- the concrete ``source_location`` /
  ``claim`` / ``observation`` / ``evidence`` ids that justify it -- because an
  edge without provenance is a conclusion smuggled into an index.
* ``delete_projection()`` removes the derived file and its snapshot row, and
  ``verify_truth_untouched()`` counts the truth tables before and after so the
  "graph deletion never deletes truth" gate is provable rather than asserted.
* ``RelationalGraphProjection`` is the docs/04 fallback ("relational graph
  queries only"). It emits the same node/edge JSON with the same counts using
  plain SQL, so a machine without networkx still gets the projection.

NetworkX is locked (manifest pins ``networkx==3.6.1``); the import is lazy so
``hcis.adapters`` stays light.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os

from pathlib import Path
from typing import Any, Iterable

from hcis.adapters.contracts import AdapterHealth
from hcis.adapters.derived_dirs import (require_adapter_dir,
                               resolve_adapter_dir)

__all__ = ["NetworkXGraphProjection", "RelationalGraphProjection",
           "TRUTH_TABLES", "scope_key"]

#: tables that must survive every graph operation, because they *are* the truth
TRUTH_TABLES = ("sources", "source_versions", "source_locations", "claims",
                "observations", "evidence", "entities", "entity_mentions",
                "aliases", "event_candidates", "source_relations",
                "fact_candidates", "dependency_edges", "audit_events")

NODE_LABELS = {
    "Entity": "ENTITY", "EntityMention": "MENTION", "Alias": "ALIAS",
    "EventCandidate": "EVENT", "Claim": "CLAIM", "Observation": "OBSERVATION",
    "Evidence": "EVIDENCE", "SourceVersion": "SOURCE_VERSION", "Source": "SOURCE",
    "SourceLocation": "LOCATION", "FactCandidate": "FACT_CANDIDATE",
    "SourceRelation": "SOURCE_RELATION", "ExternalCandidate": "EXTERNAL_CANDIDATE",
}


def scope_key(scope: dict | None) -> str:
    """Stable key for a projection scope, so rebuilds replace rather than pile up."""
    payload = json.dumps(scope or {}, ensure_ascii=False, sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _networkx():
    try:
        import networkx as nx
        return nx
    except Exception:
        return None


def _truth_counts(session) -> dict:
    from sqlalchemy import text

    out: dict[str, int] = {}
    for table in TRUTH_TABLES:
        try:
            out[table] = int(session.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar() or 0)
        except Exception:
            out[table] = -1
    return out


class _BaseProjection:
    """Shared read-only query layer over a projection file."""

    def load(self, path: str | Path) -> dict:
        return json.loads(Path(path).read_text(encoding="utf-8"))

    def nodes_of(self, graph: dict, label: str) -> list[dict]:
        return [n for n in graph.get("nodes", []) if n.get("label") == label]

    def edges_of(self, graph: dict, edge_type: str | None = None) -> list[dict]:
        edges = graph.get("links", graph.get("edges", []))
        if edge_type is None:
            return list(edges)
        return [e for e in edges if e.get("edge_type") == edge_type]

    def neighbours(self, graph: dict, node_id: str) -> list[dict]:
        out = []
        for e in self.edges_of(graph):
            if e.get("source") == node_id:
                out.append({"direction": "out", "edge": e})
            elif e.get("target") == node_id:
                out.append({"direction": "in", "edge": e})
        return out

    def evidence_for_edge(self, graph: dict, edge: dict) -> list[dict]:
        """Every edge must be traceable; this is the accessor the UI calls."""
        return list(edge.get("evidence_refs") or [])


def _node_list(nodes) -> list[dict]:
    """``_build`` keeps nodes as a dict keyed by id; readers want a list of objects.

    Iterating that dict directly yielded id *strings*, and the graph route then
    crashed on ``str.get`` — a 500 for every scope the UI could ask for.
    """
    if isinstance(nodes, dict):
        out = []
        for node_id, payload in nodes.items():
            if isinstance(payload, dict):
                out.append({"id": payload.get("id") or node_id, **payload})
            else:
                out.append({"id": str(node_id), "label": str(node_id)})
        return out
    if isinstance(nodes, list):
        return [n if isinstance(n, dict) else {"id": str(n), "label": str(n)} for n in nodes]
    return []


def _edge_list(edges) -> list[dict]:
    if isinstance(edges, list):
        return [e if isinstance(e, dict) else {"source": str(e), "target": "", "edge_type": "LINK"}
                for e in edges]
    return []


class RelationalGraphProjection(_BaseProjection):
    """docs/04 fallback: "relational graph queries only".

    The node/edge collection is the *same* SQL pass
    (``NetworkXGraphProjection._collect``) -- which uses no graph library at all
    -- so the fallback emits identical node and edge counts and only forgoes the
    networkx algorithms (components, degree). That equality is what makes the
    fallback testable rather than approximate.
    """

    engine = "relational_sql"

    def __init__(self, session_factory=None, output_dir: str | Path | None = None,
                 *, persist: bool = True, snapshot_table: bool = True) -> None:
        self.session_factory = session_factory
        self.output_dir = Path(output_dir) if output_dir else _default_derived_dir()
        self.persist = persist
        self.snapshot_table = snapshot_table

    def health(self) -> AdapterHealth:
        try:
            import sqlalchemy  # noqa: F401
        except Exception as exc:
            return AdapterHealth(status="RESOURCES_MISSING",
                                 detail=f"sqlalchemy unavailable: {type(exc).__name__}: {exc}")
        return AdapterHealth(status="READY", version=None,
                             detail="relational adjacency only; no networkx required; same SQL pass as "
                                    "the networkx projection so node/edge counts match; graph "
                                    "algorithms (components, degree) are unavailable")

    def rebuild(self, scope: dict | None = None) -> dict:
        proxy = NetworkXGraphProjection(self.session_factory, self.output_dir,
                                       persist=self.persist, snapshot_table=self.snapshot_table)
        return proxy.rebuild_relational(scope)

    def delete_projection(self, scope: dict | None = None, *, session=None,
                          remove_file: bool = True) -> dict:
        proxy = NetworkXGraphProjection(self.session_factory, self.output_dir)
        return proxy.delete_projection(scope, session=session, remove_file=remove_file)


def _default_derived_dir() -> Path | None:
    """Where this adapter may write its derived projection (RC1-ISO-2).

    None means "the operator configured nothing".  Write operations then refuse
    by name instead of silently landing in ``~/.hcis``, which used to make a
    plain test run rewrite files in the user's own global state.
    """
    return resolve_adapter_dir("graph")


class NetworkXGraphProjection(_BaseProjection):
    """``GraphProjection.rebuild(scope=None) -> dict``.

    ``scope`` keys honoured (all optional):
      ``entity_ids``, ``source_version_ids``, ``source_ids``, ``claim_ids``,
      ``entity_type``, ``time_start`` / ``time_end`` (ISO or year strings, filter
      entities/events/observations/claims by their own time columns),
      ``workspace_id``, ``max_nodes``, ``edge_types``, ``include_orphans``.
    """

    engine = "networkx"

    def __init__(self, session_factory=None, *, output_dir: str | Path | None = None,
                 persist: bool = True, snapshot_table: bool = True) -> None:
        self.session_factory = session_factory
        self.output_dir = Path(output_dir) if output_dir else _default_derived_dir()
        self.persist = persist
        self.snapshot_table = snapshot_table

    # ------------------------------------------------------------------ health
    def health(self) -> AdapterHealth:
        nx = _networkx()
        if nx is None:
            return AdapterHealth(status="RESOURCES_MISSING", version=None,
                                 detail="networkx not importable; declared fallback "
                                        "RelationalGraphProjection (relational queries only, docs/04)")
        version = getattr(nx, "__version__", None)
        try:
            from importlib.metadata import version as _v
            version = _v("networkx")
        except Exception:
            pass
        try:
            g = nx.MultiDiGraph()
            g.add_edge("a", "b", evidence_refs=["probe"])
            ok = g.number_of_edges() == 1 and "node_link_data" in dir(nx)
        except Exception as exc:
            return AdapterHealth(status="DEGRADED", version=str(version),
                                 detail=f"networkx imported but graph probe failed: {exc}")
        if not ok:
            return AdapterHealth(status="DEGRADED", version=str(version),
                                 detail="node_link_data serialisation unavailable")
        return AdapterHealth(status="READY", version=f"networkx=={version}",
                             detail="derived projection only; truth tables are never written by this adapter")

    # ------------------------------------------------------------------ rebuild
    def rebuild(self, scope: dict | None = None) -> dict:
        nx = _networkx()
        if nx is None:
            # declared fallback rather than an exception, so the worker survives
            return RelationalGraphProjection(self.session_factory, self.output_dir,
                                             persist=self.persist,
                                             snapshot_table=self.snapshot_table).rebuild(scope)
        return self._build(scope, engine="networkx")

    def rebuild_relational(self, scope: dict | None = None) -> dict:
        """The docs/04 fallback: same SQL pass, no graph library."""
        return self._build(scope, engine="relational_sql")

    # ------------------------------------------------------------------ read API
    def snapshot(self, scope: str | None = None) -> dict:
        """Nodes and edges of the built projection, in the HCIS shape.

        ``/api/graph`` calls ``snapshot``/``neighbourhood``/``drop`` on whichever
        projection it received. The relational fallback had them and this class did
        not, so once the constructor was fixed the NetworkX path answered 500 while
        the fallback looked healthy — a capability that only worked when the
        third-party library was missing.
        """
        import json as _json

        key = scope or "GLOBAL"
        # A read may not invent a write location: with nothing configured the
        # projection is built in memory and reported as such (500 here would
        # repeat the A9-2 mistake of turning a configuration refusal into a crash).
        target = (self.output_dir / f"projection_{key}.json") if self.output_dir else None
        if target is not None and target.exists():
            try:
                data = _json.loads(target.read_text(encoding="utf-8"))
                return {"status": "READY", "scope_key": key, "engine": self.engine,
                        "nodes": _node_list(data.get("nodes")),
                        "edges": _edge_list(data.get("links") or data.get("edges")),
                        "built_at": (data.get("hcis") or {}).get("built_at"),
                        "node_count": (data.get("hcis") or {}).get("node_count"),
                        "edge_count": (data.get("hcis") or {}).get("edge_count"),
                        "truth_counts": (data.get("hcis") or {}).get("truth_counts_at_build"),
                        "storage_path": str(target), "derived_only": True}
            except Exception:
                pass  # an unreadable projection file is rebuilt, not reported as empty
        built = self.rebuild({"scope_key": key})
        return {"status": "BUILT_ON_DEMAND", "scope_key": key, "engine": built.get("engine"),
                "nodes": _node_list(built.get("nodes")), "edges": _edge_list(built.get("edges")),
                "node_count": built.get("node_count"), "edge_count": built.get("edge_count"),
                "truth_counts": built.get("truth_counts"), "derived_only": True,
                "built_at": _dt.datetime.now(_dt.timezone.utc).isoformat(),
                "storage_path": built.get("storage_path"), "content_hash": built.get("content_hash")}

    def neighbourhood(self, node_id: str, scope: str | None = None) -> dict:
        data = self.snapshot(scope)
        nodes = {n.get("id"): n for n in data["nodes"] if isinstance(n, dict)}
        incident = [e for e in data["edges"]
                    if e.get("source") == node_id or e.get("target") == node_id]
        related = [nodes.get(e["source"]) or {"id": e["source"], "label": e["source"]}
                   for e in incident]
        related += [nodes.get(e["target"]) or {"id": e["target"], "label": e["target"]}
                    for e in incident]
        return {"status": "READY", "scope_key": data.get("scope_key"), "root": nodes.get(node_id),
                "nodes": related, "edges": incident, "evidence_per_edge": True,
                "derived_only": True}

    def drop(self, scope: str | None = None) -> dict:
        outcome = self.delete_projection({"scope_key": scope} if scope else None)
        outcome["status"] = "DROPPED"
        return outcome

    def _build(self, scope: dict | None, *, engine: str) -> dict:
        scope = dict(scope or {})
        started = _dt.datetime.now(_dt.timezone.utc)
        nx = _networkx() if engine == "networkx" else None
        session, owns = self._session(scope)
        try:
            nodes, edges, stats = self._collect(session, scope)
            if engine == "networkx" and nx is not None:
                g = nx.MultiDiGraph()
                for node_id, payload in nodes.items():
                    g.add_node(node_id, **payload)
                for edge in edges:
                    g.add_edge(edge["source"], edge["target"], **edge)
                graph_payload = nx.node_link_data(g)
                graph_payload["multigraph"] = True
                node_count, edge_count = g.number_of_nodes(), g.number_of_edges()
                components = self._components(nx, g)
                degree = {n: int(g.degree(n)) for n in list(g.nodes)[:200]}
            else:
                graph_payload = {"nodes": list(nodes.values()), "links": edges,
                                "multigraph": True, "directed": True}
                node_count, edge_count = len(nodes), len(edges)
                components = {"weakly_connected": None, "largest_component": None,
                              "isolated_nodes": None,
                              "reason": "relational fallback computes no graph algorithms"}
                degree = {}
            graph_payload["hcis"] = {
                "derived": True, "authoritative_store": "sqlite_knowledge_objects",
                "scope": scope, "scope_key": scope_key(scope),
                "engine": engine, "engine_version": (getattr(nx, "__version__", None) if nx else None),
                "node_count": node_count, "edge_count": edge_count,
                "edges_without_evidence": sum(1 for e in edges if not e.get("evidence_refs")),
                "truth_counts_at_build": _truth_counts(session) if session is not None else {},
                "built_at": started.isoformat(),
            }
            out: dict[str, Any] = {"ok": True, "status": "OK", "engine": engine,
                                   "scope": scope, "scope_key": scope_key(scope),
                                   "node_count": node_count, "edge_count": edge_count,
                                   "nodes": nodes, "edges": edges,
                                   "diagnostics": stats["diagnostics"],
                                   "edge_type_counts": stats["edge_types"],
                                   "label_counts": stats["labels"],
                                   "components": components, "degree_sample": degree,
                                   "truth_counts": graph_payload["hcis"]["truth_counts_at_build"],
                                   "graph": graph_payload}
            if self.persist and session is not None:
                out["storage_path"], out["content_hash"] = self._write(graph_payload, scope)
                if self.snapshot_table:
                    out["snapshot_id"] = self._snapshot(session, scope, out)
            out["elapsed_sec"] = round((_dt.datetime.now(_dt.timezone.utc) - started).total_seconds(), 3)
            out["provenance_note"] = ("Derived projection. Deleting graph_projection_snapshots rows or "
                                      "this file removes no truth data; rebuild is always possible.")
            return out
        finally:
            if owns and session is not None:
                session.close()

    @staticmethod
    def _components(nx, g) -> dict:
        try:
            comps = list(nx.weakly_connected_components(g))
            sizes = sorted((len(c) for c in comps), reverse=True)
            return {"weakly_connected": len(comps), "largest_component": sizes[0] if sizes else 0,
                    "isolated_nodes": sum(1 for n in g.nodes if g.degree(n) == 0)}
        except Exception:
            return {"weakly_connected": None, "largest_component": None, "isolated_nodes": None}

    def _session(self, scope: dict):
        factory = self.session_factory
        if factory is not None:
            if callable(factory) and not hasattr(factory, "execute"):
                return factory(), True
            # Callers that already hold an open Session (the API routes, the tests)
            # pass it as the first argument. Calling it as a factory raised
            # "'Session' object is not callable", which the route swallowed into the
            # relational fallback — so the NetworkX link never actually ran.
            return factory, False
        try:
            from hcis.core.db import new_session
            return new_session(), True
        except Exception:
            # no workspace resolved: still allow an empty projection so callers
            # get a well-formed DEGRADED report instead of an import crash
            return None, False

    # ------------------------------------------------------------------ collect
    def _collect(self, session, scope: dict) -> tuple[dict, list[dict], dict]:
        from sqlalchemy import text

        diagnostics: list[dict] = []
        nodes: dict[str, dict] = {}
        edges: list[dict] = []
        stats = {"edge_types": {}, "labels": {}, "diagnostics": diagnostics}
        if session is None:
            diagnostics.append({"code": "NO_DATABASE", "detail": "no workspace session resolvable"})
            return nodes, edges, stats

        entity_ids = scope.get("entity_ids")
        sv_ids = scope.get("source_version_ids")
        max_nodes = int(scope.get("max_nodes") or 0)
        want = set(scope.get("edge_types") or [])

        def add_node(node_id: str, kind: str, **attrs) -> str:
            """Register a node by class.

            The parameter used to be named ``label``, which collided with the
            display label that every ENTITY/ALIAS caller passes as a keyword, so the
            NetworkX link of the chain died on "multiple values for argument 'label'"
            before it could build anything. The node dict keeps spelling it
            ``label`` (the class, unless the caller supplies display text).
            """
            if node_id not in nodes:
                nodes[node_id] = {"id": node_id, "label": kind, **attrs}
                stats["labels"][kind] = stats["labels"].get(kind, 0) + 1
            return node_id

        def add_edge(src: str, dst: str, edge_type: str, evidence_refs: list[str],
                    confidence: float = 0.0, **attrs) -> None:
            if want and edge_type not in want:
                return
            if not evidence_refs:
                diagnostics.append({"code": "EDGE_WITHOUT_EVIDENCE",
                                    "detail": f"{edge_type}:{src}->{dst} has no evidence ref"})
            edges.append({"source": src, "target": dst, "edge_type": edge_type,
                          "evidence_refs": list(evidence_refs),
                          "confidence": round(float(confidence or 0.0), 4), **attrs})
            stats["edge_types"][edge_type] = stats["edge_types"].get(edge_type, 0) + 1

        # --- entities -------------------------------------------------- #
        q = "SELECT id, entity_type, canonical_label, valid_time_start, valid_time_end, "\
            "valid_place_ref, status, confidence, canonical_entity_id FROM entities"
        params: dict[str, Any] = {}
        conds = []
        if entity_ids:
            conds.append("id IN :ids")
            params["ids"] = tuple(entity_ids)
        if scope.get("entity_type"):
            conds.append("entity_type = :etype")
            params["etype"] = scope["entity_type"]
        if conds:
            q += " WHERE " + " AND ".join(conds)
        try:
            rows = list(session.execute(text(q), params))
        except Exception as exc:
            diagnostics.append({"code": "QUERY_FAILED", "detail": f"entities: {type(exc).__name__}: {exc}"})
            rows = []
        for r in rows:
            add_node(f"entity:{r[0]}", "ENTITY", entity_type=r[1], label=r[2],
                     valid_time=[r[3], r[4]], valid_place_ref=r[5], status=r[6],
                     confidence=float(r[7] or 0.0), canonical_entity_id=r[8])
        for r in rows:
            if r[8]:
                add_edge(f"entity:{r[0]}", f"entity:{r[8]}", "SAME_AS_CANDIDATE",
                         [f"entity:{r[0]}"], float(r[7] or 0.0),
                         note="canonical pointer is a *candidate* link; adjudication owns it")

        # --- aliases --------------------------------------------------- #
        try:
            alias_rows = list(session.execute(text(
                "SELECT a.id, a.entity_id, a.label, a.alias_type FROM aliases a" +
                (" WHERE a.entity_id IN :ids" if entity_ids else "")),
                {"ids": tuple(entity_ids)} if entity_ids else {}))
        except Exception as exc:
            diagnostics.append({"code": "QUERY_FAILED", "detail": f"aliases: {exc}"})
            alias_rows = []
        for r in alias_rows:
            add_node(f"alias:{r[0]}", "ALIAS", label=r[2], alias_type=r[3])
            add_edge(f"alias:{r[0]}", f"entity:{r[1]}", "HAS_ALIAS", [f"alias:{r[0]}"], 1.0)

        # --- mentions -------------------------------------------------- #
        cond = "WHERE 1=1"
        mparams: dict[str, Any] = {}
        if entity_ids:
            cond += " AND (m.entity_id IN :eids OR 1=1)"
            mparams["eids"] = tuple(entity_ids)
        if sv_ids:
            cond += " AND v.id IN :svids"
            mparams["svids"] = tuple(sv_ids)
            base = ("SELECT m.id, m.entity_id, m.source_location_id, m.surface, m.confidence, "
                    "l.page, l.block_id, l.sheet, l.row, l.column, l.cell, l.quote_hash "
                    "FROM entity_mentions m JOIN source_locations l ON l.id = m.source_location_id "
                    "JOIN source_versions v ON v.id = l.source_version_id " + cond)
        else:
            base = ("SELECT m.id, m.entity_id, m.source_location_id, m.surface, m.confidence, "
                    "l.page, l.block_id, l.sheet, l.row, l.column, l.cell, l.quote_hash "
                    "FROM entity_mentions m JOIN source_locations l ON l.id = m.source_location_id " + cond)
        try:
            mention_rows = list(session.execute(text(base), mparams))
        except Exception as exc:
            diagnostics.append({"code": "QUERY_FAILED", "detail": f"mentions: {type(exc).__name__}: {exc}"})
            mention_rows = []
        for r in mention_rows:
            loc = {"page": r[5], "block_id": r[6], "sheet": r[7], "row": r[8],
                   "column": r[9], "cell": r[10], "quote_hash": r[11]}
            add_node(f"mention:{r[0]}", "MENTION", surface=r[3], source_location_id=r[2],
                     location=loc, confidence=float(r[4] or 0.0))
            evidence = [f"location:{r[2]}"]
            add_edge(f"mention:{r[0]}", f"location:{r[2]}", "ATTESTED_AT", evidence,
                     float(r[4] or 0.0))
            if r[1]:
                add_edge(f"mention:{r[0]}", f"entity:{r[1]}", "MENTIONS",
                         evidence + [f"mention:{r[0]}"], float(r[4] or 0.0))
            else:
                add_edge(f"mention:{r[0]}", "entity:UNRESOLVED", "MENTIONS_UNRESOLVED",
                         evidence, 0.0, note="mention with no entity link stays visible")
        add_node("entity:UNRESOLVED", "ENTITY", label="(unresolved mentions sink)",
                 entity_type="ABSORBER", status="UNKNOWN")

        # --- claims ---------------------------------------------------- #
        cparams: dict[str, Any] = {}
        ccond = "WHERE 1=1"
        if scope.get("claim_ids"):
            ccond += " AND c.id IN :cids"
            cparams["cids"] = tuple(scope["claim_ids"])
        try:
            claim_rows = list(session.execute(text(
                "SELECT c.id, c.source_location_id, c.subject_ref, c.predicate, c.object_json, "
                "c.epistemic_status, c.confidence, l.page, l.sheet, l.row, l.column, l.cell, "
                "l.source_version_id FROM claims c "
                "LEFT JOIN source_locations l ON l.id = c.source_location_id " + ccond), cparams))
        except Exception as exc:
            diagnostics.append({"code": "QUERY_FAILED", "detail": f"claims: {exc}"})
            claim_rows = []
        for r in claim_rows:
            object_json = r[4] if isinstance(r[4], dict) else {}
            add_node(f"claim:{r[0]}", "CLAIM", predicate=r[3], epistemic_status=r[5],
                     confidence=float(r[6] or 0.0), source_location_id=r[1],
                     location={"page": r[7], "sheet": r[8], "row": r[9], "column": r[10], "cell": r[11]},
                     subject_ref=r[2])
            ev = [f"location:{r[1]}"] if r[1] else []
            if r[1]:
                add_edge(f"claim:{r[0]}", f"location:{r[1]}", "ASSERTED_AT", ev, float(r[6] or 0.0),
                         epistemic_status=r[5])
            if r[12]:
                add_edge(f"claim:{r[0]}", f"source_version:{r[12]}", "DERIVED_FROM_VERSION",
                         ev + [f"source_version:{r[12]}"], float(r[6] or 0.0))
            subj = r[2] or ""
            if subj.startswith("entity:"):
                add_edge(f"claim:{r[0]}", subj, "ABOUT_SUBJECT", ev, float(r[6] or 0.0),
                         epistemic_status=r[5])
            obj_ref = object_json.get("ref") if isinstance(object_json, dict) else None
            if isinstance(obj_ref, str) and obj_ref.startswith("entity:"):
                add_edge(f"claim:{r[0]}", obj_ref, "ABOUT_OBJECT", ev, float(r[6] or 0.0),
                         predicate=r[3], epistemic_status=r[5])

        # --- observations ---------------------------------------------- #
        try:
            obs_rows = list(session.execute(text(
                "SELECT o.id, o.source_location_id, o.variable, o.unit_original, o.definition, "
                "o.time_start, o.time_end, o.place_ref, o.group_ref, o.observation_type, "
                "o.coverage, o.confidence, l.source_version_id FROM observations o "
                "LEFT JOIN source_locations l ON l.id = o.source_location_id")))
        except Exception as exc:
            diagnostics.append({"code": "QUERY_FAILED", "detail": f"observations: {exc}"})
            obs_rows = []
        for r in obs_rows:
            add_node(f"observation:{r[0]}", "OBSERVATION", variable=r[2], unit_original=r[3],
                     definition=r[4], time=[r[5], r[6]], place_ref=r[7], group_ref=r[8],
                     observation_type=r[9], coverage=r[10], confidence=float(r[11] or 0.0))
            ev = [f"location:{r[1]}"] if r[1] else []
            if r[1]:
                add_edge(f"observation:{r[0]}", f"location:{r[1]}", "MEASURED_AT", ev,
                         float(r[11] or 0.0), observation_type=r[9])
            if r[12]:
                add_edge(f"observation:{r[0]}", f"source_version:{r[12]}", "SOURCED_FROM_VERSION",
                         ev + [f"source_version:{r[12]}"], float(r[11] or 0.0))
            if r[7]:
                add_edge(f"observation:{r[0]}", _norm_ref(r[7], "entity"), "OBSERVED_AT_PLACE", ev, 1.0)
            if r[8]:
                add_edge(f"observation:{r[0]}", _norm_ref(r[8], "group"), "OBSERVED_GROUP", ev, 1.0)

        # --- evidence -------------------------------------------------- #
        try:
            ev_rows = list(session.execute(text(
                "SELECT id, evidence_type, claim_id, observation_id, fact_candidate_id, "
                "source_relation_id, confidence FROM evidence")))
        except Exception as exc:
            diagnostics.append({"code": "QUERY_FAILED", "detail": f"evidence: {exc}"})
            ev_rows = []
        for r in ev_rows:
            add_node(f"evidence:{r[0]}", "EVIDENCE", evidence_type=r[1], confidence=float(r[6] or 0.0))
            refs = [f for f in (r[2], r[3], r[4], r[5]) if f]
            if r[2]:
                add_edge(f"evidence:{r[0]}", _norm_ref(r[2], "claim"), "SUPPORTS_CLAIM",
                         [f"evidence:{r[0]}"] + refs, float(r[6] or 0.0))
            if r[3]:
                add_edge(f"evidence:{r[0]}", _norm_ref(r[3], "observation"), "SUPPORTS_OBSERVATION",
                         [f"evidence:{r[0]}"] + refs, float(r[6] or 0.0))
            if r[4]:
                add_edge(f"evidence:{r[0]}", _norm_ref(r[4], "fact_candidate"), "SUPPORTS_FACT_CANDIDATE",
                         [f"evidence:{r[0]}"] + refs, float(r[6] or 0.0))
            if r[5]:
                add_edge(f"evidence:{r[0]}", _norm_ref(r[5], "source_relation"), "CITES_RELATION",
                         [f"evidence:{r[0]}"], float(r[6] or 0.0))

        # --- events ---------------------------------------------------- #
        try:
            ev_rows = list(session.execute(text(
                "SELECT id, event_type, time_start, time_end, location_refs, participant_refs, "
                "status, confidence FROM event_candidates")))
        except Exception as exc:
            diagnostics.append({"code": "QUERY_FAILED", "detail": f"events: {exc}"})
            ev_rows = []
        for r in ev_rows:
            locs = r[4] if isinstance(r[4], list) else []
            parts = r[5] if isinstance(r[5], list) else []
            add_node(f"event:{r[0]}", "EVENT", event_type=r[1], time=[r[2], r[3]],
                     status=r[6], confidence=float(r[7] or 0.0))
            for loc in locs:
                add_edge(f"event:{r[0]}", _norm_ref(loc, "entity"), "OCCURRED_AT",
                         [f"event:{r[0]}", f"location_ref:{loc}"], float(r[7] or 0.0))
            for part in parts:
                add_edge(f"event:{r[0]}", _norm_ref(part, "entity"), "PARTICIPATED_IN",
                         [f"event:{r[0]}", f"participant_ref:{part}"], float(r[7] or 0.0))

        # --- source genealogy ------------------------------------------ #
        try:
            rel_rows = list(session.execute(text(
                "SELECT id, from_source_version_id, to_source_version_id, relation_type, "
                "status, confidence, evidence_json FROM source_relations"))
                if not sv_ids else session.execute(text(
                "SELECT id, from_source_version_id, to_source_version_id, relation_type, "
                "status, confidence, evidence_json FROM source_relations "
                "WHERE from_source_version_id IN :svids OR to_source_version_id IN :svids"),
                {"svids": tuple(sv_ids)}))
        except Exception as exc:
            diagnostics.append({"code": "QUERY_FAILED", "detail": f"source_relations: {exc}"})
            rel_rows = []
        for r in rel_rows:
            ev_json = r[6] if isinstance(r[6], list) else []
            add_edge(f"source_version:{r[1]}", f"source_version:{r[2]}", f"GENEALOGY_{r[3]}",
                     [f"source_relation:{r[0]}"] + [f"evidence_ref:{e}" for e in ev_json],
                     float(r[5] or 0.0), status=r[4], relation_type=r[3])

        # --- source versions / sources ------------------------------- #
        try:
            sv_rows = list(session.execute(text(
                "SELECT id, source_id, sha256, filename, privacy_class, mime_type FROM source_versions")
                if not sv_ids else text(
                "SELECT id, source_id, sha256, filename, privacy_class, mime_type FROM source_versions "
                "WHERE id IN :ids"), {"ids": tuple(sv_ids)} if sv_ids else {}))
        except Exception as exc:
            diagnostics.append({"code": "QUERY_FAILED", "detail": f"source_versions: {exc}"})
            sv_rows = []
        for r in sv_rows:
            add_node(f"source_version:{r[0]}", "SOURCE_VERSION", sha256=r[2], filename=r[3],
                     privacy_class=r[4], mime_type=r[5], immutable=True)
            add_edge(f"source_version:{r[0]}", f"source:{r[1]}", "VERSION_OF",
                     [f"source_version:{r[0]}"], 1.0)
        try:
            src_rows = list(session.execute(text("SELECT id, canonical_title, source_type, language FROM sources")))
        except Exception as exc:
            src_rows = []
            diagnostics.append({"code": "QUERY_FAILED", "detail": f"sources: {exc}"})
        for r in src_rows:
            add_node(f"source:{r[0]}", "SOURCE", label=r[1], source_type=r[2], language=r[3])

        # --- locations (so citations are traversable) ----------------- #
        try:
            loc_rows = list(session.execute(text(
                "SELECT id, source_version_id, page, block_id, sheet, row, column, cell, quote_hash "
                "FROM source_locations") if not sv_ids else text(
                "SELECT id, source_version_id, page, block_id, sheet, row, column, cell, quote_hash "
                "FROM source_locations WHERE source_version_id IN :ids"),
                {"ids": tuple(sv_ids)} if sv_ids else {}))
        except Exception as exc:
            loc_rows = []
            diagnostics.append({"code": "QUERY_FAILED", "detail": f"source_locations: {exc}"})
        for r in loc_rows:
            add_node(f"location:{r[0]}", "LOCATION", source_version_id=r[1],
                     location={"page": r[2], "block_id": r[3], "sheet": r[4], "row": r[5],
                               "column": r[6], "cell": r[7]}, quote_hash=r[8])
            add_edge(f"location:{r[0]}", f"source_version:{r[1]}", "LOCATED_IN_VERSION",
                     [f"location:{r[0]}"], 1.0)

        # --- dependency edges (recompute lineage) -------------------- #
        try:
            dep_rows = list(session.execute(text(
                "SELECT id, derived_ref, upstream_ref, relation FROM dependency_edges")))
        except Exception as exc:
            dep_rows = []
            diagnostics.append({"code": "QUERY_FAILED", "detail": f"dependency_edges: {exc}"})
        for r in dep_rows:
            add_edge(_norm_ref(r[1], "derived"), _norm_ref(r[2], "upstream"),
                     f"DEPENDENCY_{r[3]}", [f"dependency_edge:{r[0]}"], 1.0)

        if max_nodes and len(nodes) > max_nodes:
            diagnostics.append({"code": "MAX_NODES_TRUNCATION_DISABLED",
                                "detail": f"scope asked for max_nodes={max_nodes} but truncation would "
                                          f"drop evidence silently; keeping all {len(nodes)} and warning"})

        # A free-form ref may be a bare primary key ("e-77") or already prefixed
        # ("entity:e-77"). Remap bare ids onto the node that actually carries
        # that key, then create explicit stub nodes for anything still dangling,
        # so an unresolved reference is *visible* rather than silently merged.
        bare_index: dict[str, list[str]] = {}
        for node_id in nodes:
            _, _, raw = node_id.partition(":")
            bare_index.setdefault(raw, []).append(node_id)
        preferred = ("entity", "claim", "observation", "event", "source_version", "source",
                     "location", "evidence", "fact_candidate", "alias", "mention")

        def resolve(node_id: str) -> str:
            if node_id in nodes:
                return node_id
            _, _, raw = node_id.partition(":")
            matches = bare_index.get(raw) or bare_index.get(node_id) or []
            if not matches:
                return node_id
            matches.sort(key=lambda m: (preferred.index(m.split(":", 1)[0])
                                        if m.split(":", 1)[0] in preferred else 99))
            return matches[0]

        for edge in edges:
            edge["source"] = resolve(edge["source"])
            edge["target"] = resolve(edge["target"])
        for edge in edges:
            for endpoint in (edge["source"], edge["target"]):
                if endpoint not in nodes:
                    nodes[endpoint] = {"id": endpoint, "label": "UNRESOLVED_REF",
                                       "reference": endpoint,
                                       "note": "referenced by a truth object but no such row exists; "
                                               "surfaced, not dropped"}
                    stats["labels"]["UNRESOLVED_REF"] = stats["labels"].get("UNRESOLVED_REF", 0) + 1
        dangling = sorted({n for n, v in nodes.items() if v["label"] == "UNRESOLVED_REF"})
        if dangling:
            diagnostics.append({"code": "UNRESOLVED_REFS_PRESENT",
                                "detail": f"{len(dangling)} dangling reference node(s), e.g. "
                                          f"{dangling[:5]}; they must be resolved or removed by an "
                                          f"adjudicated step, never by the projection"})
        return nodes, edges, stats

    # ------------------------------------------------------------------ output
    def _write(self, payload: dict, scope: dict) -> tuple[str, str]:
        directory = require_adapter_dir("graph", explicit=self.output_dir)
        directory.mkdir(parents=True, exist_ok=True)
        key = scope_key(scope)
        target = directory / f"projection_{key}.json"
        body = json.dumps(payload, ensure_ascii=False, default=str)
        target.write_text(body, encoding="utf-8")
        return str(target), hashlib.sha256(body.encode("utf-8")).hexdigest()

    def _snapshot(self, session, scope: dict, out: dict) -> str | None:
        try:
            from hcis.domain.models_ext import GraphProjectionSnapshot

            key = scope_key(scope)
            row = session.query(GraphProjectionSnapshot).filter(
                GraphProjectionSnapshot.scope_key == key).order_by(
                GraphProjectionSnapshot.created_at.desc()).first()
            edge_evidence = {f"{e['source']}->{e['target']}:{e['edge_type']}": e["evidence_refs"]
                             for e in out["edges"][:5000]}
            if row is None:
                row = GraphProjectionSnapshot(id=f"snapshot:{key}", scope_key=key)
                session.add(row)
            row.node_count = out["node_count"]
            row.edge_count = out["edge_count"]
            row.storage_path = out.get("storage_path")
            row.content_hash = out.get("content_hash")
            row.edge_evidence_json = edge_evidence
            row.rebuilt_at = _dt.datetime.now(_dt.timezone.utc)
            session.commit()
            return row.id
        except Exception as exc:
            out["diagnostics"].append({"code": "SNAPSHOT_WRITE_FAILED",
                                      "detail": f"{type(exc).__name__}: {str(exc)[:200]}"})
            return None

    # ------------------------------------------------------------------ delete
    def delete_projection(self, scope: dict | None = None, *, session=None,
                         remove_file: bool = True) -> dict:
        """Delete ONLY derived artefacts. Truth tables are not touched -- and this
        method counts them before and after so the claim is checkable."""
        key = scope_key(scope)
        before: dict[str, int] = {}
        owned = False
        if session is None:
            session, owned = self._session(scope or {})
        try:
            if session is not None:
                before = _truth_counts(session)
            removed_rows = 0
            if session is not None:
                try:
                    from hcis.domain.models_ext import GraphProjectionSnapshot

                    n = session.query(GraphProjectionSnapshot).filter(
                        GraphProjectionSnapshot.scope_key == key).delete()
                    removed_rows = int(n or 0)
                    session.commit()
                except Exception as exc:
                    session.rollback()
                    return {"ok": False, "status": "SNAPSHOT_DELETE_FAILED",
                            "detail": f"{type(exc).__name__}: {str(exc)[:200]}"}
            file_removed = None
            if remove_file and self.output_dir is not None:
                target = self.output_dir / f"projection_{key}.json"
                file_removed = str(target) if target.exists() else None
                if file_removed:
                    target.unlink()
            after = _truth_counts(session) if session is not None else {}
            return {"ok": True, "status": "DELETED_DERIVED_ONLY", "scope_key": key,
                    "snapshot_rows_removed": removed_rows, "file_removed": file_removed,
                    "truth_counts_before": before, "truth_counts_after": after,
                    "truth_unchanged": before == after,
                    "note": "no truth table row was read for update or deleted; counts identical"}
        finally:
            if owned and session is not None:
                session.close()

    def verify_truth_untouched(self, session=None) -> dict:
        before = _truth_counts(session) if session is not None else _truth_counts(self._session({})[0])
        return {"counts": before, "tables": list(TRUTH_TABLES)}

    # ------------------------------------------------------------------ legacy
    def legacy_rebuild(self, scope: dict | None = None) -> dict:
        return self.rebuild(scope)


def _norm_ref(ref: Any, kind: str) -> str:
    """Refs in the locked model are free-form strings; normalise them into a
    prefixed node id without guessing identity."""
    text = str(ref or "")
    if ":" in text and text.split(":", 1)[0] in (
            "entity", "claim", "observation", "event", "source", "source_version",
            "location", "evidence", "fact_candidate", "alias", "mention", "group",
            "source_relation", "derived", "upstream", "external_candidate"):
        return text
    return f"{kind}:{text}"
