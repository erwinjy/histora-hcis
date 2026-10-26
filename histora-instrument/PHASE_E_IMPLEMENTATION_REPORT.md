# PHASE E 实施报告（Histora「FIELD」= HCIS 领域模型的真实投影）

生成时间：2026-10-09（批 2 收口阶段）。所有数字来自本次实际运行，未估算。
本报告**保留全部走错的路**，包括我自己造出的假信号 —— 那是审计证据，不是可删的草稿。

---

## 0. 一句话结论

Phase E 的目标不是"把界面画完"，而是证明这颗球、这 19 屏、这些数字是 HCIS 领域模型的
**真实投影**。批 1 清掉了伪造值并把主链接通；批 2 把"没量全却声称一致"的三类状态
（反伪造 WARN、门禁、工作区身份）改成可复核的读数，并开出原件字节出口与逐证据出口。

---

## 1. 真实演变（含曾经错过但已纠正的 8 件事）

### 1.1 旧 UI 完全没有真实 HTTP client
Phase A–D 的 21 页全部读 `src/flows/shared/mock-data.ts`。`tsc` 全绿、截图好看，
但**没有任何一个字节来自后端**。Phase E 第一步是建 `src/api/client.ts` +
`src/api/live.ts`（`useRemote`），并逐键写契约用例；`mock-data.ts` 现已删除，
`Provenance` 联合类型里的 `kind:'mock'` 与 `MockBadge` 组件一并移除
（`grep -rn "kind: 'mock'" src/` = 0，`grep -rn MockBadge src/` = 0）。

### 1.2 46 个 fnv 合成历史节点
`SphereCanvas`/`sphere` 数据源曾用 `fnv()` 运行时合成 Person/Event/Place 对象与年份。
Owner 把"合成历史知识"升格为 release gate 后，反伪造扫描加了 `SYNTH_HISTORY`
（`fnv(` / `Math.random(`）FAIL 规则：**FAIL 43 → 0**，节点全部改为后端投影行的
`node_id`+`ref_id`。`fnv` 只保留在 `SphereCanvas.tsx` 内部且只用于**布局哈希**
（角度/半径），并加了规则级豁免说明。合成历史节点数 = **0**。

### 1.3 伪造的 locator / SHA / workspace / Golden 值
Reader 曾写死 `明季北略 卷13 / p.7 / 23b828d4…6426 / OCR conf 0.9868`；
状态条曾写死 `Gate I PASS`；模型页曾写死 `ollama/qwen3:8b` 与"已发现 · 11434"；
Coverage 曾有 12×5 假矩阵与 31%/38%/45% 写死分布。这些全部删除，
改由 `FAKE_LOCATOR`/`FAKE_SHA`/`FAKE_OCR_CONF`/`FAKE_COUNT`/`HARDCODED_WORKSPACE`/
`DEFAULT_ZERO_FALLBACK` 六条 FAIL 规则守门。

### 1.4 Evidence ID 曾是 `ev:` / `claim:` 等伪主键（GAP-E25）
读侧把引用拼成 `ev:<claim>`、`claim:<claim>`、`ev-mention:<id>`、`ev-tl:<id>`。
它们不是任何行的主键：真实工作区上量到 **3/3 条主张的证据深链 404**，
Inspector 的"有出处"是假的。修法：`hcis/api/views.py` 增加
`attested_evidence_id()`（要么是真实 `Evidence.id`，要么显式 `null`），
并新增 Level B 只读 `GET /api/evidence/{evidence_id}`。
同时**改掉了一条奖励造 id 的旧断言**（`test_end_to_end_pipeline.py` 原来把
"evidence_id 非空"当通过条件），换成"mention_id 唯一 + evidence_id 为 null 或真实可解析"。

### 1.5 FactCandidate → Evidence 曾断链，而我一度把它归因为"数据状态"
真实工作区上 fact→evidence 为空。我最初报告为"这批数据本来就没建证据"。
**这是错的**：根因是 `upsert.ensure_row` 的 insert-if-absent 语义 + 确定性主键碰撞 ——
派生行在还没有该列时就被建出来，后续阶段永远写不进去。修在
`hcis/services/epistemics.py`（`_attach_missing_fact`）等三处，并补回归测试。
归因更正记录在 `UI_CONTRACT_GAP_REPORT.md` 的"2026-10-08 追加"§B。

