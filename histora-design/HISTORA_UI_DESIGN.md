# Histora 交互界面设计 — Research Workspace

对象系统：HCIS / 史鉴（Historical Causal Intelligence System）
输入依据：`HCIS 完整系统架构说明`（附件）+ **实机抓取的真实后端响应**（`tools/api-capture/`，81 条，全部 200）
后端：`127.0.0.1:8765`，工作区 `.runtime/real_workspace/歷史知識庫 工作區`，DB 45,383,680 B，schema 0002，app 0.2.0

> 本文档只做架构说明允许 UI 做的事：信息架构呈现、页面布局、交互逻辑、Linked Views、
> Knowledge Sphere、数据可视化、视觉语言、动效、组件系统。
> 不重新设计研究逻辑，不新增字段，不显示后端不存在的研究结果。

---

## 0. 诊断：现有 UI 为什么不合格

现有 `hcis/frontend` 有 25 个页面、14 个一级导航项，全部按**存储单元**排列：
史料库 / 数据集 / 处理任务 / 人物与实体 / 事件 / Claims / 冲突与异文 / 时间线 / 图谱 / 研究 / 审计 / 设置。

这是数据库 schema 的目录化，不是研究过程的界面。三个结构性问题：

1. **导航是表清单，不是研究对象。** 用户想的是"我在回答这个问题，什么证据与它有关"，
   界面给他的是"这里有 13 张表，请自己 join"。
2. **图谱是被隔离的一个页面，不是导航器。** `Graph.tsx` 用写死的 `scope=event:EVT-001`
   （后端无此 id），静态 SVG 无旋转/缩放/筛选，点了也不带动其他视图——
   与架构说明 §43 要求的"全局研究导航器 + Linked Views"正好相反。
3. **认识论分层只存在于文案里，不存在于版式里。** Claim ≠ Fact、Observation ≠ Interpretation
   靠一块 banner 文字声明（`ClaimDetail` 的 banner 是真的），但两个页面长得一样，
   所以层级在视觉上是平的——用户扫描时读不出来。

同时必须承认已经做对的部分，新设计直接继承而不是推翻：
`--paper/--ink/--orig/--derived/--accent(档案红)` 的纸质学术基调、原文用宋体/派生用无衬线+等宽的
**字体即层级**约定、`Sources.tsx:200` 与 `Audit.tsx:166` 主动拒绝伪造证据预览的两处判断。

---

## 1. 设计命题：**问题即世界，视图即投影，纸与宙**

一句话：**用户不是在浏览一个历史数据库，而是进入一个以研究问题为中心的、
可按认识论层级读出深度的历史知识空间。**

三条组织原则，每条都能追溯到架构说明的条款：

### 1.1 一级对象是 Research Question，不是页面（§41）

进入系统 = 进入一个问题。实测真值（`/api/research/questions`）：

```
question: 崇禎二年京師戒嚴期間，後金／農民軍兵力數字在不同來源間为何不一致？
status:   OPEN
scope:    {"time":"崇禎二年","place":"京師/開封","entities":["袁崇焕","毛文龙"]}
```

问题的 10 个投影（Hypotheses / Evidence / Timeline / Geography / Entities /
Causal / Datasets / Coverage / Sources / Runs）全部是**同一对象的视图**，
用同一个 `scope` 驱动。导航栏因此从 14 项压成 3 层（见 §2）。

### 1.2 知识球是导航器，且它的位置编码必须是数据（§42/§43/§55）

"像一个知识球"不能是装饰性星图。本设计给球一个**可被反证的坐标系**：

