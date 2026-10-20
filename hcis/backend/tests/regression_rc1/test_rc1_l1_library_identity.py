"""PHASE L1 regression: Library is an identity, and writes need a resolved target.

Owner storage decision (multi-library registry) fixes the contract these tests
check: a Library carries library_id/name/root_path/library_type/read_only/
priority/status/created_at/last_verified_at; every root carries
``.histora-library.json``; a project has exactly one writable PRIMARY; derived
writes resolve explicit > project DERIVED library > PRIMARY/derived > FAIL CLOSED;
and nothing may silently land in the user's home, %APPDATA%, the application
directory or the system drive.

L1 only. Cross-library Source identity (same SHA256 in two places), NAS/offline
source semantics, acquisition routing and migration are L2/L3/L5 and are not
claimed here.
"""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pytest

try:
    from hcis.storage.libraries import (LIBRARY_MARKER, MARKER_SCHEMA_VERSION, ROLES,
                                        STATUSES, LibraryError, LibraryRegistry)
    HAVE_LIBRARIES = True
except ImportError as exc:                                   # the red state of L1
    HAVE_LIBRARIES = False
    _IMPORT_ERROR = exc


def _registry(session):
    assert HAVE_LIBRARIES, f"hcis/storage/libraries.py missing (L1 not implemented): {_IMPORT_ERROR}"
    return LibraryRegistry(session)


@pytest.fixture
def home_mirror(monkeypatch, tmp_path):
    mirror = tmp_path / "home_mirror"
    (mirror / ".hcis").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(mirror))
    monkeypatch.setenv("USERPROFILE", str(mirror))
    for var in ("HCIS_ADAPTER_DERIVED_DIR", "HCIS_WORKSPACE_ROOT"):
        monkeypatch.delenv(var, raising=False)
    return mirror


def _written_under(mirror: Path) -> list[str]:
    return sorted(p.name for p in mirror.rglob("*") if p.is_file())


# --------------------------------------------------------------------- identity
def test_library_marker_round_trips_and_declares_schema(session, tmp_path):
    reg = _registry(session)
    lib = reg.register(root=tmp_path / "lib1", name="主库", library_type="PRIMARY")
    marker = tmp_path / "lib1" / LIBRARY_MARKER
    assert marker.is_file(), "register() must create the library marker"
    data = json.loads(marker.read_text(encoding="utf-8"))
    assert data["library_id"] == lib.library_id
    assert data["name"] == "主库"
    assert data["library_type"] == "PRIMARY"
    assert data["schema_version"] == MARKER_SCHEMA_VERSION
    assert lib.created_at and lib.status in STATUSES


def test_moving_a_library_to_another_root_keeps_the_same_identity(session, tmp_path):
    """Identity must not depend on the path: a relocated root is the same library."""
    reg = _registry(session)
    original = tmp_path / "E_like" / "histora"
    lib = reg.register(root=original, name="迁移前", library_type="SOURCE")
    moved = tmp_path / "F_like" / "copies" / "histora"
    moved.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(original, moved)

    found = reg.discover(moved)
    assert found is not None and found.library_id == lib.library_id, found
    re_bound = reg.update_root(lib.library_id, moved)
    assert Path(re_bound.root_path) == moved.resolve() or str(re_bound.root_path) == str(moved)
    assert reg.get(lib.library_id).library_id == lib.library_id
    assert len(reg.list(role="SOURCE")) == 1, "a move must not create a second library"


def test_marker_mismatch_is_refused_and_the_check_is_not_vacuous(session, tmp_path):
    reg = _registry(session)
    good = reg.register(root=tmp_path / "good", name="ok", library_type="DERIVED")
    assert reg.verify(good.library_id)["status"] == "OK", reg.verify(good.library_id)

    bad = reg.register(root=tmp_path / "bad", name="tampered", library_type="DERIVED")
    marker = tmp_path / "bad" / LIBRARY_MARKER
    payload = json.loads(marker.read_text(encoding="utf-8"))
    payload["library_id"] = "lib-" + hashlib.sha256(b"other").hexdigest()[:12]
    marker.write_text(json.dumps(payload), encoding="utf-8")

    verdict = reg.verify(bad.library_id)
    assert verdict["status"] == "IDENTITY_MISMATCH", verdict
    assert bad.library_id in verdict["problems"][0] or "library_id" in verdict["problems"][0]


