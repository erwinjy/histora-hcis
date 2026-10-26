//! Histora 桌面外壳（D1-1 + D1-2）。
//!
//! D1-2 补的是**信任边界**，不是功能。核心一句话：**绝不因为某个端口上有人应答就当是自己的后端。**
//!
//! 1. 归属证明（三方交叉，缺一即拒）：
//!    - 端口由外壳协商并**显式交给**运行时，运行时 bind 不上就具名报 `PORT_ALREADY_IN_USE`，
//!      不再悄悄换一个端口 —— 端口文件出现即代表那个监听套接字此刻被我们拉起的那个进程持有。
//!    - 端口文件必须带本轮 `owner_nonce`、`shell_pid`、`bootloader_pid`、`python_pid` 与 schema；
//!      进程归属按**实测拓扑**判定：一层（写文件者=本外壳的直接子进程、其父=本外壳）或
//!      双层（写文件者的父=本外壳的直接子进程，PyInstaller 若改成 bootloader→python 形态）
//!      都接受，两种都不匹配就是"不在我们拥有的进程树里"，直接拒。
//!    - **应答本身**要回显同一个 nonce（`x-histora-owner` 头）。光验文件只能证明"谁写了文件"，
//!      证明不了"此刻在这个端口上回话的是同一个进程"。
//! 2. 单一实例：锁文件 `create_new` 独占创建；第二实例**明确拒绝**（策略是选择，不是巧合），
//!    在自己的窗口里写明原因，不干扰第一个实例。锁里记活的 PID，死锁可回收。
//! 3. 有界：端口文件/启动错误文件等待、/health 等待、重启次数全部有上限；超时先杀**自己拥有的**
//!    进程树再报错，绝不为了腾端口去动别人的进程（Owner: Never kill an unrelated service）。
//! 4. 错误必须落在窗口里：错误码进**窗口标题**（Win32 可测），中文说明与详情进启动页 DOM。
//!    绝不为了报错去开浏览器，也不要求用户看控制台。
//! 5. 工作区不可用只**如实转达**产品给出的 state / allowed_actions：外壳不建工作区、
//!    不挑工作区，绝不回落到 HOME / TEMP / %APPDATA% / 开发根。

#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

use std::fs;
use std::io::{Read, Write};
use std::net::{TcpListener, TcpStream};
use std::path::PathBuf;
use std::process::{Child, Command, Stdio};
use std::sync::atomic::{AtomicU8, Ordering};
use std::sync::Mutex;
use std::thread;
use std::time::{Duration, Instant};

use tauri::{AppHandle, Manager, RunEvent};

#[cfg(windows)]
use std::os::windows::process::CommandExt;

const RUNTIME_DIR: &str = "histora-runtime";
const RUNTIME_EXE: &str = "HCIS-Runtime.exe";
const WINDOW_LABEL: &str = "main";
const PRODUCT_TITLE: &str = "Histora — 历史因果情报系统";
const PORT_FILE_SCHEMA: &str = "histora-port-file/v1";
const ERROR_FILE_SCHEMA: &str = "histora-startup-error/v1";
const DEFAULT_PORT_WAIT: Duration = Duration::from_secs(45);
const DEFAULT_HEALTH_WAIT: Duration = Duration::from_secs(90);
/// 等用户在恢复屏上做选择的时间。默认给得很宽（15 分钟）：这是给人看的界面，
/// 不是外壳之间的握手。env 只能改短它（`bounded_wait` 的既有语义），验收用它跑一轮。
const DEFAULT_RECOVERY_WAIT: Duration = Duration::from_secs(900);
/// RC1-D13-29：未合并 WAL 的四种具名状态 + 用户侧两种"没有开始恢复"的收尾。
/// 文案与开关都来自启动器写在 startup-error 文件里的扁平字段；外壳不自己编文案，
/// 也不自己拼命令行开关（那等于把"用户显式授权"这条门挪进外壳手里）。
const RECOVERY_REQUIRED: &str = "WORKSPACE_WAL_RECOVERY_REQUIRED";
const RECOVERY_UNSAFE: &str = "WORKSPACE_WAL_RECOVERY_UNSAFE";
const RECOVERY_FAILED: &str = "WORKSPACE_WAL_RECOVERY_FAILED";
const DATABASE_IN_USE: &str = "WORKSPACE_DATABASE_IN_USE";
const RECOVERY_CANCELLED: &str = "WAL_RECOVERY_CANCELLED_BY_USER";
const RECOVERY_NO_DECISION: &str = "WAL_RECOVERY_NO_DECISION";
const RECOVERY_OFFER_UNREADABLE: &str = "WAL_RECOVERY_OFFER_UNREADABLE";
/// D1-3 P3（Owner 2026-10-24）：首启的中文文案、要传的开关、落点事实都由启动器交出，
/// 外壳只把它摆出来并接住一次点击。外壳**不自己拼** `--first-run-*` 参数（同恢复开关的理由）。
const FIRST_RUN_REQUIRED: &str = "WORKSPACE_FIRST_RUN_SELECTION_REQUIRED";
const FIRST_RUN_CANCELLED: &str = "WORKSPACE_FIRST_RUN_CANCELLED_BY_USER";
const FIRST_RUN_NO_DECISION: &str = "WORKSPACE_FIRST_RUN_NO_DECISION";
const FIRST_RUN_OFFER_UNREADABLE: &str = "WORKSPACE_FIRST_RUN_OFFER_UNREADABLE";
/// 页面把「创建工作空间」送进来却没带上位置。这一支**不许**退到出厂默认位置：
/// 那正是 Owner 要挡的"静默新建默认工作区"（空串到了启动器那边会被当成没给，
/// 于是 `root_source` 落回 packaged_default ⇒ 在没人选过的地方建库建身份）。
const FIRST_RUN_INCOMPLETE: &str = "WORKSPACE_FIRST_RUN_SELECTION_INCOMPLETE";
/// 启动器那侧 `validate_first_run_request` 会具名报的落点问题。外壳把它们**归成一个具名码**
/// （不是折进 RUNTIME_START_FAILED），具体那一条由详情原样带着启动器自己的中文。
const FIRST_RUN_TARGET_REFUSED: &str = "WORKSPACE_FIRST_RUN_TARGET_REFUSED";
/// 上面那一个具名码收的就是这十二条 —— 它们是启动器 `validate_first_run_request`
/// 的整个词汇表。这张表与那份函数逐条对齐由量具双向核对（`desktop/d1/d13p3_measure.py`）：
/// 任何一边改名，另一边就红，不会留下"新造的拒绝理由被折成通用启动失败"这种缝。
const FIRST_RUN_TARGET_CODES: [&str; 12] = [
    "FIRST_RUN_TARGET_UNREACHABLE", "FIRST_RUN_TARGET_UNLISTABLE",
    "FIRST_RUN_TARGET_IS_A_WORKSPACE", "FIRST_RUN_TARGET_NOT_EMPTY",
    "FIRST_RUN_TARGET_NOT_WRITABLE", "FIRST_RUN_TARGET_IS_REPARSE_POINT",
    "FIRST_RUN_TARGET_SPACE_UNKNOWN", "FIRST_RUN_TARGET_NO_SPACE",
    "FIRST_RUN_LIBRARY_ROOT_UNRESOLVABLE", "FIRST_RUN_LIBRARY_ROOT_DUPLICATE",
    "FIRST_RUN_LIBRARY_ROOT_NESTED", "FIRST_RUN_LIBRARY_MARKER_ORPHAN",
];
/// 首配屏的四个动作：Owner 逐字钉了「创建工作空间」，另两个是本地展开与拒绝。
/// 「选择…」那三个按钮是外壳自己的控件（它们不建任何数据），所以不在这里。
const FIRST_RUN_ACTION_LABELS: [&str; 3] = ["创建工作空间", "查看详情", "取消"];
const DEFAULT_FIRST_RUN_WAIT: Duration = Duration::from_secs(900);
fn first_run_wait() -> Duration { bounded_wait("HISTORA_FIRST_RUN_WAIT_SECS", DEFAULT_FIRST_RUN_WAIT) }

/// 外壳要**据以行动**的几条：屏面主文案 + 四个命令行开关的拼写 + 库落点的两段。
/// 开关的字面值一律来自启动器（同恢复开关的理由：两处各拼一遍，迟早拼出启动器不认的参数）。
const FIRST_RUN_LOGIC_KEYS: [&str; 8] = [
    "firstrun_title", "firstrun_explanation", "firstrun_flag", "firstrun_root_flag",
    "firstrun_library_flag", "firstrun_report_flag", "firstrun_db_dir", "firstrun_db_file",
];
/// 只给页面显示的中文：外壳不解读，但**每一条都必须在场且非空** —— 少一条就不给这一屏，
/// 免得拿半份文案拼出一屏"看起来完整"的首配界面。
const FIRST_RUN_TEXT_KEYS: [&str; 17] = [
    "firstrun_db_note", "firstrun_marker_name",
    "firstrun_pick_workspace", "firstrun_pick_primary", "firstrun_pick_additional",
    "firstrun_label_workspace", "firstrun_label_database", "firstrun_label_libraries",
    "firstrun_label_facts", "firstrun_hint_not_chosen", "firstrun_consent_note",
    "firstrun_remove_library",
    "firstrun_label_state", "firstrun_label_default_root", "firstrun_label_target_exists",
    "firstrun_label_free_space", "firstrun_label_path_purity",
];
/// 三个动作按键名读、按位置交给页面（按钮语义绑位置，所以文案要逐字对上）。
const FIRST_RUN_ACTION_KEYS: [&str; 3] =
    ["firstrun_action_1", "firstrun_action_2", "firstrun_action_3"];
/// 这一轮**只读**量到的磁盘事实。允许"没有读数"（空串 / `无`），不允许整条缺席：
/// 缺席说明这份首配屏不是本启动器交出的那一版。
const FIRST_RUN_FACT_KEYS: [&str; 10] = [
    "firstrun_state", "firstrun_default_root", "firstrun_database_path",
    "firstrun_library_marker", "firstrun_root_exists", "firstrun_entry_count",
    "firstrun_entries", "firstrun_free_bytes", "firstrun_volume_anchor", "firstrun_reparse",
];
/// 上面那十条里被外壳**据以行动**的三条：状态决定这一屏能不能摆（`FIRST_RUN_SETUP_STATES`），
/// 默认位置与库路径用来对账（`first_run_join` 那句差分校验）。
/// 这三条空值不成 —— "没有读数"对剩余空间是合法回答，对"这一屏该不该摆出来"不是。
/// 清单归清单（一条数组），这一张是它的子集；子集与全集的一致性由单元两侧各钉一次。
const FIRST_RUN_JUDGED_FACT_KEYS: [&str; 3] = [
    "firstrun_state", "firstrun_default_root", "firstrun_database_path",
];
/// 交给页面的那份内容里不许出现命令行开关：能读到开关的脚本，等于把"要不要建工作区"
/// 交给了 DOM（同恢复屏那条判据）。
const FIRST_RUN_FLAG_KEYS: [&str; 4] = ["firstrun_flag", "firstrun_root_flag",
                                       "firstrun_library_flag", "firstrun_report_flag"];
/// 只有这两种状态能摆出「创建工作空间」这一屏。Owner PHASE 1 的铁律是"状态 3–5 绝不当成
/// 新装"；启动器那条纯函数已经把过关，这里是**渲染点**上的第二道 —— 两道都读同一份状态名，
/// 少任何一道都能被单元打红。
const FIRST_RUN_SETUP_STATES: [&str; 2] =
    ["fresh_no_configuration", "explicit_new_workspace_requested"];
/// 「选择…」对话框的归属：kind → 启动器交出的那句中文（kind 由页面点名，中文不许页面编）。
const FIRST_RUN_PICKER_KEYS: [(&str, &str); 3] = [
    ("workspace", "firstrun_pick_workspace"),
    ("primary", "firstrun_pick_primary"),
    ("additional", "firstrun_pick_additional"),
];

/// 端口被别人抢先占用时重新协商的上限（同一轮启动内，不是崩溃重启）。
const MAX_PORT_NEGOTIATIONS: usize = 3;
const MAX_RELAUNCH: usize = 2;
/// 锁文件内容不可读时，按陈旧回收前必须等满的秒数。
const LOCK_STALE_SECS: u64 = 300;
/// 外壳自身建不出窗口时的退出码。不是 101：101 是 Rust panic 的码，
/// 用它就等于把"外壳报告了一个具名失败"和"外壳崩了"混成同一件事（RC1-D13-2 实测）。
const EXIT_SHELL_BUILD_FAILED: i32 = 70;
#[cfg(windows)]
const CREATE_NO_WINDOW: u32 = 0x0800_0000;

/// 等待上限是代码里的常量；env 只能把它**改短**（验收要在一轮里跑完八个错误码），
/// 不能改成"无限等"。这是外壳的取舍，报告里按实际生效值记录。
fn bounded_wait(key: &str, fallback: Duration) -> Duration {
    let cap = fallback.as_secs().max(1);
    match std::env::var(key).ok().and_then(|v| v.parse::<u64>().ok()) {
        Some(seconds) if seconds >= 1 && seconds <= cap => Duration::from_secs(seconds),
        _ => fallback,
    }
}

fn port_wait() -> Duration { bounded_wait("HISTORA_PORT_WAIT_SECS", DEFAULT_PORT_WAIT) }
fn health_wait() -> Duration { bounded_wait("HISTORA_HEALTH_WAIT_SECS", DEFAULT_HEALTH_WAIT) }
fn recovery_wait() -> Duration { bounded_wait("HISTORA_RECOVERY_WAIT_SECS", DEFAULT_RECOVERY_WAIT) }
/// 等后端"自己收尾完再退出"的时间。随包启动器那侧的检查点本身是有界的（8 秒），
/// 加上 FastAPI 自己的关停，25 秒足够；超时就退回终止，不无限等一个可能已经卡死的进程。
const DEFAULT_GRACEFUL_STOP: Duration = Duration::from_secs(25);
fn graceful_stop_wait() -> Duration { bounded_wait("HISTORA_GRACEFUL_STOP_SECS", DEFAULT_GRACEFUL_STOP) }

/// 稳定机器可读码 + 中文人话。code 进标题，message 与 detail 进页面。
fn describe(code: &str) -> (String, String) {
    let (message, hint) = match code {
        "RUNTIME_MISSING" => ("找不到随包的本地服务程序，无法启动".to_string(),
            "安装目录里的 histora-runtime/HCIS-Runtime.exe 缺失或改名了；不会被换成别处的程序。".to_string()),
        "RUNTIME_RESOURCES_INCOMPLETE" => ("本地服务程序缺少随包资源，无法启动".to_string(),
            "_internal 资源目录或随包前端不在安装位置；这类残缺必须重装，不能改用开发机上的副本。".to_string()),
        "RUNTIME_DIR_UNWRITABLE" => ("本地服务程序的运行目录不可写".to_string(),
            "外壳需要在安装目录的 runtime/ 下写端口与日志；这里不可写就停止，不会改写到 TEMP。".to_string()),
        "RUNTIME_START_FAILED" => ("本地服务进程启动失败".to_string(),
            "系统拒绝创建该进程；通常是不完整的安装或被安全软件拦截。".to_string()),
        "RUNTIME_WAIT_FAILED" => ("无法等待本地服务进程的状态".to_string(), "系统调用失败。".to_string()),
        "PORT_FILE_MISSING" => ("本地服务没有交出自己的端口信息".to_string(),
            "等待超时。日志落点见详情；不会退回到猜测端口。".to_string()),
        "PORT_FILE_INVALID" => ("本地服务交回的端口信息不可信".to_string(),
            "端口文件缺 schema/nonce，或端口不在本机回环地址上；外壳拒绝据此连接。".to_string()),
        "PORT_ALREADY_IN_USE" => ("协商好的本机端口已被其他程序占用".to_string(),
            "外壳会重新换一个端口再试；多次都失败说明本机端口资源紧张，不会去杀别人的进程腾位置。".to_string()),
        "OWNERSHIP_MISMATCH" => ("该端口上的应答不属于本次启动的本地服务，已拒绝连接".to_string(),
            "端口文件或 HTTP 归属凭据与本轮启动的不一致；宁可启动失败，也不会连到别人的服务上。".to_string()),
        "BACKEND_HEALTH_TIMEOUT" => ("本地服务在规定时间内没有就绪".to_string(),
            "详情里是日志尾部；数据没有被改动。".to_string()),
        "BACKEND_UNEXPECTED_EXIT" => ("本地服务在运行中退出了".to_string(),
            "外壳只会重启自己拉起的进程，不会去接管别的服务端口。".to_string()),
        "WORKSPACE_UNAVAILABLE" => ("工作区不可用（数据没有被改动，也不会另建工作区）".to_string(),
            "产品如实报告的 state 见详情；外壳不会挑一个能写的地方顶上。".to_string()),
        "WORKSPACE_CONFIGURED_ROOT_UNAVAILABLE" =>
            ("上一个有效配置里的工作区现在到不了，已拒绝启动（没有另建工作区）".to_string(),
             "详情里有原工作区的路径与 workspace_id。三条安全做法：把原来的磁盘接回去、\
              或把目录放回原位后重新启动；或用 --workspace-root 明确告诉我它搬到了哪里\
              （我会先核对 workspace_id 再接管）；或从备份恢复。在你确认位置之前，\
              我不会新建空工作区、不会新建空数据库、不会生成新的 workspace_id，\
              也不会改写上一个有效配置。".to_string()),
        "WORKSPACE_IDENTITY_MISMATCH" =>
            ("指定位置里的工作区与原配置不是同一个，已拒绝接管".to_string(),
             "详情里有两个 workspace_id。确认你真的要换到另一个工作区，再带 --ack-workspace-switch \
              重新启动；外壳不会自己挑一个身份顶上去。".to_string()),
        "WORKSPACE_MARKER_CORRUPT" => ("工作区标记 workspace.json 读不出来，已拒绝启动".to_string(),
            "外壳不会重建这个文件来蒙过去；详情里是读取失败的原因。可以从备份恢复，\
              或用 --workspace-root 指向仍完好的那份工作区。".to_string()),
        "WORKSPACE_SCHEMA_MIGRATION_REQUIRED" =>
            ("这是一个需要迁移的旧版（RC0）工作区，本次启动没有改动它".to_string(),
             "详情里列出缺哪些表、哪些列。当前版本要读你的史料，必须先做一次显式授权的迁移。\
              本次启动没有添加表或列、没有改写数据库、没有另建工作区或新数据库，\
              原库字节未变。请先备份再决定迁移；不迁移时可仍用兼容的旧版本继续工作。".to_string()),
        "WORKSPACE_SCHEMA_UNSUPPORTED" =>
            ("这个工作区的数据库结构当前版本认不出或读不出，已拒绝打开".to_string(),
             "可能是更新版本写过的库、损坏的库，或带着未合并 WAL 日志的库。\
              当前版本不会猜结构，也不会降级改写你的库；详情里有具体分类。".to_string()),
        RECOVERY_REQUIRED =>
            ("检测到尚未合并的数据库日志，等待你确认是否安全恢复".to_string(),
             "本次启动没有改动数据库、WAL 或配置，也不会新建空工作区顶替。\
              恢复屏上的三个动作由本地服务给出；在你明确选择「恢复数据库并继续」之前不会动手，\
              选择「取消」则原样保留（详情里有回滚与取证说明）。".to_string()),
        RECOVERY_UNSAFE =>
            ("数据库里有未合并的日志，但无法排除还有进程在用它，已拒绝恢复".to_string(),
             "分不清「有人在用」和「上次没收尾」时不做恢复：库、WAL、配置按原样保留。\
              请确认所有 Histora 窗口都已退出后重新启动。".to_string()),
        DATABASE_IN_USE =>
            ("这份数据库现在可能正被另一个实例使用，已拒绝启动".to_string(),
             "同时写同一份库会互相写坏；本次没有新建工作区、没有改库、没有删 WAL。\
              请先关掉另一个窗口，确认它已退出后再启动。".to_string()),
        RECOVERY_FAILED =>
            ("安全恢复未完成，已按恢复前的快照保持原样".to_string(),
             "恢复先在受控副本上验证，验证不过不会替换活动库；详情里是具名原因与回滚证据位置。\
              不会带着半完成的状态启动。".to_string()),
        RECOVERY_CANCELLED =>
            ("已取消数据库恢复，数据按原样保留".to_string(),
             "取消不会改动数据库或它的 WAL，也不会新建工作区；下次启动仍会给出同一个恢复屏。".to_string()),
        RECOVERY_NO_DECISION =>
            ("没有收到你的选择，恢复没有开始".to_string(),
             "等待窗口内没有任何动作，因此没有以恢复开关再启动一次；库、WAL、配置原样保留。".to_string()),
        RECOVERY_OFFER_UNREADABLE =>
            ("恢复屏的中文文案没有从本地服务读出来，已拒绝显示恢复动作".to_string(),
             "外壳不会自己编文案或自己拼命令行开关去动你的库：读不到恢复屏就不给按钮。\
              详情里是启动错误文件的落点。".to_string()),
        FIRST_RUN_REQUIRED =>
            ("第一次运行：先确认研究数据放在哪里（这一步由你点，不由程序替你选)".to_string(),
             "在你确认位置并点「创建工作空间」之前，不会建研究数据库、不会建史料库、不会生成新的 \
              workspace_id，也不会先把默认目录建好等你。位置由窗口里的「选择…」按钮挑，\
              研究数据库的位置会随工作空间位置一起显示出来。".to_string()),
        FIRST_RUN_CANCELLED =>
            ("已取消第一次运行的工作区创建，没有留下任何研究数据".to_string(),
             "取消不建目录、不建库、不登记史料库、不改写配置指针；下次启动会给出同一个首配屏。".to_string()),
        FIRST_RUN_NO_DECISION =>
            ("没有收到你的选择，工作区没有创建".to_string(),
             "等待窗口内没有任何动作，因此没有再拉起本地服务去建任何东西；\
              默认位置没有被自动启用。下次启动会给出同一个首配屏。".to_string()),
        FIRST_RUN_INCOMPLETE =>
            ("「创建工作空间」没有带上位置，工作区没有创建".to_string(),
             "外壳拒绝拿一个空位置去启动创建那一轮 —— 空位置会退回到出厂默认目录，\
              那正是这一屏要避免的「由程序替你选」。请先用「选择…」挑好位置。".to_string()),
        FIRST_RUN_TARGET_REFUSED =>
            ("你选的位置不能用来创建工作区，本次没有建任何东西".to_string(),
             "具体那一条写在详情里（由本地服务核对落点后给出）。落点里已有别人的文件、\
              已经是一个 Histora 工作区、史料库标记无主、目录不可写、位置在 junction/符号链接下面、\
              剩余空间不足或读不出来 —— 这些都只会拒绝，不会覆盖、不会清场、也不会换个位置继续。".to_string()),
        FIRST_RUN_OFFER_UNREADABLE =>
            ("首配屏的内容没有从本地服务读出来，已拒绝给出「创建工作空间」".to_string(),
             "外壳不会自己编文案、自己拼命令行开关去建你的研究数据：读不出一份完整的首配屏，\
              这一屏就不显示。详情里是缺了哪一条，以及启动错误文件的落点。".to_string()),
        "APP_CONFIG_UNREADABLE" => ("上一个有效配置（app.json）读不出来，已拒绝启动".to_string(),
            "配置指针是「工作区在哪里」的唯一凭据；读不出来就停，不会当成没配置过而新建工作区。".to_string()),
        "WORKSPACE_PERMISSION_DENIED" => ("工作区所在目录不可写".to_string(),
            "请检查工作区路径的权限，或先在设置里换一个位置；外壳不会自动改路径。".to_string()),
        "ALREADY_RUNNING" => ("已经有一个 Histora 在运行".to_string(),
            "第二个实例被明确拒绝：两个窗口共用一个后端会互相写坏同一个工作区。".to_string()),
        "NAVIGATE_REFUSED" => ("应用窗口无法打开本机界面".to_string(),
            "窗口本身在，但导航被拒绝；不会改用外部浏览器顶上。".to_string()),
        other => (format!("启动失败（{other}）"), String::new()),
    };
    (message, hint)
}

