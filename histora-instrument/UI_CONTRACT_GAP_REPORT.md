# UI_CONTRACT_GAP_REPORT — Phase E 版

范围：`histora-instrument` 原型接真实 HCIS 后端时，**界面要显示而后端没有出口**的能力。
本文件不修改任何后端代码；涉及 Level A 的条目另见 `CONTRACT_CHANGE_PROPOSAL.md`。
既有 Phase B 版缺口（G-M1 / G-C1 / G-S1 / G-H1 / G-CV1 / G-R1 / G-T1 / G-G1 / G-EV1 / G-J1 …）在
`hcis/UI_CONTRACT_GAP_REPORT.md`，本文件用 **E-xx** 新编号，并标出与旧编号的关系。

优先级：**P0 = 挡住 §8 那条主链或挡住一整个屏**；P1 = 屏能开但表达受限；P2 = 打磨。

每条字段顺序固定（§5 要求的 16 项）：
`screen / user action / required domain object / required field / current endpoint / current response /
missing capability / why UI cannot derive it safely / suggested extension / compat impact /
migration impact / security-privacy impact / tests required / fallback UI / Level A?`

---

## P0

### GAP-E1 — 研究问题详情端点必然 500（当前唯一取假说的路径）
- **screen** `/rq`、`/rq/:id`，以及球的作用域头
- **user action** 点侧栏「研究问题」，或在球上按作用域过滤
- **required domain object** ResearchQuestion + Hypothesis + CoverageCell 摘要
- **required field** `coverage_summary`、`hypotheses[]`、`open_gaps`、`research_run_ids[]`
- **current endpoint** `GET /api/research/questions/{question_id}`
- **current response** **HTTP 500**，`AttributeError: 'str' object has no attribute 'coverage_level'`
- **missing capability** 不是缺字段，是**崩溃**：`services/research.py:53-54` 对**字符串集合**取属性 ——
  `coverage_summary` 的推导式里 `c` 是 `set(x.coverage_level ...)` 的元素（已是 str），却又被当对象取 `.coverage_level`。
  只要库里存在任意 CoverageCell 就必炸；真实工作区有 **396** 个 cell ⇒ 该端点**当前 100% 不可用**。
  运行证据：`.server.log:2,82` 与 `:84,164` 两次同样 traceback。
- **why UI cannot derive it safely** 前端可以退回 `GET /api/research/questions`（列表）+ `GET /api/coverage` 自己拼摘要，
  但那等于前端重算 `coverage_summary` —— 摘要口径属于后端，重算会产生第二套结论来源（违反"同一事实只有一处权威"）。
- **suggested extension** 无需扩契约：修 `services/research.py:53` 的推导式（对 str 集合直接聚合计数）。
  属 **Level C 实现区**，不改表、不改 enum、不改响应键名。
- **compat impact** 无（响应形状不变，只是不再 500）
- **migration impact** 无
- **security/privacy impact** 无
- **tests required** ① 存在 CoverageCell 时该端点返回 200（两侧差分：有 cell / 无 cell 都要过）；
  ② 断言 `coverage_summary` 的等级分布等于同批 cell 的 `coverage_level` 计数（防"修成恒空"这种假绿）
- **fallback UI** 修好前：`/rq` 显示 `NOT_QUERIED` + 一句"问题详情端点当前 500（GAP-E1），列表端点可用"
- **Level A**：**否**

### GAP-E2 — 图不能按研究问题/作用域取子图（球无法"真数据化"到问题粒度）
- **screen** `/`（Knowledge Sphere）
- **user action** 选一个研究问题，期望球只显示该问题相关的对象
- **required domain object** ResearchQuestion → 其假说所引用的 Claim/Observation/FactCandidate/Entity/Event 集合
- **required field** `nodes[]`、`edges[]` 的**过滤后子集**
- **current endpoint** `GET /api/graph?scope=&node=`
- **current response** `{scope,nodes,edges,derived_at,rebuild_required,projection_engine,snapshot_status,truth_counts,node_count,edge_count,derived_only,note}` ——
  但 `scope` **只用于挑快照文件**（`search.py:115-121` → `graph_networkx.py:254` / `graph_fallback.py:127-128`），
  route 从不传 `entity_ids/time_*/research_question_id`（构建期其实支持）
- **missing capability** 按 `research_question_id` 取子图；按时间/地点/实体过滤
- **why UI cannot derive it safely** 前端只能拿全图再自己裁。裁的依据必然是"假说里那些裸 ref 字符串"（见 GAP-E11），
  而裸 ref 解析不到时后端静默给空 ⇒ 前端裁出来的子图会**看起来完整但语义无据**。§13 明令禁止为布局造关系。
- **suggested extension** `GET /api/graph?research_question_id=&date_from=&date_to=&entity_ids=`（**报告原文即"不改数据模型"**）
- **compat impact** 向后兼容（新增可选参数；缺省行为不变）
- **migration impact** 无（纯读侧）
- **security/privacy impact** 无
- **tests required** ① 传 RQ id 与不传，返回的 `node_count` 必须**严格更小**（防"参数被忽略"的假绿——这正是 G-G1 的老毛病）；
  ② 子图里每个 node 的 `evidence_refs` 至少一条能解析回该问题假说引用的对象
- **fallback UI** 球继续显示全图，但顶栏必须写"未与作用域过滤，显示全库投影"，**不得**显示成问题级视图
- **Level A**：**否**

### GAP-E10 — evidence_ref 拿不到 SourceLocation.id（反向高亮与深链的断点）
- **screen** `/object/:id` 主张表、`/reader/:id` 反向高亮、球→底稿
- **user action** 点一条证据/主张，要求定位到原文那一行并高亮
- **required domain object** Evidence → SourceLocation → SourceVersion
- **required field** `location_id`（+ `locator_json` 里的 bbox）
- **current endpoint** `GET /api/fact_candidates/{id}`、`GET /api/claims`、`GET /api/conflicts/{id}`、`GET /api/events/{id}`、`GET /api/timeline`
- **current response** `evidence_ref = {evidence_id,source_id,source_title,version_id,edition,locator,locator_label,original_text,original_language,layer_id,relation,independence_cluster,confidence}`；
  其中 `locator` = `api/views.py:17-22` 的 `locator_dict`，**只有 page/block_id/paragraph_id/char_start/char_end/sheet/row/column/cell，
  没有 `SourceLocation.id`，也没有 `locator_json`（即没有 bbox）**
- **missing capability** ① 从 evidence_ref 跳不到 `GET /api/sources/locations/{id}`（无 id）；② 从 evidence_ref 看不到 bbox
- **why UI cannot derive it safely** 前端可以拿 `version_id + page + block_id + char_start` 去"猜"是哪个 location，
  但 SourceLocation.id 是 `det_id("loc", sv_id, page, block_id, char_start, char_end)`（`services/structure.py:132`）——
  前端**必须复刻后端的哈希算法与空值规范化**才能算出同一个 id。一旦后端改哈希口径，前端会静默指到别的行：
  这是 §10"禁止伪造 bbox"与 §15"禁止前端重新生成映射 ID"的直接冲突点。
- **suggested extension** 在 `locator_dict` 增加 `location_id`，并增加 `bbox`/`coordinate_space`（**只导出 `locator_json` 里已有的键，不新建语义**）；
  或最小化：`evidence_ref` 增加 `location_id` 一个键
- **compat impact** 加键，向后兼容；现有消费方（hcis 自带前端）不受影响
- **migration impact** 无（列已存在，bbox 已在 `locator_json` 内，`ocr.bboxes_persisted=32` 已实测）
- **security/privacy impact** 无（不新增可读范围，同一 location 的其它字段本就已导出）
- **tests required** ① 逐键契约测试：`evidence_ref.location_id` 能 `GET /api/sources/locations/{id}` 拿到 200；
  ② 反向：该 location 的 `page/block/char` 与 evidence_ref.locator **逐项相等**（防"给了 id 但指错行"）；
  ③ 无 bbox 的数据源上该键缺失而不是补零
- **fallback UI** 现在就能用：走 `Claim → /api/claims/{id} → source_location_id`（该路径**有** id，`knowledge.py:453,505`）。
  因此**从 Claim 出发的反向高亮不需要等此 gap**；只有"从证据卡直接跳"受阻
- **Level A**：**否**（`api/views.py` 不在锁定清单；`locator_dict` 属响应形状）

