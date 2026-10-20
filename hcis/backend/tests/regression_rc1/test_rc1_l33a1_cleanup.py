"""PHASE L3.3-a.1 -- the three residual fixes, each measured on both sides.

The Owner's instruction names exactly three defects to close and forbids opportunistic
repairs.  What each one demands is not "the bad thing is gone" but "the good thing still
happens", because the cheapest way to pass a no-mutation rule is to stop mutating anything,
and the cheapest way to pass a no-disclosure rule is to answer nothing.  Every case below
therefore carries its positive control in the same test.

* **RC1-L33-4** -- a handoff that is refused before the commit may not touch the final vault
  at all: no ``.hcis_vault_immutable``, no digest directory, no ContentBlob, no
  PhysicalLocation.  A valid handoff must still create exactly those things.
* **RC1-L33-5** -- the staged artifact is transient and must not be registered as a peer
  ``PhysicalLocation``; the vault's general L2.1 behaviour for a file that really does live
  in another Library is preserved, which is what makes this a narrowing rather than a
  removal.
* **RC1-L33-8** -- no absolute staging location in the HTTP success body, in
  ``AcquisitionEvent.detail_json``, in the audit envelope, or in the records written beside
  the bytes.  The bytes stay where they are: it is the *disclosure* that goes, so each case
  re-reads the artifact from disk to prove that.

The scanners themselves are calibrated first, on both sides: a shape rule that also fires on
``https://`` URLs gets ignored, and one that never fires is worse.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

import pytest
from sqlalchemy import func, select

from hcis.core.enums_ext import AcquisitionState
from hcis.domain.models import AuditEvent, SourceVersion
from hcis.domain.models_ext import (AcquisitionEvent, AcquisitionJob, ContentBlob,
                                   ContentBlobLocation)
from hcis.storage.vault_registry import VaultRegistry
from rc1_harness import (MEDIA_BYTES, MEDIA_SHA, acq_service,  # noqa: F401
                         api_client, gap_with_subject, stub_connectors)
from test_rc1_l32_staging_routing import (l32_libraries, queued_job,  # noqa: F401
                                          _execute, _record)

MARKER = ".histora-library.json"
VAULT_MARKER = ".hcis_vault_immutable"
STAGING_SUBDIR = "acquisition_staging"

#: drive-letter and UNC roots are locations wherever they appear
ABSOLUTE = re.compile(r"(?:[A-Za-z]:[\\/]|\\\\)[^\s'\"<>|]*")
#: a ``/``-rooted token, which needs the extension or run-root filter below to mean anything
ROOTED = re.compile(r"(?:(?<=\s)|(?<=[\"'])|^)/[^\s'\"<>|]*")
#: a slash-rooted token that ends like a file is a location, wherever it came from
FILE_SUFFIX = re.compile(r"\.(?:tif|tiff|jpg|jpeg|png|gif|pdf|txt|json|bin|dat|csv|xml)$", re.I)


def absolute_locations(payload, roots=()) -> list:
    """Every absolute location visible in one payload.

    Three rules, because one shape cannot do this job on its own:

    * a drive-letter or UNC root is always a location;
    * a ``/``-rooted token counts when it ends like a file (``/srv/vault/x.tif``) or when it
      starts with one of ``roots`` this run created -- a bare ``/9200579/open1`` is a
      provider identifier and ``/api/acquisition/jobs`` is a route, so a rule that called
      either of them a leak would be switched off within a day;
    * provider URLs are set aside first, because naming where an object came from is the
      whole point of provenance.

    The known gap is stated rather than hidden: a slash-rooted *directory* with no extension
    that is not one of this run's roots would not be caught by shape.  The ``roots`` argument
    is what closes that for the machine this test runs on, and a POSIX deployment gets the
    same coverage from its own run roots rather than from a looser rule that would fire on
    every API path.
    """
    text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
    haystack = re.sub(r"https?://\S+", " ", text)
    found = list(ABSOLUTE.findall(haystack))
    found += [token for token in ROOTED.findall(haystack) if FILE_SUFFIX.search(token)]
    normalised = {str(root).replace("\\", "/") for root in roots}
    for token in re.findall(r"(?<![\w])(?:/[A-Za-z0-9_.\-/]+)+", haystack):
        if any(token.startswith(root) for root in normalised) and token not in found:
            found.append(token)
    for root in normalised:                    # a root appearing anywhere is a leak, split or not
        if root and root in haystack.replace("\\", "/") and root not in found:
            found.append(root)
    return sorted(set(found))


def _run_roots(libraries, service, tmp_path) -> list:
    """Every absolute root this run owns: the Libraries, the staging root, the temp tree.

    Passing them in is what makes the shape rule enough: a fragment of one of these paths is
    a leak even when the rule that recognises roots cannot see it in isolation.
    """
    roots = [str(service.staging_root), str(tmp_path)]
    for key, library in libraries.items():
        if key == "registry":
            continue
        roots.append(str(library.root_path))
    return roots


def _files_under(root: Path) -> dict:
    if not root.is_dir():
        return {}
    return {path.relative_to(root).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(root.rglob("*")) if path.is_file()}


def _directories_under(root: Path) -> list:
    if not root.is_dir():
        return []
    return sorted(path.relative_to(root).as_posix()
                  for path in root.rglob("*") if path.is_dir())


def _staged_job(api_client, queued_job, l32_libraries):
    """A job whose bytes the product really fetched, into the Library it recorded."""
    _record(api_client, queued_job, l32_libraries["SOURCE_A"].library_id)
    answered = _execute(api_client, queued_job)
    assert answered.status_code == 200, answered.text
    return answered


# ------------------------------------------------------------------ the instrument, calibrated
def test_the_absolute_location_scanner_fires_on_paths_and_only_on_paths():
    """Four sides, because every case below rests on this scanner.

    An over-broad rule reports provenance URLs as leaks and is switched off by the next
    person who runs it; an under-broad one reports a clean body while the mount point is
    still in it.  Both are measured here rather than asserted in prose.
    """
    assert absolute_locations({"p": "D:\\Vault\\item.tif"}), "a drive-letter path went unseen"
    assert absolute_locations({"p": "\\\\NAS2\\archive\\item.tif"}), "a UNC root went unseen"
    assert absolute_locations({"p": "/srv/vault/item.tif"}) == ["/srv/vault/item.tif"]
    # what must NOT be reported: provider identifiers, API routes, relative layout, URLs
    assert absolute_locations({"source_url": "https://iiif.example.org/image/L1.jpg/full/0/"}) == []
    assert absolute_locations({"staging_relative_path": "acquisition_staging/j1/raw/x.bin"}) == []
    assert absolute_locations({"external_id": "/9200579/open1"}) == []
    # and a mixed payload still reports the path, so exclusion cannot hide an offence
    mixed = absolute_locations({"source_url": "https://example.org/a/b",
                                "p": "/home/operator/.hcis/vault/x.bin"})
    assert mixed == ["/home/operator/.hcis/vault/x.bin"], mixed


# ------------------------------------------------------------- RC1-L33-8: the HTTP surfaces
def test_the_download_success_body_names_no_absolute_location(api_client, session, acq_service,
                                                             queued_job, l32_libraries,
                                                             tmp_path):
    """The download answer must be keepable: digest, byte count, Library id, relative path.

    ``raw_download_path`` used to ride along with no reader anywhere -- one write, zero reads
    -- and its only effect was to put the operator's staging directory into a body that gets
    copied into proxy logs and support bundles.  Removing it is only worth anything if the
    caller can still answer "which bytes, how many, and where relative to the Library I
    chose", so those are asserted by name, and the artifact is then read from disk to prove
    the bytes are exactly where the relative path says they are.
    """
    answered = _staged_job(api_client, queued_job, l32_libraries)
    body = answered.json()
    roots = _run_roots(l32_libraries, acq_service, tmp_path)
    assert absolute_locations(body, roots) == [], (
        f"RC1-L33_8_ABSOLUTE_LOCATION_IN_BODY {absolute_locations(body, roots)}")
    staged = body["staged"]
    assert staged["sha256"] == MEDIA_SHA, staged
    assert staged["size"] == len(MEDIA_BYTES), staged
    assert staged["target_library_id"] == l32_libraries["SOURCE_A"].library_id, staged
    # relative to the staging directory of the Library that was recorded, which is the
    # form a restarted process can re-derive and a remount cannot break
    relative = staged["staging_relative_path"]
    assert "/staged/" in relative and relative.endswith("/open1.jpg"), relative
    assert not Path(relative).is_absolute() and ":" not in relative.split("/")[0], relative
    assert (Path(str(l32_libraries["SOURCE_A"].root_path)) / STAGING_SUBDIR
            / relative).is_file(), relative
    # the keys that carried the mount point are gone, and the ones that replaced them are here
    for forbidden in ("path", "raw_download_path", "sidecar"):
        assert forbidden not in staged, f"RC1-L33_8_LEAKED[{forbidden}]: {staged}"
    assert staged.get("artifact_name") == "open1.jpg", staged
    assert staged.get("sidecar_name", "").endswith(".provenance.json"), staged

    a = l32_libraries["SOURCE_A"]
    # the published path is relative to the recorded Library's staging directory, so the
    # reader needs both halves -- which is the point: no single string in the answer is a
    # location, and the location is still exactly recoverable
    on_disk = Path(str(a.root_path)) / STAGING_SUBDIR / relative
    assert on_disk.is_file(), f"the relative path does not lead anywhere: {on_disk}"
    assert hashlib.sha256(on_disk.read_bytes()).hexdigest() == MEDIA_SHA
    row = session.get(AcquisitionJob, queued_job)
    assert row.state == AcquisitionState.IMPORTING.value, row.state
    assert Path(str(row.download_path)) == on_disk, (
        "the recorded artifact and the published one are different files")


def test_the_job_detail_and_evidence_routes_publish_no_absolute_location(api_client, session,
                                                                        acq_service,
                                                                        queued_job,
                                                                        l32_libraries,
                                                                        tmp_path):
    """The two read routes answer the same question with identities, not with a root."""
    _staged_job(api_client, queued_job, l32_libraries)
    imported = api_client.post("/api/acquisition/import", json={"job_id": queued_job})
    assert imported.status_code == 200, imported.text
    roots = _run_roots(l32_libraries, acq_service, tmp_path)

    detail = api_client.get(f"/api/acquisition/jobs/{queued_job}")
    assert detail.status_code == 200, detail.text
    assert absolute_locations(detail.json(), roots) == [], (
        f"RC1-L33_8_ABSOLUTE_LOCATION_IN_BODY {absolute_locations(detail.json(), roots)}")
    assert "download_path" not in detail.json(), "the raw column is back in the payload"
    file_row = detail.json()["file"]
    assert file_row["recorded"] is True, file_row
    assert file_row["sha256"] == MEDIA_SHA and file_row["bytes"] == len(MEDIA_BYTES), file_row
    assert file_row["artifact_name"] == "open1.jpg", file_row
    assert file_row["location"] == "LIBRARY_ID_PLUS_RELATIVE_PATH", file_row

    evidence = api_client.get(f"/api/acquisition/evidence/{queued_job}")
    assert evidence.status_code == 200, evidence.text
    assert absolute_locations(evidence.json(), roots) == [], (
        f"RC1-L33_8_ABSOLUTE_LOCATION_IN_BODY {absolute_locations(evidence.json(), roots)}")
    assert absolute_locations(imported.json(), roots) == [], (
        f"RC1-L33_8_ABSOLUTE_LOCATION_IN_BODY {absolute_locations(imported.json(), roots)}")
    # and structurally: the registry's own answer carries absolute_path for every
    # physical copy, and none of it may reach a client
    leaked_keys = sorted({key for loc in (imported.json().get("blob") or {}).get(
        "locations") or [] if isinstance(loc, dict) for key in loc
        if key in ("absolute_path", "path", "root_path")})
    assert leaked_keys == [], f"RC1-L33_8_LOCATION_KEY_PUBLISHED {leaked_keys}"
    # the evidence answer must still say *where*, in the only durable form that survives a
    # remount: the Library identity and the vault-relative path of the original
    assert evidence.json()["file"]["target_library_id"] == \
        l32_libraries["SOURCE_A"].library_id, evidence.json()["file"]
    assert evidence.json()["source_version_id"] == imported.json()["source_version_id"]


def test_the_records_written_beside_the_bytes_hold_no_absolute_location(api_client, session,
                                                                       acq_service,
                                                                       queued_job,
                                                                       l32_libraries,
                                                                       tmp_path):
    """``staging.json`` and the artifact sidecar travel with the file, so they count too.

    A sidecar whose ``staged_path`` names the mount is a fact that goes stale the moment the
    volume moves, and it is copied wherever the artifact is copied.  Both records are re-read
    from disk and their relative path is checked against where the file actually is, so an
    answer that is merely empty would not pass.
    """
    _staged_job(api_client, queued_job, l32_libraries)
    roots = _run_roots(l32_libraries, acq_service, tmp_path)
    row = session.get(AcquisitionJob, queued_job)
    staged = Path(str(row.download_path))
    assert staged.is_file(), staged
    a_root = Path(str(l32_libraries["SOURCE_A"].root_path))
    # both records describe the artifact relative to the staging root they were given, which
    # is the only form that survives a remount -- so the expected value is derived from where
    # the file actually sits, not from a remembered string
    staging_root = staged.parents[2]
    expected_relative = staged.relative_to(staging_root).as_posix()
    assert expected_relative.endswith("/open1.jpg"), expected_relative
    sidecar = staged.with_suffix(staged.suffix + ".provenance.json")
    ownership = staged.parent / "staging.json"
    assert sidecar.is_file(), sidecar
    written = json.loads(sidecar.read_text(encoding="utf-8"))
    assert absolute_locations(written, roots) == [], (
        f"RC1-L33_8_ABSOLUTE_LOCATION_IN_RECORD {absolute_locations(written, roots)}")
    assert written["sha256"] == MEDIA_SHA, written
    assert written["staged_relative_path"] == expected_relative, (
        f"the sidecar names a different place than the bytes occupy: "
        f"{written['staged_relative_path']!r} != {expected_relative!r}")
    assert ownership.is_file(), f"no ownership record beside the artifact: {staged.parent}"
    record = json.loads(ownership.read_text(encoding="utf-8"))
    assert absolute_locations(record, roots) == [], (
        f"RC1-L33_8_ABSOLUTE_LOCATION_IN_RECORD {absolute_locations(record, roots)}")
    assert record["staged_relative_path"] == expected_relative, record
    assert record["acquisition_job_id"] == queued_job and record["provider_id"] == "europeana", record
    # RC1-L33-9, measured and registered rather than quietly asserted either way: this
    # artifact-level record is written from the *pre-completion* attribution, which spreads
    # last and overwrites the "STAGED / completed" the writer set two keys earlier, so it
    # reads completed=False for bytes that are verified and in place.  Nothing in the product
    # or the tests reads this file -- the job-level record at ``<job>/staging.json`` is the
    # authoritative one and says completed=True -- so the mislabel is inert today, which is
    # why it is registered instead of being folded into this round's three fixes.
    assert record["completed"] is False, (
        f"RC1-L33-9 changed shape: {record}")
    job_record = json.loads((staged.parents[3] / "staging.json").read_text(encoding="utf-8"))
    assert job_record["completed"] is True and job_record["resumable"] is False, job_record
    assert absolute_locations(job_record, roots) == [], (
        f"RC1-L33_8_ABSOLUTE_LOCATION_IN_RECORD {absolute_locations(job_record, roots)}")


def test_the_event_ledger_and_audit_envelopes_from_one_run_hold_no_location(api_client, session,
                                                                          acq_service,
                                                                          queued_job,
                                                                          l32_libraries,
                                                                          tmp_path):
    """§15's durable half, measured for a run that *succeeded* rather than one that refused."""
    _staged_job(api_client, queued_job, l32_libraries)
    imported = api_client.post("/api/acquisition/import", json={"job_id": queued_job})
    assert imported.status_code == 200, imported.text
    version_id = imported.json()["source_version_id"]
    roots = _run_roots(l32_libraries, acq_service, tmp_path)

    events = session.scalars(select(AcquisitionEvent)
                             .where(AcquisitionEvent.job_id == queued_job)).all()
    audit = session.scalars(select(AuditEvent).where(
        AuditEvent.object_ref.in_([queued_job, version_id]))).all()
    assert len(events) > 0 and len(audit) > 0, "an empty read is not a clean read"
    leaks = [{"kind": "event", "type": row.event_type,
              "found": absolute_locations(row.detail_json, roots)}
             for row in events if absolute_locations(row.detail_json, roots)]
    leaks += [{"kind": "audit", "type": row.event_type,
               "found": absolute_locations(row.details_json, roots)}
              for row in audit if absolute_locations(row.details_json, roots)]
    assert leaks == [], leaks
    # the run really did write the semantic events, so "no leaks" is not an empty read
    written_types = sorted({row.event_type for row in events})
    for expected in ("DOWNLOAD_COMPLETED", "VAULT_COMMIT_READY", "VAULT_IMPORTED"):
        assert expected in written_types, (expected, written_types)
    assert all(isinstance(row.detail_json, dict) for row in events), written_types
    assert all(isinstance(row.details_json, dict) for row in audit), [
        row.event_type for row in audit]