| 视觉通道 | 数据源（已实测存在） | 规则 |
|---|---|---|
| **纬度（极轴 = 年代轴）** | `HistoricalDate.normalized_start`（`/api/timeline`、observation `time`、reader `dates`） | 把时间当成球的自转轴：一个年代切面横切球体，转到哪个年代，哪一层就亮 |
| **经度** | 已解析 place（`place` / `locations`）经 `Historical Place Resolver` 的分组 | **解析不出地点的节点，一律落在标注为 `未定位` 的那条经线上**，不猜坐标（§14） |
| **节点半径** | `independent_cluster_count`（`/api/fact_candidates`、`coverage.source_count_independent`） | 半径只由**独立簇数**驱动 |
| **外光环 halo** | `raw_source_count` / `source_count_raw` | 光环=原始条数。**球心小、光环大 = 互相抄录造成的证据通胀**，把 §8「8 条证据只有 3 个独立来源簇」变成可以直接看见的几何差 |
| **色相** | `FactStatus` / `ClaimEpistemicStatus` / `RelationStatus` 枚举（`core/enums.py`，Level-A） | 6 档离散色，禁止插值渐变——不确定性必须是**读出来的**，不是渲染出来的 |
| **边的类型** | 图中真实存在的 17 种 relation（实测）：`SUPPORTS_CLAIM` `MENTIONS` `HAS_ALIAS` `ATTESTED_AT` `ASSERTED_AT` `MEASURED_AT` `OBSERVED_AT_PLACE` `LOCATED_IN_VERSION` `DERIVED_FROM_VERSION` `SOURCED_FROM_VERSION` `VERSION_OF` `GENEALOGY_POSSIBLY_DEPENDS_ON` `DEPENDENCY_*` … | 支持=亮实线；反证=虚线；谱系=带方向点线；结构别名=发丝线（默认可隐藏）；依赖边=仅 X 光模式 |
| **亮度** | `confidence`（实测 OCR 0.98391785、evidence 0.45、variant 0.87） | 低置信 = 暗，不做模糊美化 |

球可旋转 / 缩放 / 按维度隐藏 / 按年代切面切片 / 选节点。点中一个节点，其他视图同步（§1.3）。

### 1.3 Linked Views = 一条 focus 总线

所有视图订阅同一个 `focus` 对象：

```ts
type Focus = {
  kind: 'claim'|'entity'|'event'|'source_version'|'observation'|'fact'|'conflict'|'place'|'time';
  id: string;
  time_range?: [string|null, string|null];   // normalized_start/end
  location_id?: string;                       // 可回到 SourceLocation
  source_version_id?: string;
}
```

球的任何选择都会广播；纸面、时间轴、地名单、证据栏、因果图全部响应。
反过来任何视图里选中对象，球把它转到视野中心。这是"同一个世界的不同视图"唯一的技术含义。

### 1.4 认识论阶梯常驻：**「阶」gutter**（§3）

左侧一条像行号一样的 8 级阶梯，任何研究对象出现时都标出它在哪一级：

```
Raw Source ▸ Source Claim ▸ Observation ▸ Fact Judgment ▸
Interpretation ▸ Causal Judgment ▸ Behavioral/Psychological ▸ Counterfactual
```

越往下推理成分越多，界面同时把"这一级的默认不确定度提示"打开。
这条 gutter 让 §3 从一句话变成版式约束：**Claim 页和 Fact 页不可能长得一样，因为 gutter 亮在不同格**。

### 1.5 视觉语言：**纸（见证）与 宙（结构）**

架构说明 §55 要的克制/精密/深度/空间感，来自一个二元表面系统，而不是霓虹：

- **纸面 surfaces**（浅 `--paper`，原文宋体）= *见证层*。影印、OCR、转录、引文、校勘、
  裁定理由。凡是 raw 或 witness 的东西只在纸上出现。
- **宙面 surfaces**（深墨 `--void`，等宽标注）= *派生结构层*。知识球、因果图、时间轴、
  覆盖矩阵、谱系图。凡是 derived 的东西在宙中。

这条规则直接把 §33「RAW immutable / DERIVED rebuildable」画成了视觉分区：
**你看到的东西在哪个表面上，就告诉你它属于哪一层认识论。** 科技感来自
hairline 网格、真实数字、密度对齐、宙面的多层景深与惯性旋转——不来自发光边框。

### 1.6 Evidence First 做成结构，不做成约定（§44）

右侧常驻 **证据轨（Evidence Rail）**：无论当前在看什么，它显示
`当前对象 → Claim/Observation → Evidence → SourceVersion → SourceLocation` 的链条，
最后一级一键到纸面并高亮 bbox。≤2 次点击回到原始证据 = 轨道永远在，不需要去找。

实测支撑：`/api/claims/{id}` 返回 `source.exact / source.version_id / source.sha256 /
location{id,block_id,char_start,char_end,quote} / layer_provenance / evidence[]`，链条完整。

---

### 1.7 混合规则：常驻工作区 + 就地锚定卡（效果图第五轮定稿）

前四轮结论：五版密排方案被否（一屏 10+ 信息组、满屏边框、9px 等宽墙）；减法三版中
A（常驻右栏）与 B（暗色）经比对**右侧信息栏是同一份 DOM**，属换肤而非方向差异。
真正的差别轴是**信息什么时候出现**，因此定稿为两条并存、各司其职：

