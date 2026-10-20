"""Workspace and storage endpoints (docs/03, Gate G1)."""
from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from hcis.core.settings import settings
from hcis.storage.runtime import get_runtime
from hcis.storage.workspace import LocalWorkspaceManager, StorageUnavailableError

router = APIRouter(prefix="/api", tags=["storage"])


class InitializeRequest(BaseModel):
    root: str
    components: dict[str, str] | None = None


class LocateRequest(BaseModel):
    root: str


class ComponentRequest(BaseModel):
    component: str = Field(pattern="^(database|source_vault|derived|cache|logs|backups)$")
    path: str
    mode: str = "regenerate"


class RestoreRequest(BaseModel):
    backup_path: str


@router.get("/storage/status")
def storage_status():
    return get_runtime().status()


@router.get("/storage/identity")
def storage_identity():
    """工作区身份三方核验（只读，Phase E §3）。判定口径见 hcis/storage/identity.py。

    只读现有状态：指针文件、workspace.json、库里 hcis_meta.workspace_id。
    不新建库、不修 marker、不写任何文件。
    """
    import os
    from datetime import datetime, timezone

    from hcis.storage import app_config
    from hcis.storage.identity import failed_row, source_row, summarize

    runtime = get_runtime()
    measured_at = datetime.now(timezone.utc).isoformat(timespec="seconds")

    # 1) 配置指针：app.json 里记的 workspace_id。env 覆盖（HCIS_WORKSPACE_ROOT）
    #    会让"根"有值但"指针身份"根本没有 —— 那就是一项没量到，不能拿解析结果冒充。
    pointer_path = Path(app_config.config_path())
    pointer_overridden = bool(os.environ.get("HCIS_WORKSPACE_ROOT"))
    try:
        pointer_cfg = app_config.load()
        pointer_id = pointer_cfg.get("workspace_id")
        pointer_reason = (None if pointer_id else
                          (f"指针文件不存在（{pointer_path}），且工作区根来自 "
                           f"HCIS_WORKSPACE_ROOT 覆盖 ⇒ 指针侧没有身份记录"
                           if pointer_overridden else
                           f"指针文件里 workspace_id 为空（{pointer_path}）"))
        pointer_row = source_row("config_pointer", pointer_id, reason=pointer_reason,
                                 evidence={"path": str(pointer_path),
                                           "file_present": pointer_path.is_file(),
                                           "env_root_override": pointer_overridden,
                                           "pointer_root": pointer_cfg.get("workspace_root")})
    except Exception as exc:  # noqa: BLE001 —— 指针坏了要看得见，不是"没读到"
        pointer_row = failed_row("config_pointer", f"{type(exc).__name__}: {str(exc)[:160]}",
                                 {"path": str(pointer_path)})

    # 2) marker + 3) 库内身份：都从 workspace 目录自身读，verify() 已把两者都算出来
    root = runtime.config.get("workspace_root")
    marker_file = Path(root) / "workspace.json" if root else None
    marker_row = source_row("workspace_marker", None,
                            reason="还没有解析到工作区根，marker 无从读取", evidence={})
    db_row = source_row("database_meta", None,
                        reason="工作区未解析，库路径未知 ⇒ 未量测", evidence={})
    verify_info: dict = {}
    if marker_file and marker_file.is_file():
        try:
            v = LocalWorkspaceManager(root).verify(None, None)
            verify_info = {"db_state": v.get("db_state"), "db_integrity": v.get("db_integrity"),
                           "storage_status": v.get("status"), "problems": v.get("problems") or [],
                           "database": (v.get("paths") or {}).get("database")}
            marker_row = source_row("workspace_marker", (v.get("workspace") or {}).get("workspace_id"),
                                    reason=None if (v.get("workspace") or {}).get("workspace_id")
                                    else "workspace.json 里没有 workspace_id",
                                    evidence={"path": str(marker_file),
                                              "created_at": (v.get("workspace") or {}).get("created_at")})
            db_row = source_row("database_meta", v.get("db_workspace_id"),
                                reason=(None if v.get("db_workspace_id") else
                                        f"库里读不到 hcis_meta.workspace_id（db_state="
                                        f"{verify_info.get('db_state')}）"),
                                evidence={"database": verify_info.get("database"),
                                          "db_state": verify_info.get("db_state"),
                                          "integrity_check": verify_info.get("db_integrity")})
        except Exception as exc:  # noqa: BLE001 —— marker/库读不动时逐项标 FAILED，不整体 500
            detail = f"{type(exc).__name__}: {str(exc)[:160]}"
            if marker_row["status"] == "NOT_MEASURED":
                marker_row = failed_row("workspace_marker", detail, {"path": str(marker_file)})
            db_row = failed_row("database_meta", detail, {"database": verify_info.get("database")})
    elif marker_file:
        marker_row = source_row("workspace_marker", None,
                                reason=f"marker 不存在（{marker_file}）",
                                evidence={"path": str(marker_file)})

    rows = [pointer_row, marker_row, db_row]
    status = runtime.status()
    runtime_block = {"state": status.get("state"), "workspace_id": status.get("workspace_id"),
                     "workspace_root": status.get("workspace_root"),
                     "derived_from": "workspace_marker",
                     "counts_as_independent_source": False,
                     "note": "runtime 的身份是 marker 的投影，再算一票会让 2/3 看起来像 3/3"}
    payload = summarize(rows, runtime=runtime_block, measured_at=measured_at)
    payload["storage_state"] = status.get("state")
    payload["root_agreement"] = _root_agreement(root, marker_file, status)
    return payload


