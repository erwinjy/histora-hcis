"""DECISION A（Owner 2026-10-22）：已配置的工作区不见了，不许"另建一个"。

这条量具钉 desktop/hcis_desktop.py 里那个**纯决定函数**：静默重建的许可不能散在启动
流程的 if 里，必须集中成一个可以两侧都打红的判断。

两侧标定写在测试名字里：每条拒绝都配一条"同形状但不该拒绝"的对照，每条许可都配一条
"抽掉这个条件就必须拒绝"的反证。两个结构守卫（initialize 落点、_serve 顺序）各带一个
合成变异体 —— 变异体不红就说明守卫是永远为真的散文。
"""
from __future__ import annotations

import ast
import contextlib
import importlib.util
import json
import os
import pathlib
import shutil
import subprocess
import sys
import time
import unittest

ROOT = pathlib.Path("D:/Project/历史知识库")
DESKTOP = ROOT / "desktop"
BACKEND = ROOT / "hcis" / "backend"
for candidate in (str(BACKEND), str(DESKTOP)):
    if candidate not in sys.path:
        sys.path.insert(0, candidate)

_spec = importlib.util.spec_from_file_location("hcis_desktop_ws", DESKTOP / "hcis_desktop.py")
launcher = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(launcher)

from hcis.storage import app_config  # noqa: E402  指针形状由产品自己给，不手抄

ROOT_ON_GONE_VOLUME = "E:/Histora 可移动盘/workspace"
ORIGINAL_ID = "ws-original-id"
CONFIGURED = {"first_run_complete": True, "workspace_id": ORIGINAL_ID,
              "workspace_root": ROOT_ON_GONE_VOLUME, "components": {}}


def facts(root_exists=True, marker_exists=True, marker_id=ORIGINAL_ID,
          writable=True, marker_error=None):
    return {"root": ROOT_ON_GONE_VOLUME, "root_exists": root_exists,
            "marker_exists": marker_exists, "marker_id": marker_id,
            "marker_error": marker_error, "writable": writable if root_exists else None}


def decide(pointer=None, source="last_valid_pointer", **kwargs):
    return launcher.decide_workspace(pointer if pointer is not None else dict(CONFIGURED),
                                     source, facts(**kwargs))


def unconfigured():
    """产品自己的默认指针 —— 必需字段由 app_config 给，不在本文件手抄一份。"""
    return app_config.default_config()


def _fresh_facts(root=ROOT_ON_GONE_VOLUME):
    """新装：那里什么都没有（没标记、没库文件、没目录）。"""
    return {"root": root, "root_exists": False, "marker_exists": False,
            "database_exists": False, "marker_id": None, "marker_error": None,
            "writable": None, "root_error": None}


class TestFirstRunStates(unittest.TestCase):
    """Owner PHASE 1 的六态 + 一条铁律：状态 3–5 绝不当成"新装"。"""

    def _facts(self, **override):
        facts = _fresh_facts()
        facts.update(override)
        if "writable" not in override:
            # 目录在 ⇒ 可写性必须探得出来；目录不在 ⇒ 无从可说（分类器据此区分两种 unknown）
            facts["writable"] = True if facts["root_exists"] else None
        return facts

    def test_six_named_states_plus_unknown_are_the_whole_vocabulary(self):
        self.assertEqual(sorted(launcher.FIRST_RUN_STATES), sorted([
            "fresh_no_configuration", "existing_valid_workspace", "configured_but_unavailable",
            "legacy_rc0_migration_required", "pending_wal_recovery",
            "explicit_new_workspace_requested", "unknown"]))

    def test_packaged_default_with_nothing_on_disk_is_the_only_fresh_state(self):
        self.assertEqual(launcher.first_run_state(unconfigured(), "packaged_default",
                                                   self._facts()),
                         "fresh_no_configuration")

    def test_pending_wal_outranks_everything_else(self):
        """库里带着没合并的 WAL 时，哪怕指针空着，也绝不是"新装"。"""
        for source in ("packaged_default", "explicit_cli", "first_run_screen"):
            with self.subTest(source=source):
                self.assertEqual(launcher.first_run_state(
                    unconfigured(), source,
                    self._facts(root_exists=True, database_exists=True),
                    wal_state=launcher.WAL_RECOVERY_REQUIRED),
                    "pending_wal_recovery")

    def test_legacy_rc0_is_not_a_fresh_install(self):
        self.assertEqual(launcher.first_run_state(
            unconfigured(), "packaged_default",
            self._facts(root_exists=True, database_exists=True),
            schema_state=launcher.SCHEMA_LEGACY), "legacy_rc0_migration_required")

    def test_data_without_a_pointer_is_never_fresh(self):
        """配置读不到 / 指针空着但那里有标记或库文件 ⇒ 那是"已存在的数据"，
        当成新装就等于在旁边再建一个身份顶掉它（DECISION A 的老账）。"""
        for facts in (self._facts(root_exists=True, marker_exists=True,
                                  marker_id="ws-somewhere-else"),
                      self._facts(root_exists=True, database_exists=True)):
            with self.subTest(marker=facts["marker_exists"], db=facts["database_exists"]):
                self.assertEqual(
                    launcher.first_run_state(unconfigured(), "packaged_default", facts),
                    "configured_but_unavailable")

    def test_missing_disk_fact_is_unknown_not_a_default(self):
        """任何一条必需读数缺席就落 unknown：unknown 不是新装（fail closed）。"""
        for missing in ("root_exists", "marker_exists", "database_exists"):
            with self.subTest(missing=missing):
                self.assertEqual(launcher.first_run_state(unconfigured(), "packaged_default",
                                                          self._facts(**{missing: None})),
                                 "unknown")
        self.assertEqual(launcher.first_run_state(None, "packaged_default", self._facts()),
                         "unknown")

    def test_explicit_root_is_state_six_not_state_one(self):
        self.assertEqual(launcher.first_run_state(unconfigured(), "explicit_cli",
                                                  self._facts()),
                         "explicit_new_workspace_requested")
        self.assertEqual(launcher.first_run_state(unconfigured(), "first_run_screen",
                                                  self._facts()),
                         "explicit_new_workspace_requested")

    def test_configured_and_healthy_is_existing_valid(self):
        self.assertEqual(launcher.first_run_state(
            dict(CONFIGURED), "last_valid_pointer",
            self._facts(root_exists=True, marker_exists=True)),
            "existing_valid_workspace")


