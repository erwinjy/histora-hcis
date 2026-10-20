"""Settings -> Models API (providers, discovery, model profiles, capability overrides).

Level-B controlled extension: the original ``/models/ollama/discover`` stub stays
byte-compatible so existing callers keep working, and everything the Model Control
Center UI needs (docs/20 §15) is added next to it.

No endpoint ever accepts or returns a secret value: writes go to the ``SecretStore``
and reads return ``secret_ref`` + ``configured`` only.
"""
from __future__ import annotations

from typing import Any, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from hcis.api.deps import get_session
from hcis.model_control.providers import DEFAULT_OLLAMA_URL, ProviderError, build_provider
from hcis.model_control.registry import ModelRegistry, RegistryError
from hcis.model_control.secrets import SecretStoreError, get_secret_store

router = APIRouter(prefix="/models", tags=["models"])
registry = ModelRegistry(secret_store=get_secret_store())


# --------------------------------------------------------------------------- #
# request bodies
# --------------------------------------------------------------------------- #
class ProviderCreate(BaseModel):
    name: str
    provider_type: str
    base_url: Optional[str] = None
    locality: Optional[str] = None
    api_key: Optional[str] = Field(default=None,
                                   description="written to the OS secret store only; never stored in the DB")
    secret_ref: Optional[str] = None
    enabled: bool = True
    provider_id: Optional[str] = None
    timeout_ms: Optional[int] = None
    max_concurrency: Optional[int] = None
    rate_limit: Optional[dict] = None
    config_json: Optional[dict] = None
    auth_type: str = "bearer"
    display_name: Optional[str] = None
    organization: Optional[str] = None
    project: Optional[str] = None


class ProviderUpdate(BaseModel):
    name: Optional[str] = None
    base_url: Optional[str] = None
    locality: Optional[str] = None
    enabled: Optional[bool] = None
    api_key: Optional[str] = None
    clear_secret: bool = False
    timeout_ms: Optional[int] = None
    max_concurrency: Optional[int] = None
    rate_limit: Optional[dict] = None
    config_json: Optional[dict] = None
    auth_type: Optional[str] = None
    display_name: Optional[str] = None


class SecretPut(BaseModel):
    api_key: str = Field(description="goes to the SecretStore; the DB keeps only the ref")


class ManualModel(BaseModel):
    provider_id: str
    model_id: str
    capabilities: Optional[dict] = None
    context_window: Optional[int] = None
    max_output_tokens: Optional[int] = None
    display_name: Optional[str] = None
    pricing: Optional[dict] = None
    tier: Optional[int] = None


class CapabilityPatch(BaseModel):
    capabilities: dict
    source: str = "USER_OVERRIDE"
    context_window: Optional[int] = None


class PricingPatch(BaseModel):
    pricing: Optional[dict] = None


class EnablePatch(BaseModel):
    enabled: bool


def _fail(exc: Exception) -> HTTPException:
    if isinstance(exc, RegistryError):
        return HTTPException(400, detail={"code": exc.code, "detail": exc.detail})
    if isinstance(exc, SecretStoreError):
        return HTTPException(500, detail={"code": exc.code, "detail": exc.detail})
    if isinstance(exc, ProviderError):
        return HTTPException(502, detail=exc.as_dict())
    if isinstance(exc, HTTPException):
        return exc
    return HTTPException(500, detail={"code": type(exc).__name__, "detail": str(exc)[:300]})


# --------------------------------------------------------------------------- #
# provider CRUD (M0)
# --------------------------------------------------------------------------- #
@router.get("/types")
def list_provider_types() -> dict:
    return {"provider_types": registry.provider_types(),
            "local_by_default": ["ollama", "openai_compatible_local", "mock"],
            "secret_backends": get_secret_store().backend_info()
            if hasattr(get_secret_store(), "backend_info") else {}}


@router.get("/providers")
def list_providers(session: Session = Depends(get_session), enabled_only: bool = False) -> dict:
    try:
        return {"providers": registry.list_providers(session, enabled_only=enabled_only)}
    except Exception as exc:
        raise _fail(exc) from exc


@router.post("/providers", status_code=201)
def create_provider(body: ProviderCreate, session: Session = Depends(get_session)) -> dict:
    try:
        created = registry.create_provider(
            session, name=body.name, provider_type=body.provider_type, base_url=body.base_url,
            locality=body.locality, secret=body.api_key, secret_ref=body.secret_ref,
            enabled=body.enabled, provider_id=body.provider_id, timeout_ms=body.timeout_ms,
            max_concurrency=body.max_concurrency, rate_limit=body.rate_limit,
            config=body.config_json, auth_type=body.auth_type, display_name=body.display_name,
            organization=body.organization, project=body.project)
        session.commit()
        return created
    except Exception as exc:
        session.rollback()
        raise _fail(exc) from exc


