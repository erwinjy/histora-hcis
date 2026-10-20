"""PHASE L3.3-b -- idempotency and crash recovery of the final handoff.

Filesystem and SQLite are **not** one atomic transaction, and this file does not pretend
otherwise (Owner §10).  What it proves instead is *convergence*: that a handoff interrupted at
any of five named points, and re-run by a process that knows nothing about the first one,
arrives at exactly the state a single uninterrupted run would have produced -- same job, same
recorded destination, same digest, one ContentBlob, one authoritative PhysicalLocation in the
target Library, no staging location, no second Source/SourceVersion, immutable original
intact, and a Reader that serves the vault's bytes.

The boundaries are reached by running the product (:mod:`hcis.core.crash_boundaries` sits
inside :meth:`hcis.acquisition.service.import_to_vault_handoff` and
:meth:`hcis.services.source_vault.SourceVaultService.ingest`), never by editing rows
afterwards (§2).  Everything read after a crash is read through a **second session**, because
the crashed one still holds its own uncommitted writes: asking it would report a durability
that a restart would not have.

====  ====================================================  ==============================
name  durable after the crash                               what recovery must establish
====  ====================================================  ==============================
B1    nothing in the destination                            the whole copy
B2    the final bytes only                                  version, blob, location, READY
B3    final bytes + Source + SourceVersion                  blob, location, pointer, READY
B4    + ContentBlob + PhysicalLocation + the job pointer     READY
B5    everything, including READY                            only the answer
====  ====================================================  ==============================

B3 is named as the Owner named it and then measured honestly: the blob and the location are
flushed and committed as one unit inside the vault, so a crash *between* them loses both and
the residue is the SourceVersion from B2.  The state "a ContentBlob row durable with no
PhysicalLocation" is real and is reached in matrix B by the product's own
``register_blob`` -- which is also how a deployment acquires it (a copy registered from
another Library, bytes since lost).
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
from pathlib import Path

import pytest
from sqlalchemy import func, select

from hcis.acquisition.service import AcquisitionService, HandoffIntegrityError
from hcis.core import crash_boundaries
from hcis.core.enums_ext import AcquisitionState
from hcis.domain.models import AuditEvent, Source, SourceVersion
from hcis.domain.models_ext import (AcquisitionEvent, AcquisitionJob, ContentBlob,
                                   ContentBlobLocation)
from hcis.storage.libraries import LibraryRegistry
from hcis.storage.vault_registry import VaultRegistry
from rc1_harness import (MEDIA_BYTES, MEDIA_SHA, acq_service, api_client,  # noqa: F401
                         fresh_session, gap_with_subject, stub_connectors)
from test_rc1_l32_staging_routing import (l32_libraries, queued_job,  # noqa: F401
                                          _execute, _record)
from test_rc1_l33_vault_handoff import (MARKER, VAULT_MARKER,  # noqa: F401
                                        _canonical_copies_on_disk, _import, _payload_files,
                                        _refusal, _vault_files, reader_client_factory,
                                        staged_job)
from test_rc1_l33a1_cleanup import _run_roots, absolute_locations  # noqa: F401

#: the envelopes that mean "this handoff committed".  A retry must never grow a second of
#: each; they are counted by name, because a total would also move for reasons that have
#: nothing to do with the commit.
SEMANTIC_EVENTS = ("VAULT_COMMIT_READY", "VAULT_IMPORTED")
SEMANTIC_AUDITS = ("ACQUISITION_VAULT_IMPORT",)

#: what each boundary claims to leave behind, restated here so that a seam which moved -- or
#: a product that started committing earlier -- turns this file red instead of quietly
#: narrowing what recovery is being asked to do.
EXPECTED_RESIDUE = {
    "B1": {"final_bytes": False, "vault_marker": False, "digest_directory": False,
           "source_rows": 0, "version_rows": 0, "blob_rows": 0, "location_rows": 0,
           "ready": False},
    "B2": {"final_bytes": True, "vault_marker": True, "digest_directory": True,
           "source_rows": 0, "version_rows": 0, "blob_rows": 0, "location_rows": 0,
           "ready": False},
    "B3": {"final_bytes": True, "vault_marker": True, "digest_directory": True,
           "source_rows": 1, "version_rows": 1, "blob_rows": 0, "location_rows": 0,
           "ready": False},
    "B4": {"final_bytes": True, "vault_marker": True, "digest_directory": True,
           "source_rows": 1, "version_rows": 1, "blob_rows": 1, "location_rows": 1,
           "ready": False},
    "B4b": {"final_bytes": True, "vault_marker": True, "digest_directory": True,
            "source_rows": 1, "version_rows": 1, "blob_rows": 1, "location_rows": 1,
            "ready": True},
    "B5": {"final_bytes": True, "vault_marker": True, "digest_directory": True,
           "source_rows": 1, "version_rows": 1, "blob_rows": 1, "location_rows": 1,
           "ready": True},
}
#: which envelopes a boundary leaves *unwritten*, so a convergence test can tell "the retry
#: completed the record" from "the retry duplicated it"
ENVELOPES_MISSING_AT = {"B1": 0, "B2": 0, "B3": 0, "B4": 0, "B4b": 3, "B5": 0}


@pytest.fixture(autouse=True)
def _no_boundary_is_armed():
    """One boundary left armed would crash the *next* test, not this one.

    The environment form is refused outright: it calls ``os._exit`` inside whatever process
    inherited it, so a leaked value would kill the runner mid-suite and every tally after it
    would describe a crash that was never part of any contract.
    """
    assert crash_boundaries.ENV not in os.environ, (
        f"L33B_ENV_LEAK: {crash_boundaries.ENV}={os.environ.get(crash_boundaries.ENV)!r} is "
        "inherited by this test process, where it would kill the runner instead of raising")
    crash_boundaries.disarm()
    crash_boundaries.drain_hits()
    yield
    crash_boundaries.disarm()


@pytest.fixture
def restart(fresh_session, acq_service):
    """The service a *restarted* process would build: a second session, the same database."""
    def _open():
        reopened = fresh_session()
        return reopened, AcquisitionService(reopened, connectors=acq_service.connectors,
                                            staging_root=acq_service.staging_root,
                                            privacy_class=acq_service.privacy_class)
    return _open


def _abandon(session) -> None:
    """The in-process form of a process dying: an uncommitted transaction is discarded."""
    session.rollback()
    session.close()


def _crash_and_restart(acq_service, session, job_id: str, boundary: str) -> None:
    """Crash at *boundary* and discard the crashed session, as a dying process would.

    The restarted pair is the caller's to open, so exactly one second session exists per
    test and the residue is always read from a session that never wrote it.
    """
    crash_boundaries.arm(boundary)
    fired = None
    try:
        acq_service.import_to_vault_handoff(job_id)
    except crash_boundaries.CrashInjected as crash:
        fired = crash
    finally:
        crash_boundaries.disarm()
    reached = [name for name, _ in crash_boundaries.hits()]
    assert fired is not None, (
        f"L33B_BOUNDARY_DID_NOT_FIRE[{boundary}]: the handoff ran to completion")
    assert fired.boundary == boundary, (
        f"L33B_WRONG_BOUNDARY[{boundary}]: the seam fired {fired.boundary}")
    assert reached and reached[-1] == boundary, (
        f"L33B_INJECTION_NOT_REACHED[{boundary}]: the seam reached {reached}")
    _abandon(acq_service.session)


def _registered_libraries(libraries: dict) -> dict:
    """The library objects only: ``l32_libraries`` also carries the registry itself.

    :func:`_canonical_copies_on_disk` walks every value expecting ``root_path``, so handing it
    the fixture's dict verbatim reads the registry as if it were a Library -- which is a
    measurement that dies, not a measurement that lies, but it is still this file's bug.
    """
    return {key: value for key, value in libraries.items()
            if key != "registry" and hasattr(value, "root_path")}


def _library_roots(libraries: dict) -> dict:
    return {key: Path(str(value.root_path)) for key, value in libraries.items()
            if key != "registry" and hasattr(value, "root_path")}


def _counts(session, digest: str) -> dict:
    """Every identity the handoff owns, counted from the database in front of us."""
    blob = session.scalar(select(ContentBlob).where(ContentBlob.sha256 == digest))
    rows_for_digest = session.scalar(select(func.count(ContentBlob.blob_id))
                                     .where(ContentBlob.sha256 == digest)) or 0
    locations = [] if blob is None else sorted(
        (loc.library_id, loc.relative_path)
        for loc in session.scalars(select(ContentBlobLocation)
                                   .where(ContentBlobLocation.blob_id == blob.blob_id)).all())
    jobs = session.scalars(select(AcquisitionJob)).all()
    return {
        "sources": session.scalar(select(func.count(Source.id))),
        "versions": session.scalar(select(func.count(SourceVersion.id))),
        "blobs_total": session.scalar(select(func.count(ContentBlob.blob_id))),
        # counted, not "did scalar() find one": a duplicate row for the same digest must
        # make this say 2, which is the invariant §3 asks for
        "blob_for_digest": rows_for_digest,
        "locations_for_digest": locations,
        "acquisition_jobs": len(jobs),
        "ready_jobs": sum(1 for row in jobs if row.state == AcquisitionState.READY.value),
    }


def _residue(session, libraries: dict, job_id: str, digest: str) -> dict:
    """What the crash really left, read from disk and from a session that never wrote it."""
    roots = _library_roots(libraries)
    copies = _canonical_copies_on_disk(_registered_libraries(libraries), digest)
    counted = _counts(session, digest)
    row = session.get(AcquisitionJob, job_id)
    measured = {
        "final_bytes": bool(copies),
        "vault_marker": any((root / VAULT_MARKER).is_file() for root in roots.values()),
        "digest_directory": any((root / digest[:2] / digest).is_dir()
                                for root in roots.values()),
        "source_rows": counted["sources"],
        "version_rows": counted["versions"],
        "blob_rows": counted["blobs_total"],
        "location_rows": len(counted["locations_for_digest"]),
        "ready": row.state == AcquisitionState.READY.value,
    }
    measured["copies"] = copies
    measured["state"] = row.state
    measured["target_library_id"] = row.target_library_id
    measured["pointer"] = row.imported_source_version_id
    measured["locations"] = counted["locations_for_digest"]
    return measured


def _ledger(session, job_id: str) -> list[tuple[str, dict]]:
    rows = session.scalars(select(AcquisitionEvent)
                           .where(AcquisitionEvent.job_id == job_id)
                           .order_by(AcquisitionEvent.created_at,
                                     AcquisitionEvent.id)).all()
    return [(row.event_type, dict(row.detail_json or {})) for row in rows]


def _semantic_totals(session) -> dict:
    out = {event: session.scalar(select(func.count(AcquisitionEvent.id))
                                 .where(AcquisitionEvent.event_type == event))
           for event in SEMANTIC_EVENTS}
    out.update({audit: session.scalar(select(func.count(AuditEvent.id))
                                      .where(AuditEvent.event_type == audit))
                for audit in SEMANTIC_AUDITS})
    return out


def _sha256_of(path: Path) -> str:
    return _sha256_of_bytes(path.read_bytes())


def _sha256_of_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _staged_path(session, job_id: str) -> Path:
    return Path(str(session.get(AcquisitionJob, job_id).download_path))


def _canonical_file(libraries: dict, digest: str, name: str) -> Path:
    """The one path the vault files a digest at, inside the target Library's *current* root."""
    return Path(str(libraries["SOURCE_A"].root_path)) / digest[:2] / digest / name


