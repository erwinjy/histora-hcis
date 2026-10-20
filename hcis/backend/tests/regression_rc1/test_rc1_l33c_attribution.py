"""RC1-L33-c: the Source Vault root must be attributable to exactly one Library.

``VAULT_ROOT_UNATTRIBUTED`` is emitted by
:meth:`hcis.acquisition.service.import_to_vault_handoff` (the ``_library_owning`` guard)
and no test in the delivered suite named it.  This file reaches it through the product's
own entry points -- ``POST /api/libraries/register``, ``POST /api/libraries/{id}/root``,
``POST /api/acquisition/jobs/{id}/target``, the download and ``POST /api/acquisition/import``
-- with no monkeypatching of the guard and no hand-written rows.

What was measured first, against the delivered source, and why the state below is the
reachable one:

* **two ``register`` calls over one root do not mint two libraries.**  ``register`` starts
  with ``discover(path)``, which reads ``.histora-library.json`` and resolves it to the row
  the marker names: the second call over an already-claimed root answers with the *first*
  library (measured: ``status 200``, same ``library_id``, registry still six rows), and the
  same root with a different ``library_type`` is refused by name with
  ``LIBRARY_TYPE_CONFLICT`` naming that same first library.  Duplicate roots are therefore
  unreachable through ``register`` alone.
* **``POST /api/libraries/{id}/root`` is what makes them reachable.**  ``update_root`` only
  requires *a* marker at the destination; it never asks whose.  Registering a second Library
  elsewhere and then re-pointing it at the recorded Library's root leaves two rows whose
  ``root_path`` is the same directory -- the exact state the guard's own docstring calls
  ambiguous ("more than one means a nested mount made the choice ambiguous").
* **a nested descendant never enters ``holders``** (measured): ``_library_owning`` collects
  ancestors-or-self of the resolved root, and ``subdir=""`` resolves the recorded Library's
  own root, so a library registered *inside* that root is not a holder and a handoff with a
  nested child present commits.  Only the equal-root case can make ``most_specific`` disagree
  with the record, and then ``max(..., key=len(root_path))`` ties, so the answer is decided
  by ``libraries`` iteration order (``priority desc, name asc``).

That ordering dependence is the second assertion below, and it is asserted, not excused:
``resolve_staging_destination`` in the same file already refuses its own ambiguous target on
the rule "exactly one holder" (``STAGING_UNATTRIBUTED``), so "a second Library claims this
root" is a refusal the product itself already recognises one hop earlier.  A commit that
only happens because the recorded row happened to sort first is not a contract.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import func, select

from hcis.api.deps import get_session
from hcis.api.routes import libraries as library_routes
from hcis.core.enums_ext import AcquisitionState
from hcis.domain.models import Source, SourceVersion
from hcis.domain.models_ext import (AcquisitionEvent, AcquisitionJob, ContentBlob,
                                    ContentBlobLocation)
from rc1_harness import (acq_service, api_client, gap_with_subject,  # noqa: F401
                         stub_connectors)
from test_rc1_l32_staging_routing import (l32_libraries, queued_job,  # noqa: F401
                                          _execute, _record)
from test_rc1_l33_vault_handoff import (_import, _payload_files, _refusal,  # noqa: F401
                                        _vault_files, staged_job)
from test_rc1_l33a1_cleanup import _run_roots, absolute_locations  # noqa: F401

REFUSAL = "VAULT_ROOT_UNATTRIBUTED"


@pytest.fixture
def library_api(session):
    """The product's registry surface, driven over HTTP on the same session as the job."""
    app = FastAPI()
    app.include_router(library_routes.router)
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as client:
        yield client
    session.rollback()


def _second_library_on(library_api, tmp_path, recorded_root, *, name, priority):
    """Put a second Library identity on ``recorded_root`` through the registry's own routes.

    Returns ``(library_id, its_original_root)``.  The two-step shape is not a shortcut:
    ``register`` refuses to mint a second identity over a marked root, so the duplicate is
    created by the product's own root-move operation, which is also how an operator would.
    """
    elsewhere = Path(tmp_path) / f"rc1_l33c_{name}"
    registered = library_api.post("/api/libraries/register",
                                  json={"root": str(elsewhere), "name": name,
                                        "library_type": "SOURCE", "priority": priority})
    assert registered.status_code == 200, (
        f"L33C_TWIN_REGISTER_FAILED: {registered.status_code} {registered.text[:200]}")
    twin_id = registered.json()["library"]["library_id"]
    moved = library_api.post(f"/api/libraries/{twin_id}/root",
                            json={"new_root": str(recorded_root)})
    assert moved.status_code == 200, (
        f"L33C_TWIN_ROOT_MOVE_FAILED: {moved.status_code} {moved.text[:200]}")
    moved_root = moved.json()["library"]["root_path"]
    assert str(Path(moved_root).resolve()) == str(Path(recorded_root).resolve()), (
        f"L33C_TWIN_NOT_ON_THE_RECORDED_ROOT: {moved_root} != {recorded_root}")
    return twin_id, elsewhere


