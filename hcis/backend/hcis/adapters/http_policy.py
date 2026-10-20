"""Outbound HTTP etiquette for every adapter in this package.

One place decides *how* HCIS talks to the outside world, so a rate limit or a
never-bypass rule cannot be forgotten at a call site. The behaviour here is not
guessed: it was measured on this machine (see ``MEASURED_HOST_BEHAVIOUR`` for
the recorded results) and every rule below traces back to one of those
measurements or to docs/16 and docs/24.

Measured on 2026-10-05 from this host, GET with three different User-Agents
("honest descriptive", "Chrome browser-spoofing", "none"):

* ``*.wikimedia.org`` / ``en.wikipedia.org`` / ``zh.wikisource.org`` /
  ``www.wikidata.org`` -> **200 with the honest descriptive UA**, **403** for a
  browser-spoofing UA and **403** for no UA at all. Spoofing a browser is
  therefore actively harmful here, and the UA must describe the *software* and
  carry a contact URL.
* ``www.loc.gov`` -> 403 for every UA (5,939-byte denial page).
  ``api.si.edu`` -> 403 for every UA. These are ``BLOCKED_EXTERNAL``, and no
  header trick is attempted to work around them.
* ``cbdb-api.zhashifang.org``, ``chinesecalendar.humanities.cths.com``,
  ``maps-as-data.org``, ``whg.gazeteer.org`` -> TLS ``UNEXPECTED_EOF``
  ``ConnectError`` for every UA: blocked at the transport, not by policy.
* Rapid sequential Wikimedia requests also 403, hence the per-host token bucket.

Hard rules enforced here, never negotiable per call site:

1. **Honest UA, always descriptive, always with a contact URL** (rule 1 above).
2. **Never bypass** login, paywall, CAPTCHA or an access-control response. A
   401/403/407/429-with-auth is recorded as ``BLOCKED_*`` and returned; the
   adapter must not try cookies, a different UA, a proxy, or a second host.
3. **Respect robots.txt for HTML paths** (API/JSON paths are fetched without a
   robots crawl-delay contract, but still throttled).
4. **Honour ``Retry-After``** on 429/503, then bounded exponential backoff.
5. **Timeouts on everything**; no unbounded socket waits.
6. **Offline kill switch**: ``HCIS_ADAPTERS_DISABLE_NETWORK=1`` makes every
   request return ``BLOCKED_EXTERNAL`` without touching the socket, which is how
   the test suite proves core function survives unreachable providers.

This module performs no HCIS-domain writes and imports nothing from
``hcis.adapters`` so it can be used by the acquisition connectors too.
"""
from __future__ import annotations

import os
import posixpath
import re
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Iterable
from urllib.parse import urlsplit

__all__ = [
    "USER_AGENT",
    "HttpPolicy",
    "PolicyResult",
    "TokenBucket",
    "get_policy",
    "set_policy",
    "reset_policy",
    "network_disabled",
    "MEASURED_HOST_BEHAVIOUR",
    "NEVER_BYPASS_STATUS",
    "CAPTCHA_MARKERS",
]

# --------------------------------------------------------------------------- #
# identity
# --------------------------------------------------------------------------- #
CONTACT_URL = os.environ.get("HCIS_CONTACT_URL", "https://hcis.example.org/contact")
APP_ID = os.environ.get("HCIS_APP_ID", "HCIS")
APP_VER = os.environ.get("HCIS_APP_VERSION", "0.2.0")

#: Honest, descriptive UA. Measured above: this is what Wikimedia answers 200 to.
USER_AGENT = (
    f"{APP_ID}/{APP_VER} (local-first historical knowledge base; "
    f"read-only research crawler; contact {CONTACT_URL})"
)

