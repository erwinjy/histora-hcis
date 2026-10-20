# REAL_UI_API_CONTRACT_MATRIX — Phase E §6

**读法**：每行是一个"界面上真的会显示出来的字段"。列依次为
`UI 字段 → 端点 → 响应键 → Domain 对象/列 → 真相源 → Provenance 呈现 → 空态 → 错误态 → 判定`。

**判定词表**（只有这五种，没有"大概可以"）：
- `BIND` — 端点与键都存在，可直接绑定，前端不再持有值
- `BIND-AGG` — 值必须由后端聚合端点给出，前端不得自行计数
- `GAP` — 界面要显示的东西后端没有出口 → 进 `UI_CONTRACT_GAP_REPORT.md`，UI 显示"未计算/未接入"
- `FORBID` — 前端算出来会构成伪造（假 bbox、假置信、假关系）→ 必须删除，不留 fallback
- `N-A` — 该字段按合同就该显示"未计算"（后端表存在但无写入者）

**全局事实**（决定很多行的判定）：
1. 前端目前**零网络调用**（全仓无 fetch/axios/XHR），所有 `GET /api/…` 字符串只是 `ProvenanceTag` 的装饰文本。
2. 路由前缀：业务侧 `/api/*`；模型目录 `/models/*` **且** `/api/models/*`（`main.py:81-84` 别名）；模型控制 **只有** `/model-control/*`（无 `/api` 别名）。`GET /health` 无前缀。
3. `philology` 路由文件不存在 ⇒ `place_aliases.json` 的 31 条地名永远无法经 HTTP 取得（`main.py:36` 长期 `mounted:false`）。
4. `api/views.py:17-22` 的 `locator_dict` **不含 `SourceLocation.id`、不含 `locator_json`（即不含 bbox）**；而 `/api/sources/{sv}/reader` 的 `locations[].locator` 与 `/api/sources/locations/{id}` 的 `locator` **会**带出 `locator_json`（含 `image_region.bbox`、`ocr_boxes`）。⇒ 版面坐标只能从这两个端点取，不能从 evidence_ref 取。
5. `GET /api/research/questions/{question_id}` 在库里存在任意 CoverageCell 时抛 `AttributeError` → 500（`services/research.py:53-54`；`.server.log:2,82` 两次同样 traceback）。真实工作区有 396 个 cell ⇒ **该端点当前必然 500**。

---

## 0. 全局 chrome（每一屏都显示）

| UI 字段 | 端点 | 响应键 | Domain | 真相源 | Provenance | 空态 | 错误态 | 判定 |
|---|---|---|---|---|---|---|---|---|
| `workspace <id>` | `GET /api/storage/status` | `status()` 内 workspace 标识 | RuntimeContext | 工作区 marker + DB `hcis_meta` | 端点标签 | 未解析→不显示 | 503 `STORAGE_UNAVAILABLE` | **BIND**（现值 `83223f7d` 为伪造，必须删） |
| `app 0.2.0 / schema 0002` | `GET /api/storage/status` | 版本字段 | — | BUILD_MANIFEST / 环境 | 端点标签 | — | 503 | **BIND** |
| `作业 N running` | `GET /api/jobs?status=RUNNING` | `jobs[]` 长度 | Job | 表 | 端点标签 | `jobs:[]` → 显示 0 | — | **BIND-AGG**（前端不得用常量 0） |
| `derived gen=N` | `GET /api/derived/status` | `derived_states` / `layers[]` | DerivedState | 表 | 端点标签 | 计数 0 | — | **BIND-AGG**（现值 `gen=3` 为伪造字面量，删） |
| `Gate I …` | 无 | — | — | `reports/real_run_metrics.json` | 文件引用 | — | — | **GAP-E9**（门禁结果无 HTTP 出口；UI 只能标"来自交付报告，非实时"） |
| `STORAGE READY` 常绿点 | `GET /api/storage/status` | 状态 | — | Runtime | 端点标签 | — | 503 | **FORBID**（现在是无条件硬编码的绿点，必须改为按状态着色） |

## 1. `/` SphereHome（球形知识体）

