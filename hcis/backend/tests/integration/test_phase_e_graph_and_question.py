"""Phase E §1–§2 修复的回归测试。

覆盖两个真实缺陷：
  GAP-E1  GET /api/research/questions/{id} 在存在 CoverageCell 时 500
  GAP-E2  GET /api/graph?scope= 只做快照选择、不做过滤 ⇒ 球无法按研究问题取子图
以及 Owner 批准的方案 B：hypothesis_type 不再"收了就丢"，改为显式 422。

每个"必须为真"的断言都配一条反向断言（两侧差分），否则计数恒 0、
过滤恒全量这类实现也能把测试跑绿。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[2]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from hcis.api.deps import get_session  # noqa: E422
from hcis.api.routes.research import router as research_router  # noqa: E402
from hcis.api.routes.search import router as search_router  # noqa: E402
from hcis.domain.models import (Claim, CoverageCell, Evidence, FactCandidate, Hypothesis,
                                ResearchQuestion, Source, SourceLocation, SourceVersion)


@pytest.fixture
def client(session):
    app = FastAPI()
    app.include_router(research_router)
    app.include_router(search_router)
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as test_client:
        yield test_client


def _seed(session, *, cells: int = 3, with_hypothesis: bool = True) -> dict:
    session.add(Source(id="src-1", canonical_title="崇禎長編", source_type="TEXT", language="lzh"))
    session.add(SourceVersion(id="ver-1", source_id="src-1", sha256="a" * 64, filename="c.pdf",
                              immutable_path="/vault/c.pdf"))
    for n in (1, 2):
        session.add(SourceLocation(id=f"loc-{n}", source_version_id="ver-1", page=n, block_id=f"b{n}",
                                   char_start=0, char_end=20, locator_json={"granularity": "PAGE"}))
    session.add(Claim(id="claim-1", source_location_id="loc-1", subject_ref="陝西",
                      predicate="大旱", epistemic_status="ASSERTED", confidence=0.9))
    session.add(Claim(id="claim-2", source_location_id="loc-2", subject_ref="京師",
                      predicate="戒嚴", epistemic_status="REPORTED", confidence=0.8))
    session.add(FactCandidate(id="fact-1", subject_ref="陝西", predicate="大旱",
                              status="DISPUTED", confidence=0.4))
    session.add(Evidence(id="ev-1", evidence_type="SUPPORTS", claim_id="claim-1", confidence=0.9))
    session.add(Evidence(id="ev-2", evidence_type="CONTRADICTS", fact_candidate_id="fact-1",
                         confidence=0.5))
    levels = ["VERY_LOW", "LOW", "HIGH"]
    for n in range(cells):
        session.add(CoverageCell(id=f"cell-{n}", dimensions_json={"scope_key": "TEST", "dimension": "claim",
                                                                  "bucket": "1628|陝西"},
                                 source_count_raw=2, source_count_independent=1, claim_count=1,
                                 observation_count=0, coverage_level=levels[n % len(levels)]))
    session.add(ResearchQuestion(id="rq-1", question="为什么 1630 年代起义扩大？", status="OPEN",
                                 scope_json={"time": [1628, 1644], "place": "陝西", "entities": []}))
    session.add(ResearchQuestion(id="rq-empty", question="无假说的问题", status="OPEN",
                                 scope_json={"time": None, "place": None, "entities": []}))
    if with_hypothesis:
        session.add(Hypothesis(id="hyp-1", research_question_id="rq-1", statement="气候冲击",
                               status="OPEN",
                               evidence_json={"supporting": ["claim-1", "ev-2", "ghost-ref-不可解析"],
                                              "contradicting": [], "missing": [],
                                              "alternative_hypotheses": []},
                               falsification_conditions=["若粮价序列无异动则不成立"]))
    session.commit()
    return {"levels": levels, "cells": cells}


# --------------------------------------------------------------- GAP-E1 修复


def test_question_detail_returns_200_when_coverage_cells_exist(client, session):
    """回归：修复前这里必 500（对字符串集合取 .coverage_level）。"""
    _seed(session, cells=3)
    res = client.get("/api/research/questions/rq-1")
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["coverage_summary"] == {"VERY_LOW": 1, "LOW": 1, "HIGH": 1}
    assert body["open_gaps"] == 0
    assert [h["id"] for h in body["hypotheses"]] == ["hyp-1"]


def test_coverage_summary_counts_change_when_data_changes(client, session):
    """两侧差分：只测"非空"等于没测，必须证明它在数。"""
    _seed(session, cells=3)
    before = client.get("/api/research/questions/rq-1").json()["coverage_summary"]
    session.add(CoverageCell(id="cell-extra", dimensions_json={"scope_key": "TEST"},
                             coverage_level="VERY_LOW"))
    session.commit()
    after = client.get("/api/research/questions/rq-1").json()["coverage_summary"]
    assert before["VERY_LOW"] == 1 and after["VERY_LOW"] == 2
    assert after["LOW"] == before["LOW"]


def test_coverage_summary_is_empty_dict_when_no_cells(client, session):
    _seed(session, cells=0)
    body = client.get("/api/research/questions/rq-1").json()
    assert body["coverage_summary"] == {}
    assert body["question"].startswith("为什么")


def test_unknown_question_is_404_not_500(client, session):
    _seed(session, cells=2)
    res = client.get("/api/research/questions/nope")
    assert res.status_code == 404
    assert res.json()["detail"]["code"] == "QUESTION_NOT_FOUND"


# -------------------------------------------------- 方案 B：hypothesis_type


def test_hypothesis_type_is_rejected_instead_of_silently_dropped(client, session):
    _seed(session, cells=1, with_hypothesis=False)
    bad = client.post("/api/research/hypotheses", json={
        "research_question_id": "rq-1", "statement": "财政危机", "hypothesis_type": "CAUSAL"})
    assert bad.status_code == 422
    assert bad.json()["detail"]["code"] == "HYPOTHESIS_TYPE_NOT_SUPPORTED"

    good = client.post("/api/research/hypotheses", json={
        "research_question_id": "rq-1", "statement": "财政危机"})
    assert good.status_code == 200, good.text
    assert "hypothesis_type" not in good.json()
    listed = client.get("/api/research/questions/rq-1").json()["hypotheses"]
    assert all("hypothesis_type" not in h for h in listed)


# --------------------------------------------------------------- GAP-E2 修复


def _graph_counts(client, **params):
    res = client.get("/api/graph", params=params)
    assert res.status_code == 200, res.text
    return res.json()


def _has(ids, raw: str) -> bool:
    """NetworkX 投影把节点 id 写成 "kind:行id"，关系型回退用裸行id ⇒ 两种都要认。"""
    return any(i == raw or i.endswith(f":{raw}") for i in ids)


def test_unscoped_graph_is_a_control_for_scoped_graph(client, session):
    _seed(session)
    unscoped = _graph_counts(client)
    scoped = _graph_counts(client, research_question_id="rq-1")
    assert unscoped["node_count"] > scoped["node_count"] > 0, "过滤必须真的减少节点，否则 scope 仍是空转"
    assert scoped["scope_applied"] is True
    assert scoped["matched"] == scoped["node_count"]
    ids = {n["node_id"] for n in scoped["nodes"]}
    assert _has(ids, "claim-1") and _has(ids, "ev-2")
    assert not _has(ids, "claim-2"), "与假说无关的主张不得留在子图里"


def test_scope_result_counts_are_reported_not_swallowed(client, session):
    _seed(session)
    scoped = _graph_counts(client, research_question_id="rq-1")
    assert scoped["hypothesis_count"] == 1
    assert scoped["seed_count"] >= 1
    assert scoped["seeds_in_projection"] >= 1
    assert scoped["seeds_in_projection"] <= scoped["seed_count"]
    assert "ghost-ref-不可解析" in scoped["unresolved_refs"], "解析失败必须显式报告，不得静默丢弃"


def test_hypothesis_free_question_yields_empty_not_everything(client, session):
    """这是 GAP-E2 的核心：无命中时返回空，绝不回落到全图。"""
    _seed(session)
    unscoped = _graph_counts(client)
    scoped = _graph_counts(client, research_question_id="rq-empty")
    assert scoped["nodes"] == [] and scoped["edges"] == []
    assert scoped["matched"] == 0
    assert scoped["reason"] == "NO_HYPOTHESES_FOR_QUESTION"
    assert scoped["node_count"] != unscoped["node_count"]


def test_graph_scope_unknown_question_is_404(client, session):
    _seed(session)
    res = client.get("/api/graph", params={"research_question_id": "nope"})
    assert res.status_code == 404
    assert res.json()["detail"]["code"] == "QUESTION_NOT_FOUND"


def test_scoped_edges_only_connect_kept_nodes(client, session):
    _seed(session)
    scoped = _graph_counts(client, research_question_id="rq-1")
    ids = {n["node_id"] for n in scoped["nodes"]}
    assert all(e["source"] in ids and e["target"] in ids for e in scoped["edges"]), \
        "子图不得留下悬空边"


def test_graph_nodes_expose_kind_and_attributes(client, session):
    """G-G1 的实测面：NetworkX 投影原本不给 kind，UI 无法决定形状/颜色。"""
    _seed(session)
    g = _graph_counts(client)
    assert g["nodes"], g
    assert all(n["kind"] and n["kind"] != "UNKNOWN" for n in g["nodes"]),         [(n["node_id"], n["kind"]) for n in g["nodes"] if n["kind"] == "UNKNOWN"]
    claim = [n for n in g["nodes"] if str(n["node_id"]).endswith("claim-1")]
    assert claim and claim[0]["kind"] == "CLAIM"
    assert claim[0]["attributes"].get("predicate") == "大旱"
    assert claim[0]["attributes"].get("epistemic_status") == "ASSERTED"


def test_graph_kind_is_not_invented_for_bare_ids(client, session):
    """关系型回退用裸行 id：没有前缀时 kind 必须来自节点自身，不能由前缀猜。"""
    from hcis.api.routes.search import _graph_node

    assert _graph_node({"id": "abc", "kind": "CLAIM"})["kind"] == "CLAIM"
    assert _graph_node({"id": "abc"})["kind"] == "UNKNOWN"
    assert _graph_node({"id": "evidence:x1"})["kind"] == "EVIDENCE"
    assert _graph_node({"id": "evidence:x1"})["ref_id"] == "x1"
    assert _graph_node({"id": "x1", "kind": "CLAIM"})["ref_id"] == "x1"


def test_every_graph_node_carries_the_id_the_knowledge_routes_accept(client, session):
    """球上点开的每个节点都要能被知识路由取回。

    投影用 "<类>:<行id>" 命名节点，而 /api/fact_candidates/{id} 只认裸行 id；链式测量
    先前就是拿着 "fact_candidate:<uuid>" 去请求，拿到 404。两种口径必须在同一个响应里
    一起给出，UI 才不必自己猜前缀怎么剥。
    """
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from hcis.api.deps import get_session as get_session_dep
    from hcis.api.routes.knowledge import router as knowledge_router

    _seed(session)
    app = FastAPI()
    app.include_router(knowledge_router)
    app.dependency_overrides[get_session_dep] = lambda: session
    paths = {"FACT_CANDIDATE": "fact_candidates", "CLAIM": "claims", "EVIDENCE": "evidence"}
    with TestClient(app) as knowledge_client:
        checked = 0
        for node in _graph_counts(client)["nodes"]:
            prefix = paths.get(node["kind"])
            if prefix is None:
                continue
            bare = node["ref_id"]
            res = knowledge_client.get(f"/api/{prefix}/{bare}")
            assert res.status_code == 200, (node["node_id"], bare, res.status_code, res.text[:200])
            checked += 1
        assert checked >= 3, f"节点太少，证明不了这条路由：{checked}"
        # 反向差分：带前缀的 id 必须取不到，否则上面那批 200 可能只是碰巧
        assert knowledge_client.get("/api/fact_candidates/fact_candidate:fact-1").status_code == 404


def test_alternative_hypothesis_is_followed_not_reported_as_unresolvable(client, session):
    """竞争假说的 id 真实存在，只是不在 claim/observation/fact/evidence 四张表里。

    把它算成"解析不到"是量具自己造的假信号（真实工作区上两个竞争假说 id 明明在
    hypotheses 表里）。修好后它不进 unresolved_refs，而是单独列出并跟进它自己的证据，
    UI 才分得清"竞争解释的证据"和"本假说的支持证据"。
    """
    _seed(session)
    # hyp-2 belongs to another question, so RQ-1 can only reach it through the recorded
    # alternative link — that is what makes the expansion observable
    session.add(Hypothesis(id="hyp-2", research_question_id="rq-empty", statement="财政与驿站裁撤",
                           status="OPEN",
                           evidence_json={"supporting": ["claim-2"], "contradicting": [],
                                          "missing": [], "alternative_hypotheses": ["hyp-1"]},
                           falsification_conditions=[]))
    first = session.get(Hypothesis, "hyp-1")
    first.evidence_json = {**(first.evidence_json or {}), "alternative_hypotheses": ["hyp-2"]}
    session.commit()

    scoped = _graph_counts(client, research_question_id="rq-1")
    assert scoped["hypothesis_count"] == 1
    assert scoped["hypotheses_in_scope"] == 2, "竞争假说要跟进，否则它的证据永远进不了子图"
    assert set(scoped["alternative_hypothesis_refs"]) == {"hyp-1", "hyp-2"}, \
        scoped["alternative_hypothesis_refs"]  # 两条假说互相记为竞争解释，双向都要认出来
    assert not set(scoped["alternative_hypothesis_refs"]) & set(scoped["unresolved_refs"]), \
        "竞争假说的行 id 不是解析失败"
    assert "hyp-2" not in scoped["unresolved_refs"], "存在的行不得被报成解析失败"
    assert "ghost-ref-不可解析" in scoped["unresolved_refs"], "真正不存在的 ref 仍要显式报告"
    ids = {n["node_id"] for n in scoped["nodes"]}
    assert _has(ids, "claim-2"), "竞争假说记录的证据必须进入同一子图"