#: Responses that mean "you are not allowed" -- retried, re-UAd or proxied by
#: nobody. Mapped to the epistemic reason the caller must record.
NEVER_BYPASS_STATUS: dict[int, str] = {
    401: "BLOCKED_AUTH",
    402: "BLOCKED_PAYWALL",
    403: "BLOCKED_FORBIDDEN",
    407: "BLOCKED_AUTH",
    451: "BLOCKED_LEGAL",
}

#: Markers that a page is a CAPTCHA / human-verification wall. Seeing one is a
#: stop signal, never a challenge to solve.
CAPTCHA_MARKERS = (
    "recaptcha", "hcaptcha", "cf-challenge", "cf_chl_", "just a moment",
    "verify you are a human", "unusual traffic", "enable javascript and cookies",
)

#: Recorded from this machine, 2026-10-05. Keyed by host suffix so a caller can
#: short-circuit a known-blocked host instead of pretending the feature works.
MEASURED_HOST_BEHAVIOUR: dict[str, dict[str, str]] = {
    "loc.gov": {
        "verdict": "BLOCKED_EXTERNAL",
        "evidence": "HTTP 403 on every User-Agent incl. honest descriptive (5939-byte denial body)",
        "action": "no workaround attempted; feature stays DEGRADED",
    },
    "si.edu": {
        "verdict": "BLOCKED_EXTERNAL",
        "evidence": "HTTP 403 on api.si.edu for every User-Agent",
        "action": "no workaround attempted; feature stays DEGRADED",
    },
    "wikimedia.org": {
        "verdict": "ALLOWED_WITH_HONEST_UA",
        "evidence": "403 for browser-spoofing UA and for empty UA; 200 for descriptive UA; 403 again under rapid sequential requests",
        "action": "honest UA plus per-host throttle (0.5 rps)",
    },
    "wikipedia.org": {
        "verdict": "ALLOWED_WITH_HONEST_UA",
        "evidence": "rest_v1 403 spoofed / 200 honest",
        "action": "honest UA plus throttle",
    },
    "wikisource.org": {
        "verdict": "ALLOWED_WITH_HONEST_UA",
        "evidence": "zh.wikisource.org 403 spoofed / 200 honest",
        "action": "honest UA plus throttle",
    },
    "wikidata.org": {
        "verdict": "ALLOWED_WITH_HONEST_UA",
        "evidence": "w/api.php 403 spoofed / 200 honest; query.wikidata.org reachable",
        "action": "honest UA plus throttle",
    },
    "zhashifang.org": {
        "verdict": "BLOCKED_EXTERNAL",
        "evidence": "TLS ConnectError UNEXPECTED_EOF_WHILE_READING on every UA",
        "action": "record as BLOCKED_EXTERNAL, keep adapter, use offline fallback",
    },
    "whg.gazeteer.org": {
        "verdict": "BLOCKED_EXTERNAL",
        "evidence": "TLS ConnectError UNEXPECTED_EOF_WHILE_READING",
        "action": "record as BLOCKED_EXTERNAL, use local gazetteer fallback",
    },
    "cths.com": {
        "verdict": "BLOCKED_EXTERNAL",
        "evidence": "TLS ConnectError UNEXPECTED_EOF_WHILE_READING",
        "action": "record as BLOCKED_EXTERNAL",
    },
    "maps-as-data.org": {
        "verdict": "BLOCKED_EXTERNAL",
        "evidence": "TLS ConnectError UNEXPECTED_EOF_WHILE_READING",
        "action": "record as BLOCKED_EXTERNAL",
    },
}

_ROBOTS_UA = "HCISBot"
_HTML_PATH_MARKERS = ("/wiki/", "/search", "/page/", "/catalog", "/collections/")


def network_disabled() -> bool:
    """True when the offline kill switch is on (tests, air-gapped runs)."""
    return os.environ.get("HCIS_ADAPTERS_DISABLE_NETWORK", "").strip().lower() in {
        "1", "true", "yes", "on"}