/// 运行时写在 startup-error 文件里的具名码 → 外壳对外承诺的错误码。
fn mapped_startup_error(code: &str) -> &'static str {
    // 首配落点核对的十二条各有一个具名理由，但对窗口来说它们是同一件事：
    // 「你选的位置不能用，这次什么都没建」。归成一个具名码，具体那一条留在详情里原样显示。
    if FIRST_RUN_TARGET_CODES.contains(&code) {
        return FIRST_RUN_TARGET_REFUSED;
    }
    match code {
        "PORT_ALREADY_IN_USE" => "PORT_ALREADY_IN_USE",
        "WORKSPACE_UNWRITABLE" => "WORKSPACE_PERMISSION_DENIED",
        "WORKSPACE_UNAVAILABLE" => "WORKSPACE_UNAVAILABLE",
        "WORKSPACE_CONFIGURED_ROOT_UNAVAILABLE" => "WORKSPACE_CONFIGURED_ROOT_UNAVAILABLE",
        "WORKSPACE_IDENTITY_MISMATCH" => "WORKSPACE_IDENTITY_MISMATCH",
        "WORKSPACE_MARKER_CORRUPT" => "WORKSPACE_MARKER_CORRUPT",
        "WORKSPACE_SCHEMA_MIGRATION_REQUIRED" => "WORKSPACE_SCHEMA_MIGRATION_REQUIRED",
        "WORKSPACE_SCHEMA_UNSUPPORTED" => "WORKSPACE_SCHEMA_UNSUPPORTED",
        RECOVERY_REQUIRED => RECOVERY_REQUIRED,
        FIRST_RUN_REQUIRED => FIRST_RUN_REQUIRED,
        RECOVERY_UNSAFE => RECOVERY_UNSAFE,
        RECOVERY_FAILED => RECOVERY_FAILED,
        DATABASE_IN_USE => DATABASE_IN_USE,
        "APP_CONFIG_UNREADABLE" => "APP_CONFIG_UNREADABLE",
        "RESOURCES_INCOMPLETE" => "RUNTIME_RESOURCES_INCOMPLETE",
        _ => "RUNTIME_START_FAILED",
    }
}

struct Shell(Mutex<Option<Child>>);
/// 本轮成功起来的后端落点（端口 + 归属凭据）。退出时要靠它走"正常关闭"那条通道，
/// 而不是每次都 `taskkill` —— 后者实测会留下未合并 WAL，把每一次正常关窗变成下一次
/// 启动要恢复的理由（Owner PHASE 6 要的正是把这两件事分开）。
struct Endpoint(Mutex<Option<(u16, String)>>);
struct Life(Mutex<Life_state>);
struct Life_state {
    shutting_down: bool,
    healthy: bool,
    owned_python_pid: Option<u32>,
}

/// 恢复屏上用户那一次点击的落点。0 = 还没选；1 = 「恢复数据库并继续」；2 = 「取消」。
/// 用 AtomicU8 而不是往 AppHandle 里塞状态：页面 eval 打进来的命令与本外壳的等待循环
/// 不在同一个线程上，而"选过一次"必须是**这一轮**的事实（每次渲染恢复屏前会归零）。
static WAL_DECISION: AtomicU8 = AtomicU8::new(WAL_DECISION_WAITING);
const WAL_DECISION_WAITING: u8 = 0;
const WAL_DECISION_AUTHORIZE: u8 = 1;
const WAL_DECISION_CANCEL: u8 = 2;

/// 恢复屏上的「查看详情」由页面自己展开，唯一进 Rust 的动作是这两个决定。
/// 未知取值不改动已记录的决定（页面被别的脚本碰一下，不该把"取消"翻成"恢复"）。
#[tauri::command]
fn wal_recovery_decision(decision: String) -> &'static str {
    match decision.as_str() {
        "authorize" => WAL_DECISION.store(WAL_DECISION_AUTHORIZE, Ordering::SeqCst),
        "cancel" => WAL_DECISION.store(WAL_DECISION_CANCEL, Ordering::SeqCst),
        other => eprintln!("[Histora] 恢复屏收到未知动作 {other:?}，已忽略"),
    }
    match WAL_DECISION.load(Ordering::SeqCst) {
        WAL_DECISION_AUTHORIZE => "authorize",
        WAL_DECISION_CANCEL => "cancel",
        _ => "waiting",
    }
}

fn read_recovery_decision() -> u8 { WAL_DECISION.load(Ordering::SeqCst) }
fn reset_recovery_decision() { WAL_DECISION.store(WAL_DECISION_WAITING, Ordering::SeqCst) }

/// 恢复屏需要读出来的扁平字段（启动器写进 startup-error 文件顶层的那些）。
#[derive(Clone, PartialEq, Debug)]
struct WalOffer {
    title: String,
    explanation: String,
    actions: Vec<String>,
    flag: String,
}

/// 恢复屏的动作数必须是 3：「恢复数据库并继续 / 查看详情 / 取消」，一个不多一个不少。
/// 这一条在两处各自钉住（启动器的 `RECOVERY_ACTIONS_CN` 与页面的 `given.length !== 3`）：
/// 两处各自都会红，而不是"一边放宽、另一边悄悄少一个按钮"。少了「取消」尤其不能接受 ——
/// 那一屏就变成了"要么恢复、要么关掉程序"。
const RECOVERY_ACTION_COUNT: usize = 3;
/// Owner 的 PHASE 2 把那三个动作逐字钉住了，而页面上的按钮是**按位置**决定它发哪个决定的
/// （第一个=授权、第三个=取消）。所以外壳必须逐字核对文案：文案一旦对不上，
/// 位置与语义就会错位——那会让「取消」发出授权。对不上就整屏不渲染（fail closed），
/// 而不是照原样显示。启动器侧有同名的常量与判据，两边各钉一次。
const RECOVERY_ACTION_LABELS: [&str; RECOVERY_ACTION_COUNT] =
    ["恢复数据库并继续", "查看详情", "取消"];

/// 纯函数：把启动错误文件的**文本**换成恢复屏内容。
/// 少任何一个字段就是"读不出一份完整的恢复屏"，返回 None 让调用方按具名失败处理 ——
/// 外壳不会用一半文案拼一屏出来，更不会自己补一个「恢复」按钮（Owner PHASE 2）。
fn parse_recovery_offer(text: &str) -> Option<WalOffer> {
    let payload = serde_like::new(text.to_string())?;
    if payload.text("schema")? != ERROR_FILE_SCHEMA {
        return None;
    }
    let mut actions = Vec::new();
    for index in 1..=RECOVERY_ACTION_COUNT {
        match payload.text(&format!("recovery_action_{index}")) {
            Some(action) if !action.trim().is_empty() => actions.push(action),
            _ => return None,
        }
    }
    // 位置与语义必须逐字对上（见 RECOVERY_ACTION_LABELS 的注释）：对不上就整屏不渲染。
    if actions.iter().enumerate().any(|(index, value)| *value != RECOVERY_ACTION_LABELS[index]) {
        return None;
    }
    let title = payload.text("recovery_title")?;
    let explanation = payload.text("recovery_explanation")?;
    let flag = payload.text("recovery_flag")?;
    if title.trim().is_empty() || explanation.trim().is_empty() || flag.trim().is_empty() {
        return None;
    }
    Some(WalOffer { title, explanation, actions, flag })
}

/// 恢复屏等待循环的**一步**：读一次探针 + 一次截止判断，给出"继续等"还是"按哪个收尾"。
/// 拆成纯函数是为了三种收尾都能被单元注入（真的等满 15 分钟不是测试手段）；
/// 探针优先于到点：用户在最后一刻点下按钮时，恢复要按他的点击走，
/// 不是按两个事件之间谁先被采到。
#[derive(Clone, PartialEq, Debug)]
enum RecoveryChoice {
    Authorize,
    Cancel,
    NoDecision,
}

fn recovery_step(probe: u8, expired: bool) -> Option<RecoveryChoice> {
    match probe {
        WAL_DECISION_AUTHORIZE => Some(RecoveryChoice::Authorize),
        WAL_DECISION_CANCEL => Some(RecoveryChoice::Cancel),
        _ if expired => Some(RecoveryChoice::NoDecision),
        _ => None,
    }
}

fn main() {
    eprintln!("[Histora] main 进入");
    // 顺序就是语义：锁在**建窗口之前**拿。放在 setup 里（窗口已在建）的话，
    // 第二实例会先撞上 WebView2 目录争用而 build 失败，拒绝永远显示不到窗口里。
    let prelock = pre_acquire_lock();
    let refusal_profile = match &prelock {
        PreLock::Refused { profile, .. } => profile.clone(),
        _ => None,
    };
    if let Some(dir) = &refusal_profile {
        let _ = fs::create_dir_all(dir);
        std::env::set_var("WEBVIEW2_USER_DATA_FOLDER", dir);
        eprintln!("[Histora] 本实例已判定为重复启动，改用独立 WebView2 目录：{}", dir.display());
    }

    let built = tauri::Builder::default()
        .manage(Shell(Mutex::new(None)))
        .manage(Endpoint(Mutex::new(None)))
        .manage(Life(Mutex::new(Life_state {
            shutting_down: false,
            healthy: false,
            owned_python_pid: None,
        })))
        .manage(PreLockState(Mutex::new(prelock)))
        // D1-3 P3：首配屏的三个动作。`pick_folder` 只开一个系统对话框（不建数据），
        // `first_run_database_path` 只按启动器给的两段拼一次显示用的路径。
        .invoke_handler(tauri::generate_handler![wal_recovery_decision, first_run_decision,
                                                 pick_folder, pick_folder_poll,
                                                 first_run_database_path, first_run_paths])
        .setup(|app| {
            let handle = app.handle().clone();
            thread::spawn(move || supervise(&handle));
            Ok(())
        })
        .build(tauri::generate_context!());

    let app = match built {
        Ok(app) => app,
        Err(err) => {
            record_shell_build_failure(&err.to_string(), refusal_profile.as_deref());
            std::process::exit(EXIT_SHELL_BUILD_FAILED);
        }
    };

    app.run(|handle, event| match event {
        RunEvent::ExitRequested { .. } | RunEvent::Exit => {
            if let Some(life) = handle.try_state::<Life>() {
                if let Ok(mut guard) = life.0.lock() {
                    guard.shutting_down = true;
                }
            }
            stop_owned_backend(handle);
            release_instance_lock(handle);
            cleanup_refusal_profile(handle);
        }
        _ => {}
    });
}

// ---------------------------------------------------------------- instance lock
fn scratch_dir(app: &AppHandle) -> Result<PathBuf, (String, String)> {
    // 验收与开发可以把外壳状态目录指到别处；默认**相对安装位置**，绝不指 HOME/TEMP。
    if let Some(dir) = std::env::var_os("HISTORA_SHELL_STATE_DIR") {
        return Ok(PathBuf::from(dir));
    }
    let dir = runtime_dir(app)
        .map_err(|reason| ("RUNTIME_MISSING".to_string(), reason))?
        .join("runtime")
        .join("shell");
    Ok(dir)
}

fn lock_path(app: &AppHandle) -> Option<PathBuf> {
    Some(scratch_dir(app).ok()?.join("histora.lock"))
}

/// 外壳状态目录里本轮启动自己的落点。名字由**外壳 PID** 决定，所以 `boot()` 与
/// "恢复屏要从头读那份启动错误"两处必须走同一个构造函数；各写一遍的话，
/// 恢复屏就会去读一个永远不存在的文件（读不到就按无按钮处理，看起来还是"失败"，
/// 但失败的原因是量具自己指错了位置）。
fn scratch_file(dir: &std::path::Path, kind: &str, ext: &str) -> PathBuf {
    dir.join(format!("{kind}-{}.{}", std::process::id(), ext))
}

/// 锁的处置规则，纯函数。建窗口之前（没有 AppHandle）与 supervise 里（有 AppHandle）
/// 必须走**同一个**判定：同一条规则写两遍，两遍的范围迟早不一致。
#[derive(Debug, PartialEq, Eq)]
enum LockDecision {
    /// 没有锁文件：直接创建。
    Create,
    /// 锁里写的就是本进程：当作自己的锁，重建一次即可。
    OwnPid,
    /// 锁里那个 PID 还活着：拒绝 —— 这就是 ALREADY_RUNNING 的唯一来源。
    RefuseLive { pid: u32 },
    /// 锁里那个 PID 已经不在了：回收后创建（不静默，调用方要留日志）。
    ReclaimDead { pid: u32 },
    /// 锁内容不可读且已超过 LOCK_STALE_SECS：按陈旧锁回收。
    ReclaimUnreadableStale,
    /// 锁内容不可读但还新：拒绝，可能正有人写在一半。
    RefuseUnreadableFresh,
}

fn decide_lock(contents: Option<&str>, holder_alive: bool, stale: bool, self_pid: u32) -> LockDecision {
    match contents {
        None => LockDecision::Create,
        Some(text) => match text.trim().parse::<u32>() {
            Ok(pid) if pid == self_pid => LockDecision::OwnPid,
            Ok(pid) if holder_alive => LockDecision::RefuseLive { pid },
            Ok(pid) => LockDecision::ReclaimDead { pid },
            Err(_) if stale => LockDecision::ReclaimUnreadableStale,
            Err(_) => LockDecision::RefuseUnreadableFresh,
        },
    }
}

/// 按 `decide_lock` 的判定真去动文件。返回 Ok(true)=拿到锁，Ok(false)=被拒，
/// Err=锁目录本身不可写（不许冒充"独占成功"，也不许假装启动正常）。
fn acquire_at(path: &std::path::Path, self_pid: u32) -> Result<bool, String> {
    if let Some(parent) = path.parent() {
        fs::create_dir_all(parent).map_err(|err| format!("LOCK_DIR_UNWRITABLE:{err}"))?;
    }
    let contents = fs::read_to_string(path).ok();
    let holder_alive = contents.as_deref()
        .and_then(|text| text.trim().parse::<u32>().ok())
        .map(|pid| pid != self_pid && process_alive(pid))
        .unwrap_or(false);
    // 读不到 mtime 就当陈旧：否则一个元数据异常会让这个目录永远报 ALREADY_RUNNING。
    let stale = fs::metadata(path).and_then(|m| m.modified())
        .map(|t| t.elapsed().map(|d| d.as_secs() > LOCK_STALE_SECS).unwrap_or(false))
        .unwrap_or(true);
    let decision = decide_lock(contents.as_deref(), holder_alive, stale, self_pid);
    match decision {
        LockDecision::RefuseLive { .. } | LockDecision::RefuseUnreadableFresh => return Ok(false),
        LockDecision::Create => {}
        other => {
            // 回收死锁要留痕：上一个实例在 create_new 之后、写入之前被强杀是最常见的成因，
            // 不记日志就等于静默夺锁。
            eprintln!("[Histora] 锁按 {other:?} 处置，回收 {path:?}");
            let _ = fs::remove_file(path);
        }
    }
    match fs::OpenOptions::new().write(true).create_new(true).open(path) {
        Ok(mut handle) => {
            let _ = write!(handle, "{self_pid}");
            Ok(true)
        }
        Err(_) => Ok(false),
    }
}

fn acquire_instance_lock(app: &AppHandle) -> Result<bool, String> {
    let path = lock_path(app).ok_or_else(|| "LOCK_PATH_UNRESOLVABLE".to_string())?;
    acquire_at(&path, std::process::id())
}

fn release_instance_lock(app: &AppHandle) {
    if let Some(path) = lock_path(app) {
        if let Ok(text) = fs::read_to_string(&path) {
            if text.trim().parse::<u32>() == Ok(std::process::id()) {
                let _ = fs::remove_file(&path);
            }
        }
    }
}

// ------------------------------------------------------- 建窗口之前的锁判定（RC1-D13-2）
/// 建窗口之前拿到的锁结论。之所以要在 build 之前拿：窗口一建，WebView2 就要占
/// 同 identifier 的用户数据目录；第二个实例在那一步直接失败（实测 HRESULT 0x8007139F），
/// 于是"已经有一个在运行"这句话永远说不出口，用户只看到一个闪退。
#[derive(Clone, Debug)]
enum PreLock {
    /// 拿到了独占锁：supervise 不必再拿一次。
    Acquired { path: PathBuf },
    /// 已有实例在跑：本实例只负责把拒绝显示在窗口里，不起后端、不共用工作区。
    Refused { path: PathBuf, profile: Option<PathBuf> },
    /// 建窗口之前解析不出锁路径（开发布局靠 Tauri 的 resource_dir）。
    /// 这不是失败：交回 supervise 用 AppHandle 再解析一次，判定规则是同一个。
    Unresolved { reason: String },
}

struct PreLockState(Mutex<PreLock>);

/// 没有 AppHandle 时能用的随包位置解析：env 注入 → exe 同级。
/// 解析不出来就返回 None，绝不猜一个 HOME/TEMP 落点。
fn runtime_dir_prelock() -> Option<PathBuf> {
    let mut tried: Vec<PathBuf> = Vec::new();
    if let Some(dir) = std::env::var_os("HISTORA_RUNTIME_DIR") {
        tried.push(PathBuf::from(dir));
    }
    if let Ok(exe) = std::env::current_exe() {
        if let Some(parent) = exe.parent() {
            tried.push(parent.join(RUNTIME_DIR));
        }
    }
    tried.into_iter().find(|candidate| candidate.join(RUNTIME_EXE).is_file())
}

fn scratch_dir_prelock() -> Option<PathBuf> {
    if let Some(dir) = std::env::var_os("HISTORA_SHELL_STATE_DIR") {
        return Some(PathBuf::from(dir));
    }
    Some(runtime_dir_prelock()?.join("runtime").join("shell"))
}

/// 被拒实例专用的 WebView2 用户数据目录。落点在外壳状态目录**之内**，
/// 不新增任何 AppData/HOME/TEMP 依赖；只给被拒的那一个实例用，
/// 拿到锁的实例保持 D1-2 已验收的行为不变。
fn refusal_webview_profile() -> Option<PathBuf> {
    Some(scratch_dir_prelock()?.join(format!("webview-refusal-{}", std::process::id())))
}

fn pre_acquire_lock() -> PreLock {
    let Some(dir) = scratch_dir_prelock() else {
        return PreLock::Unresolved {
            reason: "建窗口之前解析不出随包运行时位置：HISTORA_RUNTIME_DIR 未设，exe 同级也没有 \
                     histora-runtime/HCIS-Runtime.exe（开发布局要靠 Tauri resource_dir，交回 supervise）"
                .to_string(),
        };
    };
    let path = dir.join("histora.lock");
    match acquire_at(&path, std::process::id()) {
        Ok(true) => PreLock::Acquired { path },
        Ok(false) => PreLock::Refused { path, profile: refusal_webview_profile() },
        Err(reason) => PreLock::Unresolved { reason },
    }
}

/// ALREADY_RUNNING 的措辞只有一处定义：建窗口前判定与 supervise 里判定必须说同一句话。
fn report_already_running(app: &AppHandle, path: Option<&std::path::Path>, when: &str) {
    report(app, "ALREADY_RUNNING", "已有 Histora 在运行，本实例不启动后端、不共用工作区。",
           &format!("锁文件：{}（{when}）",
                    path.map(|p| p.display().to_string()).unwrap_or_else(|| "无法解析".to_string())));
}

/// build 失败时写一个可按名归因的标记，然后用具名退出码退出。
/// 不 panic：panic 的退出码是 101，量具只能看到"没有窗口"，分不清是外壳报告了失败还是外壳崩了。
fn record_shell_build_failure(error: &str, profile: Option<&std::path::Path>) {
    eprintln!("[Histora] HISTORA_SHELL_BUILD_FAILED: {error}");
    let Some(dir) = scratch_dir_prelock() else { return };
    if fs::create_dir_all(&dir).is_err() {
        return;
    }
    let body = format!(
        "{{\"schema\":\"histora-shell-build-failure/v1\",\"code\":\"HISTORA_SHELL_BUILD_FAILED\",\
\"pid\":{},\"exit_code\":{},\"error\":{},\"webview_profile\":{}}}",
        std::process::id(), EXIT_SHELL_BUILD_FAILED, js_quote(error),
        profile.map(|p| js_quote(&p.display().to_string()))
            .unwrap_or_else(|| "null".to_string()));
    let _ = fs::write(dir.join("shell_build_failure.json"), body);
}

/// 被拒实例退出时清掉它自己那个临时 WebView2 目录。尽力而为：
/// WebView2 的子进程可能还握着句柄，删不掉就留在外壳状态目录里，不影响工作区与用户数据。
fn cleanup_refusal_profile(app: &AppHandle) {
    let Some(state) = app.try_state::<PreLockState>() else { return };
    let Ok(guard) = state.0.lock() else { return };
    if let PreLock::Refused { profile: Some(dir), .. } = &*guard {
        let _ = fs::remove_dir_all(dir);
    }
}

// ---------------------------------------------------------------- boot
struct Booted {
    port: u16,
    child: Child,
    nonce: String,
    python_pid: u32,
}

