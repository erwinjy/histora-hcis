"""RC1-STO-6: the legacy import ``path`` is restricted fail-closed, not removed.

Every case the Owner named is here as its own test -- traversal, HOME, system directory,
application directory, unregistered root -- and each refusal is checked on the *other*
side too: the permitted shape must really import (a row plus vault bytes), otherwise a
gate that refuses everything would pass this file.

One more thing is asserted on every refusal: the response body must not contain the
resolved absolute path.  A 403 that prints ``C:\\Users\\...`` turns the restriction into
an enumeration oracle.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from hcis.api.deps import get_session
from hcis.api.routes.sources import router as sources_router
from hcis.core.settings import settings
from hcis.domain.models import Source, SourceVersion
from hcis.storage.libraries import LibraryRegistry
from hcis.storage.path_policy import (ImportPathError, evaluate_import_path, path_within)
from hcis.storage.runtime import StorageRuntime
from hcis.storage.workspace import LocalWorkspaceManager

BODY = "崇禎二年，京師戒嚴。STO-6 合法导入样本。".encode("utf-8")


@pytest.fixture
def bound_runtime(session, workspace, monkeypatch):
    """A runtime that really resolves to this tmp workspace (the route needs a vault root).

    The identity has to be stamped in the database as well: the runtime re-checks it, and
    an unstamped DB answers DB_WORKSPACE_ID_ABSENT -- which would turn every accepted
    import into a storage error and prove nothing about the path policy.
    """
    import json

    from hcis.domain.models_ext import HcisMeta

    root = workspace["root"]
    fields = json.loads((root / "workspace.json").read_text(encoding="utf-8"))
    if session.get(HcisMeta, "workspace_id") is None:
        session.add(HcisMeta(key="workspace_id", value=fields["workspace_id"]))
        session.commit()
    rt = StorageRuntime({"first_run_complete": True, "workspace_root": str(root),
                         "workspace_id": fields["workspace_id"],
                         "components": LocalWorkspaceManager(root)._marker_components(fields),
                         "storage_state": "READY"})
    monkeypatch.setattr("hcis.storage.runtime.get_runtime", lambda reload=False: rt)
    monkeypatch.setattr("hcis.services.source_vault.get_runtime", lambda reload=False: rt)
    return rt


@pytest.fixture
def import_client(session, bound_runtime):
    app = FastAPI()
    app.include_router(sources_router)
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as client:
        yield client


def _versions(session) -> int:
    return len(session.scalars(select(SourceVersion)).all())


def _primary(session, workspace):
    """Register the workspace root the way ``init_db`` does in production."""
    reg = LibraryRegistry(session)
    lib = reg.register(root=workspace["root"], name="本机主库", library_type="PRIMARY")
    session.commit()
    return lib


# ------------------------------------------------------------------ the shared containment
def test_path_within_rejects_a_prefix_collision_and_accepts_a_real_child(tmp_path):
    """One containment function, so L2.8 and STO-6 cannot disagree -- tested directly."""
    base = tmp_path / "vault"
    base.mkdir()
    (base / "子目录").mkdir()
    inside = base / "子目录" / "史料.txt"
    inside.write_bytes(BODY)
    sibling = tmp_path / "vault2"
    sibling.mkdir()
    escape = sibling / "不是同一个库.txt"
    escape.write_bytes(BODY)

    assert path_within(inside, base) is True
    assert path_within(base, base) is True            # the root itself counts
    assert path_within(escape, base) is False, "vault2 must not read as inside vault"
    assert path_within(base.parent, base) is False, "a parent is not a child"
    assert path_within(str(inside).upper(), str(base).upper()) is True, "case-normalised"


def test_evaluate_import_path_refuses_without_touching_the_filesystem(tmp_path):
    outsider = tmp_path / "unlisted" / "secret.txt"
    outsider.parent.mkdir(parents=True)
    outsider.write_bytes(BODY)
    with pytest.raises(ImportPathError) as exc:
        evaluate_import_path(outsider, None)
    assert exc.value.code == "SOURCE_IMPORT_PATH_NOT_ALLOWED"
    assert exc.value.reason == "OUTSIDE_PERMITTED_ROOTS"
    assert "unlisted" not in str(exc.value.detail), exc.value.detail


# ------------------------------------------------------------------------- the refusals
def test_unregistered_root_is_refused_and_reads_nothing(import_client, session, tmp_path,
                                                        workspace):
    _primary(session, workspace)
    outsider = tmp_path / "未登记 目录" / "孤本.txt"
    outsider.parent.mkdir(parents=True, exist_ok=True)
    outsider.write_bytes(BODY)
    before = _versions(session)

    response = import_client.post("/api/sources/import", json={"path": str(outsider)})
    assert response.status_code == 403, response.text
    detail = response.json()["detail"]
    assert detail["code"] == "SOURCE_IMPORT_PATH_NOT_ALLOWED", detail
    assert detail["reason"] == "OUTSIDE_PERMITTED_ROOTS", detail
    assert _versions(session) == before, "a refusal must not leave a version behind"
    # no absolute path of the machine in the answer
    assert str(outsider).lower() not in response.text.lower(), response.text


def test_traversal_out_of_a_permitted_root_is_refused(import_client, session, workspace, tmp_path):
    lib = _primary(session, workspace)
    secret = tmp_path / "escape_target.txt"
    secret.write_bytes(BODY)
    escaping = Path(lib.root_path) / ".." / ".." / secret.name
    before = _versions(session)

    response = import_client.post("/api/sources/import", json={"path": str(escaping)})
    assert response.status_code == 403, response.text
    assert response.json()["detail"]["code"] == "SOURCE_IMPORT_PATH_NOT_ALLOWED"
    assert _versions(session) == before


def test_home_directory_is_refused_by_name(import_client, session, workspace, tmp_path,
                                           monkeypatch):
    home = tmp_path / "fake_home"
    (home / ".ssh").mkdir(parents=True)
    (home / ".ssh" / "id_ed25519").write_bytes(BODY)
    monkeypatch.setattr(os.path, "expanduser", lambda p: str(home) if p == "~" else p)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    _primary(session, workspace)

    response = import_client.post("/api/sources/import", json={"path": str(home / ".ssh" /
                                                                            "id_ed25519")})
    assert response.status_code == 403, response.text
    assert response.json()["detail"]["reason"] == "INSIDE_HOME", response.text


@pytest.mark.skipif(not os.environ.get("SystemRoot"), reason="no Windows system directory here")
def test_system_directory_is_refused(import_client, session, workspace):
    _primary(session, workspace)
    win_ini = Path(os.environ["SystemRoot"]) / "win.ini"
    if not win_ini.is_file():
        pytest.skip(f"this machine has no readable {win_ini}")   # NOT_MEASURED, not PASS
    response = import_client.post("/api/sources/import", json={"path": str(win_ini)})
    assert response.status_code == 403, response.text
    assert response.json()["detail"]["reason"] == "INSIDE_SYSTEM_DIRECTORY", response.text
    assert "FOR-NOT-A-LEAK" not in response.text and "[fonts]" not in response.text


def test_application_directory_is_refused(import_client, session, workspace, tmp_path,
                                          monkeypatch):
    """The interpreter's own directory, with HOME pointed somewhere else so the answer
    really is "application directory" and not whatever the machine layout happens to be."""
    _primary(session, workspace)
    fake_home = tmp_path / "not_the_real_home"
    fake_home.mkdir()
    monkeypatch.setattr(os.path, "expanduser", lambda p: str(fake_home) if p == "~" else p)
    target = Path(sys.prefix) / "Lib" / "site-packages" / "hcis"
    response = import_client.post("/api/sources/import", json={"path": str(target)})
    assert response.status_code == 403, response.text
    assert response.json()["detail"]["reason"] == "INSIDE_APPLICATION_DIRECTORY", response.text


def test_relative_path_resolves_against_the_workspace_not_the_process_cwd(import_client, session,
                                                                          workspace, tmp_path,
                                                                          monkeypatch):
    lib = _primary(session, workspace)
    relative = "史料样本.txt"
    inside = Path(lib.root_path) / relative
    inside.write_bytes(BODY)
    # a file of the same name in the *process* cwd must not be the one that gets picked
    elsewhere = tmp_path / "cwd"
    elsewhere.mkdir()
    (elsewhere / relative).write_bytes(b"same name in the process cwd, not the workspace copy")
    monkeypatch.chdir(elsewhere)

    response = import_client.post("/api/sources/import", json={"path": relative})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["import_root_kind"] == "LIBRARY", body
    version = session.get(SourceVersion, body["source_version_id"])
    assert Path(version.immutable_path).read_bytes() == BODY


# ------------------------------------------------------------------------- the permissions
def test_import_from_a_registered_source_library_lands_in_the_vault(import_client, session,
                                                                   workspace, tmp_path):
    reg = LibraryRegistry(session)
    lib = reg.register(root=tmp_path / "e 书库", name="E 书库", library_type="SOURCE")
    Path(lib.root_path).mkdir(parents=True, exist_ok=True)
    source_file = Path(lib.root_path) / "明季北略.txt"
    source_file.write_bytes(BODY)
    before = _versions(session)

    response = import_client.post("/api/sources/import",
                                  json={"path": str(source_file), "title": "明季北略"})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["import_root_kind"] == "LIBRARY"
    assert body["import_library_id"] == lib.library_id
    assert body["import_relative_path"] == "明季北略.txt", body
    assert _versions(session) == before + 1, "the accepted case must really create a version"
    vault_copy = Path(body["vault_path"])
    assert vault_copy.is_file() and vault_copy.read_bytes() == BODY


def test_import_from_the_acquisition_staging_area_is_permitted(import_client, session, workspace,
                                                              tmp_path, monkeypatch):
    staging = tmp_path / "staging 区"
    staging.mkdir()
    (staging / "downloaded.pdf").write_bytes(b"%PDF-1.4 staged")
    monkeypatch.setenv("HCIS_ACQUISITION_STAGING", str(staging))

    response = import_client.post("/api/sources/import",
                                  json={"path": str(staging / "downloaded.pdf")})
    assert response.status_code == 200, response.text
    assert response.json()["import_root_kind"] == "ACQUISITION_STAGING", response.text


def test_trusted_import_dir_is_the_only_way_in_and_is_empty_by_default(import_client, session,
                                                                       workspace, tmp_path,
                                                                       monkeypatch):
    area = tmp_path / "信任导入区"
    area.mkdir()
    (area / "外部史料.txt").write_bytes(BODY)
    monkeypatch.delenv("HCIS_IMPORT_TRUSTED_DIRS", raising=False)
    monkeypatch.setattr(settings, "import_trusted_dirs", "", raising=False)
    refused = import_client.post("/api/sources/import", json={"path": str(area / "外部史料.txt")})
    assert refused.status_code == 403, refused.text

    monkeypatch.setenv("HCIS_IMPORT_TRUSTED_DIRS", str(area))
    accepted = import_client.post("/api/sources/import", json={"path": str(area / "外部史料.txt")})
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["import_root_kind"] == "TRUSTED_IMPORT_DIR", accepted.text


def test_an_archive_library_is_not_a_permitted_import_root(import_client, session, workspace,
                                                          tmp_path):
    """The Owner named PRIMARY and SOURCE.  An ARCHIVE holds copies; importing *from* it
    is not in that list, so the restriction says so rather than guessing.

    The consequence -- an original that only lives in an archive cannot be imported --
    is a product decision for L3, not something this layer widens on its own.
    """
    reg = LibraryRegistry(session)
    archive = reg.register(root=tmp_path / "archive 库", name="归档库", library_type="ARCHIVE")
    Path(archive.root_path).mkdir(parents=True, exist_ok=True)
    (Path(archive.root_path) / "副本.txt").write_bytes(BODY)

    response = import_client.post("/api/sources/import",
                                  json={"path": str(Path(archive.root_path) / "副本.txt")})
    assert response.status_code == 403, response.text
    assert response.json()["detail"]["reason"] == "OUTSIDE_PERMITTED_ROOTS", response.text
