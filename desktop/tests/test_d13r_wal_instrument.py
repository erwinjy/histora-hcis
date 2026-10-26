# -*- coding: utf-8 -*-
"""D1-3R WAL 恢复**量具自己**的双向标定（RC1-D13-INS-37/38/39 的回归电池）。

这里量的不是产品，是量具：判据里每一个"没往根外写""原始读数先落盘""检查点真实结果列"
都必须既能被真读数放行、又能被毒化的读数挡下。Owner 的指令点名要标定
"空集合通过、硬编码成功、复用旧信封、无法归因的窗口见证"这四类假信号 ——
本文件管前三类里属于这个电池的部分（第四类在 d13r_wal_recovery 的窗口腿里量）。

规则：任何一条只测正例的检查都算不上检查，所以每条都有反例；
反例一律改变字节内容（不靠 mtime 巧合），并同时断言"缺键"和"坏值"两种红。
"""
from __future__ import annotations

import ast
import collections
import importlib.util
import json
import os
import pathlib
import re
import shutil
import sys
import unittest

ROOT = pathlib.Path("D:/Project/历史知识库")
DESKTOP = ROOT / "desktop"
BATTERY = DESKTOP / "d1" / "d13r_wal_recovery.py"
WORK = ROOT / "temp" / "d13r" / ("wal-instrument-" + pathlib.Path(__file__).name)
ROUND3 = DESKTOP / "d1" / "D1_3R_WAL_RECOVERY_D13RW20261023T051843Z.raw-measurements.json"

sys.path.insert(0, str(DESKTOP / "d1"))
_spec = importlib.util.spec_from_file_location("d13r_wal_instrument", BATTERY)
instrument = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(instrument)

D1_DIR = DESKTOP / "d1"
STALE_ROUNDS = (ROUND3,
                 D1_DIR / "D1_3R_WAL_RECOVERY_D13RW20261023T061447Z.raw-measurements.json")


def resolve_instrument_round(directory: pathlib.Path = D1_DIR) -> tuple:
    """只认"由当前这一版量具量出来的那一轮"，并把每一份候选为什么被拒一起带出来。

    这不是便利，是纪律：判据换了行形状之后，旧轮的读数不是这一把尺量过的东西。
    选不上就说选不上（selected=None + 被拒清单），不许因为"目录里有信封"就当有证据。
    """
    current = instrument.sha(BATTERY)
    report = {"current_instrument_sha256": current, "candidates": [],
              "rejected_stale": [], "rejected_partial": [], "unreadable": [], "selected": None}
    chosen = None
    for path in sorted(directory.glob("D1_3R_WAL_RECOVERY_D13RW*.raw-measurements.json")):
        tag = path.stem.replace("D1_3R_WAL_RECOVERY_", "").replace(".raw-measurements", "")
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            report["candidates"].append({"run": tag, "error": type(exc).__name__})
            report["unreadable"].append(tag)
            continue
        recorded = (payload.get("measured_on") or {}).get("instrument_source_sha256")
        row = {"run": payload.get("run_id") or tag, "recorded_instrument_sha256": recorded}
        report["candidates"].append(row)
        if payload.get("partial_run") or payload.get("dry_run"):
            # 单腿探针与全轮用的是同一版量具，光比哈希会把"只跑了 I"当成可以派生判据的一轮。
            row["reason"] = "PARTIAL_OR_DRY_RUN"
            report["rejected_partial"].append(row["run"])
            continue
        if recorded and recorded == current:
            row["selected"] = True
            if chosen is None or path.stat().st_mtime_ns > chosen.stat().st_mtime_ns:
                chosen = path
        else:
            row["reason"] = "INSTRUMENT_SOURCE_STALE"
            report["rejected_stale"].append(row["run"])
    report["selected"] = str(chosen) if chosen is not None else None
    return chosen, report


ROUND_REF, ROUND_SELECTION = resolve_instrument_round()


def fresh(name: str) -> pathlib.Path:
    directory = WORK / name
    if directory.exists():
        shutil.rmtree(directory)
    directory.mkdir(parents=True)
    return directory


RECOVERY_LINE = (
    "[HCIS] WAL 恢复 = DATABASE_RECOVERY_COMPLETE · RECOVERY_VALIDATED · "
    "回滚证据 = D:\\Project\\历史知识库\\runtime\\wal-recovery-1 · "
    "检查点(副本) busy=0 log=2 checkpointed=2 complete=True · "
    "检查点(活动) busy=0 log=0 checkpointed=0 complete=True · "
    "完整性 副本=ok 活动=ok · "
    "帧数 结构=2 SQLite接受=2 · 活动库记录 前=9 张表/合计 5579 后=9 张表/合计 5579")
CLOSURE_LINES = (
    "[HCIS] 关闭收尾 = CHECKPOINTED · 判定 DATABASE_WAL_RECOVERY_REQUIRED · 收尾完成=True · "
    "这一步不是恢复的替代品",
    "[HCIS]   检查点 PASSIVE：busy=0 log=3 checkpointed=3 executed=True",
    "[HCIS]   检查点 TRUNCATE：busy=0 log=0 checkpointed=0 executed=True")
PREFLIGHT_LINE = "[HCIS] 兼容性预检 = COMPATIBLE · 库 = D:\\Project\\历史知识库\\x\\hcis.db"
REFUSED_CLOSURE_LINE = (
    "[HCIS] 关闭收尾 = NOT_QUIESCED · 判定 DATABASE_WAL_RECOVERY_REQUIRED · 收尾完成=False · "
    "这一步不是恢复的替代品")


def sidecar(path: pathlib.Path, *, readable: bool = True, present: bool = True) -> dict:
    row = {"path": str(path), "present": present, "size": 10 if present else None,
           "sha256": "abc123" if (present and readable) else None}
    if not readable:
        row["unreadable"] = "PermissionError: denied"
    return row


def facts_pair(root: pathlib.Path, *, readable=True, marker_readable=True,
               workspace_id="ws-0a1b2c3d4e", table_count=9, changed=False,
               sentinel_value=None, wal_settled=False) -> dict:
    def facts(side: str) -> dict:
        db = root / side / "hcis.db"
        return {
            "storage_root": str(root / side),
            "sidecars": {"db": sidecar(db, readable=readable),
                         "wal": sidecar(pathlib.Path(str(db) + "-wal"), readable=readable),
                         "shm": sidecar(pathlib.Path(str(db) + "-shm"), readable=readable)},
            "database": str(db),
            "workspace_root": str(root / side),
            "marker": {"path": str(root / side / "workspace.json"), "present": True,
                       "size": 1261,
                       "sha256": "m1" if marker_readable else None,
                       "workspace_id": workspace_id if marker_readable else None,
                       **({} if marker_readable else {"unreadable": "PermissionError: denied"})},
            "pointer": {"path": str(root / side / "app.json"), "present": True, "size": 329,
                        "sha256": "p1", "workspace_root": str(root / side)},
            "inventory": {"read": True, "table_count": table_count, "sentinel_value": None,
                          "workspace_id": workspace_id},
            "tree_listing": {"資料庫/hcis.db": "abc123"}}
    before = facts("a")
    after = json.loads(json.dumps(facts("a")))
    if changed:
        after["sidecars"]["db"]["sha256"] = "changed-db-sha-9f"
    if wal_settled:
        after["sidecars"]["wal"].update({"size": 0, "sha256": "e3b0c442"})
    if sentinel_value is not None:
        after["inventory"]["sentinel_value"] = sentinel_value
    return {"before": before, "after": after}


def screen_reading(code_tag=None):
    """恢复屏在 DOM 里的样子 —— 三条动作的**文字**逐字取自量具的常量，
    这样"按钮顺序换了"会同时弄红量具与这份标定（不是测试自己抄一份文案）。"""
    return {"url": "http://127.0.0.1:0/", "hasBoot": True,
            "bootTitle": instrument.TITLE_CN,
            "explanation": instrument.EXPLANATION_CN,
            "advice": "", "reason": "",
            "codeTag": code_tag if code_tag is not None else instrument.RECOVERY_CODE,
            "actions": [{"id": "wal-authorize", "action": "recover",
                         "text": instrument.ACTIONS_CN[0], "disabled": False},
                        {"id": "wal-details", "action": "details",
                         "text": instrument.ACTIONS_CN[1], "disabled": False},
                        {"id": "wal-cancel", "action": "cancel",
                         "text": instrument.ACTIONS_CN[2], "disabled": False}],
            "appRoot": False, "docTitle": "[HCIS]", "bodyText": ""}


def recovery_evidence_row(root: pathlib.Path, before: dict, name="wal-recovery-1") -> dict:
    """回滚证据那条读数：快照摘要必须对得上"恢复前的原件字节"。"""
    db_name = pathlib.Path(before["sidecars"]["db"]["path"]).name
    return {name: {"dir": str(root / "runtime" / name),
                   "snapshot_sha": {db_name: before["sidecars"]["db"]["sha256"],
                                    db_name + "-wal": before["sidecars"]["wal"]["sha256"]}}}



def window_leg(root: pathlib.Path, *, pair: dict | None = None, **extra) -> dict:
    pair = pair or facts_pair(root)
    # 像素见证必须是一份**真在场、摘要对得上**的文件：判据现在会重算摘要来比，
    # 所以标定夹具不能只写两个布尔（那正是"captured=True 但根本没有图"的那种假信号）。
    (root / "pixel").mkdir(parents=True, exist_ok=True)
    shot = root / "pixel" / ("shot-%d.png" % (len(str(root)) % 97))
    shot.write_bytes(b"\x89PNG\r\n\x1a\n" + str(root).encode("utf-8"))
    leg = {"case": "X", "before": pair["before"], "after": pair["after"],
           # 真实窗口腿现在带的 WebView2 落点与"这一腿的浏览器进程退干净没有"：
           # 标定夹具必须一起带上，否则"根内路径都要在场"那条判据会因为样本没这个键而空转。
           "webview_user_data_folder": str(root / "webview"),
           "webview_folder_inside_authorized_root": True,
           "watched_webview_pids": [4242],
           "webview_exit_wait_seconds": 0.5,
           "webview_children_still_alive_after_wait": [],
           "shell_pid": 4242,
           "outcome_break": {"reason": "NAMED_CODE_ON_WINDOW", "shell_alive": True,
                             "shell_exit_code": None, "titled_windows_for_this_shell": 1,
                             "at": 41.0},
           "shell_stderr": {"captured": True, "path": str(root / "shell-stderr.log"),
                            "bytes": 12, "tail": "[Histora] 正常关闭请求"},
           "screen": {"appeared": False, "confirmed_by_single_read": True, "buttons_in_dom": 0,
                      "reading": {"actions": []}},
           "pixel": {"captured": True, "attributable": True,
                     "png": str(shot), "png_sha256": instrument.sha(shot)},
           "dom_attributed_to_this_instance": True,
           "startup_error_payload": {"code": "WORKSPACE_UNWRITABLE",
                                     "detail": "工作区在 X（workspace_id=ws-0a1b2c3d4e）现在不可写"},
           "final_title_code": "WORKSPACE_PERMISSION_DENIED", "product_ui_seen": False,
           "backend_log_named_lines": [RECOVERY_LINE, PREFLIGHT_LINE] + list(CLOSURE_LINES),
           "recovery_dirs_created_by_this_leg": {},
           "foreign_product_processes_after_close": [], "console_windows": 0}
    leg.update(extra)
    return leg


def spec(**extra) -> dict:
    base = {"expect_screen": False, "expect_code": "WORKSPACE_PERMISSION_DENIED",
            "expect_start": False, "expect_change": False, "expect_recovery": False,
            "expect_records": False, "expect_sentinel": None,
            "workspace_id": "ws-0a1b2c3d4e", "sentinel": "wal_probe"}
    base.update(extra)
    return base


def headless_record(directory: pathlib.Path, **extra) -> dict:
    """无窗口腿（H/I/F2/R）的读数骨架：与真那一轮的字段形状一致。"""
    db = directory / "hcis.db"
    pair = {"db": sidecar(db), "wal": sidecar(pathlib.Path(str(db) + "-wal")),
            "shm": sidecar(pathlib.Path(str(db) + "-shm"))}
    record = {"case": "X_headless", "argv": ["HCIS-Runtime.exe", "--no-browser"],
              "port_file_written": True, "startup_error": None,
              "sidecars_before": json.loads(json.dumps(pair)),
              "sidecars_after": json.loads(json.dumps(pair)),
              "recovery_dirs_created_by_this_leg": {},
              "marker_after": {"workspace_id": "ws-0a1b2c3d4e"},
              "inventory_after": {"read": True, "table_count": 9, "sentinel_value": None},
              "backend_log_named_lines": [RECOVERY_LINE, PREFLIGHT_LINE] + list(CLOSURE_LINES),
              "orphan_product_processes": [], "kill": None, "injection": None,
              "graceful_stop": {"self_exited": True}}
    record.update(extra)
    return record


def rederive_verdict(node: dict) -> dict:
    """PASS 只能由这条腿自己的 checks 全为 True 推出来 —— 与 measure() 同一条规则。
    标定基座必须走这条路，否则"合成的一轮"是在把 verdict 写死。"""
    red = sorted(key for key, value in (node.get("checks") or {}).items() if value is False)
    missing = sorted(key for key, value in (node.get("checks") or {}).items() if value is None)
    node["failed_checks"] = red
    node["unreadable_checks"] = missing
    node["verdict"] = "PASS" if not red and not missing else "FAIL"
    return node


class TestBytesProvablyRead(unittest.TestCase):
    def test_readable_sides_pass_and_unreadable_sides_are_red(self):
        root = fresh("provably")
        good = {"db": sidecar(root / "hcis.db"), "wal": sidecar(root / "hcis.db-wal")}
        self.assertTrue(instrument.bytes_provably_read(good))
        denied = {"db": sidecar(root / "hcis.db", readable=False),
                  "wal": sidecar(root / "hcis.db-wal", readable=False)}
        self.assertFalse(instrument.bytes_provably_read(denied))
        no_hash = {"db": {"path": "x", "present": True, "size": 1, "sha256": None}, "wal": {}}
        self.assertFalse(instrument.bytes_provably_read(no_hash))

    def test_untouched_claim_needs_both_sides_read(self):
        """RC1-D13-INS-37：同一键写两遍，带 provably_read 的那半句被覆盖掉，
        于是"两侧都读不出"也能算"未改动"。现在两侧读不出必须红。"""
        root = fresh("untouched")
        leg = window_leg(root)
        criteria, _ = instrument.checks(leg, spec(expect_change=False))
        self.assertIs(criteria["data_untouched_when_refused"], True)
        self.assertIs(criteria["db_and_wal_bytes_provably_read"], True)
        blind = window_leg(root)
        for side in ("before", "after"):
            for name in ("db", "wal"):
                blind[side]["sidecars"][name] = sidecar(
                    pathlib.Path(str(blind[side]["sidecars"]["db"]["path"])
                                 + ("-wal" if name == "wal" else "")), readable=False)
        criteria, observed = instrument.checks(blind, spec(expect_change=False))
        self.assertIs(criteria["db_and_wal_bytes_provably_read"], False)
        self.assertIs(criteria["data_untouched_when_refused"], False)
        self.assertEqual(sorted(c for c, v in criteria.items() if v is False),
                         ["data_untouched_when_refused", "db_and_wal_bytes_provably_read"])