| 机制 | 来源 | 职责 | 何时出现 |
|---|---|---|---|
| **常驻工作区**（右栏 452px） | A | 当前工作对象：原文、层级、证据链、raw→independent | 一直在；用于反复比较与回看 |
| **就地锚定卡**（296px） | B2 | 被点节点的**身份确认**：它是什么、在第几级、置信、在空间何处 | 仅点击节点时；带引线连到节点 |

规则：锚定卡**不复制**右栏内容，只给 4 行（层级 / 标签 / 状态·置信 / 「在右栏展开」）。
点「在右栏展开」→ 卡片消失、右栏接管该对象（转为可比较的常驻态）。
选中节点时其余节点降到 alpha 0.30–0.52，**不清空**——否则失去"我在空间哪里"的参照，
退化成黑底弹窗（B2 第一版就犯了这个错，已改）。

未选中时屏上约 18 项；选中瞬间约 22 项；比较态回到 18 项。没有第三层浮层。

---

## 2. 信息架构（三层）

```
L1 世界 World          问题列表 + 每问的覆盖/缺口摘要 + 工作区状态（存储诚实门）
   │                   入口路由 /
   └─ L2 投影 Projection      针对一个问题的 7 个视图（同一 scope）
        │                      /q/:qid/<view>
        └─ L3 物证 Object      单对象详情 + 证据轨 + 纸面定位
                               /claim/:id  /fact/:id  /entity/:id
                               /reader/:versionId?loc=…&box=…
```

L2 的 7 个投影（取代现在的 14 个导航项）：

| 投影 | 表面 | 真实数据源 | 说明 |
|---|---|---|---|
| **场 Field** | 宙 | `/api/graph` + `/api/research/questions/{id}` | 知识球，默认视图，也是导航器本体 |
| **证 Evidence** | 纸 | `/api/claims` `/api/fact_candidates` `/api/conflicts` | 按独立簇排序的证-反证并列 |
| **时 Time** | 宙 | `/api/timeline?from&to&place` | 年代轴 + 原始历法优先显示 + 未解析时间显式入账 |
| **地 Geo** | 宙 | place / locations / 解析状态 | **定位登记册**（不是假地图，见 §5.3） |
| **文 Text** | 纸 | `/api/sources/{v}/reader`（含 bbox） | 古籍研究阅读器 |
| **因 Causal** | 宙 | `/api/graph` relation 子集 + `/api/genealogy/{scope}` | 观察/假设/支持/推测四类边分开 |
| **缺 Gap** | 宙 | `/api/coverage` `/api/gaps` `/api/acquisition/*` | 缺口→采集→入库→复现闭环 |
| **复 Repro** | 纸+宙 | `/api/research/runs` `/api/research/runs/diff` `/api/audit` `/api/derived/status` | 可复现与溯源 |

顶部永远有：问题选择器 · 时间窗 · 地点 · 覆盖档 · focus 面包屑。
左侧永远有：阶 gutter。右侧永远有：证据轨。

---

## 3. Canonical Flows（5 条，21 屏）

### F1 问题 → 证据 → 影印行（旗舰，证明 ≤2 击可回溯）

| 屏 | 名称 | 主操作 | 关键组件 | 真实数据 |
|---|---|---|---|---|
| S1 | 世界列表 / 进入问题 | 选问题或新建 | 问题卡 + 覆盖摘要 + 存储状态条 | `/api/research/questions` `/api/storage/status` `/api/system/modules` |
| S2 | 知识球（场） | 旋转/切年代/按 status 筛 | Sphere canvas + 维度开关 | `/api/graph?scope=`（实测 28,777 节点 / 64,225 边） |
| S3 | 节点档案（选中一条 Claim） | 看它在阶梯第几级 + 支持/反证 | 阶 gutter + 证据轨 + `banner` | `/api/claims/{id}`（真 banner 文案、evidence type=SUPPORTS conf=0.45） |
| S4 | 证据 → 版本 → 位置 | 一键到纸面 | 定位链 + sha256 + privacy | `source.exact/sha256`, `location.block_id/char_start/quote` |
| S5 | 纸面定位 | 看原文那一行 + OCR 置信 | 影印几何 + OCR 行 + 层 provenance | `locations[].locator.ocr_boxes[].bbox/confidence`、`layers[].generated_by` |