### GAP-E5 — 没有按 Evidence id 读取的端点，且 `evidence_id` 有四种不同语义
- **screen** 所有显示证据的地方（对象档案、Inspector、冲突组、时间轴）
- **user action** 点一条证据想看它自己的完整记录
- **required domain object** Evidence
- **required field** Evidence 行本体（type/confidence/relation/fact_candidate_id/claim_id/source_location_id）
- **current endpoint** **不存在**。全 `api/routes/` 无 `GET /api/evidence/{id}`；带 evidence 的只有
  `/api/research/hypotheses/{id}/evidence` 与 `/api/acquisition/evidence/{job_id}`，语义完全不同
- **current response** —
- **missing capability** ① 按 id 读 Evidence；② `evidence_id` 口径统一 —— 实测有四种：
  `"claim:{id}"`（`knowledge.py:323`）、`"ev:{claim.id}"`（`knowledge.py:201,389,686`）、
  `"ev-mention:{id}"`/`"ev-claim:{id}"`/`"ev-tl:{id}"`（`entity_resolution.py:339,344,390`）、
  以及**真实行 id**（`knowledge.py:550,560`）。四者共用一个键名
- **why UI cannot derive it safely** 拿到的 `evidence_id` 无法判断是哪种，也就无法决定"能不能点"。
  若前端按前缀猜，等于用字符串形状当主键（§15 禁止）
- **suggested extension** `GET /api/evidence/{evidence_id}`；并在 evidence_ref 增加 `evidence_id_kind: "row"|"synthetic"`
- **compat impact** 新增端点无影响；`evidence_id_kind` 为加键
- **migration impact** 无
- **security/privacy impact** 需与 `privacy_class` 一致：读证据记录不得绕过 LOCAL_ONLY 的展示限制（只读元数据，不含原文全文时可放开）
- **tests required** ① 用 `/api/fact_candidates/{id}` 返回的每个 `supporting_evidence[].evidence_id` 去 GET，必须 200 且 `fact_candidate_id` 回指同一 fact（**双向**校验，防拿到别人的证据）；
  ② 四种 id 形态各有 fixture 覆盖，前端据 `evidence_id_kind` 决定是否可点
- **fallback UI** 证据卡**不可点**，但卡内已内嵌 `original_text/locator/version_id` ⇒
  "1–2 击回到原文"仍成立（走 `version_id → /api/sources/{sv}/reader`）。UI 须写明"证据记录本身暂不可单独检视（GAP-E5）"
- **Level A**：**否**

### GAP-E15 / G-M1 — 地名几何无出口（地图整屏受阻）
沿用 Phase B 的 **G-M1**，Phase E 复验**仍然存在**，且新查到两条事实：
① 内部 resolver 的候选其实**会**落到 `external_candidates` 表（`place_resolution.py:124-131`），
所以 `GET /api/external/candidates?kind=PLACE` 能读到，但几何只在 `payload.geometry`，且来自 Wikidata（带 `MODERN_ONLY` 警告）；
② `services/place_resolution.py:77-80` 用 `get_adapter("tres")` 取适配器，而组件 id 实为 `"t_res"`/`"internal_place_resolver"`
⇒ 该分支返回 `[]`。`data/place_aliases.json` 31 条**不含经纬度**，其唯一读者 `services/philology.py:115` 的路由文件不存在。
- **why UI cannot derive it safely** 只有现代 Wikidata 坐标 + 无来源的 4 条 DEMO 种子 ⇒ 画点即伪造历史地理（§17）
- **fallback UI** 地图整屏保持"降级态"：列"地名词 + 时间带"表，显式 `geometry: null` + 原因编号
- **Level A**：新增只读端点=否；若要把 geometry 落成模型列或新 enum=**是**

### GAP-E16 / G-R1 — 影印页像素无 HTTP 出口
沿用 **G-R1**，Phase E 复验仍存在（`sources.py:242-249` 返回本地绝对路径；全仓无 `StaticFiles`）。
- **fallback UI** 影印区显示降级 + 文本层与 locator 照常；**不得**放假图
- **Level A**：端点本体=否；但"取图不得绕过隐私判定"属 Level A 隐私规则，实现须**遵守**而非修改

---

## P1

### GAP-E3 — 12 维度未落库（球的角度编码无据）
- **screen** `/`；`/coverage`
- **user action** 期望"按维度看这颗球"
- **required field** 对象的 `dimension` 归属
- **current endpoint** `GET /api/coverage`（cell.dimensions_json）、`GET /api/graph`（nodes）
- **current response** cell 的 `dimensions` 只有 5 键，`dimension ∈ {claim, observation}`；`bucket="<年桶>|<place>"` 把时间地点压成字符串；
  `services/coverage.py:20-21` 声明的 8 维只写进了 `CoverageCalculation.dimensions_json`（另一张表，无读端点，见 GAP-E14）
- **missing capability** 12 维（或后端自己声明的 8 维）作为可查询轴
- **why UI cannot derive it safely** 前端给对象贴维度 = 造分类。§12 要求"每个 cell 能解释为什么是这个等级"，
  而维度归属本身就是解释的一部分
- **suggested extension** 用后端**已声明**的 `DIMENSIONS` 常量落 cell 轴（不改表：`dimensions_json` 加键即可）
- **compat / migration** 加键向后兼容；需 `POST /api/coverage/recompute` 重算一次
- **security/privacy** 无
- **tests required** 重算后断言新 cell 的 `dimensions` 含维度键，且旧键仍在（防"改形状破坏既有消费方"）
- **fallback UI** 球面按维度分簇时，图例必须写"角度=视图布局（后端未标注维度），不代表记录关系"；`/coverage` 只渲染后端真有的两类
- **Level A**：**否**

### GAP-E4 — `last_recalculated_at` 恒等于 `created_at`
- **screen** `/object/:id`、`/coverage` cell 详情
- **current endpoint** `GET /api/fact_candidates/{fact_id}`
- **current response** `last_recalculated_at`（`knowledge.py:630-631` 用 `getattr(fact,"updated_at",None)`，而 `FactCandidate` 无该列 → 恒回落 `created_at`）
- **missing capability** 真正的"最后一次重算时间"
- **why UI cannot derive it safely** 把创建时间显示成重算时间是**假的时间语义**；§12 要求 cell 说明"上次计算"
- **suggested extension** 从 `DerivedState`/`CoverageCalculation` 取真实计算时刻（前者有 `created_at`，后者见 E14）；或把该键改名以诚实表达
- **compat** 改键名是**破坏性**的 ⇒ 建议保留键名但值语义修正，并加 `recalculated_at_source` 说明
- **tests required** 造一条"创建后重算过"的记录，断言两值不同（两侧差分；只测"非空"等于没测）
- **fallback UI** 显示"未记录（GAP-E4）"，不显示 created_at 冒充
- **Level A**：**否**（改的是 route 取值，不动表；若选择给 FactCandidate 补 `updated_at` 列 → **是**）

### GAP-E6 — reader 的 `quantities[]` 没有 confidence
- **screen** `/reader/:id`、`/object/:id` 度量表
- **required field** 换算置信度
- **current response** `{id,original_value,original_unit,type,normalized,normalized_unit,rule}`（`sources.py:167-169`，**无 confidence**）
- **current endpoint（可用替代）** `GET /api/datasets/{sv}/observations` 有 `confidence` 与 `conversion_status`，但那是 Observation 侧，不是 HistoricalQuantity
- **why UI cannot derive it safely** §24 要求能查看 `confidence`；HistoricalQuantity 表本身有该列（`domain/models.py:218-227` 含 `confidence`？——**实测该表无 confidence 列**，只有 `original_value_json/original_unit/quantity_type/normalized_range_json/normalized_unit/conversion_rule_id`）⇒ 后端确实没有这个量
- **suggested extension** reader 的 quantities 增 `confidence`（若取不到来源则留空），或明确"量度换算不带置信度"这一合同事实
- **tests required** 逐键：断言响应键集合，缺键时 UI 显示"未计算"而非 0
- **fallback UI** 该列显示 `未计算`
- **Level A**：补列=**是**；仅"承认没有"=否

### GAP-E7 — reader 的 `layers[]` 没有 created_at
- **screen** `/reader/:id` 层元数据（§11 要求每层显示 created_at）
- **current response** `{id,type,language,script,parent_layer_id,generated_by,model_version,confidence,location_id,content}`（`sources.py:145-148`）
- **missing capability** `created_at`（列**存在**：`TimestampMixin`，`domain/models.py:10-11`）
- **why UI cannot derive it safely** 层时间只能从 `/api/sources/layers/{id}/trace` 的 chain 里取（该端点返回 layer_dict，需实测是否含 created_at）
- **suggested extension** reader 的 layers 增 `created_at`
- **compat** 加键，无破坏
- **tests required** 逐键断言 `created_at` 非空且与 DB 列一致
- **fallback UI** 显示 `未记录`
- **Level A**：**否**