fn supervise(app: &AppHandle) {
    // 建窗口之前已经判定过的，这里不重判一遍：同一条规则跑两次就会有两个真相。
    // 只有"建窗口前解析不出随包位置"（开发布局靠 Tauri resource_dir）才走 AppHandle 这条路。
    let prelock = app.try_state::<PreLockState>()
        .and_then(|state| state.0.lock().ok().map(|guard| guard.clone()));
    let pre_acquired = matches!(prelock, Some(PreLock::Acquired { .. }));
    match &prelock {
        Some(PreLock::Refused { path, .. }) => {
            report_already_running(app, Some(path), "建窗口之前即已判定");
            return;
        }
        Some(PreLock::Acquired { path }) => {
            eprintln!("[Histora] 建窗口之前已取得独占锁：{}", path.display());
        }
        Some(PreLock::Unresolved { reason }) => {
            // 不静默回落：把"建窗口前为什么没判定"写进日志，否则这条路径出了事无从归因。
            eprintln!("[Histora] 建窗口之前未能判定独占锁，改用 AppHandle 重解析：{reason}");
        }
        None => eprintln!("[Histora] 没有 PreLockState（不应发生），改用 AppHandle 重解析"),
    }
    if !pre_acquired {
        // 顺序本身就是语义：运行时目录解析不出来时，锁文件路径也无从落脚。
        // 那种情况下真正的失败原因是"随包服务程序缺失"，不是"锁目录不可写"——
        // 把顺序副作用报成权限问题会让用户去改 ACL 而找不到真因（D1-2 实测第一轮就是这样）。
        if let Err(reason) = runtime_dir(app) {
            report(app, "RUNTIME_MISSING", &describe("RUNTIME_MISSING").0, &reason);
            return;
        }
        match acquire_instance_lock(app) {
            Ok(true) => {}
            Ok(false) => {
                let path = lock_path(app);
                report_already_running(app, path.as_deref(), "supervise 内判定");
                return;
            }
            Err(reason) => {
                // 拿不到锁目录不冒充"独占成功"，也不假装启动正常。
                report(app, "RUNTIME_DIR_UNWRITABLE", &describe("RUNTIME_DIR_UNWRITABLE").0, &reason);
                return;
            }
        }
    }
    match boot(app, &[]) {
        Ok(booted) => {
            adopt_and_show(app, booted, false);
            watch_backend_exit(app, 0);
        }
        // RC1-D13-29 PHASE 2：带未合并 WAL 的工作区不是"启动失败就完事"——
        // 这一支要把恢复屏摆到人面前，等人明确选。其余失败维持 D1-2 已验收的行为。
        Err((code, detail)) if code == RECOVERY_REQUIRED => {
            match offer_recovery(app, &detail) {
                Ok(booted) => {
                    // 窗口还停在启动页（恢复屏就在那儿），被拒时不必再收回一次。
                    adopt_and_show(app, booted, false);
                    watch_backend_exit(app, 0);
                }
                Err((name, reason)) => report(app, &name, &describe(&name).0, &reason),
            }
        }
        // D1-3 P3 PHASE 2：新装且没拿到创建许可 ⇒ 摆出首配屏，等人挑位置、点「创建工作空间」。
        // 这一支不猜落点、不建目录：它把启动器交出的那屏显示出来，只接住一次点击。
        Err((code, detail)) if code == FIRST_RUN_REQUIRED => {
            match offer_first_run(app, &detail) {
                Ok(booted) => {
                    adopt_and_show(app, booted, false);
                    watch_backend_exit(app, 0);
                }
                Err((name, reason)) => report(app, &name, &describe(&name).0, &reason),
            }
        }
        Err((code, detail)) => report(app, &code, &describe(&code).0, &detail),
    }
}

/// 把启动成功这件事**一次性**做完：认领子进程、问工作区、再导航。
/// 首轮与"用户授权后的第二轮"必须走同一段代码：分两处写的话，第二轮很容易
/// 少掉 workspace 那一次确认，界面就顶着一个不可用的工作区被打开（Owner 明确禁止）。
/// `on_product_page` 决定工作区被拒时怎么落文字：首轮/恢复那一轮窗口本来就在启动页上，
/// 直接 report；崩溃重启之后屏幕上还是产品页，必须先收回启动页再 report（RC1-D13-20 的机理：
/// 不收回就只有标题会变，正文一个字都没说）。两段收养逻辑仍是一份 —— 差别只有这一处，
/// 而这一处由调用方点名。
fn adopt_and_show(app: &AppHandle, booted: Booted, on_product_page: bool) {
    if let Ok(mut life) = app.state::<Life>().0.lock() {
        life.healthy = true;
        life.owned_python_pid = Some(booted.python_pid);
    }
    // 落点先记下：工作区那一步被拒的时候后端也是**真的起来了**的，
    // 关窗口时同样该走"请它自己收尾"那条路，而不是只剩硬杀。
    if let Some(state) = app.try_state::<Endpoint>() {
        if let Ok(mut guard) = state.0.lock() {
            *guard = Some((booted.port, booted.nonce.clone()));
        }
    }
    match app.state::<Shell>().0.lock() {
        Ok(mut guard) => *guard = Some(booted.child),
        Err(_) => return,
    }
    // 顺序：**先问工作区，再导航**。工作区不可用时把中文说明留在启动页上；
    // 若先导航，产品界面会顶掉这块文字，错误就只剩窗口标题（实测过 O 条）。
    // 不导航也不是"能用"——工作区不可用本来就是不可用状态，外壳不许假装可用，
    // 也不许悄悄换一个工作区继续。（D1-3 会在产品自己的状态页给一个可用的修复入口。）
    if let Err((code, detail)) = workspace_state(app, booted.port, &booted.nonce) {
        if on_product_page {
            fail(app, &code, &describe(&code).0, &detail);
        } else {
            report(app, &code, &describe(&code).0, &detail);
        }
    } else {
        show(app, booted.port, &booted.nonce);
    }
}

/// 恢复屏：文案与开关全部来自启动器写在 startup-error 文件里的扁平字段，
/// 外壳只是把它摆出来并接住一次点击。返回 Ok 只有一种含义 ——
/// 用户点了「恢复数据库并继续」，**并且**带着启动器那个开关重跑的那一轮真起来了。
///
/// 三条禁令对应三支代码：
/// - 没点恢复就绝不重跑（Cancel / NoDecision 都不再 spawn 一次）；
/// - 「取消」不改数据库或 WAL —— 这一支连进程都没有再拉起，检测阶段本身不开库；
/// - 不建替代工作区 —— 这里不给 `--workspace-root`，也不新建任何东西。
fn offer_recovery(app: &AppHandle, detail: &str) -> Result<Booted, (String, String)> {
    // 每一次给屏都从"还没人选过"开始：一个进程里可能出现第二次给屏（崩溃重起之后），
    // 上一版只在 Authorize 分支里复位，于是前一次的落点有可能替这一次说话。
    WAL_DECISION.store(0, Ordering::SeqCst);
    let offer = match read_recovery_offer(app) {
        Some(offer) => offer,
        None => return Err((RECOVERY_OFFER_UNREADABLE.to_string(), format!(
            "启动器没有交出一份读得出来的恢复屏文案，因此没有给出恢复动作；\
             本轮详情 {detail}｜错误文件 {:?}", error_file_of(app)))),
    };
    eprintln!("[Histora] 恢复屏就位：{} 个动作，等待用户选择（上限 {} 秒）",
              offer.actions.len(), recovery_wait().as_secs());
    let script = recovery_script(&offer, detail);
    let title = format!("Histora — 数据库待恢复 [{RECOVERY_REQUIRED}]");
    let deadline = Instant::now() + recovery_wait();
    let choice = loop {
        if let Some(window) = app.get_webview_window(WINDOW_LABEL) {
            let _ = window.set_title(&title);
            let _ = window.eval(script.clone());
        }
        // 每一轮都重投：页面可能比这更早/更晚加载完，而 renderWalRecovery 认了
        // 同一份 key 就不重建 DOM —— 否则用户正在点的那三个按钮会被我们刷掉。
        thread::sleep(Duration::from_millis(600));
        if let Some(choice) = recovery_step(read_recovery_decision(), Instant::now() >= deadline) {
            break choice;
        }
    };
    match choice {
        RecoveryChoice::Authorize => {
            eprintln!("[Histora] 用户选择了「{}」，现在才带启动器给的开关 {} 再启动一轮",
                      offer.actions.first().cloned().unwrap_or_default(), offer.flag);
            reset_recovery_decision();
            if let Some(window) = app.get_webview_window(WINDOW_LABEL) {
                let _ = window.set_title("Histora — 正在恢复数据库会话");
            }
            boot(app, &[offer.flag.clone()])
        }
        RecoveryChoice::Cancel => Err((RECOVERY_CANCELLED.to_string(), format!(
            "已选择「{}」：没有以恢复开关再启动一次，数据库、WAL、SHM 与配置原样保留；\
             下次启动会给出同一个恢复屏。本轮详情 {detail}",
            offer.actions.get(2).cloned().unwrap_or_else(|| "取消".to_string())))),
        RecoveryChoice::NoDecision => Err((RECOVERY_NO_DECISION.to_string(), format!(
            "{} 秒内没有任何选择，恢复没有开始：没有再拉起本地服务，也没有改动数据库、WAL 或配置。\
             本轮详情 {detail}", recovery_wait().as_secs()))),
    }
}

/// 从本轮启动的错误文件里读恢复屏内容。文件名由外壳 PID 决定，与 `boot()` 同一构造函数。
fn read_recovery_offer(app: &AppHandle) -> Option<WalOffer> {
    let path = error_file_of(app)?;
    parse_recovery_offer(&fs::read_to_string(path).ok()?)
}

fn error_file_of(app: &AppHandle) -> Option<PathBuf> {
    Some(scratch_file(&scratch_dir(app).ok()?, "startup-error", "json"))
}

/// 投给页面的那次调用：标题/说明/动作数组/技术详情/稳定码，一个都不由外壳编。
fn recovery_script(offer: &WalOffer, detail: &str) -> String {
    let actions = offer.actions.iter().map(|a| js_quote(a)).collect::<Vec<_>>().join(",");
    format!("renderWalRecovery({}, {}, [{}], {}, {});", js_quote(&offer.title),
            js_quote(&offer.explanation), actions, js_quote(&compact(detail, 900)),
            js_quote(RECOVERY_REQUIRED))
}

// ---------------------------------------------------------------- 首配屏（D1-3 P3）
/// 这一屏上"外壳据以行动"的全部内容，都是从本轮的启动错误文件里读出来的：
/// 中文、四个命令行开关的拼写、库落点的两段、这一轮只读量到的磁盘事实。
/// 外壳不持有第二份文案，也不持有第二份开关拼写（`Owner PHASE 2`）。
#[derive(Clone, PartialEq, Debug)]
struct FirstRunOffer {
    values: std::collections::BTreeMap<String, String>,
    actions: Vec<String>,
    state: String,
    default_root: String,
    database_path: String,
    consent_flag: String,
    root_flag: String,
    library_flag: String,
    report_flag: String,
}

fn first_run_get(values: &std::collections::BTreeMap<String, String>, key: &str) -> String {
    values.get(key).cloned().unwrap_or_default()
}

/// 人挑的那条路径用的是哪一种分隔符 —— 原样跟着它，不替人改写。
/// 不用 `Path::join`：那条规则在"参数是绝对路径"时是**整条替换**，而这里要的从来不是
/// 替换语义，是把启动器给的两段接在人选的根后面显示出来。
fn first_run_separator(root: &str) -> &'static str {
    if root.contains('/') && !root.contains('\\') { "/" } else { "\\" }
}

/// 库在工作区根下面的那一段（`database/hcis.db`）：两段都由启动器交出，分隔符跟着人挑的那条。
fn first_run_tail(values: &std::collections::BTreeMap<String, String>,
                  separator: &str) -> String {
    format!("{}{separator}{}",
            first_run_get(values, "firstrun_db_dir")
                .trim_matches(|c| c == '\\' || c == '/'),
            first_run_get(values, "firstrun_db_file")
                .trim_matches(|c| c == '\\' || c == '/'))
}

/// 外壳按启动器交出的两段拼一次库落点。页面上显示"人挑的那个位置下的库在哪儿"
/// 也走这里（`first_run_database_path` 命令），DOM 不自己写 `database/hcis.db`。
/// `parse_first_run_offer` 里那条差分校验用的就是这个函数：两边的"默认位置下的库"
/// 必须逐字相同，否则这一屏不渲染。
fn first_run_join(root: &str, values: &std::collections::BTreeMap<String, String>) -> String {
    let trimmed = root.trim_end_matches(|c| c == '\\' || c == '/');
    let separator = first_run_separator(root);
    format!("{trimmed}{separator}{}", first_run_tail(values, separator))
}

/// 纯函数：把本轮启动错误文件的**文本**换成一份首配屏内容。
///
/// 五条拒绝各有一个具名理由，而且都是 fail closed —— 这一屏会引导人创建研究数据，
/// 拿半份文案拼一屏、或拼一条与真实落点不同的库路径，都比不显示这一屏更糟：
/// 1. 不是对象 / schema 不对 ⇒ 这不是本轮启动器交出的那份；
/// 2. 屏面契约里少任何一条 ⇒ `FIRST_RUN_OFFER_MISSING:<key>`；
/// 3. 屏面契约里任何一条是空串 ⇒ `FIRST_RUN_OFFER_EMPTY:<key>`；
/// 4. 三个动作的文案与位置对不上钉住的那三条 ⇒ `FIRST_RUN_ACTION_LABELS`
///    （按钮语义按位置绑，文案错位就等于「取消」发出创建）；
/// 5. 状态不是"可以创建"的那两种 ⇒ `FIRST_RUN_STATE_NOT_SETUP:<state>`
///    （Owner PHASE 1：状态 3–5 绝不当成新装。这是渲染点上的第二道，读同一份状态名）；
/// 6. 外壳按两段拼出来的库路径 ≠ 启动器交出的那一条 ⇒ `FIRST_RUN_DATABASE_PATH_DIFFERS`
///    （两边对"库落在哪儿"已经有两副面孔了，此时显示哪一条都是错的）。
fn parse_first_run_offer(text: &str) -> Result<FirstRunOffer, String> {
    let payload = serde_like::new(text.to_string())
        .ok_or_else(|| "FIRST_RUN_OFFER_NOT_OBJECT".to_string())?;
    if payload.text("schema").unwrap_or_default() != ERROR_FILE_SCHEMA {
        return Err("FIRST_RUN_OFFER_SCHEMA".to_string());
    }
    let mut values = std::collections::BTreeMap::new();
    for key in FIRST_RUN_LOGIC_KEYS.iter()
        .chain(FIRST_RUN_TEXT_KEYS.iter())
        .chain(FIRST_RUN_ACTION_KEYS.iter()) {
        let value = payload.text(key).ok_or_else(|| format!("FIRST_RUN_OFFER_MISSING:{key}"))?;
        if value.trim().is_empty() {
            return Err(format!("FIRST_RUN_OFFER_EMPTY:{key}"));
        }
        values.insert((*key).to_string(), value);
    }
    for key in FIRST_RUN_FACT_KEYS.iter() {
        let value = payload.text(key).ok_or_else(|| format!("FIRST_RUN_OFFER_MISSING:{key}"))?;
        // "没有读数"对剩余空间那类是合法回答，对这三条不是：状态不在七态里就没法判定
        // 这一屏该不该摆，位置与库路径空着就没法与启动器那句拼写对账。
        if FIRST_RUN_JUDGED_FACT_KEYS.contains(key) && value.trim().is_empty() {
            return Err(format!("FIRST_RUN_OFFER_EMPTY:{key}"));
        }
        values.insert((*key).to_string(), value);
    }
    let actions = FIRST_RUN_ACTION_KEYS.iter()
        .map(|key| first_run_get(&values, key)).collect::<Vec<_>>();
    if actions.iter().enumerate().any(|(index, value)| *value != FIRST_RUN_ACTION_LABELS[index]) {
        return Err(format!("FIRST_RUN_ACTION_LABELS:{}", actions.join("/")));
    }
    let state = first_run_get(&values, "firstrun_state");
    if !FIRST_RUN_SETUP_STATES.contains(&state.as_str()) {
        return Err(format!("FIRST_RUN_STATE_NOT_SETUP:{state}"));
    }
    let default_root = first_run_get(&values, "firstrun_default_root");
    let database_path = first_run_get(&values, "firstrun_database_path");
    let joined = first_run_join(&default_root, &values);
    if joined != database_path {
        return Err(format!("FIRST_RUN_DATABASE_PATH_DIFFERS:启动器={database_path}｜外壳={joined}"));
    }
    // 四条开关先取出来再交 `values`：`values` 进了结构体就是移动，之后不能再借。
    let consent_flag = first_run_get(&values, "firstrun_flag");
    let root_flag = first_run_get(&values, "firstrun_root_flag");
    let library_flag = first_run_get(&values, "firstrun_library_flag");
    let report_flag = first_run_get(&values, "firstrun_report_flag");
    Ok(FirstRunOffer {
        actions, state, default_root, database_path, values,
        consent_flag, root_flag, library_flag, report_flag,
    })
}

/// 人在这屏幕上点出来的结果。`Create` 带的是他挑的位置本身 —— 没有位置就没有这一支，
/// 空位置一律走 `Incomplete`（不许退到出厂默认目录，那正是 Owner 要挡的静默新建）。
#[derive(Clone, PartialEq, Debug)]
struct FirstRunSelection {
    workspace_root: String,
    library_roots: Vec<String>,
}

impl FirstRunSelection {
    /// 位置齐不齐由这一句判：工作区根 + 至少一个史料库根，且每一项都不是空白。
    ///
    /// 页面上「创建工作空间」在两项填齐之前是禁用的，但**页面不是那道门**：任何一次
    /// 投递（脚本、重试、以后改出来的第二个入口）都可能带着空清单进来，而 Owner PHASE 2
    /// 要的是"第一个史料库的位置就是原有史料所在"—— 少它就不是"少加了几本库"，是建了一个
    /// 没有史料的工作区。所以这条要求在壳里也立一次。
    fn usable(&self) -> bool {
        !self.workspace_root.trim().is_empty()
            && !self.library_roots.is_empty()
            && self.library_roots.iter().all(|root| !root.trim().is_empty())
    }
}

#[derive(Clone, PartialEq, Debug)]
enum FirstRunChoice {
    Create(FirstRunSelection),
    Incomplete,
    Cancel,
    NoDecision,
}

/// 等待循环的一步：探针优先于到点（同恢复屏 —— 用户在最后一刻点下按钮时，
/// 要按他点的那一下走，不是按两个事件之间谁先被采到）。
fn first_run_step(probe: u8, selection: Option<FirstRunSelection>,
                  expired: bool) -> Option<FirstRunChoice> {
    match probe {
        FIRST_RUN_DECISION_CREATE => Some(match selection {
            Some(choice) if choice.usable() => FirstRunChoice::Create(choice),
            _ => FirstRunChoice::Incomplete,
        }),
        FIRST_RUN_DECISION_CANCEL => Some(FirstRunChoice::Cancel),
        _ if expired => Some(FirstRunChoice::NoDecision),
        _ => None,
    }
}

static FIRST_RUN_DECISION: AtomicU8 = AtomicU8::new(FIRST_RUN_DECISION_WAITING);
const FIRST_RUN_DECISION_WAITING: u8 = 0;
const FIRST_RUN_DECISION_CREATE: u8 = 1;
const FIRST_RUN_DECISION_CANCEL: u8 = 2;
/// 位置本身放在旁边这份锁里：`AtomicU8` 只能说出"有人点了第一个按钮"，
/// 说不出"他挑的是哪个目录"，而这两件事必须一起交回创建那一轮。
static FIRST_RUN_SELECTION: Mutex<Option<FirstRunSelection>> = Mutex::new(None);
/// 本轮给出去的那份屏面内容。`pick_folder` 的中文标题要从这里取（页面不许自己编），
/// `first_run_database_path` 的两段拼接也要从这里取。
static FIRST_RUN_OFFER: Mutex<Option<FirstRunOffer>> = Mutex::new(None);

fn first_run_seen_name(probe: u8) -> &'static str {
    match probe {
        FIRST_RUN_DECISION_CREATE => "create",
        FIRST_RUN_DECISION_CANCEL => "cancel",
        _ => "waiting",
    }
}

/// 首配屏上「查看详情」由页面自己展开；进 Rust 的只有"创建（带位置）"与"取消"。
/// 未知取值不改动已记录的选择（同恢复屏：页面被别的脚本碰一下，不该把"取消"翻成"创建"）。
#[tauri::command]
fn first_run_decision(decision: String, workspace_root: Option<String>,
                      library_roots: Option<Vec<String>>) -> &'static str {
    match decision.as_str() {
        "create" => {
            let selection = FirstRunSelection {
                workspace_root: workspace_root.unwrap_or_default().trim().to_string(),
                library_roots: library_roots.unwrap_or_default().into_iter()
                    .map(|root| root.trim().to_string())
                    .filter(|root| !root.is_empty()).collect(),
            };
            if let Ok(mut guard) = FIRST_RUN_SELECTION.lock() {
                *guard = Some(selection);
            }
            FIRST_RUN_DECISION.store(FIRST_RUN_DECISION_CREATE, Ordering::SeqCst);
        }
        "cancel" => {
            if let Ok(mut guard) = FIRST_RUN_SELECTION.lock() {
                *guard = None;
            }
            FIRST_RUN_DECISION.store(FIRST_RUN_DECISION_CANCEL, Ordering::SeqCst);
        }
        other => eprintln!("[Histora] 首配屏收到未知动作 {other:?}，已忽略"),
    }
    FIRST_RUN_DECISION.load(Ordering::SeqCst);
    first_run_seen_name(FIRST_RUN_DECISION.load(Ordering::SeqCst))
}

fn take_first_run_decision() -> (u8, Option<FirstRunSelection>) {
    let probe = FIRST_RUN_DECISION.load(Ordering::SeqCst);
    let selection = match FIRST_RUN_SELECTION.lock() {
        Ok(mut guard) => guard.take(),
        Err(_) => None,
    };
    (probe, selection)
}

fn reset_first_run_decision() {
    FIRST_RUN_DECISION.store(FIRST_RUN_DECISION_WAITING, Ordering::SeqCst);
    if let Ok(mut guard) = FIRST_RUN_SELECTION.lock() {
        *guard = None;
    }
    if let Ok(mut guard) = FIRST_RUN_OFFER.lock() {
        *guard = None;
    }
}

/// 对话框标题：按 kind 点名启动器交出的那一句中文。没钉过的 kind 一律 None，
/// 外壳不猜一个标题去开对话框（那会把"选工作区"的标题挂在选别的上面）。
fn first_run_picker(offer: &FirstRunOffer, kind: &str) -> Option<String> {
    FIRST_RUN_PICKER_KEYS.iter()
        .find(|(name, _)| *name == kind)
        .map(|(_, key)| first_run_get(&offer.values, key))
        .filter(|text| !text.trim().is_empty())
}

/// 只在单元里用：读回"现在记录的是哪一个决定"，用来证 `offer_first_run` 那一轮的**复位**。
/// 产品路径自己直接 `load`，所以这个包装不进发布的二进制。
#[cfg(test)]
fn read_first_run_decision() -> u8 { FIRST_RUN_DECISION.load(Ordering::SeqCst) }