终态：✅ 停在原图 bbox 高亮且 URL 可分享（`?loc=&box=`）；
❌ 版本无 OCR 层（`layer_types_available: []`）→ 显示"此版本仅扫描件，未 OCR"，不显示空文本框；
↪ 中途离开：focus 存进历史，回问题页时球自动转回原位。

### F2 独立性与互相抄录（§8 的核心主张）

S1 通胀读数：对一条事实比较 `raw_source_count` vs `independent_cluster_count`（实测 9 raw / 2 簇）
S2 谱系图：`/api/genealogy/{scope}` 的 clusters + edges（`POSSIBLY_DEPENDS_ON`, status POSSIBLE）
S3 冲突并置：`/api/conflicts/{id}` members（claim/observation 两类同列，实测某 topic member_count=96）+ `/api/variants` readings
S4 裁定：`POST /api/adjudications`，锁级 `SOFT/HARD`，理由必填，`evidence_ref_ids` 真引用

终态：✅ DISPUTED 可以永久存在（系统不强迫统一，§18）；
❌ 谱系 `status: NOT_ANALYZED` → 显示"未分析"而非 0 簇；
↪ 裁定不写理由 → 阻止提交（理由即研究记录）。

### F3 缺口 → 采集 → 复现（§22/§50/§31）

S1 覆盖矩阵：`/api/coverage`（实测 367 格，全 VERY_LOW，rule 文案原文
"coverage counts independent clusters; many copied sources are not abundant evidence"）→ `SourceGap`
S2 检索计划：`/api/acquisition/gap-search` intents（CONFIRMING/CONTRADICTING/INDEPENDENT，防确认偏倚）
S3 权限判定：`/api/acquisition/rights/{id}` → 5 种 AcquisitionMode，
   遇登录/CAPTCHA/Paywall 一律 `DISCOVERY_ONLY`，界面明写"只发现，不下载"
S4 入库与派生：`/api/acquisition/import` → `POST /api/derived/reset`（实测返回 `vault_bytes_present` 与 `counts_after`，原始层永不被覆盖）
S5 复现对比：`POST /api/research/runs` + `/api/research/runs/diff`
   实测两个真 run：query `崇禎二年京師戒嚴的兵力記載`，`evidence_set_hash 07cb564a…`，
   `routing_policy_version: NO_POLICY`（照实显示，不美化）

终态：✅ 回答"为什么结论变了"；❌ provider `BLOCKED_EXTERNAL`（实测 loc_us/smithsonian 等 403）如实标灰并给 landing_url；↪ 预算超限 → `BLOCKED_BUDGET_POLICY` 停在计划页。

### F4 纸面阅读器（§45，含真实 bbox 双向锚定）

S1 版本选择：`SourceVersion` 而非"一本书"（刻本/影印/点校/转录分开，§7）
S2 双面视图：左影印几何 / 右 OCR 行；点文字 → bbox 高亮（§10 硬要求，数据已实测存在）
S3 层切换：`ORIGINAL_IMAGE / TRANSCRIPTION / OCR / NORMALIZED_TEXT / TRANSLATION / MODERN_LANGUAGE_EXPLANATION`
   + `parent_layer_id` 链（`/api/sources/layers/{id}/trace` 返回 `chain/is_derived/original_layer`）
S4 校勘与异文：`/api/variants` readings（`detection_method: segment_alignment_char_diff_v1`）
   + OCR Correction ≠ Textual Variant（§11）分栏并列

终态：✅ 任一 Claim 都能反打原文高亮；
❌ `page_image.note` 已声明"页面光栅化由 parser/OCR adapter 完成"，且后端无 `/vault` 静态路由 →
  **界面画真实 bbox 几何 + 明示"原图未经 HTTP 提供"**，绝不放假扫描图占位；
↪ 竖排右起未重排（见 KNOWN_LIMITATIONS）→ 保留 `piece_index` 原序并标注，不假装已排好。

### F5 结构化观测与换算拒绝（§16/§15）

S1 数据集：`/api/datasets/{v}` sheets/headers/inferred_mapping（列角色带 confidence）
S2 观测表：`/api/datasets/{v}/observations`，66 条 WDI 全 `ESTIMATE`（分类器如实判定，不冒充 DIRECT）
S3 单元格回溯：`/api/datasets/observations/{id}/cell` → sheet/row/column/cell
S4 换算：`conversion_status`，`UNIT_RULE_ABSENT` / `TIME_OUT_OF_SCOPE` → 显示"无换算规则"，**不显示编造的换算值**

