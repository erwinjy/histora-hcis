"""PHASE L2 regression, part 3: the acquisition seam, isolation, and idempotence.

L2.10 says the vault entry point must be *able* to receive an explicit library, and
that L2 must not start deciding acquisition destinations on its own.  So these tests
check exactly three things:

  * naming a writable library puts the original there and records *why* it went there;
  * naming a read-only or unknown library is a named refusal that changes nothing --
    no bytes, no blob, no job advance, and no silent substitution of a writable home;
  * naming nothing behaves precisely as it did before this phase.

Plus the two bookkeeping rules that are easy to get wrong: re-registering the same
copy must be idempotent, and a second database must not see the first one's blobs.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

# session / workspace / tmp_path come from tests/conftest.py; these come from the
# shared harness, which is not a conftest and therefore has to be imported.
from rc1_harness import (acq_service, api_client, gap_with_subject,  # noqa: F401
                         fresh_session, research, stub_connectors)

from hcis.storage.libraries import LibraryRegistry
from hcis.storage.vault_registry import BlobError, VaultRegistry


@pytest.fixture
def acq_libraries(session, tmp_path):
    reg = LibraryRegistry(session)
    writable = reg.register(root=tmp_path / "target_lib", name="可写入库", library_type="SOURCE")
    readonly = reg.register(root=tmp_path / "ro_lib", name="只读古籍库", library_type="SOURCE",
                           read_only=True)
    for lib in (writable, readonly):
        Path(lib.root_path).mkdir(parents=True, exist_ok=True)
    return {"writable": writable, "readonly": readonly}


@pytest.fixture
def downloaded_job(api_client, gap_with_subject, acq_libraries):
    """A real job with real staged bytes, produced by the product's own routes.

    PHASE L3.2 put a precondition in front of that sentence: bytes only flow to a
    destination that has been *recorded*, so this fixture records the writable library
    through ``POST /jobs/{id}/target`` and then executes the queued job by ``job_id``.
    That is the product's sequence, not a test shortcut -- and it is why "no destination
    means no write" stays enforceable rather than being quietly routed around.
    """
    body = api_client.post("/api/acquisition/gap-search",
                          json={"gap_id": gap_with_subject, "limit": 5,
                                "providers": ["europeana"]}).json()
    candidates = api_client.get("/api/acquisition/candidates",
                               params={"provider_id": "europeana", "limit": 50}).json()
    rows = candidates.get("candidates") or []
    downloadable = [c for c in rows if c.get("media_url")]
    assert downloadable, f"the stub provider must surface a downloadable candidate: {rows[:2]}"
    queued = api_client.post("/api/acquisition/download",
                            json={"candidate_id": downloadable[0]["candidate_id"],
                                  "execute": False}).json()
    assert queued.get("job_id"), queued
    recorded = api_client.post(f"/api/acquisition/jobs/{queued['job_id']}/target",
                              json={"target_library_id": acq_libraries["writable"].library_id})
    assert recorded.status_code == 200, recorded.text
    downloaded = api_client.post("/api/acquisition/download",
                                json={"job_id": queued["job_id"]}).json()
    assert downloaded.get("accepted") is not False, downloaded
    assert downloaded.get("job_id"), downloaded
    return downloaded["job_id"], body


@pytest.fixture
def queued_job(api_client, gap_with_subject):
    """A job the product queued but never executed, with no destination recorded.

    The routing refusals need a job that has *not* been pointed anywhere: recording a
    read-only destination and then trying to execute is the L3.2 shape, and it cannot be
    observed on a job that already has bytes.
    """
    api_client.post("/api/acquisition/gap-search",
                    json={"gap_id": gap_with_subject, "limit": 5,
                          "providers": ["europeana"]})
    rows = (api_client.get("/api/acquisition/candidates",
                           params={"provider_id": "europeana", "limit": 50})
            .json().get("candidates") or [])
    downloadable = [c for c in rows if c.get("media_url")]
    assert downloadable, f"the stub provider must surface a downloadable candidate: {rows[:2]}"
    queued = api_client.post("/api/acquisition/download",
                            json={"candidate_id": downloadable[0]["candidate_id"],
                                  "execute": False}).json()
    assert queued.get("job_id"), queued
    return queued["job_id"]


def _files_under(root: Path) -> list[str]:
    return sorted(str(p.relative_to(root)).replace("\\", "/")
                  for p in root.rglob("*") if p.is_file())


# ------------------------------------------------------------------ explicit target
def test_explicit_writable_library_receives_the_original_and_says_so(api_client, acq_libraries,
                                                                    downloaded_job, session):
    job_id, _ = downloaded_job
    answered = api_client.post("/api/acquisition/import",
                               json={"job_id": job_id,
                                     "target_library_id": acq_libraries["writable"].library_id})
    assert answered.status_code == 200, answered.text
    outcome = answered.json()
    assert outcome.get("status") == "IMPORTED", outcome
    root = Path(acq_libraries["writable"].root_path)
    placed = _files_under(root)
    assert placed, f"the named library must physically hold the original; saw {placed}"
    registry = VaultRegistry(session)
    sha = outcome.get("sha256") or (outcome.get("ingested") or {}).get("sha256")
    assert sha, f"the import answer must report which bytes it filed: {list(outcome)}"
    resolved = registry.resolve_readable(sha256=sha)
    assert resolved["status"] == "ONLINE"
    assert resolved["library_id"] == acq_libraries["writable"].library_id
    assert str(root) in resolved["absolute_path"]
    # §11: the state only moves once the final bytes resolve through the registry, and the
    # answer has to show which measurement it made and from where
    readiness = outcome.get("readiness") or {}
    assert outcome.get("acquisition_state") == "READY", outcome
    assert readiness.get("ready") is True, readiness
    assert readiness.get("reasons") == [], readiness
    assert readiness["evidence"]["staged_path_used_as_authority"] is False, readiness
    assert outcome["byte_identity"]["sha256_measured"] == sha, outcome
    destination = (outcome.get("destination") or {})
    # L3.3-a §1: the body may *agree* with the record, it may not decide.  The answer has
    # to name the persisted record as the authority even though this request spelled out a
    # library id -- "EXPLICIT" would have meant the caller's argument was what counted.
    assert destination.get("selected_by") == "PERSISTED_TARGET_LIBRARY", outcome
    assert destination.get("destination_authority") == "PERSISTED_TARGET_LIBRARY", outcome
    assert destination.get("library_id") == acq_libraries["writable"].library_id
    assert destination.get("identity_verified") is True, outcome
    assert destination.get("root_recorded_as") == "LIBRARY_ID_PLUS_RELATIVE_PATH", outcome


def test_explicit_read_only_library_is_refused_by_name_and_changes_nothing(api_client,
                                                                         acq_libraries,
                                                                         downloaded_job,
                                                                         queued_job, session):
    """A read-only destination stops the write at both boundaries, and nothing moves.

    PHASE L3.2 split this into the two places a read-only Library can be named:

    * **recorded** on the job -- the download refuses before any provider is contacted,
      because the destination the operator chose is not allowed to be silently
      re-placed on a writable neighbour;
    * named in an import **body** while the record says something else -- the body does
      not get to re-point a recorded destination, so this is a conflict, refused by name.

    Every assertion L2 made about the refusal writing nothing is kept, and the same
    check is now made against the writable neighbour too: "no fallback" is only proven
    if the bytes did not turn up in the library that would have been convenient.
    """
    from hcis.domain.models_ext import AcquisitionJob

    ro = acq_libraries["readonly"]
    writable = acq_libraries["writable"]
    ro_root, writable_root = Path(ro.root_path), Path(writable.root_path)
    # register() legitimately wrote the library marker when the fixture created these
    # libraries, so the claim is "the refusal added nothing", not "the root is empty"
    before_ro, before_w = _files_under(ro_root), _files_under(writable_root)
    before = VaultRegistry(session).snapshot()

    # ---- 1. the read-only library is the *recorded* destination: routing refuses
    refused_job = queued_job
    recorded = api_client.post(f"/api/acquisition/jobs/{refused_job}/target",
                               json={"target_library_id": ro.library_id})
    assert recorded.status_code == 200, recorded.text
    attempted = api_client.post("/api/acquisition/download", json={"job_id": refused_job})
    assert attempted.status_code == 409, attempted.text
    assert attempted.json()["detail"]["code"] == "TARGET_LIBRARY_READ_ONLY", attempted.json()
    assert (attempted.json()["detail"].get("recorded_target_library_id_unchanged")
            == ro.library_id), "a refusal must not clear the selection"

    # ---- 2. the body names it while the record names the writable library: conflict
    job_id, _ = downloaded_job
    conflicting = api_client.post("/api/acquisition/import",
                                  json={"job_id": job_id, "target_library_id": ro.library_id})
    # L3.3-a §14: a domain refusal is a named 4xx, not a 200 carrying a refusal payload
    assert conflicting.status_code == 409, conflicting.text
    outcome = conflicting.json()["detail"]
    assert outcome.get("code") == "TARGET_LIBRARY_CONFLICT", outcome
    assert outcome.get("persisted_target_library_id") == writable.library_id, outcome
    assert outcome.get("requested_target_library_id") == ro.library_id, outcome
    assert outcome.get("effect") == "NOTHING_WRITTEN", outcome

    # ---- 3. nothing was written anywhere, and no blob was minted by the refusals
    assert _files_under(ro_root) == before_ro, (
        f"a refusal must write nothing new: {before_ro} -> {_files_under(ro_root)}")
    assert not [f for f in _files_under(ro_root) if "histora-library" not in f], \
        "no payload file may appear in a read-only library"
    assert _files_under(writable_root) == before_w, \
        "a refused destination must not be re-placed on the writable library"
    after = VaultRegistry(session).snapshot()
    assert after["content_blobs"] == before["content_blobs"], \
        f"refusal must not mint blobs: {before} -> {after}"
    assert session.get(AcquisitionJob, job_id).imported_source_version_id is None, \
        "a refused handoff must not mark the job as imported"
    # and the refusal must not have quietly landed the bytes somewhere else
    assert "source_version_id" not in outcome, \
        "a refused import must not report a version it never created"
    assert "blob" not in outcome, "a refusal may not mint a content blob identity either"


def test_unknown_target_library_is_refused_without_falling_back(api_client, acq_libraries,
                                                                downloaded_job, queued_job):
    """A destination nobody recorded is refused, and the writable library on the shelf
    is not a consolation prize.

    PHASE L3.2 changed *where* an unknown id gets stopped.  An id that is not in the
    registry can no longer even reach the handoff for a job with bytes, because bytes
    only flow to a recorded destination and recording an unknown destination is itself
    refused -- so the three claims below are the ones that are now reachable and worth
    pinning: the record boundary refuses by name, the body cannot substitute a different
    library for the recorded one, and the writable library receives nothing beyond the
    bytes its own recorded job already put there.
    """
    writable = acq_libraries["writable"]
    writable_root = Path(writable.root_path)
    staged_before = _files_under(writable_root)

    # 1. an unknown id cannot be recorded in the first place
    refused_record = api_client.post(f"/api/acquisition/jobs/{queued_job}/target",
                                    json={"target_library_id": "no-such-library"})
    assert refused_record.status_code == 409, refused_record.text
    assert refused_record.json()["detail"]["code"] == "TARGET_LIBRARY_UNKNOWN"

    # 2. a job left with no recorded destination is not downloadable
    unrun = api_client.post("/api/acquisition/download", json={"job_id": queued_job})
    assert unrun.status_code == 409, unrun.text
    assert unrun.json()["detail"]["code"] == "TARGET_LIBRARY_UNRESOLVED"

    # 3. an unknown id in an import body cannot override the recorded destination
    job_id, _ = downloaded_job
    substituted = api_client.post("/api/acquisition/import",
                                  json={"job_id": job_id,
                                        "target_library_id": "no-such-library"})
    assert substituted.status_code == 409, substituted.text
    refusal = substituted.json()["detail"]
    assert refusal.get("code") == "TARGET_LIBRARY_CONFLICT", refusal
    assert refusal.get("requested_target_library_id") == "no-such-library", refusal
    assert _files_under(writable_root) == staged_before, \
        "the refusal must not have written into the writable library"


def test_a_vault_root_in_the_body_cannot_re_point_a_recorded_destination(api_client,
                                                                        acq_libraries,
                                                                        downloaded_job,
                                                                        queued_job,
                                                                        tmp_path, session):
    """RC1-L30-3 closed: an absolute path in a request body is not a destination.

    What L2 pinned was "no ``target_library_id`` means the pre-L2 path: an explicit
    ``vault_root`` is honoured".  L3.2 makes that impossible for a routed job in two
    ways, and both are asserted here: a job with no recorded destination is refused
    before it can be imported at all, and a job that *does* have one cannot be steered
    by a path in the body -- not even a path belonging to another registered library.
    The directory the caller named receives nothing, which is the observable form of
    "no writable path bypasses the Library Registry".
    """
    job_id, _ = downloaded_job
    recorded = acq_libraries["writable"]
    stranger = tmp_path / "legacy_vault"

    refused = api_client.post("/api/acquisition/import",
                             json={"job_id": job_id, "vault_root": str(stranger)})
    # the expected code is printed by the status assertion too, so an injection that removes
    # the check fails with the token the guard is named for, not with a bare "200 != 409"
    assert refused.status_code == 409, (
        f"VAULT_ROOT_TARGET_CONFLICT expected as a named 409, got {refused.status_code}: "
        f"{refused.text[:300]}")
    refusal = refused.json()["detail"]
    assert refusal.get("code") == "VAULT_ROOT_TARGET_CONFLICT", refusal
    assert refusal.get("target_library_id") == recorded.library_id, refusal
    # §3 + RC1-L33-1: the rejected path is described (shape/length), never repeated
    assert str(stranger) not in refused.text, "an absolute path from the body must not come back"
    assert not stranger.exists(), "a refused root must not even be created"
    assert _files_under(stranger) == []

    # a root inside the recorded library is the recorded library's own layout, and the
    # import still files it there -- the refusal is about *whose* library, not about
    # whether a path may ever be spelled out
    inside = Path(recorded.root_path)
    accepted = api_client.post("/api/acquisition/import",
                              json={"job_id": job_id, "vault_root": str(inside)}).json()
    assert accepted.get("status") == "IMPORTED", accepted
    assert accepted["destination"]["library_id"] == recorded.library_id, accepted

    # and a job whose download never ran has no bytes to import, so the import refuses
    # before it can be talked into writing somewhere else -- the named cause here is the
    # missing staged file, and the *reason* it is missing is asserted on the download
    # side (TARGET_LIBRARY_UNRESOLVED), not papered over by this one
    orphan = queued_job
    never_ran = api_client.post("/api/acquisition/import",
                               json={"job_id": orphan, "vault_root": str(stranger)})
    assert never_ran.status_code == 409, never_ran.text
    assert never_ran.json()["detail"]["code"] == "STAGED_FILE_MISSING", never_ran.json()
    assert not stranger.exists()
    assert _files_under(stranger) == []


# --------------------------------------------------------------- idempotence, isolation
def test_registering_the_same_copy_twice_is_idempotent(session, acq_libraries):
    v = VaultRegistry(session)
    payload = "同一个库里的同一份副本".encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()
    blob = v.register_blob(sha256=digest, byte_size=len(payload))
    first = v.add_location(blob_id=blob["blob_id"],
                          library_id=acq_libraries["writable"].library_id,
                          relative_path="sources/dup.pdf")
    again = v.add_location(blob_id=blob["blob_id"],
                          library_id=acq_libraries["writable"].library_id,
                          relative_path="sources/dup.pdf")
    assert again["created"] is False
    assert again["location_id"] == first["location_id"]
    assert len(v.locations_for(blob["blob_id"])) == 1
    assert v.snapshot()["content_blobs"] == 1


def test_a_second_database_sees_none_of_the_first_ones_blobs(session, acq_libraries, tmp_path):
    """Multi-workspace isolation: blob rows live in the workspace database, and a
    registry bound to another engine must not resolve bytes it never filed."""
    from hcis.domain.models import Base

    v = VaultRegistry(session)
    payload = "只属于这一个工作区".encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()
    blob = v.register_blob(sha256=digest, byte_size=len(payload))
    v.add_location(blob_id=blob["blob_id"], library_id=acq_libraries["writable"].library_id,
                  relative_path="sources/private.pdf")
    session.commit()

    other_engine = create_engine(f"sqlite:///{tmp_path / 'other_workspace.db'}")
    Base.metadata.create_all(other_engine)
    with Session(other_engine) as other:
        foreign = VaultRegistry(other)
        assert foreign.snapshot()["content_blobs"] == 0
        assert foreign.resolve_readable(sha256=digest)["status"] == "NO_BLOB"
        # ...and the first workspace's library is not even known there
        assert foreign.libraries.get(acq_libraries["writable"].library_id) is None
    other_engine.dispose()


def test_registry_reports_its_own_counts_and_names_what_is_missing(session, acq_libraries):
    """The snapshot must be able to say zero for the right reasons, not because the
    key was never filled in."""
    v = VaultRegistry(session)
    empty = v.snapshot()
    for key in ("content_blobs", "physical_locations", "cross_library_duplicate_groups",
                "locations_in_read_only_libraries", "offline_locations"):
        assert key in empty, f"snapshot is missing the {key} field"
        assert empty[key] == 0, f"an untouched registry must count {key} as 0, got {empty[key]}"
    payload = "跨库去重后的两份落地".encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()
    blob = v.register_blob(sha256=digest, byte_size=len(payload))
    ro = acq_libraries["readonly"]
    writable = acq_libraries["writable"]
    other = LibraryRegistry(session).register(root=Path(writable.root_path).parent / "third",
                                             name="第三库", library_type="SOURCE")
    Path(other.root_path).mkdir(parents=True, exist_ok=True)
    v.add_location(blob_id=blob["blob_id"], library_id=writable.library_id,
                  relative_path="sources/x.pdf")
    v.add_location(blob_id=blob["blob_id"], library_id=ro.library_id,
                  relative_path="rare/x.pdf")
    v.add_location(blob_id=blob["blob_id"], library_id=other.library_id,
                  relative_path="copies/x.pdf")
    snap = v.snapshot()
    assert snap["content_blobs"] == 1
    assert snap["physical_locations"] == 3
    assert snap["cross_library_duplicate_groups"] == 1
    assert snap["locations_in_read_only_libraries"] == 1


def test_materializing_into_a_library_refuses_to_overwrite_different_bytes(session,
                                                                         acq_libraries, tmp_path):
    v = VaultRegistry(session)
    first_payload = "原版字节".encode("utf-8")
    blob_a = v.register_blob(sha256=hashlib.sha256(first_payload).hexdigest(),
                            byte_size=len(first_payload))
    v.materialize_location(blob_id=blob_a["blob_id"],
                          library_id=acq_libraries["writable"].library_id,
                          relative_path="sources/keep.pdf", payload=first_payload)
    second_payload = "被替换的字节".encode("utf-8")
    blob_b = v.register_blob(sha256=hashlib.sha256(second_payload).hexdigest(),
                            byte_size=len(second_payload))
    with pytest.raises(BlobError) as exc:
        v.materialize_location(blob_id=blob_b["blob_id"],
                              library_id=acq_libraries["writable"].library_id,
                              relative_path="sources/keep.pdf", payload=second_payload)
    assert str(exc.value).startswith("IMMUTABLE_ORIGINAL_OCCUPIED"), str(exc.value)
    on_disk = Path(acq_libraries["writable"].root_path) / "sources/keep.pdf"
    assert on_disk.read_bytes() == first_payload, "the original must survive the refusal"
