"""RC1-STO-5 guard: no new runtime reader may treat ``immutable_path`` as the authority.

PHASE L2.1 moved byte resolution to ``SourceVersion -> ContentBlob -> PhysicalLocation ->
Library Registry``.  ``source_versions.immutable_path`` survives only as compatibility
metadata for rows written before the blob tables, so the risk after this patch is not the
code that exists -- it is the next reader that says ``Path(v.immutable_path)`` because the
column is right there and it "works" on a single-library workspace, until a second copy
appears or a library root moves.

The rule this test enforces:

* outside the allow-list below, **zero** loads of ``.immutable_path``;
* inside an allow-listed file the number of loads is pinned, so adding one is a decision
  that has to change this table -- it cannot slide in with a feature;
* every allow-listed file must carry the ``L2.1-LEGACY-READER`` marker, so a file cannot
  quietly join the list.

The last three tests calibrate the scanner in both directions: a planted reader is
flagged (in a new file and inside an allow-listed one), and the tree as it stands is
quiet.  An always-green scanner would not be a gate.
"""
from __future__ import annotations

import ast
import pathlib

BACKEND = pathlib.Path(__file__).resolve().parents[2]
PRODUCT = BACKEND / "hcis"

MARKER = "L2.1-LEGACY-READER"

# path relative to hcis/ -> number of READS of .immutable_path that file may contain.
# Measured with this same scanner.  domain/models.py is deliberately absent: the column
# definition assigns a name, it does not read anything, so it produces no load site.
ALLOW_LIST = {
    # two compatibility reads in bytes_path (rows from before the blob tables) plus the
    # projection-consistency and legacy-import checkers, whose subject IS the column
    "storage/vault_registry.py": 6,
    "services/source_vault.py": 3,         # pre-L2.1 fixity fallback + the G2 checker
    "services/structure.py": 1,            # pre-blob fallback in the derived-reset report
    "api/routes/sources.py": 3,            # response metadata only -- no read of it locates bytes
}


def product_sources() -> list[tuple[str, str]]:
    out = []
    for path in sorted(PRODUCT.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        out.append((path.relative_to(PRODUCT).as_posix(),
                    path.read_text(encoding="utf-8")))
    return out


def _write_targets(stmt) -> set:
    """ids of the nodes on the LEFT of an assignment -- never the value."""
    targets = getattr(stmt, "targets", None) or [getattr(stmt, "target", None)]
    return {id(node) for t in targets if t is not None for node in ast.walk(t)}


def load_sites(rel_path: str, source: str) -> list[dict]:
    """Every read of ``.immutable_path``: an attribute load, or a SQL projection.

    Writes are excluded on purpose -- ingest must keep recording the column so a
    pre-L2.1 workspace stays legible.  A kwarg (``immutable_path=str(target)``) is a
    write and is not counted.
    """
    tree = ast.parse(source)
    lines = source.splitlines()
    writes = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Assign, ast.AugAssign, ast.AnnAssign)):
            writes |= _write_targets(node)
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr == "immutable_path":
            if id(node) in writes:
                continue
            text = lines[node.lineno - 1].strip()[:120] if 0 <= node.lineno - 1 < len(lines) else ""
            out.append({"file": rel_path, "line": node.lineno, "kind": "attribute_load",
                        "text": text})
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) \
                and node.func.id in ("getattr", "setattr") and len(node.args) >= 2 \
                and isinstance(node.args[1], ast.Constant) and node.args[1].value == "immutable_path":
            # getattr(v, "immutable_path") reads exactly as loudly as v.immutable_path and
            # would otherwise be an invisible way back to the stale column
            if node.func.id == "setattr":
                continue
            text = lines[node.lineno - 1].strip()[:120] if 0 <= node.lineno - 1 < len(lines) else ""
            out.append({"file": rel_path, "line": node.lineno, "kind": "getattr_load",
                        "text": text})
        elif isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant) \
                and node.slice.value == "immutable_path":
            if id(node) in writes:      # row["immutable_path"] = x is a write
                continue
            text = lines[node.lineno - 1].strip()[:120] if 0 <= node.lineno - 1 < len(lines) else ""
            out.append({"file": rel_path, "line": node.lineno, "kind": "subscript_load",
                        "text": text})
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            upper = node.value.upper()
            if "IMMUTABLE_PATH" in upper and "SELECT" in upper and "FROM" in upper:
                out.append({"file": rel_path, "line": node.lineno, "kind": "sql_projection",
                            "text": node.value[:120]})
    return out


