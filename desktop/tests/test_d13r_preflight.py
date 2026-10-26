"""Owner PRIORITY 1（RC1-D13-26）：正常启动不许悄悄改一个不兼容的 RC0 库。

这条量具钉 `desktop/hcis_desktop.py` 的只读兼容性预检。四态必须**各自有真库可量**：
兼容 / 需要迁移的旧库 / 认不出的未来库 / 读不出或坏了，外加"带着非空 WAL 时根本不该打开库"。
夹具是真 SQLite 文件（表集合由封板 SQLAlchemy 元数据派生，不手抄），
放在授权根内的 temp 下；每条判据都同时要求"预检前后字节相同、没多出 -shm/-wal"。
"""
from __future__ import annotations

import ast
import importlib.util
import shutil
import sqlite3
import sys
import time
import unittest

ROOT = pathlib_root = __import__("pathlib").Path("D:/Project/历史知识库")
DESKTOP = ROOT / "desktop"
BACKEND = ROOT / "hcis" / "backend"
for candidate in (str(BACKEND), str(DESKTOP)):
    if candidate not in sys.path:
        sys.path.insert(0, candidate)

_spec = importlib.util.spec_from_file_location("hcis_desktop_pf", DESKTOP / "hcis_desktop.py")
launcher = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(launcher)

from sqlalchemy import text as sa_text  # noqa: E402
from sqlalchemy.dialects import sqlite as sqlite_dialect  # noqa: E402
from hcis.core.db import LockedBase  # noqa: E402
from hcis.domain import models  # noqa: E402  导入即登记全部映射

FIXTURES = ROOT / "temp" / "d13r" / ("preflight-fixtures-" + time.strftime("%Y%m%dT%H%M%SZ",
                                                                            time.gmtime()))
NEW_TABLES = ("content_blobs", "content_blob_locations", "libraries",
              "project_library_bindings")


def setUpModule():
    FIXTURES.mkdir(parents=True, exist_ok=True)
    ok = FIXTURES / "ok.db"
    con = sqlite3.connect(str(ok))
    from sqlalchemy.schema import CreateTable
    for table in LockedBase.metadata.tables.values():
        con.executescript(str(CreateTable(table).compile(dialect=sqlite_dialect.dialect())))
    con.execute("INSERT INTO hcis_meta (key, value) VALUES ('workspace_id','ws-fixture')")
    con.execute("INSERT INTO hcis_meta (key, value) VALUES ('schema_version','0002')")
    con.commit()
    con.close()
    # 旧库：把 L1/L2 才有的四张表删掉，再把一列删掉 ⇒ 两种"缺"都要被认出来
    legacy = FIXTURES / "legacy.db"
    shutil.copy(ok, legacy)
    con = sqlite3.connect(str(legacy))
    for name in NEW_TABLES:
        con.execute("DROP TABLE IF EXISTS %s" % name)
    con.execute("ALTER TABLE acquisition_jobs DROP COLUMN target_library_id")
    con.commit()
    con.close()
    future = FIXTURES / "future.db"
    shutil.copy(ok, future)
    con = sqlite3.connect(str(future))
    con.execute("CREATE TABLE 未来的表 (x int)")
    con.commit()
    con.close()
    known_bookkeeping = FIXTURES / "bookkeeping.db"
    shutil.copy(ok, known_bookkeeping)
    con = sqlite3.connect(str(known_bookkeeping))
    con.execute("CREATE TABLE alembic_version (version_num varchar(32) NOT NULL)")
    con.commit()
    con.close()
    (FIXTURES / "garbage.db").write_bytes(b"definitely-not-an-sqlite-database" * 64)
    wal = FIXTURES / "wal.db"
    shutil.copy(ok, wal)
    (FIXTURES / "wal.db-wal").write_bytes(b"\x00" * 4096)
    # 真 FTS5 虚拟表：影表由 SQLite 自己生成，不是我们手摆的名字。
    # 这一份才是"产品正常跑过之后的库"的形状 —— RC0 与迁移后的库都带着这六张表。
    from hcis.derived.fts import FTS_TABLE
    fts = FIXTURES / "fts.db"
    shutil.copy(ok, fts)
    con = sqlite3.connect(str(fts))
    con.execute("CREATE VIRTUAL TABLE %s USING fts5(seg_id, body)" % FTS_TABLE)
    con.commit()
    con.close()
    # 长得像但不是产品建的那张：允许清单必须是**等名**，不是前缀匹配。
    lookalike = FIXTURES / "fts_lookalike.db"
    shutil.copy(fts, lookalike)
    con = sqlite3.connect(str(lookalike))
    con.execute("CREATE TABLE %s_extra (x int)" % FTS_TABLE)
    con.commit()
    con.close()
    # RC0 的真实形状：带着 FTS 层，但缺 L1/L2 才加的四张表和一列。
    rc0like = FIXTURES / "rc0like.db"
    shutil.copy(fts, rc0like)
    con = sqlite3.connect(str(rc0like))
    for name in NEW_TABLES:
        con.execute("DROP TABLE IF EXISTS %s" % name)
    con.commit()
    con.close()