# ================================================================ §1 repeated handoff
def test_the_same_job_handed_off_twice_returns_the_same_identities_and_commits_once(
        api_client, session, staged_job, l32_libraries):
    """Owner §1: the second call reuses the first one's committed identities, exactly.

    Ids are compared one by one -- "the counts stayed the same" would also be true of a retry
    that deleted one identity and created two.  The control that keeps this from being
    satisfied by a handoff that refuses to import anything twice is the companion test in
    ``test_rc1_l33_vault_handoff.py``
    (``test_the_same_bytes_imported_twice_into_one_library_stay_one_physical_copy``), where a
    *second job* over the same bytes does grow a second Source; and the third call below,
    which has to stay at exactly one of each.
    """
    first = _import(api_client, staged_job)
    assert first.status_code == 200, first.text
    one = first.json()
    assert one["idempotent_replay"] is False, one
    before = _counts(session, MEDIA_SHA)
    semantics_before = _semantic_totals(session)
    staged = _staged_path(session, staged_job)
    final = _canonical_file(libraries=l32_libraries, digest=MEDIA_SHA, name=staged.name)
    stamped_at = final.stat().st_mtime_ns

    second = _import(api_client, staged_job)
    assert second.status_code == 200, second.text
    two = second.json()
    assert two["idempotent_replay"] is True, two
    assert two["source_version_id"] == one["source_version_id"], (one, two)
    assert two["source_id"] == one["source_id"], (one, two)
    assert two["blob"]["blob_id"] == one["blob"]["blob_id"], (one, two)
    assert sorted(loc["location_id"] for loc in two["blob"]["locations"]) == \
        sorted(loc["location_id"] for loc in one["blob"]["locations"]), (one, two)
    assert two["sha256"] == one["sha256"] == MEDIA_SHA
    assert two["destination"]["library_id"] \
        == one["destination"]["library_id"] == l32_libraries["SOURCE_A"].library_id, (
            one["destination"], two["destination"])

    after = _counts(session, MEDIA_SHA)
    assert after == before, f"the replay grew identities: {before} -> {after}"
    semantics_after = _semantic_totals(session)
    assert semantics_after == semantics_before, (
        f"L33B_SECOND_SEMANTIC_COMMIT: {semantics_before} -> {semantics_after}")
    assert final.stat().st_mtime_ns == stamped_at, "the replay rewrote the original"
    assert _vault_files(Path(str(l32_libraries["SOURCE_A"].root_path))) == [
        f"{MEDIA_SHA[:2]}/{MEDIA_SHA}/{staged.name}"]

    replayed = [detail for event, detail in _ledger(session, staged_job)
                if event == "VAULT_HANDOFF_REPLAY"]
    assert len(replayed) == 1, replayed
    assert replayed[0]["second_semantic_commit"] is False, replayed[0]
    assert replayed[0]["duplicate_identities_created"] is False, replayed[0]
    assert replayed[0]["state_transition"] == "NONE (READY is terminal)", replayed[0]

    third = _import(api_client, staged_job)
    assert third.status_code == 200, third.text
    assert third.json()["idempotent_replay"] is True
    assert _counts(session, MEDIA_SHA) == after, "a third call grew identities"


def test_a_replay_reearnes_ready_instead_of_echoing_it(api_client, session, acq_service,
                                                      staged_job, l32_libraries):
    """§1's other half: a READY job whose evidence has gone is refused, not parroted back.

    Without this, "return the committed identities" would degrade into "repeat whatever the
    row last said", which is the failure the whole READY gate exists to prevent.
    """
    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, accepted.text
    final = _canonical_file(libraries=l32_libraries, digest=MEDIA_SHA,
                            name=_staged_path(session, staged_job).name)
    final.unlink()

    answered = _import(api_client, staged_job)
    assert answered.status_code == 409, (
        f"L33B_REPLAY_ANSWERED_200[{answered.status_code}]: {answered.text[:300]}")
    detail = _refusal(answered, "replay-with-missing-bytes", "VAULT_COMMIT_NOT_READY")
    # measured, not remembered: with the only readable copy of this digest gone, the registry
    # cannot resolve bytes at all, so the gate stops at its first clause instead of reaching
    # the target-Library ones.  Both spellings of "the bytes are not there" are covered here
    # and in ``test_rc1_l33a1_cleanup``'s gate test, which reaches FINAL_BYTES_ABSENT because
    # a second Library still holds a readable copy.
    assert detail["reasons"] == ["BYTES_UNRESOLVED:CONTENT_OFFLINE"], detail
    assert detail.get("replay_of_a_ready_job") is True, detail
    assert session.get(AcquisitionJob, staged_job).state == AcquisitionState.READY.value, (
        "the record was rewritten rather than reported -- recovery re-establishes, it does "
        "not edit history")

    final.parent.mkdir(parents=True, exist_ok=True)
    final.write_bytes(MEDIA_BYTES)
    restored = _import(api_client, staged_job)
    assert restored.status_code == 200, restored.text
    assert restored.json()["idempotent_replay"] is True, restored.json()


def test_a_ready_job_that_lost_its_staged_artifact_refuses_and_keeps_serving_the_original(
        api_client, session, staged_job, l32_libraries, reader_client_factory):
    """§1's edge, pinned rather than stumbled over (recorded as RC1-L33-13).

    Measured behaviour, not the ideal: the handoff is an operation on the staged artifact, so
    with that artifact purged it answers the named ``STAGED_FILE_MISSING`` even though the job
    is READY and the vault copy is untouched -- while the Reader keeps serving the committed
    bytes from the Library.  Retention is ``KEEP`` (§13), so nothing does this by itself.  If
    the product later learns to replay from committed state alone, this test changes with it;
    that is exactly why the current answer is written down instead of being left implicit.
    """
    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, accepted.text
    version_id = accepted.json()["source_version_id"]
    a = l32_libraries["SOURCE_A"]
    staged = _staged_path(session, staged_job)
    vault_before = _vault_files(Path(str(a.root_path)))
    counts_before = _counts(session, MEDIA_SHA)

    staged.unlink()
    answered = _import(api_client, staged_job)
    detail = _refusal(answered, "ready-job-without-staging", "STAGED_FILE_MISSING")
    assert detail["acquisition_job_id"] == staged_job, detail
    assert detail["download_path_shape"] == "ABSOLUTE_WITH_DRIVE", detail
    assert detail["download_path_length"] > 0, detail
    assert session.get(AcquisitionJob, staged_job).state == AcquisitionState.READY.value
    assert _counts(session, MEDIA_SHA) == counts_before, (
        "the refusal wrote identities")
    assert _vault_files(Path(str(a.root_path))) == vault_before, (
        "L33B_REFUSAL_TOUCHED_THE_VAULT: the original changed while being refused")

    served = reader_client_factory().get(f"/api/sources/versions/{version_id}/content")
    assert served.status_code == 200, served.text
    assert served.content == MEDIA_BYTES, (
        "the committed answer depended on a staged artifact that is gone")
    # and the handoff works again the moment its own input is back -- the refusal was about
    # the missing staged bytes, not about a record that had been damaged
    staged.parent.mkdir(parents=True, exist_ok=True)
    staged.write_bytes(MEDIA_BYTES)
    again = _import(api_client, staged_job)
    assert again.status_code == 200, again.text
    assert again.json()["idempotent_replay"] is True, again.json()
    assert _counts(session, MEDIA_SHA) == counts_before, again.json()


