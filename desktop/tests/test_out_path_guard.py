# -*- coding: utf-8 -*-
"""d12_measure 的落点守卫（resolve_out_path / is_pass_verdict）定向测试。

为什么要有这一组：本轮真发生了一次 —— 在位信封的 verdict 是 `D1_2_NOT_PASS`，
而守卫用 `endswith("_PASS")` 判"这是通过的信封"，于是红轮次被当成绿轮次拦下，
并在本轮信封里写下 `prior_passed_envelope_preserved` 这句关于自己的假话。
所以这里两侧都要测：绿的必须被保护，红的必须被如实认成红的。
"""
from __future__ import annotations

import json
import pathlib
import sys

import pytest

D1 = pathlib.Path(__file__).resolve().parents[1] / "d1"
sys.path.insert(0, str(D1))

import d12_measure as m  # noqa: E402


# ---------------------------------------------------------------- is_pass_verdict

@pytest.mark.parametrize("verdict", ["D1_2_PASS", "D1_3_CLOSURE_PASS"])
def test_real_pass_verdicts_are_recognised(verdict):
    assert m.is_pass_verdict(verdict) is True


@pytest.mark.parametrize("verdict", ["D1_2_NOT_PASS", "D1_3_CLOSURE_NOT_PASS"])
def test_not_pass_verdicts_are_not_recognised_as_pass(verdict):
    # 这一条就是本轮那条缺陷的可执行形式：NOT_PASS 也以 _PASS 结尾。
    assert m.is_pass_verdict(verdict) is False


@pytest.mark.parametrize("verdict", ["", "PARTIAL", "D1_2_INCOMPLETE", "PASS"])
def test_other_shapes_are_not_pass(verdict):
    assert m.is_pass_verdict(verdict) is False


# ---------------------------------------------------------------- resolve_out_path

def write_envelope(path: pathlib.Path, run_id: str, verdict: str) -> bytes:
    payload = json.dumps({"run_id": run_id, "verdict": verdict, "marker": run_id},
                         ensure_ascii=False, indent=1) + "\n"
    path.write_text(payload, encoding="utf-8", newline="\n")
    return path.read_bytes()


@pytest.fixture
def canonical(tmp_path, monkeypatch):
    out = tmp_path / "D1_2_MEASUREMENT.json"
    monkeypatch.setattr(m, "OUT", out)
    return out


def envelope(run_id: str, *, partial: bool = False) -> dict:
    return {"run_id": run_id, "partial_run": partial}


def test_incumbent_pass_is_never_overwritten(canonical):
    before = write_envelope(canonical, "OLD_PASS_RUN", "D1_2_PASS")
    env = envelope("NEW_RUN")
    target = m.resolve_out_path(str(canonical), env)

    assert target != canonical, "绿的在位信封被本轮顶掉了"
    assert canonical.read_bytes() == before, "在位信封的字节变了"
    assert env["prior_envelope_at_target"]["was_a_pass_verdict"] is True
    assert "REFUSING_TO_OVERWRITE_PASSED_ENVELOPE" in env["output_redirected_because"]
    assert env["out_path"] == str(target)


def test_incumbent_not_pass_is_archived_and_canonical_reclaimed(canonical):
    before = write_envelope(canonical, "OLD_RED_RUN", "D1_2_NOT_PASS")
    env = envelope("NEW_RUN")
    target = m.resolve_out_path(str(canonical), env)

    assert target == canonical, "完整的一轮没能拿回权威路径"
    archive = canonical.with_name("D1_2_MEASUREMENT_rejected_OLD_RED_RUN.json")
    assert archive.read_bytes() == before, "红轮次没有按字节留档"
    prior = env["prior_envelope_at_target"]
    assert prior["was_a_pass_verdict"] is False
    assert prior["verdict"] == "D1_2_NOT_PASS"
    assert prior["preserved_to"] == str(archive)
    assert prior["preserved_sha256"]
    assert "PRIOR_NOT_PASS_ROUND_ARCHIVED_CANONICAL_RECLAIMED" in env["output_redirected_because"]


def test_partial_run_never_reclaims_canonical_even_over_a_red(canonical):
    before = write_envelope(canonical, "OLD_RED_RUN", "D1_2_NOT_PASS")
    env = envelope("NEW_RUN", partial=True)
    target = m.resolve_out_path(str(canonical), env)

    assert target != canonical
    assert "_partial_NEW_RUN" in target.name
    assert canonical.read_bytes() == before
    assert not canonical.with_name("D1_2_MEASUREMENT_rejected_OLD_RED_RUN.json").exists(), \
        "子集跑把红轮次归档掉了，等于用半个测量接管权威路径"
    assert "PARTIAL_RUN_MUST_NOT_OVERWRITE_CANONICAL_ENVELOPE" in env["output_redirected_because"]


def test_same_run_id_keeps_its_own_path(canonical):
    write_envelope(canonical, "SAME_RUN", "D1_2_NOT_PASS")
    env = envelope("SAME_RUN")
    target = m.resolve_out_path(str(canonical), env)
    assert target == canonical
    assert "prior_envelope_at_target" not in env


def test_archive_collision_is_refused_not_overwritten(canonical):
    write_envelope(canonical, "OLD_RED_RUN", "D1_2_NOT_PASS")
    archive = canonical.with_name("D1_2_MEASUREMENT_rejected_OLD_RED_RUN.json")
    archive.write_text("上一份归档", encoding="utf-8")
    with pytest.raises(RuntimeError, match="REFUSED_ARCHIVE_COLLISION"):
        m.resolve_out_path(str(canonical), envelope("NEW_RUN"))


def test_non_canonical_target_with_a_foreign_run_is_not_touched(tmp_path, monkeypatch):
    monkeypatch.setattr(m, "OUT", tmp_path / "D1_2_MEASUREMENT.json")
    other = tmp_path / "somewhere_else.json"
    before = write_envelope(other, "OLD_RED_RUN", "D1_2_NOT_PASS")
    env = envelope("NEW_RUN")
    target = m.resolve_out_path(str(other), env)

    assert target != other
    assert other.read_bytes() == before
    assert "REFUSING_TO_OVERWRITE_A_DIFFERENT_RUN" in env["output_redirected_because"]


def test_absent_target_writes_straight_through(canonical):
    env = envelope("FIRST_RUN")
    target = m.resolve_out_path(str(canonical), env)
    assert target == canonical
    assert "output_redirected_because" not in env


def test_unreadable_incumbent_is_an_error_not_a_silent_overwrite(canonical):
    canonical.write_text("这不是 JSON", encoding="utf-8")
    with pytest.raises(RuntimeError, match="OUT_UNREADABLE"):
        m.resolve_out_path(str(canonical), envelope("NEW_RUN"))
