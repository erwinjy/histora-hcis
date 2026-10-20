"""Phase E §8 的两个真实断点：FactCandidate 查不到自己的证据，Evidence 没有读路径。

第一条是产品缺陷，不是数据状态问题：`ensure_row` 只在主键缺失时插入，而 Evidence 的
主键由 (claim, stance) 决定。EVIDENCE 阶段先跑过一次（`stage_evidence` 不传
fact_candidate_id），FACT 阶段再跑时就撞上同一条 id，插入被跳过，fact 链接永远补不上。
在真实工作区上量到：2,742 条 Evidence 全部只挂 claim、0 条挂 fact，1,128 个
FactCandidate 一个都列不出自己建立在什么上面。

第二条是读侧缺口：Evidence 行只能通过 fact_detail / claim_detail 顺带出现，没有任何
`GET /api/evidence/{id}`。按业主批准补一个 Level B 只读端点。
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

BACKEND = Path(__file__).resolve().parents[2]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from hcis.api.deps import get_session  # noqa: E402
from hcis.api.routes.knowledge import router as knowledge_router  # noqa: E402
from hcis.domain.models import Claim, Evidence, FactCandidate, Source, SourceLocation, SourceVersion  # noqa: E402
from hcis.services.epistemics import EpistemicService  # noqa: E402


@pytest.fixture
def client(session):
    app = FastAPI()
    app.include_router(knowledge_router)
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as test_client:
        yield test_client


def _two_sources_one_topic(session) -> dict:
    """Two claims on one topic with materially different values, each at its own locus."""
    session.add(Source(id="src-x", canonical_title="資治通鑑", source_type="TEXT", language="lzh"))
    session.add(Source(id="src-y", canonical_title="續資治通鑑長編", source_type="TEXT", language="lzh"))
    session.add(SourceVersion(id="ver-x", source_id="src-x", sha256="b" * 64, filename="x.txt",
                              immutable_path="/vault/x.txt"))
    session.add(SourceVersion(id="ver-y", source_id="src-y", sha256="c" * 64, filename="y.txt",
                              immutable_path="/vault/y.txt"))
    session.add(SourceLocation(id="loc-x", source_version_id="ver-x", page=1, block_id="b1",
                               char_start=0, char_end=12, locator_json={"granularity": "PAGE"}))
    session.add(SourceLocation(id="loc-y", source_version_id="ver-y", page=2, block_id="b3",
                               char_start=40, char_end=88, locator_json={"granularity": "PAGE"}))
    # identical wording => identical value_signature => one group, one fact, both SUPPORTS
    session.add(Claim(id="claim-x", source_location_id="loc-x", subject_ref="賊",
                      predicate="攻襄陽", epistemic_status="ASSERTED", confidence=0.9,
                      object_json={"quote": "賊攻襄陽，不克。"}))
    session.add(Claim(id="claim-y", source_location_id="loc-y", subject_ref="賊",
                      predicate="攻襄陽", epistemic_status="REPORTED", confidence=0.7,
                      object_json={"quote": "賊攻襄陽，不克。"}))
    session.commit()
    return {"locations": ["loc-x", "loc-y"], "claims": ["claim-x", "claim-y"]}


def _run_evidence_stage(session, claim_ids: list[str]) -> None:
    """What workers/pipeline.py:stage_evidence does: link each claim, name no fact."""
    service = EpistemicService(session)
    for claim_id in claim_ids:
        service.link_claim_evidence(claim_id, confidence=0.6)


def _facts(session) -> list[FactCandidate]:
    return list(session.scalars(select(FactCandidate)).all())


# ------------------------------------------------------- 断点一：事实回查不到证据
def test_evidence_stage_first_still_leaves_the_fact_traceable_to_evidence(session):
    """The regression: this produced 0 fact-naming evidence rows before the repair."""
    seeded = _two_sources_one_topic(session)
    _run_evidence_stage(session, seeded["claims"])
    assert all(row.fact_candidate_id is None
               for row in session.scalars(select(Evidence)).all()), "no fact exists yet"

    EpistemicService(session).reconstruct_facts()

    rows = list(session.scalars(select(Evidence)).all())
    facts = _facts(session)
    assert facts, "the two claims share a topic, so a candidate must be reconstructed"
    assert all(row.fact_candidate_id is not None for row in rows), \
        f"re-running FACT must attach the fact to every claim evidence row: {[(r.id, r.fact_candidate_id) for r in rows]}"
    assert {row.fact_candidate_id for row in rows} == {facts[0].id}


def test_fact_stage_first_keeps_its_link_when_the_evidence_stage_runs_after(session):
    """The repair fills an empty column; it must never clear or rewrite a real one."""
    seeded = _two_sources_one_topic(session)
    EpistemicService(session).reconstruct_facts()
    before = {row.id: row.fact_candidate_id for row in session.scalars(select(Evidence)).all()}
    assert before and all(fact_id for fact_id in before.values())

    _run_evidence_stage(session, seeded["claims"])

    after = {row.id: row.fact_candidate_id for row in session.scalars(select(Evidence)).all()}
    assert after == before, "an existing fact reference is not touched by a later link"


def test_repair_is_idempotent_and_adds_no_rows(session):
    seeded = _two_sources_one_topic(session)
    _run_evidence_stage(session, seeded["claims"])
    EpistemicService(session).reconstruct_facts()
    first = list(session.scalars(select(Evidence)).all())

    EpistemicService(session).reconstruct_facts()
    _run_evidence_stage(session, seeded["claims"])

    second = list(session.scalars(select(Evidence)).all())
    assert {row.id for row in second} == {row.id for row in first}, "no duplicate evidence rows"
    assert all(row.fact_candidate_id is not None for row in second)


def test_fact_detail_lists_the_evidence_it_was_built_on(session, client):
    """The hop the UI needs: FactCandidate -> Evidence, through the existing route."""
    _two_sources_one_topic(session)
    _run_evidence_stage(session, ["claim-x", "claim-y"])
    EpistemicService(session).reconstruct_facts()
    fact = _facts(session)[0]

    payload = client.get(f"/api/fact_candidates/{fact.id}").json()
    supporting = payload["supporting_evidence"]
    assert supporting, "a reconstructed candidate must expose the rows it rests on"
    assert {ref["evidence_id"] for ref in supporting} == {
        row.id for row in session.scalars(select(Evidence)).all() if row.evidence_type == "SUPPORTS"}
    for ref in supporting:
        assert ref["locator"]["source_version_id"] in ("ver-x", "ver-y")
        assert ref["locator_label"] and ref["original_text"]


# ------------------------------------------------------------ 断点二：Evidence 读路径
def test_get_evidence_resolves_every_reference_it_carries(session, client):
    seeded = _two_sources_one_topic(session)
    _run_evidence_stage(session, seeded["claims"])
    EpistemicService(session).reconstruct_facts()
    row = next(r for r in session.scalars(select(Evidence)).all() if r.claim_id == "claim-x")

    response = client.get(f"/api/evidence/{row.id}")
    assert response.status_code == 200
    payload = response.json()
    assert payload["evidence"]["id"] == row.id
    assert payload["evidence"]["evidence_type"] in ("SUPPORTS", "CONTRADICTS")
    assert payload["evidence"]["claim_id"] == "claim-x"
    assert payload["evidence"]["fact_candidate_id"] == row.fact_candidate_id
    assert payload["origin"] == {"kind": "CLAIM", "id": "claim-x", "source_location_id": "loc-x",
                                 "unresolved_reason": None}
    assert payload["links"] == {"claim_resolved": True, "observation_resolved": False,
                                "fact_candidate_resolved": True, "source_relation_resolved": False}
    # the original text and its locus, in the same answer the graph node links to
    assert payload["source"]["version_id"] == "ver-x"
    assert payload["source"]["source_id"] == "src-x"
    assert payload["source"]["locator"]["char_start"] == 0
    assert payload["source"]["locator_label"] == "p.1 · b1 · chars 0-12"
    assert payload["source"]["original_text"] == "賊攻襄陽，不克。"
    assert payload["next_hops"]["reader"] == "/api/sources/ver-x/reader"
    assert payload["next_hops"]["location"] == "/api/sources/locations/loc-x"
    assert payload["next_hops"]["fact_candidate"] == f"/api/fact_candidates/{row.fact_candidate_id}"


def test_get_evidence_declares_an_unresolvable_reference_instead_of_inventing_one(session, client):
    session.add(Evidence(id="ev-nothing", evidence_type="SUPPORTS", confidence=0.4))
    session.commit()

    payload = client.get("/api/evidence/ev-nothing").json()
    assert payload["evidence"]["claim_id"] is None
    assert payload["origin"]["kind"] is None
    assert payload["origin"]["unresolved_reason"] == "EVIDENCE_NAMES_NO_CLAIM_OR_OBSERVATION"
    assert payload["source"] is None
    assert payload["fact_candidate"] is None
    assert payload["next_hops"]["reader"] is None
    assert payload["links"] == {"claim_resolved": False, "observation_resolved": False,
                                "fact_candidate_resolved": False, "source_relation_resolved": False}


def test_get_evidence_404s_for_an_id_the_database_does_not_have(client):
    response = client.get("/api/evidence/ev-does-not-exist")
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "EVIDENCE_NOT_FOUND"


def test_get_evidence_reports_an_observation_locus(session, client):
    """The same route must serve structured evidence, not only narrative claims."""
    from hcis.domain.models import Observation

    session.add(Source(id="src-z", canonical_title="戶口冊", source_type="TABLE", language="lzh"))
    session.add(SourceVersion(id="ver-z", source_id="src-z", sha256="d" * 64, filename="z.csv",
                              immutable_path="/vault/z.csv"))
    session.add(SourceLocation(id="loc-z", source_version_id="ver-z", sheet="戶口", cell="C7",
                               row=7, column="C", locator_json={"granularity": "CELL"}))
    session.add(Observation(id="obs-z", source_location_id="loc-z", variable="戶數",
                            observation_type="COUNT", original_value_json={"raw": "壹佰貳拾"},
                            unit_original="戶"))
    # the fact row has to exist first: Evidence.fact_candidate_id is a real foreign key
    session.add(FactCandidate(id="fact-z", subject_ref="會稽", predicate="戶數", status="POSSIBLE",
                              confidence=0.5))
    session.commit()
    EpistemicService(session).link_observation_evidence("obs-z", "fact-z", confidence=0.55)
    row = session.scalars(select(Evidence).where(Evidence.observation_id == "obs-z")).first()

    payload = client.get(f"/api/evidence/{row.id}").json()
    assert payload["origin"]["kind"] == "OBSERVATION"
    assert payload["origin"]["source_location_id"] == "loc-z"
    assert payload["source"]["locator_label"] == "戶口 · C7"
    assert payload["source"]["version_id"] == "ver-z"
    assert payload["fact_candidate"]["id"] == "fact-z"