class TestIdentityWitnesses(unittest.TestCase):
    def test_text_identity_reads_the_recorded_id(self):
        self.assertEqual(instrument.text_identity(window_leg(fresh("id1"))), "ws-0a1b2c3d4e")
        self.assertIsNone(instrument.text_identity({"startup_error_payload": {"detail": "无"}}))

    def test_marker_readable_uses_both_sides(self):
        root = fresh("id2")
        criteria, observed = instrument.checks(window_leg(root), spec())
        self.assertIs(criteria["workspace_identity_preserved"], True)
        self.assertEqual(observed["identity_witness"], "MARKER_READ")
        moved = window_leg(root)
        moved["after"]["marker"]["workspace_id"] = "ws-另一份工作区"
        criteria, _ = instrument.checks(moved, spec())
        self.assertIs(criteria["workspace_identity_preserved"], False)

    def test_denied_marker_falls_back_to_refusal_text_only_when_it_names_the_same_id(self):
        """marker 被注入挡住时，旧写法拿 None==None 冒充相等（缺测当绿）；
        现在必须拒绝文本里报出同一个 id 才放行，报出别的 id 或读不到 id 都红。"""
        root = fresh("id3")
        leg = window_leg(root, marker_unreadable=True)
        for side in ("before", "after"):
            leg[side]["marker"].update({"sha256": None, "workspace_id": None,
                                        "unreadable": "PermissionError: denied"})
        criteria, observed = instrument.checks(leg, spec())
        self.assertEqual(observed["identity_witness"], "REFUSAL_TEXT")
        self.assertIs(criteria["workspace_identity_preserved"], True)
        self.assertEqual(observed["identity_in_refusal_text"], "ws-0a1b2c3d4e")
        other = json.loads(json.dumps(leg))
        other["startup_error_payload"]["detail"] = "（workspace_id=zz-9999）不可写"
        criteria, _ = instrument.checks(other, spec())
        self.assertIs(criteria["workspace_identity_preserved"], False)
        silent = json.loads(json.dumps(leg))
        silent["startup_error_payload"]["detail"] = "目录不可写"
        criteria, _ = instrument.checks(silent, spec())
        self.assertIs(criteria["workspace_identity_preserved"], False)


class TestCheckpointColumns(unittest.TestCase):
    """恢复行里的两组检查点结果列（PHASE 3 第 6 条要读的就是它们）。

    独立评审点名的空转是这一种：原件那一组在 TRUNCATE 之后**永远**是 0/0/0，
    只看它就等于什么都没检查。所以量具按阶段读，并且要求副本那一组真的合掉过帧。
    """

    def leg_with(self, line):
        root = fresh("cp")
        leg = window_leg(root)
        leg["backend_log_named_lines"] = [line]
        leg["recovery_dirs_created_by_this_leg"] = {"wal-recovery-1": {"snapshot_sha": {}}}
        return leg

    def grade(self, line):
        criteria, _ = instrument.checks(
            self.leg_with(line),
            spec(expect_recovery=True, expect_change="ANY", expect_screen=True,
                 expect_code=None, expect_start=True))
        return criteria["checkpoint_result_fields_checked"]

    def test_real_line_is_parsed_into_two_stages_with_their_own_columns(self):
        fields = instrument.checkpoint_fields({"backend_log_named_lines": [RECOVERY_LINE]})
        self.assertIs(fields["present"], True)
        self.assertIsNone(fields["parse_error"])
        self.assertEqual(sorted(fields["stages"]), ["副本", "活动"])
        self.assertEqual(fields["stages"]["副本"],
                         {"busy": "0", "log": "2", "checkpointed": "2", "complete": "True"})
        self.assertEqual(fields["stages"]["活动"],
                         {"busy": "0", "log": "0", "checkpointed": "0", "complete": "True"})
        self.assertEqual(fields["state"], "DATABASE_RECOVERY_COMPLETE")
        self.assertEqual(fields["reason"], "RECOVERY_VALIDATED")
        self.assertEqual(fields["frames"], {"parsed": "2", "accepted": "2"})
        self.assertTrue(instrument.checkpoint_self_consistent(fields))
        self.assertIs(self.grade(RECOVERY_LINE), True)

    def test_each_poisoned_line_is_named_and_the_clean_line_is_the_positive_control(self):
        cases = {
            "active_group_busy": RECOVERY_LINE.replace("检查点(活动) busy=0",
                                                       "检查点(活动) busy=1"),
            "copy_group_columns_broken": RECOVERY_LINE.replace("检查点(副本) busy=0",
                                                               "检查点(副本) busy=0 x"),
            "copy_checkpointed_below_log": RECOVERY_LINE.replace("log=2 checkpointed=2",
                                                                 "log=3 checkpointed=2"),
            "copy_group_reports_the_vacuous_zero": RECOVERY_LINE.replace(
                "检查点(副本) busy=0 log=2 checkpointed=2",
                "检查点(副本) busy=0 log=0 checkpointed=0"),
            "one_column_dropped": RECOVERY_LINE.replace(" checkpointed=2", ""),
            "stage_label_gone": RECOVERY_LINE.replace("检查点(副本)", "检查点"),
            "frames_diverge": RECOVERY_LINE.replace("帧数 结构=2 SQLite接受=2",
                                                    "帧数 结构=3 SQLite接受=2"),
            "frames_absent": RECOVERY_LINE.replace(" · 帧数 结构=2 SQLite接受=2", ""),
            "state_is_failed": RECOVERY_LINE.replace("DATABASE_RECOVERY_COMPLETE",
                                                     "DATABASE_RECOVERY_FAILED"),
            "line_absent": "[HCIS] WAL 状态 = DATABASE_WAL_RECOVERY_REQUIRED",
        }
        self.assertIs(self.grade(RECOVERY_LINE), True, "基座那行自己就不绿，毒化没有意义")
        reds = {}
        for name, line in cases.items():
            self.assertNotEqual(line, RECOVERY_LINE, "%s 的变异体与原文相同" % name)
            reds[name] = self.grade(line)
        still_green = sorted(name for name, value in reds.items() if value is not False)
        self.assertEqual(still_green, [], "投毒后仍放行：%s" % still_green)
        for name, line in cases.items():
            with self.subTest(case=name):
                fields = instrument.checkpoint_fields({"backend_log_named_lines": [line]})
                self.assertIs(instrument.checkpoint_self_consistent(fields), False, name)

    def test_a_refused_recovery_reads_as_red_instead_of_looking_successful(self):
        """H 例那种真失败行（busy/log/checkpointed 全是 None）必须红，
        而且四列要真读回来 —— 读不回列就是缺测，不是"看起来不像成功"。"""
        refused = ("[HCIS] WAL 恢复 = DATABASE_RECOVERY_UNSAFE · BACKUP_DESTINATION_UNUSABLE:"
                   "PermissionError:[WinError 5] 拒绝访问。 · 回滚证据 = D:\\x · "
                   "检查点(副本) busy=None log=None checkpointed=None complete=None · "
                   "检查点(活动) busy=None log=None checkpointed=None complete=None · "
                   "帧数 结构=2 SQLite接受=0 · 活动库记录 前=无读数 后=无读数")
        fields = instrument.checkpoint_fields({"backend_log_named_lines": [refused]})
        self.assertIs(fields["present"], True)
        self.assertEqual(fields["stages"]["副本"]["busy"], "None")
        self.assertEqual(fields["frames"], {"parsed": "2", "accepted": "0"})
        self.assertIs(instrument.checkpoint_self_consistent(fields), False)
        self.assertIs(self.grade(refused), False)

    def test_the_criterion_is_only_alive_on_legs_that_authorized_recovery(self):
        """expect_recovery=False 的腿不许靠这条充数；但也不能整轮没人跑恢复还把它当通过。"""
        root = fresh("cp2")
        criteria, _ = instrument.checks(window_leg(root), spec(expect_recovery=False))
        self.assertIs(criteria["checkpoint_result_fields_checked"], True)
        self.assertEqual(instrument.checkpoint_fields(window_leg(root))["present"], True)


class TestClosureColumns(unittest.TestCase):
    """PHASE 6：正常关闭那一步的**结果列**，不是"印了一行关闭收尾"。"""

    def leg_with(self, *lines):
        root = fresh("closure")
        leg = window_leg(root)
        leg["backend_log_named_lines"] = list(lines)
        return leg

    def grade(self, leg, **over):
        criteria, _ = instrument.checks(leg, spec(expect_start=True, **over))
        return criteria["closure_result_columns_measured"]

    def test_healthy_closure_reads_two_modes_with_their_own_columns(self):
        readings = instrument.closure_readings(self.leg_with(*CLOSURE_LINES))
        self.assertEqual(readings["reason"], "CHECKPOINTED")
        self.assertEqual(readings["modes_seen"], ["PASSIVE", "TRUNCATE"])
        self.assertEqual([row["log"] for row in readings["steps"]], ["3", "0"])
        self.assertTrue(instrument.closure_self_consistent(self.leg_with(*CLOSURE_LINES)))
        self.assertIs(self.grade(self.leg_with(*CLOSURE_LINES)), True)

    def test_each_poison_is_red_and_the_clean_pair_is_the_positive_control(self):
        head, passive, truncate = CLOSURE_LINES
        cases = {
            "closure_reason_not_quiesced": head.replace("关闭收尾 = CHECKPOINTED",
                                                        "关闭收尾 = NOT_QUIESCED"),
            "step_did_not_execute": passive.replace("executed=True", "executed=False"),
            "step_busy": passive.replace("busy=0", "busy=1"),
            "step_incomplete": passive.replace("log=3 checkpointed=3", "log=5 checkpointed=2"),
            "truncate_group_missing": (head, passive),
            "passive_group_missing": (head, truncate),
            "only_the_head_line": (head,),
            "columns_not_printed": (head, "[HCIS]   检查点 PASSIVE：完成"),
            "nothing_at_all": (RECOVERY_LINE,),
        }
        self.assertIs(self.grade(self.leg_with(*CLOSURE_LINES)), True)
        for name, lines in cases.items():
            with self.subTest(case=name):
                leg = self.leg_with(*(lines if isinstance(lines, tuple) else (lines,)))
                self.assertIs(self.grade(leg), False, name)
                self.assertIs(instrument.closure_self_consistent(leg), False, name)

    def test_a_leg_that_never_started_is_not_asked_for_closure_columns(self):
        """被拒的那一轮没有正常关闭可量：要求它反而是量具的红（第五轮 G 例的教训）。"""
        leg = self.leg_with(RECOVERY_LINE)
        criteria, _ = instrument.checks(leg, spec(expect_start=False))
        self.assertIs(criteria["closure_result_columns_measured"], True)



class TestExternalIsolation(unittest.TestCase):
    def test_snapshot_diff_is_quiet_against_itself_and_shouts_on_an_injected_file(self):
        snap = instrument.external_snapshot()
        self.assertGreaterEqual(len(snap), 6)
        self.assertEqual(instrument.external_changes(snap, snap)["changed"], [])
        self.assertEqual(instrument.external_changes(snap, snap)["scan_errors"], [])
        poisoned = json.loads(json.dumps(snap))
        poisoned["home_dot_hcis"]["names"]["INJECTED-BY-CALIBRATION.txt"] = [7, 7]
        poisoned["home_dot_hcis"]["files"] += 1
        diff = instrument.external_changes(snap, poisoned)
        self.assertEqual(len(diff["changed"]), 1, diff)
        self.assertIn("home_dot_hcis", diff["changed"][0])

    def test_missing_snapshot_is_named_not_clean(self):
        out = instrument.external_changes(None, {"a": {"names": {}}})
        self.assertEqual(out["locations_checked"], 0)
        self.assertIn("NO_SNAPSHOT", out["scan_errors"])
        self.assertTrue(out["changed"])

    def test_declared_locations_must_all_be_scanned(self):
        """8 个声明位只扫到 7 个就是缺测 —— 这条专门盯"漏了一个位置还报干净"。"""
        snap = instrument.external_snapshot()
        dropped = {key: value for key, value in snap.items() if key != "temp_hcis"}
        self.assertEqual(instrument.external_changes(snap, dropped)["locations_checked"],
                         len(snap) - 1)
        self.assertNotEqual(instrument.external_changes(snap, dropped)["locations_checked"],
                            len(instrument.EXTERNAL_WATCH))

    def test_recorded_paths_inside_root_pass_and_one_escape_is_named(self):
        root = fresh("paths")
        inside = {"results": {"A": {"backend_log_path": str(root / "log.txt"),
                                    "pixel": {"png": str(root / "shot.png")}}}}
        scan = instrument.recorded_paths(inside)
        self.assertEqual(scan["violations"], [])
        self.assertEqual(scan["checked"], 2)
        escaped = json.loads(json.dumps(inside))
        escaped["results"]["A"]["pixel"]["png"] = "C:\\Windows\\escapes.png"
        scan = instrument.recorded_paths(escaped)
        self.assertEqual(len(scan["violations"]), 1, scan)
        self.assertIn("C:\\Windows\\escapes.png", scan["violations"][0])

    def test_required_path_keys_absent_is_red_not_clean(self):
        root = fresh("paths2")
        clean = instrument.external_isolation(instrument.external_snapshot(),
                                              instrument.external_snapshot(),
                                              {"results": {}})
        self.assertIs(clean["path_keys_required_present"], False)
        self.assertTrue(clean["missing_path_keys"])
        full = {"results": {"A": {
            "backend_log_path": str(root / "a.log"),
            "before": {"storage_root": str(root), "workspace_root": str(root),
                       "database": str(root / "hcis.db"),
                       "marker": {"path": str(root / "workspace.json")}},
            "pixel": {"png": str(root / "a.png")},
            "webview_user_data_folder": str(root / "webview"),
            "recovery_dirs_created_by_this_leg": {"wal-recovery-1": {
                "dir": str(root / "rollback")}}},
            "rc0": {"tree": str(root)}}
        }
        ok = instrument.external_isolation(instrument.external_snapshot(),
                                          instrument.external_snapshot(), full)
        self.assertIs(ok["path_keys_required_present"], True)
        self.assertEqual(ok["path_violations"], [])
        self.assertEqual(ok["changed"], [])
        self.assertGreater(ok["paths_checked"], 0)


class TestStreamReadBack(unittest.TestCase):
    def test_stream_on_disk_must_carry_every_graded_leg(self):
        directory = fresh("stream")
        path = directory / "legs.jsonl"
        envelope = {"results": {"A": {"verdict": "PASS"}, "B": {"verdict": "FAIL"},
                                "G_injection": {"landed": True}}}
        instrument.RAW_STREAM = path
        try:
            missing = instrument.stream_back(envelope)
            self.assertIs(missing["present"], False)
            path.write_text("", encoding="utf-8", newline="\n")
            empty = instrument.stream_back(envelope)
            self.assertIs(empty["present"], True)
            self.assertEqual(empty["lines"], 0)
            path.write_text(json.dumps({"case": "A", "verdict": "PASS"}) + "\n"
                            + json.dumps({"case": "B", "verdict": "PASS"}) + "\n",
                            encoding="utf-8", newline="\n")
            mismatched = instrument.stream_back(envelope)
            self.assertEqual(mismatched["lines"], 2)
            self.assertEqual(mismatched["verdict_mismatches"], ["B:FAIL!=PASS"])
            path.write_text(json.dumps({"case": "A", "verdict": "PASS"}) + "\n"
                            + json.dumps({"case": "B", "verdict": "FAIL"}) + "\n",
                            encoding="utf-8", newline="\n")
            matched = instrument.stream_back(envelope)
            self.assertEqual(matched["verdict_mismatches"], [])
            self.assertEqual(sorted(matched["legs_on_disk"]), ["A", "B"])
        finally:
            instrument.RAW_STREAM = None


