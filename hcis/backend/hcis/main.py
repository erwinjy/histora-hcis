"""HCIS application entry point.

The app can start before a workspace exists: in that state every data route
answers 503 with the allowed recovery actions, so the UI can offer workspace
selection instead of opening a silently empty library.
"""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from hcis.api.routes import audit as audit_routes
from hcis.api.routes import datasets as datasets_routes
from hcis.api.routes import jobs as jobs_routes
from hcis.api.routes import knowledge as knowledge_routes
from hcis.api.routes import libraries as libraries_routes
from hcis.api.routes import research as research_routes
from hcis.api.routes import search as search_routes
from hcis.api.routes import sources as sources_routes
from hcis.api.routes import storage as storage_routes
from hcis.api.contracts import HealthResponse
from hcis.api.routes.health import router as health_router
from hcis.core.settings import settings
from hcis.core.versions import build_versions
from hcis.storage.runtime import StorageUnavailableError, get_runtime

log = logging.getLogger("hcis")

OPTIONAL_ROUTERS = [
    ("model_control", "hcis.api.routes.model_control", "router"),
    ("acquisition", "hcis.api.routes.acquisition", "router"),
    ("philology", "hcis.api.routes.philology", "router"),
    ("models", "hcis.api.routes.models", "router"),
    ("external", "hcis.api.routes.external", "router"),
    ("gates", "hcis.api.routes.gates", "router"),
]


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        from hcis.core.db import init_db
        info = init_db()
        app.state.database_ready = True
        app.state.init_info = info
        log.info("database ready at %s (%s tables)", info["database"], info["table_count"])
    except StorageUnavailableError as exc:
        app.state.database_ready = False
        app.state.storage_error = exc.detail
        log.warning("storage not available at startup: %s", exc)
    yield


app = FastAPI(title="HCIS — Historical Causal Intelligence System",
              version=settings.app_version, lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173",
                                                  "tauri://localhost", "http://tauri.localhost"],
                   allow_credentials=True, allow_methods=["*"], allow_headers=["*"])

for router in (health_router, storage_routes.router, sources_routes.router, jobs_routes.router,
               datasets_routes.router, knowledge_routes.router, search_routes.router,
               research_routes.router, audit_routes.router, libraries_routes.router):
    app.include_router(router)

OPTIONAL_STATUS: dict[str, dict] = {}
for name, module_name, attribute in OPTIONAL_ROUTERS:
    try:
        import importlib
        module = importlib.import_module(module_name)
        app.include_router(getattr(module, attribute))
        OPTIONAL_STATUS[name] = {"mounted": True}
    except Exception as exc:  # a missing optional subsystem is visible, not silent
        OPTIONAL_STATUS[name] = {"mounted": False, "reason": f"{type(exc).__name__}: {exc}"[:160]}

# The Model Control screen calls /api/models/... while the router declares
# /models/...; both are served so the settings page works against the real backend
# and any caller written against the bare prefix keeps working.
if OPTIONAL_STATUS.get("models", {}).get("mounted"):
    from hcis.api.routes.models import router as _models_router
    app.include_router(_models_router, prefix="/api")
    OPTIONAL_STATUS["models"]["aliases"] = ["/api/models"]


@app.get("/api/app/version")
def version():
    return build_versions()


@app.get("/api/system/modules")
def modules():
    from hcis.services.pipeline_facade import registry_narrative, registry_structured
    adapters: dict
    try:
        # GAP-E30：`health_all` 是 AdapterRegistry 的方法，不是模块函数。原先
        # `from hcis.adapters.registry import health_all` 每次必然 ImportError，
        # 而那个 ImportError 被写成 {"status": "UNAVAILABLE"} —— 于是"这个构建里
        # 有哪些适配器、OCR 在不在"永远读不到，且读到的样子像诚实的不可用。
        # 量具崩了必须说"没测到"，不能冒充被测物的状态。
        from hcis.adapters.registry import get_registry
        adapters = get_registry().health_all()
    except Exception as exc:
        adapters = {"status": "NOT_MEASURED",
                    "reason": f"{type(exc).__name__}: {str(exc)[:200]}"}
    return {"optional_routers": OPTIONAL_STATUS, "adapters": adapters,
            "pipeline_stages": {"narrative": sorted(registry_narrative()),
                                "structured": sorted(registry_structured())},
            "storage": get_runtime().status()}


@app.exception_handler(StorageUnavailableError)
def storage_unavailable_handler(_request, exc: StorageUnavailableError):
    return JSONResponse(status_code=503, content={"detail": {"code": "STORAGE_UNAVAILABLE",
                                                              **exc.detail}})


if os.environ.get("HCIS_CLI") == "selfcheck":
    def _selfcheck() -> int:
        import json
        report = {"versions": build_versions(), "storage": get_runtime().status()}
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("hcis.main:app", host=settings.api_host, port=settings.api_port, reload=False)