/// 页面上那两行路径由这一句算出来（DOM 不拼尾段）。抽成自由函数是为了四条形状都能被单元注入：
/// 命令本体要那份 `static` 里的屏面内容，单元里拿不到。`Err` 的两种是"没位置"与"屏面已不在"。
/// 交回三项 `[人挑的位置, 根下面的尾段, 显示用的完整路径]`；第三项与 `parse_first_run_offer`
/// 里对过账的那一条出自同一句 `first_run_join`。
fn first_run_path_pair(offer: Option<&FirstRunOffer>, root: &str) -> Result<Vec<String>, String> {
    let offer = offer.ok_or_else(|| FIRST_RUN_OFFER_UNREADABLE.to_string())?;
    let trimmed = root.trim();
    if trimmed.is_empty() {
        return Err(FIRST_RUN_INCOMPLETE.to_string());
    }
    let tail = first_run_tail(&offer.values, first_run_separator(trimmed));
    if tail.trim_matches(|c| c == '\\' || c == '/').is_empty() {
        return Err("FIRST_RUN_DATABASE_TAIL_UNREADABLE".to_string());
    }
    Ok(vec![trimmed.to_string(), tail, first_run_join(trimmed, &offer.values)])
}

/// 对话框落点的词汇表：页面拿这五个词决定"继续等 / 收下位置 / 取消 / 失败 / 没开过"。
/// `idle` 必须是独立的一个词：把"根本没开过对话框"读成"用户选了取消"，
/// 一次失败的开屏就会被写成一次正常的取消。第一条就是 `idle`（下面的收尾用它）。
const FIRST_RUN_PICK_STATES: [&str; 5] =
    ["idle", "pending", "done", "cancelled", "failed"];

fn pick_poll_shape(state: Option<(String, String)>) -> Vec<String> {
    match state {
        Some((name, payload)) => vec![name, payload],
        None => vec![FIRST_RUN_PICK_STATES[0].to_string(), String::new()],
    }
}

/// 页面上的路径是"人挑的位置 + 启动器给的两段"。这条命令存在的全部理由：
/// 让 DOM 不必自己拼 `database/hcis.db`（第二份拼写），也让外壳显示的这条与
/// `parse_first_run_offer` 里那条被同一句 `first_run_join` 算出来。
#[tauri::command]
fn first_run_database_path(root: String) -> Result<String, String> {
    let offer = FIRST_RUN_OFFER.lock().map_err(|_| "FIRST_RUN_OFFER_LOCK_POISONED".to_string())?;
    let trimmed = root.trim();
    if trimmed.is_empty() {
        return Err(FIRST_RUN_INCOMPLETE.to_string());
    }
    let joined = match offer.as_ref() {
        Some(offer) => first_run_join(trimmed, &offer.values),
        None => return Err(FIRST_RUN_OFFER_UNREADABLE.to_string()),
    };
    Ok(joined)
}

/// 对话框线程的落点：`("状态", "内容")`。状态取自 `FIRST_RUN_PICK_STATES`，
/// 内容在 `done` 时是选中的绝对路径、`failed` 时是原因，其余为空。
/// 为什么不是一个"会等人点完"的命令：交命令的那条线程停在对话框的模态循环里时，
/// 循环与页面那侧的 promise 互相等 —— 对话框不显示、promise 不返回、整轮被外层超时杀掉。
/// 这一支的行为由真窗口那一腿按名字核对（`pick_folder` 立刻返回 `started:`、
/// 页面轮到的落点最终变成 `done|cancelled|failed`），不是凭感觉写的兜底设计。
/// 现在 `pick_folder` 立刻返回"已开工"，页面每 300ms 轮一次这份落点。
static FIRST_RUN_PICK: Mutex<Option<(String, String)>> = Mutex::new(None);

/// 落点的当前值。`None` = 这台机器上没有任何对话框在开或刚开过（`idle`）。
/// 锁被污染也如实交出那份落点，不假装"idle"：把它读成 idle 会让页面再开一个对话框，
/// 而前一个可能还挂在屏幕上等人点。
fn pick_state() -> Option<(String, String)> {
    match FIRST_RUN_PICK.lock() {
        Ok(guard) => guard.clone(),
        Err(poisoned) => poisoned.into_inner().clone(),
    }
}

fn set_pick_state(state: &str, payload: &str) {
    let value = Some((state.to_string(), payload.to_string()));
    match FIRST_RUN_PICK.lock() {
        Ok(mut guard) => *guard = value,
        Err(poisoned) => *poisoned.into_inner() = value,
    }
}

/// 开一个真的 Windows 文件夹对话框（Owner P3 RELEASE GATE 第一条：Real directory-picker UI）。
/// 命令本身**不等**结果：它起一个线程去开对话框，结果写进 `FIRST_RUN_PICK`，页面去轮。
/// 标题用启动器交出的那一句中文（按 kind 点名）；这里不校验落点、不落任何探针 ——
/// 校验只在启动器那侧（`validate_first_run_request`）。
#[tauri::command]
fn pick_folder(app: AppHandle, kind: String, initial: Option<String>) -> Result<String, String> {
    let offer = FIRST_RUN_OFFER.lock().map_err(|_| "FIRST_RUN_OFFER_LOCK_POISONED".to_string())?
        .clone().ok_or_else(|| FIRST_RUN_OFFER_UNREADABLE.to_string())?;
    let title = first_run_picker(&offer, &kind)
        .ok_or_else(|| format!("FIRST_RUN_PICKER_UNKNOWN:{kind}"))?;
    if matches!(pick_state(), Some((state, _)) if state == "pending") {
        // 上一个对话框还开着：再开一个只会让人面对两个都算数的窗口。
        return Err("FIRST_RUN_PICKER_ALREADY_OPEN".to_string());
    }
    // 父窗口用我们自己的那个：对话框挂在 Histora 窗口上，不是一个无人认领的浮层。
    // 这一步只读一个句柄（不 park 线程），因为这一支命令马上就返回了。
    // 句柄按裸整数过界：裸指针不是 `Send`，进不了 `thread::spawn` 的闭包。
    let owner = app.get_webview_window(WINDOW_LABEL)
        .and_then(|window| window.hwnd().ok())
        .map(|handle| handle.0 as isize);
    set_pick_state("pending", &kind);
    // 线程起名：这一轮结束后屏幕上若还留着一个对话框，`tasklist`/Win32 枚举要能按名字认领
    // 到我们自己的进程（"意外写入/意外线程"那一节要报的就是这个）。
    thread::Builder::new()
        .name(format!("histora-first-run-picker-{kind}"))
        .spawn(move || {
            match pick_folder_blocking(&title, owner, initial.as_deref()) {
                Ok(Some(path)) => set_pick_state("done", &path),
                Ok(None) => set_pick_state("cancelled", ""),
                Err(reason) => set_pick_state("failed", &reason),
            }
        })
        .map_err(|err| format!("文件夹对话框的线程起不来：{err}"))?;
    Ok(format!("started:{kind}"))
}

/// 轮一次对话框的落点。页面拿到 `pending` 就继续等，其余一律收尾；
/// `idle` 是"这份落点里根本没有过对话框"（页面把它当失败处理，不当成"用户选了取消"）。
#[tauri::command]
fn pick_folder_poll() -> Vec<String> {
    pick_poll_shape(pick_state())
}

/// 页面上那两行路径：由这一项选中的位置算出来（尾段的两段都由启动器交出）。
/// 交回三项 `[人挑的位置, 根下面的尾段, 显示用的完整路径]`："工作空间位置"与"研究数据库"
/// 一次换完，DOM 不自己拼 `database/hcis.db`（第二份拼写）。
/// 算法在 `first_run_path_pair` 里（命令本体只负责把 `static` 里那份屏面内容递进去），
/// 第三项与 `parse_first_run_offer` 里对过账的那一条出自同一句 `first_run_join`。
#[tauri::command]
fn first_run_paths(root: String) -> Result<Vec<String>, String> {
    let offer = FIRST_RUN_OFFER.lock()
        .map_err(|_| "FIRST_RUN_OFFER_LOCK_POISONED".to_string())?;
    first_run_path_pair(offer.as_ref(), &root)
}

/// 读一段以零结尾的 UTF-16。windows-core 0.62 的 `PWSTR` 没有 `to_string_lossy`，
/// 而这块内存是 Shell 分配的：读完了由调用方 `CoTaskMemFree`。
/// 那个上限兜的是"整段没有终止零"——越界读会把进程带进去，宁可读出一串问号。
fn wide_text(raw: *const u16) -> String {
    const LIMIT: usize = 32_768;
    if raw.is_null() {
        return String::new();
    }
    let mut units = Vec::new();
    unsafe {
        for index in 0..LIMIT {
            let unit = raw.add(index).read();
            if unit == 0 {
                break;
            }
            units.push(unit);
        }
    }
    String::from_utf16_lossy(&units)
}

/// 「用户取消了这个对话框」已知的两个 HRESULT：`ERROR_CANCELLED`(1223) 与 Shell 另一条
/// 路径上报的那一个。这一支由真窗口那一腿按名字核对（PHASE 4 的"创建前取消"就是去关
/// 这个对话框）：读到 `cancelled` 才算这条成立；读到 `failed|0x…` 说明还有第三个码，
/// 到时按实测补进来 —— 所以这里不是先猜兜底，是把"没料到"留在能看见的地方。
const PICK_CANCELLED_CODES: [i32; 2] = [0x8007_04C7u32 as i32, 0x8007_0645u32 as i32];

#[cfg(windows)]
fn pick_cancelled(code: &windows::core::HRESULT) -> bool {
    PICK_CANCELLED_CODES.contains(&code.0)
}

/// 对话框线程：`HWND` 用裸 `isize` 过界，为的是不把 `windows` 的类型带进命令签名
/// （`tauri::command` 的生成码要求参数与返回值都能被 tauri 自己序列化）。
#[cfg(windows)]
fn pick_folder_blocking(title: &str, owner: Option<isize>,
                        initial: Option<&str>) -> Result<Option<String>, String> {
    use windows::core::{HSTRING, PCWSTR};
    use windows::Win32::Foundation::HWND;
    use windows::Win32::System::Com::{CoCreateInstance, CoInitializeEx, CoTaskMemFree,
                                      CoUninitialize, CLSCTX_INPROC_SERVER,
                                      COINIT_APARTMENTTHREADED, COINIT_DISABLE_OLE1DDE, IBindCtx};
    use windows::Win32::UI::Shell::{FOS_PICKFOLDERS, FileOpenDialog, IFileOpenDialog, IShellItem,
                                    SHCreateItemFromParsingName, SIGDN_DESKTOPABSOLUTEPARSING,
                                    SIGDN_FILESYSPATH};

    // 模态对话框要 STA（Shell 项不允许跨套间传递）；这个线程是我们自己起的，
    // 所以主线程那侧 WebView2 的套间不受影响。收尾时成对还掉。
    let coinitialized = unsafe {
        CoInitializeEx(None, COINIT_APARTMENTTHREADED | COINIT_DISABLE_OLE1DDE).is_ok()
    };
    let outcome = (|| -> Result<Option<String>, String> {
        // windows 0.62 里 `FileOpenDialog` 是那个 CLSID 常量，不是类型：组件要按 CLSID 建。
        let dialog: IFileOpenDialog = unsafe {
            CoCreateInstance(&FileOpenDialog, None, CLSCTX_INPROC_SERVER)
        }.map_err(|err| format!("文件夹对话框组件创建失败：{err}"))?;
        unsafe {
            dialog.SetOptions(FOS_PICKFOLDERS).map_err(|err| format!("SetOptions 失败：{err}"))?;
            let wide = HSTRING::from(title);
            dialog.SetTitle(PCWSTR(wide.as_ptr())).map_err(|err| format!("SetTitle 失败：{err}"))?;
            if let Some(start) = initial.map(str::trim).filter(|value| !value.is_empty()) {
                // 起始位置给的是"上一次挑过的那个目录"；到不了就算了，不报错——
                // 这不是"落点不可用"那种会被拒的事，只是对话框打开时少一步导航。
                let hint = HSTRING::from(start);
                match SHCreateItemFromParsingName::<PCWSTR, Option<&IBindCtx>, IShellItem>(
                    PCWSTR(hint.as_ptr()), None) {
                    Ok(item) => {
                        let setting = dialog.SetFolder(&item);
                        eprintln!("[Histora] 对话框起始位置 SetFolder({start}) = {:?}",
                                  setting.map(|_| "ok"));
                    }
                    Err(err) => eprintln!("[Histora] 起始位置到不了，对话框按默认位置打开                                            （{start}）：{err}"),
                }
            }
            // 把对话框摆出来并等它收尾（`IFileDialog` 继承的是 `IModalWindow::Show`；
            // windows 0.62 里没有 Execute 这个方法名）。
            match dialog.Show(Some(HWND(owner.unwrap_or(0) as *mut core::ffi::c_void))) {
                Ok(_) => {}
                // 用户按「取消」或直接关掉对话框：那个 HRESULT 是"选择"，不是故障。
                Err(err) if pick_cancelled(&err.code()) => return Ok(None),
                // 其余一律带上原始码：真窗口那一腿读到 `failed|0x…` 就说明还有第三个码，
                // 那时按实测补进来，而不是在这里先猜一个兜底。
                Err(err) => return Err(format!("文件夹对话框未能打开：{err}（{:08x}）",
                                               err.code().0 as u32)),
            }
            let item = dialog.GetResult().map_err(|err| format!("GetResult 失败：{err}"))?;
            // 只要"本机文件系统路径"那一种显示名。虚拟位置（`此电脑`、快速访问里的
            // 命名空间项）会在这里报 E_INVALIDARG —— 那是**该拒**的：把一枚虚拟项的
            // 解析名（`::{20D04FE0-…}`）当工作区路径交下去，比报错难查得多。
            let raw = item.GetDisplayName(SIGDN_FILESYSPATH).map_err(|err| {
                // 虚拟项（此电脑 / 快速访问 / 库节点）拿不到文件系统路径。
                // 这里不猜它是什么：拿它自己的解析名一起报出来，报错才归因得了。
                let parsing = item.GetDisplayName(SIGDN_DESKTOPABSOLUTEPARSING)
                    .map(|name| wide_text(name.0 as *const u16))
                    .unwrap_or_else(|inner| format!("<解析名也读不出：{inner}>"));
                format!("对话框交回的位置不是一个本机文件夹路径（{err}）；那里读到的是 {parsing}；                         请把位置选在磁盘上的真实文件夹里")
            })?;
            let text = wide_text(raw.0 as *const u16);
            // 归因用的这一句是本轮被逼出来的：屏上出现的位置与探针问的位置不一致时
            // （实测两次都出现，屏上是外壳自己的运行时目录，问的是沙箱里的空目录），
            // 只有外壳自己说出"对话框到底交回了哪一条"，才分得清是 `GetResult` 没按
            // `SetFolder` 交，还是交回之后在轮询/页面那一段被换了。没有这一句就只能猜。
            eprintln!("[Histora] 对话框交回位置 GetResult→GetDisplayName(FILESYSPATH) = {text}");
            // 读完立刻把那块 Shell 分配的内存还掉。
            CoTaskMemFree(Some(raw.0 as *const core::ffi::c_void));
            if text.trim().is_empty() {
                return Err("文件夹对话框交回了一个空位置".to_string());
            }
            Ok(Some(text))
        }
    })();
    if coinitialized {
        unsafe { CoUninitialize() };
    }
    outcome
}

#[cfg(not(windows))]
fn pick_folder_blocking(title: &str, _owner: Option<isize>,
                        _initial: Option<&str>) -> Result<Option<String>, String> {
    Err(format!("这一台不是 Windows，外壳没有交回文件夹对话框（{title}）"))
}

/// 人挑完位置并点了第一个按钮之后才拼出来的那几个参数。顺序固定：
/// 位置、史料库（可重复）、报告落点、最后才是创建许可。
/// 四条开关的**拼写**全部来自启动器（见 `FIRST_RUN_LOGIC_KEYS` 的注释）；
/// 空位置在这之前就被 `FirstRunSelection::usable` 挡住了，不会带着空串去启动一轮。
fn first_run_argv(offer: &FirstRunOffer, selection: &FirstRunSelection,
                  report_file: &std::path::Path) -> Vec<String> {
    let mut argv = vec![offer.root_flag.clone(), selection.workspace_root.clone()];
    for root in &selection.library_roots {
        argv.push(offer.library_flag.clone());
        argv.push(root.clone());
    }
    argv.push(offer.report_flag.clone());
    argv.push(report_file.to_string_lossy().into_owned());
    argv.push(offer.consent_flag.clone());
    argv
}

/// 投给页面的那一次调用。命令行开关**不进页面**（`FIRST_RUN_FLAG_KEYS` 那四条被排除）：
/// 能读到开关的脚本，等于把"要不要建工作区"交给了 DOM。
fn first_run_script(offer: &FirstRunOffer, detail: &str) -> String {
    let mut fields = offer.values.iter()
        .filter(|(key, _)| !FIRST_RUN_FLAG_KEYS.contains(&key.as_str()))
        .map(|(key, value)| format!("{}:{}", js_quote(key), js_quote(value)))
        .collect::<Vec<_>>();
    // 三个由外壳补的键也带同一个前缀：页面上"要读什么"就只有一种命名形状（`need` 那张表）。
    // `code` 是稳定码本身，页面用它核对这一屏确实是首配屏（同恢复屏那条判据）。
    fields.push(format!("\"firstrun_actions\": [{}]",
                        offer.actions.iter().map(|a| js_quote(a)).collect::<Vec<_>>().join(",")));
    fields.push(format!("\"firstrun_code\": {}", js_quote(FIRST_RUN_REQUIRED)));
    fields.push(format!("\"firstrun_detail\": {}", js_quote(&compact(detail, 900))));
    format!("renderFirstRun({{{}}});", fields.join(", "))
}

fn read_first_run_offer(app: &AppHandle) -> Option<FirstRunOffer> {
    let path = error_file_of(app)?;
    parse_first_run_offer(&fs::read_to_string(path).ok()?).ok()
}

fn first_run_report_file(app: &AppHandle) -> Option<PathBuf> {
    Some(scratch_file(&scratch_dir(app).ok()?, "first-run-report", "json"))
}

/// 首配屏：文案、开关拼写与落点事实都来自启动器写在 startup-error 文件里的扁平字段，
/// 外壳把它摆出来、接住一次点击，然后**只在那一下是「创建工作空间」时**再拉起一轮。
///
/// 四条禁令对应四支代码：
/// - 没点创建就绝不带 `--first-run-*` 再启动（Cancel / NoDecision / Incomplete 都不 spawn）；
/// - 「取消」不建任何目录、库或史料库 —— 这一支连进程都没再拉起，而启动器那侧的拒绝
///   路径本身就只读磁盘（`inspect_first_run_target` 默认 probe_writable=false）；
/// - 空位置不冒充"用户选了默认位置"（`Incomplete` 具名报，不回落 packaged_default）；
/// - 外壳不建工作区、不猜落点：它只把位置交给启动器，核对与创建都在启动器那侧。
fn offer_first_run(app: &AppHandle, detail: &str) -> Result<Booted, (String, String)> {
    reset_first_run_decision();
    let offer = match read_first_run_offer(app) {
        Some(offer) => offer,
        None => return Err((FIRST_RUN_OFFER_UNREADABLE.to_string(), format!(
            "启动器没有交出一份读得出来的首配屏内容，因此没有给出「创建工作空间」；\
             本轮详情 {detail}｜错误文件 {:?}", error_file_of(app)))),
    };
    let state = offer.state.clone();
    if let Ok(mut guard) = FIRST_RUN_OFFER.lock() {
        *guard = Some(offer.clone());
    }
    eprintln!("[Histora] 首配屏就位：状态={state}，动作={} 个，等待用户选择（上限 {} 秒）",
              offer.actions.len(), first_run_wait().as_secs());
    let script = first_run_script(&offer, detail);
    let title = format!("Histora — 第一次运行 [{FIRST_RUN_REQUIRED}]");
    let deadline = Instant::now() + first_run_wait();
    let choice = loop {
        if let Some(window) = app.get_webview_window(WINDOW_LABEL) {
            let _ = window.set_title(&title);
            let _ = window.eval(script.clone());
        }
        thread::sleep(Duration::from_millis(600));
        let (probe, selection) = take_first_run_decision();
        if let Some(choice) = first_run_step(probe, selection, Instant::now() >= deadline) {
            break choice;
        }
    };
    match choice {
        FirstRunChoice::Create(selection) => {
            eprintln!("[Histora] 用户选择了「{}」：工作区={} 史料库={} 个",
                      offer.actions.first().cloned().unwrap_or_default(),
                      selection.workspace_root, selection.library_roots.len());
            let report = first_run_report_file(app).ok_or_else(|| (
                FIRST_RUN_OFFER_UNREADABLE.to_string(),
                "外壳状态目录解析不出来，创建那一轮没有可写的报告落点；本次不启动创建".to_string()))?;
            // 上一轮的报告不能冒充这一轮：先摘掉，创建轮再由启动器重新写。
            let _ = fs::remove_file(&report);
            reset_first_run_decision();
            if let Some(window) = app.get_webview_window(WINDOW_LABEL) {
                let _ = window.set_title("Histora — 正在创建研究工作区");
            }
            boot(app, &first_run_argv(&offer, &selection, &report))
        }
        FirstRunChoice::Incomplete => Err((FIRST_RUN_INCOMPLETE.to_string(), format!(
            "已记录「创建」但没有带上工作空间位置，因此没有启动创建那一轮（空位置会退回到出厂默认目录）；\
             没有建目录、没有建库、没有登记史料库。本轮详情 {detail}"))),
        FirstRunChoice::Cancel => Err((FIRST_RUN_CANCELLED.to_string(), format!(
            "已选择「{}」：没有以创建许可再启动一次，没有建目录、没有建库、没有登记史料库、\
             没有改写配置指针；下次启动会给出同一个首配屏。本轮详情 {detail}",
            offer.actions.get(2).cloned().unwrap_or_else(|| "取消".to_string())))),
        FirstRunChoice::NoDecision => Err((FIRST_RUN_NO_DECISION.to_string(), format!(
            "{} 秒内没有任何选择，工作区没有创建：没有再拉起本地服务，也没有建目录、建库或登记史料库。\
             本轮详情 {detail}", first_run_wait().as_secs()))),
    }
}