def tearDownModule():
    shutil.rmtree(FIXTURES, ignore_errors=False)


def expectation():
    return launcher.product_schema_expectation()


SERVE_ANCHORS = ("preflight_workspace", "write_port_file", "Config", "ensure_workspace",
                 "wal_gate", "recover_wal")


def serve_structure(source: str) -> dict:
    """把 `_serve` 的调用顺序读成事实表；也给变异体用（改坏了必须在这里变红）。"""
    tree = ast.parse(source)
    serve = next(node for node in ast.walk(tree)
                 if isinstance(node, ast.FunctionDef) and node.name == "_serve")
    lines = {}
    for node in ast.walk(serve):
        if isinstance(node, ast.Call):
            name = getattr(node.func, "attr", None) or getattr(node.func, "id", None)
            if name in SERVE_ANCHORS:
                lines.setdefault(name, node.lineno)
    recovered_at = lines.get("recover_wal", 10 ** 9)
    lines["recovery_behind_explicit_flag"] = any(
        isinstance(node, ast.If) and "authorize_wal_recovery" in ast.dump(node.test)
        and node.lineno <= recovered_at for node in ast.walk(serve))
    return lines


class TestExpectation(unittest.TestCase):
    def test_expectation_comes_from_the_products_own_metadata(self):
        made = expectation()
        self.assertTrue(made["readable"], made.get("error"))
        self.assertEqual(len(made["tables"]), len(LockedBase.metadata.tables))
        self.assertIn("source_versions", made["tables"])

    def test_an_unreadable_expectation_can_never_read_as_compatible(self):
        """缺期望值 = 拒启动。把它当"没有差异"就是给任何库发兼容证。"""
        verdict = launcher.classify_schema({"readable": True, "tables": {}, "meta": {}},
                                           {"readable": False, "error": "boom"})
        self.assertEqual(verdict["classification"], launcher.SCHEMA_EXPECTATION_UNREADABLE)


