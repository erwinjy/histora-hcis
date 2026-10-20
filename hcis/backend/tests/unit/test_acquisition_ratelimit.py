"""Rate limiting and backoff behaviour (docs/24 §10, gate A6).

Proven against a mocked transport: the 429 path is exercised without sending a
single request to a real institution, which is the point — hammering a provider
to demonstrate that we do not hammer it would be self-defeating.
"""
from __future__ import annotations

import email.utils
import time
from datetime import datetime, timedelta, timezone

import httpx
import pytest

from hcis.acquisition import ratelimit
from hcis.acquisition.ratelimit import RateLimiter, RateLimitConfig, RateLimitExhaustedError


class FakeClock:
    """Deterministic pacing: sleeps advance the clock instead of blocking."""

    def __init__(self, start: float = 10_000.0):
        self.now_value = start
        self.sleeps: list[float] = []

    def clock(self) -> float:
        return self.now_value

    async def sleep(self, seconds: float) -> None:
        self.sleeps.append(round(float(seconds), 6))
        self.now_value += float(seconds)


def make_limiter(config: RateLimitConfig | None = None,
                 name: str = "test_provider") -> tuple[RateLimiter, FakeClock]:
    clock = FakeClock()
    limiter = RateLimiter(config or RateLimitConfig(requests_per_second=2.0,
                                                   requests_per_minute=30,
                                                   concurrency=2,
                                                   max_retries=3,
                                                   backoff_base_seconds=1.0,
                                                   backoff_factor=2.0),
                         name=name, sleeper=clock.sleep, clock=clock.clock)
    return limiter, clock


# --------------------------------------------------------------------------- #
# Retry-After parsing
# --------------------------------------------------------------------------- #
def test_retry_after_delta_seconds_is_parsed():
    assert ratelimit.parse_retry_after("7") == 7.0
    assert ratelimit.parse_retry_after("0") == 0.0
    assert ratelimit.parse_retry_after(None) is None
    assert ratelimit.parse_retry_after("nonsense") is None


def test_retry_after_http_date_is_parsed():
    when = datetime.now(timezone.utc) + timedelta(seconds=12)
    value = email.utils.format_datetime(when, usegmt=True)
    parsed = ratelimit.parse_retry_after(value)
    assert parsed is not None and 10.0 <= parsed <= 13.5


# --------------------------------------------------------------------------- #
# backoff arithmetic
# --------------------------------------------------------------------------- #
def test_backoff_is_exponential_and_bounded():
    config = RateLimitConfig(backoff_base_seconds=1.0, backoff_factor=2.0, backoff_max_seconds=8.0)
    assert ratelimit.backoff_delay(0, config) == 1.0
    assert ratelimit.backoff_delay(1, config) == 2.0
    assert ratelimit.backoff_delay(2, config) == 4.0
    assert ratelimit.backoff_delay(3, config) == 8.0
    assert ratelimit.backoff_delay(9, config) == 8.0, "ceiling must hold"


# --------------------------------------------------------------------------- #
# the 429 path
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_429_honours_retry_after_and_retries():
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        if len(calls) == 1:
            return httpx.Response(429, headers={"Retry-After": "3"},
                                  json={"error": "rate limited"})
        return httpx.Response(200, json={"ok": True})

    limiter, clock = make_limiter()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        outcome = await ratelimit.request(client, "GET", "https://example.org/search",
                                          limiter=limiter)

    assert outcome.status_code == 200
    assert outcome.attempts == 2
    assert len(calls) == 2, "must not hammer: exactly one retry after the 429"
    assert limiter.stats["retry_after_honoured"] == 1
    assert 3.0 in clock.sleeps, f"server's Retry-After: 3 must be waited, sleeps={clock.sleeps}"
    assert outcome.trace[0]["retry_after_header"] == "3"
    assert outcome.rate_limited is True


@pytest.mark.asyncio
async def test_429_backs_off_when_server_gives_no_retry_after():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url)
        if len(calls) <= 2:
            return httpx.Response(429, json={"error": "slow down"})
        return httpx.Response(200, json={"ok": True})

    limiter, clock = make_limiter()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        outcome = await ratelimit.request(client, "GET", "https://example.org/x", limiter=limiter)

    assert outcome.status_code == 200 and outcome.attempts == 3
    # exponential: 1s then 2s (plus pacing waits)
    assert 1.0 in clock.sleeps and 2.0 in clock.sleeps