# ================================================================ §2-§8 the five boundaries
@pytest.mark.parametrize("boundary", ["B1", "B2", "B3", "B4", "B4b", "B5"])
def test_every_boundary_converges_to_the_state_one_uninterrupted_run_would_have_produced(
        api_client, session, acq_service, staged_job, l32_libraries, restart, boundary,
        reader_client_factory):
    """§3 + §19: every crash point recovers to the same measured invariant set.

    Each invariant is first checked against the *recorded* expectation for that boundary, so
    a seam that drifted turns this red instead of silently narrowing what recovery is asked
    to repair.
    """
    a = l32_libraries["SOURCE_A"]
    staged = _staged_path(session, staged_job)
    name = staged.name
    final = _canonical_file(libraries=l32_libraries, digest=MEDIA_SHA, name=name)
    other_roots = {key: _payload_files(root) for key, root in
                   _library_roots(libraries=l32_libraries).items() if key != "SOURCE_A"}

    _crash_and_restart(acq_service, session, staged_job, boundary)
    reopened, resumed = restart()
    try:
        residue = _residue(reopened, l32_libraries, staged_job, MEDIA_SHA)
        measured = {key: residue[key] for key in EXPECTED_RESIDUE[boundary]}
        assert measured == EXPECTED_RESIDUE[boundary], (
            f"L33B_RESIDUE_UNEXPECTED[{boundary}]: {EXPECTED_RESIDUE[boundary]} -> {measured}")
        assert residue["target_library_id"] == a.library_id, (
            f"L33B_TARGET_LOST[{boundary}]: {residue['target_library_id']}")
        assert "SOURCE_B" not in residue["copies"], (
            f"L33B_SILENT_ALTERNATE[{boundary}]: {residue['copies']}")

        answer = resumed.import_to_vault_handoff(staged_job)
        assert answer["status"] == "IMPORTED", answer
        assert answer["acquisition_state"] == AcquisitionState.READY.value, answer
        assert answer["destination"]["library_id"] == a.library_id, (
            f"L33B_DESTINATION_MOVED[{boundary}]: {answer['destination']}")
        assert answer["sha256"] == MEDIA_SHA
        assert answer["readiness"]["ready"] is True, answer["readiness"]
        evidence = answer["readiness"]["evidence"]
        assert evidence["staged_path_used_as_authority"] is False, evidence
        assert evidence["canonical_location_count"] == 1, evidence
        assert evidence["non_canonical_target_locations"] == [], evidence

        counts = _counts(reopened, MEDIA_SHA)
        assert counts["blob_for_digest"] == 1 and counts["blobs_total"] == 1, counts
        assert len(counts["locations_for_digest"]) == 1, (
            f"L33B_LOCATION_COUNT[{boundary}]: {counts['locations_for_digest']}")
        assert counts["locations_for_digest"] == [
            (a.library_id, f"{MEDIA_SHA[:2]}/{MEDIA_SHA}/{name}")], (
                f"L33B_LOCATION_IDENTITY[{boundary}]: {counts['locations_for_digest']}")
        assert counts["versions"] == 1 and counts["sources"] == 1, (
            f"L33B_DUPLICATE_IDENTITY[{boundary}]: {counts}")
        assert counts["blobs_total"] == 1, f"L33B_BLOB_COUNT[{boundary}]: {counts}"
        assert counts["acquisition_jobs"] == 1, counts
        assert counts["ready_jobs"] == 1, counts

        job = reopened.get(AcquisitionJob, staged_job)
        assert job.state == AcquisitionState.READY.value, job.state
        assert job.target_library_id == a.library_id
        assert job.imported_source_version_id == answer["source_version_id"]
        assert Path(str(job.download_path)) == staged, (
            "L33B_RETRY_REFETCHED: the recorded artifact was replaced, not reused")

        semantics = _semantic_totals(reopened)
        assert {key: semantics[key] for key in SEMANTIC_EVENTS} == \
            {key: 1 for key in SEMANTIC_EVENTS}, semantics
        assert semantics[SEMANTIC_AUDITS[0]] == 1, semantics

        staged_relative = str(staged.relative_to(Path(str(a.root_path)))).replace("\\", "/")
        assert staged_relative not in [rel for _, rel in counts["locations_for_digest"]], (
            f"L33B_STAGING_LOCATION[{boundary}]: {counts['locations_for_digest']}")

        assert final.is_file() and _sha256_of(final) == MEDIA_SHA
        assert _vault_files(Path(str(a.root_path))) == [f"{MEDIA_SHA[:2]}/{MEDIA_SHA}/{name}"]
        assert not list(Path(str(a.root_path)).rglob("*.staging")), (
            f"L33B_HALF_WRITTEN[{boundary}]")
        for key, root in _library_roots(libraries=l32_libraries).items():
            if key == "SOURCE_A":
                continue
            assert _payload_files(root) == other_roots[key], (
                f"L33B_OTHER_LIBRARY_MUTATED[{boundary}]: {key}")

        version = reopened.get(SourceVersion, answer["source_version_id"])
        path, read_evidence = VaultRegistry(reopened).bytes_path(version)
        assert read_evidence["resolved_via"] == "BLOB_LOCATION", read_evidence
        assert _sha256_of(Path(str(path))) == MEDIA_SHA
        served = reader_client_factory(reopened).get(
            f"/api/sources/versions/{version.id}/content")
        assert served.status_code == 200, served.text
        assert served.content == MEDIA_BYTES, (
            "the Reader served something other than the vault's final bytes")
    finally:
        reopened.close()


def test_b1_leaves_the_destination_exactly_as_it_was_and_reuses_the_staged_bytes(
        api_client, session, acq_service, staged_job, l32_libraries, restart):
    """§4: nothing in the recorded Library changed, and the retry did not go back to the network.

    "Verified staging artifact may remain, retry may reuse verified staging bytes" -- both
    halves measured.  The claim is deliberately *not* network resume: the download was never
    interrupted here, and RC1-L32-5 (resumable download) stays open.
    """
    a = l32_libraries["SOURCE_A"]
    root = Path(str(a.root_path))
    staged = _staged_path(session, staged_job)
    files_before = _payload_files(root)
    directories_before = sorted(str(p.relative_to(root)).replace("\\", "/")
                                for p in root.rglob("*") if p.is_dir())
    events_before = [event for event, _ in _ledger(session, staged_job)]
    counts_before = _counts(session, MEDIA_SHA)

    _crash_and_restart(acq_service, session, staged_job, "B1")
    reopened, resumed = restart()
    try:
        assert _payload_files(root) == files_before, (
            "L33B_B1_WROTE_THE_DESTINATION: "
            f"{set(_payload_files(root)) - set(files_before)}")
        assert sorted(str(p.relative_to(root)).replace("\\", "/")
                      for p in root.rglob("*") if p.is_dir()) == directories_before
        assert not (root / VAULT_MARKER).is_file(), "B1 still stamped the vault root"
        assert not (root / MEDIA_SHA[:2] / MEDIA_SHA).is_dir(), "B1 still made the digest dir"
        assert _counts(reopened, MEDIA_SHA) == counts_before, "B1 still wrote identity rows"
        assert reopened.get(AcquisitionJob, staged_job).state \
            == AcquisitionState.IMPORTING.value
        assert _sha256_of(staged) == MEDIA_SHA, (
            "the staging artifact this contract says may survive did not survive intact")

        answer = resumed.import_to_vault_handoff(staged_job)
        assert answer["acquisition_state"] == AcquisitionState.READY.value, answer
        assert Path(str(reopened.get(AcquisitionJob, staged_job).download_path)) == staged
        added = [event for event, _ in _ledger(reopened, staged_job)][len(events_before):]
        assert "DOWNLOAD_STARTED" not in added and "DOWNLOAD_COMPLETED" not in added, (
            f"L33B_B1_REDOWNLOADED: {added}")
        assert (root / VAULT_MARKER).is_file(), "the committed run did not stamp its own root"
    finally:
        reopened.close()


def test_b2_reuses_the_final_bytes_and_never_writes_a_second_copy(
        api_client, session, acq_service, staged_job, l32_libraries, restart):
    """§5: find the canonical bytes, verify them, reuse them, establish the missing rows."""
    a = l32_libraries["SOURCE_A"]
    root = Path(str(a.root_path))
    name = _staged_path(session, staged_job).name
    final = _canonical_file(libraries=l32_libraries, digest=MEDIA_SHA, name=name)

    _crash_and_restart(acq_service, session, staged_job, "B2")
    reopened, resumed = restart()
    try:
        assert final.is_file() and _sha256_of(final) == MEDIA_SHA
        assert _counts(reopened, MEDIA_SHA)["versions"] == 0, (
            "B2 was supposed to lose the whole transaction")
        stamp = final.stat().st_mtime_ns

        answer = resumed.import_to_vault_handoff(staged_job)
        assert answer["recovered_from_interrupted_attempt"] is False, (
            "B2 left no version to reuse, so claiming recovery here would hide a "
            "duplicate-identity bug")
        assert answer["status"] == "IMPORTED"
        assert final.stat().st_mtime_ns == stamp, (
            "L33B_B2_REWROTE_THE_ORIGINAL: those bytes were already right")
        assert _counts(reopened, MEDIA_SHA)["locations_for_digest"] == [
            (a.library_id, f"{MEDIA_SHA[:2]}/{MEDIA_SHA}/{name}")
        ], f"L33B_B2_LOCATION_SET: {_counts(reopened, MEDIA_SHA)['locations_for_digest']}"
        assert not list(root.rglob("*.staging")), "the recovery left a half-written file"
        assert not answer["readiness"]["reasons"], answer["readiness"]["reasons"]
    finally:
        reopened.close()