class TestFourStates(unittest.TestCase):
    def test_compatible_workspace_starts(self):
        report = launcher.preflight_workspace(FIXTURES / "ok.db")
        self.assertEqual(report["classification"], launcher.SCHEMA_COMPATIBLE)
        self.assertTrue(report["unchanged"])

    def test_legacy_rc0_shape_is_named_with_the_missing_objects(self):
        verdict = launcher.classify_schema(launcher.inspect_database(FIXTURES / "legacy.db"),
                                           expectation())
        self.assertEqual(verdict["classification"], launcher.SCHEMA_LEGACY)
        for name in NEW_TABLES:
            self.assertIn(name, verdict["missing_tables"], name)
        self.assertEqual(verdict["missing_columns"].get("acquisition_jobs"),
                         ["target_library_id"])
        detail = launcher.preflight_workspace(FIXTURES / "legacy.db")
        self.assertIn("迁移", detail["detail_cn"])
        self.assertIn("改写数据库", detail["detail_cn"])
        self.assertIn("字节未变", detail["detail_cn"])

    def test_unknown_future_tables_are_refused_not_downgraded(self):
        verdict = launcher.classify_schema(launcher.inspect_database(FIXTURES / "future.db"),
                                           expectation())
        self.assertEqual(verdict["classification"], launcher.SCHEMA_UNKNOWN)
        self.assertIn("未来的表", verdict["extra_tables"])

    def test_unreadable_or_corrupt_database_is_its_own_state(self):
        verdict = launcher.classify_schema(launcher.inspect_database(FIXTURES / "garbage.db"),
                                           expectation())
        self.assertEqual(verdict["classification"], launcher.SCHEMA_CORRUPT)

    def test_a_known_bookkeeping_table_does_not_look_like_a_future_version(self):
        """允许清单是点名的：alembic_version 不该把兼容库误判成未来库。"""
        verdict = launcher.classify_schema(
            launcher.inspect_database(FIXTURES / "bookkeeping.db"), expectation())
        self.assertEqual(verdict["classification"], launcher.SCHEMA_COMPATIBLE)
        self.assertEqual(verdict["ignored_extra_tables"], ["alembic_version"])

    def test_the_products_own_fts_layer_is_not_read_as_a_future_version(self):
        """FTS5 虚拟表 + 五张影表是产品自己每次启动都会建的。把它们当"未来版本的表"
        会让**每一个真用户库**在正常启动时被拒 —— 这是端到端跑出来的真红。"""
        from hcis.derived.fts import FTS_TABLE
        verdict = launcher.classify_schema(launcher.inspect_database(FIXTURES / "fts.db"),
                                           expectation())
        self.assertEqual(verdict["classification"], launcher.SCHEMA_COMPATIBLE,
                         verdict["extra_tables"])
        self.assertEqual(sorted(verdict["ignored_extra_tables"]),
                         sorted(expectation()["product_created_extras"]["names"]))
        self.assertEqual(expectation()["product_created_extras"]["table"], FTS_TABLE)

    def test_the_fts_allow_list_matches_what_sqlite_actually_made(self):
        """派生名单要对着**真实生成物**核一遍：产品码说六个名字，库里就得真是这六个。
        只对内部自证（名单来自产品码、比对也用产品码）等于没测。"""
        names = expectation()["product_created_extras"]["names"]
        observed = launcher.inspect_database(FIXTURES / "fts.db")["tables"]
        extra = sorted(set(observed) - set(launcher.product_schema_expectation()["tables"]))
        self.assertEqual(sorted(names), extra, extra)

    def test_a_table_that_merely_looks_like_the_fts_layer_is_still_refused(self):
        from hcis.derived.fts import FTS_TABLE
        verdict = launcher.classify_schema(
            launcher.inspect_database(FIXTURES / "fts_lookalike.db"), expectation())
        self.assertEqual(verdict["classification"], launcher.SCHEMA_UNKNOWN)
        self.assertIn("%s_extra" % FTS_TABLE, verdict["extra_tables"])
        self.assertNotIn("%s_extra" % FTS_TABLE, verdict["ignored_extra_tables"])

    def test_rc0_shape_with_its_fts_layer_is_a_migration_case_not_a_future_one(self):
        """RC0 库里既缺新表、又带着 FTS 层：必须判成"要迁移"，不能被影表带偏成未来库。"""
        verdict = launcher.classify_schema(launcher.inspect_database(FIXTURES / "rc0like.db"),
                                           expectation())
        self.assertEqual(verdict["classification"], launcher.SCHEMA_LEGACY)
        self.assertEqual(sorted(verdict["missing_tables"]), sorted(NEW_TABLES))
        self.assertEqual(len(verdict["ignored_extra_tables"]), 6,
                         verdict["ignored_extra_tables"])


