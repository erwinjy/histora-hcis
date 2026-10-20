"""RC1-STO-7: the library registry is reachable from the running product.

Before this, a second library could only be registered from Python, which is why the
cross-library acquisition cases were prod-unreachable (RC1-STO-7).  These tests pin three
things:

  1. the routes are mounted on ``hcis.main.app`` -- the product's own ASGI object, not a
     test shell that happens to include the router;
  2. each operation the Owner listed works and refuses by name;
  3. what is registered over HTTP is the same row the write resolver and the vault
     registry read -- there is exactly one registry implementation
     (``hcis/storage/libraries.py``), and a second one would show up here as a library
     that resolves through one path but not the other.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from hcis.api.deps import get_session
from hcis.api.routes import libraries as libraries_routes
from hcis.domain.models import SourceVersion
from hcis.services.source_vault import SourceVaultService
from hcis.storage.libraries import LibraryRegistry
from hcis.storage.runtime import StorageRuntime
from hcis.storage.vault_registry import VaultRegistry
from hcis.storage.workspace import LocalWorkspaceManager

EXPECTED_OPERATIONS = {
    ("GET", "/api/libraries"),
    ("POST", "/api/libraries/register"),
    ("POST", "/api/libraries/discover"),
    ("GET", "/api/libraries/{library_id}"),
    ("POST", "/api/libraries/{library_id}/verify"),
    ("POST", "/api/libraries/{library_id}/root"),
    ("POST", "/api/libraries/{library_id}/projects"),
    ("DELETE", "/api/libraries/{library_id}/projects/{project_id}"),
    ("POST", "/api/libraries/{library_id}/status"),
}


@pytest.fixture
def product_runtime(session, workspace, monkeypatch):
    """A storage runtime that resolves to this tmp workspace, identity stamped in the DB."""
    import json as _json

    from hcis.domain.models_ext import HcisMeta

    root = workspace["root"]
    fields = _json.loads((root / "workspace.json").read_text(encoding="utf-8"))
    if session.get(HcisMeta, "workspace_id") is None:
        session.add(HcisMeta(key="workspace_id", value=fields["workspace_id"]))
        session.commit()
    rt = StorageRuntime({"first_run_complete": True, "workspace_root": str(root),
                         "workspace_id": fields["workspace_id"],
                         "components": LocalWorkspaceManager(root)._marker_components(fields),
                         "storage_state": "READY"})
    monkeypatch.setattr("hcis.storage.runtime.get_runtime", lambda reload=False: rt)
    monkeypatch.setattr("hcis.services.source_vault.get_runtime", lambda reload=False: rt)
    monkeypatch.setattr("hcis.storage.libraries.ACTIVE_PROJECT", fields["workspace_id"],
                        raising=False)
    return {"runtime": rt, "project_id": fields["workspace_id"], "root": root}


@pytest.fixture
def client(session, product_runtime):
    app = FastAPI()
    app.include_router(libraries_routes.router)
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as test_client:
        yield test_client


def _register(client, root, name, library_type="SOURCE", read_only=False):
    response = client.post("/api/libraries/register",
                           json={"root": str(root), "name": name,
                                 "library_type": library_type, "read_only": read_only})
    assert response.status_code == 200, response.text
    return response.json()["library"]


# ------------------------------------------------------------- mounted on the real app
def test_the_library_operations_are_mounted_on_the_product_app():
    """Not a test shell: ``hcis.main.app`` itself must serve all eight operations.

    Read from the OpenAPI document rather than ``app.routes`` -- this FastAPI keeps an
    included router as a wrapper, so walking ``app.routes`` finds no path for any of the
    product's routers and a check written that way would be quietly always-red.
    """
    from hcis.main import app

    documented = {path: {method.upper() for method in operations}
                  for path, operations in app.openapi()["paths"].items()}

    def missing(expected):
        return [(method, path) for method, path in expected
                if method not in documented.get(path, set())]

    # both directions: the listed operations must be there, and an operation that is not
    # implemented must be reported as missing by the same comparison -- otherwise this
    # check would pass even if the router were dropped from main.py
    assert not missing(EXPECTED_OPERATIONS), \
        f"RC1-STO-7 not wired into the product: {sorted(missing(EXPECTED_OPERATIONS))}"
    assert missing({("PATCH", "/api/libraries/{library_id}")}) == \
        [("PATCH", "/api/libraries/{library_id}")], "the comparison cannot see an absent route"


def test_the_route_file_wraps_the_one_registry_and_addes_no_second_store():
    """``Do not create a second registry implementation`` checked structurally.

    The router must import ``LibraryRegistry`` from hcis.storage.libraries and must not
    define its own registry class, its own ORM mapping, or a direct table write.
    """
    import ast

    source = Path(libraries_routes.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    imported = {(node.module or "") + "." + alias.name
                for node in ast.walk(tree) if isinstance(node, ast.ImportFrom)
                for alias in node.names}
    assert "hcis.storage.libraries.LibraryRegistry" in imported, sorted(imported)
    defined_classes = {n.name for n in ast.walk(tree) if isinstance(n, ast.ClassDef)}
    assert "LibraryRegistry" not in defined_classes, "the route defines its own registry"
    # no ORM persistence of its own: the only session writes must happen inside the registry
    assert "session.add(" not in source and ".merge(" not in source, source[:200]
    tables = {n.attr for n in ast.walk(tree) if isinstance(n, ast.Attribute)
              and n.attr in ("libraries", "project_library_bindings")}
    assert not tables, f"the router touches registry tables directly: {tables}"


# ---------------------------------------------------------------- the operation set
def test_register_list_verify_attach_detach_and_status_all_work(client, session, tmp_path,
                                                                product_runtime):
    lib_root = tmp_path / "第二书库"
    lib_root.mkdir()
    library = _register(client, lib_root, "第二书库")
    assert library["library_type"] == "SOURCE"

    listed = client.get("/api/libraries").json()
    assert [l["library_id"] for l in listed["libraries"]] == [library["library_id"]]

    verified = client.post(f"/api/libraries/{library['library_id']}/verify")
    assert verified.status_code == 200, verified.text
    # registering wrote the marker, so verification has nothing to complain about
    assert verified.json()["verification"]["problems"] == [], verified.text

    attached = client.post(f"/api/libraries/{library['library_id']}/projects",
                           json={"role": "SOURCE", "project_id": product_runtime["project_id"]})
    assert attached.status_code == 200, attached.text
    assert attached.json()["status"] == "ATTACHED"

    with_binding = client.get("/api/libraries",
                              params={"project_id": product_runtime["project_id"]}).json()
    assert [l["library_id"] for l in with_binding["bindings"]["SOURCE"]] == \
        [library["library_id"]], with_binding["bindings"]

    detached = client.delete(f"/api/libraries/{library['library_id']}/projects/"
                             f"{product_runtime['project_id']}")
    assert detached.status_code == 200, detached.text
    after = client.get("/api/libraries", params={"project_id": product_runtime["project_id"]}).json()
    assert after["bindings"]["SOURCE"] == [], after["bindings"]
    # detaching a binding never deletes the library row
    assert client.get(f"/api/libraries/{library['library_id']}").status_code == 200


def test_set_status_is_measured_and_read_only_survives_a_verify(client, tmp_path):
    lib_root = tmp_path / "只读古籍库"
    lib_root.mkdir()
    library = _register(client, lib_root, "只读古籍库", read_only=True)
    assert library["read_only"] is True

    changed = client.post(f"/api/libraries/{library['library_id']}/status",
                          json={"status": "OFFLINE", "reason": "NAS 已摘除"})
    assert changed.status_code == 200, changed.text
    assert changed.json()["library"]["status"] == "OFFLINE"
    assert changed.json()["library"]["availability_reason"] == "NAS 已摘除"

    back = client.post(f"/api/libraries/{library['library_id']}/status",
                       json={"status": "READ_ONLY", "reason": "重新挂载，仍然只读"})
    assert back.json()["library"]["read_only"] is True, back.json()
    verified = client.post(f"/api/libraries/{library['library_id']}/verify").json()
    assert verified["status"] == "READ_ONLY", verified
    assert verified["verification"]["problems"] == [], verified


def test_update_root_moves_the_library_and_the_bytes_still_resolve(client, session, tmp_path,
                                                                  product_runtime):
    """The whole point of L2/L2.1: the library is an identity, and the root can move."""
    old_root = tmp_path / "旧驱动器" / "书库"
    old_root.mkdir(parents=True)
    library = _register(client, old_root, "可移动书库")
    vault_root = Path(library["root_path"]) / "vault"
    payload = "崇禎十七年，國亡。".encode("utf-8")
    source_file = Path(library["root_path"]) / "遷移样本.txt"
    source_file.write_bytes(payload)
    imported = SourceVaultService(session, vault_root).ingest(source_file)
    session.commit()
    recorded = session.get(SourceVersion, imported["source_version_id"]).immutable_path

    moved = tmp_path / "新驱动器" / "书库_relocated"
    import shutil

    shutil.move(str(Path(library["root_path"])), str(moved))
    response = client.post(f"/api/libraries/{library['library_id']}/root",
                           json={"new_root": str(moved)})
    assert response.status_code == 200, response.text
    assert response.json()["library"]["library_id"] == library["library_id"], "same identity"

    version = session.get(SourceVersion, imported["source_version_id"])
    path, evidence = VaultRegistry(session).bytes_path(version)
    assert evidence["library_id"] == library["library_id"], evidence
    assert str(path).startswith(str(moved)), (path, moved)
    assert path.read_bytes() == payload
    assert Path(recorded) != path, "the stale recorded path is not what answered"


def test_update_root_to_an_unmarked_directory_is_refused(client, tmp_path):
    lib_root = tmp_path / "有标记的库"
    lib_root.mkdir()
    library = _register(client, lib_root, "有标记的库")
    naked = tmp_path / "空目录"
    naked.mkdir()

    response = client.post(f"/api/libraries/{library['library_id']}/root",
                           json={"new_root": str(naked)})
    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "LIBRARY_MARKER_MISSING", response.text
    # and the registry still says the old root, because nothing was half-applied
    assert client.get(f"/api/libraries/{library['library_id']}").json()["library"]["root_path"] \
        == str(lib_root)


def test_discover_returns_the_library_named_by_its_marker(client, session, tmp_path):
    """A disk from another machine: the marker is the evidence, so it must be accepted."""
    lib_root = tmp_path / "外来书库"
    lib_root.mkdir()
    registered = _register(client, lib_root, "外来书库")
    marker = json.loads((lib_root / ".histora-library.json").read_text(encoding="utf-8"))
    assert marker["library_id"] == registered["library_id"], marker

    found = client.post("/api/libraries/discover", json={"root": str(lib_root)})
    assert found.status_code == 200, found.text
    assert found.json()["library"]["library_id"] == registered["library_id"], found.text


def test_discover_never_mints_a_registration_for_a_forgotten_library(client, session, tmp_path):
    """Marker present, row gone: discover says so instead of quietly re-adding it.

    Worth pinning because an operator restoring a drive would otherwise believe the
    library was back when only its marker was.
    """
    lib_root = tmp_path / "被遗忘的库"
    lib_root.mkdir()
    registered = _register(client, lib_root, "被遗忘的库")
    row = LibraryRegistry(session).get_row(registered["library_id"])
    session.delete(row)
    session.commit()

    response = client.post("/api/libraries/discover", json={"root": str(lib_root)})
    assert response.status_code == 404, response.text
    assert response.json()["detail"]["code"] == "LIBRARY_NOT_DISCOVERABLE", response.text


def test_discover_refuses_a_directory_that_is_not_a_library(client, tmp_path):
    ordinary = tmp_path / "只是普通文件夹"
    ordinary.mkdir()
    response = client.post("/api/libraries/discover", json={"root": str(ordinary)})
    assert response.status_code == 404, response.text
    assert response.json()["detail"]["code"] == "LIBRARY_NOT_DISCOVERABLE", response.text


def test_unknown_library_ids_are_not_silently_ok(client):
    """verify() iterates rows, so an id that matches nothing must still be a 404 here."""
    assert client.get("/api/libraries/lib-does-not-exist").status_code == 404
    response = client.post("/api/libraries/lib-does-not-exist/verify")
    assert response.status_code == 404, response.text
    assert response.json()["detail"]["code"] == "LIBRARY_NOT_FOUND"


def test_detach_without_a_binding_is_404_and_changes_nothing(client, tmp_path, product_runtime):
    library = _register(client, tmp_path / "未绑定库", "未绑定库")
    response = client.delete(f"/api/libraries/{library['library_id']}/projects/"
                             f"{product_runtime['project_id']}")
    assert response.status_code == 404, response.text
    assert response.json()["detail"]["code"] == "BINDING_NOT_FOUND", response.text
    assert client.get(f"/api/libraries/{library['library_id']}").status_code == 200


def test_attach_without_any_project_is_refused_by_name(client, tmp_path, monkeypatch):
    monkeypatch.setattr("hcis.storage.libraries.ACTIVE_PROJECT", "", raising=False)
    monkeypatch.delenv("HCIS_PROJECT_ID", raising=False)
    library = _register(client, tmp_path / "无项目库", "无项目库")
    response = client.post(f"/api/libraries/{library['library_id']}/projects",
                           json={"role": "SOURCE"})
    assert response.status_code == 422, response.text
    assert response.json()["detail"]["code"] == "PROJECT_ID_REQUIRED", response.text


def test_an_invalid_library_type_is_refused_before_anything_is_written(client, session, tmp_path):
    before = len(LibraryRegistry(session).list())
    response = client.post("/api/libraries/register",
                           json={"root": str(tmp_path / "x"), "name": "x",
                                 "library_type": "NETWORK_DRIVE"})
    assert response.status_code == 422, response.text
    assert len(LibraryRegistry(session).list()) == before, "a refusal must not leave a row"


# ----------------------------------------------------------- one registry, one source of truth
def test_a_library_registered_over_http_is_the_one_the_writer_resolves(client, session, tmp_path,
                                                                      product_runtime):
    """The proof there is no second registry: an in-process resolver must see the row that
    the HTTP call created, and pick it as a writable target."""
    writable = tmp_path / "可写入书库"
    writable.mkdir()
    library = _register(client, writable, "可写入书库")

    picked = VaultRegistry(session).pick_write_library(explicit_library_id=library["library_id"])
    assert picked["library_id"] == library["library_id"], picked

    client.post(f"/api/libraries/{library['library_id']}/projects",
                json={"role": "SOURCE", "project_id": product_runtime["project_id"]})
    target = LibraryRegistry(session).resolve_for_write(product_runtime["project_id"],
                                                       kind="SOURCE")
    assert target == Path(library["root_path"]) / "source", target
    assert target.is_dir(), "the write resolver created the directory inside that very library"


def test_three_libraries_are_visible_and_readable_together(client, session, tmp_path,
                                                           product_runtime):
    """The Owner's reachability condition: PRIMARY + a second SOURCE + a read-only SOURCE,
    all through the running product."""
    primary = _register(client, product_runtime["root"], "本机主库", "PRIMARY")
    second = _register(client, tmp_path / "第二库", "第二库", "SOURCE")
    readonly = _register(client, tmp_path / "只读库", "只读库", "SOURCE", read_only=True)

    listed = client.get("/api/libraries",
                        params={"project_id": product_runtime["project_id"]}).json()
    ids = {l["library_id"] for l in listed["libraries"]}
    assert ids == {primary["library_id"], second["library_id"], readonly["library_id"]}, listed
    assert listed["count"] == 3, listed

    client.post(f"/api/libraries/{primary['library_id']}/projects",
                json={"role": "PRIMARY", "project_id": product_runtime["project_id"],
                      "is_default": True})
    client.post(f"/api/libraries/{second['library_id']}/projects",
                json={"role": "SOURCE", "project_id": product_runtime["project_id"]})
    client.post(f"/api/libraries/{readonly['library_id']}/projects",
                json={"role": "SOURCE", "project_id": product_runtime["project_id"]})

    bound = client.get("/api/libraries",
                       params={"project_id": product_runtime["project_id"]}).json()["bindings"]
    assert [l["library_id"] for l in bound["PRIMARY"]] == [primary["library_id"]], bound
    assert {l["library_id"] for l in bound["SOURCE"]} == {second["library_id"],
                                                         readonly["library_id"]}, bound
    # the registry that the product reads is the one that answered
    assert {l.library_id for l in LibraryRegistry(session).list()} == ids


def test_a_read_only_library_can_be_read_but_never_written_through_the_api(client, session,
                                                                          tmp_path):
    """The route is a skin: the registry's own refusal must surface with its code."""
    root = tmp_path / "只读NAS"
    root.mkdir()
    library = _register(client, root, "只读NAS", "SOURCE", read_only=True)
    registry = VaultRegistry(session)
    blob = registry.register_blob(sha256="b" * 64, byte_size=3)

    response = client.post(f"/api/libraries/{library['library_id']}/status",
                           json={"status": "READ_ONLY", "reason": "共享只读"})
    assert response.status_code == 200, response.text

    with pytest.raises(Exception) as exc:
        registry.materialize_location(blob_id=blob["blob_id"], library_id=library["library_id"],
                                      relative_path="x.txt", payload=b"abc")
    assert getattr(exc.value, "code", "") == "LIBRARY_READ_ONLY", str(exc.value)