def scan(entries: list[tuple[str, str]]) -> dict:
    rows: list[dict] = []
    for rel, src in entries:
        rows.extend(load_sites(rel, src))
    counts: dict[str, int] = {}
    unlisted = []
    for row in rows:
        counts[row["file"]] = counts.get(row["file"], 0) + 1
        if row["file"] not in ALLOW_LIST:
            unlisted.append(row)
    sources = dict(entries)
    missing_marker = sorted(f for f in ALLOW_LIST if MARKER not in sources.get(f, ""))
    # drift means "a file we reviewed changed how much it reads"; a file that is not on
    # the list at all is an unlisted site, reported separately so the two messages stay
    # distinguishable for whoever has to fix it.
    drift = {f: {"measured": n, "allowed": ALLOW_LIST[f]}
             for f, n in sorted(counts.items()) if f in ALLOW_LIST and ALLOW_LIST[f] != n}
    return {"loads_total": len(rows), "by_file": counts,
            "unlisted_files": sorted({r["file"] for r in unlisted}),
            "unlisted_sites": unlisted, "site_count_drift": drift,
            "allow_list_without_marker": missing_marker, "sites": rows}


# --------------------------------------------------------------------- the gate
def test_no_runtime_reader_uses_immutable_path_as_authority():
    measured = scan(product_sources())
    assert not measured["unlisted_sites"], (
        "RC1-STO-5 violated -- these read the location of source bytes straight from the "
        f"compatibility column: {measured['unlisted_sites']}. Resolve them through "
        "hcis.storage.vault_registry.VaultRegistry.bytes_path(version).")
    assert not measured["site_count_drift"], (
        f"an allow-listed file changed its number of reads: {measured['site_count_drift']}. "
        "Adding a reader is a contract change (RC1-STO-5); route it through the registry "
        "instead.")
    assert not measured["allow_list_without_marker"], (
        f"allow-listed but unmarked (no '{MARKER}'): {measured['allow_list_without_marker']}")


def test_guard_flags_a_planted_reader_in_a_new_file():
    planted = "services/_planted_reader_for_calibration.py"
    source = ("from pathlib import Path\n\n\n"
              "def read_back(version):\n"
              "    return Path(version.immutable_path).read_bytes()\n")
    measured = scan(product_sources() + [(planted, source)])
    hits = [s for s in measured["unlisted_sites"] if s["file"] == planted]
    assert len(hits) == 1, f"planted reader not caught: {measured['unlisted_sites']}"
    assert hits[0]["kind"] == "attribute_load"
    assert planted in measured["unlisted_files"]
    assert measured["site_count_drift"] == {}, (
        "a poison in a new file must not masquerade as drift in an existing one")


def test_guard_flags_an_added_read_inside_an_allowed_file():
    rel = "services/structure.py"
    suffix = "\n\ndef extra_reader(v):\n    return v.immutable_path\n"
    entries = [(r, s + suffix if r == rel else s) for r, s in product_sources()]
    clean = scan(product_sources())
    measured = scan(entries)
    assert measured["loads_total"] == clean["loads_total"] + 1, measured["loads_total"]
    assert rel in measured["site_count_drift"], measured["site_count_drift"]
    assert measured["site_count_drift"][rel]["allowed"] == 1
    assert measured["site_count_drift"][rel]["measured"] == 2


def test_guard_ignores_the_write_that_keeps_the_column_legible():
    """The other direction: ingest still records the column, and must not be flagged."""
    source = ("from pathlib import Path\n\n\n"
              "def make_row(target):\n"
              "    return Row(immutable_path=str(target))\n\n\n"
              "def stamp(v, p):\n"
              "    v.immutable_path = str(p)\n")
    measured = scan([("services/_writer_probe.py", source)])
    assert measured["loads_total"] == 0, measured["sites"]
    assert measured["unlisted_sites"] == []


def test_guard_flags_the_getattr_and_subscript_spellings():
    """The same read under three spellings -- all three must count.

    This is the hole that made the first version of this guard useless: the legacy
    fallback in bytes_path reads ``getattr(version, "immutable_path")``, which an
    Attribute-only walk never sees.
    """
    entries = [("services/_spelling_probe.py",
                "def a(v):\n    return getattr(v, 'immutable_path')\n\n\n"
                "def b(row):\n    return row['immutable_path']\n\n\n"
                "def c(v):\n    return v.immutable_path\n\n\n"
                "def d(v, p):\n    setattr(v, 'immutable_path', p)\n    "
                "row['immutable_path'] = str(p)\n")]
    measured = scan(entries)
    kinds = sorted(s["kind"] for s in measured["sites"])
    assert kinds == ["attribute_load", "getattr_load", "subscript_load"], measured["sites"]
    assert measured["loads_total"] == 3, "the two writes must not count as reads"


def test_the_clean_tree_reports_nothing():
    measured = scan(product_sources())
    assert measured["unlisted_sites"] == []
    assert measured["site_count_drift"] == {}
    assert measured["allow_list_without_marker"] == []
    assert measured["loads_total"] == sum(ALLOW_LIST.values()), measured["by_file"]
