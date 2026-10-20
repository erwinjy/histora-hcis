"""§6 定位诚实性：读模型不得凭空造 bbox，也不得把已有的框报没了。

两侧都测（只朝一个方向过的检查不算检查）：
* DB 里没有版面坐标 ⇒ 响应里也不许出现 bbox/ocr_boxes/image_region，
  且前端拿到的 granularity 标签原样带出，由 UI 显示"精确图像区域未记录"。
* DB 里真有 ocr_boxes ⇒ 必须逐字带出来，不能被"只认 image_region"的旧实现吞掉
  （那正是本轮在真实数据里抓到的缺陷：3 个 locus 有真框，UI 却说没有）。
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
from hcis.api.routes.sources import router as sources_router  # noqa: E402
from hcis.domain.models import Source, SourceLocation, SourceVersion  # noqa: E402

BOXES = [{"text": "太廟", "bbox": [1381, 762, 1543, 3445], "confidence": 0.969671}]


@pytest.fixture
def client(session):
    app = FastAPI()
    app.include_router(sources_router)
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as c:
        yield c


def _seed(session, with_boxes: bool) -> str:
    session.add(Source(id="src-l", canonical_title="測試", source_type="TEXT", language="lzh"))
    session.add(SourceVersion(id="ver-l", source_id="src-l", sha256="a" * 64, filename="t.txt",
                              immutable_path="/vault/t.txt", mime_type="text/plain"))
    loc = {"granularity": "PAGE_BLOCK", "char_offsets": [44, 55]}
    if with_boxes:
        loc["ocr_boxes"] = BOXES
    session.add(SourceLocation(id="loc-l", source_version_id="ver-l", page=1, block_id="b2",
                               char_start=44, char_end=55, locator_json=loc))
    session.commit()
    return "loc-l"


def _box_bearing_keys(d: dict) -> list[str]:
    return [k for k in ("bbox", "ocr_boxes", "image_region", "boxes") if k in json.dumps(d)]


def test_no_estimated_bbox_when_the_row_has_none(client, session):
    loc_id = _seed(session, with_boxes=False)
    r = client.get(f"/api/sources/locations/{loc_id}")
    assert r.status_code == 200, r.text
    loc = r.json()["location"]
    assert _box_bearing_keys(loc["locator"]) == [], loc["locator"]
    # 有 char 区间 ⇒ 数据级能到 CHAR_RANGE，但绝不该出现像素字段
    assert loc["char_start"] == 44 and loc["char_end"] == 55
    assert loc["locator"]["granularity"] == "PAGE_BLOCK"


def test_recorded_ocr_boxes_survive_the_read_model(client, session):
    """这条抓的是本轮真实缺陷：locator 里有 ocr_boxes，旧 reader 侧只认
    image_region.bbox ⇒ 3 个真框被报成"精确区域未记录"。"""
    loc_id = _seed(session, with_boxes=True)
    loc = client.get(f"/api/sources/locations/{loc_id}").json()["location"]
    assert loc["locator"]["ocr_boxes"] == BOXES, loc["locator"]
    reader = client.get("/api/sources/ver-l/reader?page=1").json()
    same = next(l for l in reader["locations"] if l["id"] == loc_id)
    assert same["locator"]["ocr_boxes"] == BOXES, same["locator"]
    assert same["char_start"] == loc["char_start"] and same["char_end"] == loc["char_end"]


def test_reader_locations_match_the_stored_ranges_exactly(client, session):
    loc_id = _seed(session, with_boxes=False)
    reader = client.get("/api/sources/ver-l/reader?page=1").json()
    stored = client.get(f"/api/sources/locations/{loc_id}").json()["location"]
    same = next(l for l in reader["locations"] if l["id"] == loc_id)
    for field in ("page", "block_id", "char_start", "char_end"):
        assert same.get(field) == stored.get(field), field
    assert json.dumps(same["locator"], sort_keys=True) == json.dumps(stored["locator"], sort_keys=True)


def test_page_scoped_reader_does_not_invent_other_pages(client, session):
    _seed(session, with_boxes=False)
    empty = client.get("/api/sources/ver-l/reader?page=99").json()
    assert all(l.get("page") in (None, 99) for l in empty.get("locations") or []), empty