### GAP-E8 — `GET /api/coverage` 无匹配时回落返回全部
- **screen** `/coverage`
- **user action** 选一个 scope/维度/年桶，期望只看命中的 cell
- **current response** `research.py:86` `[...] or rows` ⇒ 命中 0 时返回**全表**，`total` 也一起变
- **missing capability** `matched:0` 的诚实空态
- **why UI cannot derive it safely** 前端无法区分"命中 396 个"与"一个没命中所以给我全部"。
  §12 与既有反模式清单都明令禁止把回落当筛选结果
- **suggested extension** 无匹配返回 `cells:[]` + `matched:0`（报告原文建议）
- **compat impact** **有行为变更**：现有消费方若依赖"总能拿到东西"会看到空 ⇒ 建议同时返回 `fallback_applied:true` 供过渡
- **tests required** 两侧差分：存在的 scope → 非空；不存在的 scope → `cells:[]` 且 `matched:0`（**这条必须能变红**：若实现只写 `if not matching: matching=[]` 而 total 仍算全表，测试要抓到）
- **fallback UI** 过渡期：UI 自己比对 `requested scope` 与返回 cell 的 `dimensions.scope_key`，不一致时显示"后端回落返回全量，非筛选结果"
- **Level A**：**否**

### GAP-E11 / G-H1+G-H3 — 假说：无列表端点 + 证据是裸字符串
- **screen** `/rq/:id`
- **user action** 看竞争假说及其支持/反驳/缺失证据
- **current endpoint** `GET /api/research/questions/{id}`（500，见 E1）、`GET /api/research/hypotheses/{id}/evidence`
- **current response** `{supporting[],contradicting[],missing[],independent_support_clusters,independent_contradicting_clusters,confidence,falsification_conditions,source_gap_ids,note}`，
  其中前三项是**裸 ref 字符串**（`services/research.py:111-113` 读 `evidence_json`），解析不到时静默空
- **missing capability** ① 假说列表端点；② 证据引用可解析化（`{ref, resolved:bool, evidence_ref:{…}}`）
- **why UI cannot derive it safely** §20 要求显示 supporting/contradicting/missing 与证伪条件；
  "missing 为空"既可能是"没有缺口"也可能是"ref 解析失败" ⇒ 二者混同就是伪造结论
- **suggested extension** `GET /api/research/hypotheses?research_question_id=`；`evidence_json` 三桶改对象数组并带 `resolved`
- **compat impact** 响应形状变更 ⇒ 现有 hcis 前端消费 `evidence[]` 的地方要同步（**这是本清单里唯一需要跨前端协调的项**）
- **migration impact** 建议**加新键保留旧键**（`evidence_refs_resolved[]` 与 `evidence[]` 并存一版）
- **security/privacy** 无
- **tests required** ① 塞一个不存在的 ref → 响应必须显式 `resolved:false`，**不得静默丢弃**；
  ② `independent_support_clusters` 必须等于解析成功项的簇去重数（防"数字与列表脱节"）
- **fallback UI** 假说卡显示"证据引用未解析（G-H3）"，并把该卡标为不可判定
- **Level A**：**否**（改 route/service 负载形状；不动表、不动 enum）

### GAP-E12 / G-RR1+G-RR2 — Run 差异：只有 POST、条目级只给 hash
- **screen** `/tools/runs`
- **user action** 分享/书签一次 diff；想看"哪条主张变了什么"
- **current response** `changed_claims[].{reason,a,b}`，a/b 是 hash 前 12 位（`research_run.py:140-142`）
- **missing capability** GET 化（可书签）+ 条目级 diff
- **why UI cannot derive it safely** 前端拿 hash 无法显示人话；自己拉两次全量再 diff = 在前端重算研究结论
- **suggested extension** `GET /api/research/runs/{a}/diff?to={b}`，并让 `changed_claims[]` 带 `before/after` 摘要
- **compat** 新增 GET，保留 POST
- **tests required** 同一对 run 的 GET 与 POST 结果必须一致（防两套实现漂移）
- **fallback UI** 只显示后端给的 `explanation[]` 与源增删列表；条目级显示"仅哈希（G-RR2）"
- **Level A**：**否**

### GAP-E13 / G-RR3 — Golden 单次运行明细取不回
- **screen** `/tools/golden`
- **current response** `GET /api/golden/runs` 只有 `{id,component,from,to,pass_rate,decision,failed,passed,hallucinated,run_at}`
- **missing capability** 按 run id 取 `metrics/per_task/threshold/notes`（表里有：`golden_regression.baseline.metrics` 的 7 项与 per_task 4 类）
- **why UI cannot derive it safely** §26 要求逐键契约测试；没有明细端点就无法证明"7 例全过"显示的是真值而非抄写
- **suggested extension** `GET /api/golden/runs/{run_id}`
- **tests required** 断言 `passed+failed == total` 且 `hallucinated==0`（这条能抓出"抄了报告但字段错位"）
- **fallback UI** 只显示列表端点已有的 5 个数，明细区显示"未接入（G-RR3）"
- **Level A**：**否**

### GAP-E14 / G-CV2 — CoverageCalculation 无读端点（cell 无法自证）
- **screen** `/coverage` cell 详情（§12 要求回答"为什么是这个等级"）
- **required field** `calculation_id`、`dimensions`（8 维声明）、`rule_version`、`computed_at`、resolution
- **current response** `/api/coverage` 有 `rule`；`/api/coverage/certainty` 有 `reason`；`CoverageCalculation` 表**零个读端点**（`api/` 内 grep 不命中）
- **why UI cannot derive it safely** "上次计算"与"用哪套维度算的"只能来自这张表；前端编一个时间戳即伪造
- **suggested extension** `GET /api/coverage/calculations[/{id}]`
- **tests required** cell 的 `calculation_id` 能在该端点查到同一行（**双向**）
- **fallback UI** cell 详情显示 `reason`（后端已给）+ "计算记录未接入（G-CV2）"
- **Level A**：**否**

### GAP-E19 / G-T2 — 观测序列不能按 place/时间/跨版本查询
- **screen** `/timeline`（连续变量轨道）
- **current endpoint** `GET /api/datasets/{sv}/observations?variable&observation_type&page&size`
- **missing capability** `place`、`from/to`、跨 source_version 聚合
- **why UI cannot derive it safely** 前端逐版本拉再合并 = 在前端做序列重建，口径与后端不一致（既有教训：前端形状 ≠ API 形状）
- **suggested extension** `GET /api/observations?variable=&place=&from=&to=`
- **fallback UI** 轨道只在单版本内显示，并标注"未跨版本合并（G-T2）"
- **Level A**：**否**

### GAP-E20 — `GET /api/acquisition/evidence/{job_id}` 在候选行被删时 500
- **screen** `/tools/acquisition`
- **current response** 正常时 15+3 键；`acquisition.py:335` `session.get(...)` 后直接 `.metadata_json`，无 None 检查
- **why UI cannot derive it safely** 不是显示问题而是**会崩**；§25 走查里这会记成 unexplained 5xx
- **suggested extension** 加 None 检查 → 404 `CANDIDATE_NOT_FOUND`（与既有 code 词表一致）
- **tests required** 造"job 在、candidate 不在"的状态，断言 404 而非 500
- **fallback UI** UI 侧：该端点 5xx 时显示"证据链记录不完整"，不空白
- **Level A**：**否**

### GAP-E21 — `GET /api/variants/{group_id}` 对不存在的 group 返回 200 + null
- **screen** `/object/:id`、`/reader/:id` 异文区
- **current response** `{group_id, normalized_locus:null, readings:[], distinct_types:[]}`（`knowledge.py:788-790` 无 None 检查）
- **why UI cannot derive it safely** "这组没有异文"与"这组不存在"合并 ⇒ 空态语义错（三成因规则）
- **suggested extension** 不存在时 404 `VARIANT_GROUP_NOT_FOUND`（与全仓 code 词表一致）
- **tests required** 两个分支各测一次：存在的空组 vs 不存在的 id
- **fallback UI** UI 先用列表端点确认组存在，再取详情
- **Level A**：**否**

