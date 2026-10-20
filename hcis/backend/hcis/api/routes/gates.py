"""GET /api/gates —— 三类门禁严格分离（GAP-E9，Level B 只读）。

为什么要有这个端点：状态条过去把"交付构建时的判定"（SELF_AUDIT / BUILD_MANIFEST
里写好的 CONDITIONAL PASS）当成"当前工作区的实时状态"显示，读者据此以为本机
库刚验过一遍。这里用机械口径把三件事拆开：

* runtime          —— 本进程此刻可测的：工作区、库、模块挂载、适配器、作业队列。
* research_corpus  —— 当前工作区里真实语料的落地程度；A–K 那份 HARD GATE 报告
                       **只有在它记录的 workspace_id 与本工作区一致时**才作数，
                       否则一律 NOT_MEASURED，绝不继承旧 PASS。
* delivery         —— 交付构建的证据（清单、代码封条、安装包、审计结论）。
                       scope 恒为 delivery_build 且 applies_to_current_workspace=False，
                       读不到就 NOT_MEASURED，前端显示"交付状态未加载"。

只读、不改任何领域语义、不写库。缺外部条件时报 BLOCKED_EXTERNAL，缺证据时报
NOT_MEASURED —— 都不写成 PASS。
"""
from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from fastapi import APIRouter
from sqlalchemy import func, select

# 放在模块层：测试要把会话换成一个真实的临时库会话，函数内的局部 import
# 会让那个替换打不到这里（猴补丁实例方法等于没测，这是同一类坑）。
from hcis.core.db import new_session

router = APIRouter(prefix="/api", tags=["gates"])

STATUSES = {"SUCCEEDED", "DEGRADED", "FAILED", "NOT_MEASURED", "BLOCKED_EXTERNAL"}
SCOPES = {"current_workspace", "delivery_build"}

RUNTIME, CORPUS, DELIVERY = "runtime", "research_corpus", "delivery"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _entry(name: str, status: str, *, group: str, source: str, reason: str | None = None,
           measured_at: str | None = None, detail: Any = None) -> dict[str, Any]:
    if status not in STATUSES:
        raise ValueError(f"GATE_STATUS_NOT_IN_VOCABULARY:{status}")
    scope = "delivery_build" if group == DELIVERY else "current_workspace"
    return {"gate": name, "status": status, "group": group, "source": source,
            "scope": scope, "measured_at": measured_at or _now(),
            "applies_to_current_workspace": scope == "current_workspace",
            "reason": reason, "detail": detail}


def _repo_root() -> Path:
    """交付树的根：hcis/backend/hcis/api/routes/gates.py 往上到 hcis/。

    backend/hcis/api/routes/gates.py → parents[0]=routes, 1=api, 2=hcis(包),
    3=backend, 4=hcis(交付根)。打包成 exe 后这条路径不存在，
    各检查会各自 NOT_MEASURED，而不是猜一个。
    """
    return Path(__file__).resolve().parents[4]


# --------------------------------------------------------------------- runtime

