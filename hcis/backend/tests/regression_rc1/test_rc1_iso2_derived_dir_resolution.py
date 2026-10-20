"""RC1-ISO-2 regression: derived artefacts must never be written into the user's home.

Owner decision 2026-10-12 authorised removing the writable ``Path.home()``
fallbacks and fixed the precedence: explicit output_dir >
HCIS_ADAPTER_DERIVED_DIR > HCIS_WORKSPACE_ROOT/derived/adapters/<adapter> >
fail closed.  The read-only ``~/.mineru/models`` lookup is deliberately out of
scope and stays.

These tests were written before the product change; the graph ones are red
because ``NetworkXGraphProjection`` still resolves to ``~/.hcis/derived/graph``
and writes there, and the structural one is red because five adapters still
carry the literal fallback.
"""
from __future__ import annotations

import pathlib
import re

import pytest

from hcis.adapters import derived_dirs as dd
from hcis.adapters.derived_dirs import DerivedDirUnresolvedError
from hcis.adapters.graph_networkx import NetworkXGraphProjection

BACKEND = pathlib.Path(__file__).resolve().parents[2]
GRAPH_FIELDS = "projection_"


@pytest.fixture
def bare_home(monkeypatch, tmp_path):
    """An unconfigured machine: no knob, no workspace, HOME pointed at a mirror.

    The mirror stands in for the real user home so a red test cannot pollute the
    operator's own ``~/.hcis`` while still proving where the code wanted to write.
    """
    for var in ("HCIS_ADAPTER_DERIVED_DIR", "HCIS_WORKSPACE_ROOT"):
        monkeypatch.delenv(var, raising=False)
    mirror = tmp_path / "home_mirror"
    (mirror / ".hcis").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(mirror))
    monkeypatch.setenv("USERPROFILE", str(mirror))
    return mirror


def _files_under(path: pathlib.Path) -> list[str]:
    return sorted(p.name for p in path.rglob(GRAPH_FIELDS + "*.json")) if path.is_dir() else []


def test_graph_projection_refuses_instead_of_writing_home(session, bare_home):
    """The historical leak: a session-only construction wrote into ~/.hcis."""
    with pytest.raises(DerivedDirUnresolvedError) as exc:
        NetworkXGraphProjection(session).rebuild()
    assert "DERIVED_DIR_UNRESOLVED:graph" in str(exc.value)
    assert _files_under(bare_home / ".hcis" / "derived" / "graph") == []


def test_workspace_root_tier_is_used_when_no_adapter_knob(session, bare_home, monkeypatch, tmp_path):
    ws = tmp_path / "ws"
    monkeypatch.setenv("HCIS_WORKSPACE_ROOT", str(ws))
    built = NetworkXGraphProjection(session).rebuild()
    stored = built.get("storage_path")
    assert stored, built
    assert pathlib.Path(stored).is_file()
    assert str(pathlib.Path(stored)).startswith(str(ws)), stored
    assert (ws / "derived" / "adapters" / "graph").is_dir()
    assert _files_under(bare_home / ".hcis" / "derived") == []


def test_adapter_env_knob_outranks_workspace_root(session, bare_home, monkeypatch, tmp_path):
    ws, env = tmp_path / "ws", tmp_path / "envroot"
    monkeypatch.setenv("HCIS_WORKSPACE_ROOT", str(ws))
    monkeypatch.setenv("HCIS_ADAPTER_DERIVED_DIR", str(env))
    built = NetworkXGraphProjection(session).rebuild()
    stored = str(built.get("storage_path"))
    assert str(env) in stored and str(ws) not in stored, stored


def test_explicit_output_dir_outranks_every_env(session, bare_home, monkeypatch, tmp_path):
    explicit = tmp_path / "given"
    monkeypatch.setenv("HCIS_ADAPTER_DERIVED_DIR", str(tmp_path / "envroot"))
    monkeypatch.setenv("HCIS_WORKSPACE_ROOT", str(tmp_path / "ws"))
    built = NetworkXGraphProjection(session, output_dir=explicit).rebuild()
    assert str(explicit) in str(built.get("storage_path")), built


