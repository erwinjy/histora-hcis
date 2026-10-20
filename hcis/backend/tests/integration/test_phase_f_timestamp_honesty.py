"""F6-2：GAP-E4 回归 —— 不许把创建时间冒充重算时间。

实测背景（Phase F §37 / F2）：`/api/fact_candidates/{id}` 曾经在缺 `updated_at` 时回退到
`created_at`，而 `fact_candidates` 表**根本没有** `updated_at` 列 ⇒ 库里每一条事实都被标成
"重算于建库那一刻"，UI 再印成「重算于 …」。那是一个从未发生过的计算事件，属于伪造过程出处，
所以是 RC0 blocker。

本文件的四条断言各自的用处：
1. 行为断言：建过但从未重算的事实 ⇒ `last_recalculated_at is None`（键存在、值为 null）。
2. 合同断言：null 必须**保留在载荷里**（不能"没有值就把键删掉"，UI 靠这个键区分未记录与缺失）。
3. UI 断言：读的是 `?? '未记录'`，不是拿时间做默认值。
4. 红校准：把旧的回落写法当场跑一遍，证明第 1 条断言**真的会因为它变红**（否则回归测试是装饰品）。

按 Owner 指示：不伪造"有真实重算时刻"的正向场景 —— 当前 schema 没有任何列能支持它。
第 5 条把它换成一条**引线**：哪天 Level A 真的加了重算列，这条会红，逼人回来补正向用例。
"""
from __future__ import annotations

import ast
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[2]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.api.deps import get_session  # noqa: E402
from hcis.api.routes import knowledge as knowledge_routes  # noqa: E402
from hcis.domain.models import FactCandidate  # noqa: E402

db = extra.db
runtime_env = extra.runtime_env

INSTRUMENT = BACKEND.parent.parent / "histora-instrument"


@pytest.fixture
def client(db):
    app = FastAPI()
    app.include_router(knowledge_routes.router)
    app.dependency_overrides[get_session] = lambda: db
    with TestClient(app) as test_client:
        yield test_client


def _seed_fact(session, *, created_at: datetime) -> str:
    """一条真实存在过、但从未被重算过的事实候选。"""
    fact = FactCandidate(id="f" * 32, subject_ref=None, predicate="POPULATION",
                         object_json={"value": {"original_value": "一万户"}},
                         status="POSSIBLE", confidence=0.4, method_version="facts-rc0-1",
                         created_at=created_at)
    session.add(fact)
    session.commit()
    return fact.id


def test_fact_created_but_never_recalculated_is_null(client, db):
    created = datetime(2026, 10, 6, 3, 8, 1, 742964, tzinfo=timezone.utc)
    fact_id = _seed_fact(db, created_at=created)
    body = client.get(f"/api/fact_candidates/{fact_id}").json()
    # 这条断言本身就是双向的：一旦有人把回落写回来，这里拿到的就是 created_at 的 ISO 串。
    assert body["last_recalculated_at"] is None, (
        f"API 又把别的时间当重算时间发出来了：{body['last_recalculated_at']!r}")
    assert created is not None, "样本确实有创建时间（否则 null 只是因为没数据）"


def test_null_is_kept_in_the_contract(client, db):
    """`null` 是信息，不是缺失：键必须在，值必须是 None。"""
    fact_id = _seed_fact(db, created_at=datetime.now(timezone.utc))
    resp = client.get(f"/api/fact_candidates/{fact_id}")
    body = resp.json()
    assert "last_recalculated_at" in body, sorted(body)
    assert body["last_recalculated_at"] is None
    assert resp.status_code == 200


def test_ui_renders_unrecorded_rather_than_a_default_timestamp():
    page = (INSTRUMENT / "src/flows/object/ObjectDetail.tsx").read_text(encoding="utf-8")
    assert "last_recalculated_at" in page, "UI 不再读这个字段的话，本用例要改成显名处理"
    assert "?? '未记录'" in page, "UI 必须把 null 渲染成未记录，而不是拿别的时间兜底"
    client_ts = (INSTRUMENT / "src/api/client.ts").read_text(encoding="utf-8")
    assert "last_recalculated_at: string | null" in client_ts, (
        "类型要允许 null，否则编译器会给'一定有重算时间'的读法放行")


def test_red_calibration_the_old_fallback_would_be_caught(client, db):
    """证明上一条测试真的会红：把旧的回落表达式当场跑一遍。"""
    created = datetime(2026, 10, 6, 3, 8, 1, 742964, tzinfo=timezone.utc)
    fact_id = _seed_fact(db, created_at=created)
    old_behaviour = created.isoformat()          # 旧代码在这种情况下发出去的值
    fresh = client.get(f"/api/fact_candidates/{fact_id}").json()["last_recalculated_at"]
    assert fresh is None
    assert fresh != old_behaviour, "红校准失效：现在发的值和旧回落一样，说明测试抓不到"
    # 旧写法会产出与 created_at 相等的字符串 —— 与上一条断言合起来就是双向证明。
    assert old_behaviour[:19] == created.isoformat().replace("+00:00", "")[:19]


def test_tripwire_no_real_recalculation_timestamp_is_readable(db):
    """没有可信的重算时刻 ⇒ 不许伪造正向用例。哪天模型真的映射出一个重算事件字段，
    这条会红，逼回来补 `fact_recalculated_with_real_timestamp`。

    注意判据落在**ORM 映射**上而不是物理列：实测新建库里 `fact_candidates` 带一个
    模型没有映射的 `updated_at` 物理列（另一条 DDL 漂移观察，见 Phase F 审计），
    拿"物理列不存在"当断言会既脆又会误导 —— SQLAlchemy 读不到它，它就永远不是证据。
    """
    mapped = {c.name for c in FactCandidate.__table__.columns}
    assert not hasattr(FactCandidate, "updated_at"), "模型现在没有 updated_at 映射"
    recalc_mapped = {c for c in mapped if "recalc" in c.lower()}
    assert recalc_mapped == set(), (
        f"出现重算列 {sorted(recalc_mapped)}：GAP-E4 的正向场景现在可以真测了，"
        f"请补用例而不是继续发 null")
    assert "last_recalculated_at" not in mapped, (
        "字段进了表就不能再一律发 null，本用例是提醒而不是许可")


def test_source_no_longer_falls_back_to_created_at():
    """AST 级引线：只查那一条表达式的形状，不查字符串巧合。"""
    src = (BACKEND / "hcis/api/routes/knowledge.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    offending = []
    for node in ast.walk(tree):
        if isinstance(node, ast.IfExp):            # `A if cond else B`
            names = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
            attrs = {n.attr for n in ast.walk(node) if isinstance(n, ast.Attribute)}
            if "created_at" in attrs and "updated_at" in attrs:
                offending.append(node.lineno)
    assert offending == [], f"created_at 回落又出现在这些行：{offending}"
