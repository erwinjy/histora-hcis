"""Model provider adapters for the HCIS Model Control Center.

Contract: ``hcis.model_control.contracts.ModelProvider`` (Level-A locked). Every
class here implements the same six methods and returns the same shapes, so no
business service ever needs to know which vendor is behind a call — gate ``M12``
("no provider SDK imported throughout business services") is enforced by keeping
all vendor knowledge in this module.

RC0 real implementations (``docs/20`` §1): ``OllamaProvider``,
``OpenAICompatibleProvider`` (+ its local variant for LM Studio / vLLM /
llama.cpp server) and ``MockProvider``. ``OpenAIProvider`` / ``AnthropicProvider``
/ ``GeminiProvider`` / ``CustomProvider`` are HTTP-level hooks on the same
interface: they need no SDK, and a real base URL + secret makes them usable.

Two cross-cutting rules implemented here:

* **No fabricated usage.** :func:`extract_usage` returns ``usage_unavailable``
  whenever the provider does not report token counts; the ledger stores NULL.
* **Observable transports.** Every HTTP provider funnels requests through
  :meth:`HttpProviderBase._send`, which increments ``transport_hits``. A test can
  therefore prove that a capability/privacy/budget block sent *zero* requests
  rather than trusting a log line.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Protocol, runtime_checkable

import httpx

from .contracts import ModelCapabilities, ProviderHealth
from .secrets import SecretStoreError, get_secret_store

__all__ = [
    "ModelCapabilities", "ProviderHealth", "OllamaProvider", "OpenAICompatibleProvider",
    "OpenAICompatibleLocalProvider", "MockProvider", "OpenAIProvider", "AnthropicProvider",
    "GeminiProvider", "CustomProvider", "ProviderError", "CountingTransport",
    "build_provider", "provider_types", "extract_content", "extract_usage",
    "capabilities_to_dict", "normalize_capabilities", "BUILT_IN_MODEL_REGISTRY",
    "extract_embeddings", "parse_json_object",
]

DEFAULT_OLLAMA_URL = os.environ.get("HCIS_OLLAMA_BASE_URL", "http://127.0.0.1:11434")
PROVIDER_TYPES = ("ollama", "openai_compatible", "openai_compatible_local", "openai_native",
                  "anthropic", "gemini", "custom", "mock")
LOCAL_TYPES = {"ollama", "openai_compatible_local", "mock"}
CAPABILITY_KEYS = ("text", "vision", "structured_output", "json_schema", "tools",
                   "embeddings", "reasoning")
# Ollama >=0.9 lets the *server* constrain decoding with a JSON schema; whether a
# given checkpoint produces valid JSON is a different question and is what
# ``capability_probe`` measures. Recorded as PROVIDER_METADATA with that caveat.
OLLAMA_STRUCTURED_MIN_VERSION = (0, 9)


# --------------------------------------------------------------------------- #
# errors & helpers
# --------------------------------------------------------------------------- #
class ProviderError(RuntimeError):
    """Transport-level failure with a stable code and the HTTP status."""

    def __init__(self, code: str, status: int | None = None, detail: Any = None):
        super().__init__(f"{code}" if status is None else f"{code}:HTTP {status}")
        self.code = code
        self.status = status
        self.detail = detail

    def as_dict(self) -> dict:
        return {"code": self.code, "status": self.status, "detail": _plain(self.detail)}


def _plain(value: Any) -> Any:
    if isinstance(value, (str, int, float, bool, type(None))):
        return value
    if isinstance(value, (list, tuple)):
        return [_plain(v) for v in value][:8]
    if isinstance(value, dict):
        return {str(k): _plain(v) for k, v in list(value.items())[:16]}
    return str(value)[:400]


def capabilities_to_dict(caps: ModelCapabilities) -> dict:
    return {key: bool(getattr(caps, key)) for key in CAPABILITY_KEYS}


def normalize_capabilities(raw: Any) -> ModelCapabilities:
    if isinstance(raw, ModelCapabilities):
        return raw
    if isinstance(raw, (list, tuple)):
        flags = {str(r).lower() for r in raw}
        return ollama_flags_to_capabilities(flags)
    if isinstance(raw, dict):
        def flag(*names, default=False):
            for name in names:
                if name in raw:
                    return bool(raw[name])
            return default
        listed = {str(r).lower() for r in raw.get("capabilities", []) if isinstance(r, str)}
        caps = ollama_flags_to_capabilities(listed) if listed and not any(
            k in raw for k in CAPABILITY_KEYS) else None
        if caps is not None:
            return caps
        return ModelCapabilities(
            text=flag("text", "completion", "supports_text", default=True),
            vision=flag("vision", "image_input", "supports_vision"),
            structured_output=flag("structured_output", "supports_structured_output"),
            json_schema=flag("json_schema", "supports_json_schema"),
            tools=flag("tools", "function_calling", "supports_tools"),
            embeddings=flag("embeddings", "embedding", "supports_embeddings"),
            reasoning=flag("reasoning", "thinking", "supports_reasoning"))
    return ModelCapabilities()


_EMBED_NAME_RE = re.compile(r"(embed|bge|nomic-embed|gte|snowflake-arctic|m3-|jina-embed|e5-|bge-m)", re.I)


def ollama_flags_to_capabilities(flags: set[str]) -> ModelCapabilities:
    return ModelCapabilities(
        text=("completion" in flags) or ("text" in flags) or bool(flags),
        vision="vision" in flags,
        structured_output=("completion" in flags) or bool(flags),
        json_schema=("completion" in flags) or bool(flags),
        tools="tools" in flags,
        embeddings=("embedding" in flags) or ("embeddings" in flags),
        reasoning="thinking" in flags)


def semver_at_least(version: str, minimum: tuple[int, int]) -> bool:
    parts = re.findall(r"\d+", str(version or ""))
    if not parts:
        return False
    major, minor = int(parts[0]), int(parts[1]) if len(parts) > 1 else 0
    return (major, minor) >= minimum


# --------------------------------------------------------------------------- #
# response -> content / usage
# --------------------------------------------------------------------------- #
def extract_content(provider_type: str, raw: dict) -> str:
    """Best-effort assistant text for every supported wire format."""
    if not isinstance(raw, dict):
        return ""
    ptype = (provider_type or "").lower()
    try:
        if ptype == "ollama":
            msg = raw.get("message") or {}
            content = msg.get("content")
            if content is None and "response" in raw:  # /api/generate
                content = raw.get("response")
            if content is None and raw.get("choices"):
                content = (raw["choices"][0].get("message") or {}).get("content")
            return str(content or "")
        if ptype in ("openai_compatible", "openai_compatible_local", "openai_native", "custom"):
            choices = raw.get("choices") or []
            if not choices:
                return str(raw.get("content") or raw.get("output_text") or "")
            message = choices[0].get("message") or {}
            content = message.get("content")
            if isinstance(content, list):  # content-part arrays
                content = "".join(str(part.get("text", "")) for part in content
                                  if isinstance(part, dict))
            if not content:
                content = choices[0].get("text") or ""
            return str(content or "")
        if ptype == "anthropic":
            blocks = raw.get("content") or []
            if isinstance(blocks, str):
                return blocks
            return "".join(str(b.get("text", "")) for b in blocks if isinstance(b, dict) and b.get("type") == "text")
        if ptype == "gemini":
            candidates = raw.get("candidates") or []
            if not candidates:
                return ""
            parts = ((candidates[0].get("content") or {}).get("parts")) or []
            return "".join(str(p.get("text", "")) for p in parts if isinstance(p, dict))
        if ptype == "mock":
            message = raw.get("message") or {}
            return str(message.get("content") or raw.get("content") or "")
    except (AttributeError, TypeError):
        return ""
    return str(raw.get("content") or "")


def extract_usage(provider_type: str, raw: dict) -> dict:
    """Token accounting that never invents numbers.

    Always returns a dict with ``input_tokens``/``output_tokens``/``cached_tokens``
    and ``usage_unavailable``; when the provider omitted usage the token fields
    stay ``None`` and ``usage_unavailable`` is True (``docs/20`` §12).
    """
    tokens: dict[str, Any] = {"input_tokens": None, "output_tokens": None,
                             "cached_tokens": None, "usage_unavailable": True,
                             "usage_source": "NONE"}
    if not isinstance(raw, dict):
        return tokens
    ptype = (provider_type or "").lower()
    try:
        if ptype in ("ollama", "mock"):
            # MockProvider mirrors Ollama's response shape so usage paths stay testable.
            pin, pout = raw.get("prompt_eval_count"), raw.get("eval_count")
            if pin is not None or pout is not None:
                tokens.update(input_tokens=int(pin or 0), output_tokens=int(pout or 0),
                              cached_tokens=int(raw.get("prompt_eval_cached_count") or 0),
                              usage_unavailable=False, usage_source="OLLAMA_EVAL_COUNTS",
                              total_duration_ms=_ms(raw.get("total_duration")),
                              load_duration_ms=_ms(raw.get("load_duration")),
                              eval_duration_ms=_ms(raw.get("eval_duration")),
                              done_reason=raw.get("done_reason"))
            return tokens
        usage = raw.get("usage") or raw.get("usageMetadata") or {}
        if ptype in ("gemini",):
            pin = usage.get("promptTokenCount")
            pout = usage.get("candidatesTokenCount")
            if pin is not None or pout is not None:
                tokens.update(input_tokens=int(pin or 0), output_tokens=int(pout or 0),
                              cached_tokens=int(usage.get("cachedContentTokenCount") or 0),
                              usage_unavailable=False, usage_source="GEMINI_USAGE_METADATA")
            return tokens
        pin = usage.get("prompt_tokens", usage.get("input_tokens"))
        pout = usage.get("completion_tokens", usage.get("output_tokens"))
        if pin is not None or pout is not None:
            details = usage.get("prompt_tokens_details") or usage.get("input_tokens_details") or {}
            cached = details.get("cached_tokens") if isinstance(details, dict) else None
            tokens.update(input_tokens=int(pin or 0), output_tokens=int(pout or 0),
                          cached_tokens=int(cached or 0) if cached is not None else None,
                          usage_unavailable=False, usage_source=f"{ptype.upper()}_USAGE")
    except (TypeError, ValueError):
        return {"input_tokens": None, "output_tokens": None, "cached_tokens": None,
                "usage_unavailable": True, "usage_source": "UNPARSEABLE"}
    return tokens


def extract_embeddings(provider_type: str, raw: dict) -> list[list[float]]:
    """Normalise the three embedding payload shapes HCIS supports.

    Ollama ``/api/embed`` -> ``{"embeddings": [[...]]}``; OpenAI-compatible
    ``/embeddings`` -> ``{"data": [{"embedding": [...]}]}``; a bare
    ``{"embedding": [...]}``. An empty list means no vector, never a zero vector.
    """
    if not isinstance(raw, dict):
        return []
    vectors = raw.get("embeddings")
    if isinstance(vectors, list):
        return [[float(x) for x in v] for v in vectors if isinstance(v, list)]
    data = raw.get("data")
    if isinstance(data, list):
        return [[float(x) for x in d["embedding"]] for d in data
                if isinstance(d, dict) and isinstance(d.get("embedding"), list)]
    single = raw.get("embedding")
    if isinstance(single, list):
        return [[float(x) for x in single]]
    return []


def _ms(nanos: Any) -> int | None:
    try:
        return int(int(nanos) / 1_000_000)
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------- #
# built-in capability registry (docs/20 §4 "built-in registry")
# --------------------------------------------------------------------------- #
BUILT_IN_MODEL_REGISTRY: dict[str, dict] = {
    "gpt-4o": {"context_window": 128000, "capabilities": {"text": True, "vision": True,
              "structured_output": True, "json_schema": True, "tools": True, "reasoning": False}},
    "gpt-4o-mini": {"context_window": 128000, "capabilities": {"text": True, "vision": True,
                    "structured_output": True, "json_schema": True, "tools": True}},
    "gpt-4.1": {"context_window": 1000000, "capabilities": {"text": True, "vision": True,
                "structured_output": True, "json_schema": True, "tools": True}},
    "o3-mini": {"context_window": 200000, "capabilities": {"text": True, "reasoning": True,
                "structured_output": True, "json_schema": True}},
    "text-embedding-3-small": {"context_window": 8191, "capabilities": {"text": False,
                               "embeddings": True}},
    "text-embedding-3-large": {"context_window": 8191, "capabilities": {"text": False,
                               "embeddings": True}},
    "claude-3-5-sonnet": {"context_window": 200000, "capabilities": {"text": True, "vision": True,
                          "tools": True, "structured_output": True, "json_schema": True}},
    "claude-3-5-haiku": {"context_window": 200000, "capabilities": {"text": True, "vision": True,
                         "tools": True, "structured_output": True, "json_schema": True}},
    "gemini-1.5-pro": {"context_window": 1000000, "capabilities": {"text": True, "vision": True,
                       "tools": True, "structured_output": True, "json_schema": True}},
    "gemini-2.0-flash": {"context_window": 1048576, "capabilities": {"text": True, "vision": True,
                         "tools": True, "structured_output": True, "json_schema": True}},
}


def built_in_lookup(model_id: str) -> tuple[dict | None, str | None]:
    """Longest-prefix match so ``gpt-4o-2024-08-06`` still hits ``gpt-4o``."""
    mid = str(model_id or "").lower()
    best: tuple[int, str, dict] | None = None
    for key, value in BUILT_IN_MODEL_REGISTRY.items():
        if mid.startswith(key.lower()) and (best is None or len(key) > best[0]):
            best = (len(key), key, value)
    if best is None:
        return None, None
    return best[2], best[1]


# --------------------------------------------------------------------------- #
# transport seam
# --------------------------------------------------------------------------- #
class CountingTransport(httpx.AsyncBaseTransport):
    """Wraps any transport and counts requests that actually left the process.

    ``httpx.MockTransport(CountingTransport(handler))`` is how the tests prove a
    blocked route sent zero bytes.
    """

    def __init__(self, inner: httpx.AsyncBaseTransport | None = None):
        self.inner = inner
        self.hits: list[dict] = []

    @property
    def count(self) -> int:
        return len(self.hits)

    async def handle_async_request(self, request: httpx.Request) -> httpx.Response:
        self.hits.append({"method": request.method, "url": str(request.url),
                          "host": request.url.host, "path": request.url.path})
        if self.inner is None:
            return httpx.Response(500, json={"error": "NO_INNER_TRANSPORT"})
        return await self.inner.handle_async_request(request)


@runtime_checkable
class SupportsDiscovery(Protocol):
    async def discover_models(self) -> list[dict]: ...


class HttpProviderBase:
    """Shared HTTP plumbing: one send path, measured latency, observable hits."""

    provider_type = "generic"
    locality = "CLOUD"
    requires_secret = True
    rc0_realized = False

    def __init__(self, *, base_url: str = "", api_key: str | None = None,
                 secret_ref: str | None = None, secret_store: Any = None,
                 timeout_ms: int = 120000, headers: dict | None = None,
                 model_id: str | None = None, locality: str | None = None,
                 transport: httpx.AsyncBaseTransport | None = None,
                 config: dict | None = None):
        self.base_url = str(base_url or "").rstrip("/")
        self.secret_ref = secret_ref
        self.secret_store = secret_store
        self.timeout_ms = int(timeout_ms or 120000)
        self._inline_api_key = api_key  # legacy compat; registry passes secret_ref instead
        self.model_id = model_id
        if locality:
            self.locality = str(locality).upper()
        self._extra_headers = dict(headers or {})
        self._transport = transport
        self.config = dict(config or {})
        self.transport_hits: list[dict] = []
        self.last_latency_ms: int | None = None
        self._caps_cache: dict[str, tuple[ModelCapabilities, dict]] = {}
        self.version: str | None = None

    # -- secrets ----------------------------------------------------------- #
    def resolve_secret(self) -> str | None:
        if self._inline_api_key:
            return self._inline_api_key
        if not self.secret_ref:
            return None
        store = self.secret_store or get_secret_store()
        return store.get(self.secret_ref)

    def auth_headers(self) -> dict:
        secret = None
        try:
            secret = self.resolve_secret()
        except SecretStoreError as exc:
            raise ProviderError("SECRET_UNAVAILABLE", detail=exc.code) from exc
        if secret:
            return {"Authorization": f"Bearer {secret}"}
        return {}

    # -- HTTP -------------------------------------------------------------- #
    def _client(self) -> httpx.AsyncClient:
        headers = {"Content-Type": "application/json", **self.auth_headers(), **self._extra_headers}
        return httpx.AsyncClient(headers=headers, timeout=httpx.Timeout(self.timeout_ms / 1000.0),
                                transport=self._transport)

    async def _send(self, method: str, url: str, *, json_body: dict | None = None,
                    params: dict | None = None) -> dict:
        start = time.perf_counter()
        try:
            async with self._client() as client:
                response = await client.request(method, url, json=json_body, params=params)
        except httpx.TimeoutException as exc:
            self.last_latency_ms = int((time.perf_counter() - start) * 1000)
            raise ProviderError("PROVIDER_TIMEOUT", detail=f"{method} {url}") from exc
        except httpx.HTTPError as exc:
            self.last_latency_ms = int((time.perf_counter() - start) * 1000)
            raise ProviderError("PROVIDER_UNREACHABLE",
                                detail=f"{type(exc).__name__}: {method} {url}") from exc
        self.last_latency_ms = int((time.perf_counter() - start) * 1000)
        self.transport_hits.append({"method": method, "url": url, "status": response.status_code,
                                   "latency_ms": self.last_latency_ms})
        if response.status_code in (401, 403):
            raise ProviderError("AUTH_ERROR", status=response.status_code, detail=_plain(response.text))
        if response.status_code == 429:
            raise ProviderError("RATE_LIMITED", status=response.status_code,
                                detail={"retry_after": response.headers.get("retry-after"),
                                        "body": _plain(response.text)})
        if response.status_code >= 400:
            raise ProviderError("HTTP_ERROR", status=response.status_code, detail=_plain(response.text))
        try:
            return response.json()
        except (json.JSONDecodeError, ValueError) as exc:
            raise ProviderError("BAD_PROVIDER_JSON", status=response.status_code,
                                detail=_plain(response.text)) from exc

    async def _get(self, path: str, params: dict | None = None) -> dict:
        return await self._send("GET", self._url(path), params=params)

    async def _post(self, path: str, body: dict) -> dict:
        return await self._send("POST", self._url(path), json_body=body)

    def _url(self, path: str) -> str:
        return f"{self.base_url}/{path.lstrip('/')}"

    # -- protocol ---------------------------------------------------------- #
    async def list_models(self) -> list[dict]:
        raise NotImplementedError

    async def discover_models(self) -> list[dict]:
        """Normalized discovery records (``docs/20`` §3). Defaults to raw list."""
        return [self._normalize_discovery(item) for item in await self.list_models()]

    def _normalize_discovery(self, item: Any) -> dict:
        if isinstance(item, str):
            return {"model_id": item, "discovery": "auto", "capability_source": "BUILT_IN_REGISTRY"}
        if not isinstance(item, dict):
            return {"model_id": str(item), "discovery": "auto"}
        mid = item.get("model") or item.get("name") or item.get("id") or ""
        details = item.get("details") or {}
        out = {
            "model_id": str(mid), "name": str(item.get("name") or mid),
            "size_bytes": item.get("size"), "parameter_size": details.get("parameter_size"),
            "quantization": details.get("quantization_level"),
            "modified_at": item.get("modified_at"), "family": details.get("family"),
            "context_length": details.get("context_length"),
            "embedding_length": details.get("embedding_length"),
            "capabilities": item.get("capabilities") or [], "discovery": "auto",
            "capability_source": "PROVIDER_METADATA",
            "digest": item.get("digest"),
        }
        return out

    async def health_check(self) -> ProviderHealth:
        start = time.perf_counter()
        try:
            models = await self.list_models()
        except ProviderError as exc:
            return ProviderHealth(status="AUTH_ERROR" if exc.code == "AUTH_ERROR" else
                                  ("RATE_LIMITED" if exc.code == "RATE_LIMITED" else "UNAVAILABLE"),
                                  latency_ms=int((time.perf_counter() - start) * 1000),
                                  detail=f"{exc.code}:{_plain(exc.detail)}")
        except Exception as exc:  # pragma: no cover - defensive
            return ProviderHealth(status="UNAVAILABLE", detail=f"{type(exc).__name__}:{exc}")
        return ProviderHealth(status="READY", latency_ms=int((time.perf_counter() - start) * 1000),
                              detail=f"{len(models)} models")

    async def complete(self, request: dict) -> dict:
        raise NotImplementedError

    async def structured_extract(self, request: dict, json_schema: dict) -> dict:
        raise NotImplementedError

    async def embed(self, request: dict) -> dict:
        raise NotImplementedError

    async def capabilities(self, model_id: str) -> ModelCapabilities:
        raise NotImplementedError

    def record_hit(self) -> int:
        return len(self.transport_hits)

    async def close(self) -> None:  # symmetric with the Protocol; nothing pooled
        return None


# --------------------------------------------------------------------------- #
# Ollama
# --------------------------------------------------------------------------- #
class OllamaProvider(HttpProviderBase):
    """Local Ollama server adapter. Fully realized for RC0 (``docs/20`` §1)."""

    provider_type = "ollama"
    locality = "LOCAL"
    requires_secret = False
    rc0_realized = True

    def __init__(self, base_url: str = DEFAULT_OLLAMA_URL, **kwargs: Any):
        kwargs.setdefault("timeout_ms", int(os.environ.get("HCIS_OLLAMA_TIMEOUT_MS", 300000)))
        kwargs["locality"] = kwargs.get("locality") or "LOCAL"
        super().__init__(base_url=base_url, **kwargs)

    # -- discovery --------------------------------------------------------- #
    async def list_models(self) -> list[dict]:
        payload = await self._get("/api/tags")
        return payload.get("models", [])

    async def server_version(self) -> str | None:
        if self.version is None:
            payload = await self._get("/api/version")
            self.version = str(payload.get("version") or "") or None
        return self.version

    async def discover_models(self) -> list[dict]:
        """Auto-discover installed models with size/quant/context/capabilities."""
        raw_models = await self.list_models()
        version = None
        try:
            version = await self.server_version()
        except ProviderError:
            pass
        structured = True
        if version and not semver_at_least(version, OLLAMA_STRUCTURED_MIN_VERSION):
            structured = False
        records = []
        for item in raw_models:
            record = self._normalize_discovery(item)
            flags = {str(c).lower() for c in record.get("capabilities") or []}
            caps = ollama_flags_to_capabilities(flags)
            if not structured:
                caps = ModelCapabilities(**{**capabilities_to_dict(caps),
                                            "structured_output": False, "json_schema": False})
            else:
                caps = ModelCapabilities(**{**capabilities_to_dict(caps),
                                            "structured_output": True, "json_schema": True})
            if not record["context_length"]:
                record["context_length"] = await self._context_length(record["model_id"])
            record["display_name"] = record["model_id"]
            record["caps"] = caps
            record.update({"text": True, "vision": caps.vision, "tools": caps.tools,
                           "embeddings": caps.embeddings, "reasoning": caps.reasoning,
                           "structured_output": caps.structured_output,
                           "json_schema": caps.json_schema,
                           "provider_version": version,
                           "capability_source": "PROVIDER_METADATA"})
            records.append(record)
        return records

    async def _context_length(self, model_id: str) -> int | None:
        try:
            show = await self._post("/api/show", {"model": model_id})
        except ProviderError:
            return None
        details = show.get("details") or {}
        if details.get("context_length"):
            return int(details["context_length"])
        info = show.get("model_info") or {}
        for key, value in info.items():
            if key.endswith("context_length") and isinstance(value, (int, float)):
                return int(value)
        return None

    async def show(self, model_id: str) -> dict:
        return await self._post("/api/show", {"model": model_id})

    # -- capabilities ------------------------------------------------------ #
    async def capabilities(self, model_id: str) -> ModelCapabilities:
        cached = self._caps_cache.get(model_id)
        if cached:
            return cached[0]
        try:
            for record in await self.discover_models():
                if record["model_id"] == model_id:
                    caps = record["caps"]
                    self._caps_cache[model_id] = (caps, {"capability_source": "PROVIDER_METADATA",
                                                         "context_window": record.get("context_length")})
                    return caps
        except ProviderError:
            pass
        fallback = normalize_capabilities(built_in_lookup(model_id)[0] or {})
        self._caps_cache[model_id] = (fallback, {"capability_source": "BUILT_IN_REGISTRY"})
        return fallback

    async def capability_evidence(self, model_id: str) -> dict:
        caps = await self.capabilities(model_id)
        meta = self._caps_cache.get(model_id, (None, {}))[1]
        return {"capabilities": capabilities_to_dict(caps), "capability_source": meta.get("capability_source"),
                "context_window": meta.get("context_window")}

    async def capability_probe(self, model_id: str, *, probe_embeddings: bool = False,
                               num_predict: int = 48) -> dict:
        """Live measurement — the only source that can prove a *checkpoint* emits
        valid constrained JSON. Never infers success from an empty completion.

        ``probe_embeddings`` is opt-in: on this server build ``/api/embed`` against
        a non-embedding checkpoint does not fail fast, it blocks (measured: >30s no
        response), so embedding support is taken from provider metadata plus a
        name heuristic instead of a blind probe.
        """
        evidence: dict[str, Any] = {"model_id": model_id, "provider_type": self.provider_type,
                                    "probes": {}, "capability_source": "CAPABILITY_PROBE"}
        meta_caps = await self.capabilities(model_id)
        completion = await self._probe_completion(model_id, num_predict=num_predict)
        evidence["probes"]["completion"] = completion
        structured = await self._probe_structured(model_id, num_predict=num_predict)
        evidence["probes"]["structured_output"] = structured
        flags = capabilities_to_dict(meta_caps)
        flags["text"] = bool(completion.get("ok")) or flags["text"]
        flags["structured_output"] = bool(structured.get("valid_json")) or flags["structured_output"]
        flags["json_schema"] = bool(structured.get("valid_json")) or flags["json_schema"]
        if probe_embeddings:
            embed_probe = await self._probe_embeddings(model_id)
            evidence["probes"]["embeddings"] = embed_probe
            flags["embeddings"] = bool(embed_probe.get("ok"))
        else:
            evidence["probes"]["embeddings"] = {"skipped": True,
                                               "reason": "NON_FAIL_FAST_ENDPOINT_MEASURED"}
        caps = normalize_capabilities(flags)
        self._caps_cache[model_id] = (caps, {"capability_source": "CAPABILITY_PROBE",
                                            "context_window": None})
        evidence["capabilities"] = capabilities_to_dict(caps)
        evidence["ok"] = bool(completion.get("ok"))
        return evidence

    async def _probe_completion(self, model_id: str, *, num_predict: int) -> dict:
        try:
            raw = await self.complete({"model": model_id, "stream": False, "think": False,
                                       "messages": [{"role": "user",
                                                     "content": "Reply with exactly the word: READY"}],
                                       "options": {"num_predict": num_predict, "temperature": 0}})
        except ProviderError as exc:
            return {"ok": False, "failure": exc.as_dict()}
        content = extract_content(self.provider_type, raw).strip()
        usage = extract_usage(self.provider_type, raw)
        if not content:
            # Real quirk of thinking checkpoints on a tiny budget: empty content is
            # a recorded failure, never a success.
            return {"ok": False, "failure": "EMPTY_OUTPUT", "usage": usage,
                    "done_reason": raw.get("done_reason")}
        return {"ok": True, "chars": len(content), "usage": usage, "done_reason": raw.get("done_reason")}

    async def _probe_structured(self, model_id: str, *, num_predict: int) -> dict:
        schema = {"type": "object", "properties": {"status": {"type": "string"}},
                  "required": ["status"], "additionalProperties": False}
        try:
            raw = await self.structured_extract(
                {"model": model_id, "stream": False, "think": False,
                 "messages": [{"role": "user", "content": "Emit JSON {\"status\":\"ok\"} and nothing else."}],
                 "options": {"num_predict": max(32, num_predict), "temperature": 0}}, schema)
        except ProviderError as exc:
            return {"ok": False, "valid_json": False, "failure": exc.as_dict()}
        content = extract_content(self.provider_type, raw)
        parsed, error = parse_json_object(content)
        return {"ok": parsed is not None, "valid_json": parsed is not None,
                "content_chars": len(content), "error": error,
                "usage": extract_usage(self.provider_type, raw)}

    async def _probe_embeddings(self, model_id: str) -> dict:
        try:
            raw = await self.embed({"model": model_id, "input": ["probe"],
                                    "options": {"num_predict": 1}})
        except ProviderError as exc:
            return {"ok": False, "failure": exc.as_dict()}
        vectors = raw.get("embeddings") if isinstance(raw, dict) else None
        return {"ok": bool(vectors), "dim": len(vectors[0]) if vectors else 0}

    # -- calls ------------------------------------------------------------- #
    async def complete(self, request: dict) -> dict:
        payload = dict(request or {})
        payload.setdefault("stream", False)
        payload.setdefault("model", self.model_id)
        return await self._post("/api/chat", payload)

    async def structured_extract(self, request: dict, json_schema: dict) -> dict:
        payload = dict(request or {})
        payload["format"] = json_schema
        payload.setdefault("options", {})
        if isinstance(payload["options"], dict):
            payload["options"].setdefault("temperature", 0)
        return await self._post("/api/chat", payload)

    async def embed(self, request: dict) -> dict:
        payload = dict(request or {})
        payload.setdefault("model", self.model_id)
        return await self._post("/api/embed", payload)

    async def health_check(self) -> ProviderHealth:
        start = time.perf_counter()
        try:
            models = await self.list_models()
        except ProviderError as exc:
            return ProviderHealth(status="AUTH_ERROR" if exc.code == "AUTH_ERROR" else "UNAVAILABLE",
                                  latency_ms=int((time.perf_counter() - start) * 1000),
                                  detail=f"{exc.code}:{_plain(exc.detail)}")
        version = None
        try:
            version = await self.server_version()
        except ProviderError:
            pass
        return ProviderHealth(status="READY", latency_ms=int((time.perf_counter() - start) * 1000),
                              detail=f"{len(models)} models, ollama {version}")


# --------------------------------------------------------------------------- #
# OpenAI-compatible family
# --------------------------------------------------------------------------- #
class OpenAICompatibleProvider(HttpProviderBase):
    """Any ``/v1/models`` + ``/v1/chat/completions`` server. RC0-realized."""

    provider_type = "openai_compatible"
    locality = "CLOUD"
    requires_secret = True
    rc0_realized = True

    def __init__(self, base_url: str = "", api_key: str | None = None,
                 secret_ref: str | None = None, **kwargs: Any):
        super().__init__(base_url=base_url, api_key=api_key, secret_ref=secret_ref, **kwargs)

    # -- discovery --------------------------------------------------------- #
    async def list_models(self) -> list[dict]:
        """``/models`` then ``/v1/models``. A reachable server that returns no model
        list is reported as unsupported (so the caller uses a manual model id) rather
        than as an empty inventory — the two are different facts."""
        last_status: int | None = None
        for path in ("/models", "/v1/models"):
            try:
                payload = await self._get(path)
            except ProviderError as exc:
                if exc.status == 404:
                    last_status = exc.status
                    continue
                raise
            if isinstance(payload, dict):
                for key in ("data", "models"):
                    if isinstance(payload.get(key), list):
                        return payload[key]
            last_status = last_status or 200
        raise ProviderError("DISCOVERY_UNSUPPORTED", status=last_status,
                            detail="no /models listing; use manual model ids")

    async def discover_models(self) -> list[dict]:
        records = []
        for item in await self.list_models():
            if isinstance(item, str):
                records.append({"model_id": item, "name": item, "discovery": "auto",
                                "capability_source": "BUILT_IN_REGISTRY"})
                continue
            mid = str(item.get("id") or item.get("name") or "")
            built_in, matched_key = built_in_lookup(mid)
            caps = normalize_capabilities((built_in or {}).get("capabilities") or {})
            records.append({"model_id": mid, "name": mid, "discovery": "auto",
                            "created": item.get("created"), "owned_by": item.get("owned_by"),
                            "context_length": (built_in or {}).get("context_window"),
                            "capabilities": sorted(k for k, v in capabilities_to_dict(caps).items() if v),
                            "capability_source": "BUILT_IN_REGISTRY" if built_in else "PROVIDER_METADATA",
                            "registry_match": matched_key})
        return records

    async def capabilities(self, model_id: str) -> ModelCapabilities:
        cached = self._caps_cache.get(model_id)
        if cached:
            return cached[0]
        built_in, key = built_in_lookup(model_id)
        if built_in:
            caps = normalize_capabilities(built_in.get("capabilities") or {})
            self._caps_cache[model_id] = (caps, {"capability_source": "BUILT_IN_REGISTRY",
                                                "context_window": built_in.get("context_window")})
            return caps
        try:
            for record in await self.discover_models():
                if record["model_id"] == model_id and record.get("capabilities"):
                    caps = normalize_capabilities(record)
                    self._caps_cache[model_id] = (caps, {"capability_source": "PROVIDER_METADATA"})
                    return caps
        except ProviderError:
            pass
        caps = ModelCapabilities(structured_output=True, json_schema=True)
        self._caps_cache[model_id] = (caps, {"capability_source": "CAPABILITY_PROBE_PENDING"})
        return caps

    def set_capabilities(self, model_id: str, caps: ModelCapabilities, source: str = "USER_OVERRIDE",
                         context_window: int | None = None) -> None:
        self._caps_cache[model_id] = (caps, {"capability_source": source,
                                             "context_window": context_window})

    # -- calls ------------------------------------------------------------- #
    async def complete(self, request: dict) -> dict:
        payload = dict(request or {})
        payload.setdefault("model", self.model_id)
        payload.setdefault("stream", False)
        return await self._post("/chat/completions", payload)

    async def structured_extract(self, request: dict, json_schema: dict) -> dict:
        payload = dict(request or {})
        payload.setdefault("model", self.model_id)
        payload.setdefault("stream", False)
        payload["response_format"] = {"type": "json_schema",
                                      "json_schema": {"name": payload.pop("schema_name", "hcis"),
                                                      "strict": True, "schema": json_schema}}
        return await self._post("/chat/completions", payload)

    async def structured_extract_json_object(self, request: dict, json_schema: dict) -> dict:
        """Degraded constrained mode for servers that reject ``json_schema``."""
        payload = dict(request or {})
        payload.setdefault("model", self.model_id)
        payload.setdefault("stream", False)
        payload["response_format"] = {"type": "json_object"}
        return await self._post("/chat/completions", payload)

    async def embed(self, request: dict) -> dict:
        payload = dict(request or {})
        payload.setdefault("model", self.model_id)
        return await self._post("/embeddings", payload)

    # -- ops --------------------------------------------------------------- #
    async def test_connection(self) -> dict:
        """M2 'test connection' — discovery, auth, and one real completion."""
        result: dict[str, Any] = {"provider_type": self.provider_type, "base_url": self.base_url,
                                 "secret_ref": self.secret_ref, "checks": {}}
        start = time.perf_counter()
        try:
            models = await self.list_models()
            result["checks"]["discovery"] = {"ok": True, "count": len(models),
                                             "discovery": "auto"}
        except ProviderError as exc:
            if exc.code == "AUTH_ERROR":
                result["checks"]["auth"] = {"ok": False, "status": exc.status}
                result["status"] = "AUTH_ERROR"
                result["checks"]["discovery"] = {"ok": False, "failure": exc.as_dict()}
                return result
            if exc.code == "DISCOVERY_UNSUPPORTED":
                result["checks"]["discovery"] = {"ok": False, "discovery": "manual",
                                                 "reason": exc.code}
            else:
                result["checks"]["discovery"] = {"ok": False, "failure": exc.as_dict()}
                result["status"] = "UNAVAILABLE"
                return result
        result["checks"]["auth"] = {"ok": True, "mode": "bearer" if (self.secret_ref or self._inline_api_key)
                                    else "none"}
        probe_model = self.model_id or (str((models[0].get("id") if models and isinstance(models[0], dict)
                                            else models[0]) if models else ""))
        if probe_model:
            try:
                raw = await self.complete({"model": probe_model,
                                           "messages": [{"role": "user", "content": "ping"}],
                                           "max_tokens": 16})
                content = extract_content(self.provider_type, raw)
                result["checks"]["completion"] = {"ok": bool(content.strip()),
                                                  "empty_output": not content.strip(),
                                                  "usage": extract_usage(self.provider_type, raw)}
            except ProviderError as exc:
                result["checks"]["completion"] = {"ok": False, "failure": exc.as_dict()}
        result["latency_ms"] = int((time.perf_counter() - start) * 1000)
        completion_ok = result["checks"].get("completion", {}).get("ok")
        result["status"] = "READY" if completion_ok else "DEGRADED"
        return result

    async def health_check(self) -> ProviderHealth:
        start = time.perf_counter()
        try:
            models = await self.list_models()
            return ProviderHealth(status="READY", latency_ms=int((time.perf_counter() - start) * 1000),
                                  detail=f"{len(models)} models")
        except ProviderError as exc:
            status = {"AUTH_ERROR": "AUTH_ERROR", "RATE_LIMITED": "RATE_LIMITED"}.get(exc.code, "UNAVAILABLE")
            return ProviderHealth(status=status, latency_ms=int((time.perf_counter() - start) * 1000),
                                  detail=f"{exc.code}:{_plain(exc.detail)}")


class OpenAICompatibleLocalProvider(OpenAICompatibleProvider):
    """LM Studio / vLLM / llama.cpp server / Ollama's own /v1 endpoint."""

    provider_type = "openai_compatible_local"
    locality = "LOCAL"
    requires_secret = False


