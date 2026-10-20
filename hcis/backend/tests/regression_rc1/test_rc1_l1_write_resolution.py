"""PHASE L1 negative calibration: no writable fallback to home, temp or the vault.

The Owner's rule is that an unresolved destination is a *refusal*, and the
regressions this guards are all of the same shape: a convenience fallback that
silently produces bytes somewhere nobody chose, and then behaves as if that place
were the system of record.  Each test here breaks the fallback on purpose and
requires two things: a named error, and an empty directory where the old code
would have written.

Unconfigured means "as a bare checkout sees it": no config pointer, no workspace
root, no adapter/derived/staging variables, and HOME pointing at a mirror.
"""
from __future__ import annotations

import tempfile
from pathlib import Path

import pytest

from hcis.adapters.derived_dirs import DerivedDirUnresolvedError


@pytest.fixture
def unconfigured(monkeypatch, tmp_path):
    """No pointer, no workspace, no knobs -- and HOME is a watched mirror."""
    empty_cfg = tmp_path / "no_cfg"
    empty_cfg.mkdir()
    monkeypatch.setenv("HCIS_APP_CONFIG_DIR", str(empty_cfg))
    monkeypatch.delenv("HCIS_WORKSPACE_ROOT", raising=False)
    for var in ("HCIS_ADAPTER_DERIVED_DIR", "HCIS_ACQUISITION_STAGING",
                "HCIS_PADDLE_DERIVED_DIR", "HCIS_MAPREADER_WORK",
                "HCIS_DEEZYMATCH_WORK"):
        monkeypatch.delenv(var, raising=False)
    home = tmp_path / "home_mirror"
    (home / ".hcis").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    # the *runtime* singleton may already have resolved this process's workspace;
    # a resolution that happened before the config was hidden would mask the very
    # failure these tests are about, so force a re-read.
    try:
        from hcis.storage.runtime import reset_runtime
        reset_runtime()
    except Exception:
        pass
    yield {"home": home, "tmp": tmp_path}
    try:
        from hcis.storage.runtime import reset_runtime
        reset_runtime()
    except Exception:
        pass


def _files_under(base: Path) -> list[str]:
    return sorted(p.name for p in base.rglob("*") if p.is_file()) if base.is_dir() else []


def test_staging_refuses_instead_of_landing_on_the_system_drive(unconfigured, tmp_path):
    from hcis.acquisition.service import default_staging_root

    temp_hcis = Path(tempfile.gettempdir()) / "hcis"
    before = _files_under(temp_hcis)
    with pytest.raises(DerivedDirUnresolvedError) as exc:
        default_staging_root()
    assert "ACQUISITION_STAGING_UNRESOLVED" in str(exc.value), str(exc.value)
    assert _files_under(temp_hcis) == before, "refusal must not create staging dirs"
    assert _files_under(unconfigured["home"] / ".hcis") == []


def test_service_construction_still_works_but_a_write_refuses(unconfigured, session):
    """Health/search must not need a staging area; only writing does.

    Without this split, making the resolver strict would push the refusal into
    every constructor and take down the capability table for an unrelated reason.
    """
    from hcis.acquisition.service import AcquisitionService

    service = AcquisitionService(session)
    with pytest.raises(DerivedDirUnresolvedError):
        _ = service.staging_root


def test_vault_refuses_instead_of_creating_an_orphan_vault(unconfigured, session):
    from hcis.acquisition.service import AcquisitionService

    service = AcquisitionService(session)
    with pytest.raises(DerivedDirUnresolvedError) as exc:
        service._vault_root()
    assert "SOURCE_VAULT_UNRESOLVED" in str(exc.value), str(exc.value)
    assert not (Path(tempfile.gettempdir()) / "hcis" / "source_vault").exists()


def test_paddleocr_no_longer_writes_beside_the_immutable_source(unconfigured, tmp_path):
    from hcis.adapters.paddleocr import PaddleOCRAdapter

    vault_like = tmp_path / "vault" / "ab" / "abcd1234"
    vault_like.mkdir(parents=True)
    source = vault_like / "史料.txt"
    source.write_text("x", encoding="utf-8")

    with pytest.raises(DerivedDirUnresolvedError):
        PaddleOCRAdapter._derived_root(source)
    assert not (source.parent / "_hcis_derived").exists(), (
        "derived output must never appear inside the immutable vault tree")
    assert _files_under(unconfigured["home"] / ".hcis") == []


def test_graph_fallback_reports_a_lost_write(monkeypatch, tmp_path, session):
    """A silent ``storage_path=None`` reads as 'no artefact needed', not as 'lost'.

    Two shapes of loss are checked: storage that cannot be resolved at all, and a
    resolved storage whose write fails (disk full).  Both must surface a name,
    because the row is still written either way.
    """
    from hcis.derived import graph_fallback

    def boom(self, *args, **kwargs):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(Path, "write_text", boom)
    out = graph_fallback.RelationalGraphProjection(session).rebuild()
    assert out["storage_path"] is None, out
    assert out["storage_write_error"], out
    assert out["persistence"].startswith("FAILED"), out

    # now with storage resolving cleanly, so the only failure left is the write
    fake_paths = type("P", (), {"root": str(tmp_path), "derived": str(tmp_path / "derived")})()
    fake_resolved = type("R", (), {"ready": True, "paths": fake_paths})()
    fake_runtime = type("RT", (), {"require": lambda self: fake_resolved,
                                   "resolve": lambda self: fake_resolved})()
    monkeypatch.setattr("hcis.storage.runtime.get_runtime", lambda reload=False: fake_runtime)
    second = graph_fallback.RelationalGraphProjection(session).rebuild()
    assert second["storage_path"] is None, second
    assert "No space" in second["storage_write_error"] or "OSError" in second["storage_write_error"], second


def test_library_resolver_does_not_invent_a_target(session):
    """A real registry with no bindings refuses; it does not fall back."""
    from hcis.storage.libraries import LibraryError, LibraryRegistry

    with pytest.raises(LibraryError) as exc:
        LibraryRegistry(session).resolve_for_write("no-such-project", kind="derived",
                                                   adapter="graph")
    assert "LIBRARY_TARGET_UNRESOLVED" in str(exc.value), str(exc.value)