---

## 4. 数据契约核对（设计用到的每个字段都有实测响应）

抓取全在 `tools/api-capture/`（81 个文件，80 个 200）。本节列每条界面断言对应的真实来源。

| 界面元素 | 字段（实测） | 来源文件 |
|---|---|---|
| 球规模 | `node_count 28777` `edge_count 64225` `truth_counts{claims 2742, entities 3051, observations 66, fact_candidates 1128, source_relations 36, dependency_edges 39755}` | `graph_global.json` |
| 投影引擎 | `projection_engine networkx` `snapshot_status BUILT_ON_DEMAND` `derived_only true` | 同上 |
| 通胀对比 | `raw_source_count 9` / `independent_cluster_count 2` | `reader_*.json` genealogy |
| 覆盖等级 | 367 格全 `VERY_LOW`；`coverage_level` 枚举含 `UNKNOWN` | `coverage.json` |
| OCR 行 | `content 為宗人府儀賔賜誥命冠服等件甲午命建` `confidence 0.98391785` `generated_by paddleocr@…3.7.0,paddlepaddle==3.1.1` | `reader_0.json` |
| bbox | `ocr_boxes[].bbox [1775,385,1996,541]` `confidence 0.99943` `source_pdf_page 1` | 同上 |
| 原始历法 | `original_time 萬曆三十四年丙午三月` → `1606-02-07…1607-01-26`；`unresolved_dropped 70` | `timeline_from1627_to1644.json` |
| Claim banner | 「这是「某来源的主张」，不是自动认定的历史事实」 | `claim_detail.json` |
| 派生层状态 | `fts record_count 5162 stale null (fts table absent)`；`graph 64225 built_at 2026-10-06T03:28:36 upstream_version 356d8f79e578` | `derived_status.json` |
| 审计 | 54 事件，`action SOURCE_GENEALOGY_CANDIDATE` `actor SYSTEM` | `audit.json` |
| 采集源 | `provider_count 7` `registry_version 1.1` `blocked_external[…]` | `acq_providers.json` |

### 4.1 界面必须显示的"未量测/未分析"态（不许显示为 0 或绿灯）

实测这些值真的是"缺测"而不是数值：

- `criticism.confidence 0.0` + `authenticity_status NOT_ASSESSED` + `known_biases []` → 未评估，不是"无偏差"
- `independence_status UNKNOWN`
- `graph.truth_counts` 在 fallback 快照下为 `null`
- `derived.layers[].stale = null`（fts table absent）→ 未判定，≠ 不过期
- `observations[].parsed_value = null`、`conversion_rule_id = null`
- `/api/adjudications` 的 `evidence_refs` 恒为 `[]`（真引用在 `evidence_ref_ids`）——**界面必须读 ids**
- `POST /api/jobs/run` 后端必 500（`run_pending_jobs` 不存在）→ **不做"立即运行"按钮**
- `philology` 路由未挂载（`/api/system/modules` 实测 `mounted:false`）→ 纸面校勘栏必须标"引擎未接线"，不能显示空结果假装跑过

---

## 5. 三个必须诚实的"做不了"

 senior 设计判断：这三处如果按 §42/§46/§47 的字面愿望直接画，就会造出假研究结果。

### 5.1 原图（影印页像素）

`page_image` 只给本地绝对路径 + `note: page rasterization is performed by the parser/OCR adapters`；
后端无 `/vault` 静态文件路由（实测 404），而 `vite.config.ts` 已经在代理一个不存在的 `/vault`。

→ 界面用**真实 bbox 几何**渲染"页面文字场"（可交互、可高亮、可核对置信），
并在同一块区域写明原图未经服务。已提 `CONTRACT_CHANGE_PROPOSAL.md`（只读静态路由，附迁移与测试）。

### 5.2 12 维世界模型的覆盖叠加

§5 要求 Population/Environment/…/Security 12 维 + Behavior/Psychology/Network 横向维。
实测 `/api/coverage` 的 `dimensions` 只有 `dimension/bucket/scope_key/source_types/evidence_families`，
**没有 12 维标签**。

→ 覆盖矩阵按真实可查维度做（source_types × evidence_families × time/place bucket），
12 维作为"待接维度"列在缺口页而非画成已存在。

