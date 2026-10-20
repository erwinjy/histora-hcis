# HCIS RC0 — SELF_AUDIT_REPORT（AUDITOR ROLE，干净副本复核）

复核时间：2026-10-06 04:00Z → 05:15Z（本机 UTC）
被审对象：`D:/Project/历史知识库/hcis`（应用 0.2.0 / schema 0002 / bundle v1.7 / Code-Locked Bootstrap v2.0）
副本位置：`D:/Project/历史知识库/.audit_copy`（复核结束后删除）

**结论：CONDITIONAL PASS —— 不是无条件 PASS。**
确定性测试、真实史料 HARD GATE、真实后端 UI 走查、封板一致性检查四项在**同一棵字节相同的树**上全部为绿；
但仍有 4 类已命名的未达标项（1 项外部条件阻断、2 项能力缺口、若干质量缺陷），
其中 3 项质量缺陷会让"独立来源计数"被压低或把非平行段落配成异文，属于必须在 RC0 之后立刻处理的工作，
因此本报告不写 `PASS`。逐条见 §5、§6。

---

## 1. 审计设置（以及为什么它可能有效）

| 步骤 | 实测 |
|---|---|
| 副本构建 | 自写脚本 `make_audit_copy.py` 复制 394 个文件 / 17.2 MB；排除 `.runtime .scratch node_modules frontend/dist src-tauri/target backend/.test-workspaces reports __pycache__`，并**故意排除** `BUILD_MANIFEST.json`、`THIRD_PARTY_RESOLVED_VERSIONS.json`、`reports/`，使副本不能借用既有结论 |
| 前端依赖 | 在副本内 `npm install`（exit 0），随后 `npx vite --version` → `vite/5.4.11`；不是复制主树的 `node_modules` |
| 字节同一性 | `tree_identity.py`：验证运行时的树 `files_a=394 files_b=394`，两侧清单摘要同为 `e8e2ca4938a9118d6cc741f220b19f5b9896594ce457efb4cf9e9b4fadf85f76`；收口时（报告数字更新之后）再比一次：`files=395`，两侧同为 `c1925b50f321731bec99fa4dcb7f5a64f28f0ca2a3539718f6f506af26b53939`，`only_in_source=0 only_in_copy=0 content_differs=0`。两次之间只有 `.md` 报告文本变化，代码/脚本/资产未变 |
| 被测代码真的是副本自己的 | 在 `copy/backend` 里 `import hcis` → `D:\...\​.audit_copy\backend\hcis\__init__.py`（写入日志首行 `AUDIT_IMPORT_FROM`）。这一步不是形式主义：`scripts/real_corpus_run.py` 原先**硬编码** `D:/Project/历史知识库/hcis`，在副本里跑它其实是在给主树打分（见 §3 缺陷 0） |

## 2. 在副本中重跑的验证

| 验证 | 命令 | 结果 |
|---|---|---|
| Code Lock | `python scripts/verify_code_lock.py` | `{"status": "PASS", "errors": []}`，15 个 Level-A 文件哈希与清单一致 |
| Bootstrap | `python scripts/verify_bootstrap.py` | `{"status": "PASS", "errors": []}` |
| 确定性测试 | `pytest tests -q -rs`（副本内） | **637 passed / 0 failed / 0 skipped**，7m37s；在最后一步脚本与前端资产改动之后**又整体复跑一次**：**637 passed / 0 failed，8m46s，exit 0**（`-rs` 输出里没有任何 SKIPPED 行） |
| 真实史料 HARD GATE | `python scripts/real_corpus_run.py`（副本、全新 workspace/vault） | `REAL_CORPUS_CORE=PASS`、`RELEASE_STATUS=PASS`，exit 0 |
| 第三方就绪 | `python scripts/third_party_healthcheck.py` | `PASS`（必需角色全部有可用实现），带 5 条 blocker 记录 |
| 真实后端 UI 走查 | `node tools/browser_real_sweep.mjs`（副本 vite + 副本 uvicorn + 副本工作区） | **83 项检查 / 0 失败**，`http_4xx_and_5xx: []` |
| 封板一致性 | `python scripts/final_seal.py` | 14 项交叉检查 / 0 失败（该脚本先被证明会红，见 §4） |