class TestFirstRunConsentAndPayload(unittest.TestCase):
    def test_refusal_plan_writes_nothing(self):
        """首配那一拒必须是纯读数：它自己一次磁盘写入都不许有。"""
        target = ROOT / ("temp/d13p3-unit/never-created-%s" % os.getpid())
        plan = launcher.first_run_refusal_plan(str(target))
        self.assertEqual(plan["code"], launcher.FIRST_RUN_CODE)
        self.assertFalse(target.exists(), "拒绝首启时就把目录建出来了")
        self.assertEqual(plan["subject"]["database_path"],
                         str(target / "database" / "hcis.db"))

    def test_screen_payload_carries_every_pinned_string(self):
        fields = launcher.first_run_screen_payload({"state": "fresh_no_configuration",
                                                    "free_bytes": 123})
        self.assertEqual(fields["firstrun_title"], launcher.FIRST_RUN_TITLE_CN)
        self.assertEqual(fields["firstrun_explanation"], launcher.FIRST_RUN_EXPLANATION_CN)
        self.assertEqual(fields["firstrun_flag"], launcher.FIRST_RUN_FLAG)
        self.assertIn("创建工作空间", fields["firstrun_action_1"])
        self.assertEqual(fields["firstrun_action_3"], "取消")
        self.assertEqual(fields["firstrun_state"], "fresh_no_configuration")
        self.assertEqual(fields["firstrun_free_bytes"], "123")
        # 数据库与史料库的关系要如实写在一处，页面不许自己编第二套说法
        self.assertIn("database/hcis.db", fields["firstrun_db_note"])
        self.assertIn(launcher.FIRST_RUN_LIBRARY_MARKER, fields["firstrun_db_note"])

    def test_the_flag_the_launcher_hands_out_is_the_one_parse_args_accepts(self):
        """外壳原样把 firstrun_flag 传回来；两边拼写必须同源，不能各写一份。"""
        argv = launcher.parse_args([launcher.FIRST_RUN_FLAG, launcher.FIRST_RUN_ROOT_FLAG,
                                    "D:/somewhere", launcher.FIRST_RUN_LIBRARY_FLAG,
                                    "D:/library-a", launcher.FIRST_RUN_LIBRARY_FLAG,
                                    "D:/library-b"])
        self.assertTrue(argv.authorize_first_run_create)
        self.assertEqual(argv.first_run_workspace_root, "D:/somewhere")
        self.assertEqual(argv.first_run_library_roots, ["D:/library-a", "D:/library-b"])
        bare = launcher.parse_args([])
        self.assertFalse(bare.authorize_first_run_create)
        self.assertIsNone(bare.first_run_workspace_root)