class TestJudgePoisoning(unittest.TestCase):
    """判据必须逐条能被毒化弄红。基座是一份**合成但自洽**的一轮：
    每条腿按真那一轮的规格(d13r_wal_recovery.main 里的 spec_for)摆放读数，
    verdict 由这条腿自己的 checks 推出来 —— 不写死 PASS。
    基座必须 27 条判据全绿，否则"红"可能是基座自带的，投毒就是在测空气。
    """

    DEFAULTS = {"expect_screen": False, "expect_code": None, "expect_start": False,
                "expect_change": False, "expect_recovery": False, "expect_records": False,
                "expect_sentinel": None, "workspace_id": "ws-0a1b2c3d4e",
                "sentinel": "wal_probe"}
    # 规格逐项对着真那一轮；码一律引用量具自己的常量，不在这里另抄一份字符串。
    SPECS = {
        "A_normal_no_wal": {"expect_start": True, "expect_change": "ANY",
                            "expect_records": True},
        "B_nonempty_wal_no_decision": {"expect_code": instrument.NO_DECISION_CODE,
                                       "expect_screen": True},
        "C_committed_transaction_preserved": {"expect_code": None, "expect_start": True,
                                              "expect_change": True, "expect_recovery": True,
                                              "expect_screen": True, "expect_records": True,
                                              "expect_sentinel": "崩溃前的提交"},
        "D_database_actively_used": {"expect_code": instrument.IN_USE_CODE},
        "E_recovery_canceled": {"expect_code": instrument.CANCELLED_CODE,
                                "expect_screen": True},
        "F_truncated_wal": {"expect_code": instrument.UNSAFE_CODE},
        "G_read_only_database": {"expect_code": instrument.SAFE_REFUSALS},
        "J_rc0_with_pending_wal": {"expect_code": instrument.MIGRATION_CODE,
                                   "expect_screen": True, "expect_change": True,
                                   "expect_recovery": True, "expect_records": True,
                                   "expect_sentinel": "RC0 上的未合并帧"},
        "K_recovery_then_restart": {"expect_code": None, "expect_start": True,
                                    "expect_change": "ANY", "expect_records": True,
                                    "expect_sentinel": "崩溃前的提交"},
        "L_repeated_recovery_no_duplicates": {"expect_code": None, "expect_start": True,
                                              "expect_screen": True, "expect_change": True,
                                              "expect_recovery": True, "expect_records": True,
                                              "expect_sentinel": "第二次的新提交"},
    }
    TABLE_COUNTS = {"J_rc0_with_pending_wal": 7}
    # 哪些腿的"库字节真的变了 / WAL 被收尾成 0"：与规格同向，不是随手挑的。
    CHANGED = ("C_committed_transaction_preserved", "J_rc0_with_pending_wal",
               "L_repeated_recovery_no_duplicates")
    SETTLED = ("A_normal_no_wal", "C_committed_transaction_preserved",
               "K_recovery_then_restart", "L_repeated_recovery_no_duplicates")

    def window(self, name: str, directory: pathlib.Path) -> dict:
        over = self.SPECS.get(name, {})
        use = dict(self.DEFAULTS)
        use.update(over)
        root = directory / name
        pair = facts_pair(root, table_count=self.TABLE_COUNTS.get(name, 9),
                          changed=name in self.CHANGED, wal_settled=name in self.SETTLED,
                          sentinel_value=use["expect_sentinel"])
        code = use["expect_code"]
        code_text = code[0] if isinstance(code, tuple) else code
        leg = window_leg(root, pair=pair, case=name,
                         product_ui_seen=use["expect_start"] is True,
                         final_title_code=code_text or "WORKSPACE_PERMISSION_DENIED")
        leg["startup_error_payload"] = {
            "code": code_text or "WORKSPACE_UNWRITABLE",
            "detail": "%s：工作区（workspace_id=%s）到这一步的读数" % (name, use["workspace_id"])}
        if use["expect_screen"]:
            leg["screen"] = {"appeared": True, "confirmed_by_single_read": True,
                             "buttons_in_dom": 3, "reading": screen_reading()}
        if use["expect_recovery"]:
            leg["recovery_dirs_created_by_this_leg"] = recovery_evidence_row(root,
                                                                             pair["before"])
        criteria, observed = instrument.checks(leg, use)
        leg["spec"], leg["checks"], leg["observed"] = use, criteria, observed
        return rederive_verdict(leg)

    def headless(self, name: str, case: str, directory: pathlib.Path, *,
                 lines=None, **grade) -> dict:
        record = headless_record(directory / name)
        record["case"] = case
        if lines is not None:
            record["backend_log_named_lines"] = list(lines)
        for key, value in grade.pop("reads", {}).items():
            record[key] = value
        return instrument.grade_headless(record, workspace_id="ws-0a1b2c3d4e", **grade)

    FAILED_RECOVERY_LINE = (
        "[HCIS] WAL 恢复 = DATABASE_RECOVERY_FAILED · BACKUP_DESTINATION_UNUSABLE:PermissionError "
        "· 回滚证据 = D:\\x · 检查点(副本) busy=None log=None checkpointed=None complete=None · "
        "检查点(活动) busy=None log=None checkpointed=None complete=None · "
        "帧数 结构=2 SQLite接受=0 · 活动库记录 前=无读数 后=无读数")
    # 只读事务挡截断：副本那一组正常合完，活动那一组 SQLite 报 busy=1、complete=False。
    # 这一行是 PHASE 3 第 7 条（"没收尾完算失败"）与"验证过的回滚路径"在真产物上的形状。
    BUSY_RECOVERY_LINE = (
        "[HCIS] WAL 恢复 = DATABASE_RECOVERY_FAILED · ACTIVE_CHECKPOINT_INCOMPLETE · "
        "回滚证据 = D:\\x · 检查点(副本) busy=0 log=2 checkpointed=2 complete=True · "
        "检查点(活动) busy=1 log=2 checkpointed=0 complete=False · "
        "完整性 副本=ok 活动=None · 帧数 结构=2 SQLite接受=2 · "
        "活动库记录 前=9 张表/合计 5579 后=9 张表/合计 5579")

    def base_envelope(self) -> dict:
        directory = fresh("judge")
        instrument.STREAM_FAILURES.clear()
        results = {}
        for name in instrument.CASES:
            # H/I 在真那一轮就是无窗口腿，键名也不同；F2/R 是那两条由评审补出来的额外腿。
            if name in ("H_backup_destination_unusable", "I_interrupted_before_commit"):
                continue
            results[name] = self.window(name, directory)
        results["H_headless"] = self.headless(
            "H_headless", "H_backup_destination_unusable", directory,
            lines=[self.FAILED_RECOVERY_LINE],
            expect_code=instrument.UNSAFE_CODE, expect_change=False, expect_start=False,
            reads={"port_file_written": False,
                   "startup_error": {"code": instrument.UNSAFE_CODE,
                                     "wal_recovery_reason": "BACKUP_DESTINATION_UNUSABLE:"
                                                            "PermissionError:[WinError 5]",
                                     "detail": "备份落点不可用"}})
        kill_db = sidecar(directory / "I_kill_leg" / "hcis.db")
        kill_wal = sidecar(directory / "I_kill_leg" / "hcis.db-wal")
        kill_row = dict(instrument.interruption_window(
            fresh_dirs=["wal-r-7"], outcome_lines=[], db_state_at_kill=kill_db,
            db_sha_before="abc123"), killed_at=1.0, poll_interval_seconds=0.01)
        kill_row["termination"] = {"method": "taskkill /PID <pid> /T /F",
                                   "taskkill_rc": 0, "confirmed": True, "exit_code": 1}
        killed = self.headless(
            "I_kill_leg", "I_interrupted_before_commit", directory,
            # 真抓到中断点的那一轮：日志里**没有**恢复结果行（进程在印出来之前就被终止），
            # 所以这里给空清单，而不是沿用上一版那行 FAILED_RECOVERY_LINE —— 那一行意味着
            # "恢复自己跑完了"，正好是这一腿要排除的情形。
            lines=[],
            expect_code=None, expect_change=False, expect_start=False,
            reads={"port_file_written": False, "kill": kill_row,
                   # 刀确证落下：终止之后原件的 db/WAL 与动手前逐字节一致。
                   # 这个结论由被检函数自己从两侧读数派生 —— 标定基座不许手写一个 True。
                   "post_termination_sidecars": {"db": kill_db, "wal": kill_wal},
                   "interruption_landing": instrument.interruption_landed(
                       kill=kill_row, post_termination={"db": kill_db, "wal": kill_wal},
                       db_before=kill_db, wal_before=kill_wal),
                   "startup_error": {"code": None}})
        killed["recovery_dirs_created_by_this_leg"] = recovery_evidence_row(
            directory / "I_kill_leg", {"sidecars": killed["sidecars_before"]},
            name="wal-recovery-7")
        results["I_kill_leg"] = rederive_verdict(killed)
        converge_after = {"db": dict(sidecar(directory / "I_converge_leg" / "hcis.db"),
                                     sha256="merged-after-converge"),
                          "wal": sidecar(directory / "I_converge_leg" / "hcis.db-wal"),
                          "shm": sidecar(directory / "I_converge_leg" / "hcis.db-shm")}
        converge = self.headless(
            "I_converge_leg", "I_after_interrupt_relaunch", directory,
            expect_code=None, expect_change=True, expect_start=True,
            reads={"port_file_written": True, "sidecars_after": converge_after})
        converge["recovery_dirs_created_by_this_leg"] = recovery_evidence_row(
            directory / "I_converge_leg",
            {"sidecars": converge["sidecars_before"]}, name="wal-recovery-9")
        converge["observed"] = dict(converge["observed"],
                                    recovery_dirs=["wal-recovery-9"])
        results["I_converge_leg"] = rederive_verdict(converge)
        # 收敛之后量具自己那一次独立复读（只读、不动库）：判据 I 的原件完整性靠它作证。
        results["I_sentinel_after_converge"] = {
            "case": "I_sentinel_after_converge", "read": True,
            "sentinel_value": instrument.INTERRUPTED_CN, "table_count": 9}
        results["F2_frame_checksum"] = self.headless(
            "F2_frame_checksum", "F2_frame_checksum", directory,
            lines=[self.FAILED_RECOVERY_LINE],
            expect_code=instrument.FAILED_CODE, expect_change=False, expect_start=False,
            reads={"port_file_written": False,
                   "startup_error": {"code": instrument.FAILED_CODE,
                                     "detail": "帧校验和不一致"}})
        results["F2_frame_checksum"]["checks"]["frames_diverge_as_expected"] = True
        locked = self.headless(
            "R_busy_writer", "R_busy_writer", directory,
            lines=["[HCIS] WAL 状态 = DATABASE_IN_USE · 库 = D:\\x\\hcis.db · "
                   "依据 = DATABASE_FILES_LOCKED_BY_ANOTHER_PROCESS:wal"],
            expect_code=instrument.IN_USE_CODE, expect_change=False, expect_start=False,
            reads={"port_file_written": False,
                   "startup_error": {"code": instrument.IN_USE_CODE,
                                     "wal_reason": "DATABASE_FILES_LOCKED_BY_ANOTHER_PROCESS:wal"}})
        locked["checks"]["refusal_names_the_lock"] = "LOCKED_BY_ANOTHER_PROCESS" in str(
            (locked.get("startup_error") or {}).get("wal_reason") or "")
        locked["checks"]["no_recovery_dir_was_created"] = not (
            locked.get("recovery_dirs_created_by_this_leg") or {})
        locked["checks"]["sidecars_were_locked_during_the_refusal"] = True
        results["R_busy_writer"] = rederive_verdict(locked)
        busy = self.headless(
            "R2_busy_checkpoint", "R2_busy_checkpoint", directory,
            lines=[self.BUSY_RECOVERY_LINE],
            expect_code=instrument.FAILED_CODE, expect_change=None, expect_start=False,
            reads={"port_file_written": False,
                   "startup_error": {"code": instrument.FAILED_CODE,
                                     "wal_recovery_reason": "ACTIVE_CHECKPOINT_INCOMPLETE"}})
        row = recovery_evidence_row(directory / "R2_busy_checkpoint",
                                    {"sidecars": busy["sidecars_before"]})
        busy["recovery_dirs_created_by_this_leg"] = row
        busy_fields = instrument.checkpoint_fields(busy)
        busy["checks"]["busy_reported_by_the_active_checkpoint"] = str(
            (busy_fields["stages"].get("活动") or {}).get("busy")) == "1"
        db_name = pathlib.Path(busy["sidecars_before"]["db"]["path"]).name
        busy["checks"]["rollback_restored_from_the_kept_snapshot"] = bool(row) and all(
            (item.get("snapshot_sha") or {}).get(db_name)
            == busy["sidecars_before"]["db"]["sha256"] for item in row.values())
        busy["checks"]["rollback_left_database_bytes_intact"] = (
            busy["sidecars_before"]["db"] == busy["sidecars_after"]["db"]
            and busy["sidecars_before"]["wal"] == busy["sidecars_after"]["wal"])
        results["R2_busy_checkpoint"] = rederive_verdict(busy)
        stream = directory / "legs.jsonl"
        stream.write_text("\n".join(json.dumps({"case": node["case"],
                                                "verdict": node["verdict"]},
                                               ensure_ascii=False)
                                    for node in results.values() if node.get("verdict")) + "\n",
                          encoding="utf-8", newline="\n")
        instrument.RAW_STREAM = stream
        self.addCleanup(setattr, instrument, "RAW_STREAM", None)
        doc = {"run_id": "D13RW-CALIBRATION", "partial_run": False, "dry_run": False,
               "raw_leg_stream": str(stream),
               "mandatory_cases": sorted(instrument.CASES),
               "results": results, "rc0_fixture_read": {"table_count": 7},
               "compat_fixture": {"table_count": 9},
               "external_isolation": {
                   "locations_checked": len(instrument.EXTERNAL_WATCH),
                   "locations_declared": len(instrument.EXTERNAL_WATCH),
                   "changed": [], "scan_errors": [], "paths_checked": 40,
                   "path_keys_seen": list(instrument.PATH_KEYS_REQUIRED),
                   "path_violations": [], "path_keys_required_present": True,
                   "missing_path_keys": []}}
        return doc

    def test_healthy_base_is_green_on_every_condition(self):
        """正对照：合成基座必须把 judge 的**全部**判据都跑到 True。
        这条红的意思是"基座不自洽"，那时任何投毒的'红'都不说明判据有牙。"""
        judged = instrument.judge(self.base_envelope())
        reds = sorted(key for key, value in judged["conditions"].items() if value is not True)
        self.assertEqual(reds, [], "基座里有判据不是真：%s" % reds)
        self.assertTrue(judged["conditions"], "判据清单是空的，这条正对照什么都没测")
        doc = self.base_envelope()
        instrument.judge(doc)
        self.assertIn("C_committed_transaction_preserved", doc["recovery_complete_legs"])
        self.assertGreaterEqual(len(doc["recovery_complete_legs"]), 2,
                                doc["recovery_complete_legs"])
        self.assertIn("C_committed_transaction_preserved", doc["closure_legs"],
                      "没有一条腿真把服务起起来又被正常关掉 ⇒ 收尾结果列那条判据是空转")

    def probes(self) -> dict:
        """label -> (判据名, 怎么毒)。每一毒都只改**一条**读数或判据，
        这样"它把哪条判据弄红"是可以指名道姓的。"""
        missing_stream = pathlib.Path(
            "D:/Project/历史知识库/temp/does-not-exist-calibration.jsonl")
        results = lambda doc: doc["results"]
        node = lambda doc, key: results(doc)[key]
        iso = lambda doc: doc["external_isolation"]
        return {
            "twelve-verdicts": ("all_twelve_verdicts_are_pass",
                                lambda doc: node(doc, "A_normal_no_wal").update(
                                    {"verdict": "FAIL"})),
            "a_case-never_measured": ("every_case_actually_measured",
                                      lambda doc: results(doc).pop("B_nonempty_wal_no_decision")),
            "instrument-error": ("no_instrument_errors",
                                 lambda doc: node(doc, "D_database_actively_used").update(
                                     {"verdict": "INSTRUMENT_ERROR"})),
            "verdict-word-invented": ("verdict_vocabulary_is_closed",
                                      lambda doc: node(doc, "D_database_actively_used").update(
                                          {"verdict": "DONE"})),
            "screen-not-really-shown": ("recovery_screen_measured_in_real_window",
                                        lambda doc: node(doc, "B_nonempty_wal_no_decision")[
                                            "screen"].update({"appeared": False})),
            "chinese-wording-drifted": ("chinese_text_verbatim_in_window",
                                        lambda doc: node(doc, "B_nonempty_wal_no_decision")[
                                            "screen"]["reading"].update({"bootTitle": "请恢复数据库"})),
            "pixel-not-attributable": ("pixel_witness_attributable",
                                       lambda doc: node(doc, "C_committed_transaction_preserved")[
                                           "pixel"].update({"captured": False})),
            "an-orphan-was-left": ("no_orphans_after_any_leg",
                                   lambda doc: node(doc, "A_normal_no_wal")["checks"].update(
                                       {"no_orphan_product_processes": False})),
            "pass-claimed-over-a-missing-check": (
                "no_pass_claim_with_a_red_or_missing_check",
                lambda doc: node(doc, "A_normal_no_wal")["checks"].update(
                    {"no_visible_console": None})),
            "cancel-touched-the-database": ("cancel_did_not_touch_the_database",
                                            lambda doc: node(doc, "E_recovery_canceled")[
                                                "checks"].update(
                                                    {"data_untouched_when_refused": False})),
            "no-decision-code-missing": ("no_decision_did_not_touch_the_database",
                                         lambda doc: node(doc, "B_nonempty_wal_no_decision")[
                                             "checks"].update({"named_code": False})),
            "committed-row-not-read-back": ("committed_transaction_survived_recovery",
                                            lambda doc: node(doc, "C_committed_transaction_"
                                                             "preserved")["observed"].update(
                                                 {"sentinel_after": None})),
            "contention-refused-without-code": ("live_contention_refused_safely",
                                                lambda doc: node(doc, "D_database_actively_used")[
                                                    "checks"].update({"named_code": False})),
            "truncated-wal-still-wrote": ("corrupted_wal_refused_before_any_write",
                                          lambda doc: node(doc, "F_truncated_wal")["checks"].update(
                                              {"data_untouched_when_refused": False})),
            "rc0-table-count-moved": ("rc0_migration_still_blocked_separately",
                                      lambda doc: doc["rc0_fixture_read"].update(
                                          {"table_count": 6})),
            "restart-did-not-start": ("restart_after_recovery_is_clean",
                                      lambda doc: node(doc, "K_recovery_then_restart")[
                                          "checks"].update({"started_as_expected": False})),
            "repeat-added-a-second-row": ("repeated_recovery_added_no_duplicates",
                                          lambda doc: node(doc, "L_repeated_recovery_no_duplicates")
                                          ["observed"].update({"sentinel_after": "只有一笔"})),
            "closure-headline-without-columns": ("normal_shutdown_checkpoint_measured",
                                                 lambda doc: node(doc, "A_normal_no_wal").update(
                                                     {"backend_log_named_lines":
                                                      [RECOVERY_LINE, PREFLIGHT_LINE]})),
            "closure-check-red": ("shutdown_closure_columns_measured",
                                  lambda doc: node(doc, "C_committed_transaction_preserved")[
                                      "checks"].update({"closure_result_columns_measured": False})),
            "closure-nobody-required-it": ("shutdown_closure_columns_measured",
                                           lambda doc: [row["spec"].update({"expect_start": False})
                                                        for row in results(doc).values()
                                                        if isinstance(row, dict)
                                                        and isinstance(row.get("spec"), dict)]),
            "isolation-changed": ("no_unattributed_writes_outside_the_authorized_root",
                                  lambda doc: iso(doc).update(
                                      {"changed": ["home_dot_hcis:+['x']~[]"]})),
            "isolation-missing-required-key": ("no_unattributed_writes_outside_the_authorized_root",
                                               lambda doc: iso(doc).update(
                                                   {"path_keys_required_present": False})),
            "isolation-path-escape": ("no_unattributed_writes_outside_the_authorized_root",
                                      lambda doc: iso(doc).update(
                                          {"path_violations": ["png=C:\\Windows\\x.png"]})),
            "isolation-scan-error": ("no_unattributed_writes_outside_the_authorized_root",
                                     lambda doc: iso(doc).update(
                                         {"scan_errors": ["temp_hcis:OSError"]})),
            "isolation-fewer-locations": ("no_unattributed_writes_outside_the_authorized_root",
                                          lambda doc: iso(doc).update({"locations_checked": 3})),
            "isolation-no-path-read": ("no_unattributed_writes_outside_the_authorized_root",
                                       lambda doc: iso(doc).update({"paths_checked": 0})),
            "stream-absent": ("raw_measurements_written_before_judging",
                              lambda doc: setattr(instrument, "RAW_STREAM", missing_stream)),
            "stream-mismatch": ("raw_measurements_written_before_judging",
                                lambda doc: node(doc, "A_normal_no_wal").update(
                                    {"verdict": "FAIL"})),
            "bytes-not-proven": ("every_untouched_claim_is_byte_proven",
                                 lambda doc: node(doc, "E_recovery_canceled")["checks"].update(
                                     {"db_and_wal_bytes_provably_read": False})),
            "bytes-key-absent": ("every_untouched_claim_is_byte_proven",
                                 lambda doc: node(doc, "E_recovery_canceled")["checks"].pop(
                                     "db_and_wal_bytes_provably_read")),
            "checkpoint-column-red": ("checkpoint_result_columns_checked_on_every_recovery",
                                      lambda doc: node(doc, "C_committed_transaction_preserved")
                                      ["checks"].update(
                                          {"checkpoint_result_fields_checked": False})),
            "checkpoint-key-absent": ("checkpoint_result_columns_checked_on_every_recovery",
                                      lambda doc: node(doc, "C_committed_transaction_preserved")
                                      ["checks"].pop("checkpoint_result_fields_checked")),
            "recovery-legs-all-removed": ("checkpoint_result_columns_checked_on_every_recovery",
                                          lambda doc: [
                                              (row["spec"].update({"expect_recovery": False}),
                                               row["observed"].update(
                                                   {"port_file_written": False,
                                                    "recovery_dirs": []}))
                                              for row in doc["results"].values()
                                              if isinstance(row, dict)
                                              and isinstance(row.get("spec"), dict)
                                              and isinstance(row.get("observed"), dict)]),
            "g-identity-red": ("read_only_workspace_refused_safely",
                               lambda doc: node(doc, "G_read_only_database")["checks"].update(
                                   {"workspace_identity_preserved": False})),
            "partial-round": ("not_a_partial_round",
                              lambda doc: doc.update({"partial_run": True})),
            "frames-did-not-diverge": ("corrupted_frame_checksum_refused_with_counts",
                                       lambda doc: node(doc, "F2_frame_checksum")["checks"].update(
                                           {"frames_diverge_as_expected": False})),
            "rollback-not-restored": ("busy_writer_rolls_back_byte_identical",
                                      lambda doc: node(doc, "R2_busy_checkpoint")["checks"].update(
                                          {"rollback_restored_from_the_kept_snapshot": False})),
            "busy-never-actually-observed": ("busy_writer_rolls_back_byte_identical",
                                             lambda doc: node(doc, "R2_busy_checkpoint")["checks"]
                                             .update(
                                                 {"busy_reported_by_the_active_checkpoint": False})),
            "lock-refusal-did-not-name-the-lock": (
                "locked_wal_refuses_with_a_named_state",
                lambda doc: node(doc, "R_busy_writer")["checks"].update(
                    {"refusal_names_the_lock": False})),
            "lock-refusal-created-a-recovery-dir": (
                "locked_wal_refuses_with_a_named_state",
                lambda doc: node(doc, "R_busy_writer")["checks"].update(
                    {"no_recovery_dir_was_created": False})),
            "lock-refusal-moved-the-original": ("locked_wal_refuses_with_a_named_state",
                                                lambda doc: node(doc, "R_busy_writer")["checks"]
                                                .update({"data_untouched_when_expected": False})),
            "lock-was-never-proven": ("locked_wal_refuses_with_a_named_state",
                                                 lambda doc: node(doc, "R_busy_writer")["checks"]
                                                 .update(
                                                     {"sidecars_were_locked_during_the_refusal":
                                                      False})),
            "one-mandatory-case-vanished": ("mandatory_cases_are_the_twelve_letters",
                                            lambda doc: doc["mandatory_cases"].pop()),
            "interrupted-leg-overwrote-the-original": (
                "interrupted_recovery_left_the_original_intact",
                lambda doc: node(doc, "I_kill_leg")["checks"].update(
                    {"data_untouched_when_expected": False})),
            "interruption-window-never-caught": (
                "interrupted_recovery_left_the_original_intact",
                lambda doc: node(doc, "I_kill_leg").update(
                    {"kill": dict(node(doc, "I_kill_leg")["kill"], window_caught=False,
                                  missed_because="ACTIVE_DB_MODIFIED_OR_UNREADABLE_AT_KILL")})),
            # 窗口抓到了、刀没落在提交之前（第十三轮的实测形状）：这一腿量的不是中断，
            # 判据必须因此变红，否则"原件没被改"可能只是关于一件没发生的事的断言。
            "interruption-knife-changed-the-original": (
                "interrupted_recovery_left_the_original_intact",
                lambda doc: node(doc, "I_kill_leg").update(
                    {"interruption_landing": {
                        "landed": False,
                        "reasons": ["ACTIVE_DB_CHANGED_AFTER_TERMINATION"]}})),
            "converge-leg-merged-nothing": (
                "interrupted_recovery_left_the_original_intact",
                lambda doc: node(doc, "I_converge_leg")["checks"].update(
                    {"data_changed_when_expected": False})),
            "interrupted-commit-not-read-back": ("interrupted_recovery_left_the_original_intact",
                                                 lambda doc: results(doc)[
                                                     "I_sentinel_after_converge"].update(
                                                         {"sentinel_value": None})),
            "snapshot-evidence-vanished-at-kill": (
                "interrupted_recovery_left_the_original_intact",
                lambda doc: node(doc, "I_kill_leg").update(
                    {"recovery_dirs_created_by_this_leg": {}})),
            "integrity-says-corrupt": ("checkpoint_result_columns_checked_on_every_recovery",
                                       lambda doc: node(doc, "C_committed_transaction_preserved")
                                       .update({"backend_log_named_lines": [
                                           RECOVERY_LINE.replace("活动=ok", "活动=corrupt")]
                                           + list(CLOSURE_LINES) + [PREFLIGHT_LINE]})),
            "integrity-columns-not-printed": (
                "checkpoint_result_columns_checked_on_every_recovery",
                lambda doc: node(doc, "C_committed_transaction_preserved").update(
                    {"backend_log_named_lines": [RECOVERY_LINE.replace(
                        "完整性 副本=ok 活动=ok · ", "")] + list(CLOSURE_LINES) + [PREFLIGHT_LINE]})),
            "pixel-file-tampered-after-the-witness": ("pixel_witness_attributable",
                                                      lambda doc: pathlib.Path(
                                                          node(doc, "B_nonempty_wal_no_decision")
                                                          ["pixel"]["png"]).write_bytes(b"different")),
            "pixel-file-not-on-disk": ("pixel_witness_attributable",
                                       lambda doc: node(doc, "B_nonempty_wal_no_decision")[
                                           "pixel"].update({"png": str(ROOT / "no-such.png")})),
            "stream-belongs-to-another-round": ("raw_measurements_written_before_judging",
                                                lambda doc: self.fork_stream(doc)),
            "isolation-watchlist-shrunk": ("no_unattributed_writes_outside_the_authorized_root",
                                           lambda doc: iso(doc).update(
                                               {"locations_declared":
                                                len(instrument.EXTERNAL_WATCH) - 1})),
            "webview-folder-missing": ("webview_state_isolated_per_leg",
                                       lambda doc: node(doc, "B_nonempty_wal_no_decision").update(
                                           {"webview_user_data_folder": ""})),
            "webview-folder-outside-root": ("webview_state_isolated_per_leg",
                                            lambda doc: node(doc, "C_committed_transaction_preserved")
                                            .update({"webview_folder_inside_authorized_root": False})),
            "webview-children-survived": ("webview_state_isolated_per_leg",
                                          lambda doc: node(doc, "D_database_actively_used").update(
                                              {"webview_children_still_alive_after_wait": [4242]})),
            "webview-isolation-never-read": ("webview_state_isolated_per_leg",
                                             lambda doc: [node(doc, "E_recovery_canceled").pop(key)
                                                          for key in
                                                          ("webview_user_data_folder",
                                                           "webview_folder_inside_authorized_root",
                                                           "webview_children_still_alive_after_wait")]),
            "external_watch_missing_the_webview_root": (
                "no_unattributed_writes_outside_the_authorized_root",
                lambda doc: iso(doc).update({"locations_declared": len(instrument.EXTERNAL_WATCH),
                                             "locations_checked": len(instrument.EXTERNAL_WATCH)
                                             - 1})),
        }

    def fork_stream(self, doc: dict) -> None:
        """把信封里记的那条流指向另一份**内容相同**的副本：只有"这条信封不是这条流"
        这一个理由能让判据红，才证明对账读的是信封自己记的落点。"""
        original = pathlib.Path(doc["raw_leg_stream"])
        twin = original.with_name("legs-twin.jsonl")
        twin.write_bytes(original.read_bytes())
        doc["raw_leg_stream"] = str(twin)

    def condition_names_in_the_instrument(self) -> list:
        """判据清单由 judge() 的源码派生 —— 不在测试里手抄一份，
        否则新加一条判据却没人毒化它时，这条清单自己就会说谎。"""
        tree = ast.parse(BATTERY.read_text(encoding="utf-8"))
        judge = next(node for node in ast.walk(tree)
                     if isinstance(node, ast.FunctionDef) and node.name == "judge")
        names = []
        for item in ast.walk(judge):
            if not isinstance(item, ast.Assign):
                continue
            for target in item.targets:
                if (isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name)
                        and target.value.id == "conditions"
                        and isinstance(target.slice, ast.Constant)
                        and isinstance(target.slice.value, str)
                        and target.slice.value not in names):
                    names.append(target.slice.value)
        return names

    def test_every_condition_has_a_named_poison(self):
        declared = set(self.condition_names_in_the_instrument())
        covered = {name for name, _ in self.probes().values()}
        self.assertTrue(declared, "判据清单为空，这条检查是空转")
        self.assertEqual(sorted(covered - declared), [],
                         "这些投毒指向的判据已经不在 judge() 里了：%s" % sorted(covered - declared))
        self.assertEqual(sorted(declared - covered), [],
                         "这些判据没有任何一条投毒能把它弄红：%s" % sorted(declared - covered))

    def test_each_poison_its_own_condition(self):
        for label, (name, poison) in self.probes().items():
            with self.subTest(probe=label):
                doc = self.base_envelope()
                self.assertIs(instrument.judge(doc)["conditions"][name], True,
                              "基座里这条本来就是红的，毒化没有意义：%s" % name)
                poison(doc)
                self.assertIs(instrument.judge(doc)["conditions"][name], False,
                              "投毒后仍放行：%s（%s）" % (label, name))

    def test_no_condition_is_a_bare_constant(self):
        """RC1-D13-INS-38 的守卫：`conditions[...] = True/False` 这种硬编码成功一律算红。"""
        tree = ast.parse(BATTERY.read_text(encoding="utf-8"))
        judge = next(node for node in ast.walk(tree)
                     if isinstance(node, ast.FunctionDef) and node.name == "judge")
        offenders = []
        for node in ast.walk(judge):
            if not isinstance(node, ast.Assign):
                continue
            targets = [target for target in node.targets
                       if isinstance(target, ast.Subscript)
                       and isinstance(target.value, ast.Name)
                       and target.value.id == "conditions"]
            for target in targets:
                if isinstance(node.value, ast.Constant) and isinstance(node.value.value, bool):
                    offenders.append((node.lineno, node.value.value))
        self.assertEqual(offenders, [], "judge() 里有常量判据：%s" % offenders)

    def test_the_two_hardcoded_names_are_gone_from_the_instrument(self):
        text = BATTERY.read_text(encoding="utf-8")
        self.assertNotIn("no_writes_outside_the_authorized_root", text,
                         "旧名还在，说明改名没推广到所有消费者")
        self.assertIn("no_unattributed_writes_outside_the_authorized_root", text)

    def test_no_duplicate_literal_keys_anywhere_in_the_instrument(self):
        """RC1-D13-INS-37：同一字典里写两遍同一个键，后一条会静默覆盖前一条。"""
        tree = ast.parse(BATTERY.read_text(encoding="utf-8"))
        duplicates = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Dict):
                continue
            names = [key.value for key in node.keys if isinstance(key, ast.Constant)]
            for name, count in collections.Counter(names).items():
                if count > 1:
                    duplicates.append((node.lineno, name, count))
        self.assertEqual(duplicates, [], "字典里有重复键：%s" % duplicates)


    def test_the_webview_default_landing_and_the_per_leg_folder_are_covered(self):
        """%LOCALAPPDATA%\\local.hcis.app 是随包外壳的 WebView2 默认落点：它不在盯梢清单里，
        "根外没被写过"这句话就压根没问这个地方。每一腿自己的落点也不在路径键里，
        "所有路径都在根内"就会因为没读到它而空转。两条都必须**点名**存在。"""
        watched = dict(instrument.EXTERNAL_WATCH)
        self.assertIn("local_hcis_app", watched, sorted(watched))
        self.assertEqual(str(pathlib.Path(os.environ.get("LOCALAPPDATA", "")) / "local.hcis.app"),
                         str(watched["local_hcis_app"]))
        self.assertIn("webview_user_data_folder", instrument.PATH_KEYS)
        self.assertIn("webview_user_data_folder", instrument.PATH_KEYS_REQUIRED)
        # 反向对照：清单里删掉那一条，判据必须立刻不成立（不是"少盯一个照样绿"）。
        shrunk = tuple(item for item in instrument.EXTERNAL_WATCH if item[0] != "local_hcis_app")
        self.assertEqual(len(shrunk), len(instrument.EXTERNAL_WATCH) - 1)
        doc = TestJudgePoisoning().base_envelope()
        doc["external_isolation"]["locations_declared"] = len(shrunk)
        doc["external_isolation"]["locations_checked"] = len(shrunk)
        self.assertIs(instrument.judge(doc)["conditions"][
            "no_unattributed_writes_outside_the_authorized_root"], False)
        self.assertTrue(instrument.judge(TestJudgePoisoning().base_envelope())["conditions"][
            "no_unattributed_writes_outside_the_authorized_root"])


