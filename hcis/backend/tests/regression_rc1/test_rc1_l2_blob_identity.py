"""PHASE L2 regression, part 1: three separate concepts, one of them immutable.

Owner L2.1/L2.2/L2.3/L2.4/L2.11/L2.12 fix what these tests check:

  Logical Source   -> bibliographic identity, never a path            (sources)
  Content Blob     -> immutable bytes, identified by SHA256           (content_blobs)
  Physical Location -> where one blob is available, per library      (content_blob_locations)

Same SHA256 in two libraries must be ONE blob with TWO locations, and recognition
must not delete either physical copy.  Same filename with different bytes must be
two blobs.  The locked ``source_versions`` columns are not touched: ``immutable_path``
stays filled, but as a *derived projection* of the primary location, and the two
representations are checked against each other rather than trusted.

Red state of L2 is a named absence (``vault_registry`` not implemented), never an
import crash and never a passing test.
"""
from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

# rc1_harness is not a conftest; its fixtures must be imported to be visible here.
from rc1_harness import fresh_session  # noqa: F401

try:
    from hcis.storage.vault_registry import BlobError, VaultRegistry
    HAVE_REGISTRY = True
except ImportError as exc:                                    # the red state of L2
    HAVE_REGISTRY = False
    _IMPORT_ERROR = exc


def _vault(session):
    assert HAVE_REGISTRY, (
        f"hcis/storage/vault_registry.py missing (L2 not implemented): {_IMPORT_ERROR}")
    return VaultRegistry(session)


def _sha(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


@pytest.fixture
def libraries(session, tmp_path):
    """Two writable SOURCE libraries and one read-only SOURCE library, all real dirs."""
    from hcis.storage.libraries import LibraryRegistry

    reg = LibraryRegistry(session)
    a = reg.register(root=tmp_path / "lib_a", name="甲库", library_type="SOURCE")
    b = reg.register(root=tmp_path / "lib_b", name="乙库", library_type="SOURCE")
    ro = reg.register(root=tmp_path / "lib_ro", name="只读古籍库", library_type="SOURCE",
                      read_only=True)
    derived = reg.register(root=tmp_path / "lib_derived", name="派生库", library_type="DERIVED")
    for lib in (a, b, ro, derived):
        (Path(lib.root_path)).mkdir(parents=True, exist_ok=True)
    return {"A": a, "B": b, "RO": ro, "DERIVED": derived, "reg": reg}


@pytest.fixture
def home_mirror(monkeypatch, tmp_path):
    mirror = tmp_path / "home_mirror"
    (mirror / ".hcis").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(mirror))
    monkeypatch.setenv("USERPROFILE", str(mirror))
    return mirror


def _written_under(mirror: Path) -> list[str]:
    return sorted(str(p.relative_to(mirror)).replace("\\", "/")
                  for p in mirror.rglob("*") if p.is_file())


# --------------------------------------------------------------------- the tables
def test_blob_and_location_tables_exist_and_are_migration_covered(session):
    """Two new tables, and every one of them named by a real migration.

    Production builds tables with create_all, so a table missing from the migration
    chain looks fine here and only breaks an actually-migrated database later.
    """
    import re

    from hcis.domain import models_ext

    vault_tables = getattr(models_ext, "VAULT_TABLES", None)
    assert vault_tables, "models_ext.VAULT_TABLES missing (L2 not implemented)"
    names = {t.__tablename__ for t in vault_tables}
    assert {"content_blobs", "content_blob_locations"} <= names
    versions = Path(__file__).resolve().parents[2] / "hcis" / "migrations" / "versions"
    listed = set()
    for path in sorted(versions.glob("*.py")):
        listed |= set(re.findall(r"\"([a-z_]+)\"", path.read_text(encoding="utf-8")))
    missing = sorted(t for t in names if t not in listed)
    assert not missing, f"vault tables named by no migration: {missing}"


def test_same_sha256_in_two_libraries_is_one_blob_with_two_locations(session, libraries):
    v = _vault(session)
    payload = "明季北卷内容".encode("utf-8")
    digest = _sha(payload)
    first = v.register_blob(sha256=digest, byte_size=len(payload), media_type="application/pdf")
    second = v.register_blob(sha256=digest, byte_size=len(payload), media_type="application/pdf")
    assert first["blob_id"] == second["blob_id"], "identical bytes must not mint a second blob"
    assert second["created"] is False

    loc_a = v.add_location(blob_id=first["blob_id"], library_id=libraries["A"].library_id,
                           relative_path="sources/foo.pdf")
    loc_b = v.add_location(blob_id=first["blob_id"], library_id=libraries["B"].library_id,
                           relative_path="archive/foo-copy.pdf")
    assert loc_a["location_id"] != loc_b["location_id"]
    assert {l["library_id"] for l in v.locations_for(first["blob_id"])} == {
        libraries["A"].library_id, libraries["B"].library_id}
    assert len(v.locations_for(first["blob_id"])) == 2, "cross-library copy must not multiply blobs"