| UI 字段 | 端点 | 响应键 | Domain | Provenance | 空态 | 错误态 | 判定 |
|---|---|---|---|---|---|---|---|
| 节点集合（当前 78 个） | `GET /api/graph` | `nodes[].{node_id,label,kind,status,evidence_refs}` | 多类投影 | 端点标签 | `nodes:[]` | — | **BIND**，但见下两行 |
| 节点按研究问题作用域过滤 | — | — | — | — | — | — | **GAP-E2**：`scope` 参数只用于挑快照文件、不做任何过滤；无按 `research_question_id` 取子图端点 |
| 节点 `kind`（决定形状） | `GET /api/graph` | `nodes[].kind` | — | 需实测 | 可能为 null | — | **BIND-需实测**：`search.py:138-145` 有 `kind` 键，但 NetworkX 投影把类别写进 `label`（`graph_networkx.py:397-409`）⇒ 落地前必须用真实响应验一次，缺则退化为 `entity_type` |
| 节点维度簇位置（`dim` 0–11） | — | — | — | — | — | — | **GAP-E3**：12 维未落库（`CoverageCell.dimensions_json` 只有 5 键；`services/coverage.py:20-21` 声明的 8 维不入库）⇒ 球面角度无真实归属，只能显示"未标注维度" |
| 节点 `mentions`（→ 半径大小） | `GET /api/graph` | `nodes[].evidence_refs` 长度 | Evidence | 端点标签 | `[]` → 0 | — | **BIND-AGG**（现值 9–128 与 46 个 `fnv` 合成节点全部删除） |
| 节点 `status`（→ 颜色） | `GET /api/graph` | `nodes[].status` | Claim/FactCandidate | 端点标签 | null → 灰"未知" | — | **BIND** |
| 节点 `clusters`（→ 独立性） | `GET /api/independence/clusters` | `clusters[].members` | IndependenceCluster | 端点标签 | `clusters:[]` | — | **BIND-AGG**；但 `evidence_ref.independence_cluster` 恒 `"—"`（`api/views.py:81`）⇒ 逐证据仍 **GAP** G-EV1 |
| 节点 `year`（→ 时间生长） | `GET /api/timeline` | `events[].{year,normalized_start,time_status}` | HistoricalDate | 端点标签 | `events:[]` | — | **BIND**，且**必须**区分 `time_status`：`UNKNOWN` 不得当作某一年 |
| 边（当前 212 条"视图自推"） | `GET /api/graph` | `edges[].{relation,edge_type,confidence,evidence,derived}` | SourceRelation / DependencyEdge | 端点标签 | `edges:[]` | — | **BIND**；**FORBID** 现在的 `|Δyear|≤3 且维度相邻` 生成规则（§13 禁止为布局造关系）。视觉力可保留但**不得画成语义边** |
| `已生长出 N 个对象 · M 条关系` | 同上 | `node_count` / `edge_count` | — | 端点标签 | 0 | — | **BIND-AGG**（后端已给计数键，前端不再自己 filter） |
| 三簇"未计算"空位 | — | — | Belief/Decision/CausalRelation/Scenario | — | 恒空 | — | **N-A**（表存在、`enabled=False`、无写入者无端点）→ 保留空位显示，文案引 G-S1/G-C1 |
| `取年失败 N 条` | `GET /api/timeline` | `unresolved_dropped` | — | 端点标签 | 0 | — | **BIND**（真值来自后端计数，不再前端 filter） |
| 时间带 1628–1644 | `GET /api/timeline?date_from=&date_to=` | 入参 | — | — | — | — | **BIND**；但默认值不得硬编码成"晚明"，应由 `/api/research/questions` 的 `scope.time` 决定 |

## 2. `/object/:id` ObjectDetail