def test_b3_adopts_the_version_the_crashed_attempt_committed_instead_of_minting_another(
        api_client, session, acq_service, staged_job, l32_libraries, restart):
    """§6 as measured: blob and location commit together, so this residue is the version row.

    The Owner's B3 names "ContentBlob exists, PhysicalLocation absent"; the vault registers
    both in one transaction, so a crash between them loses both and the durable residue is
    the SourceVersion.  The recovery requirement is unchanged -- one blob, one authoritative
    location, no duplicate version -- and the durable "blob without location" state is
    reached by name in matrix B through the branch that really produces it.
    """
    _crash_and_restart(acq_service, session, staged_job, "B3")
    reopened, resumed = restart()
    try:
        orphans = reopened.scalars(select(SourceVersion)).all()
        assert len(orphans) == 1, f"L33B_B3_VERSION_RESIDUE: {orphans}"
        version_id = orphans[0].id
        counts_at_crash = _counts(reopened, MEDIA_SHA)
        assert counts_at_crash["blobs_total"] == 0, counts_at_crash
        assert reopened.get(AcquisitionJob, staged_job).imported_source_version_id is None

        answer = resumed.import_to_vault_handoff(staged_job)
        assert answer["source_version_id"] == version_id, (
            f"L33B_B3_NEW_VERSION: {version_id} -> {answer['source_version_id']}")
        assert answer["recovered_from_interrupted_attempt"] is True, answer
        counts = _counts(reopened, MEDIA_SHA)
        assert counts["versions"] == 1 and counts["sources"] == 1, counts
        assert counts["blobs_total"] == 1 and len(counts["locations_for_digest"]) == 1, counts
        recovered = [detail for event, detail in _ledger(reopened, staged_job)
                     if event == "VAULT_HANDOFF_RECOVERED"]
        assert len(recovered) == 1, recovered
        assert recovered[0]["duplicate_version_created"] is False, recovered[0]
        assert recovered[0]["second_source_created"] is False, recovered[0]
        assert recovered[0]["source_version_id"] == version_id, recovered[0]
    finally:
        reopened.close()


def test_b3s_blob_row_is_flushed_inside_the_transaction_and_durable_as_neither_row(
        api_client, session, acq_service, staged_job, l32_libraries, restart):
    """L3.3-c §0.1: the B3 sequence walked in order, not asserted beside it.

    The requirement is a sequence, so this walks it: the seam fires after ``register_blob`` has
    returned -- so an INSERT was issued and flushed, and the same session can read it back --
    while the ``PhysicalLocation`` write has not happened yet; the transaction that would have
    committed both is still open when the process dies; the database file afterwards holds
    *neither* row; and recovery establishes both exactly once.

    Nothing here claims a durable blob-only state, because nothing here could produce one from
    this seam: :meth:`SourceVaultService._register_byte_identity` commits the blob and the
    location under one ``self.db.commit()``.  That is the reconciliation the Owner asked for --
    recorded as the measured shape rather than the literal one -- and it is only admissible
    because the seam is *proven* to be the contracted point: the fired site string and the
    recorded hit order below would both go red if the call moved.
    """
    crash_boundaries.drain_hits()
    crash_boundaries.arm("B3")
    fired = None
    try:
        acq_service.import_to_vault_handoff(staged_job)
    except crash_boundaries.CrashInjected as crash:
        fired = crash
    finally:
        crash_boundaries.disarm()
    reached = crash_boundaries.drain_hits()
    assert fired is not None and fired.boundary == "B3", (
        f"L33B_B3_SEAM_NOT_REACHED: the handoff returned {fired!r}")
    assert [name for name, _ in reached][-1] == "B3", (
        f"L33B_B3_NOT_THE_LAST_SEAM_IN_THE_CALL: {[name for name, _ in reached]}")
    assert [name for name, _ in reached] == ["B1", "B2", "B3"], (
        f"L33B_B3_SEAM_SEQUENCE_CHANGED: {[name for name, _ in reached]} -- the contracted "
        "B3 point sits downstream of the copy and its marker, and that ordering is part of "
        "what this boundary claims")
    assert "blob-before-location" in fired.site, (
        f"L33B_B3_SEAM_MOVED_OFF_THE_CONTRACTED_POINT: {fired.site}")

    # (1) flushed, not durable: readable inside the open transaction, location still unwritten.
    assert acq_service.session.in_transaction() is True, (
        "L33B_B3_NO_OPEN_TRANSACTION: the seam is supposed to sit inside the one commit that "
        "would have carried blob and location together")
    flushed = acq_service.session.scalars(
        select(ContentBlob).where(ContentBlob.sha256 == MEDIA_SHA)).all()
    assert len(flushed) == 1, (
        f"L33B_B3_FLUSH_NOT_REACHED: {len(flushed)} blob rows visible inside the transaction "
        "that just registered one -- without a flush this crash would be losing nothing")
    early_locations = acq_service.session.scalars(
        select(ContentBlobLocation).where(
            ContentBlobLocation.blob_id == flushed[0].blob_id)).all()
    assert early_locations == [], (
        f"L33B_B3_LOCATION_ALREADY_WRITTEN_AT_THE_SEAM: "
        f"{[loc.location_id for loc in early_locations]} -- then this would no longer be the "
        "blob-before-location point the boundary names")

    db_file = Path(str(acq_service.session.get_bind().url.database))
    assert db_file.is_file(), f"L33B_B3_DATABASE_FILE_NOT_FINDABLE: {db_file}"

    # (2) the process dies with the transaction uncommitted, and the file is read from outside.
    _abandon(acq_service.session)
    reader = sqlite3.connect(f"file:{db_file.as_posix()}?mode=ro", uri=True)
    try:
        durable = {name: reader.execute(f"select count(*) from {name}").fetchone()[0]
                   for name in ("content_blobs", "content_blob_locations", "source_versions")}
    finally:
        reader.close()
    assert durable["source_versions"] == 1, (
        f"L33B_B3_VERSION_NOT_DURABLE (this residue is B2's version; B3 is downstream of it): "
        f"{durable}")
    assert durable["content_blobs"] == 0 and durable["content_blob_locations"] == 0, (
        f"L33B_B3_ROLLBACK_KEPT_A_ROW: {durable} -- the seam is inside one transaction, so the "
        "honest durable state after this crash is neither row, not the literal blob-only one")

    # (3) restart and recovery: both rows appear, once, and the job reaches READY.
    reopened, resumed = restart()
    try:
        answer = resumed.import_to_vault_handoff(staged_job)
        after = _counts(reopened, MEDIA_SHA)
        assert answer["status"] == "IMPORTED", answer
        assert after["blobs_total"] == 1 and after["blob_for_digest"] == 1 \
            and len(after["locations_for_digest"]) == 1, (
                f"L33B_B3_RECOVERY_DID_NOT_ESTABLISH_BOTH_ROWS: {after}")
        assert reopened.get(AcquisitionJob, staged_job).state \
            == AcquisitionState.READY.value, reopened.get(AcquisitionJob, staged_job).state
        established = [detail for event, detail in _ledger(reopened, staged_job)
                       if event == "VAULT_HANDOFF_RECOVERED"]
        assert len(established) == 1, established
    finally:
        reopened.close()


def test_b4_transitions_the_same_job_to_ready_without_recreating_any_identity(
        api_client, session, acq_service, staged_job, l32_libraries, restart):
    """§7: resolve version -> blob -> location -> registry, and only READY is still missing."""
    a = l32_libraries["SOURCE_A"]
    _crash_and_restart(acq_service, session, staged_job, "B4")
    reopened, resumed = restart()
    try:
        row = reopened.get(AcquisitionJob, staged_job)
        assert row.state == AcquisitionState.IMPORTING.value, row.state
        assert row.imported_source_version_id, "B4 was meant to be after the identity commit"
        counts_at_crash = _counts(reopened, MEDIA_SHA)
        assert counts_at_crash["blobs_total"] == 1 \
            and len(counts_at_crash["locations_for_digest"]) == 1, counts_at_crash
        assert not [event for event, _ in _ledger(reopened, staged_job)
                    if event in SEMANTIC_EVENTS], (
            "L33B_SUCCESS_BEFORE_COMMIT: the success events fired before READY existed")

        version = reopened.get(SourceVersion, row.imported_source_version_id)
        path, evidence = VaultRegistry(reopened).bytes_path(version)
        assert evidence["resolved_via"] == "BLOB_LOCATION", evidence
        assert evidence["library_id"] == a.library_id, evidence
        assert _sha256_of(Path(str(path))) == MEDIA_SHA

        identity_keys = ("sources", "versions", "blobs_total", "blob_for_digest",
                         "locations_for_digest", "acquisition_jobs")
        before = {key: _counts(reopened, MEDIA_SHA)[key] for key in identity_keys}
        assert _counts(reopened, MEDIA_SHA)["ready_jobs"] == 0, "B4 was not supposed to be READY"
        answer = resumed.import_to_vault_handoff(staged_job)
        assert answer["source_version_id"] == version.id, (
            f"L33B_B4_NEW_VERSION: {version.id} -> {answer['source_version_id']}")
        assert answer["recovered_from_interrupted_attempt"] is True, answer
        after_counts = _counts(reopened, MEDIA_SHA)
        assert after_counts["ready_jobs"] == 1, after_counts
        assert {key: after_counts[key] for key in identity_keys} == before, (
            f"L33B_B4_GREW_ROWS: {before} -> {after_counts}")
        ready_events = [event for event, _ in _ledger(reopened, staged_job)
                        if event == "VAULT_COMMIT_READY"]
        assert len(ready_events) == 1, ready_events
    finally:
        reopened.close()


