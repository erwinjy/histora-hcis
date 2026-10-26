# PHASE F — RC0 RELEASE CLOSURE REPORT（全部为当日实测）

项目：Histora / HCIS `D:\Project\历史知识库`
阶段：Phase F（RC0 Release Closure）；Phase E 基线已冻结（`PHASE_E_STATUS = CONDITIONAL PASS`）
裁决：**`RC0_PASS`**（详见 `RC0_RELEASE_DECISION.md`）
本报告只写量到的东西；每一项都指到信封文件。规则：不得估算、不得删失败历史、
不得把 `NOT_MEASURED` 写成 `PASS`。

---

## 1. 本轮实际改动（产品代码，全部 Level B/C，未动 Level A）

| 文件 | 改动 | 对应条目 |
|---|---|---|
| `hcis/api/routes/knowledge.py` | 没有真重算时间 ⇒ `last_recalculated_at=null`；事实→证据按事实自存的 `source_location_ids` 读回并公开 `evidence_aggregation` | GAP-E4、GAP-E28 |
| `hcis/api/routes/gates.py` | 数据库路径非绝对 ⇒ `NOT_MEASURED(PATH_NOT_ABSOLUTE)`，不再 500；`adapters` 格改用 `get_registry().health_all()` | GAP-E29、（E30 同族） |
| `hcis/api/routes/gates.py` 之后的 `hcis/main.py` | `/api/system/modules` 的组件表改为真读数；测量崩 ⇒ `NOT_MEASURED`（不借用组件词表） | GAP-E30 |
| `hcis/services/research_run.py` | `generated_at` 取自己那行的值，不再借用别的时刻 | §F9 时间语义 |
| `hcis/storage/workspace.py` | `mark_database_created()` 保留首戳（`previous or now()`）并回 `restamped` | GAP-E31 |
| `desktop/hcis_desktop.py` | `prepare_env()` 先读覆盖再回退，返回值即最终生效实例目录 | GAP-E32 |
| `tests/conftest.py` | session 级"用户全局状态"字节清单守卫（前后对账） | §13 |

新增回归测试 6 个文件（时间语义 / run generated_at / 事实证据可达 / 状态隔离 / 门禁健壮性 /
适配器诚实性 / OCR 退让 / 桌面 env 覆盖），每条都配"把修复改回旧写法必红"的标定。

## 2. 台账与处置（不删条目）

50 条，当场复算检查 16 条全 OK、传输失败 0（`CURRENT_GAP_STATUS.json`、
`PHASE_F_GAP_DISPOSITION.json`）：`FIXED=18`、`RC0_ACCEPTED_LIMITATION=6`、
`RC1_DEFERRED=22`、`BLOCKED_CONTRACT=3`、`BLOCKED_EXTERNAL=1`，`RC0_BLOCKER=0`。
本轮新增 5 条（E28–E32）都是**先发现→再修→再登记**，没有一条被改名成 limitation。

## 3. 二十条 RC0 Critical Invariants

**不变量=20/20**（0 FAIL、0 NOT_MEASURED）—— `reports/rc0_release_invariants.json`。
其中第 18/19 项原来永远绿不了：它们去构建清单里找 `workspace.independent` 那种
根本不存在的键。现在改成读**桌面启动信封**（库落在 exe 同级 `runtime/`、首跑真的新建、
`%APPDATA%\HCIS` 逐文件摘要不动）与 exe 内 `optional_routers` 的实测挂载表。

## 4. 时间戳语义（§F6-3）

`rc0_timestamp_semantics_scan.py`：后端 + 前端全树扫 `*_at` 赋值的回退写法，
`verdict=NO_CANDIDATE`；标定 `reports/rc0_timestamp_scan_calibration.json`（13/13 双向）。

## 5. Reader 发布门（§F10–F11）

`reports/rc0_reader_gate.json`：要求 4 条完整链，实测 8 条；安全矩阵含
`%2e%2e%2f`、`%2e%2e%5c`、`..%252f`、绝对 Windows 路径、UNC、`file://`，
失败 0 项；Range 真 206 / 越界 416、ETag 304、Content-Length 与字节摘要对得上。
像素与定位分开判：`LOCATOR_REVERSE_TRACE=PASS`、
`PIXEL_REGION_TRACE=DATA_PRESENT_BUT_NOT_ON_ANY_CLAIM_LOCUS`。

## 6. 隐私与模型控制（§F11、§F21）

`reports/rc0_privacy_gate.json`（9 步）：在自己的隔离实例里注册 cloud+secret+图像能力的
provider 与 `LOCAL_ONLY` 档 ⇒ 选择期与执行期都拒，台账留
`BLOCKED_PRIVACY_POLICY`；另有正向对照（不启用策略时确实会选到云）与
"只有图像能力的决定性用例"。Ollama 不可达时那一格记实测原因，不静默 PASS。

