# PHASE E 独立审计（Batch 2 §11–§12）

审计树：`D:\AUDIT_E2\历史知识库`（从 `D:\Project\历史知识库` 整树复制）
审计时间：2026-10-09（UTC 起止见各报告 JSON）
执行者：同一 Agent 的审计会话（与实现会话同一台机器，但**独立进程、独立端口、
独立配置目录、独立工作区、独立浏览器 profile、独立报告输出目录**）

---

## §11.1 复制身份核对

| 项 | 源树 | 审计树 |
|---|---|---|
| 文件数（排除 `hcis/.runtime`） | 25,771 | 25,771 |
| 字节 | 1,980,328,667 | 1,980,328,667 |
| 逐文件 sha256 | 全部 25,771 个都算 | 同上 |
| 只在一侧 / 大小不符 / 哈希不符 | 0 / 0 / 0 | |
| reparse point（不跟随） | 0 | 0 |
| 判定 | **COPY_IDENTICAL** | |

* 工具：`histora-instrument/scripts/verify_copy_identity.py`（`os.walk` +
  `os.lstat`，`followlinks=False`，逐文件 sha256）。
* **明确列出的排除项**：`hcis/.runtime`（本机运行时数据，不是源码；副本里
  workspace.json 的绝对路径必须改写才能独立运行，见 §11.2）。
  排除项由 `--exclude` 显名传入，报告 JSON 里带 `excluded_prefixes` 字段可复核。
* 不信 robocopy 自报数：robocopy 退出码 1/3 只代表"有文件被复制/有额外项"，
  不作为一致性证据。第一次核对曾抓到 `histora-instrument/dist/assets/index-BBLHS_sB.js`
  只存在于审计树（上一轮构建的残留哈希名产物），清掉 dist 重拷后才变 COPY_IDENTICAL。

## §11.2 独立性（以及一处被抓到的真问题）

审计实例端口：**后端 18765 / 同源前端代理 14180 / 桌面 exe 18899**。
原树的 8765 后端与 4180 代理在审计开始前已全部停止（先按 PID 反查命令行确认
是本项目进程再停，没有盲杀）。

第一次启动审计后端时记录到：

```
workspace_root = D:\AUDIT_E2\...\phase_e_copy\歷史知識庫 工作區     ← 副本
components.database = D:\Project\历史知识库\...\phase_e_copy\資料庫\hcis.db  ← 原树！
```

**这就是"审计副本偷偷在用原树的库"**：`HCIS_WORKSPACE_ROOT` 只改根目录，
而 `workspace.json` 里逐组件的绝对路径仍指向原树，`resolve()` 按 marker 走 ⇒
读的是原树的 DB。发现方式是 §11.3 要求记录的"端口身份 + 实际服务路径"，
不是靠运气。

处置：
1. 把审计树 marker 的 8 条绝对路径改写到 `D:\AUDIT_E2\...`（复制出来的工作区
   本来就需要 relocate；不改写就等于没独立）。改完后
   `components 全部在 AUDIT_E2 内: True`，`hcis_meta.workspace_id` 与 marker 一致。
2. 把这个洞做成产品侧检查：`GET /api/storage/identity` 新增 `root_agreement`
   （解析根 vs marker 声明的根/各组件路径 vs 实际服务的 DB），
   状态 `MATCH / MISMATCH / NOT_MEASURED`，**不参与三方身份计票**。
   新增测试（`test_root_agreement_matches_for_a_normal_workspace`、
   `test_root_agreement_flags_a_half_relocated_copy`）：后者故意把 marker 指到别处，
   断言 `root_agreement=MISMATCH` 而身份 verdict **不会**报 MISMATCH ——
   证明没有这项检查时该形态是静默的。Storage 页新增"根一致"徽章。
3. **这项检查自己后来被证明是错的**（2026-10-10 复量）：判据写成"组件必须落在解析根之内"，
   而真机 bootstrap 的合法形状就是"工作区目录 + 平级的 資料庫/史料庫"，于是原树与审计树
   都恒报 `MISMATCH`（组件 0/6 在根内），只有 exe 的嵌套布局才绿。两条测试都在嵌套 fixture
   里跑，所以没抓到 ⇒ 补第三条 `test_root_agreement_tolerates_the_shipped_sibling_layout`
   （复刻平级布局断言 `MATCH`），并把判据改为"同一棵树"（互相包含，或同挂在 marker 自己根的
   父目录下）。跨树用例仍断言 `MISMATCH`，方向没有被放宽。详见 `PHASE_E_STATUS.md` §15.1。

