"""HCIS 桌面启动器（可打成 exe）。

四条"错了会静默伤人"的约束写在代码里：

1. 实例隔离。配置指针与工作区都钉在 exe 同级 runtime/ 下（HCIS_APP_CONFIG_DIR /
   HCIS_WORKSPACE_ROOT），绝不沿用 %APPDATA%/HCIS 里开发机已有的指针 ——
   否则双击一个"新"程序会去写别人的库。
2. 端口不硬要。默认 8765，占用则改用空闲端口，并把实际端口打印出来。
3. 前端由同一进程服务 ⇒ 同源，不需要动后端 CORS 白名单。
4. 兜底路由只吐 dist 内真实存在的文件（路径穿越在这里就是任意文件读取）；
   未知 /api 路径明确 404，不伪装成"能用的空结果"。
5. loopback 访问控制（D1-3 PHASE 2 前置门禁，实测派生）：Host 必须是 loopback 字面量
   且端口与本实例绑定的一致（否则 DNS rebinding 下攻击者页面与本站同源，CORS 完全不生效）；
   带 Origin 的请求必须命中白名单（CORSMiddleware 只在**预检应答头**上挡，真请求它不看）；
   写入必须带 `--owner-nonce` 交下来的归属凭据（此前 nonce 只写进应答头供外壳验归属，
   从来不是入站凭据，任何本机进程都能改库）。没协商到 nonce 就拒绝写入，不放开。
   这一层挂在本文件而不是 `hcis/backend`：后端树是封板身份，改它要新授权与重测。

D1（桌面外壳）加的三个开关，默认值必须保持旧行为不变（探针与 RC0 都不带参数调用本文件）：

- `--no-browser`：不叫系统浏览器。窗口由外壳自己开，浏览器一开就是 D1 FAIL。
- `--port-file`：把**实际**端口以 JSON 落盘给父进程读。端口仍然是这里选的（默认 8765，
  占用退到空闲端口），父进程只消费读数；写在 serve 之前，因为父进程要先知道端口才能轮 /health。
- `--log-file`：console=False 之后 sys.stdout 是丢弃用的黑洞，"清错误报告"就只能靠这个文件。
  没有它，启动失败的唯一证据是一个非零退出码。

D1-2 加的是**归属证明**，不是新功能。外壳不许因为"8765 上有人应答"就当自己的后端：

- `--port` + `--startup-error-file`：由外壳协商端口，这里**先真.bind 再交端口文件**。
  bind 不上（EADDRINUSE）就写 `PORT_ALREADY_IN_USE` 后退出，不再悄悄退到别的端口——
  端口文件出现即代表这个端口此刻正被本进程持有，外壳拿到的读数没有 TOCTOU 缝。
- `--owner-nonce`：外壳每次启动生成的随机数。它同时出现在端口文件和**每个 HTTP 响应的
  `x-histora-owner` 头**里。外壳据此证明"应答的那个进程就是它拉起并给了这个 nonce 的那个"，
  而不是同机上碰巧在听的别的 FastAPI。nonce 缺失时一律不加头（RC0 行为不变）。
- 端口文件里的 `bootloader_pid` / `python_pid`：PyInstaller onedir 是 bootloader→python 两层，
  外壳的 `Child::id()` 只对得上 bootloader，必须把父子两个都交出去，让外壳校验这条父子关系。
- 建目录/建工作区失败不再抛 traceback：写 `WORKSPACE_UNWRITABLE` / `WORKSPACE_UNAVAILABLE`
  给外壳，由窗口如实显示。绝不在别处另建一个工作区继续跑。

D1-3 DECISION A（Owner 2026-10-22）把上一条从"承诺"变成**结构上不可达**：

- `ensure_workspace()` 里已经没有"没有工作区就 initialize 一个"的分支。要不要建，由纯函数
  `decide_workspace(上一个有效配置, 磁盘事实)` 决定：**只要配置指针记着工作区身份**
  （workspace_id / workspace_root / first_run_complete 任一在场），那个根到不了或标记丢了
  就是 `WORKSPACE_CONFIGURED_ROOT_UNAVAILABLE` 拒启动，不建目录、不建库、不发新的
  workspace_id、不改写指针。
- 换位置是**另一件显式的事**：`--workspace-root` / `HCIS_WORKSPACE_ROOT`（=用户/运维显式给的
  位置）；接管前按 `workspace_id` 核对身份，不同即 `WORKSPACE_IDENTITY_MISMATCH`，
  要 `--ack-workspace-switch` 另行确认才切。产品侧的显式入口是 FirstRun 与 Recovery
  （`POST /api/workspace/initialize` / `locate`）；随包前端还没有这两块界面（见台账首跑条款）。
"""
from __future__ import annotations

import argparse
import json
import os
import secrets
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
import webbrowser
from pathlib import Path

APP_NAME = "HCIS"

# 工作区标记文件名与产品侧一致（hcis/storage/workspace.py 写的就是这个名字）
WORKSPACE_FILE = "workspace.json"

# RC1-D13-29：库里带着未合并的 WAL 时对外说的那句话（外壳按它渲染中文恢复屏）。
# 这条**不并进** schema 那一族：非空 WAL 不是"库坏了/认不出"，而是"上次没收尾"。
RECOVERY_CODE = "WORKSPACE_WAL_RECOVERY_REQUIRED"
RECOVERY_FLAG = "--authorize-wal-recovery"

# D1-3 P3（Owner 2026-10-24）：首启**不再**由启动器替用户决定落点。
# 新装的、指针里什么身份的形态：`decide_workspace` 一律 refuse，直到启动命令里出现
# `--authorize-first-run-create` + `--first-run-workspace-root <路径>`（这两个串都由本文件交出，
# 外壳原样传回；外壳不自己拼，也不自己编中文）。
FIRST_RUN_CODE = "WORKSPACE_FIRST_RUN_SELECTION_REQUIRED"
FIRST_RUN_FLAG = "--authorize-first-run-create"
FIRST_RUN_ROOT_FLAG = "--first-run-workspace-root"
FIRST_RUN_LIBRARY_FLAG = "--first-run-library-root"
FIRST_RUN_REPORT_FLAG = "--first-run-report-file"
FIRST_RUN_CANCELLED = "WORKSPACE_FIRST_RUN_CANCELLED_BY_USER"
FIRST_RUN_NO_DECISION = "WORKSPACE_FIRST_RUN_NO_DECISION"

FIRST_RUN_TITLE_CN = "第一次运行：先确认研究数据放在哪里"
FIRST_RUN_EXPLANATION_CN = ("史鉴还没有配置过研究工作区。在你确认位置并点「创建工作空间」之前，"
                            "不会创建研究数据库，也不会创建史料库；"
                            "默认位置不会被自动启用，也不会先把目录建好等你。")
FIRST_RUN_ACTIONS_CN = ("创建工作空间", "查看详情", "取消")
FIRST_RUN_DB_NOTE_CN = ("研究数据库固定在工作空间根下的 database/hcis.db（由工作空间位置派生，"
                        "不是一个可以独立另选的目录）；史料库的位置可以选择，"
                        "每个史料库都有自己的 library_id 与 .histora-library.json 标记。")
# 库的落点只在这里写一遍：首配屏的显示、`inspect_first_run_target` 的读数、
# `validate_first_run_request` 的核对与外壳的差分校验都从这里来。外壳按同样的两段
# 拼一次路径，再拿本文件交出的 `firstrun_database_path` 对账 —— 两处不一致就不给首配屏。
FIRST_RUN_DB_DIR = "database"
FIRST_RUN_DB_FILE = "hcis.db"


def first_run_database_path(root) -> Path:
    """工作区根 → 研究数据库落在哪儿。**全仓只有这一句拼写**。

    首配屏要显示的那条绝对路径、`workspace_facts` 的读数、被拒/核对两条路的详情、
    端口文件里的 `workspace_database_path` 全部由它派生；外壳（Rust）拿交出去的
    `firstrun_db_dir` / `firstrun_db_file` 自己拼一次，再与 `firstrun_database_path`
    逐字对账 —— 两处一旦不一致，首配屏就不渲染（宁可不给这一屏，也不显示一条
    与真实落点不同的路径）。
    """
    return Path(root) / FIRST_RUN_DB_DIR / FIRST_RUN_DB_FILE

# Owner PHASE 1 的六种状态 + 一种"查不清"。状态 3–5 绝不当成状态 1（新装）。
FIRST_RUN_STATES = ("fresh_no_configuration", "existing_valid_workspace",
                    "configured_but_unavailable", "legacy_rc0_migration_required",
                    "pending_wal_recovery", "explicit_new_workspace_requested", "unknown")
FIRST_RUN_MIN_FREE_BYTES = 256 * 1024 * 1024
FIRST_RUN_LIBRARY_MARKER = ".histora-library.json"
# 首配屏上"外壳自己的控件"要说的话。它们不建任何数据（点「选择…」只是开一个系统对话框），
# 但中文仍然只在这里写一遍：页面与外壳都不许自己编（同恢复屏的理由）。
FIRST_RUN_PICKERS_CN = {
    "workspace": "选择研究工作区的位置",
    "primary": "选择第一个史料库的位置",
    "additional": "选择要添加的史料库位置",
}
FIRST_RUN_LABELS_CN = {
    "label_workspace": "工作空间位置",
    "label_database": "研究数据库（由工作空间位置派生，不能单独另选）",
    "label_libraries": "史料库（第一个是原有史料的位置，其余是这次要加的）",
    "label_facts": "这次启动只读量到的磁盘事实",
    "hint_not_chosen": "还没有选择位置：「创建工作空间」在填好之前不会生效",
    "consent_note": "点「创建工作空间」之后才会建目录、建库、登记史料库；"
                    "点「取消」或直接关窗口都不会留下任何研究数据。",
    "remove_library": "移掉这一项",
    # 磁盘事实那五行的人话标签：值由本文件量，话由本文件说，页面只排版。
    "label_state": "这一轮判定出的状态",
    "label_default_root": "史鉴本来会用的默认位置",
    "label_target_exists": "你选的位置现在到了吗",
    "label_free_space": "那块盘还剩下多少空间",
    "label_path_purity": "这条路径上有没有 junction/符号链接",
}


RECOVERY_CHOICES_CN = (
    "① 把原来的磁盘接回去、或把原目录放回原位后重新启动，仍然用同一个 workspace_id 打开；"
    "② 明确告诉我工作区搬到了哪里（启动时加 --workspace-root <路径>，或设环境变量 "
    "HCIS_WORKSPACE_ROOT），我会先核对 workspace_id 再接管；③ 从备份恢复。"
    "在我确认位置之前，不会新建空工作区顶替原来的工作区。"
)

REASONS_CN = {
    "ROOT_UNREACHABLE": "路径已经到不了（可移动盘被拔掉、盘符变了或目录被删除）",
    "MARKER_MISSING": "目录还在，但里面的工作区标记 workspace.json 不见了",
    "MARKER_UNREADABLE": "目录在，但里面的工作区标记 workspace.json 读不出来（内容损坏）",
    "MARKER_ID_DIFFERS_FROM_POINTER": "对不上号：那里的 workspace_id 与原配置记着的不是同一个",
    "ROOT_NOT_WRITABLE": "目录在，但当前不可写（权限被拒绝）",
    "LOCATE_NOT_READY": "定位过程没有把工作区解析成可用状态",
    "FIRST_RUN_CONSENT_REQUIRED": "还没有配置过研究工作区，而这次启动没带首配屏的创建许可",
}


class StartupFailure(Exception):
    """带具名错误码的启动失败。外壳要的是码，不是一段需要人解读的 traceback。"""

    def __init__(self, code: str, detail: str, extra: dict | None = None) -> None:
        super().__init__(f"{code}: {detail}")
        self.code = code
        self.detail = detail
        # 结构化补充（例如恢复屏要的中文文案与授权用的命令行开关）。外壳不许自己编文案，
        # 也不许从中文里反推错误码。
        self.extra = extra or {}


def _is_writable(directory: Path) -> bool:
    """真的能写吗 —— 只看 st_mode 的写位在 Windows 上不算数，必须落一个探针文件。"""
    probe = directory / f".histora-write-probe-{os.getpid()}"
    try:
        probe.write_bytes(b"")
    except OSError:
        return False
    finally:
        try:
            probe.unlink()
        except OSError:
            pass
    return True


def app_home() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def resource_root() -> Path:
    """随包资源根：打包后是 _MEIPASS，源码运行时是项目根。"""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parent.parent


def read_pointer() -> dict:
    """读"上一个有效配置"（工作区指针）。指针读不出来是配置损坏，按具名码停，
    绝不按"等于没配过"继续 —— 那正好是静默另建工作区的入口。"""
    from hcis.storage import app_config

    try:
        return app_config.load()
    except RuntimeError as exc:  # APP_CONFIG_UNREADABLE:<path>:<why>
        raise StartupFailure("APP_CONFIG_UNREADABLE", str(exc)) from exc


def resolve_storage_layout(home: Path, cli_workspace: str | None,
                           first_run_workspace_root: str | None = None) -> dict:
    """这一次运行真正要用哪个工作区根，以及这个决定是**谁**做的。

    D1-3 DECISION A 之前，这里无条件把 `runtime/workspace` 写进 HCIS_WORKSPACE_ROOT，
    而产品侧指针里记着的是用户自己选的目录 —— 于是环境变量反过来盖掉了用户的选择，
    下一次启动就在默认目录里新建一个空工作区，并把指针改写成一个全新的 workspace_id。
    现在：显式给的（命令行 / 环境变量）优先，其次是指针里的那个，都没有才是出厂默认。

    D1-3 P3 多了第四种来源：`first_run_workspace_root` —— 那是首配屏上由人挑完、
    又明确点了「创建工作空间」才交进来的位置，所以它单独占一档（`first_run_screen`），
    不冒充成"命令行里顺手给的运维路径"；`decide_workspace` 对这两档的许可条件不同。
    """
    config_dir = Path(os.environ.get("HCIS_APP_CONFIG_DIR") or (home / "runtime" / "config"))
    os.environ["HCIS_APP_CONFIG_DIR"] = str(config_dir)
    env_workspace = os.environ.get("HCIS_WORKSPACE_ROOT")
    pointer = read_pointer()
    if first_run_workspace_root:
        workspace, source = Path(first_run_workspace_root), "first_run_screen"
    elif cli_workspace:
        workspace, source = Path(cli_workspace), "explicit_cli"
    elif env_workspace:
        workspace, source = Path(env_workspace), "explicit_env"
    elif pointer.get("workspace_root"):
        workspace, source = Path(pointer["workspace_root"]), "last_valid_pointer"
    else:
        workspace, source = home / "runtime" / "workspace", "packaged_default"
    os.environ["HCIS_WORKSPACE_ROOT"] = str(workspace)
    return {"home": home, "config_dir": config_dir, "workspace": workspace,
            "root_source": source, "pointer": pointer}


def workspace_facts(root: Path) -> dict:
    """只问磁盘：根在不在、标记在不在、标记里的身份是什么、这里还能不能写。

    顺序是**先探可写、再读标记**：Windows 上对目录 `icacls /deny Everyone:W` 会让目录内
    文件的读取一并失败（实测 PermissionError），如果先读标记，就会把"权限被拒"错报成
    "标记损坏"——用户看到的原因就不是真正要先修的那件事。
    """
    marker_path = root / WORKSPACE_FILE
    facts = {"root": str(root), "root_exists": False, "marker_exists": marker_path.is_file(),
             "database_exists": first_run_database_path(root).is_file(),
             "marker_id": None, "marker_error": None, "writable": None, "root_error": None}
    try:
        facts["root_exists"] = root.is_dir()
    except OSError as exc:  # 路径本身到不了（盘没了）也是事实，不是异常出口
        facts["root_error"] = f"{type(exc).__name__}: {exc}"
    if facts["root_exists"]:
        facts["writable"] = _is_writable(root)
    if facts["marker_exists"]:
        try:
            marker = json.loads(marker_path.read_text(encoding="utf-8"))
            facts["marker_id"] = marker.get("workspace_id") if isinstance(marker, dict) else None
            if facts["marker_id"] is None:
                facts["marker_error"] = f"标记里没有 workspace_id：{marker_path}"
        except (OSError, ValueError) as exc:
            facts["marker_error"] = f"{type(exc).__name__}: {exc}"
            if facts["writable"] is False:
                # 写不进去的时候，读失败是同一个权限问题的症状，不是"标记坏了"
                facts["marker_error_read_is_permission_symptom"] = True
    return facts


def _refusal(code: str, reason: str, **subject) -> dict:
    return {"action": "refuse", "code": code, "reason": reason, "subject": subject}


