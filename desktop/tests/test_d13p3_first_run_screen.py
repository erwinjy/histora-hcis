"""D1-3 P3 首配屏的屏面契约（Owner 2026-10-24 PHASE 2）。

这一份只管"启动器交给外壳的那张表"本身：
  * 屏面契约的键集合（外壳逐条要求在场合非空）；
  * 库落点在全仓只有一句拼写（别的写法一律算第二份拼写，结构守卫按 AST 抓）；
  * 外壳读的夹具必须由当前生产者原样生成（过期即红）——否则单元是在对着旧合同绿；
  * 磁盘事实的"据以行动/只给人看"分界与外壳那张子集一致。

判据两侧都打红：改一条文案 → 键集合与夹具都红；加一处新的库路径拼写 → 结构守卫红；
生产者变了而没重生成夹具 → 新鲜度那条红（`--check` 的同一条比法）。
"""
from __future__ import annotations

import ast
import importlib.util
import json
import pathlib
import sys
import unittest

ROOT = pathlib.Path("D:/Project/历史知识库")
DESKTOP = ROOT / "desktop"
for candidate in (str(ROOT / "hcis" / "backend"), str(DESKTOP)):
    if candidate not in sys.path:
        sys.path.insert(0, candidate)

_spec = importlib.util.spec_from_file_location("hcis_desktop_p3", DESKTOP / "hcis_desktop.py")
launcher = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(launcher)

FIXTURE_DIR = DESKTOP / "d1" / "evidence"
PRETTY = FIXTURE_DIR / "D1_3P3_first_run_offer_pretty.json"
PRODUCED = FIXTURE_DIR / "D1_3P3_first_run_offer_produced.json"
GENERATOR = DESKTOP / "d1" / "d13p3_offer_fixture.py"
SHELL = ROOT / "hcis" / "frontend" / "src-tauri" / "src" / "main.rs"

# 外壳把这三条磁盘事实用来**判这一屏该不该摆**（状态 → 允许清单；位置与库路径 → 对账）。
# 这份清单与 `main.rs::FIRST_RUN_JUDGED_FACT_KEYS` 逐条对齐；两边不一致时，
# `test_the_shells_judged_subset_matches_ours` 会红（它读外壳的源码，不读这里的抄件）。
JUDGED_FACT_KEYS = ("firstrun_state", "firstrun_default_root", "firstrun_database_path")


def _generator():
    spec = importlib.util.spec_from_file_location("d13p3_fixture", GENERATOR)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestScreenContract(unittest.TestCase):
    """屏面契约 = 外壳要求"在场且非空"的那一半。清单只有一份（启动器）。"""

    def test_contract_is_the_single_source_of_the_required_keys(self):
        contract = launcher.first_run_screen_contract()
        # 8 条据以行动 + 17 条只给人看 + 3 个动作 = 28。这个数在外壳那三张数组上各钉一次，
        # 两边不一致时 `test_the_shells_required_lists_cover_exactly_our_keys` 会红。
        self.assertEqual(len(contract), 28, sorted(contract))
        # 三条"要传的开关"的拼写只在启动器有一份；外壳拿的是这里交出去的值。
        self.assertEqual(contract["firstrun_flag"], launcher.FIRST_RUN_FLAG)
        self.assertEqual(contract["firstrun_root_flag"], launcher.FIRST_RUN_ROOT_FLAG)
        self.assertEqual(contract["firstrun_library_flag"], launcher.FIRST_RUN_LIBRARY_FLAG)
        self.assertEqual(contract["firstrun_report_flag"], launcher.FIRST_RUN_REPORT_FLAG)
        # 四个开关的拼写必须与 `parse_args` 真登记的完全一致（两处各写一遍迟早会拼歪）。
        declared = _declared_flags()
        for key in ("firstrun_flag", "firstrun_root_flag", "firstrun_library_flag",
                    "firstrun_report_flag"):
            self.assertIn(contract[key], declared,
                          f"{key} 交出的开关 {contract[key]} 不在启动器登记的命令行参数里")

    def test_every_contract_value_is_non_empty_and_utf8(self):
        for key, value in launcher.first_run_screen_contract().items():
            self.assertIsInstance(value, str, key)
            self.assertTrue(value.strip(), f"{key} 是空串：外壳会整屏不渲染")
            self.assertNotIn("\n", value, f"{key} 带换行：会毁掉外壳那套逐行夹具的注入")

    def test_the_three_action_labels_are_pinned_by_owner_words(self):
        self.assertEqual([launcher.first_run_screen_contract()["firstrun_action_%d" % i]
                          for i in (1, 2, 3)],
                         ["创建工作空间", "查看详情", "取消"])

    def test_labels_and_pickers_appear_in_the_contract(self):
        contract = launcher.first_run_screen_contract()
        for kind in launcher.FIRST_RUN_PICKERS_CN:
            self.assertIn("firstrun_pick_" + kind, contract)
        for key in launcher.FIRST_RUN_LABELS_CN:
            self.assertIn("firstrun_" + key, contract)
        # 两个字典的键名不许撞（撞了 payload 会少一条，而条目数看起来还是对的）。
        overlap = set(launcher.FIRST_RUN_PICKERS_CN) & set(launcher.FIRST_RUN_LABELS_CN)
        self.assertEqual(overlap, set())

    def test_payload_adds_facts_without_shadowing_the_contract(self):
        contract = launcher.first_run_screen_contract()
        derived = {"state": "pending_wal_recovery", "entry_count": 0, "free_bytes": None}
        payload = launcher.first_run_screen_payload(derived)
        for key in contract:
            self.assertEqual(payload[key], contract[key], f"事实那半边覆写了屏面契约的 {key}")
        self.assertEqual(payload["firstrun_state"], "pending_wal_recovery")
        self.assertEqual(payload["firstrun_free_bytes"], "None",
                         "没有读数要如实写成没有读数，不许被 .get([]) 那种写法折成 0")
        self.assertNotIn("state", payload, "事实没加 firstrun_ 前缀")