### GAP-E9 — 门禁/验收结果没有任何 HTTP 出口
- **screen** 所有屏底部的 `Gate I BLOCKED_EXTERNAL` / `RC0 CONDITIONAL PASS`
- **current endpoint** **无**。这些值只存在于 `reports/real_run_metrics.json` 与 `SELF_AUDIT_REPORT.md`
- **why UI cannot derive it safely** 界面把**交付时点**的静态结论显示成**当前工作区**的实时状态，就是假状态；
  而且不同工作区的门禁可能不同
- **suggested extension** `GET /api/gates`（只读，返回最近一次 `real_corpus_run` 的 gate 摘要 + `generated_at` + `workspace_id`），
  或明确"UI 不得显示门禁"
- **tests required** 若实现该端点，断言响应里的 `workspace_id` 与 `/api/storage/status` 一致（防"显示别人的绿灯"，与既有 workspace 身份坑同源）
- **fallback UI** 底部状态条改为**静态免责**："门禁结论来自交付报告 <文件:行>，非本工作区实时状态"
- **Level A**：**否**

---

## 涉及 Level A 的两项（已另出提案，等 Owner 批）

| 编号 | 旧编号 | 为什么是 Level A | 界面后果 |
|---|---|---|---|
| GAP-E22 | **G-J1** | `Job` 表无 `started_at/finished_at/artifacts` 列（`domain/models.py:335-341`）⇒ 补列要改 **`domain/models.py`（Level A 锁定文件）** | 采集/审计页永远显示"未记录"；无法显示真实耗时与产物清单 |
| GAP-E23 | **G-H2** | `Hypothesis` 表无 `hypothesis_type` 列（`domain/models.py:236-243`），而 `add_hypothesis(hypothesis_type=...)` 收了就丢 ⇒ 补列同样改 Level A 文件 | 假说卡不得显示"类型"字段；显示即伪造 |

详见 `CONTRACT_CHANGE_PROPOSAL.md`。**本阶段未修改任何 Level A 文件。**

---

## 汇总（实算）

| 优先级 | 条数 | 其中"后端有数据只缺出口" | 其中"后端确实没有该量" | 涉及 Level A |
|---|---|---|---|---|
| P0 | 7（E1,E2,E5,E10,E15,E16 + E11 提升项） | 5 | 2（E15 几何、E16 像素） | 0 |
| P1 | 12 | 9 | 3（E4 重算时刻、E6 量度置信、E9 门禁） | 2（E22/E23） |

**关键判读**：§8 那条主链 **FactCandidate → Evidence → Claim → SourceLocation → SourceVersion → Reader**
在现有端点下**基本可走通**（唯一断点是"按 Evidence id 单独检视"，而原文定位所需信息已内嵌在 evidence_ref 里）；
真正挡住的是 **ResearchQuestion 起点（GAP-E1 的 500）** 与 **作用域过滤（GAP-E2）**。
因此 Phase E 的实现顺序应是：先修 E1（Level C，无契约变更）→ 建 API 客户端与逐键契约测试 →
按 GAP 清单把每个屏的字段接到真实键上 → 前端伪造值一律删成"未计算"。

### GAP-E24 — coverage_summary 不按研究问题作用域过滤（真实数据实测发现）
- **screen** /rq/:id；**user action** 看某问题的覆盖摘要
- **current endpoint** `GET /api/research/questions/{id}`；**current response** `coverage_summary`
- **missing capability** 摘要统计的是**全库 cell**（实测 762），不是该问题 scope（时间/地点）内的 cell
- **why UI cannot derive it safely** 前端按 scope 重算 = 自己定义覆盖口径，会产生第二套结论来源
- **suggested extension** `coverage_summary` 按 `scope_json.time/place` 过滤；或另给 `scope_filtered:false`
- **tests required** 造两个不同 scope 的问题各带自己的 cell，断言两份摘要**不相等**（当前实现必然相等 ⇒ 能变红）
- **fallback UI** 摘要旁标注「全库口径，非本问题作用域」
- **Level A**：否（`services/research.py` 属实现区）

---

## Phase E 实测记录（对真实工作区，非 fixture）

- 契约检查 62 例：**1 失败 / 5 警告**（`reports/phase_e_contract_tests.json`）
- GAP-E1 修复**已在真实数据上验证**：该工作区 762 个 CoverageCell 存在时 `questions/{id}` 返回 200，
  且 `coverage_summary` 合计 == 全库 cell 数
- GAP-E2 修复**已在真实数据上验证**：`/api/graph` 全量 28,777 节点 / 64,225 边；
  按真实研究问题作用域后 hops=1 → 18 节点 / 36 边，hops=2 → 1,902 / 5,080；
  种子 6 条中 4 条命中投影、2 条显式列入 `unresolved_refs`（不静默丢弃）
- G-G1 修复面：NetworkX 投影原本不给 `kind`（UI 全是 UNKNOWN），现由构建器自己的
  `<类>:<行id>` 前缀还原，并新增 `attributes` 白名单透传（subject_ref/predicate/time/locator 等）
- **阻塞项（数据状态，非代码缺陷）**：主树工作区抽样 5 个 FactCandidate，
  `supporting_evidence` 与 `contradicting_evidence` **全为空**，尽管 `raw_source_count` 为 1–8。
  即该工作区没有 fact↔evidence 链接（该修复是在审计副本里测得的：1,366 条）。
  ⇒ §8 主链与 §9 Evidence-First 门禁**无法在此工作区证明**。
  `/api/derived/rebuild` 只重建 fts/graph，**不会**补这条链接；要恢复必须重跑叙事 pipeline
  （会调用本地模型，属真实耗时操作）。
- 反伪造扫描基线：**FAIL 43 / WARN 65**（16 个文件，`reports/phase_e_anti_fabrication.json`）
  —— 这就是 §13 门禁的起点，必须归零。

---

## 2026-10-08 追加：两条 real-contract FAIL 归零 + full-suite 顺序污染定位

状态：**PHASE E STATUS = IMPLEMENTATION IN PROGRESS**（本节只覆盖 Owner 锁定的第 1–2 项与链式测量，
大面积 UI 绑定尚未开始，不许写 PASS）。

### A. 全量失败、单跑通过 —— 真实机制（不是"环境噪声"）

失败用例：`tests/integration/test_model_control_ollama_live.py::test_empty_completion_is_recorded_as_failure_not_success`
（`AssertionError: PROVIDER_ERROR`）。

**最小前序集合的判定过程（全部实跑）**

| 实验 | 命令范围 | 结果 |
|---|---|---|
| 冷态单跑 | 该用例单独 | 1 passed in **14.55s** |
| 同文件全部前序 | 文件内 #1–#8 按序 | 8 passed in **55.91s**（未复现） |
| 全量（修根因前） | `pytest tests` 独立进程 | **649 passed / 0 failed**, 311.24s（未复现） |
| 全量第 2 次 | 同上 | **作废**：跑到 33% 时我改了 `services/epistemics.py`，树在跑途中变过，这一轮不算证据 |

同文件前序不能复现 ⇒ 污染源不在该模块内部；共享状态在**外部 Ollama 服务与显存**，
前序用例（本模块 #4/#6/#7 与 `test_model_control_benchmark_live`）会把模型留在显存里。

**服务端证据（不是推测）**：`%LOCALAPPDATA%\Ollama\server.log` 在今日 **15:37:50–16:02:17**
之间共 **17 次** `msg="llama-server terminated" error="exit status 0xc0000409"`，紧接其前的原始行是

```
warming up the model with an empty run - please wait ...
CUDA error: shared object initialization failed
  in function ggml_cuda_flash_attn_ext_mma_f16_case ...
  cudaFuncSetAttribute(fattn_kernel, cudaFuncAttributeMaxDynamicSharedMemorySize, nbytes_shared_total)
[GIN] 2026-10-08 - 15:37:56 | 500 | 51.37s | POST "/api/chat"
```

`500` 经 `OllamaProvider` 变成 `ProviderError("HTTP_ERROR")`，网关按 `service.py:638`
记成 `reason="PROVIDER_ERROR"` —— 正是那条断言的失败值。

**容量前提（实测）**：`nvidia-smi` = RTX 5070 Ti，**16,303 MiB**；
`/api/tags` 装了 3 个 13.4–17.7GB 的 checkpoint，加 5.2GB 与 1.7GB 各一个。
该用例原先取 `thinking[0]`（按 model_id 排序）= `orcarouter/Qwen3.8-27B-Uncensored:q4_K_M`，
**17.74GB**，而它前序的 4 条用例会把 moondream + qwen3:8b 留在显存里
（`test_two_installed_models_switch_per_task_with_real_calls` 同样按 `ordered[-1]` 取最大的那个）。

