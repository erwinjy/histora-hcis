"""PHASE L3.3 -- Source Vault final handoff.

L3.3-0 is the blocker the Owner named first: ``POST /api/acquisition/import`` with a
``job_id`` that does not identify a job answered **HTTP 500** (RC1-STO-8).  A server fault
for a question the API can answer is wrong twice over -- the caller gets no code to act on,
and the event ledger gets nothing at all, so "which id did we just reject" is unanswerable.

The contract asserted here, in both directions:

* an unknown / deleted / malformed id is ``404`` with the canonical ``JOB_NOT_FOUND``,
  and a non-text id is a named ``422`` -- nothing of SQLAlchemy's internals, no traceback,
  no absolute path;
* the 404 is **earned**: a job that does exist is *not* answered with it -- it reaches the
  service and comes back refusing by name (``TARGET_LIBRARY_UNRESOLVED`` /
  ``STAGED_FILE_MISSING``), which is the only way to show the guard is not "everything
  rejects";
* a ``KeyError`` raised *below* the not-found check is not laundered into a 404 -- the route
  catches the named exception, so a real internal fault stays an internal fault.

The second half of this file is L3.3-a proper: the commit.  Which Library is authorised to
receive the bytes (:class:`AcquisitionJob`'s recorded ``target_library_id`` and nothing else),
what has to be measured before the job may claim READY, and what the Reader is allowed to
answer from.  Every refusal here is paired with a positive control that runs the *same*
request against a correct record, because a handoff that refuses everything would otherwise
pass every negative assertion below.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import uuid
from pathlib import Path

import pytest
from sqlalchemy import func, select

from hcis.core.enums_ext import AcquisitionState
from hcis.domain.models import Source, SourceVersion
from hcis.domain.models_ext import AcquisitionEvent, AcquisitionJob
from hcis.storage.vault_registry import VaultRegistry
from rc1_harness import (MEDIA_BYTES, MEDIA_SHA, acq_service, api_client,  # noqa: F401
                         fresh_session, gap_with_subject, stub_connectors)
from test_rc1_l32_staging_routing import (l32_libraries,  # noqa: F401  (fixtures, imported)
                                          _execute, _record)

IMPORT_PATH = "/api/acquisition/import"

#: every shape the Owner named, plus the shapes that used to reach SQLAlchemy verbatim
MALFORMED_BUT_PARSEABLE = (
    "not-a-uuid",
    "1%20",
    "' OR 1=1 --",
    "0" * 64,
    "null",
    "None",
    "   ",
    "x" * 512,
    "../../../Windows/System32/config/sam",
)

#: the library identity file -- the one root-level name a vault write must never collide with
MARKER = ".histora-library.json"
#: the marker :class:`SourceVaultService` stamps on a root it is about to file into
VAULT_MARKER = ".hcis_vault_immutable"


@pytest.fixture
def queued_job(api_client, gap_with_subject):
    """A real job the product queued through its own API, with nothing fetched."""
    api_client.post("/api/acquisition/gap-search",
                    json={"gap_id": gap_with_subject, "limit": 5, "providers": ["europeana"]})
    rows = (api_client.get("/api/acquisition/candidates",
                           params={"provider_id": "europeana", "limit": 50})
            .json().get("candidates") or [])
    downloadable = [c for c in rows if c.get("media_url")]
    assert downloadable, f"the stub provider must surface a candidate: {rows[:2]}"
    queued = api_client.post("/api/acquisition/download",
                             json={"candidate_id": downloadable[0]["candidate_id"],
                                   "execute": False})
    assert queued.status_code == 200, queued.text
    body = queued.json()
    assert body.get("job_id"), body
    return body["job_id"]


def _assert_answerable(answered, expected_status: int, expected_code: str, label: str) -> dict:
    """Right code, right shape, and no internal state on show -- for one refusal."""
    assert answered.status_code == expected_status, (
        f"STO_8_WRONG_STATUS[{label}]: expected {expected_status}, got "
        f"{answered.status_code} body={answered.text[:300]}")
    detail = (answered.json() or {}).get("detail")
    assert isinstance(detail, dict), f"STO_8_DETAIL_NOT_STRUCTURED[{label}]: {detail!r}"
    assert detail.get("code") == expected_code, (
        f"STO_8_CODE_MISSING[{label}]: expected {expected_code}, got {detail}")
    text = answered.text
    assert "Traceback" not in text, f"STO_8_TRACEBACK_LEAK[{label}]"
    assert "KeyError" not in text, f"STO_8_INTERNAL_EXCEPTION_NAMED[{label}]"
    assert not re.search(r"[A-Za-z]:[\\/]", text), f"STO_8_ABSOLUTE_PATH_LEAK[{label}]"
    assert ".hcis" not in text, f"STO_8_HOME_PATH_LEAK[{label}]"
    return detail


def test_import_unknown_random_job_id_is_404_job_not_found(api_client):
    answered = api_client.post(IMPORT_PATH, json={"job_id": str(uuid.uuid4())})
    _assert_answerable(answered, 404, "JOB_NOT_FOUND", "unknown-random-uuid4")


def test_import_deleted_job_id_is_404_and_leaves_no_trace_behind(api_client, session,
                                                                queued_job):
    """A well-formed id the product itself created, then lost from the table."""
    row = session.get(AcquisitionJob, queued_job)
    assert row is not None, "STO_8_FIXTURE_INVALID: the API queued no job"
    events_before = len(session.scalars(
        select(AcquisitionEvent).where(AcquisitionEvent.job_id == queued_job)).all())
    session.delete(row)
    session.commit()
    assert session.get(AcquisitionJob, queued_job) is None, "STO_8_ROW_STILL_THERE"

    answered = api_client.post(IMPORT_PATH, json={"job_id": queued_job})
    _assert_answerable(answered, 404, "JOB_NOT_FOUND", "deleted-job-id")
    session.commit()
    after = session.scalars(
        select(AcquisitionEvent).where(AcquisitionEvent.job_id == queued_job)).all()
    assert len(after) == events_before, (
        f"STO_8_REFUSAL_WROTE_EVENTS: {len(after)} != {events_before} -- an unknown job "
        "must not fabricate ledger history")


@pytest.mark.parametrize("job_id", MALFORMED_BUT_PARSEABLE)
def test_import_malformed_but_parseable_job_ids_never_500(api_client, job_id):
    answered = api_client.post(IMPORT_PATH, json={"job_id": job_id})
    label = f"malformed[{job_id[:24]!r}]"
    if answered.status_code == 422:
        _assert_answerable(answered, 422, "JOB_ID_MALFORMED", label)
    else:
        _assert_answerable(answered, 404, "JOB_NOT_FOUND", label)


def test_import_non_string_job_id_is_a_named_422(api_client):
    for value, shape in ((123456, "int"), (1.5, "float"), (True, "bool"),
                         (["job"], "list"), ({"id": "job"}, "dict")):
        answered = api_client.post(IMPORT_PATH, json={"job_id": value})
        detail = _assert_answerable(answered, 422, "JOB_ID_MALFORMED", f"{shape}-id")
        assert detail.get("input_shape") == shape, (
            f"STO_8_SHAPE_NOT_REPORTED[{shape}]: {detail} -- the caller asked which form "
            "was wrong; the type name answers it without echoing the value")
        assert str(value) not in answered.text.replace('"input_shape"', ""), (
            f"STO_8_VALUE_ECHOED[{shape}]")


def test_import_missing_or_empty_job_id_is_still_job_id_required(api_client):
    for body in ({}, {"job_id": ""}, {"job_id": None}):
        answered = api_client.post(IMPORT_PATH, json=body)
        _assert_answerable(answered, 422, "JOB_ID_REQUIRED", f"body={sorted(body)}")


def test_an_existing_job_is_not_answered_with_job_not_found(api_client, queued_job):
    """The positive control that makes the 404s mean something.

    A guard that answers 404 for *every* body would pass all the negative cases above, so
    the same route must reach the service for a job that exists and come back with that
    service's own named refusal.  This job was queued without executing, so what it lacks
    is bytes: the honest answer is ``STAGED_FILE_MISSING`` at 409.  The destination is
    checked after the artifact exists, so §1's NULL-destination refusal needs a job that
    *has* staged bytes and no record -- asserted that way in the §1 tests.
    """
    answered = api_client.post(IMPORT_PATH, json={"job_id": queued_job})
    assert answered.status_code != 404, (
        f"STO_8_LIVE_JOB_404ED: job {queued_job} exists and was answered as missing; "
        f"body={answered.text[:300]}")
    detail = (answered.json() or {}).get("detail") or {}
    assert answered.status_code == 409, f"STO_8_EXISTING_JOB_UNEXPECTED[{answered.status_code}]"
    assert detail.get("code") == "STAGED_FILE_MISSING", (
        f"a live job with no staged bytes must refuse as STAGED_FILE_MISSING, got {detail}")
    row = api_client.get(f"/api/acquisition/jobs/{queued_job}")
    assert row.status_code == 200, row.text
    assert row.json().get("state") == AcquisitionState.QUEUED_DOWNLOAD.value, (
        "a refused import may not move the job's state")


def test_a_keyerror_from_below_the_lookup_is_not_laundered(api_client, acq_service, queued_job,
                                                           monkeypatch):
    """The typed catch, proven from the other side.

    ``except KeyError`` around the whole handoff would turn a ``KeyError`` raised deep in
    the vault write into "that job does not exist" -- a false statement about a job that is
    sitting right there.  The route catches :class:`JobNotFoundError`, so a stray one stays
    the server fault it is.
    """
    def boom(job_id, *a, **k):
        raise KeyError("some_key_inside_the_vault")

    monkeypatch.setattr(acq_service, "import_to_vault_handoff", boom)
    with pytest.raises(KeyError):
        api_client.post(IMPORT_PATH, json={"job_id": queued_job})


def test_import_staged_bytes_absent_refuses_by_name(api_client, session, queued_job):
    """``download_path`` pointing at nothing is a 409 with its own code -- never a 500."""
    row = session.get(AcquisitionJob, queued_job)
    row.download_path = str(Path(str(row.id)) / "never-written.bin")
    row.target_library_id = None
    session.commit()
    answered = api_client.post(IMPORT_PATH, json={"job_id": queued_job})
    detail = _assert_answerable(answered, 409, "STAGED_FILE_MISSING", "no-staged-bytes")
    assert "Traceback" not in answered.text
    assert not re.search(r"[A-Za-z]:[\\/]", answered.text), (
        f"the refusal must not echo an absolute path back: {detail}")


def test_a_recorded_absolute_path_is_not_echoed_back(api_client, session, queued_job):
    """RC1-L33-1 (§3): the *stored* location is the leak, so the refusal must describe it.

    The row already carries a drive-letter path by the time this is asked -- echoing
    ``download_path`` into the body would publish the operator's staging area to anyone who
    can POST, and the same string used to land in ``detail_json``.  The shape answers the
    caller's question; the length says how much was hidden.
    """
    row = session.get(AcquisitionJob, queued_job)
    absolute = "D:\\OperatorStaging\\acquisition_staging\\deadbeef\\raw\\asset.bin"
    row.download_path = absolute
    session.commit()

    answered = api_client.post(IMPORT_PATH, json={"job_id": queued_job})
    detail = _assert_answerable(answered, 409, "STAGED_FILE_MISSING", "absolute-recorded-path")
    assert absolute not in answered.text, "L33_1_ABSOLUTE_PATH_ECHOED"
    assert "OperatorStaging" not in answered.text, (
        f"L33_1_PATH_COMPONENT_LEAKED: {answered.text[:300]}")
    assert detail.get("download_path_shape") == "ABSOLUTE_WITH_DRIVE", (
        f"the refusal has to say what kind of location it refused on: {detail}")
    assert detail.get("download_path_length") == len(absolute), (
        f"the amount hidden must be measurable, not guessed: {detail}")
    assert detail.get("acquisition_job_id") == queued_job, detail


def test_redaction_drops_locations_and_keeps_diagnostics():
    """The scrubber is a measurement, so both sides are asserted on it.

    Over-redaction would be its own defect: a reason that says
    ``<absolute-path-redacted>`` for everything cannot distinguish a missing staged file
    from a mismatched checksum, and the codes below are what the caller acts on.
    """
    from hcis.api.routes.acquisition import _redact_paths

    scrubbed = _redact_paths("no file at D:\\Staging\\a\\raw\\x.bin")
    assert "D:" not in scrubbed, f"drive-letter path survived: {scrubbed}"
    assert "Staging" not in scrubbed, f"path component survived: {scrubbed}"
    assert "redacted" in scrubbed, f"nothing was reported in its place: {scrubbed}"

    posix = _redact_paths("cannot open /home/operator/.hcis/vault/x.bin")
    assert "/home" not in posix and ".hcis" not in posix, posix

    # diagnostics that must survive: codes, digests, and Library-relative layout
    kept = _redact_paths("STAGED_HASH_MISMATCH:" + "a" * 64 + "!=b" + "c" * 63)
    assert "STAGED_HASH_MISMATCH" in kept and "a" * 64 in kept, kept
    relative = _redact_paths("acquisition_staging/6f0c/raw/asset.bin is 12 bytes short")
    assert "acquisition_staging/6f0c/raw/asset.bin" in relative, relative
    unc = _redact_paths("\\\\NAS2\\vault-archive\\item.tif vanished")
    assert "NAS2" not in unc and "vault-archive" not in unc, unc


# =========================================================================== L3.3-a the commit
def _payload_files(root) -> dict:
    """Files under a Library root as ``{relative posix path: sha256}``.

    Byte content, not names: "nothing was written" and "the refusal overwrote something" are
    different claims and a name list cannot tell them apart.
    """
    base = Path(root)
    if not base.is_dir():
        return {}
    return {path.relative_to(base).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(base.rglob("*")) if path.is_file()}


def _vault_files(root) -> list[str]:
    """Only what the vault *filed*: paths under the ``<sha[:2]>/<sha>/`` layout.

    Staging artifacts and the two root-level markers are library metadata or working files,
    not committed originals, so counting them as "vault content" would make a refusal look
    like a write -- and hiding them inside this helper is why the refusal tests below can
    still assert on payload bytes exactly.
    """
    return sorted(rel for rel in _payload_files(root)
                  if len(rel.split("/")) >= 3 and len(rel.split("/")[0]) == 2
                  and len(rel.split("/")[1]) == 64)


@pytest.fixture
def staged_job(api_client, queued_job, l32_libraries):
    """A job whose bytes really are staged inside the recorded Library."""
    _record(api_client, queued_job, l32_libraries["SOURCE_A"].library_id)
    answered = _execute(api_client, queued_job)
    assert answered.status_code == 200, answered.text
    return queued_job


@pytest.fixture
def reader_client_factory(session):
    """The product's byte route, and a way to open it again on another session."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from hcis.api.deps import get_session
    from hcis.api.routes import sources as source_routes

    def _open(with_session=None):
        app = FastAPI()
        app.include_router(source_routes.router)
        target = with_session if with_session is not None else session
        app.dependency_overrides[get_session] = lambda: target
        return TestClient(app)

    return _open