class TestDatabasePathSpelling(unittest.TestCase):
    """库落点全仓只有一句拼写。别的写法都是第二份，迟早与端口文件那条不一致。"""

    def test_helper_is_the_only_spelling_left_in_the_launcher(self):
        self.assertEqual(str(launcher.first_run_database_path("D:\\ws")),
                         "D:\\ws\\database\\hcis.db")
        self.assertEqual(str(launcher.first_run_database_path(pathlib.Path("D:/ws/"))),
                         "D:\\ws\\database\\hcis.db")
        self.assertEqual((launcher.FIRST_RUN_DB_DIR, launcher.FIRST_RUN_DB_FILE),
                         ("database", "hcis.db"))
        source = DESKTOP.joinpath("hcis_desktop.py").read_text(encoding="utf-8")
        # 判的是"作为路径的一段被连起来"那种形状（AST 里的 `/` 表达式带上这两个字面量）。
        # 正文里别处的 `"database"` 是字典键名（备份/迁移那几处 sidecars["database"]），
        # 按文本扫会把它们一起抓进来 —— 那种守卫看着严，其实指不到真问题。
        self.assertEqual(_path_join_offenders(source), [], "库路径出现了第二份拼接")
        # 反向标定：把那句拼接换回字面量，扫描器必须正好抓到这一处。
        # 不红就说明这条判据是恒真的散文（我自己犯过两次，这次的纪律是不再犯第三次）。
        anchor = "    return Path(root) / FIRST_RUN_DB_DIR / FIRST_RUN_DB_FILE"
        replaced = '    return Path(root) / "database" / "hcis.db"'
        mutant = source.replace(anchor, replaced)
        self.assertNotEqual(mutant, source, "变异锚点没落上：这条测试指不到那一句")
        offenders = _path_join_offenders(mutant)
        # 两处手工拼接（外层与内层各一次 `/`）必须都指到**同一行**，而那一行正是变异点：
        # 报出别的行=扫描器在抓别的东西；一行都不报=这条守卫是恒真的散文。
        self.assertTrue(offenders, "撤掉唯一拼写之后扫描器仍然不响 —— 这条守卫是空的")
        expected_line = mutant.splitlines().index(replaced) + 1
        self.assertEqual({entry.split(":")[0] for entry in offenders}, {"L%d" % expected_line},
                         offenders)

    def test_every_reader_of_the_database_path_goes_through_the_helper(self):
        tree = ast.parse(DESKTOP.joinpath("hcis_desktop.py").read_text(encoding="utf-8"))
        counted = [node.lineno for node in ast.walk(tree)
                   if isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                   and node.func.id == "first_run_database_path"]
        # 七处读者：指针读数、只读探测、被拒详情、首配核对、marker 没记时的默认、
        # 首配屏交出的那条、端口文件里的那条。少一处 = 那条还在用自己的拼写。
        self.assertEqual(len(counted), 7, counted)


