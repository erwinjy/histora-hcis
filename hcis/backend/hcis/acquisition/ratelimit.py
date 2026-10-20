"""Per-provider rate limiting with server-directed backoff (docs/24 §10, gate A6).

Three independent knobs, because institutions enforce three different things:

* ``requests_per_second`` — short-window pacing;
* ``requests_per_minute`` — the quota most public APIs actually publish;
* ``concurrency`` — how many requests may be *in flight* at once.

On 429/503 the server's own ``Retry-After`` wins over our arithmetic; we wait at
least that long, then retry with bounded exponential backoff. When the ceiling
is reached we surface ``RATE_LIMIT_EXHAUSTED`` — we never loop forever, and we
never decide that hammering is a reasonable response to being told to stop.

The clock and the sleeper are injectable so the 429 path can be proven against a
mocked transport (tests/unit/test_acquisition_ratelimit.py) instead of by
depleting a real institution's quota.
"""
from __future__ import annotations

import asyncio
import email.utils
import random
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Deque, Iterable

import httpx

RETRYABLE_STATUSES = (429, 503)
MAX_RETRY_AFTER_SECONDS = 120.0


class RateLimitError(RuntimeError):
    def __init__(self, message: str, detail: dict | None = None):
        super().__init__(message)
        self.detail = detail or {}

    def to_dict(self) -> dict:
        return {"error": type(self).__name__, "reason": str(self), **self.detail}


class RateLimitExhaustedError(RateLimitError):
    """Raised when retries are exhausted. Callers turn this into
    ``JobStatus.BLOCKED_EXTERNAL`` / ``ProviderStatus.RATE_LIMITED`` — never into
    a silent empty result."""


@dataclass(frozen=True)
class RateLimitConfig:
    requests_per_second: float = 1.0
    requests_per_minute: int = 30
    concurrency: int = 2
    max_retries: int = 3
    backoff_base_seconds: float = 1.0
    backoff_factor: float = 2.0
    backoff_max_seconds: float = 60.0
    respect_retry_after: bool = True
    retry_statuses: tuple[int, ...] = RETRYABLE_STATUSES
    jitter_ratio: float = 0.0
    max_retry_after_seconds: float = MAX_RETRY_AFTER_SECONDS

    @classmethod
    def from_dict(cls, payload: dict | None) -> "RateLimitConfig":
        payload = payload or {}
        known = set(cls.__dataclass_fields__)
        clean = {k: v for k, v in payload.items() if k in known}
        if "retry_statuses" in clean:
            clean["retry_statuses"] = tuple(int(s) for s in clean["retry_statuses"])
        return cls(**clean)

    def to_dict(self) -> dict:
        return {
            "requests_per_second": self.requests_per_second,
            "requests_per_minute": self.requests_per_minute,
            "concurrency": self.concurrency,
            "max_retries": self.max_retries,
            "backoff_base_seconds": self.backoff_base_seconds,
            "backoff_factor": self.backoff_factor,
            "backoff_max_seconds": self.backoff_max_seconds,
            "respect_retry_after": self.respect_retry_after,
            "retry_statuses": list(self.retry_statuses),
            "max_retry_after_seconds": self.max_retry_after_seconds,
        }


# Sensible defaults taken from each institution's published conduct pages.
# Where an institution publishes nothing, HCIS is *more* conservative, not less.
PROVIDER_RATE_LIMIT_DEFAULTS: dict[str, RateLimitConfig] = {
    "loc_us": RateLimitConfig(requests_per_second=1.0, requests_per_minute=20, concurrency=2),
    "smithsonian_oa": RateLimitConfig(requests_per_second=1.0, requests_per_minute=20, concurrency=2),
    "europeana": RateLimitConfig(requests_per_second=2.0, requests_per_minute=60, concurrency=3),
    "bnf_gallica": RateLimitConfig(requests_per_second=1.0, requests_per_minute=30, concurrency=2),
    "npm_tw": RateLimitConfig(requests_per_second=1.0, requests_per_minute=20, concurrency=2),
    "sinica_ihp": RateLimitConfig(requests_per_second=0.5, requests_per_minute=10, concurrency=1),
    "commons_wikimedia": RateLimitConfig(requests_per_second=0.5, requests_per_minute=20, concurrency=1),
}


def parse_retry_after(value: str | None) -> float | None:
    """``Retry-After`` is either delta-seconds or an HTTP-date."""
    if not value:
        return None
    text = value.strip()
    try:
        return max(0.0, float(text))
    except ValueError:
        pass
    try:
        when = email.utils.parsedate_to_datetime(text)
    except (TypeError, ValueError):
        return None
    if when is None:
        return None
    delta = when.timestamp() - time.time()
    return max(0.0, delta)


def backoff_delay(attempt: int, config: RateLimitConfig, *, rng: Callable[[], float] | None = None) -> float:
    """Bounded exponential backoff. ``attempt`` is 0-based."""
    raw = config.backoff_base_seconds * (config.backoff_factor ** max(0, attempt))
    capped = min(raw, config.backoff_max_seconds)
    if config.jitter_ratio and rng is not None:
        capped *= 1.0 - config.jitter_ratio * rng()
    return round(max(0.0, capped), 6)


