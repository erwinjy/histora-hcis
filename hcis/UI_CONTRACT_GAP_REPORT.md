# UI_CONTRACT_GAP_REPORT — 视觉需求暴露出的后端契约缺口

**为什么有这份文件**：任务规定 UI 不得改后端 Domain Model / Schema / Contract / 隐私规则 / Code Lock。
做三套概念方向时，凡是"界面要、后端没有"的字段一律**不画假数据**，改为在此登记并给出降级 UI。
每条都写了：需要什么 / 为什么 / **当前实际返回什么（含 file:line 证据）** / 建议 Contract / 影响 / 现在的 fallback UI。

优先级：**P0 = 挡住一个一级页面**；**P1 = 页面能开但表达受限**；**P2 = 打磨项**。
判定依据是清点到的真实代码，不是推测。

---

## 1. P0（不补就只能整页降级）

### G-M1 地名几何没有任何 HTTP 出口 → Historical Map 无法实现
- **需要**：`GET /api/places?query=&at_time=&scope=` 返回 `{place_id,label,geometry,geometry_source,valid_from,valid_to,confidence,licence,source}`。
- **为什么**：§11 规定地图必须完全由真实数据驱动、AI 不得创造坐标，且每个空间对象必须带
  `geometry source / valid from / valid to / confidence`。三套方向的 Map（或空间视图）都依赖它。
- **当前实际**：`hcis/backend/hcis/data/place_aliases.json` 共 31 条，字段只有
  `alias, canonical, valid_time_start, valid_time_end, context, source, confidence`（**无 lat/lng、无 geometry、无 licence**）；
  它唯一的读取者是 `services/philology.py:115`，而 `api/routes/philology.py` **文件不存在**
  （`main.py` OPTIONAL_ROUTERS 里 `philology.mounted=false`）⇒ 31 条别名没有任何 HTTP 出口。
  `PlaceResolutionService` 无任何 route 调用者；T-Res/WHG/CHGIS 适配器也无 HTTP 出口（只在
  `/api/system/modules` 的健康摘要里出现）。内部 gazetteer 实测 `records=4 / pool_origin=DEMO_SEED_ONLY`。
- **建议 Contract**：只读端点 + `ExternalCandidate(kind=PLACE)` 的 payload 提升为可查询视图；
  几何来源必须带 `geometry_source` 与 `licence`，无几何者返回 `geometry:null` 而不是猜点。
- **影响**：一级页面 Historical Map 无法承载真实数据；Sphere 的"空间"语义退化为"维度扇区"。
- **现在的 fallback UI**：A=空间面板显示降级说明卡（不画点）；B=「文字志」模式（地名词 + 时间带列表）；
  C=MAP 态整块显示"MAP 态不可用（不是渲染失败，是数据不存在）"并给替代视图按钮。

### G-C1 因果层无任何写入者与读取端点 → Causal Graph 只能是空态
- **需要**：`GET /api/causal/relations?cause=&effect=&at_time=&place=`，且每条边必须带
  `causal_type / lag / mechanism / assumptions / confidence / counterevidence_refs / status`
  （这些列**表里都有**：`domain/models_ext.py:649-660`）。
- **当前实际**：`CausalRelation / FeedbackLoop / Shock` 三表 `enabled=False`、**全仓无写入者、无 route 读取者**
  （grep 确认）；`FUTURE_HOOK_TABLES` 常量本身也没有消费者。
- **影响**：§12 要求的"Observed / Hypothesized / Supported / Speculative 四类因果边"里，
  今天只有前两类可以从 Evidence/SourceRelation 间接得到，后两类**无数据**。
- **现在的 fallback UI**：三套都画成"点线 + 未计算"，并在因果面板显示
  `机制层未计算（CausalRelation 无生产者）`；**不出现实线因果链**。

### G-S1 主观世界（认知层）无端点 → 第 4 世界在 UI 上不存在
- **需要**：`GET /api/beliefs?actor=&at_time=`、`GET /api/decisions?...`、`GET /api/information-sets?...`
  对应 `Belief / Decision / InformationSet / WorldState`（列已定义，`models_ext.py:593-646`）。
- **当前实际**：四表均 `enabled=False`，无写入者、无端点。
- **影响**：§4 的"七个世界"目前 UI 最多能诚实呈现 4 个（源/观测/重建/关系）。
- **fallback**：层开关存在但置灰并写明原因（C 的 Layer Manager 有 4/7 层置灰；A 顶栏层芯片标"未计算"）。