### 1.6 批 1 的浏览器 19/19 曾因 CORS + 诚实空态而假绿（本批最重要的一次自我纠正）
`src/api/client.ts` 的 `BASE` 默认是绝对地址 `http://127.0.0.1:8765`，
而后端 CORS 只允许 5173。批 1 走查从 `http://127.0.0.1:4180` 打开页面 ⇒
每个请求都是跨源、被浏览器拦掉；而 Phase D 的设计**诚实地**把失败渲染成"未接入/未记录"，
于是逐屏检查（只看 HTTP 200 + 有可见文字）照样全绿，DOM 里的"真实 id"其实来自 URL 面包屑。
这条证据在跨源维度上作废。修法与验证：
* `BASE` 改为同源相对路径（`new URL(path, window.location.origin)`），构建期 `VITE_HCIS_API` 可覆盖；
* `vite.config.ts` 加 `/api|/model-control|/models|/health` 代理；桌面 exe 由后端同进程托管 `dist`；
* 走查判据加上 `console` 错误计数（CORS 提示只出现在 console，不在 pageerror 里）。
重测：同源真后端 **19 屏 / 0 失败 / 0 console 错误**，DOM 字符数从空库的 ~900
涨到真库的 1,193–10,408（数据真进来了）。

### 1.7 PyInstaller 曾没真把可选路由打进包
`HCIS.spec` 里 `collect_submodules("hcis")` 只看**它自己进程的 sys.path**，
`Analysis(pathex=...)` 对它无效 ⇒ 收到 **0 个** hcis 子模块。所有用
`importlib.import_module("hcis.api.routes.xxx")` 按字符串挂载的可选路由
（model_control / acquisition / models / external / gates）静默缺席，
而构建报"成功"。exe 起来后 `/api/system/modules` 全报 `ModuleNotFoundError`。
修法：spec 里先 `sys.path.insert(0, BACKEND)`，再收集，再**断言必需子模块在场**，
缺就 `SystemExit` 让构建失败。实测：修复前 `gates mounted:false`、`/api/gates` 404；
修复后收集到 124 个子模块、`/api/gates` 200。

### 1.8 反伪造扫描器自身出现过 1↔17 的摆动
`ENDPOINT_LITERAL` 最初"见字面量就 WARN"。我改成"对着 `client.ts` 核验"时用了
**前两段前缀匹配**，于是 16 条标签"全部核验通过"—— 其中
`GET /api/research/questions/{id}` 是被 `/api/research/hypotheses/{id}/evidence`
顶过去的（假绿）。改成段集相等后又因为把绝对路径开头的空段当通配，
16 条全判"不可核验"（假红）。修法：加 `scripts/calibrate_anti_fabrication_scan.py`
做**双侧校准**（每条规则都要能抓到坏例、不误伤好例；核验器要能判错方向），
59 项检查全过；随后又用校准抓到"一行里两个端点只核验第一个"的漏检。
另外登记键从 `规则|文件:行号` 改为 `规则|文件`（行号键会在任何一次代码移动后
集体失效，制造噪声），同时保留 19 条基线条目不合并、不删除。

### 1.9 还纠正过的量具错误（一并留痕）
* 按名解析引用时漏了 `hypotheses` 表 ⇒ 把真实假说 id 报成 unresolved。
* 走查禁词表里有 `[mock]`，而页脚说明文字本身含该词 ⇒ 自己把自己判红。
* 把真实端点值（`/api/entities` 的 `total=3051`）当"写死计数"误报。
* `coverage_summary` 一致性检查原先靠"未知 scope 回落全库"取全量 ——
  回落修掉后该检查会假红，已改为对各已知 scope 求和比对。
* 类型检查命令 `tsc --noEmit -p tsconfig.json` 在本工程是**空转**
  （该 config 是 `files: []` + references），一度给出假绿"TSC=0"；
  改用 `tsc -b --force` 后立即暴露出一个未定义标识符（`src()`）。
* `phase_e_serve.mjs` 里 `await fs.stat`（回调 API）让所有静态资源回落到 index.html。
* 5173 端口被一个陈旧的非原型服务占住 ⇒ 第一次 smoke 其实测的是**别的 app**；
  现在走查前断言页面身份，并改用 4180 同源代理。

---

## 2. 本批新增的能力（都是"读数"，不是新功能）

