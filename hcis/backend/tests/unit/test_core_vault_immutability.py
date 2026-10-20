"""Unit: the Source Vault's immutability contract (Gate G2, docs/02).

``derived_never_deletes_source`` is checked in both directions: a correctly built
workspace must report PASS, and a deliberately misplaced vault row must report
FAIL rather than being waved through.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.core.ids import det_id  # noqa: E402
from hcis.domain.models import (Claim, Segment, Source, SourceLocation, SourceVersion, TextLayer)  # noqa: E402
from hcis.services.source_vault import SourceVaultService, VaultImmutableError  # noqa: E402
from hcis.services.structure import StructureService  # noqa: E402

runtime_env = extra.runtime_env
db = extra.db


def test_derived_never_deletes_source_reports_pass_on_a_correct_workspace(runtime_env, db):
    imported = extra.ingest_text(db, runtime_env["root"], "崇禎二年十一月，京師戒嚴。", "真史料.txt",
                                title="明季北略")
    report = SourceVaultService(db).derived_never_deletes_source()
    assert report["status"] == "PASS", report
    assert report["versions_outside_vault"] == []
    assert report["derived_overlaps_vault"] is False
    assert report["version_count"] >= 1


def test_derived_never_deletes_source_reports_fail_for_a_row_outside_the_vault(runtime_env, db):
    """The deny path: a version recorded with a path outside the vault root must
    be caught by the same check, not merely assumed safe."""
    extra.ingest_text(db, runtime_env["root"], "崇禎十七年三月，國亡。", "另一史料.txt", title="崇禎長編")
    stray = SourceVersion(id=det_id("test", "stray-version"),
                          source_id=db.scalars(select(Source)).first().id,
                          sha256="f" * 64, filename="stray.txt",
                          immutable_path=str(runtime_env["root"] / "leaked" / "stray.txt"),
                          privacy_class="LOCAL_PREFERRED", metadata_json={})
    db.add(stray)
    db.commit()
    report = SourceVaultService(db).derived_never_deletes_source()
    assert report["status"] == "FAIL", report
    assert stray.id in report["versions_outside_vault"], report


def test_delete_derived_keeps_source_rows_and_vault_bytes(runtime_env, db):
    text = "崇禎二年十一月己巳，虜兵入牆子嶺，京師戒嚴。\n聞賊衆十萬，號稱百萬，圍開封城。\n"
    imported = extra.ingest_text(db, runtime_env["root"], text, "敘述史料.txt", title="明季北略")
    version_id = imported["source_version_id"]
    extra.run_pipeline(db, version_id, stages=["PARSE", "SEGMENT"])

    vault_path = Path(imported["vault_path"])
    assert vault_path.exists()
    bytes_before = vault_path.read_bytes()
    assert db.query(Segment).count() >= 2, "the structure layer exists to be deleted"

    outcome = StructureService(db).delete_derived_for_version(version_id)

    assert outcome["deleted"]["segments"] >= 2, outcome
    assert outcome["deleted"]["text_layers"] >= 1, outcome
    # truth layer survives
    version = db.get(SourceVersion, version_id)
    assert version is not None and db.get(Source, version.source_id) is not None
    # L2.1: the answer comes from the registry, so every physical copy of these bytes
    # is reported -- the vault copy plus the original the ingest recognised as identical.
    copies = [Path(p) for p in outcome["vault_paths"]]
    assert vault_path in copies, ("the vault copy must be reported", outcome)
    assert all(p.is_file() for p in copies), outcome
    assert outcome["physical_copies"] == len(copies), outcome
    assert outcome["vault_bytes_present"] is True, outcome
    assert vault_path.read_bytes() == bytes_before, "vault bytes must not be touched"
    assert SourceVaultService(db).assert_untouched(version_id)["outcome"] == "MATCH"
    # ...and the derived layer can be rebuilt from the vault alone
    rebuilt = StructureService(db).ingest_plain_text(version_id, bytes_before.decode("utf-8"))
    assert rebuilt["segments"] >= 2, rebuilt
    assert SourceVaultService(db).derived_never_deletes_source()["status"] == "PASS"


def test_vault_refuses_to_record_bytes_that_do_not_survive_the_copy(runtime_env, db, monkeypatch):
    """Corruption in the copy step must abort the ingest, not record a phantom source."""
    source_file = runtime_env["root"] / "將要損壞.txt"
    source_file.write_text("崇禎二年十一月，京師戒嚴。", encoding="utf-8")
    vault = SourceVaultService(db)
    real_sha = SourceVaultService.sha256

    def lying_sha(path):
        digest = real_sha(path)
        return digest if Path(path) == source_file else "0" * 64

    monkeypatch.setattr(SourceVaultService, "sha256", staticmethod(lying_sha))
    with pytest.raises(RuntimeError, match="checksum mismatch"):
        vault.ingest(source_file)
    assert db.query(SourceVersion).count() == 0, "a failed ingest must leave no source row"


def test_identical_bytes_reuse_the_blob_but_do_not_merge_logical_sources(runtime_env, db):
    """PHASE L2.1 / RC1-STO-4 (owner-approved contract change).

    What used to be asserted here -- a second import of matching bytes returns the
    *first* Source and mints nothing -- is the behaviour the decision removed: byte
    equality is not bibliographic identity, so《明季北略》and a different work with the
    same digest must not collapse into one record.

    What must still hold, and is asserted harder than before: the vault keeps exactly
    one physical copy per digest, the byte identity is the blob (unique), and the two
    logical Sources each keep their own title.
    """
    from hcis.domain.models_ext import ContentBlob, ContentBlobLocation

    first = extra.ingest_text(db, runtime_env["root"], "聞京師戒嚴。", "dup.txt", title="甲")
    second = extra.ingest_text(db, runtime_env["root"], "聞京師戒嚴。", "renamed-totally.txt",
                              title="乙")
    assert second["deduplicated"] is True, "the bytes were already known"
    assert second["source_id"] != first["source_id"], \
        "identical bytes must not merge two documentary Sources"
    assert second["source_version_id"] != first["source_version_id"]
    assert db.query(SourceVersion).count() == 2
    assert db.query(Source).count() == 2, "each work keeps its own logical Source"
    titles = {s.canonical_title for s in db.query(Source)}
    assert titles == {"甲", "乙"}, f"titles must survive the split: {titles}"
    blobs = db.query(ContentBlob).all()
    assert len(blobs) == 1, "byte identity is unique: one blob for one digest"
    assert blobs[0].sha256 == first["sha256"]
    vault_files = sorted(p.name for p in Path(first["vault_path"]).parent.iterdir())
    assert vault_files == [Path(first["vault_path"]).name], (
        f"one digest must occupy the vault exactly once regardless of filename, "
        f"saw {vault_files}")
    assert second["vault_path"] == first["vault_path"], \
        "the second SourceVersion must point at the same physical copy, not a second one"
    assert db.query(ContentBlobLocation).count() >= 1


def test_content_addressed_reingest_is_deduplicated_not_multiplied(runtime_env, db):
    """Kept as the byte-level half of the old rule: re-ingesting the same file must
    not multiply the vault's physical bytes.  The logical half moved to
    test_identical_bytes_reuse_the_blob_but_do_not_merge_logical_sources."""
    first = extra.ingest_text(db, runtime_env["root"], "聞京師戒嚴。", "dup.txt", title="甲")
    again = extra.ingest_text(db, runtime_env["root"], "聞京師戒嚴。", "dup.txt", title="甲")
    assert again["deduplicated"] is True
    assert Path(first["vault_path"]).is_file()
    assert sorted(p.name for p in Path(first["vault_path"]).parent.iterdir()) == \
        [Path(first["vault_path"]).name]
    assert again["source_id"] != first["source_id"], \
        "even a same-title re-ingest is a new logical record; only the bytes are shared"


def test_source_id_link_creates_another_version_of_the_same_work(runtime_env, db):
    """The way to say "another edition of the same work" is to name the Source, not to
    hope the digest matches."""
    from hcis.services.source_vault import SourceVaultService

    first = extra.ingest_text(db, runtime_env["root"], "崇禎二年卷一。", "ed1.txt", title="甲")
    vault = SourceVaultService(db, vault_root=runtime_env["vault"])
    incoming = Path(runtime_env["root"]) / "incoming_ed2.txt"
    incoming.write_text("崇禎二年卷二。", encoding="utf-8")
    linked = vault.ingest(incoming, title="甲", source_id=first["source_id"])
    assert linked["source_id"] == first["source_id"]
    assert linked["source_version_id"] != first["source_version_id"]
    assert db.query(Source).count() == 1, "an added edition must not mint a second work"
    assert db.query(SourceVersion).count() == 2


def test_different_bytes_are_a_new_version_not_an_overwrite(runtime_env, db):
    a = extra.ingest_text(db, runtime_env["root"], "賊衆十萬。", "v1.txt", title="甲")
    b = extra.ingest_text(db, runtime_env["root"], "賊衆拾萬。", "v2.txt", title="甲")
    assert a["deduplicated"] is False and b["deduplicated"] is False
    assert a["source_version_id"] != b["source_version_id"]
    assert db.query(SourceVersion).count() == 2
    for version_id, expected in ((a["source_version_id"], "十萬"), (b["source_version_id"], "拾萬")):
        row = db.get(SourceVersion, version_id)
        assert expected in Path(row.immutable_path).read_text(encoding="utf-8")
        assert SourceVaultService(db).assert_untouched(version_id)["outcome"] == "MATCH"


def test_fixity_drift_is_reported_not_silently_repaired(runtime_env, db):
    imported = extra.ingest_text(db, runtime_env["root"], "崇禎二年，大旱。", "fiss.txt", title="甲")
    vault = SourceVaultService(db)
    assert vault.assert_untouched(imported["source_version_id"])["outcome"] == "MATCH"
    path = Path(imported["vault_path"])
    path.write_bytes(b"tampered bytes that are not the source")
    check = vault.assert_untouched(imported["source_version_id"])
    assert check["outcome"] == "DRIFT", check
    sweep = vault.fixity_sweep()
    assert sweep["drift"] == 1 and sweep["status"] == "DEGRADED", sweep