# --------------------------------------------------------------------- RC1-L33-5: the location
def test_the_staged_copy_is_not_registered_but_a_real_second_library_still_is(session,
                                                                              api_client,
                                                                              queued_job,
                                                                              l32_libraries,
                                                                              tmp_path):
    """The narrowing, and the guarantee it must not have taken with it.

    Acquisition's incoming file is scratch, so it is no longer recorded as a location.  The
    vault's L2.1 behaviour for a file that genuinely sits in another registered Library is
    what makes a NAS copy or a second drive discoverable, and that half still has to work --
    otherwise this test would be measuring a deletion rather than a distinction.
    """
    from hcis.services.source_vault import SourceVaultService

    a = l32_libraries["SOURCE_A"]
    b = l32_libraries["SOURCE_B"]
    _staged_job(api_client, queued_job, l32_libraries)
    imported = api_client.post("/api/acquisition/import", json={"job_id": queued_job})
    assert imported.status_code == 200, imported.text
    blob = imported.json()["blob"] or {}
    blob_id = blob["blob_id"]
    rows = session.scalars(select(ContentBlobLocation)
                           .where(ContentBlobLocation.blob_id == blob_id)).all()
    paths = sorted(str(row.relative_path).replace("\\", "/") for row in rows)
    digest_prefix = f"{MEDIA_SHA[:2]}/{MEDIA_SHA}/"
    assert paths and all(p.startswith(digest_prefix) for p in paths), (
        f"RC1-L33_5_NON_CANONICAL_ROW: {paths}")
    assert {row.library_id for row in rows} == {a.library_id}, (
        f"locations in the wrong libraries: {[(r.library_id, r.relative_path) for r in rows]}")
    staging_rows = [p for p in paths if p.startswith(STAGING_SUBDIR + "/")]
    assert staging_rows == [], f"the staged artifact became a location: {staging_rows}"

    # positive control on the other side of the rule: a copy that really lives in a second
    # registered Library is still recorded, because those bytes are not scratch
    inside = Path(str(b.root_path)) / "elsewhere"
    inside.mkdir(parents=True, exist_ok=True)
    seed = inside / "same-bytes.jpg"
    seed.write_bytes(MEDIA_BYTES)
    SourceVaultService(session, Path(str(a.root_path))).ingest(seed, title="NAS copy")
    session.commit()
    rows_after = session.scalars(select(ContentBlobLocation)
                                 .where(ContentBlobLocation.blob_id == blob_id)).all()
    assert any(str(row.relative_path).replace("\\", "/") == "elsewhere/same-bytes.jpg"
               and row.library_id == b.library_id for row in rows_after), (
        "L2_1_SECOND_LIBRARY_LOCATION_NOT_RECORDED: "
        f"{[(row.library_id, row.relative_path) for row in rows_after]}")