def test_b5_loses_the_response_and_the_retry_reports_the_commit_it_never_repeats(
        api_client, session, acq_service, staged_job, l32_libraries, restart,
        reader_client_factory):
    """§8 (mandatory): READY committed, response lost, no second semantic commit."""
    a = l32_libraries["SOURCE_A"]
    _crash_and_restart(acq_service, session, staged_job, "B5")
    reopened, resumed = restart()
    try:
        row = reopened.get(AcquisitionJob, staged_job)
        assert row.state == AcquisitionState.READY.value, row.state
        committed = _semantic_totals(reopened)
        assert {key: committed[key] for key in SEMANTIC_EVENTS} \
            == {key: 1 for key in SEMANTIC_EVENTS}, committed
        assert committed[SEMANTIC_AUDITS[0]] == 1, committed
        counts_at_crash = _counts(reopened, MEDIA_SHA)

        answer = resumed.import_to_vault_handoff(staged_job)
        assert answer["idempotent_replay"] is True, answer
        assert answer["source_version_id"] == row.imported_source_version_id
        after = _semantic_totals(reopened)
        assert after == committed, f"L33B_B5_SECOND_COMMIT: {committed} -> {after}"
        state_changes = [detail for event, detail in _ledger(reopened, staged_job)
                         if event == "STATE_CHANGED"
                         and detail.get("to") == AcquisitionState.READY.value]
        assert len(state_changes) == 1, state_changes
        grown = _counts(reopened, MEDIA_SHA)
        assert grown == counts_at_crash, f"L33B_B5_GREW_ROWS: {counts_at_crash} -> {grown}"
        assert grown["versions"] == 1 and grown["sources"] == 1 and grown["blobs_total"] == 1
        served = reader_client_factory(reopened).get(
            f"/api/sources/versions/{row.imported_source_version_id}/content")
        assert served.status_code == 200 and served.content == MEDIA_BYTES, served.text
        assert grown["locations_for_digest"] == [
            (a.library_id,
             f"{MEDIA_SHA[:2]}/{MEDIA_SHA}/{_staged_path(reopened, staged_job).name}")]
    finally:
        reopened.close()


def test_the_recorded_library_is_the_only_authority_over_the_destination(
        api_client, session, staged_job, l32_libraries):
    """§3's "no silent fallback", measured on an ordinary commit rather than a crash.

    The destination is read from the record and nowhere else, so it is stated as three
    positive claims -- who selected it, that the selecting authority is the record, and that
    no other Library ends up holding a copy -- rather than as the absence of an error.
    """
    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, (
        f"L33B_DESTINATION_REFUSED[{accepted.status_code}]: {accepted.text[:400]}")
    outcome = accepted.json()
    a = l32_libraries["SOURCE_A"]
    destination = outcome["destination"]
    assert destination["selected_by"] == "PERSISTED_TARGET_LIBRARY", (
        f"L33B_DESTINATION_AUTHORITY: {destination}")
    assert destination["destination_authority"] == "PERSISTED_TARGET_LIBRARY", destination
    assert destination["library_id"] == a.library_id, destination
    assert destination["root_recorded_as"] == "LIBRARY_ID_PLUS_RELATIVE_PATH", destination
    held = _canonical_copies_on_disk(_registered_libraries(l32_libraries), MEDIA_SHA)
    assert sorted(held) == ["SOURCE_A"], f"L33B_SILENT_ALTERNATE: {held}"


def test_a_final_copy_that_no_longer_matches_the_recorded_digest_is_named_by_the_gate(
        api_client, session, acq_service, staged_job, l32_libraries):
    """§11's sharp edge: the same *size*, different bytes, at the canonical name.

    Content of the same length is the case a size check cannot see, and the only clause that
    stops READY here is the digest re-measurement -- so that clause is what this test pins,
    by name.  Tampering keeps the length identical on purpose: with a different size the
    registry calls the copy unavailable first and the gate never reaches the comparison.
    """
    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, accepted.text
    outcome = accepted.json()
    name = _staged_path(session, staged_job).name
    final = _canonical_file(libraries=l32_libraries, digest=MEDIA_SHA, name=name)
    final.write_bytes(b"Z" * len(MEDIA_BYTES))
    assert len(final.read_bytes()) == len(MEDIA_BYTES)
    assert _sha256_of(final) != MEDIA_SHA

    gate = acq_service.commit_readiness(
        version_id=outcome["source_version_id"], expected_sha256=MEDIA_SHA,
        expected_size=len(MEDIA_BYTES),
        target_library_id=l32_libraries["SOURCE_A"].library_id,
        staged_path=_staged_path(session, staged_job), registry=VaultRegistry(session))
    assert gate["ready"] is False, (
        f"L33B_FINAL_SHA_CLAUSE: the gate let a same-size, different-content copy reach READY "
        f"{gate['reasons']} {gate['evidence'].get('final_sha256')}")
    assert any(reason.startswith("FINAL_SHA_MISMATCH") for reason in gate["reasons"]), (
        f"L33B_FINAL_SHA_CLAUSE: {gate['reasons']}")
    assert outcome["acquisition_state"] == AcquisitionState.READY.value, (
        "the record still claims READY, and the gate is the only thing that can say so")


def test_b4b_leaves_ready_durable_without_its_envelopes_and_the_replay_completes_it_once(
        api_client, session, acq_service, staged_job, l32_libraries, restart):
    """§9's own clause, made reachable: do not emit success before the corresponding commit.

    READY is committed by one statement and the envelopes describing that commit by the next,
    so the window between them is real.  The version of this code that wrote
    ``VAULT_COMMIT_READY`` *first* left the mirror-image hole: a durable success claim against
    a job still in IMPORTING, which a retry then emitted a second time.  What is asserted here
    is both halves -- the replay completes the record exactly once, and it never doubles
    anything that was already there.
    """
    assert ENVELOPES_MISSING_AT["B4b"] == 3, "this boundary is meant to lose three envelopes"
    _crash_and_restart(acq_service, session, staged_job, "B4b")
    reopened, resumed = restart()
    try:
        row = reopened.get(AcquisitionJob, staged_job)
        assert row.state == AcquisitionState.READY.value, row.state
        at_crash = _semantic_totals(reopened)
        assert at_crash[SEMANTIC_AUDITS[0]] == 0, at_crash
        assert all(at_crash[event] == 0 for event in SEMANTIC_EVENTS), at_crash
        ready_moves = [detail for event, detail in _ledger(reopened, staged_job)
                       if event == "STATE_CHANGED"
                       and detail.get("to") == AcquisitionState.READY.value]
        assert len(ready_moves) == 1, ready_moves

        answer = resumed.import_to_vault_handoff(staged_job)
        assert answer["idempotent_replay"] is True, answer
        assert answer["source_version_id"] == row.imported_source_version_id, answer
        replay = [detail for event, detail in _ledger(reopened, staged_job)
                  if event == "VAULT_HANDOFF_REPLAY"]
        assert len(replay) == 1, replay
        assert sorted(replay[0]["written_by_this_replay"]) == sorted(
            list(SEMANTIC_EVENTS) + list(SEMANTIC_AUDITS)), replay[0]
        assert replay[0]["semantic_envelopes_already_written"] == {
            "VAULT_COMMIT_READY": 0, "VAULT_IMPORTED": 0}, replay[0]
        after = _semantic_totals(reopened)
        assert {key: after[key] for key in SEMANTIC_EVENTS} == {
            key: 1 for key in SEMANTIC_EVENTS}, after
        assert after[SEMANTIC_AUDITS[0]] == 1, after
        ready_moves_after = [detail for event, detail in _ledger(reopened, staged_job)
                             if event == "STATE_CHANGED"
                             and detail.get("to") == AcquisitionState.READY.value]
        assert len(ready_moves_after) == 1, "the retry re-transitioned the job"
        counts = _counts(reopened, MEDIA_SHA)
        assert counts["versions"] == 1 and counts["sources"] == 1 \
            and counts["blobs_total"] == 1 and len(counts["locations_for_digest"]) == 1, counts

        third = resumed.import_to_vault_handoff(staged_job)
        assert third["idempotent_replay"] is True, third
        replay2 = [detail for event, detail in _ledger(reopened, staged_job)
                   if event == "VAULT_HANDOFF_REPLAY"]
        assert len(replay2) == 2, replay2
        assert replay2[-1]["written_by_this_replay"] == [], (
            f"L33B_REPLAY_DOUBLED_ENVELOPE: the second replay wrote "
            f"{replay2[-1]['written_by_this_replay']} again -- {replay2[-1]}")
        assert _semantic_totals(reopened) == after, (
            f"L33B_REPLAY_DOUBLED_ENVELOPE: {after} -> {_semantic_totals(reopened)}")
    finally:
        reopened.close()


def test_the_recovery_trusts_the_jobs_own_pointer_before_any_path_heuristic(
        api_client, session, acq_service, staged_job, l32_libraries, restart):
    """§7's attribution has to come from the record, not from a filename guess.

    The residual version's recorded origin path is rewritten here on purpose.  That is fixture
    surgery, and it is *not* standing in for a crash -- the crash already happened at B4
    through the real seam -- it is the case the heuristic cannot see and the pointer can: a
    committed version whose recorded provenance path describes nothing.  Without the pointer
    first, this is where a retry would mint a second Source and a second SourceVersion for one
    acquisition and overwrite the job's own pointer while looking completely green.
    """
    _crash_and_restart(acq_service, session, staged_job, "B4")
    reopened, resumed = restart()
    try:
        row = reopened.get(AcquisitionJob, staged_job)
        version = reopened.get(SourceVersion, row.imported_source_version_id)
        assert version is not None, row.imported_source_version_id
        before = _counts(reopened, MEDIA_SHA)
        assert before["versions"] == 1 and before["sources"] == 1, before
        blinded = dict(version.metadata_json or {})
        blinded["original_path"] = str(Path("Q:/not/this/artifact.tif"))
        version.metadata_json = blinded
        reopened.commit()

        assert acq_service._committed_version_id(
            reopened.get(AcquisitionJob, staged_job), digest=MEDIA_SHA,
            staged_path=_staged_path(reopened, staged_job)) == version.id, (
                "L33B_POINTER_NOT_FIRST: the durable pointer did not win over the heuristic")

        answer = resumed.import_to_vault_handoff(staged_job)
        assert answer["source_version_id"] == version.id, (
            f"L33B_POINTER_IGNORED: {version.id} -> {answer['source_version_id']}")
        after = _counts(reopened, MEDIA_SHA)
        assert after["versions"] == 1 and after["sources"] == 1, f"{before} -> {after}"
        assert reopened.get(AcquisitionJob, staged_job).state == \
            AcquisitionState.READY.value
        assert reopened.get(AcquisitionJob, staged_job).imported_source_version_id == version.id
    finally:
        reopened.close()


