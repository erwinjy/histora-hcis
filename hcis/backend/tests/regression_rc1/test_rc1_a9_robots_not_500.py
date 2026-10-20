"""RC1-ACQ-A9-2 regression: a provider robots/access refusal must not become 500.

Real behaviour measured in the isolated instance: with a valid compact subject,
`POST /api/acquisition/gap-search` committed one CONFIRMING AcquisitionQuery row,
then the National Palace Museum connector's robots check raised
`RobotsDisallowedError` (a `HttpPolicyError` → `RuntimeError`), which is **not**
in `run_search`'s except tuple and is **not** mapped by the `/gap-search` route
(the sibling `/search` route does map it). The request died as HTTP 500, the
CONTRADICTING and INDEPENDENT plans never ran, and the whole per-provider
result set — which lived only in memory — was lost.

Requirements pinned here: the refusal must be an explicit, persisted,
auditable restricted status with its reason; the request must not answer 500;
and nothing may be downloaded from a robots-disallowed provider.
"""
from __future__ import annotations

from rc1_harness import (acq_service, api_client, engine_gap, fresh_session,  # noqa: F401
                   gap_with_subject, research, stub_connectors)  # fixtures shared by this directory's tests

import asyncio

import pytest
from sqlalchemy import select

from hcis.domain.models_ext import AcquisitionEvent, AcquisitionJob, AcquisitionQuery

REQUIRED_INTENTS = {"CONFIRMING", "CONTRADICTING", "INDEPENDENT"}


def test_gap_search_with_robots_disallowed_provider_is_not_500(api_client, gap_with_subject):
    """RED today: HTTP 500 with no body contract at all."""
    response = api_client.post("/api/acquisition/gap-search",
                               json={"gap_id": gap_with_subject, "limit": 5,
                                     "providers": ["europeana", "npm_tw"]})
    assert response.status_code != 500, (
        f"robots refusal must not surface as a server fault: {response.status_code} "
        f"{response.text[:200]}")
    assert response.status_code == 200, response.text[:300]
    body = response.json()
    assert body.get("intents_covered") == sorted(REQUIRED_INTENTS), (
        f"three-sided search was not completed: {body.get('intents_covered')}")


def test_robots_provider_is_recorded_as_restricted_with_reason(api_client, gap_with_subject):
    body = api_client.post("/api/acquisition/gap-search",
                           json={"gap_id": gap_with_subject, "limit": 5,
                                 "providers": ["europeana", "npm_tw"]}).json()
    npm = {}
    for intent, run in (body.get("runs") or {}).items():
        npm[intent] = (run.get("providers") or {}).get("npm_tw") or {}
    assert npm, "the robots-disallowed provider must appear in the result set"
    for intent, record in npm.items():
        status = str(record.get("status")).upper()
        assert status in {"ROBOTS_DISALLOWED", "BLOCKED_RIGHTS", "BLOCKED_EXTERNAL"}, \
            f"{intent}: unexpected status {record}"
        reason = str(record.get("blocked") or record.get("reason") or record)
        assert "ROBOTS" in reason.upper(), f"{intent}: reason must name robots: {reason[:160]}"


def test_nothing_is_downloaded_from_a_robots_disallowed_provider(session, api_client,
                                                                 gap_with_subject):
    api_client.post("/api/acquisition/gap-search",
                    json={"gap_id": gap_with_subject, "limit": 5,
                          "providers": ["europeana", "npm_tw"]})
    jobs = session.scalars(select(AcquisitionJob)).all()
    npm_jobs = [j for j in jobs if str(getattr(j, "candidate_id", "")) in
                {c for c in session.scalars(select(AcquisitionQuery).id())}]
    assert not any(str(getattr(j, "state", "")).upper() in
                   {"DOWNLOADING", "DOWNLOADED", "IMPORTED"} and
                   _is_npm(j, session) for j in jobs), \
        "a robots-refused provider must never reach download"


def _is_npm(job, session):
    from hcis.domain.models import AcquisitionCandidate
    cand = session.get(AcquisitionCandidate, getattr(job, "candidate_id", None))
    return bool(cand and cand.provider_id == "npm_tw")


def test_robots_refusal_is_persisted_and_traceable(fresh_session, api_client,
                                                   gap_with_subject):
    """Persistence check: the refusal must be readable after the request ends,
    from a different session — not just present in a response body."""
    api_client.post("/api/acquisition/gap-search",
                    json={"gap_id": gap_with_subject, "limit": 5,
                          "providers": ["europeana", "npm_tw"]})
    con = fresh_session()
    try:
        events = list(con.scalars(select(AcquisitionEvent)).all())
    finally:
        con.close()
    robots_events = [e for e in events
                     if "ROBOTS" in str(e.event_type).upper()
                     or "ROBOTS" in str(e.detail_json).upper()]
    assert robots_events, (
        f"no durable robots/access record; events={[e.event_type for e in events]}")
    for e in robots_events:
        assert e.detail_json, "restricted status must keep its reason/provenance"


def test_robots_clean_provider_is_still_searched(api_client, gap_with_subject):
    """Negative case: the fix must not turn into blanket provider blocking."""
    body = api_client.post("/api/acquisition/gap-search",
                           json={"gap_id": gap_with_subject, "limit": 5,
                                 "providers": ["europeana"]}).json()
    statuses = {(run.get("providers") or {}).get("europeana", {}).get("status")
                for run in (body.get("runs") or {}).values()}
    assert statuses and statuses <= {"OK", "NO_RESULTS"}, statuses
