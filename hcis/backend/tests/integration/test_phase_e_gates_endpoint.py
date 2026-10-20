"""GET /api/gates（GAP-E9）：三类门禁必须严格分离，且不得继承旧 PASS。

这条端点存在的理由只有一个：过去状态条把"交付构建时写好的 CONDITIONAL PASS"
当成"当前工作区刚验过"显示。所以本文件的重点不是"有没有返回 200"，而是四条
可被反证的关系：

1. workspace_id 不一致时，真实语料 HARD GATE 必须 NOT_MEASURED，且 detail 里
   inherited=False —— 换成一致的 id 必须能变 SUCCEEDED（两侧都测，防止恒假/恒真）。
2. scope=delivery_build 的条目永远不能声明适用于当前工作区。
3. 封条复核是当场算哈希：篡改一个文件必须让 code_lock 变红；一切对得上才绿。
4. 空工作区的语料计数是 0 ⇒ NOT_MEASURED，不是 SUCCEEDED（"零条证据"不能写成通过）。
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

BACKEND = Path(__file__).resolve().parents[2]
if str(BACKEND) not in sys.path:
    sys.path.insert(0, str(BACKEND))

from hcis.api.routes import gates as G  # noqa: E402


class _Borrowed:
    """把测试会话借给路由用，但不让 with 语句把它关掉。"""

    def __init__(self, session):
        self._s = session

    def __enter__(self):
        return self._s

    def __exit__(self, *exc):
        return False


@pytest.fixture
def wired(monkeypatch, session):
    monkeypatch.setattr(G, "new_session", lambda: _Borrowed(session))
    app = FastAPI()
    app.include_router(G.router)
    return TestClient(app), session


def _report(path: Path, workspace_id: str | None, gates: dict | None = None) -> None:
    path.write_text(json.dumps({
        "run_started_at": "2026-10-05T00:00:00+00:00",
        "run_finished_at": "2026-10-05T02:00:00+00:00",
        "storage": {"workspace_id": workspace_id},
        "gate": gates if gates is not None else {"A_real_narrative": {"pass": True},
                                                 "B_real_scan_ocr": {"pass": True}},
        "blockers": [],
    }, ensure_ascii=False), encoding="utf-8")


# ------------------------------------------------------------ 1. 不继承旧 PASS

def test_report_from_other_workspace_is_not_measured(tmp_path, monkeypatch):
    report = tmp_path / "real_run_metrics.json"
    _report(report, "5a901591-old-audit-copy")
    monkeypatch.setenv("HCIS_REAL_RUN_METRICS", str(report))

    gate = G.real_run_report_gate("cdb97444-current-workspace")
    assert gate["status"] == "NOT_MEASURED"
    assert gate["group"] == G.CORPUS
    assert gate["scope"] == "current_workspace"
    assert gate["detail"]["inherited"] is False
    # 报告里那些 pass=true 只能作为"未适用的声明"存在，不能变成状态
    assert gate["detail"]["declared_gates_not_applicable"]["A_real_narrative"] is True
    assert "不一致" in gate["reason"]


def test_report_for_this_workspace_can_go_green(tmp_path, monkeypatch):
    """反向：一致时必须能判绿。只有"永远红"的检查等于没有检查。"""
    report = tmp_path / "real_run_metrics.json"
    _report(report, "here")
    monkeypatch.setenv("HCIS_REAL_RUN_METRICS", str(report))
    gate = G.real_run_report_gate("here")
    assert gate["status"] == "SUCCEEDED"
    assert gate["detail"]["gates"]["B_real_scan_ocr"] is True


def test_failing_gate_in_same_workspace_turns_red(tmp_path, monkeypatch):
    report = tmp_path / "real_run_metrics.json"
    _report(report, "here", {"A_real_narrative": {"pass": True},
                             "K_something": {"pass": False}})
    monkeypatch.setenv("HCIS_REAL_RUN_METRICS", str(report))
    gate = G.real_run_report_gate("here")
    assert gate["status"] == "FAILED"
    assert "K_something" in gate["reason"]


def test_missing_report_is_not_measured(tmp_path, monkeypatch):
    monkeypatch.setenv("HCIS_REAL_RUN_METRICS", str(tmp_path / "nope.json"))
    gate = G.real_run_report_gate("whatever")
    assert gate["status"] == "NOT_MEASURED"


def test_report_shape_is_the_real_one(tmp_path, monkeypatch):
    """按真实 reports/real_run_metrics.json 的形状喂：sources 是逐条来源的**列表**。

    合成夹具当初写成 dict，真实数据一来就在 .get() 上抛 AttributeError（500）。
    这条测试把"形状必须照真实载荷"钉住，两侧都测：list 与 dict 都不许崩。
    """
    report = tmp_path / "real_run_metrics.json"
    report.write_text(json.dumps({
        "run_finished_at": "2026-10-05T02:00:00+00:00",
        "storage": {"workspace_id": "elsewhere", "workspace_root": "D:\\audit_copy\\..."},
        "sources": [{"title": "明季北略/卷01", "role": "narrative",
                     "sha256": "6d" * 32, "source_version_id": "382133d2"}],
        "gate": {"A_real_narrative": {"pass": True, "detail": "7 real narrative sources"}},
        "blockers": [{"where": "ming_household_table", "reason": "no numeric 戶/口 figures"}],
    }, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv("HCIS_REAL_RUN_METRICS", str(report))

    gate = G.real_run_report_gate("here")        # 不一致 → NOT_MEASURED，且不抛
    assert gate["status"] == "NOT_MEASURED"
    assert gate["detail"]["declared_source_count"] == 1
    assert gate["detail"]["provenance_sha256"] is None

    # 换成本来就一致的工作区：走的是另一条分支，同样不许崩
    gate2 = G.real_run_report_gate("elsewhere")
    assert gate2["status"] == "SUCCEEDED"
    assert gate2["detail"]["source_count"] == 1


# ---------------------------------------------- 2/4. 端点整体的分组与口径不变量

def test_endpoint_groups_are_separated(wired, monkeypatch, tmp_path):
    client, _ = wired
    monkeypatch.setenv("HCIS_DELIVERY_ROOT", str(tmp_path))  # 空交付根：什么都读不到
    r = client.get("/api/gates")
    assert r.status_code == 200, r.text
    payload = r.json()
    assert set(payload["groups"]) == {G.RUNTIME, G.CORPUS, G.DELIVERY}
    assert payload["vocabulary"] == sorted(G.STATUSES)

    rows = [e for group in payload["groups"].values() for e in group]
    assert rows, "一个门禁都没有 = 端点是空壳"
    for e in rows:
        assert e["status"] in G.STATUSES, e
        assert e["scope"] in G.SCOPES, e
        assert e["measured_at"], e
        assert e["source"], e
        expected = "delivery_build" if e["group"] == G.DELIVERY else "current_workspace"
        assert e["scope"] == expected, e
        assert e["applies_to_current_workspace"] is (e["group"] != G.DELIVERY), e
    # 空工作区里不该有任何"语料已达标"的绿
    for e in payload["groups"][G.CORPUS]:
        if e["gate"].startswith("corpus_") and isinstance(e["detail"], dict) \
                and e["detail"].get("count") == 0:
            assert e["status"] == "NOT_MEASURED", e


def test_delivery_never_claims_current_workspace(wired, tmp_path, monkeypatch):
    client, _ = wired
    root = tmp_path / "delivery"
    (root / "reports").mkdir(parents=True)
    _report(root / "reports" / "real_run_metrics.json", "elsewhere")
    monkeypatch.setenv("HCIS_DELIVERY_ROOT", str(root))
    monkeypatch.setenv("HCIS_REAL_RUN_METRICS", str(root / "reports" / "real_run_metrics.json"))
    delivery = client.get("/api/gates").json()["groups"][G.DELIVERY]
    assert delivery, "交付组必须有内容（哪怕是读不到）"
    assert all(e["scope"] == "delivery_build" for e in delivery)
    assert all(e["applies_to_current_workspace"] is False for e in delivery)
    # 交付根里啥都没有时，"交付状态未加载"这一侧必须成立，而不是 PASS
    assert {e["gate"]: e["status"] for e in delivery}["build_manifest"] == "NOT_MEASURED"
    assert {e["gate"]: e["status"] for e in delivery}["declared_verdict"] == "NOT_MEASURED"


# ------------------------------------------------------------------- 3. 封条两侧

def _delivery_root(tmp_path, tamper: bool = False) -> Path:
    root = tmp_path / "droot"
    (root / "backend" / "hcis" / "core").mkdir(parents=True)
    (root / "backend" / "hcis" / "domain").mkdir(parents=True)
    f = root / "backend" / "hcis" / "core" / "enums.py"
    f.write_text("class A: pass\n", encoding="utf-8")
    g = root / "backend" / "hcis" / "domain" / "models.py"
    g.write_text("class B: pass\n", encoding="utf-8")
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()  # noqa: E731
    (root / "CODE_LOCK_MANIFEST.json").write_text(json.dumps({
        "lock_version": 2,
        "locked_files": [{"path": "backend/hcis/core/enums.py", "sha256": digest(f)},
                         {"path": "backend/hcis/domain/models.py",
                          "sha256": digest(g) if not tamper else "0" * 64}],
    }), encoding="utf-8")
    return root


def test_code_lock_green_when_hashes_match(tmp_path):
    root = _delivery_root(tmp_path)
    gate = G.code_lock_gate(root / "CODE_LOCK_MANIFEST.json", "note")
    assert gate["status"] == "SUCCEEDED", gate
    assert gate["detail"]["checked"] == 2 and gate["detail"]["drift"] == []


def test_code_lock_red_when_one_file_drifts(tmp_path):
    """差分：清单里改一个哈希就要变红。只会变绿的检查不算检查。"""
    root = _delivery_root(tmp_path, tamper=True)
    gate = G.code_lock_gate(root / "CODE_LOCK_MANIFEST.json", "note")
    assert gate["status"] == "FAILED"
    assert any("models.py" in d for d in gate["detail"]["drift"])


def test_code_lock_absent_files_are_not_measured(tmp_path):
    root = _delivery_root(tmp_path)
    (root / "backend" / "hcis" / "domain" / "models.py").unlink()
    gate = G.code_lock_gate(root / "CODE_LOCK_MANIFEST.json", "note")
    assert gate["status"] == "NOT_MEASURED"
    assert gate["detail"]["absent"] == ["backend/hcis/domain/models.py"]


def test_code_lock_unrecognised_shape_is_not_guessed(tmp_path):
    p = tmp_path / "CODE_LOCK_MANIFEST.json"
    p.write_text(json.dumps({"lock_version": 2, "note": "没有逐文件条目"}), encoding="utf-8")
    gate = G.code_lock_gate(p, "note")
    assert gate["status"] == "NOT_MEASURED"


# ------------------------------------------------------------ 状态词表是硬约束

def test_out_of_vocabulary_status_is_rejected():
    with pytest.raises(ValueError, match="GATE_STATUS_IN_VOCABULARY|GATE_STATUS_NOT_IN_VOCABULARY"):
        G._entry("x", "PASS", group=G.RUNTIME, source="s")
    with pytest.raises(ValueError):
        G._entry("x", "CONDITIONAL PASS", group=G.DELIVERY, source="s")


def test_delivery_group_scope_is_forced(tmp_path):
    """交付组里哪怕手滑传了别的 group，也必须是 delivery_build 口径。"""
    root = _delivery_root(tmp_path)
    gate = G.code_lock_gate(root / "CODE_LOCK_MANIFEST.json", "note")
    assert gate["group"] == G.DELIVERY and gate["scope"] == "delivery_build"


# ---------------------------------------------------------------- 安装包的哈希

def test_installer_verified_by_actual_bytes(tmp_path, monkeypatch):
    root = _delivery_root(tmp_path)
    installer = root / "HCIS_0.2.0_x64-setup.exe"
    installer.write_bytes(b"MZ" + b"\x00" * 40)
    actual = hashlib.sha256(installer.read_bytes()).hexdigest()
    manifest = {"artifacts": {"windows_installers": [installer.name],
                              "windows_installers_detail": [
                                  {"name": installer.name, "sha256": actual}]}}
    gate = G.installer_gate(root, manifest, "note")
    assert gate["status"] == "SUCCEEDED", gate

    manifest["artifacts"]["windows_installers_detail"][0]["sha256"] = "f" * 64
    assert G.installer_gate(root, manifest, "note")["status"] == "FAILED"


def test_installer_declared_but_absent(tmp_path):
    root = _delivery_root(tmp_path)
    manifest = {"artifacts": {"windows_installers": ["HCIS_setup.exe"],
                              "windows_installers_detail": []}}
    gate = G.installer_gate(root, manifest, "note")
    assert gate["status"] == "NOT_MEASURED"
    assert gate["detail"]["declared_without_file"] == ["HCIS_setup.exe"]


# ------------------------------------------------------------------ 审计结论透传

def test_verdict_is_reported_as_declaration_only(tmp_path):
    root = _delivery_root(tmp_path)
    (root / "SELF_AUDIT_REPORT.md").write_text(
        "# 报告\n\n**结论：CONDITIONAL PASS —— 不是无条件 PASS。**\n", encoding="utf-8")
    gate = G.verdict_gate(root, "note")
    assert gate["status"] == "SUCCEEDED"          # 只代表"读到了声明"
    assert gate["detail"]["declared_verdict"] == "CONDITIONAL PASS"
    assert gate["applies_to_current_workspace"] is False
    assert "只代表读到了声明" in gate["reason"]


def test_verdict_missing_report_is_not_measured(tmp_path):
    gate = G.verdict_gate(tmp_path, "note")
    assert gate["status"] == "NOT_MEASURED"


def test_adapters_gate_measures_instead_of_always_import_error():
    """§2 的这条门禁曾经恒红：它从 hcis.adapters.registry 里 import 一个名叫
    health_all 的模块函数，而 health_all 实际是 AdapterRegistry 的方法 ⇒ 每次
    ImportError，任何部署都只会显示"降级"。恒红的量具量不到任何东西，
    这里把它钉成可反证的关系：必须真读到组件表，且状态与表内 READY 数量互证。
    """
    rows = G.runtime_gates()
    row = next(r for r in rows if r["gate"] == "adapters")
    assert row["status"] != "FAILED", row
    assert "ImportError" not in (row.get("reason") or ""), row
    components = (row.get("detail") or {}).get("components") or {}
    assert components, "health_all 必须真返回组件表，空表要显名 NOT_MEASURED"
    ready = [k for k, v in components.items() if str(v.get("status")).upper() == "READY"]
    if len(ready) == len(components):
        assert row["status"] == "SUCCEEDED", row
    else:
        assert row["status"] == "DEGRADED", row
        assert f"{len(components) - len(ready)}/{len(components)}" in (row.get("reason") or ""), row
    # 别把状态词表写死成我 grep 到的那两个：本机实测还有 DEGRADED / RESOURCES_MISSING。
    # 能被证明的关系只有"READY 之外都算未就绪，且 reason 里的分子=未就绪数"，上面已互证。
    assert all(str(v.get("status") or "").isupper() and v.get("status") for v in components.values()), \
        sorted(str(v.get("status")) for v in components.values())