def decide_workspace(pointer: dict, root_source: str, facts: dict,
                     ack_switch: bool = False,
                     first_run_consent: bool = False) -> dict:
    """要不要建工作区，只看"上一个有效配置"与磁盘事实。纯函数：不碰磁盘、不碰运行时。

    拒绝（action=refuse）是 Owner DECISION A 要的形态：**消失的既有工作区不等于
    "同意再建一个"**。可创建的只有两种：显式给了根（用户/运维的选择本身就是许可），
    以及 D1-3 P3 的首配屏 —— 后者必须带 `first_run_consent`（由
    `--authorize-first-run-create` 转来，那个开关的字符串是启动器自己交给外壳的）。

    P3 之前"出厂首跑"会**静默**在 `runtime/workspace` 建库建库位；现在那条一律拒，
    因为 Owner 的 P3 门要求 No silent default workspace creation。
    """
    configured = bool(pointer.get("workspace_id") or pointer.get("workspace_root")
                      or pointer.get("first_run_complete"))
    expected_id = pointer.get("workspace_id")
    marker_id = facts.get("marker_id")
    # 已配置且写不进去：先说权限。这时读标记通常也一起失败（Windows 实测），
    # 把"标记损坏"摆在前面会让人去修一个根本没坏的文件。
    # 没配置过的情形不再"由 prepare_env 顺手建一个"：那正是 P3 要取消的静默创建。
    if configured and facts.get("writable") is False:
        return _refusal("WORKSPACE_UNWRITABLE", "ROOT_NOT_WRITABLE",
                        configured_root=str(pointer.get("workspace_root")),
                        effective_root=facts["root"], root_source=root_source,
                        configured_workspace_id=expected_id)
    if facts.get("marker_error"):
        return _refusal("WORKSPACE_MARKER_CORRUPT", "MARKER_UNREADABLE",
                        root=facts["root"], effective_root=facts["root"],
                        configured_root=str(pointer["workspace_root"] if configured
                                            else facts["root"]),
                        root_source=root_source, marker_error=facts["marker_error"],
                        configured_workspace_id=pointer.get("workspace_id"))
    if not configured:
        if facts["marker_exists"]:
            return {"action": "attach", "code": None, "reason": "MARKER_WITHOUT_POINTER",
                    "workspace_id": facts["marker_id"]}
        if root_source == "first_run_screen":
            # 只有首配屏那一次「创建工作空间」会走这里；consent 由 _serve 明确传入。
            if not first_run_consent:
                return first_run_refusal_plan(Path(facts["root"]))
            return {"action": "create", "code": None, "reason": "FIRST_RUN_SCREEN_CONSENT",
                    "consent": "first_run_screen"}
        if root_source in ("explicit_cli", "explicit_env"):
            return {"action": "create", "code": None, "reason": "EXPLICIT_ROOT_CONSENT",
                    "consent": "explicit_root"}
        return first_run_refusal_plan(Path(facts["root"]))
    if not facts["marker_exists"]:
        reason = "ROOT_UNREACHABLE" if not facts["root_exists"] else "MARKER_MISSING"
        return _refusal("WORKSPACE_CONFIGURED_ROOT_UNAVAILABLE", reason,
                        configured_root=str(pointer.get("workspace_root")),
                        effective_root=facts["root"], root_source=root_source,
                        configured_workspace_id=pointer.get("workspace_id"))
    if expected_id and marker_id and expected_id != marker_id:
        if ack_switch:
            return {"action": "attach", "code": None, "reason": "EXPLICIT_SWITCH_ACK",
                    "workspace_id": marker_id}
        return _refusal("WORKSPACE_IDENTITY_MISMATCH", "MARKER_ID_DIFFERS_FROM_POINTER",
                        configured_root=str(pointer.get("workspace_root")),
                        effective_root=facts["root"], root_source=root_source,
                        configured_workspace_id=expected_id, marker_workspace_id=marker_id)
    return {"action": "kept", "code": None, "reason": "POINTER_AND_MARKER_AGREE",
            "workspace_id": marker_id or expected_id}


def first_run_state(pointer: dict, root_source: str, facts: dict,
                    schema_state: str | None = None,
                    wal_state: str | None = None) -> str:
    """Owner PHASE 1 的六态分类（纯函数，不碰磁盘）。

    判定顺序本身就是要求：**待合并 WAL / 旧版库 / 到不了的已配置工作区**必须先于
    "新装"来判 —— 否则删了配置文件、或指针读不到而库里还有东西，就会被当成
    "第一次运行"名正言顺地新建一个空工作区顶掉真数据（DECISION A 禁的正是这件事）。

    任何一条必需的磁盘事实缺席（None）就落 `unknown`，由调用方按 fail closed 处理；
    `unknown` 不是 `fresh_no_configuration`。
    """
    if not isinstance(pointer, dict) or not isinstance(facts, dict):
        return "unknown"
    # 只读三条**必须**读得出来：它们决定"那里到底有没有东西"。
    # `writable` 只在目录已经存在时才是必需读数 —— 新装时目标目录本来就不存在，
    # 把"没探到可写性"当成 unknown 就等于让最常见的那一态永远进不去。
    for key in ("root_exists", "marker_exists", "database_exists"):
        if facts.get(key) is None:
            return "unknown"
    if facts.get("root_exists") is True and facts.get("writable") is None:
        return "unknown"
    if wal_state in (WAL_RECOVERY_REQUIRED, WAL_RECOVERY_UNSAFE, WAL_RECOVERY_FAILED):
        return "pending_wal_recovery"
    if schema_state == SCHEMA_LEGACY:
        return "legacy_rc0_migration_required"
    configured = bool(pointer.get("workspace_id") or pointer.get("workspace_root")
                      or pointer.get("first_run_complete"))
    if configured and (facts["root_exists"] is not True
                       or (facts["writable"] is False and facts["root_exists"])):
        return "configured_but_unavailable"
    if configured and facts["marker_exists"]:
        return "existing_valid_workspace"
    if facts["marker_exists"] or facts["database_exists"]:
        # 指针里没身份，但那里已经有工作区标记或库文件：那是"已存在的数据"，
        # 不是新装。交回既有分支去 attach/拒（MARKER_WITHOUT_POINTER 那一支）。
        return "configured_but_unavailable"
    if root_source in ("explicit_cli", "explicit_env", "first_run_screen"):
        return "explicit_new_workspace_requested"
    if root_source == "packaged_default" and not configured:
        return "fresh_no_configuration"
    if root_source == "last_valid_pointer":
        return "configured_but_unavailable"
    return "unknown"


def first_run_screen_contract() -> dict:
    """首配屏里**每一条都必须在场且非空**的那一半（中文、开关拼写、库落点的两段）。

    外壳（`main.rs::parse_first_run_offer`）逐条要求它们：少一条就整屏不渲染，而不是拿
    一半文案拼一屏、更不会凭空造出一个「创建工作空间」按钮 —— 那等于替用户做了决定。
    这张表就是那份必需清单的唯一来源：Python 侧的测试按它枚举，Rust 侧的夹具由它真写出来。
    """
    fields = {"firstrun_title": FIRST_RUN_TITLE_CN,
              "firstrun_explanation": FIRST_RUN_EXPLANATION_CN,
              "firstrun_db_note": FIRST_RUN_DB_NOTE_CN,
              # 四个开关的拼写只在这里有一份：外壳原样传回，自己不拼第二份
              # （两处各写一遍，迟早拼出启动器不认的参数）。
              "firstrun_flag": FIRST_RUN_FLAG,
              "firstrun_root_flag": FIRST_RUN_ROOT_FLAG,
              "firstrun_library_flag": FIRST_RUN_LIBRARY_FLAG,
              "firstrun_report_flag": FIRST_RUN_REPORT_FLAG,
              # 库落点的两段与史料库标记的文件名：外壳按同样两段拼一次，再与下面
              # 交出的 firstrun_database_path 逐字对账（见 first_run_database_path）。
              "firstrun_db_dir": FIRST_RUN_DB_DIR,
              "firstrun_db_file": FIRST_RUN_DB_FILE,
              "firstrun_marker_name": FIRST_RUN_LIBRARY_MARKER}
    for index, action in enumerate(FIRST_RUN_ACTIONS_CN, start=1):
        fields["firstrun_action_%d" % index] = action
    for kind, label in FIRST_RUN_PICKERS_CN.items():
        fields["firstrun_pick_" + kind] = label
    for key, label in FIRST_RUN_LABELS_CN.items():
        fields["firstrun_" + key] = label
    return fields


def first_run_screen_payload(state: dict | None = None) -> dict:
    """首配屏要交给外壳的全部内容：屏面契约 + 这一轮只读量到的磁盘事实。

    事实那半边允许"没有读数"（`None` / `无`），所以外壳只要求它们**在场**；
    屏面那半边一条都不许缺。中文与开关的唯一来源在这里，外壳与页面都不许自己编。
    """
    fields = dict(first_run_screen_contract())
    for key, value in (state or {}).items():
        fields["firstrun_" + key] = str(value)
    return fields


def shutil_disk_usage(path):
    """剩余空间的一层薄封装：单独成函数是为了让"读不出卷信息"这一支能被注入（判据要能被证伪）。"""
    import shutil

    return shutil.disk_usage(str(path))


def _nearest_existing_directory(path: Path) -> Path | None:
    for candidate in [path] + list(path.parents):
        try:
            if candidate.is_dir():
                return candidate
        except OSError:
            continue
    return None


def reparse_segments(path: Path) -> list:
    """路径里哪几段是 junction/symlink（落点可能在本目录之外）。

    Windows 的 junction **不被** `Path.is_symlink()` 认出来（实测 is_symlink=False，
    而 GetFileAttributesW 带 0x40 FILE_ATTRIBUTE_REPARSE_POINT），所以这里直接问属性。
    读不出属性（盘没了 / 权限）如实记成 UNREADABLE 段，不静默当成"不是链接"。
    """
    if sys.platform != "win32":
        return []
    import ctypes

    # FILE_ATTRIBUTE_REPARSE_POINT 是 0x400（0x40 是 SPARSEFILE，认错了就等于这条探测恒不命中，
    # 而它的测试会因为"造不出 junction"被跳过 —— 那种组合正是最危险的假绿）。
    file_system_attribute_reparse_point = 0x00000400
    kernel32 = ctypes.windll.kernel32
    found = []
    for depth in range(1, len(path.parts) + 1):
        candidate = Path(*path.parts[:depth])
        raw = str(candidate)
        try:
            exists = candidate.is_dir()
        except OSError:
            exists = False
        if not exists:
            # 还不存在的一段路不可能是 reparse point：把"读不到属性"当成逃逸，
            # 会让最常见的首启目标（人挑的新目录，本来就没有）永远被具名拒掉。
            continue
        attributes = kernel32.GetFileAttributesW(raw)
        if attributes == -1:  # INVALID_FILE_ATTRIBUTES：目录在，属性却读不出 ⇒ 查不清就是查不清
            found.append({"path": raw, "reparse": None, "reason": "ATTRIBUTES_UNREADABLE"})
            continue
        if attributes & file_system_attribute_reparse_point:
            found.append({"path": raw, "reparse": True, "reason": "REPARSE_POINT_IN_PATH"})
    return found


def inspect_first_run_target(root: Path, *, probe_writable: bool = False) -> dict:
    """首配屏要展示/核对的那份磁盘事实。

    默认**只读**：取消那一轮必须能证明"一个文件都没建"（Owner：Canceling the setup
    must not create a research database or Source Library）。只有在人已经点了
    「创建工作空间」之后，才允许 `probe_writable=True` 去落一个探针文件（用完即删，
    落点与删除结果都进读数）。
    """
    facts = {"root": str(root)}
    try:
        facts["root_exists"] = root.is_dir()
    except OSError as exc:
        facts["root_exists"] = None
        facts["root_error"] = f"{type(exc).__name__}: {exc}"
    entries = []
    if facts["root_exists"] is True:
        try:
            entries = sorted(item.name for item in root.iterdir())
        except OSError as exc:
            facts["listing_error"] = f"{type(exc).__name__}: {exc}"
        facts["workspace_marker"] = (root / WORKSPACE_FILE).is_file()
        facts["library_marker"] = (root / FIRST_RUN_LIBRARY_MARKER).is_file()
        facts["database_file"] = first_run_database_path(root).is_file()
    else:
        facts["workspace_marker"] = False
        facts["library_marker"] = False
        facts["database_file"] = False
    facts["entries"] = entries[:12]
    facts["entry_count"] = len(entries)
    anchor = _nearest_existing_directory(root)
    facts["volume_anchor"] = str(anchor) if anchor else None
    if anchor is not None:
        try:
            total, used, free = shutil_disk_usage(anchor)
            facts["free_bytes"] = int(free)
            facts["total_bytes"] = int(total)
        except OSError as exc:
            facts["free_bytes"] = None
            facts["disk_usage_error"] = f"{type(exc).__name__}: {exc}"
    else:
        facts["free_bytes"] = None
        # 一个还在场的祖先前缀都没有 = 这条路径所在的卷根本不在场（可移动盘没插、
        # 网络盘断了、subst 被删）。以前这里只留下 `free_bytes=None`，于是核对阶段交出的
        # 具名码是 `FIRST_RUN_TARGET_SPACE_UNKNOWN`（"剩余空间读不出来"）—— 那是症状，
        # 不是原因；PHASE 4 要的"盘 unavailable"必须点名到"到不了"这一层。
        facts["volume_absent"] = True
    facts["reparse"] = reparse_segments(root)
    if facts["root_exists"] is True and probe_writable:
        facts["writable"] = _is_writable(root)
        facts["writable_probe_used"] = True
    elif facts["root_exists"] is False:
        facts["writable"] = None
        facts["writable_reason"] = ("TARGET_ABSENT" if anchor is not None else "NO_WRITABLE_ANCHOR")
        if anchor is not None and probe_writable:
            facts["anchor_writable"] = _is_writable(anchor)
    else:
        facts["writable"] = None
    return facts


def first_run_refusal_plan(root: str) -> dict:
    """状态 1（新装、没有任何配置）在拿到许可之前一律拒。

    这里**不碰磁盘**（`decide_workspace` 的纯函数契约由 test_d13r_workspace_decision
    的结构守卫钉着）：磁盘事实由 `_serve()` 在拒之后单独只读量一次，再拼进窗口文案。
    """
    return _refusal(FIRST_RUN_CODE, "FIRST_RUN_CONSENT_REQUIRED",
                    effective_root=str(root),
                    database_path=str(first_run_database_path(root)))


def validate_first_run_request(workspace_root: Path, library_roots: list) -> dict:
    """人已经点了「创建工作空间」：此时才核对那个落点能不能安全地建（PHASE 4）。

    每一条都具名，缺信息一律按拒处理（fail closed），不"看起来没问题就继续"：
    - 落点里有别人的文件 → FIRST_RUN_TARGET_NOT_EMPTY（绝不覆盖既有用户文件）
    - 落点已经是一个 Histora 工作区 → FIRST_RUN_TARGET_IS_A_WORKSPACE（走打开，不再造身份）
    - 落点在 reparse point（junction/symlink）下面 → FIRST_RUN_TARGET_IS_REPARSE_POINT
      （数据会落到人没选的那个位置，这正是要挡的"逃逸"）
    - 磁盘剩余空间不足 / 读不出来 → FIRST_RUN_TARGET_NO_SPACE / FIRST_RUN_TARGET_SPACE_UNKNOWN
    - 史料库根重复、或互相嵌套 → FIRST_RUN_LIBRARY_ROOT_DUPLICATE / FIRST_RUN_LIBRARY_ROOT_NESTED
    """
    facts = inspect_first_run_target(workspace_root, probe_writable=True)
    problems = []
    if facts.get("root_exists") is None or "root_error" in facts or facts.get("volume_absent"):
        problems.append(("FIRST_RUN_TARGET_UNREACHABLE",
                         "%s 到不了：%s" % (workspace_root, facts.get("root_error")
                                           or "这条路径上没有一个还在场的祖先前缀"
                                              "（所在的卷不在场：可移动盘没插、网络盘断了、subst 被删）")))
    # reparse 检查排在"里面有什么"之前（本轮实测逼出来的顺序问题）：位置经过 junction 时，
    # `iterdir()` 数到的是**链接另一头**的东西，于是"里面已有 1 项"抢在"这条路径会逃逸"前面
    # 成为具名码 —— 那等于把人最该看到的那一条埋到后面去。逃逸才是这一例要说的原因。
    if facts.get("reparse"):
        problems.append(("FIRST_RUN_TARGET_IS_REPARSE_POINT",
                         "%s 这一条路径上经过 junction/符号链接：%s"
                         % (workspace_root,
                            "、".join(item["path"] for item in facts["reparse"]))))
    if facts.get("listing_error"):
        problems.append(("FIRST_RUN_TARGET_UNLISTABLE",
                         "%s 列不出来：%s" % (workspace_root, facts["listing_error"])))
    if facts.get("workspace_marker"):
        problems.append(("FIRST_RUN_TARGET_IS_A_WORKSPACE",
                         "%s 已经是 Histora 工作区（%s 已经在那儿）"
                         % (workspace_root, workspace_root / WORKSPACE_FILE)))
    if facts.get("entry_count"):
        problems.append(("FIRST_RUN_TARGET_NOT_EMPTY",
                         "%s 里已有 %d 项：%s" % (workspace_root, facts["entry_count"],
                                                "、".join(facts.get("entries") or []))))
    if facts.get("writable") is False:
        problems.append(("FIRST_RUN_TARGET_NOT_WRITABLE", str(workspace_root)))
    free = facts.get("free_bytes")
    if free is None and not facts.get("volume_absent"):
        problems.append(("FIRST_RUN_TARGET_SPACE_UNKNOWN",
                         "%s 的剩余空间读不出来：%s"
                         % (workspace_root, facts.get("disk_usage_error")
                            or "落点的祖先目录都到不了？")))
    elif free is not None and free < FIRST_RUN_MIN_FREE_BYTES:
        problems.append(("FIRST_RUN_TARGET_NO_SPACE",
                         "剩余 %d 字节，低于建库下限 %d 字节" % (free, FIRST_RUN_MIN_FREE_BYTES)))

    resolved = []
    for raw in library_roots or []:
        path = Path(str(raw))
        try:
            resolved.append((str(raw), path.resolve()))
        except OSError as exc:
            problems.append(("FIRST_RUN_LIBRARY_ROOT_UNRESOLVABLE",
                             "%s：%s: %s" % (raw, type(exc).__name__, exc)))
    seen = {}
    for raw, real in resolved:
        key = str(real).lower().rstrip("\\/")
        if key in seen:
            problems.append(("FIRST_RUN_LIBRARY_ROOT_DUPLICATE",
                             "%s 与 %s 指向同一个位置（%s）" % (raw, seen[key], real)))
            continue
        seen[key] = raw
        for other_raw, other in resolved:
            if other is real or str(other) == str(real):
                continue
            try:
                other.relative_to(real)
            except ValueError:
                continue
            problems.append(("FIRST_RUN_LIBRARY_ROOT_NESTED",
                             "%s 在 %s 里面：史料库根不许互相嵌套" % (other_raw, raw)))
        # 那里已经有一份史料库标记，却还没被这个工作区登记过：产品侧的 register 会
        # **覆写**它（换一个新 library_id）。那是改别人目录里的文件，不是首配该做的事。
        marker = real / FIRST_RUN_LIBRARY_MARKER
        try:
            marker_present = marker.is_file()
        except OSError:
            marker_present = False
        if marker_present:
            problems.append(("FIRST_RUN_LIBRARY_MARKER_ORPHAN",
                             "%s 里已有 %s：要么先把它作为已有的库接管，"
                             "要么换一个位置，本次不会覆写别人的标记" % (raw, marker.name)))
    return {"problems": problems, "problem_codes": [item[0] for item in problems],
            "target_facts": facts,
            "workspace": str(workspace_root),
            "database_path": str(first_run_database_path(workspace_root)),
            "library_roots": [item[0] for item in resolved]}


