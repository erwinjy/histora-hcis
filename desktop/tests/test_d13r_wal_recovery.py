# -*- coding: utf-8 -*-
"""Owner 2026-10-23「RC1-D13-29 WAL 恢复」的启动器侧量具（PHASE 1 + PHASE 3 单元层）。

真桌面端到端另跑（d13r_wal_recovery.py）。这里钉的是判定与恢复的**规则本身**：
五态各自有真读数、未知一律 fail closed、恢复只在显式授权后动手、
非空 WAL 不当损坏证据、检查点要读它的真实结果列、原件在验证通过前一个字都不改。
每条判据都双向量：正例必须放行、反例必须变红。
"""
from __future__ import annotations

import ast
import importlib.util
import json
import os
import pathlib
import re
import shutil
import sqlite3
import subprocess
import sys
import threading
import time
import unittest

ROOT = pathlib.Path("D:/Project/历史知识库")
DESKTOP = ROOT / "desktop"
WORK = ROOT / "temp" / "d13r" / ("wal-tests-" + pathlib.Path(__file__).name)

_spec = importlib.util.spec_from_file_location("hcis_desktop_wal", DESKTOP / "hcis_desktop.py")
launcher = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(launcher)

WS_ID = "ws-wal-unit-1"


def fresh(name: str) -> pathlib.Path:
    directory = WORK / name
    if directory.exists():
        shutil.rmtree(directory)
    directory.mkdir(parents=True)
    return directory