class TestHeadlessLegGrading(unittest.TestCase):
    """无窗口腿（H/I）与窗口腿必须用同一把尺：孤儿进程、结果列、预检重跑都不能缺。"""

    def headless_record(self, directory: pathlib.Path, **extra) -> dict:
        return headless_record(directory, **extra)

    def grade(self, record: dict, **kwargs):
        options = {"expect_code": None, "expect_change": None,
                   "workspace_id": "ws-0a1b2c3d4e", "expect_start": True}
        options.update(kwargs)
        return instrument.grade_headless(record, **options)

    def test_healthy_headless_leg_passes_the_shared_criteria(self):
        record = self.grade(self.headless_record(fresh("hl1")))
        self.assertEqual(record["verdict"], "PASS", record.get("failed_checks"))
        self.assertIs(record["checks"]["no_orphan_product_processes"], True)
        self.assertIs(record["checks"]["checkpoint_result_fields_checked"], True)
        self.assertIs(record["checks"]["preflight_rechecked_after_recovery"], True)
        self.assertIs(record["checks"]["closure_result_columns_measured"], True)
        # 规格必须随读数一起落盘：judge 里"哪些腿该被要求"就是从这里派的，
        # 没有它，判据只能按"checks 里有没有这个键"取集合 —— 那对每条腿都成立。
        self.assertIs(record["spec"]["expect_start"], True)

    def test_headless_leg_without_the_closure_columns_is_red(self):
        """起了服务又被正常关掉的那条腿，缺 检查点 PASSIVE/TRUNCATE 两行就是缺测。"""
        record = self.headless_record(fresh("hl1b"))
        record["backend_log_named_lines"] = [RECOVERY_LINE,
                                             "[HCIS] 兼容性预检 = COMPATIBLE · 库 = D:\\x"]
        graded = self.grade(record)
        self.assertEqual(graded["verdict"], "FAIL", graded.get("failed_checks"))
        self.assertIn("closure_result_columns_measured", graded["failed_checks"])

    def test_missing_orphan_reading_is_red_not_absent_green(self):
        """上一版 H/I 根本没有这条读数，judge 里那条孤儿判据因此对它们空转。"""
        record = self.grade(self.headless_record(fresh("hl2"),
                                                 orphan_product_processes=None))
        self.assertEqual(record["verdict"], "FAIL")
        self.assertIn("no_orphan_product_processes", record["failed_checks"])
        del_record = self.headless_record(fresh("hl3"))
        del del_record["orphan_product_processes"]
        record = self.grade(del_record)
        self.assertIn("no_orphan_product_processes", record["failed_checks"])
        leftover = self.headless_record(fresh("hl4"))
        leftover["orphan_product_processes"] = [{"pid": 4242, "name": "HCIS-Runtime.exe"}]
        record = self.grade(leftover)
        self.assertIn("no_orphan_product_processes", record["failed_checks"])

    def test_recovery_line_without_prefilter_line_is_red(self):
        record = self.grade(self.headless_record(
            fresh("hl5"), backend_log_named_lines=[RECOVERY_LINE]))
        self.assertIn("preflight_rechecked_after_recovery", record["failed_checks"])

    def test_killed_leg_does_not_have_to_carry_a_completed_checkpoint(self):
        """中断在提交之前那条腿本来没有完整恢复：结果列判据必须跳过它，而不是判它红。"""
        root = fresh("hl6")
        kill, landing, post = self.landed(root)
        record = self.grade(self.headless_record(
            root, port_file_written=False,
            startup_error={"code": None}, kill=kill,
            interruption_landing=landing, post_termination_sidecars=post,
            backend_log_named_lines=[]),
            expect_start=False)
        self.assertNotIn("checkpoint_result_fields_checked", record["failed_checks"])
        self.assertNotIn("preflight_rechecked_after_recovery", record["failed_checks"])
        self.assertNotIn("closure_result_columns_measured", record["failed_checks"])
        self.assertIs(record["spec"]["expect_start"], False)

    def test_converge_leg_must_actually_merge(self):
        """收敛腿 expect_change=True：重起之后没把待合并帧合进原件，就是没量到"安全收敛"。"""
        root = fresh("hl6b")
        record = self.grade(self.headless_record(root), expect_start=True, expect_change=True)
        self.assertIs(record["checks"]["data_changed_when_expected"], False)
        self.assertEqual(record["verdict"], "FAIL")
        moved = self.headless_record(
            root, sidecars_after={"db": dict(sidecar(root / "hcis.db"), sha256="merged"),
                                  "wal": sidecar(root / "hcis.db-wal", present=False),
                                  "shm": sidecar(root / "hcis.db-shm", present=False)})
        self.assertIs(self.grade(moved, expect_start=True,
                                 expect_change=True)["verdict"], "PASS")

    def test_missed_interruption_window_is_blocked_never_red_never_green(self):
        """第十轮实测到的量具缺陷：恢复在我们动手之前跑完了，红项（原件被改）却记到产品头上。
        现在没抓到窗口必须是 BLOCKED_INJECTION —— 既不是 FAIL，也不是 PASS。"""
        for label, mutation in (
                ("no recovery dir at all", lambda: {"fresh_dirs": [], "outcome_lines": []}),
                ("outcome already printed", lambda: {"fresh_dirs": ["wal-r"],
                                                     "outcome_lines": ["[HCIS] WAL 恢复 = x"]}),
                ("active db already modified", lambda: {"fresh_dirs": ["wal-r"],
                                                        "outcome_lines": [],
                                                        "db_sha_before": "different"}),
                ("active db unreadable at kill", lambda: {"fresh_dirs": ["wal-r"],
                                                          "outcome_lines": [],
                                                          "unreadable_at_kill": True})):
            root = fresh("hl6c")
            window = mutation()
            unreadable = window.pop("unreadable_at_kill", False)
            row = instrument.interruption_window(
                fresh_dirs=window["fresh_dirs"], outcome_lines=window["outcome_lines"],
                db_state_at_kill=sidecar(root / "hcis.db", readable=not unreadable),
                db_sha_before=window.get("db_sha_before", "abc123"))
            self.assertIs(row["window_caught"], False, label)
            self.assertIsNot(row["missed_because"], None, label)
            record = self.grade(self.headless_record(
                root, port_file_written=False, startup_error={"code": None}, kill=row,
                backend_log_named_lines=[]), expect_start=False, expect_change=False)
            self.assertIs(record["verdict"], "BLOCKED_INJECTION", label)
            self.assertEqual(record["failed_checks"], ["interruption_window_caught"], label)

    def landed(self, root: pathlib.Path) -> tuple:
        """一条"抓到窗口、刀也确证落下"的 kill/landing/事后读数三件套。"""
        db = root / "hcis.db"
        kill = instrument.interruption_window(
            fresh_dirs=["wal-r"], outcome_lines=[],
            db_state_at_kill=sidecar(db), db_sha_before="abc123")
        kill["termination"] = {"confirmed": True, "exit_code": 1}
        post = {"db": sidecar(db), "wal": sidecar(pathlib.Path(str(db) + "-wal"))}
        landing = instrument.interruption_landed(
            kill=kill, post_termination=post,
            db_before=sidecar(db), wal_before=sidecar(pathlib.Path(str(db) + "-wal")))
        return kill, landing, post

    def test_caught_window_is_graded_on_its_own_readings(self):
        """正对照：同一把尺，抓到了就必须继续按产品的读数判，不许把 BLOCKED 当默认挡箭牌。"""
        root = fresh("hl6d")
        kill, landing, post = self.landed(root)
        self.assertIs(landing["landed"], True, landing.get("reasons"))
        record = self.grade(self.headless_record(
            root, port_file_written=False, startup_error={"code": None}, kill=kill,
            interruption_landing=landing, post_termination_sidecars=post,
            backend_log_named_lines=[]), expect_start=False, expect_change=False)
        self.assertIs(record["verdict"], "PASS", record.get("failed_checks"))

    def test_interruption_landing_needs_confirmation_and_unchanged_bytes(self):
        """`window_caught` 只是必要条件：刀没落下、或落下之后原件又变了，都不算这一刀打中。

        第十三轮实测：窗口抓到了，刀落在活动检查点之后，事后读到"原件被改"其实是恢复跑完
        的正常结果。四个分量逐个拆开注入，另一侧同一组读数必须判绿（不是恒红的门）。
        """
        root = fresh("hl6f")
        db = root / "hcis.db"
        wal = pathlib.Path(str(db) + "-wal")

        def landing_with(*, termination=None, db_after=None, wal_after=None,
                         wal_before=None):
            kill = instrument.interruption_window(
                fresh_dirs=["wal-r"], outcome_lines=[],
                db_state_at_kill=sidecar(db), db_sha_before="abc123")
            if termination is not None:
                kill["termination"] = termination
            return instrument.interruption_landed(
                kill=kill,
                post_termination={"db": db_after if db_after is not None else sidecar(db),
                                  "wal": wal_after if wal_after is not None else sidecar(wal)},
                db_before=sidecar(db),
                wal_before=wal_before if wal_before is not None else sidecar(wal))

        good = landing_with(termination={"confirmed": True})
        self.assertIs(good["landed"], True, good.get("reasons"))
        self.assertEqual(good["reasons"], [])

        cases = (
            ("termination never confirmed", {"termination": {}},
             "TERMINATION_NOT_CONFIRMED"),
            ("termination key absent", {}, "TERMINATION_NOT_CONFIRMED"),
            ("db changed after the knife", {"termination": {"confirmed": True},
                                            "db_after": dict(sidecar(db), sha256="changed")},
             "ACTIVE_DB_CHANGED_AFTER_TERMINATION"),
            ("db unreadable after the knife", {"termination": {"confirmed": True},
                                               "db_after": sidecar(db, readable=False)},
             "ACTIVE_DB_UNREADABLE_AFTER_TERMINATION"),
            ("pending wal consumed", {"termination": {"confirmed": True},
                                      "wal_after": dict(sidecar(wal), size=0, sha256="e3b0")},
             "WAL_CHANGED_AFTER_TERMINATION"),
            ("pending wal unreadable", {"termination": {"confirmed": True},
                                        "wal_after": sidecar(wal, readable=False)},
             "WAL_UNREADABLE_AFTER_TERMINATION"),
            # 两侧都"读不出/没有"时，[] == [] 会把缺测冒充成一致 —— 与 caught 同一条规矩。
            ("no pending wal to interrupt", {"termination": {"confirmed": True},
                                             "wal_before": sidecar(wal, present=False),
                                             "wal_after": sidecar(wal, present=False)},
             "NO_PENDING_WAL_BEFORE_THE_KNIFE"))
        for label, kwargs, expected in cases:
            row = landing_with(**kwargs)
            self.assertIs(row["landed"], False, label)
            self.assertIn(expected, row["reasons"], label)

    def test_caught_window_without_a_landed_knife_is_blocked(self):
        """抓到窗口但刀没确认落下 ⇒ 这一腿量的不是"提交之前的中断"，BLOCKED，绝不记产品红/绿。"""
        root = fresh("hl6g")
        kill = instrument.interruption_window(fresh_dirs=["wal-r"], outcome_lines=[],
                                              db_state_at_kill=sidecar(root / "hcis.db"),
                                              db_sha_before="abc123")
        self.assertIs(kill["window_caught"], True)
        for label, landing in (
                ("never measured", None),
                ("termination unconfirmed",
                 {"landed": False, "reasons": ["TERMINATION_NOT_CONFIRMED"]}),
                ("db changed after the knife",
                 {"landed": False, "reasons": ["ACTIVE_DB_CHANGED_AFTER_TERMINATION"]})):
            record = self.grade(self.headless_record(
                root, port_file_written=False, startup_error={"code": None}, kill=kill,
                interruption_landing=landing, backend_log_named_lines=[]),
                expect_start=False, expect_change=False)
            self.assertIs(record["verdict"], "BLOCKED_INJECTION", label)
            self.assertEqual(record["failed_checks"], ["interruption_landed"], label)

    def snapshot_dir(self, root: pathlib.Path) -> dict:
        return {"wal-recovery-1": {"dir": str(root / "wal-recovery-1"),
                                   "snapshot_files": ["hcis.db"],
                                   "snapshot_sha": {"hcis.db": "half-written"}}}

    def test_half_written_snapshot_is_excused_only_when_the_knife_landed(self):
        """被硬杀在快照写到一半：半份副本是这一腿制造的**状态本身**，不是产品写坏了证据。

        但这条例外只对"刀确证落下"的那一刀成立 —— 没有中断的腿（H 例）上同样的半份快照
        必须照旧判红，否则这条判据就被这一条例外吃空了。
        """
        root = fresh("hl6h")
        kill, landing, post = self.landed(root)
        excused = self.grade(self.headless_record(
            root, port_file_written=False, startup_error={"code": None}, kill=kill,
            interruption_landing=landing, post_termination_sidecars=post,
            backend_log_named_lines=[], recovery_dirs_created_by_this_leg=self.snapshot_dir(root)),
            expect_start=False, expect_change=False)
        self.assertIs(excused["verdict"], "PASS", excused.get("failed_checks"))
        self.assertIs(excused["checks"]["no_half_written_recovery_evidence"], True)
        # 例外不许把读数一起藏掉：半份副本的摘要照样落在信封里。
        self.assertEqual(excused["observed"]["snapshot_readings"],
                         {"wal-recovery-1": {"hcis.db": "half-written"}})
        self.assertEqual(excused["observed"]["snapshot_matches_original"], [False])

        # 反例：同一条腿但没有"中断"这回事 —— 半份快照就是缺测/写坏，照旧红。
        no_knife = self.grade(self.headless_record(
            root, port_file_written=False, startup_error={"code": None}, kill=None,
            backend_log_named_lines=[], recovery_dirs_created_by_this_leg=self.snapshot_dir(root)),
            expect_start=False, expect_change=False)
        self.assertIs(no_knife["verdict"], "FAIL")
        self.assertIn("no_half_written_recovery_evidence", no_knife["failed_checks"])

    def test_two_none_hashes_are_not_a_caught_window(self):
        """两侧都"读不出哈希"时 None==None 会把没测冒充成一致 —— 必须不算抓到。"""
        root = fresh("hl6e")
        row = instrument.interruption_window(
            fresh_dirs=["wal-r"], outcome_lines=[],
            db_state_at_kill={"path": str(root / "hcis.db"), "present": True,
                              "size": 10, "sha256": None},
            db_sha_before=None)
        self.assertIs(row["window_caught"], False)
        self.assertEqual(row["missed_because"], "ACTIVE_DB_MODIFIED_OR_UNREADABLE_AT_KILL")


