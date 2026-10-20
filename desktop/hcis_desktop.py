"""HCIS 桌面启动器（可打成 exe）。

四条"错了会静默伤人"的约束写在代码里：

1. 实例隔离。配置指针与工作区都钉在 exe 同级 runtime/ 下（HCIS_APP_CONFIG_DIR /
   HCIS_WORKSPACE_ROOT），绝不沿用 %APPDATA%/HCIS 里开发机已有的指针 ——
   否则双击一个"新"程序会去写别人的库。
2. 端口不硬要。默认 8765，占用则改用空闲端口，并把实际端口打印出来。
3. 前端由同一进程服务 ⇒ 同源，不需要动后端 CORS 白名单。
4. 兜底路由只吐 dist 内真实存在的文件（路径穿越在这里就是任意文件读取）；
   未知 /api 路径明确 404，不伪装成"能用的空结果"。
"""
from __future__ import annotations

import os
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

APP_NAME = "HCIS"


def app_home() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def resource_root() -> Path:
    """随包资源根：打包后是 _MEIPASS，源码运行时是项目根。"""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent.parent


def prepare_env(home: Path) -> dict:
    """算出"这次运行真正会用到的"实例目录。

    GAP-E32：原来这里先无条件 `mkdir` 并返回 runtime/config、runtime/workspace，
    再 `setdefault` 两个环境变量；于是调用方（或高级用户）显式给了
    HCIS_WORKSPACE_ROOT 时，环境变量指向 A、`ensure_workspace()` 拿到的却是 B，
    初始化把指针写成了 B —— "指到别处"这个承诺没有兑现，而且会在交付树里
    留下一个没人负责清理的工作区。返回值必须就是最终生效的那两个路径。
    """
    runtime = home / "runtime"
    config_dir = Path(os.environ.get("HCIS_APP_CONFIG_DIR") or (runtime / "config"))
    workspace = Path(os.environ.get("HCIS_WORKSPACE_ROOT") or (runtime / "workspace"))
    for d in (config_dir, workspace):
        d.mkdir(parents=True, exist_ok=True)
    # setdefault：没给就用 exe 同级目录，绝不落到开发机 %APPDATA%/HCIS 指针上
    os.environ.setdefault("HCIS_APP_CONFIG_DIR", str(config_dir))
    os.environ.setdefault("HCIS_WORKSPACE_ROOT", str(workspace))
    return {"runtime": runtime, "config_dir": config_dir, "workspace": workspace}


def backend_root(res: Path) -> Path:
    return res if getattr(sys, "frozen", False) else res / "hcis" / "backend"


def ui_root(res: Path) -> Path:
    packed = res / "ui"
    return packed if packed.is_dir() else res / "histora-instrument" / "dist"


def free_port(preferred: int) -> int:
    for port in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", port))
                return int(s.getsockname()[1])
            except OSError:
                continue
    raise RuntimeError("NO_FREE_PORT")


def ensure_workspace(root: Path) -> dict:
    """首跑建工作区；已有 marker 则按 marker 校验，绝不覆盖或重建。"""
    from hcis.storage.runtime import StorageUnavailableError, get_runtime

    rt = get_runtime(reload=True)
    status = rt.status()
    state = status.get("state")
    if state in ("READY", "READY_FOR_INITIALIZATION"):
        return {"action": "kept", "workspace_id": status.get("workspace_id"), "state": state}
    if (root / "workspace.json").exists():
        try:
            rt.locate_existing(str(root))
            return {"action": "located", "workspace_id": rt.status().get("workspace_id")}
        except StorageUnavailableError as exc:
            return {"action": "locate_failed", "error": str(exc)[:200]}
    resolved = rt.initialize(str(root))
    return {"action": "created", "workspace_id": resolved.workspace_id, "state": resolved.state}


def build_app(res: Path):
    from fastapi.responses import FileResponse, JSONResponse
    from starlette.staticfiles import StaticFiles

    import hcis.main as main_module

    dist = ui_root(res)
    index = dist / "index.html"
    if not index.is_file():
        raise RuntimeError(f"UI_BUILD_MISSING:{dist}")
    app = main_module.app
    base = dist.resolve()
    assets = base / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets)), name="bundled_assets")

    @app.get("/{fallback:path}", include_in_schema=False)
    def spa_fallback(fallback: str):  # noqa: ARG001
        clean = fallback.lstrip("/")
        if clean.split("/", 1)[0] in ("api", "model-control", "models", "health"):
            return JSONResponse({"detail": {"code": "NO_ROUTE", "path": "/" + clean}},
                                status_code=404)
        if not clean:
            return FileResponse(index)
        candidate = (base / clean).resolve()
        if base not in candidate.parents and candidate != base:
            return JSONResponse({"detail": {"code": "OUTSIDE_UI_ROOT", "path": clean}},
                                status_code=400)
        if candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(index)  # React Router 的深链接回壳，由前端自己解析

    return app, dist


def wait_until_healthy(base_url: str, seconds: float = 60.0) -> tuple[bool, str]:
    deadline = time.monotonic() + seconds
    last = "no attempt"
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(base_url + "/health", timeout=2) as r:
                body = r.read(200).decode("utf-8", "replace")
                if r.status == 200:
                    return True, f"{r.status} {body}"
                last = f"{r.status} {body}"
        except (urllib.error.URLError, OSError) as exc:
            last = f"{type(exc).__name__}: {exc}"
        time.sleep(0.25)
    return False, last


def main() -> int:
    home, res = app_home(), resource_root()
    env = prepare_env(home)
    sys.path.insert(0, str(backend_root(res)))
    print(f"[{APP_NAME}] 资源根 = {res}")
    print(f"[{APP_NAME}] 实例目录 = {env['runtime']}")

    app, dist = build_app(res)
    port = free_port(int(os.environ.get("HCIS_API_PORT", "8765")))
    base_url = f"http://127.0.0.1:{port}"
    print(f"[{APP_NAME}] 前端 = {dist}")

    ws = ensure_workspace(Path(env["workspace"]))
    print(f"[{APP_NAME}] 工作区 {ws.get('action')} · workspace_id={ws.get('workspace_id')} "
          f"· {ws.get('state') or ws.get('error') or ''}")

    def opener() -> None:
        ok, detail = wait_until_healthy(base_url)
        print(f"[{APP_NAME}] 健康检查 {'通过' if ok else '失败'}：{detail[:160]}")
        if ok:
            webbrowser.open(base_url + "/")
        else:
            print(f"[{APP_NAME}] 未打开浏览器：后端没起来，请查看上面的日志")

    threading.Thread(target=opener, daemon=True).start()
    print(f"[{APP_NAME}] 服务地址 {base_url}（关闭此窗口即停止）")

    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=port, log_level="info", access_log=False)
    return 0


if __name__ == "__main__":
    sys.exit(main())