# ---------------------------------------------------------------------- binding
def test_project_has_exactly_one_writable_primary(session, tmp_path):
    reg = _registry(session)
    first = reg.register(root=tmp_path / "p1", name="主库一", library_type="PRIMARY")
    second = reg.register(root=tmp_path / "p2", name="主库二", library_type="PRIMARY")
    assert reg.bind("proj-a", first.library_id, "PRIMARY")["status"] == "BOUND"
    with pytest.raises(LibraryError) as exc:
        reg.bind("proj-a", second.library_id, "PRIMARY")
    assert "MULTIPLE_WRITABLE_PRIMARY" in str(exc.value), str(exc.value)
    # a second project may still own its own PRIMARY
    assert reg.bind("proj-b", second.library_id, "PRIMARY")["status"] == "BOUND"


def test_read_only_and_offline_libraries_cannot_receive_writes(session, tmp_path):
    reg = _registry(session)
    primary = reg.register(root=tmp_path / "pr", name="主", library_type="PRIMARY")
    reg.bind("proj-c", primary.library_id, "PRIMARY")
    derived = reg.register(root=tmp_path / "dv", name="派生(只读)", library_type="DERIVED",
                           read_only=True)
    reg.bind("proj-c", derived.library_id, "DERIVED")

    with pytest.raises(LibraryError) as exc:
        reg.resolve_for_write("proj-c", kind="derived", adapter="graph")
    assert "READ_ONLY" in str(exc.value), str(exc.value)
    # taking a read-only library offline does not make it writable
    reg.set_status(derived.library_id, "OFFLINE", reason="unmounted")
    with pytest.raises(LibraryError) as still:
        reg.resolve_for_write("proj-c", kind="derived", adapter="graph")
    assert "READ_ONLY" in str(still.value), str(still.value)

    # a *writable* DERIVED library that is offline is skipped, so the PRIMARY
    # derived area answers instead of the write failing outright
    reg.unbind("proj-c", derived.library_id)
    nas = reg.register(root=tmp_path / "dv2", name="派生(可写,离线)", library_type="DERIVED")
    reg.bind("proj-c", nas.library_id, "DERIVED")
    reg.set_status(nas.library_id, "OFFLINE", reason="ejected")
    path = reg.resolve_for_write("proj-c", kind="derived", adapter="graph")
    assert Path(primary.root_path) in Path(path).parents, path


def test_offline_library_is_reported_offline_not_missing(session, tmp_path):
    """OFFLINE must never be read as 'the evidence is gone' (Owner §6)."""
    reg = _registry(session)
    lib = reg.register(root=tmp_path / "nas", name="NAS 源", library_type="SOURCE")
    reg.set_status(lib.library_id, "OFFLINE", reason="drive ejected")
    view = reg.get(lib.library_id)
    assert view.status == "OFFLINE"
    assert view.availability_reason == "drive ejected"
    verdict = reg.verify(lib.library_id)
    assert verdict["status"] == "OFFLINE", verdict
    assert "MISSING" not in verdict["status"] and "DELETED" not in json.dumps(verdict)


def test_roles_and_statuses_are_closed_vocabularies(session, tmp_path):
    reg = _registry(session)
    assert ROLES == ("PRIMARY", "SOURCE", "DERIVED", "ARCHIVE")
    assert set(STATUSES) >= {"ONLINE", "OFFLINE", "READ_ONLY", "UNAVAILABLE", "DEGRADED"}
    with pytest.raises(LibraryError) as exc:
        reg.register(root=tmp_path / "x", name="坏角色", library_type="CACHE")
    assert "LIBRARY_TYPE_INVALID" in str(exc.value)


