"""工作区身份三方核验（Phase E §3 / GAP-E27）。

要防的错误只有一句话：**没有量全却宣称一致**。
所以每条判定都必须能被"少读一个来源"和"多读一个冲突来源"两侧差分出来。

八种情形逐条钉住（§3.2），另有三条走 HTTP 的真实测量：
指针 / marker / 库内 hcis_meta 三个来源都是真文件真库，不是内存对象。
"""
from __future__ import annotations

import json
import shutil
import sqlite3
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[2]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from hcis.storage.identity import (EXPECTED_SOURCES, failed_row, source_row,  # noqa: E402
                                   summarize)
from hcis.storage.workspace import LocalWorkspaceManager  # noqa: E402

WS_A = "aaaaaaaa-1111-4111-8111-aaaaaaaaaaaa"
WS_B = "bbbbbbbb-2222-4222-8222-bbbbbbbbbbbb"


def rows(pointer=None, marker=None, db=None, pointer_reason=None, marker_reason=None,
         db_reason=None, failed=None):
    out = []
    for key, value, reason in (("config_pointer", pointer, pointer_reason),
                               ("workspace_marker", marker, marker_reason),
                               ("database_meta", db, db_reason)):
        if key in (failed or {}):
            out.append(failed_row(key, failed[key]))
        else:
            out.append(source_row(key, value, reason=reason))
    return out


def ui_text(payload) -> str:
    """把所有会被渲染成人话的字段拼起来，用于断言"不许出现的话"确实没出现。"""
    parts = [payload["verdict"], payload["ui_label"], str(payload["consistent"])]
    parts += [str(r.get("display")) for r in payload["sources"]]
    return " ".join(parts)


# ------------------------------------------------------------------- §3.2 八情形

def test_all_three_same():
    p = summarize(rows(pointer=WS_A, marker=WS_A, db=WS_A))
    assert p["measured"] == 3 == p["expected"]
    assert p["verdict"] == "MEASURED_MATCH"
    assert p["consistent"] is True
    assert p["may_claim_agreement"] is True
    assert p["missing"] == []
    assert p["ui_label"] == "3 / 3 已量测"


def test_two_same_one_missing_is_not_a_pass():
    """核心那条：两个相同 + 一个没读到 ⇒ 不能说一致，consistent 必须是 null。"""
    p = summarize(rows(pointer=WS_A, marker=WS_A, db=None,
                        db_reason="库里还没有 hcis_meta 行"))
    assert p["measured"] == 2 and p["expected"] == EXPECTED_SOURCES
    assert p["verdict"] == "PARTIALLY_MEASURED"
    assert p["consistent"] is None
    assert p["may_claim_agreement"] is False
    assert p["missing"] == ["database_meta"]
    assert p["ui_label"] == "2 / 3 已量测"
    # 绿色话术一律不许出现在部分量测里
    for banned in ("三方一致", "MEASURED_MATCH", "IDENTITY_OK"):
        assert banned not in ui_text(p)


def test_runtime_vs_marker_mismatch_is_never_a_fourth_vote():
    """runtime 的身份是 marker 的投影；把它当第四票会让 2/3 看起来像 3/3。

    这里让 runtime 侧与 marker 侧**确实不同**（模拟进程内缓存了旧解析结果），
    验证的是：分歧要看得见，但不许参与计数，也不许把结论抬成 MATCH。
    """
    p = summarize(rows(pointer=None, marker=WS_A, db=WS_A),
                  runtime={"workspace_id": WS_B, "derived_from": "workspace_marker",
                           "counts_as_independent_source": False})
    assert p["measured"] == 2 and p["expected"] == 3
    assert p["verdict"] == "PARTIALLY_MEASURED"
    assert p["runtime_resolution"]["counts_as_independent_source"] is False
    # 分歧本身必须可读，不能被"它不算一票"掩盖掉
    assert p["runtime_resolution"]["workspace_id"] != p["sources"][1]["value"]
    assert p["distinct_values"] == [WS_A]
    assert p["may_claim_agreement"] is False
    assert p["independence_note"]
    # 且 expected 永远是 3，不会因为多给一个 runtime 块就变 4
    assert p["expected"] == EXPECTED_SOURCES == 3


def test_foreign_workspace():
    """marker 说 A、库说 B：这是"在用别人的库"，必须判红而不是部分量测。"""
    p = summarize(rows(pointer=WS_A, marker=WS_A, db=WS_B))
    assert p["verdict"] == "MEASURED_MISMATCH"
    assert p["consistent"] is False
    assert p["may_claim_agreement"] is False
    assert p["distinct_values"] == [WS_A, WS_B]
    assert p["measured"] == 3


