# -*- coding: utf-8 -*-
"""PHASE 7 回归编排器自己的两条量具缺陷（2026-10-24 实测）的回归电池。

缺陷是这两个，都属于"判据红了但读者无法归因"或"红了却说是绿"的形状：

1. `D1_3_CONCURRENCY_PROBE3.json` 历来没有 `run_id`/`started_at`，
   而 `d13r_wal_regressions.fresh_envelope()` 要求轮次标识必须变 —— 于是这条项
   永远拿不到"这封是本项刚跑出来的"的见证。`fresh_envelope` 自己做了对的事（拒），
   但它拒的理由没人写进项里：`item_single_instance` 的 reason 只拼了 verdict/unmet/rc。
2. `item_single_instance` 的 `ok` 有五个合取项，而 reason 只覆盖三个 ——
   "留档副本被改过"与"信封是上一轮的"这两类失败会给出**空 reason**，
   看起来像量具崩了而不是像判据没过。

所以这里量两件事，都双向：
- `fresh_envelope` 必须同时做到"新轮次 + 新落盘放行"和三种拒绝（无身份 / 同一身份 / 旧 mtime）。
- `item_single_instance` 的每一个合取项单独翻红时，reason 必须**点名那一个**。

范围声明：probe3 那条用 AST 静态守卫（该探测要起真窗口，不能在单测里跑）。
它守的是"信封构造函数里存在 run_id/started_at 且 run_id 不是常量"，不守值是否正确 ——
值是否正确由 `fresh_envelope` 在每一轮真实重跑时量。
"""
from __future__ import annotations

import ast
import importlib.util
import json
import pathlib
import sys
import time
import unittest
from unittest import mock

ROOT = pathlib.Path("D:/Project/历史知识库")
DESKTOP = ROOT / "desktop"
D1 = DESKTOP / "d1"
PROBE3 = D1 / "d13_concurrency_probe3.py"
WORK = ROOT / "temp" / "tests" / ("regressions-identity-" + str(time.time_ns()))

sys.path.insert(0, str(ROOT / "agent_control"))
sys.path.insert(0, str(D1))

_spec = importlib.util.spec_from_file_location("d13r_wal_regressions", D1 / "d13r_wal_regressions.py")
rg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rg)

GOOD_DOC = {"run_id": "C3P20261024T120000Z", "started_at": "2026-10-24T12:00:00Z",
            "verdict": "CONCURRENCY_REFUSAL_VISIBLE_IN_WINDOW",
            "checks": {"first_instance_was_healthy": True},
            "unmet": []}
GOOD_KEPT = {"present": True, "bytes_identical": True, "prior_run_id": None}


def write_envelope(path: pathlib.Path, payload: dict, mtime: float) -> pathlib.Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False) + "\n", encoding="utf-8",
                    newline="\n")
    import os
    os.utime(path, (mtime, mtime))
    return path


class TestFreshEnvelopeIsTwoSided(unittest.TestCase):
    def setUp(self):
        self.target = write_envelope(WORK / "probe3.json", GOOD_DOC, time.time())
        self.kept = {"present": True, "prior_run_id": None}

    def tearDown(self):
        if WORK.is_dir():
            for child in WORK.iterdir():
                child.unlink()
            WORK.rmdir()

    def test_a_new_round_written_now_is_accepted(self):
        self.assertTrue(rg.fresh_envelope(self.target, self.kept, GOOD_DOC, time.time() - 60))

    def test_an_envelope_without_any_identity_is_refused(self):
        # 这就是修复前的 probe3：只有 generated_at，没有 run_id/round_id。
        self.assertFalse(rg.fresh_envelope(self.target, self.kept, {"verdict": "X"}, time.time()))

    def test_the_same_identity_as_the_archived_one_is_refused(self):
        kept = dict(self.kept, prior_run_id=GOOD_DOC["run_id"])
        self.assertFalse(rg.fresh_envelope(self.target, kept, GOOD_DOC, time.time()))

    def test_a_new_identity_on_a_stale_file_is_refused(self):
        # 挡的是"子电池根本没跑成，权威路径上还摆着上一轮那封绿信封"。
        old = time.time() - 3600
        write_envelope(self.target, GOOD_DOC, old)
        self.assertFalse(rg.fresh_envelope(self.target, self.kept, GOOD_DOC, time.time()))

    def test_a_missing_file_is_refused(self):
        self.target.unlink()
        self.assertFalse(rg.fresh_envelope(self.target, self.kept, GOOD_DOC, time.time()))


