"""Outbound HTTP policy — the single place that decides *how* HCIS talks to institutions.

Rate limiting (``hcis.acquisition.ratelimit``) decides *how often*; this module
decides *what is legitimate to send at all*:

* an honest, self-identifying User-Agent containing a contact URL — browser
  spoofing is refused outright, because institutions that return 403 to spoofed
  agents are exercising exactly the access control HCIS must not evade
  (docs/24 §2 "禁止绕过", docs/16, gates A3);
* ``robots.txt`` respect, cached per host, with a per-provider fallback for hosts
  that serve no robots file (gate A1/A3);
* byte ceilings and media-type ceilings for downloads, so an "open" endpoint
  cannot turn into an unbounded bulk crawl;
* explicit refusal of headless-browser execution and of full-site crawling;
* secret redaction so API keys never reach logs or provenance records.

Nothing here decides rights: ``rights.py`` does. This module only guarantees
that whatever HCIS sends is policy-compliant on its face.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Iterable
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

import httpx

# --------------------------------------------------------------------------- #
# errors
# --------------------------------------------------------------------------- #
class HttpPolicyError(RuntimeError):
    """Base class for policy refusals. Refusals are always explicit."""

    def __init__(self, message: str, detail: dict | None = None):
        super().__init__(message)
        self.detail = detail or {}

    def to_dict(self) -> dict:
        return {"error": type(self).__name__, "reason": str(self), **self.detail}


class UserAgentPolicyError(HttpPolicyError):
    pass


class RobotsDisallowedError(HttpPolicyError):
    pass


class CrawlScopeError(HttpPolicyError):
    """Raised when a caller asks for something HCIS forbids: full-site crawl,
    headless browser, or paging past the declared ceiling."""


class DownloadTooLargeError(HttpPolicyError):
    pass


class MediaTypeNotAllowedError(HttpPolicyError):
    pass


# --------------------------------------------------------------------------- #
# identity
# --------------------------------------------------------------------------- #
APP_NAME = "HCIS"
APP_VERSION = "0.2.0"
APP_DESCRIPTION = "Historical Causal Intelligence System (local-first research app)"
DEFAULT_CONTACT_URL = "https://hcis.local/contact"
CONTACT_URL_ENV = "HCIS_CONTACT_URL"

# Tokens that make a UA *unidentifiable* — a UA that claims to be a browser is
# deliberately misleading an institution, so it is refused before any request.
_BROWSER_IMPERSONATION = re.compile(
    r"\b(Mozilla/5\.0|AppleWebKit|Chrome/|Safari/|Gecko/|HeadlessChrome|PhantomJS|Puppeteer|Playwright)\b",
    re.IGNORECASE,
)
_CONTACT_PATTERNS = (
    re.compile(r"(?:https?://|mailto:)"),
)


def contact_url_override() -> str | None:
    """Operators can point the UA at their own contact address."""
    import os

    return os.environ.get(CONTACT_URL_ENV) or None


def build_user_agent(contact_url: str | None = None, *, extra: str = "") -> str:
    """Compose an honest UA: who we are, what we are, and how to reach us.

    Wikimedia Commons is the instructive case: it answers 403 to browser-spoofed
    agents and 200 to a self-identifying one. Being identifiable is both the law
    of the land and the cheapest way to be allowed in.

    An explicitly empty ``contact_url`` is a refusal, not a fallback: a caller who
    passes ``""`` is asking for an anonymous agent, and anonymous agents are what
    got scrapers blocked. Only ``None`` (unspecified) falls back to the default or
    to ``HCIS_CONTACT_URL``.
    """
    if contact_url is not None and not contact_url.strip():
        raise UserAgentPolicyError("USER_AGENT_CONTACT_URL_REQUIRED:"
                                  "an empty contact address was passed explicitly")
    contact = (contact_url or contact_url_override() or DEFAULT_CONTACT_URL).strip()
    if not contact:
        raise UserAgentPolicyError("USER_AGENT_CONTACT_REQUIRED")

    if not any(p.search(contact) for p in _CONTACT_PATTERNS):
        raise UserAgentPolicyError(
            f"USER_AGENT_CONTACT_MUST_BE_URL_OR_MAILTO:{contact}")
    parts = [f"{APP_NAME}/{APP_VERSION}", f"({APP_DESCRIPTION}", f"contact: {contact}"]
    if extra:
        parts.insert(2, extra)
    # close the parenthesis opened after the app name
    head = " ".join(parts[:2])
    tail = "; ".join(parts[2:]) + ")"
    ua = f"{head}; {tail}"
    assert_user_agent_honest(ua)
    return ua


def assert_user_agent_honest(user_agent: str) -> None:
    """Refuse browser impersonation and anonymous agents."""
    if not user_agent or len(user_agent) < 12:
        raise UserAgentPolicyError(f"USER_AGENT_TOO_THIN:{user_agent!r}")
    if _BROWSER_IMPERSONATION.search(user_agent):
        raise UserAgentPolicyError(
            "USER_AGENT_BROWSER_IMPERSONATION_FORBIDDEN:"
            "HCIS identifies itself; it does not pretend to be a browser")
    if not any(p.search(user_agent) for p in _CONTACT_PATTERNS):
        raise UserAgentPolicyError("USER_AGENT_CONTACT_URL_MISSING")
    if APP_NAME.lower() not in user_agent.lower():
        raise UserAgentPolicyError("USER_AGENT_APP_NAME_MISSING")


# --------------------------------------------------------------------------- #
# url hygiene / redaction
# --------------------------------------------------------------------------- #
_SECRET_PARAMS = {"api_key", "apikey", "wskey", "key", "token", "access_token",
                  "secret", "password", "subscription-key"}


def redact_url(url: str, *, reveal_secrets: bool = False) -> str:
    """Strip credentials from a URL before it is logged or stored.

    Provenance has to record *where a file came from* (docs/24 §7, §16) without
    turning the database into a keyring.
    """
    if reveal_secrets:
        return url
    parts = urlsplit(url)
    if not parts.query:
        return url
    kept = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        if key.lower() in _SECRET_PARAMS:
            kept.append((key, "***REDACTED***"))
        else:
            kept.append((key, value))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(kept), ""))


def canonical_url(url: str) -> str:
    """Scheme/host-case-normalised URL with fragment and tracking params dropped.

    Used by the dedup canonical-URL layer, so it must be deterministic and must
    not merge two genuinely different objects.
    """
    parts = urlsplit(url.strip())
    if not parts.netloc:
        return url.strip()
    host = parts.netloc.lower()
    for prefix in ("www.", "m."):
        if host.startswith(prefix):
            host = host[len(prefix):]
    path = re.sub(r"/{2,}", "/", parts.path or "/")
    if path.endswith("/") and len(path) > 1:
        path = path.rstrip("/")
    keep_query = []
    for key, value in parse_qsl(parts.query, keep_blank_values=True):
        if key.lower() in {"utm_source", "utm_medium", "utm_campaign", "utm_term",
                           "utm_content", "ref", "fbclid", "gclid", "jsessionid",
                           "sid", "phpsessid"}:
            continue
        keep_query.append((key.lower(), value))
    query = urlencode(sorted(keep_query))
    return urlunsplit((parts.scheme.lower(), host, path, query, ""))


def same_institution_work(url_a: str, url_b: str) -> bool:
    """Cheap check used only to group candidates, never to merge them."""
    return canonical_url(url_a) == canonical_url(url_b)


# --------------------------------------------------------------------------- #
# policy object
# --------------------------------------------------------------------------- #
DEFAULT_ALLOWED_MEDIA = (
    "application/pdf", "image/jpeg", "image/png", "image/tiff", "image/webp",
    "text/plain", "text/html", "application/xml", "text/xml",
    "application/json", "application/epub+zip", "application/tei+xml",
    "application/msword", "application/vnd.oasis.opendocument.text",
    "application/zip", "image/jp2",
)

MAX_BYTES_DEFAULT = 200 * 1024 * 1024          # 200 MiB per object
MAX_PAGES_DEFAULT = 1                          # permitted-HTML discovery
MAX_HTML_RESPONSE_BYTES = 4 * 1024 * 1024      # we parse, we do not archive sites


@dataclass(frozen=True)
class HttpPolicy:
    """Per-provider outbound conduct rules."""

    user_agent: str = field(default_factory=lambda: build_user_agent())
    contact_url: str = DEFAULT_CONTACT_URL
    timeout_seconds: float = 30.0
    connect_timeout_seconds: float = 10.0
    max_redirects: int = 5
    allow_redirects: bool = True
    respect_robots: bool = True
    robots_allow_when_absent: bool = True
    max_download_bytes: int = MAX_BYTES_DEFAULT
    allowed_media_types: tuple[str, ...] = DEFAULT_ALLOWED_MEDIA
    max_pages_per_discovery_run: int = MAX_PAGES_DEFAULT
    allow_headless_browser: bool = False
    allow_full_site_crawl: bool = False
    send_contact_in_query: bool = False

    def __post_init__(self) -> None:
        assert_user_agent_honest(self.user_agent)
        if not self.contact_url:
            raise UserAgentPolicyError("CONTACT_URL_REQUIRED")

    @classmethod
    def for_provider(cls, provider: dict | None = None, **overrides: Any) -> "HttpPolicy":
        provider = provider or {}
        pol = provider.get("http_policy") or {}
        merged: dict[str, Any] = {
            "contact_url": pol.get("contact_url") or contact_url_override() or DEFAULT_CONTACT_URL,
            "timeout_seconds": pol.get("timeout_seconds", cls.timeout_seconds),
            "max_redirects": pol.get("max_redirects", cls.max_redirects),
            "respect_robots": pol.get("respect_robots", cls.respect_robots),
            "robots_allow_when_absent": pol.get("robots_allow_when_absent",
                                                cls.robots_allow_when_absent),
            "max_download_bytes": pol.get("max_download_bytes", cls.max_download_bytes),
            "allowed_media_types": tuple(pol.get("allowed_media_types")
                                         or cls.allowed_media_types),
            "max_pages_per_discovery_run": pol.get("max_pages_per_discovery_run",
                                                   cls.max_pages_per_discovery_run),
        }
        merged.update({k: v for k, v in overrides.items() if k in
                       {f for f in cls.__dataclass_fields__}})
        ua = pol.get("user_agent") or build_user_agent(merged["contact_url"])
        return cls(user_agent=ua, **merged)

    def client_kwargs(self) -> dict[str, Any]:
        return {
            "headers": self.request_headers(),
            "timeout": httpx.Timeout(self.timeout_seconds,
                                      connect=self.connect_timeout_seconds),
            "follow_redirects": self.allow_redirects,
            "max_redirects": self.max_redirects,
        }

    def request_headers(self, extra: dict | None = None) -> dict[str, str]:
        headers = {
            "User-Agent": self.user_agent,
            "From": self.contact_url,
            "Accept-Encoding": "gzip, deflate",
        }
        if extra:
            headers.update(extra)
        return headers

    def check_media_type(self, content_type: str | None) -> str:
        base = (content_type or "").split(";")[0].strip().lower()
        if not base:
            raise MediaTypeNotAllowedError("MEDIA_TYPE_UNKNOWN:"
                                          "refusing to store a file of unknown type")
        if base not in {t.lower() for t in self.allowed_media_types}:
            raise MediaTypeNotAllowedError(f"MEDIA_TYPE_NOT_ALLOWED:{base}")
        return base

    def check_scope(self, *, crawl_all: bool = False, headless: bool = False,
                    max_pages: int | None = None) -> None:
        """Gate the two habits that get research tools blocked: site crawling and
        browser automation."""
        if crawl_all and not self.allow_full_site_crawl:
            raise CrawlScopeError(
                "FULL_SITE_CRAWL_FORBIDDEN:docs/24 §3 — permitted HTML discovery is a "
                "last resort for single documents, never a site crawl")
        if headless and not self.allow_headless_browser:
            raise CrawlScopeError(
                "HEADLESS_BROWSER_FORBIDDEN:docs/24 §3 — no headless browsing in RC0")
        if max_pages is not None and max_pages > self.max_pages_per_discovery_run:
            raise CrawlScopeError(
                f"PAGE_CEILING_EXCEEDED:{max_pages}>{self.max_pages_per_discovery_run}")


POLICY = HttpPolicy()


# --------------------------------------------------------------------------- #
# robots
# --------------------------------------------------------------------------- #
@dataclass
class RobotsVerdict:
    url: str
    robots_url: str | None
    allowed: bool
    reason: str
    status: int | None = None
    fetched_at: float | None = None

    def to_dict(self) -> dict:
        return {"url": self.url, "robots_url": self.robots_url, "allowed": self.allowed,
                "reason": self.reason, "robots_status": self.status,
                "checked_at": self.fetched_at}


def robots_url_for(url: str) -> str:
    parts = urlsplit(url)
    return urlunsplit((parts.scheme, parts.netloc, "/robots.txt", "", ""))


class RobotsPolicy:
    """Per-host ``robots.txt`` cache with an explicit verdict per URL.

    The file is fetched *with the same honest UA* we use everywhere else — a
    robots file read under a different identity tells you nothing about the
    identity you are about to present.
    """

    def __init__(self, policy: HttpPolicy | None = None, *, cache_ttl: float = 3600.0):
        self.policy = policy or POLICY
        self.cache_ttl = cache_ttl
        self._parsers: dict[str, tuple[RobotFileParser | None, float, int | None]] = {}
        self._verdicts: list[RobotsVerdict] = []

    # -- sync helpers (used by tests and by pre-flight checks) -------------- #
    def parse(self, host: str, text: str | None, status: int | None) -> RobotFileParser | None:
        if text is None:
            return None
        parser = RobotFileParser(f"{host}/robots.txt")
        parser.set_url(f"{host}/robots.txt")
        parser.parse(text.splitlines())
        return parser

    def _cached(self, host: str):
        entry = self._parsers.get(host)
        if entry and (entry[1] + self.cache_ttl) > __import__("time").monotonic():
            return entry
        return None

    async def _host_rules(self, client: httpx.AsyncClient, url: str) -> tuple[RobotFileParser | None, int | None]:
        parts = urlsplit(url)
        host = f"{parts.scheme}://{parts.netloc}"
        cached = self._cached(host)
        if cached:
            return cached[0], cached[2]
        robots_url = robots_url_for(url)
        status: int | None = None
        parser: RobotFileParser | None = None
        try:
            resp = await client.get(robots_url)
            status = resp.status_code
            if status == 200:
                parser = self.parse(host, resp.text, status)
        except httpx.HTTPError as exc:
            status = None
            parser = None
            self._verdicts.append(RobotsVerdict(url, robots_url, False,
                                                f"ROBOTS_FETCH_ERROR:{type(exc).__name__}",
                                                None, __import__("time").time()))
        self._parsers[host] = (parser, __import__("time").monotonic(), status)
        return parser, status

    async def check(self, client: httpx.AsyncClient, url: str, *, method: str = "GET") -> RobotsVerdict:
        """Return an explicit, recorded verdict. Never silently allow."""
        if not self.policy.respect_robots:
            return self._record(RobotsVerdict(url, None, True, "ROBOTS_CHECK_DISABLED_BY_POLICY"))
        parser, status = await self._host_rules(client, url)
        if parser is None:
            if status in (401, 403, 404) and self.policy.robots_allow_when_absent:
                reason = (f"ROBOTS_ABSENT_OR_FORBIDDEN_{status}:no robots file readable; "
                          f"provider policy permits this single documented request")
                return self._record(RobotsVerdict(url, robots_url_for(url), True, reason,
                                                  status))
            return self._record(RobotsVerdict(
                url, robots_url_for(url), False,
                f"ROBOTS_UNAVAILABLE_{status}:conservative deny", status))
        allowed = parser.can_fetch(self.policy.user_agent, url)
        reason = ("ROBOTS_ALLOW" if allowed else
                  f"ROBOTS_DISALLOW:robots.txt forbids '{self.policy.user_agent}' for "
                  f"{redact_url(url)}")
        return self._record(RobotsVerdict(url, robots_url_for(url), allowed, reason, status))

    def _record(self, verdict: RobotsVerdict) -> RobotsVerdict:
        verdict.fetched_at = __import__("time").time()
        self._verdicts.append(verdict)
        return verdict

    @property
    def checks(self) -> list[dict]:
        return [v.to_dict() for v in self._verdicts]

    def assert_allowed(self, client: httpx.AsyncClient, url: str, *, method: str = "GET"):
        """Awaitable guard used at every call site."""
        async def _guard() -> RobotsVerdict:
            verdict = await self.check(client, url, method=method)
            if not verdict.allowed:
                raise RobotsDisallowedError(
                    f"ROBOTS_DISALLOWED:{redact_url(url)}", {"verdict": verdict.to_dict()})
            return verdict
        return _guard()


def media_types_ok(content_type: str | None, allowed: Iterable[str]) -> bool:
    base = (content_type or "").split(";")[0].strip().lower()
    return bool(base) and base in {t.lower() for t in allowed}