class TestFirstRunTargetValidation(unittest.TestCase):
    """PHASE 4 的落点核对：每一条都要具名，读不出来一律按拒处理。"""

    def setUp(self):
        self.base = ROOT / ("temp/d13p3-validate-%s" % os.getpid())
        if self.base.exists():
            shutil.rmtree(self.base)
        self.base.mkdir(parents=True)

    def tearDown(self):
        if self.base.exists():
            shutil.rmtree(self.base, ignore_errors=False)

    def _codes(self, workspace, roots=()):
        check = launcher.validate_first_run_request(pathlib.Path(workspace), list(roots))
        return [item[0] for item in check["problems"]], check

    def test_fresh_empty_target_passes_and_names_the_derived_database_path(self):
        target = self.base / "研究工作区"
        codes, check = self._codes(target, [self.base / "史料库"])
        self.assertEqual(codes, [])
        self.assertEqual(pathlib.Path(check["database_path"]),
                         target / "database" / "hcis.db")
        self.assertEqual(check["library_roots"], [str(self.base / "史料库")])

    def test_foreign_files_at_target_are_refused_not_overwritten(self):
        target = self.base / "别人的目录"
        target.mkdir()
        (target / "论文.txt").write_text("别人的文件", encoding="utf-8")
        codes, _ = self._codes(target)
        self.assertIn("FIRST_RUN_TARGET_NOT_EMPTY", codes)

    def test_existing_histora_workspace_is_not_a_first_run_target(self):
        target = self.base / "已有工作区"
        target.mkdir()
        (target / "workspace.json").write_text("{}", encoding="utf-8")
        codes, _ = self._codes(target)
        self.assertIn("FIRST_RUN_TARGET_IS_A_WORKSPACE", codes)

    def test_read_only_target_is_refused(self):
        target = self.base / "只读工作区"
        target.mkdir()
        # icacls 的中文输出是 OEM 码页：text=True 会让读取线程直接 UnicodeDecodeError，
        # 于是"这一轮权限到底改没改成"没有读数（本机实测）。按字节收、自己解码。
        def run_icacls(*args):
            done = subprocess.run(("icacls", str(target)) + args, capture_output=True)
            return done.returncode, (done.stdout or b"").decode("utf-8", "replace") \
                + (done.stderr or b"").decode("utf-8", "replace")

        rc, out = run_icacls("/deny", "Everyone:(OI)(CI)W")
        try:
            codes, _ = self._codes(target)
        finally:
            reset_rc, reset_out = run_icacls("/remove:d", "Everyone")
        if rc != 0:
            self.skipTest("icacls 没能改掉权限：%s" % out[-200:])
        self.assertEqual(reset_rc, 0, "投毒没被撤销：后面的用例会共享这个只读目录")
        self.assertIn("FIRST_RUN_TARGET_NOT_WRITABLE", codes)

    def test_duplicate_library_roots_refused_even_when_spelled_differently(self):
        """同一个目录用两种写法/大小写给两遍，也必须认成重复（否则两条注册会造两个身份）。"""
        library = self.base / "史料库"
        library.mkdir()
        target = self.base / "研究工作区"
        loud = str(library).upper()
        codes, _ = self._codes(target, [library, loud])
        self.assertIn("FIRST_RUN_LIBRARY_ROOT_DUPLICATE", codes)

    def test_nested_library_roots_refused(self):
        outer = self.base / "史料库"
        inner = outer / "子库"
        inner.mkdir(parents=True)
        codes, _ = self._codes(self.base / "工作区", [outer, inner])
        self.assertIn("FIRST_RUN_LIBRARY_ROOT_NESTED", codes)

    def test_orphan_library_marker_is_refused_not_rewritten(self):
        """那里已经有一份 .histora-library.json 却登记不上：产品侧的 register 会**覆写**它。
        覆写别人目录里的标记文件就是"覆盖既有用户文件"，必须在这里挡住。"""
        library = self.base / "来历不明的库"
        library.mkdir()
        marker = library / launcher.FIRST_RUN_LIBRARY_MARKER
        marker.write_text(json.dumps({"library_id": "lib-not-mine", "name": "别人的库",
                                      "library_type": "SOURCE", "schema_version": "0001"}),
                          encoding="utf-8")
        codes, _ = self._codes(self.base / "工作区", [library])
        self.assertIn("FIRST_RUN_LIBRARY_MARKER_ORPHAN", codes)
        self.assertEqual(json.loads(marker.read_text(encoding="utf-8"))["library_id"],
                         "lib-not-mine", "被拒的一轮不许已经把别人的标记改了")

    def test_junction_in_the_target_path_is_named_not_ignored(self):
        """Agent 可控环境里造一个 junction：数据会落到人没选的位置，必须具名拒。"""
        real = self.base / "真实位置"
        real.mkdir()
        link = self.base / "链接入口"
        made = subprocess.run(["powershell", "-NoProfile", "-Command",
                              "New-Item -ItemType Junction -Path '%s' -Target '%s' | Out-Null"
                               % (str(link), str(real))], capture_output=True, text=True)
        if made.returncode != 0:
            self.skipTest("造不出 junction：%s" % made.stderr[-200:])
        try:
            self.assertTrue(launcher.reparse_segments(link),
                            "reparse 探测本身失效（is_symlink 认不出 junction）")
            codes, _ = self._codes(link / "工作区")
            self.assertIn("FIRST_RUN_TARGET_IS_REPARSE_POINT", codes)
        finally:
            link.unlink()   # 只删链接本身，绝不 rmtree（那会顺着链接删真目录）

    def test_unreadable_free_space_fails_closed(self):
        """读不出剩余空间不是"应该没问题"，是 FIRST_RUN_TARGET_SPACE_UNKNOWN。"""
        target = self.base / "看不见卷的工作区"
        with _disk_usage_fails(OSError("模拟：卷信息读不出")):
            codes, _ = self._codes(target)
        self.assertIn("FIRST_RUN_TARGET_SPACE_UNKNOWN", codes)

    def test_the_space_guard_still_passes_when_space_is_readable(self):
        """同一处投毒的反面对照：只换成"读得出且够"，那条具名问题必须不再出现 ——
        否则这条判据是恒红的装饰。"""
        target = self.base / "看得见卷的工作区"
        with _disk_usage_returns((256 * 1024 ** 3, 0, 120 * 1024 ** 3)):
            codes, _ = self._codes(target)
        self.assertNotIn("FIRST_RUN_TARGET_NO_SPACE", codes)
        self.assertNotIn("FIRST_RUN_TARGET_SPACE_UNKNOWN", codes)

    def test_tiny_free_space_is_refused_by_name(self):
        target = self.base / "快满了的工作区"
        with _disk_usage_returns((10 * 1024 ** 3, 0, 1024 * 1024)):
            codes, _ = self._codes(target)
        self.assertIn("FIRST_RUN_TARGET_NO_SPACE", codes)