def _commitments(session) -> dict:
    """How many vault commitments exist -- measured, never remembered from a constant."""
    def _count(model) -> int:
        return int(session.scalar(select(func.count()).select_from(model)) or 0)

    return {"blobs": _count(ContentBlob), "locations": _count(ContentBlobLocation),
            "sources": _count(Source), "versions": _count(SourceVersion)}


def _refusal_carries_no_location(answered, detail, events, roots, label):
    """RC1-L33-1: the answer names identities and effects, never a mount point."""
    leaks = absolute_locations(answered.text, roots)
    assert leaks == [], (
        f"L33C_REFUSAL_PUBLISHES_AN_ABSOLUTE_PATH[{label}]: {leaks}")
    assert "Traceback" not in answered.text, f"L33C_REFUSAL_TRACEBACK[{label}]"
    for key, value in sorted((detail or {}).items()):
        text = json.dumps(value, ensure_ascii=True)
        assert not any(token in text for token in roots), (
            f"L33C_REFUSAL_FIELD_IS_A_LOCATION[{label}]: {key}={text[:120]}")
    for event in events:
        published = json.dumps(event.detail_json or {}, ensure_ascii=True)
        assert not any(token in published for token in roots), (
            f"L33C_LEDGER_REFUSAL_IS_A_LOCATION[{label}]: {published[:160]}")


def _unattributed_state(api_client, session, library_api, staged_job, l32_libraries,
                       tmp_path, *, name, priority):
    """Record a destination, stage real bytes, then make a second Library claim that root."""
    recorded = l32_libraries["SOURCE_A"]
    root = Path(str(recorded.root_path))
    _record(api_client, staged_job, recorded.library_id)
    twin_id, elsewhere = _second_library_on(library_api, tmp_path, root,
                                            name=name, priority=priority)
    rows = session.query(AcquisitionJob).filter(
        AcquisitionJob.target_library_id == recorded.library_id).count()
    assert rows >= 1, "L33C_FIXTURE_INVALID: no job records the duplicated destination"
    return recorded, root, twin_id, elsewhere


def test_rc1_l33c_a_duplicate_root_claim_refuses_the_vault_handoff_as_unattributed(
        api_client, session, library_api, staged_job, l32_libraries, acq_service, tmp_path):
    """A handoff whose recorded root is claimed by two Libraries refuses by name.

    The duplicate is ordered so that the *other* Library sorts first in the registry, which
    is the case the guard does catch.  The refusal must be complete in the sense that matters:
    nothing is committed anywhere, and the recorded destination is left exactly as it was.
    """
    recorded, root, twin_id, elsewhere = _unattributed_state(
        api_client, session, library_api, staged_job, l32_libraries, tmp_path,
        name="RC1_L33C_TWIN_SORTS_FIRST", priority=5)
    files_before = _payload_files(root)
    committed_before = _commitments(session)
    roots = _run_roots(l32_libraries, acq_service, tmp_path)

    answered = _import(api_client, staged_job)
    detail = _refusal(answered, "duplicate-root", REFUSAL)

    assert detail["effect"] == "NOTHING_WRITTEN", f"L33C_UNATTRIBUTED_EFFECT_MISSING: {detail}"
    assert detail["target_library_id"] == recorded.library_id, (
        f"L33C_UNATTRIBUTED_TARGET_FIELD: {detail}")
    assert sorted(detail["libraries_owning_the_root"]) == sorted([recorded.library_id,
                                                                  twin_id]), (
        f"L33C_UNATTRIBUTED_CLAIMANTS_NOT_PUBLISHED: {detail}")
    assert "root_path" not in json.dumps(detail) and str(root) not in answered.text, (
        "L33C_UNATTRIBUTED_ECHOES_A_PATH")

    assert _payload_files(root) == files_before, (
        f"L33C_UNATTRIBUTED_WROTE_UNDER_THE_RECORDED_ROOT: "
        f"{sorted(set(_payload_files(root)) - set(files_before))}")
    assert _vault_files(root) == [], f"L33C_UNATTRIBUTED_FILLED_THE_VAULT: {_vault_files(root)}"
    assert _vault_files(elsewhere) == [], (
        f"L33C_UNATTRIBUTED_FILLED_THE_CLAIMANT_VAULT: {_vault_files(elsewhere)}")
    assert _commitments(session) == committed_before, (
        f"L33C_UNATTRIBUTED_COMMITTED_ROWS: {_commitments(session)} != {committed_before}")
    assert absolute_locations(_payload_files(root), []) == [], "L33C_PATHS_ARE_PAYLOAD_NAMES"

    row = session.get(AcquisitionJob, staged_job)
    assert row.target_library_id == recorded.library_id, (
        "L33C_UNATTRIBUTED_CLEARED_THE_DESTINATION")
    assert row.imported_source_version_id is None, (
        f"L33C_UNATTRIBUTED_POINTED_THE_JOB: {row.imported_source_version_id}")
    assert row.state != AcquisitionState.READY.value, f"L33C_UNATTRIBUTED_MARKED_READY: {row.state}"

    events = session.scalars(select(AcquisitionEvent).where(
        AcquisitionEvent.job_id == staged_job,
        AcquisitionEvent.event_type == "VAULT_HANDOFF_REFUSED")).all()
    assert any((event.detail_json or {}).get("code") == REFUSAL for event in events), (
        f"L33C_UNATTRIBUTED_NOT_IN_THE_LEDGER: {[e.detail_json for e in events]}")
    _refusal_carries_no_location(answered, detail, events, roots, "duplicate-root")

    # positive control, so the refusal above cannot be "the handoff never works": take the
    # duplicate claim away with the same registry operation and the same job commits.
    moved_back = library_api.post(f"/api/libraries/{twin_id}/root",
                                  json={"new_root": str(elsewhere)})
    assert moved_back.status_code == 200, (
        f"L33C_CONTROL_ROOT_MOVE_FAILED: {moved_back.status_code} {moved_back.text[:200]}")
    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, (
        f"L33C_CONTROL_HANDOFF_REFUSED_WITHOUT_THE_DUPLICATE: {accepted.status_code} "
        f"{accepted.text[:300]}")
    assert accepted.json()["destination"]["library_id"] == recorded.library_id, (
        f"L33C_CONTROL_DESTINATION_NOT_THE_RECORD: {accepted.json().get('destination')}")
    assert _vault_files(root), "L33C_CONTROL_WROTE_NO_VAULT_BYTES"