负载实测（`scripts/phase_e_ollama_contention_probe.py`，读 Ollama 自报 `load_duration`）：

| 条件 | load_duration |
|---|---|
| 服务空载，加载 17.7GB | **7.13s** |
| 前序模型（moondream + qwen3:8b）仍驻留，再加载 17.7GB | **12.93s**（1.8 倍） |
| 同样压力下加载 5.2GB 推理模型 | **3.31s** |

即：**同一条用例的耗时/成败是"前序留下多少显存"的函数**。本轮未能在本机重现崩溃
（重现需要人为压低可用显存，那会波及机器上其他程序，属不该擅自做的破坏性实验），
因此按日志证据定性，并**移除暴露面**而不是掩盖：

1. 抽出可测的选择规则 `tests/live_model_selection.py`：live 套件只准加载
   `LIVE_SIZE_BUDGET = 8e9` 以内的 checkpoint（推理用例取最小的推理模型，切换用例取两个
   预算内的不同模型，`_strongest_small_text_model` 复用同一预算常量）。
2. `require_server_served`：外部服务真的崩了时，先**断言这次失败已进 ModelCall 账本**，
   再以 `BLOCKED_EXTERNAL` 标灰；未入账本就抛 AssertionError。绝不静默变绿，也不把第三方
   崩溃算成产品缺陷。
3. 回归锁 `tests/unit/test_live_model_selection_rule.py`（**7+4=11 条，0.02s 起、不碰 GPU**）：
   用今日实测清单（含 17.7GB 那三个）断言按名排序**确实**会选中 17.7GB、`affordable` 必须排掉它们、
   推理选择必须是 qwen3:8b、切换对必须是两个预算内不同模型、预算内无推理模型时必须 BLOCKED。
   谁把选取规则改回 `thinking[0]`，这条立刻变红。

修后实测：live 模块 11 条全绿，**59.84s**；该用例的调用耗时从"加载 17.7GB"降到 **3.17s**；
跑完 `/api/ps` 只剩 moondream(1.2GB) + qwen3:8b，**没有任何 live 用例再请求过 27B 级 checkpoint**。

### B. FactCandidate → Evidence 断点：不是数据状态，是产品缺陷

上一节把它记成"该工作区缺 fact↔evidence 链接（数据状态）"。**该判断是错的**，真因在代码里：
`Evidence` 主键由 `(claim, stance)` 派生，而 `services/upsert.py:ensure_row` 只在主键缺失时插入。
EVIDENCE 阶段（`workers/pipeline.py:266`）先跑一次且不传 `fact_candidate_id`，
之后 FACT 阶段（`epistemics.reconstruct_facts`）撞上同 id ⇒ 插入被跳过 ⇒ 链接永远补不上。

修复：`EpistemicService._attach_missing_fact` —— 重算时只把**空列**补上，已有值绝不改写
（派生层可重建，史料层不动）。

在真实语料的**副本**工作区上跑产品自身的 `POST /api/pipeline/narrative {"stages":["FACT"]}`
（`facts_updated=1128`），逐表差分：

| 指标 | 修复前 | 修复后 |
|---|---|---|
| evidence 行 | 2,742 | **4,104** |
| 其中带 `fact_candidate_id` | **0** | **2,742** |
| 1,128 个 FactCandidate 里"查得出证据"的 | **0** | **1,128（全部）** |
| SUPPORTS / CONTRADICTS | 2,742 / 0 | 2,742 / **1,362** |
| graph 投影 | 28,777 节点 / 64,225 边 | **31,267 / 71,053** |
| `GET /api/coverage` | 762 cell | **395 cell**（重算后；GAP-E1 的合计断言按动态全量比，不写死 762） |

副本工作区：`.runtime/phase_e_copy`（`cp -a` 后 18 个文件、62,336,164 字节与源逐字节一致，
`scripts/phase_e_copy_workspace.py` 只重写副本 marker 的路径段）。
**`.runtime/real_workspace` 全程未被打开、未被写入**；源行 `immutable_path` 仍指向原史料库，
因此任何写库都只落在副本的 `資料庫/hcis.db`。

回归测试：`tests/integration/test_phase_e_evidence_paths.py`（8 条）
—— 含正反序（先 EVIDENCE 后 FACT / 先 FACT 后 EVIDENCE）、幂等（不增行）、
`fact_detail` 现在列得出证据、以及新端点四条。

### C. GAP-E8 之外的读侧缺口：新增 Level B `GET /api/evidence/{id}`

原判定成立：Evidence 没有任何独立读路径。按 Owner 批准补只读端点（`api/routes/knowledge.py`，
非 Level A）：真实列 + 每个引用逐条解析，解析不到就报 `origin.unresolved_reason`
（`CLAIM_ROW_MISSING` / `CLAIM_HAS_NO_SOURCE_LOCATION` / `SOURCE_LOCATION_HAS_NO_VERSION` /
`EVIDENCE_NAMES_NO_CLAIM_OR_OBSERVATION` …），`source` 为 `null`，
不填占位 locator、不给默认 confidence；`next_hops` 只用真实 id 拼路径。
Evidence → 原文 = **2 次交互**（本端点 → `/api/sources/locations/{id}` 或 reader）。

同时补 `GET /api/graph` 节点的 `ref_id`：投影用 `<类>:<行id>` 命名，
而知识路由只认裸行 id —— 链式测量最初就是拿着 `fact_candidate:<uuid>` 去请求拿到 404 的。
两种口径现在同响应给出，并有反向差分（带前缀必须 404）。

### D. 我的量具自造假信号（按名解析漏了 hypotheses 表）

首轮链式报告把 2 个 `unresolved_refs` 报成"解析失败"，实测它们在 `hypotheses` 表里真实存在：
`question_seeds` 的 `_RESOLVERS` 只有 Claim/Observation/FactCandidate/Evidence，
而 `alternative_hypotheses` 存的正是**假说行 id**。已改为按名解析并跟进其证据引用，
另出 `alternative_hypothesis_refs` / `hypotheses_in_scope`；`unresolved_refs` 只留真正不存在的 id。
回归：`test_alternative_hypothesis_is_followed_not_reported_as_unresolvable`
（把竞争假说挂在**另一个**问题下，使"跟进"效果只能通过 claim-2 是否进子图来观测）。

### E. 八跳真实链式测量（副本工作区，真 HTTP）

`scripts/phase_e_chain_measurement.py --base http://127.0.0.1:8765 --sample 6`
→ `reports/phase_e_evidence_trace.json`：

```
research_question       OK  population=1
hypothesis              OK  population=2
graph                   OK  1,907 节点 / 5,093 边（hops=2），含 FACT_CANDIDATE 2
fact_candidate          OK  走通 2（含 supporting/contradicting 计数）
evidence                OK  4/4
claim_or_observation    OK  4/4（locus 与 evidence 一致）
source_location         OK  4/4（有原文文本、layers、claims 反向列表）
reader                  OK  4/4（locus_visible=true，interactions_from_evidence=2）
BREAK_POINTS=0  UNRESOLVED_REFS=0  HTTP_CALLS=24
```

链式契约检查：`scripts/phase_e_contract_check.py` → **66 例 / 0 失败 / 5 警告**
（此前 62 例 1 失败）。新增三类：`graph nodes expose ref_id`、
`graph ref_id resolves against knowledge routes`（12/12 解析成功）、
`GET /api/evidence/{id} serves real rows`（8/8）与 `404s honestly`。

完整性：`scripts/verify_code_lock.py` PASS、`scripts/verify_bootstrap.py` PASS（均为本次改动后重跑）。


---

## 2026-10-08 批 1（Owner §32 第 1–5 项）：清伪造 + 真实 RQ / Sphere / Fact-Evidence 绑定

状态：**PHASE E STATUS = IMPLEMENTATION IN PROGRESS**（后端基线 FROZEN 之后，本批只出现
"真实 UI 绑定证明的实际 blocker" 级后端改动，见 GAP-E25）。

### 反伪造门禁（`scripts/ui_anti_fabrication_scan.py`）

| 指标 | 冻结基线 | 批 1 后 |
|---|---|---|
| FAIL | **43** | **0**（脚本退出码 0） |
| WARN | 65 | 19 |
| 扫描文件 | 16 | 16 |