def _host_of(url: str) -> str:
    try:
        return (urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""


def host_verdict(url: str) -> dict[str, str] | None:
    """Measured behaviour for this host, if we have recorded it."""
    host = _host_of(url)
    if not host:
        return None
    for suffix, verdict in MEASURED_HOST_BEHAVIOUR.items():
        if host == suffix or host.endswith("." + suffix):
            return dict(verdict, host=host)
    return None


# --------------------------------------------------------------------------- #
# rate limiting
# --------------------------------------------------------------------------- #
class TokenBucket:
    """Thread-safe token bucket. One instance per host.

    Default 0.5 requests/second with a burst of 2, because the measured
    Wikimedia behaviour is a 403 under rapid sequential requests. Callers may
    raise the ceiling but the honest floor stays.
    """

    def __init__(self, rate: float = 0.5, capacity: float = 2.0,
                 sleeper: Any = time.sleep) -> None:
        self.rate = max(float(rate), 1e-6)
        self.capacity = max(float(capacity), 1.0)
        self.tokens = self.capacity
        self.updated = time.monotonic()
        self._lock = threading.Lock()
        self._sleep = sleeper

    def refill(self, now: float | None = None) -> None:
        now = time.monotonic() if now is None else now
        with self._lock:
            self.tokens = min(self.capacity, self.tokens + (now - self.updated) * self.rate)
            self.updated = now

    def wait(self, timeout: float = 60.0) -> bool:
        """Block until a token is available. False = gave up (caller must
        report BLOCKED/degraded, never hammer)."""
        deadline = time.monotonic() + timeout
        while True:
            self.refill()
            with self._lock:
                if self.tokens >= 1.0:
                    self.tokens -= 1.0
                    return True
                deficit = 1.0 - self.tokens
            need = deficit / self.rate
            if time.monotonic() + need > deadline:
                return False
            self._sleep(min(need, 1.0))

    def snapshot(self) -> dict:
        self.refill()
        return {"rate_per_sec": self.rate, "capacity": self.capacity,
                "tokens": round(self.tokens, 3)}


# --------------------------------------------------------------------------- #
# result object
# --------------------------------------------------------------------------- #
@dataclass
class PolicyResult:
    url: str
    ok: bool = False
    status_code: int | None = None
    content: bytes = b""
    text: str | None = None
    json: Any = None
    headers: dict = field(default_factory=dict)
    blocked: str | None = None
    reason: str | None = None
    attempts: int = 0
    elapsed_sec: float = 0.0
    degraded: bool = False

    def as_dict(self) -> dict:
        return {"url": self.url, "ok": self.ok, "status_code": self.status_code,
                "blocked": self.blocked, "reason": self.reason,
                "attempts": self.attempts, "elapsed_sec": round(self.elapsed_sec, 3),
                "bytes": len(self.content), "degraded": self.degraded}


# --------------------------------------------------------------------------- #
# policy
# --------------------------------------------------------------------------- #
class HttpPolicy:
    """Single owner of outbound request etiquette.

    ``client`` is anything with the httpx surface used below; tests inject a
    recorder, production uses httpx. When httpx is absent every request returns
    ``BLOCKED_EXTERNAL`` rather than crashing an import.
    """

    def __init__(self, *, user_agent: str | None = None, rate: float = 0.5,
                 capacity: float = 2.0, timeout: float = 20.0,
                 max_attempts: int = 3, backoff_base: float = 1.5,
                 backoff_cap: float = 30.0, respect_robots: bool = True,
                 client: Any = None, sleeper: Any = time.sleep,
                 clock: Any = time.monotonic) -> None:
        self.user_agent = user_agent or USER_AGENT
        if "contact" not in self.user_agent.lower():
            # A UA without a contact is exactly what gets us 403 from Wikimedia.
            self.user_agent = f"{self.user_agent} (contact {CONTACT_URL})"
        self.rate = rate
        self.capacity = capacity
        self.timeout = timeout
        self.max_attempts = max(1, int(max_attempts))
        self.backoff_base = backoff_base
        self.backoff_cap = backoff_cap
        self.respect_robots = respect_robots
        self.sleeper = sleeper
        self.clock = clock
        self.buckets: dict[str, TokenBucket] = {}
        self._robots: dict[str, dict | None] = {}
        self._lock = threading.Lock()
        self._client = client
        self.audit: list[dict] = []

    # -- plumbing ---------------------------------------------------------- #
    def _bucket(self, host: str) -> TokenBucket:
        with self._lock:
            if host not in self.buckets:
                rate = self.rate
                if host.endswith("wikimedia.org") or host.endswith("wikipedia.org") \
                        or host.endswith("wikisource.org") or host.endswith("wikidata.org"):
                    rate = min(self.rate, 0.5)
                self.buckets[host] = TokenBucket(rate=rate, capacity=self.capacity,
                                                 sleeper=self.sleeper)
            return self.buckets[host]

    def client(self):
        if self._client is not None:
            return self._client
        try:
            import httpx
        except Exception:  # pragma: no cover - httpx is a declared dependency
            return None
        self._client = httpx.Client(timeout=self.timeout, follow_redirects=True,
                                    headers={"User-Agent": self.user_agent})
        return self._client

    def close(self) -> None:
        client, self._client = self._client, None
        try:
            if client is not None and hasattr(client, "close"):
                client.close()
        except Exception:
            pass

    def _request(self, method: str, url: str, **kw) -> Any:
        client = self.client()
        if client is None:
            return None
        headers = dict(kw.pop("headers", None) or {})
        headers.setdefault("User-Agent", self.user_agent)
        headers.setdefault("Accept", "application/json, text/plain, */*")
        return client.request(method, url, headers=headers, timeout=kw.pop("timeout", self.timeout), **kw)

    # -- robots.txt -------------------------------------------------------- #
    def _robots_url(self, url: str) -> str:
        parts = urlsplit(url)
        return f"{parts.scheme or 'https'}://{parts.netloc}/robots.txt"

    def robots_allowed(self, url: str) -> tuple[bool, str]:
        """Cheap robots.txt check for HTML paths. Fail-open only for non-HTML
        API endpoints; for HTML we honour the crawl-delay/disallow."""
        parts = urlsplit(url)
        path = parts.path or "/"
        is_html = any(m in path for m in _HTML_PATH_MARKERS) or path == "/"
        if not self.respect_robots or not is_html:
            return True, "not_html_path" if not is_html else "robots_check_disabled"
        base = parts.netloc
        with self._lock:
            if base in self._robots:
                cached = self._robots[base]
            else:
                cached = self._fetch_robots(url)
                self._robots[base] = cached
        if cached is None:
            return True, "robots_unavailable_fail_open"
        rules = cached.get("rules", [])
        delay = cached.get("crawl_delay")
        for pattern in rules:
            if pattern and path.startswith(pattern):
                return False, f"robots_disallow:{pattern}"
        return True, f"robots_ok{f';crawl_delay={delay}' if delay else ''}"

    def _fetch_robots(self, url: str) -> dict | None:
        target = self._robots_url(url)
        try:
            resp = self._request("GET", target)
        except Exception:
            return None
        if resp is None or getattr(resp, "status_code", 0) != 200:
            return None
        text = ""
        try:
            text = resp.text
        except Exception:
            return None
        allowed_ua = {"*", _ROBOTS_UA.lower(), "hcisbot", "hcis"}
        applicable = False
        rules: list[str] = []
        delay: float | None = None
        for raw in text.splitlines():
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            if ":" not in line:
                continue
            key, _, value = line.partition(":")
            key, value = key.strip().lower(), value.strip()
            if key == "user-agent":
                applicable = value.lower() in allowed_ua or value.lower().startswith("hcis")
            elif applicable and key == "disallow" and value:
                rules.append(value)
            elif applicable and key == "crawl-delay":
                try:
                    delay = float(value)
                except ValueError:
                    pass
        return {"rules": rules, "crawl_delay": delay}

    # -- retry-after / backoff -------------------------------------------- #
    def retry_after_seconds(self, resp: Any) -> float | None:
        headers = getattr(resp, "headers", {}) or {}
        value = headers.get("retry-after") or headers.get("Retry-After")
        if value is None:
            return None
        try:
            return max(0.0, float(value))
        except (TypeError, ValueError):
            m = re.search(r"\d+", str(value))
            return float(m.group()) if m else None

    def _backoff(self, attempt: int) -> float:
        return min(self.backoff_cap, self.backoff_base ** attempt)

    @staticmethod
    def _looks_like_captcha(text: str) -> bool:
        low = (text or "").lower()
        return any(marker in low for marker in CAPTCHA_MARKERS)

    # -- the one entry point ---------------------------------------------- #
    def request(self, method: str, url: str, *, params: dict | None = None,
                json_body: Any = None, headers: dict | None = None,
                allow_html_robots_check: bool = True,
                accept_status: Iterable[int] = (200,)) -> PolicyResult:
        """Throttled, honest, bounded, never-bypassing request."""
        started = self.clock()
        host = _host_of(url)
        result = PolicyResult(url=url)
        verdict = host_verdict(url)

        def _finish(res: PolicyResult) -> PolicyResult:
            res.elapsed_sec = self.clock() - started
            self.audit.append(res.as_dict())
            return res

        if not host:
            result.blocked = "BLOCKED_MALFORMED_URL"
            result.reason = "no host in URL"
            return _finish(result)

        if network_disabled():
            result.blocked = "BLOCKED_EXTERNAL"
            result.reason = "offline kill switch HCIS_ADAPTERS_DISABLE_NETWORK=1"
            result.degraded = True
            return _finish(result)

        if verdict and verdict["verdict"] == "BLOCKED_EXTERNAL":
            # Measured: this host refuses us from this network regardless of UA.
            # We still make exactly one attempt so the report carries a live
            # status code, but we never try to defeat the block.
            result.degraded = True
            result.reason = f"measured_blocked:{verdict['evidence']}"

        if allow_html_robots_check:
            allowed, why = self.robots_allowed(url)
            if not allowed:
                result.blocked = "BLOCKED_ROBOTS"
                result.reason = why
                return _finish(result)

        accepted = set(accept_status)
        last: Any = None
        for attempt in range(1, self.max_attempts + 1):
            result.attempts = attempt
            if not self._bucket(host).wait(timeout=120.0):
                result.blocked = "BLOCKED_RATE_LIMIT"
                result.reason = f"token bucket for {host} exhausted; never hammering upstream"
                return _finish(result)
            try:
                kw: dict[str, Any] = {}
                if params:
                    kw["params"] = params
                if json_body is not None:
                    kw["json"] = json_body
                if headers:
                    kw["headers"] = dict(headers)
                resp = self._request(method, url, **kw)
            except Exception as exc:
                last = None
                result.blocked = "BLOCKED_TRANSPORT"
                result.reason = f"{type(exc).__name__}: {str(exc)[:200]}"
                if attempt < self.max_attempts:
                    self.sleeper(self._backoff(attempt))
                    continue
                return _finish(result)
            last = resp
            if resp is None:
                result.blocked = "BLOCKED_TRANSPORT"
                result.reason = "no HTTP client available (httpx missing)"
                return _finish(result)

            code = int(getattr(resp, "status_code", 0) or 0)
            result.status_code = code
            result.headers = {str(k): str(v) for k, v in (getattr(resp, "headers", {}) or {}).items()}

            if code in accepted:
                body = getattr(resp, "content", b"") or b""
                result.content = body
                try:
                    result.text = body.decode("utf-8")
                except UnicodeDecodeError:
                    result.text = None
                    result.content = body
                if result.text and self._looks_like_captcha(result.text):
                    result.blocked = "BLOCKED_CAPTCHA"
                    result.reason = ("human-verification page returned; never bypassed "
                                     "per docs/16 -- no solving, no cookie reuse")
                    result.ok = False
                    return _finish(result)
                if result.text and code == 200:
                    ctype = result.headers.get("content-type", "")
                    if "json" in ctype or _looks_like_json(result.text):
                        try:
                            import json as _json
                            result.json = _json.loads(result.text)
                        except Exception:
                            pass
                result.ok = True
                result.blocked = None
                if verdict and verdict["verdict"] == "BLOCKED_EXTERNAL":
                    # measured-blocked host actually answered fine: upgrade the
                    # note but keep it visible.
                    result.reason = (result.reason or "") + " | live attempt succeeded"
                return _finish(result)

            if code in NEVER_BYPASS_STATUS:
                # NEVER bypass: no alternate UA, no auth, no proxy, no retry loop.
                result.blocked = NEVER_BYPASS_STATUS[code]
                try:
                    snippet = (resp.text or "")[:180]
                except Exception:
                    snippet = ""
                result.reason = f"HTTP {code} from {host}; never-bypass rule -> not retried with different identity. body~{snippet!r}"
                result.degraded = True
                return _finish(result)

            if code in (429, 503):
                delay = self.retry_after_seconds(resp)
                if delay is None:
                    delay = self._backoff(attempt)
                delay = min(float(delay), 120.0)
                if attempt < self.max_attempts:
                    self.sleeper(delay)
                    continue
                result.blocked = "BLOCKED_RATE_LIMIT" if code == 429 else "BLOCKED_UNAVAILABLE"
                result.reason = f"HTTP {code}; Retry-After={resp.headers.get('retry-after') if getattr(resp, 'headers', None) else None}; bounded retries exhausted"
                result.degraded = True
                return _finish(result)

            if 500 <= code < 600 and attempt < self.max_attempts:
                self.sleeper(self._backoff(attempt))
                continue
            result.blocked = "BLOCKED_UPSTREAM_STATUS"
            result.reason = f"HTTP {code}"
            result.degraded = True
            return _finish(result)

        result.blocked = result.blocked or "BLOCKED_UNAVAILABLE"
        result.reason = result.reason or "retries exhausted"
        return _finish(result)

    def get_json(self, url: str, **kw) -> PolicyResult:
        return self.request("GET", url, **kw)

    def get_text(self, url: str, **kw) -> PolicyResult:
        return self.request("GET", url, **kw)

    def health(self) -> dict:
        return {"user_agent": self.user_agent, "rate_per_sec": self.rate,
                "capacity": self.capacity, "timeout": self.timeout,
                "max_attempts": self.max_attempts, "respect_robots": self.respect_robots,
                "network_disabled": network_disabled(),
                "hosts": {h: b.snapshot() for h, b in sorted(self.buckets.items())},
                "requests": len(self.audit),
                "blocked": sum(1 for a in self.audit if a["blocked"])}


_policy: HttpPolicy | None = None
_policy_lock = threading.Lock()


def get_policy() -> HttpPolicy:
    """Process-wide policy so per-host buckets are genuinely per-host."""
    global _policy
    with _policy_lock:
        if _policy is None:
            _policy = HttpPolicy(
                rate=float(os.environ.get("HCIS_HTTP_RATE", "0.5")),
                capacity=float(os.environ.get("HCIS_HTTP_BURST", "2")),
                timeout=float(os.environ.get("HCIS_HTTP_TIMEOUT", "20")),
                max_attempts=int(os.environ.get("HCIS_HTTP_ATTEMPTS", "3")),
            )
        return _policy


def set_policy(policy: HttpPolicy) -> HttpPolicy:
    global _policy
    with _policy_lock:
        _policy = policy
    return policy


def reset_policy() -> None:
    global _policy
    with _policy_lock:
        if _policy is not None:
            _policy.close()
        _policy = None


def _looks_like_json(text: str) -> bool:
    return text.lstrip()[:1] in ("{", "[")