def _import(api_client, job_id: str, **body):
    return api_client.post(IMPORT_PATH, json={"job_id": job_id, **body})


def _refusal(answered, label: str, code: str) -> dict:
    """One named 4xx domain refusal -- §14's whole point, asserted case by case."""
    assert answered.status_code == 409, (
        f"L33_HTTP_SHAPE[{label}]: {code} expected as a named 409, got "
        f"{answered.status_code} body={answered.text[:400]}")
    detail = (answered.json() or {}).get("detail")
    assert isinstance(detail, dict), f"L33_DETAIL_NOT_STRUCTURED[{label}]: {detail!r}"
    assert detail.get("code") == code, (
        f"L33_CODE[{label}]: expected {code}, got {detail.get('code')!r} -- {detail}")
    assert "Traceback" not in answered.text, f"L33_TRACEBACK[{label}]"
    return detail


# ------------------------------------------------------------------ §16 A: conflict decides first
def test_body_target_and_matching_vault_root_still_conflict_when_the_record_disagrees(
        api_client, session, staged_job, l32_libraries):
    """Owner §16 A, literally: record=A, body target=B, body vault_root=A.

    The vault root agreeing with the record is *not* a vote.  Two fields in one body cannot
    outvote the persisted destination, and a disagreement that also names a path must not be
    reported as a vault-root problem -- the conflict is checked before any path is read.
    """
    a, b = l32_libraries["SOURCE_A"], l32_libraries["SOURCE_B"]
    before_a, before_b = _payload_files(a.root_path), _payload_files(b.root_path)
    answered = _import(api_client, staged_job, target_library_id=b.library_id,
                       vault_root=str(Path(a.root_path)))
    detail = _refusal(answered, "16A", "TARGET_LIBRARY_CONFLICT")
    assert detail["persisted_target_library_id"] == a.library_id, detail
    assert detail["requested_target_library_id"] == b.library_id, detail
    assert "vault_root_shape" not in detail, (
        f"the conflict is decided before any path is consulted: {detail}")
    assert _payload_files(a.root_path) == before_a, "a conflict must write nothing at A"
    assert _payload_files(b.root_path) == before_b, "a conflict must write nothing at B"
    row = session.get(AcquisitionJob, staged_job)
    assert row.target_library_id == a.library_id, "a conflict must not re-point the record"
    assert row.imported_source_version_id is None, row.imported_source_version_id
    assert row.state != AcquisitionState.READY.value, row.state
    # positive control: the same request, agreeing with the record, commits
    accepted = _import(api_client, staged_job, target_library_id=a.library_id,
                       vault_root=str(Path(a.root_path)))
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "IMPORTED", accepted.json()
    assert accepted.json()["destination"]["library_id"] == a.library_id