### G-H1/G-H3 假说的证据是裸字符串，且没有假说列表端点 → Hypothesis Workspace 无法回指证据
- **需要**：① `GET /api/research/hypotheses?research_question_id=`（现在只能从
  `GET /api/research/questions/{id}` 的 `hypotheses` 里取）；② 假说的 supporting/contradicting/missing
  返回**对象**（复用现成的 `api/views.evidence_ref`），而不是自由字符串。
- **当前实际**：`services/research.py:196-216` 把 ref 当字符串塞进 `evidence_json` 三桶，
  **无校验**，解析不到时静默返回 `[]`；`/api/research/hypotheses/{id}/evidence` 返回的
  `supporting[]` 是裸 id 列表。`api/views.py:59-81` 的 `evidence_ref`（含 source_title/locator/original_text/layer_id）
  **从未用于假说**。
- **影响**：§13 要求"支持/反证/缺失证据 + 独立来源数 + 覆盖 + 证伪条件"，其中"支持/反证"目前
  无法 1–2 击回到原文（违反 Evidence First）。
- **建议 Contract**：`evidence_json` 三桶改为 `[{ref, resolved:bool, evidence_ref:{...}}]`，
  解析失败必须显式 `resolved:false`（不得静默空）。
- **fallback**：三套的假说卡都区分三种空：`无记录 / ref 解析失败 / 未查询`；
  B 的脚注带里对解析失败者直接标"无原文回指（不可验证）"并降一档强度。

### G-CV1 Coverage 的 12 维度没有落为 cell，且筛选会回落返回全部
- **需要**：CoverageCell 支持 12 维度（或至少 `services/coverage.py:20-21` 声明的 8 维）作为可查询轴，
  并且 `GET /api/coverage` 在无匹配时返回**空**而不是全部。
- **当前实际**：cell 的 `dimensions_json` 只有 5 个键，`dimension` 取值仅 `claim|observation`，
  时间/地点被压成 `bucket="<20年桶>|<place>"` 字符串；`routes/research.py:86` 写的是
  `... or rows` ⇒ **无匹配时返回全部 cell**。
- **影响**：§6 的 Evidence Coverage 一级页面 + 三套方向共用的 CoverageMatrix 组件都拿不到真实矩阵；
  更危险的是"筛选没命中"会被 UI 误读成"数据很多"。
- **建议 Contract**：`GET /api/coverage?scope_key=&dimension=&bucket=&level=`，无匹配返回 `cells:[]` + `matched:0`；
  维度轴用现有 `DIMENSIONS` 常量。
- **fallback**：概念图里的矩阵全部标 MOCK，并在诚实带里写明"当前后端只有 claim/observation 两类维度"；
  UI 规范里规定：**任何筛选结果为空必须显示 `matched:0`，禁止回落到全量**。

---

### G-R1 影印页图像没有 HTTP 出口 → 古籍阅读器的 ORIGINAL_IMAGE 层拿不到像素
- **需要什么**：`GET /api/sources/{source_version_id}/page?page=N`（或任何静态挂载）返回**字节流**，
  并带 `content-type` / `ETag(=sha256)` / `Accept-Ranges`；PDF 需给出光栅化后的页图或 range 可寻址的 PDF。
- **当前实际**：`GET /api/sources/{id}/reader` 的 `page_image` 返回
  `{"kind":"image","path":"<immutable_path>","page":N}`（`routes/sources.py:242-249`）——一个**服务器本地绝对路径**；
  全仓 `grep -rn "StaticFiles\|mount(" hcis/` 无任何命中，即没有静态挂载，也没有任何按 sha 取字节的端点。
  浏览器无法把 `D:\...` 渲染成图像。
- **影响**：设计简报要求的"五层物理隔离"里，第 1 层（原页影像）在任何前端都只能是占位框；
  三套方向的影印栏、C 方向的 bbox 版面叠加、"1–2 击看到底稿"这条硬要求，全部落不到像素。
- **建议 Contract**：只读取，不改写；路径必须由 `immutable_path` 反查 `SourceVersion` 得到，
  **禁止接受调用方传入的任意路径**（防目录穿越）；`LOCAL_ONLY` 分级仍可本地渲染，
  但响应头需回显 `privacy_class`，且不得因取图而绕过隐私判定。
- **fallback（本轮 UI 已按此实现）**：影印栏显示"底稿图像需 HTTP 出口（G-R1）"的降级态 +
  文本层照常可用 + locator/`sha256` 完整可见，**不用假图或网图填充**。