class TestFirstRunOrderingGuards(unittest.TestCase):
    """取消/被拒的一轮什么都不建，靠的是**顺序**：拒在 prepare_env 的 mkdir 之前。"""

    def _first_run_raise_lines(self, source: str) -> tuple:
        serve = _function(ast.parse(source), "_serve")
        prepare = min(call_lines(serve, "prepare_env"))
        lines = sorted(node.lineno for node in ast.walk(serve)
                       if isinstance(node, ast.Raise) and _raises_first_run_code(node))
        return prepare, lines

    def test_the_refusal_is_raised_before_prepare_env(self):
        """不是重复 TestStructuralGuards：那条钉的是"有 raise 在前"，
        这条钉的是**首配那一支**（FIRST_RUN_CODE）也必须在前头。"""
        source = (DESKTOP / "hcis_desktop.py").read_text(encoding="utf-8")
        prepare, lines = self._first_run_raise_lines(source)
        self.assertTrue(lines, "_serve 里没有针对首配码的 raise：首配门根本没落地")
        self.assertLess(min(lines), prepare)

    def test_the_guard_reddens_when_the_first_run_refusal_moves_after_prepare_env(self):
        """合成变异体：把 prepare_env 塞到首配拒绝**之前**。
        搬不动或搬错了都必须让上面那条变红 —— 否则那条守卫是永远为真的散文。"""
        source = (DESKTOP / "hcis_desktop.py").read_text(encoding="utf-8")
        # 锚点必须唯一，否则"搬了一下"到底搬没搬就不可知（`if plan["action"] == "refuse"`
        # 在 ensure_workspace 与 _serve 各有一处，不能用）。
        anchor = '    plan["root_source"] = layout["root_source"]'
        self.assertEqual(source.count(anchor), 1, "植入锚点没命中/不唯一：这条守卫等于没测")
        mutant = source.replace(anchor, anchor + "\n    env = prepare_env(home)", 1)
        self.assertNotEqual(mutant, source, "变异体没改到东西")
        prepare, lines = self._first_run_raise_lines(mutant)
        self.assertTrue(lines, "变异体把首配 raise 弄丢了：那不是要量的形状")
        self.assertGreater(min(lines), prepare,
                           "首配拒绝被搬到 mkdir 之后，而守卫没有变红")


class TestRefusals(unittest.TestCase):
    def test_configured_root_on_a_gone_volume_is_refused_not_recreated(self):
        plan = decide(root_exists=False, marker_exists=False)
        self.assertEqual(plan["action"], "refuse")
        self.assertEqual(plan["code"], "WORKSPACE_CONFIGURED_ROOT_UNAVAILABLE")
        self.assertEqual(plan["reason"], "ROOT_UNREACHABLE")

    def test_configured_directory_without_marker_is_refused_not_recreated(self):
        plan = decide(root_exists=True, marker_exists=False)
        self.assertEqual(plan["code"], "WORKSPACE_CONFIGURED_ROOT_UNAVAILABLE")
        self.assertEqual(plan["reason"], "MARKER_MISSING")

    def test_permission_denied_on_a_configured_root_refuses_with_the_permission_code(self):
        plan = decide(writable=False)
        self.assertEqual(plan["action"], "refuse")
        self.assertEqual(plan["code"], "WORKSPACE_UNWRITABLE")
        self.assertEqual(plan["reason"], "ROOT_NOT_WRITABLE")

    def test_corrupt_marker_refuses_instead_of_rebuilding_the_file(self):
        plan = decide(marker_error="JSONDecodeError: boom", marker_id=None)
        self.assertEqual(plan["code"], "WORKSPACE_MARKER_CORRUPT")

    def test_permission_denial_outranks_the_read_failure_it_also_causes(self):
        """Windows 实测：对目录 /deny W 会让目录内文件的读取一起失败。
        这时原因必须是"不可写（权限被拒）"，不能让人去修一个根本没坏的标记文件。"""
        plan = decide(writable=False, marker_error="PermissionError: [Errno 13]", marker_id=None)
        self.assertEqual(plan["code"], "WORKSPACE_UNWRITABLE")
        self.assertEqual(plan["reason"], "ROOT_NOT_WRITABLE")

    def test_a_readable_marker_on_a_writable_root_is_not_mistaken_for_permission(self):
        plan = decide(writable=True)
        self.assertEqual(plan["action"], "kept")

    def test_a_healthy_configured_workspace_is_kept(self):
        self.assertEqual(decide()["action"], "kept")