# ---------------------------------------------------------- §16 F: NULL is never bootstrapped
def test_a_body_target_cannot_assign_a_destination_the_record_lacks(api_client, session,
                                                                   staged_job, l32_libraries):
    """§16 F: with the record empty, the body's id is consistency input, not an assignment.

    Clearing the record is a state a deployment can reach (an operator edit, a future reroute
    operation); the contract under test is that the import then refuses *as a destination
    problem* and never as an excuse to write into whichever library the caller named.
    Assignment stays the L3.1 operation, and the positive control shows that.
    """
    a, b = l32_libraries["SOURCE_A"], l32_libraries["SOURCE_B"]
    row = session.get(AcquisitionJob, staged_job)
    row.target_library_id = None
    session.commit()
    before_a = _payload_files(a.root_path)

    answered = _import(api_client, staged_job, target_library_id=b.library_id)
    detail = _refusal(answered, "16F", "TARGET_LIBRARY_UNRESOLVED")
    assert detail["target_named_by_caller"] is True, detail
    assert detail["assignment_is_a_separate_operation"] == "POST /jobs/{id}/target", detail
    assert detail["effect"] == "NOTHING_WRITTEN", detail
    assert session.get(AcquisitionJob, staged_job).target_library_id is None, (
        "L33_F_BODY_ASSIGNED: the body wrote the destination §2 reserves for the L3.1 operation")
    assert _payload_files(a.root_path) == before_a, (
        "A may not receive a commit it is no longer recorded for")
    assert _vault_files(b.root_path) == [], f"B received vault bytes: {_vault_files(b.root_path)}"

    # positive control: the L3.1 operation alone unlocks exactly this import
    _record(api_client, staged_job, a.library_id)
    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["destination"]["library_id"] == a.library_id


# ------------------------------------------------------------- §16 B: cross-library same blob
def test_a_digest_already_held_elsewhere_still_materializes_in_the_recorded_target(
        api_client, session, staged_job, l32_libraries, fresh_session, tmp_path):
    """§8 case B / §16 B: an explicit destination wins over a global byte-dedup shortcut.

    The same bytes are ingested into SOURCE_B first, through the vault, so a PhysicalLocation
    for the digest already exists *somewhere else* by the time the recorded destination is
    consulted.  One digest stays one ContentBlob, and SOURCE_A still gains its own location
    and its own copy.  Silent substitution looks exactly like success unless the target's
    filesystem is measured, so it is measured -- and the two imports must stay two Sources,
    because §7 forbids merging logical documents by SHA.
    """
    from hcis.domain.models_ext import ContentBlob, ContentBlobLocation
    from hcis.services.source_vault import SourceVaultService

    a, b = l32_libraries["SOURCE_A"], l32_libraries["SOURCE_B"]
    staged = Path(str(session.get(AcquisitionJob, staged_job).download_path))
    # the seed is copied out of every Library first: ingesting a file that itself lives in a
    # registered Library would make the vault record *that* copy as a location too, and the
    # measurement below ("before the handoff, exactly one library held the digest") would
    # then be counting the fixture rather than the product.
    outside = tmp_path / "outside_any_library"
    outside.mkdir(parents=True, exist_ok=True)
    seed = outside / "seed-for-B.bin"
    seed.write_bytes(staged.read_bytes())
    SourceVaultService(session, Path(str(b.root_path))).ingest(seed, title="same bytes, B first")
    session.commit()

    registry = VaultRegistry(session)
    held_before = registry.resolve_readable(sha256=MEDIA_SHA)
    assert held_before["status"] == "ONLINE", held_before
    assert held_before["library_id"] == b.library_id, "the seed must be held by B"
    blob_id = held_before["blob_id"]
    locations_before = session.scalars(select(ContentBlobLocation)
                                       .where(ContentBlobLocation.blob_id == blob_id)).all()
    assert len(locations_before) == 1, [loc.library_id for loc in locations_before]
    sources_before = session.scalar(select(func.count()).select_from(Source))

    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, accepted.text
    outcome = accepted.json()
    assert outcome["status"] == "IMPORTED", outcome
    assert outcome["readiness"]["ready"] is True, outcome["readiness"]
    assert outcome["destination"]["library_id"] == a.library_id
    evidence = outcome["readiness"]["evidence"]
    assert evidence["blob_id"] == blob_id, (
        f"the digest minted a second ContentBlob: {blob_id} -> {evidence['blob_id']}")
    assert evidence["target_library_id"] == a.library_id, evidence
    assert evidence["final_sha256"] == MEDIA_SHA and evidence["final_size"] == len(MEDIA_BYTES)

    assert session.scalar(select(func.count()).select_from(ContentBlob)
                          .where(ContentBlob.sha256 == MEDIA_SHA)) == 1, (
        "L33_B_SECOND_BLOB: byte equality created a second blob identity")
    rows_after = session.scalars(select(ContentBlobLocation)
                                 .where(ContentBlobLocation.blob_id == blob_id)).all()
    # every count below is derived from the copies that physically exist, never remembered
    digest_prefix = f"{MEDIA_SHA[:2]}/{MEDIA_SHA}/"
    disk = _canonical_copies_on_disk({"A": a, "B": b}, MEDIA_SHA)
    by_library = {}
    for row in rows_after:
        by_library.setdefault(row.library_id, []).append(
            str(row.relative_path).replace("\\", "/"))
    assert sorted(by_library) == sorted({a.library_id, b.library_id}), by_library
    assert by_library[a.library_id] == disk["A"], (by_library, disk)
    assert by_library[b.library_id] == disk["B"], (by_library, disk)
    assert len(rows_after) == sum(len(paths) for paths in disk.values()), (
        [(row.library_id, row.relative_path) for row in rows_after], disk)
    # RC1-L33-5: a row that is not digest-shaped is a scratch pointer wearing an original's
    # standing, which is the defect this round removes rather than re-describes
    assert all(path.startswith(digest_prefix)
               for paths in by_library.values() for path in paths), (
        f"STAGING_RECORDED_AS_LOCATION: {by_library}")
    for row in rows_after:
        library = a if row.library_id == a.library_id else b
        placed = Path(str(library.root_path)) / row.relative_path
        assert placed.is_file(), f"location row points at nothing: {placed}"
        assert hashlib.sha256(placed.read_bytes()).hexdigest() == MEDIA_SHA
    assert session.scalar(select(func.count()).select_from(Source)) == sources_before + 1, (
        "L33_B_SOURCES_MERGED_BY_SHA: two documents folded into one Source by byte equality")

    reopened = fresh_session()
    try:
        version = reopened.get(SourceVersion, outcome["source_version_id"])
        path, read_evidence = VaultRegistry(reopened).bytes_path(version)
        assert read_evidence["resolved_via"] == "BLOB_LOCATION", read_evidence
        assert read_evidence["sha256"] == MEDIA_SHA, read_evidence
        assert read_evidence["location_count"] == len(rows_after), read_evidence
        assert hashlib.sha256(path.read_bytes()).hexdigest() == MEDIA_SHA
    finally:
        reopened.close()