def test_the_crash_seam_cannot_be_armed_by_one_environment_variable(monkeypatch):
    """A test knob that survives into a real deployment is a way to kill a server by accident.

    Both variables must name the same boundary, and every direction is checked -- including the
    one that must *not* fire, because a lone ``HCIS_CRASH_BOUNDARY`` left in a shell profile, a
    wrapper script or a support workaround changes nothing at all.
    """
    monkeypatch.delenv(crash_boundaries.ENV, raising=False)
    monkeypatch.delenv(crash_boundaries.ARM_ENV, raising=False)
    assert crash_boundaries.env_arms("B2") is False, "neither knob set, yet it would fire"

    monkeypatch.setenv(crash_boundaries.ENV, "B2")
    assert crash_boundaries.env_arms("B2") is False, (
        "L33B_SEAM_SINGLE_KNOB: one inherited variable would be enough to kill the process")
    monkeypatch.setenv(crash_boundaries.ARM_ENV, "not-the-consent-value")
    assert crash_boundaries.env_arms("B2") is False, "a wrong consent value armed it anyway"

    monkeypatch.setenv(crash_boundaries.ARM_ENV, crash_boundaries.ARM_VALUE)
    assert crash_boundaries.env_arms("B2") is True, (
        "the live-process proof would be impossible if both knobs still did nothing")
    assert crash_boundaries.env_arms("B5") is False, "arming B2 must not arm B5"


def test_the_ready_gate_reports_the_authority_it_measured_and_can_say_staged(
        api_client, session, acq_service, staged_job, l32_libraries):
    """The gate's own claim about staging, measured in both directions.

    ``staged_path_used_as_authority`` used to be an unconditional ``False`` sitting beside a
    docstring that said the staged file is never the authority -- which made every assertion
    about it vacuous, since the value could not disagree with anything.  It is now the result of
    the comparison the gate really performs, so the case where the original *is* the staged
    artifact turns it True.
    """
    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, accepted.text
    outcome = accepted.json()
    evidence = outcome["readiness"]["evidence"]
    assert evidence["staged_path_used_as_authority"] is False, evidence
    assert evidence["authority_source"] == "BLOB_LOCATION_PHYSICAL_PATH", evidence
    assert evidence["expectation_source"] == "MEASURED_STAGED_BYTES", evidence

    row = session.get(AcquisitionJob, staged_job)
    staged = Path(str(row.download_path))
    a = l32_libraries["SOURCE_A"]
    canonical = Path(str(a.root_path)) / MEDIA_SHA[:2] / MEDIA_SHA / staged.name
    canonical.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(staged), str(canonical))
    row.download_path = str(canonical)
    session.commit()

    gate = acq_service.commit_readiness(
        version_id=outcome["source_version_id"], expected_sha256=MEDIA_SHA,
        expected_size=len(MEDIA_BYTES), target_library_id=a.library_id,
        staged_path=canonical, registry=VaultRegistry(session))
    assert gate["ready"] is False, gate
    assert "FINAL_BYTES_ARE_THE_STAGED_FILE" in gate["reasons"], gate
    assert gate["evidence"]["staged_path_used_as_authority"] is True, gate["evidence"]
    assert gate["evidence"]["authority_source"] == "STAGED_ARTIFACT", gate["evidence"]


# ================================================================ §11 negative recovery matrix
def test_matrix_a_final_bytes_with_the_wrong_digest_are_never_attached_to_the_expected_blob(
        api_client, session, acq_service, staged_job, l32_libraries, restart):
    """§11 A: crash, then the canonical name holds different bytes -- refuse, attach nothing."""
    a = l32_libraries["SOURCE_A"]
    name = _staged_path(session, staged_job).name
    final = _canonical_file(libraries=l32_libraries, digest=MEDIA_SHA, name=name)
    root = Path(str(a.root_path))

    _crash_and_restart(acq_service, session, staged_job, "B2")
    reopened, resumed = restart()
    try:
        forged = b"X" * len(MEDIA_BYTES)
        assert _sha256_of_bytes(forged) != MEDIA_SHA
        final.write_bytes(forged)
        files_before = _payload_files(root)
        counts_before = _counts(reopened, MEDIA_SHA)

        with pytest.raises(HandoffIntegrityError) as refused:
            resumed.import_to_vault_handoff(staged_job)
        assert refused.value.code == "VAULT_ORIGINAL_IMMUTABLE", refused.value.to_dict()
        assert _payload_files(root) == files_before, (
            "L33B_MATRIX_A_REFUSAL_MUTATED: a refusal wrote to the destination")
        counts = _counts(reopened, MEDIA_SHA)
        assert counts == counts_before, f"L33B_MATRIX_A_ATTACHED_ROWS: {counts_before} -> {counts}"
        assert reopened.get(AcquisitionJob, staged_job).state \
            != AcquisitionState.READY.value
        assert _sha256_of(final) != MEDIA_SHA, (
            "the refusal 'fixed' the original it was refusing")
    finally:
        reopened.close()


def test_matrix_b_a_durable_blob_with_no_location_and_no_bytes_is_not_ready(
        api_client, session, acq_service, staged_job, l32_libraries, restart):
    """§11 B: a ContentBlob the registry knows and the target Library does not hold.

    Built through the product's own ``register_blob`` -- the call every ingest makes -- and
    then interrupted at B3, which is exactly how a deployment acquires the state: the bytes
    were registered once, and the copy this Library was supposed to hold is gone.  Two
    things are then claimed and each is measured separately: the READY gate refuses that
    state, and the retry reuses *the same blob id* rather than minting a second one.
    """
    a = l32_libraries["SOURCE_A"]
    registry = VaultRegistry(session)
    registered = registry.register_blob(sha256=MEDIA_SHA, byte_size=len(MEDIA_BYTES),
                                        media_type="image/jpeg", origin="VAULT_INGEST")
    session.commit()
    assert registered["created"] is True, registered
    assert registry.locations_for(registered["blob_id"]) == [], (
        "a location appeared by itself")

    try:
        _crash_and_restart(acq_service, session, staged_job, "B3")
    except HandoffIntegrityError as exc:
        # the first attempt was supposed to reach the seam, not to refuse; if blob reuse is
        # what broke, this is where it shows, and the product's own code rides along
        raise AssertionError(
            f"L33B_MATRIX_B_ATTEMPT_ONE_BROKE_BEFORE_THE_BOUNDARY: {exc.to_dict()}") from None
    reopened, resumed = restart()
    try:
        orphan = reopened.scalars(select(SourceVersion)).one()
        name = _staged_path(reopened, staged_job).name
        final = _canonical_file(libraries=l32_libraries, digest=MEDIA_SHA, name=name)
        final.unlink()
        counts_before = _counts(reopened, MEDIA_SHA)
        assert counts_before["blob_for_digest"] == 1 and not counts_before[
            "locations_for_digest"], counts_before

        gate = resumed.commit_readiness(
            version_id=orphan.id, expected_sha256=MEDIA_SHA, expected_size=len(MEDIA_BYTES),
            target_library_id=a.library_id, staged_path=_staged_path(reopened, staged_job),
            registry=VaultRegistry(reopened))
        assert gate["ready"] is False, gate
        # measured, not assumed: with no PhysicalLocation anywhere the gate cannot even reach
        # the target-Library clauses, and it names that instead -- which is the same refusal
        # spoken at the layer where the truth is.
        assert "BYTES_UNRESOLVED:NO_LOCATION" in gate["reasons"], gate["reasons"]
        assert VaultRegistry(reopened).locations_for(registered["blob_id"]) == []

        # the retry then re-establishes the missing location and reuses the blob it found
        try:
            answer = resumed.import_to_vault_handoff(staged_job)
        except HandoffIntegrityError as exc:
            raise AssertionError(
                f"L33B_MATRIX_B_RECOVERY_STALLED: {exc.to_dict()}") from None
        assert answer["blob"]["blob_id"] == registered["blob_id"], (
            f"L33B_MATRIX_B_SECOND_BLOB: {registered['blob_id']} -> {answer['blob']}")
        assert answer["readiness"]["ready"] is True, answer["readiness"]
        counts = _counts(reopened, MEDIA_SHA)
        assert counts["blobs_total"] == 1, counts
        assert len(counts["locations_for_digest"]) == 1, counts
        assert final.is_file() and _sha256_of(final) == MEDIA_SHA
    finally:
        reopened.close()