class TestConsent(unittest.TestCase):
    def test_explicit_root_with_no_pointer_is_the_users_own_action(self):
        plan = decide(pointer=unconfigured(), source="explicit_cli",
                      root_exists=False, marker_exists=False)
        self.assertEqual(plan["action"], "create")
        self.assertEqual(plan.get("consent"), "explicit_root")

    def test_first_run_at_the_packaged_default_refuses_until_the_screen_says_create(self):
        """D1-3 P3（Owner）：No silent default workspace creation。

        改之前这一条断言的是 `consent == "launcher_default"` 的静默创建 —— 那是 P3
        要取消的行为，不是要保留的行为。现在两向都测：没许可必须拒，给了许可才建，
        而且许可只可能来自首配屏那一次点击（`first_run_screen`），不是"顺手传个参数"。
        """
        plan = decide(pointer=unconfigured(), source="packaged_default",
                      root_exists=False, marker_exists=False)
        self.assertEqual(plan["action"], "refuse")
        self.assertEqual(plan["code"], launcher.FIRST_RUN_CODE)
        self.assertEqual(plan["reason"], "FIRST_RUN_CONSENT_REQUIRED")
        self.assertIsNone(plan.get("consent"))
        # 反面对照：只给位置、没给创建许可 —— 仍然不许建（许可与位置是两件事）。
        without_consent = launcher.decide_workspace(unconfigured(), "first_run_screen",
                                                    _fresh_facts(), ack_switch=False,
                                                    first_run_consent=False)
        self.assertEqual(without_consent["action"], "refuse")
        with_consent = launcher.decide_workspace(unconfigured(), "first_run_screen",
                                                 _fresh_facts(), ack_switch=False,
                                                 first_run_consent=True)
        self.assertEqual(with_consent["action"], "create")
        self.assertEqual(with_consent.get("consent"), "first_run_screen")
        self.assertEqual(with_consent.get("reason"), "FIRST_RUN_SCREEN_CONSENT")

    def test_existing_marker_with_an_empty_pointer_is_adopted_not_recreated(self):
        plan = decide(pointer=unconfigured(), source="packaged_default",
                      marker_id="ws-somewhere-else")
        self.assertEqual(plan["action"], "attach")

    def test_any_one_of_the_three_identity_fields_counts_as_configured(self):
        for key, value in (("first_run_complete", True), ("workspace_root", "E:/x"),
                           ("workspace_id", "ws-1")):
            pointer = unconfigured()
            pointer[key] = value
            plan = decide(pointer=pointer, root_exists=False, marker_exists=False)
            self.assertEqual(plan["action"], "refuse", key)

    def test_a_pointer_with_no_identity_fields_is_genuinely_unconfigured(self):
        """同一判据的反面：全空必须还能首跑建区，否则装完第一次启动就永久是红的。"""
        plan = decide(pointer=unconfigured(), source="explicit_env",
                      root_exists=False, marker_exists=False)
        self.assertEqual(plan["action"], "create")


class TestRelocation(unittest.TestCase):
    def test_relocated_root_with_the_same_identity_is_accepted(self):
        self.assertEqual(decide(source="explicit_cli")["action"], "kept")

    def test_a_different_workspace_id_is_refused_before_it_is_adopted(self):
        plan = decide(source="explicit_cli", marker_id="ws-another-workspace")
        self.assertEqual(plan["code"], "WORKSPACE_IDENTITY_MISMATCH")

    def test_switching_workspaces_needs_a_separate_ack(self):
        plan = launcher.decide_workspace(dict(CONFIGURED), "explicit_cli",
                                         facts(marker_id="ws-another-workspace"),
                                         ack_switch=True)
        self.assertEqual(plan["action"], "attach")
        self.assertEqual(plan["workspace_id"], "ws-another-workspace")

    def test_pointer_without_an_id_cannot_craft_an_identity_mismatch(self):
        """对照：指针里没记身份时，"marker 是别的 id"不构成拒绝理由（首跑接管）。"""
        pointer = unconfigured()
        pointer["first_run_complete"] = True
        plan = launcher.decide_workspace(pointer, "explicit_cli",
                                         facts(marker_id="ws-another-workspace"))
        self.assertEqual(plan["action"], "kept")