/// 一轮完整启动。端口协商失败（被抢先占用）在**这一轮内部**有界重试。
///
/// `extra_args` 是**这一轮**要比首轮多带的那几个参数，而且只有两个来源：
/// `offer_recovery` 在用户点过「恢复数据库并继续」之后交出启动器给的那个开关，
/// `offer_first_run` 在用户点过「创建工作空间」之后交出启动器给的那四个开关与位置。
/// 正常首轮一律空集。外壳不自己拼这些参数（Owner PHASE 2）：
/// 命令行里少它/多它这一件事，必须能由启动器那一侧的解释器单独判定。
fn boot(app: &AppHandle, extra_args: &[String]) -> Result<Booted, (String, String)> {
    let dir = runtime_dir(app).map_err(|reason| ("RUNTIME_MISSING".to_string(), reason))?;
    let exe = dir.join(RUNTIME_EXE);
    if !exe.is_file() {
        return Err(("RUNTIME_MISSING".to_string(), format!("{} 不存在", exe.display())));
    }
    if !dir.join("_internal").is_dir() {
        return Err(("RUNTIME_RESOURCES_INCOMPLETE".to_string(),
                    format!("{} 缺少 _internal 资源目录", dir.display())));
    }
    let scratch = scratch_dir(app)?;
    fs::create_dir_all(&scratch)
        .map_err(|err| ("RUNTIME_DIR_UNWRITABLE".to_string(), format!("{scratch:?}：{err}")))?;

    let mut last_error = ("PORT_FILE_MISSING".to_string(), "没有进入端口协商".to_string());
    for negotiation in 0..MAX_PORT_NEGOTIATIONS {
        let port = match negotiate_port() {
            Ok(port) => port,
            Err(detail) => {
                last_error = ("PORT_ALREADY_IN_USE".to_string(), detail);
                thread::sleep(Duration::from_millis(300));
                continue;
            }
        };
        let nonce = owner_nonce();
        eprintln!("[Histora] 端口协商={port} nonce 长度={} 额外参数={:?}",
                  nonce.len(), extra_args);
        let port_file = scratch_file(&scratch, "port", "json");
        let error_file = scratch_file(&scratch, "startup-error", "json");
        let log_file = scratch_file(&scratch, "backend", "log");
        let _ = fs::remove_file(&port_file);
        let _ = fs::remove_file(&error_file);
        let mut child = match spawn_backend(&exe, port, &nonce, &port_file, &error_file,
                                            &log_file, extra_args) {
            Ok(handle) => handle,
            Err(err) => return Err(("RUNTIME_START_FAILED".to_string(), err)),
        };
        eprintln!("[Histora] 已拉起 owned 子进程 pid={}", child.id());
        match handshake(&mut child, &port_file, &error_file, &log_file, port, &nonce) {
            Ok(python_pid) => {
                if negotiation > 0 {
                    eprintln!("[Histora] 端口协商第 {} 次成功于 {port}", negotiation + 1);
                }
                return Ok(Booted { port, child, nonce, python_pid });
            }
            Err((code, detail)) => {
                kill_tree(child.id());
                let _ = child.wait();
                if code == "PORT_ALREADY_IN_USE" && negotiation + 1 < MAX_PORT_NEGOTIATIONS {
                    last_error = (code, detail);
                    thread::sleep(Duration::from_millis(300));
                    continue; // 换端口重来：这是外壳自己的选择，不去动占端口的进程
                }
                return Err((code, detail));
            }
        }
    }
    Err(last_error)
}

/// 端口文件 / 启动错误文件 / 子进程退出三件事同时等；先出现谁就按谁判。
fn handshake(child: &mut Child, port_file: &std::path::Path, error_file: &std::path::Path,
             log_file: &std::path::Path, port: u16, nonce: &str) -> Result<u32, (String, String)> {
    let budget = port_wait();
    let deadline = Instant::now() + budget;
    let payload = loop {
        // 三件事分开判：真退了 / 还在 / **等不了**。"等不了"不是"退了"（Owner P0-2）。
        match wait_step(child) {
            WaitStep::Exited { code, .. } => {
                // 运行时自己具名报过东西，就按它报的码说话；没有则按"交出端口信息之前就死了"。
                let (name, detail) = match read_error_file(error_file) {
                    Some(record) => (mapped_startup_error(&record.code).to_string(),
                                     format!("运行时具名报 {}: {}", record.code, record.detail)),
                    None => (if code == 0 {
                        "BACKEND_UNEXPECTED_EXIT".to_string()
                    } else {
                        "RUNTIME_START_FAILED".to_string()
                    }, format!("本地服务在交出端口信息之前退出（退出码 {code}）")),
                };
                return Err((name, format!("{detail}｜日志尾部 {}", tail(log_file))));
            }
            WaitStep::WaitError { pid, error } => {
                return Err(("RUNTIME_WAIT_FAILED".to_string(), format!(
                    "无法等待 owned 子进程 {pid}：{error}；日志尾部 {}", tail(log_file))))
            }
            _ => {}
        }
        if let Some(text) = read_if_ready(port_file) {
            break text;
        }
        if Instant::now() >= deadline {
            return Err(("PORT_FILE_MISSING".to_string(),
                        format!("等待 {} 秒没有端口文件；日志尾部 {}",
                                budget.as_secs(), tail(log_file))));
        }
        thread::sleep(Duration::from_millis(150));
    };

    let schema = payload.text("schema").unwrap_or_default();
    if schema != PORT_FILE_SCHEMA {
        return Err(("PORT_FILE_INVALID".to_string(),
                    format!("端口文件 schema={schema:?}，期望 {PORT_FILE_SCHEMA}")));
    }
    let reported_nonce = payload.text("owner_nonce").unwrap_or_default();
    let reported_shell = payload.number("shell_pid").unwrap_or(0) as u32;
    let reported_parent = payload.number("bootloader_pid").unwrap_or(0) as u32;
    let reported_python = payload.number("python_pid").unwrap_or(0) as u32;
    let base_url = payload.text("base_url").unwrap_or_default();
    let reported_port = payload.number("port").unwrap_or(0);
    if reported_nonce != nonce || reported_shell != std::process::id() {
        return Err(("OWNERSHIP_MISMATCH".to_string(), format!(
            "端口文件里的 nonce/shell_pid 不是本轮的（nonce 匹配={}，shell_pid={} 期望 {}）",
            reported_nonce == nonce, reported_shell, std::process::id())));
    }
    // 进程拓扑按**实测**判定，不靠猜：onedir 的 windowed exe 现在是一层（子进程自己就是
    // 服务进程，父进程是本外壳），onedir 的双层形态（bootloader→python）也必须能过。
    // 两种形状都不匹配 = 写这个文件的过程不在我们拥有的进程树里 = 拒。
    let one_layer = reported_python == child.id() && reported_parent == std::process::id();
    let two_layer = reported_parent == child.id();
    if !(one_layer || two_layer) {
        return Err(("OWNERSHIP_MISMATCH".to_string(), format!(
            "端口文件的进程归属对不上：写文件者 pid={} 的父 pid={}，而本外壳直接子进程是 {}；\
             已拒绝使用其端口（外壳不会去连接不是自己拉起的服务）",
            reported_python, reported_parent, child.id())));
    }
    if reported_port != u64::from(port) || !base_url.starts_with("http://127.0.0.1:") {
        return Err(("PORT_FILE_INVALID".to_string(), format!(
            "端口文件说 port={reported_port} base_url={base_url}，与协商的 127.0.0.1:{port} 不符")));
    }
    if let Err(reason) = wait_for_health(port, child, nonce) {
        return Err((reason, format!("日志尾部 {}", tail(log_file))));
    }
    Ok(reported_python)
}

fn read_if_ready(path: &std::path::Path) -> Option<serde_like> {
    // 运行时用 os.replace 原子落盘，所以"能读成一个对象"就等于"内容完整"；
    // 不完整（缺尾括号、非 JSON）继续等，等不到按 PORT_FILE_* 报错，绝不半解析着往下连。
    serde_like::new(fs::read_to_string(path).ok()?)
}

struct ErrorRecord { code: String, detail: String }

fn read_error_file(path: &std::path::Path) -> Option<ErrorRecord> {
    let text = fs::read_to_string(path).ok()?;
    let payload = serde_like::new(text)?;
    if payload.text("schema")? != ERROR_FILE_SCHEMA {
        return None;
    }
    Some(ErrorRecord { code: payload.text("code")?, detail: payload.text("detail")
        .unwrap_or_default() })
}

fn negotiate_port() -> Result<u16, String> {
    // 默认问系统要一个空闲端口。给了 HISTORA_PREFERRED_PORT 就**必须**用它（固定端口是
    // 用户与验收都要的能力），占用时在这里就具名拒掉——外壳不重试杀进程，只换号或报错。
    if let Some(preferred) = std::env::var("HISTORA_PREFERRED_PORT").ok()
        .and_then(|v| v.parse::<u16>().ok()) {
        match TcpListener::bind(("127.0.0.1", preferred)) {
            Ok(listener) => {
                let port = listener.local_addr().map_err(|e| e.to_string())?.port();
                drop(listener); // 真正 bind 的是运行时；这里只确认"这一瞬间它是空的"
                Ok(port)
            }
            Err(err) => Err(format!(
                "指定端口 127.0.0.1:{preferred} 已被占用（{err}）；外壳不会去终止占用它的进程")),
        }
    } else {
        let listener = TcpListener::bind(("127.0.0.1", 0))
            .map_err(|err| format!("本机没有可用的回环端口：{err}"))?;
        let port = listener.local_addr().map_err(|err| err.to_string())?.port();
        drop(listener);
        Ok(port)
    }
}


// ---------------------------------------------------------------- 生命周期判定（可注入）
// 这三层拆开是有原因的：Owner P0-2 要求"try_wait 报错不得当成退出、不得丢下一个可能还
// 活着的 Child、不得因此起第二个后端"。只在生产循环里写 if/else 的话，这条分支只能靠读码
// 相信；把"探测结果"与"该做什么"变成纯函数后，单元测试可以直接注入 OS 错误、注入"报错后
// 又退出"，断言动作本身（desktop/d1/d12_measure.py 还会跑一次"投毒"证明断言有牙齿）。
#[derive(Clone, PartialEq, Debug)]
enum TryOutcome {
    Running,
    Exited(i32),
    Failed(String),
}

#[derive(Clone, PartialEq, Debug)]
enum WaitStep {
    NoChild,
    Alive,
    Exited { pid: u32, code: i32 },
    WaitError { pid: u32, error: String },
}

trait TryWait {
    fn pid(&self) -> u32;
    fn probe(&mut self) -> TryOutcome;
}

impl TryWait for Child {
    fn pid(&self) -> u32 {
        Child::id(self)
    }
    fn probe(&mut self) -> TryOutcome {
        match Child::try_wait(self) {
            Ok(Some(status)) => TryOutcome::Exited(status.code().unwrap_or(-1)),
            Ok(None) => TryOutcome::Running,
            Err(err) => TryOutcome::Failed(err.to_string()),
        }
    }
}

fn wait_step(child: &mut impl TryWait) -> WaitStep {
    let pid = child.pid();
    match child.probe() {
        TryOutcome::Exited(code) => WaitStep::Exited { pid, code },
        TryOutcome::Running => WaitStep::Alive,
        // 报错**不等于**进程退了：当成退出就是把还活着的服务丢出手掌（既不杀也不等），
        // 下一次 boot() 就会起第二个后端写同一个工作区。
        TryOutcome::Failed(error) => WaitStep::WaitError { pid, error },
    }
}

#[derive(PartialEq, Debug)]
enum WaitDecision {
    KeepWatching,
    Finish,
    Relaunch { pid: u32, code: i32 },
    Terminate { pid: u32, code: &'static str, detail: String },
}

fn decide(step: WaitStep, shutting: bool, already_relaunched: usize) -> WaitDecision {
    match step {
        WaitStep::NoChild | WaitStep::Alive => WaitDecision::KeepWatching,
        WaitStep::WaitError { pid, error } => WaitDecision::Terminate {
            pid,
            code: "RUNTIME_WAIT_FAILED",
            detail: format!("无法等待 owned 子进程 {pid}：{error}；外壳已终止它，\
                            避免第二个后端写同一个工作区"),
        },
        WaitStep::Exited { pid, code } => {
            if shutting {
                return WaitDecision::Finish;
            }
            if already_relaunched < MAX_RELAUNCH {
                WaitDecision::Relaunch { pid, code }
            } else {
                WaitDecision::Terminate {
                    pid,
                    code: "BACKEND_UNEXPECTED_EXIT",
                    detail: format!("owned HCIS-Runtime 退出码 {code}；有界重启次数 \
                                    {MAX_RELAUNCH} 已用尽，外壳不再自动重试"),
                }
            }
        }
    }
}

/// 摘走我们拥有的 Child 并**确认**它已经不在了。返回 Err 表示"没能确认"，
/// 调用方必须因此停止重启，而不是把它扔掉继续。
fn reap_owned(app: &AppHandle, pid: u32) -> Result<(), String> {
    kill_tree(pid);
    let taken = match app.state::<Shell>().0.lock() {
        Ok(mut guard) => guard.take(),
        Err(_) => None,
    };
    let mut child = match taken {
        Some(child) => child,
        None => return Ok(()),
    };
    let deadline = Instant::now() + Duration::from_secs(10);
    loop {
        match wait_step(&mut child) {
            WaitStep::Exited { .. } => return Ok(()),
            WaitStep::WaitError { error, .. } => {
                return Err(format!("pid={pid} 等待失败：{error}"))
            }
            _ => {}
        }
        if Instant::now() >= deadline {
            return Err(format!("pid={pid} 在 10s 内未确认退出，可能仍在场"));
        }
        thread::sleep(Duration::from_millis(200));
    }
}

fn watch_backend_exit(app: &AppHandle, already_relaunched: usize) {
    loop {
        thread::sleep(Duration::from_millis(1500));
        let step = {
            let state = app.state::<Shell>();
            let Ok(mut guard) = state.0.lock() else { return };
            match guard.as_mut() {
                Some(child) => wait_step(child),
                None => WaitStep::NoChild,
            }
        };
        let shutting = app.state::<Life>().0.lock()
            .map(|guard| guard.shutting_down).unwrap_or(true);
        match decide(step, shutting, already_relaunched) {
            WaitDecision::KeepWatching => continue,
            WaitDecision::Finish => return,
            WaitDecision::Terminate { pid, code, detail } => {
                let note = match reap_owned(app, pid) {
                    Ok(()) => String::new(),
                    Err(reason) => format!("；收尾未能确认：{reason}"),
                };
                // 走到这里窗口里显示的是**产品页面**（上一次成功导航过去的），启动页那套中文
                // 错误面已经不在场。Owner 要求终止态的错误必须能在窗口里看见，所以先把窗口
                // 收回外壳自己的启动页再落文字 —— 产品 UI 一行没动。
                show_error_page(app);
                report(app, code, &describe(code).0, &(detail + &note));
                return;
            }
            WaitDecision::Relaunch { pid, code } => {
                if let Err(reason) = reap_owned(app, pid) {
                    // 第一个还没确认离场就起第二个 = 两个后端写同一个工作区。宁可乐观地
                    // 停住并把原因写进窗口，也不"顺手再起一个"。
                    show_error_page(app);
                    report(app, "RUNTIME_WAIT_FAILED", &describe("RUNTIME_WAIT_FAILED").0,
                           &format!("退出码 {code} 后收尾未能确认：{reason}；\
                                     为避免第二个后端写同一个工作区，外壳不再自动重启"));
                    return;
                }
                if let Ok(mut life) = app.state::<Life>().0.lock() {
                    life.healthy = false;
                }
                fail(app, "BACKEND_UNEXPECTED_EXIT",
                     &format!("{}（将在有界次数内自动重启）", describe("BACKEND_UNEXPECTED_EXIT").0),
                     &format!("owned HCIS-Runtime 退出码 {code}；第 {} 次重启中",
                              already_relaunched + 1));
                thread::sleep(Duration::from_millis(700));
                // 自动重启**不带**恢复开关，也不带创建许可：那一轮的授权只可能是这一次启动里
                // 人在屏上点出来的，而崩溃重启不是（Owner PHASE 2「只在显式选择之后开始」）。
                match boot(app, &[]) {
                    Ok(booted) => {
                        // 与首轮同一段收养逻辑（Endpoint 也要换成新一轮的端口与凭据）：
                        // 崩溃重启后还拿着上一轮的 nonce 去请它退出，只会得到一条注定失败的请求。
                        // `true`：这一刻屏幕上还是产品页，工作区被拒时得先收回启动页再落文字。
                        adopt_and_show(app, booted, true);
                        watch_backend_exit(app, already_relaunched + 1);
                        return;
                    }
                    Err((err_code, detail)) => {
                        show_error_page(app);
                        if err_code == RECOVERY_REQUIRED {
                            // 崩溃最常见的收尾就是留下一份没合并的 WAL。重启被拒之后不给人
                            // 一个恢复屏、只报个码，等于让"上次没收尾"变成死路；但也不会
                            // 因为"刚才崩的是我"就自动带开关重启 —— 决定还是得人来点。
                            match offer_recovery(app, &detail) {
                                Ok(booted) => {
                                    // show_error_page 已经把窗口收回启动页了，恢复屏就在那儿。
                                    adopt_and_show(app, booted, false);
                                    watch_backend_exit(app, already_relaunched + 1);
                                    return;
                                }
                                Err((name, reason)) => {
                                    report(app, &name, &describe(&name).0, &reason);
                                    return;
                                }
                            }
                        }
                        if err_code == FIRST_RUN_REQUIRED {
                            // 这一支真到得了：创建那一轮如果在"目录已建、指针未写"之间被终止，
                            // 下一次读数仍是"没配过的新装"，重启就会被启动器按首配屏拒掉。
                            // 给同一个屏，不给人一句"启动失败"—— 位置还得由人来挑。
                            // 与恢复那支同理：不因为"刚才崩的是我"就自动带创建许可重启。
                            match offer_first_run(app, &detail) {
                                Ok(booted) => {
                                    adopt_and_show(app, booted, false);
                                    watch_backend_exit(app, already_relaunched + 1);
                                    return;
                                }
                                Err((name, reason)) => {
                                    report(app, &name, &describe(&name).0, &reason);
                                    return;
                                }
                            }
                        }
                        report(app, &err_code, &describe(&err_code).0, &detail);
                        return;
                    }
                }
            }
        }
    }
}

/// 崩溃之后**曾经成功导航到产品页**的那一类失败：先把窗口收回随包启动页，再落文字。
///
/// 为什么不能直接 report()：report() 是把 `renderBootFailure(...)` 投给"当前文档"，
/// 而崩溃发生时当前文档是产品页（`http://127.0.0.1:<port>/`），产品页里没有这个函数，
/// 于是标题换了、正文一个字都没说 —— 这是实测出来的，不是推测：
/// `desktop/d1/D1_3R_ERROR_STATES_rerun_D13RP420261022T025948Z.json` 的 E1 在读到
/// `[BACKEND_UNEXPECTED_EXIT]` 标题的那几屏上，DOM 仍是产品页且
/// `renderBootFailure=undefined`、`#boot` 不在场；而终止那一支（原先就走了这一步）
/// 18/18 次采样都读到了中文正文与详情。Owner 的判据：代码里检测到但从未显示给人看，
/// 不是 UI 验收 PASS。
///
/// 首启失败那几条**不**走这里：那时窗口本来就在启动页上，多余的收回只会让它重刷一次。
fn fail(app: &AppHandle, code: &str, message: &str, detail: &str) {
    show_error_page(app);
    report(app, code, message, detail);
}

/// 把窗口导航回随包的启动页（错误面）。两条 origin 是 Windows/非 Windows 的差异。
fn show_error_page(app: &AppHandle) {
    let window = match app.get_webview_window(WINDOW_LABEL) {
        Some(window) => window,
        None => return,
    };
    for candidate in ["http://tauri.localhost/index.html", "tauri://localhost/index.html"] {
        if let Ok(url) = candidate.parse::<tauri::Url>() {
            if window.navigate(url).is_ok() {
                thread::sleep(Duration::from_millis(1200));
                return;
            }
        }
    }
}

// ---------------------------------------------------------------- resources
/// 随包运行位置：env（开发与验收注入用）→ Tauri resources → exe 同级（便携版）。
/// 三条都是**相对安装位置**的解析；开发根与历史交付根不参与。
fn runtime_dir(app: &AppHandle) -> Result<PathBuf, String> {
    let mut tried = Vec::new();
    if let Some(dir) = std::env::var_os("HISTORA_RUNTIME_DIR") {
        tried.push(PathBuf::from(dir));
    }
    if let Ok(resources) = app.path().resource_dir() {
        tried.push(resources.join(RUNTIME_DIR));
    }
    if let Ok(exe) = std::env::current_exe() {
        if let Some(parent) = exe.parent() {
            tried.push(parent.join(RUNTIME_DIR));
        }
    }
    for candidate in &tried {
        if candidate.join(RUNTIME_EXE).is_file() {
            return Ok(candidate.clone());
        }
    }
    Err(format!("{RUNTIME_EXE} 未找到；已尝试 {}",
        tried.iter().map(|p| p.display().to_string()).collect::<Vec<_>>().join(" | ")))
}

/// 交给我们拉起的那个命令行**形状**（不含可执行文件本身）。
/// 单独成函数有两个理由：① 「没有用户点过就没有恢复/创建开关」这一条要能被单元两侧都测到
/// （空集里搜不到那些串、非空集里原样出现）；② 开关与位置的字面值来自启动器给出的那份
/// 屏面内容，外壳不持有第二份拼写 —— 两处各写一遍，迟早拼出启动器不认的参数。
/// 空白那一条会被摘掉：一个空串到了 argparse 那边可能把后一个开关顶掉位置。
fn backend_argv(port: u16, nonce: &str, port_file: &std::path::Path,
                error_file: &std::path::Path, log_file: &std::path::Path,
                extra_args: &[String]) -> Vec<String> {
    let mut argv = vec![
        "--no-browser".to_string(),
        "--port".to_string(),
        port.to_string(),
        "--port-file".to_string(),
        port_file.to_string_lossy().to_string(),
        "--startup-error-file".to_string(),
        error_file.to_string_lossy().to_string(),
        "--owner-nonce".to_string(),
        nonce.to_string(),
        "--log-file".to_string(),
        log_file.to_string_lossy().to_string(),
        "--parent-pid".to_string(),
        std::process::id().to_string(),
    ];
    argv.extend(extra_args.iter()
        .filter(|arg| !arg.trim().is_empty())
        .cloned()
        .collect::<Vec<String>>());
    argv
}

fn spawn_backend(exe: &PathBuf, port: u16, nonce: &str, port_file: &std::path::Path,
                 error_file: &std::path::Path, log_file: &std::path::Path,
                 extra_args: &[String])
                 -> Result<Child, String> {
    let argv = backend_argv(port, nonce, port_file, error_file, log_file, extra_args);
    let mut command = Command::new(exe);
    command
        .current_dir(exe.parent().unwrap_or(std::path::Path::new(".")))
        .args(&argv)
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null());
    #[cfg(windows)]
    command.creation_flags(CREATE_NO_WINDOW);
    command.spawn().map_err(|err| err.to_string())
}

// ---------------------------------------------------------------- tiny JSON reader
// 外壳只读自己那侧写的扁平对象，不值得为一个握手引序列化依赖；但**解析不出来必须报错**，
// 绝不拿默认端口/默认 nonce 继续（那等于把归属校验写成摆设）。
//
// 取值必须按 JSON 的"键 : 值"结构走，不能拿 `"key":"` 这种连写当标记：Python 那侧
// `json.dumps` 默认写成 `"key": "value"`（冒号后带空格），按连写匹配的读取器会**静默返回空**，
// 于是归属校验变成"永远对不上"（D1-2 实测第一轮就是这样把好的端口文件判成 schema=""）。
// 标定方式是双向的：真生产者写出的端口文件必须被接受（正对照），被投毒的必须按具名原因拒
// ——见 desktop/d1/d12_measure.py 的 battery 与 poisoned 两组。
struct serde_like(Option<String>);