def test_repoint_attempt():
    """指针被改指到别的工作区：三方都读到但两两不同 ⇒ 判红，缺项为空。"""
    p = summarize(rows(pointer=WS_B, marker=WS_A, db=WS_A))
    assert p["verdict"] == "MEASURED_MISMATCH"
    assert p["missing"] == []
    assert p["measured"] == 3
    assert WS_A in p["distinct_values"] and WS_B in p["distinct_values"]


def test_failed_initialization():
    """什么都没起来（没有指针文件、没有 marker、没有库）：NOT_MEASURED，不是 FAIL 也不是绿。"""
    p = summarize(rows(pointer=None, marker=None, db=None,
                        pointer_reason="指针文件不存在", marker_reason="marker 不存在",
                        db_reason="工作区未解析，库路径未知"))
    assert p["measured"] == 0
    assert p["verdict"] == "NOT_MEASURED"
    assert p["ui_label"] == "身份未量测"
    assert p["consistent"] is None
    assert p["may_claim_agreement"] is False
    assert len(p["missing"]) == 3


def test_stale_config_pointer():
    """指针有值但它指的路径已经不存在：只有它自己读到 ⇒ PARTIALLY，且缺项写清是谁。"""
    p = summarize(rows(pointer=WS_A, marker=None, db=None,
                        marker_reason=f"marker 不存在（指针根 {WS_A} 已失效）",
                        db_reason="库路径未知"))
    assert p["measured"] == 1
    assert p["verdict"] == "PARTIALLY_MEASURED"
    assert p["missing"] == ["workspace_marker", "database_meta"]
    assert p["consistent"] is None


def test_empty_workspace():
    """新建空库：marker 有身份，库还没建/没有 hcis_meta 行 ⇒ 不许说"三方一致"。"""
    p = summarize(rows(pointer=WS_A, marker=WS_A, db=None,
                        db_reason="库里读不到 hcis_meta.workspace_id（db_state=NOT_YET_CREATED）"))
    assert p["verdict"] == "PARTIALLY_MEASURED"
    assert p["missing"] == ["database_meta"]
    assert p["sources"][2]["status"] == "NOT_MEASURED"


def test_unreadable_source_is_failed_not_absent():
    """读坏了（权限/损坏）与"本来就没有"是两件事，必须分开记。"""
    p = summarize(rows(pointer=WS_A, marker=WS_A, failed={"database_meta": "database is locked"}))
    assert p["verdict"] == "PARTIALLY_MEASURED"
    assert p["sources"][2]["status"] == "FAILED"
    assert "locked" in p["sources"][2]["reason"]


def test_unknown_source_key_is_rejected():
    with pytest.raises(ValueError, match="UNKNOWN_IDENTITY_SOURCE"):
        source_row("fourth_vote", WS_A)


# ---------------------------------------------------------------- HTTP 侧真测量

def _create_schema(db_path: Path) -> None:
    """按真实初始化路径把表建出来（tests.conftest 不是可 import 的模块）。"""
    from sqlalchemy import create_engine
    from sqlalchemy.engine import URL

    from hcis.derived.fts import ensure_fts
    from hcis.domain import models_ext  # noqa: F401  注册附加表
    from hcis.domain.models import Base

    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(URL.create("sqlite", database=str(db_path)), future=True)
    Base.metadata.create_all(engine)
    ensure_fts(engine)
    engine.dispose()


def _make_workspace(tmp_path: Path, db_identity: str | None) -> tuple[Path, dict]:
    """db_identity 传 'marker' 就是"库里 stamped 的正是这个工作区"，
    传 WS_* 常量是人为造异体，传 None 是全新空库（没有 hcis_meta 行）。"""
    root = tmp_path / "身分 工作區"
    mgr = LocalWorkspaceManager(root)
    paths = mgr.create(str(root))
    marker = json.loads((root / "workspace.json").read_text(encoding="utf-8"))
    if db_identity == "marker":
        db_identity = marker["workspace_id"]
    # create() 只建目录与 marker；表必须真建出来，
    # 否则"库里有身份"这一条就不是量测出来的。
    _create_schema(Path(paths.database))
    con = sqlite3.connect(paths.database)
    try:
        if db_identity is not None:
            con.execute("INSERT INTO hcis_meta(key,value) VALUES('workspace_id',?)", (db_identity,))
            con.commit()
    finally:
        con.close()
    return root, {"marker": marker["workspace_id"], "database": paths.database,
                  "components": mgr._marker_components(marker)}