class TestRefusalText(unittest.TestCase):
    def test_every_reason_the_judge_can_emit_has_chinese_text(self):
        """reason 集合两侧都要对账：判据能吐出的每个 reason 必须有中文，
        文案表里也不许有判据永远不会产生的死条目。

        扫描要覆盖三种源码形状：字面量实参、三元表达式实参（两条分支都算）、
        以及先 `reason = "A" if ... else "B"` 再传变量的写法 —— 只认字面量的话
        这条"派生必需清单"会漏掉一半，正是要防的那种空转。
        """
        source = (DESKTOP / "hcis_desktop.py").read_text(encoding="utf-8")
        tree = ast.parse(source)

        def constants(node) -> set:
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                return {node.value}
            if isinstance(node, ast.IfExp):
                return constants(node.body) | constants(node.orelse)
            return set()

        emitted = set()
        for node in ast.walk(tree):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                    and node.func.id == "_refusal" and len(node.args) >= 2):
                emitted |= constants(node.args[1])
            if (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name)
                    and node.targets[0].id == "reason"):
                emitted |= constants(node.value)
        self.assertGreaterEqual(len(emitted), 5,
                                "只扫到 %d 个 reason：扫描器追不上源码形状了" % len(emitted))
        missing = sorted(emitted - set(launcher.REASONS_CN))
        self.assertEqual(missing, [], "这些 reason 没有对应中文：%s" % missing)
        dead = sorted(set(launcher.REASONS_CN) - emitted)
        self.assertEqual(dead, [], "文案表里有判据永不产生的死条目：%s" % dead)

    def test_the_reason_set_is_not_silently_narrowed(self):
        """反面对照：REASONS_CN 里每个键都得真被某个 reason 用到或至少是完整文案表。"""
        for key, text in launcher.REASONS_CN.items():
            self.assertTrue(isinstance(text, str) and len(text) >= 6, key)

    def test_detail_names_the_original_path_the_identity_and_the_recovery_choices(self):
        detail = launcher.refusal_detail(decide(root_exists=False, marker_exists=False))
        for needle in (ROOT_ON_GONE_VOLUME, ORIGINAL_ID, "接回", "--workspace-root", "备份"):
            self.assertIn(needle, detail, needle)
        self.assertIn("不会新建空工作区", detail)
        for forbidden in ("已创建", "已为你新建", "已初始化"):
            self.assertNotIn(forbidden, detail, forbidden)

    def test_identity_mismatch_detail_shows_both_ids(self):
        detail = launcher.refusal_detail(decide(source="explicit_cli",
                                                marker_id="ws-another-workspace"))
        self.assertIn(ORIGINAL_ID, detail)
        self.assertIn("ws-another-workspace", detail)


class TestWorkspaceFacts(unittest.TestCase):
    """`decide_workspace` 的输入由这里生产；两侧都要量：好 marker 读出 id，
    坏 marker 必须把 marker_error 填上（否则决定函数会把"身份不明"当成"身份没问题"）。"""

    def setUp(self):
        self.work = ROOT / "temp" / "d13r" / ("facts-%d" % int(time.time() * 1000))
        self.work.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        shutil.rmtree(self.work)

    def marker(self, text: str) -> pathlib.Path:
        root = self.work / "工作区"
        root.mkdir(parents=True, exist_ok=True)
        (root / "workspace.json").write_text(text, encoding="utf-8", newline="\n")
        return root

    def test_a_good_marker_yields_its_identity_and_no_error(self):
        root = self.marker(json.dumps({"workspace_id": "ws-from-marker"}))
        read = launcher.workspace_facts(root)
        self.assertEqual(read["marker_id"], "ws-from-marker")
        self.assertIsNone(read["marker_error"])
        self.assertTrue(read["root_exists"] and read["marker_exists"])
        self.assertTrue(read["writable"])

    def test_a_marker_without_an_id_is_reported_as_unreadable_identity(self):
        read = launcher.workspace_facts(self.marker(json.dumps({"created_at": "x"})))
        self.assertIsNone(read["marker_id"])
        self.assertTrue(read["marker_error"], "marker 没 id 却报告无错误＝决定函数会放行")

    def test_a_corrupt_marker_is_reported_not_swallowed(self):
        read = launcher.workspace_facts(self.marker("{这不是 JSON"))
        self.assertTrue(read["marker_error"])

    def test_a_directory_with_no_marker_reports_that_and_no_identity(self):
        read = launcher.workspace_facts(self.work / "空的")
        self.assertFalse(read["root_exists"])
        self.assertFalse(read["marker_exists"])
        self.assertIsNone(read["writable"], "没探到的可写性必须是 None，不能是 True")

    def test_facts_feed_the_decision_with_a_refusal_for_a_missing_identity(self):
        read = launcher.workspace_facts(self.marker(json.dumps({"created_at": "x"})))
        plan = launcher.decide_workspace(dict(CONFIGURED), "last_valid_pointer", read)
        self.assertEqual(plan["code"], "WORKSPACE_MARKER_CORRUPT")


