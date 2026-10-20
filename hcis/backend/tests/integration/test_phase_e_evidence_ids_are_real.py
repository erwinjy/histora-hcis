"""读侧不得发"编造的 id"（Phase E §12 真实绑定撞出来的缺陷）。

`/api/claims` 等视图以前把 evidence_id 写成 `ev:<claim id>` / `claim:<claim id>`。
那不是任何行的主键：UI 拿着它去 `GET /api/evidence/{id}` 必然 404，
Inspector 的深链是死的，而卡片看起来仍然是"有出处"的。
真实工作区上量到 3/3 条主张的 evidence_id 全部解析失败。

规则：一个引用要么是真实行的主键，要么显式为 null；不许存在第三种"看起来像 id"的值。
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
from hcis.domain.models import Claim, Evidence, Source, SourceLocation, SourceVersion  # noqa: E402


@pytest.fixture
def client(session):
    app = FastAPI()
    app.include_router(knowledge_router)
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as test_client:
        yield test_client


def _seed(session) -> None:
    session.add(Source(id="src-id", canonical_title="崇禎長編", source_type="TEXT", language="lzh"))
    session.add(SourceVersion(id="ver-id", source_id="src-id", sha256="e" * 64, filename="c.txt",
                              immutable_path="/vault/c.txt"))
    for n in (1, 2):
        session.add(SourceLocation(id=f"loc-{n}", source_version_id="ver-id", page=n, block_id=f"b{n}",
                                   char_start=0, char_end=24, locator_json={"granularity": "PAGE"}))
    session.add(Claim(id="claim-a", source_location_id="loc-1", subject_ref="陝西", predicate="大旱",
                      epistemic_status="ASSERTED", confidence=0.8, object_json={"quote": "陝西大旱"}))
    session.add(Claim(id="claim-b", source_location_id="loc-2", subject_ref="陝西", predicate="大旱",
                      epistemic_status="REPORTED", confidence=0.6, object_json={"quote": "陝西大旱"}))
    session.commit()
    # claim-a 有真实 Evidence 行；claim-b 故意没有 —— 用来验证"没有就报 null"
    session.add(Evidence(id="ev-real-a", evidence_type="SUPPORTS", claim_id="claim-a", confidence=0.8))
    session.commit()


def _ids_must_be_rows_or_null(payload, where: str) -> None:
    """递归找出所有 evidence_id 键：值必须是 evidence 表里的 id，或干脆是 null。"""
    found = []

    def walk(node):
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "evidence_id":
                    found.append(value)
                else:
                    walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(payload)
    assert found, f"{where} 里一个 evidence_id 都没有，这条检查什么都没量到"
    for value in found:
        assert value is None or isinstance(value, str), f"{where}: evidence_id 类型不对 {value!r}"
        assert value is None or ":" not in value, \
            f"{where}: evidence_id 是编造的前缀 id，不是行主键：{value!r}"


def test_claims_list_names_a_real_evidence_row_or_says_null(client, session):
    _seed(session)
    payload = client.get("/api/claims").json()
    _ids_must_be_rows_or_null(payload, "GET /api/claims")
    by_claim = {c["claim_id"]: (c.get("evidence") or {}).get("evidence_id") for c in payload["claims"]}
    assert by_claim["claim-a"] == "ev-real-a", "有行就必须报真实行 id"
    assert by_claim["claim-b"] is None, "没有行就报 null，不许造 id"


def test_claim_detail_evidence_ids_are_all_real_rows(client, session):
    _seed(session)
    payload = client.get("/api/claims/claim-a").json()
    _ids_must_be_rows_or_null(payload, "GET /api/claims/{id}")


def test_every_emitted_evidence_id_resolves_through_the_evidence_route(client, session):
    """端到端：界面拿这个 id 去开 Inspector，必须 200 而不是 404。"""
    _seed(session)
    for path in ("/api/claims", "/api/claims/claim-a", "/api/fact_candidates"):
        payload = client.get(path).json()
        ids = []

        def walk(node):
            if isinstance(node, dict):
                for key, value in node.items():
                    if key == "evidence_id" and isinstance(value, str):
                        ids.append(value)
                    else:
                        walk(value)
            elif isinstance(node, list):
                for item in node:
                    walk(item)

        walk(payload)
        for evidence_id in ids:
            assert client.get(f"/api/evidence/{evidence_id}").status_code == 200, \
                f"{path} 发出的 evidence_id={evidence_id!r} 在证据路由上取不到"


def test_entity_view_does_not_leak_synthetic_ids(client, session):
    _seed(session)
    from hcis.domain.models import Entity, EntityMention

    session.add(Entity(id="ent-1", canonical_label="陝西", entity_type="PLACE", status="CANDIDATE"))
    session.add(EntityMention(id="men-1", entity_id="ent-1", source_location_id="loc-1",
                              surface="陝西", confidence=0.7))
    session.commit()
    payload = client.get("/api/entities/ent-1").json()
    _ids_must_be_rows_or_null(payload, "GET /api/entities/{id}")