impl serde_like {
    fn new(text: String) -> Option<Self> {
        let trimmed = text.trim();
        if trimmed.starts_with('{') && trimmed.ends_with('}') {
            Some(Self(Some(text)))
        } else {
            None
        }
    }
    /// 键之后的原始值文本（已跳过两侧空白）；键不存在或结构不对返回 None。
    fn value_after(&self, key: &str) -> Option<&str> {
        let text = self.0.as_deref()?;
        let marker = format!("\"{key}\"");
        let mut cursor = 0usize;
        loop {
            let rest = &text[cursor..];
            let offset = rest.find(&marker)?;
            let after_key = &text[cursor + offset + marker.len()..];
            let after_colon = after_key.trim_start();
            if let Some(value) = after_colon.strip_prefix(':') {
                let value = value.trim_start();
                if value.starts_with('"') || value.starts_with(|c: char| c.is_ascii_digit()) {
                    return Some(value);
                }
            }
            // 命中的是别的键名的子串（例如 "port" 在 "python_pid" 里不会出现，但 "pid" 会），
            // 继续往后找同名的下一个位置，而不是拿第一次命中就交差。
            cursor = cursor + offset + marker.len();
            if cursor >= text.len() {
                return None;
            }
        }
    }
    fn number(&self, key: &str) -> Option<u64> {
        let value = self.value_after(key)?;
        let digits: String = value.chars().take_while(|c| c.is_ascii_digit()).collect();
        if digits.is_empty() { None } else { digits.parse().ok() }
    }
    fn text(&self, key: &str) -> Option<String> {
        let value = self.value_after(key)?;
        let inner = value.strip_prefix('"')?;
        let mut out = String::new();
        let mut escaped = false;
        for c in inner.chars() {
            if escaped {
                out.push(match c { 'n' => '\n', 't' => '\t', other => other });
                escaped = false;
            } else if c == '\\' { escaped = true; }
            else if c == '"' { break; }
            else { out.push(c); }
        }
        Some(out)
    }
}

/// 每次启动一个新的归属随机数；写文件与 HTTP 头两处必须对得上（见文件头第 1 条）。
fn owner_nonce() -> String {
    let mut bytes = [0u8; 16];
    #[cfg(windows)]
    if bcrypt_random(&mut bytes) {
        return hex(&bytes);
    }
    // 取不到系统随机源时退化到 时间^PID^栈地址，仍保证每次启动不同；这条路径会进日志，
    // 不静默（外壳的错误页会带上"nonce 来源=退化"）。
    let nanos = std::time::SystemTime::now()
        .duration_since(std::time::UNIX_EPOCH)
        .map(|d| d.as_nanos() as u64)
        .unwrap_or(0);
    let probe = 0u8;
    let seed = nanos ^ ((std::process::id() as u64) << 17) ^ (&probe as *const u8 as u64);
    for index in 0..16u32 {
        bytes[index as usize] = (seed.rotate_left(index * 5) as u8).wrapping_add(index as u8);
    }
    eprintln!("[Histora] nonce 来源=退化路径（BCryptGenRandom 不可用）");
    hex(&bytes)
}

fn hex(bytes: &[u8]) -> String {
    bytes.iter().map(|b| format!("{b:02x}")).collect()
}

#[cfg(windows)]
fn bcrypt_random(bytes: &mut [u8]) -> bool {
    #[link(name = "bcrypt")]
    extern "system" {
        fn BCryptGenRandom(algorithm: *mut std::ffi::c_void, buffer: *mut u8,
                           length: u32, flags: u32) -> i32;
    }
    const BCRYPT_USE_SYSTEM_PREFERRED_RNG: u32 = 0x0000_0002;
    // 参数顺序按 bcrypt.h：句柄在前、标志在最后。传反了不会崩，但会一直返回
    // STATUS_INVALID_HANDLE，于是每次都悄悄走退化路径——那等于随机源没生效还没人知道。
    unsafe {
        BCryptGenRandom(std::ptr::null_mut(), bytes.as_mut_ptr(), bytes.len() as u32,
                        BCRYPT_USE_SYSTEM_PREFERRED_RNG) == 0
    }
}

// ---------------------------------------------------------------- http
fn http_get(port: u16, path: &str, timeout: Duration, nonce: &str) -> Option<(u16, String)> {
    http_request("GET", port, path, timeout, nonce, "x-histora-verify")
}

/// 写请求带的是**归属凭据头**（`x-histora-owner`），读请求带的是 verify 头：
/// 随包启动器的访问控制只对写方法强制前者（`hcis_desktop.py::install_local_access_guard`），
/// 用错 header 名会得到一条具名 403，而不是"看起来能连上"。
fn http_request(method: &str, port: u16, path: &str, timeout: Duration, nonce: &str,
                credential_header: &str) -> Option<(u16, String)> {
    let address = std::net::SocketAddr::from(([127, 0, 0, 1], port));
    let mut stream = TcpStream::connect_timeout(&address, timeout).ok()?;
    stream.set_read_timeout(Some(timeout)).ok()?;
    stream.set_write_timeout(Some(timeout)).ok()?;
    let request = format!(
        "{method} {path} HTTP/1.1\r\nHost: 127.0.0.1:{port}\r\naccept: application/json\r\n\
         content-length: 0\r\n{credential_header}: {nonce}\r\nconnection: close\r\n\r\n"
    );
    stream.write_all(request.as_bytes()).ok()?;
    let mut raw = Vec::new();
    stream.read_to_end(&mut raw).ok()?;
    let text = String::from_utf8_lossy(&raw).to_string();
    let status: u16 = text.split_whitespace().nth(1)?.parse().ok()?;
    Some((status, text))
}

fn http_post(port: u16, path: &str, timeout: Duration, nonce: &str) -> Option<(u16, String)> {
    http_request("POST", port, path, timeout, nonce, "x-histora-owner")
}

fn header_value(raw: &str, name: &str) -> Option<String> {
    for line in raw.split("\r\n").skip(1) {
        if line.is_empty() {
            break;
        }
        if let Some((key, value)) = line.split_once(':') {
            if key.trim().eq_ignore_ascii_case(name) {
                return Some(value.trim().to_string());
            }
        }
    }
    None
}

fn wait_for_health(port: u16, child: &mut Child, nonce: &str) -> Result<(), String> {
    let budget = health_wait();
    let deadline = Instant::now() + budget;
    while Instant::now() < deadline {
        match wait_step(child) {
            WaitStep::Exited { pid, code } => {
                let _ = (pid, code);
                return Err("BACKEND_UNEXPECTED_EXIT".into());
            }
            // 等待本身出错时，返回值是 RUNTIME_WAIT_FAILED，不是"后端意外退出"：
            // 上层据此终止并且不再 boot 第二个（同一份判据由 shell_tests 注入验证）。
            WaitStep::WaitError { pid, error } => {
                let _ = (pid, error);
                return Err("RUNTIME_WAIT_FAILED".into());
            }
            _ => {}
        }
        if let Some((code, raw)) = http_get(port, "/health", Duration::from_secs(3), nonce) {
            if code == 200 {
                // 归属凭据必须由**应答本身**带回。应答正常但没有我们的 nonce，说明
                // 在这个端口上回话的不是我们拉起的那个进程 —— 立即拒绝，不重试到超时。
                match header_value(&raw, "x-histora-owner") {
                    Some(value) if value == nonce => {
                        if raw.contains("\"status\":\"ok\"") {
                            return Ok(());
                        }
                        return Err("OWNERSHIP_MISMATCH".into());
                    }
                    Some(_) => return Err("OWNERSHIP_MISMATCH".into()),
                    None => return Err("OWNERSHIP_MISMATCH".into()),
                }
            }
        }
        thread::sleep(Duration::from_millis(400));
    }
    Err("BACKEND_HEALTH_TIMEOUT".into())
}

/// 工作区状态由产品自己回答，外壳不猜、不建、不挑。
///
/// fail closed：HTTP 不是 200、body 不是 JSON 对象、没有 `state`，都算"不可用"。之前写的是
/// `state.is_empty() → Ok(())`，那等于把"500 且没有 state"当成工作区就绪，再导航进一个什么都
/// 打不开的界面（独立评审抓出来的那条）。
///
/// 判定必须是纯函数：`(status, header, body) → 结论`。这样才能按单元测试注入 500 / 503 /
/// 非 JSON / 缺 state / 冒号后带空格的合法 READY（真产品 Starlette 就是带空格的那一派），
/// 而不用真的把后端搞成 500。
#[derive(PartialEq, Debug)]
enum StatusVerdict {
    Ready,
    PermissionDenied(String),
    Unavailable(String),
    OwnershipMismatch,
}

fn judge_workspace(status: u16, header: Option<&str>, nonce: &str, body: &str) -> StatusVerdict {
    if status != 200 {
        return StatusVerdict::Unavailable(format!("/api/storage/status 返回 HTTP {status}"));
    }
    if header.map(|value| value != nonce).unwrap_or(true) {
        return StatusVerdict::OwnershipMismatch;
    }
    let parsed = match serde_like::new(body.to_string()) {
        Some(payload) => payload,
        None => return StatusVerdict::Unavailable("<产品回的不是 JSON 对象，按不可用处理>".into()),
    };
    let state = parsed.text("state").unwrap_or_default();
    if state == "READY" || state == "READY_FOR_INITIALIZATION" {
        return StatusVerdict::Ready;
    }
    if state.contains("PERMISSION") {
        return StatusVerdict::PermissionDenied(format!("state={state}"));
    }
    let actions = body.split("\"allowed_actions\"").nth(1)
        .map(|rest| rest.trim_start().strip_prefix('[').unwrap_or("")
            .split(']').next().unwrap_or("")
            .replace(' ', "").replace('"', "").replace(',', " "))
        .unwrap_or_default();
    StatusVerdict::Unavailable(format!("state={} allowed_actions={}",
        if state.is_empty() { "<产品没给出 state，按不可用处理>" } else { &state }, actions))
}

fn workspace_state(app: &AppHandle, port: u16, nonce: &str) -> Result<(), (String, String)> {
    let _ = app;
    match http_get(port, "/api/storage/status", Duration::from_secs(8), nonce) {
        Some((status, raw)) => {
            let header = header_value(&raw, "x-histora-owner");
            let body = raw.split("\r\n\r\n").nth(1).unwrap_or("").to_string();
            match judge_workspace(status, header.as_deref(), nonce, &body) {
                StatusVerdict::Ready => Ok(()),
                StatusVerdict::OwnershipMismatch => Err(("OWNERSHIP_MISMATCH".into(),
                    "/api/storage/status 的应答没有带回本轮归属凭据".into())),
                StatusVerdict::PermissionDenied(detail) =>
                    Err(("WORKSPACE_PERMISSION_DENIED".into(), detail)),
                StatusVerdict::Unavailable(detail) =>
                    Err(("WORKSPACE_UNAVAILABLE".into(), detail)),
            }
        }
        None => Err(("BACKEND_HEALTH_TIMEOUT".into(), "/api/storage/status 无响应".into())),
    }
}

// ---------------------------------------------------------------- UI surface
fn show(app: &AppHandle, port: u16, nonce: &str) {
    let url = format!("http://127.0.0.1:{port}/");
    let window = match app.get_webview_window(WINDOW_LABEL) {
        Some(window) => window,
        None => return,
    };
    match url.parse::<tauri::Url>() {
        Ok(parsed) => {
            if let Err(err) = window.navigate(parsed) {
                report(app, "NAVIGATE_REFUSED", &describe("NAVIGATE_REFUSED").0, &err.to_string());
            } else {
                // 崩溃重启成功后，标题不能还挂着上一轮的"启动失败 [CODE]"——
                // 那会让窗口显示的状态与实际状态相反（错误要准确，恢复也要准确）。
                let _ = window.set_title(PRODUCT_TITLE);
                inject_owner_credential(app, nonce);
            }
        }
        Err(err) => report(app, "NAVIGATE_REFUSED", &describe("NAVIGATE_REFUSED").0, &err.to_string()),
    }
}

/// 把归属凭据交给页面：写进 **sessionStorage**，不经 HTTP 下发。
///
/// 为什么不走 HTTP：随包运行时现在要求写入必须带 `x-histora-owner`
/// （`desktop/hcis_desktop.py::install_local_access_guard`），而任何能从回环端口
/// 读到这个凭据的接口，等于把凭据公开给同机所有进程 —— 那这条写入校验就成了摆设。
/// 写进本 webview 的 sessionStorage 则只有这个页面读得到，且同源刷新后仍在。
///
/// eval 可能早于页面加载完成而丢掉，所以沿用 `report()` 的做法重复投（幂等）。
/// 投不进去的后果是界面把写入报成"缺归属凭据"并说明原因，不是静默失败。
fn inject_owner_credential(app: &AppHandle, nonce: &str) {
    if nonce.is_empty() {
        return;
    }
    let script = format!("try {{ sessionStorage.setItem('histora.ownerNonce', {}); }} catch (e) {{}}",
                         js_quote(nonce));
    let handle = app.clone();
    thread::spawn(move || {
        for _ in 0..20 {
            if let Some(window) = handle.get_webview_window(WINDOW_LABEL) {
                let _ = window.eval(script.clone());
            }
            thread::sleep(Duration::from_millis(500));
        }
    });
}

/// 错误同时进**窗口标题**（Win32 可测）与启动页（中文说明 + 技术详情）。
///
/// eval 可能早于页面加载完成而丢掉，所以标题立刻设、页面重复投（幂等）。
/// 绝不为了显示错误去开浏览器或控制台。
fn report(app: &AppHandle, code: &str, message: &str, detail: &str) {
    eprintln!("[Histora] {code}: {detail}");
    let title = format!("Histora — 启动失败 [{code}]");
    let script = format!("renderBootFailure({}, {});", js_quote(message),
                         js_quote(&format!("{}｜{}｜提示：{}", code, compact(detail, 700),
                                            describe(code).1)));
    for _ in 0..12 {
        if let Some(window) = app.get_webview_window(WINDOW_LABEL) {
            let _ = window.set_title(&title);
            let _ = window.eval(script.clone());
        }
        thread::sleep(Duration::from_millis(500));
    }
}

fn stop_owned_backend(app: &AppHandle) {
    let endpoint = app.try_state::<Endpoint>()
        .and_then(|state| state.0.lock().ok().and_then(|guard| guard.clone()));
    let requested = endpoint
        .as_ref()
        .map(|(port, nonce)| request_shutdown(*port, nonce, Duration::from_secs(5)));
    match &requested {
        None => eprintln!("[Histora] 正常关闭请求 = 这一轮没有起来过后端，没发过"),
        Some(Ok(())) => eprintln!("[Histora] 正常关闭请求 = 已被后端接受，等它自己收尾"),
        // 请不动的时候必须说得出为什么：这一支退回硬终止，WAL 会留给下一次启动的恢复屏。
        Some(Err(reason)) => eprintln!("[Histora] 正常关闭请求 = 失败：{reason}；退回终止自己拉起的进程树"),
    }
    let state = match app.try_state::<Shell>() {
        Some(state) => state,
        None => return,
    };
    let mut guard = match state.0.lock() {
        Ok(guard) => guard,
        Err(_) => return,
    };
    let Some(mut child) = guard.take() else { return };
    if requested.is_some() {
        let budget = graceful_stop_wait();
        let deadline = Instant::now() + budget;
        while Instant::now() < deadline {
            match wait_step(&mut child) {
                WaitStep::Exited { code, .. } => {
                    eprintln!("[Histora] 后端已自行退出（码 {code}）；关闭收尾由它自己报告");
                    return;
                }
                WaitStep::WaitError { pid, error } => {
                    eprintln!("[Histora] 等待后端自行退出失败（pid {pid}：{error}），退回终止");
                    break;
                }
                _ => thread::sleep(Duration::from_millis(250)),
            }
        }
        eprintln!("[Histora] 后端在 {} 秒内没有自行退出，外壳终止自己拉起的进程树",
                  budget.as_secs());
    }
    kill_tree(child.id());
    let _ = child.wait();
}

/// 请后端自己退出（`POST /api/desktop/shutdown`，带本轮归属凭据）。
/// 凭据只有外壳持有，因此这条通道对外等于"只有本外壳能安排这一次退出"；
/// 2xx 之外的任何形状（含 409 SHUTDOWN_NOT_ARMED）都算没请动，调用方据此披露并退回终止。
fn request_shutdown(port: u16, nonce: &str, timeout: Duration) -> Result<(), String> {
    let (status, body) = http_post(port, "/api/desktop/shutdown", timeout, nonce)
        .ok_or_else(|| "连接或读写失败（无应答）".to_string())?;
    if (200..300).contains(&status) {
        return Ok(());
    }
    Err(format!("HTTP {status}：{}", compact(&body, 200)))
}

/// PyInstaller onedir 是 bootloader + python 子进程两层；只杀直接子进程会留下真服务。
/// 这里杀的 PID 只可能来自 `Child::id()`（本外壳自己 spawn 的那个），不会是别人的进程。
#[cfg(windows)]
fn kill_tree(pid: u32) {
    let _ = Command::new("taskkill")
        .args(["/PID", &pid.to_string(), "/T", "/F"])
        .stdin(Stdio::null())
        .stdout(Stdio::null())
        .stderr(Stdio::null())
        .creation_flags(CREATE_NO_WINDOW)
        .spawn();
}

#[cfg(windows)]
fn process_alive(pid: u32) -> bool {
    use std::ffi::c_void;
    extern "system" {
        fn OpenProcess(access: u32, inherit: i32, pid: u32) -> *mut c_void;
        fn GetExitCodeProcess(handle: *mut c_void, code: *mut u32) -> i32;
        fn CloseHandle(handle: *mut c_void) -> i32;
    }
    const PROCESS_QUERY_LIMITED_INFORMATION: u32 = 0x1000;
    const STILL_ACTIVE: u32 = 259;
    unsafe {
        let handle = OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, 0, pid);
        if handle.is_null() {
            return false;
        }
        let mut code = 0u32;
        let ok = GetExitCodeProcess(handle, &mut code);
        CloseHandle(handle);
        ok != 0 && code == STILL_ACTIVE
    }
}

#[cfg(not(windows))]
fn kill_tree(pid: u32) {
    let _ = Command::new("kill").args(["-TERM", &pid.to_string()]).status();
}

#[cfg(not(windows))]
fn process_alive(_pid: u32) -> bool {
    true
}

fn tail(path: &std::path::Path) -> String {
    match fs::read(path) {
        Ok(bytes) => {
            let slice = &bytes[bytes.len().saturating_sub(600)..];
            compact(&String::from_utf8_lossy(slice), 600)
        }
        Err(_) => "(无日志)".to_string(),
    }
}

fn compact(text: &str, limit: usize) -> String {
    text.chars().map(|c| if c == '\n' || c == '\r' { ' ' } else { c })
        .take(limit).collect::<String>().trim().to_string()
}

fn js_quote(text: &str) -> String {
    let mut out = String::from("\"");
    for c in text.chars() {
        match c {
            '\\' => out.push_str("\\\\"),
            '"' => out.push_str("\\\""),
            '\n' => out.push_str("\\n"),
            '\r' => {}
            '\t' => out.push_str("\\t"),
            c if (c as u32) < 0x20 => {}
            c => out.push(c),
        }
    }
    out.push('"');
    out
}

// ---------------------------------------------------------------- 单元：可注入的生命周期
#[cfg(test)]
mod shell_tests {
    use super::*;
    use std::io::{Error, ErrorKind};

    /// 假 Child：按脚本吐 Running / Exited / Failed，让"OS 报错"这条分支能被直接注入。
    struct Fake {
        id: u32,
        script: Vec<TryOutcome>,
    }

    impl TryWait for Fake {
        fn pid(&self) -> u32 {
            self.id
        }
        fn probe(&mut self) -> TryOutcome {
            if self.script.len() > 1 {
                self.script.remove(0)
            } else {
                self.script[0].clone()
            }
        }
    }

    fn failing(id: u32) -> Fake {
        Fake { id, script: vec![TryOutcome::Failed(
            Error::from(ErrorKind::Other).to_string())] }
    }

    #[test]
    fn p0_2_wait_error_is_not_reported_as_exit() {
        // 注入的就是 Owner 点名的那条：try_wait 报错必须被读成"报错"，不是"退了"。
        let mut child = failing(4242);
        match wait_step(&mut child) {
            WaitStep::WaitError { pid, .. } => assert_eq!(pid, 4242),
            other => panic!("把 OS 错误读成了 {other:?}"),
        }
    }

    #[test]
    fn p0_2_wait_error_terminates_and_never_relaunches() {
        // 无论重启预算还剩几个、无论是否在关窗口，OS 错误的动作都必须是"终止"，
        // 而且要带具名码 RUNTIME_WAIT_FAILED —— 这是"不得起第二个后端"的可执行形式。
        for budget in 0..(MAX_RELAUNCH + 2) {
            for shutting in [false, true] {
                let step = WaitStep::WaitError { pid: 9, error: "injected".into() };
                let decision = decide(step, shutting, budget);
                assert!(matches!(decision, WaitDecision::Terminate { code, .. }
                    if code == "RUNTIME_WAIT_FAILED"), "budget={budget} shutting={shutting} => {decision:?}");
                assert!(!matches!(decision, WaitDecision::Relaunch { .. }),
                        "OS 报错却决定重启：{decision:?}");
            }
        }
    }

    #[test]
    fn p0_2_running_keeps_watching_and_exit_uses_budget() {
        let mut child = Fake { id: 7, script: vec![TryOutcome::Running] };
        assert_eq!(wait_step(&mut child), WaitStep::Alive);
        assert_eq!(decide(WaitStep::Alive, false, 0), WaitDecision::KeepWatching);
        assert_eq!(decide(WaitStep::NoChild, false, 0), WaitDecision::KeepWatching);
        let exited = WaitStep::Exited { pid: 7, code: 3 };
        assert_eq!(decide(exited.clone(), false, 0), WaitDecision::Relaunch { pid: 7, code: 3 });
        assert_eq!(decide(exited.clone(), true, 0), WaitDecision::Finish);
        assert!(matches!(decide(exited, false, MAX_RELAUNCH),
                        WaitDecision::Terminate { code: "BACKEND_UNEXPECTED_EXIT", .. }));
    }

    #[test]
    fn p0_2_error_then_exit_probe_sequence() {
        // 报错之后进程真退了：第一拍仍按"报错"处理（终止、不重启），不因为后面会退出就
        // 把前一拍改判。这条防止有人用"重试几次看最后结果"糊掉分支。
        let mut child = Fake { id: 11,
            script: vec![TryOutcome::Failed("injected".into()), TryOutcome::Exited(0)] };
        assert_eq!(wait_step(&mut child), WaitStep::WaitError { pid: 11, error: "injected".into() });
        assert_eq!(wait_step(&mut child), WaitStep::Exited { pid: 11, code: 0 });
    }