class OpenAIProvider(OpenAICompatibleProvider):
    """Native OpenAI hook: same wire path, pinned defaults, no SDK import."""

    provider_type = "openai_native"
    locality = "CLOUD"
    rc0_realized = False

    def __init__(self, base_url: str = "https://api.openai.com/v1", **kwargs: Any):
        super().__init__(base_url=base_url, **kwargs)
        self.config.setdefault("organization", kwargs.get("organization"))
        self.config.setdefault("project", kwargs.get("project"))

    def auth_headers(self) -> dict:
        headers = super().auth_headers()
        if self.config.get("organization"):
            headers["OpenAI-Organization"] = str(self.config["organization"])
        if self.config.get("project"):
            headers["OpenAI-Project"] = str(self.config["project"])
        return headers


# --------------------------------------------------------------------------- #
# Anthropic / Gemini / custom hooks
# --------------------------------------------------------------------------- #
class AnthropicProvider(HttpProviderBase):
    provider_type = "anthropic"
    locality = "CLOUD"
    rc0_realized = False

    def __init__(self, base_url: str = "https://api.anthropic.com", **kwargs: Any):
        super().__init__(base_url=base_url, **kwargs)

    def auth_headers(self) -> dict:
        secret = None
        try:
            secret = self.resolve_secret()
        except SecretStoreError as exc:
            raise ProviderError("SECRET_UNAVAILABLE", detail=exc.code) from exc
        headers = {"anthropic-version": self.config.get("api_version", "2023-06-01")}
        if secret:
            headers["x-api-key"] = secret
        return headers

    async def list_models(self) -> list[dict]:
        payload = await self._get("/v1/models")
        return payload.get("data", []) if isinstance(payload, dict) else []

    async def complete(self, request: dict) -> dict:
        payload = dict(request or {})
        payload.setdefault("model", self.model_id)
        payload.setdefault("max_tokens", int(self.config.get("max_tokens", 1024)))
        payload.setdefault("stream", False)
        if "messages" not in payload and "prompt" in payload:
            payload["messages"] = [{"role": "user", "content": payload.pop("prompt")}]
        return await self._post("/v1/messages", payload)

    async def structured_extract(self, request: dict, json_schema: dict) -> dict:
        payload = dict(request or {})
        payload["messages"] = list(payload.get("messages") or [])
        instruction = ("Respond ONLY with a single JSON object that validates against this JSON Schema. "
                       f"Schema: {json.dumps(json_schema, ensure_ascii=False)}")
        if "system" in payload:
            payload["system"] = f"{payload['system']}\n{instruction}"
        else:
            payload["system"] = instruction
        return _wrap_parsed(await self.complete(payload), json_schema, self.provider_type)

    async def embed(self, request: dict) -> dict:
        raise ProviderError("CAPABILITY_MISMATCH", detail="anthropic has no embedding endpoint in RC0")

    async def capabilities(self, model_id: str) -> ModelCapabilities:
        built_in, _ = built_in_lookup(model_id)
        if built_in:
            return normalize_capabilities(built_in.get("capabilities") or {})
        return ModelCapabilities(text=True, vision=True, tools=True,
                                 structured_output=True, json_schema=True)


