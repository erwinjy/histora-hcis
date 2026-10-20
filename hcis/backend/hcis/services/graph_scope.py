"""按研究问题把图投影裁成子图（Phase E §2 / GAP-E2）。

规则：种子只能来自该问题下假说**记录在案**的证据引用；扩展只能沿投影里
**已存在的边**走。解析不到的 ref 计入 unresolved_refs，绝不静默丢弃，
也绝不在无命中时回落到全图 —— 那会让"作用域过滤"看起来生效而实际没有。
"""
from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.domain.models import Claim, Evidence, FactCandidate, Hypothesis, Observation, ResearchQuestion

_RESOLVERS = (Claim, Observation, FactCandidate, Evidence)


def resolve_ref(db: Session, ref: str) -> str | None:
    ref = str(ref)
    for model in _RESOLVERS:
        if db.get(model, ref) is not None:
            return ref
    return None


def _buckets(hypothesis: Hypothesis) -> dict[str, list]:
    payload = hypothesis.evidence_json or {}
    return {name: list(payload.get(name) or []) for name in
            ("supporting", "contradicting", "missing", "alternative_hypotheses")}


def question_seeds(db: Session, research_question_id: str) -> dict[str, Any]:
    """研究问题 → 假说 → 证据引用 → 种子节点集合。

    `alternative_hypotheses` 里存的是**另一个假说的行 id**，它既不是 Claim/Observation
    也不是 Evidence。先前这里把它算成"解析不到"，等于用自己的量具造了个假信号：真实
    工作区上两个竞争假说 id 明明在 hypotheses 表里。现在按名解析并跟进它们的证据引用，
    同时单独列出，UI 才能说清"这是竞争解释的证据"而不是本假说的支持证据。
    真正哪个表都不存在的 ref 才进 unresolved_refs。
    """
    if db.get(ResearchQuestion, research_question_id) is None:
        raise KeyError(research_question_id)
    hypotheses = db.scalars(select(Hypothesis).where(
        Hypothesis.research_question_id == research_question_id)).all()
    resolved: list[str] = []
    unresolved: list[str] = []
    alternatives: list[str] = []
    seen_hypotheses: set[str] = set()
    queue = list(hypotheses)
    while queue:
        hypothesis = queue.pop(0)
        if hypothesis.id in seen_hypotheses:
            continue
        seen_hypotheses.add(hypothesis.id)
        # 假说自身始终计入，便于"有假说但证据未解析"时仍可诊断
        if hypothesis.id not in resolved:
            resolved.append(hypothesis.id)
        for bucket, refs in _buckets(hypothesis).items():
            for ref in refs:
                text = str(ref)
                if bucket == "alternative_hypotheses":
                    other = db.get(Hypothesis, text)
                    if other is not None:
                        if text not in alternatives:
                            alternatives.append(text)
                        queue.append(other)
                        continue
                target = resolve_ref(db, text)
                if target is None:
                    unresolved.append(text)
                elif target not in resolved:
                    resolved.append(target)
    return {"hypothesis_count": len(hypotheses), "seeds": resolved,
            "unresolved_refs": unresolved, "alternative_hypothesis_refs": alternatives,
            "hypotheses_in_scope": len(seen_hypotheses)}


def _alias_index(nodes: list[dict]) -> dict[str, str]:
    """投影里节点 id 有两种口径：关系型回退用裸行 id，NetworkX 用 "kind:行id"。
    种子来自表里的真实行 id，所以必须两种都能命中。"""
    idx: dict[str, str] = {}
    for n in nodes:
        nid = n.get("id") or n.get("node_id")
        if not nid:
            continue
        idx.setdefault(nid, nid)
        if ":" in nid:
            idx.setdefault(nid.split(":", 1)[1], nid)
    return idx


def subgraph(nodes: list[dict], edges: list[dict], seeds: list[str], *, hops: int = 1) -> dict[str, Any]:
    """在投影结果上做闭包扩展；只用已有边，不新建语义。"""
    by_id = {n.get("id") or n.get("node_id"): n for n in nodes if (n.get("id") or n.get("node_id"))}
    aliases = _alias_index(nodes)
    mapped = sorted({aliases[s] for s in seeds if s in aliases})
    keep = set(mapped)
    frontier = set(mapped)
    for _ in range(max(0, min(int(hops or 1), 2))):
        nxt: set[str] = set()
        for e in edges:
            a, b = e.get("source"), e.get("target")
            if a in frontier and b not in keep:
                nxt.add(b)
            elif b in frontier and a not in keep:
                nxt.add(a)
        keep |= nxt
        frontier = nxt
        if not nxt:
            break
    kept_nodes = [n for n in nodes if (n.get("id") or n.get("node_id")) in keep]
    kept_edges = [e for e in edges if e.get("source") in keep and e.get("target") in keep]
    return {"nodes": kept_nodes, "edges": kept_edges,
            "seed_count": len(seeds), "seeds_in_projection": len(mapped),
            "node_count": len(kept_nodes), "edge_count": len(kept_edges)}