## 7. 工作区身份与安全（§F9）

`reports/rc0_workspace_safety.json`：13/13 PASS，`USER_GLOBAL_STATE_MUTATIONS=0`；
三票判定词表封闭（`MEASURED_MATCH / MEASURED_MISMATCH / PARTIALLY_MEASURED / NOT_MEASURED`），
2/3 只能给 `PARTIALLY_MEASURED`，`root_agreement` 单独量并可与三票相反。

## 8. 反伪造（§F12）

`reports/rc0_anti_fabrication.json`：植入→必红→逐字节还原（还原校验通过）→ FAIL=0；
唯一 WARN 是 `flows/shared/gaps.ts` 里被登记保留的演示词说明。
历史台账 `ui_anti_fabrication_scan` 的 19 条 WARN 全部有处置（不是删除）。

## 9. 两套浏览器 Profile（§F13）

真语料实例：19 屏、7 个真实 id、`failed=0`、最空一屏 416 字（`reports/rc0_browser_real.json`）。
空实例：12 屏 + 3 屏 `SKIPPED_NO_DATA`、语料逐类计数为 0 且 `corpus_succeeded_rows=[]`
（`reports/rc0_browser_empty.json`）。
屏数与路由都由 `src/App.tsx` + `AppShell.TOOLS` 枚举算出，不写死；
走查工具落盘为 `tools/rc0_browser_sweep.mjs`（上一轮这套是临时脚本，不可复跑 —— 已补）。

## 10. Desktop 构建（§F14）

`desktop/RC0_DESKTOP_BUILD_MANIFEST.json`：exe 28,182,650 B，
sha256 前缀 `4b21e8dd`；Python 3.13.14 / PyInstaller 6.21.0；
spec 自报"收集 hcis 子模块 125 个，必需项全部在场"；
`freshness=PASS`（打进包的 `index-CcdkRxqQ.js` 与磁盘那份同摘要）；
新增 `build_inputs` 判定（最新构建输入 ≤ exe 落盘时刻）—— 整树摘要只当"清单时刻的工作区身份"，
不当构建溯源。

## 11. Desktop 启动（§F15–F15.4）

`reports/rc0_desktop_launch.json`：19/19 步。含：净树首跑真建工作区（文件侧证据）、
动态端口发现（引导进程 + 子进程两个 PID，端口靠 netstat 而非读它被块缓冲的 stdout）、
同源 UI、SPA fallback 与 `/api` 404 分离、三类门禁分离且空实例不假绿、
身份 `MEASURED_MATCH 3/3` 且库落在 `runtime/` 下、越界请求全拒、
`OCR 未打包不许自称 READY`（包内实存 + 进程内读数两通道）、
适配器表 13 行（GAP-E30）、五个可选路由真挂载、重启后同一 workspace_id 与同一库路径
（marker 只有 `database_created_at` 曾动 ⇒ 修完后 `changed_keys=[]`）、
`%APPDATA%\HCIS` 字节不变、跑完交付树复原、测量窗口内无并发实例。

## 12. OCR 打包诚实性（§F16）

`reports/rc0_ocr_honesty.json` 9/9：spec 排除名单（权威来源）+ 包内 `_internal` 实测目录数
0 + exe 自述 `RESOURCES_MISSING`（`paddleocr=None`）+ 与源码实例 `READY` 并记不合并 +
文档扫描（植入的裸"OCR 可用"会被按名报出）+ `stage_ocr` 退让分支测试。

## 13. 外部/几何诚实性（§F17，GAP-E15 复审）

`reports/rc0_external_geo.json` 9/9：88 张表 0 几何列（并按名抓到种进去的 `latitude`）、
真实载荷递归键走查出现地理键就必须带来源、external 两端口实测 200 且候选无坐标、
gazetteer 运行期自述 `DEMO_SEED_ONLY`、前端 src+bundle 0 硬编码经纬度、
打断 external 导入后核心照常应答且 `mapreader/cv2/paddle` 启动时不 import。

## 14. 干净环境（§F18）

`reports/rc0_clean_environment.json`：**`CLEAN_MACHINE=NOT_MEASURED`** +
relocation 代理 10 PASS：搬到项目外、洗净 env（无 `PYTHONPATH`/`HCIS_*`，
`PATH` 只留 System32，`APPDATA/LOCALAPPDATA/USERPROFILE/TEMP` 指向空目录）能起、
同源 UI、可选路由挂载、门禁可读且研究数据格不假绿、实例目录落在自己树旁、
假用户目录里 0 个 HCIS 写的文件（245 个新建里 243 个是 Windows/Edge 自己的身份缓存）、
包内无开发机绝对路径。

## 15. 全量测试与 API 合同

`reports/rc0_test_suite.json`：**778 个测试通过**（`778 passed`）、failed=0、errors=0、
skipped=1（符号链接逃逸用例，本机无建链权限），365.86 s。
`reports/phase_e_contract_tests.json`：73 例、failures=0、warnings=5（全是响应多出的键）。

