# -*- coding: utf-8 -*-
"""PHASE 4 判据的双向标定：同一个错误码被两条语义复用（「第 N 次重启中」/「已用尽」）时，
judge() 必须只把**详情对得上号**的那一次算成"这一条状态显示给人看了"。

为什么单独测这个：这条判据是"量具的最后一层"，它一旦松，E2 的红/绿都会随采样时刻漂移 ——
本轮已经因它错过两次（第一次把重启通知当终止态；第二次反过来被重启通知的正文遮蔽）。
只跑十几分钟的 GUI 链来验证判据太贵，也不该由 GUI 链来发现判据自己错了。

四例都要成对：改一行判据（比如把详情要求删掉）就会当场变红。
"""
from __future__ import annotations

import json
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path("D:/Project/历史知识库/desktop/d1")))
import d13r_error_states as p4  # noqa: E402

CODE = "BACKEND_UNEXPECTED_EXIT"
RELOAD_DETAIL = "%s｜owned HCIS-Runtime 退出码 1；第 1 次重启中｜提示：x" % CODE
TERMINAL_DETAIL = "%s｜owned HCIS-Runtime 退出码 1；有界重启次数 2 已用尽，外壳不再自动重试｜提示：y" % CODE


def state_with(sid: str, samples: list[dict]) -> dict:
    row = p4.new_state(sid, "calibration", "", "")
    row["timeline"] = samples
    row["log_lines"] = ["[Histora] %s: detail" % CODE]
    row["failure_dom"] = []
    row["failure_surface_probes"] = []
    return row


def sample(t: float, title: bool, detail: str | None) -> dict:
    return {"t": t, "shell_alive": True, "titles": ["Histora — 启动失败 [%s]" % CODE] if title else [],
            "codes": [CODE] if title else [], "cdp_owner_pid": 1,
            "cdp_attributed_to_this_instance": True, "backends_in_tree": [], "shell_instances": [],
            "dom": [] if detail is None else [{"hasBoot": True, "url": "http://tauri.localhost/",
                                               "title": "本地服务在运行中退出了",
                                               "reason": detail, "advice": "z", "appRoot": False,
                                               "docTitle": "t", "bodyText": "b"}]}


