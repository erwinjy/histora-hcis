"""The live-suite checkpoint selection rule, tested without a GPU.

Regression lock for the one case that failed in a full run and passed in isolation:
a live Ollama test picked its model by name order and got an 18GB checkpoint, which the
runner cannot load while the preceding live tests still hold VRAM on this 16GB card.
The inventory below is the measured content of ``/api/tags`` on 2026-10-08, with the
capability flags exactly as ``OllamaProvider`` maps them.
"""
from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
from live_model_selection import (LIVE_SIZE_BUDGET, affordable, reasoning_model,  # noqa: E402
                                 require_server_served, strongest_text_model, switch_pair)

from hcis.domain.models import ModelCall  # noqa: E402

TEXT_VISION = ["completion", "vision"]
TEXT_TOOLS_THINKING = ["completion", "tools", "thinking"]


def _row(model_id: str, size_bytes: int, flags: list[str]) -> dict:
    capabilities = {"text": "completion" in flags or "text" in flags,
                    "vision": "vision" in flags,
                    "structured_output": True, "json_schema": True,
                    "tools": "tools" in flags,
                    "embeddings": "embedding" in flags or "embeddings" in flags,
                    "reasoning": "thinking" in flags}
    return {"model_id": model_id, "size_bytes": size_bytes, "capabilities": capabilities,
            "model_profile_id": f"profile-{model_id}"}


MEASURED_INVENTORY = [
    _row("orcarouter/Qwen3.8-27B-Uncensored:q4_K_M", 17741860746, TEXT_TOOLS_THINKING + ["vision"]),
    _row("qwen3.8:27b", 17741872154, TEXT_TOOLS_THINKING + ["vision"]),
    _row("moondream:latest", 1738451197, TEXT_VISION),
    _row("smtek/Qwen3.8-27B:Q3_K_XL-16gb", 13441060291, TEXT_TOOLS_THINKING),
    _row("qwen3:8b", 5225388164, TEXT_TOOLS_THINKING),
]


def test_the_name_ordered_pick_is_the_checkpoint_that_crashes_the_runner():
    """Why the rule exists: the old selection really did land on 17.7GB here."""
    by_name = sorted(MEASURED_INVENTORY, key=lambda r: r["model_id"])
    first_reasoning = next(r for r in by_name if r["capabilities"]["reasoning"])
    assert first_reasoning["model_id"] == "orcarouter/Qwen3.8-27B-Uncensored:q4_K_M"
    assert first_reasoning["size_bytes"] > LIVE_SIZE_BUDGET


def test_affordable_excludes_every_checkpoint_the_gpu_cannot_hold_alongside_others():
    kept = affordable(MEASURED_INVENTORY)
    assert sorted(r["model_id"] for r in kept) == ["moondream:latest", "qwen3:8b"]
    assert all(r["size_bytes"] <= LIVE_SIZE_BUDGET for r in kept)


def test_reasoning_pick_is_the_smallest_thinking_checkpoint_not_the_first_named():
    choice = reasoning_model(MEASURED_INVENTORY)
    assert choice["model_id"] == "qwen3:8b"
    assert choice["capabilities"]["reasoning"] is True


def test_switch_pair_returns_two_distinct_affordable_checkpoints():
    small, large = switch_pair(MEASURED_INVENTORY)
    assert small["model_profile_id"] != large["model_profile_id"]
    assert small["size_bytes"] < large["size_bytes"]
    assert {small["model_id"], large["model_id"]} == {"moondream:latest", "qwen3:8b"}


def test_strongest_text_model_stays_inside_the_budget():
    assert strongest_text_model(MEASURED_INVENTORY)["model_id"] == "qwen3:8b"


def test_a_server_without_an_affordable_reasoning_checkpoint_reports_blocked():
    """The rule must refuse rather than fall back to a checkpoint it cannot load."""
    without_thinking = [r for r in MEASURED_INVENTORY if not r["capabilities"]["reasoning"]]
    with pytest.raises(pytest.skip.Exception) as caught:
        reasoning_model(without_thinking)
    assert "BLOCKED_EXTERNAL" in str(caught.value)

    over_budget = [_row("only-thinking:big", 20_000_000_000, TEXT_TOOLS_THINKING)]
    with pytest.raises(pytest.skip.Exception):
        reasoning_model(over_budget)


def test_a_single_affordable_checkpoint_cannot_satisfy_the_switch_test():
    one = [MEASURED_INVENTORY[4]]
    with pytest.raises(pytest.skip.Exception) as caught:
        switch_pair(one)
    assert "BLOCKED_EXTERNAL" in str(caught.value)


# --------------------------------------------------------------------- server guard
def _result(reason: str | None, error_code: str | None):
    attempt = SimpleNamespace(reason=reason, error_code=error_code)
    return SimpleNamespace(attempts=[attempt])


def _ledger(session, status: str) -> None:
    session.add(ModelCall(id=f"call-{status}", task_class="document_metadata", provider_id="p",
                          model_profile_id="m", status=status, metadata_json={}))
    session.commit()


def test_a_served_request_is_not_blocked_even_when_the_answer_was_empty(session):
    """Two-sided: the guard must not fire on the outcome the gateway is judged on."""
    _ledger(session, "EMPTY_OUTPUT")
    require_server_served(session, _result("EMPTY_OUTPUT", None))
    require_server_served(session, _result(None, None))


def test_a_non_server_provider_error_stays_a_test_failure(session):
    """An auth/config error is ours to fix, so the guard must not excuse it."""
    _ledger(session, "AUTH_ERROR")
    require_server_served(session, _result("PROVIDER_ERROR", "AUTH_ERROR"))  # returns, no skip


def test_a_crashed_runner_is_labelled_blocked_and_not_passed(session):
    _ledger(session, "HTTP_ERROR")
    with pytest.raises(pytest.skip.Exception) as caught:
        require_server_served(session, _result("PROVIDER_ERROR", "HTTP_ERROR"))
    message = str(caught.value)
    assert "BLOCKED_EXTERNAL" in message and "HTTP_ERROR" in message


def test_a_provider_failure_that_reached_no_ledger_is_a_defect_not_a_skip(session):
    """The excuse only applies when the accounting still worked."""
    with pytest.raises(AssertionError) as caught:
        require_server_served(session, _result("PROVIDER_ERROR", "PROVIDER_TIMEOUT"))
    assert "usage ledger" in str(caught.value)
