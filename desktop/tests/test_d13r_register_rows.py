# -*- coding: utf-8 -*-
"""台账登记器的双向标定：**通过**的那一支也必须写得进去。

缺陷（2026-10-24 dry-run 实测）：`main()` 里"通过"分支调用 `add(TARGET, …)`，
而 `TARGET` 正是它刚刚更新过的那一行，`add()` 对任何已存在的 id 一律
`REFUSED_ID_COLLISION` ⇒ 红的轮次每次都能写、绿的轮次永远写不进去。

这类"结构性永不成立"的判据不能靠读代码认定，所以这里直接走两条路：
- 通过：不抛、TARGET 原地变成 FIXED、新行恰好是 PRODUCT_ROWS + INSTRUMENT_ROWS + OPEN_ROWS；
- 未通过：不抛、不新增同义行（不占号段）、只在 TARGET 行追加一条尝试历史；
- 两次登记同一份台账：第二次必须被拒（证明 `add()` 的重复检查真的在跑，不是空转）。
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys
import unittest

ROOT = pathlib.Path("D:/Project/历史知识库")
D1 = ROOT / "desktop" / "d1"

sys.path.insert(0, str(ROOT / "agent_control"))
sys.path.insert(0, str(D1))

_spec = importlib.util.spec_from_file_location("d13r_register", D1 / "d13r_register_wal_recovery.py")
reg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reg)

TARGET = "RC1-D13-29"


def ledger() -> dict:
    return {"findings": [{"id": TARGET, "kind": "旧", "severity": "P1", "title": "旧标题",
                          "detail": "", "disposition": "OPEN", "fix": "", "evidence": {}}],
            "updated_at": None, "count": 1, "unresolved_count": 1}


TIMING = {"ok": True, "path": "D:/Project/历史知识库/temp/d12/measure/wal-timing"
                               "/timing-20261024T112825Z.json",
          "n_stale": 24, "zero_seconds": 4.503, "stale_seconds": 8.082,
          "serial_seconds": 49.131, "concurrent_seconds": 2.068,
          "per_port_seconds": 2.07}

DOC = {"case_verdicts": {"A_normal_no_wal": "PASS"}}
REF = {"envelope": "desktop/d1/D1_3R_WAL_RECOVERY.json", "round_id": "D13RWTEST",
       "raw_measurements": "desktop/d1/x.raw-measurements.json", "regressions": {}}


def reconciliation() -> dict:
    return {"requirements_met": 48, "requirements_total": 48,
            "conditions_true": 31, "conditions_total": 31,
            "unmet": [], "problems": []}


def declared_new_ids() -> list:
    # 三个表的元组形状不同：产品行 (id, 标题, 详情, 修法)、量具行 (标题, 详情, id)、
    # OPEN 行 (id, kind, severity, 标题, 详情, 处置建议)。按形状分别取，不用一个
    # "几元组就看第几格"的通用函数去猜。
    return ([item[0] for item in reg.PRODUCT_ROWS]
            + [reg.product_row_35(TIMING)[0]]
            + [item[2] for item in reg.INSTRUMENT_ROWS]
            + [item[0] for item in reg.OPEN_ROWS]
            + [reg.open_row_36(TIMING)[0]])


class TestAcceptedPathCanActuallyBeWritten(unittest.TestCase):
    def test_the_green_path_writes_without_colliding_with_the_target_row(self):
        doc = ledger()
        added, updated = reg.register_rows(doc, DOC, REF, reconciliation(), True, "2026-10-24T00:00:00Z", TIMING)
        self.assertEqual(updated, [TARGET])
        target = next(item for item in doc["findings"] if item["id"] == TARGET)
        self.assertEqual(target["disposition"], "FIXED_WITH_MEASURED_EVIDENCE")
        self.assertEqual(target["wal_recovery"]["accepted"], True)
        self.assertEqual(target["wal_recovery"]["requirements_met"], "48/48")

    def test_the_green_path_adds_every_declared_row_exactly_once(self):
        doc = ledger()
        added, _ = reg.register_rows(doc, DOC, REF, reconciliation(), True, "2026-10-24T00:00:00Z", TIMING)
        expected = declared_new_ids()
        self.assertEqual(added, expected)
        self.assertEqual(len(set(added)), len(added), "新行 id 不许重复")
        self.assertEqual(len(doc["findings"]), 1 + len(expected))
        self.assertNotIn(TARGET, added, "TARGET 是原地更新，不是新增")


class TestUnmetPathDoesNotForgeRows(unittest.TestCase):
    def test_it_records_an_attempt_and_adds_only_the_open_observations(self):
        doc = ledger()
        added, updated = reg.register_rows(doc, DOC, REF, reconciliation(), False,
                                          "2026-10-24T00:00:00Z", TIMING)
        self.assertEqual(updated, [TARGET])
        target = next(item for item in doc["findings"] if item["id"] == TARGET)
        self.assertEqual(target["disposition"], "OPEN")
        self.assertEqual(len(target["wal_recovery_attempts"]), 1)
        self.assertIs(target["wal_recovery_attempts"][0]["accepted"], False)
        self.assertEqual(added, [item[0] for item in reg.OPEN_ROWS]
                             + [reg.open_row_36(TIMING)[0]])

    def test_it_does_not_consume_a_finding_id_for_a_synonym(self):
        # 修复前这里会 add(None, …) 现排名，把 INS-37 这种号段占掉，
        # 于是真通过时 INSTRUMENT_ROWS 里写死的 INS-37 撞车。
        doc = ledger()
        reg.register_rows(doc, DOC, REF, reconciliation(), False, "2026-10-24T00:00:00Z",
                           TIMING)
        self.assertEqual([item["id"] for item in doc["findings"]], [TARGET] + [
            item[0] for item in reg.OPEN_ROWS] + [reg.open_row_36(TIMING)[0]])


class TestDuplicateIdsAreStillRefused(unittest.TestCase):
    def test_registering_twice_is_refused_not_silently_appended(self):
        doc = ledger()
        reg.register_rows(doc, DOC, REF, reconciliation(), True, "2026-10-24T00:00:00Z", TIMING)
        with self.assertRaises(SystemExit) as caught:
            reg.register_rows(doc, DOC, REF, reconciliation(), True, "2026-10-24T00:00:00Z", TIMING)
        self.assertIn("REFUSED_ID_COLLISION", str(caught.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