def test_matrix_c_a_location_row_pointing_at_missing_bytes_is_not_ready(
        api_client, session, acq_service, staged_job, l32_libraries):
    """§11 C: rows all present, the file gone -> NOT READY, and nothing is rewritten."""
    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, accepted.text
    outcome = accepted.json()
    name = _staged_path(session, staged_job).name
    final = _canonical_file(libraries=l32_libraries, digest=MEDIA_SHA, name=name)
    final.unlink()
    counts_before = _counts(session, MEDIA_SHA)

    gate = acq_service.commit_readiness(
        version_id=outcome["source_version_id"], expected_sha256=MEDIA_SHA,
        expected_size=len(MEDIA_BYTES),
        target_library_id=l32_libraries["SOURCE_A"].library_id,
        staged_path=_staged_path(session, staged_job), registry=VaultRegistry(session))
    assert gate["ready"] is False, gate
    assert gate["reasons"] == ["BYTES_UNRESOLVED:CONTENT_OFFLINE"], gate
    # that branch returns before the evidence projection is built, and saying so is better
    # than a `.get(key, default)` that would pass on an absent key.  The row itself is
    # measured next instead: one location for the target Library, pointing at nothing.
    assert gate["evidence"] == {}, gate["evidence"]
    registry = VaultRegistry(session)
    blob = registry.blob_for_sha(MEDIA_SHA)
    assert blob is not None, "the blob row vanished with the file"
    target_locations = [location for location in registry.locations_for(blob["blob_id"])
                        if location["library_id"] == l32_libraries["SOURCE_A"].library_id]
    assert len(target_locations) == 1, target_locations
    assert not Path(str(target_locations[0]["absolute_path"])).is_file(), target_locations

    answered = _import(api_client, staged_job)
    detail = _refusal(answered, "matrix-c", "VAULT_COMMIT_NOT_READY")
    assert detail["reasons"] == ["BYTES_UNRESOLVED:CONTENT_OFFLINE"], detail
    assert detail.get("replay_of_a_ready_job") is True, detail
    assert _counts(session, MEDIA_SHA) == counts_before, (
        "L33B_MATRIX_C_REPAIRED_BY_WRITING: the refusal materialised bytes nobody asked for")


def test_matrix_d_the_target_going_offline_keeps_the_record_and_refuses_without_alternative(
        api_client, session, acq_service, staged_job, l32_libraries, restart):
    """§11 D: retain target_library_id, fail closed, never pick another Library."""
    a = l32_libraries["SOURCE_A"]
    b = l32_libraries["SOURCE_B"]
    _crash_and_restart(acq_service, session, staged_job, "B4")
    reopened, resumed = restart()
    try:
        LibraryRegistry(reopened).set_status(a.library_id, "OFFLINE",
                                             reason="rc1-l33b-matrix-d")
        reopened.commit()
        files_b_before = _payload_files(Path(str(b.root_path)))
        counts_before = _counts(reopened, MEDIA_SHA)

        with pytest.raises(Exception) as refused:
            resumed.import_to_vault_handoff(staged_job)
        code = getattr(refused.value, "code", None)
        assert code == "TARGET_LIBRARY_OFFLINE", (
            f"L33B_MATRIX_D_CODE: {code!r} ({type(refused.value).__name__})")
        row = reopened.get(AcquisitionJob, staged_job)
        assert row.target_library_id == a.library_id, f"L33B_TARGET_SWAPPED: " \
            f"{row.target_library_id}"
        assert row.state != AcquisitionState.READY.value, row.state
        assert _counts(reopened, MEDIA_SHA) == counts_before, "the retry grew identities"
        assert _payload_files(Path(str(b.root_path))) == files_b_before, (
            "L33B_SILENT_ALTERNATE_LIBRARY: bytes landed in SOURCE_B")
    finally:
        reopened.close()


def test_matrix_e_the_library_root_moves_between_crash_and_retry_and_recovery_still_holds(
        api_client, session, acq_service, staged_job, l32_libraries, restart, tmp_path,
        reader_client_factory):
    """§11 E + §12: same library_id at a new root, same identities, Reader answers, no rewrite.

    The move goes through the product's own registry update -- the call the HTTP route makes
    -- and every identity row is compared before and after, because "recovery succeeded while
    quietly rewriting the paths" is a green test that proves nothing about where the bytes
    live.
    """
    a = l32_libraries["SOURCE_A"]
    _crash_and_restart(acq_service, session, staged_job, "B4")
    reopened, resumed = restart()
    try:
        row = reopened.get(AcquisitionJob, staged_job)
        version = reopened.get(SourceVersion, row.imported_source_version_id)
        registry = LibraryRegistry(reopened)
        before = {
            "version_immutable_path": version.immutable_path,
            "version_sha": version.sha256,
            "job_download_path": row.download_path,
            "job_target_library_id": row.target_library_id,
            "locations": _counts(reopened, MEDIA_SHA)["locations_for_digest"],
        }
        assert before["locations"], before

        moved = tmp_path / "relocated_for_recovery" / "SOURCE_A"
        moved.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(Path(str(a.root_path))), str(moved))
        registry.update_root(a.library_id, moved)
        reopened.commit()
        assert Path(str(registry.get(a.library_id).root_path)).resolve() == moved.resolve()

        located = resumed._relocate_staged_artifact(row)
        recorded = [detail for event, detail in _ledger(reopened, staged_job)
                    if event == "DOWNLOAD_COMPLETED"]
        assert located is not None, (
            "L33B_STAGED_NOT_RELOCATABLE: the retry cannot find the staged copy by "
            f"library id + recorded relative path after the root move; "
            f"recorded download_path={row.download_path!r} "
            f"library root={Path(str(l32_libraries['SOURCE_A'].root_path))} "
            f"DOWNLOAD_COMPLETED detail={recorded}")
        answer = resumed.import_to_vault_handoff(staged_job)
        assert answer["acquisition_state"] == AcquisitionState.READY.value, answer
        assert answer["destination"]["library_id"] == a.library_id, answer["destination"]
        assert answer["byte_identity"]["staged_recovery"]["recovered_via"]             == "TARGET_LIBRARY_ID_PLUS_RECORDED_RELATIVE_PATH", answer["byte_identity"]
        assert answer["byte_identity"]["staged_recovery"]["acquisition_row_rewritten"] is False
        assert answer["source_version_id"] == version.id, (
            f"L33B_ROOT_MOVE_NEW_VERSION: {version.id} -> {answer['source_version_id']}")
        after_row = reopened.get(AcquisitionJob, staged_job)
        after_version = reopened.get(SourceVersion, version.id)
        after = {
            "version_immutable_path": after_version.immutable_path,
            "version_sha": after_version.sha256,
            "job_download_path": after_row.download_path,
            "job_target_library_id": after_row.target_library_id,
            "locations": _counts(reopened, MEDIA_SHA)["locations_for_digest"],
        }
        assert after == before, f"L33B_PATH_DRIFT: {before} -> {after}"
        relative = before["locations"][0][1]
        assert (moved / relative).is_file(), (
            f"L33B_ROOT_MOVE_NOT_FOLLOWED: {relative} is not under the new root")
        assert _sha256_of(moved / relative) == MEDIA_SHA
        served = reader_client_factory(reopened).get(
            f"/api/sources/versions/{version.id}/content")
        assert served.status_code == 200 and served.content == MEDIA_BYTES, served.text
        assert _vault_files(moved) == [relative]
    finally:
        reopened.close()


def test_matrix_f_a_marker_that_names_another_library_is_refused_before_any_mutation(
        api_client, session, acq_service, staged_job, l32_libraries, restart):
    """§11 F: identity mismatch discovered at retry -> refuse, write nothing, keep the record."""
    a = l32_libraries["SOURCE_A"]
    b = l32_libraries["SOURCE_B"]
    root = Path(str(a.root_path))
    _crash_and_restart(acq_service, session, staged_job, "B4")
    reopened, resumed = restart()
    marker = root / MARKER
    genuine = json.loads(marker.read_text(encoding="utf-8"))
    try:
        marker.write_text(json.dumps({**genuine, "library_id": b.library_id}), encoding="utf-8")
        files_before = _payload_files(root)
        counts_before = _counts(reopened, MEDIA_SHA)

        with pytest.raises(Exception) as refused:
            resumed.import_to_vault_handoff(staged_job)
        code = getattr(refused.value, "code", None)
        assert code == "TARGET_LIBRARY_IDENTITY_MISMATCH", (
            f"L33B_MATRIX_F_CODE: {code!r} ({type(refused.value).__name__})")
        assert _payload_files(root) == files_before, "L33B_MATRIX_F_MUTATED"
        assert _counts(reopened, MEDIA_SHA) == counts_before
        assert reopened.get(AcquisitionJob, staged_job).target_library_id == a.library_id
    finally:
        reopened.close()
    marker.write_text(json.dumps(genuine), encoding="utf-8")
    control, control_service = restart()
    try:
        answer = control_service.import_to_vault_handoff(staged_job)
        assert answer["acquisition_state"] == AcquisitionState.READY.value, answer
    finally:
        control.close()


def test_matrix_g_the_staged_artifact_corrupted_after_the_crash_refuses_on_hash(
        api_client, session, acq_service, staged_job, l32_libraries, restart):
    """§11 G: bytes that no longer match the recorded checksum are not committed."""
    a = l32_libraries["SOURCE_A"]
    root = Path(str(a.root_path))
    staged = _staged_path(session, staged_job)
    _crash_and_restart(acq_service, session, staged_job, "B4")
    reopened, resumed = restart()
    try:
        final = _canonical_file(libraries=l32_libraries, digest=MEDIA_SHA, name=staged.name)
        bytes_before = final.stat().st_mtime_ns
        staged.write_bytes(b"Y" * len(MEDIA_BYTES))
        files_before = _payload_files(root)
        counts_before = _counts(reopened, MEDIA_SHA)

        with pytest.raises(HandoffIntegrityError) as refused:
            resumed.import_to_vault_handoff(staged_job)
        assert refused.value.code == "STAGED_HASH_MISMATCH", refused.value.to_dict()
        assert _payload_files(root) == files_before, "L33B_MATRIX_G_MUTATED_AFTER_REFUSAL"
        assert final.stat().st_mtime_ns == bytes_before, "the original was rewritten"
        assert _counts(reopened, MEDIA_SHA) == counts_before
        assert reopened.get(AcquisitionJob, staged_job).state \
            == AcquisitionState.IMPORTING.value
    finally:
        reopened.close()


