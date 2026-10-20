"""Gate: the scripts that *produce delivery evidence* must locate the repo themselves.

Why this exists: `scripts/real_corpus_run.py` used to open the tree with a literal
``D:/Project/...`` path and ``sys.path.insert`` that same literal. Running it from a
copy of the source therefore graded the original tree and wrote its metrics into the
original ``reports/`` — a clean-worktree AUDITOR would have been handed someone else's
result and had no way to notice.

The one-shot session scripts (``apply_*``, ``fix_*``, ``rewire_*``, ``probe_*``,
``select_real_corpus``) are excluded: they already ran against this machine's checkout
and re-running them is not supported; they are not evidence producers.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[3]
SCRIPTS = REPO / "scripts"

EVIDENCE_SCRIPTS = [
    "real_corpus_run.py",
    "fetch_real_corpus.py",
    "verify_code_lock.py",
    "verify_bootstrap.py",
    "build_manifest.py",
    "seed_ui_workspace.py",
    "third_party_healthcheck.py",
]

ABSOLUTE = re.compile(r"[\"'][A-Za-z]:[/\\]")


@pytest.mark.parametrize("name", EVIDENCE_SCRIPTS)
def test_evidence_script_exists(name: str) -> None:
    assert (SCRIPTS / name).is_file(), f"{name} is listed as an evidence producer but is absent"


@pytest.mark.parametrize("name", EVIDENCE_SCRIPTS)
def test_evidence_script_carries_no_machine_absolute_path(name: str) -> None:
    text = (SCRIPTS / name).read_text(encoding="utf-8")
    hits = [line.strip() for line in text.splitlines() if ABSOLUTE.search(line)]
    assert not hits, f"{name} hardcodes a machine path, so it cannot audit a copy: {hits[:3]}"


def test_real_corpus_run_locates_backend_imports_from_its_own_tree() -> None:
    text = (SCRIPTS / "real_corpus_run.py").read_text(encoding="utf-8")
    assert "Path(__file__).resolve().parents[1]" in text, "REPO must be self-located"
    insert = [line for line in text.splitlines() if "sys.path.insert" in line]
    assert insert and all("REPO" in line for line in insert), insert