def refusal_detail(plan: dict) -> str:
    subject = plan.get("subject") or {}
    where = subject.get("configured_root") or subject.get("effective_root") or "?"
    identity = subject.get("configured_workspace_id") or "?"
    extra = ""
    effective = subject.get("effective_root")
    if effective and subject.get("configured_root") and effective != subject["configured_root"]:
        extra += f"；这次要求用的位置是 {effective}"
    if subject.get("marker_workspace_id"):
        extra += f"，那里的 workspace_id={subject['marker_workspace_id']}"
    if subject.get("marker_error"):
        extra += f"（{subject['marker_error']}）"
    return (f"原配置的工作区在 {where}（workspace_id={identity}），现在"
            f"{REASONS_CN.get(plan['reason'], plan['reason'])}{extra}。"
            f"不新建工作区、不新建空数据库、不生成新的 workspace_id，"
            f"也不改写上一个有效配置。可以这样恢复：{RECOVERY_CHOICES_CN}")


def prepare_env(home: Path) -> dict:
    """算出"这次运行真正会用到的"实例目录。

    GAP-E32：原来这里先无条件 `mkdir` 并返回 runtime/config、runtime/workspace，
    再 `setdefault` 两个环境变量；于是调用方（或高级用户）显式给了
    HCIS_WORKSPACE_ROOT 时，环境变量指向 A、`ensure_workspace()` 拿到的却是 B，
    初始化把指针写成了 B —— "指到别处"这个承诺没有兑现，而且会在交付树里
    留下一个没人负责清理的工作区。返回值必须就是最终生效的那两个路径。

    D1-2：这里的 mkdir 失败必须**具名上抛**，不能抛 traceback 让外壳猜，更不能换个
    还能写的地方继续跑。可移动盘没了 / 目录只读，就是 WORKSPACE_UNWRITABLE，
    由窗口如实显示。

    DECISION A 不改这里的签名（`hcis/backend` 里有一条封板测试直接钉它），改的是**调用时机**：
    `_serve()` 先算决定，要拒绝就在 mkdir 之前上抛。kept/attach 这两条路的工作区目录
    本来就在那儿（marker 读得到），mkdir 是幂等空转；真会新建目录的只有 create 那条。
    """
    runtime = home / "runtime"
    config_dir = Path(os.environ.get("HCIS_APP_CONFIG_DIR") or (runtime / "config"))
    workspace = Path(os.environ.get("HCIS_WORKSPACE_ROOT") or (runtime / "workspace"))
    for target in (config_dir, workspace):
        try:
            target.mkdir(parents=True, exist_ok=True)
        except (FileNotFoundError, NotADirectoryError) as exc:
            # 路径本身到不了：可移动盘被拔掉、上级是个文件。这是"工作区不在了"，
            # 不是"权限不够"，也不是换个能写的地方继续跑的理由。
            raise StartupFailure(
                "WORKSPACE_UNAVAILABLE",
                f"工作区路径不可达 {target}：{type(exc).__name__}: {exc}",
            ) from exc
        except OSError as exc:
            # Windows 上"上级是个文件"报的是 FileExistsError(WinError 183)，不是
            # NotADirectoryError —— 只按异常类型分类会把"路径到不了"错报成"权限不够"
            # （D1-2 R 条实测）。所以按**磁盘事实**分类：先看有没有祖先是文件。
            blocked_by = next((ancestor for ancestor in target.parents
                               if ancestor.exists() and not ancestor.is_dir()), None)
            if blocked_by is not None:
                raise StartupFailure(
                    "WORKSPACE_UNAVAILABLE",
                    f"工作区路径被文件挡住：{blocked_by} 不是目录（{type(exc).__name__}: {exc}）",
                ) from exc
            raise StartupFailure(
                "WORKSPACE_UNWRITABLE",
                f"无法创建实例目录 {target}：{type(exc).__name__}: {exc}",
            ) from exc
        if not _is_writable(target):
            raise StartupFailure(
                "WORKSPACE_UNWRITABLE", f"实例目录不可写：{target}"
            )
    # 环境变量必须由这里说了算：产品侧运行时读的就是这两个键
    os.environ["HCIS_APP_CONFIG_DIR"] = str(config_dir)
    os.environ["HCIS_WORKSPACE_ROOT"] = str(workspace)
    return {"runtime": runtime, "config_dir": config_dir, "workspace": workspace}


def backend_root(res: Path) -> Path:
    return res if getattr(sys, "frozen", False) else res / "hcis" / "backend"


def ui_root(res: Path) -> Path:
    packed = res / "ui"
    return packed if packed.is_dir() else res / "histora-instrument" / "dist"


def free_port(preferred: int) -> int:
    for port in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", port))
                return int(s.getsockname()[1])
            except OSError:
                continue
    raise RuntimeError("NO_FREE_PORT")


def ensure_workspace(root: Path, plan: dict) -> dict:
    """按 `decide_workspace` 的决定行动。这里**没有**"没工作区就建一个"的分支。

    - refuse：上抛具名码，由窗口如实显示（DECISION A）。
    - kept / attach：只让运行时去解析或接管已经存在的工作区，不创建。
    - create：只有"显式给了根"或"出厂首跑、指针里没有任何身份"才走到这里。
    """
    from hcis.storage.runtime import StorageUnavailableError, get_runtime

    if plan["action"] == "refuse":
        raise StartupFailure(plan["code"], refusal_detail(plan))
    rt = get_runtime(reload=True)
    status = rt.status()
    state = status.get("state")
    if state in ("READY", "READY_FOR_INITIALIZATION"):
        return {"action": "kept", "workspace_id": status.get("workspace_id"), "state": state,
                "reason": plan["reason"], "root_source": plan["root_source"]}
    if plan["action"] == "create":
        resolved = rt.initialize(str(root))
        return {"action": "created", "workspace_id": resolved.workspace_id,
                "state": resolved.state, "reason": plan["reason"],
                "consent": plan.get("consent"), "root_source": plan["root_source"]}
    if (root / WORKSPACE_FILE).exists():
        try:
            rt.locate_existing(str(root))
            located = rt.status()
            if located.get("state") not in ("READY", "READY_FOR_INITIALIZATION"):
                # 接管没接上就是没接上，不许退回去"新建一个"。
                # 原因要说产品侧真实解析到的状态：这里以前挂的是 MARKER_MISSING，
                # 于是"身份对不上号"会被显示成"标记不见了"——一句把人引向错方向的中文。
                state = located.get("state") or "LOCATE_NOT_READY"
                raise StartupFailure(
                    "WORKSPACE_IDENTITY_MISMATCH" if state == "IDENTITY_MISMATCH"
                    else "WORKSPACE_CONFIGURED_ROOT_UNAVAILABLE",
                    refusal_detail(_refusal(
                        "WORKSPACE_IDENTITY_MISMATCH" if state == "IDENTITY_MISMATCH"
                        else "WORKSPACE_CONFIGURED_ROOT_UNAVAILABLE",
                        "MARKER_ID_DIFFERS_FROM_POINTER" if state == "IDENTITY_MISMATCH"
                        else "LOCATE_NOT_READY",
                        configured_root=str(root), effective_root=str(root),
                        configured_workspace_id=plan.get("workspace_id"),
                        marker_error=f"产品侧解析到的状态是 {state}")))
            return {"action": "located", "workspace_id": located.get("workspace_id"),
                    "state": located.get("state"), "reason": plan["reason"],
                    "root_source": plan["root_source"]}
        except StorageUnavailableError as exc:
            raise StartupFailure("WORKSPACE_MARKER_CORRUPT",
                                 f"定位已有工作区失败：{exc}") from exc
    raise StartupFailure("WORKSPACE_CONFIGURED_ROOT_UNAVAILABLE",
                         refusal_detail(_refusal("WORKSPACE_CONFIGURED_ROOT_UNAVAILABLE",
                                                 "MARKER_MISSING", configured_root=str(root),
                                                 effective_root=str(root))))


# ------------------------------------------------------- DECISION C：兼容性预检
# Owner PRIORITY 1（2026-10-22）：正常启动**不许**悄悄改一个不兼容的 RC0 库。
# 三条硬要求写在下面：跑在任何可写后端初始化之前、只读且自证没有改字节、四态分得开。
SCHEMA_COMPATIBLE = "COMPATIBLE"
SCHEMA_LEGACY = "LEGACY_MIGRATION_REQUIRED"
SCHEMA_UNKNOWN = "UNKNOWN_FUTURE_SCHEMA"
SCHEMA_CORRUPT = "UNAVAILABLE_OR_CORRUPT"
SCHEMA_WAL = "WAL_RECOVERY_REQUIRED"
SCHEMA_EXPECTATION_UNREADABLE = "PRODUCT_EXPECTATION_UNREADABLE"

# 不是产品形状、但部署里合法存在的簿记表：算"多出来的表"会把人误判成未来版本。
# 允许清单是**点名**的，并且原样印进读数里，不静默吞掉。
SCHEMA_EXTRA_IGNORED = ("alembic_version", "sqlite_stat1")

# SQLite FTS5 虚拟表会自动带出这五张影表；它们不是"未来版本的表"，是产品自己
# 每次建索引都会生成的东西。名字由 FTS5 规定，表名由产品代码给出（见下），不手抄。
FTS5_SHADOW_SUFFIXES = ("config", "content", "data", "docsize", "idx")


