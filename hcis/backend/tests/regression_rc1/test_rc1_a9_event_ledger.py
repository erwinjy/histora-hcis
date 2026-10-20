"""RC1-ACQ-A9-4 regression: a crash must not destroy the acquisition event ledger.

Real behaviour measured in the isolated instance: `run_search` commits the
AcquisitionQuery row up front (service.py:277-280) but every event
(`QUERY_PLANNED`, `SEARCH_COMPLETED`, `PROVIDER_BLOCKED`, `SEARCH_FAILED`) is
only added to the session and committed at the very end of the call. When the
request died mid-loop, the whole event ledger vanished — the post-mortem DB had
1 query row, 0 candidates and **0 events**, so nobody could answer "which
institutions were queried, and why did they come back empty".

These tests force a mid-loop failure and require the ledger to survive it.
"""
from __future__ import annotations

from rc1_harness import (acq_service, api_client, engine_gap, fresh_session,  # noqa: F401
                   gap_with_subject, research, stub_connectors)  # fixtures shared by this directory's tests

import asyncio

import pytest
from sqlalchemy import select

from hcis.domain.models_ext import AcquisitionEvent, AcquisitionQuery


class BoomConnector:
    """Stands in for a connector that dies for a reason the product does not
    classify — the exact shape of the RobotsDisallowedError crash."""

    provider_id = "boom"
    trace: list = []
    last_search_meta: dict = {}

    class definition:
        default_acquisition_mode = None

    async def search(self, query):
        raise RuntimeError("FORCED_MID_LOOP_FAILURE")

    async def close(self):
        return None


@pytest.fixture
def crashing_service(session, tmp_path, stub_connectors):
    from hcis.acquisition.service import AcquisitionService
    from hcis.core.enums import PrivacyClass
    connectors = dict(stub_connectors)
    connectors["boom"] = BoomConnector()
    return AcquisitionService(session, connectors=connectors,
                              staging_root=tmp_path / "staging",
                              privacy_class=PrivacyClass.LOCAL_PREFERRED.value)


def events_for(session_factory, query_id):
    con = session_factory()
    try:
        return list(con.scalars(select(AcquisitionEvent).where(
            AcquisitionEvent.query_id == query_id)).all())
    finally:
        con.close()


def test_forced_mid_loop_failure_still_leaves_an_event_ledger(crashing_service,
                                                             gap_with_subject,
                                                             fresh_session):
    """RED today: the RuntimeError escapes and this run's own ledger is lost.

    The assertion is deliberately about events **linked to this run's tasks** —
    an unrelated row left over from gap creation must not be able to satisfy it.
    """
    with pytest.raises(RuntimeError, match="FORCED_MID_LOOP_FAILURE"):
        asyncio.run(crashing_service.source_gap_search(
            gap_with_subject, providers=["europeana", "boom"], limit=5))

    con = fresh_session()
    try:
        queries = list(con.scalars(select(AcquisitionQuery)).all())
        all_events = list(con.scalars(select(AcquisitionEvent)).all())
    finally:
        con.close()
    assert queries, "the task row itself must survive the crash"
    linked = [e for e in all_events if e.query_id in {q.id for q in queries}]
    assert linked, (
        f"the event ledger was destroyed by the failure: {len(all_events)} events exist "
        f"and none of them is traceable to the {len(queries)} task rows that survived")


def test_each_planned_query_is_recorded_before_provider_io(crashing_service,
                                                          gap_with_subject,
                                                          fresh_session):
    with pytest.raises(RuntimeError):
        asyncio.run(crashing_service.source_gap_search(
            gap_with_subject, providers=["europeana", "boom"], limit=5))
    con = fresh_session()
    try:
        queries = list(con.scalars(select(AcquisitionQuery)).all())
        planned = [e for e in con.scalars(select(AcquisitionEvent)).all()
                   if str(e.event_type).upper() == "QUERY_PLANNED"]
    finally:
        con.close()
    assert queries and planned, "QUERY_PLANNED must be durable before providers run"
    assert {e.query_id for e in planned} & {q.id for q in queries}, (
        "planned events must be traceable from the task they belong to")


def test_events_are_traceable_from_the_task_that_failed(crashing_service, gap_with_subject,
                                                       fresh_session):
    with pytest.raises(RuntimeError):
        asyncio.run(crashing_service.source_gap_search(
            gap_with_subject, providers=["boom", "europeana"], limit=5))
    con = fresh_session()
    try:
        queries = list(con.scalars(select(AcquisitionQuery)).all())
        events = list(con.scalars(select(AcquisitionEvent)).all())
    finally:
        con.close()
    linked = [e for e in events if e.query_id in {q.id for q in queries}]
    assert linked, (f"no event can be traced back to a task; "
                    f"{len(events)} events, {len(queries)} tasks")


def test_healthy_run_does_not_duplicate_the_ledger(acq_service, gap_with_subject,
                                                   fresh_session):
    """Negative case for the durability fix: committing per event must not
    multiply events or write records for providers that were never queried."""
    asyncio.run(acq_service.source_gap_search(gap_with_subject, providers=["europeana"],
                                              limit=5))
    con = fresh_session()
    try:
        events = list(con.scalars(select(AcquisitionEvent)).all())
        queries = list(con.scalars(select(AcquisitionQuery)).all())
    finally:
        con.close()
    planned = [e for e in events if str(e.event_type).upper() == "QUERY_PLANNED"]
    assert len(planned) == len(queries), (
        f"one QUERY_PLANNED per planned task expected: {len(planned)} vs {len(queries)}")
    assert {str(e.detail_json.get("provider_id")) for e in events
            if str(e.event_type).upper() == "SEARCH_COMPLETED"} == {"europeana"}, \
        "events must name only providers that were actually queried"