# ------------------------------------------------------------- §8 C / §9 immutable originals
def test_the_same_filename_with_different_bytes_never_overwrites_an_original(
        api_client, session, staged_job, l32_libraries):
    """§9: an original that is already there wins, and the refusal is named.

    Built the way a corrupted vault actually looks: the content-addressed directory for the
    incoming digest already holds a file of the *same name* whose bytes differ.  The vault
    refuses -- that is its L2 job -- and what is under test here is that the acquisition layer
    turns that into a named 409, leaves the original byte for byte, keeps the digest and the
    artifact name in the answer without an absolute path, and does not mark READY.
    """
    from hcis.domain.models_ext import ContentBlob

    row = session.get(AcquisitionJob, staged_job)
    staged = Path(str(row.download_path))
    incoming_sha = hashlib.sha256(staged.read_bytes()).hexdigest()
    a = l32_libraries["SOURCE_A"]
    canonical = Path(str(a.root_path)) / incoming_sha[:2] / incoming_sha / staged.name
    canonical.parent.mkdir(parents=True, exist_ok=True)
    original = b"THE ORIGINAL ARTIFACT, NOT THE STAGED ONE"
    canonical.write_bytes(original)
    before = _payload_files(a.root_path)
    directories_before = sorted(p.name for p in Path(str(a.root_path)).iterdir() if p.is_dir())
    before_vault = _vault_files(a.root_path)
    assert before_vault == [f"{incoming_sha[:2]}/{incoming_sha}/{canonical.name}"], before_vault

    answered = _import(api_client, staged_job)
    detail = _refusal(answered, "9", "VAULT_ORIGINAL_IMMUTABLE")
    assert detail["sha256_measured"] == incoming_sha, detail
    assert detail["target_library_id"] == a.library_id, detail
    assert detail["effect"] == "NOTHING_WRITTEN", detail
    assert str(canonical) not in answered.text, "the refusal echoed an absolute path"
    assert canonical.read_bytes() == original, "an original was overwritten"
    # RC1-L33-4, fixed in L3.3-a.1: a refusal may not touch the final vault at all.  The
    # vault used to stamp its root marker and create the digest directory two steps before
    # discovering the collision, so the refused import left a file behind; now the file set
    # is compared exactly, and the directory listing is compared by name as well.
    after = _payload_files(a.root_path)
    assert after == before, (
        f"RC1-L33-4_REFUSAL_MUTATED_THE_DESTINATION: added={set(after) - set(before)} "
        f"removed={set(before) - set(after)} changed={[k for k in set(after) & set(before) if after[k] != before[k]]}")
    assert VAULT_MARKER not in after, "the refusal created the vault root marker"
    assert _vault_files(a.root_path) == before_vault, (
        f"the refusal filed or removed content: {before_vault} -> {_vault_files(a.root_path)}")
    directories_after = sorted(p.name for p in Path(str(a.root_path)).iterdir() if p.is_dir())
    assert directories_after == directories_before, (
        f"the refusal created a digest directory: {directories_before} -> {directories_after}")
    assert session.scalar(select(func.count()).select_from(ContentBlob)
                          .where(ContentBlob.sha256 == incoming_sha)) == 0, (
        "the refusal minted a canonical blob for bytes it rejected")
    refreshed = session.get(AcquisitionJob, staged_job)
    assert refreshed.state != AcquisitionState.READY.value, refreshed.state
    assert refreshed.imported_source_version_id is None
    # positive control: the same name in a free digest directory imports cleanly, and the
    # marker plus the content-addressed layout are created exactly as a vault should
    canonical.unlink()
    canonical.parent.rmdir()
    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["readiness"]["ready"] is True, accepted.json()["readiness"]
    assert canonical.read_bytes() == staged.read_bytes(), "the committed copy is not the payload"
    assert (Path(str(a.root_path)) / VAULT_MARKER).is_file(), (
        "L33_4_MARKER_NEVER_WRITTEN: a successful commit must still stamp the vault root")


# ------------------------------------------------------------------- §16 D: unreachable root
@pytest.mark.parametrize("status,expected", (
    ("OFFLINE", "TARGET_LIBRARY_OFFLINE"),
    ("UNAVAILABLE", "TARGET_LIBRARY_UNAVAILABLE"),
    ("ONLINE", "TARGET_LIBRARY_DETACHED"),
    ("DEGRADED", "TARGET_LIBRARY_UNAVAILABLE"),
))
def test_an_unreachable_root_is_never_an_identity_problem(api_client, session, acq_service,
                                                          staged_job, l32_libraries,
                                                          status, expected):
    """§4's four-way map measured through the product, and §16 D's negative half.

    The staged artifact is moved to the service's own staging root first, which is not a
    contrivance: ``HCIS_ACQUISITION_STAGING`` exists precisely so a deployment can stage on a
    volume of its own.  With the bytes safe elsewhere and the recorded Library's root gone,
    the marker cannot be read *because the disk is not there* -- so the answer must not be
    IDENTITY_MISMATCH, and the status the registry carries has to survive in the detail.
    """
    row = session.get(AcquisitionJob, staged_job)
    a = l32_libraries["SOURCE_A"]
    staging_dir = acq_service.staging_root / staged_job
    staging_dir.mkdir(parents=True, exist_ok=True)
    artifact = staging_dir / "asset.bin"
    shutil.move(str(row.download_path), str(artifact))
    row.download_path = str(artifact)
    session.commit()
    l32_libraries["registry"].set_status(a.library_id, status, reason="rc1-l33-a-evidence")
    root = Path(str(a.root_path))
    assert (root / MARKER).is_file(), "the fixture library must have a marker to lose"
    shutil.rmtree(root)

    answered = _import(api_client, staged_job)
    detail = _refusal(answered, f"16D[{status}]", expected)
    assert detail["resolver_code"] == "LIBRARY_UNAVAILABLE", detail
    assert "IDENTITY" not in detail["code"] and "IDENTITY" not in detail["resolver_code"], detail
    assert detail["registry_status"] == status, (
        f"the offline/degraded fact has to survive in the structured detail: {detail}")
    assert detail["target_library_id"] == a.library_id, detail
    assert _vault_files(root) == [], "an unreachable destination must not have been written to"
    refreshed = session.get(AcquisitionJob, staged_job)
    assert refreshed.state != AcquisitionState.READY.value, refreshed.state
    # an unmounted drive is not a licence to forget the operator's choice
    assert refreshed.target_library_id == a.library_id
    assert artifact.is_file(), "the staged bytes the refusal needed to see must stay put"


def test_a_reachable_root_with_the_wrong_marker_is_an_identity_refusal(api_client, session,
                                                                       staged_job, l32_libraries):
    """§16 E: the mirror case of D -- here the disk *can* answer, and it disagrees.

    Root reachable + a marker naming another library is an identity refusal, fail closed,
    nothing written.  D and E together are what makes §4's order meaningful: each fault is
    reported as itself and never as the other.
    """
    a = l32_libraries["SOURCE_A"]
    marker = Path(str(a.root_path)) / MARKER
    payload = json.loads(marker.read_text(encoding="utf-8"))
    payload["library_id"] = "lib-somebody-elses-drive"
    marker.write_text(json.dumps(payload), encoding="utf-8")
    before = _payload_files(a.root_path)

    answered = _import(api_client, staged_job)
    detail = _refusal(answered, "16E", "TARGET_LIBRARY_IDENTITY_MISMATCH")
    assert detail["resolver_code"] == "LIBRARY_IDENTITY_MISMATCH", detail
    assert detail["registry_status"] == "ONLINE", detail
    assert _payload_files(a.root_path) == before, "an identity refusal wrote into the library"
    assert _vault_files(a.root_path) == [], (
        f"only the marker was there before this request; the refusal added "
        f"{_vault_files(a.root_path)}")
    assert session.get(AcquisitionJob, staged_job).state != AcquisitionState.READY.value
    # positive control: put the true marker back and the same job commits into the same Library
    restored = json.loads(marker.read_text(encoding="utf-8"))
    restored["library_id"] = a.library_id
    marker.write_text(json.dumps(restored), encoding="utf-8")
    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["destination"]["library_id"] == a.library_id
    assert _vault_files(a.root_path), "the positive control wrote no vault content"


