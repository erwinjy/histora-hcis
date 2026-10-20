"""RC1-ACQ-A9-1 regression: Gap/subject → Acquisition Task must be a real contract.

Reproduced in the isolated RC1 instance on 2026-10-11: the hypothesis engine
emitted 19 SourceGap rows, none carrying a `subject`, so
`AcquisitionService.source_gap_search` fell back to the whole English+Chinese
description sentence as an outbound term and the planner's own privacy
invariants refused it (16/19 over 64 chars, 3/19 by the CJK>12 rule). Every
`POST /api/acquisition/gap-search` answered 451 PRIVACY_VIOLATION and
`acquisition_queries` stayed at 0 — the autonomous chain was unreachable from
real research state.

The fix must not fabricate an origin field and must not weaken the two
invariants: it has to hand the planner a subject that is a **substring of the
product's own knowledge state**, and refuse loudly when none exists.
"""
from __future__ import annotations

from rc1_harness import (acq_service, api_client, engine_gap, fresh_session,  # noqa: F401
                   gap_with_subject, research, stub_connectors)  # fixtures shared by this directory's tests

import asyncio

import pytest
from sqlalchemy import select

from hcis.acquisition.query_planner import (ExpansionError, PrivacyViolationError,
                                            plan_query)
from hcis.domain.models import Hypothesis
from hcis.domain.models_ext import AcquisitionQuery, SourceGap

REQUIRED_INTENTS = {"CONFIRMING", "CONTRADICTING", "INDEPENDENT"}


def planner_accepts(term: str) -> tuple[bool, str]:
    """Judged by the planner itself, not by a re-implementation of its limits."""
    try:
        plan = plan_query(term)
    except PrivacyViolationError as exc:
        return False, str(exc)
    except ExpansionError as exc:
        return False, f"EXPANSION:{exc}"
    return True, "|".join(plan.outbound_terms)


def run_gap_search(service, gap_id, providers=("europeana",)):
    return asyncio.run(service.source_gap_search(gap_id, providers=list(providers), limit=5))


def queries_for(session_factory, gap_id):
    con = session_factory()
    try:
        return list(con.scalars(select(AcquisitionQuery).where(
            AcquisitionQuery.source_gap_ref == gap_id)).all())
    finally:
        con.close()


def test_engine_emitted_gap_has_a_searchable_subject(research, engine_gap, session):
    """RED today: dimension_json holds only {hypothesis_id}, so the subject the
    planner receives is a 133-char sentence it must refuse."""
    gap = session.get(SourceGap, engine_gap)
    assert gap is not None
    subject = (gap.dimension_json or {}).get("subject")
    assert subject, f"emitted gap has no subject; description is a {len(gap.description)}-char sentence"
    ok, why = planner_accepts(subject)
    assert ok, f"the gap subject is not outbound-acceptable: {why}"
    hypothesis = session.get(Hypothesis, (gap.dimension_json or {}).get("hypothesis_id"))
    assert hypothesis is not None
    assert subject in hypothesis.statement, (
        f"subject {subject!r} must be text taken from the hypothesis statement, not invented")


def test_gap_search_from_engine_gap_creates_three_sided_tasks(acq_service, engine_gap,
                                                             fresh_session):
    """The real failure: this call raised PrivacyViolationError and stored nothing."""
    summary = run_gap_search(acq_service, engine_gap)
    assert summary["intents_covered"] == sorted(REQUIRED_INTENTS)
    rows = queries_for(fresh_session, engine_gap)
    assert {str(r.intent).upper() for r in rows} == REQUIRED_INTENTS, (
        f"three-sided tasks not persisted: {[r.intent for r in rows]}")


def test_task_provenance_points_back_to_the_gap(acq_service, engine_gap, fresh_session):
    run_gap_search(acq_service, engine_gap)
    rows = queries_for(fresh_session, engine_gap)
    assert rows, "no acquisition task row was persisted for this gap"
    for q in rows:
        assert str(q.source_gap_ref) == str(engine_gap)
        assert q.generated_by, "task must record what generated it"
        assert q.user_query, "task must record the subject it was planned from"
        assert q.intent, "task must record its search direction"


def test_gap_without_any_searchable_subject_refuses_loudly(research, session, acq_service,
                                                          fresh_session):
    """Negative case: no silent empty plan and no invented search term."""
    question = research.create_question("崇祯陕西赈济与民变之因果关系",
                                        scope_time={"start": 1628, "end": 1634})
    hypothesis = research.add_hypothesis(question["research_question_id"], "！！！，，；、")
    emitted = research.evaluate(hypothesis["hypothesis_id"])["source_gap_ids"]
    assert emitted, "an unsupported hypothesis must still open gaps"
    with pytest.raises((ExpansionError, PrivacyViolationError)):
        run_gap_search(acq_service, emitted[0])
    assert not queries_for(fresh_session, emitted[0]), (
        "a gap with no usable subject must not create tasks")
