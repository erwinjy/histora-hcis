"""Where an adapter is allowed to write its derived artefacts.

Owner decision 2026-10-12 (RC1-ISO-2): a writable ``Path.home()`` fallback is
removed.  Before this module existed, six adapters resolved their scratch dir to
somewhere inside the user's own ``~/.hcis`` (or ``~/hcis_deezymatch``) whenever
the operator did not pass a knob -- which meant that merely running the test
suite rewrote and deleted files in the user's global state.  A derived artefact
is disposable, but it is not disposable *at someone else's path*.

Precedence (fixed, per the decision):

1. an explicit ``output_dir`` / ``workspace`` argument from the caller,
2. ``HCIS_ADAPTER_DERIVED_DIR`` (plus the adapter's own env knob, which is an
   operator-level explicit choice),
3. ``HCIS_WORKSPACE_ROOT/derived/adapters/<adapter>``,
4. otherwise fail closed with a named error.

Raising is only correct if the caller's error surface degrades instead of
crashing, so every construction site that used to fall back to home is either
wrapped (the graph projection callers) or resolves lazily at the write (the
third-party adapters, whose constructors must keep answering health probes).
"""
from __future__ import annotations

import os
from pathlib import Path

ADAPTERS = ("graph", "mapreader", "mineru", "deezymatch", "t_res", "paddleocr")


class DerivedDirUnresolvedError(RuntimeError):
    """No permitted location for this adapter's derived artefacts.

    Named so a caller can distinguish "the operator did not tell us where to
    write" from a real I/O failure; the first is a configuration refusal and must
    never be reported as a successful degradation.
    """


def resolve_adapter_dir(adapter: str, *, explicit: str | Path | None = None,
                       extra_env: tuple[str, ...] = ()) -> Path | None:
    """Return the writable derived directory, or None when nothing is configured.

    ``extra_env`` names adapter-specific variables (e.g. HCIS_MAPREADER_WORK);
    they are operator-explicit and therefore outrank the shared knob.
    """
    if explicit:
        return Path(explicit)
    for var in extra_env:
        value = os.environ.get(var)
        if value:
            return Path(value)
    base = os.environ.get("HCIS_ADAPTER_DERIVED_DIR")
    if base:
        return Path(base) / adapter
    # PHASE L1: a project-attached DERIVED library wins over the PRIMARY root's
    # own derived area, and both are consulted before we give up.  The registry
    # answers through a cached root because adapter constructors have no session
    # of their own -- reaching for one here would make a path resolver depend on
    # the database being open.
    from hcis.storage import libraries

    registry_root = libraries.writable_derived_root()
    if registry_root:
        return Path(registry_root) / "adapters" / adapter
    ws = os.environ.get("HCIS_WORKSPACE_ROOT")
    if ws:
        return Path(ws) / "derived" / "adapters" / adapter
    return None


def require_adapter_dir(adapter: str, *, explicit: str | Path | None = None,
                        extra_env: tuple[str, ...] = ()) -> Path:
    """Resolve or refuse.  Call sites are write sites; health probes must use
    ``resolve_adapter_dir`` so an unconfigured machine still answers honestly."""
    resolved = resolve_adapter_dir(adapter, explicit=explicit, extra_env=extra_env)
    if resolved is None:
        raise DerivedDirUnresolvedError(
            f"DERIVED_DIR_UNRESOLVED:{adapter}: set HCIS_ADAPTER_DERIVED_DIR or "
            f"HCIS_WORKSPACE_ROOT (or pass an explicit directory); refusing to write "
            f"derived artefacts into the user's home")
    return resolved