| UI 字段 | 端点 | 响应键 | Domain | 空态 | 错误态 | 判定 |
|---|---|---|---|---|---|---|
| 标题 / 状态 chip | `GET /api/fact_candidates/{fact_id}` | `{statement,status,confidence}` | FactCandidate | — | 404 `FACT_NOT_FOUND` | **BIND**（`statement` 尾附"由记录字段拼装，非原文句子"，正好是我们要显示的语义） |
| `last_recalculated_at` | 同上 | `last_recalculated_at` | — | — | — | **GAP-E4**：`FactCandidate` 无 `updated_at` 列（`domain/models.py:178-186`），该键**恒回落 `created_at`** ⇒ UI 不得称"最后重算时间" |
| 支持/反证证据列表 | 同上 | `supporting_evidence[]` / `contradicting_evidence[]` | Evidence + evidence_ref | `[]` | — | **BIND**（元素可为 null，前端必须容 null） |
| 缺失证据 | 同上 | `missingness` | MissingnessState | null | — | **BIND**，null 时显示"未评估" |
| `alternative_explanations` | 同上 | 恒 `[]` | AlternativeExplanation | 恒空 | — | **N-A**（`knowledge.py:638` 硬编码空数组）→ UI 显示"未建立（G-K1）" |
| 独立性簇 | 同上 | `independent_clusters[].{cluster_id,label,members}` | IndependenceCluster | `[]` | — | **BIND**；但 `/api/entities/{id}` 的 `independent_clusters[].members[].relation/status` 是**硬编码占位**（`entity_resolution.py:411-427`）⇒ 该两处不得当真实关系显示 |
| 原始来源数 / 独立簇数 | 同上 | `raw_source_count` / `independent_cluster_count` | — | 0 | — | **BIND-AGG** |
| 主张表：主词/谓词/状态/置信/文本 | `GET /api/claims/{claim_id}` | `{subject_ref,predicate,epistemic_status,confidence,text,quote}` | Claim | `text` 永非 null | 404 `CLAIM_NOT_FOUND` | **BIND** |
| 主张表：定位 | 同上 | `locator_label` / `source_location_id` / `location.{page,block_id,char_start,char_end}` | SourceLocation | 无 location 时 `locator_label="无位置记录"`、`location` 全 null | — | **BIND** |
| 主张表：`layer_provenance` | 同上 | `{layer_id,chain,extracted_from,is_translation}` | TextLayer | — | — | **BIND**（这正是"Observation≠Interpretation"的落点） |
| 主张表：`evidence[]` | 同上 | `[{id,type,confidence}]` | Evidence | `[]` | — | **BIND**，但只有 3 键 |
| **按 Evidence id 反查该证据对象** | — | — | Evidence | — | — | **GAP-E5（断链）**：全仓无 `GET /api/evidence/{id}`；`evidence_id` 还有四种不同语义（`claim:{id}` / `ev:{id}` / `ev-mention:{id}` / 真实行 id）⇒ 见 §9 的 1–2 击链验证 |
| 纪年行 | `GET /api/sources/{sv}/reader` | `dates[].{original,system,reign,reign_year,normalized,rule,confidence}` | HistoricalDate | `[]` | — | **BIND**；`normalized` 是二元数组且元素可为 null；`rule` 在解析失败时是合成串 `CALENDAR_UNRESOLVED`（`services/knowledge.py:301-302`）⇒ 不得显示成"规则 id" |
| 度量行 | 同上 | `quantities[].{original_value,original_unit,type,normalized,normalized_unit,rule}` | HistoricalQuantity | `[]` | — | **BIND**；**reader 侧无 confidence** → §24 要的那一项 **GAP-E6** |
| 异文 | `GET /api/variants/{group_id}` | `{normalized_locus,readings[],distinct_types[]}` | TextualVariant/VariantGroup | **不 404**：group 不存在时 200 + `normalized_locus:null` | — | **BIND**，但必须自己判 null（不能用 404 当空态） |
| 来源批评 | `GET /api/sources/{sv}/reader` | `criticism{authenticity_status,independence_status,known_biases,transmission_notes,survival_bias_notes,confidence}` | SourceCriticismProfile | 无 profile 时固定 `NOT_ASSESSED/UNKNOWN/[]/null/null/0.0` | — | **BIND**（"NOT_ASSESSED" 与 "UNKNOWN" 是后端原词，UI 不得改写成"未评估"以外的词） |
| 页脚 `DataSourceStrip` 7 项 | — | — | — | — | — | **FORBID**：整块是前端自述，接入后应改为"逐字段端点标签"，删掉自陈式列表 |

## 3. `/reader/:id` Reader