# ---------------------------------------------------------------------- RC1-L33-4: the refusal
def test_a_refused_handoff_creates_no_marker_no_directory_and_no_rows(api_client, session,
                                                                     queued_job, l32_libraries):
    """Zero final-vault mutation on a refusal, and the normal commit that still mutates.

    The destination here is reachable but its marker names somebody else's library, so the
    handoff stops before the vault is opened at all.  That is the shape in which "the refusal
    wrote nothing" is checkable against the whole tree -- files and directories, not just
    payload bytes -- and it is checked that way below.  The same job, with a truthful marker,
    then has to produce the marker, the digest directory, the blob and the location: without
    that half, an implementation that never writes anything would pass.
    """
    a = l32_libraries["SOURCE_A"]
    root = Path(str(a.root_path))
    _staged_job(api_client, queued_job, l32_libraries)
    marker = root / MARKER
    payload = json.loads(marker.read_text(encoding="utf-8"))
    payload["library_id"] = "lib-not-this-drive"
    marker.write_text(json.dumps(payload), encoding="utf-8")
    files_before, directories_before = _files_under(root), _directories_under(root)
    blobs_before = session.scalar(select(func.count()).select_from(ContentBlob))
    locations_before = session.scalar(select(func.count()).select_from(ContentBlobLocation))

    refused = api_client.post("/api/acquisition/import", json={"job_id": queued_job})
    assert refused.status_code == 409, refused.text
    assert refused.json()["detail"]["code"] == "TARGET_LIBRARY_IDENTITY_MISMATCH", refused.json()
    assert _files_under(root) == files_before, (
        f"RC1-L33_4_REFUSAL_TOUCHED_FILES: {set(_files_under(root)) ^ set(files_before)}")
    assert _directories_under(root) == directories_before, (
        f"RC1-L33_4_REFUSAL_TOUCHED_DIRECTORIES: "
        f"{set(_directories_under(root)) ^ set(directories_before)}")
    assert (root / VAULT_MARKER).is_file() is False, "the refusal stamped the vault root"
    assert session.scalar(select(func.count()).select_from(ContentBlob)) == blobs_before
    assert session.scalar(select(func.count()).select_from(
        ContentBlobLocation)) == locations_before
    row = session.get(AcquisitionJob, queued_job)
    assert row.state != AcquisitionState.READY.value and row.imported_source_version_id is None

    # positive control: the truthful marker restores a normal, mutating commit
    payload["library_id"] = a.library_id
    marker.write_text(json.dumps(payload), encoding="utf-8")
    accepted = api_client.post("/api/acquisition/import", json={"job_id": queued_job})
    assert accepted.status_code == 200, accepted.text
    evidence = accepted.json()["readiness"]["evidence"]
    assert (root / VAULT_MARKER).is_file(), "L33_4_MARKER_NEVER_WRITTEN"
    assert (root / evidence["final_relative_path"]).is_file()
    assert session.scalar(select(func.count()).select_from(ContentBlob)) == blobs_before + 1
    assert session.scalar(select(func.count()).select_from(
        ContentBlobLocation)) == locations_before + 1, (
        f"{[(r.library_id, r.relative_path) for r in session.scalars(
            select(ContentBlobLocation)).all()]}")
    assert session.get(AcquisitionJob, queued_job).state == AcquisitionState.READY.value
    version = session.get(SourceVersion, accepted.json()["source_version_id"])
    path, read = VaultRegistry(session).bytes_path(version)
    assert read["resolved_via"] == "BLOB_LOCATION" and path.is_file(), read