class TestPreflightRecheckCriterion(unittest.TestCase):
    def test_window_leg_that_authorized_recovery_must_show_the_recheck_line(self):
        root = fresh("pf")
        leg = window_leg(root)
        leg["backend_log_named_lines"] = [RECOVERY_LINE,
                                          "[HCIS] 兼容性预检 = COMPATIBLE · 库 = D:\\x"]
        criteria, _ = instrument.checks(leg, spec(expect_recovery=True, expect_screen=True,
                                                  expect_change=True, expect_code=None,
                                                  expect_start=True))
        self.assertIs(criteria["preflight_rechecked_after_recovery"], True)
        self.assertIs(criteria["checkpoint_result_fields_checked"], True)
        silent = window_leg(root)
        silent["backend_log_named_lines"] = ["[HCIS] WAL 恢复 = DATABASE_RECOVERY_COMPLETE"]
        criteria, _ = instrument.checks(silent, spec(expect_recovery=True, expect_screen=True,
                                                     expect_change=True, expect_code=None,
                                                     expect_start=True))
        self.assertIs(criteria["preflight_rechecked_after_recovery"], False)
        # 没被授权恢复的腿不许靠这条充数，也不该被它判红。
        untouched = instrument.checks(window_leg(root), spec(expect_recovery=False))[0]
        self.assertIs(untouched["preflight_rechecked_after_recovery"], True)


