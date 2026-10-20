"""RC1-STO-5 regression: every internal source-byte reader answers to the registry.

The defect this closes (``RC1-STO-5``) is that six internal readers opened
``Path(version.immutable_path)`` -- a column nothing updates when a library root moves or
when a second copy appears elsewhere.  After L2.1 there is exactly one way to get at the
bytes:

    SourceVersion -> ContentBlob -> PhysicalLocation -> Library Registry -> reachable file

and the column is only consulted for rows that predate the blob tables, marked
``authoritative: False``.

Each test below drives the *stale-column* situation on purpose and asks whether the
product still gets the right answer:

  * a decoy file the column now points at must never be served;
  * a library whose root moved must still serve the bytes;
  * every copy offline => CONTENT_OFFLINE, never 404 and never "deleted";
  * a deliberately detached location must not be resurrected by the stale column;
  * a pre-L2.1 row still reads, and says it is reading the legacy way;
  * a job stage with unreachable bytes reports BLOCKED_EXTERNAL and produces no derived rows.
"""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from hcis.api.deps import get_session
from hcis.api.routes import datasets as dataset_routes
from hcis.api.routes import sources as source_routes
from hcis.domain.models import Observation, Segment, SourceLocation, SourceVersion
from hcis.services.observations import StructuredObservationService
from hcis.services.source_vault import SourceVaultService
from hcis.storage.libraries import LibraryRegistry
from hcis.storage.vault_registry import BlobError, VaultRegistry
from hcis.workers import pipeline

TEXT = "崇禎二年十一月，京師戒嚴。抄本甲。"
OTHER = "冒名顶替的字节，不是这本史料。"


