# -*- coding: utf-8 -*-
"""p4 生命周期腿的量具标定（RC1-D13-INS-53 的回归电池）。

量具的判据必须能被两侧证明：正例放行 + 每个字段单独毒化后必须变红。
这里只测**量具函数**，不启动产品；产品侧的真窗口读数由权威轮负责。

覆盖的是三次被实测抓到的量具缺陷：
* 收尾行读的是关窗前的日志（那行是 uvicorn 停下之后才印的）⇒ `parse_backend_closure`
  的三态与"取最后一条"；
* "杀了外壳 ⇒ 下一轮必弹屏"是假期望（后端父进程监视会正常收尾）⇒ `transition_verdict`
  的义务由**启动那一刻的 WAL 字节**派生，两个方向都测；
* `record = dict(record)` 让恢复轮之后读的是副本（第 5 轮退出码/端口释放恒 None）⇒
  `rebind_after_recovery` 必须写回同一个对象。
"""
from __future__ import annotations

import importlib.util
import hashlib
import json
import os
import pathlib
import shutil
import sys
import unittest
import uuid

ROOT = pathlib.Path("D:/Project/历史知识库")
DESKTOP = ROOT / "desktop"
BASE = ROOT / "temp" / "d12-p4-instrument-tests"

if str(DESKTOP / "d1") not in sys.path:
    sys.path.insert(0, str(DESKTOP / "d1"))