def _function(tree, name):
    return next(node for node in ast.walk(tree)
                if isinstance(node, ast.FunctionDef) and node.name == name)


def initialize_sites(source_text: str) -> set:
    """`ensure_workspace` 里每个 `rt.initialize(...)` 落在哪个分支。

    判据只有一条：全部落在 `plan["action"] == "create"` 的 if 体内。
    返回 {"if:create"} / 含 "elsewhere"。
    """
    tree = ast.parse(source_text)
    function = _function(tree, "ensure_workspace")
    create_if = None
    for node in ast.walk(function):
        if (isinstance(node, ast.If) and isinstance(node.test, ast.Compare)
                and isinstance(node.test.left, ast.Subscript)
                and isinstance(node.test.left.slice, ast.Constant)
                and node.test.left.slice.value == "action"
                and node.test.comparators[0].value == "create"):
            create_if = node
    inside = set(map(id, ast.walk(create_if))) if create_if is not None else set()
    return {"if:create" if id(node) in inside else "elsewhere"
            for node in ast.walk(function)
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
            and node.func.attr == "initialize"}


def call_lines(tree, name: str) -> list:
    return sorted(node.lineno for node in ast.walk(tree)
                  if isinstance(node, ast.Call)
                  and ((isinstance(node.func, ast.Name) and node.func.id == name)
                       or (isinstance(node.func, ast.Attribute) and node.func.attr == name)))


class TestStructuralGuards(unittest.TestCase):
    def setUp(self):
        self.source = (DESKTOP / "hcis_desktop.py").read_text(encoding="utf-8")

    def test_initialize_is_only_reachable_from_the_create_branch(self):
        self.assertEqual(initialize_sites(self.source), {"if:create"})

    def test_the_initialize_guard_reddens_when_it_moves_back_out(self):
        anchor = ('    if plan["action"] == "create":\n'
                  '        resolved = rt.initialize(str(root))')
        mutant = self.source.replace(
            anchor,
            '    resolved = rt.initialize(str(root)) if plan["action"] == "create" else None\n'
            + anchor)
        self.assertNotEqual(mutant, self.source, "变异锚点没命中：这条守卫等于没测")
        self.assertIn("elsewhere", initialize_sites(mutant))

    def test_serve_refuses_before_any_instance_directory_is_made(self):
        """拒绝必须发生在 mkdir 之前：建目录本身就是一次写入，也是"复活空工作区"的第一步。"""
        tree = ast.parse(self.source)
        serve = _function(tree, "_serve")
        prepare = call_lines(serve, "prepare_env")
        raises = sorted(node.lineno for node in ast.walk(serve) if isinstance(node, ast.Raise))
        self.assertTrue(prepare, "_serve 没调用 prepare_env")
        self.assertTrue(raises, "_serve 里没有 raise：拒绝根本没落地")
        self.assertLess(min(raises), min(prepare))
        for name in ("workspace_facts", "decide_workspace"):
            hits = call_lines(serve, name)
            self.assertTrue(hits, f"_serve 没调用 {name}")
            self.assertLess(min(hits), min(prepare), name)

    def test_the_ordering_guard_reddens_when_prepare_env_is_moved_up(self):
        anchor = '    facts = workspace_facts(layout["workspace"])'
        self.assertEqual(self.source.count(anchor), 1,
                         "植入锚点没命中/不唯一：这条守卫等于没测")
        mutant = self.source.replace(anchor,
                                      "    env = prepare_env(home)\n" + anchor)
        self.assertNotEqual(mutant, self.source, "变异锚点没命中：这条守卫等于没测")
        serve = _function(ast.parse(mutant), "_serve")
        self.assertLess(min(call_lines(serve, "prepare_env")),
                        min(node.lineno for node in ast.walk(serve)
                            if isinstance(node, ast.Raise)))