class GeminiProvider(HttpProviderBase):
    provider_type = "gemini"
    locality = "CLOUD"
    rc0_realized = False

    def __init__(self, base_url: str = "https://generativelanguage.googleapis.com", **kwargs: Any):
        super().__init__(base_url=base_url, **kwargs)

    def _model_path(self, model_id: str, method: str) -> str:
        return f"/v1beta/models/{model_id}:{method}"

    async def list_models(self) -> list[dict]:
        payload = await self._get("/v1beta/models")
        return payload.get("models", []) if isinstance(payload, dict) else []

    async def complete(self, request: dict) -> dict:
        payload = dict(request or {})
        model = payload.pop("model", None) or self.model_id
        contents = payload.pop("contents", None)
        if contents is None:
            contents = [{"role": "user", "parts": [{"text": str(m.get("content", ""))}]}
                        for m in payload.pop("messages", [])]
        body: dict[str, Any] = {"contents": contents}
        if payload.get("generationConfig"):
            body["generationConfig"] = payload["generationConfig"]
        if payload:  # config knobs travel as generationConfig in Gemini
            body.setdefault("generationConfig", {}).update(payload)
        return await self._send("POST", self._url(self._model_path(model, "generateContent")), json_body=body)

    async def structured_extract(self, request: dict, json_schema: dict) -> dict:
        payload = dict(request or {})
        payload.setdefault("generationConfig", {})
        payload["generationConfig"]["responseMimeType"] = "application/json"
        payload["generationConfig"]["responseSchema"] = json_schema
        return _wrap_parsed(await self.complete(payload), json_schema, self.provider_type)

    async def embed(self, request: dict) -> dict:
        payload = dict(request or {})
        model = payload.pop("model", None) or self.model_id
        text = payload.pop("text", None)
        if text is None:
            contents = payload.get("contents") or []
            text = str(((contents[0].get("parts") or [{}])[0]).get("text", "")) if contents else ""
        return await self._send("POST", self._url(self._model_path(model, "embedContent")),
                                json_body={"content": {"parts": [{"text": text}]}})

    async def capabilities(self, model_id: str) -> ModelCapabilities:
        built_in, _ = built_in_lookup(model_id)
        if built_in:
            return normalize_capabilities(built_in.get("capabilities") or {})
        mid = str(model_id).lower()
        return ModelCapabilities(text=True, vision="vision" in mid or "gemini" in mid,
                                 structured_output=True, json_schema=True, tools=True,
                                 embeddings="embedding" in mid or "aqa" in mid)