def _client(monkeypatch, tmp_path, pointer_id: str | None, root: Path | None,
            components: dict | None = None) -> TestClient:
    cfg_dir = tmp_path / "cfg"
    cfg_dir.mkdir(exist_ok=True)
    (cfg_dir / "app.json").write_text(json.dumps({
        "schema": 1, "first_run_complete": True,
        "workspace_root": str(root) if root else None,
        "workspace_id": pointer_id, "components": components or {},
        "storage_state": "READY", "last_storage_error": None,
    }), encoding="utf-8")
    monkeypatch.setenv("HCIS_APP_CONFIG_DIR", str(cfg_dir))
    monkeypatch.delenv("HCIS_WORKSPACE_ROOT", raising=False)

    from hcis.api.routes import storage as storage_routes
    from hcis.storage.runtime import StorageRuntime

    rt = StorageRuntime(json.loads((cfg_dir / "app.json").read_text(encoding="utf-8")))
    monkeypatch.setattr(storage_routes, "get_runtime", lambda: rt)
    app = FastAPI()
    app.include_router(storage_routes.router)
    return TestClient(app)


def test_endpoint_three_sources_agree(tmp_path, monkeypatch):
    root, info = _make_workspace(tmp_path, db_identity="marker")
    client = _client(monkeypatch, tmp_path, pointer_id=info["marker"], root=root,
                    components={"database": info["database"]})
    r = client.get("/api/storage/identity")
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["verdict"] == "MEASURED_MATCH", p
    assert p["measured"] == 3 and p["consistent"] is True
    assert p["sources"][2]["evidence"]["integrity_check"] == "ok"
    # 三个来源都带自己的读取证据，不是"我说是就是"
    assert p["sources"][0]["evidence"]["path"].endswith("app.json")
    assert p["sources"][1]["evidence"]["path"].endswith("workspace.json")


def test_endpoint_fresh_database_is_partially_measured(tmp_path, monkeypatch):
    """真实新建库（没有 hcis_meta 行）必须走 HTTP 也报 2/3，不许绿。"""
    root, info = _make_workspace(tmp_path, db_identity=None)
    client = _client(monkeypatch, tmp_path, pointer_id=info["marker"], root=root,
                     components={"database": info["database"]})
    p = client.get("/api/storage/identity").json()
    assert p["verdict"] == "PARTIALLY_MEASURED", p
    assert p["measured"] == 2 and p["expected"] == 3
    assert p["missing"] == ["database_meta"]
    assert p["consistent"] is None
    assert p["may_claim_agreement"] is False
    assert "NOT_YET_CREATED" in str(p["sources"][2]["reason"]) or "读不到" in p["sources"][2]["reason"]


def test_endpoint_serves_another_workspace_db(tmp_path, monkeypatch):
    root, info = _make_workspace(tmp_path, db_identity=WS_B)
    client = _client(monkeypatch, tmp_path, pointer_id=WS_A, root=root,
                     components={"database": info["database"]})
    p = client.get("/api/storage/identity").json()
    assert p["verdict"] == "MEASURED_MISMATCH", p
    assert p["consistent"] is False
    assert p["measured"] == 3


def test_endpoint_no_pointer_file_at_all(tmp_path, monkeypatch):
    """只有 marker 与库（指针根本没有）⇒ 2/3，绝不写"三方一致"。"""
    root, info = _make_workspace(tmp_path, db_identity="marker")
    cfg_dir = tmp_path / "cfg"
    cfg_dir.mkdir(exist_ok=True)  # 空目录：没有 app.json
    monkeypatch.setenv("HCIS_APP_CONFIG_DIR", str(cfg_dir))
    monkeypatch.delenv("HCIS_WORKSPACE_ROOT", raising=False)

    from hcis.api.routes import storage as storage_routes
    from hcis.storage.runtime import StorageRuntime

    rt = StorageRuntime({"first_run_complete": True, "workspace_root": str(root),
                         "workspace_id": None, "components": {"database": info["database"]},
                         "storage_state": "READY"})
    monkeypatch.setattr(storage_routes, "get_runtime", lambda: rt)
    app = FastAPI()
    app.include_router(storage_routes.router)
    p = TestClient(app).get("/api/storage/identity").json()
    assert p["measured"] == 2 and p["verdict"] == "PARTIALLY_MEASURED"
    assert p["missing"] == ["config_pointer"]
    assert "app.json" in p["sources"][0]["reason"]