按三分类处置，不是机械删除：

- **A 类（后端已有真实值）→ 换真 API**：`flows/shared/mock-data.ts` **整个文件删除**（35 条 FAIL 的集中地）。
  受影响屏全部改为 `src/api/live.ts` + `src/api/client.ts` 的真实调用：
  SphereHome / RQWorkspace / ObjectDetail / Reader / Views(Timeline·Coverage·Conflicts·Entities) /
  Pages(Acquisition·Runs·Golden·Audit·Storage) / primitives.StatusStrip。
- **B 类（后端没有该量）→ 显式缺省**：`REAL` 硬编码计数（claims 2742 / facts 1132 / evidence 4108 /
  workspace 83223f7d / Gate I / RC0 CONDITIONAL PASS）、`VAULT` 伪 SHA 与伪字节、
  `DERIVED_GENS` 的 gen=1..3（后端无世代概念）、`RUN_DIFF` 伪对照、`GOLDEN_CASES` 5/3/2、
  `TIMELINE_EVENTS` 21 条、`CONFLICTS` CG-01..03、`ENTITY_ROWS` 8 行、`ACQ_CANDIDATES` 5 行、
  `HYPOTHESES` H1..H5、`LEDGER` 6 行、`READER_LINES` 5 行、`COVERAGE` 12×5 矩阵 —— 全部删除，
  界面改显示后端真值或「未记录 / 未计算 / 词表外状态」。
- **C 类（纯视觉辅助）→ 保留但不伪装**：`SphereCanvas.hash()` 的抖动只喂坐标（原 `fnv` 从 mock-data
  移入 canvas 并注明"不参与任何历史字段"）；影印区仍是结构占位（G-R1 真缺字节出口）；
  三簇 ghost（认知/机制/反事实）保留并显式标「未计算」。

### 合成历史节点归零（Owner §4）

旧状态：78 节点中 46 个纯 `fnv` 合成（≈59%）。
新状态：球体节点 = `GET /api/graph?research_question_id=…&hops=1|2` 投影里的真实行，
每个节点带 `ref_id` 可回指知识路由；**synthetic historical nodes = 0**。
真实工作区实测（副本工作区）：hops=1 → 21 节点 / 42 边；hops=2 → 1,907 / 5,093；
全库快照 31,267 节点 / 71,053 边，未过滤的 `/api/graph` 实测 **53,217,124 字节** ⇒
球体必须按作用域取，不能默认拉全库。

### 关系边规则（Owner §5）

`FIELD_LINKS` 的"同年份 + 同维度 + 相邻索引"自推语义边已删除。
现在只画后端记录在案的关系，实测子图里的真实 relation 只有
`ATTESTED_AT / ASSERTED_AT / DERIVED_FROM_VERSION`（+ 全库另有 PARTICIPATED_IN / EVIDENCES / ABOUT_* 等），
界面对外声明"连线 = 记录在案的关系；角度/大小/动画 = 视图布局"。

### 新发现并已修的契约缺陷

**GAP-E25（后端，真实绑定证明的实际 blocker）**：读侧把 `evidence_id` 写成
**构造出来的 id**（`ev:<claim id>`、`claim:<claim id>`、`ev-mention:<id>`、`ev-claim:<id>`、`ev-tl:<id>`），
那不是任何行的主键 ⇒ 界面拿它去 `GET /api/evidence/{id}` 必然 404，Inspector 深链是死的，
而卡片看起来"有出处"。真实工作区实测 3/3 条主张全部解析失败。
修法：`api/views.py` 新增 `attested_evidence_id()`（查真实 Evidence 行，查不到返回 `None`），
`knowledge.py` 6 处 + `services/entity_resolution.py` 3 处改用之；`evidence_ref` 允许 `evidence_id: str | None`。
规则固化为：**引用要么是真实主键，要么显式 null**。
回归：`tests/integration/test_phase_e_evidence_ids_are_real.py`（4 条，含"没有行就必须是 null"的两侧差分），
并修正 `test_end_to_end_pipeline.py` 里那条**奖励伪造**的旧断言
（原先只要求 evidence_id 互不相同 ⇒ 构造 id 也能过；改为"行 id 唯一 + evidence_id 为 null 或裸主键"）。
HTTP 级复验：`scripts/phase_e_contract_check.py` 新增 `read-side evidence ids are real rows`
（真实工作区采样 138 个 id，编造前缀 0、死链 0）。

**GAP-E26**：`/api/graph` 没有 limit/分页 ⇒ 全库快照 53MB。当前由界面按 (kind, ref_id) 确定序截断到 700
并显式声明"视图截断，不是全库"。属后端缺口，未改（Owner 冻结）。

**GAP-E27**：三方身份一致性（配置指针 / workspace.json / DB `hcis_meta.workspace_id`）
HTTP 只暴露到前两项的合并结果 ⇒ Storage 页**不宣称"三方一致"**，只列实得项。

**GAP-E24 补充**：`coverage_summary` 仍是全库口径，RQ 页已把该口径显式标注给用户。

### Coverage 的一个真实可用性缺陷（本批修）

`/api/coverage` 的 bucket 按字符串排序会把 `1960|China` 这类观测桶排到前面，
而承载最多主张的 `UNRESOLVED_TIME|UNRESOLVED_PLACE` 被挤出可见 14 列 ⇒ 整屏显示「未计算」。
改为**按真实计数排序**（`claim_count + observation_count` 降序，同权重按字典序稳定），
并声明"只显示前 14 / N 个 bucket"。

### 全站走查（Owner §28：路由自动枚举）

`tools/phase_e_sweep.mjs` 从 `src/App.tsx` 正则取 `<Route path>`、从 `AppShell` 的 **TOOLS 数组**取
`/tools/:id` 的取值（曾误把 VIEWS 的 id 也当工具，导致去点不存在的 `/tools/rq`），
参数路由用真实 id 填充。本轮：**declared_routes=11 · parameterized_routes=4 ·
renderable_screens=19 · tested_urls=19 · failed=0**
（pageerror / console error / 4xx / undefined / NaN / [object Object] / blank / 死链 / mock 角标 全 0）。
产物 `reports/phase_e_real_ui_sweep.json` + `design-shots/phase_e/*.png`。

其中 `reader_reverse_highlight` 这条专门验证 §11：
`/api/claims/{id}` → `source_location_id` → `/reader/{version}?loc={location}`，
实测渲染出真实定位 `b2 · char 44–55`、"本定位上命中主张 1 条"（ASSERTED · conf 0.45）、
异文"本定位 6 条 / 全版本 35 条"（真 `GENUINE_TEXTUAL_VARIANT` + conf），
并在 `locator_json` 无 bbox / ocr_boxes 时显示「精确区域未记录 ⇒ 只定位到版本级，不估 bbox」
（本工作区实测 0 / 425 个定位带 bbox）。

### 后端验证（改动后重跑）

- full suite 独立进程 #1：**674 passed / 0 failed**，749.01s
- full suite 独立进程 #2：**674 passed / 0 failed**，301.21s
  （674 = 上一基线 670 + 4 条 GAP-E25 回归；两次时长不同 ⇒ 确为两个独立进程）
- `verify_code_lock.py` PASS / `verify_bootstrap.py` PASS（本轮后端改动后再跑，仍 PASS）
- 契约检查：**67 例 / 0 失败 / 5 警告**（新增 read-side evidence id 一例）
- 八跳链式测量复跑：`READER_HOPS_OK=4 · BREAK_POINTS=0 · UNRESOLVED_REFS=0`

### 一处我自己的量具错误（如实记录）

走查的 `must_not` 里放了字面量 `3051`，而 3051 正是 `/api/entities` 的**真实 total** ⇒ 假红。
已把该检查改成"必须等于 API 返回的 total"，并只禁旧文案（`3,051 条（RC0 真实计数）`、示例行姓名）。
同类自伤还有：底栏说明文字里写了字面 `[mock]`，触发了自己的禁用词检查。

---

## 2026-10-09 批 2（Owner §1–§14）：逐条处置登记 + 独立副本审计

基线 `PHASE_E_BACKEND_BASELINE = FROZEN`，本批不新增产品功能，只做 Gap 关闭、诚实性判定与副本复验。
全量处置表在 `CURRENT_GAP_STATUS.json`：**45 条，一条都没有删**（`no_deletion_policy` 显式写在文件里）。
状态计数：FIXED 12 / PARTIALLY_FIXED 10 / NOT_IMPLEMENTED 19 / BLOCKED_CONTRACT 3 / BLOCKED_EXTERNAL 1。
机械复核 11 例（每条对应一个可重跑的探针）：`checks_failed=[]`、`bad_status_words=[]`。