| UI 字段 | 端点 | 响应键 | 空态 | 判定 |
|---|---|---|---|---|
| 版本头（sha/filename/edition/privacy/license/metadata） | `GET /api/sources/{sv}/reader` | `version{id,sha256,filename,edition,privacy_class,license,metadata}` | — | **BIND**（现在 `sha256 23b828d4…6426` 与"明季北略 卷13"是**错配伪造**，删） |
| 层列表 + 哪些层存在 | 同上 | `layers[]`、`layer_types_available[]` | `[]` / `[]` | **BIND** ⇒ §11"存在的层可选、不存在的层显示 unavailable"直接可做，且**不得自动生成缺失层** |
| 层元数据 generator/model/version/conf/parent | 同上 | `{generated_by,model_version,confidence,parent_layer_id}` | 各自可 null | **BIND**；`created_at` **不在响应键里** → **GAP-E7** |
| 层类型词表 | — | 枚举 `core/enums_ext.py:48-54` | — | 6 类：`ORIGINAL_IMAGE/TRANSCRIPTION/OCR/NORMALIZED_TEXT/TRANSLATION/MODERN_LANGUAGE_EXPLANATION` ⇒ §11 要的六层与后端枚举**完全一致**，UI 词表照抄 |
| 正文 | 同上 | `segments[].{id,type,content,location_id,layer_id}` | `[]` | **BIND** |
| 影印像素 | 同上 | `page_image{kind,path,page}` | `path` 是**服务器本地绝对路径**；非图非 PDF 时 `null` | **GAP** G-R1（无 HTTP 字节出口）⇒ 继续显示降级，不得放假图 |
| **行框 bbox** | 同上 / `GET /api/sources/locations/{id}` | `locations[].locator`（= `locator_json`，内含 `image_region.bbox`、`ocr_boxes[]`、`granularity`、`char_offsets`） | 无 bbox 时该键缺席 | **BIND** ⇒ §10 反向高亮可行，且必须按三档降级：有 bbox→画框；只有 char 范围→画行；只有 page→**显示"精确区域未知"** |
| 反查：某 location 上的主张 | `GET /api/sources/locations/{location_id}` | `claims[]{id,predicate,epistemic_status}`、`layers[]`、`text` | `[]`；`text` 可为 null；`version` 可为 null | **BIND** |
| 层溯源链 | `GET /api/sources/layers/{layer_id}/trace` | `{chain[],is_derived,original_layer,rule}` | 空链→**404 `LAYER_NOT_FOUND`** | **BIND**（404 要显示成"该层无溯源"，不是崩） |
| 校验和 | `GET /api/sources/{sv}/fixity` | `{outcome:"MATCH"|"DRIFT",expected,actual,path}` | 异常时**另一形状** `{status:"STORAGE_UNAVAILABLE",reason}` 且 HTTP 200 | **BIND**，但必须做**双形状判别**（形状陷阱） |
| 版心/页码噪声行 | — | — | — | **N-A**：OCR 竖排未重排、首末页有 `(4)`/`91` 噪声（`KNOWN_LIMITATIONS.md:53`）⇒ 不得当作正文 |

## 4. `/rq(/:id)` RQWorkspace

| UI 字段 | 端点 | 响应键 | 判定 |
|---|---|---|---|
| 问题列表 | `GET /api/research/questions` | `questions[]{id,question,status,scope}` | **BIND** |
| 问题详情（作用域/时间/地点） | `GET /api/research/questions/{id}` | `scope_json{time,place,entities}` | **BLOCKED**：**该端点当前必然 500**（有 CoverageCell 即炸）→ **GAP-E1**，修 `services/research.py:53` |
| 假说列表 | 同上 | `hypotheses[]{id,statement,status,evidence,falsification_conditions}` | **GAP** G-H1：无独立列表端点，且父端点 500 |
| 假说支持/反驳/缺失计数 | `GET /api/research/hypotheses/{id}/evidence` | `{supporting[],contradicting[],missing[],independent_support_clusters,independent_contradicting_clusters,confidence,falsification_conditions,source_gap_ids}` | **BIND**，但 `supporting/contradicting/missing` 是**裸 ref 字符串**（`services/research.py:111-113`）⇒ 解析不到时静默空 → **GAP** G-H3 |
| 假说 `hypothesis_type` | — | — | **GAP** G-H2：入参收了就丢、表无该列 ⇒ UI 不得显示该字段 |
| 证伪条件是否被判定 | — | — | **N-A** G-H4：`falsification_conditions` 只是 list，无引擎消费者 |
| 覆盖摘要 / open_gaps | 同 `questions/{id}` | `coverage_summary` / `open_gaps` | **BLOCKED**（同一 500） |
| 关联 Run | 同上 | `research_run_ids[]` | **BIND**（父端点修好后） |
| "并置不裁决"（不输出单一最可能假说） | — | — | **FORBID**：前端不得按证据数算"AI 信心"（§20）；`confidence` 只能取后端返回值 |

## 5. `/timeline`