def product_created_extras() -> dict:
    """产品自己会建、但不在 SQLAlchemy 元数据里的表 —— 名字从产品码 import 出来。

    这一层是**允许清单**，不是**要求清单**：FTS5 模块缺失时产品会退化成 SQL LIKE
    并且不建这些表（`ensure_fts` 返回 SQL_FALLBACK），所以把它们算进"必须有"会造出
    另一头的假红。导不出来就报不可读 —— 认不出自己的影子比认错别人的表更危险。
    """
    try:
        from hcis.derived.fts import FTS_TABLE
    except Exception as exc:  # noqa: BLE001 - 派生不出允许清单就是 fail-closed 的理由
        return {"readable": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    if not isinstance(FTS_TABLE, str) or not FTS_TABLE.strip():
        return {"readable": False, "error": "FTS_TABLE 不是一个可用表名：%r" % (FTS_TABLE,)}
    return {"readable": True, "table": FTS_TABLE,
            "names": [FTS_TABLE] + ["%s_%s" % (FTS_TABLE, suffix)
                                    for suffix in FTS5_SHADOW_SUFFIXES]}


def product_schema_expectation() -> dict:
    """产品自己认为应该有哪些表/列 —— 从封板树的 SQLAlchemy 元数据派生，不手抄清单。

    只 import，不建引擎、不碰任何库文件。读不到期望值就如实报不可读，
    绝不拿"目标库现在长什么样"当期望（那会让任何库都判成兼容）。
    """
    try:
        from hcis.core.db import LockedBase
        from hcis.domain import models  # 导入即把全部映射登记进 metadata
    except Exception as exc:  # noqa: BLE001 - 期望读不到是拒绝理由，不是继续的理由
        return {"readable": False, "error": "%s: %s" % (type(exc).__name__, exc)}
    if not getattr(models, "Source", None) or not LockedBase.metadata.tables:
        return {"readable": False, "error": "元数据里没有 Source 或表集合为空"}
    extras = product_created_extras()
    if extras.get("readable") is not True:
        return {"readable": False,
                "error": "产品自己的派生层表名读不出来：%s" % extras.get("error")}
    return {"readable": True,
            "tables": {name: sorted(column.name for column in table.columns)
                       for name, table in LockedBase.metadata.tables.items()},
            "product_created_extras": extras}


def _file_state(path: Path) -> dict:
    import hashlib

    if not path.is_file():
        return {"present": False}
    row = {"present": True, "size": None, "sha256": None}
    try:
        row["size"] = path.stat().st_size
        blob = path.read_bytes()
    except OSError as exc:
        # 另一个进程持着这个库的时候，Windows 会让这一下 read 失败。实测到的形状要说清：
        # CPython 在这里给的是 PermissionError(errno 13)，`winerror` 是 None ——
        # 所以**不能**拿 WinError 33 当判据（那样这一支永远走不到，第七轮就是这么崩的）。
        # 能区分的是"选择性读不出"：字节锁是**按文件**的（库读得出、-wal 或 -shm 读不出），
        # ACL/只读是**按目录整棵**的（三个一起读不出）。wal_gate 就按这个分派状态。
        # winerror / lock_violation 仍然照实记下当证据，只是不作为分类依据。
        row["unreadable"] = "%s:%s" % (type(exc).__name__, exc)
        row["winerror"] = getattr(exc, "winerror", None)
        row["lock_violation"] = getattr(exc, "winerror", None) == 33
        return row
    row["sha256"] = hashlib.sha256(blob).hexdigest()
    return row


def _read_only_connection(db_path: Path):
    """只读、且**不产生任何写**的打开方式。

    WAL 库在只读模式下若缺 `-shm` 需要新建共享内存文件 —— 那就已经是写盘了，
    而且会触发恢复。所以这里先按旁证（`-wal` 是否非空）决定能不能安全地只读打开：
    非空 WAL 一律不碰，报 WAL_RECOVERY_REQUIRED。空 `-wal` 与没有 `-wal` 才用
    `immutable=1` 打开（SQLite 因此完全不创建/使用 `-shm`）。
    """
    import sqlite3

    wal = Path(str(db_path) + "-wal")
    shm = Path(str(db_path) + "-shm")
    if wal.is_file() and wal.stat().st_size > 0:
        return None, {"reason": "WAL_NON_EMPTY", "wal_size": wal.stat().st_size}
    uri = "file:" + str(db_path).replace("\\", "/") + "?mode=ro&immutable=1"
    try:
        return sqlite3.connect(uri, uri=True, timeout=5), None
    except sqlite3.Error as exc:
        return None, {"reason": "OPEN_FAILED", "error": str(exc)}


def inspect_database(db_path: Path) -> dict:
    """读出现有表/列/元数据；不做任何写入。返回 None 类结果时带具名原因。"""
    import sqlite3

    con, failure = _read_only_connection(db_path)
    if con is None:
        return {"readable": False, **(failure or {})}
    tables: dict[str, list[str]] = {}
    meta: dict[str, str] = {}
    integrity = None
    try:
        try:
            integrity = con.execute("PRAGMA integrity_check").fetchone()[0]
        except sqlite3.Error as exc:
            integrity = "INTEGRITY_CHECK_FAILED:%s" % exc
        names = [row[0] for row in con.execute(
            "SELECT name FROM sqlite_master WHERE type='table' "
            "AND name NOT LIKE 'sqlite_%'").fetchall()]
        for name in names:
            tables[name] = sorted(str(row[1]) for row in con.execute(
                'PRAGMA table_info("%s")' % name).fetchall())
        if "hcis_meta" in tables:
            for key, value in con.execute("SELECT key, value FROM hcis_meta").fetchall():
                meta[str(key)] = str(value)
    except sqlite3.Error as exc:
        return {"readable": False, "reason": "QUERY_FAILED", "error": str(exc)}
    finally:
        con.close()
    return {"readable": True, "integrity": integrity, "tables": tables, "meta": meta}


def classify_schema(observed: dict, expected: dict) -> dict:
    """四态分开：兼容 / 需要迁移的 RC0 旧库 / 认不出的未来库 / 读不出或坏了。

    判据是**集合相等**，不是"有没有我认识的表"：少表少列 ⇒ 旧库要迁移；
    多表（除去点名的簿记表）⇒ 未来版本；两边都对得上 ⇒ 兼容。
    """
    if not expected.get("readable"):
        return {"classification": SCHEMA_EXPECTATION_UNREADABLE,
                "missing_tables": [], "missing_columns": {}, "extra_tables": [],
                "detail": "产品自己的期望元数据读不出来：%s"
                          % expected.get("error")}
    if not observed.get("readable"):
        return {"classification": SCHEMA_WAL if observed.get("reason") == "WAL_NON_EMPTY"
                else SCHEMA_CORRUPT,
                "missing_tables": [], "missing_columns": {}, "extra_tables": [],
                "detail": ("库带着非空 -wal（大小 %s），只读预检必须不碰它"
                           % observed.get("wal_size")
                           if observed.get("reason") == "WAL_NON_EMPTY"
                           else "库读不出来：%s" % (observed.get("reason") or observed))}
    want, have = expected["tables"], observed["tables"]
    allowed_extra = dict.fromkeys(list(SCHEMA_EXTRA_IGNORED)
                                  + list((expected.get("product_created_extras")
                                          or {}).get("names", [])))
    missing_tables = sorted(set(want) - set(have))
    missing_columns = {table: sorted(set(columns) - set(have[table]))
                       for table, columns in want.items()
                       if table in have and set(columns) - set(have[table])}
    ignored = sorted(set(have) - set(want) - set(allowed_extra))
    extra_tables = sorted(set(have) - set(want))
    verdict = {
        "missing_tables": missing_tables, "missing_columns": missing_columns,
        "extra_tables": extra_tables, "ignored_extra_tables": [
            table for table in extra_tables if table in allowed_extra],
        "allowed_extra_names": sorted(allowed_extra),
        "integrity": observed.get("integrity"), "meta": observed.get("meta"),
        "tables_observed": len(have), "tables_expected": len(want)}
    if observed.get("integrity") not in ("ok", None):
        verdict["classification"] = SCHEMA_CORRUPT
    elif missing_tables or missing_columns:
        verdict["classification"] = SCHEMA_LEGACY
    elif ignored:
        verdict["classification"] = SCHEMA_UNKNOWN
    else:
        verdict["classification"] = SCHEMA_COMPATIBLE
    return verdict


def recorded_database_path(workspace_dir: Path, marker: dict) -> tuple[Path | None, str]:
    """库在哪儿 —— 只用 marker 记下的那条，规则与产品侧 `component_map` 一致。

    这里**不许**调 `get_runtime().resolve()`：resolve 会走 `verify()`，
    而 verify 用 `mode=ro`（没有 immutable）打开库，在 WAL 库里会建出 -shm。
    预检要"改之前先看"，就只能读记录，不能借产品的手先把库打开。
    """
    recorded = (marker or {}).get("database_relative_or_absolute_path")
    if recorded:
        return Path(str(recorded)).expanduser(), "marker 记的这条路径"
    default = first_run_database_path(workspace_dir)
    return default, "marker 没记库路径，用产品侧同一句默认（root/database/hcis.db）"


def preflight_workspace(db_path: Path | None, marker: dict | None = None) -> dict:
    """在可写后端初始化**之前**跑完；返回分类、字节未变证明与中文说明。

    "库文件不在"分两种，不能都算首跑：marker 里带 `database_created_at` 说明这份工作区
    曾经真有过库，现在文件不见了 —— 那是缺失/损坏态，必须拒启动，绝不能当成
    "还没有库，建一个空的正好"。（产品侧 `workspace.verify` 早就把这两种分开了：
    `MISSING_AFTER_CREATION` vs `NOT_YET_CREATED`；预检必须用同一个语义。）
    """
    marker = marker or {}
    if db_path is None or not Path(db_path).is_file():
        if marker.get("database_created_at"):
            return {"classification": SCHEMA_CORRUPT, "reason": "DATABASE_FILE_MISSING_AFTER_CREATION",
                    "unchanged": True, "database": str(db_path),
                    "detail_cn": "这份工作区曾经有过数据库（marker 记着 database_created_at），"
                                 "但现在库文件不在了。当前版本不会新建一个空库顶替它，"
                                 "也不会改动 marker 或配置；请找回原库（备份或原磁盘）。"}
        return {"classification": SCHEMA_COMPATIBLE, "reason": "NO_DATABASE_YET",
                "unchanged": True, "database": str(db_path),
                "detail": "新建工作区还没有数据库，首启建库是合法下一步。"}
    db_path = Path(db_path)
    sidecars = {"db": _file_state(db_path), "wal": _file_state(Path(str(db_path) + "-wal")),
                "shm": _file_state(Path(str(db_path) + "-shm"))}
    observed = inspect_database(db_path)
    verdict = classify_schema(observed, product_schema_expectation())
    after = {"db": _file_state(db_path), "wal": _file_state(Path(str(db_path) + "-wal")),
             "shm": _file_state(Path(str(db_path) + "-shm"))}
    verdict["unchanged"] = sidecars == after
    verdict["bytes_before"] = sidecars
    verdict["bytes_after"] = after
    verdict["database"] = str(db_path)
    if verdict["classification"] == SCHEMA_COMPATIBLE:
        verdict["detail_cn"] = ""
    elif verdict["classification"] == SCHEMA_LEGACY:
        verdict["detail_cn"] = (
            "这是一个旧版（RC0）工作区库，需要一次显式授权的迁移才能被当前版本使用。"
            "缺少的表：%s；缺少的列：%s。本次启动**没有**添加任何表或列、**没有**改写数据库、"
            "也**没有**另建工作区或新数据库；原库字节未变（见下方 SHA256）。"
            "迁移需要你明确决定后再执行 —— 我们不会在你的程序正常启动里顺手改你的库。"
            % (verdict["missing_tables"] or "无", verdict["missing_columns"] or "无"))
    elif verdict["classification"] == SCHEMA_UNKNOWN:
        verdict["detail_cn"] = (
            "这个工作区库里有当前版本认不出的表：%s。它可能来自更新的版本；"
            "当前版本拒绝在猜不出结构的情况下打开它，也不会降级改写它。"
            % verdict["extra_tables"])
    elif verdict["classification"] == SCHEMA_WAL:
        verdict["detail_cn"] = "数据库带有未合并的 WAL 日志，只读预检无法在不写盘的前提下完成。"
    else:
        verdict["detail_cn"] = "数据库读不出来或完整性检查没通过：%s" % verdict.get("detail")
    return verdict


PREFLIGHT_CODES = {SCHEMA_LEGACY: "WORKSPACE_SCHEMA_MIGRATION_REQUIRED",
                   SCHEMA_UNKNOWN: "WORKSPACE_SCHEMA_UNSUPPORTED",
                   SCHEMA_CORRUPT: "WORKSPACE_SCHEMA_UNSUPPORTED",
                   SCHEMA_WAL: RECOVERY_CODE,
                   SCHEMA_EXPECTATION_UNREADABLE: "WORKSPACE_SCHEMA_UNSUPPORTED"}


# ------------------------------------------------- RC1-D13-29：WAL 恢复（PHASE 1）
# Owner 的两条底线写在这里：① 恢复只在用户显式选择「恢复数据库并继续」之后才开始；
# ② 非空 WAL 不等于库损坏。检测阶段全程只读、**不开库** —— 用 mode=ro 打开一个
# WAL 库就会创建 -shm 并可能触发恢复，那已经是动手段，不能拿来当"我没动"的证据。
WAL_NO_PENDING = "DATABASE_NO_WAL_PENDING"
WAL_IN_USE = "DATABASE_IN_USE"
WAL_RECOVERY_REQUIRED = "DATABASE_WAL_RECOVERY_REQUIRED"
WAL_RECOVERY_UNSAFE = "DATABASE_RECOVERY_UNSAFE"
WAL_RECOVERY_FAILED = "DATABASE_RECOVERY_FAILED"
WAL_RECOVERY_COMPLETE = "DATABASE_RECOVERY_COMPLETE"
# 五态各自一张码（PHASE 1 要的就是"能区分"）。把 UNSAFE 折成 FAILED 会让人以为
# "恢复试过了没成"，而它其实是"还没动手就不能动"——这两种结局对用户的处置完全不同。
CODE_FOR_STATE = {
    WAL_IN_USE: "WORKSPACE_DATABASE_IN_USE",
    WAL_RECOVERY_REQUIRED: RECOVERY_CODE,
    WAL_RECOVERY_UNSAFE: "WORKSPACE_WAL_RECOVERY_UNSAFE",
    WAL_RECOVERY_FAILED: "WORKSPACE_WAL_RECOVERY_FAILED",
}
WAL_STATES = (WAL_NO_PENDING, WAL_IN_USE, WAL_RECOVERY_REQUIRED, WAL_RECOVERY_UNSAFE,
              WAL_RECOVERY_FAILED, WAL_RECOVERY_COMPLETE)

RECOVERY_TITLE_CN = "检测到上次未完成的数据库会话"
RECOVERY_EXPLANATION_CN = "史鉴检测到尚未合并的数据库日志。为保护研究数据，需要先完成安全恢复。"
RECOVERY_ACTIONS_CN = ("恢复数据库并继续", "查看详情", "取消")
# 恢复前后要比的"研究身份"计数：这些是产品的账，不是日志条数。
RECOVERY_CENSUS_TABLES = ("sources", "source_versions", "content_blobs",
                          "content_blob_locations", "claims", "evidence", "observations",
                          "research_runs", "hcis_meta")


def process_snapshot() -> dict:
    """本机进程的 (pid, name, command_line) 快照。

    只用来回答"除了我这个实例，还有别的过程在碰这份库吗"。
    拿不到快照 = **未知**，调用方必须 fail closed，不许把"查询失败"当成"没有别人"。
    """
    import subprocess

    script = ("Get-CimInstance Win32_Process | Select-Object ProcessId,Name,CommandLine "
              "| ConvertTo-Json -Compress")
    try:
        done = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script],
                              capture_output=True, text=True, timeout=60)
    except Exception as exc:  # noqa: BLE001 - 查不到就是查不到，交给调用方 fail closed
        return {"readable": False, "reason": "%s: %s" % (type(exc).__name__, exc), "rows": []}
    if done.returncode != 0:
        return {"readable": False, "reason": "powershell 退出码 %s：%s"
                % (done.returncode, (done.stderr or "").strip()[:200]), "rows": []}
    text = (done.stdout or "").strip()
    if not text:
        return {"readable": False, "reason": "进程快照为空", "rows": []}
    try:
        loaded = json.loads(text)
    except ValueError as exc:
        return {"readable": False, "reason": "进程快照不是合法 JSON：%s" % exc, "rows": []}
    rows = loaded if isinstance(loaded, list) else [loaded]
    return {"readable": True, "rows": [
        {"pid": int(row.get("ProcessId") or 0), "name": row.get("Name") or "",
         "command_line": row.get("CommandLine") or ""} for row in rows if row]}


def live_instances(instance_dir: Path, workspace_root: str, http_probe=None) -> dict:
    """本产品的实例目录里，还**活着并且在服务同一个工作区**的实例。

    见证是 /health 真的应答（端口文件可能是上一次被强杀留下的尸体）；
    也要求端口文件里的 workspace 与本次要打开的工作区一致，否则那是别的库的服务者。
    """
    import urllib.error
    import urllib.request

    probe = http_probe or (lambda port: _http_health(port, 2.5))
    entries = []
    if instance_dir.is_dir():
        for path in sorted(instance_dir.rglob("*.json")):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                continue
            if not isinstance(payload, dict) or payload.get("schema") != PORT_FILE_SCHEMA:
                continue
            raw_port = payload.get("port")
            if not raw_port:
                continue
            try:
                port = int(raw_port)
            except (TypeError, ValueError):
                # 端口文件形状对但端口读不成整数：这是一条要说的读数，不是"没有实例"。
                entries.append((path, payload, None))
                continue
            entries.append((path, payload, port))
    probed = [entry for entry in entries if entry[2] is not None]
    if probed:
        # 实例目录里会积压被强杀那几轮留下的端口文件；本机实测连一个已关闭的回环端口
        # 不是立刻拒绝，而是挂满超时（每次约 2 秒）。串行探测于是要付"文件数 × 2 秒"，
        # 恢复在窗口的端口预算内根本交不出端口文件（RC1-D13-29 实测 52 秒被判超时）。
        # 并发只改等待方式，不改判定：仍然只有 /health 真应答才算这个工作区有人服务。
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=min(32, len(probed))) as pool:
            healths = list(pool.map(lambda entry: probe(entry[2]), probed))
        by_path = {entry[0]: health for entry, health in zip(probed, healths)}
    else:
        by_path = {}
    found, checked = [], []
    for path, payload, port in entries:
        if port is None:
            checked.append({"file": str(path), "port": payload.get("port"),
                            "status": "PORT_UNPARSEABLE"})
            continue
        same_workspace = str(payload.get("workspace") or "") == str(workspace_root)
        health = by_path[path]
        row = {"file": str(path), "port": port, "pid": payload.get("pid"),
               "workspace": payload.get("workspace"),
               "same_workspace": same_workspace, "live": health.get("status") == 200,
               "health": health}
        checked.append(row)
        if same_workspace and row["live"]:
            found.append(row)
    return {"checked": checked, "serving_this_workspace": found}


def _http_health(port: int, timeout: float = 2.5) -> dict:
    import urllib.error
    import urllib.request

    try:
        with urllib.request.urlopen("http://127.0.0.1:%d/health" % port,
                                    timeout=timeout) as response:
            return {"status": response.status,
                    "body": response.read(200).decode("utf-8", "replace")}
    except urllib.error.HTTPError as exc:
        return {"status": exc.code}
    except Exception as exc:  # noqa: BLE001 - 连不上就是没活着，如实记
        return {"status": None, "transport_error": "%s: %s" % (type(exc).__name__, exc)}


def foreign_holders(db_path: Path | None, workspace_root: Path, snapshot: dict) -> dict:
    """命令行里出现这份库 / 它的 WAL / 工作区根，又不是我自己的进程。

    这不是"证明绝对没有连接"的手段（Windows 上打不开句柄表就说明不了），
    它只提供**阳性证据**：查到一个就说 IN_USE；查不到只说明这条没证据。
    所以判定必须同时要求 `snapshot.readable` —— 查询失败一律 UNSAFE，不许当"干净"。
    """
    if not snapshot.get("readable"):
        return {"proven": False, "reason": snapshot.get("reason") or "进程快照不可读",
                "holders": []}
    needles = [str(db_path)] if db_path else []
    if db_path:
        needles += [str(db_path) + "-wal", str(db_path) + "-shm"]
    needles += [str(workspace_root)]
    me = {os.getpid(), parent_process_id()}
    holders = [row for row in snapshot.get("rows", [])
               if row["pid"] not in me
               and any(needle and needle in (row.get("command_line") or "") for needle in needles)]
    return {"proven": True, "reason": None, "holders": holders,
            "own_pids_excluded": sorted(me), "needles": needles}


def inspect_wal(db_path: Path) -> dict:
    """只读解析 WAL 的头与帧边界，回答"这份日志里到底还有没有有效的已提交帧"。

    为什么要这一步：SQLite 对认不出的帧的处理是**忽略**（校验和/盐值不对就当没写过）。
    如果一份非空 WAL 里一个有效提交帧都没有，那"恢复成功"就意味着静默丢掉它声称带着的
    东西 —— 那是 Owner 说的"不许把非空 WAL 当损坏证据"的反面：真坏了的必须明着失败。
    只读文件头，不开库、不写任何东西。
    """
    wal = Path(str(db_path) + "-wal")
    if not wal.is_file():
        return {"present": False, "usable": False, "reason": "NO_WAL_FILE"}
    try:
        blob = wal.read_bytes()
    except OSError as exc:
        # 侧车在两次读之间被别人锁住（并发写者进场）是可发生的，不是不可能：
        # 这里也必须**报一个状态**回去，不能让 traceback 顶穿 _serve。
        return {"present": True, "usable": False, "size": None,
                "reason": "WAL_UNREADABLE_DURING_INSPECTION:%s:%s"
                          % (type(exc).__name__, getattr(exc, "winerror", None))}
    out = {"present": True, "size": len(blob)}
    if len(blob) < 32:
        return {**out, "usable": False, "reason": "WAL_HEADER_TOO_SHORT"}
    magic = int.from_bytes(blob[0:4], "big")
    if magic not in (0x377F0682, 0x377F0683):
        return {**out, "usable": False, "reason": "WAL_MAGIC_UNRECOGNISED", "magic": hex(magic)}
    # WAL 头与帧头的整数字段一律大端；magic 的低位只决定**校验和**的字节序，
    # 这里不重算校验和。曾经按 magic 把整张表当小端读，page_size 就变成 1048576，
    # 一份好日志被说成"不可能"，四条腿一起红 —— 字节序要照着格式读，不要猜。
    order = "big"
    page_size = int.from_bytes(blob[8:12], order)
    salts = blob[16:24]
    out.update({"page_size": page_size, "checkpoint_sequence": int.from_bytes(
        blob[12:16], order)})
    if page_size < 512 or page_size > 65536 or (page_size & (page_size - 1)) != 0:
        return {**out, "usable": False, "reason": "WAL_PAGE_SIZE_IMPOSSIBLE"}
    frames, commits, offset, torn_tail = 0, 0, 32, False
    while offset + 24 + page_size <= len(blob):
        frame_salt = blob[offset + 8:offset + 16]
        if frame_salt != salts:
            torn_tail = True          # 盐值变了：这是被截断/被别代覆盖的尾部
            break
        if int.from_bytes(blob[offset + 4:offset + 8], order) > 0:
            commits += 1
        frames += 1
        offset += 24 + page_size
    out.update({"complete_frames": frames, "commit_frames": commits,
                "bytes_after_last_complete_frame": len(blob) - offset,
                "torn_or_foreign_tail": torn_tail})
    if commits == 0:
        return {**out, "usable": False,
                "reason": "WAL_HAS_NO_VALID_COMMITTED_FRAMES" if not torn_tail
                else "WAL_TRUNCATED_OR_REWRITTEN"}
    return {**out, "usable": True, "reason": None}


