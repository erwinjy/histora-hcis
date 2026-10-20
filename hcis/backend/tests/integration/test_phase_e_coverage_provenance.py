"""§7.3 Coverage 诚实性：一格的等级要能解释，成员要能落到真实对象上。

严禁的事在这里逐条测：
* 计数反推对象（cell.claim_count=8 就画 8 条假证据）；
* 未知 scope 回落全库（旧行为：395 → 790，筛选框是假的）；
* 成员清单与存的那一行对不上却照样展示（漂移必须显名）。
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[2]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from hcis.api.deps import get_session  # noqa: E402
from hcis.api.routes.research import router as research_router  # noqa: E402
from hcis.domain.models import (Claim, Evidence, Observation, Source, SourceLocation,  # noqa: E402
                                SourceVersion)
from hcis.services.coverage import CoverageEngine  # noqa: E402


@pytest.fixture
def client(session):
    app = FastAPI()
    app.include_router(research_router)
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as c:
        yield c


def _seed_source(session, n: int, tag: str) -> list[str]:
    """建 n 个**互相独立**的版本（不同 sha ⇒ 不同 cluster 代表）。"""
    ids = []
    session.add(Source(id=f"src-{tag}", canonical_title=f"書{tag}", source_type="TEXT", language="lzh"))
    for i in range(n):
        vid = f"ver-{tag}-{i}"
        sha = f"{i:064x}"
        session.add(SourceVersion(id=vid, source_id=f"src-{tag}", sha256=sha,
                                  filename=f"{tag}{i}.txt", immutable_path=f"/vault/{tag}{i}.txt"))
        session.add(SourceLocation(id=f"loc-{tag}-{i}", source_version_id=vid, page=1,
                                   block_id=f"b{i}", char_start=0, char_end=10,
                                   locator_json={"granularity": "CHAR_RANGE"}))
        ids.append(f"loc-{tag}-{i}")
    session.commit()
    return ids


def _claim(session, cid: str, loc: str, *, time_expr: str | None = None, place: str | None = None):
    obj = {"quote": "陝西大旱"}
    if time_expr:
        obj["time_expressions"] = [time_expr]
    if place:
        obj["place"] = place
    session.add(Claim(id=cid, source_location_id=loc, subject_ref=place or "陝西", predicate="大旱",
                      epistemic_status="ASSERTED", confidence=0.6, object_json=obj))


def _cell_for(client, *, dimension=None, bucket_contains=None):
    cells = client.get("/api/coverage").json()["cells"]
    for c in cells:
        d = c.get("dimensions") or {}
        if dimension and d.get("dimension") != dimension:
            continue
        if bucket_contains and bucket_contains not in str(d.get("bucket")):
            continue
        return c
    return None


# ---------------------------------------------------------------- 未知 scope 不回落

def test_unknown_scope_returns_zero_not_everything(client, session):
    _seed_source(session, 1, "a")
    loc = "loc-a-0"
    _claim(session, "c1", loc, time_expr="崇祯十七年", place="陝西")
    session.commit()
    CoverageEngine(session).compute(scope_key="GLOBAL")
    session.commit()

    body = client.get("/api/coverage", params={"scope_key": "NO_SUCH_SCOPE"}).json()
    assert body["total"] == 0, body
    assert body["matched"] == 0
    assert body["fallback_applied"] is False
    assert "NO_SUCH_SCOPE" in body["note"]
    assert "GLOBAL" in body["known_scopes"]


def test_known_scope_still_returns_its_cells(client, session):
    _seed_source(session, 1, "b")
    _claim(session, "c2", "loc-b-0", time_expr="崇祯十七年", place="陝西")
    session.commit()
    CoverageEngine(session).compute(scope_key="SCOPE_X")
    session.commit()
    body = client.get("/api/coverage", params={"scope_key": "SCOPE_X"}).json()
    assert body["total"] >= 1 and body["cells"], body


# --------------------------------------------------------- 一格 → 真实成员（不猜）

def test_cell_members_are_real_rows_and_match_the_stored_counts(client, session):
    _seed_source(session, 2, "c")
    _claim(session, "c3", "loc-c-0", time_expr="崇祯十七年", place="陝西")
    _claim(session, "c4", "loc-c-1", time_expr="崇祯十七年", place="陝西")
    session.add(Evidence(id="ev-c3", evidence_type="SUPPORTS", claim_id="c3", confidence=0.6))
    session.commit()
    CoverageEngine(session).compute(scope_key="GLOBAL")
    session.commit()

    cell = _cell_for(client, dimension="claim", bucket_contains="陝西")
    assert cell, "没找到 claim 格"
    body = client.get(f"/api/coverage/{cell['id']}/evidence").json()
    assert body["counts"]["claims"] == cell["claim_count"]
    assert sorted(x["claim_id"] for x in body["claims"]) == ["c3", "c4"]
    assert body["consistency"]["in_sync"] is True, body["consistency"]
    # 证据必须是真行，不能是按计数造出来的
    assert [e["evidence_id"] for e in body["evidence"]] == ["ev-c3"]
    assert {s["source_version_id"] for s in body["sources"]} == {"ver-c-0", "ver-c-1"}


def test_evidence_ids_dereference(client, session):
    """成员里的每个 evidence id 都必须能被 GET /api/evidence/{id} 取回。"""
    from hcis.api.routes.knowledge import router as knowledge_router

    _seed_source(session, 1, "d")
    _claim(session, "c5", "loc-d-0", time_expr="崇祯十七年", place="陝西")
    session.add(Evidence(id="ev-d5", evidence_type="SUPPORTS", claim_id="c5", confidence=0.5))
    session.commit()
    CoverageEngine(session).compute(scope_key="GLOBAL")
    session.commit()

    app = FastAPI()
    app.include_router(research_router)
    app.include_router(knowledge_router)
    app.dependency_overrides[get_session] = lambda: session
    c = TestClient(app)
    cell = _cell_for(c, dimension="claim", bucket_contains="陝西")
    body = c.get(f"/api/coverage/{cell['id']}/evidence").json()
    assert body["evidence"], body
    for e in body["evidence"]:
        r = c.get(f"/api/evidence/{e['evidence_id']}")
        assert r.status_code == 200, (e["evidence_id"], r.status_code)


def test_level_is_explained_by_independent_clusters_only(client, session):
    """等级只按独立簇数判：8 个原始版本但只有 1 个簇 ⇒ VERY_LOW，且要能看见理由。"""
    _seed_source(session, 1, "e")
    for i in range(9):
        _claim(session, f"c-e-{i}", "loc-e-0", time_expr="崇祯十七年", place="陝西")
    session.commit()
    CoverageEngine(session).compute(scope_key="GLOBAL")
    session.commit()
    cell = _cell_for(client, dimension="claim", bucket_contains="陝西")
    assert cell["source_count_independent"] == 1
    body = client.get(f"/api/coverage/{cell['id']}/evidence").json()
    assert body["why"]["level"] == "VERY_LOW"
    assert body["why"]["raw_versions"] == cell["source_count_raw"]
    assert body["why"]["thresholds"][0]["level"] == "HIGH"


# ------------------------------------------------------------- 未解析维度要显名

def test_unresolved_time_and_place_get_their_own_cells(client, session):
    _seed_source(session, 1, "f")
    _claim(session, "c-no-time", "loc-f-0", place="陝西")            # 没有时间
    _claim(session, "c-no-place", "loc-f-0", time_expr="崇祯十七年")  # 没有地点
    session.commit()
    CoverageEngine(session).compute(scope_key="GLOBAL")
    session.commit()
    buckets = {str((c.get("dimensions") or {}).get("bucket"))
               for c in client.get("/api/coverage").json()["cells"]}
    assert any("UNRESOLVED_TIME" in b for b in buckets), buckets
    assert any("UNRESOLVED_PLACE" in b for b in buckets), buckets


def test_zero_member_cell_is_reported_as_empty_not_invented(client, session):
    """observations 格里没有 claim 成员时，claims 必须是空数组而不是补出来的行。"""
    _seed_source(session, 1, "g")
    session.add(Observation(id="o1", source_location_id="loc-g-0", variable="人口",
                            original_value_json={"v": "100"}, parsed_value_json={"v": 100},
                            observation_type="ESTIMATE", time_start="1820", place_ref="中國"))
    session.commit()
    CoverageEngine(session).compute(scope_key="GLOBAL")
    session.commit()
    cell = _cell_for(client, dimension="observation")
    body = client.get(f"/api/coverage/{cell['id']}/evidence").json()
    assert body["claims"] == []
    assert [o["observation_id"] for o in body["observations"]] == ["o1"]
    assert body["counts"]["evidence"] == 0


def test_missing_cell_is_404(client, session):
    r = client.get("/api/coverage/no-such-cell/evidence")
    assert r.status_code == 404
    assert r.json()["detail"]["code"] == "COVERAGE_CELL_NOT_FOUND"


def test_members_recomputation_detects_drift(client, session):
    """存的那一行与重算结果不一致时，必须显名 in_sync=False（不能拿旧计数冒充新成员）。"""
    _seed_source(session, 1, "h")
    _claim(session, "c-h1", "loc-h-0", time_expr="崇祯十七年", place="陝西")
    session.commit()
    CoverageEngine(session).compute(scope_key="GLOBAL")
    session.commit()
    cell = _cell_for(client, dimension="claim", bucket_contains="陝西")
    from hcis.domain.models import CoverageCell

    row = session.get(CoverageCell, cell["id"])
    row.claim_count = 999          # 人为制造漂移
    session.commit()
    body = client.get(f"/api/coverage/{cell['id']}/evidence").json()
    assert body["consistency"]["in_sync"] is False
    assert body["consistency"]["drift"]["claim_count"] == [999, 1]