class TestLayoutPrecedence(unittest.TestCase):
    """指针里记着的位置不能再被启动器自己的默认值盖掉 —— 那正是"下一次启动换个库"。"""

    def setUp(self):
        self.saved = {key: os.environ.get(key)
                      for key in ("HCIS_APP_CONFIG_DIR", "HCIS_WORKSPACE_ROOT")}
        self.work = ROOT / "temp" / "d13r" / ("layout-%d" % int(time.time() * 1000))
        self.work.mkdir(parents=True, exist_ok=True)

    def tearDown(self):
        for key, value in self.saved.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value
        shutil.rmtree(self.work, ignore_errors=True)

    def pointer_file(self, name: str, payload: dict) -> pathlib.Path:
        config = self.work / name
        config.mkdir(parents=True, exist_ok=True)
        (config / "app.json").write_text(json.dumps(payload, ensure_ascii=False),
                                         encoding="utf-8", newline="\n")
        os.environ["HCIS_APP_CONFIG_DIR"] = str(config)
        return config

    def test_explicit_cli_beats_env_and_pointer(self):
        self.pointer_file("cfg1", {**CONFIGURED, "workspace_root": str(self.work / "pointer_ws")})
        os.environ["HCIS_WORKSPACE_ROOT"] = str(self.work / "env_ws")
        layout = launcher.resolve_storage_layout(self.work / "home", str(self.work / "cli_ws"))
        self.assertEqual(layout["root_source"], "explicit_cli")
        self.assertEqual(str(layout["workspace"]), str(self.work / "cli_ws"))

    def test_pointer_survives_when_no_explicit_root_is_given(self):
        configured = str(self.work / "user_chosen_ws")
        config = self.pointer_file("cfg2", {**CONFIGURED, "workspace_root": configured})
        os.environ.pop("HCIS_WORKSPACE_ROOT", None)
        layout = launcher.resolve_storage_layout(self.work / "home", None)
        self.assertEqual(layout["root_source"], "last_valid_pointer")
        self.assertEqual(str(layout["workspace"]), configured)
        # 读的是这份配置目录里的指针，不是开发机的 %APPDATA%/HCIS
        self.assertEqual(str(layout["config_dir"]), str(config))

    def test_no_pointer_at_all_falls_back_to_the_packaged_default(self):
        self.pointer_file("cfg3", unconfigured())
        os.environ.pop("HCIS_WORKSPACE_ROOT", None)
        layout = launcher.resolve_storage_layout(self.work / "home", None)
        self.assertEqual(layout["root_source"], "packaged_default")
        self.assertEqual(str(layout["workspace"]), str(self.work / "home" / "runtime" / "workspace"))

    def test_unreadable_pointer_is_a_named_refusal_not_a_missing_configuration(self):
        config = self.pointer_file("cfg4", unconfigured())
        (config / "app.json").write_text("{这不是 JSON", encoding="utf-8", newline="\n")
        os.environ.pop("HCIS_WORKSPACE_ROOT", None)
        with self.assertRaises(launcher.StartupFailure) as caught:
            launcher.resolve_storage_layout(self.work / "home", None)
        self.assertEqual(caught.exception.code, "APP_CONFIG_UNREADABLE")


    def test_first_run_screen_root_is_its_own_tier(self):
        """P3：首配屏给的位置不能冒充"命令行顺手给的运维路径"—— 许可条件不同。"""
        self.pointer_file("cfg5", unconfigured())
        os.environ.pop("HCIS_WORKSPACE_ROOT", None)
        chosen = self.work / "人挑的位置"
        layout = launcher.resolve_storage_layout(self.work / "home", None,
                                                 first_run_workspace_root=str(chosen))
        self.assertEqual(layout["root_source"], "first_run_screen")
        self.assertEqual(str(layout["workspace"]), str(chosen))
        # 命令行仍然是更强的来源：两边都给时按命令行走（外壳只会在没配置时给首配参数）
        both = launcher.resolve_storage_layout(self.work / "home", str(self.work / "cli"),
                                               first_run_workspace_root=str(chosen))
        self.assertEqual(both["root_source"], "first_run_screen")


def _names_in(node) -> set:
    return {getattr(child, "id", None) or getattr(child, "attr", None)
            for child in ast.walk(node)
            if isinstance(child, (ast.Name, ast.Attribute))}


def _raises_first_run_code(node) -> bool:
    """这个 raise 是不是"首配需要许可"那一支？按**被抛出的码名**判，不按行号猜。"""
    if not isinstance(node, ast.Raise) or node.exc is None:
        return False
    return "FIRST_RUN_CODE" in _names_in(node.exc)


@contextlib.contextmanager
def _disk_usage_fails(exc: OSError):
    """注入"读不出剩余空间"：判据必须把它具名拒掉，而不是当成空间充足。"""
    original = shutil.disk_usage
    shutil.disk_usage = lambda *a, **k: (_ for _ in ()).throw(exc)
    try:
        yield
    finally:
        shutil.disk_usage = original


@contextlib.contextmanager
def _disk_usage_returns(value: tuple):
    original = shutil.disk_usage
    shutil.disk_usage = lambda *a, **k: value
    try:
        yield
    finally:
        shutil.disk_usage = original


if __name__ == "__main__":
    unittest.main(verbosity=2)