## §11.3 端口身份记录（测的确实是审计树）

| 字段 | 值 |
|---|---|
| backend PID | 48868（`python -m hcis.main`，命令行反查确认） |
| 可执行/仓库根 | `D:\AUDIT_E2\历史知识库\hcis\backend` |
| workspace_root | `D:\AUDIT_E2\历史知识库\hcis\.runtime\phase_e_copy\歷史知識庫 工作區` |
| DB | `D:\AUDIT_E2\历史知识库\hcis\.runtime\phase_e_copy\資料庫\hcis.db`（52,314,112 字节） |
| 端口 | 18765（API）/ 14180（同源静态+代理） |
| 前端根 | `D:\AUDIT_E2\历史知识库\histora-instrument\dist` |
| 配置目录 | `D:\AUDIT_E2\cfg`（独立，不读 `%APPDATA%\HCIS`，也不读原树 `.runtime\app_config`） |
| 浏览器 | playwright-core + 缓存 chromium-1243，每次 `browser.newPage()` 新 context（等价独立 profile） |
| 报告输出 | `D:\AUDIT_E2\历史知识库\histora-instrument\reports\*` 与 `D:\AUDIT_E2\*` |
| exe PID | 45856（`D:\AUDIT_E2\历史知识库\desktop\dist\HCIS\HCIS.exe`，端口 18899） |

## §12 审计树内重跑的门禁（不引用实现树结果）

| 门禁 | 结果 | 证据 |
|---|---|---|
| `verify_code_lock.py` | `{"status":"PASS","errors":[]}`，15 个 Level-A 文件哈希与清单一致 | 审计树内运行 |
| `verify_bootstrap.py` | `{"status":"PASS","errors":[]}` | 独立 `HCIS_APP_CONFIG_DIR=D:\AUDIT_E2\bootstrap_cfg` + 独立 `HCIS_WORKSPACE_ROOT=D:\AUDIT_E2\bootstrap_ws` |
| 全量确定性套件 run 1 | **748 passed / 1 skipped / 0 failed**，292.56s | `D:\AUDIT_E2\full_suite_1.log` |
| 全量确定性套件 run 2 | **748 passed / 1 skipped / 0 failed**，277.89s（时长不同 ⇒ 确为两个独立进程） | `D:\AUDIT_E2\full_suite_2.log` |
| 契约套件 | **73 例 / 0 失败 / 5 警告**（警告=后端多给未声明键） | `reports/phase_e_contract_tests.json` |
| 反伪造扫描 | **FAIL=0 / WARN=1**（已登记处置），17 条端点标签经 `client.ts` 段集核验，19 条基线 WARN 全处置 | `reports/phase_e_anti_fabrication_final.json` |
| 扫描器自身校准 | **59/59**（每条规则可抓可放；核验器两侧差分） | `reports/phase_e_scan_calibration.json` |
| 证据链式测量 | `LOCATOR_REVERSE_TRACE=PASS`，走通 12 条主张，break_points=0，char 区间两端一致 | `reports/phase_e_reverse_trace.json` |
| 像素区域普查 | 10 版本 / 5,207 locus 中 **3 个带真实 OCR 框，0 个挂在主张上** ⇒ `PIXEL_REGION_TRACE=DATA_PRESENT_BUT_NOT_ON_ANY_CLAIM_LOCUS` | 同上 |
| 工作区身份 | `PARTIALLY_MEASURED 2/3`，`consistent=null`，缺 `config_pointer`；`root_agreement`：**2026-10-09 实量为 `MISMATCH`**，2026-10-10 查明是检查器恒红并修正判据后复量 `MATCH`（详见 `PHASE_E_STATUS.md` §15.1） | `reports/phase_e_gap_probe_facts.json` / `scripts/probe_root_agreement.py` |
| 门禁三类分离 | runtime 6（3 绿 / 2 降级 / 1 未量测）、corpus 7（6 绿 / 1 未量测）、delivery 4 全绿且 `scope=delivery_build` | `/api/gates` |
| 不继承旧 PASS | `real_run_gate_report=NOT_MEASURED`，报告 ws=`5a901591…` vs 当前 ws=`cdb97444…`，`inherited=false` | 同上 |
| Coverage 逐证据 | `cell=20808aaa level=VERY_LOW 独立簇 1/原始 8 成员 claims=2318 evidence=3633 in_sync=true drift={}` | `reports/phase_e_specials.json` |
| Coverage 不回落 | 未知 scope → `total=0`、`fallback_applied=false`、`known_scopes=["GLOBAL","REAL_RUN"]` | 同上 |
| Reader 字节安全 | 未知 id → 404 `SOURCE_VERSION_NOT_FOUND`；URL 里的 `..%2f`/`%2e%2e` 形态 → 404 `NO_ROUTE`；响应体不含 `for 16-bit`/`[fonts]`/`root:` 等 | 审计树 + exe 上各测一遍 |
| 浏览器全站走查 | **19 屏 / 0 失败**，`pageerror`=0、`console` error=0、无 undefined/NaN/[object Object]/空白/死链；2 条按设计拒读的 403 记为 `expected_refusals`（不静默忽略） | `reports/phase_e_real_ui_sweep.json` |
| 专项 15 项 | **15 checks / 0 failed / verdict=PASS**，`not_exercised=0`，`expected_refusals=1` | `reports/phase_e_specials.json` |
| Gap 台账 | 45 条逐条处置，**11 项机械复查全部可重现**；12 FIXED / 10 PARTIALLY / 19 NOT_IMPLEMENTED / 3 BLOCKED_CONTRACT / 1 BLOCKED_EXTERNAL；未删除任何 Gap | `CURRENT_GAP_STATUS.json` |
| FINAL SEAL（只读） | `{"status":"PASS","checks":14,"failed":0}` | `scripts/final_seal.py` |