def test_dedup_recognition_never_deletes_either_physical_copy(session, libraries):
    """L2.3: dedup is a logical act.  Registering the second copy must leave both
    files on disk, and must report that nothing was removed."""
    v = _vault(session)
    payload = "同一份扫描件的两次落地".encode("utf-8")
    digest = _sha(payload)
    for lib, rel in ((libraries["A"], "sources/foo.pdf"), (libraries["B"], "archive/foo-copy.pdf")):
        target = Path(lib.root_path) / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    blob = v.register_blob(sha256=digest, byte_size=len(payload))
    v.add_location(blob_id=blob["blob_id"], library_id=libraries["A"].library_id,
                   relative_path="sources/foo.pdf")
    result = v.add_location(blob_id=blob["blob_id"], library_id=libraries["B"].library_id,
                            relative_path="archive/foo-copy.pdf")
    assert result["physical_copies_removed"] == 0
    assert (Path(libraries["A"].root_path) / "sources/foo.pdf").is_file()
    assert (Path(libraries["B"].root_path) / "archive/foo-copy.pdf").is_file()
    assert result["dedup_action"] == "LOGICAL_RECOGNITION_ONLY"


def test_same_filename_different_bytes_are_different_blobs(session, libraries):
    v = _vault(session)
    one = v.register_blob(sha256=_sha("甲本 版A".encode()), byte_size=len('甲本 版A'.encode()))
    two = v.register_blob(sha256=_sha("甲本 版B".encode()), byte_size=len('甲本 版B'.encode()))
    assert one["blob_id"] != two["blob_id"]
    b1 = v.add_location(blob_id=one["blob_id"], library_id=libraries["A"].library_id,
                        relative_path="sources/foo.pdf")
    b2 = v.add_location(blob_id=two["blob_id"], library_id=libraries["B"].library_id,
                        relative_path="sources/foo.pdf")
    assert b1["location_id"] != b2["location_id"], \
        "same relative path with different bytes is a different blob, not a collision"


def test_absolute_path_is_never_stored_and_is_always_derived(session, libraries):
    from hcis.domain import models_ext

    location_model = getattr(models_ext, "ContentBlobLocation", None)
    assert location_model is not None, \
        "models_ext.ContentBlobLocation missing (L2 not implemented)"

    v = _vault(session)
    blob = v.register_blob(sha256=_sha(b"derived projection"), byte_size=len(b'derived projection'))
    rel = "sources/foo.pdf"
    loc = v.add_location(blob_id=blob["blob_id"], library_id=libraries["A"].library_id,
                        relative_path=rel)
    row = session.get(location_model, loc["location_id"])
    assert not Path(row.relative_path).is_absolute(), "location must store a relative path"
    assert row.relative_path == rel
    assert loc["absolute_path"] == str((Path(libraries["A"].root_path) / rel))
    assert loc["library_id"] == libraries["A"].library_id


@pytest.mark.parametrize("bad,code", [
    ("D:/abs/foo.pdf", "LOCATION_ABSOLUTE_PATH"),
    ("../escape.pdf", "LOCATION_UNSAFE_PATH"),
    ("sources/../../escape.pdf", "LOCATION_UNSAFE_PATH"),
    ("", "LOCATION_EMPTY_PATH"),
    ("sources\\sub\\ok.pdf", None),
])
def test_relative_paths_are_validated_not_silently_normalised(session, libraries, bad, code):
    v = _vault(session)
    blob = v.register_blob(sha256=_sha(f"payload-{bad}".encode()), byte_size=len(f'payload-{bad}'.encode()))
    if code is None:
        loc = v.add_location(blob_id=blob["blob_id"], library_id=libraries["A"].library_id,
                            relative_path=bad)
        assert "\\" not in loc["relative_path"], "stored separators must be canonical"
        return
    with pytest.raises(BlobError) as exc:
        v.add_location(blob_id=blob["blob_id"], library_id=libraries["A"].library_id,
                       relative_path=bad)
    assert str(exc.value).startswith(code), f"expected {code}, got {exc.value}"


def test_primary_projection_agrees_with_the_locked_immutable_path_column(session, libraries):
    """The locked table still carries immutable_path; new code must not *use* it,
    but the two representations of the same fact have to be checked against each
    other -- an unchecked duplicate is how a projection silently goes stale."""
    from hcis.domain.models import SourceVersion
    from hcis.services.source_vault import SourceVaultService

    payload = b"ingest through the product path"
    incoming = Path(libraries["A"].root_path).parent / "incoming_projection.txt"
    incoming.write_bytes(payload)

    svc = SourceVaultService(session, vault_root=Path(libraries["A"].root_path))
    outcome = svc.ingest(incoming, title="投影一致性样本")
    version = session.get(SourceVersion, outcome["source_version_id"])
    assert version is not None

    report = _vault(session).projection_agreement()
    assert report["versions_checked"] >= 1
    assert report["mismatches"] == [], (
        f"immutable_path must equal the primary location's derived path: {report['mismatches']}")
    assert version.sha256 == _sha(payload)