class CustomProvider(HttpProviderBase):
    """Template-driven adapter for in-house gateways (docs/20 §1 CustomProvider).

    Everything vendor-specific lives in ``config_json`` — no code change needed:
      paths, auth style, JSON pointers for content/usage, optional headers.
    """

    provider_type = "custom"
    rc0_realized = False

    def __init__(self, base_url: str = "", **kwargs: Any):
        super().__init__(base_url=base_url, **kwargs)
        cfg = self.config
        self.paths = {"list": cfg.get("list_path", "/models"),
                      "complete": cfg.get("complete_path", "/chat/completions"),
                      "structured": cfg.get("structured_path", "/chat/completions"),
                      "embed": cfg.get("embed_path", "/embeddings")}
        self.pointers = {"content": cfg.get("content_pointer", "choices.0.message.content"),
                         "usage": cfg.get("usage_pointer", "usage")}
        auth = str(cfg.get("auth_style", "bearer"))
        self._auth_style = auth

    def auth_headers(self) -> dict:
        secret = None
        try:
            secret = self.resolve_secret()
        except SecretStoreError as exc:
            raise ProviderError("SECRET_UNAVAILABLE", detail=exc.code) from exc
        if not secret:
            return {}
        style = self._auth_style
        if style == "none":
            return {}
        if style == "header":
            return {str(self.config.get("auth_header", "x-api-key")): secret}
        if style == "query":
            return {}
        return {"Authorization": f"{self.config.get('auth_scheme', 'Bearer')} {secret}"}

    async def list_models(self) -> list[dict]:
        payload = await self._get(self.paths["list"])
        for key in ("data", "models", "results"):
            if isinstance(payload.get(key), list):
                return payload[key]
        return []

    async def complete(self, request: dict) -> dict:
        payload = dict(request or {})
        payload.setdefault("model", self.model_id)
        return await self._post(self.paths["complete"], payload)

    async def structured_extract(self, request: dict, json_schema: dict) -> dict:
        payload = dict(request or {})
        payload.setdefault("model", self.model_id)
        payload["json_schema"] = json_schema
        payload.setdefault("response_format", {"type": "json_schema", "schema": json_schema})
        return await self._post(self.paths["structured"], payload)

    async def embed(self, request: dict) -> dict:
        payload = dict(request or {})
        payload.setdefault("model", self.model_id)
        return await self._post(self.paths["embed"], payload)

    async def capabilities(self, model_id: str) -> ModelCapabilities:
        configured = self.config.get("capabilities")
        if configured:
            return normalize_capabilities(configured)
        return normalize_capabilities(built_in_lookup(model_id)[0] or
                                      {"text": True, "structured_output": True, "json_schema": True})