@pytest.mark.asyncio
async def test_503_is_treated_as_a_server_directed_pause():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url)
        if len(calls) == 1:
            return httpx.Response(503, headers={"Retry-After": "5"})
        return httpx.Response(200, json={"ok": True})

    limiter, clock = make_limiter()
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        outcome = await ratelimit.request(client, "GET", "https://example.org/x", limiter=limiter)

    assert outcome.status_code == 200
    assert 5.0 in clock.sleeps


@pytest.mark.asyncio
async def test_persistent_429_raises_with_evidence_instead_of_looping_forever():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request.url)
        return httpx.Response(429, headers={"Retry-After": "1"})

    limiter, _ = make_limiter(RateLimitConfig(max_retries=2, requests_per_second=5.0,
                                             backoff_base_seconds=0.5))
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        with pytest.raises(RateLimitExhaustedError) as excinfo:
            await ratelimit.request(client, "GET", "https://example.org/x", limiter=limiter)

    assert len(calls) == 3, "max_retries=2 means at most 3 attempts"
    detail = excinfo.value.to_dict()
    assert detail["error"] == "RateLimitExhaustedError"
    assert [t["status"] for t in detail["outcome"]["trace"]] == [429, 429, 429]


@pytest.mark.asyncio
async def test_retry_after_is_clamped_to_the_policy_ceiling():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"ok": True})

    limiter, clock = make_limiter(RateLimitConfig(max_retry_after_seconds=10.0))
    waited = limiter.note_retry_after(3600.0)
    assert waited == 10.0
    limiter.penalise(waited, reason="HTTP_429")
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        await ratelimit.request(client, "GET", "https://example.org/x", limiter=limiter)
    # the penalty pushed the next slot out, so pacing had to wait
    assert any(s > 0 for s in clock.sleeps)


# --------------------------------------------------------------------------- #
# pacing and concurrency
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_requests_per_second_pacing_is_enforced():
    limiter, clock = make_limiter(RateLimitConfig(requests_per_second=1.0,
                                                 requests_per_minute=60, max_retries=0))
    waits = []
    for _ in range(4):
        waits.append(await limiter.acquire())
    assert sum(waits) >= 2.5, f"4 requests at 1 rps must take ~3s of pacing, waits={waits}"
    assert limiter.stats["requests"] == 4


@pytest.mark.asyncio
async def test_requests_per_minute_window_limits_bursts():
    limiter, clock = make_limiter(RateLimitConfig(requests_per_second=30.0,
                                                 requests_per_minute=3, max_retries=0))
    for _ in range(3):
        await limiter.acquire()
    waited = await limiter.acquire()
    assert waited > 55.0, "the fourth request must wait for the minute window to free"


@pytest.mark.asyncio
async def test_concurrency_is_bounded_per_provider():
    limiter, _ = make_limiter(RateLimitConfig(concurrency=2, requests_per_second=100.0,
                                             requests_per_minute=100))
    import asyncio

    async def one():
        async with limiter:
            await asyncio.sleep(0.01)

    await asyncio.gather(*[one() for _ in range(8)])
    assert limiter.stats["max_concurrency_seen"] <= 2


def test_limiters_are_per_provider_and_independent():
    ratelimit.reset_limiters()
    a = ratelimit.limiter_for("europeana")
    b = ratelimit.limiter_for("sinica_ihp")
    assert a is not b
    assert a.config.requests_per_second != b.config.requests_per_second
    assert ratelimit.limiter_for("europeana") is a, "same provider must share one limiter"
    ratelimit.reset_limiters()


def test_provider_defaults_are_conservative():
    for provider_id, config in ratelimit.PROVIDER_RATE_LIMIT_DEFAULTS.items():
        assert config.requests_per_second <= 5.0, provider_id
        assert config.requests_per_minute <= 120, provider_id
        assert config.concurrency <= 4, provider_id
        assert config.max_retries <= 5, provider_id


def test_config_roundtrips_from_registry_dict():
    config = RateLimitConfig.from_dict({"requests_per_second": 1.5, "requests_per_minute": 25,
                                        "concurrency": 3, "unknown_key": "ignored"})
    assert config.requests_per_second == 1.5 and config.concurrency == 3
    assert config.to_dict()["requests_per_minute"] == 25