def _sha(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


@pytest.fixture
def library_vault(session, tmp_path):
    """A registered SOURCE library that *contains* the vault, plus one ingested version.

    Registering the library is what makes the registry able to answer; the plain
    ``workspace`` fixture has no libraries at all, which is exactly the pre-L1 shape.
    """
    reg = LibraryRegistry(session)
    lib = reg.register(root=tmp_path / "drive_e" / "书库", name="E 书库", library_type="SOURCE")
    Path(lib.root_path).mkdir(parents=True, exist_ok=True)
    vault_root = Path(lib.root_path) / "vault"
    source_file = tmp_path / "敘述史料.txt"
    source_file.write_text(TEXT, encoding="utf-8")
    imported = SourceVaultService(session, vault_root).ingest(source_file, title="明季北略")
    session.commit()
    return {"reg": reg, "lib": lib, "vault_root": vault_root, "imported": imported,
            "source_file": source_file, "bytes": TEXT.encode("utf-8")}


def _version(session, imported) -> SourceVersion:
    return session.get(SourceVersion, imported["source_version_id"])


@pytest.fixture
def reader_client(session):
    """The real sources + datasets routers, bound to this session's database."""
    app = FastAPI()
    app.include_router(source_routes.router)
    app.include_router(dataset_routes.router)
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as client:
        yield client


# ------------------------------------------------------- the column is never the authority
def test_a_stale_column_pointing_at_a_real_decoy_does_not_change_what_is_served(session,
                                                                                library_vault,
                                                                                tmp_path):
    version = _version(session, library_vault["imported"])
    decoy = tmp_path / "decoy.txt"
    decoy.write_text(OTHER, encoding="utf-8")
    version.immutable_path = str(decoy)          # the RC1-STO-5 shape: the row lies
    session.commit()

    path, evidence = VaultRegistry(session).bytes_path(version)
    assert evidence["resolved_via"] == "BLOB_LOCATION", evidence
    assert path.read_bytes() == library_vault["bytes"], "the decoy must not be served"
    assert _sha(path.read_bytes()) == version.sha256


def test_the_http_reader_serves_the_registry_bytes_when_the_column_is_stale(session,
                                                                           library_vault,
                                                                           reader_client,
                                                                           tmp_path):
    imported = library_vault["imported"]
    version = _version(session, imported)
    version.immutable_path = str(tmp_path / "nowhere.txt")
    session.commit()

    response = reader_client.get(f"/api/sources/versions/{imported['source_version_id']}/content")
    assert response.status_code == 200, response.text
    assert response.content.decode("utf-8") == TEXT
    assert "nowhere.txt" not in response.text


def test_the_projection_checker_notices_the_stale_column(session, library_vault):
    """L2 kept a checker for exactly this drift; the reader no longer depends on the
    column, but the inconsistency must still be visible to an auditor."""
    imported = library_vault["imported"]
    version = _version(session, imported)
    assert VaultRegistry(session).projection_agreement()["status"] == "PASS"
    version.immutable_path = r"W:\gone\vault\x\敘述史料.txt"
    session.commit()
    report = VaultRegistry(session).projection_agreement()
    assert len(report["mismatches"]) == 1, report
    assert imported["source_version_id"] in [m["version_id"] for m in report["mismatches"]]
    assert report["status"] == "FAIL", report


def test_a_library_root_that_moved_still_answers_through_the_registry(session, library_vault,
                                                                     tmp_path):
    """L2.9's promise at reader level: the identity is the library, not the drive."""
    imported = library_vault["imported"]
    version = _version(session, imported)
    old_root = Path(library_vault["lib"].root_path)
    recorded = version.immutable_path
    moved = tmp_path / "drive_g" / "书库_relocated"
    shutil.move(str(old_root), str(moved))
    library_vault["reg"].update_root(library_vault["lib"].library_id, moved)

    path, evidence = VaultRegistry(session).bytes_path(version)
    assert evidence["resolved_via"] == "BLOB_LOCATION"
    assert str(path).startswith(str(moved)), (path, moved)
    assert not Path(recorded).exists(), "the stale column really does point at nothing here"
    assert path.read_bytes() == library_vault["bytes"]


# ------------------------------------------------------------------ availability honesty
def test_every_copy_offline_is_content_offline_not_a_missing_source(session, library_vault,
                                                                   reader_client):
    imported = library_vault["imported"]
    library_vault["reg"].set_status(library_vault["lib"].library_id, "OFFLINE", reason="盘已摘除")

    with pytest.raises(BlobError) as exc:
        VaultRegistry(session).bytes_path(_version(session, imported))
    assert exc.value.code == "CONTENT_OFFLINE", exc.value.code
    assert exc.value.resolution["source_present"] is True

    response = reader_client.get(f"/api/sources/versions/{imported['source_version_id']}/content")
    assert response.status_code == 503, response.text
    detail = response.json()["detail"]
    assert detail["code"] == "CONTENT_OFFLINE", detail
    assert detail["source_present"] is True, detail
    assert detail["not_deleted_evidence"] is True, detail
    # the answer must never be shaped like a deletion, whatever it says in prose
    assert detail["code"] not in ("SOURCE_VERSION_NOT_FOUND", "SOURCE_DELETED",
                                  "VAULT_FILE_MISSING", "OUTSIDE_SOURCE_VAULT"), detail
    assert response.status_code != 404, response.text


def test_a_detached_location_is_not_resurrected_by_the_stale_column(session, library_vault):
    """The negative half of the NO_LOCATION fallback.

    Detach is a deliberate act: the row is gone, the bytes stay on disk.  Reading them
    back because the version still remembers the path would make the detach a no-op, so
    the resolver must refuse even though the file is right there.
    """
    imported = library_vault["imported"]
    version = _version(session, imported)
    registry = VaultRegistry(session)
    blob = registry.blob_for_sha(version.sha256)
    locations = registry.locations_for(blob["blob_id"])
    assert locations and Path(locations[0]["absolute_path"]).is_file()
    registry.detach(locations[0]["location_id"])
    session.commit()

    with pytest.raises(BlobError) as exc:
        registry.bytes_path(version)
    assert exc.value.code == "NO_LOCATION", exc.value.code
    assert Path(version.immutable_path).is_file(), "the file is there -- and still refused"


def test_a_blob_that_was_never_located_falls_back_and_says_so(session, tmp_path):
    """The pre-L1/upgrade shape: ingest recorded a blob but no library covered the path.

    Reading the recorded column here is compatibility, not authority, and the evidence
    has to carry both that admission and ``authoritative: False``.
    """
    from hcis.domain.models import Source

    root = tmp_path / "未登记 目录"
    root.mkdir()
    payload = "未经登记库的一处副本。".encode("utf-8")
    (root / "孤本.txt").write_bytes(payload)

    registry = VaultRegistry(session)
    blob = registry.register_blob(sha256=_sha(payload), byte_size=len(payload),
                                  origin="VAULT_INGEST")
    assert registry.locations_for(blob["blob_id"]) == []

    session.add(Source(id="unlocated-source", canonical_title="孤本", source_type="MANUSCRIPT",
                       language="zh"))
    session.add(SourceVersion(id="unlocated-version", source_id="unlocated-source",
                              sha256=_sha(payload), filename="孤本.txt",
                              immutable_path=str(root / "孤本.txt"),
                              privacy_class="LOCAL_PREFERRED", metadata_json={}))
    session.commit()

    version = session.get(SourceVersion, "unlocated-version")
    path, evidence = registry.bytes_path(version)
    assert evidence["resolved_via"] == "LEGACY_IMMUTABLE_PATH", evidence
    assert evidence["authoritative"] is False
    assert "NO_LOCATION_RECORDED" in evidence["reason"], evidence
    assert path.read_bytes() == payload


def test_a_row_from_before_the_blob_tables_still_reads_as_legacy(session, tmp_path):
    from hcis.domain.models import Source

    root = tmp_path / "旧工作区"
    root.mkdir()
    payload = "升级前入库的原件字节。".encode("utf-8")
    (root / "旧版.txt").write_bytes(payload)
    session.add(Source(id="legacy-source", canonical_title="旧版", source_type="MANUSCRIPT",
                       language="zh"))
    version = SourceVersion(id="legacy-version", source_id="legacy-source",
                            sha256=_sha(payload), filename="旧版.txt",
                            immutable_path=str(root / "旧版.txt"),
                            privacy_class="LOCAL_PREFERRED", metadata_json={})
    session.add(version)
    session.commit()

    path, evidence = VaultRegistry(session).bytes_path(version)
    assert evidence["resolved_via"] == "LEGACY_IMMUTABLE_PATH"
    assert evidence["authoritative"] is False
    assert path.read_bytes() == payload


# ------------------------------------------------------------------------ job stages
def test_parse_stage_reports_blocked_external_and_writes_nothing_when_offline(session,
                                                                             library_vault):
    imported = library_vault["imported"]
    library_vault["reg"].set_status(library_vault["lib"].library_id, "OFFLINE", reason="盘已摘除")

    outcome = pipeline.stage_parse(session, SimpleNamespace(payload_json={}),
                                   {"source_version_id": imported["source_version_id"]})
    assert outcome["status"] == "BLOCKED_EXTERNAL", outcome
    assert outcome["reason"] == "CONTENT_OFFLINE", outcome
    assert outcome["source_present"] is True and outcome["not_deleted_evidence"] is True
    assert session.query(Segment).count() == 0, "a blocked stage must not fake derived rows"

    # the same stage, once the volume is back, does the work -- so the block is a real
    # judgement about availability, not a permanent refusal
    library_vault["reg"].set_status(library_vault["lib"].library_id, "ONLINE", reason="重新挂载")
    worked = pipeline.stage_parse(session, SimpleNamespace(payload_json={}),
                                  {"source_version_id": imported["source_version_id"]})
    assert worked["status"] == "SUCCEEDED", worked
    assert worked["bytes_resolution"]["resolved_via"] == "BLOB_LOCATION"
    assert session.query(Segment).count() > 0


def test_dataset_preview_raises_the_named_code_and_the_route_answers_503(session, reader_client,
                                                                        tmp_path):
    """The structured pipeline's reader goes through the same resolver."""
    from hcis.domain.models import Source

    root = tmp_path / "dataset_lib"
    root.mkdir()
    payload = "year,place,variable,value,unit\n1635,陕西,grain_price,2.5,两\n".encode("utf-8")
    csv_path = tmp_path / "series.csv"
    csv_path.write_bytes(payload)
    session.add(Source(id="ds-source", canonical_title="米价", source_type="DATASET",
                       language="zh"))
    session.add(SourceVersion(id="ds-version", source_id="ds-source", sha256=_sha(payload),
                              filename="series.csv", immutable_path=str(csv_path),
                              privacy_class="LOCAL_PREFERRED", metadata_json={}))
    session.commit()

    # the row the registry has never located: the recorded path is used, and says so
    preview = StructuredObservationService(session).preview("ds-version")
    assert preview["headers"], preview

    # now the same bytes live in a registered library that is offline: named 503, not
    # a DEGRADED shrug and not a 404
    registry = VaultRegistry(session)
    lib = LibraryRegistry(session).register(root=root, name="数据库", library_type="SOURCE")
    blob = registry.register_blob(sha256=_sha(payload), byte_size=len(payload),
                                  media_type="text/csv")
    shutil.copyfile(csv_path, Path(lib.root_path) / "series.csv")
    registry.add_location(blob_id=blob["blob_id"], library_id=lib.library_id,
                          relative_path="series.csv")
    session.commit()
    LibraryRegistry(session).set_status(lib.library_id, "OFFLINE", reason="数据集库尚未挂载")

    with pytest.raises(BlobError) as exc:
        StructuredObservationService(session).preview("ds-version")
    assert exc.value.code == "CONTENT_OFFLINE", exc.value.code

    response = reader_client.get("/api/datasets/ds-version")
    assert response.status_code == 503, response.text
    detail = response.json()["detail"]
    assert detail["code"] == "CONTENT_OFFLINE", detail
    assert detail["source_present"] is True, detail
    assert session.query(Observation).count() == 0


def test_pipeline_detection_uses_the_location_not_the_stale_column(session, tmp_path):
    """A CSV whose recorded path says ``.txt`` must still rebuild through the structured
    pipeline -- that is the whole point of not trusting the column.  The narrative half
    is checked too, because a one-directional checker is not a checker."""
    from hcis.api.routes.audit import _detect_pipeline
    from hcis.domain.models import Source

    lib_root = tmp_path / "书库"
    lib_root.mkdir()
    registry = VaultRegistry(session)
    lib = LibraryRegistry(session).register(root=lib_root, name="数据库", library_type="SOURCE")

    csv_bytes = b"year,value\n1635,2.5\n"
    txt_bytes = "崇禎二年，大旱。".encode("utf-8")
    (lib_root / "series.csv").write_bytes(csv_bytes)
    (lib_root / "narrative.txt").write_bytes(txt_bytes)
    session.add(Source(id="probe-source", canonical_title="探针", source_type="DATASET",
                       language="zh"))
    session.commit()
    for vid, digest, payload, real_name in (("probe-csv", _sha(csv_bytes), csv_bytes, "series.csv"),
                                            ("probe-txt", _sha(txt_bytes), txt_bytes,
                                             "narrative.txt")):
        blob = registry.register_blob(sha256=digest, byte_size=len(payload))
        registry.add_location(blob_id=blob["blob_id"], library_id=lib.library_id,
                              relative_path=real_name)
        # the recorded column says the opposite of what the library says
        session.add(SourceVersion(id=vid, source_id="probe-source", sha256=digest,
                                  filename=real_name, immutable_path=str(tmp_path / "旧路.dat"),
                                  privacy_class="LOCAL_PREFERRED", metadata_json={}))
    session.commit()

    assert _detect_pipeline(session.get(SourceVersion, "probe-csv"), session) == "structured"
    assert _detect_pipeline(session.get(SourceVersion, "probe-txt"), session) == "narrative"


# --------------------------------------------------------------------------- fixity
def test_fixity_hashes_every_reachable_copy_and_names_the_drifted_one(session, library_vault,
                                                                     tmp_path):
    imported = library_vault["imported"]
    version = _version(session, imported)
    registry = VaultRegistry(session)
    blob = registry.blob_for_sha(version.sha256)

    second = tmp_path / "drive_f" / "副本库"
    second.mkdir(parents=True)
    other_lib = library_vault["reg"].register(root=second, name="F 副本库", library_type="ARCHIVE")
    Path(other_lib.root_path).mkdir(parents=True, exist_ok=True)
    shutil.copyfile(imported["vault_path"], Path(other_lib.root_path) / "同名副本.txt")
    registry.add_location(blob_id=blob["blob_id"], library_id=other_lib.library_id,
                          relative_path="同名副本.txt")
    session.commit()

    vault = SourceVaultService(session, library_vault["vault_root"])
    clean = vault.assert_untouched(imported["source_version_id"])
    assert clean["outcome"] == "MATCH" and clean["copies_checked"] == 2, clean
    assert clean["resolved_via"] == "BLOB_LOCATION"

    (Path(other_lib.root_path) / "同名副本.txt").write_bytes(b"tampered")
    drifted = vault.assert_untouched(imported["source_version_id"])
    assert drifted["outcome"] == "DRIFT", drifted
    bad = [c for c in drifted["copies"] if c["outcome"] == "DRIFT"]
    assert len(bad) == 1 and bad[0]["library_id"] == other_lib.library_id, drifted
    assert [c for c in drifted["copies"] if c["outcome"] == "MATCH"], \
        "the intact copy must still be reported as intact"


def test_fixity_of_an_unmounted_library_is_offline_and_not_missing(session, library_vault):
    imported = library_vault["imported"]
    library_vault["reg"].set_status(library_vault["lib"].library_id, "OFFLINE", reason="盘已摘除")
    vault = SourceVaultService(session, library_vault["vault_root"])

    sweep = vault.fixity_sweep()
    assert sweep["offline"] == 1, sweep
    assert sweep["missing"] == 0, sweep
    assert sweep["drift"] == 0, sweep
    assert sweep["status"] == "DEGRADED", sweep
    row = [r for r in sweep["results"] if r["source_version_id"] == imported["source_version_id"]][0]
    assert row["outcome"] == "OFFLINE" and row["source_present"] is True, row


# ----------------------------------------------------------------------- quoted span
def test_location_detail_returns_no_text_rather_than_a_wrong_one_when_offline(session,
                                                                             library_vault,
                                                                             reader_client):
    imported = library_vault["imported"]
    version = _version(session, imported)
    span = SourceLocation(id="loc-offline", source_version_id=version.id, char_start=0,
                          char_end=len(TEXT), quote_hash=_sha(TEXT.encode("utf-8")))
    session.add(span)
    session.commit()

    online = reader_client.get("/api/sources/locations/loc-offline")
    assert online.status_code == 200, online.text
    assert online.json()["text"] == TEXT, online.json()

    library_vault["reg"].set_status(library_vault["lib"].library_id, "OFFLINE", reason="盘已摘除")
    offline = reader_client.get("/api/sources/locations/loc-offline")
    assert offline.status_code == 200, offline.text
    assert offline.json()["text"] is None, offline.json()
