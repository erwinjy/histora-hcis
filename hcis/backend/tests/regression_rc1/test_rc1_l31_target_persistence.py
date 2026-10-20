"""PHASE L3.1: the acquisition destination is a persisted fact, and nothing more.

L3.0 measured that ``target_library_id`` existed only as a call argument and as JSON
inside the event ledger, so a crash or a restart could not tell anyone which library an
acquisition was meant for (``AcquisitionJob`` had no such column, and ``Job.payload_json``
carried only ``{"candidate_id": ...}``).

These tests pin the L3.1 contract, deliberately narrow:

  * the destination is stored on the domain object as a **library id**, never a path;
  * it survives a session close, an engine reopen, and a reopen from another process;
  * selecting is idempotent, and re-selecting a *different* library is a named refusal --
    silently moving a job's destination is the failure this record exists to end;
  * only libraries that can hold originals are acceptable destinations;
  * availability is not identity: a target that later goes OFFLINE or READ_ONLY keeps the
    record, because clearing it would destroy the fact we just preserved;
  * **nothing else changes**: no bytes staged or moved, the vault handoff still decides
    from its own argument, the job does not advance, and no process-global is touched.
    Routing is L3.2/L3.3, and a persistence patch that also routed would make the two
    impossible to audit separately.

Plus the storage half: a pre-L3.1 database must *gain the column* at boot -- ``create_all``
never alters an existing table and production does not run Alembic, so migration 0006 and
``init_db`` call the same ``hcis.storage.schema_upgrades.apply``.
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
import sqlite3
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

# session / workspace / tmp_path come from tests/conftest.py; these come from the
# shared harness, which is not a conftest and therefore has to be imported.
from rc1_harness import (acq_service, api_client, gap_with_subject,  # noqa: F401
                         fresh_session, stub_connectors)

from hcis.acquisition.service import AcquisitionService, TargetLibraryError
from hcis.domain.models import AcquisitionCandidate, Base
from hcis.domain.models_ext import AcquisitionEvent, AcquisitionJob
from hcis.storage import schema_upgrades
from hcis.storage.libraries import LibraryRegistry

BACKEND = Path(__file__).resolve().parents[2]
RULE = ("0006_acquisition_target_library", "acquisition_jobs", "target_library_id",
        "VARCHAR", "ix_acquisition_jobs_target_library_id")


# --------------------------------------------------------------------------- helpers
def _files_under(root: Path) -> dict[str, str]:
    """Every file under ``root`` with its digest -- the 'nothing was written' witness."""
    out: dict[str, str] = {}
    if not root.exists():
        return out
    for path in sorted(root.rglob("*")):
        if path.is_file():
            out[str(path.relative_to(root)).replace("\\", "/")] = hashlib.sha256(
                path.read_bytes()).hexdigest()
    return out


def _row(engine, job_id: str) -> dict:
    """Read the job straight out of SQLite: no ORM, no identity map, no process memory."""
    with engine.begin() as conn:
        cols = [r[1] for r in conn.execute(text("PRAGMA table_info(acquisition_jobs)")).all()]
        row = conn.execute(text("SELECT * FROM acquisition_jobs WHERE id = :i"),
                           {"i": job_id}).mappings().first()
    return {"columns": cols, "row": dict(row) if row else None}


def _ledger(session, job_id: str, event_type: str) -> list[dict]:
    return [e.detail_json for e in session.query(AcquisitionEvent).filter_by(
        job_id=job_id, event_type=event_type).all()]


@pytest.fixture
def l31_libraries(session, tmp_path):
    reg = LibraryRegistry(session)
    libs = {}
    for key, kind, name in (("PRIMARY", "PRIMARY", "主库"),
                            ("SOURCE_A", "SOURCE", "史料库A"),
                            ("SOURCE_B", "SOURCE", "史料库B"),
                            ("DERIVED", "DERIVED", "派生库"),
                            ("ARCHIVE", "ARCHIVE", "档案库")):
        libs[key] = reg.register(root=tmp_path / f"lib_{key.lower()}", name=name,
                                 library_type=kind)
    libs["registry"] = reg
    return libs


@pytest.fixture
def l31_queued_job(api_client, gap_with_subject, l31_libraries):
    """A job the product queued for itself, with NO destination recorded and no bytes.

    This is the shape PHASE L3.1 always described -- a row whose destination is NULL
    because nobody has chosen one.  PHASE L3.2's correction made that meaningful at
    execution time too: an unrecorded destination is refused rather than filled in by
    whoever happened to have a writable library on the shelf.  So the tests about the
    record keep this fixture, and the tests that need real staged bytes ask for
    ``l31_job``, which records a destination and then executes.
    """
    body = api_client.post("/api/acquisition/gap-search",
                           json={"gap_id": gap_with_subject, "limit": 5,
                                 "providers": ["europeana"]}).json()
    rows = (api_client.get("/api/acquisition/candidates",
                           params={"provider_id": "europeana", "limit": 50})
            .json().get("candidates") or [])
    downloadable = [c for c in rows if c.get("media_url")]
    assert downloadable, f"the stub provider must surface a downloadable candidate: {rows[:2]}"
    queued = api_client.post("/api/acquisition/download",
                            json={"candidate_id": downloadable[0]["candidate_id"],
                                  "execute": False}).json()
    assert queued.get("executed") is False, queued
    assert queued.get("job_id"), queued
    return queued["job_id"]


@pytest.fixture
def l31_job(api_client, l31_queued_job, l31_libraries):
    """A job created by the product's own routes, with real staged bytes.

    PHASE L3.2 made the recorded destination a precondition of executing, so this
    fixture performs the two steps the product performs -- record the destination
    through ``POST /jobs/{id}/target``, then execute the queued job through
    ``POST /download`` with a ``job_id``.  The bytes therefore arrive by the routed
    path, which is the path the rest of the suite is asserting about.
    """
    recorded = api_client.post(f"/api/acquisition/jobs/{l31_queued_job}/target",
                              json={"target_library_id": l31_libraries["SOURCE_A"].library_id})
    assert recorded.status_code == 200, recorded.json()
    downloaded = api_client.post("/api/acquisition/download",
                                json={"job_id": l31_queued_job}).json()
    assert downloaded.get("job_id") == l31_queued_job, downloaded
    return l31_queued_job


def _candidate(session, candidate_id: str) -> str:
    """A stored candidate -- the row an earlier search would have left behind."""
    session.add(AcquisitionCandidate(id=candidate_id, provider_id="europeana",
                                     external_id=f"ext-{candidate_id}", title="延安府粟价",
                                     metadata_json={"media_url": "https://example.invalid/x.pdf"},
                                     rights_json={}, acquisition_mode="METADATA_AND_LINK"))
    session.commit()
    return candidate_id


# ------------------------------------------------------------------ persistence itself
def test_a_fresh_job_has_no_destination_and_that_is_null_not_a_guess(api_client,
                                                                     l31_queued_job,
                                                                     l31_libraries,
                                                                     workspace):
    """NULL means nobody chose -- and PHASE L3.2 refuses to guess on the operator's behalf.

    The first half is L3.1's original claim.  L3.2's correction adds the second half:
    executing a job whose destination was never recorded is a named refusal, and the
    registry is not allowed to fill the gap with the SOURCE or PRIMARY library that
    happens to be writable.  Asserting the refusal here as well is what stops the NULL
    from being "not a guess" in the record while being guessed at by the executor.
    """
    before = api_client.get(f"/api/acquisition/jobs/{l31_queued_job}/target").json()
    assert before["target_library_id"] is None
    assert before["selected"] is False
    raw = _row(workspace["engine"], l31_queued_job)
    assert "target_library_id" in raw["columns"], raw["columns"]
    assert raw["row"]["target_library_id"] is None

    refused = api_client.post("/api/acquisition/download", json={"job_id": l31_queued_job})
    assert refused.status_code == 409, refused.text
    assert refused.json()["detail"]["code"] == "TARGET_LIBRARY_UNRESOLVED", refused.json()
    # nothing was chosen, nothing was written, and the record is still a statement of
    # "nobody has decided" rather than of a decision the process made up
    assert _row(workspace["engine"], l31_queued_job)["row"]["target_library_id"] is None
    for key in ("PRIMARY", "SOURCE_A", "SOURCE_B", "ARCHIVE"):
        staging = Path(l31_libraries[key].root_path) / "acquisition_staging"
        assert not staging.exists(), f"{key} received staging bytes for an undecided job"


def test_assigning_stores_the_library_id_on_the_domain_row(api_client, l31_queued_job, l31_libraries,
                                                          workspace):
    target = l31_libraries["SOURCE_A"].library_id
    outcome = api_client.post(f"/api/acquisition/jobs/{l31_queued_job}/target",
                              json={"target_library_id": target}).json()
    assert outcome["target_library_id"] == target
    assert outcome["changed"] is True
    assert _row(workspace["engine"], l31_queued_job)["row"]["target_library_id"] == target


def test_a_reopened_session_sees_the_same_destination(api_client, l31_job, l31_libraries,
                                                     fresh_session):
    target = l31_libraries["SOURCE_A"].library_id
    api_client.post(f"/api/acquisition/jobs/{l31_job}/target",
                    json={"target_library_id": target})
    reopened = fresh_session()
    try:
        row = reopened.execute(text(
            "SELECT target_library_id FROM acquisition_jobs WHERE id = :i"),
            {"i": l31_job}).scalar()
        assert row == target, f"a new session must read the committed value, saw {row!r}"
    finally:
        reopened.close()


def test_a_separate_process_reads_the_same_destination(api_client, l31_job, l31_libraries,
                                                      workspace):
    """The restart proof, with no interpreter state shared with the writer.

    A new engine on the same file, or even a new Session, still lives in the process that
    wrote the value.  Only another process reading the database answers the question the
    Owner actually asked: does the decision survive the process ending?
    """
    target = l31_libraries["SOURCE_A"].library_id
    api_client.post(f"/api/acquisition/jobs/{l31_job}/target",
                    json={"target_library_id": target})
    database = Path(workspace["paths"].database)
    probe = (
        "import json, sqlite3, sys\n"
        "conn = sqlite3.connect(sys.argv[1])\n"
        "cols = [r[1] for r in conn.execute('PRAGMA table_info(acquisition_jobs)')]\n"
        "value = conn.execute('SELECT target_library_id FROM acquisition_jobs WHERE id = ?', "
        "(sys.argv[2],)).fetchone()[0]\n"
        "print(json.dumps({'columns': cols, 'target': value}))\n"
    )
    proc = subprocess.run([sys.executable, "-c", probe, str(database), l31_job],
                          capture_output=True, text=True, cwd=str(BACKEND))
    assert proc.returncode == 0, proc.stderr[-800:]
    seen = json.loads(proc.stdout.strip().splitlines()[-1])
    assert seen["target"] == target, f"another process must see the same destination: {seen}"
    assert "target_library_id" in seen["columns"], seen["columns"]


# --------------------------------------------------------------------- write contract
def test_assigning_the_same_library_twice_is_idempotent(api_client, session, l31_queued_job,
                                                       l31_libraries):
    target = l31_libraries["SOURCE_A"].library_id
    first = api_client.post(f"/api/acquisition/jobs/{l31_queued_job}/target",
                            json={"target_library_id": target}).json()
    second = api_client.post(f"/api/acquisition/jobs/{l31_queued_job}/target",
                             json={"target_library_id": target}).json()
    assert first["changed"] is True and second["changed"] is False
    assert second["idempotent"] is True
    assigned = _ledger(session, l31_queued_job, "TARGET_LIBRARY_ASSIGNED")
    assert len(assigned) == 1, f"the same fact recorded twice is two accounts of the truth: {assigned}"


def test_a_second_different_destination_is_refused_and_changes_nothing(api_client, session,
                                                                      l31_job, l31_libraries,
                                                                      workspace):
    a = l31_libraries["SOURCE_A"].library_id
    b = l31_libraries["SOURCE_B"].library_id
    api_client.post(f"/api/acquisition/jobs/{l31_job}/target", json={"target_library_id": a})
    refusal = api_client.post(f"/api/acquisition/jobs/{l31_job}/target",
                              json={"target_library_id": b})
    assert refusal.status_code == 409, refusal.text
    detail = refusal.json()["detail"]
    assert detail["code"] == "TARGET_LIBRARY_ALREADY_SELECTED"
    assert detail["current_target_library_id"] == a
    assert detail["requested_target_library_id"] == b
    assert _row(workspace["engine"], l31_job)["row"]["target_library_id"] == a
    assert len(_ledger(session, l31_job, "TARGET_LIBRARY_ASSIGNED")) == 1


def test_an_unknown_library_is_refused_by_name(api_client, l31_queued_job, l31_libraries,
                                               workspace):
    """The registry has libraries in it; the id asked for is simply not one of them.

    A test that ran against an empty registry would pass for the wrong reason -- with a
    populated registry, an implementation that guesses "some library" cannot hide behind
    ``no libraries at all``.
    """
    refusal = api_client.post(f"/api/acquisition/jobs/{l31_queued_job}/target",
                              json={"target_library_id": "no-such-library"})
    assert refusal.status_code == 409, refusal.text
    assert refusal.json()["detail"]["code"] == "TARGET_LIBRARY_UNKNOWN"
    assert _row(workspace["engine"], l31_queued_job)["row"]["target_library_id"] is None


def test_a_filesystem_path_is_never_a_library_identity(api_client, session, l31_queued_job,
                                                      l31_libraries, workspace):
    """The one mistake that would undo this phase: storing *where* instead of *which*.

    Three separate claims, because an implementation can satisfy one and fail another: the
    value is refused; it never reaches the column; and it is not repeated back or written to
    the ledger, where a pasted path would outlive the request.
    """
    root = Path(l31_libraries["SOURCE_A"].root_path)
    for attempt in (str(root), str(root.parent), "C:\\Users\\someone\\Desktop\\史料"):
        refusal = api_client.post(f"/api/acquisition/jobs/{l31_queued_job}/target",
                                  json={"target_library_id": attempt})
        assert refusal.status_code == 409, (attempt, refusal.text)
        detail = refusal.json()["detail"]
        assert detail["code"] == "TARGET_LIBRARY_UNKNOWN"
        assert detail["input_shape"] in ("ABSOLUTE_PATH_WITH_DRIVE", "ABSOLUTE_PATH", "PATH_LIKE")
        for fragment in ("史料", "someone", str(root.parent)):
            assert fragment not in refusal.text, \
                f"the refusal repeated the caller's path: {fragment} -> {refusal.text}"
    stored = _row(workspace["engine"], l31_queued_job)["row"]["target_library_id"]
    assert stored is None, "a refused path must never reach the column"
    ledger = _ledger(session, l31_queued_job, "TARGET_LIBRARY_REFUSED")
    assert len(ledger) == 3, ledger
    for entry in ledger:
        assert not any(pathy(value) for value in _strings(entry.values())), \
            f"a refused attempt wrote a location into the ledger: {entry}"


def pathy(text: str) -> bool:
    """Does this string look like a filesystem location?"""
    return bool(re.match(r"^[A-Za-z]:[\\/]", text) or text.startswith(("\\\\", "/"))
                or ("\\" in text and "." in text.rsplit("\\", 1)[-1]))


def _strings(values):
    for value in values:
        if isinstance(value, str):
            yield value
        elif isinstance(value, dict):
            yield from _strings(value.values())
        elif isinstance(value, (list, tuple, set)):
            for item in value:
                if isinstance(item, str):
                    yield item
                elif isinstance(item, (dict, list, tuple, set)):
                    yield from _strings(item)


def test_the_path_detector_itself_has_teeth():
    """``pathy`` backs three assertions, so it is calibrated before it is trusted.

    A detector that never fires turns every check using it into a pass -- exactly the shape
    of the bug this review caught: a "no path in the ledger" check that only looked for the
    key name ``root_path`` while the value lived under another key.
    """
    flagged = ["C:\\Users\\someone\\Desktop\\史料.pdf", "D:/project/vault/x.bin",
               "\\\\nas\\share\\book.pdf", "/mnt/legacy/archive.tiff"]
    plain = ["lib-9f2c1a", "no-such-library", "TARGET_LIBRARY_UNKNOWN", "SOURCE", ""]
    assert all(pathy(item) for item in flagged), [i for i in flagged if not pathy(i)]
    assert not any(pathy(item) for item in plain), [i for i in plain if pathy(i)]


def test_a_library_that_cannot_hold_originals_is_not_a_destination(api_client, l31_job,
                                                                   l31_libraries):
    refusal = api_client.post(f"/api/acquisition/jobs/{l31_job}/target",
                              json={"target_library_id": l31_libraries["DERIVED"].library_id})
    assert refusal.status_code == 409, refusal.text
    assert refusal.json()["detail"]["code"] == "TARGET_LIBRARY_ROLE_INVALID"


def test_a_primary_library_is_an_accepted_destination(api_client, l31_queued_job, l31_libraries,
                                                     workspace):
    """``pick_write_library`` admits PRIMARY/SOURCE/ARCHIVE; recording must not invent a
    narrower set than the phase that will execute against the record."""
    outcome = api_client.post(f"/api/acquisition/jobs/{l31_queued_job}/target",
                              json={"target_library_id": l31_libraries["PRIMARY"].library_id})
    assert outcome.status_code == 200, outcome.text
    assert _row(workspace["engine"], l31_queued_job)["row"]["target_library_id"] == \
        l31_libraries["PRIMARY"].library_id


def test_an_archive_library_is_an_accepted_destination(api_client, l31_queued_job, l31_libraries,
                                                     workspace):
    outcome = api_client.post(f"/api/acquisition/jobs/{l31_queued_job}/target",
                              json={"target_library_id": l31_libraries["ARCHIVE"].library_id})
    assert outcome.status_code == 200, outcome.text
    assert _row(workspace["engine"], l31_queued_job)["row"]["target_library_id"] == \
        l31_libraries["ARCHIVE"].library_id


def test_a_missing_job_answers_404_not_500(api_client):
    response = api_client.post("/api/acquisition/jobs/no-such-job/target",
                              json={"target_library_id": "whatever"})
    assert response.status_code == 404, response.text
    assert response.json()["detail"]["code"] == "JOB_NOT_FOUND"


def test_a_body_without_a_target_is_a_named_422(api_client, l31_job):
    response = api_client.post(f"/api/acquisition/jobs/{l31_job}/target", json={})
    assert response.status_code == 422, response.text
    assert response.json()["detail"]["code"] == "TARGET_LIBRARY_ID_REQUIRED"


# ------------------------------------------------------------- availability is not identity
def test_a_root_move_leaves_the_record_and_the_row_untouched(api_client, l31_job, l31_libraries,
                                                            workspace, tmp_path):
    """The operator unplugs the disk and re-registers it elsewhere: the job must not care."""
    target = l31_libraries["SOURCE_A"].library_id
    api_client.post(f"/api/acquisition/jobs/{l31_job}/target", json={"target_library_id": target})
    row_before = _row(workspace["engine"], l31_job)["row"]
    old_root = Path(l31_libraries["SOURCE_A"].root_path)
    new_root = tmp_path / "moved_source_a"
    shutil.move(str(old_root), str(new_root))      # the marker travels with the library
    l31_libraries["registry"].update_root(target, new_root)
    after = api_client.get(f"/api/acquisition/jobs/{l31_job}/target").json()
    assert after["target_library_id"] == target
    assert after["registry_row_present"] is True
    assert _row(workspace["engine"], l31_job)["row"] == row_before, \
        "a job row must not need rewriting because a drive letter changed"


def test_a_target_that_goes_offline_or_read_only_keeps_its_id(api_client, l31_job, l31_libraries,
                                                             workspace):
    target = l31_libraries["SOURCE_A"].library_id
    api_client.post(f"/api/acquisition/jobs/{l31_job}/target", json={"target_library_id": target})
    registry = l31_libraries["registry"]
    registry.set_status(target, "OFFLINE", reason="NAS 已断电")
    assert _row(workspace["engine"], l31_job)["row"]["target_library_id"] == target
    registry.set_status(target, "READ_ONLY", reason="年度封存")
    assert _row(workspace["engine"], l31_job)["row"]["target_library_id"] == target
    read_back = api_client.get(f"/api/acquisition/jobs/{l31_job}/target").json()
    assert read_back["library"]["status"] == "READ_ONLY"
    assert read_back["target_library_id"] == target
    assert read_back["selection_events"][0]["detail"]["status_at_selection"] == "ONLINE", \
        "the ledger keeps what was true at selection time, separate from today's status"


# ------------------------------------------------------------------ persistence, not routing
def test_recording_a_destination_moves_no_bytes_and_changes_no_state(api_client, l31_queued_job,
                                                                    l31_libraries, workspace):
    library_root = Path(l31_libraries["SOURCE_A"].root_path)
    before_library = _files_under(library_root)
    job_before = _row(workspace["engine"], l31_queued_job)["row"]
    outcome = api_client.post(f"/api/acquisition/jobs/{l31_queued_job}/target",
                              json={"target_library_id": l31_libraries["SOURCE_A"].library_id})
    assert outcome.status_code == 200, outcome.text
    assert _files_under(library_root) == before_library, "L3.1 must not write into the target"
    job_after = _row(workspace["engine"], l31_queued_job)["row"]
    # every column, not the four I happen to think of: an implementation that also bumped
    # retry_count or cleared error_json while "just recording a destination" must fail here
    others = {k: v for k, v in job_after.items() if k != "target_library_id"}
    assert others == {k: v for k, v in job_before.items() if k != "target_library_id"}, \
        {k: (job_before.get(k), job_after.get(k)) for k in others
         if job_before.get(k) != job_after.get(k)}
    assert job_after["target_library_id"] == l31_libraries["SOURCE_A"].library_id, \
        "the destination is the only field allowed to differ"


def test_recording_writes_nothing_outside_the_database(api_client, l31_queued_job, l31_libraries,
                                                      tmp_path, workspace):
    """The whole scratch root is the witness, not a directory I chose for the effect.

    An earlier version of this check pointed ``HCIS_ACQUISITION_STAGING`` at a new folder
    and asserted it had not appeared -- but the harness hands the route a service built with
    a fixed staging root, so nothing ever consulted that variable and the assertion compared
    two non-existent directories.  Now every file under the test's own root is hashed, with
    only the workspace's ``database/`` directory excluded, and the exclusion is *proved
    necessary* by requiring the database bytes to change.
    """
    def snapshot() -> dict:
        out = {}
        for path in sorted(tmp_path.rglob("*")):
            if path.is_file() and "database" not in path.parts:
                out[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
        return out

    def database_digest() -> str:
        return hashlib.sha256(Path(workspace["paths"].database).read_bytes()).hexdigest()

    before_files, before_db = snapshot(), database_digest()
    outcome = api_client.post(f"/api/acquisition/jobs/{l31_queued_job}/target",
                              json={"target_library_id": l31_libraries["SOURCE_A"].library_id})
    assert outcome.status_code == 200, outcome.text
    assert snapshot() == before_files, \
        sorted(set(snapshot()) - set(before_files)) or "a file was written outside the database"
    after_db = database_digest()
    assert after_db != before_db, \
        "the database itself has to change, or the exclusion above proves nothing was measured"


# ------------------------------------------------------------------ multi-workspace isolation
def _pair(tmp_path, name):
    root = tmp_path / name
    root.mkdir(parents=True, exist_ok=True)
    engine = create_engine(f"sqlite:///{root / 'hcis.db'}")
    Base.metadata.create_all(engine)
    session = Session(engine)
    registry = LibraryRegistry(session)
    lib = registry.register(root=root / "library", name=f"{name} 史料库", library_type="SOURCE")
    candidate_id = _candidate(session, f"cand-{name}")
    return {"root": root, "engine": engine, "session": session, "registry": registry,
            "library": lib, "candidate_id": candidate_id}


def test_two_workspaces_never_resolve_to_each_others_destination(tmp_path):
    """Library identity is per-database; no process global may bridge two workspaces."""
    import hcis.storage.libraries as libraries_module

    ambient_before = libraries_module.ACTIVE_PROJECT
    cache_before = dict(libraries_module._DERIVED_ROOT_CACHE)
    first, second = _pair(tmp_path, "workspace_A"), _pair(tmp_path, "workspace_B")
    jobs = {}
    try:
        for slot, workspace_pair in (("A", first), ("B", second)):
            service = AcquisitionService(workspace_pair["session"], connectors={})
            job_id = service._create_pair(workspace_pair["candidate_id"], [])
            outcome = service.assign_target_library(
                job_id, target_library_id=workspace_pair["library"].library_id)
            assert outcome["target_library_id"] == workspace_pair["library"].library_id
            jobs[slot] = job_id
            # the other workspace's library is unknown here, by database and not by policy
            with pytest.raises(TargetLibraryError) as excinfo:
                service.assign_target_library(
                    job_id, target_library_id=(second if slot == "A" else first)["library"].library_id)
            assert excinfo.value.code == "TARGET_LIBRARY_UNKNOWN"
        assert libraries_module.ACTIVE_PROJECT == ambient_before, \
            "recording a destination must not depend on an ambient project global"
        assert libraries_module._DERIVED_ROOT_CACHE == cache_before, \
            "recording a destination must not populate a resolver cache"
    finally:
        for workspace_pair in (first, second):
            workspace_pair["session"].close()
            workspace_pair["engine"].dispose()

    read = {}
    for slot, workspace_pair in (("A", first), ("B", second)):
        conn = sqlite3.connect(str(workspace_pair["root"] / "hcis.db"))
        try:
            read[slot] = {row[0]: row[1] for row in conn.execute(
                "SELECT id, target_library_id FROM acquisition_jobs")}
        finally:
            conn.close()
    assert read["A"][jobs["A"]] == first["library"].library_id
    assert read["B"][jobs["B"]] == second["library"].library_id
    assert read["A"][jobs["A"]] != read["B"][jobs["B"]]
    assert first["library"].library_id not in set(read["B"].values()), \
        "workspace A's library must never appear as workspace B's destination"
    assert second["library"].library_id not in set(read["A"].values())


# --------------------------------------------------------------------------- ledger
def test_the_ledger_can_reconstruct_which_job_and_which_library(api_client, session, l31_queued_job,
                                                               l31_libraries):
    target = l31_libraries["SOURCE_A"].library_id
    api_client.post(f"/api/acquisition/jobs/{l31_queued_job}/target", json={"target_library_id": target})
    entries = _ledger(session, l31_queued_job, "TARGET_LIBRARY_ASSIGNED")
    assert len(entries) == 1, entries
    detail = entries[0]
    assert detail["target_library_id"] == target
    state = _row(session.bind, l31_queued_job)["row"]["state"]
    assert detail["acquisition_state"] == state, \
        "the record must say what state the job was in when the destination was chosen"
    assert not any(pathy(value) for value in _strings(detail.values())), \
        f"the ledger entry became a location leak: {detail}"
    assert not [k for k in detail if "path" in k.lower() or "root" in k.lower()], \
        f"the ledger carries a location-shaped key: {sorted(detail)}"
    # and it is reachable from the job's own event list, the way an auditor reads it
    events = api_client.get(f"/api/acquisition/jobs/{l31_queued_job}").json()["events"]
    assert [e for e in events if e["type"] == "TARGET_LIBRARY_ASSIGNED"], events


def test_a_refused_attempt_is_written_down_without_becoming_a_selection(api_client, session,
                                                                       l31_queued_job):
    api_client.post(f"/api/acquisition/jobs/{l31_queued_job}/target",
                    json={"target_library_id": "does-not-exist"})
    refused = _ledger(session, l31_queued_job, "TARGET_LIBRARY_REFUSED")
    assigned = _ledger(session, l31_queued_job, "TARGET_LIBRARY_ASSIGNED")
    assert len(refused) == 1 and not assigned, (refused, assigned)
    assert refused[0]["code"] == "TARGET_LIBRARY_UNKNOWN"
    assert _row(session.bind, l31_queued_job)["row"]["target_library_id"] is None


# ------------------------------------------------------------- pre-L3.1 database upgrade
LEGACY_DDL = """
    CREATE TABLE acquisition_jobs (
        id VARCHAR NOT NULL PRIMARY KEY,
        candidate_id VARCHAR NOT NULL,
        state VARCHAR,
        download_path TEXT,
        bytes_downloaded INTEGER DEFAULT 0,
        expected_size INTEGER,
        checksum VARCHAR(64),
        retry_count INTEGER DEFAULT 0,
        error_json JSON,
        rights_decision_json JSON,
        imported_source_version_id VARCHAR,
        finished_at DATETIME,
        created_at DATETIME
    )"""


def _legacy_database(path: Path) -> list[str]:
    """A database as it stood before this phase: the column simply is not there.

    The column list mirrors the real pre-L3.1 table (measured from a boot database), so
    this fixture is an old file and not an invented shape.
    """
    conn = sqlite3.connect(str(path))
    conn.execute(LEGACY_DDL)
    ids = []
    for index, state in enumerate(("QUEUED_DOWNLOAD", "DOWNLOADING", "FAILED")):
        job_id = f"legacy-{index}"
        ids.append(job_id)
        conn.execute("INSERT INTO acquisition_jobs (id, candidate_id, state, download_path, "
                     "checksum, error_json, rights_decision_json, created_at) "
                     "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                     (job_id, f"cand-{index}", state, f"/staging/{job_id}.bin", "a" * 64,
                      "{}", "{}", "2026-10-12 01:00:00"))
    conn.commit()
    conn.close()
    return ids


def _columns_of(path: Path, table: str) -> list[str]:
    conn = sqlite3.connect(str(path))
    try:
        return [r[1] for r in conn.execute(f"PRAGMA table_info({table})")]
    finally:
        conn.close()


def test_a_legacy_database_gains_the_column_and_keeps_every_row(tmp_path):
    db = tmp_path / "legacy.db"
    ids = _legacy_database(db)
    assert "target_library_id" not in _columns_of(db, "acquisition_jobs")
    engine = create_engine(f"sqlite:///{db}")
    try:
        with engine.begin() as bind:
            report = schema_upgrades.apply(bind)
        detail = report["detail"][0]
        assert detail["applied"] is True and detail["column_present"] is True
        assert detail["rows_before"] == detail["rows_after"] == 3
        assert detail["content_preserved"] is True
        assert detail["foreign_key_problems_introduced"] == 0
        assert detail["foreign_key_problems_before"] == detail["foreign_key_problems_after"]
        with engine.begin() as bind:
            values = bind.execute(text("SELECT id, state, target_library_id FROM acquisition_jobs "
                                       "ORDER BY id")).all()
        assert [v[0] for v in values] == ids
        assert [v[1] for v in values] == ["QUEUED_DOWNLOAD", "DOWNLOADING", "FAILED"], \
            "an upgrade must not disturb the acquisition state of an in-flight job"
        assert all(v[2] is None for v in values), \
            "an upgraded row reads as 'not selected', never as a guessed library"
    finally:
        engine.dispose()


def test_the_upgrade_rule_is_idempotent_and_reports_already_present(tmp_path):
    db = tmp_path / "legacy2.db"
    _legacy_database(db)
    engine = create_engine(f"sqlite:///{db}")
    try:
        with engine.begin() as bind:
            first = schema_upgrades.apply(bind)["detail"][0]
        with engine.begin() as bind:
            second = schema_upgrades.apply(bind)["detail"][0]
        assert first["applied"] is True and first["already_present"] is False
        assert second["applied"] is False and second["already_present"] is True
        assert second["index_created"] is False, "the second run must not re-create the index"
        with engine.begin() as bind:
            head = schema_upgrades.verify(bind)["rules"][0]
        assert head["column_present"] is True and head["index_present"] is True
    finally:
        engine.dispose()


def test_the_migration_and_the_boot_path_share_one_implementation(tmp_path):
    """0006 must not grow its own copy of the DDL: it calls the same ``apply`` init_db calls.

    The migration body is executed unchanged with ``op`` bound to a test Operations
    context -- the same technique the L2.1 byte-identity test uses.
    """
    import importlib
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    db = tmp_path / "legacy3.db"
    ids = _legacy_database(db)
    engine = create_engine(f"sqlite:///{db}")
    try:
        module = importlib.import_module(
            "hcis.migrations.versions.0006_acquisition_target_library")
        assert module.down_revision == "0005"
        assert module.RULE_ID == RULE[0]
        with engine.connect() as connection:
            context = MigrationContext.configure(connection)
            with Operations.context(context):
                with context.begin_transaction():
                    module.upgrade()
        with engine.begin() as bind:
            head = schema_upgrades.verify(bind)["rules"][0]
            rows = bind.execute(text("SELECT id FROM acquisition_jobs ORDER BY id")).scalars().all()
        assert head["column_present"] and head["index_present"], head
        assert rows == ids
        # and running the boot path over the migration's result changes nothing
        with engine.begin() as bind:
            again = schema_upgrades.apply(bind)["detail"][0]
        assert again["already_present"] is True and again["applied"] is False
    finally:
        engine.dispose()


def test_the_downgrade_removes_the_column_and_keeps_the_other_columns(tmp_path):
    db = tmp_path / "legacy4.db"
    ids = _legacy_database(db)
    engine = create_engine(f"sqlite:///{db}")
    try:
        with engine.begin() as bind:
            schema_upgrades.apply(bind)
        with engine.begin() as bind:
            bind.execute(text("UPDATE acquisition_jobs SET target_library_id = 'lib-x' "
                              "WHERE id = :i"), {"i": ids[0]})
        with engine.begin() as bind:
            report = schema_upgrades.revert(bind)
        assert report["detail"][0]["dropped"] is True
        assert report["detail"][0]["content_preserved"] is True
        assert "target_library_id" not in _columns_of(db, "acquisition_jobs")
        with engine.begin() as bind:
            rows = bind.execute(text("SELECT id FROM acquisition_jobs ORDER BY id")).scalars().all()
        assert rows == ids
        with engine.begin() as bind:
            again = schema_upgrades.revert(bind)["detail"][0]
        assert again["dropped"] is False and again["reason"] == "ALREADY_ABSENT"
    finally:
        engine.dispose()


def test_the_rule_refuses_to_invent_a_missing_table(tmp_path):
    db = tmp_path / "empty.db"
    sqlite3.connect(str(db)).close()
    engine = create_engine(f"sqlite:///{db}")
    try:
        with engine.begin() as bind:
            with pytest.raises(Exception) as excinfo:
                schema_upgrades.apply(bind)
        assert "SCHEMA_UPGRADE_TABLE_MISSING" in str(excinfo.value)
    finally:
        engine.dispose()


# ------------------------------------------------------------------ declaration and guards
def test_the_new_column_is_declared_once_and_cannot_hold_a_path():
    """The model and the additive rule must agree, or boot and migration disagree."""
    assert "target_library_id" in AcquisitionJob.__table__.columns
    column = AcquisitionJob.__table__.columns["target_library_id"]
    assert column.nullable is True, "NULL is the only legal 'not selected yet'"
    assert str(column.type).upper().startswith("VARCHAR"), \
        f"an id column typed as {column.type} is where a path would fit"
    assert column.index is True, "the destination is read back per job, so it is indexed"
    assert schema_upgrades.UPGRADES[0] == RULE


LOCATION_TOKENS = ("root_path", "str(Path", "Path(", ".root", "root =", "abspath", "resolve()")


def scan_destination_writes(lines):
    """Which of these source lines write a *location* into the destination column?

    A pure function so the scanner can be calibrated on lines the repository does not
    contain yet: assignment, keyword argument and ``setattr`` forms all name the column,
    and an implementation that reaches for ``root_path`` through any of them is a
    contract break the day someone writes it, not the day someone notices.
    """
    hits = []
    for number, line in enumerate(lines, start=1):
        text = line.strip()
        if not text or text.startswith("#") or text.startswith('"'):
            continue
        names_column = (re.search(r"\btarget_library_id\s*=", text)
                        or re.search(r"""setattr\(\s*\w+\s*,\s*["']target_library_id["']""", text))
        if names_column and any(token in text for token in LOCATION_TOKENS):
            hits.append({"line": number, "text": text})
    return hits


def test_no_code_assigns_a_path_into_the_destination_column():
    """The regression this phase fears most: a later patch writing ``root_path`` here."""
    offenders, examined = [], 0
    for module in sorted((BACKEND / "hcis").rglob("*.py")):
        if "migrations" in module.parts or module.name == "schema_upgrades.py":
            continue
        lines = module.read_text(encoding="utf-8").splitlines()
        found = scan_destination_writes(lines)
        examined += sum(1 for line in lines
                        if re.search(r"\btarget_library_id\s*=", line.strip())
                        and not line.strip().startswith("#"))
        offenders.extend(dict(hit, file=str(module.relative_to(BACKEND))) for hit in found)
    assert examined >= 1, "the guard stopped matching anything -- that is not a pass"
    assert not offenders, f"destination identity must be an id, never a location: {offenders}"


def test_the_path_write_scanner_is_calibrated_on_both_sides():
    """It flags the three ways a location could be written, and ignores the one that is right.

    Without this, the previous test would keep passing if the pattern rotted into something
    that matches no code at all -- the same failure mode as a detector that never fires.
    """
    bad = ["        job.target_library_id = library.root_path",
           "        row = AcquisitionJob(id=x, target_library_id=str(Path(lib.root_path)))",
           '        setattr(job, "target_library_id", library.root_path)']
    for line in bad:
        assert scan_destination_writes([line]), f"the scanner let a location write through: {line}"
    good = ["        job.target_library_id = library.library_id",
            "        values(target_library_id=lib.library_id)",
            "        # job.target_library_id = library.root_path (illustrative comment)",
            "        detail = {'input_shape': shape, 'input_length': n}"]
    for line in good:
        assert not scan_destination_writes([line]), f"the scanner flagged a clean line: {line}"


def test_the_vault_handoff_reads_the_persisted_destination():
    """PHASE L3.2 reversed this guard, which is what it was written to do.

    L3.1 asserted the *absence* of routing and said plainly that the day L3.2 wired it,
    this test would turn red by name.  It did, and the guard now pins the new contract
    in the same source-level way: the seam must consult the record, and it must not be
    able to satisfy that requirement by re-reading its own argument.  The positive
    control stays too -- a probe that cannot see an attribute read of the column
    anywhere would pass on a broken telescope.
    """
    import inspect

    handoff = inspect.getsource(AcquisitionService.import_to_vault_handoff)
    assert "job.target_library_id" in handoff, \
        "L3.2 requires the handoff to read the persisted destination, and it does not"
    # the recorded value wins over a caller's request; a disagreement is refused, so
    # neither side can silently override the other
    assert "requested != persisted" in handoff, "conflicting destinations must be refused"
    assert "TARGET_LIBRARY_CONFLICT" in handoff, "the conflict needs its own name"
    assign = inspect.getsource(AcquisitionService.assign_target_library)
    assert "job.target_library_id" in assign, \
        "the probe cannot see an attribute read of the column anywhere -- it is vacuous"


def test_the_vault_handoff_still_decides_its_own_destination_from_its_argument(api_client,
                                                                              l31_job,
                                                                              l31_libraries):
    """A caller cannot move the bytes by naming a root: the record decides.

    Renamed in intent, kept in identity: this is the test that used to prove the seam
    honoured an explicit ``vault_root`` with no library behind it.  Under L3.2 the same
    request had to be refused or re-attributed, because an absolute path from a body was
    the last write target in the acquisition path that bypassed the registry.  L3.3-a §14
    gives that refusal its HTTP semantics: a named 409, the recorded id in the body, and
    the rejected path described rather than repeated.
    """
    api_client.post(f"/api/acquisition/jobs/{l31_job}/target",
                    json={"target_library_id": l31_libraries["SOURCE_A"].library_id})
    stranger = Path(l31_libraries["SOURCE_B"].root_path) / "vault"
    answered = api_client.post("/api/acquisition/import",
                              json={"job_id": l31_job, "vault_root": str(stranger)})
    assert answered.status_code == 409, answered.text
    outcome = answered.json()["detail"]
    assert outcome.get("code") == "VAULT_ROOT_TARGET_CONFLICT", outcome
    assert outcome["target_library_id"] == l31_libraries["SOURCE_A"].library_id, \
        "the refusal must name the recorded destination, not the path in the body"
    assert str(stranger) not in answered.text, \
        "RC1-L33-1: a rejected absolute path must be described by shape, never echoed"
    assert outcome.get("vault_root_shape") == "ABSOLUTE_PATH_WITH_DRIVE", outcome
    assert Path(stranger).exists() is False, \
        "the library the caller named must not receive the bytes"
    source_b = Path(l31_libraries["SOURCE_B"].root_path)
    assert not (source_b / "acquisition_staging").exists() \
        and not (source_b / "vault").exists(), \
        "a refused redirect must write nothing into the library the body named"
    staged = (Path(l31_libraries["SOURCE_A"].root_path) / "acquisition_staging").is_dir()
    assert staged, "the destination that was recorded is where staging landed"


def test_the_two_route_operations_are_on_the_product_app():
    """``hcis.main.app`` serves them, not a test shell that happens to include the router."""
    from hcis.main import app

    paths = app.openapi()["paths"]
    anchor = "/api/acquisition/jobs/{job_id}/target"
    assert anchor in paths, sorted(p for p in paths if "acquisition" in p)
    assert {"get", "post"} <= set(paths[anchor]), paths[anchor]
