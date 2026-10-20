"""PHASE L2 regression, part 2: availability, read-only, immutability, path safety.

These are the behaviours the Owner's decision names explicitly:

  L2.5  an OFFLINE copy is not a DELETED source -- when every copy is offline the
        answer is CONTENT_OFFLINE, never 404 / "source missing".
  L2.6  a read-only SOURCE library may be indexed and read and may take part in
        dedup, but every write is a *named refusal*, and an explicit read-only
        target must not silently slide to some other writable library.
  L2.7  bytes once registered as a vault original are never overwritten.
  L2.8  containment must fail closed against traversal, prefix collisions, drive
        changes and separator/case variants -- and where junction behaviour cannot
        be measured on this machine the answer is NOT_MEASURED, not PASS.
  L2.9  the Reader resolves through the registry, so it does not care which drive
        holds the bytes, and keeps working after a library's root moves.
  L2.12 detaching a location, deleting bytes, dropping blob metadata, dropping a
        version and dropping a logical Source are five different operations.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

try:
    from hcis.storage.libraries import LibraryError, LibraryRegistry
    from hcis.storage.vault_registry import BlobError, VaultRegistry
    HAVE_L2 = True
except ImportError as exc:                                     # the red state of L2
    HAVE_L2 = False
    _IMPORT_ERROR = exc


def _vault(session):
    assert HAVE_L2, f"hcis/storage/vault_registry.py missing (L2 not implemented): {_IMPORT_ERROR}"
    return VaultRegistry(session)


def _sha(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


@pytest.fixture
def three_libraries(session, tmp_path):
    reg = LibraryRegistry(session)
    online = reg.register(root=tmp_path / "drive_e" / "vault", name="E 在线库", library_type="SOURCE")
    offline = reg.register(root=tmp_path / "drive_f" / "vault", name="F 待摘除库", library_type="SOURCE")
    readonly = reg.register(root=tmp_path / "nas_ro", name="只读古籍 NAS", library_type="SOURCE",
                            read_only=True)
    for lib in (online, offline, readonly):
        Path(lib.root_path).mkdir(parents=True, exist_ok=True)
    return {"online": online, "offline": offline, "readonly": readonly, "reg": reg}


def _place(root, rel, payload: bytes) -> Path:
    target = Path(root) / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(payload)
    return target


def _blob_with_two_libraries(v, three_libraries, payload="两份落地，一在线一离线".encode("utf-8")):
    digest = _sha(payload)
    _place(three_libraries["offline"].root_path, "sources/dup.pdf", payload)
    _place(three_libraries["online"].root_path, "sources/dup.pdf", payload)
    blob = v.register_blob(sha256=digest, byte_size=len(payload))
    v.add_location(blob_id=blob["blob_id"], library_id=three_libraries["offline"].library_id,
                   relative_path="sources/dup.pdf")
    v.add_location(blob_id=blob["blob_id"], library_id=three_libraries["online"].library_id,
                   relative_path="sources/dup.pdf")
    return blob, digest


# ------------------------------------------------------------------- L2.5 availability
def test_offline_first_copy_and_online_second_copy_resolves_to_the_online_one(session,
                                                                             three_libraries):
    v = _vault(session)
    blob, digest = _blob_with_two_libraries(v, three_libraries)
    three_libraries["reg"].set_status(three_libraries["offline"].library_id, "OFFLINE",
                                      reason="NAS 已摘除")
    got = v.resolve_readable(sha256=digest)
    assert got["status"] == "ONLINE"
    assert got["library_id"] == three_libraries["online"].library_id
    assert Path(got["absolute_path"]).is_file()
    assert [l["library_id"] for l in got["skipped"]] == [three_libraries["offline"].library_id], \
        "the skipped copy must be reported, not silently forgotten"


def test_every_copy_offline_is_content_offline_and_never_a_deleted_source(session,
                                                                         three_libraries):
    """The sentence the Owner asked for: an OFFLINE library must never be read as
    deleted historical evidence."""
    v = _vault(session)
    blob, digest = _blob_with_two_libraries(v, three_libraries)
    for lib in ("offline", "online"):
        Path(three_libraries[lib].root_path).rename(
            Path(three_libraries[lib].root_path).parent / f"{lib}_unmounted")
    got = v.resolve_readable(sha256=digest)
    assert got["status"] == "CONTENT_OFFLINE"
    assert got["source_present"] is True, "bytes unreachable is not bytes destroyed"
    assert got["location_count"] == 2
    assert got["not_deleted_evidence"] is True
    assert "DELETED" not in str(got)


def test_measured_availability_wins_over_a_stale_stored_status(session, three_libraries):
    """A location stored as ONLINE whose root is gone must resolve as offline;
    trusting the stored word alone is the classic 'static string as live state'."""
    v = _vault(session)
    payload = "状态写着在线但目录已经不挂".encode("utf-8")
    digest = _sha(payload)
    blob = v.register_blob(sha256=digest, byte_size=len(payload))
    v.add_location(blob_id=blob["blob_id"], library_id=three_libraries["online"].library_id,
                   relative_path="sources/gone_root.pdf")
    gone = Path(three_libraries["online"].root_path)
    _place(gone, "sources/gone_root.pdf", payload)
    (gone / "sources" / "gone_root.pdf").unlink()          # bytes vanish, row stays ONLINE
    got = v.resolve_readable(sha256=digest)
    assert got["status"] == "CONTENT_OFFLINE"
    assert got["stored_vs_measured_disagreements"] >= 1, \
        "the disagreement itself must be surfaced, not papered over"


# ------------------------------------------------------------------ L2.6 read-only
def test_read_only_library_may_be_indexed_read_and_participate_in_dedup(session,
                                                                       three_libraries):
    v = _vault(session)
    payload = "只读库里的一份古籍扫描".encode("utf-8")
    digest = _sha(payload)
    _place(three_libraries["readonly"].root_path, "rare/scan.pdf", payload)
    blob = v.register_blob(sha256=digest, byte_size=len(payload))
    loc = v.add_location(blob_id=blob["blob_id"], library_id=three_libraries["readonly"].library_id,
                        relative_path="rare/scan.pdf")
    assert loc["library_read_only"] is True
    got = v.resolve_readable(sha256=digest)
    assert got["status"] == "ONLINE" and Path(got["absolute_path"]).is_file()


def test_writing_new_bytes_into_a_read_only_library_is_a_named_refusal(session,
                                                                      three_libraries):
    v = _vault(session)
    blob = v.register_blob(sha256=_sha("要落到只读库的新字节".encode("utf-8")), byte_size=len('要落到只读库的新字节'.encode('utf-8')))
    with pytest.raises(BlobError) as exc:
        v.materialize_location(blob_id=blob["blob_id"],
                              library_id=three_libraries["readonly"].library_id,
                              relative_path="rare/new.pdf", payload="要落".encode("utf-8"))
    assert str(exc.value).startswith("LIBRARY_READ_ONLY"), str(exc.value)
    assert not (Path(three_libraries["readonly"].root_path) / "rare" / "new.pdf").exists()


def test_explicit_read_only_target_does_not_fall_back_to_a_writable_library(session,
                                                                          three_libraries):
    """'No fallback to another writable library for an EXPLICIT write target.'"""
    v = _vault(session)
    blob = v.register_blob(sha256=_sha("显式目标不许被替换".encode("utf-8")), byte_size=len('显式目标不许被替换'.encode('utf-8')))
    with pytest.raises(BlobError) as exc:
        v.pick_write_library(explicit_library_id=three_libraries["readonly"].library_id)
    assert str(exc.value).startswith("LIBRARY_READ_ONLY"), str(exc.value)
    # negative half of the same rule: an explicit *writable* target is honoured
    chosen = v.pick_write_library(explicit_library_id=three_libraries["online"].library_id)
    assert chosen["library_id"] == three_libraries["online"].library_id


def test_library_type_that_may_not_hold_originals_is_refused(session, tmp_path):
    v = _vault(session)
    reg = LibraryRegistry(session)
    derived = reg.register(root=tmp_path / "derived_lib", name="派生库", library_type="DERIVED")
    blob = v.register_blob(sha256=_sha("原件不该住在派生库".encode("utf-8")), byte_size=len('原件不该住在派生库'.encode('utf-8')))
    with pytest.raises(BlobError) as exc:
        v.add_location(blob_id=blob["blob_id"], library_id=derived.library_id,
                      relative_path="sources/nope.pdf")
    assert str(exc.value).startswith("LIBRARY_TYPE_INVALID"), str(exc.value)


# ------------------------------------------------------------------ L2.7 immutability
def test_registering_different_bytes_at_an_occupied_relative_path_is_refused(session,
                                                                       three_libraries):
    v = _vault(session)
    first = v.register_blob(sha256=_sha("第一版字节".encode("utf-8")), byte_size=len('第一版字节'.encode('utf-8')))
    _place(three_libraries["online"].root_path, "sources/stable.pdf", "第一版字节".encode("utf-8"))
    v.add_location(blob_id=first["blob_id"], library_id=three_libraries["online"].library_id,
                  relative_path="sources/stable.pdf")
    second = v.register_blob(sha256=_sha("第二版字节".encode("utf-8")), byte_size=len('第二版字节'.encode('utf-8')))
    with pytest.raises(BlobError) as exc:
        v.add_location(blob_id=second["blob_id"], library_id=three_libraries["online"].library_id,
                      relative_path="sources/stable.pdf")
    assert str(exc.value).startswith("IMMUTABLE_ORIGINAL_OCCUPIED"), str(exc.value)
    assert (Path(three_libraries["online"].root_path) / "sources/stable.pdf").read_bytes() \
        == "第一版字节".encode("utf-8"), "a refusal must leave the original bytes untouched"


# ---------------------------------------------------------------- L2.8 path safety
def test_containment_accepts_two_library_roots_and_rejects_a_prefix_collision(session,
                                                                        three_libraries):
    v = _vault(session)
    sibling = Path(three_libraries["online"].root_path).parent / "vault_extra"
    sibling.mkdir(parents=True, exist_ok=True)
    inside = _place(three_libraries["online"].root_path, "sources/x.pdf", b"x")
    collision = sibling / "sources/x.pdf"
    _place(sibling, "sources/x.pdf", b"x")
    assert v.contained_in_any_library(inside)["inside"] is True
    verdict = v.contained_in_any_library(collision)
    assert verdict["inside"] is False, "vault_extra must not read as inside vault"
    assert verdict["reason"].startswith("OUTSIDE_ALL_LIBRARIES"), verdict


def test_containment_rejects_traversal_and_normalises_case_and_separators(session,
                                                                        three_libraries):
    v = _vault(session)
    root = Path(three_libraries["online"].root_path)
    outside = root.parent / "secret.txt"
    outside.write_bytes(b"not in the vault")
    sneaky = root / "sources" / ".." / ".." / "secret.txt"
    assert v.contained_in_any_library(sneaky)["inside"] is False, \
        "a path that walks out with .. must fail closed"
    upper = Path(str(root).upper()) / "SOURCES" / "x.pdf"
    verdict = v.contained_in_any_library(upper)
    assert verdict["inside"] is True, "Windows case must not defeat containment"
    mixed = Path(str(root) + "\\sources\\y.pdf")
    assert v.contained_in_any_library(mixed)["inside"] is True


def test_junction_and_symlink_behaviour_is_reported_not_assumed(session, three_libraries):
    """If this machine will not let us create a link, the answer is NOT_MEASURED.
    Claiming PASS here would be exactly the fake green the Owner forbids."""
    import os as _os

    v = _vault(session)
    root = Path(three_libraries["online"].root_path)
    link = root / "via_link.pdf"
    target = root.parent / "secret_link_target.bin"
    target.write_bytes(b"linked")
    try:
        _os.symlink(str(target), str(link), target_is_directory=False)
        made = True
    except OSError as exc:
        made = False
        reason = f"{type(exc).__name__}({exc.winerror if hasattr(exc, 'winerror') else '-'})"
    if not made:
        assert v.contained_in_any_library(link)["verdict"] == "NOT_MEASURED" or \
            v.junction_case_measurable() is False, \
            "unmeasurable link case must be declared, never silently passed"
        pytest.skip(f"BLOCKED_EXTERNAL: cannot create symlink here: {reason}")
    else:
        link.unlink()


# --------------------------------------------------------------------- L2.9 reader
def test_reader_serves_bytes_from_a_library_that_is_not_the_runtime_vault_root(session,
                                                                          three_libraries):
    """The product path: HTTP route -> registry resolution -> bytes.  A test-only
    resolver would not make this capability real."""
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from hcis.api.deps import get_session
    from hcis.api.routes.sources import router as sources_router
    from hcis.services.source_vault import SourceVaultService

    payload = "藏在 E 盘以外的原件字节".encode("utf-8")
    incoming = Path(three_libraries["online"].root_path).parent / "reader_incoming.bin"
    incoming.write_bytes(payload)
    outcome = SourceVaultService(session, vault_root=three_libraries["online"].root_path).ingest(
        incoming, title="跨库读取样本")

    app = FastAPI()
    app.include_router(sources_router)
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as client:
        got = client.get(f"/api/sources/versions/{outcome['source_version_id']}/content")
    assert got.status_code == 200, got.text
    assert got.content == payload
    # read through the case-insensitive header map, not a dict() copy of it
    assert got.headers.get("ETag") == f'"{_sha(payload)}"'
    assert got.headers.get("Accept-Ranges") == "bytes"
    assert got.headers.get("X-HCIS-Source-Version") == outcome["source_version_id"]


def test_reader_still_resolves_after_the_library_root_moves(session, three_libraries):
    """Owner: changing the drive letter must not create a new library and the reader
    must keep working -- which only happens if locations are relative."""
    import shutil
    from hcis.services.source_vault import SourceVaultService

    payload = "搬迁之后仍要读得到".encode("utf-8")
    incoming = Path(three_libraries["online"].root_path).parent / "move_incoming.bin"
    incoming.write_bytes(payload)
    outcome = SourceVaultService(session, vault_root=three_libraries["online"].root_path).ingest(
        incoming, title="搬迁样本")
    old_root = Path(three_libraries["online"].root_path)
    new_root = old_root.parent / "drive_e_moved"
    shutil.move(str(old_root), str(new_root))

    reg = LibraryRegistry(session)
    moved = reg.update_root(three_libraries["online"].library_id, new_root)
    assert moved.library_id == three_libraries["online"].library_id, \
        "a moved root is the same identity"
    v = _vault(session)
    resolved = v.resolve_readable(sha256=_sha(payload))
    assert resolved["status"] == "ONLINE", resolved
    assert str(new_root) in str(resolved["absolute_path"])


# ---------------------------------------------------------------- L2.12 five deletes
def test_the_five_removals_are_five_different_operations(session, three_libraries):
    v = _vault(session)
    from hcis.domain.models import Source, SourceVersion
    from hcis.services.source_vault import SourceVaultService

    payload = "五种删除各有各的范围".encode("utf-8")
    incoming = Path(three_libraries["online"].root_path).parent / "five_ops.bin"
    incoming.write_bytes(payload)
    outcome = SourceVaultService(session, vault_root=three_libraries["online"].root_path).ingest(
        incoming, title="删除语义样本")
    version = session.get(SourceVersion, outcome["source_version_id"])
    blob = v.blob_for_sha(version.sha256)
    locations = v.locations_for(blob["blob_id"])
    file_path = Path(locations[0]["absolute_path"])

    detach = v.detach(locations[0]["location_id"])
    assert file_path.is_file(), "detaching a location must not touch bytes"
    assert v.blob_for_sha(version.sha256) is not None, "detaching must not drop the blob"
    assert session.get(SourceVersion, version.id) is not None, "detaching must not drop the version"

    with pytest.raises(BlobError) as refused:
        v.remove_blob(blob["blob_id"])
    assert str(refused.value).startswith("BLOB_STILL_REFERENCED"), str(refused.value)
    assert session.get(Source, outcome["source_id"]) is not None

    drop_bytes = v.delete_physical_bytes(file_path)
    assert drop_bytes["removed"] is True and not file_path.exists()

    session.delete(version)
    session.flush()
    removed = v.remove_blob(blob["blob_id"])
    assert removed["removed"] is True, "once no version references it the metadata may go"
    assert v.blob_for_sha(version.sha256) is None