class TestStreamNamingAndOrder(unittest.TestCase):
    """RC1-D13-INS-42/43：腿在 results 里的键名与它自己的 case 名可以不同（H/I 就是），
    而磁盘那行写的是 case 名 —— 按键名配对会把"已经落盘"说成"没落盘"。
    另一半教训：根外落点复核必须排在 results **之后**，否则扫的是一份还没有腿的信封。"""

    def stream_with(self, directory: pathlib.Path, rows: list) -> pathlib.Path:
        path = directory / "legs.jsonl"
        path.write_text("\n".join(json.dumps(row, ensure_ascii=False) for row in rows) + "\n",
                        encoding="utf-8", newline="\n")
        return path

    def test_key_name_may_differ_from_case_name(self):
        directory = fresh("name1")
        instrument.RAW_STREAM = self.stream_with(directory, [
            {"case": "H_backup_destination_unusable", "verdict": "PASS"},
            {"case": "A_normal_no_wal", "verdict": "PASS"}])
        self.addCleanup(setattr, instrument, "RAW_STREAM", None)
        envelope = {"results": {"A_normal_no_wal": {"case": "A_normal_no_wal",
                                                    "verdict": "PASS"},
                                "H_headless": {"case": "H_backup_destination_unusable",
                                               "verdict": "PASS"}}}
        disk = instrument.stream_back(envelope)
        self.assertEqual(disk["missing_from_disk"], [], disk)
        self.assertEqual(disk["verdict_mismatches"], [], disk)
        self.assertEqual(disk["graded_legs"], 2)
        self.assertIs(instrument.judge(envelope | {"conditions": {}, "partial_run": False,
                                                   "dry_run": False,
                                                   "external_isolation": {}})
                      ["conditions"]["raw_measurements_written_before_judging"], True)

    def test_leg_that_never_reached_disk_is_named(self):
        directory = fresh("name2")
        instrument.RAW_STREAM = self.stream_with(directory, [
            {"case": "A_normal_no_wal", "verdict": "PASS"}])
        self.addCleanup(setattr, instrument, "RAW_STREAM", None)
        envelope = {"results": {"A_normal_no_wal": {"case": "A_normal_no_wal",
                                                    "verdict": "PASS"},
                                "H_headless": {"case": "H_backup_destination_unusable",
                                               "verdict": "PASS"}}}
        disk = instrument.stream_back(envelope)
        self.assertEqual(disk["missing_from_disk"],
                         ["H_backup_destination_unusable(H_headless)"], disk)

    def test_disk_verdict_that_differs_is_a_mismatch(self):
        directory = fresh("name3")
        instrument.RAW_STREAM = self.stream_with(directory, [
            {"case": "A_normal_no_wal", "verdict": "FAIL"}])
        self.addCleanup(setattr, instrument, "RAW_STREAM", None)
        disk = instrument.stream_back({"results": {
            "A_normal_no_wal": {"case": "A_normal_no_wal", "verdict": "PASS"}}})
        self.assertEqual(disk["verdict_mismatches"],
                         ["A_normal_no_wal:PASS!=FAIL"], disk)

    def test_isolation_is_computed_after_results_are_assigned(self):
        source = ast.parse(BATTERY.read_text(encoding="utf-8"))
        main = next(node for node in ast.walk(source)
                    if isinstance(node, ast.FunctionDef) and node.name == "main")

        def line_of(attribute_or_key: str) -> int:
            for node in ast.walk(main):
                if not isinstance(node, ast.Assign):
                    continue
                for target in node.targets:
                    if (isinstance(target, ast.Subscript) and isinstance(target.value, ast.Name)
                            and target.value.id == "envelope"
                            and isinstance(target.slice, ast.Constant)
                            and target.slice.value == attribute_or_key):
                        return node.lineno
            raise AssertionError("main() 里找不到对 envelope[%r] 的赋值" % attribute_or_key)

        results_at = line_of("results")
        isolation_at = line_of("external_isolation")
        self.assertLess(results_at, isolation_at,
                        "顺序又反回去了：results=%d external_isolation=%d" % (
                            results_at, isolation_at))

    def test_recovery_dirs_reading_records_its_own_path(self):
        """回滚证据的落点必须是**记录在案的路径**，不然"所有落点都在根内"少了一整块。"""
        directory = fresh("recdirs") / "runtime"
        (directory / "wal-recovery-1" / "snapshot").mkdir(parents=True)
        (directory / "wal-recovery-1" / "snapshot" / "hcis.db").write_bytes(b"x")
        found = instrument.recovery_dirs(directory)
        self.assertEqual(sorted(found), ["wal-recovery-1"], found)
        row = found["wal-recovery-1"]
        self.assertEqual(row["dir"], str(directory / "wal-recovery-1"))
        self.assertIn("hcis.db", row["snapshot_sha"])
        scan = instrument.recorded_paths({"results": {"X": {"recovery_dirs_created_by_this_leg":
                                                                row}}})
        self.assertEqual(scan["violations"], [], scan)
        self.assertIn("dir", scan["keys"])

    def test_required_path_keys_are_a_deny_list_not_a_hope(self):
        """必需清单里的键必须真是量具会记的键；记不下的键写进必需清单 = 那条判据永不成立。"""
        source = BATTERY.read_text(encoding="utf-8")
        for key in instrument.PATH_KEYS_REQUIRED:
            self.assertIn('"%s"' % key, source, "必需路径键 %s 从没被记进任何读数" % key)
        self.assertEqual(len(instrument.PATH_KEYS_REQUIRED),
                         len(set(instrument.PATH_KEYS_REQUIRED)))
        self.assertTrue(set(instrument.PATH_KEYS_REQUIRED) <= set(instrument.PATH_KEYS))


@unittest.skipUnless(ROUND_REF is not None,
                     "还没有由当前这一版量具量出来的轮次（跑完整轮后自动生效）；"
                     "被拒的陈旧轮：%s" % ROUND_SELECTION["rejected_stale"])
class TestRealRoundDerivability(unittest.TestCase):
    """拿**由当前这一版量具量出来的那一轮**的真读数验判据的原料。

    为什么按量具哈希选轮：判据换了行形状（检查点从一组变两组）之后，旧轮那些行
    就不是这一把尺量过的东西。Owner 的口径是"量具一改，历史数字作废"，
    所以这里不做双格式兼容去把旧轮说成新判据的证据 —— 旧轮由 TestRoundResolver
    专门证明"会被拒选"，新轮一落盘这条就自动生效。
    """

    def setUp(self):
        self.doc = json.loads(ROUND_REF.read_text(encoding="utf-8"))

    def test_recovery_lines_are_parseable_and_the_failure_is_visible(self):
        """真读数里既要有"跑完了"的行（两组列都自洽），也要有"没跑完"的行（红得看得见）。

        只验前一半会让量具错过真正要紧的那件事：恢复失败时它必须**报出自洽性为假**，
        而不是悄悄留下一行看起来成功的东西。
        """
        complete, refused, unparsed = [], [], []
        for name, node in (self.doc.get("results") or {}).items():
            if not isinstance(node, dict):
                continue
            fields = instrument.checkpoint_fields(node)
            if not fields["present"]:
                continue
            if fields["parse_error"]:
                unparsed.append((name, fields))
                continue
            (complete if fields["state"] == "DATABASE_RECOVERY_COMPLETE" else refused).append(
                (name, fields))
            self.assertEqual(instrument.checkpoint_self_consistent(fields),
                             fields["state"] == "DATABASE_RECOVERY_COMPLETE",
                             "%s 的自洽判定与它的状态不一致：%s" % (name, fields))
        self.assertEqual(unparsed, [], "有恢复行读不出两组列：%s" % unparsed)
        self.assertGreaterEqual(len(complete), 2, complete)
        self.assertGreaterEqual(len(refused), 1,
                                "整轮没有一次失败的恢复可看，这条检查是空转：%s" % refused)
        for name, fields in refused:
            self.assertEqual(sorted(fields["stages"]), ["副本", "活动"],
                             "%s 失败了连两组列都没印：%s" % (name, fields))
            self.assertTrue(any(row.get("busy") != "0" or row.get("complete") != "True"
                                or row.get("log") == "0"
                                for row in fields["stages"].values()),
                            "%s 失败了却印出一列成功：%s" % (name, fields))
        for name, fields in complete:
            self.assertGreater(int(fields["stages"]["副本"]["log"]), 0,
                               "%s 的副本那一组是 0 帧：那说明这一腿根本没量到待合并的 WAL" % name)

    def test_closure_columns_are_readable_on_the_legs_that_started(self):
        """PHASE 6 那两行结果列在真日志里必须读得回来（这一条盯的是量具的针漏不漏）。"""
        started, closed = 0, 0
        for name, node in (self.doc.get("results") or {}).items():
            if not isinstance(node, dict):
                continue
            if (node.get("spec") or {}).get("expect_start") is not True:
                continue
            started += 1
            readings = instrument.closure_readings(node)
            if readings["line"] is None:
                continue
            closed += 1
            self.assertEqual(readings["reason"], "CHECKPOINTED", (name, readings))
            self.assertTrue(instrument.closure_self_consistent(node), (name, readings))
        self.assertGreaterEqual(started, 2, "这一轮没有腿真把服务起来过：%d" % started)
        self.assertEqual(closed, started,
                         "起过服务又被正常关掉的腿里，有 %d 条没印关闭收尾（针漏了还是产品没走那一步？）"
                         % (started - closed))

    def test_every_graded_leg_really_read_its_db_and_wal_bytes(self):
        checked = 0
        for name, node in (self.doc.get("results") or {}).items():
            if not isinstance(node, dict) or "before" not in node or "after" not in node:
                continue
            checked += 1
            for side in ("before", "after"):
                self.assertTrue(instrument.bytes_provably_read(node[side]["sidecars"]),
                                "%s 的 %s 侧字节读数不成立" % (name, side))
        self.assertGreaterEqual(checked, 8, "只有 %d 条腿有两侧读数，样本太少" % checked)

    def test_the_round_pinned_the_artifacts_and_the_instrument_it_was_measured_on(self):
        measured = self.doc.get("measured_on") or {}
        self.assertEqual(measured.get("instrument_source_sha256"), instrument.sha(BATTERY),
                         "选轮与对账用的不是同一个哈希")
        self.assertTrue(str(measured.get("shell_exe_sha256") or "").startswith(
            instrument.EXPECTED_SHELL_PREFIX))
        self.assertTrue(str(measured.get("runtime_exe_sha256") or "").startswith(
            instrument.EXPECTED_RUNTIME_PREFIX))
        # 被拒的那些腿必须是"具名安全拒绝 + 字节未动"，不是无声降级。两类记录形状不同：
        # 窗口腿把拒绝放在 startup_error_payload、两侧读数在 before/after；无窗口腿放在
        # startup_error 与 sidecars_before/after —— 只读一种会把另一种当成"没拒绝"判红（假红不是牙齿）。
        def refusal(node):
            return (node.get("startup_error_payload") or node.get("startup_error") or {})

        def sides(node):
            if "before" in node and "after" in node:
                return node["before"]["sidecars"], node["after"]["sidecars"]
            return node["sidecars_before"], node["sidecars_after"]

        checked, kept_snapshot = [], []
        for name, node in (self.doc.get("results") or {}).items():
            spec = node.get("spec") or {} if isinstance(node, dict) else {}
            if not isinstance(node, dict) or spec.get("expect_change") is not False:
                continue
            if spec.get("expect_code") is None:
                continue  # 被硬杀那一腿没有"拒绝"可言，下面按它自己的形状单独量
            checked.append(name)
            self.assertIn(refusal(node).get("code"), instrument.SAFE_REFUSALS,
                          (name, refusal(node).get("code")))
            before, after = sides(node)
            self.assertEqual(before["db"]["sha256"], after["db"]["sha256"], name)
            self.assertTrue(instrument.bytes_provably_read(before)
                            and instrument.bytes_provably_read(after), name)
            dirs = node.get("recovery_dirs_created_by_this_leg") or {}
            if dirs:
                # 动手之后才拒的那一类（帧被校验和判死）：留下的快照必须逐字节等于原件，
                # 否则"回滚证据"只是目录名。
                kept_snapshot.append(name)
                db_name = pathlib.Path(before["db"]["path"]).name
                self.assertTrue(all((row.get("snapshot_sha") or {}).get(db_name)
                                    == before["db"]["sha256"] for row in dirs.values()),
                                (name, "快照与原件不一致"))
            else:
                self.assertEqual(dirs, {}, name)
        self.assertGreaterEqual(len(checked), 6, "具名拒绝的腿太少，样本不足以证明这把尺在跑：%s" % checked)
        self.assertTrue(kept_snapshot, "这一轮没有一条腿是『先动手再拒』，快照那条分支没被量到")
        # 被硬杀在提交之前那一腿**不该**有错误文件（它不是被拒，是被人杀了）；它要量的是
        # "真打到了中断点 + 原件未动 + 快照在场"，与上面那一组不同的形状。
        kill = (self.doc.get("results") or {}).get("I_kill_leg") or {}
        self.assertIs((kill.get("kill") or {}).get("window_caught"), True, kill.get("kill"))
        self.assertIsNone((kill.get("kill") or {}).get("missed_because"))
        # 抓到窗口还不够：刀必须确证落下（进程退出确认 + 事后原件与 WAL 逐字节没变）。
        landing = kill.get("interruption_landing") or {}
        self.assertIs(landing.get("landed"), True, landing)
        self.assertEqual(landing.get("reasons"), [], landing)
        self.assertIs((kill.get("kill") or {}).get("termination", {}).get("confirmed"), True,
                      kill.get("kill"))
        kill_before, kill_after = sides(kill)
        self.assertEqual(kill_before["db"]["sha256"], kill_after["db"]["sha256"])
        self.assertEqual(kill_before["wal"]["sha256"], kill_after["wal"]["sha256"])
        self.assertTrue(kill.get("recovery_dirs_created_by_this_leg"), "中断那一轮没有留下快照证据")