| 端点 | 级别 | 作用 | 关键判据 |
|---|---|---|---|
| `GET /api/gates` | Level B 只读 | runtime / research_corpus / delivery 三类门禁严格分离 | workspace 不一致时旧 real-run PASS **不继承**（实测 `NOT_MEASURED`，reason 里带两个 id）；delivery 恒 `scope=delivery_build` 且 `applies_to_current_workspace=false` |
| `GET /api/storage/identity` | Level B 只读 | 配置指针 / workspace.json / 库内 `hcis_meta.workspace_id` 三方核验 | 四态 `MEASURED_MATCH / MEASURED_MISMATCH / PARTIALLY_MEASURED / NOT_MEASURED`；没量满时 `consistent=null`；runtime 投影**不计数**（否则 2/3 会看起来像 3/3） |
| `GET /api/sources/versions/{id}/content` | Level B 只读 | 原件字节出口 | 只接受 SourceVersion 主键；服务器内解析 `immutable_path` → resolve → 史料库边界；`ETag=sha256`、真 206/416、`If-None-Match`→304；`LOCAL_ONLY` 只服务回环；越界 403 且**不回显任何本机路径** |
| `GET /api/coverage/{cell_id}/evidence` | Level B 只读 | 一格的等级理由 + 逐证据成员 | 成员由 `CoverageEngine._claim_cell/_observation_cell` **同一套分桶函数**算回（不按计数猜对象）；响应带 `consistency.in_sync` 与 `drift`，对不上就显名 |
| `/api/coverage` 行为修正 | Level B | 未知 scope 不再回落全库 | 实测旧行为 395→790；现在 `total=0` + `fallback_applied=false` + `known_scopes` |
| `reader.page_image` 形状 | Level B | 去掉 `path`（本机绝对路径泄漏），改给同源 `content_url` + sha + mime + privacy | 走查与测试都断言 `path` 字段不存在 |

---

## 3. 度量（本次运行）

* 反伪造门禁：`scanned=16 files`，**FAIL=0**，**WARN=1**（已登记处置），
  端点标签 **17** 条经 `client.ts` 段集核验；基线 19 条 WARN 全部有处置
  （16 条现为"标签已核验"、1 条现存 WARN 有登记、2 条随伪造表/词表删除）。
  → `reports/phase_e_anti_fabrication_final.json`，退出码 0。
* 扫描器自身校准：**59/59**。
* 契约用例：**73 例 / 0 失败 / 5 警告**（警告=后端多给了未声明的键）。
  → `reports/phase_e_contract_tests.json`。
* Phase E 集成测试（8 个文件）：**98 passed / 1 skipped**（唯一 skip 是 Windows
  无特权建符号链接；改由 `_inside_vault` 的"解析后越界"用例覆盖同一分支）。
* 真后端浏览器走查：**19 屏 / 0 失败**，`console`+`pageerror`=0，
  2 条按设计拒读的 403 记为 `expected_refusals`（不是悄悄忽略）。
* 反查诚实性：`LOCATOR_REVERSE_TRACE=PASS`（12 条主张走通、0 断点、char 区间两端一致）；
  `PIXEL_REGION_TRACE=DATA_PRESENT_BUT_NOT_ON_ANY_CLAIM_LOCUS`
  （普查 10 版本 / 5,207 个 locus，**3 个带真实 OCR 框，0 个挂在主张上**）。
  → `reports/phase_e_reverse_trace.json`。
* 原件字节：真工作区实测 **200 / 8,109,994 字节**，
  吐出字节的 sha256 == 库里记录的 sha256；副本工作区按设计 **403 OUTSIDE_SOURCE_VAULT**。
  → `reports/phase_e_source_content_probe.json`。
* 门禁：`/api/gates` 三组 counts 实测
  `runtime {SUCCEEDED 3, DEGRADED 2, NOT_MEASURED 1}`、
  `research_corpus {SUCCEEDED 6, NOT_MEASURED 1}`、
  `delivery {SUCCEEDED 4}`（真数据工作区）；exe 空工作区则是
  `语料门禁 0/7` 且 `交付状态未加载`。
* 工作区身份：本实例实测 **2 / 3 已量测**（配置指针在 env 覆盖下不存在），
  `consistent=null`，UI 显示 PARTIALLY_MEASURED（不画绿）。
* Gap 台账：45 条逐条处置，**11 项机械复查全部可重现**；
  12 FIXED / 10 PARTIALLY_FIXED / 19 NOT_IMPLEMENTED / 3 BLOCKED_CONTRACT / 1 BLOCKED_EXTERNAL。
  **没有删除任何一条 Gap**（修好的保留并写 `fixed_by`）。
* Code Lock：`verify_code_lock.py` → `{"status":"PASS","errors":[]}`，15 个 Level-A 文件未改。
* 桌面 exe：`D:\Project\历史知识库\desktop\dist\HCIS\HCIS.exe`（onedir 259MB），
  独立工作区 + 动态端口 + 同源托管 + 穿越拒读；浏览器验收 12/12（空库）与 15/15（真库同源）。
* 整树复制：25,744 文件 / 3,163 目录 / 2,146,719,553 字节，逐文件 sha256 全量比对
  `COPY_IDENTICAL`（0 差异）。

---

## 4. 仍然没有做到的（不粉饰）