def wal_gate(db_path: Path | None, workspace_root: Path, instance_dir: Path,
             probes: dict | None = None) -> dict:
    """PHASE 1 的五态判定（只读、不开库、不删不改）。未知一律 fail closed。"""
    probes = probes or {}
    sidecars = {"database": _file_state(db_path) if db_path else {"present": False},
                "wal": _file_state(Path(str(db_path) + "-wal")) if db_path else {"present": False},
                "shm": _file_state(Path(str(db_path) + "-shm")) if db_path else {"present": False}}
    base = {"database": str(db_path) if db_path else None, "sidecars": sidecars}
    # 读不出侧车文件本身就是证据，不是异常：上一版这里什么都不接，wal_gate 带着 traceback
    # 退出，窗口里既没有具名码也没有回滚说明（第七轮 R 例实测到的就是这个）。
    # 分类按**实测到的形状**来，不按 errno 猜（那条路在 CPython 这里是死的）：
    #   库本身读得出、但 -wal 或 -shm 读不出 ⇒ 有人**按文件**持着它们（字节锁、wal-index），
    #     这正是 PHASE 1 要区分的"另一个进程可能正在用这个库" ⇒ DATABASE_IN_USE；
    #   连库都读不出 ⇒ 分不出是锁还是整棵树不可访问，不足以说"有人在用"，但也不能盲目恢复
    #     ⇒ DATABASE_RECOVERY_UNSAFE。两支都不写、不删、不开库。
    unreadable = sorted(name for name, row in sidecars.items() if row.get("unreadable"))
    if unreadable:
        database_readable = not sidecars["database"].get("unreadable")
        locked = [name for name in unreadable if name != "database"] if database_readable else []
        if database_readable and locked:
            return {**base, "state": WAL_IN_USE,
                    "reason": "DATABASE_FILES_LOCKED_BY_ANOTHER_PROCESS:%s" % ",".join(locked),
                    "evidence": {"locked": locked, "unreadable": unreadable,
                                 "database_readable": True,
                                 "lock_violations": sorted(
                                     name for name, row in sidecars.items()
                                     if row.get("lock_violation"))}}
        return {**base, "state": WAL_RECOVERY_UNSAFE,
                "reason": "SIDECAR_STATE_UNREADABLE:%s" % ",".join(unreadable),
                "evidence": {"locked": [], "unreadable": unreadable,
                             "database_readable": database_readable,
                             "lock_violations": sorted(
                                 name for name, row in sidecars.items()
                                 if row.get("lock_violation"))}}
    wal = sidecars["wal"]
    if not wal.get("present") or not wal.get("size"):
        return {**base, "state": WAL_NO_PENDING,
                "reason": "NO_PENDING_WAL",
                "evidence": {"wal_present": bool(wal.get("present")),
                             "wal_size": wal.get("size") or 0}}
    structure = inspect_wal(db_path)
    if structure.get("usable") is not True:
        # 日志本身就不完整/没有有效提交帧：这不是"上次没收尾"，是不能盲目恢复的形状。
        return {**base, "state": WAL_RECOVERY_UNSAFE,
                "reason": structure.get("reason") or "WAL_STRUCTURE_UNUSABLE",
                "wal_inspection": structure,
                "evidence": {"would_have_written": False}}
    holders = probes.get("holders") or foreign_holders(
        db_path, workspace_root, probes.get("snapshot") or process_snapshot())
    if holders.get("proven") is not True:
        return {**base, "state": WAL_RECOVERY_UNSAFE,
                "reason": "CONTENTION_UNKNOWN",
                "wal_inspection": structure,
                "evidence": {"holders": holders,
                             "note": "查不到进程快照时不认定没有人用库：非空 WAL + 无法排除"
                                     "并发 ⇒ 不动手"}}
    if holders.get("holders"):
        return {**base, "state": WAL_IN_USE, "reason": "FOREIGN_PROCESS_REFERENCES_PATH",
                "wal_inspection": structure,
                "evidence": {"holders": holders.get("holders", [])[:6]}}
    serving = probes.get("live") or live_instances(instance_dir, str(workspace_root))
    if serving.get("serving_this_workspace"):
        return {**base, "state": WAL_IN_USE, "reason": "LIVE_INSTANCE_SERVES_THIS_WORKSPACE",
                "wal_inspection": structure,
                "evidence": {"instances": serving["serving_this_workspace"][:3]}}
    return {**base, "state": WAL_RECOVERY_REQUIRED, "reason": "WAL_PENDING_NO_WRITER_PROVEN",
            "wal_inspection": structure,
            "evidence": {"holders": holders.get("holders", []),
                         "live_instances_checked": len(serving.get("checked") or []),
                         "wal_size": wal.get("size"),
                         "commit_frames": structure.get("commit_frames"),
                         "note": "并发排除的两条证据：进程命令行里没有碰这份库的别的过程；"
                                 "本产品的实例目录里没有还活着并在服务这个工作区的实例。"
                                 "句柄表在 Windows 上读不到，所以这是阳性证据而不是绝对证明。"}}


def _copy_streamed(source: Path, destination: Path) -> dict:
    """流式复制并两端各算一次 SHA256；字节不等就报错，不写"复制完成"。"""
    import hashlib

    destination.parent.mkdir(parents=True, exist_ok=True)
    reading, writing = hashlib.sha256(), hashlib.sha256()
    with source.open("rb") as src, destination.open("wb") as dst:
        for chunk in iter(lambda: src.read(1 << 20), b""):
            reading.update(chunk)
            writing.update(chunk)
            dst.write(chunk)
        dst.flush()
        os.fsync(dst.fileno())
    written = hashlib.sha256(destination.read_bytes()).hexdigest()
    return {"source": str(source), "destination": str(destination),
            "source_sha256": reading.hexdigest(), "written_sha256": written,
            "size": destination.stat().st_size,
            "verified": reading.hexdigest() == written}


def _census_on(connection) -> dict:
    """在**已经打开的那条连接上**点算研究身份与关键表行数。

    恢复前的库带着未合并 WAL，只有 SQLite 自己（含 WAL 视图）看得到已提交记录，
    所以这里必须在产品支持的方式下数，不用 immutable 读绕过 WAL。
    """
    import sqlite3

    tables, meta = {}, {}
    names = {str(row[0]) for row in connection.execute(
        "SELECT name FROM sqlite_master WHERE type='table'")}
    for name in RECOVERY_CENSUS_TABLES:
        if name in names:
            try:
                tables[name] = int(connection.execute('SELECT COUNT(*) FROM "%s"' % name)
                                   .fetchone()[0])
            except sqlite3.Error as exc:
                tables[name] = "COUNT_FAILED:%s" % exc
    if "hcis_meta" in names:
        try:
            meta = {str(row[0]): str(row[1]) for row in
                    connection.execute("SELECT key, value FROM hcis_meta")}
        except sqlite3.Error:
            meta = {}
    return {"tables": tables, "workspace_id_in_database": meta.get("workspace_id"),
            "schema_version_in_database": meta.get("schema_version")}


def _checkpoint_and_read_results(connection, mode: str = "TRUNCATE") -> dict:
    """跑 SQLite 支持的检查点，并把它的**三个结果列**读回来。

    「返回了个看起来成功的状态」不算数：busy 非 0 或 log>checkpointed 就是没收尾完，
    必须当失败。这里也绝不手工删/截断 WAL 文件。
    """
    import sqlite3

    try:
        row = connection.execute("PRAGMA wal_checkpoint(%s)" % mode).fetchone()
    except sqlite3.Error as exc:
        return {"executed": False, "error": str(exc), "complete": False}
    values = [None if item is None else int(item) for item in (row or (None, None, None))]
    busy, log, checkpointed = (values + [None, None, None])[:3]
    return {"executed": True, "mode": mode, "busy": busy, "log_frames": log,
            "checkpointed_frames": checkpointed,
            "complete": busy == 0 and log is not None and checkpointed is not None
            and log <= checkpointed}


def recover_wal(db_path: Path, workspace_root: Path, instance_dir: Path, marker: dict,
                probes: dict | None = None) -> dict:
    """PHASE 3 的安全恢复：先验副本，再激活真库，全程留可核对的回滚证据。

    顺序不是装饰：所有可能失败的判断（完整性、检查点真的收尾、提交记录还在、
    工作区身份没变）都在**副本**上过一遍，只有全绿才去碰唯一的原件；
    任何一步失败就从快照还原并停住。恢复用 SQLite 自己的机制（打开时重放 +
    受支持的检查点），不删 WAL、不覆盖唯一原件。
    """
    import shutil
    import sqlite3

    stamp = time.strftime("%Y%m%dT%H%M%S", time.gmtime())
    working = Path(instance_dir) / ("wal-recovery-" + stamp)
    gate = wal_gate(db_path, workspace_root, instance_dir, probes)
    out = {"state": gate["state"], "gate": gate, "performed": False,
           "rollback_dir": str(working), "requested_database": str(db_path)}
    if gate["state"] != WAL_RECOVERY_REQUIRED:
        # 状态与**理由**都要往上带：只报状态不报理由，看信封的人分不清是并发、结构坏了
        # 还是压根没有待合并日志。
        out["refused_before_any_write"] = True
        out["reason"] = gate.get("reason")
        return out
    structure = gate.get("wal_inspection") or inspect_wal(db_path)
    out["wal_inspection"] = structure
    if structure.get("usable") is not True:
        # 日志自己就不完整 ⇒ 动手就会静默丢掉它声称带着的东西。写任何东西之前就拒掉。
        out.update(state=WAL_RECOVERY_UNSAFE,
                   reason=structure.get("reason") or "WAL_STRUCTURE_UNUSABLE",
                   refused_before_any_write=True, changed_the_active_database=False)
        return out
    sidecars = gate["sidecars"]
    needed = int((sidecars["database"].get("size") or 0) * 2
                 + (sidecars["wal"].get("size") or 0) * 2
                 + (sidecars["shm"].get("size") or 0) * 2 + 32 * 1024 * 1024)
    snapshot: dict | None = None
    try:
        # 这两步自己会抛（目录不可写、卷剩余空间查不到），而它们发生在**任何写之前**：
        # 上一版让 PermissionError 一路逃出 _serve（H 例实测：stderr 只剩一条 traceback，
        # 窗口里既没有具名码也没有回滚说明），所以这里就地变成一条具名的安全拒绝。
        working.parent.mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(working.parent).free
    except OSError as exc:
        out.update(state=WAL_RECOVERY_UNSAFE,
                   reason="BACKUP_DESTINATION_UNUSABLE:%s:%s"
                          % (type(exc).__name__, str(exc)[:160]),
                   disk={"needed_bytes": needed, "free_bytes": None,
                         "target": str(working.parent)},
                   refused_before_any_write=True, changed_the_active_database=False)
        return out
    out["disk"] = {"free_bytes": free, "needed_bytes": needed,
                   "target": str(working.parent), "workspace_free_bytes": None,
                   "workspace_target": None}
    # 只查备份卷的空间是不够的：活动库长大是在**工作区那一侧**。上一版把两个卷当一个卷量，
    # 备份卷宽裕而工作区卷满的时候，检查点会在写到最后才失败（那时原件已经被打开写过了）。
    try:
        workspace_free = shutil.disk_usage(db_path.parent).free
        out["disk"]["workspace_free_bytes"] = workspace_free
        out["disk"]["workspace_target"] = str(db_path.parent)
    except OSError as exc:
        out["workspace_disk_error"] = "%s: %s" % (type(exc).__name__, str(exc)[:160])
        workspace_free = None
    if free < needed:
        out.update(state=WAL_RECOVERY_UNSAFE, reason="INSUFFICIENT_STORAGE_FOR_SNAPSHOT",
                   refused_before_any_write=True, changed_the_active_database=False)
        return out
    if workspace_free is not None and workspace_free < needed:
        out.update(state=WAL_RECOVERY_UNSAFE, reason="INSUFFICIENT_STORAGE_IN_WORKSPACE_VOLUME",
                   refused_before_any_write=True, changed_the_active_database=False)
        return out
    try:
        snapshot = {"database": _copy_streamed(db_path, working / "snapshot" / db_path.name)}
        for suffix in ("-wal", "-shm"):
            extra = Path(str(db_path) + suffix)
            if extra.is_file():
                snapshot[suffix] = _copy_streamed(extra, working / "snapshot" / extra.name)
    except OSError as exc:
        # 快照写坏了/写不下：原件一个字没动过（都还只在读），照具名拒绝处理，
        # 不许落到下面的 except OSError 里去找一个还不存在的快照做"回滚"。
        out.update(state=WAL_RECOVERY_UNSAFE,
                   reason="SNAPSHOT_WRITE_FAILED:%s:%s"
                          % (type(exc).__name__, str(exc)[:160]),
                   refused_before_any_write=True, changed_the_active_database=False)
        return out
    out["snapshot"] = snapshot
    if not all(row["verified"] for row in snapshot.values()):
        out.update(state=WAL_RECOVERY_UNSAFE, reason="SNAPSHOT_NOT_BYTE_VERIFIED",
                   changed_the_active_database=False)
        return out

    def restore_from_snapshot(why: str) -> dict:
        if not snapshot:
            # 还没写过任何东西：这时"回滚"就是"什么都不做"，但要把它说清楚，
            # 不能拿一个不存在的快照去还原（那正是上一版崩 NameError 的地方）。
            return {"reason": why, "restored": {}, "nothing_to_undo": True,
                    "matches_original_hashes": True, "entries_checked": 0, "per_entry": []}

        def safe_copy(source: Path, destination: Path) -> dict:
            """还原自己也会失败（文件只读、磁盘满、句柄被握）——那绝不能变成一条 traceback：
            原件此刻可能已经是半还原状态，人必须从窗口里知道"回滚没做成、快照还在哪里"。"""
            try:
                return _copy_streamed(source, destination)
            except OSError as exc:
                return {"restore_failed": "%s: %s" % (type(exc).__name__, str(exc)[:160]),
                        "source": str(source), "destination": str(destination)}

        def safe_remove(target: Path) -> dict:
            try:
                target.unlink()
                return {"removed_because_snapshot_had_none": True}
            except OSError as exc:
                return {"remove_failed": "%s: %s" % (type(exc).__name__, str(exc)[:160])}

        restored = {"database": safe_copy(Path(snapshot["database"]["destination"]), db_path)}
        for suffix in ("-wal", "-shm"):
            target = Path(str(db_path) + suffix)
            if suffix in snapshot:
                restored[suffix] = safe_copy(Path(snapshot[suffix]["destination"]), target)
            elif target.is_file():
                restored[suffix] = safe_remove(target)
        checked = []
        for key, row in restored.items():
            if row.get("restore_failed") or row.get("remove_failed"):
                checked.append({"key": key, "ok": False,
                                "error": row.get("restore_failed") or row.get("remove_failed")})
                continue
            if row.get("removed_because_snapshot_had_none"):
                # 原件本来就没有这个侧车（快照里也没有），删掉它才是"回到原样"。
                checked.append({"key": key, "ok": True, "removed": True})
                continue
            if key not in snapshot:
                checked.append({"key": key, "ok": False, "reason": "NOT_IN_SNAPSHOT"})
                continue
            checked.append({"key": key,
                            "ok": row.get("written_sha256") == snapshot[key]["source_sha256"],
                            "restored_sha256": row.get("written_sha256"),
                            "snapshot_sha256": snapshot[key]["source_sha256"]})
        return {"reason": why, "restored": restored, "per_entry": checked,
                "entries_checked": len(checked),
                # 只比 database 一条是不够的：WAL 同样是原件。上一版这里写的是
                # `for key in restored if key == "database"`，于是"快照里根本没有 -wal"
                # 或"-wal 还原错了"都可能被 all([]) 的真空放行。
                "matches_original_hashes": bool(checked) and all(row["ok"] for row in checked)}

    work_dir = working / "work"
    work_db = work_dir / db_path.name
    try:
        work = {"database": _copy_streamed(db_path, work_db)}
        for suffix in ("-wal", "-shm"):
            extra = Path(str(db_path) + suffix)
            if extra.is_file():
                work[suffix] = _copy_streamed(extra, work_dir / extra.name)
    except OSError as exc:
        # 受控副本没建起来，就还没有任何东西可以"验证后激活"：原件此时仍未被打开写过，
        # 所以这是一条**动手之前**的具名拒绝，不是恢复失败。
        # （上一版这一段落在 try 外面，PermissionError 一路逃出 _serve，
        #  窗口里既没有具名码也没有回滚说明——与 RC1-D13-32 同一形状，只是换了位置。）
        out.update(state=WAL_RECOVERY_UNSAFE,
                   reason="WORKING_COPY_WRITE_FAILED:%s:%s"
                          % (type(exc).__name__, str(exc)[:160]),
                   refused_before_any_write=True, changed_the_active_database=False)
        return out
    out["working_copy"] = work
    steps = {}
    try:
        connection = sqlite3.connect(str(work_db), timeout=10)
        try:
            steps["journal_mode_after_open"] = str(
                connection.execute("PRAGMA journal_mode").fetchone()[0])
            # 先做 PASSIVE：这一次调用会把 SQLite **实际接受的帧数**报回来。
            # 我们自己在 inspect_wal 里按盐值数出来的帧数如果比它多，多出来的那些帧
            # 就是被校验和判死的（结构读数看不出来）——那不能算"恢复完成"，
            # 因为SQLite 会从那一帧起停止重放，后面的提交会被静默丢掉。
            steps["copy_passive"] = _checkpoint_and_read_results(connection, "PASSIVE")
            # 打开这个副本时 SQLite 已经按它自己的机制把 WAL 里的已提交帧重放出来了；
            # 下面几件事必须全成：帧数对得上、完整性 ok、身份对得上、检查点真的收尾。
            steps["copy_integrity"] = str(connection.execute(
                "PRAGMA integrity_check").fetchone()[0])
            steps["copy_census_before_checkpoint"] = _census_on(connection)
            steps["copy_checkpoint"] = _checkpoint_and_read_results(connection)
            steps["copy_identity_matches_marker"] = (
                steps["copy_census_before_checkpoint"]["workspace_id_in_database"]
                == (marker or {}).get("workspace_id"))
        finally:
            connection.close()
        after = sqlite3.connect(str(work_db), timeout=10)
        try:
            steps["copy_census_after_checkpoint"] = _census_on(after)
            steps["copy_integrity_after_checkpoint"] = str(
                after.execute("PRAGMA integrity_check").fetchone()[0])
        finally:
            after.close()
        # 副本过不了就不碰原件。
        blockers = []
        if steps["copy_integrity"] != "ok" or steps.get("copy_integrity_after_checkpoint") != "ok":
            blockers.append("INTEGRITY_NOT_OK")
        if steps["copy_checkpoint"].get("complete") is not True:
            blockers.append("CHECKPOINT_INCOMPLETE_ON_COPY")
        # 结构读数数出来的帧 vs SQLite 真正接受的帧。多出来的那些是"页数据与校验和对不上"
        # 的帧（盐值与帧头都还像真的），SQLite 会从第一帧坏的地方停止重放 ——
        # 那后面的提交会静默消失。这一条必须显式失败，不许报"恢复完成"。
        parsed_frames = (structure or {}).get("complete_frames")
        accepted_frames = steps.get("copy_passive", {}).get("log_frames")
        if isinstance(parsed_frames, int) and isinstance(accepted_frames, int):
            out["frames"] = {"parsed_by_us": parsed_frames, "accepted_by_sqlite": accepted_frames}
            if parsed_frames > accepted_frames:
                blockers.append("WAL_FRAMES_REJECTED_BY_SQLITE")
        if steps["copy_identity_matches_marker"] is not True:
            blockers.append("WORKSPACE_IDENTITY_DISAGREES")
        if steps["copy_census_before_checkpoint"]["tables"] != \
                steps["copy_census_after_checkpoint"]["tables"]:
            blockers.append("COMMITTED_RECORDS_CHANGED_BY_RECOVERY")
        if blockers:
            out.update(state=WAL_RECOVERY_FAILED, reason=";".join(blockers),
                       steps=steps, changed_the_active_database=False,
                       rollback={"not_needed": "原件一个字都没动",
                                 "snapshot_kept_at": str(working / "snapshot")})
            return out
        # 全部验过才激活到真库：同样只用 SQLite 支持的机制，并检查它的真实结果列。
        active = sqlite3.connect(str(db_path), timeout=15)
        try:
            # 先 PASSIVE：这一次读回来的 log/checkpointed 才是"真有几帧、真合了几帧"的读数。
            # 只看 TRUNCATE 之后的那一组（永远是 0/0/0）等于什么都没检查——
            # 上一版印的就是这一组，所以"检查点真实结果列"这一条其实是空转的。
            steps["active_passive"] = _checkpoint_and_read_results(active, "PASSIVE")
            steps["active_census_before"] = _census_on(active)
            steps["active_checkpoint"] = _checkpoint_and_read_results(active)
            steps["active_integrity"] = str(active.execute("PRAGMA integrity_check").fetchone()[0])
            steps["active_census_after"] = _census_on(active)
        finally:
            active.close()
        if steps["active_checkpoint"].get("complete") is not True \
                or steps.get("active_passive", {}).get("complete") is not True \
                or steps["active_integrity"] != "ok" \
                or steps["active_census_before"]["tables"] != steps["active_census_after"]["tables"]:
            out.update(state=WAL_RECOVERY_FAILED, reason="ACTIVE_RECOVERY_NOT_VERIFIED",
                       steps=steps, rollback=restore_from_snapshot("ACTIVE_RECOVERY_ROLLED_BACK"),
                       changed_the_active_database=True)
            return out
        recheck = wal_gate(db_path, workspace_root, instance_dir, probes or {})
        cleared = recheck["state"] == WAL_NO_PENDING
        out.update(state=WAL_RECOVERY_COMPLETE if cleared else WAL_RECOVERY_FAILED,
                   reason="RECOVERY_VALIDATED" if cleared else "WAL_STILL_PENDING",
                   post_gate=recheck, steps=steps, performed=True,
                   changed_the_active_database=True,
                   snapshot_kept_at=str(working / "snapshot"),
                   rollback_available=True)
        return out
    except sqlite3.Error as exc:
        out.update(state=WAL_RECOVERY_FAILED, reason="SQLITE_ERROR:%s" % exc, steps=steps,
                   rollback=restore_from_snapshot("SQLITE_ERROR_ROLLBACK"),
                   changed_the_active_database=True)
        return out
    except OSError as exc:
        out.update(state=WAL_RECOVERY_FAILED,
                   reason="%s:%s" % (type(exc).__name__, exc), steps=steps,
                   rollback=restore_from_snapshot("IO_ERROR_ROLLBACK"),
                   changed_the_active_database=True)
        return out