class TestRoundResolver(unittest.TestCase):
    """选轮这件事本身也要双向标定：陈旧轮必须被点名拒掉，同哈希的必须被选中，
    读不动的信封不许被当成"没有候选"。"""

    def envelope(self, directory: pathlib.Path, tag: str, recorded) -> pathlib.Path:
        directory.mkdir(parents=True, exist_ok=True)
        path = directory / ("D1_3R_WAL_RECOVERY_D13RW%s.raw-measurements.json" % tag)
        payload = {"run_id": "D13RW" + tag, "measured_on": {"instrument_source_sha256": recorded}}
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8", newline="\n")
        return path

    def test_same_hash_is_selected_and_stale_ones_are_named(self):
        directory = fresh("resolver")
        current = instrument.sha(BATTERY)
        self.envelope(directory, "000000T000000A", "deadbeef" * 8)
        chosen = self.envelope(directory, "000000T000001B", current)
        (directory / "D1_3R_WAL_RECOVERY_D13RW000000T000002C.raw-measurements.json").write_text(
            "{ 这不是 JSON", encoding="utf-8", newline="\n")
        found, report = resolve_instrument_round(directory)
        self.assertEqual(found, chosen)
        self.assertEqual(report["selected"], str(chosen))
        self.assertEqual(report["rejected_stale"], ["D13RW000000T000000A"], report)
        self.assertEqual(report["unreadable"], ["D13RW000000T000002C"], report)

    def test_no_matching_round_is_reported_as_absent_not_clean(self):
        directory = fresh("resolver2")
        self.envelope(directory, "000000T000003D", "0" * 64)
        found, report = resolve_instrument_round(directory)
        self.assertIsNone(found)
        self.assertIsNone(report["selected"])
        self.assertEqual(len(report["rejected_stale"]), 1, report)

    def test_a_partial_round_on_the_same_instrument_is_not_a_candidate(self):
        """单腿探针与全轮同一版量具：只比哈希会把"只跑了 I"当成能派生判据的一轮。"""
        directory = fresh("resolver3")
        current = instrument.sha(BATTERY)
        partial = self.envelope(directory, "000000T000004E", current)
        payload = json.loads(partial.read_text(encoding="utf-8"))
        payload["partial_run"] = True
        partial.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8", newline="\n")
        found, report = resolve_instrument_round(directory)
        self.assertIsNone(found, "探针轮被当成了可派生的一轮")
        self.assertEqual(report["rejected_partial"], ["D13RW000000T000004E"], report)
        full = self.envelope(directory, "000000T000005F", current)
        found, report = resolve_instrument_round(directory)
        self.assertEqual(found, full, "把探针拒了顺手把整轮也拒掉 = 半个空转")
        self.assertEqual(report["rejected_partial"], ["D13RW000000T000004E"], report)

    def test_the_rounds_already_on_disk_are_stale_for_this_instrument(self):
        """旧轮一定选不上（这条就是"量具一改，历史数字作废"的机器化说法）。"""
        present = [path for path in STALE_ROUNDS if path.is_file()]
        if not present:
            self.skipTest("旧轮的信封不在场，无法证明解析器会拒选它")
        for path in present:
            recorded = (json.loads(path.read_text(encoding="utf-8")).get("measured_on")
                        or {}).get("instrument_source_sha256")
            self.assertNotEqual(recorded, instrument.sha(BATTERY),
                                "旧轮的哈希与当前量具一致 ⇒ 这条'作废'断言已经不成立，"
                                "改由选中的那一轮去量：%s" % path.name)


LAUNCHER = ROOT / "desktop" / "hcis_desktop.py"
MAIN_RS = ROOT / "hcis" / "frontend" / "src-tauri" / "src" / "main.rs"
SHELL_HTML = ROOT / "hcis" / "frontend" / "src-tauri" / "desktop-shell" / "index.html"


def launcher_print_expression(needle: str) -> str:
    """从启动器源码里把"印那一行"的表达式原样取出来（不抄、不改）。

    这样这份契约是**活的**：有人改了运行时那行文案，这里 eval 出来的就是新样子，
    量具的正则读不回两组列 ⇒ 测试红；而如果把文案抄进测试再比对，改文案永远发现不了。
    """
    text = LAUNCHER.read_text(encoding="utf-8")
    tree = ast.parse(text)
    hits = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id == "print"):
            continue
        for arg in node.args:
            source = ast.get_source_segment(text, arg) or ""
            if needle in source:
                hits.append(source)
    if len(hits) != 1:
        raise AssertionError("印 %r 的 print 表达式应该只有一处，实测 %d 处" % (needle, len(hits)))
    return hits[0]


def launcher_nested_function(name: str) -> str:
    text = LAUNCHER.read_text(encoding="utf-8")
    tree = ast.parse(text)
    found = [ast.get_source_segment(text, node) or "" for node in ast.walk(tree)
             if isinstance(node, ast.FunctionDef) and node.name == name]
    if len(found) != 1:
        raise AssertionError("%s 的定义应该只有一处，实测 %d 处" % (name, len(found)))
    return found[0]


def launcher_render(needle: str, namespace: dict) -> str:
    """把启动器那处 print 的表达式取出来、放进括号里 eval（原表达式跨好几行，
    离开了 print 的圆括号就不再是合法的续行）。"""
    return eval("(\n" + launcher_print_expression(needle) + "\n)", namespace)


RECOVERY_STEPS = {
    "copy_passive": {"busy": 0, "log_frames": 2, "checkpointed_frames": 2, "complete": True},
    "active_checkpoint": {"busy": 0, "log_frames": 0, "checkpointed_frames": 0, "complete": True},
    "copy_integrity": "ok", "active_integrity": "ok",
    "active_census_before": {"tables": {"hcis_meta": 3, "sources": 2}},
    "active_census_after": {"tables": {"hcis_meta": 3, "sources": 2}}}
RECOVERY_RESULT = {"state": "DATABASE_RECOVERY_COMPLETE", "reason": "RECOVERY_VALIDATED",
                   "rollback_dir": str(ROOT / "runtime" / "wal-recovery-1"),
                   "steps": RECOVERY_STEPS,
                   "frames": {"parsed_by_us": 2, "accepted_by_sqlite": 2}}
CLOSURE_OK = {"reason": "CHECKPOINTED", "complete": True,
              "state_at_shutdown": "DATABASE_WAL_RECOVERY_REQUIRED",
              "steps": [{"mode": "PASSIVE", "busy": 0, "log_frames": 3,
                         "checkpointed_frames": 3, "executed": True},
                        {"mode": "TRUNCATE", "busy": 0, "log_frames": 0,
                         "checkpointed_frames": 0, "executed": True}]}
CLOSURE_REFUSED = {"reason": "NOT_QUIESCED", "complete": False,
                   "state_at_shutdown": "DATABASE_IN_USE", "steps": []}


class TestDirectiveCaseAnchor(unittest.TestCase):
    """A–L 这十二例的名单来自 Owner 的指令原文，不是量具自己列的清单。

    judge() 里"全部通过"是对 CASES 这个集合说的；如果集合本身能被人缩减而没人报警，
    那"全绿"就是对十一例全绿（独立评审点名的"必需清单不许由被检的那张映射枚举"）。
    """

    DIRECTIVE = ROOT / "preflight" / "directives" / "D1_3_OWNER_DECISION_WAL_RECOVERY.md"

    def directive_cases(self) -> list:
        text = self.DIRECTIVE.read_text(encoding="utf-8")
        start = text.index("## PHASE 5")
        end = text.index("## PHASE 6")
        return [(m.group(1), m.group(2).strip())
                for m in re.finditer(r"^([A-L])\.\s+(.+)$", text[start:end], re.MULTILINE)]

    def test_the_battery_covers_exactly_the_directives_twelve_cases(self):
        cases = self.directive_cases()
        self.assertEqual([letter for letter, _ in cases], list("ABCDEFGHIJKL"),
                         "指令里 A–L 的读法变了，这条锚点要先于判据更新")
        letters = sorted(name.split("_")[0] for name in instrument.CASES)
        self.assertEqual(letters, sorted(letter for letter, _ in cases),
                         "量具的量例集合与指令的 A–L 不再一一对应：%s vs %s"
                         % (letters, sorted(letter for letter, _ in cases)))
        self.assertEqual(len(instrument.CASES), len(cases))

    def test_dropping_a_case_from_the_instrument_is_caught(self):
        """反向对照：少一例就必须在两处（字母集合、条数）都不成立，而不是安静地少跑。"""
        letters = sorted(name.split("_")[0] for name in instrument.CASES)
        for subset in (letters[:-1], sorted(letters[:-1] + ["M"])):
            self.assertNotEqual(subset, letters, subset)


class TestProducerConsumerLineContract(unittest.TestCase):
    """产品印的那两行 ↔ 量具读的那两行：格式漂移必须在这里红，而不是在下一轮里"静默缺测"。"""

    def render_recovery_line(self, result: dict) -> str:
        steps = result.get("steps") or {}
        ns = {"APP_NAME": "HCIS", "recovery_result": result, "steps": steps,
              "pv": steps.get("copy_passive") or {},
              "cp": steps.get("active_checkpoint") or {},
              "frames": result.get("frames") or {}}
        exec(launcher_nested_function("census_line"), ns)
        return launcher_render("WAL 恢复 = ", ns)

    def render_closure_lines(self, closure: dict) -> list:
        ns = {"APP_NAME": "HCIS", "closure": closure}
        return launcher_render("关闭收尾 = ", ns).lstrip("\n").split("\n")

    def test_the_producers_recovery_line_is_readable_and_self_consistent(self):
        line = self.render_recovery_line(RECOVERY_RESULT)
        self.assertIn("检查点(副本)", line, line)
        fields = instrument.checkpoint_fields({"backend_log_named_lines": [line]})
        self.assertIs(fields["present"], True)
        self.assertIsNone(fields["parse_error"])
        self.assertEqual(sorted(fields["stages"]), ["副本", "活动"])
        self.assertEqual(fields["stages"]["副本"],
                         {"busy": "0", "log": "2", "checkpointed": "2", "complete": "True"})
        self.assertEqual(fields["frames"], {"parsed": "2", "accepted": "2"})
        self.assertEqual(fields["integrity"], {"copy": "ok", "active": "ok"})
        self.assertEqual(fields["state"], "DATABASE_RECOVERY_COMPLETE")
        self.assertIn("活动库记录 前=2 张表/合计 5 后=2 张表/合计 5", line)
        self.assertTrue(instrument.checkpoint_self_consistent(fields), fields)

    def test_a_producer_without_checkpoint_readings_prints_none_and_reads_red(self):
        """这一步必须看得见：恢复没跑成时那行印的是 busy=None log=None，
        量具要把它读成"列在但值为 None ⇒ 不自洽"，而不是"读不到所以不算它红"。"""
        empty = {"state": "DATABASE_RECOVERY_UNSAFE", "reason": "WORKING_COPY_WRITE_FAILED",
                 "rollback_dir": None, "steps": {}, "frames": {}}
        line = self.render_recovery_line(empty)
        self.assertIn("busy=None", line, line)
        self.assertIn("无读数", line, line)
        fields = instrument.checkpoint_fields({"backend_log_named_lines": [line]})
        self.assertEqual(fields["state"], "DATABASE_RECOVERY_UNSAFE")
        self.assertEqual(fields["stages"]["副本"]["busy"], "None")
        self.assertEqual(fields["frames"], {"parsed": "None", "accepted": "None"})
        self.assertIs(instrument.checkpoint_self_consistent(fields), False)

    def test_the_contract_breaks_if_the_producer_renames_a_column(self):
        """反向对照：产品那一行的阶段名或完整性段被改掉，量具必须**读不出来**
        （证明上面那条契约不是空转，而是真对着文案的牙齿）。"""
        line = self.render_recovery_line(RECOVERY_RESULT)
        for mutated, token in ((line.replace("检查点(副本)", "检查点"), "STAGES_INCOMPLETE"),
                               (line.replace("完整性 副本=ok 活动=ok · ", ""),
                                "INTEGRITY_MISSING")):
            fields = instrument.checkpoint_fields({"backend_log_named_lines": [mutated]})
            self.assertIn(token, fields["parse_error"] or "", mutated)
            self.assertIs(instrument.checkpoint_self_consistent(fields), False)

    def test_the_producer_does_not_rename_the_recovery_outcome_prefix(self):
        """`window_caught` 三条腿里的一条是"结果行还没印出来"。产品把那行的前缀改掉，
        量具就会把"已经印了"读成"没印" —— 没抓到的中断窗口会被当成抓到了（危险的假绿方向），
        所以这个前缀要对生产者源码差分，两个方向都得能红。"""
        produced = self.render_recovery_line(RECOVERY_RESULT)
        self.assertIn(instrument.RECOVERY_OUTCOME_MARKER, produced, produced)
        self.assertGreaterEqual(len(instrument.RECOVERY_OUTCOME_MARKER), 8,
                                "前缀短到能匹配任意一行，等于没有这条守卫")
        row = instrument.interruption_window(
            fresh_dirs=["wal-r"], outcome_lines=[produced],
            db_state_at_kill=sidecar(fresh("marker") / "hcis.db"), db_sha_before="abc123")
        self.assertIs(row["window_caught"], False, produced)
        self.assertEqual(row["missed_because"], "RECOVERY_OUTCOME_ALREADY_PRINTED_AT_KILL")
        renamed = produced.replace("WAL 恢复 =", "WAL 恢复 →")
        self.assertNotIn(instrument.RECOVERY_OUTCOME_MARKER, renamed,
                         "产品改了前缀而量具还按旧前缀找 —— 这一腿会永远'抓到'")

    def test_the_producers_closure_block_is_readable_per_mode(self):
        lines = self.render_closure_lines(CLOSURE_OK)
        self.assertEqual(len(lines), 3, lines)
        leg = window_leg(fresh("producer"), pair=None)
        leg["backend_log_named_lines"] = lines
        readings = instrument.closure_readings(leg)
        self.assertEqual(readings["reason"], "CHECKPOINTED")
        self.assertEqual(readings["modes_seen"], ["PASSIVE", "TRUNCATE"])
        self.assertTrue(instrument.closure_self_consistent(leg), readings)
        refused = self.render_closure_lines(CLOSURE_REFUSED)
        leg_refused = window_leg(fresh("producer2"))
        leg_refused["backend_log_named_lines"] = refused
        self.assertEqual(instrument.closure_readings(leg_refused)["reason"], "NOT_QUIESCED")
        self.assertIs(instrument.closure_self_consistent(leg_refused), False)


class TestActionLabelContract(unittest.TestCase):
    """三个地方各自钉着同三条按钮文字（启动器、Rust 外壳、内嵌页面）。
    按钮是**按位置**绑定动作的：任何一处换了顺序或措辞，"取消"就可能变成"恢复"。"""

    def launcher_actions(self) -> list:
        text = LAUNCHER.read_text(encoding="utf-8")
        tree = ast.parse(text)
        for node in ast.walk(tree):
            if (isinstance(node, ast.Assign) and isinstance(node.value, (ast.Tuple, ast.List))
                    and any(isinstance(t, ast.Name) and t.id == "RECOVERY_ACTIONS_CN"
                            for t in node.targets)):
                return [item.value for item in node.value.elts]
        raise AssertionError("启动器里没有 RECOVERY_ACTIONS_CN 这个字面量了")

    def rust_labels(self, text: str | None = None) -> list:
        body = text if text is not None else MAIN_RS.read_text(encoding="utf-8")
        match = re.search(r"RECOVERY_ACTION_LABELS[^=]*=\s*\[(.*?)\];", body, re.S)
        if not match:
            raise AssertionError("外壳里找不到 RECOVERY_ACTION_LABELS 的定义")
        return re.findall(r'"([^"]*)"', match.group(1))

    def js_labels(self, text: str | None = None) -> list:
        body = text if text is not None else SHELL_HTML.read_text(encoding="utf-8")
        match = re.search(r"var PINNED_ACTIONS\s*=\s*\[(.*?)\];", body, re.S)
        if not match:
            raise AssertionError("桌面页里找不到 PINNED_ACTIONS 的定义")
        return re.findall(r'"([^"]*)"', match.group(1))

    def test_all_four_sources_pin_the_same_three_labels_in_the_same_order(self):
        expected = list(instrument.ACTIONS_CN)
        self.assertEqual(len(expected), 3, expected)
        for name, got in (("launcher", self.launcher_actions()),
                          ("rust", self.rust_labels()),
                          ("shell-html", self.js_labels())):
            self.assertEqual(got, expected, "%s 那侧的动作文字与量具的常量不一致：%s vs %s"
                             % (name, got, expected))

    def test_a_reorder_or_reword_is_caught_by_the_same_comparison(self):
        swapped = ['"查看详情", "恢复数据库并继续", "取消"']
        drifted = ['"恢复数据库", "查看详情", "取消"']
        for variant in (swapped, drifted):
            rust = re.sub(r'(RECOVERY_ACTION_LABELS[^=]*=\s*\[).*?(\];)',
                          r"\1" + variant[0] + r"\2",
                          MAIN_RS.read_text(encoding="utf-8"), flags=re.S)
            self.assertNotEqual(self.rust_labels(rust), list(instrument.ACTIONS_CN), variant)
            js = re.sub(r'(var PINNED_ACTIONS\s*=\s*\[).*?(\];)',
                        r"\1" + variant[0] + r"\2",
                        SHELL_HTML.read_text(encoding="utf-8"), flags=re.S)
            self.assertNotEqual(self.js_labels(js), list(instrument.ACTIONS_CN), variant)

    def test_a_missing_definition_raises_instead_of_reading_as_empty(self):
        """解析不到定义必须是异常，不能被成"没有标签"再和空清单相等。"""
        with self.assertRaises(AssertionError):
            self.rust_labels("fn main() {}")
        with self.assertRaises(AssertionError):
            self.js_labels("<html></html>")