---

## 2. P1（页面能开，但表达受限）

| 编号 | 需要什么 | 当前实际（证据） | 影响 / 现在的 fallback |
|---|---|---|---|
| G-T1 | Timeline 支持 13–15 世纪及任意年；地点按层级匹配 | `routes/search.py:218-221` 取年正则 `(1[0-2]\d{2}|16\d{2}|17\d{2})`，**13–15 世纪整体取不出**；`place` 是精确字符串匹配（`search.py:50-52`）；失败条目进 `unresolved_dropped` 后丢弃 | 时间轴空档会被误读为"无事发生"。UI 必须常驻显示 `unresolved_dropped=n` 并在空档处标注"取年失败"，不得把空档画成"无事件" |
| G-T2 | 观测序列可按 place/时间/跨版本查询 | `/api/datasets/{sv}/observations` 只支持 `variable/observation_type/page/size`；**无 place、无时间区间、无跨版本**；唯一按年聚合是 `/api/memory` 的 LONG_CYCLE `points`（上限 60） | Timeline 的"连续变量轨道"只能逐版本拉再前端合并（不可靠）。概念图里序列槽标 MOCK，并注明需要 `GET /api/observations?variable=&place=&from=&to=` |
| G-G1 | `/api/graph` 节点必须带 `kind`，`scope` 必须真过滤，且能按 RQ 取子图 | NetworkX 投影把类别写进 `label`、**无 `kind` 键**（`graph_networkx.py:397-409`），关系型投影有（`graph_fallback.py:36-96`）；`scope` 只用于挑快照文件，**不做任何过滤**（`search.py:115-135`）；route 从不传 `entity_ids/time_start/...`（构建期其实支持） | Sphere 不能只靠 `/api/graph`。三套都改为"类型化端点合成 + 视图自推边显式标『非记录』"。建议：给 `/api/graph` 加 `research_question_id` 与过滤参数（不改数据模型） |
| G-EV1 | 证据对象的 `independence_cluster` 必须权威 | `api/views.py:81` 把它**硬编码为 `"—"`**，只有 `knowledge.py` 的几处在返回后覆写 | 时间轴/claims 列表里的独立性信息恒为"—"，读者会以为"没做聚类"。UI 规范：该字段为 `—` 时显示"未聚类"，且不得用于排序/权重 |
| G-J1 | 作业需要真实起止时间与产物清单 | `Job` 表只有 `job_type/status/payload_json/error_json/created_at`（`models.py:335-341`）⇒ `_job_view` 的 `started_at/finished_at` **恒 null**、`artifacts` **恒 []** | 任务页不得显示"耗时"。UI 用 `未记录` 占位（规范里明确禁止用前端时间差冒充后端耗时） |
| G-A1 | 审计条目要能给出真正的证据对象 | `/api/audit` 的 `evidence_refs` 只从 `details_json` 里取数组，**无 Evidence 表 join**（`routes/audit.py:26-64`） | 审计页显示 ref 文本而非可点证据卡；概念图按"ref 列表"画，并标注不可回指 |
| G-D1 | DependencyEdge / DerivedState 要能分页列出 | 只有 `GET /api/dependencies/{ref}`（单点上下游）与 `/api/derived/status`（计数 + **20 条 examples**）；`stale_report` 无分页、无按 ref 查询 | "影响面"只能逐点查。UI 规范：**禁止**出现"重建会影响 N 个对象"的全量预估，除非后端给出计数（历史上出现过假 impact preview，不得回归） |
| G-RR1/RR2 | ResearchRun diff 要可书签、要到条目级 | diff 只有 `POST /api/research/runs/diff`（无 GET）；`changed_claims` 只到哈希级 `{reason,a:12字符,b:12字符}`（`research_run.py:140-142`） | "为什么两次结论不同"只能显示哈希变化。UI 显示"哈希级差异（条目级未提供）"，不编造逐条 diff |
| G-RR3 | Golden 回归要能取单次运行明细 | `/api/golden/runs` 只给扁平静态字段；`metrics_json/per_task_json/threshold_json/notes_json` **无按 id 取回端点**；`GoldenCaseResult` 全仓无 route 引用 | Golden 页只能看汇总。UI 显示"逐 case 明细未提供" |
| G-H2 | `hypothesis_type` 要么落库要么别收 | `services/research.py:58-76` 接收后**未写入构造器**，表也无该列 ⇒ 任何 GET 都不会返回它 | UI 不显示"假说类型"（否则是假字段）。建议：删参数或补列，二选一，别保持"收了就丢" |
| G-H4 | 证伪条件要能被判定 | `falsification_conditions` 只是 list，**无任何引擎读取**；`evidence_json.falsifications[]` 靠人工 PATCH 写入 | UI 只能显示"已声明 / 未判定"两态，**不得**显示"证伪条件已满足" |
| G-MEM1 | `/api/memory` 与 `/api/memory/context` 的可见集合必须一致 | `list_memories` **不过滤 `enabled`**（`memory.py:315-320`），而 `context` 只取 `enabled==True`（`memory.py:285-287`） | 同一批记忆在两个入口数量不同 ⇒ UI 无法解释。这是**后端一致性缺陷**，不是缺口：建议按名修（不涉契约变更） |
| G-EXT1 | `/api/external/candidates` POST 的候选投影要含坐标 | 白名单取 `coordinates`，但所有 provider 产出的字段名是 `geometry` ⇒ **POST 响应永远不含坐标**（`routes/external.py:106-110`） | 地名候选的坐标只能在 `GET /api/external/candidates` 的 `payload` 里取。前端需按 GET 走（属实现细节，登记以免误判为"外部库没给坐标"） |
| G-L1 | 版面坐标缺失要显式声明 | `SourceLocation` 的 `page/block/char_start/char_end` 可为空；OCR 行框只在真有 bbox 时存在 | 阅读器只在有 bbox 时画框；无坐标行显示"无版面坐标"，**绝不估算补齐** |

