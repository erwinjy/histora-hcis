"""Shared harness for the RC1 A9 regressions.

Three product seams are pinned here, and each is exercised through the real
product path (route → service → connector), never by writing the database:

  * Gap → AcquisitionQuery contract (RC1-ACQ-A9-1)
  * provider robots/access refusal must not become HTTP 500 (RC1-ACQ-A9-2)
  * the acquisition event ledger must survive a mid-loop crash (RC1-ACQ-A9-4)

No test in this directory reaches the network: connectors run on httpx
MockTransport carrying real provider response shapes, including a real
robots.txt that disallows the search path.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from hcis.acquisition.connectors import (EuropeanaConnector,
                                         NationalPalaceMuseumConnector)
from hcis.acquisition.http_policy import build_user_agent
from hcis.acquisition.service import AcquisitionService
from hcis.api.deps import get_session
from hcis.api.routes import acquisition as acquisition_routes
from hcis.core.enums import PrivacyClass
from hcis.services.research import ResearchService

MEDIA_BYTES = b"\xff\xd8\xff" + b"rc1-payload" * 30
MEDIA_SHA = hashlib.sha256(MEDIA_BYTES).hexdigest()

EUROPEANA_SEARCH = {
    "apikey": "api2demo", "success": True, "totalResults": 1,
    "items": [{
        "id": "/9200579/open1", "type": "IMAGE", "title": ["Shaanxi famine relief register"],
        "rights": ["http://creativecommons.org/publicdomain/mark/1.0/"],
        "year": ["1634"], "language": ["en"], "dataProvider": ["Wellcome Collection"],
        "edmIsShownAt": "https://wellcomecollection.org/works/open1",
        "edmIsShownBy": "https://iiif.test/open1.jpg"}],
}

# 台北故宫 openapi 的真实形态：robots.txt 禁抓 /openapi ⇒ 搜索请求根本不该发出
NPM_ROBOTS = "User-agent: *\nDisallow: /openapi\n"


def europeana_handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path.endswith("/robots.txt"):
        return httpx.Response(404, text="")
    if path.endswith("/search.json"):
        return httpx.Response(200, json=EUROPEANA_SEARCH)
    if path.endswith("/open1.jpg"):
        return httpx.Response(200, content=MEDIA_BYTES, headers={"content-type": "image/jpeg"})
    return httpx.Response(404, text="not found")


def npm_handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path.endswith("/robots.txt"):
        return httpx.Response(200, text=NPM_ROBOTS, headers={"content-type": "text/plain"})
    return httpx.Response(200, json={"collections": []})


def _client(handler: bytes | None = None) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler),
                             headers={"User-Agent": build_user_agent()})


def _stub_connector(cls, handler):
    connector = cls()
    connector._client = _client(handler)
    connector._owns_client = True
    return connector


@pytest.fixture
def stub_connectors():
    return {"europeana": _stub_connector(EuropeanaConnector, europeana_handler),
            "npm_tw": _stub_connector(NationalPalaceMuseumConnector, npm_handler)}


@pytest.fixture
def acq_service(session, tmp_path, stub_connectors):
    return AcquisitionService(session, connectors=stub_connectors,
                              staging_root=Path(tmp_path) / "staging",
                              privacy_class=PrivacyClass.LOCAL_PREFERRED.value)


@pytest.fixture
def api_client(session, acq_service):
    """The real acquisition router, with the service seam swapped for stub
    connectors so the route itself is what is under test."""
    app = FastAPI()
    app.include_router(acquisition_routes.router)
    app.dependency_overrides[get_session] = lambda: session
    original = acquisition_routes.AcquisitionService
    acquisition_routes.AcquisitionService = lambda session=None, *a, **k: acq_service
    try:
        with TestClient(app) as client:
            yield client
    finally:
        acquisition_routes.AcquisitionService = original
        session.rollback()


@pytest.fixture
def gap_with_subject(acq_service):
    """A gap registered through the product's own gap service with a subject
    short enough to satisfy the planner's invariants. This isolates RC1-ACQ-A9-2
    (robots → 500) from RC1-ACQ-A9-1 (no subject → 451): the 500 was reproduced
    with exactly this shape during the real run."""
    return acq_service.create_gap(
        gap_type="MISSING_OBSERVATION",
        description="工作区内不存在延安府逐月粟价观测记录",
        subject="崇祯陕西粮价",
        dimension={"scope": {"time": {"start": 1628, "end": 1634}, "place": "陕西"}},
        severity="HIGH", created_by="RC1_REGRESSION")


@pytest.fixture
def fresh_session(workspace):
    """A second session on the same isolated DB: only committed work is visible,
    which is what makes this a persistence check rather than an in-memory one."""
    def _open():
        return workspace["session_factory"]()
    return _open


@pytest.fixture
def research(session):
    return ResearchService(session)


CONTRADICTING_STATEMENT = ("崇祯四年吴甡赈抚陕西的十万金规模不足以覆盖灾荒范围，"
                           "赈济力度与民变扩散速度负相关。")
UNSEARCHABLE_STATEMENT = "！！！，，；、"


@pytest.fixture
def engine_gap(research):
    """A SourceGap produced by the product itself from real research state —
    exactly the object that HTTP 451 refused in the RC1 real run."""
    question = research.create_question(
        "崇祯初年至崇祯七年（1628—1634），陕西灾荒、粮价与军饷危机、政府赈济措施"
        "和民变扩散之间存在怎样的因果关系？",
        scope_time={"start": 1628, "end": 1634}, scope_place=["陕西", "延绥"])
    hypothesis = research.add_hypothesis(question["research_question_id"],
                                         CONTRADICTING_STATEMENT)
    evaluated = research.evaluate(hypothesis["hypothesis_id"])
    gap_ids = evaluated["source_gap_ids"]
    assert gap_ids, "the hypothesis engine must emit gaps for an unsupported hypothesis"
    return gap_ids[0]