# ------------------------------------------------------------------------ §12 staging is not proof
def test_deleting_the_staged_artifact_after_the_commit_leaves_the_reader_untouched(
        api_client, session, staged_job, l32_libraries, reader_client_factory):
    """§12: the decisive staging test -- remove the artifact, keep the answer.

    The Reader is asked through the HTTP route, and the staged path is then deleted and, in
    the second half, silently rewritten with different bytes of the same length.  If any
    reader still walked back to staging, the first half would fail to serve and the second
    would serve a forgery.
    """
    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, accepted.text
    outcome = accepted.json()
    version_id = outcome["source_version_id"]
    reader = reader_client_factory()
    first = reader.get(f"/api/sources/versions/{version_id}/content")
    assert first.status_code == 200, first.text
    assert first.content == MEDIA_BYTES, "the reader did not serve the ingested bytes"

    staged = Path(str(session.get(AcquisitionJob, staged_job).download_path))
    staged.unlink()
    again = reader.get(f"/api/sources/versions/{version_id}/content")
    assert again.status_code == 200, again.text
    assert again.content == MEDIA_BYTES, "the Reader depended on a staged artifact that is gone"
    assert not staged.exists(), "the premise this test rests on must stay true"

    staged.parent.mkdir(parents=True, exist_ok=True)
    staged.write_bytes(b"X" * len(MEDIA_BYTES))
    tampered = reader.get(f"/api/sources/versions/{version_id}/content")
    assert tampered.status_code == 200, tampered.text
    assert tampered.content == MEDIA_BYTES, "the Reader served the tampered staging bytes"
    assert hashlib.sha256(staged.read_bytes()).hexdigest() != MEDIA_SHA

    path, evidence = VaultRegistry(session).bytes_path(session.get(SourceVersion, version_id))
    assert evidence["resolved_via"] == "BLOB_LOCATION", evidence
    assert str(path) != str(staged), evidence
    assert hashlib.sha256(path.read_bytes()).hexdigest() == MEDIA_SHA
    assert len(path.read_bytes()) == len(MEDIA_BYTES)


# ------------------------------------------------------------------------------ §13 root move
def test_a_moved_library_root_still_answers_the_same_bytes_with_no_row_rewrite(
        api_client, session, staged_job, l32_libraries, reader_client_factory, tmp_path,
        fresh_session):
    """§13: move the Library, update the registry, read again -- through a *fresh* session.

    No Source / SourceVersion / Acquisition / location row may need a path rewrite for the
    Reader to keep answering: the identity is the library id, and a root is a property of the
    registry.  The read after the move is served by a second session opened on the same
    database file, which is the in-process form of "restart the product".
    """
    from hcis.domain.models_ext import ContentBlobLocation

    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, accepted.text
    outcome = accepted.json()
    version_id = outcome["source_version_id"]
    a = l32_libraries["SOURCE_A"]
    before_root = Path(str(a.root_path))
    job_row = session.get(AcquisitionJob, staged_job)
    version = session.get(SourceVersion, version_id)
    before = {
        "version_immutable_path": version.immutable_path,
        "job_download_path": job_row.download_path,
        "job_target_library_id": job_row.target_library_id,
        "locations": sorted((loc.library_id, loc.relative_path) for loc in
                            session.scalars(select(ContentBlobLocation)).all()),
    }

    moved = tmp_path / "relocated" / "SOURCE_A"
    shutil.move(str(Path(str(a.root_path))), str(moved))
    l32_libraries["registry"].update_root(a.library_id, moved)

    reopened = fresh_session()
    try:
        reader = reader_client_factory(reopened)
        answered = reader.get(f"/api/sources/versions/{version_id}/content")
        assert answered.status_code == 200, answered.text
        assert answered.content == MEDIA_BYTES, "the moved library did not serve its own bytes"
        assert hashlib.sha256(answered.content).hexdigest() == MEDIA_SHA
        assert len(answered.content) == len(MEDIA_BYTES)

        fresh_version = reopened.get(SourceVersion, version_id)
        assert fresh_version.sha256 == MEDIA_SHA
        fresh_job = reopened.get(AcquisitionJob, staged_job)
        assert fresh_job.state == AcquisitionState.READY.value, fresh_job.state
        after = {
            "version_immutable_path": fresh_version.immutable_path,
            "job_download_path": fresh_job.download_path,
            "job_target_library_id": fresh_job.target_library_id,
            "locations": sorted((loc.library_id, loc.relative_path) for loc in
                                reopened.scalars(select(ContentBlobLocation)).all()),
        }
        assert after == before, f"a root move rewrote identity rows: {before} -> {after}"
        # and the bytes really are at the new place, not at the old recorded one
        relative = [rel for lib, rel in after["locations"] if lib == a.library_id
                    and rel.replace("\\", "/").startswith(f"{MEDIA_SHA[:2]}/{MEDIA_SHA}/")]
        assert len(relative) == 1, after["locations"]
        assert (moved / relative[0]).is_file(), (
            f"the location row points outside the moved root: {relative[0]}")
        assert Path(str(l32_libraries["registry"].get(a.library_id).root_path)).resolve() \
            == moved.resolve(), "the registry row did not follow the move"
        assert not before_root.exists(), (
            "the old location is gone, so answering at all proves the registry was consulted")
    finally:
        reopened.close()


# ---------------------------------------------------------------------------- §11 the READY gate
def test_ready_is_withheld_when_the_target_location_points_at_nothing(api_client, session,
                                                                     acq_service, staged_job,
                                                                     l32_libraries, tmp_path):
    """§11 clauses 3/7/8/9, in the two shapes a missing original actually takes.

    The corruption is the one a deployment produces by itself: a file deleted from a Library
    by hand, a half-synced drive.  Which answer is correct depends on whether *anywhere*
    still holds those bytes, and the gate distinguishes the two -- with no readable copy at
    all the registry cannot resolve the version, so the reason is BYTES_UNRESOLVED; with a
    readable copy in another Library the registry resolves (the bytes are the bytes) while
    the recorded destination is still empty, so the reason is FINAL_BYTES_ABSENT and the
    answer says plainly that the reader would have served somebody else's copy.  Restoring
    the file is the positive control on the same call, so neither half is just "a broken
    input is refused".
    """
    from hcis.services.source_vault import SourceVaultService

    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, accepted.text
    outcome = accepted.json()
    evidence = outcome["readiness"]["evidence"]
    a = l32_libraries["SOURCE_A"]
    row = session.get(AcquisitionJob, staged_job)
    placed = Path(str(a.root_path)) / evidence["final_relative_path"]
    assert placed.is_file(), placed

    def gate():
        return acq_service.commit_readiness(
            version_id=outcome["source_version_id"], expected_sha256=MEDIA_SHA,
            expected_size=len(MEDIA_BYTES), target_library_id=a.library_id,
            staged_path=Path(str(row.download_path)), registry=VaultRegistry(session))

    placed.unlink()
    alone = gate()
    assert alone["ready"] is False, alone
    assert alone["reasons"] == ["BYTES_UNRESOLVED:CONTENT_OFFLINE"], alone

    # the same digest, readable somewhere else: the destination is still the question
    elsewhere = tmp_path / "seed_read_by_nobody"
    elsewhere.mkdir(parents=True, exist_ok=True)
    seed = elsewhere / "open1.jpg"
    seed.write_bytes(MEDIA_BYTES)
    SourceVaultService(session, Path(str(l32_libraries["SOURCE_B"].root_path))).ingest(
        seed, title="same bytes, another Library")
    session.commit()
    refused = gate()
    assert refused["ready"] is False, refused
    assert "FINAL_BYTES_ABSENT" in refused["reasons"], refused["reasons"]
    assert refused["evidence"]["staged_path_used_as_authority"] is False, refused["evidence"]
    assert refused["evidence"]["reader_pick_library_id"] == \
        l32_libraries["SOURCE_B"].library_id, refused["evidence"]
    assert refused["evidence"].get("reader_pick_is_not_the_target_library"), refused["evidence"]

    placed.write_bytes(MEDIA_BYTES)
    restored = gate()
    assert restored["ready"] is True, restored


def test_a_staged_artifact_alone_can_never_satisfy_the_ready_gate(session, acq_service,
                                                                   staged_job):
    """§11's last sentence, measured: "a file existing in staging is NEVER sufficient"."""
    row = session.get(AcquisitionJob, staged_job)
    staged = Path(str(row.download_path))
    assert staged.is_file(), "the premise: the bytes exist, in staging"
    gate = acq_service.commit_readiness(
        version_id=str(uuid.uuid4()), expected_sha256=MEDIA_SHA,
        expected_size=len(MEDIA_BYTES), target_library_id=row.target_library_id,
        staged_path=staged, registry=VaultRegistry(session))
    assert gate["ready"] is False, gate
    assert gate["reasons"] == ["SOURCE_VERSION_ROW_MISSING"], gate["reasons"]
    assert gate["evidence"] == {}, "a refused gate must not publish an evidence trail it did not earn"