# ------------------------------------------------------------------- write target
def test_derived_resolution_prefers_explicit_then_project_derived_library(session, tmp_path):
    reg = _registry(session)
    primary = reg.register(root=tmp_path / "pr2", name="主", library_type="PRIMARY")
    reg.bind("proj-d", primary.library_id, "PRIMARY")
    derived = reg.register(root=tmp_path / "dv2", name="派生盘", library_type="DERIVED")
    reg.bind("proj-d", derived.library_id, "DERIVED")

    explicit = tmp_path / "given"
    chosen = reg.resolve_for_write("proj-d", kind="derived", adapter="graph",
                                   explicit=explicit)
    assert Path(chosen) == explicit, chosen

    project_derived = reg.resolve_for_write("proj-d", kind="derived", adapter="graph")
    assert str(derived.root_path) in str(project_derived), project_derived
    assert Path(primary.root_path) not in Path(project_derived).parents


def test_fail_closed_when_nothing_is_resolved_and_nothing_hits_home(session, home_mirror,
                                                                    tmp_path):
    """No PRIMARY, no DERIVED library, no env knob: refuse, and prove we did not
    fall back to the user's home / system drive."""
    reg = _registry(session)
    with pytest.raises(LibraryError) as exc:
        reg.resolve_for_write("ghost-project", kind="derived", adapter="graph")
    assert "LIBRARY_TARGET_UNRESOLVED" in str(exc.value), str(exc.value)
    assert _written_under(home_mirror / ".hcis") == []


def test_workspace_bootstrap_routes_the_derived_root_for_that_workspace_only(
        session, tmp_path, home_mirror, monkeypatch):
    """The registry decision is keyed to the workspace, never to a loose global.

    An earlier version cached the derived root under a module-level project
    string; that leaked across tests (green alone, red in the full run) and would
    equally have leaked across two workspaces in one process.  This test pins the
    replacement: keyed by the resolved root, invisible when no workspace is
    resolved, and never pointing into the user's home.
    """
    from hcis.adapters import derived_dirs
    from hcis.storage import libraries

    ws = tmp_path / "workspace"
    ws.mkdir()
    lib, error = libraries.ensure_primary(session, ws, project_id="proj-g")
    assert error is None, error
    assert lib is not None and lib.library_type == "PRIMARY"
    assert (ws / LIBRARY_MARKER).is_file(), "the root must be self-identifying"

    cached = libraries.writable_derived_root(ws)
    assert cached == ws / "derived", cached
    # with no workspace resolved by the runtime, a bare resolver must not inherit
    # that answer: it falls through to the operator knobs and then refuses
    monkeypatch.setattr(libraries, "current_workspace_root", lambda: None)
    assert derived_dirs.resolve_adapter_dir("graph") is None
    assert _written_under(home_mirror / ".hcis") == []

    # an operator-explicit knob still outranks the registry decision
    monkeypatch.setenv("HCIS_ADAPTER_DERIVED_DIR", str(tmp_path / "envroot"))
    assert derived_dirs.resolve_adapter_dir("graph") == tmp_path / "envroot" / "graph"


def test_registry_tables_are_covered_by_a_migration():
    """create_all and the migration chain must not disagree about the new tables.

    Production builds these tables via ``init_db()``, so a missing migration would
    look fine here and only surface as an un-migrated database later.  The guard is
    the union of every migration's additive list, so deleting 0003 turns this red.
    """
    import re

    from hcis.domain import models_ext

    versions = (Path(__file__).resolve().parents[2] / "hcis" / "migrations" / "versions")
    listed: set[str] = set()
    for path in sorted(versions.glob("*.py")):
        listed |= set(re.findall(r"\"([a-z_]+)\"", path.read_text(encoding="utf-8")))
    declared = {t.__tablename__ for t in models_ext.LIBRARY_TABLES}
    missing = sorted(t for t in declared if t not in listed)
    assert not missing, f"registry tables named by no migration: {missing}"


def test_registry_survives_a_process_style_restart(session, tmp_path):
    reg = _registry(session)
    lib = reg.register(root=tmp_path / "persist", name="持久", library_type="ARCHIVE")
    reg.bind("proj-f", lib.library_id, "ARCHIVE")
    session.expunge_all()
    again = LibraryRegistry(session)
    assert again.get(lib.library_id).name == "持久"
    assert [l.library_id for l in again.list(role="ARCHIVE")] == [lib.library_id]
    assert again.bindings("proj-f")["ARCHIVE"][0].library_id == lib.library_id