### 本批转 FIXED 的条目

- **GAP-E9（门禁无 HTTP 出口）→ FIXED**：新增 Level B 只读 `GET /api/gates`，三组严格分离
  （runtime / research_corpus / delivery_build），每行带 `status/source/scope/measured_at/reason`。
  当前工作区没有真实测量 ⇒ 如实 `NOT_MEASURED`：`real_run_report_gate` 比对报告里的
  `workspace_id=5a901591…` 与在线工作区 `cdb97444…` 不等，直接判未量测并附 `inherited: False`，
  **没有从旧报告继承 PASS**。delivery 侧只允许 `scope=delivery_build`，永标"非当前工作区实时测量"。
- **GAP-E27（三方身份一致性）→ FIXED（以 2/3 的形式）**：`GET /api/storage/identity` 枚举真实来源，
  本轮真实读到的只有 2 票 ⇒ 返回 `{"measured":2,"expected":3,"consistent":null}` +
  `PARTIALLY_MEASURED`（闭合词表四值：MEASURED_MATCH / MEASURED_MISMATCH / PARTIALLY_MEASURED /
  NOT_MEASURED，见 `hcis/backend/hcis/storage/identity.py:35`），UI 显示"2 / 3 已量测"，
  `may_claim_agreement=False`，**不写"三方一致/PASS/READY"**。
  第三票需要库内有 `hcis_meta` 行，全新空库天然 2/3 —— 这是真话不是缺陷。
- **GAP-E16（影印页像素无 HTTP 出口）→ FIXED**：`GET /api/sources/versions/{id}/content`
  只接受 SourceVersion ID，`immutable_path` 由服务器内部解析，调用方传不进任何 filesystem path。
  实测真读 **8,109,994 字节**、`Content-Type: application/pdf`、served sha256 == recorded sha256、
  ETag 即 SourceVersion.sha256、`Range: bytes=0-9` 真给 206 切片、后缀 Range 取末尾 32 字节、
  越界判 416、`If-None-Match` 命中 304；reader 载荷里的本机绝对路径字段已删（改 `content_url`）。
  安全侧 27 例（含 `..`/URL 编码/符号链接越界）全绿；`LOCAL_ONLY` 走 privacy 环回闸，不为取图绕过。
  未闭：逐页光栅化仍依赖解析/OCR 适配器。
- **GAP-E8（coverage 无匹配回落返回全部）→ FIXED**：删掉 `matching or rows` 回落，
  未知 scope 现在返回 0 条并附 `matched` / `known_scopes` / `fallback_applied: False` / `note`。
  改动前后差是实算的：`matching or rows` 会让未知 scope 拿到全表 **790** 格
  （该库 `coverage_cells` 共 790 = GLOBAL 395 + REAL_RUN 395，sqlite 只读数过），
  修后 `scope_key=NO_SUCH_SCOPE` → `total=0` + `note` 说明已知 scope。
- **GAP-E14（cell 无法自证）→ PARTIALLY_FIXED**：新增 `GET /api/coverage/{cell_id}/evidence`，
  成员来自 `cell_members()`（复用 `_claim_cell`/`_observation_cell` 的精确 join + 重算计数 + `level_rule`），
  **没有按 count 反向猜对象**；带 `why` 与 `consistency.in_sync`/`drift`。
  仍不自证的"这一格出自哪一次 CoverageCalculation、用的哪版规则"要补列 ⇒ 属 Level A ⇒ 已按 §3 规则停止，未改，`DEFERRED_RC1`。

### 本批保持未闭、但按名登记的条目（§4）

GAP-E12 / E13（Run 差异只有 POST、Golden 单次明细取不回）、GAP-E19（观测序列的 place/时间过滤确实被忽略）、
GAP-E20（候选行被删 + 作业仍在时 500）、GAP-E21（未知 group 仍 200 + null，应 404）——
**Level B 一行可修，本轮未动，逐条写了 remaining_gap**；E21 的缺陷仍在由探针复算确认（`ok: True` 表示"检查确实跑了并确认缺陷存在"）。
GAP-E15（地名几何）= `BLOCKED_EXTERNAL`：需 WHG/CHGIS 一类外部底图与授权，缺它地图只能是未定位带。
BLOCKED_CONTRACT 3 条全部标注 `requires_level_a: True`，未偷改 Level A（15 个锁定文件哈希在 `code_lock_gate` 里当场复算）。

### §1 反伪造终账（`reports/phase_e_anti_fabrication_final.json`）

扫描 16 文件 / 15 规则：**FAIL=0、WARN=1**；19 条基线 WARN 全部登记处置
（LABEL_NOW_VERIFIED 16 / PRESENT_AND_DISPOSITIONED 1 / NO_LONGER_EMITTED 2，后者为
`FAKE_MODEL_ID|flows/tools/ToolPages.tsx`、`MOCK_TAG|flows/shared/types.ts`，条目仍在账上不删）；
端点标签现值 **17 个**全部经 `client.ts` 段集相等核验；账本里 16 条 `ENDPOINT_LITERAL` 基线项全部转
`LABEL_NOW_VERIFIED`（17 是"当前代码中的标签数"，16 是"基线中的标签条数"，两个口径不同，不要当成同一个分数）。
校准套件 59/59（每条规则既能被打响也能不误响）。
唯一保留的 WARN 是 `DEMO_WORD|flows/shared/gaps.ts:35`（category=EXPLICIT_UNKNOWN）：
`pool_origin=DEMO_SEED_ONLY` 是后端原词（`hcis/backend/hcis/adapters/tres.py:648`），
出现在"地名几何未接入"的缺口说明里，用途是**声明不可用**而非冒充数据；同屏 fallback 写
"空间维一律显示未定位，绝不画点"。它没有被消掉，而是按 Owner §1 的四类口径登记为保留项。

### §6 定位精度：两类判定明确分离

`LOCATOR_REVERSE_TRACE = PASS`（抽样 40 条 Claim、走 12 条，断点 0，粒度全为 CHAR_RANGE）；
`PIXEL_REGION_TRACE = DATA_PRESENT_BUT_NOT_ON_ANY_CLAIM_LOCUS`（扫 10 个 version / 5,207 个 locus，
真实版面框只有 **3** 个，且**没有一个**落在 Claim 的 locus 上）。因此叠加框只在真有归一化 bbox 时可画，
其余显示"精确图像区域未记录"；**未做任何 bbox 估算，也未升级精度**。
（本批自查：`bboxOf` 只读 `image_region.bbox` 把 3 个真 `ocr_boxes` 说成"未记录"，属**低报真实可得精度**，
已改 `regionsOf`/`precisionOf`；同时删掉我自己加的"以声明粒度为上限"规则——它会**丢掉**真实精度。）

### §10 全站走查（不再硬编码 19）

路由自动枚举：declared 11 + parameterized 4 ⇒ **renderable 19 / tested 19 / skipped 0 / failed 0**，
19 屏逐屏"DOM 里有真实数据"证据齐全（`reports/phase_e_real_ui_sweep.json`）；
specials 12 项 `verdict=PASS`（`reports/phase_e_specials.json`，含 `sweep.auto_enumerated`、
`rq_to_sphere`（真实 rq=7638daea，nodes=21/edges=42，抽样回指成功 12）、`fact_to_evidence` 等）。
契约检查 **73 例 / 0 失败 / 5 警告**（较批 1 的 67 例新增逐键覆盖）。

### §11–§12 独立副本（`PHASE_E_AUDIT_REPORT.md`）

副本 `D:\AUDIT_E2`：独立 config / workspace / DB / 端口 / 浏览器 profile，
**未复用原树 Backend**，脚本与 UI 均不含 `D:/Project/...` 固定原树路径。
`verify_copy_identity.py`（文件数 + 字节 + 抽样 SHA256）判 `COPY_IDENTICAL`；
副本内重跑全部门禁，证据只来自副本自身目录。
§11.2 抓到真问题：**搬迁只改 `HCIS_WORKSPACE_ROOT` 不够** —— 副本 marker 仍写着原树绝对组件路径，
于是"独立副本"实际在服务原树的库。已重写 8 条路径，并补 `root_agreement`（解析后的根 vs marker 记录 vs 实际 DB 路径）
与 2 例测试 + UI 徽标；另抓到副本里残留一个旧哈希 bundle（`index-BBLHS_sB.js`），先清 dist 再复验才转绿。
§12.1 从副本干净重建 exe：`SPEC OK：收集 hcis 子模块 125 个`、`HCIS.exe 28,180,325 字节`、
身份 `MEASURED_MATCH 3/3`、真浏览器 12/12 PASS + 3 项 `SKIPPED_NO_DATA`（没有为了凑数把它写成通过）。