## §12.1 干净构建的 exe（不是复用实现树产物）

审计树 `desktop/` 重新构建：

| 检查 | 结果 |
|---|---|
| spec 断言 | `SPEC OK：收集 hcis 子模块 125 个，必需项全部在场`（缺项会 `SystemExit`） |
| 产物 | `D:\AUDIT_E2\历史知识库\desktop\dist\HCIS\HCIS.exe`，28,180,325 字节 |
| 可选路由 | `model_control/acquisition/models/external/gates = mounted:true`，`philology=false`（该模块本就不存在） |
| `/api/gates` | 200 |
| `/api/storage/identity` | 200，`MEASURED_MATCH 3/3`，`consistent=true`，`root_agreement=MATCH` |
| 工作区隔离 | 服务 `D:\AUDIT_E2\...\dist\HCIS\runtime\workspace`，`workspace_id` 是它自己新建的，不复用任何已有指针 |
| 交付态诚实 | delivery 4 项全 `NOT_MEASURED`（包内不含交付树）⇒ UI 显示"交付状态未加载"，不写死 CONDITIONAL PASS |
| 语料态诚实 | research_corpus 7 项全 `NOT_MEASURED`（空工作区） |
| OCR 缺依赖诚实 | `adapters.status=UNAVAILABLE`，reason 是真实 ImportError；门禁把它记成 DEGRADED 而不是绿 |
| 字节出口安全 | 未知 id 404；`..%2f`/`%2e%2e` 形态 404 `NO_ROUTE`；win.ini/system.ini 内容零泄漏 |
| 浏览器 smoke | **12/12 PASS / 0 失败 / 0 console 报错**；3 条参数化屏如实 `SKIPPED_NO_DATA`（空库没有真 id，不编造） |

一处如实记录的观察：`/api/system/modules` 的适配器失败信息里带了打包后的
绝对路径（`D:\AUDIT_E2\...\_internal\hcis\adapters\registry.py`）。它不是史料字节、
也不来自用户数据，但对桌面分发来说属于可收敛的信息量 —— 记为待办，不在审计里顺手改。

## 审计中改掉/新发现的问题（全部留在台账，不删）

1. **半搬迁副本会静默用原树的库**（§11.2）→ 新增 `root_agreement` 检查 + 2 条测试 + UI 徽章。
2. `verify_copy_identity.py` 原先不支持排除项，导致"允许两侧不同"无处表达 →
   加 `--exclude` 并把排除项写进报告 JSON。
3. 第一次核对抓到审计树里残留的旧哈希名 bundle（`index-BBLHS_sB.js`）→
   说明 `dist/` 这类生成物必须整目录清掉再拷，否则"多一个文件"不会出现在
   robocopy 的自报数里。
4. 审计后端与代理并发跑全量套件时，端口身份记录是唯一能证明"测的是哪棵树"的手段
   （之前只记端口号不够，必须记 PID + 命令行 + 实际服务的 DB 路径）。