| UI 字段 | 端点 | 响应键 | 判定 |
|---|---|---|---|
| 条目 | `GET /api/timeline?date_from&date_to&place&limit` | `events[]{item_id,kind,label,original_time,calendar_system,reign_title,reign_year,normalized_start,normalized_end,time_status,rule_version,confidence,year,year_end,place,places,version_id,location_id,claim_count}` | **BIND** |
| `evidence` 键 | 同上 | **可能整个不存在**（`search.py:90-92` 条件赋值） | **BIND-需容缺键**（不得 `x.evidence.length` 直接取） |
| 模糊时间 | 同上 | `time_status ∈ INFERRED/CONFIRMED/UNKNOWN` + `original_time` 原文 | **BIND** ⇒ §16 要求"range/approximate/uncertain + 保留原始表达"直接可满足 |
| `total` / `unresolved_dropped` | 同上 | 同名键 | **BIND-AGG** |
| 数据集派生序列 | `GET /api/datasets/{sv}/observations` | `observations[].{variable,original_value,numeric_as_recorded,time,place}` | **BIND**；但**无 place/时间过滤**（G-T2）⇒ 跨版本序列只能前端合并 → 前端合并即 **FORBID**，标 G-T2 |
| 事件类条目 | `GET /api/events` | `events[]{event_id,label,event_type,time_start,time_end,status,confidence}` | **BIND** |
| 状态列（现在 18 条里 12 条被无据升为 PROBABLE） | — | — | **FORBID**：必须改用后端 `time_status`/`status` 原词，删三分支默认 |
| `定位 →` 一律 `/object/N9` | — | — | **FORBID**：必须用 `ref_id`/`location_id` 真 id（§15 禁止用数组 index/文本当主键） |

## 6. `/coverage`

| UI 字段 | 端点 | 响应键 | 判定 |
|---|---|---|---|
| cell 列表 | `GET /api/coverage?scope_key=` | `cells[]{id,dimensions,source_count_raw,source_count_independent,claim_count,observation_count,coverage_level}`、`total`、`rule` | **BIND** |
| 12 维 × 时间带矩阵 | — | `dimensions` 只有 5 键：`dimension(claim|observation)`、`bucket="<年桶>|<place>"`、`scope_key`、`source_types[]`、`evidence_families[]` | **GAP** G-CV1 ⇒ 矩阵必须改成"后端真有的两类 × 年桶"，12 维那版删除 |
| 筛选无命中 | 同上 | **回落返回全部**（`research.py:86` `or rows`），`total` 也一起变 | **FORBID** 把回落当筛选结果 ⇒ **GAP-E8**（要求 `cells:[]`+`matched:0`）；过渡期 UI 必须显示"该 scope 无匹配，以下为全量回落" |
| cell 点击后"为什么是这个等级" | 同上 + `GET /api/coverage/certainty` | `{factor,level,cells,raw_source_count,independent_cluster_count,reason}` | **部分 BIND**：`reason` 有（"weakest matching cell has N independent cluster(s)"）；**last calculation / resolution / 所属 ResearchRun** → **GAP** G-CV2（`CoverageCalculation` 表无读端点） |
| missing families | — | — | **GAP**：cell 只有 `evidence_families`（有），无"缺失族" |
| certainty 三档百分比（现在 31/38/45%） | `GET /api/coverage/certainty` | 单个 `{factor,level}` | **FORBID**：后端只给**一个**最弱 cell 的 factor/level，不给分布百分比 ⇒ 现有三个百分比是凭空捏造，删 |

## 7. `/conflicts`

| UI 字段 | 端点 | 响应键 | 判定 |
|---|---|---|---|
| 冲突组列表 | `GET /api/conflicts` | `conflicts[]{id,topic,status,member_count}` | **BIND**（真实 321 组，UI 现在只显示 3 组伪造） |
| 组详情 | `GET /api/conflicts/{id}` | `{conflict_id,topic_key,status,member_count,sides,summary,members[],genealogy_note,minority_readings[],adjudications[],unresolved_missingness,display_rule}` | **BIND**；`sides` = 签名种类数（`/api/events` 里的 `conflicts[].sides` 则**恒 null**） |
| 成员原文 | 同上 | `members[].{ref_id,ref_kind,label,stance,evidence,weight_note}` | **BIND**；`ref_kind=FACT_CANDIDATE` 成员的 `evidence` **恒 null** |
| 出处标题/版本 | 同上 | `members[].evidence.{source_title,version_id,edition,locator_label}` | **BIND**；`independence_cluster` 恒 `"—"` → G-EV1 |
| 裁决 | 同上 | `adjudications[]{adjudication_id,decision,rationale,adjudicated_at,by,lock_level,evidence_refs}` | **BIND**；注意 `/api/adjudications` 的 `evidence_refs` **恒 `[]`**，真值在 `evidence_ref_ids` |
| `display_rule` | 同上 | `"side by side; the minority reading is never hidden"` | **BIND**（后端已给原则句，UI 直接显示，不再自写"并存不裁决"） |

## 8. `/entities` 与 `/object`（实体侧）