def test_rc1_l33c_b_duplicate_root_refusal_must_not_depend_on_registry_order(
        api_client, session, library_api, staged_job, l32_libraries, acq_service, tmp_path):
    """The same ambiguity with the recorded row sorting first must still be refused.

    ``max(holders, key=len(root_path))`` ties when two Libraries claim one root, so which one
    is "most specific" is decided by ``priority desc, name asc`` -- the registry's iteration
    order, not the contract.  This case differs from the one above only in ``priority``.  The
    safety property is that a root two Libraries both claim is not attributable to either, so
    the handoff must refuse here too and write nothing; if it commits, the destination choice
    was made by a sort order and this test reports it.
    """
    recorded, root, twin_id, elsewhere = _unattributed_state(
        api_client, session, library_api, staged_job, l32_libraries, tmp_path,
        name="RC1_L33C_TWIN_SORTS_LAST", priority=-1)
    files_before = _payload_files(root)
    committed_before = _commitments(session)
    roots = _run_roots(l32_libraries, acq_service, tmp_path)

    answered = _import(api_client, staged_job)
    body = answered.json() if answered.status_code < 500 else {}
    detail = body.get("detail") or {}
    claims = session.query(AcquisitionJob).filter(
        AcquisitionJob.target_library_id == recorded.library_id).count()
    observed = (f"status={answered.status_code} code={detail.get('code')} "
                f"destination={(body.get('destination') or {}).get('library_id')} "
                f"vault_files={_vault_files(root)} committed={_commitments(session)} "
                f"job_state={session.get(AcquisitionJob, staged_job).state} "
                f"claimants={claims}")
    assert answered.status_code == 409 and detail.get("code") == REFUSAL, (
        f"L33C_DUPLICATE_ROOT_AMBIGUOUS_ATTRIBUTION: two Libraries own this root and the "
        f"recorded one sorted first, so the guard accepted it -- {observed}")

    assert detail.get("effect") == "NOTHING_WRITTEN", (
        f"L33C_ORDERED_DUPLICATE_EFFECT_MISSING: {detail}")
    assert sorted(detail.get("libraries_owning_the_root") or []) == sorted(
        [recorded.library_id, twin_id]), (
        f"L33C_ORDERED_DUPLICATE_CLAIMANTS: {detail}")
    assert _payload_files(root) == files_before, (
        f"L33C_ORDERED_DUPLICATE_WROTE_BYTES: "
        f"{sorted(set(_payload_files(root)) - set(files_before))}")
    assert _vault_files(elsewhere) == [], (
        f"L33C_ORDERED_DUPLICATE_FILLED_A_VAULT: {_vault_files(elsewhere)}")
    assert _commitments(session) == committed_before, (
        f"L33C_ORDERED_DUPLICATE_COMMITTED_ROWS: {_commitments(session)} != {committed_before}")
    assert session.get(AcquisitionJob, staged_job).state != AcquisitionState.READY.value, (
        "L33C_ORDERED_DUPLICATE_MARKED_READY")
    _refusal_carries_no_location(
        answered, detail, session.scalars(select(AcquisitionEvent).where(
            AcquisitionEvent.job_id == staged_job,
            AcquisitionEvent.event_type == "VAULT_HANDOFF_REFUSED")).all(),
        roots, "ordered-duplicate")