def test_a_location_row_pointing_at_the_staging_copy_is_not_an_original(api_client, session,
                                                                      acq_service, staged_job,
                                                                      l32_libraries):
    """RC1-L33-5, both halves: staging is never a location, and the gate still says so.

    The fix is at the writer: acquisition hands its staged artifact to the vault with
    ``register_incoming_location=False``, so after a successful handoff the blob's locations
    are exactly the final Library-backed copies -- measured against the disk here, not against
    a remembered count.  The gate keeps its own clause, because a ledger row can still be
    pointed at scratch by any other route: with only the staging path left in the target,
    readiness must refuse and name the path it refused to accept, and putting the canonical
    row back is the positive control on the same call.
    """
    from hcis.domain.models_ext import ContentBlobLocation

    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, accepted.text
    outcome = accepted.json()
    evidence = outcome["readiness"]["evidence"]
    a = l32_libraries["SOURCE_A"]
    row = session.get(AcquisitionJob, staged_job)
    staged = Path(str(row.download_path))
    staging_relative = staged.relative_to(Path(str(a.root_path))).as_posix()
    honest_relative = evidence["final_relative_path"]
    canonical_id = evidence["location_id"]

    # ---- the invariant this round installs: locations == the physical canonical copies
    rows = session.scalars(select(ContentBlobLocation)
                           .where(ContentBlobLocation.blob_id == evidence["blob_id"])).all()
    assert [str(r.relative_path).replace("\\", "/") for r in rows] == [honest_relative], (
        f"RC1-L33-5_STAGING_ROW_PRESENT: {[(r.library_id, r.relative_path) for r in rows]}")
    assert all(staging_relative != str(r.relative_path).replace("\\", "/") for r in rows)
    assert evidence["target_library_location_count"] == 1, evidence
    assert evidence["canonical_location_count"] == 1, evidence
    assert evidence["non_canonical_target_locations"] == [], evidence
    assert evidence["location_count"] == len(rows), evidence

    location = session.get(ContentBlobLocation, canonical_id)
    assert location is not None and location.relative_path == honest_relative
    location.relative_path = staging_relative
    session.commit()

    def gate():
        return acq_service.commit_readiness(
            version_id=outcome["source_version_id"], expected_sha256=MEDIA_SHA,
            expected_size=len(MEDIA_BYTES), target_library_id=a.library_id,
            staged_path=staged, registry=VaultRegistry(session))

    refused = gate()
    assert refused["ready"] is False, refused
    assert "NO_CANONICAL_LOCATION_IN_TARGET_LIBRARY" in refused["reasons"], refused["reasons"]
    assert refused["evidence"]["target_library_location_count"] == 1, refused["evidence"]
    assert staging_relative in refused["evidence"]["non_canonical_target_locations"], refused
    assert "final_relative_path" not in refused["evidence"], refused["evidence"]

    # positive control: put the canonical row back through the registry's own operation
    session.delete(location)
    session.commit()
    VaultRegistry(session).add_location(blob_id=evidence["blob_id"], library_id=a.library_id,
                                        relative_path=honest_relative)
    session.commit()
    restored = gate()
    assert restored["ready"] is True, restored
    assert restored["evidence"]["final_relative_path"] == honest_relative, restored["evidence"]


def test_an_import_whose_staged_artifact_is_the_canonical_file_is_not_ready(api_client, session,
                                                                           staged_job,
                                                                           l32_libraries):
    """§11/§12: if the "original" and the staged artifact are the same file, nothing was promoted.

    Reachable shape (constructed here as a *first* attempt, so no retry semantics are needed
    to reach it): the recorded download path already sits in the vault's content-addressed
    slot -- an adopt-in-place, a hand-placed file, or a previous partial promote.  The bytes
    match, every identity clause passes, and only the comparison against staging can stop
    READY, which is the case where a green state would otherwise mean "the scratch file was
    ingested into itself".
    """
    row = session.get(AcquisitionJob, staged_job)
    staged = Path(str(row.download_path))
    payload = staged.read_bytes()
    a = l32_libraries["SOURCE_A"]
    canonical = Path(str(a.root_path)) / MEDIA_SHA[:2] / MEDIA_SHA / staged.name
    canonical.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(staged), str(canonical))
    row.download_path = str(canonical)
    session.commit()

    answered = _import(api_client, staged_job)
    detail = _refusal(answered, "12-same-file", "VAULT_COMMIT_NOT_READY")
    assert "FINAL_BYTES_ARE_THE_STAGED_FILE" in detail["reasons"], detail
    assert detail["effect"] == "READY_WITHHELD", detail
    refreshed = session.get(AcquisitionJob, staged_job)
    assert refreshed.state != AcquisitionState.READY.value, refreshed.state
    assert canonical.read_bytes() == payload, "a refused import altered the file it refused"

    # positive control: the same bytes recorded where staging puts them commit normally
    shutil.move(str(canonical), str(staged))
    row = session.get(AcquisitionJob, staged_job)
    row.download_path = str(staged)
    session.commit()
    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, accepted.text
    evidence = accepted.json()["readiness"]["evidence"]
    assert evidence["staged_path_used_as_authority"] is False, evidence
    assert evidence["final_relative_path"] == (f"{MEDIA_SHA[:2]}/{MEDIA_SHA}/{staged.name}")
    assert accepted.json()["acquisition_state"] == AcquisitionState.READY.value


def test_bytes_under_the_staging_root_are_never_a_final_copy(session, api_client, acq_service,
                                                             queued_job, l32_libraries):
    """§11, from the other side: a Library whose root sits inside the staging area.

    A deployment can be misconfigured that way (an operator registers the staging volume as a
    library), and then every "immutable original" would live under the directory the pipeline
    treats as scratch.  The gate has to see that and withhold READY, and the very same job
    aimed at an ordinary Library must succeed -- which is what makes this a measurement of the
    clause rather than of the fixture.
    """
    from hcis.storage.libraries import LibraryRegistry

    trapped_root = acq_service.staging_root / "library_in_staging"
    trapped = LibraryRegistry(session).register(root=trapped_root, name="误配库",
                                                library_type="SOURCE")
    _record(api_client, queued_job, trapped.library_id)
    answered = _execute(api_client, queued_job)
    assert answered.status_code == 200, answered.text

    refused = _import(api_client, queued_job)
    detail = _refusal(refused, "11-staging-root", "VAULT_COMMIT_NOT_READY")
    assert "FINAL_BYTES_LIVE_INSIDE_STAGING_ROOT" in detail["reasons"], detail
    assert _vault_files(trapped_root), "the premise: bytes really did land under the staging root"
    assert session.get(AcquisitionJob, queued_job).state != AcquisitionState.READY.value

    # positive control: a second job, same candidate, same code path, aimed at a library that
    # is not inside the staging area -- so what stopped the first one is the clause, not the fixture
    candidate_id = session.get(AcquisitionJob, queued_job).candidate_id
    second = api_client.post("/api/acquisition/download",
                             json={"candidate_id": candidate_id, "execute": False}).json()
    job2 = second["job_id"]
    assert job2 != queued_job, second
    _record(api_client, job2, l32_libraries["SOURCE_B"].library_id)
    staged2 = _execute(api_client, job2)
    assert staged2.status_code == 200, staged2.text
    accepted = _import(api_client, job2)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["readiness"]["ready"] is True, accepted.json()["readiness"]
    assert accepted.json()["destination"]["library_id"] == \
        l32_libraries["SOURCE_B"].library_id


# --------------------------------------------------------------------------- §6 byte identity
@pytest.mark.parametrize("field", ("expected_size", "bytes_downloaded"))
def test_a_staged_size_that_disagrees_with_the_record_is_named_and_writes_nothing(
        api_client, session, staged_job, l32_libraries, field):
    """§6/§14: the size clause has its own code, and it stops before the vault is opened.

    Both records of "how long this should be" are measured, because they are written by
    different steps (the candidate's advertised length and the connector's own count) and a
    handoff that only trusted one would keep writing on a truncated download.
    """
    a = l32_libraries["SOURCE_A"]
    row = session.get(AcquisitionJob, staged_job)
    original = getattr(row, field)
    setattr(row, field, int(original) - 1)
    session.commit()
    before = _payload_files(a.root_path)

    answered = _import(api_client, staged_job)
    detail = _refusal(answered, f"6-size[{field}]", "STAGED_SIZE_MISMATCH")
    assert detail["which"] == field, detail
    assert detail["size_measured"] == len(MEDIA_BYTES), detail
    assert detail["expected_size"] == len(MEDIA_BYTES) - 1, detail
    assert "authoritative_sha256" not in detail, (
        f"a refusal must not publish an identity it refused to accept: {detail}")
    assert _payload_files(a.root_path) == before, "a size refusal wrote into the destination"
    assert session.get(AcquisitionJob, staged_job).state != AcquisitionState.READY.value

    setattr(session.get(AcquisitionJob, staged_job), field, original)
    session.commit()
    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["status"] == "IMPORTED", accepted.json()