def recovery_screen_payload() -> dict:
    """窗口要用到的中文恢复屏内容：文案由启动器出，外壳只负责显示，不自己编。"""
    return {"possible": True, "flag": RECOVERY_FLAG, "title": RECOVERY_TITLE_CN,
            "explanation": RECOVERY_EXPLANATION_CN, "actions": list(RECOVERY_ACTIONS_CN)}


def recovery_flat_fields(state: dict | None = None) -> dict:
    """恢复屏文案的**扁平**形状，直接写进 startup-error 文件顶层。

    外壳那侧的读取器只认 `"键": "值"` / 数字这两种标量（`main.rs::serde_like`）：
    嵌套对象在窗口里读不出来就等于没说 —— 中文恢复屏不能靠一个读不到的键发货。
    文案仍然只有 `recovery_screen_payload()` 一个来源，这里只换形状不加内容。
    """
    offer = recovery_screen_payload()
    fields = {"recovery_title": offer["title"], "recovery_explanation": offer["explanation"],
              "recovery_flag": offer["flag"]}
    for index, action in enumerate(offer["actions"], start=1):
        fields["recovery_action_%d" % index] = action
    if state:
        fields["wal_state"] = str(state.get("state") or "")
        fields["wal_reason"] = str(state.get("reason") or "")
    return fields


# ------------------------------------------------- RC1-D13-29：正常关闭收尾（PHASE 6）
SHUTDOWN_CHECKPOINT_BUDGET_SECS = 8.0
SHUTDOWN_CHECKPOINT_MODES = ("PASSIVE", "TRUNCATE")


def shutdown_checkpoint(db_path: Path, workspace_root: Path, instance_dir: Path,
                        probes: dict | None = None, budget: float | None = None) -> dict:
    """正常退出时把 WAL 收尾（Owner PHASE 6），做的是**优化**，不是恢复。

    两条硬界限：
    - 「还有别的进程在用这份库」时绝不强制收尾 —— 别的客户端可能要那些 WAL 帧，
      所以我们先问 `wal_gate`，只在"没有待合并 / 有待合并但确认没有写入者"这两种状态下动手；
      并发或状态查不清就跳过（跳过是安全的：下次启动会重新给出恢复屏）。
    - 有界：整段在 budget 秒内完成，检查点只按 SQLite 自己的结果列判定收尾没收尾，
      busy 非 0 或 log>checkpointed 就照实写"没收尾完"。这条绝不能悄悄失败 ——
      它不报错、不重试成无限循环，但一定印出来，让人和信封都看得见。

    它**不是**恢复的替代品：恢复仍然只在用户点了「恢复数据库并继续」那一轮里做。
    """
    import sqlite3

    secs = SHUTDOWN_CHECKPOINT_BUDGET_SECS if budget is None else budget
    out: dict = {"attempted": False, "steps": [], "complete": None,
                 "substitute_for_recovery": False, "budget_secs": round(secs, 2),
                 "gate_seconds": None, "state_at_shutdown": None}
    if not db_path.is_file():
        out.update(reason="NO_DATABASE")
        return out
    # 预算必须只给**检查点本身**。上一版把 budget 在函数入口就起算，而它前面还有一次
    # `wal_gate`（要枚举全机进程，实测几秒），结果 K 例实测到：
    # `关闭收尾 = BUDGET_EXHAUSTED · 判定 DATABASE_WAL_RECOVERY_REQUIRED · 收尾完成=False`
    # —— 一个检查点都没跑，WAL 原样留给下一次启动。那是被自己的探针饿死的，不是"不安全所以跳过"。
    gate_started = time.monotonic()
    gate = wal_gate(db_path, workspace_root, instance_dir, probes)
    out["gate_seconds"] = round(time.monotonic() - gate_started, 2)
    deadline = time.monotonic() + secs
    out["state_at_shutdown"] = gate["state"]
    if gate["state"] in (WAL_IN_USE, WAL_RECOVERY_UNSAFE):
        # 还有人在用、或"有没有人用"查不清：这两种都不许强制收尾。
        out.update(reason="NOT_QUIESCED", busy_proof=gate.get("evidence"))
        return out
    out["sidecars_before"] = gate.get("sidecars")
    if gate["state"] == WAL_NO_PENDING:
        out.update(reason="NO_WAL_PENDING", complete=True)
        return out
    out["attempted"] = True
    try:
        connection = sqlite3.connect(str(db_path))
    except sqlite3.Error as exc:
        out.update(reason="OPEN_FAILED", error=str(exc), complete=False)
        return out
    try:
        for mode in SHUTDOWN_CHECKPOINT_MODES:
            if time.monotonic() >= deadline:
                out["steps"].append({"mode": mode, "executed": False,
                                     "reason": "BUDGET_EXHAUSTED"})
                out.update(reason="BUDGET_EXHAUSTED", complete=False)
                return out
            step = _checkpoint_and_read_results(connection, mode)
            step["within_budget"] = time.monotonic() < deadline
            out["steps"].append(step)
            out["complete"] = bool(step.get("complete"))
            if not step.get("executed"):
                out.update(reason="CHECKPOINT_ERROR", error=step.get("error"), complete=False)
                return out
            if step.get("busy"):
                out.update(reason="CHECKPOINT_BUSY", complete=False)
                return out
    finally:
        try:
            connection.close()
        except sqlite3.Error:
            pass
    out["reason"] = "CHECKPOINTED" if out["complete"] else "CHECKPOINT_INCOMPLETE"
    out["sidecars_after"] = {name: _file_state(sibling) for name, sibling in
                             ((name, Path(str(db_path) + suffix))
                              for name, suffix in (("db", ""), ("-wal", "-wal"),
                                                   ("-shm", "-shm")))}
    return out


SHUTDOWN_ROUTE = "/api/desktop/shutdown"


def install_shutdown_route(app, holder: dict):
    """外壳关窗口时的**正常退出**通道（Owner PHASE 6）。

    为什么要有这条路由：外壳原来用 `taskkill /T /F` 收尾，那等于每次"用户正常关掉窗口"
    都是一次硬杀 —— 库会留下未合并的 WAL，下一次启动就只能走恢复。Owner 要求的是
    "正常关闭做有界收尾"，而收尾的代码在 `server.run()` 返回之后，所以必须先有一个
    能让 uvicorn 自己退出的入口。

    谁能触发：POST 在 `install_local_access_guard` 里属于写方法，必须带本轮归属凭据，
    也就是只有握着这个 nonce 的外壳自己（浏览器页面拿不到 nonce，见 D1-2 的凭据设计）。
    服务还没装好（holder 里没有 server）时**具名拒绝**，不假装"已经安排了退出"。
    """
    from fastapi.responses import JSONResponse

    @app.post(SHUTDOWN_ROUTE, include_in_schema=False)
    def desktop_shutdown():  # noqa: ANN202
        server = (holder or {}).get("server")
        if server is None:
            return JSONResponse({"detail": {"code": "SHUTDOWN_NOT_ARMED",
                                            "reason": "uvicorn 还没装配好，无法安排退出"}},
                                status_code=409)
        server.should_exit = True
        holder["requested_at"] = time.time()
        return {"accepted": True, "mode": "graceful",
                "then": "server.run() 返回后做一次有界 WAL 收尾；这不是恢复的替代品"}

    return {"route": SHUTDOWN_ROUTE, "requires_owner_credential": True}


def build_app(res: Path, owner_nonce: str | None = None, shutdown_holder: dict | None = None):
    from fastapi.responses import FileResponse, JSONResponse
    from starlette.staticfiles import StaticFiles

    import hcis.main as main_module

    dist = ui_root(res)
    index = dist / "index.html"
    if not index.is_file():
        raise StartupFailure("RESOURCES_INCOMPLETE", f"前端未构建或不在随包位置：{index}")
    app = main_module.app
    base = dist.resolve()
    assets = base / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=str(assets)), name="bundled_assets")

    if owner_nonce:
        # 归属凭据必须出现在**应答本身**上，光在端口文件里写 PID 只能证明文件是谁写的，
        # 证明不了此刻在那个端口上回话的是同一个进程。
        @app.middleware("http")
        async def _histora_owner_marker(request, call_next):  # noqa: ARG001
            response = await call_next(request)
            response.headers["x-histora-owner"] = owner_nonce
            return response

    # 这条通道只能是**写方法**：`install_local_access_guard` 只对 WRITE_METHODS 强制归属凭据，
    # 注册成 GET 就变成一个本机任何进程、甚至任何网页都能把服务关掉的后门。
    install_shutdown_route(app, shutdown_holder if shutdown_holder is not None else {})

    @app.get("/{fallback:path}", include_in_schema=False)
    def spa_fallback(fallback: str):  # noqa: ARG001
        clean = fallback.lstrip("/")
        if clean.split("/", 1)[0] in ("api", "model-control", "models", "health"):
            return JSONResponse({"detail": {"code": "NO_ROUTE", "path": "/" + clean}},
                                status_code=404)
        if not clean:
            return FileResponse(index)
        candidate = (base / clean).resolve()
        if base not in candidate.parents and candidate != base:
            return JSONResponse({"detail": {"code": "OUTSIDE_UI_ROOT", "path": clean}},
                                status_code=400)
        if candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(index)  # React Router 的深链接回壳，由前端自己解析

    return app, dist


# ------------------------------------------------------- loopback 访问控制
# 为什么这一层在启动器里而不在 hcis/backend 里：后端树是已验收的封板身份
# （manifest d3f8807d…／236 个 py 文件），改它要新授权与重测；而本文件不在那棵树里，
# 也不在 CODE_LOCK_MANIFEST 的 15 个 locked_files 里。中间件挂在同一个 app 对象上，
# 效果等价，封板树一个字节都没动。
LOOPBACK_HOSTNAMES = frozenset({"127.0.0.1", "localhost", "::1"})
WRITE_METHODS = frozenset({"POST", "PUT", "PATCH", "DELETE"})
OWNER_HEADER = "x-histora-owner"


def _port_or_none(text: str):
    try:
        return int(text)
    except (TypeError, ValueError):
        return None


def split_host(header: str | None) -> tuple[str, int | None]:
    """拆 Host 头。三种形状都要认，否则 IPv6 会被当成"主机名 :: 端口 1"放过。"""
    text = (header or "").strip()
    if not text:
        return "", None
    if text.startswith("["):                       # [::1]:8791
        bracket, _, rest = text.partition("]")
        return bracket[1:].lower(), _port_or_none(rest.lstrip(":"))
    if text.count(":") > 1:                        # 裸 IPv6 字面量，没有方括号就没有端口
        return text.lower(), None
    if ":" in text:                                # 127.0.0.1:8791
        hostname, _, port_text = text.rpartition(":")
        return hostname.lower(), _port_or_none(port_text)
    return text.lower(), None                      # evil.example


