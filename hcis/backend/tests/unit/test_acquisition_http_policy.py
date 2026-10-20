"""HTTP conduct policy: honest identification, robots respect, scope limits."""
from __future__ import annotations

import pytest

from hcis.acquisition.http_policy import (
    CrawlScopeError, HttpPolicy, RobotsDisallowedError, RobotsPolicy,
    UserAgentPolicyError, assert_user_agent_honest, build_user_agent, canonical_url,
    media_types_ok, redact_url, robots_url_for,
)


def test_user_agent_carries_contact_url_and_app_name():
    ua = build_user_agent("https://example.org/hcis-contact")
    assert "HCIS/" in ua
    assert "https://example.org/hcis-contact" in ua
    assert_user_agent_honest(ua)


def test_browser_impersonation_is_refused():
    for spoofed in ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120",
                    "curl/8.0 HeadlessChrome/1.0",
                    "python-requests/2.31 (Mozilla/5.0 compatible)"):
        with pytest.raises(UserAgentPolicyError):
            assert_user_agent_honest(spoofed)


def test_anonymous_user_agent_is_refused():
    with pytest.raises(UserAgentPolicyError):
        assert_user_agent_honest("HCIS/0.2.0")
    with pytest.raises(UserAgentPolicyError):
        build_user_agent("")


def test_contact_must_be_a_url_or_mailto():
    with pytest.raises(UserAgentPolicyError):
        build_user_agent("we are hcis")


def test_policy_defaults_forbid_headless_browsing_and_site_crawls():
    policy = HttpPolicy(user_agent=build_user_agent())
    assert policy.allow_headless_browser is False
    assert policy.allow_full_site_crawl is False
    with pytest.raises(CrawlScopeError):
        policy.check_scope(crawl_all=True)
    with pytest.raises(CrawlScopeError):
        policy.check_scope(headless=True)
    with pytest.raises(CrawlScopeError):
        policy.check_scope(max_pages=50)
    policy.check_scope(max_pages=1)


def test_provider_policy_can_lower_but_not_raise_the_ceilings():
    policy = HttpPolicy.for_provider({"http_policy": {"max_download_bytes": 1024,
                                                     "contact_url": "https://x.test/contact"}})
    assert policy.max_download_bytes == 1024
    assert policy.allow_full_site_crawl is False
    assert "https://x.test/contact" in policy.user_agent


def test_media_type_whitelist_is_enforced():
    policy = HttpPolicy(user_agent=build_user_agent())
    assert policy.check_media_type("image/jpeg; charset=binary") == "image/jpeg"
    with pytest.raises(Exception):
        policy.check_media_type("application/x-sh")
    with pytest.raises(Exception):
        policy.check_media_type(None)
    assert media_types_ok("application/pdf", policy.allowed_media_types) is True


def test_secrets_are_redacted_but_provenance_urls_stay_usable():
    assert "api2demo" not in redact_url(
        "https://api.europeana.eu/record/v2/search.json?wskey=api2demo&query=Ming")
    assert "query=Ming" in redact_url(
        "https://api.europeana.eu/record/v2/search.json?wskey=api2demo&query=Ming")
    assert "REDACTED" in redact_url("https://api.si.edu/x?q=1&api_key=SECRET")


def test_canonical_url_normalisation_is_stable_and_conservative():
    a = canonical_url("https://WWW.Example.ORG/Gallica/ark:/12148/btv1b10050599v?utm_source=x#frag")
    b = canonical_url("https://example.org/Gallica/ark:/12148/btv1b10050599v")
    assert a == b
    # a different object must not collapse onto the same key
    c = canonical_url("https://example.org/Gallica/ark:/12148/btv1b10050599v?view=thumbnails")
    assert c != b, "non-tracking query parameters distinguish real variants"


def test_robots_url_is_the_host_root():
    assert robots_url_for("https://gallica.bnf.fr/services/engine/search/sru") == \
        "https://gallica.bnf.fr/robots.txt"


@pytest.mark.asyncio
async def test_robots_disallow_is_refused_and_recorded():
    import httpx

    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/robots.txt"):
            return httpx.Response(200, text="User-agent: *\nDisallow: /\n")
        return httpx.Response(200, json={"ok": True})

    policy = HttpPolicy(user_agent=build_user_agent())
    robots = RobotsPolicy(policy)
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        verdict = await robots.check(client, "https://blocked.test/item/1")
        assert verdict.allowed is False
        assert "ROBOTS_DISALLOW" in verdict.reason
        with pytest.raises(RobotsDisallowedError):
            await robots.assert_allowed(client, "https://blocked.test/item/1")
    assert any(v["allowed"] is False for v in robots.checks), "the check must be auditable"


@pytest.mark.asyncio
async def test_absent_robots_file_permits_the_documented_single_request():
    import httpx

    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/robots.txt"):
            return httpx.Response(404, text="not found")
        return httpx.Response(200, json={"ok": True})

    robots = RobotsPolicy(HttpPolicy(user_agent=build_user_agent()))
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        verdict = await robots.check(client, "https://api.test/v1/search")
    assert verdict.allowed is True
    assert "ROBOTS_ABSENT_OR_FORBIDDEN_404" in verdict.reason


@pytest.mark.asyncio
async def test_robots_is_cached_per_host_and_honours_our_own_agent():
    import httpx

    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        if str(request.url).endswith("/robots.txt"):
            seen.append(request.headers["user-agent"])
            return httpx.Response(200, text="User-agent: HCIS\nDisallow: /private/\n")
        return httpx.Response(200, json={})

    robots = RobotsPolicy(HttpPolicy(user_agent=build_user_agent()))
    # Built the way the connectors build their client: policy headers on the client.
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler),
                                 headers=robots.policy.request_headers()) as client:
        await robots.check(client, "https://api.test/a")
        await robots.check(client, "https://api.test/b")
        private = await robots.check(client, "https://api.test/private/x")
    assert len(seen) == 1, "robots.txt is fetched once per host, not per request"
    assert seen[0].startswith("HCIS/"), "the robots file is read under the agent we present"
    assert private.allowed is False


def test_connector_client_carries_the_honest_agent_on_every_request():
    """The policy is only real if the client that leaves the process obeys it."""
    import asyncio

    import httpx

    from hcis.acquisition.connectors import EuropeanaConnector

    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers.get("user-agent", ""))
        if str(request.url).endswith("/robots.txt"):
            return httpx.Response(404, text="")
        return httpx.Response(200, json={"success": True, "items": []})

    async def run():
        connector = EuropeanaConnector()
        connector._client = httpx.AsyncClient(transport=httpx.MockTransport(handler),
                                              **connector.policy.client_kwargs())
        connector._owns_client = True
        await connector.search({"terms": ["袁崇焕"]})
        await connector.aclose()

    asyncio.run(run())
    assert seen, "a search happened"
    assert all(ua.startswith("HCIS/") for ua in seen), f"every request identifies itself: {seen}"