def make_database(path: pathlib.Path, rows: int = 3, journal: str = "wal") -> dict:
    """建一份带 hcis_meta（工作区身份）与 sources 的真库，并留下若干已提交记录。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(str(path))
    con.execute("PRAGMA journal_mode=%s" % journal)
    con.execute("CREATE TABLE hcis_meta (key text primary key, value text not null)")
    con.execute("CREATE TABLE sources (id text primary key, title text)")
    con.execute("INSERT INTO hcis_meta (key, value) VALUES ('workspace_id', ?)", (WS_ID,))
    for index in range(rows):
        con.execute("INSERT INTO sources (id, title) VALUES (?, ?)",
                    ("src-%d" % index, "卷 %d" % index))
    con.commit()
    counts = {"sources": con.execute("SELECT COUNT(*) FROM sources").fetchone()[0]}
    con.close()
    return {"rows": counts, "journal": journal}


def abandon_a_wal(path: pathlib.Path, extra_rows: int = 2) -> dict:
    """子进程写完不关闭直接 os._exit —— 留下的就是"上次没收尾"的未合并 WAL。"""
    child = (
        "import os, sqlite3, sys\n"
        "con = sqlite3.connect(sys.argv[1], timeout=10)\n"
        "con.execute('PRAGMA journal_mode=wal')\n"
        "for index in range(int(sys.argv[2])):\n"
        "    con.execute('INSERT INTO sources (id, title) VALUES (?, ?)',\n"
        "                ('committed-%d' % index, '已提交 %d' % index))\n"
        "con.commit()\n"
        "os._exit(7)\n"
    )
    done = subprocess.run([sys.executable, "-X", "utf8", "-c", child, str(path),
                           str(extra_rows)], capture_output=True, text=True, timeout=120)
    wal = pathlib.Path(str(path) + "-wal")
    return {"child_rc": done.returncode, "wal_present": wal.is_file(),
            "wal_size": wal.stat().st_size if wal.is_file() else 0,
            "committed_rows_written": extra_rows}


def snapshot_readable(rows=None) -> dict:
    return {"readable": True, "rows": rows if rows is not None else [
        {"pid": 999999, "name": "explorer.exe", "command_line": ""}]}


def snapshot_unreadable() -> dict:
    return {"readable": False, "reason": "注入：进程快照拿不到", "rows": []}


def live_none(port: float = 0) -> dict:
    return {"status": None, "transport_error": "ConnectionRefusedError"}


class TestWalGate(unittest.TestCase):
    def test_no_wal_is_not_a_recovery_case(self):
        root = fresh("clean")
        db = root / "hcis.db"
        make_database(db, journal="wal")
        gate = launcher.wal_gate(db, root, root / "runtime", probes={
            "snapshot": snapshot_readable(), "holders": {"proven": True, "holders": []},
            "live": {"checked": [], "serving_this_workspace": []}})
        self.assertEqual(gate["state"], launcher.WAL_NO_PENDING)

    def test_empty_wal_file_is_still_not_pending(self):
        root = fresh("empty-wal")
        db = root / "hcis.db"
        make_database(db, journal="wal")
        pathlib.Path(str(db) + "-wal").write_bytes(b"")
        gate = launcher.wal_gate(db, root, root / "runtime", probes={
            "snapshot": snapshot_readable(), "holders": {"proven": True, "holders": []},
            "live": {"checked": [], "serving_this_workspace": []}})
        self.assertEqual(gate["state"], launcher.WAL_NO_PENDING)

    def test_pending_wal_with_no_writer_proven_is_a_recovery_request(self):
        root = fresh("pending")
        db = root / "hcis.db"
        make_database(db)
        abandoned = abandon_a_wal(db)
        self.assertTrue(abandoned["wal_size"] > 0, abandoned)
        gate = launcher.wal_gate(db, root, root / "runtime", probes={
            "snapshot": snapshot_readable(), "holders": {"proven": True, "holders": []},
            "live": {"checked": [], "serving_this_workspace": []}})
        self.assertEqual(gate["state"], launcher.WAL_RECOVERY_REQUIRED, gate)

    def test_unreadable_process_snapshot_fails_closed_instead_of_looking_clean(self):
        """Owner 明写：stale PID 或应用锁不足以证明"没有别人在用"。反过来，查不到进程
        也不能当成"没有别人" —— 那条如果放行，恢复就会在并发库上动写。"""
        root = fresh("unsafe")
        db = root / "hcis.db"
        make_database(db)
        abandon_a_wal(db)
        gate = launcher.wal_gate(db, root, root / "runtime", probes={
            "snapshot": snapshot_unreadable(),
            "live": {"checked": [], "serving_this_workspace": []}})
        self.assertEqual(gate["state"], launcher.WAL_RECOVERY_UNSAFE)
        self.assertEqual(gate["reason"], "CONTENTION_UNKNOWN")

    def test_a_foreign_command_line_naming_the_database_is_in_use(self):
        root = fresh("holder")
        db = root / "hcis.db"
        make_database(db)
        abandon_a_wal(db)
        other = [{"pid": 4242, "name": "dbbrowser.exe", "command_line": str(db)},
                 {"pid": 1, "name": "system", "command_line": ""}]
        holders = launcher.foreign_holders(db, root, snapshot_readable(other))
        self.assertEqual([row["pid"] for row in holders["holders"]], [4242])
        gate = launcher.wal_gate(db, root, root / "runtime", probes={
            "holders": holders, "live": {"checked": [], "serving_this_workspace": []}})
        self.assertEqual(gate["state"], launcher.WAL_IN_USE)

    def test_our_own_pids_are_not_counted_as_holders(self):
        root = fresh("self")
        db = root / "hcis.db"
        make_database(db)
        abandon_a_wal(db)
        mine = [{"pid": os.getpid(), "name": "python.exe", "command_line": str(db)},
                {"pid": launcher.parent_process_id(), "name": "python.exe",
                 "command_line": str(db)}]
        holders = launcher.foreign_holders(db, root, snapshot_readable(mine))
        self.assertEqual(holders["holders"], [], holders)

    def test_a_live_instance_serving_this_workspace_is_in_use_but_a_dead_one_is_not(self):
        """端口文件可以是上一次被强杀留下的尸体：只有 /health 真应答才算"有人在服务"。"""
        root = fresh("live")
        db = root / "hcis.db"
        make_database(db)
        abandon_a_wal(db)
        instance = root / "runtime"
        (instance / "shell").mkdir(parents=True)
        payload = {"schema": launcher.PORT_FILE_SCHEMA, "port": 65001, "pid": 7777,
                   "workspace": str(root)}
        write_json(instance / "shell" / "port.json", payload)
        serving = launcher.live_instances(instance, str(root), http_probe=lambda port: {
            "status": 200, "body": "ok"})
        self.assertEqual(len(serving["serving_this_workspace"]), 1)
        stale = launcher.live_instances(instance, str(root), http_probe=lambda port: live_none())
        self.assertEqual(stale["serving_this_workspace"], [], "尸体端口文件不该算并发")
        other = launcher.live_instances(instance, "D:/另一个工作区", http_probe=lambda port: {
            "status": 200})
        self.assertEqual(other["serving_this_workspace"], [], "别的库的服务者不算这条库被占用")
        gate = launcher.wal_gate(db, root, instance, probes={
            "snapshot": snapshot_readable(), "holders": {"proven": True, "holders": []},
            "live": serving})
        self.assertEqual(gate["state"], launcher.WAL_IN_USE)
        gate_dead = launcher.wal_gate(db, root, instance, probes={
            "snapshot": snapshot_readable(), "holders": {"proven": True, "holders": []},
            "live": stale})
        self.assertEqual(gate_dead["state"], launcher.WAL_RECOVERY_REQUIRED)

    def test_stale_port_files_are_probed_concurrently_not_one_timeout_at_a_time(self):
        """实例目录会积压被强杀那几轮留下的端口文件，而本机连一个已关闭的回环端口要
        挂满 2 秒才超时。串行探测 ⇒ 恢复要付 文件数×2 秒，窗口的端口预算内交不出端口
        文件（RC1-D13-29 实测 52 秒被判 PORT_FILE_MISSING）。这条钉的是"并发等"，
        不是"少探几个"：每个文件仍然要被探到，判定口径不变。"""
        root = fresh("probe-parallel")
        instance = root / "runtime"
        (instance / "shell").mkdir(parents=True)
        for index in range(8):
            write_json(instance / "shell" / f"port-{index}.json", {
                "schema": launcher.PORT_FILE_SCHEMA, "port": 64000 + index,
                "pid": 1000 + index, "workspace": str(root)})
        lock = threading.Lock()
        state = {"active": 0, "peak": 0, "calls": 0}

        def probe(port):
            with lock:
                state["calls"] += 1
                state["active"] += 1
                state["peak"] = max(state["peak"], state["active"])
            time.sleep(0.05)
            with lock:
                state["active"] -= 1
            return live_none(port)

        out = launcher.live_instances(instance, str(root), http_probe=probe)
        self.assertEqual(state["calls"], 8, "每个端口文件都必须被探到")
        self.assertEqual(len(out["checked"]), 8)
        self.assertGreater(state["peak"], 1,
                           "尸体端口文件被串行逐个等待了：恢复会付 文件数×超时")


class TestWalInspection(unittest.TestCase):
    """日志结构这一层必须双向：好的放行、坏的叫停，别把"看不清"说成"没问题"。"""

    def test_valid_abandoned_wal_is_usable_and_counts_its_commit_frames(self):
        root = fresh("inspect-good")
        db = root / "hcis.db"
        make_database(db)
        abandon_a_wal(db, extra_rows=4)
        made = launcher.inspect_wal(db)
        self.assertTrue(made["usable"], made)
        self.assertGreaterEqual(made["commit_frames"], 1, made)
        self.assertTrue(512 <= made["page_size"] <= 65536
                        and made["page_size"] & (made["page_size"] - 1) == 0, made)
        self.assertGreater(made["complete_frames"], 0, made)

    def test_truncated_wal_is_not_usable(self):
        root = fresh("inspect-bad")
        db = root / "hcis.db"
        make_database(db)
        abandon_a_wal(db, extra_rows=4)
        wal = pathlib.Path(str(db) + "-wal")
        wal.write_bytes(wal.read_bytes()[:40] + bytes(128))
        made = launcher.inspect_wal(db)
        self.assertFalse(made["usable"], made)
        self.assertIn(made["reason"], ("WAL_TRUNCATED_OR_REWRITTEN",
                                       "WAL_HAS_NO_VALID_COMMITTED_FRAMES"))

    def test_random_bytes_are_not_a_wal(self):
        root = fresh("inspect-garbage")
        db = root / "hcis.db"
        make_database(db)
        pathlib.Path(str(db) + "-wal").write_bytes(b"\x00\x01\x02\x03" * 64)
        made = launcher.inspect_wal(db)
        self.assertFalse(made["usable"])
        self.assertEqual(made["reason"], "WAL_MAGIC_UNRECOGNISED")

    def test_no_wal_file_is_reported_as_absent_not_as_damage(self):
        root = fresh("inspect-none")
        db = root / "hcis.db"
        make_database(db)
        made = launcher.inspect_wal(db)
        self.assertEqual(made["reason"], "NO_WAL_FILE")
        self.assertFalse(made["present"])


class TestCheckPointSemantics(unittest.TestCase):
    def test_busy_or_incomplete_checkpoint_is_never_a_success(self):
        class Fake:
            def __init__(self, row):
                self.row = row

            def execute(self, _sql):
                class Cursor:
                    def fetchone(inner):
                        return self.row
                return Cursor()

        self.assertFalse(launcher._checkpoint_and_read_results(Fake((1, 100, 0)))["complete"])
        self.assertFalse(launcher._checkpoint_and_read_results(Fake((0, 100, 40)))["complete"])
        self.assertTrue(launcher._checkpoint_and_read_results(Fake((0, 40, 40)))["complete"])
        self.assertFalse(launcher._checkpoint_and_read_results(Fake((None, None, None)))["complete"])

        class Boom:
            def execute(self, _sql):
                raise sqlite3.Error("disk I/O error")

        refused = launcher._checkpoint_and_read_results(Boom())
        self.assertFalse(refused["complete"])
        self.assertIn("disk I/O", refused["error"])

    def test_snapshot_copy_hashes_are_independently_recomputed(self):
        root = fresh("copy")
        source = root / "a.db"
        source.write_bytes(b"historical bytes" * 1000)
        made = launcher._copy_streamed(source, root / "sub" / "a.db")
        import hashlib
        expected = hashlib.sha256(source.read_bytes()).hexdigest()
        self.assertEqual(made["source_sha256"], expected)
        self.assertEqual(made["written_sha256"], expected)
        self.assertTrue(made["verified"])
        self.assertEqual((root / "sub" / "a.db").read_bytes(), source.read_bytes())


class TestRecovery(unittest.TestCase):
    def gate_probes(self, root, db):
        return {"snapshot": snapshot_readable(),
                "holders": {"proven": True, "holders": []},
                "live": {"checked": [], "serving_this_workspace": []}}

    def test_recovery_is_not_attempted_when_the_state_is_not_a_recovery_request(self):
        root = fresh("skip")
        db = root / "hcis.db"
        make_database(db)
        before = launcher._file_state(db)
        result = launcher.recover_wal(db, root, root / "runtime", {"workspace_id": WS_ID},
                                      probes=self.gate_probes(root, db))
        self.assertEqual(result["state"], launcher.WAL_NO_PENDING)
        self.assertFalse(result["performed"])
        self.assertTrue(result["refused_before_any_write"])
        self.assertFalse((root / "runtime").exists(), "没到恢复就不该建恢复目录")
        self.assertEqual(launcher._file_state(db), before)

    def test_recovery_of_an_abandoned_wal_keeps_committed_records(self):
        root = fresh("recover")
        db = root / "hcis.db"
        made = make_database(db, rows=3)
        abandoned = abandon_a_wal(db, extra_rows=2)
        self.assertTrue(abandoned["wal_size"] > 0, abandoned)
        before = launcher._file_state(db)
        result = launcher.recover_wal(db, root, root / "runtime", {"workspace_id": WS_ID},
                                      probes=self.gate_probes(root, db))
        self.assertEqual(result["state"], launcher.WAL_RECOVERY_COMPLETE,
                         json.dumps(result.get("steps") or result, ensure_ascii=False)[:600])
        self.assertEqual(result["reason"], "RECOVERY_VALIDATED")
        self.assertTrue(result["rollback_available"])
        steps = result["steps"]
        self.assertEqual(steps["copy_integrity"], "ok")
        self.assertTrue(steps["copy_checkpoint"]["complete"], steps["copy_checkpoint"])
        self.assertTrue(steps["active_checkpoint"]["complete"], steps["active_checkpoint"])
        self.assertEqual(steps["copy_census_before_checkpoint"]["tables"],
                         steps["copy_census_after_checkpoint"]["tables"])
        self.assertEqual(steps["active_census_after"]["tables"].get("sources"),
                         made["rows"]["sources"] + abandoned["committed_rows_written"])
        self.assertTrue(steps["copy_identity_matches_marker"])
        # 原件必须真的被收尾（不是又留一份新的未合并 WAL）；快照留在盘上作回滚证据。
        self.assertEqual(launcher._file_state(db)["present"], True)
        self.assertFalse((launcher._file_state(pathlib.Path(str(db) + "-wal"))
                          .get("size")), "恢复完成后不该再有未合并帧")
        snapshot = pathlib.Path(result["rollback_dir"]) / "snapshot"
        self.assertTrue((snapshot / db.name).is_file())
        self.assertEqual(launcher._file_state(snapshot / db.name)["sha256"],
                         result["snapshot"]["database"]["source_sha256"],
                         "快照必须还是恢复前那份字节，否则回滚证据是空的")
        # 再判一次：现在应该是"没有待合并 WAL"，可以直接进正常预检。
        again = launcher.wal_gate(db, root, root / "runtime", probes=self.gate_probes(root, db))
        self.assertEqual(again["state"], launcher.WAL_NO_PENDING)

    def test_identity_that_does_not_match_the_marker_is_a_failure_not_a_rewrite(self):
        root = fresh("identity")
        db = root / "hcis.db"
        make_database(db)
        abandon_a_wal(db)
        before = launcher._file_state(db)
        result = launcher.recover_wal(db, root, root / "runtime",
                                      {"workspace_id": "不是同一个工作区"},
                                      probes=self.gate_probes(root, db))
        self.assertEqual(result["state"], launcher.WAL_RECOVERY_FAILED)
        self.assertIn("WORKSPACE_IDENTITY_DISAGREES", result["reason"])
        self.assertFalse(result.get("changed_the_active_database") is True)
        self.assertEqual(launcher._file_state(db), before, "被拒的恢复不许动原件")

    def test_truncated_wal_is_refused_by_sqlite_not_reported_as_recovered(self):
        """Owner 原话：非空 WAL 不是损坏的证据 —— 但真坏了也不能被报成"恢复完成"。
        这里把头还在、内容被截断的 WAL 喂进去，恢复必须失败并保住原件。"""
        root = fresh("truncated")
        db = root / "hcis.db"
        make_database(db)
        abandon_a_wal(db, extra_rows=3)
        wal = pathlib.Path(str(db) + "-wal")
        blob = wal.read_bytes()
        wal.write_bytes(blob[:40] + bytes(128))
        before = launcher._file_state(db)
        result = launcher.recover_wal(db, root, root / "runtime", {"workspace_id": WS_ID},
                                      probes=self.gate_probes(root, db))
        self.assertIn(result["state"], (launcher.WAL_RECOVERY_FAILED,
                                        launcher.WAL_RECOVERY_UNSAFE), result.get("reason"))
        self.assertNotEqual(result["state"], launcher.WAL_RECOVERY_COMPLETE)
        self.assertEqual(launcher._file_state(db)["sha256"], before["sha256"],
                         "原件要么原样、要么已按快照还原，二者都不许留下半完成状态")
        self.assertTrue(result.get("refused_before_any_write"),
                        "结构不可用的 WAL 必须在下一次写之前就拒掉，不是跑到一半才失败")
        self.assertFalse((root / "runtime").exists(),
                         "拒掉的那一轮不该建恢复目录、不该留快照")
        self.assertIn(result.get("reason"), ("WAL_TRUNCATED_OR_REWRITTEN",
                                             "WAL_HAS_NO_VALID_COMMITTED_FRAMES"))

    def test_recovery_screen_text_comes_from_the_launcher_verbatim(self):
        payload = launcher.recovery_screen_payload()
        self.assertEqual(payload["title"], "检测到上次未完成的数据库会话")
        self.assertEqual(payload["explanation"],
                         "史鉴检测到尚未合并的数据库日志。为保护研究数据，需要先完成安全恢复。")
        self.assertEqual(payload["actions"], ["恢复数据库并继续", "查看详情", "取消"])
        self.assertEqual(payload["flag"], launcher.RECOVERY_FLAG)
        self.assertTrue(payload["possible"])

    def test_the_flat_offer_is_scalars_only_and_the_producer_writes_the_readers_own_shape(self):
        # 外壳那侧的读取器（main.rs::serde_like）只认 `"键": "值"` 与数字两种标量。
        # 恢复屏要是被写成嵌套对象，窗口里就是"一个字都没说"，而启动器还以为自己报了。
        gate = {"state": launcher.WAL_RECOVERY_REQUIRED, "reason": "WAL 里有 2 个提交帧"}
        fields = launcher.recovery_flat_fields(gate)
        for key, value in fields.items():
            self.assertIsInstance(value, str, "%s 不是字符串，扁平读取器会静默返回空" % key)
            self.assertTrue(value.strip(), "%s 是空串，外壳会整份拒掉恢复屏" % key)
        self.assertEqual(fields["recovery_title"], launcher.RECOVERY_TITLE_CN)
        self.assertEqual(fields["recovery_explanation"], launcher.RECOVERY_EXPLANATION_CN)
        self.assertEqual(fields["recovery_flag"], launcher.RECOVERY_FLAG)
        self.assertEqual([fields["recovery_action_%d" % i]
                          for i in range(1, len(launcher.RECOVERY_ACTIONS_CN) + 1)],
                         list(launcher.RECOVERY_ACTIONS_CN))
        self.assertNotIn("recovery_action_%d" % (len(launcher.RECOVERY_ACTIONS_CN) + 1), fields,
                         "多出来一个动作：外壳那一侧的动作数是写死对照的，两边会各说各话")
        self.assertEqual(fields["wal_state"], launcher.WAL_RECOVERY_REQUIRED)
        # 没有 gate 读数时不许造一个空状态出来（空串 = 外壳读不出文案，不是"测到空状态"）。
        self.assertNotIn("wal_state", launcher.recovery_flat_fields())
        self.assertNotIn("wal_reason", launcher.recovery_flat_fields())
        # 真生产者落盘的那份文本，键值之间是 json.dumps 默认的 `"key": "value"`。
        # 按连写（"key":"value"）匹配的读取器会静默返回空 —— D1-2 第一轮就栽在这里。
        destination = fresh("flat-offer") / "startup-error.json"
        payload = {"schema": launcher.STARTUP_ERROR_SCHEMA, "code": launcher.RECOVERY_CODE,
                   "detail": "x", "python_pid": 1, "bootloader_pid": 2}
        payload.update(fields)
        launcher.write_port_file(str(destination), payload)
        text = destination.read_text(encoding="utf-8")
        for key in ("recovery_title", "recovery_explanation", "recovery_flag",
                    "recovery_action_1", "recovery_action_3", "wal_state"):
            self.assertIn('"%s": "' % key, text, "%s 不是按生产者自己的形状落盘的" % key)
        self.assertIn(launcher.RECOVERY_TITLE_CN, text, "中文被转义了：外壳按字节读会拿到 \\uXXXX")
        self.assertNotIn("\\u", text, "ensure_ascii 被改掉了，恢复屏到窗口里就是一串转义码")

    def test_unusable_backup_destination_is_a_named_refusal_not_a_crash(self):
        """H 例实测到的真缺陷：备份落点不可用时，`shutil.disk_usage` 抛的 PermissionError
        会一路逃出 `_serve`（窗口里既没有具名码也没有回滚说明）。修好之后必须是一条
        具名的、发生在任何写之前的安全拒绝。"""
        root = fresh("backup-blocked")
        db = root / "hcis.db"
        make_database(db)
        abandon_a_wal(db, extra_rows=1)
        # 用一个**文件**当实例目录：mkdir 必然以 OSError 失败，等价于"落点不可写"，
        # 但不需要动 ACL（ACL 在别的机器上的行为不一样，这条要能搬到别处跑）。
        blocker = root / "这是一个文件不是目录"
        blocker.write_bytes(b"blocker")
        before = launcher._file_state(db)
        out = launcher.recover_wal(db, root, blocker / "runtime",
                                   {"workspace_id": WS_ID},
                                   probes={"snapshot": snapshot_readable(),
                                           "holders": {"proven": True, "holders": []},
                                           "live": {"checked": [],
                                                    "serving_this_workspace": []}})
        self.assertEqual(out["state"], launcher.WAL_RECOVERY_UNSAFE, out)
        self.assertTrue(str(out.get("reason")).startswith("BACKUP_DESTINATION_UNUSABLE"),
                        out.get("reason"))
        self.assertTrue(out.get("refused_before_any_write"),
                        "拒绝必须发生在任何写之前，不是崩在半路")
        self.assertFalse(out.get("changed_the_active_database"))
        self.assertEqual(launcher._file_state(db), before, "原件必须一个字都没动")
        self.assertFalse(blocker.read_bytes() == b"", "探针文件本身也不该被写坏")

    def test_insufficient_free_space_is_its_own_named_reason(self):
        """分支标定（monkeypatch）：真把盘填满在这台机器上做不到，所以这条只在单位层钉，
        信封里对应的真产物腿明确写 NOT_MEASURED —— 不拿这条冒充"空间不足已实测"。"""
        root = fresh("no-space")
        db = root / "hcis.db"
        make_database(db)
        abandon_a_wal(db, extra_rows=1)
        before = launcher._file_state(db)
        original = shutil.disk_usage        # 启动器里是函数内 import，补的是同一个模块对象

        def tiny(path):
            # 保持 namedtuple 类型：判据读的是 `.free`，返回裸元组会当场变 AttributeError，
            # 那条红就成了量具的错而不是分支的错。
            real = original(path)
            return type(real)(real.total, real.used, 1024)   # 剩 1KB，远小于副本所需

        shutil.disk_usage = tiny
        try:
            out = launcher.recover_wal(db, root, root / "runtime", {"workspace_id": WS_ID},
                                       probes={"snapshot": snapshot_readable(),
                                               "holders": {"proven": True, "holders": []},
                                               "live": {"checked": [],
                                                        "serving_this_workspace": []}})
        finally:
            shutil.disk_usage = original
        self.assertEqual(out["reason"], "INSUFFICIENT_STORAGE_FOR_SNAPSHOT", out)
        self.assertEqual(out["state"], launcher.WAL_RECOVERY_UNSAFE)
        self.assertTrue(out.get("refused_before_any_write"))
        # 注入本身要作证：读数里那条 free 必须是被压小过的 1KB，否则这条分支根本没被走到。
        self.assertEqual((out.get("disk") or {}).get("free_bytes"), 1024, out.get("disk"))
        self.assertEqual(launcher._file_state(db), before)
        self.assertFalse(out.get("snapshot"), "空间不够就不该建出快照内容")
        snapshot_dir = root / "runtime"
        if snapshot_dir.exists():
            self.assertEqual([p for p in snapshot_dir.rglob("*") if p.is_file()], [],
                             "拒掉的那一轮除空目录外不许留下任何东西")

    def test_serve_reports_the_recovery_refusal_with_the_flat_fields(self):
        """_serve 里那一处 RECOVERY_CODE 拒绝，extra 必须是扁平字段（不能退回嵌套那份）。

        这条是"恢复屏在窗口里到底有没有内容"的第一环：extra 换成嵌套对象，
        启动器照样写文件、照样退非零码、外壳照样报具名失败，唯独三个按钮一个都不出现。
        """
        tree = ast.parse((DESKTOP / "hcis_desktop.py").read_text(encoding="utf-8"))
        serve = next(node for node in ast.walk(tree)
                     if isinstance(node, ast.FunctionDef) and node.name == "_serve")
        named = 0
        for node in ast.walk(serve):
            if not (isinstance(node, ast.Call)
                    and getattr(node.func, "id", "") == "StartupFailure"):
                continue
            first = node.args[0] if node.args else None
            if not (isinstance(first, ast.Name) and first.id == "RECOVERY_CODE"):
                continue
            named += 1
            extra = next((kw.value for kw in node.keywords if kw.arg == "extra"), None)
            self.assertIsInstance(extra, ast.Call,
                                  "恢复拒绝的 extra 不再是函数调用（退回嵌套那份？）")
            self.assertEqual(getattr(extra.func, "id", ""), "recovery_flat_fields",
                             "恢复拒绝的 extra 不是扁平字段那份")
        self.assertEqual(named, 1, "RECOVERY_CODE 的具名拒绝应当只有一处，实测 %d 处" % named)

    def test_the_recovery_line_prints_the_checkpoints_own_result_columns(self):
        """披露必须是检查点**自己的三列**，不是"它返回了个状态"。

        Owner 的原话：不许因为一个检查点"看起来成功"就复用它的结果。启动器里
        `_checkpoint_and_read_results` 已经把三列读回来了；这条静态守卫钉的是
        `__serve__` 有没有把它们印出来 —— 印不出来，端到端那一腿就只能靠猜。
        """
        source = (DESKTOP / "hcis_desktop.py").read_text(encoding="utf-8")
        tree = ast.parse(source)
        serve = next(node for node in ast.walk(tree)
                     if isinstance(node, ast.FunctionDef) and node.name == "_serve")
        printed = [ast.unparse(node) for node in ast.walk(serve)
                   if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "print"
                   and "WAL 恢复" in ast.unparse(node)]
        self.assertEqual(len(printed), 1, "WAL 恢复的披露应当只有一处")
        for token in ("busy", "log_frames", "checkpointed_frames", "complete",
                      "active_census_before", "active_census_after", "rollback_dir"):
            self.assertIn(token, printed[0], "披露里少了 %s" % token)

    def test_the_shell_reads_exactly_the_flat_keys_the_launcher_emits(self):
        """跨语言契约：恢复屏要读的键名与动作数，从**外壳自己的源码**里取，不在测试里手抄。

        手抄等于两个方向都可能漂：启动器改了键名，测试还对着旧键名放行，窗口里就空白；
        外壳加了必填键，启动器不知道自己漏了。现在两边任意一边改动都会让这条变红。
        """
        source = (ROOT / "hcis" / "frontend" / "src-tauri" / "src" / "main.rs"
                  ).read_text(encoding="utf-8")
        count_match = re.search(r"const RECOVERY_ACTION_COUNT: usize = (\d+);", source)
        self.assertIsNotNone(count_match, "外壳里的恢复动作数常量不见了，这条对照成了空转")
        action_count = int(count_match.group(1))
        self.assertEqual(action_count, len(launcher.RECOVERY_ACTIONS_CN),
                         "外壳期待的动作数与启动器给的动作数不一致")
        wanted = set(re.findall(r'payload\.text\("(recovery_[a-z_0-9]+)"\)', source))
        self.assertIn('"recovery_action_{index}"', source,
                      "外壳里没有按 index 取动作的那个键名，动作数对照成了空转")
        wanted |= {"recovery_action_%d" % i for i in range(1, action_count + 1)}
        self.assertGreaterEqual(len(wanted), 4,
                                "没从外壳源码里提出必填键（锚点漂了），这条对照不能算通过")
        emitted = set(launcher.recovery_flat_fields({"state": "s", "reason": "r"}))
        self.assertFalse(wanted - emitted, "外壳必填而启动器不给的恢复屏字段：%s"
                         % sorted(wanted - emitted))


class TestShutdownCheckpoint(unittest.TestCase):
    """PHASE 6：正常关闭的有界收尾。判据的两边都要量：该动手时真收尾了，
    不该动手时**一个字节都没动**（"跳过"不能靠返回值自证）。"""

    def quiet_probes(self, holders=None):
        return {"snapshot": snapshot_readable(),
                "holders": {"proven": True, "holders": holders or []},
                "live": {"checked": [], "serving_this_workspace": []}}

    def rows(self, db):
        con = sqlite3.connect(str(db))
        try:
            return con.execute("select count(*) from sources").fetchone()[0]
        finally:
            con.close()

    def test_clean_shutdown_without_pending_wal_does_nothing_and_says_so(self):
        root = fresh("shutdown-clean")
        db = root / "hcis.db"
        make_database(db)                      # 正常关闭：SQLite 自己就把 -wal 删了
        before = launcher._file_state(db)
        out = launcher.shutdown_checkpoint(db, root, root / "runtime", self.quiet_probes())
        self.assertEqual(out["state_at_shutdown"], launcher.WAL_NO_PENDING)
        self.assertFalse(out["attempted"], "没有待合并日志就不该开一次库")
        self.assertEqual(out["reason"], "NO_WAL_PENDING")
        self.assertTrue(out["complete"])
        self.assertEqual(out["steps"], [])
        self.assertEqual(launcher._file_state(db), before, "没待合并日志时库字节必须未变")
        self.assertFalse((root / "runtime").exists())

    def test_shutdown_checkpoints_an_abandoned_wal_and_keeps_committed_rows(self):
        root = fresh("shutdown-pending")
        db = root / "hcis.db"
        make_database(db, rows=3)
        abandoned = abandon_a_wal(db, extra_rows=2)
        self.assertTrue(abandoned["wal_size"] > 0, abandoned)
        out = launcher.shutdown_checkpoint(db, root, root / "runtime", self.quiet_probes(),
                                           budget=30.0)
        self.assertEqual(out["state_at_shutdown"], launcher.WAL_RECOVERY_REQUIRED)
        self.assertTrue(out["attempted"])
        self.assertEqual([step["mode"] for step in out["steps"]], ["PASSIVE", "TRUNCATE"],
                         "收尾顺序或步数变了：PASSIVE 先试、TRUNCATE 才收住文件")
        for step in out["steps"]:
            self.assertTrue(step["executed"], step)
            self.assertEqual(step["busy"], 0, step)
            self.assertTrue(step["within_budget"], step)
        self.assertTrue(out["complete"], out)
        self.assertEqual(out["substitute_for_recovery"], False,
                         "关闭收尾必须自己声明它不是恢复的替代品")
        self.assertEqual(self.rows(db), 5, "已提交的记录必须还在（3+2）")
        wal = pathlib.Path(str(db) + "-wal")
        self.assertEqual(wal.stat().st_size if wal.is_file() else 0, 0,
                         "TRUNCATE 成功之后 WAL 应该收住，别再留给下一次启动")

    def test_shutdown_never_forces_while_another_process_may_be_using_the_database(self):
        root = fresh("shutdown-busy")
        db = root / "hcis.db"
        make_database(db)
        abandon_a_wal(db, extra_rows=1)
        holders = [{"pid": 4242, "name": "python.exe",
                    "command_line": "HCIS-Runtime.exe --workspace %s" % db}]
        busy = self.quiet_probes(holders=holders)
        wal = pathlib.Path(str(db) + "-wal")
        before = launcher._file_state(wal)
        out = launcher.shutdown_checkpoint(db, root, root / "runtime", busy)
        self.assertEqual(out["state_at_shutdown"], launcher.WAL_IN_USE)
        self.assertFalse(out["attempted"], "有人在用还去强制收尾 = 抢别人的 WAL")
        self.assertEqual(out["reason"], "NOT_QUIESCED")
        self.assertIsNone(out["complete"], "跳过的时候 complete 不许写 True 或 0")
        self.assertEqual(launcher._file_state(wal), before, "跳过那一支必须真没碰 WAL")
        # 同一条判据的另一边：把"还有别人"这条证据撤掉，同样的库就真的收尾了。
        cleared = launcher.shutdown_checkpoint(db, root, root / "runtime", self.quiet_probes(),
                                               budget=30.0)
        self.assertTrue(cleared["attempted"] and cleared["complete"], cleared)

    def test_unprovable_contention_skips_instead_of_looking_clean(self):
        root = fresh("shutdown-unknown")
        db = root / "hcis.db"
        make_database(db)
        abandon_a_wal(db, extra_rows=1)
        wal = pathlib.Path(str(db) + "-wal")
        before = launcher._file_state(wal)
        out = launcher.shutdown_checkpoint(db, root, root / "runtime",
                                           {"snapshot": snapshot_unreadable(),
                                            "live": {"checked": [],
                                                     "serving_this_workspace": []}})
        self.assertEqual(out["state_at_shutdown"], launcher.WAL_RECOVERY_UNSAFE)
        self.assertEqual(out["reason"], "NOT_QUIESCED")
        self.assertFalse(out["attempted"])
        self.assertEqual(launcher._file_state(wal), before)

    def test_the_bounded_budget_is_measured_and_disclosed(self):
        root = fresh("shutdown-budget")
        db = root / "hcis.db"
        make_database(db)
        abandon_a_wal(db, extra_rows=1)
        wal = pathlib.Path(str(db) + "-wal")
        before = launcher._file_state(wal)
        out = launcher.shutdown_checkpoint(db, root, root / "runtime", self.quiet_probes(),
                                           budget=-1.0)   # 已经超时的预算：一步都不许走
        self.assertTrue(out["attempted"])
        self.assertEqual(out["reason"], "BUDGET_EXHAUSTED")
        self.assertFalse(out["complete"])
        self.assertEqual([step["reason"] for step in out["steps"]], ["BUDGET_EXHAUSTED"])
        self.assertEqual(launcher._file_state(wal), before, "超时之后不许留下半个检查点")

    def test_the_checkpoint_budget_is_not_eaten_by_the_contention_probe(self):
        """RC1-D13-31 的复现与修复证明：预算只能花在检查点上。

        K 例实测到 `关闭收尾 = BUDGET_EXHAUSTED · 收尾完成=False`：入口起算的 8 秒预算被
        `wal_gate` 的进程枚举吃光，一个检查点都没跑，WAL 原样留给下一次启动。
        这里把那条真实耗时注入进来（慢的门 + 比它还小的预算）：修好之前这条必须红，
        修好之后两个检查点模式都要真跑过。
        """
        root = fresh("shutdown-slow-gate")
        db = root / "hcis.db"
        make_database(db)
        abandon_a_wal(db, extra_rows=1)
        original = launcher.wal_gate

        def slow_gate(*args, **kwargs):
            time.sleep(2.0)     # 真机上 Get-CimInstance 全机进程枚举就是这几秒
            return original(*args, **kwargs)

        launcher.wal_gate = slow_gate
        try:
            out = launcher.shutdown_checkpoint(db, root, root / "runtime",
                                               {"snapshot": snapshot_readable(),
                                                "holders": {"proven": True, "holders": []},
                                                "live": {"checked": [],
                                                         "serving_this_workspace": []}},
                                               budget=1.0)      # 比门本身还小：旧写法必饿死
        finally:
            launcher.wal_gate = original
        self.assertGreaterEqual(out["gate_seconds"], 1.5, "注入的慢门没生效，这条对照是空转")
        self.assertEqual(out["budget_secs"], 1.0)
        self.assertNotEqual(out["reason"], "BUDGET_EXHAUSTED",
                            "门把预算吃光了 = K 例那条红，检查点一次都没跑")
        self.assertEqual([step["mode"] for step in out["steps"]], ["PASSIVE", "TRUNCATE"])
        self.assertTrue(out["complete"], out)
        wal = pathlib.Path(str(db) + "-wal")
        self.assertEqual(wal.stat().st_size if wal.is_file() else 0, 0,
                         "收尾完成之后 WAL 应该收住，别把待合并状态留给下次启动")

    def test_serve_runs_the_closure_after_the_server_returns(self):
        """收尾必须在 `server.run()` **之后**：在那之前动库就是把还在跑的请求的 WAL 抢走。"""
        tree = ast.parse((DESKTOP / "hcis_desktop.py").read_text(encoding="utf-8"))
        serve = next(node for node in ast.walk(tree)
                     if isinstance(node, ast.FunctionDef) and node.name == "_serve")
        names = {}
        for node in ast.walk(serve):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if (isinstance(func, ast.Attribute) and func.attr == "run"
                    and getattr(func.value, "id", "") == "server"):
                names.setdefault("server.run", node.lineno)
            elif getattr(func, "id", "") == "shutdown_checkpoint":
                names.setdefault("shutdown_checkpoint", node.lineno)
        self.assertIn("server.run", names, "serve 里没有 server.run()，这条对照成了空转")
        self.assertIn("shutdown_checkpoint", names)
        self.assertGreater(names["shutdown_checkpoint"], names["server.run"],
                           "收尾排在 server.run() 之前 = 服务还在跑就动库")


class TestRollbackAndFrameRejection(unittest.TestCase):
    """独立复核（2026-10-23 只读评审）指出两条从没被执行过的路径：
    ① 帧头与盐值都还像真的、但页数据与校验和对不上的那一类坏法；
    ② 恢复已经打开过原件、随后失败时的回滚。
    两条都在这里被真的走一遍，并且要求**看得见差异**——不是"没报错就算过"。"""

    def probes(self, root):
        return {"snapshot": snapshot_readable(),
                "holders": {"proven": True, "holders": []},
                "live": {"checked": [], "serving_this_workspace": []}}

    def two_commits(self, db: pathlib.Path) -> dict:
        """两次独立提交 ⇒ 至少两个提交帧；坏掉最后一帧时，前面那次必须还在。"""
        child = (
            "import os, sqlite3, sys\n"
            "con = sqlite3.connect(sys.argv[1], timeout=10)\n"
            "con.execute('PRAGMA journal_mode=wal')\n"
            "for tag in ('first', 'second'):\n"
            "    con.execute('INSERT INTO sources (id, title) VALUES (?, ?)',\n"
            "                (tag, '已提交-' + tag))\n"
            "    con.commit()\n"
            "os._exit(7)\n")
        done = subprocess.run([sys.executable, "-X", "utf8", "-c", child, str(db)],
                              capture_output=True, text=True, timeout=120)
        wal = pathlib.Path(str(db) + "-wal")
        return {"rc": done.returncode, "wal_size": wal.stat().st_size if wal.is_file() else 0,
                "stderr_tail": (done.stderr or "")[-200:]}

    def corrupt_last_frame_page(self, db: pathlib.Path) -> dict:
        wal = pathlib.Path(str(db) + "-wal")
        raw = bytearray(wal.read_bytes())
        structure = launcher.inspect_wal(db)
        page_size = structure["page_size"]
        salts = bytes(raw[16:24])
        stride = 24 + page_size
        offsets, cursor = [], 32
        while cursor + stride <= len(raw):
            if bytes(raw[cursor + 8:cursor + 16]) != salts:
                break
            offsets.append(cursor)
            cursor += stride
        self.assertGreaterEqual(len(offsets), 2, "夹具没造出两帧，这一条测不到东西")
        last = offsets[-1]
        target = last + 24 + 5
        raw[target] = (raw[target] + 37) % 256
        wal.write_bytes(bytes(raw))
        return {"frames_parseable": len(offsets), "byte_offset": target,
                "page_size": page_size, "salts_untouched": True,
                "structure_after": launcher.inspect_wal(db)}

    def test_a_frame_sqlite_rejects_is_never_reported_as_recovered(self):
        root = fresh("frames")
        db = root / "hcis.db"
        made = make_database(db, rows=2)
        self.two_commits(db)
        poisoned = self.corrupt_last_frame_page(db)
        # 结构读数仍然"可用"（盐值与帧头都没动）——这正是它危险的地方。
        self.assertIs(poisoned["structure_after"]["usable"], True, poisoned["structure_after"])
        before = launcher._file_state(db)
        result = launcher.recover_wal(db, root, root / "runtime", {"workspace_id": WS_ID},
                                      probes=self.probes(root))
        self.assertNotEqual(result["state"], launcher.WAL_RECOVERY_COMPLETE,
                            json.dumps(result, ensure_ascii=False)[:700])
        self.assertIn("WAL_FRAMES_REJECTED_BY_SQLITE", str(result.get("reason")),
                      "SQLite 少收的帧必须点名，不能只说没验证过")
        frames = result.get("frames") or {}
        self.assertGreater(int(frames.get("parsed_by_us") or 0),
                           int(frames.get("accepted_by_sqlite") or 0), frames)
        # 原件必须还是恢复前那份字节（要么没动，要么按快照逐条还原过）。
        self.assertEqual(launcher._file_state(db)["sha256"], before["sha256"])

    def test_rollback_after_the_active_database_was_opened_restores_every_sidecar(self):
        """回滚这条路径以前**从没被执行过**（独立评审点名的那条）：
        这里让激活阶段的点算前后不一致来触发它，然后要求 db 与 WAL 都逐字节还原、
        并且还原条目是**逐条核对**过的（不是只比 database 那一条）。"""
        root = fresh("rollback")
        db = root / "hcis.db"
        make_database(db, rows=2)
        self.two_commits(db)
        before = {"db": launcher._file_state(db),
                  "wal": launcher._file_state(pathlib.Path(str(db) + "-wal"))}
        real_census = launcher._census_on
        seen = {"count": 0}

        def shifting_census(connection):
            seen["count"] += 1
            row = real_census(connection)
            if seen["count"] >= 4:        # 第 4 次点算 = 活动库"之后"那一次：凭空多出一行
                row = dict(row)
                row["tables"] = dict(row["tables"])
                row["tables"]["sources"] = row["tables"].get("sources", 0) + 1
            return row

        launcher._census_on = shifting_census
        try:
            result = launcher.recover_wal(db, root, root / "runtime", {"workspace_id": WS_ID},
                                          probes=self.probes(root))
        finally:
            launcher._census_on = real_census
        self.assertGreaterEqual(seen["count"], 4, "注入没落点：这一腿量不到回滚")
        self.assertEqual(result["state"], launcher.WAL_RECOVERY_FAILED,
                         json.dumps(result, ensure_ascii=False)[:600])
        self.assertIn("ACTIVE_RECOVERY_NOT_VERIFIED", str(result.get("reason")), result)
        rollback = result.get("rollback") or {}
        self.assertTrue(rollback, "激活失败必须带回滚读数")
        self.assertGreaterEqual(rollback.get("entries_checked") or 0, 2,
                                "只比对了 database 一条 = 没比 WAL：%s" % rollback)
        self.assertIs(rollback.get("matches_original_hashes"), True, rollback)
        for row in rollback.get("per_entry") or []:
            self.assertIs(row["ok"], True, row)
        self.assertEqual(launcher._file_state(db)["sha256"], before["db"]["sha256"],
                         "回滚之后原件必须还是恢复前那份字节")
        self.assertEqual(launcher._file_state(pathlib.Path(str(db) + "-wal"))["sha256"],
                         before["wal"]["sha256"], "WAL 也是原件的一部分")

    def test_a_rollback_that_cannot_write_says_so_instead_of_crashing(self):
        """原件被别的东西按住写不回去时，回滚自己也会失败 —— 那绝不能变成一条 traceback：
        人必须从读数里看到"回滚没做成、快照还在哪"。"""
        root = fresh("rollback-fail")
        db = root / "hcis.db"
        make_database(db, rows=2)
        self.two_commits(db)
        real_census = launcher._census_on
        real_copy = launcher._copy_streamed
        seen = {"count": 0}

        def shifting_census(connection):
            seen["count"] += 1
            row = real_census(connection)
            if seen["count"] >= 4:
                row = dict(row)
                row["tables"] = dict(row["tables"])
                row["tables"]["sources"] = row["tables"].get("sources", 0) + 1
            return row

        def refuse_work_copy(source, destination):
            if pathlib.Path(destination).name == "hcis.db" and seen["count"] >= 4:
                raise PermissionError(13, "拒绝访问（标定注入：还原写不进去）")
            return real_copy(source, destination)

        launcher._census_on = shifting_census
        launcher._copy_streamed = refuse_work_copy
        try:
            result = launcher.recover_wal(db, root, root / "runtime", {"workspace_id": WS_ID},
                                          probes=self.probes(root))
        finally:
            launcher._census_on = real_census
            launcher._copy_streamed = real_copy
        self.assertEqual(result["state"], launcher.WAL_RECOVERY_FAILED, result)
        rollback = result.get("rollback") or {}
        self.assertIsNot(rollback.get("matches_original_hashes"), True,
                         "还原失败却报『与原件一致』= 把失败说成成功：%s" % rollback)
        self.assertTrue(any(row.get("ok") is not True and row.get("error")
                            for row in rollback.get("per_entry") or []), rollback)
        self.assertTrue(pathlib.Path(result["rollback_dir"]).is_dir(),
                        "回滚失败时快照必须还在，否则唯一原件就真没了")

    def test_working_copy_that_cannot_be_written_is_a_named_refusal_before_any_write(self):
        """这段在上一版落在 try 外面：PermissionError 逃出 _serve，
        窗口里既没有具名码也没有回滚说明（与 RC1-D13-32 同一形状，只是换了位置）。"""
        root = fresh("workcopy")
        db = root / "hcis.db"
        make_database(db, rows=2)
        abandon_a_wal(db)
        before = launcher._file_state(db)
        real_copy = launcher._copy_streamed
        calls = []

        def explode(source, destination):
            calls.append(str(destination))
            # 只炸"受控副本"那一段（快照已经成功了）；按父目录名认，别按路径里含不含 work 猜。
            if pathlib.Path(destination).parent.name == "work":
                raise PermissionError(13, "拒绝访问（标定注入）")
            return real_copy(source, destination)

        launcher._copy_streamed = explode
        try:
            result = launcher.recover_wal(db, root, root / "runtime", {"workspace_id": WS_ID},
                                          probes=self.probes(root))
        finally:
            launcher._copy_streamed = real_copy
        self.assertTrue(calls, "注入没落上：这条腿既不是产品的红也不是绿，要重跑")
        self.assertEqual(result["state"], launcher.WAL_RECOVERY_UNSAFE, result)
        self.assertIn("WORKING_COPY_WRITE_FAILED", str(result.get("reason")), result)
        self.assertIs(result.get("refused_before_any_write"), True, result)
        self.assertIs(result.get("changed_the_active_database"), False, result)
        self.assertEqual(launcher._file_state(db)["sha256"], before["sha256"])

    def test_both_volumes_are_checked_before_snapshotting(self):
        """备份卷宽裕、工作区卷满了 —— 上一版只查前者，于是检查点会在原件已被打开写之后才失败。"""
        import shutil as _shutil

        root = fresh("volumes")
        db = root / "hcis.db"
        make_database(db, rows=2)
        abandon_a_wal(db)
        real = _shutil.disk_usage

        def fake(path):
            usage = real(path)
            if str(path) == str(db.parent):
                return type(usage)(usage.total, usage.used, 1024)   # 工作区卷只剩 1KB
            return usage

        _shutil.disk_usage = fake
        try:
            result = launcher.recover_wal(db, root, root / "runtime", {"workspace_id": WS_ID},
                                          probes=self.probes(root))
        finally:
            _shutil.disk_usage = real
        self.assertEqual(result["state"], launcher.WAL_RECOVERY_UNSAFE, result)
        self.assertEqual(result.get("reason"), "INSUFFICIENT_STORAGE_IN_WORKSPACE_VOLUME",
                         result)
        self.assertIs(result.get("refused_before_any_write"), True, result)
        self.assertEqual((result.get("disk") or {}).get("workspace_free_bytes"), 1024,
                         "工作区卷的读数本身也要留档")

    def test_each_recovery_state_gets_its_own_window_code(self):
        self.assertEqual(launcher.CODE_FOR_STATE[launcher.WAL_RECOVERY_UNSAFE],
                         "WORKSPACE_WAL_RECOVERY_UNSAFE")
        self.assertEqual(launcher.CODE_FOR_STATE[launcher.WAL_RECOVERY_FAILED],
                         "WORKSPACE_WAL_RECOVERY_FAILED")
        self.assertEqual(len(set(launcher.CODE_FOR_STATE.values())), len(launcher.CODE_FOR_STATE),
                         "两种状态折成同一张码 = PHASE 1 要的『能区分』没做到")
        # 位置守卫：_serve 里恢复失败那条 raise 的**码参数**必须由这张表派生。
        # （只扫字面量会误伤表里的默认值，也拦不住"在别处又写死一次"。）
        tree = ast.parse((DESKTOP / "hcis_desktop.py").read_text(encoding="utf-8"))
        serve = next(node for node in ast.walk(tree)
                     if isinstance(node, ast.FunctionDef) and node.name == "_serve")
        uses_map, hard_coded = [], []
        for node in ast.walk(serve):
            if not (isinstance(node, ast.Call)
                    and getattr(node.func, "id", "") == "StartupFailure"
                    and node.args):
                continue
            first = node.args[0]
            text = ast.dump(first)
            if "CODE_FOR_STATE" in text:
                uses_map.append(node.lineno)
            elif isinstance(first, ast.Constant) and str(first.value).startswith("WORKSPACE_WAL"):
                hard_coded.append((node.lineno, first.value))
        self.assertTrue(uses_map, "恢复失败的码不再由 CODE_FOR_STATE 派生了")
        self.assertEqual(hard_coded, [], "有人把 WAL 码写死在 raise 里：%s" % hard_coded)

    def test_the_recovery_line_prints_both_checkpoint_groups(self):
        text = (DESKTOP / "hcis_desktop.py").read_text(encoding="utf-8")
        for token in ("检查点(副本)", "检查点(活动)", "帧数 结构=", "SQLite接受=",
                      "完整性 副本=", "活动="):
            self.assertIn(token, text, "恢复行少了这一列，判据就只能拿 0/0/0 那组空转：%s" % token)


def write_json(path: pathlib.Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8",
                    newline="\n")


class TestLockedSidecars(unittest.TestCase):
    """第七轮 R 例在产品里实测到的真缺陷：另一个进程持着这个库时，
    `_file_state` 的 read_bytes 抛 PermissionError 顶穿 _serve —— 退出码 1、
    没有 error 文件、窗口里没有具名码。这里钉住"读不出必须变成一个状态"。

    两种持法都要量，因为它们锁的**不是同一个文件**（这是测出来的，不是推的）：
      msvcrt 字节锁直接锁 -wal；
      真 SQLite 写事务（BEGIN IMMEDIATE）锁的是 -shm（wal-index），-wal 仍读得出。
    分类也不能按 errno 走：同一条 PermissionError 在 CPython 这里 winerror 是 None，
    所以判据用的是"选择性读不出"（库读得出、侧车读不出 = 有人在用；
    连库都读不出 = 说不清，按 UNSAFE 收）。
    """

    def byte_lock_holder(self, target: pathlib.Path, name: str, seconds: float = 25.0):
        script = ("import msvcrt, sys, time\n"
                  "handle = open(sys.argv[1], 'rb+')\n"
                  "msvcrt.locking(handle.fileno(), msvcrt.LK_LOCK, 4096)\n"
                  "open(sys.argv[2], 'w', encoding='utf-8').write('LOCKED')\n"
                  "time.sleep(float(sys.argv[3]))\n")
        return self._spawn(script, target, name, seconds)

    def sqlite_writer_holder(self, db: pathlib.Path, name: str, seconds: float = 25.0):
        script = ("import sqlite3, sys, time\n"
                  "con = sqlite3.connect(sys.argv[1], timeout=20)\n"
                  "con.execute('BEGIN IMMEDIATE')\n"
                  "con.execute('INSERT OR REPLACE INTO hcis_meta (key, value) VALUES (?, ?)',\n"
                  "            ('holder_lock', 'held'))\n"
                  "open(sys.argv[2], 'w', encoding='utf-8').write('HELD')\n"
                  "time.sleep(float(sys.argv[3]))\n")
        return self._spawn(script, db, name, seconds)

    def _spawn(self, script: str, target, name: str, seconds: float):
        marker = WORK / ("lock-marker-%s.txt" % name)
        if marker.is_file():
            marker.unlink()
        handle = subprocess.Popen([sys.executable, "-X", "utf8", "-c", script,
                                   str(target), str(marker), str(seconds)],
                                  stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        deadline = time.time() + 60
        while time.time() < deadline and not marker.is_file():
            time.sleep(0.2)
        return handle, marker

    def release(self, handle, marker: pathlib.Path) -> None:
        handle.terminate()
        try:
            handle.wait(timeout=20)
        except Exception:  # noqa: BLE001
            handle.kill()
        if marker.is_file():
            marker.unlink()

    def quiet_probes(self) -> dict:
        """进程枚举/活实例那两路都摆成"没有任何人"，这样唯一的事实就是文件锁本身。"""
        return {"snapshot": {"ok": True, "processes": []},
                "holders": {"proven": True, "holders": []},
                "live": {"checked": [], "serving_this_workspace": []}}

    def original_bytes(self, db: pathlib.Path) -> dict:
        # 只比库与 WAL：-shm 是共享内存索引，别的连接用过它之后本来就会变，
        # 把它算进"产品没动数据"会把产品的清白说成有罪（端到端那边同一条道理）。
        return {suffix: launcher._file_state(pathlib.Path(str(db) + suffix))["sha256"]
                for suffix in ("", "-wal")}

    def test_a_byte_locked_wal_is_recorded_as_unreadable_not_as_a_traceback(self):
        root = fresh("lock-read")
        db = root / "hcis.db"
        make_database(db)
        abandon_a_wal(db)
        wal = pathlib.Path(str(db) + "-wal")
        self.assertIsNotNone(launcher._file_state(wal)["sha256"],
                             "夹具自己没留下可读的 WAL，这条检查是空转")
        handle, marker = self.byte_lock_holder(wal, "lock-read")
        try:
            self.assertTrue(marker.is_file(), "字节锁没持上，这一腿什么都没量")
            row = launcher._file_state(wal)                      # 关键：不许抛
            self.assertIs(row["present"], True)
            self.assertIn("unreadable", row, row)
            self.assertIsNone(row["sha256"], "读不出却还有摘要 = 把缺测当读数")
            self.assertIsNot(row.get("winerror"), 33,
                             "实测这里 winerror 是 None；若哪天变成 33，说明还有第二条可用证据")
        finally:
            self.release(handle, marker)
        self.assertIsNotNone(launcher._file_state(wal)["sha256"],
                             "锁放开之后应该又能读出来（否则字节对照那一步没有意义）")

    def test_a_byte_locked_wal_becomes_named_in_use_and_writes_nothing(self):
        root = fresh("lock-gate")
        db = root / "hcis.db"
        make_database(db)
        abandon_a_wal(db)
        before = self.original_bytes(db)
        handle, marker = self.byte_lock_holder(pathlib.Path(str(db) + "-wal"), "lock-gate")
        try:
            self.assertTrue(marker.is_file())
            gate = launcher.wal_gate(db, root, root / "runtime", self.quiet_probes())
            self.assertEqual(gate["state"], launcher.WAL_IN_USE, gate)
            self.assertIn("DATABASE_FILES_LOCKED_BY_ANOTHER_PROCESS",
                          str(gate.get("reason")), gate)
            self.assertEqual(gate["evidence"]["locked"], ["wal"], gate["evidence"])
            self.assertIs(gate["evidence"]["database_readable"], True, gate["evidence"])
            self.assertFalse((root / "runtime").exists(),
                             "被拒的这一轮不许建恢复目录、不许留快照")
        finally:
            self.release(handle, marker)
        self.assertEqual(self.original_bytes(db), before, "拒绝前后库与 WAL 必须逐字节一致")

    def test_a_live_sqlite_writer_locking_the_shm_is_also_named_in_use(self):
        """真写事务锁的是 -shm 而不是 -wal（这一条就是量出来的，不是推测）。"""
        root = fresh("lock-shm")
        db = root / "hcis.db"
        make_database(db)
        abandon_a_wal(db)
        before = self.original_bytes(db)
        handle, marker = self.sqlite_writer_holder(db, "lock-shm")
        try:
            self.assertTrue(marker.is_file(), "SQLite 写事务没起来，这一腿什么都没量")
            self.assertIsNotNone(
                launcher._file_state(pathlib.Path(str(db) + "-wal"))["sha256"],
                "前提变了：写者现在也锁 -wal，那走的是上面那一条分支")
            self.assertIn("unreadable", launcher._file_state(pathlib.Path(str(db) + "-shm")))
            gate = launcher.wal_gate(db, root, root / "runtime", self.quiet_probes())
            self.assertEqual(gate["state"], launcher.WAL_IN_USE, gate)
            self.assertIn("shm", gate["evidence"]["locked"], gate["evidence"])
        finally:
            self.release(handle, marker)
        self.assertEqual(self.original_bytes(db), before, "拒绝前后库与 WAL 必须逐字节一致")

    def test_everything_unreadable_is_named_unsafe_rather_than_in_use(self):
        """连库都读不出（ACL 把整棵树挡住那种形状）不能谎称"有人在用"。
        这里替换叶子函数的**返回值形状**：真 ACL 由端到端 G 例量，真锁由上面三条量，
        这一条只负责那一个分派分支在单元层也能被走到、也能被证伪。"""
        root = fresh("lock-classify")
        db = root / "hcis.db"
        make_database(db)
        abandon_a_wal(db)
        original = launcher._file_state
        denied = {"present": True, "size": 20480, "sha256": None,
                  "unreadable": "PermissionError: [Errno 13] Permission denied",
                  "winerror": None, "lock_violation": False}
        launcher._file_state = lambda path: dict(denied, path=str(path))
        try:
            gate = launcher.wal_gate(db, root, root / "runtime", self.quiet_probes())
        finally:
            launcher._file_state = original
        self.assertEqual(gate["state"], launcher.WAL_RECOVERY_UNSAFE, gate)
        self.assertIn("SIDECAR_STATE_UNREADABLE", str(gate.get("reason")), gate)
        self.assertIs(gate["evidence"]["database_readable"], False, gate["evidence"])
        self.assertIs(launcher._file_state, original, "猴补丁必须收回，否则会污染后面的用例")

    def test_inspect_wal_reports_a_state_when_the_file_locks_between_reads(self):
        """两次读之间被别人锁住是可能发生的（TOCTOU），那一支也只能报状态、不能抛。"""
        root = fresh("lock-inspect")
        db = root / "hcis.db"
        make_database(db)
        abandon_a_wal(db)
        handle, marker = self.byte_lock_holder(pathlib.Path(str(db) + "-wal"), "lock-inspect")
        try:
            self.assertTrue(marker.is_file())
            result = launcher.inspect_wal(db)
        finally:
            self.release(handle, marker)
        self.assertIs(result["usable"], False, result)
        self.assertIn("WAL_UNREADABLE_DURING_INSPECTION", str(result.get("reason")), result)

    def test_the_lock_state_is_routed_to_its_own_window_code(self):
        """状态→码那张表必须认得 IN_USE：折成通用失败就等于把"有人在用"说成
        "恢复试过了没成"，而这两件事的用户处置完全不同。"""
        self.assertEqual(launcher.CODE_FOR_STATE[launcher.WAL_IN_USE],
                         "WORKSPACE_DATABASE_IN_USE")
        text = (DESKTOP / "hcis_desktop.py").read_text(encoding="utf-8")
        self.assertIn("CODE_FOR_STATE[WAL_IN_USE]", text, "并发拒绝不再由那张表派生码了")


if __name__ == "__main__":
    if WORK.exists():
        shutil.rmtree(WORK)
    unittest.main(verbosity=2)
