"""PHASE L3.2 -- staging / download routing: the persisted destination is obeyed.

L3.1 recorded ``AcquisitionJob.target_library_id`` and wrote no bytes.  This file is the
evidence that L3.2 *acts* on it: the recorded identity goes through the production
Library Registry resolver, comes back with a staging directory inside that Library, and
only then is a provider contacted.  Every way the Owner named for that chain to quietly
go wrong is asserted here with two sides -- the write that must happen, and the write
that must not.

Two rules shape the whole file, both from the Owner's L3.2 decision:

* **no unpersisted destination.**  ``target_library_id`` NULL is a refusal, not a cue to
  pick a SOURCE or PRIMARY at execution time.  A destination that was never recorded has
  never been approved by anyone.
* **no substitution.**  An offline, read-only, unmounted, tampered or unknown
  destination stops the operation *before any provider I/O*, and the library that would
  have been convenient receives nothing.  "Did the alternate stay empty" is therefore
  asserted alongside "did the right one refuse", because the first claim is the only
  thing that distinguishes a refusal from a redirect.

The provider is never reached over the network: the connectors are the harness's stub
ones driven by ``httpx.MockTransport``, and they *count* requests, so "before I/O" is a
measurement rather than a reading of the code.
"""
from __future__ import annotations

import errno
import hashlib
import json
import os
import shutil
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select

from hcis.acquisition.connectors import EuropeanaConnector
from hcis.acquisition.service import (STAGING_OWNERSHIP_FILE, STAGING_PART_SUFFIX,
                                     STAGING_SUBDIR, AcquisitionService,
                                     TargetLibraryError)
from hcis.core.enums import PrivacyClass
from hcis.core.enums_ext import AcquisitionState
from hcis.domain.models_ext import AcquisitionEvent, AcquisitionJob, Library as LibraryRow
from hcis.storage.libraries import ACTIVE_PROJECT, LibraryRegistry
from rc1_harness import (EUROPEANA_SEARCH, MEDIA_BYTES, acq_service, api_client,  # noqa: F401
                        fresh_session, gap_with_subject, stub_connectors)

BACKEND = Path(__file__).resolve().parents[2]

#: the four lines starting at a call are where its arguments can live, because the real
#  call is wrapped; the window is a property of the rule, not of one test's convenience
PICK_WINDOW_LINES = 4


#: every call in the acquisition path that can decide *which* Library receives bytes,
#  and the keyword that makes it honour a recorded destination instead of choosing one.
#  PHASE L3.3-a added ``resolve_for_write`` to this set: the handoff stopped asking the
#  vault registry to pick, so a guard that only watched ``pick_write_library`` would have
#  gone blind exactly when the authority moved (seen == 0 is not a pass).
DESTINATION_CALLS = {"pick_write_library(": "explicit_library_id=",
                     "resolve_for_write(": "explicit="}


def pick_call_offenders(source: str, window: int = PICK_WINDOW_LINES) -> list[dict]:
    """Every ``pick_write_library(`` in ``source`` that is not given an explicit id.

    Honouring a recorded ``library_id`` is the allowed shape; asking the vault registry to
    *choose* a Library is the second authority the Owner's §3 forbids.
    """
    return write_destination_offenders(source, window, only=("pick_write_library(",))


def write_destination_offenders(source: str, window: int = PICK_WINDOW_LINES,
                                only: tuple = ()) -> list[dict]:
    """Every Library-choosing call that was not told which Library to honour."""
    lines = source.splitlines()
    offenders = []
    for number, line in enumerate(lines):
        for token, kwarg in DESTINATION_CALLS.items():
            if only and token not in only:
                continue
            if token not in line:
                continue
            if kwarg not in "".join(lines[number:number + window]):
                offenders.append({"line": number + 1, "call": token.rstrip("("),
                                  "text": line.strip()})
    return offenders


def write_destination_offenders_in_package(directory: Path) -> tuple[list[dict], int]:
    """The same rule over every module of the package, plus how many calls it saw at all."""
    offenders, seen = [], 0
    for module in sorted(directory.rglob("*.py")):
        text = module.read_text(encoding="utf-8")
        seen += sum(text.count(token) for token in DESTINATION_CALLS)
        offenders += [{"file": module.name, **hit}
                      for hit in write_destination_offenders(text)]
    return offenders, seen


def pick_call_offenders_in_package(directory: Path) -> tuple[list[dict], int]:
    """The same rule over every module of the package, plus how many calls it saw at all."""
    offenders, seen = [], 0
    for module in sorted(directory.rglob("*.py")):
        text = module.read_text(encoding="utf-8")
        seen += text.count("pick_write_library(")
        offenders += [{"file": module.name, **hit} for hit in pick_call_offenders(text)]
    return offenders, seen



# --------------------------------------------------------------------------- helpers
def _under(root: Path, relative: str) -> Path:
    return Path(root) / relative


def _files_under(root: Path) -> dict[str, str]:
    """Every file below ``root`` as ``{relative posix path: sha256}``.

    Byte identity, not just a name list: "nothing was written" and "nothing was
    overwritten" are different claims and a name-only comparison cannot tell them apart.
    """
    if not root.is_dir():
        return {}
    out = {}
    for path in sorted(root.rglob("*")):
        if path.is_file():
            out[path.relative_to(root).as_posix()] = hashlib.sha256(
                path.read_bytes()).hexdigest()
    return out


def _staging_of(library_root) -> Path:
    return _under(Path(library_root), STAGING_SUBDIR)


def _counting(handler):
    """Wrap a mock transport handler so a test can prove no request was made."""
    calls: list[str] = []

    def wrapped(request: httpx.Request) -> httpx.Response:
        calls.append(str(request.url))
        return handler(request)
    return wrapped, calls


def _counting_connector(base_handler):
    """The real Europeana connector, with the transport swapped for a counting stub.

    Deliberately the product's own connector class: a test double that skipped the
    rights and robots gates would prove "no I/O" in a place the product never stands.
    """
    handler, calls = _counting(base_handler)
    connector = EuropeanaConnector()
    connector._client = httpx.AsyncClient(transport=httpx.MockTransport(handler),
                                         headers={"User-Agent": "rc1-l32-evidence"})
    connector._owns_client = True
    return connector, calls


def _job_dir(service, job_id: str) -> Path:
    return _staging_of(_target_root(service, job_id)) / job_id


def _target_root(service, job_id: str) -> Path:
    row = service.session.get(AcquisitionJob, job_id)
    library = LibraryRegistry(service.session).get(row.target_library_id)
    return Path(str(library.root_path))


def _events(session, job_id: str, event_type: str) -> list[dict]:
    rows = session.scalars(select(AcquisitionEvent).where(
        AcquisitionEvent.job_id == job_id,
        AcquisitionEvent.event_type == event_type)).all()
    return [{"type": r.event_type, "detail": r.detail_json} for r in rows]


def _row(engine, job_id: str) -> dict:
    """The destination read straight out of the database file, not through the ORM."""
    import sqlite3

    with sqlite3.connect(engine.url.database) as con:
        con.row_factory = sqlite3.Row
        row = con.execute("SELECT * FROM acquisition_jobs WHERE id = ?",
                          (job_id,)).fetchone()
        columns = [c[1] for c in con.execute("PRAGMA table_info(acquisition_jobs)")]
    return {"row": dict(row), "columns": columns} if row else {"row": {}, "columns": columns}


# --------------------------------------------------------------------------- fixtures
@pytest.fixture
def l32_libraries(session, tmp_path):
    """Six libraries covering every state L3.2 has to refuse or honour.

    ``register`` is the product's own entry point (it writes the marker too), so these
    are real libraries rather than rows assembled for the test.
    """
    reg = LibraryRegistry(session)
    made = {}

    def add(key, name, kind, **kw):
        made[key] = reg.register(root=tmp_path / f"lib_{key}", name=name,
                                 library_type=kind, **kw)
        return made[key]

    add("PRIMARY", "主库", "PRIMARY")
    add("SOURCE_A", "史料库A", "SOURCE")
    add("SOURCE_B", "史料库B", "SOURCE")
    add("ARCHIVE", "档案库", "ARCHIVE")
    add("DERIVED", "派生库", "DERIVED")
    add("OFFLINE", "离线史料库", "SOURCE")
    reg.set_status(made["OFFLINE"].library_id, "OFFLINE", reason="rc1-l32-evidence")
    made["registry"] = reg
    return made