def test_endpoint_does_not_write_anything(tmp_path, monkeypatch):
    """这条端点是只读的：调用前后 marker 文件与库的字节都不能变。"""
    root, info = _make_workspace(tmp_path, db_identity="marker")
    client = _client(monkeypatch, tmp_path, pointer_id=info["marker"], root=root,
                     components={"database": info["database"]})
    marker_before = (root / "workspace.json").read_bytes()
    db_before = Path(info["database"]).read_bytes()
    client.get("/api/storage/identity")
    assert (root / "workspace.json").read_bytes() == marker_before
    assert Path(info["database"]).read_bytes() == db_before


# ------------------------------------------------- 根与 marker 声明是否同一个地方

def test_root_agreement_matches_for_a_normal_workspace(tmp_path, monkeypatch):
    root, info = _make_workspace(tmp_path, db_identity="marker")
    client = _client(monkeypatch, tmp_path, pointer_id=info["marker"], root=root,
                     components={"database": info["database"]})
    agreement = client.get("/api/storage/identity").json()["root_agreement"]
    assert agreement["status"] == "MATCH", agreement
    assert agreement["counts_as_independent_source"] is False


def test_root_agreement_flags_a_half_relocated_copy(tmp_path, monkeypatch):
    """把副本的 workspace.json 指回"别的目录"，身份 id 仍然全对 ——
    这正是 HCIS_WORKSPACE_ROOT + 复制 marker 会静默打开别人库的形态。"""
    root, info = _make_workspace(tmp_path, db_identity="marker")
    marker_file = root / "workspace.json"
    marker = json.loads(marker_file.read_text(encoding="utf-8"))
    elsewhere = (tmp_path / "另一棵树" / "歷史知識庫 工作區")
    marker["root_path"] = str(elsewhere)
    marker["database_relative_or_absolute_path"] = str(elsewhere.parent / "資料庫" / "hcis.db")
    marker_file.write_text(json.dumps(marker, ensure_ascii=False), encoding="utf-8")

    client = _client(monkeypatch, tmp_path, pointer_id=info["marker"], root=root,
                     components={"database": info["database"]})
    body = client.get("/api/storage/identity").json()
    agreement = body["root_agreement"]
    assert agreement["status"] == "MISMATCH", agreement
    fields = {d["field"] for d in agreement["disagreements"]}
    assert {"root_path", "components_tree"} <= fields, agreement
    assert "另一个目录" in agreement["reason"] or "别人" in agreement["reason"]
    # 关键：两个判定各自独立。身份读数这边看不出问题（读到的 id 全都一致，
    # 或者干脆因为库不在而少一票），只有 root_agreement 会报"根与声明不同"。
    assert body["verdict"] != "MEASURED_MISMATCH", body["verdict"]
    assert body["consistent"] is not False, body["consistent"]


def test_root_agreement_tolerates_the_shipped_sibling_layout(tmp_path, monkeypatch):
    """反向校准：真机 bootstrap 出来的布局是"工作区目录 + 平级的 資料庫/史料庫"，
    组件不在工作区目录之内。早先按"必须落在解析根之内"判，这种**正常**形态会恒红，
    于是这个检查在每个真实工作区上都是 MISMATCH —— 恒红的检查等于没有检查。
    这里把 marker 的组件路径改成平级目录（和 real_workspace 一模一样），必须 MATCH。"""
    container = tmp_path / "real_workspace"          # 真机就是 .runtime/real_workspace
    container.mkdir()
    root, info = _make_workspace(container, db_identity="marker")
    marker_file = root / "workspace.json"
    marker = json.loads(marker_file.read_text(encoding="utf-8"))
    sibling_db = container / "資料庫" / "hcis.db"
    sibling_db.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(info["database"], sibling_db)
    marker["database_relative_or_absolute_path"] = str(sibling_db)
    for key in ("source_vault_path", "derived_path", "cache_path", "logs_path", "backups_path"):
        if marker.get(key):
            target = container / Path(marker[key]).name
            target.mkdir(parents=True, exist_ok=True)
            marker[key] = str(target)
    marker_file.write_text(json.dumps(marker, ensure_ascii=False), encoding="utf-8")

    client = _client(monkeypatch, tmp_path, pointer_id=info["marker"], root=root,
                     components={"database": str(sibling_db)})
    agreement = client.get("/api/storage/identity").json()["root_agreement"]
    assert agreement["status"] == "MATCH", agreement
    assert agreement["disagreements"] == [], agreement
    # 组件确实**不在**工作区目录里：MATCH 不是因为放宽到"什么都不查"
    assert root not in Path(sibling_db).resolve().parents
    assert Path(agreement["declared_components_container"]) == container.resolve()