def test_resolver_precedence_without_touching_disk(monkeypatch, tmp_path):
    """The four tiers, asserted on the pure resolver so each adapter can share it."""
    for var in ("HCIS_ADAPTER_DERIVED_DIR", "HCIS_WORKSPACE_ROOT"):
        monkeypatch.delenv(var, raising=False)
    assert dd.resolve_adapter_dir("graph") is None
    with pytest.raises(DerivedDirUnresolvedError):
        dd.require_adapter_dir("graph")
    monkeypatch.setenv("HCIS_WORKSPACE_ROOT", str(tmp_path / "ws"))
    assert dd.resolve_adapter_dir("graph") == tmp_path / "ws" / "derived" / "adapters" / "graph"
    monkeypatch.setenv("HCIS_ADAPTER_DERIVED_DIR", str(tmp_path / "env"))
    assert dd.resolve_adapter_dir("mapreader") == tmp_path / "env" / "mapreader"
    assert dd.resolve_adapter_dir("mineru", explicit=tmp_path / "given") == tmp_path / "given"
    monkeypatch.setenv("HCIS_TRES_CHECKOUT", str(tmp_path / "tres-explicit"))
    assert (dd.resolve_adapter_dir("t_res", extra_env=("HCIS_TRES_CHECKOUT",))
            == tmp_path / "tres-explicit")


ADAPTER_FILES = ["graph_networkx.py", "mapreader.py", "mineru.py", "deezymatch.py",
                 "tres.py", "paddleocr.py"]
# Files that WRITE a derived artefact must route the decision through the
# resolver.  A module that only reads a location (the T-Res checkout) has no
# derived dir to resolve, and demanding the import there would push someone to
# wire in a resolver call that does nothing.
DERIVED_WRITE_FILES = ["graph_networkx.py", "mapreader.py", "mineru.py", "deezymatch.py",
                       "paddleocr.py"]
# Locations the adapter only READS are out of scope for ISO-2 (the Owner kept
# ~/.mineru/models this round, and the T-Res checkout is never written by the
# adapter: no mkdir/clone/write in that module).  Each is pinned to its exact
# literal so a future write there cannot hide behind the exception.
READ_ONLY_HOME_EXCEPTIONS = {
    "mineru.py": '.mineru" / "models',
    "tres.py": '"third_party" / "T-Res"',
}
RESOLVER_USE = re.compile(r"resolve_adapter_dir|require_adapter_dir")
HOME_WRITE = re.compile(r"Path\.home\(\)")


@pytest.mark.parametrize("name", ADAPTER_FILES)
def test_adapter_derived_paths_go_through_the_single_resolver(name):
    """Every derived-directory decision must come from derived_dirs.

    The first version of this guard matched only three literal spellings and gave
    a false negative on ``home / ".paddlex"`` and ``.hcis/third_party``; a rule
    that can be dodged by rephrasing the fallback is not a gate.  So the check is
    structural: writers must reference the resolver and carry no ``Path.home()``,
    and a read-only exception is pinned to its literal plus a scan proving nothing
    writes at it.
    """
    text = (BACKEND / "hcis" / "adapters" / name).read_text(encoding="utf-8")
    if name in DERIVED_WRITE_FILES:
        assert RESOLVER_USE.search(text), f"{name} resolves its derived dir on its own"
    if name in READ_ONLY_HOME_EXCEPTIONS:
        literal = READ_ONLY_HOME_EXCEPTIONS[name]
        assert literal in text, f"{name} lost its documented read-only path {literal!r}"
        for mention in re.finditer(r"Path\.home\(\)[^\n]*", text):
            window = text[max(0, mention.start() - 160):mention.end() + 160]
            assert literal in window, f"{name} reads home somewhere new: {mention.group(0)}"
        lines = text.split("\n")
        for i, line in enumerate(lines):
            if literal in line:
                context = "\n".join(lines[max(0, i - 3):i + 4])
                assert not re.search(r"\.mkdir\(|\.write_text\(|open\(", context), \
                    f"{name} writes at its read-only home path (line {i + 1})"
    elif name in DERIVED_WRITE_FILES:
        assert not HOME_WRITE.search(text), f"{name} still resolves a writable Path.home()"


def test_constructors_still_answer_when_unconfigured(bare_home):
    """Fail closed happens at the write, not at construction.

    The registry probes health by constructing every adapter; if that raised, an
    unconfigured machine would lose the whole capability table instead of
    reporting the honest RESOURCES_MISSING / degraded row.
    """
    from hcis.adapters.deezymatch import DeezyMatchAdapter
    from hcis.adapters.mapreader import MapReaderAdapter
    from hcis.adapters.mineru import MinerUAdapter
    from hcis.adapters.paddleocr import PaddleOCRAdapter
    from hcis.adapters.tres import TResPlaceResolverAdapter

    for cls in (MapReaderAdapter, MinerUAdapter, DeezyMatchAdapter,
                TResPlaceResolverAdapter, PaddleOCRAdapter):
        try:
            adapter = cls()
        except TypeError:
            continue                      # needs an argument: not a home-fallback path
        except DerivedDirUnresolvedError as exc:
            pytest.fail(f"{cls.__name__}() refused at construction: {exc}")
        assert adapter.health().status  # must still answer
    assert _files_under(bare_home / ".hcis") == []