@router.get("/providers/{provider_id}")
def get_provider(provider_id: str, session: Session = Depends(get_session)) -> dict:
    try:
        return registry.get_provider(session, provider_id)
    except Exception as exc:
        raise _fail(exc) from exc


@router.patch("/providers/{provider_id}")
def update_provider(provider_id: str, body: ProviderUpdate,
                    session: Session = Depends(get_session)) -> dict:
    try:
        fields = {k: v for k, v in body.model_dump().items() if v is not None}
        if body.clear_secret:
            fields["clear_secret"] = True
        updated = registry.update_provider(session, provider_id, **fields)
        session.commit()
        return updated
    except Exception as exc:
        session.rollback()
        raise _fail(exc) from exc


@router.delete("/providers/{provider_id}")
def delete_provider(provider_id: str, session: Session = Depends(get_session),
                    forget_secret: bool = True) -> dict:
    try:
        result = registry.delete_provider(session, provider_id, forget_secret=forget_secret)
        session.commit()
        return result
    except Exception as exc:
        session.rollback()
        raise _fail(exc) from exc


@router.post("/providers/{provider_id}/enable")
def set_provider_enabled(provider_id: str, body: EnablePatch,
                         session: Session = Depends(get_session)) -> dict:
    try:
        result = registry.set_provider_enabled(session, provider_id, body.enabled)
        session.commit()
        return result
    except Exception as exc:
        session.rollback()
        raise _fail(exc) from exc


# --------------------------------------------------------------------------- #
# secrets (M0 / M12: ref in DB, content in the vault)
# --------------------------------------------------------------------------- #
@router.put("/providers/{provider_id}/secret")
def put_secret(provider_id: str, body: SecretPut, session: Session = Depends(get_session)) -> dict:
    try:
        result = registry.set_secret(session, provider_id, body.api_key)
        session.commit()
        return result
    except Exception as exc:
        session.rollback()
        raise _fail(exc) from exc


@router.get("/secrets/status")
def secrets_status(session: Session = Depends(get_session)) -> dict:
    """Where API keys live and how many are configured — never the values.

    The settings screen has to say out loud when the store is process-local,
    because "your key is saved" would otherwise be a promise the backend cannot
    keep across a restart.
    """
    # Ask the registry which store it actually writes through. Reading the global
    # singleton here instead would let the endpoint describe a store the ref in the
    # row was not produced by, once anything injects a different one.
    store = registry.secrets()
    persistent = type(store).__name__ != "InMemorySecretStore"
    configured = []
    for provider in registry.list_providers(session):
        if provider.get("secret_ref"):
            configured.append({"provider_id": provider["provider_id"],
                               "scheme": provider.get("secret_backend"),
                               "ref": provider["secret_ref"]})
    return {"backend": type(store).__name__, "scheme": getattr(store, "scheme", None),
            "persistent": persistent, "providers_with_secrets": len(configured),
            "refs": configured,
            "note": ("refs are addresses; secret values are never returned by any endpoint"
                     if persistent else
                     "the active store is in-memory: keys work this process but are NOT persisted "
                     "— configure the OS keyring or a file vault before relying on it")}


@router.get("/providers/{provider_id}/secret-status")
def secret_status(provider_id: str, session: Session = Depends(get_session)) -> dict:
    try:
        return registry.secret_status(session, provider_id)
    except Exception as exc:
        raise _fail(exc) from exc


@router.delete("/providers/{provider_id}/secret")
def delete_secret(provider_id: str, session: Session = Depends(get_session)) -> dict:
    try:
        result = registry.forget_secret(session, provider_id)
        session.commit()
        return result
    except Exception as exc:
        session.rollback()
        raise _fail(exc) from exc


# --------------------------------------------------------------------------- #
# discovery + health (M1 / M2)
# --------------------------------------------------------------------------- #
@router.get("/ollama/discover")
async def ollama_discover(base_url: str = DEFAULT_OLLAMA_URL, persist: bool = False,
                          provider_id: Optional[str] = None,
                          session: Session = Depends(get_session)) -> dict:
    """Kept response-compatible with the original stub, richer when persisting."""
    provider = build_provider("ollama", base_url=base_url)
    health = await provider.health_check()
    if health.status != "READY":
        return {"status": health.status, "detail": health.detail, "models": [],
                "latency_ms": health.latency_ms}
    records = await provider.discover_models()
    serialisable = [{k: v for k, v in record.items() if k != "caps"} for record in records]
    if not persist:
        return {"status": "READY", "models": serialisable, "count": len(serialisable),
                "provider_version": health.detail}
    if not provider_id:
        raise HTTPException(400, detail={"code": "PROVIDER_ID_REQUIRED_FOR_PERSIST"})
    try:
        result = await registry.discover(session, provider_id)
        session.commit()
    except Exception as exc:
        session.rollback()
        raise _fail(exc) from exc
    return {"status": result["status"], "models": result["models"], "count": result["count"],
            "created": result["created"], "updated": result["updated"],
            "provider_id": provider_id, "discovery": result["discovery"], "detail": health.detail}