class TestShellFixturesAreCurrent(unittest.TestCase):
    """外壳单元读的两份夹具必须由**当前**生产者原样生成。过期就是量具读旧读数。"""

    def test_fixture_bytes_equal_the_producers_output(self):
        generator = _generator()
        pretty, produced = generator.render()
        for path, text in ((PRETTY, pretty), (PRODUCED, produced)):
            self.assertTrue(path.is_file(), f"夹具不在场：{path}")
            self.assertEqual(path.read_text(encoding="utf-8"), text,
                             f"{path.name} 过期了：跑 desktop/d1/d13p3_offer_fixture.py --write")

    def test_pretty_fixture_carries_one_key_per_line(self):
        generator = _generator()
        pretty, _ = generator.render()
        lines = [line for line in pretty.split("\n") if line.strip().startswith('"')]
        self.assertEqual(len(lines), len(json.loads(pretty)), "一行不止一个键，注入就指不到那一条")
        for line in lines:
            self.assertEqual(line.strip().count('": '), 1, line)

    def test_the_shells_required_lists_cover_exactly_our_keys(self):
        """外壳那四张表与启动器交出的键集必须一模一样（读源码，不读抄件）。"""
        text = SHELL.read_text(encoding="utf-8")
        shell_required = _shell_arrays(text, ["FIRST_RUN_LOGIC_KEYS", "FIRST_RUN_TEXT_KEYS",
                                              "FIRST_RUN_ACTION_KEYS", "FIRST_RUN_FACT_KEYS"])
        contract = set(launcher.first_run_screen_contract())
        facts = {("firstrun_" + key) for key in
                 ("state", "default_root", "database_path", "library_marker", "root_exists",
                  "entry_count", "entries", "free_bytes", "volume_anchor", "reparse")}
        self.assertEqual(shell_required, contract | facts,
                         f"外壳多要求 {sorted(shell_required - contract - facts)}、"
                         f"少要求 {sorted((contract | facts) - shell_required)}")
        judged = _shell_arrays(text, ["FIRST_RUN_JUDGED_FACT_KEYS"])
        self.assertEqual(judged, set(JUDGED_FACT_KEYS),
                         "外壳据以行动的磁盘事实子集与本文件记的不是同一份")

    def test_the_shell_pins_the_owner_action_words(self):
        text = SHELL.read_text(encoding="utf-8")
        marker = "const FIRST_RUN_ACTION_LABELS: [&str; 3] = ["
        line = [raw for raw in text.splitlines() if marker in raw][0]
        words = [part.strip().strip('"') for part in line.split(marker, 1)[1].rstrip("];").split(",")]
        self.assertEqual(words, ["创建工作空间", "查看详情", "取消"],
                         "外壳钉的动作文案与启动器/Owner 那三条不再是同一份")


def _path_join_offenders(source: str) -> list:
    """把"工作区根 / 'database' / 'hcis.db'" 这种手工拼接找出来（AST，不算注释与字典键）。

    判据不看 `ast.unparse` 的引号形状：unparse 会把源码里的双引号规范化成单引号，
    拿 `'"database"'` 去比就永远看不见变异体（这一条是被我自己的变异测试抓出来的）。
    所以直接看子树里的字符串常量。
    """
    offenders = []
    for node in ast.walk(ast.parse(source)):
        if not isinstance(node, ast.BinOp) or not isinstance(node.op, ast.Div):
            continue
        literals = {child.value for child in ast.walk(node)
                    if isinstance(child, ast.Constant) and isinstance(child.value, str)}
        hit = literals & {"database", "hcis.db"}
        if hit:
            offenders.append("L%d: %s" % (node.lineno, sorted(hit)))
    return offenders


def _declared_flags():
    """启动器真登记的命令行参数（由 parse_args 的 AST 派生，不手抄）。"""
    tree = ast.parse(DESKTOP.joinpath("hcis_desktop.py").read_text(encoding="utf-8"))
    flags = set()
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr != "add_argument" or not node.args:
            continue
        first = node.args[0]
        if isinstance(first, ast.Constant) and isinstance(first.value, str):
            flags.add(first.value)
        elif isinstance(first, ast.Name):
            # 形如 parser.add_argument(FIRST_RUN_FLAG, ...)：值由那个常量给。
            value = getattr(launcher, first.id, None)
            if isinstance(value, str):
                flags.add(value)
    return flags


def _shell_arrays(text: str, names: list) -> set:
    """从外壳源码里抓出那几个 `const …: [&str; N] = [...]` 的字符串条目（只读源码文本）。"""
    found = set()
    for name in names:
        marker = "const %s" % name
        block = _bracket_block(text, marker)
        for token in block.replace("\n", " ").split('"'):
            token = token.strip()
            if token.startswith("firstrun_"):
                found.add(token)
    return found


def _bracket_block(text: str, marker: str) -> str:
    start = text.index(marker)
    opened = text.index("[", text.index("=", start))
    depth, index = 0, opened
    while index < len(text):
        if text[index] == "[":
            depth += 1
        elif text[index] == "]":
            depth -= 1
            if depth == 0:
                return text[opened:index + 1]
        index += 1
    raise AssertionError("外壳里 %s 的数组没有闭合" % marker)


if __name__ == "__main__":
    unittest.main()