@dataclass
class RequestOutcome:
    """What actually happened, including the retry trace provenance needs."""

    response: httpx.Response | None = None
    attempts: int = 0
    trace: list[dict] = field(default_factory=list)
    error: str | None = None
    waited_seconds: float = 0.0
    rate_limited: bool = False

    @property
    def status_code(self) -> int | None:
        return None if self.response is None else self.response.status_code

    def to_dict(self) -> dict:
        return {"attempts": self.attempts, "status_code": self.status_code,
                "trace": self.trace, "error": self.error,
                "waited_seconds": round(self.waited_seconds, 3),
                "rate_limited": self.rate_limited}


class RateLimiter:
    """Token-free sliding-window pacer + in-flight semaphore for one provider."""

    def __init__(self, config: RateLimitConfig | None = None, *, name: str = "default",
                 sleeper: Callable[[float], Awaitable[None]] | None = None,
                 clock: Callable[[], float] = time.monotonic):
        self.config = config or RateLimitConfig()
        self.name = name
        self._sleep = sleeper or asyncio.sleep
        self._clock = clock
        self._rps: Deque[float] = deque()
        self._rpm: Deque[float] = deque()
        self._semaphore: asyncio.Semaphore | None = None
        self._lock: asyncio.Lock | None = None
        self._penalty_until: float = 0.0
        self.stats: dict[str, Any] = {"requests": 0, "waits": 0, "retry_after_honoured": 0,
                                      "backoffs": 0, "penalised_seconds": 0.0,
                                      "max_concurrency_seen": 0, "in_flight": 0}
        self.events: list[dict] = []

    # ------------------------------------------------------------------ #
    def _get_semaphore(self) -> asyncio.Semaphore:
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(max(1, self.config.concurrency))
        return self._semaphore

    def _get_lock(self) -> asyncio.Lock:
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    def _window_wait(self, now: float) -> float:
        """Seconds we must wait before the next request fits both windows."""
        wait = 0.0
        rps_gap = 1.0 / self.config.requests_per_second if self.config.requests_per_second else 0.0
        if len(self._rps) >= max(1, int(self.config.requests_per_second or 1)):
            wait = max(wait, self._rps[0] + 1.0 - now)
        if len(self._rpm) >= self.config.requests_per_minute:
            wait = max(wait, self._rpm[0] + 60.0 - now)
        if self._penalty_until > now:
            wait = max(wait, self._penalty_until - now)
        return max(0.0, wait)

    async def acquire(self) -> float:
        """Block until pacing allows a request; register it in both windows."""
        async with self._get_lock():
            waited_total = 0.0
            while True:
                now = self._clock()
                while self._rps and now - self._rps[0] >= 1.0:
                    self._rps.popleft()
                while self._rpm and now - self._rpm[0] >= 60.0:
                    self._rpm.popleft()
                wait = self._window_wait(now)
                if wait <= 0:
                    break
                self.stats["waits"] += 1
                self.events.append({"type": "pace_wait", "seconds": round(wait, 4),
                                    "provider": self.name, "at": now})
                await self._sleep(wait)
                waited_total += wait
            now = self._clock()
            self._rps.append(now)
            self._rpm.append(now)
            self.stats["requests"] += 1
            return waited_total

    def penalise(self, seconds: float, *, reason: str) -> None:
        """Push the whole provider back — used after 429/503 so no other caller
        in the same process bumps into the same wall."""
        seconds = max(0.0, min(seconds, self.config.max_retry_after_seconds))
        if seconds <= 0:
            return
        self._penalty_until = max(self._penalty_until, self._clock() + seconds)
        self.stats["penalised_seconds"] = round(self.stats["penalised_seconds"] + seconds, 3)
        self.events.append({"type": "penalise", "seconds": round(seconds, 3),
                            "provider": self.name, "reason": reason})

    def note_retry_after(self, seconds: float) -> float:
        """Honour a server instruction: wait *at least* that long."""
        if not self.config.respect_retry_after:
            return 0.0
        clamped = min(seconds, self.config.max_retry_after_seconds)
        self.stats["retry_after_honoured"] += 1
        self.events.append({"type": "retry_after", "server_seconds": seconds,
                            "applied_seconds": round(clamped, 3), "provider": self.name})
        return clamped

    def note_backoff(self, attempt: int, seconds: float) -> float:
        self.stats["backoffs"] += 1
        self.events.append({"type": "backoff", "attempt": attempt,
                            "seconds": round(seconds, 3), "provider": self.name})
        return seconds

    async def __aenter__(self) -> "RateLimiter":
        await self._get_semaphore().acquire()
        self.stats["in_flight"] += 1
        self.stats["max_concurrency_seen"] = max(self.stats["max_concurrency_seen"],
                                                 self.stats["in_flight"])
        return self

    async def __aexit__(self, *exc: object) -> None:
        self.stats["in_flight"] -= 1
        self._get_semaphore().release()