HARD GATE 实测总量（`reports/real_run_metrics.json`，05:04Z 起）：
10 SourceVersion / 5,239 SourceLocation / 5,173 TextLayer / 5,162 Segment / 3,051 Entity /
3,855 Mention / 1,661 EventCandidate / 2,742 Claim / 100 HistoricalDate / 2,079 HistoricalQuantity /
66 Observation / **4,108 Evidence（其中 1,366 行带 `fact_candidate_id`）** / 1,132 FactCandidate /
**`verified_facts = 0`** / 321 ConflictGroup / 36 SourceRelation / 8 CriticismProfile /
132 TextualVariant / 41,154 DependencyEdge；DB 45,600,768 B。

门禁逐条：A/B/C/D/E/F/G/H/J/K = 真；**I（真实 OpenAI 兼容端点）= 假**，理由是本机无云 Key 且
LoC / api.si.edu 实测 403，记为 `BLOCKED_EXTERNAL` 而非通过。

## 3. AUDITOR 抓出、当场修掉并重新验证的缺陷

按严重度排序。"抓出方式"是重点——这些都不是重跑既有测试能发现的。

0. **证据脚本给自己造假环境（P0，方法学）**：`scripts/real_corpus_run.py` 与
   `scripts/fetch_real_corpus.py` 用字面量 `D:/Project/历史知识库/hcis` 定位仓库并 `sys.path.insert`
   同一字面量 ⇒ 在副本里运行仍然读写主树、导入主树代码，"干净副本复核"会静默退化为对旧树打分。
   改为 `Path(__file__).resolve().parents[1]`，并加 `tests/unit/test_scripts_portability.py`
   （15 项：逐个点名证据生产脚本、断言无机器绝对路径、断言 `sys.path.insert` 只用 REPO）。
1. **存储身份三方可被绕过（P1）**：`workspace.verify()` 仅在调用方传入 `expected_workspace_id` 时才比对
   数据库镜像 id ⇒ 用 `HCIS_WORKSPACE_ROOT` 直接解析（无指针文件）时，A 工作区的 marker + B 工作区的库
   被判 `READY`，`/api/storage/status` 报 READY **且真的在写别人的库**（本次实测复现：components.database
   指向 `real_workspace`，而 `workspace_id` 是新建的）。既有 5 项恒传 expected 的测试正是这个洞的原因
   （单向校准）。改为以 marker 自身 id 兜底，测试两侧都钉（自洽工作区必须仍然干净）。
2. **FactCandidate 没有可查询证据（P1）**：真实库实测 `evidence=2742` 行、带 `fact_candidate_id` 的
   **0** 行、`fact_candidates=1138`。修 `link_claim_evidence(..., fact_candidate_id=)` 并在事实聚合处按
   记录取值写 `SUPPORTS/CONTRADICTS`；写证据前先 `flush()`（两表无 mapper 关系，`autoflush=False` 下
   子行先 INSERT 触发 FK 失败，第一次尝试即报 `FOREIGN KEY constraint failed`）。
   现在实测 `1,366 / 1,132`，`verified_facts=0` 仍成立。
3. **四个详情页在真实数据上全崩（P1）**：claim / event / fact / conflict 的路由返回嵌套负载，页面读扁平字段 ⇒
   `undefined.toFixed` / `undefined.length` 抛出；实体列表页读 `e.entity.entity_id` 而 API 给扁平 `{id,...}`。
   根因是这些页面只被 fixture 验证过，而旧走查量具只打开列表路由、且 seed 为空时**静默通过**。
   本轮把 4 个端点改成按前端契约出扁平负载（证据对象统一走 `api/views.evidence_ref`），
   并把量具扩展为"先取真实 id、再打开详情页"，同时新增实体列表非空断言。
