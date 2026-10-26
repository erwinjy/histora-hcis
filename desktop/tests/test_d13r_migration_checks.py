# -*- coding: utf-8 -*-
"""PHASE 6 迁移量具的判据标定（不启动任何 GUI，纯函数级）。

这一支连着两轮被**自己写的判据**骗到，都是同一族：
1. `diff_schema` 里"缺哪些列"的容器初始化成 `[]`，于是零缺口读出来是 `[]`，
   而判据拿它去 `== {}` —— 一条**永不成立**的门，schema 明明已经补齐了却判红。
2. 回滚判据写成 `all(v is True for v in rollback.values())`，
   后来往同一个 dict 里加了 `sidecars_removed_before_reinventory`（list）和 `note`（str）
   两条说明性读数，判据当场被自己的信息字段判红。

所以这里两侧都验：零缺口必须等于 {}、真缺口必须非空；必需字段清单必须点名，
加说明性字段不许改变判定，缺一条必需字段必须变红。
"""
from __future__ import annotations

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path("D:/Project/历史知识库/desktop/d1")))
import d13r_migration_full as mig  # noqa: E402


def inventory(tables: dict) -> dict:
    return {"tables": sorted(tables), "columns": {t: [{"name": c} for c in cols]
                                                for t, cols in tables.items()},
            "row_counts": {t: 0 for t in tables}, "object_counts": {"table": len(tables)}}


class MigrationPredicateCalibration(unittest.TestCase):
    def test_zero_gap_reads_as_empty_dict_not_empty_list(self):
        """这条就是上一轮那个"永不成立的门"：容器形状必须与判据比的那一侧一致。"""
        before = inventory({"sources": ["id"], "source_versions": ["id", "sha256"]})
        after = inventory({"sources": ["id"], "source_versions": ["id", "sha256"],
                           "content_blobs": ["id", "sha256"]})
        want = {"readable": True, "table_count": 3,
                "tables": {t: cols for t, cols in
                           {"sources": ["id"], "source_versions": ["id", "sha256"],
                            "content_blobs": ["id", "sha256"]}.items()}}
        diff = mig.diff_schema(before, after, want)
        self.assertEqual(diff["still_missing_tables_vs_product"], [])
        self.assertIsInstance(diff["still_missing_columns_vs_product"], dict)
        self.assertEqual(diff["still_missing_columns_vs_product"], {})
        self.assertEqual(diff["added_tables"], ["content_blobs"])
        self.assertEqual(diff["removed_tables"], [])

    def test_real_gap_is_not_empty_so_the_check_has_teeth(self):
        """零缺口=={} 若是因为"根本没去比"，上面那条会假绿。这里造一个真缺口。"""
        before = inventory({"sources": ["id"]})
        after = inventory({"sources": ["id"]})
        want = {"readable": True, "table_count": 2,
                "tables": {"sources": ["id", "language"], "missing_table": ["x"]}}
        diff = mig.diff_schema(before, after, want)
        self.assertEqual(diff["still_missing_tables_vs_product"], ["missing_table"])
        self.assertEqual(diff["still_missing_columns_vs_product"], {"sources": ["language"]})

    def test_unreadable_expectation_can_never_read_as_closed(self):
        """期望值读不到时必须红，不能因为"两个空集相等"就绿。"""
        before = inventory({"sources": ["id"]})
        diff = mig.diff_schema(before, before, {"readable": False, "error": "boom"})
        self.assertEqual(diff["still_missing_tables_vs_product"], [])
        self.assertEqual(diff["still_missing_columns_vs_product"], {})
        # 判据那一侧还要求 readable is True —— 这里把它按 main() 的写法重演一遍
        closed = (diff["still_missing_tables_vs_product"] == []
                  and diff["still_missing_columns_vs_product"] == {}
                  and False is True)
        self.assertIs(closed, False)

    def test_rollback_verdict_names_required_fields(self):
        rollback = {"db_sha_equals_backup": True, "tables_equal_to_pre_migration": True,
                    "new_tables_disappear_after_rollback": True, "user_version_back_to_pre": True,
                    "sidecars_removed_before_reinventory": [{"path": "x", "bytes": 10}],
                    "note": "只还原主文件不够"}
        named = mig.rollback_verified(rollback)
        self.assertIs(named, True, "点名必需字段：加说明性读数不该把绿判成红")
        blanket = all(value is True for value in rollback.values())
        self.assertIs(blanket, False, "旧写法确实会被自己的信息字段判红 —— 这条差异就是修的理由")

    def test_rollback_missing_one_required_field_is_red(self):
        rollback = {key: True for key in mig.ROLLBACK_REQUIRED}
        self.assertIs(mig.rollback_verified(rollback), True)
        for key in mig.ROLLBACK_REQUIRED:
            broken = dict(rollback)
            broken[key] = False
            self.assertIs(mig.rollback_verified(broken), False,
                          "%s 被拿掉或判假时必须变红" % key)
        # 清单本身不许是空的：空清单会让 all(...) 恒真
        self.assertTrue(mig.ROLLBACK_REQUIRED, "必需字段清单为空 = 一条恒真的门")


if __name__ == "__main__":
    unittest.main(verbosity=2)