class TestWalAndNonMutation(unittest.TestCase):
    def test_non_empty_wal_is_never_opened_and_never_repaired(self):
        """只读打开一个带非空 WAL 的库需要新建 -shm（那就是写盘）并可能触发恢复；
        所以这里必须**根本不打开**，并留下"没多出 -shm"的实证。"""
        before = (launcher._file_state(FIXTURES / "wal.db"),
                  launcher._file_state(FIXTURES / "wal.db-wal"))
        report = launcher.preflight_workspace(FIXTURES / "wal.db")
        self.assertEqual(report["classification"], launcher.SCHEMA_WAL)
        self.assertTrue(report["unchanged"])
        self.assertFalse((FIXTURES / "wal.db-shm").exists(),
                         "预检创建了 -shm，就不是非破坏性的了")
        self.assertEqual(before[0], launcher._file_state(FIXTURES / "wal.db"))
        self.assertEqual(before[1], launcher._file_state(FIXTURES / "wal.db-wal"))

    def test_preflight_touches_nothing_on_a_compatible_database(self):
        for suffix in ("", "-wal", "-shm"):
            path = FIXTURES / ("ok.db" + suffix)
            setattr(self, "before" + suffix, launcher._file_state(path))
        report = launcher.preflight_workspace(FIXTURES / "ok.db")
        self.assertEqual(report["bytes_before"]["db"], report["bytes_after"]["db"])
        self.assertTrue(report["unchanged"])
        self.assertFalse((FIXTURES / "ok.db-shm").exists())

    def test_a_brand_new_workspace_with_no_database_is_not_a_refusal(self):
        report = launcher.preflight_workspace(FIXTURES / "还没有库.db")
        self.assertEqual(report["classification"], launcher.SCHEMA_COMPATIBLE)
        self.assertEqual(report["reason"], "NO_DATABASE_YET")

    def test_a_database_that_once_existed_but_is_gone_is_not_read_as_first_run(self):
        """marker 记着 database_created_at ⇒ 库文件不见了是缺失，不是"正好建个空的"。
        这条与产品侧 workspace.verify 的 MISSING_AFTER_CREATION 同一语义。"""
        report = launcher.preflight_workspace(
            FIXTURES / "不见了.db", {"database_created_at": "2026-01-01T00:00:00+00:00"})
        self.assertEqual(report["classification"], launcher.SCHEMA_CORRUPT)
        self.assertEqual(report["reason"], "DATABASE_FILE_MISSING_AFTER_CREATION")
        self.assertIn("不会新建一个空库", report["detail_cn"])
        self.assertEqual(launcher.PREFLIGHT_CODES[launcher.SCHEMA_CORRUPT],
                         "WORKSPACE_SCHEMA_UNSUPPORTED")