### 5.3 地图

§14/§47 要求地图由真实 GIS/Gazetteer 驱动。本机 `MapReader/T-Res/CHGIS` 资源不可得（已记录在
KNOWN_LIMITATIONS），API 也不返回任何 lat/lng/geometry。

→ 做**定位登记册**：每条 place 显示 `place` 文本、解析状态、`place_unresolved` 计数、
定位依据（`locations`），并对"绘图"给明确拒绝态。
按 §14 原文：只能确认"陕北"就不能伪造精确红点——同理，**一个坐标都没有就不能画地图**。
地图是 `CONTRACT_CHANGE_PROPOSAL` 第二项（geometry + valid_from/valid_to + source）。

---

## 6. 组件系统（12 个原语）

| 原语 | 职责 | 表面 |
|---|---|---|
`Rung` 阶 | 8 级认识论位置指示，只读 | 纸+宙 |
`EpistemicChip` | 枚举状态显示，色相严格来自 status，不表交互 | 通用 |
`InflationBar` | raw vs independent 的几何差（球内 halo + 条内双栏） | 宙 |
`EvidenceRail` | 常驻证据链 + 一键到纸面 | 纸 |
`OrigDate` | 原始历法为主、格里历为辅、conversion_rule/confidence 附带 | 纸 |
`QuantityPair` | original_value+unit / normalized range+rule，缺规则即拒绝态 | 纸 |
`FacsimileField` | bbox 几何 + 置信热力 + 点击高亮 | 纸 |
`LayerSwitch` | TextLayerType 切换 + parent 链 trace | 纸 |
`ReadingSet` | 异文并列（OCR 校正候选 vs 真异文分栏） | 纸 |
`CoverageMatrix` | 覆盖格 + UNKNOWN 单独一档 + certainty 用簇数 | 宙 |
`SphereCanvas` | 知识球本体：自转、年代切片、维度开关、pick | 宙 |
`RelationKey` | 17 种 relation 的可视编码图例（按族分组） | 宙 |

约束：`Tag` 类原语无 onClick；交互一律走 `Tabs`/`Toggle`；异步用 `loading`；
Tooltip 必须有 Provider；空/错/载三个 slot 每屏必留（红线 §3）。

---

## 7. 动效与无障碍

动效（§55 克制）：球惯性旋转衰减 900ms；focus 变更 crossfade 180ms；
证据轨入场 120ms 位移 4px；派生重建用真实 `progress` 字段驱动，不用假进度环。
`prefers-reduced-motion` 下球停止自转、只保留操作反馈。

无障碍：状态色不作为唯一通道（同时给文字枚举，实测枚举是英文常量，界面中英并置）；
纸面原文宋体 ≥15px；宙面文字对底对比 ≥7:1（深墨 `#080b12` 配 `#e6edf6`）；
所有可点节点 `tabindex` 可达 + 可见 focus ring + 键盘方向键转球；
`aria-live` 播报 focus 变化（"已选中 Claim，认识论层级第 2 级，支持证据 1 条"）。

---

## 8. 技术选择与被拒绝的方案

**组件库：沿用仓库既有 token 体系自建原语，不接 Spark / shadcn / Ant。**
理由：§55 明确排除 Material Dashboard / 企业后台观感；Ant 会把这些拉回来；
`hcis/frontend` 已有一套被验证过的学术 token（`--paper/--ink/--orig/--derived/--accent`），
扩展它比引入第三套视觉语言更符合"演进而非重做"；知识球与 bbox 几何无论如何都要自绘。
代价：DS Coverage Notes 里"待规范化"条目会多；收益：表面系统（纸/宙）可以精确服务认识论分层。

**渲染：球与几何用 Canvas 2D 自绘，不引 three/d3/sigma。**
理由：28,777 节点必须按投影子集渲染（当前 scope 只画可得节点并标注"已截断 N 个"），
自绘可控且零新依赖；d3-force 的随机布局与 §42"位置必须由真实数据驱动"冲突。

**数据层：客户端路径全部按 `main.py` 实际挂载写死并核对。**
现有 `client.ts` 有 22 个方法与后端不符（`/api/source_versions/*` 前缀错、
`/api/models/routing` 应为 `/model-control/routing`、`/api/models/healthcheck` 后端不存在等），
本原型不复用那份路径表，逐条按 §0 引用实测通过。