    #[test]
    fn p0_1_500_and_503_are_not_ready() {
        for status in [500u16, 503, 504] {
            let verdict = judge_workspace(status, Some("n"), "n",
                "{\"status\":\"ok\",\"state\":\"READY\"}");
            match verdict {
                StatusVerdict::Unavailable(detail) => assert!(detail.contains(&status.to_string()),
                    "{status} 的拒因没带上状态码：{detail}"),
                other => panic!("HTTP {status} 被判成 {other:?}"),
            }
        }
    }

    #[test]
    fn p0_1_missing_or_invalid_status_is_not_ready() {
        let cases = [
            "{\"status\":\"ok\"}",                       // 合法 JSON，但没有 state
            "{ this is not json }",                      // 不是 JSON 对象
            "",                                          // 空 body
            "{\"state\":null}",                          // null 不是就绪
        ];
        for body in cases {
            let verdict = judge_workspace(200, Some("n"), "n", body);
            assert!(matches!(verdict, StatusVerdict::Unavailable(_)),
                    "body={body:?} 被判成 {verdict:?}");
        }
    }

    #[test]
    fn p0_1_spaced_ready_is_accepted_because_the_product_writes_it_that_way() {
        // 正对照：Starlette 的 JSONResponse 写成 "state": "READY"（冒号后带空格）。
        // 读取器若只认连写，就会把一个**健康的工作区**误报成不可用。
        let spaced = "{\"status\": \"ok\", \"state\": \"READY\", \"allowed_actions\": [\"locate\"]}";
        assert_eq!(judge_workspace(200, Some("n"), "n", spaced), StatusVerdict::Ready);
        assert_eq!(judge_workspace(200, Some("n"), "n",
                     "{\"status\":\"ok\",\"state\":\"READY_FOR_INITIALIZATION\"}"),
                   StatusVerdict::Ready);
        assert!(matches!(judge_workspace(200, Some("n"), "n",
                        "{\"status\":\"ok\",\"state\":\"LOCKED_BY_ANOTHER_PROCESS\"}"),
            StatusVerdict::Unavailable(_)));
        assert!(matches!(judge_workspace(200, Some("n"), "n",
                        "{\"state\":\"PERMISSION_DENIED\"}"),
            StatusVerdict::PermissionDenied(_)));
        // 归属凭据对不上时，连 READY 也不算数。
        assert_eq!(judge_workspace(200, Some("other"), "n", spaced),
                   StatusVerdict::OwnershipMismatch);
        assert_eq!(judge_workspace(200, None, "n", spaced), StatusVerdict::OwnershipMismatch);
    }

    #[test]
    fn p0_5_port_file_reader_accepts_the_producers_own_shape() {
        // 同一个读取器也负责端口文件：真生产者写的是带空格的那一派。
        let producer = "{\n  \"schema\": \"histora-port-file/v1\",\n  \"port\": 54321,\n  \
                        \"python_pid\": 4242,\n  \"owner_nonce\": \"abc\"\n}\n";
        let parsed = serde_like::new(producer.trim_end().to_string()).expect("必须是 JSON 对象");
        assert_eq!(parsed.text("schema").as_deref(), Some("histora-port-file/v1"));
        assert_eq!(parsed.number("port"), Some(54321));
        assert_eq!(parsed.text("owner_nonce").as_deref(), Some("abc"));
        // 投毒方向：schema 不是对象就不该解析出来（不给默认值继续）。
        assert!(serde_like::new("not json".to_string()).is_none());
    }

    #[test]
    fn d13_2_absent_lock_never_refuses() {
        // 没有锁文件时，无论另外两个读数怎么组合，都不许判成拒绝：
        // 否则第一实例自己就起不来。
        for holder_alive in [false, true] {
            for stale in [false, true] {
                assert_eq!(decide_lock(None, holder_alive, stale, 4242), LockDecision::Create,
                           "holder_alive={holder_alive} stale={stale}");
            }
        }
    }

    #[test]
    fn d13_2_live_holder_is_refused_and_carries_its_pid() {
        assert_eq!(decide_lock(Some("777"), true, false, 4242), LockDecision::RefuseLive { pid: 777 });
        // 同一个读数翻向另一边：holder_alive=false 就必须是回收，不是拒绝。
        // 这一对断言是"这个标志真被读了"的证据 —— 只测一边等于没测。
        assert_eq!(decide_lock(Some("777"), false, false, 4242), LockDecision::ReclaimDead { pid: 777 });
    }

    #[test]
    fn d13_2_own_pid_is_never_read_as_another_instance() {
        // 自己的 PID 写在锁里（崩溃后重启、或回收路径重入）不算"已有实例"。
        // OwnPid 的分支必须排在 holder_alive 之前，否则 process_alive(self) 恒真会把自己拒掉。
        assert_eq!(decide_lock(Some("4242"), true, false, 4242), LockDecision::OwnPid);
        assert_eq!(decide_lock(Some(" 4242 "), true, true, 4242), LockDecision::OwnPid);
    }

    #[test]
    fn d13_2_unreadable_lock_splits_on_staleness() {
        // 内容不可读：陈旧才回收，新鲜就拒绝（可能正有人写在一半）。
        assert_eq!(decide_lock(Some(""), false, true, 4242), LockDecision::ReclaimUnreadableStale);
        assert_eq!(decide_lock(Some("not-a-pid"), false, true, 4242),
                   LockDecision::ReclaimUnreadableStale);
        assert_eq!(decide_lock(Some(""), false, false, 4242), LockDecision::RefuseUnreadableFresh);
        assert_eq!(decide_lock(Some("not-a-pid"), false, false, 4242),
                   LockDecision::RefuseUnreadableFresh);
    }

    #[test]
    fn d13_2_every_refusal_variant_is_reachable_and_only_from_a_lock() {
        // 穷举四种输入形状，确认"拒绝"只有两个来源（活着的持有者 / 不可读且新鲜），
        // 而这两个来源都以"锁文件在场"为前提 —— 没有锁就绝不可能被拒。
        let mut refusals = 0;
        for contents in [None, Some("777"), Some("4242"), Some("garbage")] {
            for holder_alive in [false, true] {
                for stale in [false, true] {
                    let decision = decide_lock(contents, holder_alive, stale, 4242);
                    let refused = matches!(decision, LockDecision::RefuseLive { .. }
                                           | LockDecision::RefuseUnreadableFresh);
                    if refused {
                        refusals += 1;
                        assert!(contents.is_some(), "没有锁文件却被拒：{decision:?}");
                    }
                }
            }
        }
        // 16 种组合里只有 4 种该被拒：Some("777")+holder_alive=true 的 2 种（stale 不参与），
        // 以及 Some("garbage")+stale=false 的 2 种（holder_alive 不参与）。
        // 数字写死在这里是为了让"判定被改宽/改窄"当场变红，而不是悄悄少测几种。
        assert_eq!(refusals, 4, "拒绝分支的可达组合数变了，判定被改动过");
    }

    /// 启动器（`desktop/hcis_desktop.py` 的 `recovery_flat_fields`）真写出来的那份形状：
    /// `json.dumps(ensure_ascii=False)` —— 冒号后带空格、中文原样、UTF-8。
    /// 这里手写这一份是有讲究的：读取器认不出这一派写法的话，恢复屏就是"读不出文案"，
    /// 而那正好是 D1-2 第一轮把好的端口文件判成 schema="" 的同一个机理。
    const LAUNCHER_ERROR_FILE: &str = concat!(
        "{\n",
        "  \"schema\": \"histora-startup-error/v1\",\n",
        "  \"code\": \"WORKSPACE_WAL_RECOVERY_REQUIRED\",\n",
        "  \"detail\": \"检测到上次未完成的数据库会话｜需要安全恢复\",\n",
        "  \"python_pid\": 4242,\n",
        "  \"bootloader_pid\": 4200,\n",
        "  \"recovery_title\": \"检测到上次未完成的数据库会话\",\n",
        "  \"recovery_explanation\": \"尚未合并的日志需要先安全恢复\",\n",
        "  \"recovery_action_1\": \"恢复数据库并继续\",\n",
        "  \"recovery_action_2\": \"查看详情\",\n",
        "  \"recovery_action_3\": \"取消\",\n",
        "  \"recovery_flag\": \"--authorize-wal-recovery\",\n",
        "  \"wal_state\": \"DATABASE_WAL_RECOVERY_REQUIRED\",\n",
        "  \"wal_reason\": \"WAL 里有 3 个完整帧\"\n",
        "}\n");

    fn offer_fixture() -> WalOffer {
        parse_recovery_offer(LAUNCHER_ERROR_FILE).expect("启动器那份必须读得出恢复屏")
    }

    #[test]
    fn d13_29_offer_parses_from_the_producers_own_shape() {
        let offer = offer_fixture();
        assert_eq!(offer.title, "检测到上次未完成的数据库会话");
        assert_eq!(offer.explanation, "尚未合并的日志需要先安全恢复");
        assert_eq!(offer.actions,
                   vec!["恢复数据库并继续".to_string(), "查看详情".to_string(),
                        "取消".to_string()]);
        // 开关的字面值只能从这里来；外壳自己再拼一份就等于有两套拼写。
        assert_eq!(offer.flag, "--authorize-wal-recovery");
        // 负方向：回到"嵌套对象"那种形状，扁平读取器读不出任何文案 —— 必须整份拒掉，
        // 而不是拿一半文案拼一屏，更不会凭空造出一个「恢复」按钮。
        let nested = "{\"schema\": \"histora-startup-error/v1\", \
                      \"code\": \"WORKSPACE_WAL_RECOVERY_REQUIRED\", \
                      \"recovery\": {\"title\": \"x\", \"actions\": [\"a\"]}}";
        assert_eq!(parse_recovery_offer(nested), None, "嵌套恢复屏被当成读得出了");
    }

    #[test]
    fn d13_29_incomplete_offer_is_refused_not_repaired() {
        // 每个必需字段各来一次"缺席"与"空值"，两个方向都要红：
        // 只测缺席的话，读出来一个空标题也照样摆一屏，而那正是"代码里有、人看不见"。
        let base = offer_fixture();
        assert_eq!(base.actions.len(), 3);
        let mut refused = 0;
        for key in ["recovery_title", "recovery_explanation", "recovery_flag",
                    "recovery_action_1", "recovery_action_3"] {
            let absent = LAUNCHER_ERROR_FILE
                .lines()
                .filter(|line| !line.contains(&format!("\"{key}\"")))
                .collect::<Vec<_>>()
                .join("\n");
            assert!(!absent.contains(&format!("\"{key}\"")), "{key} 没被摘掉，注入是空转");
            assert_eq!(parse_recovery_offer(&absent), None, "{key} 缺席却还给出恢复屏");
            refused += 1;
            // 空值版：把该键的值换成空串，其他不动。
            let empty = LAUNCHER_ERROR_FILE.lines().map(|line| {
                if line.contains(&format!("\"{key}\"")) {
                    format!("  \"{key}\": \"\",")
                } else {
                    line.to_string()
                }
            }).collect::<Vec<_>>().join("\n");
            assert!(empty.contains(&format!("\"{key}\": \"\",")), "{key} 的空值注入没落上");
            assert_eq!(parse_recovery_offer(&empty), None, "{key} 空值却还给出恢复屏");
            refused += 1;
        }
        // schema 不对的那一份，字段再全也不认（它不是本轮启动错误文件）。
        let wrong_schema = LAUNCHER_ERROR_FILE.replace(ERROR_FILE_SCHEMA, "other/v1");
        assert_eq!(parse_recovery_offer(&wrong_schema), None);
        assert_eq!(refused, 10, "注入的字段数变了，这条负例覆盖被改动过");
    }

    #[test]
    fn d13_29_action_labels_are_pinned_because_buttons_bind_by_position() {
        // 页面上的按钮是**按位置**决定它发哪个决定的（第一个=授权、第三个=取消），
        // 所以文案错位就等于语义错位：「取消」发出授权。三种坏法都要整屏拒掉。
        let swapped = LAUNCHER_ERROR_FILE
            .replace("\"恢复数据库并继续\"", "@@A@@")
            .replace("\"查看详情\"", "\"恢复数据库并继续\"")
            .replace("@@A@@", "\"查看详情\"");
        assert_ne!(swapped, LAUNCHER_ERROR_FILE, "注入没落上：这条测试是空转");
        assert_eq!(parse_recovery_offer(&swapped), None, "动作顺序错了却还给恢复屏");
        let synonym = LAUNCHER_ERROR_FILE.replace("取消\",", "稍后再说\",");
        assert_ne!(synonym, LAUNCHER_ERROR_FILE, "同义词注入没落上");
        assert_eq!(parse_recovery_offer(&synonym), None, "出现没钉过的动作文案却渲染了这一屏");
        // 正对照：原样那一份必须过，而且顺序就是钉住的三条。
        let ok = parse_recovery_offer(LAUNCHER_ERROR_FILE).expect("生产者形状必须被接受");
        assert!(ok
            .actions
            .iter()
            .enumerate()
            .all(|(index, value)| *value == RECOVERY_ACTION_LABELS[index]), "{:?}", ok.actions);
    }

    #[test]
    fn d13_29_argv_carries_the_flag_only_when_the_user_chose_it() {
        let dir = std::path::Path::new("C:\\tmp");
        let plain = backend_argv(1234, "nonce", dir, dir, dir, &[]);
        let offered = backend_argv(1234, "nonce", dir, dir, dir,
                                   &[offer_fixture().flag]);
        assert!(!plain.iter().any(|a| a.starts_with("--authorize")),
                 "没授权的那一轮也带了恢复开关");
        assert_eq!(offered.len(), plain.len() + 1, "恢复那一轮动的不止那一个参数");
        assert_eq!(offered.iter().filter(|a| *a == "--authorize-wal-recovery").count(), 1);
        assert_eq!(&offered[..plain.len()], &plain[..], "恢复那一轮把别的参数也换了");
        // 空开关不当成授权（启动器给的字段被写成空串时，宁可不起恢复那一轮）。
        assert_eq!(backend_argv(1234, "nonce", dir, dir, dir, &["  ".to_string()]), plain);
    }

    #[test]
    fn d13_29_recovery_step_gives_three_endings_and_lets_the_click_win() {
        assert_eq!(recovery_step(WAL_DECISION_AUTHORIZE, false), Some(RecoveryChoice::Authorize));
        assert_eq!(recovery_step(WAL_DECISION_CANCEL, false), Some(RecoveryChoice::Cancel));
        assert_eq!(recovery_step(WAL_DECISION_WAITING, true), Some(RecoveryChoice::NoDecision));
        assert_eq!(recovery_step(WAL_DECISION_WAITING, false), None, "还没到点就该继续等");
        // 到点的同一拍上，用户刚点的那一下优先：否则"点了取消"会被报成"没选择"。
        assert_eq!(recovery_step(WAL_DECISION_CANCEL, true), Some(RecoveryChoice::Cancel));
        assert_eq!(recovery_step(WAL_DECISION_AUTHORIZE, true), Some(RecoveryChoice::Authorize));
    }

    #[test]
    fn d13_29_command_records_the_click_and_ignores_unknown_actions() {
        // 这一条是全进程共享状态，所以只在一个测试里走完整序列；
        // 别的测试不许碰 WAL_DECISION（这里最后也归零，不留残值）。
        reset_recovery_decision();
        assert_eq!(read_recovery_decision(), WAL_DECISION_WAITING);
        assert_eq!(wal_recovery_decision("cancel".to_string()), "cancel");
        assert_eq!(wal_recovery_decision("别的页面脚本".to_string()), "cancel",
                   "未知动作把已记录的选择改写了");
        assert_eq!(wal_recovery_decision("authorize".to_string()), "authorize");
        assert_eq!(recovery_step(read_recovery_decision(), false),
                   Some(RecoveryChoice::Authorize));
        reset_recovery_decision();
    }

    #[test]
    fn d13_29_new_codes_stay_named_instead_of_folding_into_generic_failure() {
        for code in [RECOVERY_REQUIRED, RECOVERY_UNSAFE, RECOVERY_FAILED, DATABASE_IN_USE] {
            assert_eq!(mapped_startup_error(code), code, "{code} 被折成了 RUNTIME_START_FAILED");
            // 与"没登记的那个码"差分：文案必须真来自这些码各自的分支，不是兜底句。
            assert_ne!(describe(code).0, format!("启动失败（{code}）"), "{code} 没有中文说明");
            assert!(!describe(code).1.is_empty(), "{code} 没有提示文案");
        }
        // 正对照的另一半：没登记的码确实还是兜底形状，上面那条 != 才是有意义的。
        assert_eq!(describe("SOMETHING_NEW").0, "启动失败（SOMETHING_NEW）");
        assert_eq!(mapped_startup_error("SOMETHING_NEW"), "RUNTIME_START_FAILED");
    }

    #[test]
    fn d13_29_recovery_page_gets_the_words_but_never_the_switch() {
        let offer = offer_fixture();
        let script = recovery_script(&offer, "本轮详情｜wal_state=DATABASE_WAL_RECOVERY_REQUIRED");
        assert!(script.starts_with("renderWalRecovery("), "投的不是恢复屏那个函数");
        for wanted in [offer.title.as_str(), offer.explanation.as_str(),
                       "恢复数据库并继续", "查看详情", "取消", RECOVERY_REQUIRED] {
            assert!(script.contains(wanted), "恢复屏漏了：{wanted}");
        }
        // 命令行开关不许经页面：能读到它的那个脚本，等于把"要不要恢复"交给了 DOM。
        assert!(!script.contains("--authorize-wal-recovery"), "恢复开关漏进了页面脚本");
    }

    // -------------------------------------------------- D1-3 P3：首配屏（Owner 2026-10-24）
    // 夹具不抄在这里，读磁盘上由 `desktop/d1/d13p3_offer_fixture.py --write` 从启动器生产者
    // 生成的那两份字节。理由：手抄一次就有两种错法（漏一条键、错一个转义），而这两种错都会
    // 让"读取器认不出真形状"这一类真毛病在单元里显示成通过（D1-2 的 schema="" 就是这一类）。
    fn first_run_fixture_text(name: &str) -> String {
        let path = std::path::Path::new(env!("CARGO_MANIFEST_DIR"))
            .join("../../../desktop/d1/evidence").join(name);
        fs::read_to_string(&path).unwrap_or_else(|err| panic!(
            "{} 读不出来：先跑 desktop/d1/d13p3_offer_fixture.py --write（{err}）", path.display()))
    }

    /// 一键一行那份：注入测试按行摘键/清空，才能做到"这一条负例只动那一个字段"。
    fn first_run_pretty() -> String {
        first_run_fixture_text("D1_3P3_first_run_offer_pretty.json")
    }

    fn first_run_fixture() -> FirstRunOffer {
        parse_first_run_offer(&first_run_pretty())
            .unwrap_or_else(|why| panic!("启动器那份必须读得出首配屏：{why}"))
    }