def test_blob_metadata_deletion_is_refused_while_a_version_references_it(session, libraries):
    v = _vault(session)
    from hcis.services.source_vault import SourceVaultService

    incoming = Path(libraries["A"].root_path).parent / "incoming_refused.txt"
    incoming.write_bytes(b"referenced bytes")
    outcome = SourceVaultService(session, vault_root=Path(libraries["A"].root_path)).ingest(
        incoming, title="仍被引用的原件")
    blob = v.blob_for_sha(outcome["sha256"])
    with pytest.raises(BlobError) as exc:
        v.remove_blob(blob["blob_id"])
    assert str(exc.value).startswith("BLOB_STILL_REFERENCED"), str(exc.value)
    assert v.blob_for_sha(outcome["sha256"]) is not None, "refusal must not remove anything"


def test_registering_a_location_for_an_unknown_library_is_refused(session, libraries):
    """A location must point at a library that exists.  Accepting a made-up id would
    give the blob a home that nothing can ever resolve or verify."""
    v = _vault(session)
    payload = "指向不存在库的位置".encode("utf-8")
    blob = v.register_blob(sha256=_sha(payload), byte_size=len(payload))
    with pytest.raises(BlobError) as exc:
        v.add_location(blob_id=blob["blob_id"], library_id="lib-does-not-exist",
                       relative_path="sources/orphan.pdf")
    assert str(exc.value).startswith("LIBRARY_NOT_FOUND"), str(exc.value)
    assert v.locations_for(blob["blob_id"]) == [], \
        "a refusal must not leave a half-believing location behind"


def test_detach_one_of_two_locations_keeps_the_blob_readable(session, libraries):
    v = _vault(session)
    payload = "两份落地之一在线".encode("utf-8")
    digest = _sha(payload)
    for lib, rel in ((libraries["A"], "sources/dup.pdf"), (libraries["B"], "archive/dup.pdf")):
        target = Path(lib.root_path) / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload)
    blob = v.register_blob(sha256=digest, byte_size=len(payload))
    la = v.add_location(blob_id=blob["blob_id"], library_id=libraries["A"].library_id,
                        relative_path="sources/dup.pdf")
    v.add_location(blob_id=blob["blob_id"], library_id=libraries["B"].library_id,
                   relative_path="archive/dup.pdf")

    after = v.detach(la["location_id"])
    assert after["blob_still_present"] is True
    assert len(v.locations_for(blob["blob_id"])) == 1
    resolved = v.resolve_readable(sha256=digest)
    assert resolved["status"] == "ONLINE"
    assert resolved["library_id"] == libraries["B"].library_id
    assert (Path(libraries["A"].root_path) / "sources/dup.pdf").is_file(), \
        "detach is a metadata act; it must not unlink the bytes"


def test_legacy_rows_that_match_no_library_are_recorded_unresolved_not_guessed(session, libraries):
    """L2.11: an existing absolute path that is inside no registered library must be
    reported as LEGACY_LOCATION_UNRESOLVED.  Guessing a library for it would invent
    provenance the data does not support."""
    from hcis.services.source_vault import SourceVaultService

    far = Path(libraries["A"].root_path).parent / "somewhere_else"
    far.mkdir(parents=True, exist_ok=True)
    incoming = far / "legacy.pdf"
    incoming.write_bytes(b"legacy bytes")
    # ingest into a vault root that is NOT a registered library
    SourceVaultService(session, vault_root=far).ingest(incoming, title="历史遗留原件")

    v = _vault(session)
    report = v.import_legacy()
    assert report["unresolved"] >= 1
    assert any(r["reason"].startswith("LEGACY_LOCATION_UNRESOLVED") for r in report["rows"]), \
        report["rows"]
    assert report["guessed"] == 0, "import_legacy must never invent a library for a path"


def test_registration_persists_across_a_process_style_restart(session, libraries, fresh_session):
    v = _vault(session)
    payload = "重启之后还要在".encode("utf-8")
    digest = _sha(payload)
    blob = v.register_blob(sha256=digest, byte_size=len(payload))
    v.add_location(blob_id=blob["blob_id"], library_id=libraries["A"].library_id,
                   relative_path="sources/restart.pdf")
    session.commit()
    other = fresh_session()
    try:
        reopened = VaultRegistry(other)
        again = reopened.blob_for_sha(digest)
        assert again and again["blob_id"] == blob["blob_id"]
        assert len(reopened.locations_for(blob["blob_id"])) == 1
    finally:
        other.close()


def test_no_bytes_land_in_the_users_home_or_temp(session, libraries, home_mirror):
    v = _vault(session)
    blob = v.register_blob(sha256=_sha(b"nothing must escape"), byte_size=len(b'nothing must escape'))
    v.add_location(blob_id=blob["blob_id"], library_id=libraries["A"].library_id,
                   relative_path="sources/escape_check.pdf")
    session.commit()
    assert _written_under(home_mirror) == [], f"home mirror received: {_written_under(home_mirror)}"