def test_a_provider_that_supplied_no_checksum_is_not_a_refusal(api_client, session,
                                                               staged_job, l32_libraries):
    """§6: absence of a provider digest must not reject the bytes -- the measured digest wins.

    Refusing here would make every provider without a checksum unusable, and inventing an
    expected value from the filename or the URL would be the identity forgery §6 forbids.  So
    the measured SHA-256 has to *become* the ContentBlob identity, byte for byte.
    """
    from hcis.domain.models_ext import ContentBlob

    row = session.get(AcquisitionJob, staged_job)
    row.checksum = None
    row.expected_size = None
    session.commit()

    accepted = _import(api_client, staged_job)
    assert accepted.status_code == 200, accepted.text
    outcome = accepted.json()
    identity = outcome["byte_identity"]
    assert identity["provider_checksum_present"] is False, identity
    assert identity["expected_size_present"] is False, identity
    assert identity["sha256_measured"] == MEDIA_SHA, identity
    assert identity["authoritative_sha256"] == MEDIA_SHA, identity
    assert outcome["sha256"] == MEDIA_SHA
    blob = session.scalar(select(ContentBlob).where(ContentBlob.sha256 == MEDIA_SHA))
    assert blob is not None and blob.sha256 == MEDIA_SHA, "no blob for the measured digest"
    assert int(blob.byte_size) == len(MEDIA_BYTES), blob.byte_size
    assert outcome["readiness"]["ready"] is True, outcome["readiness"]
    # and no filename, URL or title was used as an identity anywhere in the answer
    assert row.candidate_id and outcome["handoff"]["sha256"] == MEDIA_SHA


# ---------------------------------------------------------------------- §14 one HTTP semantics
def _status_refusal_returns(source: str) -> int:
    """Count the 200-shaped refusals this function can still return."""
    return len([line for line in source.splitlines()
                if '"status"' in line and "HANDOFF_REFUSED" in line])


def test_a_domain_refusal_is_never_delivered_as_http_200(api_client, session, queued_job,
                                                         l32_libraries, tmp_path):
    """§14, both directions: the response shape, and a guard that can see the old shape.

    ``HTTP 200 + {"status": "HANDOFF_REFUSED"}`` and a named 4xx are the same domain answer
    wearing two uniforms, and a client that checks only the status code files a refusal as a
    success.  The static half reads the handoff's own source and is calibrated against a copy
    of the offence, so a scanner that can no longer see it cannot report a pass; the
    behavioural half drives one refusal at the earliest boundary and confirms the success path
    is still the only thing that answers 200.  Every other refusal family in this file goes
    through :func:`_refusal`, which requires 409 plus the exact code.
    """
    import inspect

    from hcis.acquisition.service import AcquisitionService

    handoff = inspect.getsource(AcquisitionService.import_to_vault_handoff)
    assert _status_refusal_returns(handoff) == 0, (
        f"L33_14_REFUSAL_AS_STATUS: {handoff.count('HANDOFF_REFUSED')} mentions")
    assert "raise TargetLibraryError" in handoff, "the refusals must be raised, not returned"
    assert 'return {"status": "IMPORTED"' in handoff, "the success path must still be one shape"
    # calibration: the scanner still sees the shape it was written for
    offence = '            return {"status": "HANDOFF_REFUSED", "code": code}\n'
    assert _status_refusal_returns(offence) == 1, "the scanner is blind -- that is not a pass"
    assert _status_refusal_returns('            return {"status": "IMPORTED"}\n') == 0

    staged_row = session.get(AcquisitionJob, queued_job)
    staged_row.download_path = str(tmp_path / "staged-but-gone.bin")
    session.commit()
    _record(api_client, queued_job, l32_libraries["SOURCE_A"].library_id)
    answered = _import(api_client, queued_job)
    detail = _refusal(answered, "14-staged-missing", "STAGED_FILE_MISSING")
    assert detail["acquisition_job_id"] == queued_job, detail
    assert answered.status_code == 409
    assert '"status"' not in answered.text, (
        f"the refusal body must be a detail, not a status payload: {answered.text[:200]}")


def _canonical_copies_on_disk(libraries: dict, digest: str) -> dict:
    """Where the content-addressed copy of ``digest`` physically exists, per Library.

    Derived rather than remembered (Owner L3.3-a.1 §5): the expected number of
    PhysicalLocation rows has to come from the number of semantic copies on disk, because
    "two rows" and "one row plus one staging pointer" look identical to a hand-written
    constant, and only the first of them is correct.
    """
    prefix = f"{digest[:2]}/{digest}/"
    out = {}
    for key, library in libraries.items():
        root = Path(str(library.root_path))
        if not root.is_dir():
            continue
        held = sorted(str(path.relative_to(root)).replace("\\", "/")
                      for path in root.rglob("*")
                      if path.is_file()
                      and str(path.relative_to(root)).replace("\\", "/").startswith(prefix))
        if held:
            out[key] = held
    return out


# --------------------------------------------------------------------- §8 A: same-library dedup
def test_the_same_bytes_imported_twice_into_one_library_stay_one_physical_copy(api_client,
                                                                              session,
                                                                              staged_job,
                                                                              l32_libraries):
    """§8 case A: a blob already held by the *recorded* target is reused, not copied again.

    Two acquisitions of one public object land in one Library.  The digest directory must hold
    exactly one file, the blob identity must not be minted twice, the target's canonical
    location must not be duplicated, and the two imports must still be two documentary Sources
    -- the L2.1 rule that byte equality is not bibliographic identity, asserted here from the
    acquisition side rather than from the vault's own tests.
    """
    from hcis.domain.models_ext import ContentBlob, ContentBlobLocation

    a = l32_libraries["SOURCE_A"]
    first = _import(api_client, staged_job)
    assert first.status_code == 200, first.text
    first_body = first.json()
    digest_dir = Path(str(a.root_path)) / MEDIA_SHA[:2] / MEDIA_SHA
    before = _payload_files(a.root_path)

    candidate_id = session.get(AcquisitionJob, staged_job).candidate_id
    second = api_client.post("/api/acquisition/download",
                             json={"candidate_id": candidate_id, "execute": False}).json()
    job2 = second["job_id"]
    assert job2 and job2 != staged_job, second
    _record(api_client, job2, a.library_id)
    executed = _execute(api_client, job2)
    assert executed.status_code == 200, executed.text
    again = _import(api_client, job2)
    assert again.status_code == 200, again.text
    second_body = again.json()

    assert second_body["deduplicated"] is True, second_body
    assert second_body["blob"]["blob_id"] == first_body["readiness"]["evidence"]["blob_id"], (
        f"the digest was minted twice: {first_body['readiness']['evidence']['blob_id']} -> "
        f"{second_body['blob']['blob_id']}")
    assert session.scalar(select(func.count()).select_from(ContentBlob)
                          .where(ContentBlob.sha256 == MEDIA_SHA)) == 1
    held = sorted(digest_dir.iterdir())
    assert len(held) == 1, [path.name for path in held]
    assert hashlib.sha256(held[0].read_bytes()).hexdigest() == MEDIA_SHA
    assert held[0].name == "open1.jpg", held[0].name
    canonical = [row for row in session.scalars(select(ContentBlobLocation)
                                                .where(ContentBlobLocation.blob_id
                                                       == second_body["blob"]["blob_id"])).all()
                 if str(row.relative_path).replace("\\", "/").startswith(
                     f"{MEDIA_SHA[:2]}/{MEDIA_SHA}/")]
    assert len(canonical) == 1, [(row.library_id, row.relative_path) for row in canonical]
    assert canonical[0].library_id == a.library_id
    # RC1-L33-5: two imports of one digest into one Library are still one physical copy in
    # one location row -- a second row would be the staging artifact being recorded again
    every_row = session.scalars(select(ContentBlobLocation)
                                .where(ContentBlobLocation.blob_id
                                       == second_body["blob"]["blob_id"])).all()
    assert [str(r.relative_path).replace("\\", "/") for r in every_row] == [
        f"{MEDIA_SHA[:2]}/{MEDIA_SHA}/{held[0].name}"], (
        f"RC1-L33-5_EXTRA_LOCATION_ROWS: {[(r.library_id, r.relative_path) for r in every_row]}")
    # two imports of identical bytes are still two documents, and two jobs at READY
    assert second_body["source_id"] != first_body["source_id"], (
        "L33_A_SOURCES_MERGED_BY_SHA")
    assert second_body["source_version_id"] != first_body["source_version_id"]
    assert session.get(AcquisitionJob, job2).state == AcquisitionState.READY.value
    assert session.get(AcquisitionJob, staged_job).state == AcquisitionState.READY.value
    # nothing was added to the Library except the second import's staging copy
    added = set(_payload_files(a.root_path)) - set(before)
    assert all(path.startswith(f"{MEDIA_SHA[:2]}/{MEDIA_SHA}/") or
               path.startswith("acquisition_staging/") for path in added), sorted(added)
    assert not any(path == MARKER or path == VAULT_MARKER for path in added), sorted(added)