| 项 | 状态 | 为什么 |
|---|---|---|
| 12 个 Coverage 维度落库（GAP-E3） | BLOCKED_CONTRACT | 需要改 `domain/models.py` / 枚举 = Level A |
| Job 起止时间与产物清单（GAP-E22 / G-J1） | BLOCKED_CONTRACT | 同上；UI 只能显示未记录 |
| `hypothesis_type` 落库（GAP-E23 / G-H2） | BLOCKED_CONTRACT | 同上；UI 不得显示假说类型 |
| cell 自证 calculation_id / rule_version / computed_at（GAP-E14 / G-CV1） | PARTIALLY_FIXED → DEFERRED_RC1 | 成员与等级理由已可自证；外键列属 Level A |
| 地名几何 / 历史地图（GAP-E15 / G-M1） | BLOCKED_EXTERNAL | 需要 WHG/CHGIS 一类外部底图与授权；内部 gazetteer 实测 records=4 且 `pool_origin=DEMO_SEED_ONLY` |
| 观测序列按 place/时间过滤（GAP-E19 / G-T2） | NOT_IMPLEMENTED | 实测过滤参数被**静默忽略**（66/66/66），比"不支持"更危险，已登记 |
| 未知 variant group 返回 200+null（GAP-E21） | NOT_IMPLEMENTED | 应 404；Level B 一行可修，本批未动 |
| acquisition/evidence 候选删行 500（GAP-E20） | NOT_IMPLEMENTED | `acquisition.py:335` 无 None 分支 |
| Run diff 只有 POST（GAP-E12）、Golden 单次明细（GAP-E13）、假说列表（GAP-E11） | NOT_IMPLEMENTED / PARTIALLY_FIXED | 均为 Level B 可做，本批按"不扩功能"未做 |
| `/api/graph` 无 limit/分页（GAP-E26） | PARTIALLY_FIXED | 作用域子图可用；全库快照实测 53,217,124 字节 |
| 逐页光栅化（把 OCR 框叠到像素上） | 未做 | 底页像素尺寸没有出口；有框也只做数据列出，不猜比例 |
| exe 内的 OCR 能力 | 未打包 | paddle/paddleocr/cv2 约 500MB 且带 GPU DLL，排除后界面显式报 UNAVAILABLE |
| philology 路由长期 mounted:false（F-2） | NOT_IMPLEMENTED | 要么补文件要么摘掉，别让它长期"已知失败" |

---

## 5. 交付物清单（本批）

后端：`hcis/api/routes/gates.py`、`hcis/storage/identity.py`、
`hcis/api/routes/storage.py`（+identity）、`hcis/api/routes/sources.py`（+content、page_image 去路径）、
`hcis/api/routes/research.py`（coverage 不回落 + cell evidence）、`hcis/services/coverage.py`（cell_members）、
`hcis/main.py`（gates 注册）。

测试：`test_phase_e_gates_endpoint.py`(17)、`test_phase_e_workspace_identity.py`(15)、
`test_phase_e_source_content.py`(27+1 skip)、`test_phase_e_locator_honesty.py`(4)、
`test_phase_e_coverage_provenance.py`(9)。

前端：`src/api/client.ts`（同源 BASE、gates/identity/cell-evidence 类型与方法、
`regionsOf`/`precisionOf`、删 `bboxOf`）、`src/api/live.ts`、
`src/components/histora/primitives.tsx`（StatusStrip 接 /api/gates、删 MockBadge）、
`src/flows/shared/types.ts`（删 mock 态）、`src/flows/shared/gaps.ts`（G-R1/G-G1/G-H1 文案改为当前事实）、
`src/flows/sphere/SphereHome.tsx`、`src/flows/tools/ToolPages.tsx`、`src/flows/reader/Reader.tsx`、
`src/flows/views/Views.tsx`、`src/flows/tools/Pages.tsx`、`vite.config.ts`。

量具与报告：`scripts/ui_anti_fabrication_scan.py`、`scripts/anti_fabrication_dispositions.json`、
`scripts/calibrate_anti_fabrication_scan.py`、`scripts/phase_e_gap_status.py`、
`scripts/phase_e_reverse_trace.py`、`scripts/phase_e_content_probe.py`、
`scripts/phase_e_serve_temp_workspace.py`、`scripts/verify_copy_identity.py`、
`tools/phase_e_sweep.mjs`、`tools/identity_probe.mjs`、`tools/reader_bytes_probe.mjs`、
`tools/reverse_trace_probe.mjs`、`tools/exe_ui_verify.mjs`；
`CURRENT_GAP_STATUS.json`、`VISUAL_GOLDEN_DIFF.md`、`reports/phase_e_*.json`。

桌面：`desktop/hcis_desktop.py`、`desktop/HCIS.spec`、`desktop/README.md`、
`desktop/verify_exe_ui.mjs`、`desktop/strip_probe.mjs`、`.gitignore`。