def runtime_gates() -> list[dict[str, Any]]:
    from hcis.storage.runtime import get_runtime

    out: list[dict[str, Any]] = []
    started = time.monotonic()
    try:
        st = get_runtime().status()
    except Exception as exc:  # noqa: BLE001 —— 存储层自己炸了也要报，不能 500
        return [_entry("storage_ready", "FAILED", group=RUNTIME, source="storage.runtime",
                       reason=f"{type(exc).__name__}: {str(exc)[:160]}")]
    state = st.get("state")
    if state == "READY":
        storage_status, storage_reason = "SUCCEEDED", None
    elif state in ("NOT_INITIALIZED", "READY_FOR_INITIALIZATION"):
        storage_status, storage_reason = "NOT_MEASURED", f"工作区状态 {state}，尚未完成初始化"
    else:
        storage_status, storage_reason = "FAILED", ",".join(st.get("problems") or []) or state
    out.append(_entry("storage_ready", storage_status, group=RUNTIME, source="storage.runtime",
                      reason=storage_reason,
                      detail={"workspace_id": st.get("workspace_id"), "state": state,
                              "warnings": st.get("warnings") or [],
                              "free_bytes": st.get("free_bytes")}))

    # 库：只读地开一次连接数表，能连上且有表才算 SUCCEEDED
    db = st.get("components", {}).get("database") if isinstance(st.get("components"), dict) else None
    if not db:
        out.append(_entry("database_readable", "NOT_MEASURED", group=RUNTIME,
                          source="storage.runtime", reason="工作区未解析出数据库路径"))
    else:
        # 路径本身不合法时也必须"报成没量到"，不是把 500 抛给调用方。
        # 起因（Phase F §F13-A 实测）：工作区根被写成相对路径时 `Path(db).as_uri()`
        # 抛 ValueError，而下面只接 sqlite3.Error ⇒ /api/gates 整个端点 500，
        # 空工作区的每一屏都吃到 console error。门禁自己的崩溃绝不能长得像"检查通过"。
        if not Path(str(db)).is_absolute():
            out.append(_entry("database_readable", "NOT_MEASURED", group=RUNTIME,
                              source="storage.runtime",
                              reason=f"数据库路径不是绝对路径，无法只读打开：{db}",
                              detail={"database": db, "code": "PATH_NOT_ABSOLUTE"}))
        else:
            try:
                uri = Path(db).as_uri() + "?mode=ro"
                con = sqlite3.connect(uri, uri=True)
                try:
                    tables = con.execute(
                        "select count(*) from sqlite_master where type='table'").fetchone()[0]
                    con.execute("select 1").fetchone()
                finally:
                    con.close()
                out.append(_entry("database_readable", "SUCCEEDED" if tables else "DEGRADED",
                                  group=RUNTIME, source="sqlite(ro)",
                                  reason=None if tables else "库里一张表都没有（全新工作区）",
                                  detail={"database": db, "table_count": tables}))
            except sqlite3.Error as exc:
                out.append(_entry("database_readable", "FAILED", group=RUNTIME, source="sqlite(ro)",
                                  reason=f"{type(exc).__name__}: {str(exc)[:160]}",
                                  detail={"database": db}))
            except (ValueError, OSError) as exc:
                out.append(_entry("database_readable", "NOT_MEASURED", group=RUNTIME,
                                  source="sqlite(ro)",
                                  reason=f"路径打不开：{type(exc).__name__}: {str(exc)[:160]}",
                                  detail={"database": db}))

    try:
        import hcis.main as main_module
        modules = getattr(main_module, "OPTIONAL_STATUS", {})
        missing = {k: v.get("reason") for k, v in modules.items() if not v.get("mounted")}
        out.append(_entry("optional_routers", "DEGRADED" if missing else "SUCCEEDED",
                          group=RUNTIME, source="hcis.main.OPTIONAL_STATUS",
                          reason=("未挂载：" + "、".join(sorted(missing))) if missing else None,
                          detail=modules))
    except Exception as exc:  # noqa: BLE001 —— 读自身模块状态失败也要显名
        out.append(_entry("optional_routers", "NOT_MEASURED", group=RUNTIME,
                          source="hcis.main.OPTIONAL_STATUS",
                          reason=f"{type(exc).__name__}: {str(exc)[:160]}"))

    adapters: dict[str, Any]
    try:
        # `health_all` 是 AdapterRegistry 的**方法**，不是模块函数：先前写成
        # `from ... import health_all` 每次必然 ImportError，于是这条门禁在任何
        # 部署里都只可能亮"降级"——一个恒红的量具量不到任何东西。
        from hcis.adapters.registry import get_registry
        payload = get_registry().health_all()
        components = payload.get("components") or {}
        # 状态词表只有两个值：READY / UNAVAILABLE（registry.py:170,175,187）
        bad = sorted(k for k, v in components.items()
                     if str(v.get("status")).upper() != "READY")
        if not components:
            out.append(_entry("adapters", "NOT_MEASURED", group=RUNTIME,
                              source="hcis.adapters.registry.AdapterRegistry.health_all",
                              reason="注册表里没有可比对的组件条目", detail=payload))
        else:
            out.append(_entry("adapters", "DEGRADED" if bad else "SUCCEEDED", group=RUNTIME,
                              source="hcis.adapters.registry.AdapterRegistry.health_all",
                              reason=(f"未就绪 {len(bad)}/{len(components)}：" + "、".join(bad[:8]))
                                     if bad else f"{len(components)} 个组件全部 READY",
                              detail=payload))
    except Exception as exc:  # noqa: BLE001 —— 量具自己坏了要亮红，不能记成"降级"
        out.append(_entry("adapters", "FAILED", group=RUNTIME,
                          source="hcis.adapters.registry.AdapterRegistry.health_all",
                          reason=f"{type(exc).__name__}: {str(exc)[:160]}"))

    # 作业队列
    try:
        from hcis.domain.models import Job

        with new_session() as s:
            rows = s.execute(select(Job.status, func.count()).group_by(Job.status)).all()
        counts = {str(r[0]): int(r[1]) for r in rows}
        active = counts.get("RUNNING", 0) + counts.get("QUEUED", 0)
        out.append(_entry("job_queue", "SUCCEEDED", group=RUNTIME, source="hcis.domain.models.Job",
                          reason=f"活跃作业 {active} 条" if active else None,
                          detail={"by_status": counts,
                                  "drained_in_ms": round((time.monotonic() - started) * 1000)}))
    except Exception as exc:  # noqa: BLE001
        out.append(_entry("job_queue", "NOT_MEASURED", group=RUNTIME,
                          source="hcis.domain.models.Job",
                          reason=f"{type(exc).__name__}: {str(exc)[:160]}"))

    out.append(_entry("model_runtime", "NOT_MEASURED", group=RUNTIME,
                      source="(none)", measured_at=_now(),
                      reason="本请求不做外部探测：模型服务可达性由 /model-control/* 与 "
                             "GET /api/system/modules 的实测结果给出，不在门禁里凭空判在线"))
    return out