4. **外部基准是完全不可达的代码（P1，能力虚假）**：`external_benchmarks.py`（800+ 行、8 个 provider）在产品里
   调用者为 0，`persist_external_candidates` 引用数为 0，而 `PlaceResolutionService` 正在读这张没人写的表；
   更糟的是 `AdapterRegistry._kwargs()` 给该组件注入 `session_factory`，其 `__init__` 不收此参 ⇒
   构造必抛 TypeError，健康报告把装配错误写成 `UNAVAILABLE`。新增 `GET/POST /api/external/*` 生产入口 +
   前端实体页区块 + 9 项 HTTP 测试（含 kind 语义统一、按内容 id 幂等、被拒 provider 不落任何行）。
5. **UI 写密钥的三条链路全断（P1）**：`putSecret` 打不存在的 `PUT /api/models/secrets`；创建 provider 用
   `secret` 字段而后端只认 `api_key`（Pydantic 静默丢键仍显示成功）；`secretStatus` 的 payload 被
   `normalizeList` 吞掉使状态表恒空，且表格读不存在的列；密钥输入框是 `type="text"`。
6. **假证据与假 provenance**：claim 路由里硬编码 `source.exact = "某来源声称某件事"`；实体页"生成来源"卡片
   硬写 `qwen2.5:7b-instruct / entity@1.1 / RUN-1001`；`facts?limit=3` 之类的探测路径打在不存在的端点上。
   全部改为取自真实行或明确声明"无法证明"。
7. **文档写了不存在的命令**：`docs/INSTALL_AND_RUN.md` §7 承诺 `scripts/third_party_healthcheck.py`
   而该脚本不在交付树里（只在冻结包内，且它检查的是 `third_party/src/<Name>` 的 git SHA，与本树
   `third_party/checkouts/` 布局不符）。补写交付版脚本：lock 里的 pin / 上游是否真取到 / licence 是否归档 /
   适配器实测状态，退出码只判"必需角色是否有可用实现"。
8. **首页那条"不可复现"的 404**：console 行不带 URL 所以永远查不到。给量具加 `page.on("response")` 后实测
   **整轮 0 条 4xx**——即它根本不是应用能观察到的响应，而是 Chromium 自动请求 `/favicon.ico` 而树内没有图标。
   补 `frontend/public/favicon.ico`（取自 Tauri 图标，2,395 B）与 `<link rel="icon">`，复跑 83/0。

## 4. 对量具自身的审计（两处假信号，已修）

* `build_manifest.py` 用 `core.versions.third_party_lock_resolved()` 的返回写 `components`，
  而那是个摘要 ⇒ 交付的 `THIRD_PARTY_RESOLVED_VERSIONS.json` 里 `components: {}`（空），
  而旧检查写成"只要文件非空就算通过"⇒ 双重假绿。现改为直读 resolved lock（7 个组件），
  封板检查改成**必须覆盖 lock 的每个组件**（非空不再算通过）。
* `final_seal.py` 第一版从 `metrics["counts"]` 读表计数——真实结构是 `gate["totals"]` ⇒ 三项核心一致性检查
  会被静默跳过。修正读取路径并加"counts 必须点名 6 张锁定表"这一条；同时把安装器检查做成
  先红后绿（旧 manifest 无 12:01/13:07 的 exe 哈希 → FAIL；重建 manifest 后 sha256 相同 → PASS），
  证明它不是恒真断言。
* 另一处方法学修正：`pip`/`npm`/`node` 的输出统一落文件再读，避免 `cmd | tail` 让 `$?` 变成过滤器的退出码——
  本会话确实出现过"seal 打印 NOT_READY 但 EXIT=0"这种误读。

## 5. 仍未达标（不粉饰，按类别）