def install_local_access_guard(app, *, owner_nonce: str | None, bound_port: int | None) -> dict:
    """实测出来的三个洞在这里堵上（探针：desktop/d1/d13_loopback_security.py）。

    1. Host 不校验 ⇒ DNS rebinding 下攻击者页面与 `http://evil.example:<port>` 同源，
       浏览器根本不做 CORS 检查，读写全开。实测 `Host: evil.example` 的 POST 落库了。
    2. Origin 只在预检上被白名单挡住，真请求不看 ⇒ 非浏览器客户端随便写；
       而且预检挡得住浏览器，靠的是 CORSMiddleware 的应答头，不是拒绝执行。
    3. `--owner-nonce` 此前只被**写进应答头**给外壳验归属，从来不是入站凭据 ⇒
       任何本机进程都能改库。Owner 的原话：nonce 本身不构成本地安全边界；
       让它成为边界的做法是把它变成写入的必要条件。

    CORS 的 simple request（text/plain、x-www-form-urlencoded）本来就被 FastAPI 的
    dict 体校验挡成 422（已实测），所以浏览器侧最经典的无预检 CSRF 写不成立；
    但那条是**框架的副作用**，不是我们设的控制，所以这里仍然显式校验 Origin。

    FAIL CLOSED：没协商到 nonce 就一律拒绝写入（具名码 WRITE_REQUIRES_OWNER_NONCE），
    不因为"这样会挡掉浏览器模式"就放开——读取照常可用。
    """
    from fastapi.responses import JSONResponse

    allowed_origins = {"tauri://localhost", "http://tauri.localhost",
                       "http://localhost:5173", "http://127.0.0.1:5173"}
    if bound_port:
        allowed_origins |= {f"http://127.0.0.1:{bound_port}",
                            f"http://localhost:{bound_port}"}

    def refuse(code: str, detail: str) -> JSONResponse:
        # 回显的是调用方自己送来的 Host/Origin，不是服务端路径；截断防超长头灌进日志。
        return JSONResponse({"detail": {"code": code, "reason": detail[:200]}},
                            status_code=403)

    async def refuse_drained(request, code: str, detail: str) -> JSONResponse:
        """拒绝带体的请求之前，先把请求体读干净。

        不读就回绝 ⇒ 服务端在客户端还在写 body 的时候关掉连接，客户端拿到的是
        WinError 10053/10054（连接被中止），**不是**那条具名 403。实测就是这个形状：
        D1-2 的 p5 腿用 urllib POST /api/libraries/register，本该收到
        OWNER_CREDENTIAL_REQUIRED，结果收到 ConnectionAbortedError ——
        具名拒绝码的全部意义在于界面能照原词解释，被传输错误吃掉就等于没有。
        """
        try:
            await request.body()
        except Exception:  # noqa: BLE001 - 读体失败不影响拒绝本身
            pass
        return refuse(code, detail)

    @app.middleware("http")
    async def _local_access_guard(request, call_next):
        host_header = request.headers.get("host")
        hostname, host_port = split_host(host_header)
        if hostname not in LOOPBACK_HOSTNAMES:
            return await refuse_drained(request, "HOST_NOT_ALLOWED",
                                        f"本机服务只接受 loopback 的 Host，收到 {host_header!r}")
        if bound_port is not None and host_port is not None and host_port != int(bound_port):
            return await refuse_drained(request, "HOST_PORT_MISMATCH",
                                        f"Host 端口 {host_port} 与本实例绑定的 {bound_port} 不一致")
        origin = request.headers.get("origin")
        if origin is not None and origin not in allowed_origins:
            return await refuse_drained(request, "ORIGIN_NOT_ALLOWED",
                                        f"浏览器源 {origin!r} 不在本机服务白名单内")
        if request.method.upper() in WRITE_METHODS:
            if not owner_nonce:
                return await refuse_drained(request, "WRITE_REQUIRES_OWNER_NONCE",
                                            "本实例没有协商归属凭据，因此不接受任何写入")
            supplied = request.headers.get(OWNER_HEADER)
            if not supplied:
                return await refuse_drained(request, "OWNER_CREDENTIAL_REQUIRED",
                                            f"写入必须带 {OWNER_HEADER} 头")
            if not secrets.compare_digest(str(supplied), str(owner_nonce)):
                return await refuse_drained(request, "OWNER_CREDENTIAL_MISMATCH",
                                            f"{OWNER_HEADER} 与本实例的归属凭据不一致")
        return await call_next(request)

    policy = {"guard": "histora-local-access/v1",
              "loopback_hostnames": sorted(LOOPBACK_HOSTNAMES),
              "allowed_origins": sorted(allowed_origins),
              "write_methods_requiring_credential": sorted(WRITE_METHODS),
              "owner_credential_enforced_on_writes": bool(owner_nonce),
              "bound_port": bound_port}
    app.state.histora_local_guard = policy
    return policy


def open_listener(port: int | None) -> socket.socket:
    """外壳协商好的端口必须**先真 bind 成功再交端口文件**。

    旧写法（选一个空闲端口、关掉、交给 uvicorn 再 bind）之间有空档，别的进程可以插进来；
    那时端口文件说的"我在 49xxx"其实什么都证明不了。这里把监听套接字本身交给 uvicorn，
    bind 失败当场具名报 PORT_ALREADY_IN_USE，不悄悄换一个端口。

    这里**不设 SO_REUSEADDR**：Windows 上两边都开了 SO_REUSEADDR 就能绑同一个端口，
    那等于允许本程序"接管"别人正在听的端口 —— 端口文件会写着我在听，实际应答的可能是别人。
    宁可起不来并报具名错误，也不抢端口。
    """
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        listener.bind(("127.0.0.1", int(port)))
        listener.listen(2048)
    except OSError as exc:
        listener.close()
        raise StartupFailure("PORT_ALREADY_IN_USE",
                             f"127.0.0.1:{port} 绑不上：{type(exc).__name__}: {exc}") from exc
    return listener


def wait_until_healthy(base_url: str, seconds: float = 60.0) -> tuple[bool, str]:
    deadline = time.monotonic() + seconds
    last = "no attempt"
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(base_url + "/health", timeout=2) as r:
                body = r.read(200).decode("utf-8", "replace")
                if r.status == 200:
                    return True, f"{r.status} {body}"
                last = f"{r.status} {body}"
        except (urllib.error.URLError, OSError) as exc:
            last = f"{type(exc).__name__}: {exc}"
        time.sleep(0.25)
    return False, last


class _Tee:
    """console=False 时 print() 会掉进黑洞；日志必须有一个真实的落点。

    代理流必须把自己伪装成一条正常的流：uvicorn 的日志配置在 `dictConfig` 里会调
    `stream.isatty()` 决定要不要上色，缺这个方法直接 `ValueError: Unable to configure
    formatter 'default'` —— 第一次无头实测就是这样把服务打死在启动那一步的（退出码 1，
    日志里只剩一段 logging.config 的 traceback）。所以 isatty 固定 False，其余属性一律
    代理给原流；原流可能是 PyInstaller windowed 模式的 NullWriter，也可能干脆是 None。
    """

    def __init__(self, stream, handle):
        self._stream = stream
        self._handle = handle

    def write(self, data):
        if self._handle is not None:
            self._handle.write(data)
            self._handle.flush()
        stream = self._stream
        if stream is not None and hasattr(stream, "write"):
            try:
                stream.write(data)
            except (ValueError, OSError):
                pass
        return len(data)

    def flush(self):
        if self._handle is not None:
            self._handle.flush()
        stream = self._stream
        if stream is not None and hasattr(stream, "flush"):
            try:
                stream.flush()
            except (ValueError, OSError):
                pass

    def isatty(self) -> bool:
        return False

    def writable(self) -> bool:
        return True

    @property
    def encoding(self) -> str:
        return getattr(self._stream, "encoding", "utf-8") or "utf-8"

    def __getattr__(self, name):
        stream = self.__dict__.get("_stream")
        if stream is not None and hasattr(stream, name):
            return getattr(stream, name)
        raise AttributeError(name)


def parse_args(argv):
    parser = argparse.ArgumentParser(prog=APP_NAME, description="HCIS 桌面后端/前端一体化启动器")
    parser.add_argument("--no-browser", action="store_true",
                        help="不打开系统浏览器（桌面外壳模式；D1 要求零外部浏览器窗口）")
    parser.add_argument("--port-file", default=None,
                        help="把实际端口与 base_url 以 JSON 写到这里，供父进程消费")
    parser.add_argument("--log-file", default=None,
                        help="stdout/stderr 落盘位置；console=False 时这是唯一的错误证据")
    parser.add_argument("--parent-pid", type=int, default=None,
                        help="父进程 PID；它没了本进程就退出（外壳被任务管理器杀掉时不留孤儿服务）")
    parser.add_argument("--port", type=int, default=None,
                        help="外壳协商好的端口；给了就必须 bind 成功，占用即报错退出，不悄悄换一个")
    parser.add_argument("--startup-error-file", default=None,
                        help="启动失败的结构化落点，供外壳映射成窗口里的具名错误码")
    parser.add_argument("--owner-nonce", default=None,
                        help="外壳每次启动生成的随机串；写进端口文件并回显在 x-histora-owner 头里")
    parser.add_argument("--workspace-root", default=None,
                        help="显式指定工作区位置（搬家/恢复用）；接管前先核对 workspace_id，"
                             "不是同一个就拒启动，不会当成「另一个工作区也没关系」")
    parser.add_argument("--ack-workspace-switch", action="store_true",
                        help="配合 --workspace-root：明确承认那里的 workspace_id 与原配置不同，"
                             "确实要换到另一个工作区")
    parser.add_argument(RECOVERY_FLAG, action="store_true", dest="authorize_wal_recovery",
                        help="用户已在窗口里点过「恢复数据库并继续」：允许对未合并的 WAL "
                             "走一次安全恢复（先验副本再激活，全程留可核对的回滚证据）。"
                             "没有这个开关时，带未合并 WAL 的库一律不碰")
    # D1-3 P3（Owner PHASE 1/2）：首启不再由启动器替人决定落点。这三个开关的字符串
    # 由本文件自己交给外壳（first_run_screen_payload 的 firstrun_flag），外壳原样传回；
    # 少了 --authorize-first-run-create 时，即使给了路径也不建（许可与位置是两件事）。
    parser.add_argument(FIRST_RUN_FLAG, action="store_true",
                        dest="authorize_first_run_create",
                        help="用户已在首配屏上点过「创建工作空间」：允许在 "
                             "--first-run-workspace-root 指的位置建立第一个工作区")
    parser.add_argument(FIRST_RUN_ROOT_FLAG, default=None, dest="first_run_workspace_root",
                        help="首配屏上人选定的工作空间位置（研究数据库固定在其下的 "
                             "database/hcis.db）")
    parser.add_argument(FIRST_RUN_LIBRARY_FLAG, action="append", default=None,
                        dest="first_run_library_roots",
                        help="首配屏上人选定的史料库位置，可重复给多个；"
                             "每个都以自己的 library_id 与 .histora-library.json 标记登记")
    parser.add_argument(FIRST_RUN_REPORT_FLAG, default=None, dest="first_run_report_file",
                        help="把这一轮首配做了什么（登记了哪些库、成没成）落一份 JSON，"
                             "供窗口外的核对使用；没给就不写")
    return parser.parse_args(argv)


PORT_FILE_SCHEMA = "histora-port-file/v1"
STARTUP_ERROR_SCHEMA = "histora-startup-error/v1"


def report_startup_error(path: str | None, code: str, detail: str, extra: dict = None) -> None:
    """把启动失败写成结构化读数。外壳不需要读日志文本猜错误码，也不许在猜不出来时装成功。"""
    if not path:
        return
    payload = {"schema": STARTUP_ERROR_SCHEMA, "code": code, "detail": detail[:600],
               "python_pid": os.getpid(), "bootloader_pid": parent_process_id()}
    for key, value in (extra or {}).items():
        if key not in payload:
            payload[key] = value
    try:
        write_port_file(path, payload)
    except OSError as exc:
        print(f"[{APP_NAME}] 启动错误文件写不下去：{exc}（原错误 {code}）")


def parent_process_id() -> int:
    """拉起我的那个进程 PID（PyInstaller 的 bootloader）。"""
    if sys.platform != "win32":
        return os.getppid()
    import ctypes
    import ctypes.wintypes

    TH32CS_SNAPPROCESS = 0x00000002
    kernel32 = ctypes.windll.kernel32

    class PROCESSENTRY32W(ctypes.Structure):
        _fields_ = [
            ("dwSize", ctypes.wintypes.DWORD),
            ("cntUsage", ctypes.wintypes.DWORD),
            ("th32ProcessID", ctypes.wintypes.DWORD),
            ("th32DefaultHeapID", ctypes.c_size_t),
            ("th32ModuleID", ctypes.wintypes.DWORD),
            ("cntThreads", ctypes.wintypes.DWORD),
            ("th32ParentProcessID", ctypes.wintypes.DWORD),
            ("pcPriClassBase", ctypes.c_long),
            ("dwFlags", ctypes.wintypes.DWORD),
            ("szExeFile", ctypes.c_wchar * 260),
        ]

    snapshot = kernel32.CreateToolhelp32Snapshot(TH32CS_SNAPPROCESS, 0)
    if snapshot in (0, -1):
        return 0
    entry = PROCESSENTRY32W()
    entry.dwSize = ctypes.sizeof(PROCESSENTRY32W)
    found = 0
    try:
        if kernel32.Process32FirstW(snapshot, ctypes.byref(entry)):
            while True:
                if entry.th32ProcessID == os.getpid():
                    found = int(entry.th32ParentProcessID)
                    break
                if not kernel32.Process32NextW(snapshot, ctypes.byref(entry)):
                    break
    finally:
        kernel32.CloseHandle(snapshot)
    return found


def parent_alive(pid: int) -> bool:
    """父进程还在吗。查询失败一律按"还在"处理：这里误判成"没了"等于自己把服务关掉。"""
    if sys.platform != "win32":
        return True
    import ctypes
    import ctypes.wintypes

    kernel32 = ctypes.windll.kernel32
    handle = kernel32.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    if not handle:
        return False
    try:
        code = ctypes.wintypes.DWORD()
        if kernel32.GetExitCodeProcess(handle, ctypes.byref(code)):
            return code.value == 259  # STILL_ACTIVE
        return True
    finally:
        kernel32.CloseHandle(handle)


def write_port_file(path: str | None, payload: dict) -> None:
    """端口读数落盘。写失败必须响亮报错：父进程拿不到端口就只能瞎猜。"""
    if not path:
        return
    destination = Path(path)
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + ".part")
    temporary.write_text(json.dumps(payload, ensure_ascii=False) + "\n",
                         encoding="utf-8", newline="\n")
    os.replace(temporary, destination)


def first_run_library_name(root: str, index: int) -> str:
    """登记的库名取自目录名本身（人能看到的就是它）；空目录/奇怪名字也有稳定回退。"""
    name = Path(str(root)).name.strip()
    return name or ("史料库 %d" % (index + 1))


def register_first_run_libraries(roots: list, project_id: str, report_path: str | None) -> dict:
    """把首配屏上选的史料库根**用产品自己的注册路径**登记进来。

    走的是 `hcis.storage.libraries.LibraryRegistry` —— 与 `POST /api/libraries/register`
    同一个实现，不在这里另写一套注册语义：每个根得到自己的 library_id，
    并且在自己的目录里落一份 `.histora-library.json` 标记（PHASE 3 要的独立身份）。
    一次都没成功也不能静默：每条结果都进读数，失败的原因原样带出。
    """
    report = {"schema": "histora-first-run-registration/v1",
              "workspace_id": project_id, "requested": [str(r) for r in roots or []],
              "registered": [], "failed": [], "status": "NONE_REQUESTED"}
    if not roots:
        pass
    else:
        from hcis.core.db import session_scope
        from hcis.storage.libraries import LibraryError, LibraryRegistry

        for index, raw in enumerate(roots):
            entry = {"requested_root": str(raw), "name": first_run_library_name(raw, index)}
            try:
                with session_scope() as session:
                    registry = LibraryRegistry(session)
                    library = registry.register(root=Path(str(raw)),
                                                name=entry["name"], library_type="SOURCE")
                    binding = (registry.bind(project_id, library.library_id, "SOURCE")
                               if project_id else None)
                marker = Path(str(raw)) / FIRST_RUN_LIBRARY_MARKER
                entry.update({"library_id": library.library_id,
                              "root_path": library.root_path,
                              "library_type": library.library_type,
                              "marker_path": str(marker), "marker_present": marker.is_file(),
                              "binding": binding})
                report["registered"].append(entry)
            except LibraryError as exc:
                entry["reason"] = str(exc)[:300]
                report["failed"].append(entry)
            except Exception as exc:  # noqa: BLE001 - 一条失败不能把整轮首配带崩，但要说出来
                entry["reason"] = "%s: %s" % (type(exc).__name__, str(exc)[:200])
                report["failed"].append(entry)
        report["status"] = ("COMPLETE" if report["registered"] and not report["failed"]
                            else "PARTIAL" if report["registered"] else "REFUSED")
    report["count_registered"] = len(report["registered"])
    report["count_failed"] = len(report["failed"])
    print(f"[{APP_NAME}] 首配史料库登记 = {report['status']} · "
          f"成功 {report['count_registered']} / 请求 {len(report['requested'])} · "
          f"失败原因 {[item.get('reason') for item in report['failed']] or '无'}")
    if report_path:
        try:
            write_port_file(report_path, report)
            report["report_written"] = True
        except OSError as exc:
            report["report_written"] = False
            report["report_error"] = str(exc)[:200]
    return report


def wait_and_register_first_run_libraries(app, roots: list, project_id: str,
                                          report_path: str | None,
                                          bound_seconds: float = 120.0) -> dict:
    """等 `init_db()` 真的跑完再登记（表还没有的时候登记不了）。

    为什么要等：随包后端的建表在 app 的 lifespan 里（`hcis/main.py`），而 lifespan
    要到 uvicorn 起服务才执行 —— 在这之前用产品自己的注册路径就会撞上"表不存在"。
    等不到就是等不到：报告里写 TIMEOUT，不退回去"自己建表"（那等于绕过封板初始化）。
    """
    deadline = time.time() + bound_seconds
    while time.time() < deadline:
        if bool(getattr(app.state, "database_ready", False)):
            break
        time.sleep(0.05)
    else:
        report = {"schema": "histora-first-run-registration/v1",
                  "workspace_id": project_id, "requested": [str(r) for r in roots or []],
                  "registered": [], "failed": [], "status": "TIMEOUT",
                  "count_registered": 0,
                  "count_failed": len(roots or []),
                  "reason": "等待 init_db 完成超过 %.0f 秒" % bound_seconds}
        if report_path:
            try:
                write_port_file(report_path, report)
            except OSError:
                pass
        print(f"[{APP_NAME}] 首配史料库登记 = TIMEOUT（没有等到数据库就绪，未做任何登记）")
        return report
    return register_first_run_libraries(roots, project_id, report_path)