def _pointer_get(payload: dict, pointer: str) -> Any:
    current: Any = payload
    for part in str(pointer or "").split("."):
        if isinstance(current, list):
            try:
                current = current[int(part)]
            except (ValueError, IndexError):
                return None
        elif isinstance(current, dict):
            current = current.get(part)
        else:
            return None
    return current


def _wrap_parsed(raw: dict, json_schema: dict, provider_type: str = "custom") -> dict:
    """Normalizes providers that have no native constrained mode so the gateway
    sees the same shape it gets from Ollama's ``format`` path: an assistant
    ``message`` holding the text that gets schema-validated downstream."""
    out = dict(raw or {})
    content = extract_content(provider_type, out) or _pointer_get(out, "content")
    if isinstance(content, list):
        content = "".join(str(part.get("text", "")) for part in content if isinstance(part, dict))
    out["_structured_schema_sha256"] = hashlib.sha256(
        json.dumps(json_schema, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()
    if isinstance(content, str) and not out.get("message"):
        out["message"] = {"role": "assistant", "content": content}
    return out


# --------------------------------------------------------------------------- #
# Mock
# --------------------------------------------------------------------------- #
class MockProvider(HttpProviderBase):
    """Deterministic provider for tests and offline demos (``docs/20`` §1).

    No HTTP at all, so it is also the reference point for "did the gate really
    stop the request?": any non-mock provider with ``transport_hits == 0`` proves
    it, and MockProvider proves the *allow* path runs without a network.
    """

    provider_type = "mock"
    locality = "LOCAL"
    requires_secret = False
    rc0_realized = True

    def __init__(self, models: list[str] | None = None, responses: list | dict | Callable | None = None,
                 capabilities: dict | None = None, secret_ref: str | None = None,
                 locality: str = "LOCAL", base_url: str = "mock://local", **kwargs: Any):
        super().__init__(base_url=base_url, secret_ref=secret_ref, locality=locality, **kwargs)
        self._models = list(models or ["mock-local-text"])
        self._responses = responses
        self._configured_caps = capabilities or {}
        self.call_log: list[dict] = []
        self.latency_ms = 0

    async def list_models(self) -> list[dict]:
        self.call_log.append({"op": "list_models"})
        return [{"id": m, "name": m} for m in self._models]

    async def discover_models(self) -> list[dict]:
        self.call_log.append({"op": "list_models"})
        return [{"model_id": m, "name": m, "discovery": "manual", "size_bytes": None,
                 "parameter_size": None, "quantization": None, "modified_at": None,
                 "context_length": 8192, "capabilities": sorted(
                     k for k, v in self._caps_for(m).items() if v),
                 "capability_source": "USER_OVERRIDE" if self._configured_caps else "BUILT_IN_REGISTRY"}
                for m in self._models]

    def _caps_for(self, model_id: str) -> dict:
        if model_id in self._configured_caps:
            return capabilities_to_dict(normalize_capabilities(self._configured_caps[model_id]))
        if "*" in self._configured_caps:
            return capabilities_to_dict(normalize_capabilities(self._configured_caps["*"]))
        return capabilities_to_dict(ModelCapabilities(text=True, structured_output=True, json_schema=True))

    async def complete(self, request: dict) -> dict:
        return await self._respond("complete", request)

    async def structured_extract(self, request: dict, json_schema: dict) -> dict:
        raw = await self._respond("structured_extract", request, schema=json_schema)
        content = extract_content(self.provider_type, raw)
        parsed, error = parse_json_object(content)
        if error:
            raw["_schema_error"] = error
        return raw

    async def embed(self, request: dict) -> dict:
        raw = await self._respond("embed", request)
        if "embeddings" in raw:
            return raw
        vectors = request.get("input") or ([request.get("input")] if request.get("input") else [])
        if isinstance(vectors, str):
            vectors = [vectors]
        digest = hashlib.sha256(str(vectors).encode("utf-8")).hexdigest()
        return {"embeddings": [[(int(digest[i:i + 4], 16) % 1000) / 1000.0 for i in range(0, 32, 4)]],
                "usage": {"prompt_tokens": None, "total_tokens": None},
                "simulated": True}

    async def _respond(self, op: str, request: dict, schema: dict | None = None) -> dict:
        model = (request or {}).get("model") or self.model_id or self._models[0]
        self.call_log.append({"op": op, "model": model, "request": dict(request or {})})
        content: Any = None
        if callable(self._responses):
            content = self._responses(op, request, schema)
        elif isinstance(self._responses, dict):
            content = self._responses.get(op) or self._responses.get(model)
        elif isinstance(self._responses, list):
            index = len([c for c in self.call_log if c["op"] == op]) - 1
            if index < len(self._responses):
                content = self._responses[index]
        if content is None:
            content = self._default_content(op, schema)
        if isinstance(content, dict) and ("message" in content or "choices" in content
                                          or "embeddings" in content):
            return content
        if isinstance(content, (dict, list)):
            content = json.dumps(content, ensure_ascii=False)
        if content == "":
            return {"model": model, "done_reason": "empty", "message": {"content": ""},
                    "prompt_eval_count": None, "eval_count": None}
        return {"model": model, "done": True, "done_reason": "stop",
                "message": {"role": "assistant", "content": str(content)},
                "choices": [{"index": 0, "message": {"role": "assistant", "content": str(content)}}],
                "prompt_eval_count": 11, "eval_count": max(1, len(str(content)) // 4)}

    def _default_content(self, op: str, schema: dict | None) -> str:
        if op == "embed":
            return "[]"
        if op == "structured_extract" and schema:
            return json.dumps(_example_for_schema(schema), ensure_ascii=False)
        return "MOCK-COMPLETION"

    async def capabilities(self, model_id: str) -> ModelCapabilities:
        return normalize_capabilities(self._caps_for(model_id))


def _example_for_schema(schema: dict) -> Any:
    """Deterministic schema-shaped sample used by MockProvider.

    Honours ``enum``/``const`` so the mock can never "succeed" by emitting a value
    its own schema forbids — otherwise a test double would silently break gates.
    """
    if not isinstance(schema, dict):
        return {}
    if schema.get("enum"):
        return schema["enum"][0]
    if "const" in schema:
        return schema["const"]
    kind = schema.get("type", "object")
    if kind == "array":
        return [_example_for_schema(schema.get("items") or {"type": "object"})]
    if kind == "string":
        return "MOCK"
    if kind == "number" or kind == "integer":
        return 1
    if kind == "boolean":
        return True
    if kind == "object":
        props = schema.get("properties") or {}
        required = schema.get("required") or list(props)
        return {name: _example_for_schema(spec) for name, spec in props.items() if name in required}
    return {}


# --------------------------------------------------------------------------- #
# JSON helpers shared by service + providers
# --------------------------------------------------------------------------- #
def parse_json_object(text: str) -> tuple[Any, str | None]:
    """Strict-first, fence-tolerant JSON extraction. Returns (value, error)."""
    raw = str(text or "").strip()
    if not raw:
        return None, "EMPTY_OUTPUT"
    try:
        return json.loads(raw), None
    except json.JSONDecodeError:
        pass
    fence = re.search(r"```(?:json)?\s*(.+?)```", raw, re.S | re.I)
    if fence:
        try:
            return json.loads(fence.group(1).strip()), None
        except json.JSONDecodeError:
            raw = fence.group(1).strip()
    start = min((i for i in (raw.find("{"), raw.find("[")) if i != -1), default=-1)
    if start == -1:
        return None, "NO_JSON_OBJECT"
    for end in range(len(raw), start, -1):
        candidate = raw[start:end]
        try:
            return json.loads(candidate), None
        except json.JSONDecodeError:
            continue
    return None, "INVALID_JSON"


# --------------------------------------------------------------------------- #
# factory
# --------------------------------------------------------------------------- #
_CLASS_BY_TYPE: dict[str, type[HttpProviderBase]] = {
    "ollama": OllamaProvider,
    "openai_compatible": OpenAICompatibleProvider,
    "openai_compatible_local": OpenAICompatibleLocalProvider,
    "lmstudio": OpenAICompatibleLocalProvider,
    "vllm": OpenAICompatibleLocalProvider,
    "llama_cpp": OpenAICompatibleLocalProvider,
    "openai_native": OpenAIProvider,
    "openai": OpenAIProvider,
    "anthropic": AnthropicProvider,
    "gemini": GeminiProvider,
    "custom": CustomProvider,
    "mock": MockProvider,
}

_COMMON_INIT_KEYS = {"api_key", "secret_ref", "model_id", "locality", "timeout_ms",
                     "transport", "secret_store", "config", "base_url"}


def _accepted_init_keys(ptype: str) -> set[str]:
    """Only pass constructor arguments a given adapter actually declares, so the
    single factory never has to know each adapter's signature by hand."""
    import inspect
    cls = _CLASS_BY_TYPE[ptype]
    try:
        parameters = inspect.signature(cls.__init__).parameters
    except (TypeError, ValueError):  # pragma: no cover - exotic __init__
        return set(_COMMON_INIT_KEYS)
    keys = {name for name, param in parameters.items()
            if name != "self" and param.kind in (param.POSITIONAL_OR_KEYWORD, param.KEYWORD_ONLY)}
    if any(param.kind is param.VAR_KEYWORD for param in parameters.values()):
        keys |= _COMMON_INIT_KEYS
    return keys


_INIT_KEYS: dict[str, set[str]] = {ptype: _accepted_init_keys(ptype) for ptype in _CLASS_BY_TYPE}


def provider_types() -> tuple[str, ...]:
    return PROVIDER_TYPES


def build_provider(provider_type: str, *, base_url: str | None = None, secret_ref: str | None = None,
                   api_key: str | None = None, model_id: str | None = None, locality: str | None = None,
                   timeout_ms: int | None = None, config: dict | None = None,
                   transport: httpx.AsyncBaseTransport | None = None,
                   secret_store: Any = None, **kwargs: Any) -> HttpProviderBase:
    """Single construction path used by the registry and the gateway, so no
    provider-specific branching leaks into business services (gate ``M12``)."""
    ptype = str(provider_type or "").lower()
    cls = _CLASS_BY_TYPE.get(ptype)
    if cls is None:
        raise ProviderError("UNSUPPORTED_PROVIDER_TYPE", detail=ptype)
    merged_config = dict(config or {})
    merged_config.pop("locality", None)
    accepted = set(_INIT_KEYS[ptype])
    arguments: dict[str, Any] = {
        "api_key": api_key, "secret_ref": secret_ref, "model_id": model_id, "locality": locality,
        "timeout_ms": timeout_ms, "transport": transport, "secret_store": secret_store,
        "config": merged_config or None}
    if base_url and "base_url" in accepted:
        arguments["base_url"] = base_url
    elif ptype == "ollama" and not base_url:
        arguments["base_url"] = DEFAULT_OLLAMA_URL
    arguments = {k: v for k, v in arguments.items() if v is not None and k in accepted}
    return cls(**arguments, **kwargs)