| UI 字段 | 端点 | 响应键 | 判定 |
|---|---|---|---|
| 列表 | `GET /api/entities?query&entity_type&limit` | `entities[]{entity_id,id,type,entity_type,label,canonical_label,status,confidence,canonical_entity_id,mentions,source_count_raw,source_count_independent,claims}`、`total` | **BIND**（per-entity mentions/claims 计数后端已给，前端不得造） |
| 详情 | `GET /api/entities/{id}` | `{entity,aliases[],mentions[],claims[],events[],timeline[],unresolved_candidates[],independent_clusters[],provenance,evidence[],source_count_raw,source_count_independent,merge_split_audit[]}` | **BIND** |
| 实体 `provenance` | 同上 | `{provider,model_name,model_version,prompt_version,rule_version,extraction_run_id,created_at,derived,note}` | **BIND**（这正是历史上出过"硬编码假 provenance"的地方 → §19 逐键契约测试必查） |
| `independent_clusters[].members[].relation/status` | 同上 | 硬编码 `null`/`"UNKNOWN"` | **N-A**：不得显示成真实关系 |
| timeline 条目 | 同上 | `timeline[].{item_id,kind,...}`，事件条目 `normalized_*=None,time_status="UNKNOWN"`；`item_id` 是 `tl-claim:…` **合成串** | **BIND-需容**；跨视图主键**不得**用 `item_id`（§15） |
| 归并候选 | `GET /api/entities/{id}/candidates` | `{entity_id,label,candidates[],note}` | **BIND**；两种来源形状不同（内部含 `distinct_versions`，外部含 `external_candidate_id/license` 且 `mentions:0`） |
| 归并提案 | `GET /api/entity-resolution/proposals` | `{candidate_entities,merge_proposals[],auto_merge_performed}` | **BIND** |
| 地名几何 | — | — | **GAP** G-M1：无 `Place` 模型、无 `/api/places`；几何只在 `GET /api/external/candidates?kind=PLACE` 的 `payload.geometry`（Wikidata，带 `MODERN_ONLY` 警告）⇒ **禁止**画点 |

## 9. `/tools/acquisition`

| UI 字段 | 端点 | 响应键 | 判定 |
|---|---|---|---|
| 候选 | `GET /api/acquisition/candidates?provider_id&mode&auto_download_only&limit` | `{count,candidates[]{candidate_id,provider_id,external_id,persistent_identifier,title,acquisition_mode,relevance,rights,landing_url,media_url,duplicate_status,retrieval_method}}` | **BIND**（现在 5 行的站点名/URL 全是硬编码，删） |
| 候选详情 | `GET /api/acquisition/candidates/{id}` | `{candidate:<整行列>,jobs[],dedup[]}` | **BIND** |
| Provider 健康 | **`POST /api/acquisition/health`** | `{providers{pid:{...}},blocked_external[],rate_limit_state{},at}` | **BIND**，但**方法错**：UI 现在写 `GET /acquisition/health` → 不存在 ⇒ 必须用 POST |
| Provider 目录 | `GET /api/acquisition/providers` | `registry_snapshot()`：`{registry_version,bundle_registry,provider_count,protocols_in_use,blocked_external[],discovery_only_default[],providers[25 键],build_versions}` | **BIND** ⇒ §21 的六态（configured/available/offline/blocked external/rights blocked/discovery only）都有对应字段 |
| 缺口 | `GET /api/acquisition/gaps?status&limit` | `{count,gaps[]{id,gap_type,description,dimension,severity,status,related_refs}}` | **BIND**（与 `/api/gaps` 键集不同，勿混用） |
| 作业 | `GET /api/acquisition/jobs/{id}` | 扁平 11 键 + `events[]`；`state ∈ AcquisitionState`（含 `BLOCKED_RIGHTS/BLOCKED_AUTH/DISCOVERY_ONLY`） | **BIND** |
| 下载证据链 | `GET /api/acquisition/evidence/{job_id}` | 15+3 键，含 `robots`、`rights`、`why_allowed`、`file{path,sha256,bytes}`、`provenance` | **BIND**；该端点在候选行被删时 **500**（`acquisition.py:335` 无 None 检查）→ 前端必须容 500 |
| 限额 | `GET /api/acquisition/limits` | `{per_provider{name:{config,stats,recent_events}},defaults{}}` | **BIND** |
| watches | `GET /api/acquisition/watches` | `{count,watches[]}`，`status` RC0 恒 `"HOOK_ONLY"` | **N-A**：显示"仅挂钩子，未运行" |
| `ROBOTS_DISALLOWED` | — | 只在 `metadata_json._robots_verdict` / `robots` 键 | **BIND**，但它是**字符串前缀**（`ROBOTS_DISALLOWED:<url>`），不是枚举 ⇒ UI 要按前缀解析 |