# --------------------------------------------------------------------- §15 shape description
@pytest.mark.parametrize("value,shape", (
    ("D:\\Vault\\item.tif", "ABSOLUTE_PATH_WITH_DRIVE"),
    ("\\\\NAS2\\archive\\item.tif", "ABSOLUTE_PATH_UNC"),
    ("/srv/vault/item.tif", "ABSOLUTE_PATH"),
    ("vault/item.tif", "PATH_LIKE"),
    ("lib-7f2c1", "PLAIN_IDENTIFIER"),
    ("", "EMPTY"),
))
def test_describe_destination_input_names_every_shape_without_repeating_any(value, shape):
    """§15's shapes, both directions: the Windows drive path, the UNC share and the POSIX root.

    A refusal that says only "invalid" sends the caller to look at the server log; one that
    echoes the string puts a machine path in the ledger forever.  Both halves are asserted: the
    shape must be the right one, and the input must not appear in what is published.
    """
    from hcis.acquisition.service import describe_destination_input

    described = describe_destination_input(value)
    assert described["input_shape"] == shape, described
    assert described["input_length"] == len(value), described
    if value:
        assert value not in json.dumps(described, ensure_ascii=False), described
    # the shape set is closed: nothing new can be published without naming it here
    assert set(described) == {"input_shape", "input_length"}, described


# --------------------------------------------------------------------- §15 audit envelopes
def test_the_ingest_audit_envelopes_describe_locations_instead_of_publishing_them(session,
                                                                                 l32_libraries,
                                                                                 tmp_path):
    """§15 names three durable surfaces, and the audit envelope is the one that outlives a restart.

    An absolute root written into ``audit_events`` is copied into every workspace backup, read
    years later, and goes wrong the moment the volume is remounted -- so it is both a disclosure
    and a stale fact.  Here the incoming file deliberately sits *outside* every registered
    library (the hard case: there is no relative form to give), and the planted shapes cover the
    three the Owner lists by name.
    """
    from hcis.domain.models import AuditEvent
    from hcis.services.source_vault import SourceVaultService

    a = l32_libraries["SOURCE_A"]
    outside = tmp_path / "loose"
    outside.mkdir(parents=True, exist_ok=True)
    source = outside / "孤本.txt"
    source.write_text("一段没有进过任何资料库的字节", encoding="utf-8")

    vault = SourceVaultService(session, Path(str(a.root_path)))
    imported = vault.ingest(source, title="孤本")
    session.commit()
    rows = {row.event_type: row.details_json for row in
            session.scalars(select(AuditEvent).where(
                AuditEvent.event_type.in_(("SOURCE_IMPORT", "SOURCE_DEDUPLICATE")))).all()}
    payload = json.dumps(rows, ensure_ascii=False)
    assert "SOURCE_IMPORT" in rows, sorted(rows)
    assert str(source) not in payload, "L33_15_AUDIT_ECHOED_THE_INCOMING_PATH"
    assert str(a.root_path) not in payload, "L33_15_AUDIT_ECHOED_THE_VAULT_ROOT"
    described = rows["SOURCE_IMPORT"]["vault_location"]
    assert described["inside_registered_library"] is True, described
    assert described["library_id"] == a.library_id, described
    assert Path(described["relative_path"]).parts[0] == imported["sha256"][:2], described
    assert described["relative_path"].endswith("孤本.txt"), described
    # the incoming file is inside no library, so it must be described, not repeated
    incoming = vault._described(source)
    assert incoming["inside_registered_library"] is False, incoming
    assert incoming["input_shape"] == "ABSOLUTE_WITH_DRIVE", incoming
    assert incoming["input_length"] == len(str(source)), incoming
    # the three shapes the Owner lists by name, both directions: described and never echoed
    for planted, shape in ((r"D:\Vault\item.tif", "ABSOLUTE_WITH_DRIVE"),
                           (r"\\NAS2\archive\item.tif", "UNC_PATH"),
                           ("/srv/vault/item.tif", "POSIX_ABSOLUTE")):
        described_case = vault._described(Path(planted))
        assert described_case["inside_registered_library"] is False, described_case
        assert described_case["input_shape"] == shape, described_case
        assert planted not in json.dumps(described_case, ensure_ascii=False), described_case
    # and a path that *is* inside a registered library still comes back as id + relative
    inside_case = vault._described(Path(str(a.root_path)) / imported["sha256"][:2]
                                   / imported["sha256"] / "孤本.txt")
    assert inside_case["library_id"] == a.library_id and "relative_path" in inside_case, inside_case

    second = outside / "同一份字节.txt"
    second.write_bytes(source.read_bytes())
    vault.ingest(second, title="同一份字节")
    session.commit()
    dedup = {row.event_type: row.details_json for row in
             session.scalars(select(AuditEvent).where(
                 AuditEvent.event_type == "SOURCE_DEDUPLICATE")).all()}
    assert len(dedup) == 1, dedup
    assert str(second) not in json.dumps(dedup, ensure_ascii=False), (
        "L33_15_DEDUPLICATE_ECHOED_THE_INCOMING_PATH")
    assert dedup["SOURCE_DEDUPLICATE"]["incoming_location"]["input_shape"] \
        == "ABSOLUTE_WITH_DRIVE", dedup


# ---------------------------------------------------------------------------- §5 subdir="" layout
def test_subdir_empty_lands_the_content_addressed_tree_beside_the_marker_not_on_it(
        session, l32_libraries, tmp_path):
    """§5: ``subdir=""`` resolves the Library root itself, and the layout keeps them apart.

    The failure this rules out is an accidental concatenation.  A Library root that is *also*
    the vault root means every file the vault writes shares a directory with the identity
    marker and with whatever else the root holds -- so the marker is compared byte for byte,
    a database file is planted at the root, and an artifact deliberately named like the
    marker is ingested.  It has to land inside ``<sha[:2]>/<sha>/``, never at the root.
    """
    from hcis.services.source_vault import SourceVaultService
    from hcis.domain.models_ext import ContentBlobLocation

    a = l32_libraries["SOURCE_A"]
    root = Path(str(a.root_path))
    marker = root / MARKER
    marker_sha_before = hashlib.sha256(marker.read_bytes()).hexdigest()
    plant = root / "workspace.db"              # a root-level file the vault must never touch
    plant.write_bytes(b"not vault content")
    plant_sha = hashlib.sha256(plant.read_bytes()).hexdigest()

    hostile = tmp_path / MARKER               # a downloaded artifact *named* like the marker
    hostile.write_bytes(b"an artifact that happens to share the marker's filename")
    hostile_sha = hashlib.sha256(hostile.read_bytes()).hexdigest()

    resolved = l32_libraries["registry"].resolve_for_write(
        "", kind="source", explicit=a.library_id, subdir="",
        permitted_roles=("PRIMARY", "SOURCE", "ARCHIVE"), create=False)
    assert Path(str(resolved)).resolve() == root.resolve(), (
        "subdir='' must resolve the Library root itself, nothing else")

    imported = SourceVaultService(session, root).ingest(hostile, title="hostile name")
    session.commit()
    placed = Path(imported["vault_path"])
    assert placed.parent.name == hostile_sha, placed
    assert placed.parent.parent.name == hostile_sha[:2], placed
    assert placed.relative_to(root).as_posix() == f"{hostile_sha[:2]}/{hostile_sha}/{MARKER}"
    assert hashlib.sha256(marker.read_bytes()).hexdigest() == marker_sha_before, (
        "L35_MARKER_CHANGED: the vault wrote on top of the library identity file")
    assert hashlib.sha256(plant.read_bytes()).hexdigest() == plant_sha, (
        "L35_DB_TOUCHED: the vault wrote on top of a database file at the root")

    rows = session.scalars(select(ContentBlobLocation)).all()
    assert [row.relative_path for row in rows] == [f"{hostile_sha[:2]}/{hostile_sha}/{MARKER}"], (
        [row.relative_path for row in rows])
    for row in rows:
        assert Path(row.relative_path).parts[0] == hostile_sha[:2], (
            f"a location row points at a library-level file: {row.relative_path}")
        assert Path(row.relative_path).parts[0] != MARKER
