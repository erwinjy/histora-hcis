"""PHASE L3.3-b -- named crash boundaries on the real handoff path.

Owner L3.3-b §2 requires that "crash before the final bytes", "crash after the bytes but
before the commit" and the later boundaries be *reached by running the product*, not assembled
afterwards with SQL.  This module is the seam that makes that possible and nothing else: it
holds no policy, chooses no destination, and repairs nothing.  When nothing is armed -- which is
every production run -- :func:`hit` is a membership test that returns, and the code paths it
sits in behave exactly as they did before it existed.

Two firing modes, because the Owner asks for two kinds of proof:

``arm(...)`` then :func:`hit`
    raises :class:`CrashInjected` **inside the test process**.  It derives from
    ``BaseException``, not ``Exception``, on purpose: the acquisition path is wrapped in
    ``except OSError`` / ``except Exception`` handlers that record a FAILED state, and a crash
    simulation those handlers could swallow would be measuring the product's *error reporting*
    rather than a crash.  A ``BaseException`` escapes them, so the transaction is abandoned
    exactly as a killed process abandons it, and the next session sees only what was really
    committed.

``HCIS_CRASH_BOUNDARY=<name>`` **and** ``HCIS_CRASH_SEAM_ARMED=yes`` then :func:`hit`
    writes one line to stderr and calls ``os._exit`` -- the process *actually dies*, which is
    what §14's live-product proof requires.  **Two variables, deliberately:** a single name
    that a wrapper script, a shell profile or a support workaround could carry into a real
    deployment is not consent to kill a product process in the middle of a commit, and an
    inherited environment is exactly how a "test knob" becomes a production outage.  Either one
    missing, or an unrecognised value in either one, and nothing fires.

The boundary names are the Owner's.  ``B4b`` is this round's addition, and it exists because
§9 says "do not emit success before the corresponding commit exists": READY is committed by a
different statement than the success envelopes are written, and until that window had a name
no test could stand in it -- so the claim could be made and never reached.  Each boundary is
documented both at its single call site and in :data:`MEANING`.
"""
from __future__ import annotations

import collections
import os
import sys

#: the name of the boundary an armed process should die at.  Read at hit time, never cached: a
#: test process must be able to arm and disarm without reimporting anything.
ENV = "HCIS_CRASH_BOUNDARY"
#: the second, independent knob. Without it :data:`ENV` selects nothing and kills nothing.
ARM_ENV = "HCIS_CRASH_SEAM_ARMED"
ARM_VALUE = "yes"

BOUNDARIES = ("B1", "B2", "B3", "B4", "B4b", "B5")

#: what each boundary claims to leave behind.  A recovery test asserts against this, so a
#: boundary that no longer means what it says shows up as a red test rather than a stale comment.
MEANING = {
    "B1": "crash before the final vault bytes (or its marker, or its directory) exist",
    "B2": "crash after the final vault bytes are durable, before any DB commit of this handoff",
    "B3": "crash after the ContentBlob registration, before the PhysicalLocation write",
    "B4": "crash after the identity rows commit, before AcquisitionJob READY",
    "B4b": "crash after READY itself is committed, before the success envelopes are written",
    "B5": "crash after READY and the success envelopes commit, before the answer returns",
}

#: the exit code used when the environment arms a boundary: 128 + SIGKILL, so nobody reading a
#: dead process can mistake the crash for a clean shutdown.
CRASH_EXIT_CODE = 137


class CrashInjected(BaseException):
    """The process would have died here.  Carries the boundary name, never a path."""

    def __init__(self, boundary: str, site: str):
        super().__init__(f"CRASH_INJECTED[{boundary}]@{site}")
        self.boundary = boundary
        self.site = site

    def to_dict(self) -> dict:
        return {"boundary": self.boundary, "site": self.site}


_ARMED: set[str] = set()
#: bounded on purpose: a long-lived server walks these points on every handoff, and an
#: unbounded list here is a slow leak charged to whoever leaves the product running.
_HITS: "collections.deque[tuple[str, str]]" = collections.deque(maxlen=256)


def arm(*boundaries: str) -> None:
    """Fire each named boundary the next time it is reached (once each)."""
    for boundary in boundaries:
        if boundary not in BOUNDARIES:
            raise ValueError(f"UNKNOWN_CRASH_BOUNDARY:{boundary}")
        _ARMED.add(boundary)


def disarm(*boundaries: str) -> None:
    for boundary in (boundaries or BOUNDARIES):
        _ARMED.discard(boundary)


def armed() -> tuple[str, ...]:
    return tuple(sorted(_ARMED))


def env_arms(boundary: str) -> bool:
    """Would the environment kill this process at ``boundary``?  Pure, so it can be tested.

    Both variables must name the same thing. The point of exposing the predicate is that a
    test can prove the *single*-knob case does nothing without having to let a second
    :func:`hit` actually terminate the runner.
    """
    return (os.environ.get(ENV) == boundary
            and os.environ.get(ARM_ENV) == ARM_VALUE)


def hits() -> list[tuple[str, str]]:
    """Which boundaries this process actually reached, in order.

    A crash test that cannot show the injection point was *hit* has proved nothing about that
    boundary -- the request may have refused two lines earlier for an unrelated reason, which
    is exactly the "failure caused by an earlier unrelated crash" §15 rules out.
    """
    return list(_HITS)


def drain_hits() -> list[tuple[str, str]]:
    out = list(_HITS)
    _HITS.clear()
    return out


def hit(boundary: str, *, site: str = "") -> None:
    """Record that the code really reached this point, then fire it if someone armed it."""
    fire_in_process = boundary in _ARMED
    fire_for_real = (not fire_in_process) and env_arms(boundary)
    _HITS.append((boundary, site))
    if fire_in_process:
        _ARMED.discard(boundary)
        raise CrashInjected(boundary, site)
    if fire_for_real:
        # armed through the environment: the process dies mid-transaction.
        sys.stderr.write(f"CRASH_BOUNDARY_HIT {boundary} at {site}\n")
        sys.stderr.flush()
        try:
            sys.stdout.flush()
        except Exception:  # noqa: BLE001 -- a dead process may not care about stdout
            pass
        os._exit(CRASH_EXIT_CODE)


__all__ = ["ARM_ENV", "ARM_VALUE", "BOUNDARIES", "CRASH_EXIT_CODE", "ENV", "MEANING",
           "CrashInjected", "arm", "armed", "disarm", "drain_hits", "env_arms", "hit", "hits"]