def main(argv=None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    if args.log_file:
        handle = open(args.log_file, "a", encoding="utf-8", newline="\n")
        sys.stdout = _Tee(sys.stdout, handle)
        sys.stderr = _Tee(sys.stderr, handle)
    try:
        return _serve(args)
    except StartupFailure as failure:
        # console=False：traceback 只会消失。具名码落盘，外壳才能在窗口里说清是哪儿不对。
        print(f"[{APP_NAME}] 启动失败 {failure.code}：{failure.detail}")
        report_startup_error(args.startup_error_file, failure.code, failure.detail,
                             failure.extra)
        return 3


def _serve(args) -> int:
    home, res = app_home(), resource_root()
    sys.path.insert(0, str(backend_root(res)))
    print(f"[{APP_NAME}] 资源根 = {res}")
    # DECISION A：先问"上一个有效配置 + 磁盘事实"，再决定要不要建目录。
    # 顺序不能反：prepare_env 的 mkdir 本身就是一次写入，反过来的话
    # "已配置的工作区不见了"会先被复活成一个空目录，再被 initialize 填成空库。
    layout = resolve_storage_layout(home, args.workspace_root,
                                    first_run_workspace_root=getattr(
                                        args, "first_run_workspace_root", None))
    facts = workspace_facts(layout["workspace"])
    plan = decide_workspace(layout["pointer"], layout["root_source"], facts,
                            args.ack_workspace_switch,
                            first_run_consent=bool(getattr(args, "authorize_first_run_create",
                                                           False)))
    plan["root_source"] = layout["root_source"]
    print(f"[{APP_NAME}] 工作区决定 = {plan['action']}（{plan['reason']}）"
          f"· 位置来源 = {layout['root_source']} · 根 = {layout['workspace']}")
    if plan["action"] == "refuse":
        # D1-3 P3：新装且没拿到许可 ⇒ 交出的不是一句失败，而是**首配屏的内容**
        # （中文文案 + 那个开关字符串 + 只读量到的落点事实）。顺序仍然在这三次
        # 只读查询之后、`prepare_env` 的 mkdir 之前 —— 取消一轮一个文件都不许留下。
        if plan["code"] == FIRST_RUN_CODE:
            facts_read = inspect_first_run_target(Path(layout["workspace"]))
            derived = {
                "state": first_run_state(layout["pointer"], layout["root_source"], facts),
                "default_root": str(layout["workspace"]),
                "database_path": str(first_run_database_path(layout["workspace"])),
                "library_marker": str(Path(layout["workspace"]) / FIRST_RUN_LIBRARY_MARKER),
                "root_exists": facts_read.get("root_exists"),
                "entry_count": facts_read.get("entry_count"),
                "entries": "|".join(facts_read.get("entries") or []) or "（空）",
                "free_bytes": facts_read.get("free_bytes"),
                "volume_anchor": facts_read.get("volume_anchor"),
                "reparse": "|".join(item["path"] for item in facts_read.get("reparse") or [])
                or "无",
            }
            raise StartupFailure(FIRST_RUN_CODE,
                                 "%s｜%s" % (FIRST_RUN_TITLE_CN, FIRST_RUN_EXPLANATION_CN),
                                 extra=first_run_screen_payload(derived))
        raise StartupFailure(plan["code"], refusal_detail(plan))
    if plan.get("consent") == "first_run_screen":
        # 人已经点了「创建工作空间」：现在才核对那个落点（PHASE 4）。
        # 任何一条问题都在这里停 —— 注意仍在 prepare_env 之前，被拒的一轮不留目录。
        check = validate_first_run_request(Path(layout["workspace"]),
                                           list(getattr(args, "first_run_library_roots", None)
                                                or []))
        plan["first_run_check"] = check
        if check["problems"]:
            code, detail = check["problems"][0]
            # 结构化地把"这一次核对到的全部问题"交出去：外壳与验收都按这一份数，
            # 不从中文里反推错误码（detail 里那句"其余核对结果"只是给人看的）。
            raise StartupFailure(code, "%s｜其余核对结果 %s"
                                 % (detail, check["problem_codes"][1:]),
                                 extra={"first_run_problem_codes": check["problem_codes"],
                                        "first_run_checked_root": check["workspace"],
                                        "first_run_checked_database": check["database_path"],
                                        "first_run_checked_library_roots":
                                            check["library_roots"]})
    env = prepare_env(home)
    print(f"[{APP_NAME}] 实例目录 = {env['runtime']}")

    shutdown_holder: dict = {"server": None, "requested_at": None}
    app, dist = build_app(res, args.owner_nonce, shutdown_holder)
    if args.port is not None:
        listener = open_listener(args.port)
        port = int(listener.getsockname()[1])
    else:
        listener = None
        port = free_port(int(os.environ.get("HCIS_API_PORT", "8765")))
    base_url = f"http://127.0.0.1:{port}"
    print(f"[{APP_NAME}] 前端 = {dist}")

    # 在写端口文件之前装上：端口文件一落盘，外壳就开始轮 /health，
    # 从那一刻起这个端口对外可达，访问控制必须已经生效。
    guard_policy = install_local_access_guard(app, owner_nonce=args.owner_nonce,
                                              bound_port=port)
    print(f"[{APP_NAME}] loopback 访问控制 = {json.dumps(guard_policy, ensure_ascii=False)}")

    # DECISION C / Owner PRIORITY 1：兼容性预检必须跑在**任何可写后端初始化之前**，
    # 而且要跑在 `ensure_workspace` 之前 —— 产品侧的 `verify()`（封板码，不许改）会
    # `sqlite3.connect(..., "ro")` 打开库，在 WAL 库里落下 -wal/-shm。实测（2026-10-22
    # 端到端 C/E 两例）：把它放在 ensure_workspace 之后，"被拒的一轮什么都没改"这条
    # 就不成立，因为被拒之前已经有人开过库了。库的位置直接用 marker 记的那条，
    # 不用 resolve()（resolve 本身就会触发上面那次打开）。
    marker_path = Path(env["workspace"]) / WORKSPACE_FILE
    marker = json.loads(marker_path.read_text(encoding="utf-8")) if marker_path.is_file() else {}
    database, database_from = recorded_database_path(Path(env["workspace"]), marker)

    # RC1-D13-29（Owner PHASE 1）：库里带着未合并的 WAL 时，先分清楚是"有人在用"
    # 还是"上次没收尾"，两件事的处置完全不同。这一步只看文件与进程事实，不开库。
    gate = wal_gate(database, Path(env["workspace"]), Path(env["runtime"]))
    print(f"[{APP_NAME}] WAL 状态 = {gate['state']} · 库 = {database}（{database_from}）"
          f"· 依据 = {gate.get('reason')}")
    if gate["state"] == WAL_IN_USE:
        raise StartupFailure(
            CODE_FOR_STATE[WAL_IN_USE],
            "这份数据库现在可能正被另一个实例使用（%s）。为避免同时写同一份库，"
            "本次启动停止；没有新建工作区、没有改库、没有删 WAL。请先关掉另一个窗口，"
            "确认它已经退出后再启动。" % gate.get("reason"),
            extra={"wal_state": gate["state"], "wal_reason": str(gate.get("reason") or ""),
                   "wal": {"reason_full": gate.get("reason"), "evidence": gate.get("evidence")}})
    if gate["state"] == WAL_RECOVERY_UNSAFE:
        raise StartupFailure(
            CODE_FOR_STATE[WAL_RECOVERY_UNSAFE],
            "数据库里有尚未合并的日志，但现在无法排除还有进程在用它（%s）。"
            "在这种情况下做恢复不安全，本次启动停止；库、WAL、配置都按原样保留。"
            % gate.get("reason"),
            extra={"wal_state": gate["state"], "wal_reason": str(gate.get("reason") or ""),
                   "wal": {"reason_full": gate.get("reason"), "evidence": gate.get("evidence")}})
    recovery_result = None
    if gate["state"] == WAL_RECOVERY_REQUIRED:
        if not getattr(args, "authorize_wal_recovery", False):
            # Owner PHASE 2：恢复只能在用户显式点「恢复数据库并继续」之后开始。
            # 文案由启动器出，外壳只负责原样显示这三个动作。
            raise StartupFailure(
                RECOVERY_CODE,
                "%s｜%s" % (RECOVERY_TITLE_CN, RECOVERY_EXPLANATION_CN),
                extra=recovery_flat_fields(gate))
        recovery_result = recover_wal(database, Path(env["workspace"]),
                                      Path(env["runtime"]), marker)
        # 打印的是检查点**自己的结果列**，不是"它返回了个状态"：busy/log/checkpointed
        # 三列没读回来的话，"收尾完成"就只是我们的一厢情愿。
        # 副本那一组才是有帧可合的时刻（PASSIVE 报回来的 log 就是 SQLite 接受的帧数）；
        # 原件那一组在 TRUNCATE 之后永远是 0/0/0，只看它就等于把"真实结果列"这条判据空转。
        cp = (recovery_result.get("steps") or {}).get("active_checkpoint") or {}
        pv = (recovery_result.get("steps") or {}).get("copy_passive") or {}
        steps = recovery_result.get("steps") or {}
        frames = recovery_result.get("frames") or {}

        def census_line(key: str) -> str:
            """把活动库的点算读成一句可比对的话；没有读数就说没有读数。"""
            census = (recovery_result.get("steps") or {}).get(key) or {}
            tables = census.get("tables") or {}
            numbers = [value for value in tables.values() if isinstance(value, int)]
            if not tables:
                return "无读数"
            return "%d 张表/合计 %d" % (len(numbers), sum(numbers))

        print(f"[{APP_NAME}] WAL 恢复 = {recovery_result['state']} · "
              f"{recovery_result.get('reason')} · 回滚证据 = "
              f"{recovery_result.get('rollback_dir')} · "
              f"检查点(副本) busy={pv.get('busy')} log={pv.get('log_frames')} "
              f"checkpointed={pv.get('checkpointed_frames')} complete={pv.get('complete')} · "
              f"检查点(活动) busy={cp.get('busy')} "
              f"log={cp.get('log_frames')} checkpointed={cp.get('checkpointed_frames')} "
              f"complete={cp.get('complete')} · "
              f"完整性 副本={steps.get('copy_integrity')} 活动={steps.get('active_integrity')} · "
              f"帧数 结构={frames.get('parsed_by_us')} "
              f"SQLite接受={frames.get('accepted_by_sqlite')} · "
              f"活动库记录 前={census_line('active_census_before')} "
              f"后={census_line('active_census_after')}")
        if recovery_result["state"] != WAL_RECOVERY_COMPLETE:
            # 五态各自有码：PHASE 1 要的是"能区分"，把 UNSAFE 折成 FAILED 会让人
            # 以为"恢复试过了没成"，而实际上根本还没动手。
            raise StartupFailure(
                CODE_FOR_STATE.get(recovery_result["state"], "WORKSPACE_WAL_RECOVERY_FAILED"),
                "安全恢复没能完成（%s）。%s回滚证据在 %s。" % (
                    recovery_result.get("reason"),
                    "已按快照保持原样，不会带着半完成的状态启动；"
                    if recovery_result.get("changed_the_active_database") is not True
                    else "已按验证过的快照回滚，并逐条核对了还原后的摘要；",
                    recovery_result.get("rollback_dir")),
                extra={"wal_recovery_state": str(recovery_result.get("state") or ""),
                       "wal_recovery_reason": str(recovery_result.get("reason") or ""),
                       "recovery_rollback_dir": str(recovery_result.get("rollback_dir") or ""),
                       "recovery_touched_active_database": str(
                           bool(recovery_result.get("changed_the_active_database"))).lower(),
                       "recovery_rollback_matched": str(bool(
                           (recovery_result.get("rollback") or {}).get(
                               "matches_original_hashes"))).lower(),
                       "wal_recovery": {
                           "state": recovery_result.get("state"),
                           "reason": recovery_result.get("reason"),
                           "rollback_dir": recovery_result.get("rollback_dir"),
                           "changed_the_active_database": recovery_result.get(
                               "changed_the_active_database"),
                           "checkpoint": (recovery_result.get("steps") or {}).get(
                               "active_checkpoint") or (recovery_result.get("steps") or {}).get(
                               "copy_checkpoint")}})
    preflight = preflight_workspace(database, marker)
    print(f"[{APP_NAME}] 兼容性预检 = {preflight['classification']} · 库 = {database}"
          f"（{database_from}）· 原字节未变 = {preflight.get('unchanged')}")
    if preflight["classification"] != SCHEMA_COMPATIBLE:
        raise StartupFailure(
            PREFLIGHT_CODES.get(preflight["classification"], "WORKSPACE_SCHEMA_UNSUPPORTED"),
            "%s｜库=%s｜%s" % (preflight["classification"], database,
                               preflight["detail_cn"] or preflight.get("detail") or ""))

    try:
        ws = ensure_workspace(Path(env["workspace"]), plan)
    except StartupFailure:
        raise
    except Exception as exc:  # 产品的存储层用它自己的异常说话；这里只负责换一双耳朵
        raise StartupFailure("WORKSPACE_UNAVAILABLE",
                             f"{type(exc).__name__}: {exc}") from exc
    print(f"[{APP_NAME}] 工作区 {ws.get('action')} · workspace_id={ws.get('workspace_id')} "
          f"· {ws.get('state') or ws.get('error') or ''}")

    first_run_registration = None
    if plan.get("consent") == "first_run_screen":
        roots = list(getattr(args, "first_run_library_roots", None) or [])
        if roots:
            # 建表在产品自己的 lifespan 里（uvicorn 起服务才跑），所以登记放到后台线程等它就绪：
            # 这里不自己建表（那是绕过封板初始化），也绝不因为"晚了"就静默不登记。
            first_run_registration = {
                "thread_started": True, "requested": [str(item) for item in roots]}
            threading.Thread(
                target=wait_and_register_first_run_libraries, daemon=True,
                name="histora-first-run-libraries",
                args=(app, roots, ws.get("workspace_id"),
                      args.first_run_report_file)).start()
        elif args.first_run_report_file:
            report = {"schema": "histora-first-run-registration/v1",
                      "workspace_id": ws.get("workspace_id"), "requested": [],
                      "registered": [], "failed": [], "status": "NONE_REQUESTED",
                      "count_registered": 0, "count_failed": 0}
            write_port_file(args.first_run_report_file, report)
            first_run_registration = report

    write_port_file(args.port_file, {
        "schema": PORT_FILE_SCHEMA,
        "port": port, "base_url": base_url, "pid": os.getpid(),
        "python_pid": os.getpid(), "bootloader_pid": parent_process_id(),
        "owner_nonce": args.owner_nonce, "shell_pid": args.parent_pid,
        "workspace": str(env["workspace"]), "workspace_action": ws.get("action"),
        "workspace_id": ws.get("workspace_id"), "ui_root": str(dist),
        "workspace_root_source": ws.get("root_source"), "workspace_reason": ws.get("reason"),
        "workspace_consent": ws.get("consent"),
        # P3 要把"人挑的位置"与"实际用的位置"分开核：数据库是工作空间根派生的，
        # 史料库是人另选的、各自有 library_id 与 marker。这里把两侧都交出去。
        "workspace_database_path": str(first_run_database_path(env["workspace"])),
        "first_run_library_roots": json.dumps(
            list(getattr(args, "first_run_library_roots", None) or []), ensure_ascii=False),
        "first_run_report_file": str(args.first_run_report_file or "")})

    if args.no_browser:
        # 外壳自己轮 /health、自己开窗；这里再开一个线程只是无人消费的证据。
        print(f"[{APP_NAME}] 无浏览器模式 · 服务地址 {base_url}（进程退出即停止）")
    else:
        def opener() -> None:
            ok, detail = wait_until_healthy(base_url)
            print(f"[{APP_NAME}] 健康检查 {'通过' if ok else '失败'}：{detail[:160]}")
            if ok:
                webbrowser.open(base_url + "/")
            else:
                print(f"[{APP_NAME}] 未打开浏览器：后端没起来，请查看上面的日志")

        threading.Thread(target=opener, daemon=True).start()
        print(f"[{APP_NAME}] 服务地址 {base_url}（关闭此窗口即停止）")

    import uvicorn

    config = uvicorn.Config(app, host="127.0.0.1", port=port,
                            log_level="info", access_log=False)
    server = uvicorn.Server(config)
    # 从这里起 `/api/desktop/shutdown` 才真的能安排退出（在那之前它具名回 409）。
    shutdown_holder["server"] = server

    if args.parent_pid:
        def watch_parent() -> None:
            while True:
                time.sleep(1.0)
                if not parent_alive(args.parent_pid):
                    print(f"[{APP_NAME}] 父进程 {args.parent_pid} 已退出，本机服务随之停止")
                    server.should_exit = True
                    return

        threading.Thread(target=watch_parent, daemon=True).start()

    try:
        if listener is not None:
            server.run(sockets=[listener])
            listener.close()
        else:
            server.run()
    except OSError as exc:
        raise StartupFailure("PORT_ALREADY_IN_USE", f"serve 阶段绑定失败：{exc}") from exc
    # PHASE 6：正常退出的有界收尾。跳过或失败都照实印出来（不隐藏），
    # 但它绝不是恢复的替代品 —— 恢复只在用户点了「恢复数据库并继续」那一轮里做。
    try:
        closure = shutdown_checkpoint(database, Path(env["workspace"]), Path(env["runtime"]))
    except Exception as exc:  # noqa: BLE001 - 收尾出任何意外都不能把正常退出改成崩溃
        closure = {"attempted": False, "reason": "CLOSURE_CRASHED",
                   "state_at_shutdown": None, "steps": [], "complete": False,
                   "error": "%s: %s" % (type(exc).__name__, exc)}
    print(f"[{APP_NAME}] 关闭收尾 = {closure['reason']} · 判定 {closure.get('state_at_shutdown')}"
          f" · 收尾完成={closure.get('complete')} · 这一步不是恢复的替代品"
          + "".join("\n[%s]   检查点 %s：busy=%s log=%s checkpointed=%s executed=%s"
                    % (APP_NAME, step.get("mode"), step.get("busy"), step.get("log_frames"),
                       step.get("checkpointed_frames"), step.get("executed"))
                    for step in closure.get("steps") or []))
    return 0


if __name__ == "__main__":
    sys.exit(main())