**A 外部条件阻断（换环境即可，非代码缺陷）**
* Gate I：真实云端 OpenAI 兼容端点（本机无 Key；LoC / api.si.edu 实测 403）。
* macOS：本机无任何 macOS 环境，安装-卸载走查一律 BLOCKED_EXTERNAL。
* 上游源码按 pin 克隆：`third_party/checkouts/*` 实测为空，四个 git 组件 `checkout.ok=false`
  （`Failed to connect to github.com:443`）；实际运行在用已安装的 PyPI 包（版本逐条见 healthcheck）。

**B 能力缺口（本 RC0 未实现）**
* `streaming` / `batch` 无任何 provider 实现；旗标只记录声明值，要求流式的任务在能力门被拦。
* 桌面壳不含后端：NSIS 包实测只有壳与卸载器（8 项），后端 sidecar 未纳入构建链。
* 地名的外部知识库链接没有真数据：`internal_place_resolver` 实测 `records=4 / DEMO_SEED_ONLY`。

**C 质量缺陷（能跑，结论不够好）**
* 谱系阈值过度合并（本轮 10 版本仍会产生跨书同簇候选），直接压低 certainty；
* 异文对齐（相似度阈值）可能配出伪异文；
* 明史·食貨志 戶口数字未匹配（`blockers: ming_household_table`，唯一一条真实 blocker，未被掩盖）；
* `石` 的大/小口径不依时间/地点选规则（测试明确锁定当前行为并要求升级时改断言）。

**D 工程性**
* `recompute.descendants()` 全表读边表建邻接；叙事作业常态 DEGRADED（前置未满足与部分失败共用一个状态）。

## 6. 判定与理由

四项硬验证在同一棵字节相同的树上为绿（§2），本轮抓出的 9 个缺陷全部当场修复并重新验证（§3），
两处自身假信号被纠正（§4）。因此**没有** FAIL 项遗留在"确定性测试 / HARD GATE / UI 走查 / 封板一致性"之内。

但把结论写成无保留的 `PASS` 会掩盖三件事，所以判定是 `CONDITIONAL PASS`：

1. Gate I 与 macOS 是**外部条件未满足**，不是"通过"；`verified_facts=0` 之类硬规则满足，但云 Provider
   的真实端到端从未发生过。
2. C 类质量缺陷会让系统给出的"独立见证数"和"异文表"失真——这两处正是本产品的核心卖点，
   在没有更强判别之前不能称其达标。
3. 角色独立性有限：IMPLEMENTER 与 AUDITOR 在同一会话内由同一执行体完成，虽然所有复核都在
   副本、新工作区、新 DB 上重跑，并以 `import hcis` 与清单哈希证明被测代码，
   但这不等于第三方独立审计。

**要转为无条件 PASS，最小工作集**：C.1 谱系判别强化（同书不同卷锚点 + 共现稀有错字）、
C.2 异文按 locus 对齐、C.3 明史戶口数字抽取、B.2 后端 sidecar 打包；A 类项需在有云 Key / 有 macOS / 可达 GitHub 的环境补测。

## 7. 证据位置

* 副本测试日志：`.scratch/audit_copy_suite_final.txt`（637 passed，7m37s，exit 0）、
  `.scratch/audit_copy_suite_seal.txt`（最后一步脚本/资产改动后的确认性复跑）
* 真实运行：副本 `reports/real_run_metrics.json`，已原样镜像到主树 `reports/real_run_metrics.json`
* UI 走查：`reports/ui_sweep.json`（83/0，含 `http_4xx_and_5xx: []` 与 provenance 说明）
* 第三方：`.scratch/thp_main.json`（逐组件 measured 状态与 blocker）
* 同一性：`.scratch/tree_identity.py` 输出（两侧清单摘要 `e8e2ca49…`）
* 封板：`.scratch/seal_run1.txt`（14 checks / 0 failed）
* 包体：`BUILD_MANIFEST.json` → `artifacts.windows_installers_detail`
  （`HCIS_0.2.0_x64-setup.exe`，1,953,152 B，sha256 `47ba239a5519bc63f5479e81ddcd67b2616e0154cb45c7d786ceb720fe8b46c4`）