def test_matrix_h_a_third_call_after_b5_still_finds_only_one_commit(api_client, session,
                                                                   staged_job,
                                                                   l32_libraries):
    """§11 H: repeated replays do not accumulate semantic commits."""
    _import(api_client, staged_job)
    once = _semantic_totals(session)
    for index in range(3):
        answered = _import(api_client, staged_job)
        assert answered.status_code == 200, (
            f"L33B_MATRIX_H_RETRY_REFUSED[{index}][{answered.status_code}]: "
            f"{answered.text[:240]}")
        body = answered.json()
        assert body["idempotent_replay"] is True, (index, body)
        assert body["recovered_from_interrupted_attempt"] is False, (index, body)
        replayed = [detail for event, detail in _ledger(session, staged_job)
                    if event == "VAULT_HANDOFF_REPLAY"]
        assert replayed[-1]["written_by_this_replay"] == [], (index, replayed[-1])
        assert replayed[-1]["semantic_envelopes_already_written"] == {
            "VAULT_COMMIT_READY": 1, "VAULT_IMPORTED": 1}, (index, replayed[-1])
        assert replayed[-1]["audit_envelope_already_written"] is True, replayed[-1]
    assert _semantic_totals(session) == once, (
        f"L33B_MATRIX_H_ACCUMULATED: {once} -> {_semantic_totals(session)}")
    replays = [event for event, _ in _ledger(session, staged_job)
               if event == "VAULT_HANDOFF_REPLAY"]
    assert len(replays) == 3, replays
    assert _counts(session, MEDIA_SHA)["versions"] == 1


# ================================================================ §9 the ledger
def test_the_ledger_reconstructs_the_attempt_the_recovery_and_the_commit_in_that_order(
        api_client, session, acq_service, staged_job, l32_libraries, restart, tmp_path):
    """§9: job, destination, recovery, commit, READY -- in the order the facts happened.

    Absolute locations are refused here too: the ledger is exported into support bundles, so a
    path written into it is a permanent disclosure and a stale fact at the same time.
    """
    a = l32_libraries["SOURCE_A"]
    _crash_and_restart(acq_service, session, staged_job, "B3")
    reopened, resumed = restart()
    try:
        answer = resumed.import_to_vault_handoff(staged_job)
        sequence = [event for event, _ in _ledger(reopened, staged_job)]
        assert "VAULT_HANDOFF_RECOVERED" in sequence, sequence
        assert sequence.index("VAULT_HANDOFF_RECOVERED") < \
            sequence.index("VAULT_COMMIT_READY") < sequence.index("VAULT_IMPORTED"), sequence
        assert sequence.count("VAULT_IMPORTED") == 1, sequence
        assert sequence.count("VAULT_COMMIT_READY") == 1, sequence
        recovered = next(detail for event, detail in _ledger(reopened, staged_job)
                         if event == "VAULT_HANDOFF_RECOVERED")
        assert recovered["target_library_id"] == a.library_id, recovered
        assert recovered["source_version_id"] == answer["source_version_id"], recovered
        assert recovered["sha256"] == MEDIA_SHA, recovered
        ready = next(detail for event, detail in _ledger(reopened, staged_job)
                     if event == "VAULT_COMMIT_READY")
        for key in ("source_version_id", "blob_id", "location_id", "library_id",
                    "final_sha256", "final_size", "resolved_via"):
            assert key in ready, (key, ready)
            assert ready[key] is not None, (
                f"L33B_LEDGER_KEY_NULL[{key}]: {ready} -- a key present with an absent value "
                "is not the evidence its name promises")
        evidence = answer["readiness"]["evidence"]
        assert ready["blob_id"] == evidence["blob_id"], (ready, evidence)
        assert ready["location_id"] == evidence["location_id"], (ready, evidence)
        assert ready["final_sha256"] == evidence["final_sha256"] == MEDIA_SHA, ready
        assert ready["resolved_via"] == "BLOB_LOCATION", ready

        rows = reopened.scalars(select(AcquisitionEvent)).all()
        assert rows, "L33B_LEDGER_EMPTY: a scan over no rows proves nothing"
        roots = _run_roots(l32_libraries, resumed, tmp_path)
        leaks = absolute_locations([{"event_type": row.event_type, "detail": row.detail_json}
                                    for row in rows], roots=roots)
        assert not leaks, f"L33B_LEDGER_LOCATION_LEAK: {leaks}"
        audits = reopened.scalars(select(AuditEvent)).all()
        assert audits, "L33B_AUDIT_EMPTY"
        assert not absolute_locations([{"event_type": row.event_type,
                                        "details": row.details_json} for row in audits],
                                      roots=roots), "L33B_AUDIT_LOCATION_LEAK"
    finally:
        reopened.close()


# ================================================================ §13 staging retention
def test_the_staged_artifact_is_kept_and_that_is_recorded_as_keep_not_as_gc(
        api_client, session, acq_service, staged_job, l32_libraries):
    """§13: measure the policy instead of inventing one.

    Nothing in the product collects the staged copy -- not after a crash, not after a commit,
    not after a replay -- so the honest record is ``KEEP``.  The per-directory ownership
    record also still says ``resumable: false``, which is why RC1-L32-5 stays open: keeping
    bytes is not the same as being able to resume a partial download.
    """
    staged = _staged_path(session, staged_job)
    assert staged.is_file()

    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, accepted.text
    assert staged.is_file(), (
        "L33B_RETENTION_CLAIM_FALSE: the committed handoff collected it")
    _import(api_client, staged_job)
    assert staged.is_file(), "the replay collected it"

    record_path = staged.parent / "staging.json"
    assert record_path.is_file(), f"L33B_NO_OWNERSHIP_RECORD: {record_path}"
    record = json.loads(record_path.read_text(encoding="utf-8"))
    assert record.get("resumable") is False, record
    assert _counts(session, MEDIA_SHA)["locations_for_digest"] == [
        (l32_libraries["SOURCE_A"].library_id,
         f"{MEDIA_SHA[:2]}/{MEDIA_SHA}/{staged.name}")], _counts(session, MEDIA_SHA)


# ================================================================ the seam's own control
def test_the_crash_seam_costs_nothing_when_it_is_not_armed(api_client, session, staged_job):
    """§2's own control: an unarmed boundary must not fire, and must not change the answer.

    Without this, a seam that fired on its own could make every recovery test here look like a
    recovery while the product was really crashing in the middle of an ordinary import.
    """
    assert crash_boundaries.armed() == ()
    try:
        accepted = _import(api_client, staged_job)
    except BaseException as exc:  # noqa: BLE001 -- the seam has no business firing here
        raise AssertionError(
            f"L33B_SEAM_FIRED_UNARMED: {type(exc).__name__}: {exc}") from None
    assert accepted.status_code == 200, accepted.text
    outcome = accepted.json()
    assert outcome["idempotent_replay"] is False
    assert outcome["recovered_from_interrupted_attempt"] is False
    assert session.get(AcquisitionJob, staged_job).state == AcquisitionState.READY.value
    assert crash_boundaries.armed() == ()
    # the seam is *passed through* exactly once per boundary -- a normal run reaches all five,
    # raises nothing, and the answer is the ordinary one.  A seam that fired on its own would
    # make every recovery test here look like a recovery while the product was crashing during
    # an ordinary import; a seam that had been moved out of the path would show as a miss.
    reached = [name for name, _ in crash_boundaries.hits()]
    assert reached == ["B1", "B2", "B3", "B4", "B4b", "B5"], (
        f"L33B_SEAM_PATH_CHANGED: expected each boundary exactly once, got {reached}")


def test_an_ambiguous_attribution_refuses_instead_of_choosing_a_version(api_client, session,
                                                                       acq_service,
                                                                       staged_job, tmp_path):
    """§4-§7's fail-closed half: two versions attributable to one job is a finding, not a pick.

    The twin row is inserted directly because this fixture is not a crash simulation -- it is
    the shape a botched repair would leave, and the guard has to be able to see it.  The job's
    pointer is also cleared first, which is what a B3 residue genuinely looks like (a committed
    version, no pointer): with a pointer present the record decides and there is nothing to
    disambiguate, and an earlier version of this test passed by reaching a guard that no longer
    applied -- so the state it claims is now set up explicitly.
    """
    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, accepted.text
    original = session.get(SourceVersion, accepted.json()["source_version_id"])
    staged = _staged_path(session, staged_job)
    row = session.get(AcquisitionJob, staged_job)
    assert acq_service._committed_version_id(row, digest=MEDIA_SHA,
                                             staged_path=staged) == original.id

    row.imported_source_version_id = None
    session.commit()
    twin = SourceVersion(id="twin-version-for-l33b", source_id=original.source_id,
                         sha256=original.sha256, filename=original.filename,
                         immutable_path=str(tmp_path / "elsewhere.tif"),
                         metadata_json=dict(original.metadata_json or {}))
    session.add(twin)
    session.commit()
    try:
        with pytest.raises(HandoffIntegrityError) as refused:
            acq_service._committed_version_id(row, digest=MEDIA_SHA, staged_path=staged)
        assert refused.value.code == "RECOVERY_VERSION_AMBIGUOUS", refused.value.to_dict()
        assert len(refused.value.detail["candidate_version_ids"]) == 2, refused.value.to_dict()
    finally:
        session.delete(twin)
        row.imported_source_version_id = original.id
        session.commit()
    assert acq_service._committed_version_id(row, digest=MEDIA_SHA,
                                             staged_path=staged) == original.id