class TestPixelWitnessRetry(unittest.TestCase):
    """第八轮 G 例的教训：一次窗口枚举为空就把产品的像素见证判红。
    重试只改**采样纪律**，不改判据 —— 所以两向都要能证伪：抓不到必须如实红，抓到必须真在场。"""

    def test_a_pid_with_no_window_times_out_and_says_why_instead_of_faking_success(self):
        shot = instrument.pixel_witness(999999, ROOT / "temp" / "d13r" / "no-such-window.png",
                                        seconds=0.6, gap=0.2)
        self.assertIs(shot["captured"], False)
        self.assertIsNone(shot["attributable"], "抓不到却把 attributable 写成 True/False 之外的值")
        self.assertEqual(shot["reason"], "PIXEL_WITNESS_TIMED_OUT")
        self.assertGreaterEqual(shot["attempts_total"], 1, shot)
        self.assertTrue(all(row.get("reason") == "NO_TITLED_WINDOW" for row in shot["attempts"]),
                        shot)

    def test_a_window_that_appears_late_is_still_witnessed(self):
        """正对照：枚举前两次为空、第三次给一个真存在的窗口，抓取必须成功 ——
        这条证明"重试"真的在重采样，而不是把同一个空样本重复三遍。"""
        directory = fresh("pixel")
        window = {"hwnd": 1234, "title": "Histora — 启动失败 [WORKSPACE_PERMISSION_DENIED]",
                  "class": "Chrome_WidgetWin_1"}
        samples = [[], [], [window]]
        calls = {"enumerate": 0, "capture": 0}
        original_windows, original_capture = instrument.m.windows_for, instrument.p4.capture_screen_dc

        def fake_windows(pid):
            calls["enumerate"] += 1
            return samples[min(calls["enumerate"] - 1, len(samples) - 1)]

        def fake_capture(hwnd, destination):
            calls["capture"] += 1
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(b"\x89PNG" + bytes(str(hwnd), "utf-8"))
            return {"captured": True, "attributable": True, "expected_hwnd": hwnd,
                    "png": str(destination), "png_sha256": instrument.sha(destination),
                    "reason": "OK"}
        instrument.m.windows_for = fake_windows
        instrument.p4.capture_screen_dc = fake_capture
        try:
            shot = instrument.pixel_witness(4321, directory / "late.png", seconds=4.0, gap=0.05)
        finally:
            instrument.m.windows_for = original_windows
            instrument.p4.capture_screen_dc = original_capture
        self.assertIs(shot["captured"], True, shot)
        self.assertEqual(calls["capture"], 1, calls)
        self.assertGreaterEqual(calls["enumerate"], 3, calls)
        self.assertEqual(shot["attempts"][-1]["hwnd"], 1234, shot)
        self.assertEqual(instrument.sha(directory / "late.png"), shot["png_sha256"],
                        "记下来的摘要必须是这份文件自己的（judge 会重算它来比对）")


    def test_the_window_the_settle_sample_recognised_is_tried_first(self):
        """第九轮的回归就在这里：枚举到的第一个带标题窗口不一定是被摄的那个。"""
        directory = fresh("pixel2")
        main = {"hwnd": 7001, "title": "Histora — 启动失败 [WORKSPACE_UNWRITABLE]", "class": "w"}
        other = {"hwnd": 7002, "title": "Histora — 启动中", "class": "w"}
        seen = []
        original_windows, original_capture = instrument.m.windows_for, instrument.p4.capture_screen_dc
        instrument.m.windows_for = lambda pid: [other, main]
        instrument.p4.capture_screen_dc = lambda hwnd, destination: (
            seen.append(hwnd) or {"captured": True, "attributable": hwnd == main["hwnd"],
                                   "expected_hwnd": hwnd, "png": None, "reason": "OK"})
        try:
            shot = instrument.pixel_witness(1, directory / "x.png", preferred=main["hwnd"],
                                            seconds=3.0, gap=0.05)
        finally:
            instrument.m.windows_for = original_windows
            instrument.p4.capture_screen_dc = original_capture
        self.assertEqual(seen, [main["hwnd"]], seen)
        self.assertEqual(shot.get("hwnd_source"), "settle-recognised", shot)

    def test_a_frame_captured_from_the_wrong_window_is_never_accepted(self):
        """captured=True + attributable=False 就是"抓到的是压在上面的另一个窗口"（第九轮 F/G/J/K/L）：
        这种帧必须继续重试，最后如实红，不许当见证。"""
        directory = fresh("pixel3")
        original_windows, original_capture = instrument.m.windows_for, instrument.p4.capture_screen_dc
        instrument.m.windows_for = lambda pid: [{"hwnd": 9, "title": "Histora", "class": "w"}]
        instrument.p4.capture_screen_dc = lambda hwnd, destination: {
            "captured": True, "attributable": False, "expected_hwnd": hwnd,
            "window_from_point_hwnd": 1234, "reason": "PIXEL_NOT_ATTRIBUTED_TO_THIS_WINDOW"}
        try:
            shot = instrument.pixel_witness(2, directory / "y.png", seconds=0.6, gap=0.2)
        finally:
            instrument.m.windows_for = original_windows
            instrument.p4.capture_screen_dc = original_capture
        self.assertIs(shot["captured"], False, shot)
        self.assertIsNone(shot["attributable"], "不许把'抓到但不是它'降格成一个布尔 True")
        self.assertEqual(shot["reason"], "PIXEL_WITNESS_TIMED_OUT", shot)
        self.assertTrue(all(row.get("reason") == "PIXEL_NOT_ATTRIBUTED_TO_THIS_WINDOW"
                            for row in shot["attempts"]), shot)


class TestLogNeedleSite(unittest.TestCase):
    """三处读运行时日志的地方必须共用同一把针。无窗口腿那两处漏掉"检查点"时，
    PHASE 6 那两行结果列永远进不了读数 —— 判据会以"缺步"的形式把每条正常关闭的腿判红。"""

    def test_no_inline_needle_tuple_is_left_in_the_instrument(self):
        text = BATTERY.read_text(encoding="utf-8")
        self.assertEqual(text.count('"WAL 状态"'), 1,
                         "针被抄在不止一处：改一处漏一处")
        self.assertGreaterEqual(text.count("LOG_NEEDLES"), 4,
                                "LOG_NEEDLES 定义了却没被三处读日志的地方用上")
        self.assertIn('"检查点"', text.split("LOG_NEEDLES = ")[1].split("\n")[0],
                      "针里没有\"检查点\"这一项：那两行结果列会被过滤掉")

    def test_the_closures_step_lines_survive_the_filter(self):
        """直接量过滤本身：把产品真实会印的一整段日志喂进去，收尾那两行必须留下。"""
        rendered = launcher_render("关闭收尾 = ", {"APP_NAME": "HCIS", "closure": CLOSURE_OK})
        kept = [line for line in rendered.splitlines()
                if any(token in line for token in instrument.LOG_NEEDLES)]
        self.assertEqual(len(kept), 3, kept)
        self.assertTrue(any("PASSIVE" in line for line in kept), kept)


class TestVanishedShellDisclosure(unittest.TestCase):
    """外壳自己退了（不是量具关的窗）必须由读数说出口，且不许把猜测写成原因。"""

    def leg(self, name, reason):
        leg = window_leg(fresh("vanish"))
        leg["case"] = name
        leg["outcome_break"] = {"reason": reason, "shell_alive": reason != "SHELL_EXITED",
                                "shell_exit_code": None if reason != "SHELL_EXITED" else 0,
                                "titled_windows_for_this_shell": 0 if reason == "SHELL_EXITED" else 1,
                                "at": 52.3}
        return leg

    def test_a_self_exited_shell_is_named_in_the_disclaimer(self):
        doc = TestJudgePoisoning().base_envelope()
        doc["results"]["B_nonempty_wal_no_decision"] = self.leg(
            "B_nonempty_wal_no_decision", "SHELL_EXITED")
        judged = instrument.judge(doc)
        text = "；".join(str(item) for item in doc.get("disclaimers") or [])
        self.assertIn("外壳在未被关闭时自己退出", text, judged["conditions"].keys())
        self.assertIn("B_nonempty_wal_no_decision", text)
        # 只陈述读数，不编原因
        self.assertNotIn("WebView2", text)
        # 同一条披露不许因为重判而越堆越多
        before = sum(1 for item in doc["disclaimers"] if "外壳在未被关闭时自己退出" in str(item))
        instrument.judge(doc)
        self.assertEqual(before, sum(1 for item in doc["disclaimers"]
                                     if "外壳在未被关闭时自己退出" in str(item)))

    def test_a_normal_budget_or_named_code_break_is_not_reported_as_vanishing(self):
        doc = TestJudgePoisoning().base_envelope()
        doc["results"]["B_nonempty_wal_no_decision"] = self.leg(
            "B_nonempty_wal_no_decision", "NAMED_CODE_ON_WINDOW")
        instrument.judge(doc)
        self.assertFalse(any("外壳在未被关闭时自己退出" in str(item)
                             for item in doc.get("disclaimers") or []),
                         "把等满预算也说成'外壳没了' = 恒真的披露")


class TestPixelDiversitySampler(unittest.TestCase):
    """黑帧自检这一把尺：既不许放行黑帧，也不许把合法截图判成黑帧。

    上一版三处抓图（d12.capture_window / probe3.capture_from_screen / p4.capture_screen_dc）
    都只沿**最左一列**每 7 行取一点数颜色。左边缘是纯背景色时，一张内容画满的窗口
    也只能数到 1 种颜色 ⇒ 被判 SCREEN_NOT_CAPTURABLE。这是量具缺陷，不是产品没画。
    """

    FILL = bytes((17, 23, 29, 255))
    PROBE3 = DESKTOP / "d1" / "d13_concurrency_probe3.py"
    ERROR_STATES = DESKTOP / "d1" / "d13r_error_states.py"

    @staticmethod
    def sampler():
        import d12_measure
        return d12_measure.sampled_color_diversity

    def frame(self, width: int, height: int, paint=None) -> tuple:
        stride = width * 4
        data = bytearray(self.FILL * (width * height))
        if paint is not None:
            paint(data, width, height, stride)
        return bytes(data), width, height, stride

    @staticmethod
    def old_one_column(pixels: bytes, stride: int) -> int:
        """上一版实现的原文：它必须数出 1，才证明下面这条回归不是"改了也没区别"。"""
        return len({pixels[offset:offset + 4]
                    for offset in range(0, len(pixels), max(stride, 4) * 7)})

    @staticmethod
    def paint(data: bytearray, width: int, height: int, stride: int, x0: int, x1: int,
              y0: int, y1: int, palette) -> None:
        for y in range(y0, y1):
            for x in range(x0, x1):
                offset = y * stride + x * 4
                data[offset:offset + 4] = palette[(x // 3 + y // 3) % len(palette)]

    def test_uniform_frame_is_one_colour(self):
        pixels, width, height, stride = self.frame(100, 100)
        sample = self.sampler()(pixels, width, height, stride)
        self.assertEqual(sample["distinct_sampled_colors"], 1)
        self.assertEqual(sample["sampling"], "2d_grid")
        self.assertEqual(sample["sampled_points"],
                         sample["grid_columns"] * sample["grid_rows"])
        self.assertGreater(sample["sampled_points"], 900, "网格采样点太少，等于没采样")

    def test_a_truly_black_frame_stays_uncapturable(self):
        stride = 100 * 4
        sample = self.sampler()(bytes(stride * 100), 100, 100, stride)
        self.assertEqual(sample["distinct_sampled_colors"], 1)
        self.assertLess(sample["distinct_sampled_colors"], 3)

    def test_left_column_uniform_but_rich_content_is_capturable(self):
        palette = [bytes((200, 30, 30, 255)), bytes((30, 200, 30, 255)),
                   bytes((30, 30, 200, 255)), bytes((240, 240, 240, 255))]
        pixels, width, height, stride = self.frame(
            100, 100, lambda d, w, h, s: self.paint(d, w, h, s, 8, w, 0, h, palette))
        # 旧尺只看 x=0 那一列：整列都是背景色 ⇒ 1
        self.assertEqual(self.old_one_column(pixels, stride), 1)
        sample = self.sampler()(pixels, width, height, stride)
        self.assertGreaterEqual(sample["distinct_sampled_colors"], 3)

    def test_content_only_at_the_bottom_right_edge_is_still_seen(self):
        palette = [bytes((200, 30, 30, 255)), bytes((30, 200, 30, 255)),
                   bytes((30, 30, 200, 255))]
        pixels, width, height, stride = self.frame(
            103, 97, lambda d, w, h, s: self.paint(d, w, h, s, w - 40, w, h - 40, h, palette))
        self.assertEqual(self.old_one_column(pixels, stride), 1)
        sample = self.sampler()(pixels, width, height, stride)
        self.assertGreaterEqual(sample["distinct_sampled_colors"], 3,
                                "末行末列没被并进网格：边缘内容会被整条漏掉")

    def test_a_short_buffer_is_honest_and_does_not_raise(self):
        stride = 64 * 4
        sample = self.sampler()(self.FILL * (64 * 10), 64, 64, stride)
        self.assertEqual(sample["distinct_sampled_colors"], 1)
        self.assertLess(sample["sampled_points"],
                        sample["grid_columns"] * sample["grid_rows"])

    def test_degenerate_geometry_reports_zero_not_a_guess(self):
        for width, height, stride in ((0, 10, 40), (10, 0, 40), (10, 10, 2)):
            sample = self.sampler()(b"\x00" * 64, width, height, stride)
            self.assertEqual(sample["distinct_sampled_colors"], 0, (width, height, stride))
            self.assertEqual(sample["sampled_points"], 0)

    def test_all_three_capture_paths_use_the_shared_sampler(self):
        definition = (DESKTOP / "d1" / "d12_measure.py").read_text(encoding="utf-8")
        self.assertEqual(definition.count("def sampled_color_diversity"), 1)
        self.assertIn("sampled_color_diversity(pixels", definition)
        for path in (self.PROBE3, self.ERROR_STATES):
            text = path.read_text(encoding="utf-8")
            self.assertIn("sampled_color_diversity(", text, path.name)
            self.assertNotIn("def sampled_color_diversity", text, path.name)
            self.assertNotIn("max(stride, 4) * 7", text,
                             "%s 还在用只取最左一列的老取样" % path.name)

    def test_probe3_persists_every_pixel_attempt(self):
        """结构守卫：record 里必须有 'pixel_attempts': pixel_attempts 这一项。

        上一版把列表建好、往里面 append，但 record 只写了最终的 shot —— 回退通道
        究竟抓到了什么就此不可复核。这里按 AST 找键，而不是在散文里找词。
        """
        tree = ast.parse(self.PROBE3.read_text(encoding="utf-8"))
        values = [type(value).__name__ for node in ast.walk(tree)
                  if isinstance(node, ast.Dict)
                  for key, value in zip(node.keys, node.values)
                  if isinstance(key, ast.Constant) and key.value == "pixel_attempts"]
        self.assertIn("Name", values,
                      "record 里没有 'pixel_attempts': pixel_attempts —— 回退通道读数又丢了")


if __name__ == "__main__":
    unittest.main()
