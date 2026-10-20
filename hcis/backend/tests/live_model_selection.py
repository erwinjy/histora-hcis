"""Which installed checkpoint a live Ollama test is allowed to ask for.

Kept out of any single test file because the rule has to be testable without a GPU:
the live suite reads installed checkpoints from a shared Ollama server, and the model
that gets picked therefore has to be a function of measured sizes, not of the order
the checkpoints happen to sort into.

Measured on this machine (2026-10-08): the GPU is an RTX 5070 Ti with 16,303 MiB
(nvidia-smi), and the installation holds three 13-18GB checkpoints next to a 5.2GB and
a 1.7GB one. Asking Ollama for an 18GB checkpoint while another checkpoint still holds
VRAM kills the runner during warmup — ``CUDA error: shared object initialization
failed`` at ``ggml_cuda_flash_attn_ext_mma_f16_case`` — Ollama answers HTTP 500, and the
gateway records PROVIDER_ERROR. That is what made one live case fail in a full run and
pass in isolation: the preceding cases decide how much VRAM is left.
"""
from __future__ import annotations

import pytest
from sqlalchemy import select

from hcis.domain.models import ModelCall

# the largest checkpoint the live suite will load; comfortably inside one 16GB card even
# when another checkpoint is still resident
LIVE_SIZE_BUDGET = 8e9

# provider codes that mean "the external server could not serve this", as opposed to
# "the answer was unusable" — the second kind is behaviour the gateway is tested on
SERVER_FAILURE_CODES = frozenset({"HTTP_ERROR", "PROVIDER_UNREACHABLE", "PROVIDER_TIMEOUT",
                                  "BAD_PROVIDER_JSON"})


def _size(row: dict) -> float:
    return float(row.get("size_bytes") or 0)


def _text(row: dict) -> bool:
    return bool((row.get("capabilities") or {}).get("text"))


def _reasoning(row: dict) -> bool:
    return bool((row.get("capabilities") or {}).get("reasoning"))


def affordable(rows: list[dict]) -> list[dict]:
    """Text-capable checkpoints inside the measured GPU budget."""
    return [row for row in rows if _text(row) and _size(row) <= LIVE_SIZE_BUDGET]


def reasoning_model(rows: list[dict]) -> dict:
    """The smallest reasoning checkpoint that fits.

    Selecting by name would take a 17.7GB checkpoint on this installation, which is the
    condition the runner crashes under.
    """
    candidates = sorted((row for row in affordable(rows) if _reasoning(row)), key=_size)
    if not candidates:
        pytest.skip("BLOCKED_EXTERNAL: no reasoning checkpoint within the live size budget")
    return candidates[0]


def switch_pair(rows: list[dict]) -> tuple[dict, dict]:
    """Two distinct affordable checkpoints, ordered by size."""
    ordered = sorted(affordable(rows), key=_size)
    if len(ordered) < 2:
        pytest.skip("BLOCKED_EXTERNAL: fewer than two affordable checkpoints to switch between")
    return ordered[0], ordered[-1]


def strongest_text_model(rows: list[dict]) -> dict:
    """The largest affordable text checkpoint — big enough to follow a JSON schema."""
    candidates = affordable(rows)
    if not candidates:
        pytest.skip("BLOCKED_EXTERNAL: no text checkpoint within the live size budget")
    return sorted(candidates, key=_size)[-1]


def require_server_served(session, result) -> None:
    """Report a broken external server as blocked: never as a pass, never as a flake.

    An unserverd request says nothing about how the gateway accounts for an empty
    completion, so it is labelled. The accounting that *is* under test still has to be
    true: the provider failure must be in the usage ledger, and if it is not, that is a
    product defect and this raises instead of skipping.
    """
    attempt = result.attempts[0]
    if attempt.reason != "PROVIDER_ERROR" or (attempt.error_code or "") not in SERVER_FAILURE_CODES:
        return
    recorded = session.scalars(select(ModelCall).where(
        ModelCall.status == attempt.error_code)).all()
    assert recorded, (f"the provider failed with {attempt.error_code} but nothing was "
                      f"recorded in the usage ledger")
    pytest.skip(f"BLOCKED_EXTERNAL: Ollama could not serve the request "
                f"(code={attempt.error_code}, ledger rows={len(recorded)})")
