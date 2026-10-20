"""Provider / Model / routing-policy persistence for the Model Control Center.

Gate ``M0`` (add-edit-disable provider, no plaintext secret), ``M1`` (Ollama
auto-discovery), ``M2`` (OpenAI-compatible discovery or manual model id),
``M3`` (per-task routing policy) all land here.

Locked-table discipline: ``ProviderProfile`` and ``ModelProfile`` are Level-A
byte-frozen, and they have no column for ``timeout_ms`` / ``max_concurrency`` /
``rate_limit`` / ``config_json`` / ``capability_source`` / ``context_window``.
Adding columns is a Level-A change, so the extended fields live in the additive
``hcis_meta`` key-value table under the ``mc:`` namespace (workspace-bound, moves
with the DB, survives a drive-letter change) — and capability metadata lives
inside ``ModelProfile.capabilities_json``, which is a JSON column by contract.
Nothing here renames, re-points or reinterprets a locked column.
"""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session, object_session

from hcis.core.enums import PrivacyClass, RoutingMode
from hcis.core.enums_ext import CapabilitySource, ProviderStatus, RC0_TASK_CLASSES, TaskClass
from hcis.domain.models import ModelProfile, ProviderProfile, TaskRoutingPolicy
from hcis.domain.models_ext import HcisMeta

from .providers import (ProviderError, build_provider, capabilities_to_dict,
                        normalize_capabilities, provider_types)
from .router import CandidateMeta
from .secrets import SecretStoreError, get_secret_store, looks_like_plaintext_api_key

__all__ = ["ModelRegistry", "PlaintextSecretRejected", "RegistryError", "KV_PREFIX",
           "PROVIDER_TYPES"]

PROVIDER_TYPES = provider_types()
#: Capability flags docs/20 §4 asks the UI to show but that the LOCKED
#: ``ModelCapabilities`` dataclass has no field for. They live as extra boolean keys
#: inside the JSON column, so the router's capability check and the privacy filter
#: apply to them exactly as they do to vision/embeddings.
EXTRA_CAPABILITY_KEYS = ("rerank", "streaming", "batch")
LOCKED_CAPABILITY_KEYS = ("text", "vision", "structured_output", "json_schema", "tools",
                          "embeddings", "reasoning")

KV_PREFIX = "mc:"
LOCALITY_BY_TYPE = {"ollama": "LOCAL", "openai_compatible_local": "LOCAL", "mock": "LOCAL"}
KNOWN_TASK_CLASSES = {str(t.value) for t in TaskClass}


class RegistryError(RuntimeError):
    def __init__(self, code: str, detail: Any = None):
        super().__init__(code if detail is None else f"{code}:{_text(detail)}")
        self.code = code
        self.detail = detail


class PlaintextSecretRejected(RegistryError):
    """Raised instead of ever writing an API key into a DB column."""

    def __init__(self, detail: Any = None):
        super().__init__("PLAINTEXT_SECRET_REJECTED", detail)


def _text(value: Any) -> str:
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, default=str)[:300]


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