class JudgeDetailCalibration(unittest.TestCase):
    def test_reload_notice_alone_is_not_the_terminal_state(self):
        """只有「第 1 次重启中」的正文 + 同一个码的标题 ⇒ E2 不许算 UI_ACCEPTED。"""
        judged = p4.judge(state_with("E2", [sample(1.0, True, RELOAD_DETAIL),
                                             sample(2.0, True, RELOAD_DETAIL)]))
        self.assertEqual(judged["verdict"], "TITLE_AND_BODY_BUT_DETAIL_INCOMPLETE")
        self.assertIs(judged["shown_in_body"], True, "确实读到过带这个码的正文")
        self.assertIs(judged["displayed_to_user"], False, "但那条不是终止态的见证")
        self.assertIsNone(judged["state_specific_body_witness"])

    def test_terminal_detail_is_accepted_and_is_the_same_sample(self):
        judged = p4.judge(state_with("E2", [sample(1.0, True, RELOAD_DETAIL),
                                             sample(9.0, True, TERMINAL_DETAIL)]))
        self.assertEqual(judged["verdict"], "UI_ACCEPTED")
        self.assertIs(judged["displayed_to_user"], True)
        self.assertEqual(judged["state_specific_body_at"], 9.0,
                         "终止态的正文见证必须落在终止那一次，不是最早那一次")
        self.assertIn("已用尽", judged["state_specific_body_witness"]["boot_detail"])

    def test_the_relaunch_state_still_wants_its_own_detail(self):
        """同一份判据换个态（E1 要的是「第 1 次重启中」）：方向要反过来，否则详情要求是假的。"""
        reload_row = p4.judge(state_with("E1", [sample(3.0, True, TERMINAL_DETAIL)]))
        self.assertEqual(reload_row["verdict"], "TITLE_AND_BODY_BUT_DETAIL_INCOMPLETE",
                         "只见到终止详情时，E1 也不许拿它当自己的绿灯")
        good = p4.judge(state_with("E1", [sample(3.0, True, RELOAD_DETAIL)]))
        self.assertEqual(good["verdict"], "UI_ACCEPTED")

    def test_title_without_any_body_is_not_displayed(self):
        judged = p4.judge(state_with("E2", [sample(1.0, True, None)]))
        self.assertEqual(judged["verdict"], "TITLE_ONLY_NOT_UI_PASS")
        self.assertIs(judged["shown_in_title"], True)
        self.assertIs(judged["shown_in_body"], False)
        self.assertIs(judged["displayed_to_user"], False)

    def test_body_without_named_title_is_separate_class(self):
        judged = p4.judge(state_with("E2", [sample(1.0, False, TERMINAL_DETAIL)]))
        self.assertEqual(judged["verdict"], "BODY_ONLY_TITLE_NEVER_NAMED")

    def test_unattributed_dom_reads_are_missing_measurement_not_display(self):
        """正文读了但归属不在本轮 ⇒ 不许算"显示给人看"，也不许算"产品没显示"。"""
        row = state_with("E2", [{"t": 1.0, "shell_alive": True, "titles": [], "codes": [CODE],
                                 "cdp_owner_pid": 7, "cdp_attributed_to_this_instance": False,
                                 "backends_in_tree": [], "shell_instances": [],
                                 "dom": [{"hasBoot": True, "url": "u", "title": "t",
                                          "reason": TERMINAL_DETAIL, "advice": "a",
                                          "appRoot": False, "docTitle": "d", "bodyText": "b"}]}])
        judged = p4.judge(row)
        self.assertEqual(judged["verdict"], "TITLE_ONLY_NOT_UI_PASS")
        self.assertEqual(judged["dom_samples_attributed"], 0, "这条通道本轮根本没归属上")

    def test_capture_screen_dc_survives_a_bogus_hwnd_without_raising(self):
        """抓帧这条路径每次都带"挪窗口"的参数，而它的入参形状错过两次
        （(None,) 被当 4 元组解包 / place[0] 被当元组）—— 两次都是十几分钟的 GUI 轮次当场崩。
        这里用一个不存在的 hwnd 走一遍同样的循环：不许抛异常，必须回一份说明读数的 dict。"""
        out = p4.capture_screen_dc(1, pathlib.Path("D:/Project/历史知识库/temp/p4_probe_shot.png"))
        self.assertIsInstance(out, dict)
        self.assertIn("reason", out)
        self.assertIsNot(out.get("reason"), "OK", "不存在的窗口不可能抓到有效帧")
        self.assertIn("attempts_detail", out)
        self.assertTrue(out["attempts_detail"], "每次尝试都要留下读数，否则红了无从归因")

    def test_control_states_have_no_expected_code_and_never_crash(self):
        """对照态不在期望表里：缺项必须是"不期待任何具名态"，不是 KeyError（本轮真崩过一次）。"""
        for sid in ("C1", "C2"):
            judged = p4.judge(state_with(sid, [sample(1.0, False, None)]))
            self.assertEqual(judged["verdict"], "NO_NAMED_STATE_EXPECTED")

    def test_pixel_substitution_is_limited_to_the_state_with_measured_cdp_absence(self):
        """Owner 允许"截图不可用时用独立 Win32 + 归属见证并披露限制"。
        但这条例外只能给**实测读不到 CDP 正文的那一条**（被拒实例的调试端口不监听）；
        别的态读不到正文就是没显示 —— 否则任何一条红了都能改用截图蒙过去。"""
        shape = {"display": {"verdict": "TITLE_ONLY_NOT_UI_PASS", "shown_in_title": True,
                             "shown_in_body": False, "displayed_to_user": False,
                             "detail_carries_the_reason": None},
                 "pixel": {"reason": "OK", "attributable": True},
                 "log_lines": ["[Histora] X: 锁文件"]}
        e6 = p4.acceptance(dict(shape, id="E6",
                                display=dict(shape["display"], expected_code="ALREADY_RUNNING")), "E6")
        self.assertIs(e6["displayed"], True, "并发拒绝这一条按批准的替代通道算已显示")
        self.assertIn("pixel", e6["via"] or "")
        self.assertIn("CDP 正文实测不可用", e6["via"] or "")
        e1 = p4.acceptance(dict(shape, id="E1",
                                display=dict(shape["display"], expected_code=CODE)), "E1")
        self.assertIs(e1["displayed"], False, "E1 不许改用截图蒙过去")
        self.assertIsNone(e1["via"])
        self.assertEqual(p4.PIXEL_SUBSTITUTION_STATES, ("E6",), "例外清单必须点名，不能扩大")

    def test_pixel_frame_that_is_not_attributed_to_the_window_cannot_count(self):
        """本轮真踩过的坑：SetWindowPos 带着 SWP_NOZORDER ⇒ 没置顶成功，
        抓到的"非黑帧"其实是**另一个实例的产品页**。像素是真的，归属是错的。
        所以"这一屏画了拒绝"必须同时要求中心点 WindowFromPoint→GA_ROOTOWNER 就是那个 hwnd。"""
        shape = {"display": {"verdict": "TITLE_ONLY_NOT_UI_PASS", "shown_in_title": True,
                             "shown_in_body": False, "displayed_to_user": False,
                             "detail_carries_the_reason": None},
                 "pixel": {"reason": "OK", "attributable": False},
                 "log_lines": ["[Histora] ALREADY_RUNNING: 锁文件"]}
        for missing in (False, None):
            row = dict(shape, id="E6", pixel={"reason": "OK", "attributable": missing})
            judged = p4.acceptance(row, "E6")
            self.assertIs(judged["displayed"], False,
                          "归属不上的截图不能算成已显示（缺测/错测都不是证据）")


if __name__ == "__main__":
    unittest.main(verbosity=2)