def _load(name: str, path: pathlib.Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


d12 = _load("d12_measure_under_test", DESKTOP / "d1" / "d12_measure.py")
regress = _load("d13r_wal_regressions_under_test",
                DESKTOP / "d1" / "d13r_wal_regressions.py")


CLOSURE_TRUE = ("[2026-10-24 10:00:00] [HCIS] 关闭收尾 = CHECKPOINTED · 判定 TRUNCATED"
                " · 收尾完成=True · 这一步不是恢复的替代品")
STEP_TRUE = "检查点 PASSIVE：busy=0 log=12 checkpointed=12 executed=True"
STEP_TRUNCATE = "检查点 TRUNCATE：busy=0 log=0 checkpointed=0 executed=True"


class TempDirTest(unittest.TestCase):
    def setUp(self) -> None:
        BASE.mkdir(parents=True, exist_ok=True)
        self.dir = BASE / f"{self._testMethodName}-{os.getpid()}-{uuid.uuid4().hex[:8]}"
        self.dir.mkdir()

    def tearDown(self) -> None:
        if self.dir.exists():
            shutil.rmtree(self.dir)


class ParseBackendClosure(TempDirTest):
    def test_reported_complete_true_with_steps(self):
        parsed = d12.parse_backend_closure(CLOSURE_TRUE + "\n" + STEP_TRUE + "\n" + STEP_TRUNCATE)
        self.assertTrue(parsed["reported"])
        self.assertEqual(parsed["reason"], "CHECKPOINTED")
        self.assertEqual(parsed["state_at_shutdown"], "TRUNCATED")
        self.assertIs(parsed["complete"], True)
        self.assertEqual(parsed["occurrences"], 1)
        self.assertEqual([s["mode"] for s in parsed["steps"]], ["PASSIVE", "TRUNCATE"])
        self.assertEqual(parsed["steps"][0]["busy"], 0)
        self.assertEqual(parsed["steps"][0]["log_frames"], 12)
        self.assertEqual(parsed["steps"][0]["checkpointed_frames"], 12)
        self.assertIs(parsed["steps"][0]["executed"], True)

    def test_complete_false_is_false_not_missing(self):
        text = CLOSURE_TRUE.replace("收尾完成=True", "收尾完成=False")
        parsed = d12.parse_backend_closure(text)
        self.assertTrue(parsed["reported"])
        self.assertIs(parsed["complete"], False)

    def test_verdict_none_stays_none(self):
        text = CLOSURE_TRUE.replace("判定 TRUNCATED", "判定 None")
        parsed = d12.parse_backend_closure(text)
        self.assertIsNone(parsed["state_at_shutdown"])
        self.assertIs(parsed["complete"], True)

    def test_absent_closure_is_not_reported(self):
        for text in ("", "Application startup complete\n", "关闭收尾 = 完成了吗"):
            parsed = d12.parse_backend_closure(text)
            self.assertFalse(parsed["reported"], text)
            self.assertIsNone(parsed["complete"])
            self.assertEqual(parsed["occurrences"], 0)

    def test_last_closure_wins_and_only_its_steps(self):
        text = "\n".join([
            CLOSURE_TRUE, STEP_TRUE,                      # 上一个后端（已退出）
            CLOSURE_TRUE.replace("CHECKPOINTED", "WAL_BUSY")
                        .replace("收尾完成=True", "收尾完成=False"),
            STEP_TRUNCATE,                                # 这一轮关的是它
        ])
        parsed = d12.parse_backend_closure(text)
        self.assertEqual(parsed["occurrences"], 2)
        self.assertEqual(parsed["reason"], "WAL_BUSY")
        self.assertIs(parsed["complete"], False)
        self.assertEqual(len(parsed["steps"]), 1)
        self.assertEqual(parsed["steps"][0]["mode"], "TRUNCATE")

    def test_backend_closure_reports_missing_log(self):
        row = d12.backend_closure(self.dir, 424242)
        self.assertFalse(row["log_present"])
        self.assertFalse(row["reported"])
        self.assertIsNone(row["complete"])
        self.assertTrue(row["log_path"].endswith("backend-424242.log"))

    def test_backend_closure_reads_the_given_log(self):
        target = d12.backend_log_for(self.dir, 7)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(CLOSURE_TRUE + "\n" + STEP_TRUE + "\n", encoding="utf-8")
        row = d12.backend_closure(self.dir, 7)
        self.assertTrue(row["log_present"])
        self.assertIs(row["complete"], True)
        self.assertEqual(row["steps"][0]["mode"], "PASSIVE")


class StopObligation(unittest.TestCase):
    def test_proven_only_when_complete_and_runtime_gone(self):
        stop = d12.stop_obligation({"complete": True}, True)
        self.assertIs(stop["stop_proven_clean"], True)
        self.assertIs(stop["recovery_obligation"], False)

    def test_every_incomplete_combination_is_unproven(self):
        cases = [
            ({"complete": False}, True),
            ({"complete": None}, True),
            ({}, True),
            ({}, None),
            ({"complete": True}, False),
            ({"complete": True}, None),
            (None, True),
        ]
        for closure, exited in cases:
            with self.subTest(closure=closure, exited=exited):
                stop = d12.stop_obligation(closure, exited)
                self.assertIs(stop["stop_proven_clean"], False)
                self.assertIs(stop["recovery_obligation"], True)


def _previous(**over):
    base = {"index": 1, "close_mode": "wm_close",
            "stop": {"stop_proven_clean": True}, "owned_runtime_exited": True}
    base.update(over)
    return base


def _current(wal_class="NO_PENDING", offered=False, clicked=False, port_after=None,
             healthy=True, index=2, **over):
    base = {"index": index,
            "launch_wal": {"class": wal_class, "bytes": 0 if wal_class == "NO_PENDING" else 40},
            "recovery_turn": {"offered": offered, "clicked_ok": clicked,
                              "port_after": port_after},
            "health_200": healthy}
    base.update(over)
    return base


class TransitionVerdict(unittest.TestCase):
    def test_previous_runtime_alive_is_ungraded_whatever_current_says(self):
        verdict = d12.transition_verdict(_previous(owned_runtime_exited=False),
                                         _current(wal_class="PENDING", offered=True,
                                                  clicked=True, port_after=5555))
        self.assertIs(verdict["graded"], False)
        self.assertIs(verdict["ok"], False)
        self.assertEqual(verdict["rule"], "PREVIOUS_RUNTIME_STILL_ALIVE")

    def test_pending_wal_requires_clicked_authorized_recovery(self):
        good = d12.transition_verdict(_previous(),
                                      _current(wal_class="PENDING", offered=True,
                                               clicked=True, port_after=5555))
        self.assertIs(good["graded"], True)
        self.assertIs(good["ok"], True)
        self.assertEqual(good["rule"], "PENDING_WAL_REQUIRES_AUTHORIZED_RECOVERY")

        mutations = {
            "no_screen": dict(offered=False),
            "not_clicked": dict(clicked=False),
            "no_port_after": dict(port_after=None),
        }
        for label, change in mutations.items():
            kwargs = {"wal_class": "PENDING", "offered": True, "clicked": True,
                      "port_after": 5555}
            kwargs.update(change)
            with self.subTest(label):
                verdict = d12.transition_verdict(_previous(), _current(**kwargs))
                self.assertIs(verdict["graded"], True)
                self.assertIs(verdict["ok"], False)
        unhealthy = d12.transition_verdict(_previous(),
                                           _current(wal_class="PENDING", offered=True,
                                                    clicked=True, port_after=5555,
                                                    healthy=False))
        self.assertIs(unhealthy["ok"], False)

    def test_no_pending_wal_forbids_the_screen(self):
        good = d12.transition_verdict(_previous(), _current(wal_class="NO_PENDING"))
        self.assertIs(good["graded"], True)
        self.assertIs(good["ok"], True)
        self.assertEqual(good["rule"], "NO_PENDING_WAL_PLAIN_START")
        bad_screen = d12.transition_verdict(_previous(), _current(wal_class="NO_PENDING",
                                                                  offered=True))
        self.assertIs(bad_screen["ok"], False)
        unhealthy = d12.transition_verdict(_previous(), _current(wal_class="NO_PENDING",
                                                                 healthy=False))
        self.assertIs(unhealthy["ok"], False)

    def test_ambiguous_or_missing_wal_state_is_ungraded(self):
        for wal_class in ("AMBIGUOUS", "UNREADABLE", None):
            with self.subTest(wal_class=wal_class):
                verdict = d12.transition_verdict(_previous(), _current(wal_class=wal_class,
                                                                       healthy=True))
                self.assertIs(verdict["graded"], False)
                self.assertIs(verdict["ok"], False)
        missing = d12.transition_verdict(_previous(), {"index": 2, "health_200": True})
        self.assertIs(missing["graded"], False)
        self.assertEqual(missing["rule"], "WAL_STATE_UNKNOWN")


class WalState(TempDirTest):
    def test_absent_and_empty_mean_no_pending(self):
        absent = d12.wal_state(self.dir / "hcis.db-wal")
        self.assertEqual((absent["present"], absent["class"]), (False, "NO_PENDING"))
        path = self.dir / "empty.db-wal"
        path.write_bytes(b"")
        empty = d12.wal_state(path)
        self.assertEqual((empty["present"], empty["bytes"], empty["class"]),
                         (True, 0, "NO_PENDING"))

    def test_frames_beyond_header_mean_pending(self):
        path = self.dir / "frames.db-wal"
        path.write_bytes(b"\0" * (d12.WAL_HEADER_BYTES + 1))
        self.assertEqual(d12.wal_state(path)["class"], "PENDING")

    def test_header_only_or_partial_is_ambiguous(self):
        for size in (1, d12.WAL_HEADER_BYTES):
            path = self.dir / f"short-{size}.db-wal"
            path.write_bytes(b"\0" * size)
            with self.subTest(size=size):
                self.assertEqual(d12.wal_state(path)["class"], "AMBIGUOUS")

    def test_stat_failure_fails_closed(self):
        class Unreadable:
            def stat(self):
                raise PermissionError("denied")

            def __str__(self):
                return "unreadable.db-wal"

        row = d12.wal_state(Unreadable())
        self.assertEqual(row["class"], "UNREADABLE")
        self.assertIsNone(row["present"])


class WorkspaceDatabase(TempDirTest):
    def test_marker_path_wins_then_product_default(self):
        (self.dir / "workspace.json").write_text(json.dumps(
            {"database_relative_or_absolute_path": r"D:\somewhere\custom.db"}),
            encoding="utf-8")
        self.assertEqual(str(d12.workspace_database(self.dir)), r"D:\somewhere\custom.db")

        other = self.dir / "plain"
        other.mkdir()
        (other / "workspace.json").write_text(json.dumps({"workspace_id": "x"}), encoding="utf-8")
        self.assertEqual(d12.workspace_database(other),
                         other / "database" / "hcis.db")

        broken = self.dir / "broken"
        broken.mkdir()
        (broken / "workspace.json").write_text("{not json", encoding="utf-8")
        self.assertEqual(d12.workspace_database(broken), broken / "database" / "hcis.db")


class PortPayload(TempDirTest):
    def _write(self, pid: int, payload: dict):
        path = d12.port_file_for(self.dir, pid)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(payload), encoding="utf-8")
        return path

    def test_fresh_requires_a_port_and_a_new_nonce(self):
        path = self._write(9, {"port": 5000, "owner_nonce": "old"})
        self.assertIsNotNone(d12.fresh_port_payload(self.dir, 9, None))
        self.assertIsNone(d12.fresh_port_payload(self.dir, 9, "old"))
        self.assertIsNotNone(d12.fresh_port_payload(self.dir, 9, "older"))
        path.write_text(json.dumps({"owner_nonce": "new"}), encoding="utf-8")
        self.assertIsNone(d12.fresh_port_payload(self.dir, 9, "old"))
        path.unlink()
        self.assertIsNone(d12.fresh_port_payload(self.dir, 9, "old"))