class TestSingleInstanceReasonNamesEveryConjunct(unittest.TestCase):
    """五个合取项逐个翻红：reason 必须点名翻红的那一个，且只有它。"""

    def call(self, *, rc=0, doc=None, kept=None, fresh=True):
        with mock.patch.object(rg, "run", return_value={"rc": rc, "cmd": [],
                                                       "seconds": 0.0, "log": "",
                                                       "stdout_tail": "", "stderr_tail": ""}), \
             mock.patch.object(rg, "preserve", return_value=dict(kept or GOOD_KEPT)), \
             mock.patch.object(rg, "read_json", return_value=dict(doc or GOOD_DOC)), \
             mock.patch.object(rg, "fresh_envelope", return_value=fresh):
            return rg.item_single_instance()

    def test_all_five_green_passes_with_an_empty_reason(self):
        row = self.call()
        self.assertEqual(row["verdict"], "PASS")
        self.assertEqual(row["reason"], "")

    def test_nonzero_rc_is_named(self):
        row = self.call(rc=1)
        self.assertEqual(row["verdict"], "FAIL")
        self.assertIn("rc=1", row["reason"])

    def test_wrong_verdict_is_named(self):
        row = self.call(doc=dict(GOOD_DOC, verdict="CONCURRENCY_REFUSAL_PARTIALLY_WITNESSED"))
        self.assertEqual(row["verdict"], "FAIL")
        self.assertIn("verdict=CONCURRENCY_REFUSAL_PARTIALLY_WITNESSED", row["reason"])

    def test_unmet_checks_are_named(self):
        doc = dict(GOOD_DOC, checks={"first_instance_was_healthy": True,
                                     "window_pixels_captured_and_not_black": False})
        row = self.call(doc=doc)
        self.assertEqual(row["verdict"], "FAIL")
        self.assertIn("window_pixels_captured_and_not_black", row["reason"])

    def test_a_tampered_archive_is_named(self):
        # 修复前这条会给出空 reason。
        row = self.call(kept=dict(GOOD_KEPT, bytes_identical=False))
        self.assertEqual(row["verdict"], "FAIL")
        self.assertIn("prior_envelope_bytes_identical=False", row["reason"])

    def test_a_reused_envelope_is_named(self):
        # 修复前这条也会给出空 reason（verdict 与 unmet 都是好的）。
        row = self.call(fresh=False)
        self.assertEqual(row["verdict"], "FAIL")
        self.assertIn("fresh=False", row["reason"])


class TestProbe3CarriesRoundIdentity(unittest.TestCase):
    """静态守卫：信封构造函数里必须有 run_id / started_at，且 run_id 不是常量字面量。"""

    def setUp(self):
        self.tree = ast.parse(PROBE3.read_text(encoding="utf-8"), str(PROBE3))

    def _record_literal(self) -> ast.Dict:
        for node in ast.walk(self.tree):
            if isinstance(node, ast.Assign) and any(
                    isinstance(t, ast.Name) and t.id == "record" for t in node.targets):
                if isinstance(node.value, ast.Dict):
                    return node.value
        self.fail("probe3 里找不到 record = {...} 的字面量")

    def _keys(self, literal: ast.Dict) -> list:
        return [k.value for k in literal.keys if isinstance(k, ast.Constant)]

    def test_the_envelope_literal_names_the_round_identity(self):
        keys = self._keys(self._record_literal())
        self.assertIn("run_id", keys)
        self.assertIn("started_at", keys)

    def test_run_id_is_derived_not_hardcoded(self):
        source = PROBE3.read_text(encoding="utf-8")
        self.assertIn('run_id = "C3P%s" % time.strftime(', source)
        self.assertNotRegex(source, r'run_id\s*=\s*"[A-Z0-9]+"\s*$')


if __name__ == "__main__":
    unittest.main(verbosity=2)