@router.post("/providers/{provider_id}/discover")
async def discover_provider(provider_id: str, session: Session = Depends(get_session)) -> dict:
    try:
        result = await registry.discover(session, provider_id)
        session.commit()
        return result
    except Exception as exc:
        session.rollback()
        raise _fail(exc) from exc


@router.get("/providers/{provider_id}/health")
async def provider_health(provider_id: str, session: Session = Depends(get_session)) -> dict:
    try:
        result = await registry.check_provider_health(session, provider_id)
        session.commit()
        return result
    except Exception as exc:
        session.rollback()
        raise _fail(exc) from exc


@router.post("/providers/{provider_id}/test")
async def test_connection(provider_id: str, session: Session = Depends(get_session)) -> dict:
    """M2 'Test Connection': discovery + auth + one real completion, secret never echoed."""
    try:
        provider = registry.build_provider(session, provider_id)
    except Exception as exc:
        raise _fail(exc) from exc
    if hasattr(provider, "test_connection"):
        return {"provider_id": provider_id, **await provider.test_connection()}
    health = await provider.health_check()
    return {"provider_id": provider_id, "status": health.status, "detail": health.detail,
            "latency_ms": health.latency_ms}


# --------------------------------------------------------------------------- #
# model profiles (M1 selection among installed models, M2 manual ids)
# --------------------------------------------------------------------------- #
@router.get("/profiles")
def list_model_profiles(session: Session = Depends(get_session), provider_id: Optional[str] = None,
                        locality: Optional[str] = None, enabled_only: bool = False) -> dict:
    try:
        return {"models": registry.list_model_profiles(session, provider_id=provider_id,
                                                       locality=locality, enabled_only=enabled_only)}
    except Exception as exc:
        raise _fail(exc) from exc


@router.get("/profiles/{model_profile_id}")
def get_model_profile(model_profile_id: str, session: Session = Depends(get_session)) -> dict:
    try:
        return registry.get_model_profile(session, model_profile_id)
    except Exception as exc:
        raise _fail(exc) from exc


@router.post("/profiles/manual", status_code=201)
def register_manual_model(body: ManualModel, session: Session = Depends(get_session)) -> dict:
    """M2: when ``/models`` is unsupported the id is added by hand and flagged
    ``discovery=manual``."""
    try:
        created = registry.register_manual_model(
            session, body.provider_id, body.model_id, capabilities=body.capabilities,
            context_window=body.context_window, display_name=body.display_name,
            max_output_tokens=body.max_output_tokens, pricing=body.pricing, tier=body.tier)
        session.commit()
        return created
    except Exception as exc:
        session.rollback()
        raise _fail(exc) from exc


@router.patch("/profiles/{model_profile_id}/capabilities")
def patch_capabilities(model_profile_id: str, body: CapabilityPatch,
                       session: Session = Depends(get_session)) -> dict:
    try:
        result = registry.set_model_capabilities(session, model_profile_id, body.capabilities,
                                                 source=body.source, context_window=body.context_window)
        session.commit()
        return result
    except Exception as exc:
        session.rollback()
        raise _fail(exc) from exc


@router.post("/profiles/{model_profile_id}/probe")
async def probe_capabilities(model_profile_id: str, session: Session = Depends(get_session),
                             probe_embeddings: bool = False) -> dict:
    """Live capability measurement. Records capability_source=CAPABILITY_PROBE."""
    try:
        profile = registry.get_model_profile(session, model_profile_id)
        provider = registry.build_provider(session, profile["provider_id"],
                                          model_id=profile["model_id"])
        if not hasattr(provider, "capability_probe"):
            raise HTTPException(400, detail={"code": "PROBE_UNSUPPORTED",
                                             "provider_type": provider.provider_type})
        evidence = await provider.capability_probe(profile["model_id"],
                                                  probe_embeddings=probe_embeddings)
        result = registry.record_probe(session, model_profile_id, evidence)
        session.commit()
        return {"evidence": evidence, "model_profile": result}
    except HTTPException:
        raise
    except Exception as exc:
        session.rollback()
        raise _fail(exc) from exc


@router.put("/profiles/{model_profile_id}/pricing")
def put_pricing(model_profile_id: str, body: PricingPatch,
                session: Session = Depends(get_session)) -> dict:
    try:
        result = registry.set_model_pricing(session, model_profile_id, body.pricing)
        session.commit()
        return result
    except Exception as exc:
        session.rollback()
        raise _fail(exc) from exc


@router.post("/profiles/{model_profile_id}/enable")
def enable_model(model_profile_id: str, body: EnablePatch,
                 session: Session = Depends(get_session)) -> dict:
    try:
        result = registry.set_model_enabled(session, model_profile_id, body.enabled)
        session.commit()
        return result
    except Exception as exc:
        session.rollback()
        raise _fail(exc) from exc