class RunStub:
    def __init__(self, runtime_dir: pathlib.Path, pid: int, record: dict):
        self.runtime_dir = runtime_dir
        self.handle = type("Handle", (), {"pid": pid})()
        self.record = record


class RebindAfterRecovery(TempDirTest):
    def test_updates_the_same_record_object(self):
        record = {"port": 1000, "nonce": "old", "health_probe": {"status": 200},
                  "port_file_payload": None}
        run = RunStub(self.dir, 33, record)
        path = d12.port_file_for(self.dir, 33)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"port": 2000, "owner_nonce": "new", "python_pid": 8080,
                                    "workspace_action": "kept", "workspace_id": "ws-1"}),
                        encoding="utf-8")
        payload = d12.rebind_after_recovery(run, {"port_after": 2000,
                                                  "health_after": {"status": 200}})
        self.assertEqual(payload["owner_nonce"], "new")
        self.assertIs(run.record, record)             # 不是副本
        self.assertEqual(record["port"], 2000)
        self.assertEqual(record["nonce"], "new")
        self.assertEqual(record["runtime_python_pid"], 8080)
        self.assertTrue(record["recovery_turn_applied"])

    def test_falls_back_to_the_turn_payload_when_file_is_absent(self):
        record = {"port": 1000}
        run = RunStub(self.dir, 44, record)
        turn = {"port_after": 3000, "health_after": {"status": 200},
                "payload_after": {"port": 3000, "owner_nonce": "from-turn",
                                  "workspace_action": "kept"}}
        d12.rebind_after_recovery(run, turn)
        self.assertEqual(record["port"], 3000)
        self.assertEqual(record["port_file"], None)

    def test_stale_port_file_does_not_clobber_the_fresh_turn_reading(self):
        """端口文件仍是上一轮那份（同外壳 PID 重启）时以恢复轮的端口为准，且把这一点记下来。"""
        record = {"port": 1000, "nonce": "old"}
        run = RunStub(self.dir, 55, record)
        path = d12.port_file_for(self.dir, 55)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps({"port": 1000, "owner_nonce": "old"}), encoding="utf-8")
        self.assertIsNone(d12.fresh_port_payload(self.dir, 55, "old"))
        d12.rebind_after_recovery(run, {"port_after": 4000,
                                        "health_after": {"status": 200},
                                        "payload_after": {"port": 4000,
                                                          "owner_nonce": "new"}})
        self.assertEqual(record["port"], 4000)
        self.assertEqual(record["nonce"], "new")
        self.assertIs(record["port_file_matches_payload"], False)