def _root_agreement(resolved_root: str | None, marker_file: Path | None, status: dict) -> dict:
    """解析出来的根，与 marker 自己声明的根/组件路径，是不是同一个地方。

    三个 workspace_id 相同并不代表安全：HCIS_WORKSPACE_ROOT 指到副本目录、
    而副本里的 workspace.json 仍写着原树的绝对路径时，进程会照原树的路径去开
    **别人的库**，身份检查却全绿。这一项就是把那种"根与组件不一致"单独量出来。
    """
    if not marker_file or not marker_file.is_file() or not resolved_root:
        return {"status": "NOT_MEASURED", "reason": "marker 或解析根缺失，无从比对",
                "resolved_root": resolved_root, "declared_root": None, "disagreements": []}
    declared = LocalWorkspaceManager(marker_file.parent).read_marker(marker_file)
    resolved_norm = Path(resolved_root).resolve()
    declared_norm = Path(str(declared.get("root_path") or "")).resolve() if declared.get("root_path") else None
    declared_dirs: list[Path] = []
    container: Path | None = None
    for field in ("database_relative_or_absolute_path", "source_vault_path", "derived_path",
                  "cache_path", "logs_path", "backups_path"):
        value = declared.get(field)
        if value:
            declared_dirs.append(Path(str(value)).resolve())
    served_db = (status.get("components") or {}).get("database")
    if served_db:
        declared_dirs.append(Path(str(served_db)).resolve())
    disagreements: list[dict] = []
    if declared_norm is not None and declared_norm != resolved_norm:
        disagreements.append({"field": "root_path", "declared": str(declared_norm),
                              "resolved": str(resolved_norm)})
    # 组件路径**允许**与 workspace 目录平级：`LocalWorkspaceManager` 的类注释就写着
    # "Component paths may live elsewhere"，而真机 bootstrap 出来的形状正是
    # `real_workspace/歷史知識庫 工作區` + 兄弟目录 `real_workspace/資料庫`。
    # 早先按"必须落在解析根之内"判，两个正常实例一律 MISMATCH —— 恒红的检查等于没有检查。
    # 现在逐条判"是不是同一棵树"：要么嵌在解析根里（exe 自带的 runtime/workspace 形状），
    # 要么和解析根一起挂在 marker 自己那个根的父目录下（真机的兄弟目录形状）。
    # 半搬迁副本里 marker 仍写着原树绝对路径时两者都不成立，才会红。
    sibling_container = declared_norm.parent if declared_norm is not None else None
    for target in declared_dirs:
        nested = (resolved_norm == target or resolved_norm in target.parents
                  or target in resolved_norm.parents)
        if not nested and sibling_container is not None:
            nested = (sibling_container in resolved_norm.parents
                      and sibling_container in target.parents)
        if not nested:
            disagreements.append({"field": "components_tree", "declared": str(target),
                                  "resolved_root": str(resolved_norm),
                                  "cross_tree": True})
    return {"status": "MATCH" if not disagreements else "MISMATCH",
            "resolved_root": str(resolved_norm),
            "declared_root": str(declared_norm) if declared_norm else None,
            "declared_components_container": str(sibling_container) if sibling_container else None,
            "disagreements": disagreements[:12],
            "reason": (None if not disagreements else
                       "marker 声明的路径落在解析根所在的那棵树之外 ⇒ 进程可能正在用另一个目录/另一份工作区的服务"),
            "counts_as_independent_source": False}


@router.post("/workspace/initialize")
def initialize(request: InitializeRequest):
    try:
        res = get_runtime().initialize(request.root, request.components)
    except StorageUnavailableError as exc:
        raise HTTPException(503, detail={"code": "STORAGE_UNAVAILABLE", **exc.detail}) from exc
    from hcis.core.db import init_db
    info = init_db()
    return {"state": res.state, "workspace_id": res.workspace_id, "paths": info["database"],
            "tables": info["table_count"], "status": get_runtime().status()}


