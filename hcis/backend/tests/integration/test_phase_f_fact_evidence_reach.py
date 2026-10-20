"""F7 不变量第 3 条：事实页不能是证据死端。

实测起点（真实工作区）：`Evidence.fact_candidate_id` 在 2742 条证据里**一条都没被写过**
（0/2742，全库实测），于是 `/api/fact_candidates/{id}` 对每条事实都返回
`supporting_evidence=[] / claims=[]`，而同一份响应里 `raw_source_count=433`。
读者看到的是"这条事实有 433 份原始记载，但一条证据都点不开"。

修法不造新链接：事实行自己存着成员 `object_json.source_location_ids`，
按那批**产品已经写下的位置**把主张与其证据读回来，并把推导方式公开在 `evidence_aggregation`。

本文件双向锁：
  * 有存储位置 ⇒ 列出可解析的真实证据，并公开聚合路径与"直接链接为 0"的事实
  * 没有存储位置 ⇒ 必须继续为空，且**不发**聚合声明（防"为了好看去猜"）
  * 列出的每个 evidence_id 必须真能 GET；拼装出来的假 id 必须仍然 404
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

from hcis.api.deps import get_session  # noqa: E402
from hcis.api.routes.knowledge import router as knowledge_router  # noqa: E402
from hcis.domain.models import (Claim, Evidence, FactCandidate, Source,  # noqa: E402
                                SourceLocation, SourceVersion)


@pytest.fixture
def client(session):
    app = FastAPI()
    app.include_router(knowledge_router)
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as test_client:
        yield test_client


def _seed(session, *, with_locations: bool) -> str:
    """事实 + 两个位置上的主张 + 每条主张一条证据（证据只挂主张，从不挂事实）。"""
    locs = [("loc-f1", 1, "賊攻襄陽，不克。"), ("loc-f2", 2, "賊圍開封，旬日。")]
    if not with_locations:
        locs = locs[:1]                      # 只留一个位置；下面决定要不要写进事实
    session.add(Source(id="src-f", canonical_title="續資治通鑑長編", source_type="TEXT",
                       language="lzh"))
    session.add(SourceVersion(id="ver-f", source_id="src-f", sha256="d" * 64,
                              filename="f.txt", immutable_path="/vault/f.txt"))
    stored: list[str] = []
    for i, (loc, page, quote) in enumerate(locs):
        session.add(SourceLocation(id=loc, source_version_id="ver-f", page=page,
                                   block_id=f"b{i}", char_start=0, char_end=12,
                                   locator_json={"granularity": "PAGE"}))
        session.add(Claim(id=f"claim-f{i}", source_location_id=loc, subject_ref="賊",
                          predicate="攻襄陽", epistemic_status="ASSERTED", confidence=0.8,
                          object_json={"quote": quote}))
        session.add(Evidence(id=f"ev-f{i}", evidence_type="SUPPORTS", claim_id=f"claim-f{i}",
                             confidence=0.7))
        stored.append(loc)
    session.add(FactCandidate(id="fact-f", subject_ref="賊", predicate="攻襄陽",
                              object_json={"value": {"original_value": "不克"},
                                           "raw_claim_count": len(stored),
                                           "independent_cluster_count": 1,
                                           # 这是唯一被"故意留空"的一侧：事实没有声明成员位置
                                           "source_location_ids": stored if with_locations else []},
                              status="POSSIBLE", confidence=0.7, method_version="facts-rc0-1"))
    session.commit()
    return "fact-f"


def test_fact_with_stored_locations_reaches_evidence(session, client):
    fid = _seed(session, with_locations=True)
    body = client.get(f"/api/fact_candidates/{fid}").json()
    refs = body["supporting_evidence"]
    assert refs, "事实自己声明了成员位置，却仍列不出证据 ⇒ 死端未修"
    ids = [r.get("evidence_id") for r in refs]
    assert all(ids), f"列出的引用没有真实 evidence_id：{ids}"
    for eid in ids:
        assert client.get(f"/api/evidence/{eid}").status_code == 200, eid
    agg = body.get("evidence_aggregation")
    assert agg and agg["mode"] == "via_fact_stored_source_location_ids", agg
    assert agg["direct_fact_evidence_rows"] == 0, "必须承认直接链接并不存在"
    assert agg["locations_declared_by_fact"] == 2
    assert agg["member_claims_found"] == 2 and agg["evidence_rows_found"] == 2


def test_fact_without_stored_locations_stays_empty(session, client):
    """没有可依据的存储位置 ⇒ 必须继续为空，绝不猜，也不发聚合声明。"""
    fid = _seed(session, with_locations=False)
    body = client.get(f"/api/fact_candidates/{fid}").json()
    # 直接链接为 0、事实也没声明成员位置 ⇒ 两侧都无路可走，只能空着。
    assert body["supporting_evidence"] == []
    assert body.get("evidence_aggregation") is None, "没依据时不许发聚合声明"


def test_real_ids_resolve_and_fabricated_ones_still_404(session, client):
    fid = _seed(session, with_locations=True)
    body = client.get(f"/api/fact_candidates/{fid}").json()
    real = body["supporting_evidence"][0]["evidence_id"]
    assert client.get(f"/api/evidence/{real}").status_code == 200
    assert client.get("/api/evidence/ev:" + "0" * 12).status_code == 404