# --------------------------------------------------------------------------- #
# registry
# --------------------------------------------------------------------------- #
class ModelRegistry:
    """All model-control CRUD. Every method takes the caller's ``Session`` so a
    gateway run and a request handler share one transaction."""

    def __init__(self, secret_store: Any = None):
        self.secret_store = secret_store

    # -- kv namespace ------------------------------------------------------ #
    def _kv_key(self, *parts: str) -> str:
        return KV_PREFIX + ":".join(parts)

    def kv_read(self, session: Session, *parts: str) -> dict | None:
        row = session.get(HcisMeta, self._kv_key(*parts))
        if row is None:
            return None
        try:
            return json.loads(row.value)
        except json.JSONDecodeError:
            return None

    def kv_write(self, session: Session, payload: dict, *parts: str) -> dict:
        key = self._kv_key(*parts)
        row = session.get(HcisMeta, key)
        value = json.dumps(payload, ensure_ascii=False, default=str)
        if row is None:
            session.add(HcisMeta(key=key, value=value))
        else:
            row.value = value
        return payload

    # -- providers --------------------------------------------------------- #
    def create_provider(self, session: Session, *, name: str, provider_type: str,
                        base_url: str | None = None, locality: str | None = None,
                        secret: str | None = None, secret_ref: str | None = None,
                        enabled: bool = True, provider_id: str | None = None,
                        timeout_ms: int | None = None, max_concurrency: int | None = None,
                        rate_limit: dict | None = None, config: dict | None = None,
                        auth_type: str = "bearer", display_name: str | None = None,
                        organization: str | None = None, project: str | None = None) -> dict:
        ptype = str(provider_type or "").lower()
        if ptype not in {t for t in PROVIDER_TYPES} and ptype not in ("lmstudio", "vllm", "llama_cpp", "openai"):
            raise RegistryError("UNSUPPORTED_PROVIDER_TYPE", {"provider_type": ptype,
                                                              "allowed": list(PROVIDER_TYPES)})
        locality = (locality or LOCALITY_BY_TYPE.get(ptype) or "CLOUD").upper()
        if locality not in ("LOCAL", "CLOUD"):
            raise RegistryError("INVALID_LOCALITY", {"locality": locality})
        pid = provider_id or self._new_provider_id(ptype, name)
        if session.get(ProviderProfile, pid) is not None:
            raise RegistryError("PROVIDER_ID_EXISTS", {"provider_id": pid})
        stored_ref = self._store_secret(session, pid, secret, secret_ref)
        profile = ProviderProfile(id=pid, name=name or pid, provider_type=ptype,
                                  base_url=base_url, secret_ref=stored_ref, locality=locality,
                                  enabled=bool(enabled))
        session.add(profile)
        session.flush()
        self.kv_write(session, {"timeout_ms": int(timeout_ms or 120000),
                               "max_concurrency": int(max_concurrency or 2),
                               "rate_limit": rate_limit or {},
                               "config_json": config or {},
                               "auth_type": auth_type,
                               "display_name": display_name or name or pid,
                               "organization": organization, "project": project,
                               "created_at": utcnow().isoformat()},
                      "provider", pid)
        return self.get_provider(session, pid)

    def update_provider(self, session: Session, provider_id: str, **fields: Any) -> dict:
        profile = session.get(ProviderProfile, provider_id)
        if profile is None:
            raise RegistryError("PROVIDER_NOT_FOUND", {"provider_id": provider_id})
        secret = fields.pop("secret", None)
        clear_secret = fields.pop("clear_secret", False)
        new_ref = fields.pop("secret_ref", None)
        runtime_keys = {"timeout_ms", "max_concurrency", "rate_limit", "config_json",
                        "auth_type", "display_name", "organization", "project"}
        runtime = {k: fields.pop(k) for k in list(fields) if k in runtime_keys}
        for key in ("locality",):
            if key in fields and fields[key]:
                fields[key] = str(fields[key]).upper()
        for key, value in fields.items():
            if not hasattr(profile, key):
                raise RegistryError("UNKNOWN_PROVIDER_FIELD", {"field": key})
            setattr(profile, key, value)
        if clear_secret:
            self._forget_secret(profile.secret_ref)
            profile.secret_ref = None
        elif secret is not None or new_ref is not None:
            profile.secret_ref = self._store_secret(session, provider_id, secret, new_ref)
        session.flush()
        if runtime:
            merged = dict(self.kv_read(session, "provider", provider_id) or {})
            merged.update(runtime)
            self.kv_write(session, merged, "provider", provider_id)
        return self.get_provider(session, provider_id)

    def set_provider_enabled(self, session: Session, provider_id: str, enabled: bool) -> dict:
        return self.update_provider(session, provider_id, enabled=bool(enabled))

    def delete_provider(self, session: Session, provider_id: str, *, forget_secret: bool = True) -> dict:
        profile = session.get(ProviderProfile, provider_id)
        if profile is None:
            raise RegistryError("PROVIDER_NOT_FOUND", {"provider_id": provider_id})
        models = session.scalars(select(ModelProfile).where(ModelProfile.provider_id == provider_id)).all()
        ref = profile.secret_ref
        for model in models:
            session.delete(model)
        session.delete(profile)
        row = session.get(HcisMeta, self._kv_key("provider", provider_id))
        if row is not None:
            session.delete(row)
        if forget_secret and ref:
            self._forget_secret(ref)
        session.flush()
        return {"status": "DELETED", "provider_id": provider_id,
                "models_removed": [m.id for m in models], "secret_forgotten": bool(forget_secret and ref)}

    def get_provider(self, session: Session, provider_id: str) -> dict:
        profile = session.get(ProviderProfile, provider_id)
        if profile is None:
            raise RegistryError("PROVIDER_NOT_FOUND", {"provider_id": provider_id})
        runtime = self.kv_read(session, "provider", provider_id) or {}
        models = session.scalars(select(ModelProfile).where(ModelProfile.provider_id == provider_id)
                                 .order_by(ModelProfile.model_id)).all()
        return {
            "provider_id": profile.id, "name": profile.name, "provider_type": profile.provider_type,
            "base_url": profile.base_url, "locality": profile.locality, "enabled": profile.enabled,
            "secret_ref": profile.secret_ref, "secret_configured": bool(profile.secret_ref),
            "secret_backend": self._scheme(profile.secret_ref),
            "timeout_ms": runtime.get("timeout_ms", 120000),
            "max_concurrency": runtime.get("max_concurrency", 2),
            "rate_limit": runtime.get("rate_limit", {}),
            "config_json": runtime.get("config_json", {}),
            "auth_type": runtime.get("auth_type", "bearer"),
            "display_name": runtime.get("display_name", profile.name),
            "organization": runtime.get("organization"), "project": runtime.get("project"),
            "created_at": _iso(profile.created_at), "updated_at": _iso(getattr(profile, "updated_at", None)),
            "rc0_realized": _rc0_realized(profile.provider_type),
            "models": [self.model_dict(m) for m in models],
            "model_count": len(models),
        }

    def list_providers(self, session: Session, *, enabled_only: bool = False) -> list[dict]:
        stmt = select(ProviderProfile).order_by(ProviderProfile.name)
        if enabled_only:
            stmt = stmt.where(ProviderProfile.enabled.is_(True))
        return [self.get_provider(session, p.id) for p in session.scalars(stmt).all()]

    def provider_types(self) -> list[str]:
        return list(PROVIDER_TYPES)

    # -- secrets ----------------------------------------------------------- #
    def _store_secret(self, session: Session, provider_id: str, secret: str | None,
                      secret_ref: str | None) -> str | None:
        if secret is not None and looks_like_plaintext_api_key(secret):
            ref = self.secrets().put(f"hcis/provider/{provider_id}", secret)
            return ref
        if secret is not None:
            return self.secrets().put(f"hcis/provider/{provider_id}", secret)
        if secret_ref is None:
            return None
        if looks_like_plaintext_api_key(str(secret_ref)):
            # Never store it. Reject loudly so the caller learns the rule now.
            raise PlaintextSecretRejected({"field": "secret_ref",
                                           "hint": "pass `secret` for the vault, or an existing `secret_ref`"})
        return str(secret_ref)

    def set_secret(self, session: Session, provider_id: str, secret: str) -> dict:
        profile = session.get(ProviderProfile, provider_id)
        if profile is None:
            raise RegistryError("PROVIDER_NOT_FOUND", {"provider_id": provider_id})
        profile.secret_ref = self.secrets().put(f"hcis/provider/{provider_id}", secret)
        session.flush()
        return self.secret_status(session, provider_id)

    def secret_status(self, session: Session, provider_id: str) -> dict:
        profile = session.get(ProviderProfile, provider_id)
        if profile is None:
            raise RegistryError("PROVIDER_NOT_FOUND", {"provider_id": provider_id})
        store = self.secrets()
        configured = False
        if profile.secret_ref:
            try:
                configured = bool(store.get(profile.secret_ref))
            except SecretStoreError as exc:
                return {"provider_id": provider_id, "configured": False,
                        "secret_ref": profile.secret_ref, "error": exc.code}
        return {"provider_id": provider_id, "configured": configured,
                "secret_ref": profile.secret_ref, "backend": self._scheme(profile.secret_ref)}

    def forget_secret(self, session: Session, provider_id: str) -> dict:
        profile = session.get(ProviderProfile, provider_id)
        if profile is None:
            raise RegistryError("PROVIDER_NOT_FOUND", {"provider_id": provider_id})
        self._forget_secret(profile.secret_ref)
        profile.secret_ref = None
        session.flush()
        return self.secret_status(session, provider_id)

    def _forget_secret(self, secret_ref: str | None) -> None:
        if secret_ref:
            self.secrets().delete(secret_ref)

    def secrets(self):
        return self.secret_store or get_secret_store()

    @staticmethod
    def _scheme(secret_ref: str | None) -> str | None:
        if not secret_ref:
            return None
        return str(secret_ref).split("://", 1)[0] if "://" in secret_ref else "RAW"

    # -- provider objects --------------------------------------------------- #
    def build_provider(self, session: Session, provider_id: str, *, transport=None,
                       model_id: str | None = None, secret_store=None):
        info = self.get_provider(session, provider_id)
        if not info["enabled"]:
            raise RegistryError("PROVIDER_DISABLED", {"provider_id": provider_id})
        runtime_config = dict(info["config_json"] or {})
        runtime_config.setdefault("rate_limit", info.get("rate_limit") or {})
        return build_provider(info["provider_type"], base_url=info["base_url"],
                              secret_ref=info["secret_ref"], model_id=model_id,
                              locality=info["locality"], timeout_ms=info["timeout_ms"],
                              config=runtime_config, transport=transport,
                              secret_store=secret_store or self.secrets())

    # -- model discovery ---------------------------------------------------- #
    async def discover(self, session: Session, provider_id: str, *, transport=None,
                       persist: bool = True) -> dict:
        provider = self.build_provider(session, provider_id, transport=transport)
        info = self.get_provider(session, provider_id)
        try:
            records = await provider.discover_models()
            discovery = "auto"
        except ProviderError as exc:
            return {"provider_id": provider_id, "status": exc.code, "models": [],
                    "discovery": "unsupported", "detail": exc.as_dict()}
        created, updated = [], []
        for record in records:
            model = self.upsert_discovered_model(session, provider_id, record, discovery=discovery)
            (created if model["created"] else updated).append(model["model_profile_id"])
        if persist:
            self.kv_write(session, {"last_discovery_at": utcnow().isoformat(),
                                    "discovery_count": len(records),
                                    "provider_type": info["provider_type"]},
                          "discovery", provider_id)
        return {"provider_id": provider_id, "status": "READY", "discovery": discovery,
                "count": len(records), "created": created, "updated": updated,
                "models": [self.model_dict(m) for m in session.scalars(
                    select(ModelProfile).where(ModelProfile.provider_id == provider_id)).all()]}

    def upsert_discovered_model(self, session: Session, provider_id: str, record: dict,
                                *, discovery: str = "auto") -> dict:
        model_id = str(record.get("model_id") or record.get("id") or record.get("name") or "").strip()
        if not model_id:
            raise RegistryError("MODEL_ID_REQUIRED", {"record": _text(record)})
        caps = normalize_capabilities(record if "capabilities" in record or "text" in record else
                                      record.get("capabilities", {}))
        existing = session.scalars(select(ModelProfile).where(
            ModelProfile.provider_id == provider_id, ModelProfile.model_id == model_id)).first()
        caps_payload = capabilities_to_dict(caps)
        caps_payload.update(_default_extras(record.get("provider_type") or "ollama", caps))
        extended = {
            "capability_source": record.get("capability_source") or "PROVIDER_METADATA",
            "discovery": discovery,
            "display_name": record.get("display_name") or record.get("name") or model_id,
            "context_window": _int_or_none(record.get("context_length") or record.get("context_window")),
            "max_output_tokens": _int_or_none(record.get("max_output_tokens")),
            "size_bytes": _int_or_none(record.get("size_bytes") or record.get("size")),
            "parameter_size": record.get("parameter_size"),
            "quantization": record.get("quantization") or record.get("quantization_level"),
            "modified_at": record.get("modified_at"),
            "family": record.get("family"),
            "raw_capabilities": record.get("capabilities"),
            "provider_version": record.get("provider_version"),
            "enabled": True if existing is None else bool((existing.capabilities_json or {}).get("enabled", True)),
            "pricing": (existing.capabilities_json or {}).get("pricing") if existing else None,
            "benchmark": (existing.capabilities_json or {}).get("benchmark") if existing else None,
            "last_health": (existing.capabilities_json or {}).get("last_health") if existing else None,
        }
        if existing is None:
            model = ModelProfile(id=self._new_model_profile_id(provider_id, model_id),
                                 provider_id=provider_id, model_id=model_id,
                                 capabilities_json={**caps_payload, **({"attributes": extended})},
                                 status=ProviderStatus.UNAVAILABLE.value)
            session.add(model)
            created = True
        else:
            previous = dict(existing.capabilities_json or {})
            previous_source = previous.get("capability_source")
            keep_override = previous_source == CapabilitySource.USER_OVERRIDE.value
            merged_caps = {**caps_payload, **(previous.get("capabilities_override") or {})}
            attrs = {**previous.get("attributes", {}), **extended}
            if keep_override:
                attrs["capability_source"] = CapabilitySource.USER_OVERRIDE.value
                merged_caps = {**caps_payload, **{k: v for k, v in previous.items() if k in caps_payload}}
            if previous.get("pricing"):
                attrs["pricing"] = previous["pricing"]
            if previous.get("benchmark"):
                attrs["benchmark"] = previous["benchmark"]
            existing.capabilities_json = {**merged_caps, "capability_source": attrs["capability_source"],
                                          "attributes": attrs}
            if keep_override:
                existing.capabilities_json["capabilities_override"] = previous.get("capabilities_override")
            created = False
        session.flush()
        return {"model_profile_id": existing.id if existing else model.id, "model_id": model_id,
                "created": created}

    def register_manual_model(self, session: Session, provider_id: str, model_id: str, *,
                              capabilities: dict | None = None, context_window: int | None = None,
                              display_name: str | None = None, max_output_tokens: int | None = None,
                              pricing: dict | None = None, tier: int | None = None) -> dict:
        """``docs/20`` §3: when ``/models`` is unsupported the user adds the id and
        the record is flagged ``discovery=manual``."""
        self.get_provider(session, provider_id)
        caps_payload = capabilities_to_dict(normalize_capabilities(capabilities or {"text": True}))
        caps_payload.update({key: bool((capabilities or {}).get(key, False))
                             for key in EXTRA_CAPABILITY_KEYS})
        record = {"model_id": model_id, "discovery": "manual",
                  "capability_source": CapabilitySource.USER_OVERRIDE.value if capabilities
                  else CapabilitySource.BUILT_IN_REGISTRY.value,
                  "display_name": display_name or model_id, "context_window": context_window,
                  "max_output_tokens": max_output_tokens, "pricing": pricing, "tier": tier,
                  "raw_capabilities": sorted(k for k, v in caps_payload.items() if v)}
        existing = session.scalars(select(ModelProfile).where(
            ModelProfile.provider_id == provider_id, ModelProfile.model_id == model_id)).first()
        if existing is not None:
            previous = dict(existing.capabilities_json or {})
            attrs = {**previous.get("attributes", {}), **{k: v for k, v in record.items()
                                                          if v is not None}}
            existing.capabilities_json = {**caps_payload, "capability_source": record["capability_source"],
                                          "discovery": "manual", "attributes": attrs}
            session.flush()
            return self.model_dict(existing)
        model = ModelProfile(id=self._new_model_profile_id(provider_id, model_id),
                             provider_id=provider_id, model_id=model_id,
                             capabilities_json={**caps_payload, "capability_source": record["capability_source"],
                                                "discovery": "manual", "attributes": {
                                                    k: v for k, v in record.items() if k != "model_id"}},
                             status=ProviderStatus.READY.value)
        session.add(model)
        session.flush()
        return self.model_dict(model)

    def list_model_profiles(self, session: Session, *, provider_id: str | None = None,
                            enabled_only: bool = False, locality: str | None = None) -> list[dict]:
        stmt = select(ModelProfile)
        if provider_id:
            stmt = stmt.where(ModelProfile.provider_id == provider_id)
        rows = session.scalars(stmt.order_by(ModelProfile.provider_id, ModelProfile.model_id)).all()
        providers = {p.id: p for p in session.scalars(select(ProviderProfile)).all()}
        out = [self.model_dict(m, providers.get(m.provider_id)) for m in rows]
        if enabled_only:
            out = [m for m in out if m["enabled"]]
        if locality:
            out = [m for m in out if m["locality"] == str(locality).upper()]
        return out

    def get_model_profile(self, session: Session, model_profile_id: str) -> dict:
        model = session.get(ModelProfile, model_profile_id)
        if model is None:
            raise RegistryError("MODEL_PROFILE_NOT_FOUND", {"model_profile_id": model_profile_id})
        return self.model_dict(model)

    def model_dict(self, model: ModelProfile, provider: ProviderProfile | None = None) -> dict:
        payload = dict(model.capabilities_json or {})
        attrs = dict(payload.get("attributes") or {})
        caps = {key: bool(payload.get(key, False)) for key in LOCKED_CAPABILITY_KEYS}
        caps.update({key: bool(payload.get(key, False)) for key in EXTRA_CAPABILITY_KEYS})
        if provider is None:
            # locality is a property of the *provider* row, and routing decisions
            # (privacy gate, LOCAL filters) are made from this dict, so it has to
            # be here rather than something a caller re-queries by hand.
            try:
                owner = object_session(model)
            except Exception:  # a detached instance has no session to ask
                owner = None
            provider = owner.get(ProviderProfile, model.provider_id) if owner is not None else None
        return {"model_profile_id": model.id, "provider_id": model.provider_id,
                "provider_name": getattr(provider, "name", None),
                "locality": (getattr(provider, "locality", None) or "").upper() or None,
                "provider_enabled": bool(getattr(provider, "enabled", False)),
                "model_id": model.model_id, "status": model.status, "capabilities": caps,
                "capability_source": payload.get("capability_source")
                or attrs.get("capability_source") or "BUILT_IN_REGISTRY",
                "discovery": payload.get("discovery") or attrs.get("discovery") or "auto",
                "enabled": bool(attrs.get("enabled", True)),
                "display_name": attrs.get("display_name") or model.model_id,
                "context_window": attrs.get("context_window"),
                "max_output_tokens": attrs.get("max_output_tokens"),
                "size_bytes": attrs.get("size_bytes"), "parameter_size": attrs.get("parameter_size"),
                "quantization": attrs.get("quantization"), "modified_at": attrs.get("modified_at"),
                "provider_version": attrs.get("provider_version"),
                "tier": attrs.get("tier") if attrs.get("tier") is not None
                else _default_tier(attrs.get("parameter_size"), attrs.get("size_bytes")),
                "pricing": attrs.get("pricing"), "benchmark": attrs.get("benchmark"),
                "benchmark_score": (attrs.get("benchmark") or {}).get("score"),
                "last_health": attrs.get("last_health"),
                "last_checked_at": attrs.get("last_checked_at"),
                "created_at": _iso(model.created_at)}

    def set_model_capabilities(self, session: Session, model_profile_id: str, capabilities: dict,
                               *, source: str = CapabilitySource.USER_OVERRIDE.value,
                               context_window: int | None = None) -> dict:
        model = session.get(ModelProfile, model_profile_id)
        if model is None:
            raise RegistryError("MODEL_PROFILE_NOT_FOUND", {"model_profile_id": model_profile_id})
        caps = capabilities_to_dict(normalize_capabilities(capabilities))
        caps.update({key: bool(capabilities.get(key, False)) for key in EXTRA_CAPABILITY_KEYS})
        payload = dict(model.capabilities_json or {})
        attrs = dict(payload.get("attributes") or {})
        payload.update(caps)
        payload["capabilities_override"] = caps
        payload["capability_source"] = source
        attrs["capability_source"] = source
        if context_window is not None:
            attrs["context_window"] = int(context_window)
        model.capabilities_json = {**payload, "attributes": attrs}
        session.flush()
        return self.model_dict(model)

    def record_probe(self, session: Session, model_profile_id: str, evidence: dict) -> dict:
        model = session.get(ModelProfile, model_profile_id)
        if model is None:
            raise RegistryError("MODEL_PROFILE_NOT_FOUND", {"model_profile_id": model_profile_id})
        payload = dict(model.capabilities_json or {})
        attrs = dict(payload.get("attributes") or {})
        if payload.get("capability_source") == CapabilitySource.USER_OVERRIDE.value:
            # A user override outranks a probe: keep the decision, store the evidence.
            attrs["probe_overridden_by_user"] = True
        else:
            probed = evidence.get("capabilities") or {}
            for key, value in probed.items():
                if key in ("text", "vision", "structured_output", "json_schema", "tools",
                           "embeddings", "reasoning"):
                    payload[key] = bool(value) or bool(payload.get(key, False))
            payload["capability_source"] = CapabilitySource.CAPABILITY_PROBE.value
            attrs["capability_source"] = CapabilitySource.CAPABILITY_PROBE.value
        attrs["probe"] = {k: v for k, v in evidence.items() if k != "capabilities"}
        attrs["last_checked_at"] = utcnow().isoformat()
        model.capabilities_json = {**payload, "attributes": attrs}
        model.status = (ProviderStatus.READY.value if evidence.get("ok")
                        else ProviderStatus.DEGRADED.value)
        session.flush()
        return self.model_dict(model)

    def set_model_status(self, session: Session, model_profile_id: str, status: str,
                         *, latency_ms: int | None = None, detail: str | None = None) -> dict:
        model = session.get(ModelProfile, model_profile_id)
        if model is None:
            raise RegistryError("MODEL_PROFILE_NOT_FOUND", {"model_profile_id": model_profile_id})
        model.status = str(status)
        payload = dict(model.capabilities_json or {})
        attrs = dict(payload.get("attributes") or {})
        attrs["last_health"] = {"status": status, "latency_ms": latency_ms, "detail": detail,
                                "checked_at": utcnow().isoformat()}
        attrs["last_checked_at"] = utcnow().isoformat()
        model.capabilities_json = {**payload, "attributes": attrs}
        session.flush()
        return self.model_dict(model)

    def set_model_enabled(self, session: Session, model_profile_id: str, enabled: bool) -> dict:
        model = session.get(ModelProfile, model_profile_id)
        if model is None:
            raise RegistryError("MODEL_PROFILE_NOT_FOUND", {"model_profile_id": model_profile_id})
        payload = dict(model.capabilities_json or {})
        attrs = dict(payload.get("attributes") or {})
        attrs["enabled"] = bool(enabled)
        model.capabilities_json = {**payload, "attributes": attrs}
        session.flush()
        return self.model_dict(model)

    def set_model_pricing(self, session: Session, model_profile_id: str, pricing: dict | None) -> dict:
        model = session.get(ModelProfile, model_profile_id)
        if model is None:
            raise RegistryError("MODEL_PROFILE_NOT_FOUND", {"model_profile_id": model_profile_id})
        payload = dict(model.capabilities_json or {})
        attrs = dict(payload.get("attributes") or {})
        attrs["pricing"] = pricing
        model.capabilities_json = {**payload, "attributes": attrs}
        session.flush()
        return self.model_dict(model)

    def record_benchmark(self, session: Session, model_profile_id: str, metrics: dict,
                         *, benchmark_id: str, benchmark_version: str) -> dict:
        model = session.get(ModelProfile, model_profile_id)
        if model is None:
            raise RegistryError("MODEL_PROFILE_NOT_FOUND", {"model_profile_id": model_profile_id})
        payload = dict(model.capabilities_json or {})
        attrs = dict(payload.get("attributes") or {})
        attrs["benchmark"] = {"benchmark_id": benchmark_id, "version": benchmark_version,
                              "score": metrics.get("score"), "metrics": metrics,
                              "run_at": utcnow().isoformat(),
                              "epistemic_status": "ROUTING_SIGNAL_NOT_HISTORICAL_TRUTH"}
        model.capabilities_json = {**payload, "attributes": attrs}
        session.flush()
        return self.model_dict(model)

    # -- health ------------------------------------------------------------- #
    async def check_provider_health(self, session: Session, provider_id: str, *, transport=None,
                                    propagate_models: bool = True) -> dict:
        info = self.get_provider(session, provider_id)
        if not info["enabled"]:
            return {"provider_id": provider_id, "status": "DISABLED", "models": []}
        provider = self.build_provider(session, provider_id, transport=transport)
        try:
            health = await provider.health_check()
        except Exception as exc:  # pragma: no cover - provider must not raise here
            health = None
            status, detail, latency = "UNAVAILABLE", f"{type(exc).__name__}:{exc}", None
        if health is not None:
            status, detail, latency = health.status, health.detail, health.latency_ms
        self.kv_write(session, {"status": status, "detail": detail, "latency_ms": latency,
                                "checked_at": utcnow().isoformat()}, "health", provider_id)
        out = {"provider_id": provider_id, "status": status, "detail": detail, "latency_ms": latency,
               "models": []}
        if propagate_models:
            for model in session.scalars(select(ModelProfile).where(
                    ModelProfile.provider_id == provider_id)).all():
                model.status = status if status in {*[s.value for s in ProviderStatus]} else "DEGRADED"
                out["models"].append({"model_profile_id": model.id, "model_id": model.model_id,
                                      "status": model.status})
            session.flush()
        return out

    # -- routing policies --------------------------------------------------- #
    def upsert_routing_policy(self, session: Session, task_class: str, *, mode: str,
                              primary_model_profile_id: str | None = None,
                              fallback_model_profile_ids: Iterable[str] | None = None,
                              privacy_requirement: str = "SOURCE_POLICY",
                              min_capabilities: dict | None = None, max_cost: float | None = None,
                              complexity_thresholds: list[dict] | None = None,
                              required_capabilities: Iterable[str] | None = None,
                              notes: str | None = None, max_attempts: int = 3) -> dict:
        task = str(task_class or "").upper()
        if task not in KNOWN_TASK_CLASSES:
            raise RegistryError("UNKNOWN_TASK_CLASS", {"task_class": task,
                                                       "known": sorted(KNOWN_TASK_CLASSES)})
        mode = str(mode or "").upper()
        if mode not in {RoutingMode.FIXED.value, RoutingMode.PREFERRED_WITH_FALLBACK.value,
                        RoutingMode.AUTO.value}:
            raise RegistryError("INVALID_ROUTING_MODE", {"mode": mode})
        if primary_model_profile_id and session.get(ModelProfile, primary_model_profile_id) is None:
            raise RegistryError("PRIMARY_MODEL_PROFILE_NOT_FOUND",
                                {"model_profile_id": primary_model_profile_id})
        fallback_ids = list(fallback_model_profile_ids or [])
        for fid in fallback_ids:
            if session.get(ModelProfile, fid) is None:
                raise RegistryError("FALLBACK_MODEL_PROFILE_NOT_FOUND", {"model_profile_id": fid})
        policy = session.scalars(select(TaskRoutingPolicy).where(
            TaskRoutingPolicy.task_class == task)).first()
        if policy is None:
            policy = TaskRoutingPolicy(id=str(uuid.uuid4()), task_class=task, mode=mode)
            session.add(policy)
        policy.mode = mode
        policy.primary_model_profile_id = primary_model_profile_id
        policy.fallback_model_profile_ids = fallback_ids
        policy.privacy_requirement = str(privacy_requirement or "SOURCE_POLICY")
        session.flush()
        self.kv_write(session, {"task_class": task, "min_capabilities": min_capabilities or {},
                                "max_cost": max_cost,
                                "complexity_thresholds": complexity_thresholds,
                                "required_capabilities": sorted(set(required_capabilities or ())),
                                "notes": notes, "max_attempts": int(max_attempts)},
                      "routing", task)
        return self.get_routing_policy(session, task)

    def get_routing_policy(self, session: Session, task_class: str) -> dict | None:
        task = str(task_class or "").upper()
        policy = session.scalars(select(TaskRoutingPolicy).where(
            TaskRoutingPolicy.task_class == task)).first()
        extra = self.kv_read(session, "routing", task) or {}
        if policy is None and not extra:
            return None
        return {"task_class": task,
                "mode": policy.mode if policy else extra.get("mode", RoutingMode.AUTO.value),
                "primary_model_profile_id": policy.primary_model_profile_id if policy else None,
                "fallback_model_profile_ids": list(policy.fallback_model_profile_ids or []) if policy else [],
                "privacy_requirement": policy.privacy_requirement if policy else "SOURCE_POLICY",
                "policy_id": policy.id if policy else None,
                "min_capabilities": extra.get("min_capabilities", {}),
                "max_cost": extra.get("max_cost"),
                "complexity_thresholds": extra.get("complexity_thresholds"),
                "required_capabilities": extra.get("required_capabilities", []),
                "notes": extra.get("notes"), "max_attempts": extra.get("max_attempts", 3)}

    def list_routing_policies(self, session: Session) -> list[dict]:
        """Every RC0 task class is represented, seeded or configured."""
        existing = {row.task_class: row for row in session.scalars(select(TaskRoutingPolicy)).all()}
        out = []
        for task in [str(t.value) for t in RC0_TASK_CLASSES]:
            view = self.get_routing_policy(session, task)
            if view is None:
                view = {"task_class": task, "mode": RoutingMode.AUTO.value,
                        "primary_model_profile_id": None, "fallback_model_profile_ids": [],
                        "privacy_requirement": "SOURCE_POLICY", "policy_id": None,
                        "min_capabilities": {}, "max_cost": None, "complexity_thresholds": None,
                        "required_capabilities": ["text"], "notes": None, "max_attempts": 3,
                        "seeded_default": True}
            out.append(view)
        for task in sorted(existing):
            if task not in {t["task_class"] for t in out}:
                out.append(self.get_routing_policy(session, task))
        return out

    # -- router input ------------------------------------------------------- #
    def candidate_metas(self, session: Session, *, provider_ids: Iterable[str] | None = None,
                        include_unhealthy: bool = True) -> list[CandidateMeta]:
        stmt = select(ProviderProfile).where(ProviderProfile.enabled.is_(True))
        providers = {p.id: p for p in session.scalars(stmt).all()}
        if provider_ids:
            providers = {pid: p for pid, p in providers.items() if pid in set(provider_ids)}
        metas: list[CandidateMeta] = []
        for model in session.scalars(select(ModelProfile)).all():
            provider = providers.get(model.provider_id)
            if provider is None:
                continue
            view = self.model_dict(model)
            if not view["enabled"]:
                continue
            health = view.get("last_health") or {}
            healthy = model.status in (ProviderStatus.READY.value, ProviderStatus.DEGRADED.value) \
                if model.status else False
            if not healthy and not include_unhealthy:
                continue
            pricing = view.get("pricing") or {}
            metas.append(CandidateMeta(
                model_profile_id=model.id, provider_id=provider.id, provider_type=provider.provider_type,
                model_id=model.model_id, locality=provider.locality, capabilities=view["capabilities"],
                healthy=healthy, health_status=model.status or "UNAVAILABLE",
                benchmark_score=float(view.get("benchmark_score") or 0.0),
                estimated_cost=float(pricing.get("per_million_input", 0) or 0) / 1e6,
                context_window=int(view.get("context_window") or 0),
                tier=int(view.get("tier") or 1),
                privacy_floor="LOCAL_ONLY" if provider.locality == "LOCAL" else "CLOUD_ALLOWED",
                failures_recent=int(health.get("failures_recent") or 0),
                latency_ms=health.get("latency_ms"),
                max_output_tokens=int(view.get("max_output_tokens") or 0)))
        return metas

    # -- ids ---------------------------------------------------------------- #
    @staticmethod
    def _new_provider_id(provider_type: str, name: str) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", f"{provider_type}-{name}".lower()).strip("-")[:40]
        return f"{slug or provider_type}-{uuid.uuid4().hex[:8]}"

    @staticmethod
    def _new_model_profile_id(provider_id: str, model_id: str) -> str:
        digest = hashlib.sha256(f"{provider_id}::{model_id}".encode("utf-8")).hexdigest()[:16]
        return f"mp-{digest}"