    /// 屏面契约里"必须在场且非空"的那一批（逻辑 + 显示 + 动作）。清单由被检的那几张表派生，
    /// 表本身又被夹具与门禁双向核对 —— 删条目就等于删要求，所以条目数在两条测试里各钉一次。
    fn first_run_contract_keys() -> Vec<&'static str> {
        FIRST_RUN_LOGIC_KEYS.iter()
            .chain(FIRST_RUN_TEXT_KEYS.iter())
            .chain(FIRST_RUN_ACTION_KEYS.iter())
            .copied()
            .collect()
    }

    fn first_run_without_key(key: &str) -> String {
        let marker = format!("\"{key}\"");
        let text = first_run_pretty();
        let kept: Vec<&str> = text.lines()
            .filter(|line| !line.contains(&marker)).collect();
        assert!(kept.len() < text.lines().count(), "{key} 那行没被摘掉，注入是空转");
        kept.join("\n")
    }

    fn first_run_with_empty_key(key: &str) -> String {
        let marker = format!("\"{key}\": ");
        first_run_pretty().lines().map(|line| {
            if line.trim_start().starts_with(&marker) { format!("  \"{key}\": \"\",") }
            else { line.to_string() }
        }).collect::<Vec<_>>().join("\n")
    }

    /// 只改那一行的值，别的字节不动。命中次数必须是 1，否则这条注入指不到那一个字段。
    fn first_run_with_value(key: &str, value: &str) -> String {
        let marker = format!("\"{key}\": ");
        let mut hits = 0usize;
        let text = first_run_pretty().lines().map(|line| {
            if line.trim_start().starts_with(&marker) {
                hits += 1;
                format!("  \"{key}\": {}", first_run_json_string(value))
            } else { line.to_string() }
        }).collect::<Vec<_>>().join("\n");
        assert_eq!(hits, 1, "{key} 在夹具里出现 {hits} 次，注入无法指名那一行");
        text
    }

    /// 与生产者同一套转义（夹具里的值都只含反斜杠与中文，不需要更多）。
    fn first_run_json_string(value: &str) -> String {
        let mut out = String::from("\"");
        for c in value.chars() {
            match c {
                '\\' => out.push_str("\\\\"),
                '"' => out.push_str("\\\""),
                _ => out.push(c),
            }
        }
        out.push('"');
        out
    }

    #[test]
    fn d13p3_offer_parses_from_both_shapes_the_producer_can_emit() {
        let offer = first_run_fixture();
        assert_eq!(first_run_get(&offer.values, "firstrun_title"), "第一次运行：先确认研究数据放在哪里");
        assert_eq!(offer.actions, vec!["创建工作空间".to_string(), "查看详情".to_string(),
                                      "取消".to_string()]);
        // 四条开关的字面值只能从这里来；外壳自己再拼一份就等于有两套拼写。
        assert_eq!(offer.consent_flag, "--authorize-first-run-create");
        assert_eq!(offer.root_flag, "--first-run-workspace-root");
        assert_eq!(offer.library_flag, "--first-run-library-root");
        assert_eq!(offer.report_flag, "--first-run-report-file");
        // 正对照：生产者真正落盘的那一行（不是摊开的）必须读出**同一个**屏。
        let produced = parse_first_run_offer(
            &first_run_fixture_text("D1_3P3_first_run_offer_produced.json"))
            .unwrap_or_else(|why| panic!("单行的生产者字节读不出来：{why}"));
        assert_eq!(produced, offer, "同一份内容两种写法，读出来不一样");
        // 负方向：换成嵌套对象，扁平读取器一条文案都读不出 —— 整份必须拒掉，
        // 而不是拿一半文案拼一屏，更不会凭空造出一个「创建工作空间」按钮。
        let nested = "{\"schema\": \"histora-startup-error/v1\", \
                      \"code\": \"WORKSPACE_FIRST_RUN_SELECTION_REQUIRED\", \
                      \"firstrun\": {\"title\": \"x\", \"actions\": [\"a\"]}}";
        let why = parse_first_run_offer(nested).err().expect("嵌套首配屏被当成读得出了");
        assert!(why.contains("firstrun_title"), "拒绝的理由没点名缺的那一条：{why}");
    }

    #[test]
    fn d13p3_contract_sizes_match_the_producers_fixture() {
        // 两侧清单各读一次：夹具里 firstrun_ 开头的键数 == 外壳要求的全部键数。
        // 启动器加一条而外壳没跟上 ⇒ 这条红（而不是多出来的中文没人显示、也没人发现）。
        let required = first_run_contract_keys().len() + FIRST_RUN_FACT_KEYS.len();
        let keys = first_run_pretty().lines()
            .filter(|line| line.trim_start().starts_with("\"firstrun_"))
            .count();
        assert_eq!(keys, required,
                   "外壳要求的键数与夹具交出的键数不一致：外壳 {required} 条，夹具 {keys} 条");
        // 两张表不许重叠：同一键既被要求非空又被允许空，等于没要求。
        let overlap = FIRST_RUN_FACT_KEYS.iter()
            .filter(|key| first_run_contract_keys().contains(key))
            .count();
        assert_eq!(overlap, 0, "磁盘事实与屏面契约有重叠条目，空值判据会被冲掉");
    }

    #[test]
    fn d13p3_every_contract_field_is_demanded_absent_and_empty() {
        // 屏面契约：缺席与空值两个方向都要红。只测缺席的话，读出来一个空标题也照样摆一屏，
        // 而那正是"代码里有、人看不见"。
        let mut refused = 0usize;
        for key in first_run_contract_keys() {
            let absent = first_run_without_key(key);
            let why = parse_first_run_offer(&absent).err()
                .unwrap_or_else(|| panic!("{key} 缺席却还给出首配屏"));
            assert!(why.contains(&format!("MISSING:{key}")),
                    "{key} 缺席的拒绝理由没点名这一条：{why}");
            refused += 1;
            let empty = first_run_with_empty_key(key);
            assert!(empty.contains(&format!("\"{key}\": \"\",")), "{key} 的空值注入没落上");
            let why = parse_first_run_offer(&empty).err()
                .unwrap_or_else(|| panic!("{key} 空值却还给出首配屏"));
            assert!(why.contains(&format!("EMPTY:{key}")),
                    "{key} 空值被拒的理由没点名这一条：{why}");
            refused += 1;
        }
        // 十条磁盘事实分两半：被外壳**据以行动**的三条（缺席与空值都要红）与只给人看的七条
        // （缺席要红，空值放行 —— "没有读数"是合法读数）。这条分界不是文字游戏：
        // 空状态既不在七态里，空位置也没法与启动器那句库路径对账，放行就等于让这一屏
        // 拿着没判定的前提去问人"要不要创建工作区"。
        for key in FIRST_RUN_FACT_KEYS.iter() {
            let why = parse_first_run_offer(&first_run_without_key(key)).err()
                .unwrap_or_else(|| panic!("{key} 缺席却还给出首配屏"));
            assert!(why.contains(&format!("MISSING:{key}")), "{key} 缺席的理由没点名：{why}");
            refused += 1;
            if FIRST_RUN_JUDGED_FACT_KEYS.contains(key) {
                let why = parse_first_run_offer(&first_run_with_empty_key(key)).err()
                    .unwrap_or_else(|| panic!("{key} 空值却被当成了合法读数"));
                assert!(why.contains(&format!("EMPTY:{key}")), "{key} 空值的理由没点名：{why}");
                refused += 1;
            } else {
                assert!(parse_first_run_offer(&first_run_with_empty_key(key)).is_ok(),
                        "{key} 空值（没有读数）被错拒了");
            }
        }
        assert_eq!(FIRST_RUN_JUDGED_FACT_KEYS.len(), 3, "被行动的磁盘事实变了，两半的分界要重定");
        assert_eq!(FIRST_RUN_FACT_KEYS.len(), 10, "磁盘事实的总条数变了");
        let outside = FIRST_RUN_JUDGED_FACT_KEYS.iter()
            .filter(|key| !FIRST_RUN_FACT_KEYS.contains(key)).count();
        assert_eq!(outside, 0, "据以行动的那三条不再是磁盘事实的子集（清单分叉了）");
        let expected = 2 * first_run_contract_keys().len()
            + FIRST_RUN_FACT_KEYS.len() + FIRST_RUN_JUDGED_FACT_KEYS.len();
        assert_eq!(refused, expected, "注入的字段数变了，这条负例的覆盖被改动过");
        // schema 不是本轮启动错误文件的那一份：字段再全也不认。
        let wrong_schema = first_run_pretty().replace(ERROR_FILE_SCHEMA, "other/v1");
        assert_eq!(parse_first_run_offer(&wrong_schema).err().unwrap(), "FIRST_RUN_OFFER_SCHEMA");
    }

    #[test]
    fn d13p3_action_labels_are_pinned_because_buttons_bind_by_position() {
        // 「创建工作空间」是 Owner 逐字钉住的那一条，而页面上的按钮**按位置**决定它送出什么
        // （第一个=创建、第三个=取消）。文案错位等于语义错位：「取消」会发出创建。
        let swapped = first_run_pretty()
            .replace("\"创建工作空间\"", "@@A@@")
            .replace("\"查看详情\"", "\"创建工作空间\"")
            .replace("@@A@@", "\"查看详情\"");
        assert_ne!(swapped, first_run_pretty(), "注入没落上：这条测试是空转");
        assert!(parse_first_run_offer(&swapped).is_err(), "动作顺序错了却还给首配屏");
        let synonym = first_run_pretty().replace("取消\",", "稍后再说\",");
        assert_ne!(synonym, first_run_pretty(), "同义词注入没落上");
        assert!(parse_first_run_offer(&synonym).is_err(), "出现没钉过的动作文案却渲染了这一屏");
        // 正对照：原样那份必须过，且顺序就是钉住的三条。
        let ok = first_run_fixture();
        assert!(ok.actions.iter().enumerate()
            .all(|(index, value)| *value == FIRST_RUN_ACTION_LABELS[index]), "{:?}", ok.actions);
    }

    #[test]
    fn d13p3_states_that_are_not_fresh_never_get_the_setup_screen() {
        // Owner PHASE 1 的铁律："Never treat states 3–5 as a fresh installation"。
        // 启动器那条纯函数已经把过关，这里是**渲染点**上的第二道，读同一个状态名。
        // 七态逐个注入：两种能摆创建屏，五种（含 unknown）一律拒 —— 两侧都动才说明这个
        // 字段真被读了，而不是恒放行。
        let allowed = FIRST_RUN_SETUP_STATES;
        let refused_states = ["existing_valid_workspace", "configured_but_unavailable",
                              "legacy_rc0_migration_required", "pending_wal_recovery", "unknown"];
        for state in allowed.iter() {
            assert!(parse_first_run_offer(&first_run_with_value("firstrun_state", state)).is_ok(),
                    "{state} 本该可以摆首配屏");
        }
        for state in refused_states.iter() {
            let why = parse_first_run_offer(&first_run_with_value("firstrun_state", state))
                .err()
                .unwrap_or_else(|| panic!("{state} 却被当成新装，摆出了创建屏"));
            assert!(why.contains(&format!("FIRST_RUN_STATE_NOT_SETUP:{state}")),
                    "{state} 被拒的理由没点名这个状态：{why}");
        }
        assert_eq!(allowed.len() + refused_states.len(), 7,
                   "启动器的状态词汇表是七个，两边都要有人测到");
    }

    #[test]
    fn d13p3_database_path_is_reconciled_against_the_launchers_own_words() {
        // 屏上那条库路径必须与启动器交出的那条**逐字相同**：外壳按启动器给的两段自己拼一次，
        // 不一致就说明两边对"库落在哪儿"已有两副面孔 —— 此时宁可不给这一屏，
        // 也不能在人面前显示一条与真实落点不同的路径。
        let offer = first_run_fixture();
        assert_eq!(first_run_join(&offer.default_root, &offer.values), offer.database_path);
        for key in ["firstrun_database_path", "firstrun_db_dir", "firstrun_db_file"] {
            let bad = match key {
                "firstrun_database_path" => first_run_with_value(key, "D:\\elsewhere\\db.sqlite"),
                "firstrun_db_dir" => first_run_with_value(key, "db"),
                _ => first_run_with_value(key, "data.db"),
            };
            let why = parse_first_run_offer(&bad).err()
                .unwrap_or_else(|| panic!("{key} 改了却还给首配屏（差分校验空转）"));
            assert!(why.contains("FIRST_RUN_DATABASE_PATH_DIFFERS"),
                    "{key} 的拒绝理由不是差分校验那一条：{why}");
        }
        // 拼接本身的四种形状：尾部分隔符不重复；人用正斜杠挑的路径保持正斜杠。
        let values = offer.values.clone();
        assert_eq!(first_run_join("D:\\Histora\\ws", &values),
                   "D:\\Histora\\ws\\database\\hcis.db");
        assert_eq!(first_run_join("D:\\Histora\\ws\\", &values),
                   "D:\\Histora\\ws\\database\\hcis.db");
        assert_eq!(first_run_join("D:/Histora/ws", &values), "D:/Histora/ws/database/hcis.db");
        assert_eq!(first_run_join("D:/Histora/ws/", &values), "D:/Histora/ws/database/hcis.db");
    }

    #[test]
    fn d13p3_picker_title_and_paths_come_from_the_launcher() {
        let offer = first_run_fixture();
        for (kind, expected) in [("workspace", "选择研究工作区的位置"),
                                 ("primary", "选择第一个史料库的位置"),
                                 ("additional", "选择要添加的史料库位置")] {
            assert_eq!(first_run_picker(&offer, kind).as_deref(), Some(expected),
                       "{kind} 的对话框标题不是启动器交出的那一句");
        }
        // 没钉过的 kind：外壳不猜一个标题就开对话框（那会把"选工作区"的标题挂在选别的上面）。
        assert_eq!(first_run_picker(&offer, "database"), None);
        // 两行路径一次算完；空位置与"屏面内容不在场"各自有具名失败，不返回半条路径。
        let paths = first_run_path_pair(Some(&offer), "  C:\\历史 资料\\工作区  ").unwrap();
        assert_eq!(paths, vec!["C:\\历史 资料\\工作区".to_string(),
                               "database\\hcis.db".to_string(),
                               "C:\\历史 资料\\工作区\\database\\hcis.db".to_string()]);
        assert_eq!(first_run_path_pair(Some(&offer), "   ").err().unwrap(), FIRST_RUN_INCOMPLETE);
        assert_eq!(first_run_path_pair(None, "D:\\ws").err().unwrap(), FIRST_RUN_OFFER_UNREADABLE);
        // 尾段被启动器写成空串时不得算出一条"看起来对"的路径（那会把没落点说成有落点）。
        let mut hollow = offer.clone();
        hollow.values.insert("firstrun_db_dir".to_string(), "".to_string());
        hollow.values.insert("firstrun_db_file".to_string(), "".to_string());
        assert_eq!(first_run_path_pair(Some(&hollow), "D:\\ws").err().unwrap(),
                   "FIRST_RUN_DATABASE_TAIL_UNREADABLE");
    }

    #[test]
    fn d13p3_argv_carries_the_picked_roots_only_after_the_explicit_click() {
        let dir = std::path::Path::new("C:\\tmp");
        let plain = backend_argv(1234, "nonce", dir, dir, dir, &[]);
        assert!(!plain.iter().any(|a| a.starts_with("--first-run") || a.starts_with("--authorize")),
                "没人点创建的那一轮也带了首配参数");
        let offer = first_run_fixture();
        let selection = FirstRunSelection {
            workspace_root: "D:\\历史 资料\\工作区".to_string(),
            library_roots: vec!["D:\\史料库甲".to_string(), "E:\\史料库乙".to_string()],
        };
        let created = first_run_argv(&offer, &selection, dir);
        assert_eq!(created, vec![
            "--first-run-workspace-root".to_string(), "D:\\历史 资料\\工作区".to_string(),
            "--first-run-library-root".to_string(), "D:\\史料库甲".to_string(),
            "--first-run-library-root".to_string(), "E:\\史料库乙".to_string(),
            "--first-run-report-file".to_string(),
            dir.to_string_lossy().into_owned(),
            "--authorize-first-run-create".to_string()], "创建那一轮的参数形状变了");
        let joined = backend_argv(1234, "nonce", dir, dir, dir, &created);
        assert_eq!(joined.len(), plain.len() + created.len(), "首配那一轮动的不止这几个参数");
        assert_eq!(&joined[..plain.len()], &plain[..], "首配那一轮把首轮的参数也换了");
        assert_eq!(joined.last().map(String::as_str), Some("--authorize-first-run-create"),
                   "创建许可不是最后一条 ⇒ 它可能被当成前一个开关的参数值");
        // 开关的拼写只能来自启动器：夹具里那四条换成别的写法，拼出来的就得跟着变（不是硬编码）。
        let mut renamed = offer.clone();
        renamed.root_flag = "--ws-root-renamed".to_string();
        assert!(first_run_argv(&renamed, &selection, dir).iter()
                .any(|a| a == "--ws-root-renamed"), "外壳在用自己的第二份拼写");
        // 空白参数不进命令行（argparse 会把后一个开关顶成它的值）。
        let blank = backend_argv(1234, "nonce", dir, dir, dir, &["  ".to_string()]);
        assert_eq!(blank, plain);
    }

    #[test]
    fn d13p3_first_run_step_gives_four_endings_and_lets_the_click_win() {
        let chosen = FirstRunSelection { workspace_root: "D:\\ws".to_string(),
                                         library_roots: vec!["D:\\lib".to_string()] };
        assert_eq!(first_run_step(FIRST_RUN_DECISION_CREATE, Some(chosen.clone()), false),
                   Some(FirstRunChoice::Create(chosen.clone())));
        assert_eq!(first_run_step(FIRST_RUN_DECISION_CANCEL, None, false),
                   Some(FirstRunChoice::Cancel));
        assert_eq!(first_run_step(FIRST_RUN_DECISION_WAITING, None, true),
                   Some(FirstRunChoice::NoDecision));
        assert_eq!(first_run_step(FIRST_RUN_DECISION_WAITING, None, false), None, "还没到点就该继续等");
        // 到点的同一拍上，人刚点的那一下优先（否则"点了创建"会被报成"没选择"）。
        assert_eq!(first_run_step(FIRST_RUN_DECISION_CREATE, Some(chosen.clone()), true),
                   Some(FirstRunChoice::Create(chosen)));
        assert_eq!(first_run_step(FIRST_RUN_DECISION_CANCEL, None, true),
                   Some(FirstRunChoice::Cancel));
    }

    #[test]
    fn d13p3_create_without_a_root_is_incomplete_never_the_packaged_default() {
        // 这一支是 Owner"no silent default workspace creation"的可执行形式：
        // 空位置不许被当成"那就用默认位置" —— 空串到了启动器那边会被读成"没给"，
        // `root_source` 于是落回 packaged_default，在没人选过的地方建库、建身份。
        for blank in ["", "   "] {
            let selection = FirstRunSelection { workspace_root: blank.to_string(),
                                                library_roots: vec![] };
            assert!(!selection.usable(), "空位置被当成了可用的选择");
            assert_eq!(first_run_step(FIRST_RUN_DECISION_CREATE, Some(selection), false),
                       Some(FirstRunChoice::Incomplete), "空位置却走成了创建那一轮");
        }
        // 有位置但一本史料库都没挑：也不算"选完了"。页面把创建禁着，壳这一侧同样不许过 ——
        // 建一个没有史料的工作区不是 Owner PHASE 2 要的那一步（第一个库=原有史料所在）。
        let no_library = FirstRunSelection { workspace_root: "D:\\ws".to_string(),
                                             library_roots: vec![] };
        assert!(!no_library.usable(), "没有史料库的位置被当成了可用的选择");
        assert_eq!(first_run_step(FIRST_RUN_DECISION_CREATE, Some(no_library), false),
                   Some(FirstRunChoice::Incomplete),
                   "没有史料库却走成了创建那一轮");
        // 两项齐了才走创建；库里混一条空白也不算齐（命令那侧会滤掉空白，这里是第二道）。
        let both = FirstRunSelection { workspace_root: "D:\\ws".to_string(),
                                       library_roots: vec!["D:\\lib".to_string()] };
        assert!(both.usable());
        let blank_library = FirstRunSelection { workspace_root: "D:\\ws".to_string(),
                                                library_roots: vec!["   ".to_string()] };
        assert!(!blank_library.usable(), "空白史料库被当成了已选择");
    }

    #[test]
    fn d13p3_command_records_the_click_and_ignores_unknown_actions() {
        // 这一条走的是全进程共享状态，所以只在这一个测试里跑完整序列，收尾归零不留残值。
        reset_first_run_decision();
        assert_eq!(read_first_run_decision(), FIRST_RUN_DECISION_WAITING);
        assert_eq!(first_run_decision("cancel".to_string(), None, None), "cancel");
        assert_eq!(first_run_decision("别的页面脚本".to_string(), None, None), "cancel",
                   "未知动作把已记录的选择改写了");
        assert_eq!(first_run_decision("create".to_string(),
                                      Some("  D:\\ws  ".to_string()),
                                      Some(vec!["D:\\a".to_string(), "  ".to_string()])),
                   "create");
        let (probe, taken) = take_first_run_decision();
        assert_eq!(probe, FIRST_RUN_DECISION_CREATE);
        let saved = taken.expect("创建那一下没留下位置");
        assert_eq!(saved.workspace_root, "D:\\ws", "两侧空白没去掉，会拼出一条到不了的路径");
        assert_eq!(saved.library_roots, vec!["D:\\a".to_string()],
                   "空串史料库根没被摘掉，argparse 会把后一个开关顶成它的值");
        // 取消把已记录的位置一起清掉：下一轮不能拿上一轮挑的目录去建。
        first_run_decision("create".to_string(), Some("D:\\ws".to_string()), None);
        first_run_decision("cancel".to_string(), None, None);
        let (_, leftover) = take_first_run_decision();
        assert!(leftover.is_none(), "取消之后还留着上一轮挑的位置");
        reset_first_run_decision();
        assert_eq!(read_first_run_decision(), FIRST_RUN_DECISION_WAITING);
    }

    #[test]
    fn d13p3_poll_says_idle_when_no_dialog_was_ever_opened() {
        // 轮询的形状由这一句纯函数决定：`idle`（这条落点里根本没开过对话框）绝不能被读成
        // "用户选了取消" —— 后者会把一次失败的开屏写成一次正常的取消。
        assert_eq!(pick_poll_shape(None), vec!["idle".to_string(), String::new()]);
        assert_eq!(pick_poll_shape(Some(("done".to_string(), "D:\\x".to_string()))),
                   vec!["done".to_string(), "D:\\x".to_string()]);
        assert_eq!(pick_poll_shape(Some(("pending".to_string(), "workspace".to_string()))),
                   vec!["pending".to_string(), "workspace".to_string()]);
        assert_eq!(FIRST_RUN_PICK_STATES[0], "idle", "词汇表第一条变了，idle 的写法就不再由它派生");
        // 页面只会拿到这张表里的词：表少一条，页面上就多一个没定义过的分支。
        for state in ["idle", "pending", "done", "cancelled", "failed"] {
            assert!(FIRST_RUN_PICK_STATES.contains(&state), "{state} 不是这份词表里的状态");
        }
    }

    #[test]
    fn d13p3_new_codes_stay_named_instead_of_folding_into_generic_failure() {
        assert_eq!(mapped_startup_error(FIRST_RUN_REQUIRED), FIRST_RUN_REQUIRED,
                   "首配屏的码被折成了 RUNTIME_START_FAILED");
        // 启动器核对落点具名报的十二条：都落到"这一屏没建任何东西"那一个具名码，
        // 而不是通用启动失败（那条中文说的是"系统拒绝创建进程"，与落点无关）。
        assert_eq!(FIRST_RUN_TARGET_CODES.len(), 12, "落点词汇表的条目数变了");
        let unique: std::collections::HashSet<&&str> = FIRST_RUN_TARGET_CODES.iter().collect();
        assert_eq!(unique.len(), FIRST_RUN_TARGET_CODES.len(), "落点词汇表里有重复条目");
        for code in FIRST_RUN_TARGET_CODES {
            assert_eq!(mapped_startup_error(code), FIRST_RUN_TARGET_REFUSED,
                       "{code} 被折成了 RUNTIME_START_FAILED");
            assert_ne!(describe(FIRST_RUN_TARGET_REFUSED).0, format!("启动失败（{code}）"));
            assert!(!describe(FIRST_RUN_TARGET_REFUSED).1.is_empty(), "落点被拒不带提示文案");
        }
        for code in [FIRST_RUN_REQUIRED, FIRST_RUN_CANCELLED, FIRST_RUN_NO_DECISION,
                     FIRST_RUN_INCOMPLETE, FIRST_RUN_OFFER_UNREADABLE, FIRST_RUN_TARGET_REFUSED] {
            assert_ne!(describe(code).0, format!("启动失败（{code}）"), "{code} 没有中文说明");
            assert!(!describe(code).1.is_empty(), "{code} 没有提示文案");
        }
        // 正对照的另一半：没登记的码确实还是兜底形状，上面那条 != 才是有意义的。
        assert_eq!(describe("SOMETHING_NEW").0, "启动失败（SOMETHING_NEW）");
        assert_eq!(mapped_startup_error("SOMETHING_NEW"), "RUNTIME_START_FAILED");
    }

    #[test]
    fn d13p3_first_run_page_gets_the_words_but_never_a_switch() {
        let offer = first_run_fixture();
        let script = first_run_script(&offer, "本轮详情｜firstrun_state=fresh_no_configuration");
        assert!(script.starts_with("renderFirstRun("), "投的不是首配屏那个函数");
        for wanted in [first_run_get(&offer.values, "firstrun_title").as_str(),
                       first_run_get(&offer.values, "firstrun_explanation").as_str(),
                       first_run_get(&offer.values, "firstrun_db_note").as_str(),
                       first_run_get(&offer.values, "firstrun_label_workspace").as_str(),
                       first_run_get(&offer.values, "firstrun_pick_workspace").as_str(),
                       "创建工作空间", "查看详情", "取消", FIRST_RUN_REQUIRED] {
            assert!(script.contains(wanted), "首配屏漏了：{wanted}");
        }
        // 命令行开关不许经页面：能读到它们的那个脚本，等于把"要不要建工作区"交给了 DOM。
        for flag in [offer.consent_flag.as_str(), offer.root_flag.as_str(),
                     offer.library_flag.as_str(), offer.report_flag.as_str()] {
            assert!(!script.contains(flag), "首配开关漏进了页面脚本：{flag}");
        }
        for key in FIRST_RUN_FLAG_KEYS {
            assert!(!script.contains(key), "开关字段名 {key} 漏进了页面脚本");
        }
    }
}