### 本批我自己的量具错误（不删历史）

1. **扫描器先假绿后假红**：前缀匹配把 16 个错标签判成"已核验"；改段集相等后又因绝对路径的首个空段
   集体 break 全部 16 条误判 FAIL；一行多端点时只查第一个。三处都由 59 例双侧校准逼出，账本记 1↔17 的摆动过程。
2. **处置重键把 19 条压成 9 条**（以 `rule|file` 建单值 dict，同键互相覆盖）⇒ 改成每键挂列表。
3. `tsc --noEmit -p tsconfig.json` 是 **no-op**（`files: []` + project references），换成 `tsc -b --force`
   立刻暴露 `Views.tsx` 里未定义的 `src()`。
4. `/api/gates` 首版在真实数据上 500：把 `sources` 当 dict（其实是 list）⇒ 修 + 加真实形状测试。
5. `ui_anti_fabrication_scan` 首版 `must_not` 放过 `path` 字段泄漏，靠 reader 载荷复核才发现。

### 结项后复量又抓到两处（2026-10-10，已如实回写报告）

6. **`root_agreement` 是恒红量具**：判据写成"marker 声明的组件必须落在解析根之内"，
   但 `LocalWorkspaceManager` 的类注释就写着 "Component paths may live elsewhere"，
   真机 bootstrap 的合法形状是"工作区目录 + 平级的 資料庫/史料庫"。用只读探针
   （`scripts/probe_root_agreement.py`，直接调产品函数）在三个实例上复量：
   原树 **0/6 在根内 → MISMATCH**、审计副本 **0/6 → MISMATCH**、exe 嵌套布局 6/6 → MATCH。
   ⇒ 它在每个正常实例上都红，等于没有检查；而我的两条测试都跑在嵌套 fixture 里，所以全绿没发现。
   修：判据改"是不是同一棵树"（互相包含，或同挂在 marker 自己根的父目录下），
   补反向测试 `test_root_agreement_tolerates_the_shipped_sibling_layout`；
   跨树用例仍断 `MISMATCH`（字段 `root_path` + `components_tree`），方向没放宽。
   `verify_code_lock.py` 仍 `PASS`（只动 Level B）；identity+gates+coverage **44 passed**。
   影响面核过：该字段不参与身份计票、无 gate 消费 ⇒ §2/§3 结论不变，但**我此前在
   `PHASE_E_STATUS.md` §6 与 `PHASE_E_AUDIT_REPORT.md` 把它写成 `MATCH` 是不实的**，两处已改为
   "10-09 实量 MISMATCH → 10-10 修正判据后复量 MATCH"。
7. **量具问的是另一个参数**：我第一轮用 `?scope=NO_SUCH_SCOPE` 探测回落行为，拿到
   `total=395 / fallback_applied=false`，看起来像"仍在静默回落"。实际路由参数名是 `scope_key`，
   `scope` 是被忽略的未知查询参数 ⇒ 走的是默认值 GLOBAL，那是**我的探测窗口指错**，不是产品缺陷。
   用 `?scope_key=NO_SUCH_SCOPE` 复测得到 `total=0` + `note`，§7 的"不回落"成立。
   顺带纠正草稿里把旧行为写成"395→7790"的错数：实为 **395→790**。

### 同日第二轮复量又抓到两条（2026-10-10）

8. **`adapters` 门禁恒红，从未量到过任何东西**：`gates.py` 里
   `from hcis.adapters.registry import health_all` —— 而 `health_all` 是 `AdapterRegistry` 的
   **方法**（`registry.py:190`），模块级入口叫 `get_registry()`。源码实例（`:18971`）与打包 exe
   两侧 reason 完全相同 ⇒ 不是打包陈旧，是产品缺陷。改为 `get_registry().health_all()` 并按
   真实形状取 `detail.components`（原来还把它当扁平 dict 遍历），异常分支状态由 `DEGRADED`
   改为 `FAILED`（量具自己坏了不该长得像"测出了降级"）。修后 exe 实测：
   `未就绪 7/13：deezymatch、external_benchmarks、internal_place_resolver、mapreader、mineru、paddleocr…`。
   配套测试断言"状态与 READY 计数互证"；我第一版还写死了状态闭集 `{READY, UNAVAILABLE}`，
   被真实数据打回（现场另有 `DEGRADED`、`RESOURCES_MISSING`），已改为不写死。gates **18 passed**。
9. **我的测试套件改写了用户机器上的全局配置指针（P1）**：`%APPDATA%\HCIS\app.json` 的
   `components.database` 变成 `Temp\pytest-of-手艺人\pytest-403\test_full_read_returns_real_by0\…`，
   `storage_state=IDENTITY_MISMATCH`（`_record_error` 写的）。产品有**四条**落全局指针的路径
   （`initialize/adopt/relocate/_record_error` 都调 `save()`），而 `tests/conftest.py` 里
   **没有任何** `HCIS_APP_CONFIG_DIR` 隔离，尽管它自己的 docstring 承诺
   "no test can touch a real user workspace"。
   处置：① 从真 marker 重写指针（`workspace_id` 复原 `74f72c14…`→`cdb97444…`，组件 6/6 存在），
   受损原件备份为 `app.json.damaged-20261010.bak`，脚本 `scripts/repair_global_pointer.py`；
   ② conftest 加会话级 autouse 守卫 `global_pointer_untouched`（快照真实字节 → 隔离 env →
   收尾字节比对）；③ **校准该守卫不是恒绿**：临时探针直接给真实文件尾 append 3 字节，
   守卫如实报红 `before=852B after=855B`，随后从快照还原并删除探针。
   全量套件两次跑完后指针哈希仍等于修复后的快照（`89e4adce425ade5f`）。
   这也解释了 §3 里 `2/3` 与后来 `3/3` 的差别：**指针文件在不在**是第三个变量。
   `verify_code_lock.py` 三处修正后均 `PASS`（全在 Level B）。

### 同日第三轮（台账与生成语）

10. **台账重建把"连不上后端"当成"量到不合格"**：`phase_e_gap_status.py` 用
    `"FIXED" if st == 200 else "NOT_IMPLEMENTED"`，传输失败时 `st=None` ⇒ 判成 NOT_IMPLEMENTED。
    我按清理计划停掉审计后端后跑了一次，**7 条已登记的 FIXED 被静默改写**（FIXED 12→5），
    `checks_failed` 同时冒出 7 条。已修：`http_json`/`nbytes` 只在
    `URLError/OSError/TimeoutError` 时记 `TRANSPORT_FAILURES`，`/health` 预检不过 **或** 收尾仍有
    传输失败就 `return 3` **不写盘**（处置表保持上一份真量测结果）。校准这个新守卫又暴露一次假阳性：
    字节出口返回 PDF，被 `json.loads` 拒绝 → 被判成"连不上"，改用只取状态码的 `http_status()`。
    对活后端（`:18973`）重量后回到基线：**FIXED 12 / PARTIALLY_FIXED 10 / NOT_IMPLEMENTED 19 /
    BLOCKED_CONTRACT 3 / BLOCKED_EXTERNAL 1**，45 条、11 项机械复核 0 失败、`transport_failures=[]`。
11. **生成语里有一句写死的话**：GAP-E16 证据固定印"本实例是副本工作区 ⇒ 按设计 403"，
    同一探针在原件工作区量到的是 200，那句话就变假。改成按本次实测生成：
    `content → 200（本实例直接给原件字节：8109994 字节）`，403/410 才用拒绝话术。
12. 指针修复后的当前工作区实量：`/api/storage/identity` → `MEASURED_MATCH 3/3`、
    `consistent=true`、`root_agreement=MATCH`（三票同值 `cdb97444…`）；
    `real_run_gate_report` 仍 `NOT_MEASURED`（不继承旧 PASS 未受影响）。
    这说明 §3 的 `2/3` 与 `3/3` 差的是"**全局指针在不在、说的是不是同一个工作区**"这第三个变量，
    三种状态都是读出来的。