# --------------------------------------------------------------- research corpus

def corpus_gates(workspace_id: str | None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    tables = [("corpus_sources", "SourceVersion"), ("corpus_claims", "Claim"),
              ("corpus_evidence", "Evidence"), ("corpus_fact_candidates", "FactCandidate"),
              ("corpus_observations", "Observation"), ("corpus_research_runs", "ResearchRun")]
    try:
        from hcis.core.db import new_session
        import hcis.domain.models as m

        with new_session() as s:
            for name, cls in tables:
                count = int(s.scalar(select(func.count()).select_from(getattr(m, cls))) or 0)
                out.append(_entry(name, "SUCCEEDED" if count else "NOT_MEASURED", group=CORPUS,
                                  source=f"hcis.domain.models.{cls}",
                                  reason=None if count else "当前工作区里没有该类对象",
                                  detail={"count": count}))
    except Exception as exc:  # noqa: BLE001
        out.append(_entry("corpus_inventory", "NOT_MEASURED", group=CORPUS, source="hcis.core.db",
                          reason=f"{type(exc).__name__}: {str(exc)[:160]}"))
        return out

    out.append(real_run_report_gate(workspace_id))
    return out


def real_run_report_gate(workspace_id: str | None) -> dict[str, Any]:
    """真实语料 HARD GATE 报告：只有报告里的 workspace_id 与本工作区一致才作数。

    这是这条门禁的全部意义。旧实现把 reports/real_run_metrics.json 的
    REAL_CORPUS_CORE=PASS 直接搬到当前工作区展示，而那份报告其实是在
    *另一个*（审计副本）工作区跑出来的。
    """
    path = Path(os.environ.get("HCIS_REAL_RUN_METRICS") or
                (_repo_root() / "reports" / "real_run_metrics.json"))
    if not path.is_file():
        return _entry("real_run_gate_report", "NOT_MEASURED", group=CORPUS,
                      source=str(path), reason="找不到真实语料运行报告，无法声称语料门禁已过")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        return _entry("real_run_gate_report", "FAILED", group=CORPUS, source=str(path),
                      reason=f"报告读不出来：{type(exc).__name__}: {str(exc)[:140]}")
    recorded = (data.get("storage") or {}).get("workspace_id")
    gates = data.get("gate") or {}
    declared = {k: bool(v.get("pass")) for k, v in gates.items() if isinstance(v, dict)}
    # 报告里的 sources 是逐条来源的列表；provenance 只在它真是 dict 时才取
    src = data.get("sources")
    provenance = src.get("provenance_sha256") if isinstance(src, dict) else None
    source_count = len(src) if isinstance(src, list) else None
    if not recorded or recorded != workspace_id:
        return _entry("real_run_gate_report", "NOT_MEASURED", group=CORPUS, source=str(path),
                      measured_at=data.get("run_finished_at") or _now(),
                      reason=(f"报告记录的工作区 workspace_id={recorded or '未知'} 与当前工作区 "
                              f"{workspace_id or '未知'} 不一致 ⇒ 不继承其判定"
                              f"（该报告声明的 {len(declared)} 项 gate 未在当前工作区重跑）"),
                      detail={"report_workspace_id": recorded, "current_workspace_id": workspace_id,
                              "inherited": False, "declared_gates_not_applicable": declared,
                              "declared_source_count": source_count,
                              "provenance_sha256": provenance})
    failed = sorted(k for k, v in declared.items() if not v)
    return _entry("real_run_gate_report", "FAILED" if failed else "SUCCEEDED", group=CORPUS,
                  source=str(path), measured_at=data.get("run_finished_at") or _now(),
                  reason=("本报告确实在当前工作区跑出：" + "、".join(failed) + " 判红") if failed
                  else None,
                  detail={"report_workspace_id": recorded, "gates": declared,
                          "source_count": source_count, "provenance_sha256": provenance,
                          "blockers": data.get("blockers") or []})


# -------------------------------------------------------------------- delivery

def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for block in iter(lambda: fh.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def delivery_gates() -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    root = Path(os.environ.get("HCIS_DELIVERY_ROOT") or _repo_root())
    note = "交付构建证据，scope=delivery_build；不是当前工作区的实时测量"

    manifest = root / "BUILD_MANIFEST.json"
    if manifest.is_file():
        try:
            data = json.loads(manifest.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            out.append(_entry("build_manifest", "FAILED", group=DELIVERY, source=str(manifest),
                              reason=f"{type(exc).__name__}: {str(exc)[:140]}"))
            return out
        gen = data.get("generated_at")
        out.append(_entry("build_manifest", "SUCCEEDED", group=DELIVERY, source=str(manifest),
                          measured_at=gen, reason=note,
                          detail={"repository_root": data.get("repository_root"),
                                  "versions": data.get("versions"),
                                  "source_inventory": data.get("source_inventory"),
                                  "as_of": gen}))
        lock = data.get("code_lock") or {}
        lock_path = root / (lock.get("manifest") or "CODE_LOCK_MANIFEST.json")
        out.append(code_lock_gate(lock_path, note))
        out.append(installer_gate(root, data, note))
        out.append(verdict_gate(root, note))
    else:
        out.append(_entry("build_manifest", "NOT_MEASURED", group=DELIVERY, source=str(manifest),
                          reason=f"本部署里读不到交付清单 ⇒ 交付状态未加载。{note}"))
        out.append(_entry("code_lock", "NOT_MEASURED", group=DELIVERY, source="(manifest missing)",
                          reason="无法复核封条：本部署不含交付树。" + note))
        out.append(_entry("installer_artifact", "NOT_MEASURED", group=DELIVERY,
                          source="(manifest missing)", reason=note))
        out.append(_entry("declared_verdict", "NOT_MEASURED", group=DELIVERY,
                          source="(manifest missing)", reason="交付状态未加载。" + note))
    return out


def code_lock_gate(lock_path: Path, note: str) -> dict[str, Any]:
    """复核是当场算的：按清单逐个重sha256，不读旧报告里的 PASS。"""
    if not lock_path.is_file():
        return _entry("code_lock", "NOT_MEASURED", group=DELIVERY, source=str(lock_path),
                      reason="封条清单不在本部署中，无法复核。" + note)
    try:
        entries = json.loads(lock_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as exc:
        return _entry("code_lock", "FAILED", group=DELIVERY, source=str(lock_path),
                      reason=f"清单读不出来：{type(exc).__name__}")
    files = entries.get("locked_files")
    if not isinstance(files, list) or not files:
        return _entry("code_lock", "NOT_MEASURED", group=DELIVERY, source=str(lock_path),
                      reason="清单里没有 locked_files 逐文件条目（形状不认识），不猜测其结论")
    base = lock_path.parent
    drift, absent, checked = [], [], 0
    for item in files:
        rel, want = item.get("path"), item.get("sha256")
        if not rel or not want:
            continue
        target = base / rel
        if not target.is_file():
            absent.append(rel)
            continue
        checked += 1
        if _sha256(target) != want:
            drift.append(rel)
    if drift:
        status, reason = "FAILED", f"Level-A 文件与封条不一致：{drift[:6]}"
    elif absent:
        status, reason = "NOT_MEASURED", f"清单中 {len(absent)} 个文件不在本部署内，未复核"
    else:
        status, reason = "SUCCEEDED", None
    return _entry("code_lock", status, group=DELIVERY, source=str(lock_path), reason=reason,
                  detail={"checked": checked, "declared": len(files), "drift": drift,
                          "absent": absent[:10], "note": note})


def installer_gate(root: Path, manifest: dict, note: str) -> dict[str, Any]:
    arts = (manifest.get("artifacts") or {})
    names = arts.get("windows_installers") or []
    details = arts.get("windows_installers_detail") or []
    found = []
    for d in details:
        name, want = d.get("name"), d.get("sha256")
        if not name or not want:
            continue
        matches = [p for p in root.rglob(name) if p.is_file()]
        if not matches:
            found.append({"name": name, "present": False})
            continue
        actual = _sha256(matches[0])
        found.append({"name": name, "present": True, "path": str(matches[0]),
                      "bytes": matches[0].stat().st_size,
                      "declared_sha256": want, "actual_sha256": actual,
                      "match": actual == want})
    declared_only = [n for n in names if n not in {f.get("name") for f in found}]
    if not found:
        return _entry("installer_artifact", "NOT_MEASURED", group=DELIVERY,
                      source=str(root),
                      reason=f"声明的安装包一个都不在本部署中（{declared_only}）。{note}",
                      detail={"checked": [], "declared_without_file": declared_only, "note": note})
    bad = [f for f in found if not f.get("match")]
    return _entry("installer_artifact", "FAILED" if bad else "SUCCEEDED", group=DELIVERY,
                  source=str(root), reason=("安装包哈希对不上：" + "、".join(
                      str(f.get("name")) for f in bad)) if bad else None,
                  detail={"checked": found, "declared_without_file": declared_only, "note": note})


def verdict_gate(root: Path, note: str) -> dict[str, Any]:
    """把审计报告里"声明的结论"原样搬出来，并标清它属于交付构建。

    这条的 status 只表示"读到了声明"，绝不表示当前工作区满足它。
    """
    report = root / "SELF_AUDIT_REPORT.md"
    if not report.is_file():
        return _entry("declared_verdict", "NOT_MEASURED", group=DELIVERY, source=str(report),
                      reason="交付状态未加载：本部署里没有审计报告。" + note)
    text = report.read_text(encoding="utf-8", errors="replace")
    verdict = None
    for line in text.splitlines():
        if "结论" in line:
            for token in ("CONDITIONAL PASS", "NOT READY", "READY", "PASS", "FAIL"):
                if token in line:
                    verdict = token
                    break
        if verdict:
            break
    if not verdict:
        return _entry("declared_verdict", "NOT_MEASURED", group=DELIVERY, source=str(report),
                      reason="读到了报告但没能定位其结论行，不代它声称任何状态")
    return _entry("declared_verdict", "SUCCEEDED", group=DELIVERY, source=str(report),
                  reason=f"报告声明的结论 = {verdict}；这条只代表读到了声明。{note}",
                  detail={"declared_verdict": verdict, "report_bytes": report.stat().st_size})


# ---------------------------------------------------------------------- 汇总

def build_report() -> dict[str, Any]:
    from hcis.storage.runtime import get_runtime

    workspace_id = None
    try:
        workspace_id = get_runtime().status().get("workspace_id")
    except Exception:  # noqa: BLE001 —— 拿不到就带着 None 报告，各检查自己会 NOT_MEASURED
        pass
    runtime = runtime_gates()
    corpus = corpus_gates(workspace_id)
    delivery = delivery_gates()
    groups = {RUNTIME: runtime, CORPUS: corpus, DELIVERY: delivery}
    counts = {g: {s: sum(1 for e in rows if e["status"] == s) for s in STATUSES}
              for g, rows in groups.items()}
    return {"workspace_id": workspace_id, "measured_at": _now(),
            "vocabulary": sorted(STATUSES), "scopes": sorted(SCOPES),
            "groups": groups, "counts": counts,
            "semantics": {
                "runtime": "本进程当前工作区的实时测量",
                "research_corpus": "当前工作区真实语料的落地情况；跨工作区的报告一律不作数",
                "delivery": "交付构建证据，applies_to_current_workspace 恒为 false",
            },
            "no_inheritance": "任何 scope=delivery_build 的判定都不得当作当前工作区已通过"}


@router.get("/gates")
def gates():
    """三类门禁的状态清单（只读）。见模块 docstring 的口径。"""
    return build_report()