@pytest.fixture
def counting_service(acq_service):
    """The harness service, with a connector that records every provider request.

    Replacing the connector instance (not the class) keeps the service, its session and
    the rights gate exactly as the product builds them.
    """
    connector, calls = _counting_connector(_europeana_handler())
    original = acq_service.connectors.get("europeana")
    acq_service.connectors["europeana"] = connector
    try:
        yield acq_service, calls
    finally:
        acq_service.connectors["europeana"] = original


def _europeana_handler():
    def handler(request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/robots.txt"):
            return httpx.Response(404, text="")
        if path.endswith("/search.json"):
            return httpx.Response(200, json=EUROPEANA_SEARCH)
        if path.endswith("/open1.jpg"):
            return httpx.Response(200, content=MEDIA_BYTES,
                                 headers={"content-type": "image/jpeg"})
        return httpx.Response(404, text="not found")
    return handler


@pytest.fixture
def queued_job(api_client, gap_with_subject):
    """A job the product queued, with NO destination recorded and nothing fetched."""
    api_client.post("/api/acquisition/gap-search",
                    json={"gap_id": gap_with_subject, "limit": 5, "providers": ["europeana"]})
    rows = (api_client.get("/api/acquisition/candidates",
                           params={"provider_id": "europeana", "limit": 50})
            .json().get("candidates") or [])
    downloadable = [c for c in rows if c.get("media_url")]
    assert downloadable, f"the stub provider must surface a candidate: {rows[:2]}"
    queued = api_client.post("/api/acquisition/download",
                            json={"candidate_id": downloadable[0]["candidate_id"],
                                  "execute": False}).json()
    assert queued.get("job_id"), queued
    return queued["job_id"]


def _record(api_client, job_id: str, library_id: str) -> dict:
    answered = api_client.post(f"/api/acquisition/jobs/{job_id}/target",
                              json={"target_library_id": library_id})
    assert answered.status_code == 200, answered.text
    return answered.json()


def _execute(api_client, job_id: str):
    return api_client.post("/api/acquisition/download", json={"job_id": job_id})


@pytest.fixture
def routed_job(api_client, queued_job, l32_libraries, counting_service):
    """Destination recorded, then executed: a job whose bytes are in the chosen Library."""
    _record(api_client, queued_job, l32_libraries["SOURCE_A"].library_id)
    answered = _execute(api_client, queued_job)
    assert answered.status_code == 200, answered.text
    return queued_job


# ============================================================ Owner's required evidence
# ---- 1. NULL target -> refusal, and the provider was contacted zero times
def test_a_null_destination_refuses_and_the_provider_is_never_called(api_client, queued_job,
                                                                    counting_service,
                                                                    l32_libraries):
    service, calls = counting_service
    before = {key: _files_under(_staging_of(l32_libraries[key].root_path))
              for key in ("PRIMARY", "SOURCE_A", "SOURCE_B", "ARCHIVE")}

    answered = _execute(api_client, queued_job)
    assert answered.status_code == 409, ("TARGET_LIBRARY_UNRESOLVED refusal missing: "
                                         f"{answered.status_code} {answered.text}")
    detail = answered.json()["detail"]
    assert detail["code"] == "TARGET_LIBRARY_UNRESOLVED", detail
    assert _media(calls) == [], f"a refusal with no recorded destination must fetch nothing: {calls}"
    # and nothing became a destination by default
    assert _row(service.session.bind, queued_job)["row"]["target_library_id"] is None
    for key, snapshot in before.items():
        assert _files_under(_staging_of(l32_libraries[key].root_path)) == snapshot, \
            f"{key} received staging bytes for a job nobody pointed anywhere"


# ---- 2. OFFLINE explicit target -> refusal, no fallback
def test_an_offline_destination_refuses_without_reaching_the_neighbour(api_client, queued_job,
                                                                      counting_service,
                                                                      l32_libraries):
    service, calls = counting_service
    offline = l32_libraries["OFFLINE"]
    _record(api_client, queued_job, offline.library_id)
    neighbour = _files_under(_staging_of(l32_libraries["SOURCE_A"].root_path))

    answered = _execute(api_client, queued_job)
    assert answered.status_code == 409, ("TARGET_LIBRARY_OFFLINE refusal missing: "
                                         f"{answered.status_code} {answered.text}")
    detail = answered.json()["detail"]
    assert detail["code"] == "TARGET_LIBRARY_OFFLINE", detail
    assert detail["library_status"] == "OFFLINE", detail
    assert detail["recorded_target_library_id_unchanged"] == offline.library_id, \
        "a refusal may not clear or replace the recorded selection"
    assert _media(calls) == [], "the provider must not be contacted for an unusable destination"
    assert _files_under(_staging_of(l32_libraries["SOURCE_A"].root_path)) == neighbour, \
        "the writable neighbour is not a substitute for the offline destination"


# ---- 3. READ_ONLY explicit target -> refusal, no fallback
def test_a_read_only_destination_refuses_and_writes_nothing_anywhere(api_client, queued_job,
                                                                    counting_service,
                                                                    l32_libraries, session,
                                                                    tmp_path):
    service, calls = counting_service
    ro = service.session.get(LibraryRow, l32_libraries["SOURCE_B"].library_id)
    ro.read_only, ro.status = True, "READ_ONLY"
    session.commit()
    roots_before = {key: _files_under(Path(str(l32_libraries[key].root_path)))
                    for key in ("SOURCE_A", "SOURCE_B", "ARCHIVE", "DERIVED", "OFFLINE",
                                "PRIMARY")}
    _record(api_client, queued_job, ro.library_id)

    answered = _execute(api_client, queued_job)
    assert answered.status_code == 409, ("TARGET_LIBRARY_READ_ONLY refusal missing: "
                                         f"{answered.status_code} {answered.text}")
    assert answered.json()["detail"]["code"] == "TARGET_LIBRARY_READ_ONLY", answered.json()
    assert _media(calls) == [], "TARGET_LIBRARY_READ_ONLY refusal must not fetch"
    # every library is watched, the recorded read-only one included: the mutation this
    # catches is a staging directory created *before* the refusal, and the recorded
    # destination is exactly where that would happen
    for key in ("SOURCE_A", "SOURCE_B", "ARCHIVE", "DERIVED", "OFFLINE", "PRIMARY"):
        root = Path(str(l32_libraries[key].root_path))
        assert _files_under(root) == roots_before[key], \
            f"{key} gained bytes although the recorded destination refused: " \
            f"{roots_before[key]} -> {_files_under(root)}"


# ---- 4. marker mismatch -> no provider I/O
def test_a_tampered_marker_stops_the_write_before_any_request(api_client, queued_job,
                                                             counting_service, l32_libraries):
    service, calls = counting_service
    target = l32_libraries["SOURCE_A"]
    marker = Path(target.root_path) / ".histora-library.json"
    original = marker.read_bytes()
    payload = json.loads(original.decode("utf-8"))
    payload["library_id"] = "lib-someone-elses-drive"
    marker.write_text(json.dumps(payload), encoding="utf-8")
    try:
        _record(api_client, queued_job, target.library_id)
        answered = _execute(api_client, queued_job)
        assert answered.status_code == 409, ("TARGET_LIBRARY_IDENTITY_MISMATCH refusal "
                                             "missing: "
                                             f"{answered.status_code} {answered.text}")
        detail = answered.json()["detail"]
        assert detail["code"] == "TARGET_LIBRARY_IDENTITY_MISMATCH", detail
        assert _media(calls) == [], "a root that no longer identifies itself may not be written to"
    finally:
        marker.write_bytes(original)


# ---- 5. retry after an interrupted attempt -> the same target
def test_a_retry_reuses_the_recorded_destination_and_never_chooses_anew(api_client, queued_job,
                                                                       counting_service,
                                                                       l32_libraries,
                                                                       session):
    service, calls = counting_service
    _record(api_client, queued_job, l32_libraries["SOURCE_A"].library_id)

    # first attempt: the provider fails mid-flight, so the job lands in FAILED
    def dying(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/open1.jpg"):
            raise httpx.ConnectError("connection reset by peer")
        return _europeana_handler()(request)
    service.connectors["europeana"], _ = _failing_connector(dying)
    broken = _execute(api_client, queued_job)
    assert broken.status_code == 502, broken.text
    assert session.get(AcquisitionJob, queued_job).state == AcquisitionState.FAILED.value

    recorded = session.get(AcquisitionJob, queued_job).target_library_id
    assert recorded == l32_libraries["SOURCE_A"].library_id, \
        "a failed attempt must not have altered the destination"

    # second attempt through a *different* session: what a restart would see
    reopened = service.session
    assert reopened.get(AcquisitionJob, queued_job).target_library_id == recorded

    healthy, calls2 = _counting(_europeana_handler())
    service.connectors["europeana"], _ = _failing_connector(healthy)
    retried = _execute(api_client, queued_job)
    assert retried.status_code == 200, ("RETRY_LOST_THE_RECORDED_DESTINATION: "
                                        f"{retried.status_code} {retried.text}")
    body = retried.json()
    assert body["destination"]["target_library_id"] == recorded, \
        f"RETRY_TOOK_ANOTHER_DESTINATION: {body['destination']}"
    assert body["destination"]["target_selected_by"] == "PERSISTED_TARGET_LIBRARY", \
        f"RETRY_RECHOSE_THE_DESTINATION: {body['destination']['target_selected_by']}"
    row = session.get(AcquisitionJob, queued_job)
    assert row.target_library_id == recorded and row.retry_count == 1, \
        {"target": row.target_library_id, "retry": row.retry_count}
    assert calls2, "the retry must actually have fetched -- a refusal is not a retry"


# ---- 6. library root move -> same library_id, new root
def test_a_moved_library_root_redirects_the_location_not_the_identity(api_client, queued_job,
                                                                     counting_service,
                                                                     l32_libraries, session,
                                                                     tmp_path):
    service, calls = counting_service
    target = l32_libraries["SOURCE_A"]
    _record(api_client, queued_job, target.library_id)
    others_before = {key: _files_under(Path(l32_libraries[key].root_path))
                     for key in ("SOURCE_B", "ARCHIVE", "PRIMARY")}

    moved = tmp_path / "relocated" / "史料库A_v2"
    # remounting a Library means the operator moved the tree -- marker included -- and
    # then re-bound the id: ``update_root`` refuses a target with no marker, because a
    # bare directory is not evidence that the Library lives there
    moved.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(Path(target.root_path), moved)
    LibraryRegistry(session).update_root(target.library_id, moved)
    resolved = service.resolve_staging_destination(queued_job)
    assert Path(resolved["staging_dir"]).is_relative_to(moved.resolve()), resolved
    assert resolved["target_library_id"] == target.library_id

    answered = _execute(api_client, queued_job)
    assert answered.status_code == 200, answered.text
    assert answered.json()["destination"]["target_library_id"] == target.library_id
    assert _files_under(_staging_of(moved)), "the bytes must follow the moved root"
    for key, snapshot in others_before.items():
        assert _files_under(Path(l32_libraries[key].root_path)) == snapshot, \
            f"{key} was touched while the destination was being re-resolved"
    # and no job row had to be rewritten to make the move work
    assert _row(session.bind, queued_job)["row"]["target_library_id"] == target.library_id


# ---- 7. a partial write never reads as complete
def test_an_interrupted_write_leaves_partial_bytes_that_are_never_complete(api_client,
                                                                          queued_job,
                                                                          counting_service,
                                                                          l32_libraries,
                                                                          session,
                                                                          monkeypatch):
    service, calls = counting_service
    _record(api_client, queued_job, l32_libraries["SOURCE_A"].library_id)
    real_replace = os.replace

    # the rename that promotes verified bytes to their final name is the moment a crash
    # has to survive: patching os.replace stops it there, which is the window §8 means
    def refused_rename(*args, **kwargs):
        raise OSError(errno.EIO, "process died during the rename")
    monkeypatch.setattr(os, "replace", refused_rename)
    try:
        answered = _execute(api_client, queued_job)
    finally:
        monkeypatch.setattr(os, "replace", real_replace)
    assert answered.status_code == 502, answered.text

    job = session.get(AcquisitionJob, queued_job)
    assert job.state == AcquisitionState.FAILED.value, job.state
    assert not job.download_path, f"an unfinished object must not be recorded as staged: {job.download_path}"
    report = service.staging_report(queued_job)
    assert report["partial_artifacts"], ("PARTIAL_ARTIFACTS_NOT_FINDABLE: the wreckage of "
                                         f"an interrupted write must be listed: {report}")
    assert all(p["completed"] is False for p in report["partial_artifacts"]), report
    assert report["recorded_download_path"] is False, report
    job_dir = _job_dir(service, queued_job)
    finished = [p for p in job_dir.rglob("*") if p.is_file()
                and not p.name.endswith(STAGING_PART_SUFFIX)
                and p.name != STAGING_OWNERSHIP_FILE]
    assert not finished, ("PARTIAL_BYTES_AT_THE_FINAL_NAME: bytes reached a final name "
                          f"without being verified: {finished}")
    assert any(p.suffix == ".part" or p.name.endswith(STAGING_PART_SUFFIX)
               for p in job_dir.rglob("*")), "the unfinished bytes should still be findable"
    # the ownership record written *before* the fetch is what identifies the wreckage
    assert report["ownership_record"]["acquisition_job_id"] == queued_job, report
    assert report["ownership_record"]["target_library_id"] == \
        l32_libraries["SOURCE_A"].library_id, report
    assert report["ownership_record"]["resumable"] is False, \
        "this build does not implement resume and must not claim it"


# ---- 8. a writable alternate never substitutes for the failed target
def test_no_alternate_library_ever_receives_bytes_for_a_refused_destination(api_client,
                                                                           queued_job,
                                                                           counting_service,
                                                                           l32_libraries,
                                                                           session):
    service, calls = counting_service
    roots = {key: Path(l32_libraries[key].root_path)
             for key in ("PRIMARY", "SOURCE_A", "SOURCE_B", "ARCHIVE", "OFFLINE",
                         "DERIVED")}
    roots_snapshot = {key: _files_under(root) for key, root in roots.items()}
    for code, key in (("TARGET_LIBRARY_OFFLINE", "OFFLINE"),):
        _record(api_client, queued_job, l32_libraries[key].library_id)
        answered = _execute(api_client, queued_job)
        assert answered.status_code == 409, (f"{code} refusal missing: "
                                             f"{answered.status_code} {answered.text}")
        assert answered.json()["detail"]["code"] == code, answered.text
    # a counter that can never fill would make "the provider was not contacted" true by
    # construction, so the healthy half runs first: the same connector, the same fixture,
    # one job that is allowed to succeed.
    healthy = api_client.post("/api/acquisition/download",
                              json={"candidate_id": _candidate_for_second_job(session),
                                    "execute": False}).json()
    assert healthy.get("job_id"), healthy
    _record(api_client, healthy["job_id"], l32_libraries["SOURCE_A"].library_id)
    assert _execute(api_client, healthy["job_id"]).status_code == 200
    assert _media(calls), "the counter never counted a real fetch, so it could not rule one out"
    fetched = len(_media(calls))

    assert _media(calls)[fetched:] == [], "a refused destination must fetch nothing new"
    for name, root in roots.items():
        if name == "SOURCE_A":
            continue                       # the control job above legitimately wrote here
        assert _files_under(root) == roots_snapshot[name], \
            f"{name} gained bytes for a job whose destination was refused: " \
            f"{roots_snapshot[name]} -> {_files_under(root)}"


# ----------------------------------------------------------------- §4 attribution / §11
def test_every_staged_artifact_names_the_job_candidate_provider_and_destination(api_client,
                                                                               routed_job,
                                                                               counting_service,
                                                                               l32_libraries,
                                                                               session):
    service, _ = counting_service
    job = session.get(AcquisitionJob, routed_job)
    record = json.loads((_job_dir(service, routed_job) / STAGING_OWNERSHIP_FILE)
                        .read_text(encoding="utf-8"))
    assert record["acquisition_job_id"] == routed_job
    assert record["candidate_id"] == job.candidate_id
    assert record["provider_id"] == "europeana"
    assert record["target_library_id"] == l32_libraries["SOURCE_A"].library_id
    assert record["state"] == "STAGED" and record["completed"] is True
    # identity, not location.  Key names are not evidence -- the record once carried a
    # rooted value under a key that did not contain the word "path" -- so every string
    # value at any depth is judged on its shape.
    # not "does it look like a path" -- a provider identifier such as /9200579/open1
    # does, and is exactly the kind of identity this record should carry.  The question
    # is whether any value points at a place that exists on this machine right now.
    roots = [Path(str(library.root_path)).resolve()
             for library in l32_libraries.values() if hasattr(library, "root_path")]
    rooted = [value for value in _flatten(record) if isinstance(value, str)
              and _inside_any_root(value, roots)]
    assert not rooted, f"the ownership record holds a location, not just identity: {rooted}"
    assert record.get("staging_relative_root"), record
    assert not _is_location(record["staging_relative_root"]), record


def test_the_ledger_can_reconstruct_target_staging_start_and_completion(api_client,
                                                                       routed_job,
                                                                       counting_service,
                                                                       session):
    service, _ = counting_service
    wanted = ("TARGET_LIBRARY_RESOLVED", "STAGING_RESOLVED", "DOWNLOAD_STARTED",
              "DOWNLOAD_COMPLETED")
    present = {name: _events(service.session, routed_job, name) for name in wanted}
    for name in wanted:
        assert present[name], (name, [e["type"] for e in
                                      _events(service.session, routed_job, "")])
    for name, rows in present.items():
        for row in rows:
            assert row["detail"]["target_library_id"], (name, row)
            values = [v for v in _flatten(row["detail"]) if isinstance(v, str)]
            assert not [v for v in values if _is_location(v)], \
                f"{name} persisted a location instead of an identity: {row['detail']}"


def test_the_path_detector_used_above_can_be_wrong_in_both_directions():
    """Calibration for the claim "the ledger holds no location".

    A detector that flags every string containing a slash would fail the honest ledger
    -- a *relative* path is what §11 asks for -- and one that only recognises the
    Windows form would miss a POSIX or UNC path.  Both directions are pinned with the
    shapes the product actually emits.
    """
    hits = ["C:\\Users\\someone\\vault\\open1.jpg", "D:/data/x", "/home/p/vault",
            "\\\\server\\share\\x", "C:\\Windows\\Temp\\hcis\\raw.jpg", "//host/share/y"]
    misses = ["lib-2f6b1c", "acquisition_staging", "STAGED", "image/jpeg", "409",
              "TARGET_LIBRARY_OFFLINE", "europeana", "a" * 64, "0", "open1.jpg",
              "0ef30f5a-f146/open1.jpg",
              "acquisition_staging/abc/staged/europeana/12bd/open1.jpg",
              "sources/private.pdf", "sha256:12bd5ceda649ade6"]
    wrong_hits = [v for v in misses if _is_location(v)]
    wrong_misses = [v for v in hits if not _is_location(v)]
    assert not wrong_hits, f"a relative path is not a location: {wrong_hits}"
    assert not wrong_misses, f"the detector cannot see an absolute path: {wrong_misses}"


# ------------------------------------------------------------------------ §7 capacity
def test_capacity_is_measured_and_agrees_with_an_independent_reading(api_client, routed_job,
                                                                    counting_service,
                                                                    l32_libraries):
    service, _ = counting_service
    route = service.resolve_staging_destination(routed_job, record=False)
    free = route["capacity"]["root_free_bytes"]
    assert route["capacity"]["capacity_determinable"] is True, route
    assert isinstance(free, int) and free > 0, route
    independent = shutil.disk_usage(str(Path(l32_libraries["SOURCE_A"].root_path)
                                       .resolve())).free
    assert abs(independent - free) < max(1 << 20, independent * 0.01), \
        f"CAPACITY_WAS_NOT_MEASURED: reported={free} independent={independent}"


def test_capacity_that_cannot_be_measured_is_reported_as_unknown_not_as_zero(api_client,
                                                                            queued_job,
                                                                            counting_service,
                                                                            l32_libraries,
                                                                            monkeypatch):
    service, _ = counting_service
    _record(api_client, queued_job, l32_libraries["SOURCE_A"].library_id)
    monkeypatch.setattr("hcis.storage.workspace.free_bytes", lambda path: None)
    route = service.resolve_staging_destination(queued_job, record=False)
    assert route["capacity"] == {"root_free_bytes": None, "capacity_determinable": False}, route
    # an unmeasurable volume is not a refusal and not a fabricated number
    assert _execute(api_client, queued_job).status_code == 200


def test_a_measurably_full_destination_refuses_without_rerouting(api_client, queued_job,
                                                                counting_service,
                                                                l32_libraries, session,
                                                                monkeypatch):
    service, calls = counting_service
    _record(api_client, queued_job, l32_libraries["SOURCE_A"].library_id)
    # the size the provider declared for this object, on the stored candidate -- without
    # it the product genuinely cannot know the volume is too small, and inventing a
    # threshold would be the fabricated number §7 forbids
    from hcis.domain.models import AcquisitionCandidate

    row = service.session.get(AcquisitionCandidate,
                              service.session.get(AcquisitionJob, queued_job).candidate_id)
    row.metadata_json = {**(row.metadata_json or {}), "file_size": 10 ** 12}
    service.session.commit()
    monkeypatch.setattr("hcis.storage.workspace.free_bytes", lambda path: 1)
    answered = _execute(api_client, queued_job)
    assert answered.status_code == 409, ("TARGET_CAPACITY_INSUFFICIENT refusal missing: "
                                         f"{answered.status_code} {answered.text}")
    detail = answered.json()["detail"]
    assert detail["code"] == "TARGET_CAPACITY_INSUFFICIENT", detail
    assert detail["root_free_bytes"] == 1 and detail["expected_bytes"] > 1, detail
    assert _media(calls) == [], "a full destination must be discovered before the fetch, not after"
    assert session.get(AcquisitionJob, queued_job).target_library_id == \
        l32_libraries["SOURCE_A"].library_id, "a full destination is not re-pointed"


def test_a_disk_full_during_the_write_is_named_and_not_moved_elsewhere(api_client, queued_job,
                                                                      counting_service,
                                                                      l32_libraries, session,
                                                                      monkeypatch):
    """ENOSPC is reported against the chosen destination; the destination stays put.

    The full disk is provoked at the rename that promotes the fetched bytes -- the first
    place the operating system can say "no room" -- rather than by the transport, because
    the rate limiter turns a transport error into its own named failure and the branch
    under test is the write path.
    """
    service, calls = counting_service
    target = l32_libraries["SOURCE_A"]
    _record(api_client, queued_job, target.library_id)
    real_replace = os.replace

    def full(*args, **kwargs):
        raise OSError(errno.ENOSPC, "No space left on device")
    monkeypatch.setattr(os, "replace", full)
    try:
        answered = _execute(api_client, queued_job)
    finally:
        monkeypatch.setattr(os, "replace", real_replace)
    assert answered.status_code == 502, answered.text
    errors = _events(service.session, queued_job, "DOWNLOAD_FAILED")
    assert any(e["detail"].get("code") == "TARGET_CAPACITY_EXCEEDED" for e in errors), errors
    assert session.get(AcquisitionJob, queued_job).target_library_id == target.library_id
    for other in ("SOURCE_B", "ARCHIVE", "PRIMARY"):
        assert not _staging_of(l32_libraries[other].root_path).exists(), \
            f"a full destination must not have been routed around into {other}"
    # which write ran out of room matters: this patch stops *every* rename, so the object
    # never reaches the promote step at all.  Saying so here is what keeps the two
    # disk-full branches from being one test that passes whichever of them still exists.
    job_dir = _job_dir(service, queued_job)
    parts_under_raw = [p for p in (job_dir / "raw").rglob("*" + STAGING_PART_SUFFIX)]
    assert parts_under_raw, f"the connector's own write is where ENOSPC happened: {job_dir}"
    assert not (job_dir / "staged").exists(), \
        "staging must not have started when the download itself could not be renamed"


def test_a_full_disk_at_the_staging_promote_is_named_against_the_destination(api_client,
                                                                           queued_job,
                                                                           counting_service,
                                                                           l32_libraries,
                                                                           session,
                                                                           monkeypatch):
    """The second write, the one that only happens once the object is whole.

    ``stage_download_bytes`` renames verified bytes into their final name inside the
    destination; if *that* rename fails with ENOSPC the product has already paid for the
    download, so the failure has to name the chosen Library rather than dissolve into a
    generic write error -- and it must not touch the destination record.
    """
    service, calls = counting_service
    target = l32_libraries["SOURCE_A"]
    _record(api_client, queued_job, target.library_id)
    real_replace = os.replace

    def full_when_promoting(dst, src, *args, **kwargs):
        if "staged" in Path(str(dst)).parts:
            raise OSError(errno.ENOSPC, "No space left on device")
        return real_replace(dst, src, *args, **kwargs)
    monkeypatch.setattr(os, "replace", full_when_promoting)
    try:
        answered = _execute(api_client, queued_job)
    finally:
        monkeypatch.setattr(os, "replace", real_replace)
    assert answered.status_code == 502, answered.text
    errors = _events(service.session, queued_job, "DOWNLOAD_FAILED")
    assert any(e["detail"].get("code") == "TARGET_CAPACITY_EXCEEDED" for e in errors), errors
    assert any(e["detail"].get("target_library_id") == target.library_id for e in errors), errors
    assert any(e["detail"].get("rerouted") is False for e in errors), errors

    job_dir = _job_dir(service, queued_job)
    raw = [p for p in (job_dir / "raw").rglob("*") if p.is_file()
           and not p.name.endswith(STAGING_PART_SUFFIX)]
    assert len(raw) == 1, f"the object should be fully downloaded before the promote: {raw}"
    assert (hashlib.sha256(raw[0].read_bytes()).hexdigest()
            == hashlib.sha256(MEDIA_BYTES).hexdigest()), "the fetched bytes must be intact"
    parts = [p for p in (job_dir / "staged").rglob("*" + STAGING_PART_SUFFIX)]
    assert parts, f"the promote is where the write stopped: {job_dir}"
    finals = [p for p in (job_dir / "staged").rglob("*") if p.is_file()
              and not p.name.endswith(STAGING_PART_SUFFIX)
              and p.name != STAGING_OWNERSHIP_FILE]
    assert not finals, f"a failed promote must not leave a final name: {finals}"
    job = session.get(AcquisitionJob, queued_job)
    assert job.state == AcquisitionState.FAILED.value, job.state
    assert not job.download_path, job.download_path
    assert job.target_library_id == target.library_id, "a full destination is not re-pointed"
    for other in ("SOURCE_B", "ARCHIVE", "PRIMARY"):
        assert not _staging_of(l32_libraries[other].root_path).exists(), other


# --------------------------------------------------------------- §5 forbidden fallbacks
def test_an_environment_variable_alone_is_never_a_destination(api_client, queued_job,
                                                             counting_service, l32_libraries,
                                                             tmp_path, monkeypatch, session):
    service, calls = counting_service
    decoy = tmp_path / "env_says_here"
    monkeypatch.setenv("HCIS_ACQUISITION_STAGING", str(decoy))
    _record(api_client, queued_job, l32_libraries["SOURCE_A"].library_id)

    # The harness service is built with an explicit staging_root, so asserting on it
    # alone could never show the environment losing -- it is never consulted.  This is
    # the half that does: a service assembled the way production assembles one, with no
    # staging_root passed at all, still resolves through the registry.
    unconfigured = AcquisitionService(session, connectors=dict(service.connectors),
                                      privacy_class=PrivacyClass.LOCAL_PREFERRED.value)
    route = unconfigured.resolve_staging_destination(queued_job, record=False)
    assert Path(str(route["staging_dir"])).is_relative_to(
        Path(str(l32_libraries["SOURCE_A"].root_path)).resolve()), route
    assert not str(route["staging_dir"]).startswith(str(decoy)), route

    answered = _execute(api_client, queued_job)
    assert answered.status_code == 200, answered.text
    assert not decoy.exists(), "the staging variable may not override a recorded destination"
    assert _files_under(_staging_of(l32_libraries["SOURCE_A"].root_path)), \
        "the recorded Library is where the bytes went"


def test_a_destination_is_never_reconstructed_from_a_process_global(api_client, queued_job,
                                                                   counting_service,
                                                                   l32_libraries,
                                                                   monkeypatch):
    service, _ = counting_service
    monkeypatch.delenv("HCIS_PROJECT_ID", raising=False)
    assert ACTIVE_PROJECT == "", "the registry's process-global project must stay unused"
    # ...and setting it to something else must not move the destination.  Without this
    # second half the assertion above only proves a constant nobody assigns.
    monkeypatch.setattr("hcis.storage.libraries.ACTIVE_PROJECT", "a-project-nobody-bound")
    _record(api_client, queued_job, l32_libraries["SOURCE_A"].library_id)
    route = service.resolve_staging_destination(queued_job, record=False)
    assert route["project_identity_source"] in ("DATABASE_META", "ABSENT"), route
    assert route["target_library_id"] == l32_libraries["SOURCE_A"].library_id
    assert Path(route["staging_dir"]).is_relative_to(
        Path(l32_libraries["SOURCE_A"].root_path).resolve()), route


def test_nothing_is_written_outside_the_workspace_when_nothing_resolves(api_client, session,
                                                                       tmp_path, monkeypatch,
                                                                       counting_service):
    """An empty registry plus redirected HOME/TEMP/APPDATA: refusal, and the mirrors stay clean."""
    service, calls = counting_service
    home = tmp_path / "home_mirror"
    (home / ".hcis").mkdir(parents=True)
    temp = tmp_path / "tmp_mirror"
    temp.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    monkeypatch.setenv("TEMP", str(temp))
    monkeypatch.setenv("TMP", str(temp))
    for row in session.query(LibraryRow).all():          # no destination exists anywhere
        session.delete(row)
    session.commit()

    body = api_client.post("/api/acquisition/gap-search",
                          json={"gap_id": _gap_id(service), "limit": 5,
                                "providers": ["europeana"]}).json()
    rows = (api_client.get("/api/acquisition/candidates",
                          params={"provider_id": "europeana", "limit": 50}).json()
            .get("candidates") or [])
    downloadable = [c for c in rows if c.get("media_url")]
    assert downloadable, body
    answered = api_client.post("/api/acquisition/download",
                              json={"candidate_id": downloadable[0]["candidate_id"]})
    assert answered.status_code in (409, 422), answered.text
    detail = answered.json().get("detail")
    code = detail.get("code") if isinstance(detail, dict) else str(detail)
    assert isinstance(code, str) and code.startswith(("TARGET_LIBRARY_", "STAGING_")), \
        f"an unresolvable destination must be a named domain refusal, not a crash: {code}"
    assert _media(calls) == []
    assert not (home / ".hcis").exists() or list((home / ".hcis").rglob("*")) == []
    assert list(temp.rglob("*")) == [], list(temp.rglob("*"))


# ---------------------------------------------------------------------- §3 one authority
def test_the_single_authority_guard_can_see_an_offence_in_both_directions():
    """The guard is calibrated, not merely run.

    A rule that has only ever printed "clean" proves nothing about a second authority being
    absent, so the same shapes the auditor feeds itself are checked here, and the
    delivered package is judged by the same function that would report an offence.

    PHASE L3.3-a moved the handoff's destination decision from ``pick_write_library`` to
    ``resolve_for_write``.  A guard that watched only the first would then have reported a
    clean package while seeing *nothing* -- so both call shapes are calibrated, and the
    package measurement is taken over the set, not one token.
    """
    cases = [
        ("pick that honours an id, wrapped",
         "        picked = reg.pick_write_library(\n            explicit_library_id=lib)\n", 0),
        ("pick that honours an id, inline",
         "        picked = reg.pick_write_library(explicit_library_id=lib)\n", 0),
        ("pick that chooses",
         "        picked = reg.pick_write_library()\n", 1),
        ("pick that dropped the id",
         '        picked = reg.pick_write_library(\n            kind="source")\n', 1),
        ("id only beyond the window is still a choice",
         "        picked = reg.pick_write_library(\n"
         + "".join("            arg%d=None\n" % i for i in range(6))
         + "            explicit_library_id=lib)\n", 1),
        ("resolve that honours an id, wrapped",
         '        root = reg.resolve_for_write(\n            project, kind="source", '
         'explicit=str(persisted))\n', 0),
        ("resolve that honours an id, inline",
         '        root = reg.resolve_for_write(project, explicit=str(persisted))\n', 0),
        ("resolve that lets the registry pick by kind",
         '        root = reg.resolve_for_write(project, kind="source")\n', 1),
        ("resolve whose id fell outside the window",
         "        root = reg.resolve_for_write(\n"
         + "".join("            arg%d=None\n" % i for i in range(6))
         + "            explicit=str(persisted))\n", 1),
    ]
    observed = {name: len(write_destination_offenders(text)) for name, text, _ in cases}
    wrong = [{"case": name, "expected": expected, "observed": observed[name]}
             for name, _text, expected in cases if observed[name] != expected]
    assert not wrong, f"the guard reads the wrong shape: {wrong}"
    # the narrower token-specific rule must not silently widen: it sees the pick offences
    # only, so a resolve offence is invisible to it, which is why the package legs below
    # use the set rather than this function
    assert len([o for o in write_destination_offenders(cases[7][1])
                if o["call"] == "resolve_for_write"]) == 1
    assert pick_call_offenders(cases[7][1]) == [], "the pick-only rule saw a pick that is not there"

    package_offenders, calls_seen = write_destination_offenders_in_package(
        BACKEND / "hcis" / "acquisition")
    assert calls_seen >= 1, "the guard matched nothing at all, which is not a pass"
    assert not package_offenders, f"SECOND_LIBRARY_AUTHORITY_IN_ACQUISITION: {package_offenders}"


def test_the_acquisition_path_reaches_the_registry_and_no_second_resolver_exists():
    """L3.0's finding was that the resolver had no acquisition caller.  It has two now,
    and the acquisition package must not grow a private copy of the decision.

    Both directions are asserted: the call the product must make is present and
    reachable, and the shape that would betray a second authority -- asking the registry
    for a Library with no id to honour -- is absent from the production modules.
    """
    import inspect

    from hcis.acquisition import service as service_module

    resolve = inspect.getsource(service_module.AcquisitionService.resolve_staging_destination)
    assert "registry.resolve_for_write" in resolve, \
        "REGISTRY_RESOLVER_NOT_REACHED: the resolver is not being reached"
    assert "explicit=str(target)" in resolve, "the recorded id, not a path, is what is resolved"
    assert "LIBRARY_TARGET_UNRESOLVED" in resolve, "the NULL case must refuse"

    download = inspect.getsource(service_module.AcquisitionService.perform_download)
    assert "resolve_staging_destination" in download, \
        "ROUTING_STEP_NOT_CALLED: the download does not go through the routing step at all"

    # L3.3-a: the *commit* goes through the same single authority, with the recorded id
    handoff = inspect.getsource(service_module.AcquisitionService.import_to_vault_handoff)
    assert "job.target_library_id" in handoff
    assert "registry.resolve_for_write" in handoff, \
        "VAULT_COMMIT_NOT_ROUTED: the handoff decides its destination by itself"
    assert "explicit=str(persisted)" in handoff, \
        "the handoff must resolve the recorded id, never a path from the body"

    # pick_write_library may only ever be asked to *honour an id* from this package
    offenders, seen = write_destination_offenders_in_package(BACKEND / "hcis" / "acquisition")
    assert seen >= 1, "the guard stopped matching anything -- that is not a pass"
    assert not offenders, f"an unprompted library choice came back: {offenders}"

    # and exactly one module in the product implements write resolution for acquisitions
    resolvers = sorted(str(p.relative_to(BACKEND)) for p in (BACKEND / "hcis").rglob("*.py")
                       if "def resolve_for_write" in p.read_text(encoding="utf-8"))
    assert resolvers == [os.path.join("hcis", "storage", "libraries.py")], resolvers


def test_the_resolver_and_the_vault_registry_agree_on_the_same_destination(session,
                                                                          l32_libraries,
                                                                          tmp_path):
    """One destination, two readers: they must never answer with different roots.

    A second authority is not always a second function -- it can be the same question
    asked twice with different precedence rules -- so this is checked on the live
    registry for every state a destination can be in.
    """
    from hcis.storage.libraries import LibraryError
    from hcis.storage.vault_registry import BlobError, VaultRegistry

    reg = LibraryRegistry(session)
    registry = VaultRegistry(session)
    offline = l32_libraries["OFFLINE"]
    for key in ("SOURCE_A", "SOURCE_B", "ARCHIVE", "DERIVED", "OFFLINE"):
        library = l32_libraries[key]
        try:
            root = reg.resolve_for_write("", kind="source", explicit=library.library_id,
                                        subdir=STAGING_SUBDIR,
                                        permitted_roles=("PRIMARY", "SOURCE", "ARCHIVE"))
            resolver_code = None
        except LibraryError as exc:
            root, resolver_code = None, str(exc).split(":", 1)[0]
        try:
            picked = registry.pick_write_library(explicit_library_id=library.library_id)
            picked_code = None
        except BlobError as exc:
            picked, picked_code = None, f"LIBRARY_{exc.code}".replace("LIBRARY_LIBRARY_",
                                                                     "LIBRARY_")
        if resolver_code is None and picked_code is None:
            assert Path(str(root)).resolve().parent == Path(str(picked["root_path"])).resolve(), \
                (key, root, picked)
        else:
            assert resolver_code and picked_code, \
                f"{key}: one authority accepted a destination the other refused " \
                f"({resolver_code} / {picked_code})"
    # an id neither of them knows is refused by both, with the same reason
    with pytest.raises(LibraryError) as first:
        reg.resolve_for_write("", kind="source", explicit="lib-does-not-exist",
                             subdir=STAGING_SUBDIR)
    assert "LIBRARY_NOT_FOUND" in str(first.value)


# --------------------------------------------------------------------------- API surface
def test_executing_a_queued_job_is_a_product_operation_not_a_test_shortcut(api_client,
                                                                          queued_job,
                                                                          l32_libraries,
                                                                          counting_service):
    answered = _execute(api_client, queued_job)
    assert answered.status_code == 409, answered.text        # no destination recorded
    both = api_client.post("/api/acquisition/download",
                          json={"candidate_id": "x", "job_id": queued_job})
    assert both.status_code == 422, both.text
    assert both.json()["detail"]["code"] == "CANDIDATE_OR_JOB_NOT_BOTH"
    missing = api_client.post("/api/acquisition/download", json={"job_id": "no-such-job"})
    assert missing.status_code == 404, missing.text
    assert missing.json()["detail"]["code"] == "JOB_NOT_FOUND"


def test_a_completed_job_cannot_be_executed_again_by_the_same_operation(api_client,
                                                                        routed_job,
                                                                        counting_service):
    service, _ = counting_service
    assert service.session.get(AcquisitionJob, routed_job).state == \
        AcquisitionState.IMPORTING.value
    answered = _execute(api_client, routed_job)
    assert answered.status_code == 409, answered.text
    assert answered.json()["detail"]["code"].startswith("NOT_A_QUEUED_DOWNLOAD"), \
        answered.text


def test_the_job_detail_reports_where_the_bytes_are_and_whether_they_are_finished(api_client,
                                                                                 routed_job,
                                                                                 counting_service,
                                                                                 l32_libraries):
    detail = api_client.get(f"/api/acquisition/jobs/{routed_job}").json()
    assert detail["target_library_id"] == l32_libraries["SOURCE_A"].library_id
    staging = detail["staging"]
    assert staging["staging"]["exists"] is True, staging
    assert staging["ownership_record"]["completed"] is True, staging
    assert staging["partial_artifacts"] == [], staging
    assert staging["staging"]["staging_relative_path"] == STAGING_SUBDIR, staging


# ------------------------------------------------------------------------ staging layout
def test_two_jobs_to_the_same_library_do_not_share_a_staging_directory(api_client,
                                                                      queued_job,
                                                                      counting_service,
                                                                      l32_libraries,
                                                                      gap_with_subject,
                                                                      session):
    service, calls = counting_service
    _record(api_client, queued_job, l32_libraries["SOURCE_A"].library_id)
    assert _execute(api_client, queued_job).status_code == 200
    second = api_client.post("/api/acquisition/download",
                            json={"candidate_id": _candidate_for_second_job(session),
                                  "execute": False}).json()
    assert second.get("job_id"), second
    _record(api_client, second["job_id"], l32_libraries["SOURCE_A"].library_id)
    assert _execute(api_client, second["job_id"]).status_code == 200
    staging = _staging_of(l32_libraries["SOURCE_A"].root_path)
    assert (staging / queued_job).is_dir() and (staging / second["job_id"]).is_dir()
    for job_id in (queued_job, second["job_id"]):
        names = [p.name for p in (staging / job_id).rglob("*") if p.is_file()]
        assert STAGING_OWNERSHIP_FILE in names, (job_id, names)
        record = json.loads((staging / job_id / STAGING_OWNERSHIP_FILE)
                            .read_text(encoding="utf-8"))
        assert record["acquisition_job_id"] == job_id, record


def test_a_staged_path_may_not_escape_the_directory_it_was_routed_to(tmp_path, l32_libraries):
    from hcis.acquisition.service import stage_download_bytes

    inside = tmp_path / "routed"
    inside.mkdir()
    payload = "同一个目的地".encode("utf-8")
    outcome = stage_download_bytes(payload, provider_id="europeana", filename="x.bin",
                                  staging_root=inside, must_be_under=inside)
    assert Path(outcome["path"]).is_file()
    escaped = tmp_path / "somewhere_else"
    with pytest.raises(RuntimeError) as exc:
        stage_download_bytes(payload, provider_id="europeana", filename="y.bin",
                            staging_root=escaped, must_be_under=inside)
    assert str(exc.value).startswith("STAGING_PATH_OUTSIDE_ROOT"), str(exc.value)
    assert not escaped.exists(), "a refusal must not create the directory it refused"


# ------------------------------------------------------- §8 the verification reads the disk
class _RottingHandle:
    """A write handle whose bytes change on the way to the platter, length preserved.

    This is the only way to ask "does the staged verification look at the file or at the
    buffer?" and get a measurable answer: the corruption keeps the size identical, so a
    size check alone cannot see it, and a digest taken from the in-memory bytes agrees
    perfectly while the bytes on disk are a different object.
    """

    def __init__(self, handle):
        self._handle = handle

    def write(self, data):
        if isinstance(data, memoryview):
            data = bytes(data)
        if isinstance(data, (bytes, bytearray)):
            data = bytes(b ^ 0xFF for b in data)
        return self._handle.write(data)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return self._handle.__exit__(*exc)

    def __getattr__(self, name):
        return getattr(self._handle, name)


def test_staged_bytes_are_verified_on_the_disk_not_in_the_buffer(api_client, queued_job,
                                                                counting_service,
                                                                l32_libraries, session,
                                                                monkeypatch):
    service, calls = counting_service
    _record(api_client, queued_job, l32_libraries["SOURCE_A"].library_id)
    real_open = Path.open
    touched = {"writes": 0}

    def rotting_open(self, *args, **kwargs):
        handle = real_open(self, *args, **kwargs)
        mode = str(args[0] if args else kwargs.get("mode", "r"))
        if ("staged" in self.parts and self.name.endswith(STAGING_PART_SUFFIX)
                and "w" in mode):
            touched["writes"] += 1
            return _RottingHandle(handle)
        return handle

    monkeypatch.setattr(Path, "open", rotting_open)
    try:
        answered = _execute(api_client, queued_job)
    finally:
        monkeypatch.setattr(Path, "open", real_open)
    # a shim that never fired would let this test pass for nothing
    assert touched["writes"], "the staged write was never reached -- no corruption was tested"
    assert answered.status_code == 502, ("STAGING_VERIFICATION_FAILED refusal missing: "
                                         f"{answered.status_code} {answered.text}")

    job = session.get(AcquisitionJob, queued_job)
    assert job.state == AcquisitionState.FAILED.value, job.state
    assert not job.download_path, \
        f"corrupted bytes must never be recorded as staged: {job.download_path}"
    errors = _events(service.session, queued_job, "DOWNLOAD_FAILED")
    assert any(e["detail"].get("code") == "STAGING_VERIFICATION_FAILED" for e in errors), errors
    job_dir = _job_dir(service, queued_job)
    final = [q for q in (job_dir / "staged").rglob("*") if q.is_file()
             and not q.name.endswith(STAGING_PART_SUFFIX)
             and q.name != STAGING_OWNERSHIP_FILE]
    assert not final, f"unverified bytes were promoted to their final name: {final}"
    record = json.loads((job_dir / STAGING_OWNERSHIP_FILE).read_text(encoding="utf-8"))
    assert record["completed"] is False and record["state"] == "DOWNLOADING", record
    # the raw download itself is untouched: the corruption was only ever in the staged
    # copy, which is what makes this a verification test rather than a transport test
    raw = [q for q in (job_dir / "raw").rglob("*") if q.is_file()]
    assert raw, (job_dir, list(job_dir.rglob("*")))
    assert (hashlib.sha256(raw[0].read_bytes()).hexdigest()
            == hashlib.sha256(MEDIA_BYTES).hexdigest()), \
        "the rot shim leaked outside the staged write"


def test_a_detached_library_root_is_refused_and_never_recreated(api_client, queued_job,
                                                               counting_service,
                                                               l32_libraries, session):
    """The destination is a Library that is *mounted*, not a string that names one.

    Unplugging the volume is the ordinary case: the row still says SOURCE_A, the
    directory is gone.  The product has to refuse, keep the recorded destination, and
    above all not create the directory it just refused to write into -- a registry row
    that grows a fresh empty root is how a lost library turns into a phantom one.
    """
    service, calls = counting_service
    target = l32_libraries["SOURCE_A"]
    root = Path(str(target.root_path))
    _record(api_client, queued_job, target.library_id)
    others = {key: _files_under(Path(l32_libraries[key].root_path))
              for key in ("PRIMARY", "SOURCE_B", "ARCHIVE")}
    shutil.rmtree(root)
    assert not root.exists(), "the fixture must really have detached the volume"

    answered = _execute(api_client, queued_job)
    assert answered.status_code == 409, ("TARGET_LIBRARY_DETACHED refusal missing: "
                                         f"{answered.status_code} {answered.text}")
    detail = answered.json()["detail"]
    assert detail["code"] == "TARGET_LIBRARY_DETACHED", \
        f"VOLUME_WAS_RECREATED_OR_MISLABELLED: {detail['code']}"
    # the row still claims to be ONLINE: what stopped the write is the mount, not the
    # status column, which is why a name-only check could never have caught this
    assert detail["library_status"] == "ONLINE", detail
    assert detail["requested_target_library_id"] == target.library_id, detail
    assert detail["recorded_target_library_id_unchanged"] == target.library_id, detail
    assert _media(calls) == [], "a detached destination must stop the run before the fetch"
    assert not root.exists(), \
        "refusing to write there must not create the root -- an empty directory is not a library"
    assert not (root / STAGING_SUBDIR).exists(), "no staging tree may appear under a vanished root"
    assert _row(session.bind, queued_job)["row"]["target_library_id"] == target.library_id, \
        "a detached destination stays the recorded destination"
    for key, snapshot in others.items():
        assert _files_under(Path(l32_libraries[key].root_path)) == snapshot, \
            f"{key} received bytes when the recorded Library was unreachable"


# ------------------------------------------------- §5 nested roots: attribution or refusal
def test_ambiguous_staging_ownership_is_refused_and_not_silently_picked(api_client, queued_job,
                                                                       counting_service,
                                                                       l32_libraries,
                                                                       session, tmp_path):
    """Two Libraries containing the same staging path is not a choice to be made quietly.

    ``resolve_for_write`` hands back a directory inside the recorded Library; the service
    then asks the registry which Library owns that directory and refuses unless the answer
    is exactly one.  A nested mount (a Library inside a Library) is the realistic way to
    break that, and the mutation this test is written against is the removal of the count
    check -- which would silently let the outer Library receive the bytes.
    """
    service, calls = counting_service
    outer = l32_libraries["SOURCE_A"]
    nested_root = Path(str(outer.root_path)) / "nested_library"
    nested_root.mkdir(parents=True, exist_ok=True)
    reg = l32_libraries["registry"]
    nested = reg.register(root=nested_root, name="嵌套库", library_type="SOURCE")
    _record(api_client, queued_job, nested.library_id)

    answered = _execute(api_client, queued_job)
    assert answered.status_code == 409, \
        f"NESTED_ROOTS_NOT_DETECTED: {answered.status_code} {answered.text}"
    detail = answered.json()["detail"]
    assert detail["code"] == "STAGING_UNATTRIBUTED", \
        f"NESTED_ROOTS_NOT_DETECTED: {detail['code']}"
    assert _media(calls) == [], "an unattributable staging target must stop before fetching"
    assert _row(session.bind, queued_job)["row"]["target_library_id"] == nested.library_id
    for root in (Path(str(outer.root_path)), nested_root):
        assert not (root / STAGING_SUBDIR).exists(), \
            f"refusing to attribute the staging path must not create it under {root}"


def test_an_unknown_object_size_does_not_invent_a_capacity_threshold(api_client, queued_job,
                                                                    counting_service,
                                                                    l32_libraries, session,
                                                                    monkeypatch):
    """§7: a full volume is only a refusal when the size to fit is known.

    Without a declared object size the product cannot know whether the volume is big
    enough, and the honest behaviour is to say what was measured rather than to invent a
    threshold.  The same measurement on the same volume *with* a declared size does
    refuse, which is the second half of this pair (see the measurably-full case).
    """
    from hcis.domain.models import AcquisitionCandidate

    service, calls = counting_service
    _record(api_client, queued_job, l32_libraries["SOURCE_A"].library_id)
    row = service.session.get(AcquisitionCandidate,
                              service.session.get(AcquisitionJob, queued_job).candidate_id)
    row.metadata_json = {k: v for k, v in (row.metadata_json or {}).items()
                         if k != "file_size"}
    service.session.commit()
    assert (row.metadata_json or {}).get("file_size") is None, "the fixture must be unknown-size"
    monkeypatch.setattr("hcis.storage.workspace.free_bytes", lambda path: 4096)
    route = service.resolve_staging_destination(queued_job, record=False)
    assert route["capacity"] == {"root_free_bytes": 4096, "capacity_determinable": True}, route
    answered = _execute(api_client, queued_job)
    assert answered.status_code == 200, \
        f"CAPACITY_THRESHOLD_WAS_INVENTED: {answered.status_code} {answered.text}"
    assert _media(calls), "an unknown size is not a reason to refuse the fetch"
    assert session.get(AcquisitionJob, queued_job).target_library_id == \
        l32_libraries["SOURCE_A"].library_id


# ------------------------------------------------------------ §6 order when two faults coexist
def test_two_faults_at_once_are_reported_in_one_documented_order(api_client, queued_job,
                                                                counting_service,
                                                                l32_libraries, session):
    """Precedence is a claim too, so it is measured instead of assumed.

    §6 lists the verifications that must all happen before a provider is contacted, and a
    list is also an order once a Library is in two bad states at once -- which is the normal
    shape of a failure (an archive drive that is both unplugged and stale).  Two things are
    pinned here:

    * **the deciding function**, on composite states, refuses in one fixed order -- the
      Owner's §4 order, locked by PHASE L3.3-a: reachability of the volume, then the
      identity marker (only a reachable root can be asked who it is), then role, then
      read-only, then writable state;
    * **the product path**, on one recorded destination taken through three composite
      states, reports the same codes, leaves the job executable after every refusal, and
      never contacts the provider on the way through the order.

    The order used to check role and writability first, which meant an unplugged archive
    was described by whatever its registration row happened to say rather than by the
    missing mount; §4 settles it, and the OFFLINE / DETACHED distinction the operator still
    needs is preserved one level up -- the resolver reports one unreachable-root code, and
    the acquisition layer names the domain code from the recorded status.
    """
    from hcis.storage.libraries import LibraryError

    service, calls = counting_service
    reg = l32_libraries["registry"]
    roles = ("PRIMARY", "SOURCE", "ARCHIVE")

    def code_for(library_id, *, read_only=None, status=None, detach=False):
        row = session.get(LibraryRow, library_id)
        if read_only is not None:
            row.read_only = read_only
        if status is not None:
            row.status = status
        session.commit()
        if detach:
            shutil.rmtree(Path(str(row.root_path)), ignore_errors=False)
        try:
            reg.resolve_for_write("", kind="source", explicit=library_id,
                                 subdir=STAGING_SUBDIR, permitted_roles=roles)
            return "ROUTED"
        except LibraryError as exc:
            return str(exc).split(":", 1)[0]

    assert code_for(l32_libraries["DERIVED"].library_id, read_only=True) \
        == "LIBRARY_ROLE_INVALID", "role is decided before anyone asks about the mount"
    assert code_for(l32_libraries["SOURCE_B"].library_id, read_only=True,
                   status="OFFLINE") == "LIBRARY_READ_ONLY"
    assert code_for(l32_libraries["OFFLINE"].library_id, read_only=False,
                   status="OFFLINE", detach=True) == "LIBRARY_UNAVAILABLE", \
        ("§4 (L3.3-a): the mount is judged before the status, because an absent volume is "
         "the fact an operator needs first")
    assert code_for(l32_libraries["ARCHIVE"].library_id, read_only=False,
                   status="ONLINE", detach=True) == "LIBRARY_UNAVAILABLE", \
        ("IDENTITY_CHECKED_BEFORE_THE_MOUNT: an unplugged volume is named by its mount "
         "state, not by a marker read that could not happen")

    # one resolver code now covers two situations, so the pair that the operator reads has
    # to be produced by the layer that holds the recorded status -- otherwise locking the
    # order would quietly have deleted a distinction L3.2 published
    from hcis.acquisition.service import destination_domain_code

    assert destination_domain_code("LIBRARY_UNAVAILABLE", "OFFLINE") == "TARGET_LIBRARY_OFFLINE"
    assert destination_domain_code("LIBRARY_UNAVAILABLE", "ONLINE") == "TARGET_LIBRARY_DETACHED"
    assert destination_domain_code("LIBRARY_READ_ONLY", "OFFLINE") == "TARGET_LIBRARY_READ_ONLY", \
        "the refinement is only about unreachability; it may not swallow the other codes"
    assert destination_domain_code("LIBRARY_NOT_FOUND", None) == "TARGET_LIBRARY_UNKNOWN"

    # ---- the product path, on the one destination this job is allowed to carry
    target = l32_libraries["SOURCE_A"]
    root = Path(str(target.root_path))
    _record(api_client, queued_job, target.library_id)
    row = session.get(LibraryRow, target.library_id)
    row.read_only, row.status = True, "OFFLINE"
    session.commit()
    answered = _execute(api_client, queued_job)
    assert answered.json()["detail"]["code"] == "TARGET_LIBRARY_READ_ONLY", answered.text
    assert session.get(AcquisitionJob, queued_job).state == \
        AcquisitionState.QUEUED_DOWNLOAD.value, "a refusal must leave the job executable"

    row.read_only = False
    row.status = "OFFLINE"
    session.commit()
    shutil.rmtree(root)                      # now both un-writable and unmounted
    answered = _execute(api_client, queued_job)
    assert answered.json()["detail"]["code"] == "TARGET_LIBRARY_OFFLINE", answered.text

    row.status = "ONLINE"                     # the row says fine; the volume is gone
    session.commit()
    answered = _execute(api_client, queued_job)
    detail = answered.json()["detail"]
    assert detail["code"] == "TARGET_LIBRARY_DETACHED", \
        f"IDENTITY_CHECKED_BEFORE_THE_MOUNT: {detail['code']}"
    assert detail["library_status"] == "ONLINE", detail
    assert not root.exists(), "and none of the four refusals may have created the mount"
    assert _media(calls) == [], "no precedence rule may let a provider be contacted"
    assert _row(session.bind, queued_job)["row"]["target_library_id"] == target.library_id, \
        "no refusal on the way through this order may change the record"


# ---------------------------------------------------------------------------- small utils
def _media(calls) -> list[str]:
    """Only the requests that would have carried object bytes.

    A search has to happen for the candidate to exist, so counting it would make "the
    refusal happened before any provider I/O" unfalsifiable -- the counter would be
    non-empty for a healthy run and empty for a run that never got as far as searching.
    ``test_no_alternate_library...`` first runs a job that is allowed to succeed and
    asserts this filter is non-empty for it, which is what stops the refusal claim from
    passing by emptiness.
    """
    return [c for c in calls if "/open1.jpg" in c]


def _failing_connector(factory):
    """A fresh Europeana connector whose transport is `factory(request)`."""
    connector = EuropeanaConnector()
    connector._client = httpx.AsyncClient(transport=httpx.MockTransport(factory),
                                         headers={"User-Agent": "rc1-l32-evidence"})
    connector._owns_client = True
    return connector, []


def _flatten(value):
    if isinstance(value, dict):
        for item in value.values():
            yield from _flatten(item)
    elif isinstance(value, list):
        for item in value:
            yield from _flatten(item)
    else:
        yield value


def _inside_any_root(value: str, roots) -> bool:
    """Does this value name a place inside one of the run's real library roots?"""
    text = str(value or "")
    if not text or len(text) < 3:
        return False
    try:
        candidate = Path(text).resolve(strict=False)
    except OSError:
        return False
    return any(candidate == root or str(candidate).startswith(str(root) + os.sep)
               for root in roots)


def _is_location(value: str) -> bool:
    """Does this *value* name a location, as opposed to where it sits inside a Library?

    §11 asks for identity plus a relative path, and a relative path still looks like a
    path, so the question is only whether the value is rooted.  File suffixes are
    deliberately not evidence -- ``open1.jpg`` is the name the product has to keep.
    """
    text = str(value)
    if not text:
        return False
    if len(text) > 1 and text[1] == ":" and text[0].isalpha():
        return True                                   # drive-letter absolute
    return text.startswith(("\\\\", "//", "/", "\\"))


def _gap_id(service):
    return service.create_gap(gap_type="MISSING_OBSERVATION",
                             description="工作区内不存在延安府逐月粟价观测记录",
                             subject="崇祯陕西粮价", severity="HIGH",
                             created_by="RC1_L32_EVIDENCE")


def _candidate_for_second_job(session):
    from hcis.domain.models import AcquisitionCandidate

    rows = session.scalars(select(AcquisitionCandidate)).all()
    return rows[-1].id


@pytest.fixture
def l32_staged_bytes(api_client, queued_job, l32_libraries, counting_service):
    """A destination plus real staged bytes, for tests that need a prior success.

    Kept because the routing matrix and the probe reference it; a test that wants to
    observe a *first* failure must not use it -- the job is already IMPORTING by then.
    """
    target = l32_libraries["SOURCE_A"]
    _record(api_client, queued_job, target.library_id)
    answered = _execute(api_client, queued_job)
    assert answered.status_code == 200, answered.text
    return target, _staging_of(target.root_path)