_LIMITERS: dict[str, RateLimiter] = {}


def limiter_for(provider_id: str, config: RateLimitConfig | dict | None = None,
                **kwargs: Any) -> RateLimiter:
    """One limiter per provider, shared so concurrency really is bounded."""
    if isinstance(config, dict):
        config = RateLimitConfig.from_dict(config)
    if provider_id not in _LIMITERS:
        cfg = config or PROVIDER_RATE_LIMIT_DEFAULTS.get(provider_id, RateLimitConfig())
        _LIMITERS[provider_id] = RateLimiter(cfg, name=provider_id, **kwargs)
    elif config is not None and _LIMITERS[provider_id].config != config:
        _LIMITERS[provider_id] = RateLimiter(config, name=provider_id, **kwargs)
    return _LIMITERS[provider_id]


def reset_limiters() -> None:
    _LIMITERS.clear()


def all_limiters() -> dict[str, RateLimiter]:
    return dict(_LIMITERS)


async def request(client: httpx.AsyncClient, method: str, url: str, *,
                  limiter: RateLimiter | None = None,
                  config: RateLimitConfig | None = None,
                  rng: Callable[[], float] | None = None,
                  stream: bool = False,
                  **kwargs: Any):
    """Paced, backoff-aware request. Returns a :class:`RequestOutcome`.

    429/503 → wait ``Retry-After`` (or our backoff, whichever is larger), retry
    up to ``max_retries``. Transport errors get the same bounded treatment. A
    final 429/503 raises :class:`RateLimitExhaustedError` carrying the trace, so
    the caller reports ``BLOCKED_EXTERNAL`` with evidence instead of pretending
    the provider had no results.
    """
    limiter = limiter or limiter_for("default", config or RateLimitConfig())
    cfg = limiter.config
    outcome = RequestOutcome()
    last_status: int | None = None
    for attempt in range(cfg.max_retries + 1):
        outcome.attempts = attempt + 1
        paced = await limiter.acquire()
        outcome.waited_seconds += paced
        try:
            if stream:
                # Streaming responses are handed back unwrapped; the caller owns
                # the close. Only headers/status decide the retry here.
                resp = await _streamed_request(client, method, url, **kwargs)
            else:
                resp = await client.request(method, url, **kwargs)
        except httpx.TransportError as exc:
            outcome.error = f"{type(exc).__name__}: {exc}"
            outcome.trace.append({"attempt": attempt + 1, "error": outcome.error})
            if attempt >= cfg.max_retries:
                raise RateLimitExhaustedError(
                    f"TRANSPORT_EXHAUSTED:{url}", {"trace": outcome.trace,
                                                   "outcome": outcome.to_dict()}) from exc
            delay = backoff_delay(attempt, cfg, rng=rng)
            limiter.note_backoff(attempt + 1, delay)
            await limiter._sleep(delay)
            outcome.waited_seconds += delay
            continue

        outcome.response = resp
        entry: dict[str, Any] = {"attempt": attempt + 1, "status": resp.status_code,
                                 "url": url}
        if resp.status_code in cfg.retry_statuses:
            entry["rate_limited"] = True
            outcome.rate_limited = True
            server = parse_retry_after(resp.headers.get("Retry-After"))
            server_wait = limiter.note_retry_after(server) if server else 0.0
            our_wait = backoff_delay(attempt, cfg, rng=rng)
            delay = max(server_wait, our_wait)
            limiter.penalise(delay, reason=f"HTTP_{resp.status_code}")
            entry.update({"retry_after_header": resp.headers.get("Retry-After"),
                          "server_seconds": server, "backoff_seconds": our_wait,
                          "applied_seconds": round(delay, 3)})
            outcome.trace.append(entry)
            if attempt < cfg.max_retries:
                limiter.note_backoff(attempt + 1, delay)
                await limiter._sleep(delay)
                outcome.waited_seconds += delay
                continue
            last_status = resp.status_code
            break
        outcome.trace.append(entry)
        return outcome
    raise RateLimitExhaustedError(
        f"RATE_LIMIT_EXHAUSTED:{last_status}:{url}",
        {"trace": outcome.trace, "outcome": outcome.to_dict(),
         "retry_after": (outcome.response.headers.get("Retry-After")
                         if outcome.response is not None else None)})


async def _streamed_request(client: httpx.AsyncClient, method: str, url: str, **kwargs: Any):
    """Send a streaming request and return the *open* response.

    ``httpx`` requires the request to be built and sent through the transport
    with ``stream=True``; we reuse the client's own machinery so headers,
    redirects and base_url stay identical to non-streamed calls.
    """
    request = client.build_request(method, url, **kwargs)
    return await client.send(request, stream=True)


def summarise(limiters: Iterable[RateLimiter] | None = None) -> dict:
    """Health/audit view of the pacing state, e.g. for GET /acquisition/limits."""
    items = list(limiters) if limiters is not None else list(all_limiters().values())
    return {l.name: {"config": l.config.to_dict(), "stats": dict(l.stats),
                     "recent_events": l.events[-10:]} for l in items}