---

## 3. P2（打磨项）

| 编号 | 内容 | 当前实际 | 备注 |
|---|---|---|---|
| G-E1 | 统一边权字段 | 图边只有 `confidence`（部分投影缺），无 `weight`；`derived` 恒 true | 概念稿里边宽一律 1px + 数量徽标，不猜权重 |
| G-CV2 | CoverageCalculation 可读（bias profile / silent_dimensions） | 表存在（`models_ext.py:432-440`）且 `services/coverage.py:99` 写入，**无任何读取端点** | "哪些维度长期沉默"是很强的研究提示，值得补一个只读出口 |
| G-CV3 | `/api/gaps` 返回 `resolved_at` 与 `related_refs` | 只返回 `id,gap_type,description,dimension,severity,status,created_by,acquisition_query_id` | 缺口闭环视图（已解决/关联对象）受限 |
| G-K1 | 反事实层最小出口 | `Scenario/AlternativeExplanation` 无写入者无端点；`GET /api/fact_candidates/{id}` 里 `alternative_explanations` **硬编码 `[]`**（`routes/knowledge.py:638`） | 反事实抽屉在任何方向里都只能是"未计算 + MOCK 水印" |
| G-V1 | 假说"缺失证据"的可计算来源 | `missing_evidence` 由 PATCH 人工填，无自动来源 | UI 区分"人工声明的缺失"与"Coverage 算出的缺口" |

---

## 4. 不属于后端缺口，但必须先修的前端事实错误

| 编号 | 内容 |
|---|---|
| F-1 | `frontend/src/api/client.ts` 在调 `/api/models/routing`、`/api/models/routing/preview`、`/api/models/usage`、`/api/models/budget`、`/api/models/benchmark`——**这些路径后端不存在**。真实前缀是 `/model-control/*`（`routes/model_control.py:24`，且 `main.py` 只给 `models` 挂了 `/api` 别名）。后果：Models 页的 Routing / Usage / Budget / Benchmark 四个标签在真实后端下是错误态（页面不崩，所以路由级走查看不出来）。**属前端 bug，不需改后端。** |
| F-2 | `philology` 在 `OPTIONAL_ROUTERS` 里但模块文件不存在 ⇒ `/api/system/modules` 会一直报 `mounted:false`。要么补文件，要么从清单里摘掉（别让它长期"已知失败"）。 |

---

## 5. 一句话结论

三套概念方向**都已经按上面的 fallback 画好了**，因此选定方向后不需要为了"让图好看"而伪造任何字段。
但 P0 五条（G-M1 / G-C1 / G-S1 / G-H1·H3 / G-CV1）决定了四张一级页面
（Historical Map、Causal Graph、Hypothesis Workspace、Evidence Coverage）
在补 Contract 之前只能是"诚实的降级页"。请 Owner 就这五条先表态：
**补，还是接受降级并把降级写进对外文档**。
