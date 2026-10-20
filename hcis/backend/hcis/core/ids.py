"""Deterministic IDs for derived objects.

Recomputing the same extraction must reuse the same identifier instead of
accumulating duplicates, so derived rows are keyed by a stable hash of their
inputs while genuinely new generations get a fresh namespace component.
"""
from __future__ import annotations

import uuid
from typing import Any

NAMESPACE = uuid.UUID("6f7a2ec4-7f0b-5a3c-9a3d-2b7f0d4c11aa")


def det_id(*parts: Any) -> str:
    joined = "|".join("" if p is None else str(p) for p in parts)
    return str(uuid.uuid5(NAMESPACE, joined))


def rand_id() -> str:
    return str(uuid.uuid4())