class Ownership(unittest.TestCase):
    SNAPSHOT = [
        {"pid": 10, "name": "Histora.exe"},
        {"pid": 11, "name": "HCIS-Runtime.exe"},
        {"pid": 12, "name": "HCIS-Runtime.exe"},
        {"pid": 13, "name": "msedgewebview2.exe"},
        {"pid": 99, "name": "HCIS-Runtime.exe"},   # 别人的
    ]

    def test_only_self_reported_and_runtime_named_tree_pids(self):
        record = {"port_file_payload": {"python_pid": 11, "bootloader_pid": 12},
                  "owned_tree": [10, 11, 13, 12]}
        owned = d12.runtime_ownership(record, self.SNAPSHOT)
        self.assertEqual(owned["pids"], [11, 12])
        self.assertNotIn(99, owned["pids"])
        self.assertTrue(owned["known"])
        self.assertIn("port_file:python_pid", owned["basis"])

    def test_unknown_when_nothing_identifies_a_runtime(self):
        owned = d12.runtime_ownership({"port_file_payload": None, "owned_tree": [10, 13]},
                                      self.SNAPSHOT)
        self.assertEqual(owned["pids"], [])
        self.assertFalse(owned["known"])
        self.assertEqual(d12.alive_owned_runtime(owned, self.SNAPSHOT), [])

    def test_alive_owned_filters_by_name(self):
        owned = {"pids": [11, 12, 99], "basis": [], "known": True}
        alive = d12.alive_owned_runtime(owned, self.SNAPSHOT)
        self.assertEqual([row["pid"] for row in alive], [11, 12, 99])
        self.assertEqual(d12.alive_owned_runtime(owned, [{"pid": 11, "name": "other.exe"}]), [])