class TestCodesAndOrdering(unittest.TestCase):
    def test_every_classification_maps_to_exactly_one_named_code(self):
        states = {launcher.SCHEMA_COMPATIBLE, launcher.SCHEMA_LEGACY, launcher.SCHEMA_UNKNOWN,
                  launcher.SCHEMA_CORRUPT, launcher.SCHEMA_WAL,
                  launcher.SCHEMA_EXPECTATION_UNREADABLE}
        self.assertEqual(set(launcher.PREFLIGHT_CODES), states - {launcher.SCHEMA_COMPATIBLE})
        # 非空 WAL 说的是"上一次没收尾"，不是"库坏了"或"schema 认不出"：
        # 它必须走自己那条具名码，不能混进 schema 那一族（Owner PHASE 4 的分离要求）。
        self.assertEqual(launcher.PREFLIGHT_CODES[launcher.SCHEMA_WAL], launcher.RECOVERY_CODE)
        for state, code in launcher.PREFLIGHT_CODES.items():
            if state == launcher.SCHEMA_WAL:
                continue
            self.assertTrue(code.startswith("WORKSPACE_SCHEMA_"), (state, code))
        self.assertNotEqual(launcher.RECOVERY_CODE,
                            "WORKSPACE_SCHEMA_UNSUPPORTED")

    def test_preflight_runs_before_the_port_file_and_before_uvicorn(self):
        """被拒的这一轮对外不能"起过一个会改库的后端"：端口文件与 uvicorn 都必须在预检之后。"""
        lines = serve_structure((DESKTOP / "hcis_desktop.py").read_text(encoding="utf-8"))
        for needed in ("preflight_workspace", "write_port_file", "Config", "ensure_workspace",
                       "wal_gate", "recover_wal"):
            self.assertIn(needed, lines, "%s 没在 _serve 里被调用" % needed)
        self.assertLess(lines["preflight_workspace"], lines["write_port_file"])
        self.assertLess(lines["preflight_workspace"], lines["Config"],
                        "uvicorn 配置在预检之前构造 = 可能已经初始化后端")
        # ensure_workspace 会走产品侧 verify()，而 verify 用 mode=ro 打开库，
        # 在 WAL 库里会建出 -shm/-wal。预检必须排在它前面，否则"被拒的一轮什么都没动"
        # 这条在真机上是量不出来的（端到端 C/E 两例实测过）。
        self.assertLess(lines["preflight_workspace"], lines["ensure_workspace"],
                        "预检在 ensure_workspace 之后 = 拒绝之前已经有人把库打开了")
        # RC1-D13-29：WAL 状态判定要在预检之前（它不开库），恢复要在预检之前完成，
        # 让预检看到的一定是"收尾之后"的形状。
        self.assertLess(lines["wal_gate"], lines["preflight_workspace"])
        self.assertLess(lines["wal_gate"], lines["recover_wal"])
        self.assertLess(lines["recover_wal"], lines["preflight_workspace"])
        self.assertTrue(lines["recovery_behind_explicit_flag"],
                        "恢复动作没有扣在 args.authorize_wal_recovery 后面 = 未经用户同意就动手")

    def test_the_flag_guard_reddens_when_the_authorization_is_removed(self):
        """结构守卫自己也要能红：把"用户显式授权"那层 if 去掉，守卫必须报错。"""
        source = (DESKTOP / "hcis_desktop.py").read_text(encoding="utf-8")
        anchor = 'if not getattr(args, "authorize_wal_recovery", False):'
        self.assertEqual(source.count(anchor), 1, anchor)
        mutant = source.replace(anchor, "if True:")
        self.assertNotEqual(mutant, source)
        facts = serve_structure(mutant)
        self.assertFalse(facts["recovery_behind_explicit_flag"],
                         "去掉授权判断之后，recovery_behind_explicit_flag 必须变 False")

    def test_the_preflight_itself_never_calls_the_products_resolving_path(self):
        """预检那段不许借 `get_runtime().resolve()` 拿库位置 —— 那一次 resolve
        就是 verify()，也就是"先打开再检查"。位置只准从 marker 的记录来。"""
        source = (DESKTOP / "hcis_desktop.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        serve = next(node for node in ast.walk(tree)
                     if isinstance(node, ast.FunctionDef) and node.name == "_serve")
        preflight_line = next(node.lineno for node in ast.walk(serve)
                              if isinstance(node, ast.Call)
                              and getattr(node.func, "id", None) == "preflight_workspace")
        offenders = [node.lineno for node in ast.walk(serve)
                     if isinstance(node, ast.Call)
                     and getattr(node.func, "attr", None) in ("resolve", "require", "status")
                     and node.lineno < preflight_line]
        self.assertEqual(offenders, [], "这些行在预检之前打开了产品存储：%s" % offenders)
        helper = next(node for node in ast.walk(tree)
                      if isinstance(node, ast.FunctionDef)
                      and node.name == "recorded_database_path")
        helper_source = ast.get_source_segment(source, helper) or ""
        # 只查**调用**，不查文本：docstring 里提一句"不许调 get_runtime"是解释，
        # 不是罪证。拿字符串当触网证据，这条守卫会把注释也判成违规。
        calls = [getattr(node.func, "attr", None) or getattr(node.func, "id", None)
                 for node in ast.walk(helper) if isinstance(node, ast.Call)]
        self.assertFalse([name for name in calls
                          if name in ("get_runtime", "resolve", "require", "status")], calls)
        self.assertIn("database_relative_or_absolute_path", helper_source)

    def test_recorded_database_path_follows_the_products_own_rule(self):
        """marker 记了就照用（绝对路径原样），没记才用产品那句默认。"""
        made = launcher.recorded_database_path(pathlib_root / "nowhere",
                                               {"database_relative_or_absolute_path":
                                                "D:/somewhere/資料庫/hcis.db"})
        self.assertEqual(str(made[0]).replace("\\", "/"), "D:/somewhere/資料庫/hcis.db")
        self.assertIn("marker", made[1])
        fallback = launcher.recorded_database_path(pathlib_root / "ws", {})
        self.assertEqual(fallback[0].name, "hcis.db")
        self.assertIn("默认", fallback[1])


if __name__ == "__main__":
    unittest.main(verbosity=2)