## 10. `/tools/models` 与 `/tools/model-control`

| UI 字段 | 端点 | 响应键 | 判定 |
|---|---|---|---|
| Provider 列表 | `GET /models/providers` | `providers[]{provider_id,name,provider_type,base_url,locality,enabled,secret_configured,models[],model_count,rc0_realized,…}` | **BIND**；`updated_at` 恒 null |
| 模型目录 | `GET /models/profiles?provider_id&locality&enabled_only` | `models[]`（26 键，含 `capabilities`、`tier`、`benchmark_score`、`last_health`） | **BIND** |
| 路由策略 | `GET /model-control/routing` | `{policies[],task_classes[],modes:["FIXED","PREFERRED_WITH_FALLBACK","AUTO"]}` | **BIND**；`policies` **永不为空**（seeded），条目带 `seeded_default:true` ⇒ UI 必须显示"种子默认，未人工配置" |
| 单次决策 | `GET /model-control/routing/{tc}/decision?privacy_class` | `{blocked,rejected_reason,candidates[],rejected[],ordering_keys}` | **BIND**；隐私阻断 → **HTTP 403** `{code:"BLOCKED_PRIVACY_POLICY"}` ⇒ §22 的"真实显示、不回落云"有原生支持 |
| 预算 | `GET /model-control/budget` | `{policies[],spend{today_all,today_cloud,month_all,month_cloud}}` | **BIND** |
| 调用记录 | `GET /model-control/calls` | `calls[]`（31 键，含 `privacy_class`、`status`、`usage_unavailable`、`estimated_cost`） | **BIND** |
| 基准 | `GET /model-control/benchmarks` | `{runs[],benchmark_id,benchmark_version,epistemic_status:"ROUTING_SIGNAL_NOT_HISTORICAL_TRUTH"}` | **BIND**（后端自带认识论免责句，UI 应原样显示） |
| Ollama 探测 | `GET /models/ollama/discover?base_url&persist=false` | 三种形状（不 READY / READY / 已持久化） | **BIND**，必须三形状判别 |
| 密钥状态 | `GET /models/secrets/status` | `{backend,scheme,persistent,providers_with_secrets,refs[],note}` | **BIND**（永不回传密钥值） |
| 前缀事实 | — | — | **纠正 F-1**：`/api/models/*` 别名**确实存在**（`main.py:81-84`）；缺别名的是 `/model-control/*`。UI 里"不存在 /api 别名"的说明**部分失真**，须改 |

## 11. `/tools/runs` `/tools/golden` `/tools/audit` `/tools/storage`

| UI 字段 | 端点 | 响应键 | 判定 |
|---|---|---|---|
| Run 列表 | `GET /api/research/runs` | `runs[]{id,query,question_id,evidence_set_hash,routing_policy_version,created_at}` | **BIND**（现在 3 行 ID/时间戳/门禁全伪造，删） |
| Run 详情 | `GET /api/research/runs/{id}` | `{run{…,result},manifest|null,snapshot|null}`；`manifest` 17 键含各类 hash 与 `application_version`；`snapshot` 只有 `{content_hash,counts}` | **BIND**；`manifest/snapshot` 可为 **null** |
| Run 差异 | **`POST /api/research/runs/diff`** | 8 键 `{added_sources,removed_sources,changed_claims,changed_observations,changed_models,changed_routing_policy,changed_third_party_lock,conclusion_changes,explanation}` | **BIND**；`changed_claims[].{a,b}` 只是 **hash 前 12 位** → 条目级 diff **GAP** G-RR2；无 GET 化 → G-RR1 |
| 不可比较 | 同上 | 409 `RUN_NOT_COMPARABLE` | **BIND** |
| Golden 案例 | `GET /api/golden/cases` | `{cases[]{id,task_class,input,expected,version},task_classes[]}` | **BIND**；**该 GET 有副作用**（空表时 seed 写库）⇒ UI 不得声称"只读预览" |
| Golden 运行 | `GET /api/golden/runs?component=` | `runs[]{id,component,from,to,pass_rate,decision,failed,passed,hallucinated,run_at}` | **BIND** ⇒ 真实数字是 **7/7/0、hallucinated 0**，UI 现在的 5 例 2 失败是**凭空捏造**，删 |
| 单次运行明细 | — | — | **GAP** G-RR3：无按 id 端点，`per_task/threshold/notes` 取不回 |
| 审计事件 | `GET /api/audit?object_ref&event_type&limit` | `events[]{entry_id,at,actor,action,object_ref,object_label,before,after,reason,evidence_refs,evidence_ref_ids,details}` | **BIND**；`before/after/reason` 是"字符串或 null"（dict 被 `json.dumps` 截 400） |
| 裁决 | `GET /api/adjudications?object_ref` | 17 键；`evidence_refs` **恒 `[]`** | **BIND**，取 `evidence_ref_ids` |
| 依赖 | `GET /api/dependencies/{ref}` | `{ref,upstream[],downstream[]}`；无匹配→两个空数组，**不 404** | **BIND** |
| 派生状态 | `GET /api/derived/status` | `{stale{stale_total,by_type,examples[]},artifacts,derived_states,edges,layers[5]}`；`layers[].stale` 可为 **null**（=无法量测） | **BIND**；`stale:null` 必须显示"未量测"而不是 false |
| 派生重置 | `POST /api/derived/reset` | — | **BIND**（§23 要求生产调用方 + 回归测试） |
| 原始产物 | `GET /api/raw-outputs?kind&limit` | `{artifacts[]{id,kind,component,component_version,model_version,prompt_version,schema_valid,path,sha256,diagnostics},note}` | **BIND**；SQL limit 后才按 kind 过滤 ⇒ **会少返回**，UI 不得显示"全部" |
| 工作区状态 | `GET /api/storage/status` | `get_runtime().status()` | **BIND**（三方身份字段以实际返回为准，落地前实测） |
| 备份 | `GET /api/workspace/backups` | **三种形状**（无 workspace / 目录不存在→只有 `backups` / 正常→带 `directory`） | **BIND-需容缺键** |
| 模块健康 | `GET /api/system/modules` | 含 `OPTIONAL_STATUS`（philology 恒 `mounted:false`）与 `adapters.summary.resources_missing` | **BIND** ⇒ §21"blocked external"与 `RESOURCES_MISSING` 的真出口在这里，不在 acquisition 路由 |