class InstrumentSourceGuards(unittest.TestCase):
    def test_checks_dict_matches_the_pinned_requirement_list(self):
        derived = regress.p4_checks_from_source(DESKTOP / "d1" / "d12_measure.py")
        self.assertEqual(len(derived), len(set(derived)), "duplicate check names")
        self.assertEqual(set(derived), set(regress.P4_REQUIRED_CHECKS))
        self.assertEqual(len(regress.P4_REQUIRED_CHECKS), 25)

    def test_leg_p4_does_not_rebind_a_copy_of_the_record(self):
        source = (DESKTOP / "d1" / "d12_measure.py").read_text(encoding="utf-8")
        start = source.index("def leg_p4(")
        end = source.index("def os_lineage_matches(", start)
        leg = source[start:end]
        self.assertNotIn("record = dict(record)", leg)
        self.assertIn("rebind_after_recovery(", leg)
        self.assertIn("run.record", leg)

    def test_source_guard_detects_a_renamed_or_added_check(self):
        """对真源码做长度不同的变异：改名或加一条都必须让集合与钉住的要求不等。"""
        source = (DESKTOP / "d1" / "d12_measure.py").read_text(encoding="utf-8")
        start = source.index("def leg_p4(")
        leg = source[start:source.index("def os_lineage_matches(", start)]
        mutations = {
            "renamed": ('"no_runtime_leak_at_end":', '"no_runtime_leak_at_end_v2":'),
            "added": ('"crash_victim_killed": crash.get("victim_killed") is True,',
                      '"crash_victim_killed": crash.get("victim_killed") is True,\n'
                      '        "extra_gate": True,'),
        }
        for label, (old, new) in mutations.items():
            mutated = leg.replace(old, new, 1)
            self.assertNotEqual(mutated, leg, label)
            with self.subTest(label):
                derived = regress.p4_checks_from_source(self._write_leg(mutated))
                self.assertNotEqual(set(derived), set(regress.P4_REQUIRED_CHECKS))

    def test_derivation_refuses_a_source_without_the_dict(self):
        sample = self._write_leg("def leg_p4():\n    return {}\n")
        with self.assertRaises(LookupError):
            regress.p4_checks_from_source(sample)

    def test_derivation_ignores_computed_keys(self):
        sample = self._write_leg(
            "def leg_p4():\n"
            "    checks = {'a': True, NAME: False}\n"
            "    return checks\n")
        self.assertEqual(regress.p4_checks_from_source(sample), ["a"])

    def _write_leg(self, text: str) -> pathlib.Path:
        BASE.mkdir(parents=True, exist_ok=True)
        path = BASE / f"source-{uuid.uuid4().hex[:8]}.py"
        path.write_text(text, encoding="utf-8")
        self.addCleanup(lambda: path.unlink(missing_ok=True))
        return path