@router.post("/workspace/locate")
def locate(request: LocateRequest):
    try:
        res = get_runtime().locate_existing(request.root)
    except StorageUnavailableError as exc:
        raise HTTPException(503, detail={"code": "STORAGE_UNAVAILABLE", **exc.detail}) from exc
    return {"state": res.state, "workspace_id": res.workspace_id, "problems": res.problems,
            "status": get_runtime().status()}


@router.post("/workspace/component")
def set_component(request: ComponentRequest):
    runtime = get_runtime()
    try:
        if request.component == "database":
            res = runtime.require()
            manager = LocalWorkspaceManager(res.paths.root)
            from hcis.core.db import dispose_for_relocation
            dispose_for_relocation()
            outcome = manager.relocate_database(request.path, pause_jobs=runtime.pause_jobs,
                                               resume_jobs=runtime.resume_jobs,
                                               app_version=settings.app_version)
            if outcome.get("status") != "SUCCEEDED":
                raise RuntimeError(f"database relocation failed: {outcome.get('error')}; "
                                   f"old database remains valid at {outcome.get('config_still_points_to')}")
            dispose_for_relocation()
            runtime.resolve(force=True)
            return {"component": "database", **outcome}
        if request.component == "source_vault":
            res = runtime.require()
            manager = LocalWorkspaceManager(res.paths.root)
            outcome = manager.relocate_source_vault(request.path, pause_ingest=runtime.pause_jobs,
                                                    resume_ingest=runtime.resume_jobs)
            if outcome.get("status") != "SUCCEEDED":
                raise RuntimeError(f"vault relocation failed: {outcome.get('error')}")
            runtime.resolve(force=True)
            return {"component": "source_vault", **outcome}
        if request.component == "derived":
            res = runtime.require()
            manager = LocalWorkspaceManager(res.paths.root)
            outcome = manager.relocate_derived(request.path, mode=request.mode)
            runtime.resolve(force=True)
            return {"component": "derived", **outcome}
        return runtime.set_component(request.component, request.path).__dict__ | {"component": request.component}
    except StorageUnavailableError as exc:
        raise HTTPException(503, detail={"code": "STORAGE_UNAVAILABLE", **exc.detail}) from exc
    except (RuntimeError, FileNotFoundError) as exc:
        raise HTTPException(422, detail={"code": "RELOCATION_FAILED", "reason": str(exc)}) from exc


@router.post("/workspace/verify")
def verify():
    runtime = get_runtime()
    res = runtime.resolve(force=True)
    if res.paths is None:
        return {"status": res.state, "problems": res.problems, "allowed_actions": res.problems and
                ["RETRY", "LOCATE_EXISTING_WORKSPACE", "CHOOSE_NEW_LOCATION", "RESTORE_BACKUP"]}
    manager = LocalWorkspaceManager(res.paths.root)
    report = manager.verify(res.workspace_id)
    report["vault_integrity"] = _vault_check(res)
    report["db_health"] = _db_health()
    return report


@router.post("/workspace/backup")
def backup():
    runtime = get_runtime()
    res = runtime.require()
    from hcis.core.db import dispose_for_relocation
    dispose_for_relocation()
    try:
        return LocalWorkspaceManager(res.paths.root).create_backup("MANUAL",
                                                                  app_version=settings.app_version)
    finally:
        runtime.resolve(force=True)


@router.get("/workspace/backups")
def backups():
    runtime = get_runtime()
    res = runtime.resolve()
    if res.paths is None:
        return {"backups": [], "state": res.state}
    directory = Path(res.paths.backups)
    if not directory.exists():
        return {"backups": []}
    items = []
    for manifest in sorted(directory.glob("hcis-*.manifest.json")):
        try:
            import json
            items.append(json.loads(manifest.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            continue
    return {"backups": items, "directory": str(directory)}


@router.post("/workspace/restore")
def restore(request: RestoreRequest):
    runtime = get_runtime()
    res = runtime.require()
    from hcis.core.db import dispose_for_relocation
    dispose_for_relocation()
    try:
        outcome = LocalWorkspaceManager(res.paths.root).restore_backup(request.backup_path)
    except (FileNotFoundError, RuntimeError) as exc:
        raise HTTPException(422, detail={"code": "RESTORE_FAILED", "reason": str(exc)}) from exc
    finally:
        runtime.resolve(force=True)
    return outcome


def _vault_check(res) -> dict:
    from hcis.core.db import session_scope
    from hcis.services.source_vault import SourceVaultService
    try:
        with session_scope() as session:
            return SourceVaultService(session).fixity_sweep()
    except Exception as exc:
        return {"status": "ERROR", "reason": str(exc)[:200]}


def _db_health() -> dict:
    try:
        from hcis.core.db import health
        return health()
    except Exception as exc:
        return {"status": "ERROR", "reason": str(exc)[:200]}