def _default_extras(provider_type: str, caps: object) -> dict:
    """Keep the three extra flags exactly as declared — never derive them.

    Deriving ``streaming`` from ``text`` would advertise a transport this build
    does not implement (no provider class streams), and the router would then
    promise streaming to a task that asked for it. An unmeasured flag stays False
    and the task is blocked at the capability gate instead (gate M4).
    """
    flags = caps if isinstance(caps, dict) else capabilities_to_dict(caps)
    return {key: bool(flags.get(key, False)) for key in EXTRA_CAPABILITY_KEYS}


def _int_or_none(value: Any) -> int | None:
    try:
        if value is None or value == "":
            return None
        return int(value)
    except (TypeError, ValueError):
        return None


def _iso(value: Any) -> str | None:
    return value.isoformat() if isinstance(value, datetime) else None


def _default_tier(parameter_size: str | None, size_bytes: int | None) -> int:
    """Operational capability tier (docs/22 §Complexity). Not a truth claim."""
    billions = 0.0
    if parameter_size:
        match = re.search(r"([\d.]+)\s*B", str(parameter_size), re.I)
        if match:
            billions = float(match.group(1))
    if not billions and size_bytes:
        billions = size_bytes / 1e9
    if billions <= 0:
        return 1
    if billions < 4:
        return 1
    if billions < 15:
        return 2
    return 3


def _rc0_realized(provider_type: str) -> bool:
    from .providers import _CLASS_BY_TYPE
    cls = _CLASS_BY_TYPE.get(str(provider_type).lower())
    return bool(getattr(cls, "rc0_realized", False))