## 12. 跨视图主键（§15 的硬约束）

| 用途 | 必须用的真 id | 禁止用的 | 依据 |
|---|---|---|---|
| 球 → 对象 | `node_id`（graph）→ 再解析到 `fact_candidate_id` / `claim_id` | `label`、数组下标 | `search.py:138-145` |
| 对象 → 主张 | `claim_id` | `text` 前缀 | `knowledge.py:326-334` |
| 主张 → 定位 | `source_location_id` / `location.id` | `locator_label` 字符串 | `knowledge.py:453,505` |
| 定位 → 版本 | `location.source_version_id` | 文件名 | `sources.py:192` |
| 证据 → ? | **无端点** | 用 `evidence_id` 猜 | GAP-E5 |
| 时间条目 → 对象 | `ref_id`（+`kind`） | `item_id`（`tl-claim:…` 合成串） | `search.py:72-92`、`entity_resolution.py:380,393` |
| 实体 → 归并 | `entity_id` | `canonical_label` | `entity_resolution.py:296-297` |
| 假说 → 证据 | `hypothesis_id` + 后端解析出的对象 | 裸 ref 字符串直接当 id | `services/research.py:111-113` |

---

## 汇总（实算，不是估计）

| 判定 | 行数 | 含义 |
|---|---|---|
| BIND | 62 | 可直接绑定真实端点 |
| BIND-AGG | 7 | 必须取后端聚合计数 |
| BIND-需容缺键/多形状 | 5 | 端点有但形状不稳定（fixity / backups / timeline.evidence / datasets 异常路径 / ollama discover） |
| GAP | 14 | 后端无出口 → 进 gap 报告 |
| FORBID | 9 | 前端现值属伪造，必须删且不得留 fallback |
| N-A | 6 | 按合同就该显示"未计算/仅挂子/未量测" |

**必须删除的伪造值清单**（Phase E Gate 的 `0 fabricated research values` 前置）：
`REAL.workspaceIdPrefix=83223f7d`、`sha256 23b828d4…6426`（错配到另一本书）、`綏寇紀略 卷03`（本语料无此书）、
`VAULT.versions` 三行哈希与字节数、`DERIVED_GENS` 的 `TextLayer ×214 · Segment ×3,880`（真实 5,173 / 5,162）、
`GOLDEN_CASES` 的 5 例 2 失败（真实 7 例 0 失败）、certainty `31/38/45%`、
`dossierFor()` 合成的 `confidence 0.30–0.98` 与 `p.X · block Y · char A–B` 三元组、
46 个 `fnv` 合成球节点、212 条自推边、`STORAGE READY` 常绿点、时间轴 12 条被无据升为 PROBABLE。