class EnvelopeCollision(TempDirTest):
    """PHASE 7 回归信封的落点守卫：子集跑/红轮/绿轮三种在场状态都不许丢旧字节。"""

    def _canonical(self) -> pathlib.Path:
        return self.dir / "D1_3R_WAL_RECOVERY_REGRESSIONS.json"

    def _write(self, doc: dict) -> bytes:
        raw = (json.dumps(doc, ensure_ascii=False, indent=1) + "\n").encode("utf-8")
        self._canonical().write_bytes(raw)
        return raw

    def test_partial_run_never_touches_the_canonical_envelope(self):
        raw = self._write({"run_id": "OLD",
                           "verdict": "D1_3R_WAL_RECOVERY_REGRESSIONS_NOT_PASS"})
        envelope = {"run_id": "NEW", "partial_run": True, "verdict": "whatever"}
        target = regress.resolve_out_path(envelope, self._canonical())
        self.assertNotEqual(target, self._canonical())
        self.assertIn("_partial_NEW", target.name)
        self.assertEqual(self._canonical().read_bytes(), raw)
        self.assertEqual(envelope["output_redirected_because"],
                         "PARTIAL_RUN_MUST_NOT_OVERWRITE_CANONICAL_ENVELOPE")
        self.assertEqual(envelope["canonical_path_declined"], str(self._canonical()))
        regress.boundary.write_text(target, "{}\n")
        self.assertEqual(self._canonical().read_bytes(), raw)

    def test_full_run_archives_a_prior_non_pass_envelope_byte_for_byte(self):
        raw = self._write({"run_id": "OLD",
                           "verdict": "D1_3R_WAL_RECOVERY_REGRESSIONS_NOT_PASS"})
        envelope = {"run_id": "NEW", "partial_run": False, "verdict": "whatever"}
        target = regress.resolve_out_path(envelope, self._canonical())
        self.assertEqual(target, self._canonical())
        prior = envelope["prior_envelope_at_target"]
        archive = pathlib.Path(prior["preserved_to"])
        self.assertEqual(archive.read_bytes(), raw)
        self.assertEqual(prior["preserved_sha256"], hashlib.sha256(raw).hexdigest())
        self.assertIn("_rejected_OLD", archive.name)
        self.assertEqual(envelope["output_redirected_because"],
                         "PRIOR_NOT_PASS_ROUND_ARCHIVED_CANONICAL_RECLAIMED")

    def test_a_passed_envelope_is_never_overwritten(self):
        raw = self._write({"run_id": "WON", "verdict": regress.GREEN})
        envelope = {"run_id": "NEW", "partial_run": False, "verdict": "whatever"}
        target = regress.resolve_out_path(envelope, self._canonical())
        self.assertNotEqual(target, self._canonical())
        self.assertIn("_rerun_NEW", target.name)
        self.assertEqual(self._canonical().read_bytes(), raw)
        self.assertEqual(envelope["output_redirected_because"],
                         "REFUSING_TO_OVERWRITE_PASSED_ENVELOPE")

    def test_a_near_miss_verdict_is_not_mistaken_for_a_pass(self):
        raw = self._write({"run_id": "OLD", "verdict": regress.GREEN + "_EXTRA"})
        envelope = {"run_id": "NEW", "partial_run": False}
        target = regress.resolve_out_path(envelope, self._canonical())
        self.assertEqual(target, self._canonical())
        self.assertIn("_rejected_OLD", envelope["prior_envelope_at_target"]["preserved_to"])
        self.assertEqual(self._canonical().read_bytes(), raw)

    def test_archive_collision_is_refused_rather_than_overwritten(self):
        raw = self._write({"run_id": "OLD",
                           "verdict": "D1_3R_WAL_RECOVERY_REGRESSIONS_NOT_PASS"})
        collision = self._canonical().with_name(
            self._canonical().stem + "_rejected_OLD.json")
        collision.write_bytes(b"someone else's bytes\n")
        with self.assertRaises(RuntimeError) as caught:
            regress.resolve_out_path({"run_id": "NEW", "partial_run": False},
                                     self._canonical())
        self.assertIn("REFUSED_ARCHIVE_COLLISION", str(caught.exception))
        self.assertEqual(collision.read_bytes(), b"someone else's bytes\n")
        self.assertEqual(self._canonical().read_bytes(), raw)


class ReusedPortDerivation(unittest.TestCase):
    """RC1-D13-INS-55：恢复轮"是否复用旧端口"的派生必须是三态。

    旧写法 `new == old` 在两侧都没有读数时得 True，把"根本没握手"读成"复用了旧端口"；
    消费它的判据要求 `is False`，于是缺测被记成产品红。这里两侧都钉：有读数才下结论，
    缺一端必须回到 None（由判据 fail-closed 处理），不许凭空造肯定结论。
    """

    def test_equal_ports_are_reuse(self):
        self.assertIs(d12.derive_reused_old_port(50001, 50001), True)

    def test_different_ports_are_not_reuse(self):
        self.assertIs(d12.derive_reused_old_port(50002, 50001), False)

    def test_missing_side_is_unknown_not_a_verdict(self):
        for new, old in ((None, 50001), (50001, None), (None, None), (0, 0), ("", "")):
            with self.subTest(new=new, old=old):
                self.assertIsNone(d12.derive_reused_old_port(new, old))


if __name__ == "__main__":
    unittest.main(verbosity=2)