## 16. 独立审计（§F21–F22）

`RC0_RELEASE_AUDIT.md` / `reports/rc0_independent_audit.json`：独立副本 3,997 文件
（与源树逐 (路径,大小) 对账一致）、副本内脚本 ROOT 全部改指副本、
独立配置目录 + 独立空工作区 + 端口 18998；在副本里重跑：Code Lock、
全量测试（778/0，信封是本轮写的）、不变量（10 PASS + 9 NOT_MEASURED，语料项不借实现侧的库）。
§F22 点名的 17 类推翻尝试**全部被抓到**，攻击过的 6 个文件事后与源树逐摘要相同，
用户全局状态未被触碰；开跑前会删掉副本内所有"本轮该产出的信封"，
读到不是本轮写的信封即判 FAIL（防"把复制来的旧绿当成复现"）。

审计真的找出并修掉的东西（不是走过场）：
- 不变量第 3 项在空样本上报 FAIL（应为 NOT_MEASURED）；
- 第 8 项会借别的实例的反查信封当绿灯（现在按 origin 拒绝）；
- 第 14 项与浏览器格一样会被"零条边/零样本"喂成绿（已改成空即未量）；
- OCR 文档扫描的否定窗口跨行借词，导致植入的假声称被判成已限定（改成同行）；
- 隐私"原因 token"（`BLOCKED_PRIVACY_POLICY`）改名后没有测试会红 ——
  决策本身有测试（把判据改坏立刻 1 failed），但**给读者看的那个词没被测住**，已登记为 RC1 项。

## 17. 封板（§F23）

`reports/rc0_final_seal.json`：18 项、0 problems、无过期信封、封板窗口内 455 个跟踪文件零变动。
陈旧性按"这一项读哪摊输入"判（HTTP 门不算测试文件，exe 产物不含 tests），
比较基准是信封文件自己的落盘时刻（有的门在校准里会回写台账，秒级比 `measured_at` 会永远误判）。
legacy 14 项封板只作历史（`hcis/scripts/final_seal.py`）。

## 18. 文档与发布物

`RELEASE_NOTES_RC0.md`、`KNOWN_LIMITATIONS_RC0.md`、`RC1_BACKLOG.md`、`FIXED_HISTORY.md`、
`RC0_RELEASE_DECISION.md`、本报告，以及 `RC0_RELEASE_MANIFEST.json`。
一致性由 `scripts/rc0_release_docs_check.py` 核对（12 项，全 PASS）：
不变量条数、测试数、分类计数、exe 摘要/字节、语料计数、引用路径存在、
禁词只按分类位置判、已修条目不被当限制、`CLEAN_MACHINE` 保持 NOT_MEASURED。
它自带 7 类"植入假话"的标定（`reports/rc0_release_docs_calibration.json`），
标定不覆盖裁决信封。

## 19. 复跑配方（改过代码就照着跑）

`scripts/rc0_reseal_chain.py`（Python 驱动，每腿自己的 rc，第一条红就停；支持只重跑尾部腿）：
code_lock → bootstrap → workspace/reader/privacy/anti-fab → **timestamp_scan（必须在反伪造门之后，
因为它校准时会回写 gaps.ts）** → test_suite → api_contract → 两套浏览器 profile →
reverse_trace + invariants（同一个 origin）→ desktop 清单 + 启动门 → OCR/几何/干净环境 →
台账 + 探针 + 处置 → 文档核对与标定 → release manifest → 独立审计 → final seal。
改了 `hcis/backend/**`、`desktop/*` 或 `histora-instrument/dist` ⇒ 必须先重打 exe
（`PyInstaller --noconfirm HCIS.spec`，日志 cp 成 `f14_pyinstaller.log`）再跑尾部。

## 20. 收口时的现场清理与遗留

- 停掉本轮起的进程：dev 后端 18993、空实例 18995、静态代理 4181/4182、审计实例 18998；
  审计副本 `D:\AUDIT_F` 与 exe 运行期目录 `desktop/dist/HCIS/runtime` 都不留在交付树里。
- 交付镜像同步：`D:\Project\历史知识库` 按封板后的树重做并留逐文件对账记录（不匹配就报出来，
  不许"大概一样"）。`D:\AUDIT_E2` 是 Phase E 审计的历史副本，**不覆盖**（覆盖等于销毁上一轮现场）；
  Phase F 的独立审计用新副本 `D:\AUDIT_F`。
- 未做的事都在这三份里，不靠记忆：`KNOWN_LIMITATIONS_RC0.md`（10 条口径 + 6 条接受限制 +
  3 条契约阻塞 + 1 条外部阻塞）、`RC1_BACKLOG.md`（22 条 + 已修条目的"剩下那一半"）、
  `FIXED_HISTORY.md`（含量具自己的修订史）。
