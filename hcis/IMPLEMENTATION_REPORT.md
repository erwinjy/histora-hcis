# HCIS RC0 — Implementation Report

**执行基线：** `HCIS_RC0_CODE_LOCKED_BOOTSTRAP_v2.0`（内含 `spec/HCIS_RC0_FINAL_ARCHITECTURE_FREEZE_BUNDLE_v1.7.zip`，已解压到 `spec_extracted/`）
**应用版本：** 0.2.0 **DB Schema：** 0002（锁定 0001 + 增量 0002） **Framework：** v1.0 + Long-Horizon Addendum v1.1
**Code Lock 状态：** `python scripts/verify_code_lock.py` → `{"status": "PASS", "errors": []}`（15 个 Level-A 文件哈希未变）
**Bootstrap 状态：** `python scripts/verify_bootstrap.py` → PASS

---

## 1. Code Lock 遵守情况

15 个 Level-A 锁定文件（`core/enums.py`、`domain/models.py`、`domain/contracts.py`、`adapters/contracts.py`、
`model_control/contracts.py`、`acquisition/contracts.py`、`storage/contracts.py`、`api/contracts.py`、
`repositories/contracts.py`、`workers/job_state.py` 与 5 个 acceptance test）全程未被修改，因此
**没有提交 `CONTRACT_CHANGE_PROPOSAL.md`：实现过程中不存在必须改锁定契约才能继续的阻塞**。

v1.7 要求但骨架缺失的对象，全部以**同一 `Base` 上的增量表**补齐（Level-B controlled extension），
集中在 `backend/hcis/domain/models_ext.py`（48 张新表）+ `migrations/versions/0002_extension_schema.py`
（只创建不存在的表，不改任何锁定表），覆盖：MissingnessState、VariantGroup、IndependenceCluster、
GenealogyAnalysis、ProxyInterpretation、DerivedState、ParsedArtifact、ExtractionRun、RuleVersion、
ReignEra/CalendarConversionRule/LunarMonthRow、HistoricalUnit/ConversionRule/CurrencyExchangeRate、
TextNormalizationCandidate、ExternalCandidate、SourceSnapshot、ResearchRunManifest、RegressionRun、
GoldenCaseResult、SourceGap、CoverageCalculation、DatasetIngestReport、ModelBudgetPolicy、
ModelBenchmarkRun、PromptTemplate、AcquisitionQuery/Job/Event、DedupDecision、SourceWatch、JobEvent、
GraphProjectionSnapshot、VaultFixityCheck、Adjudication，以及 10 张 reserved future-hook 表
（WorldState / InformationSet / Belief / Decision / CausalRelation / FeedbackLoop / Shock / Scenario /
HistoricalMemory / AlternativeExplanation，`enabled=False` 但已可用稳定 ID 被引用）。

Claim 与 FactCandidate 仍是两张独立锁定表；SourceRelation、TextualVariant、Observation、HistoricalDate、
HistoricalQuantity、ResearchQuestion、Hypothesis、GoldenCase、ResearchRun 均未删除；Vector/Graph 仍是派生投影；
Source Vault 仍是内容寻址、追加写。

## 2. 主链路（Integration First）

已打通并可从 API 驱动：

```
真实史料/数据集 → Immutable Source Vault（SHA-256 内容寻址、去重、provenance、privilege class）
→ Parse / OCR（MinerU→PyMuPDF→PaddleOCR 声明降级链）
→ Text Layers（ORIGINAL_IMAGE/TRANSCRIPTION/OCR/NORMALIZED_TEXT/TRANSLATION/MODERN_LANGUAGE_EXPLANATION
   + parent 链可回溯）→ Structure/Segments（精确 page/block/char 或 sheet/row/column/cell 定位）
→ Metadata 自动提案 → Source Criticism → Entity/Mention/Alias → Entity Resolution（MERGE/SPLIT/RELINK/RECALCULATE）
→ Time（Historical Calendar）/ Place / Metrology → Event → Claim → Observation/Proxy → Evidence
→ Conflict → FactCandidate → Source Genealogy / Textual Variant
→ FTS5 + NetworkX/关系型图（派生）→ Search/Timeline/Graph/UI
→ Research Question/Hypothesis → Coverage → Source Gap → Acquisition → Research Run/Reproducibility
```

流水线阶段（`workers/pipeline.py`）：叙事 20 阶段、结构化 7 阶段，全部走锁定的
`workers/job_state.py` 状态机，阶段结果与 `JobEvent` 落库，可按阶段续跑；任一阶段失败先
`rollback` 再记录，源材料与已成功阶段保持有效（G11 fail-safe）。

关键实现文件（我负责的核心部分）：`services/{source_vault,structure,extraction,knowledge,epistemics,
epistemic,genealogy,genealogy_fixture,variants,variants_logic,coverage,observations,entity_resolution,
criticism,metadata,place_resolution,wikitext,research,research_run,golden,golden_runners,memory,
recompute,edges,upsert,engines,pipeline_facade}.py`、`workers/{engine,pipeline}.py`、
`storage/{app_config,workspace,runtime}.py`、`core/{db,settings,versions,ids,enums_ext}.py`、
`derived/{fts,graph_fallback}.py`、`api/routes/{storage,sources,datasets,jobs,knowledge,search,
research,audit,health}.py`。

## 3. 成熟第三方复用（未重新发明）

`hcis/adapters/` 内为具体 Adapter，锁定契约方法名未改：

| 能力 | 实现 | 实测健康状态 |
|---|---|---|
| PDF/文档解析 | `native_pymupdf.py`（PyMuPDF 1.28）+ `mineru.py` | MinerU：依赖 torch/HF，本机 HF 不可达 ⇒ `RESOURCES_MISSING`，按声明降级到 PyMuPDF |
| OCR | `paddleocr.py` | `READY`，paddleocr 3.7.0 + paddlepaddle 3.1.1（与锁定清单 v3.7.0/b03f464 一致），真实扫描页识别置信度 0.97–0.9996 |
| 模糊候选 | `deezymatch.py` + RapidFuzz 降级 | RapidFuzz 3.14.6 在用；DeezyMatch 需旧 TF 栈 |
| 地名消解 | `tres.py` + 内部 gazetteer 降级 | 区分 CODE_READY / RESOURCES_MISSING，绝不假报 READY |
| 古地图 CV | `mapreader.py` | 懒加载；核心启动不依赖（有测试证明） |
| 图投影 | `graph_networkx.py`（NetworkX 3.7）+ 关系型降级 | 删除投影不影响真值表（有测试） |
| 结构化栈 | pandas 3.0.5 + openpyxl 3.1.5 + stdlib csv | CSV/XLSX 均可解析并回指单元格 |
| 外部基准 | `external_benchmarks.py`（CBDB/WHG/CHGIS/Seshat/LoC/Smithsonian 只读）经 `GET/POST /api/external/*` 调用 | 候选只入 `ExternalCandidate`，不可用时核心仍运行；**上游源码并未落本机**：lock 里四个 git checkout 全部 `ok=False`（github.com:443 连接失败已记录在 `detail`），实际使用的是已安装的 PyPI 包（paddleocr/pymupdf/networkx/rapidfuzz/pandas/openpyxl）。逐组件实测见 `python scripts/third_party_healthcheck.py` |

版本与提交锁：`third_party/third_party.lock.resolved.json`（bootstrap 第二次运行复用同一 SHA，
`--update` 才允许变更），许可证原文归档 `third_party/licenses/`。

## 4. 真实运行暴露并已修的问题（部分）

1. Windows 上 `os.fsync` 需可写句柄 → 只读句柄抛 EBADF，vault/workspace 改为尽力 flush（正确性由复制后校验和保证）。
2. 新建 workspace 尚无 DB 时曾被误判 `STORAGE_UNAVAILABLE`；现在区分 `NOT_YET_CREATED`（允许初始化）
   与 `MISSING_AFTER_CREATION`（判失联、禁止建空库）。
3. `session.get()` 在 `autoflush=False` 下看不见同批次待写行 → 多处主键/唯一约束冲突；
   统一收口到 `services/edges.py` 与 `services/upsert.py`。
4. 历法引擎年号表只认简体形，全部真实语料为繁体 ⇒ `UNKNOWN_REIGN_TITLE:崇禎`；已把繁体形作为同一时代的
   文字别名补入 `reign_eras_ming.json`，现 `崇禎二年十一月己巳 → 1629-01-24…1630-02-11`，状态 `CANDIDATE`、原始表述保留。
5. 形近字（三/五）会把两原始版本间的异文误判为 OCR 错误；改为**由来源层 provenance 决定类别**，形近只降置信度。
6. 派生删除未考虑子表顺序触发 FK 崩溃；改为显式子先父后（含 text_layers 自引用）。
7. 换模型不产生新派生版本（削弱 M10）；派生键现在纳入 model/provider/prompt/rule 身份，旧代仅被标
   superseded/stale 而不被抹除。
8. Wikisource 原文带 MediaWiki 模板标记 → 新增 `services/wikitext.py`，清洗结果作为 **NORMALIZED_TEXT 派生层**
   并登记 normalization candidate，原始字节与 TRANSCRIPTION 层不动。
9. `MemoryBuilder` 每事件全表扫 claims（O(n²)）在 10k 段语料上卡死；改为一次性时间索引。

## 4b. 本会话（第二轮收口）新增修复

按"能力必须有生产调用者、量具必须能自证"的口径，以下都是**被发现不存在或被绕过**的能力：

| # | 缺陷 | 修复与验证 |
|---|---|---|
| 1 | `UNIT_TIME_PLACE` 阶段找 `services/metrology_link.py`，而**该模块不存在** ⇒ 每个 CSV/XLSX 作业永久 DEGRADED | 新增该模块：单位区间归一化（原始值不改）、无规则记 `UNIT_RULE_ABSENT`、换算规则写成 `USES_RULE` 依赖边、纪年原文保留；`tests/integration/test_unit_time_place_stage.py`（7 项）+ 真实 CSV 全 7 阶段 SUCCEEDED |
| 2 | 删除派生层**没有任何生产调用者**（只有测试直接调 service） | 新增 `POST /api/derived/reset` + 审计页控件；`tests/integration/test_derived_reset_api.py`（4 项经 HTTP）+ 真实后端 UI 走查断言删除/重建结果 |
| 3 | PyMuPDF span 字符偏移在多层块内少算换行 ⇒ 引文回指错位 | `_intra_block_offset` 计入层分隔符；测试要求逐 span 用偏移切回原文必须逐字相等 |
| 4 | MinerU 降级链把 **robots 拒绝**当作网络错误，转从聚合端点重取同一资产（= Gate A3 禁止的绕过）；`chain_status()` 崩溃；缺 CLI 被判 `UNAVAILABLE` | robots 判定改为终局并断言不落 staged 文件；状态如实传播 `RESOURCES_MISSING` |
| 5 | Acquisition→Vault 把 `ingest()` 的 dict 当 ORM 行（交接必崩）；拒绝路径产生 `BLOCKED_RIGHTS→BLOCKED_RIGHTS` 非法迁移；手改 `acquisition_mode` 未被拒 | 走 `annotate_ingest_metadata()` 追加 provenance；只走一步再迁移；矛盾即抛 `MODE_CONTRADICTS_DECISION`；`tests/integration/test_acquisition_pipeline.py` 18/18 |
| 6 | `model_dict()` 里 `object_session` 未导入而 `except Exception` 吞掉 ⇒ 模型档案永远没有 locality，`list_model_profiles(locality=)` 直接 KeyError | 正确取 provider（locality/provider_name/enabled）+ 预取 provider 避免 N+1 |
| 7 | `streaming` 由 `text` **推断为 true**，而本实现没有任何流式 provider ⇒ 网关会承诺不存在的传输 | 只记录声明值；未声明即 False 并在能力门拦截；测试改断言"未声明不得为真"（gate M4） |
| 8 | AUTO 路由下主模型被静默替换仍报 SUCCEEDED；能力阻断的 ModelCall 记 `UNROUTED` | 策略主模型被跳过 ⇒ 写 `escalation_log`/diagnostics 并给出 `PRIMARY_*` 原因；单一被拒候选时把 ModelCall 归因到该模型 |
| 9 | `stage_segment` 非幂等：重跑一次就多造一批派生段（上一轮 10,292 段中约一半是重复） | 载体层跳过；测试锁定"删除→重建得到同一批确定性 id，再重建行数不增" |
| 10 | `descendants()` 把起点算作自己的后代（有环时） | 闭包排除根节点；标 stale 时仍覆盖变化点自身 |
| 11 | `EntityResolutionService.split()` 在 `autoflush=False` 下看不见刚 add 的子实体，且"未判定"清扫把刚迁移走的 mention 又摘掉 ⇒ MERGE→SPLIT 往返后 mention 全成 NULL | 先 flush、按已迁移集合排除清扫；往返测试 6/6 |
| 12 | 地点抽取要求 2-6 个前置汉字 ⇒ `京師 / 牆子嶺 / 開封城` 一律抽不到（真实语料实体长期为 0 的部分原因）；`script_for` 的 Manchu 码位区间写错；`unresolved_headers` 把已识别列当未知 | 前缀可为空 + 补 城/嶺/堡/驛/津/塞 与偏移回指；码位改 U+1800–18AA 且 ASCII 数字归 Latin；表头同义词表补繁体/史表常用列（府名、戶口、畝、兩、備註…） |
| 13 | `quote_hash`：任何第一个写图层的调用者都成为该 locus 的"原文"，译文可冒充原文 | 只有 TRANSCRIPTION 定义 locus 引文；先建译文层时 quote_hash 保持 NULL 直到转录到达 |
| 14 | `ORIGINAL_BEARING` 在 variants / variants_logic / philology 三处定义不同 ⇒ 判定取决于问的是谁；形近集合按 `frozenset(元组)` 比对元组集，恒 False | 统一到 `enums_ext.WITNESS_LAYER_TYPES + is_witness_layer()`；形近判定按位比对且长度不等即不判 |
| 15 | 结构化 API 返回 ORM dict/dict-of-dicts，而前端按 fixture 形状渲染 ⇒ 多页在真实数据上崩（`undefined.map`、dict 当 React 子节点）、404（`/api/models/*` vs `/models/*`）、graph 路由 500（NetworkX 投影缺 `snapshot/neighbourhood/drop`，且 `_collect` 返回 dict 被当 list 迭代）、多处硬编码假证据（`metrology@v1.4`、`FC-003`、`LAY-ORIGINAL`、假"影响面预览"） | 逐路由真实后端走查修好（`reports/ui_sweep.json` 56 项，55 通过）；`hcis/api/views.py` 统一证据视图；`main.py` 挂 `/api/models` 别名；删除所有编造的预览与 ruleVersion |
| 16 | manifest 经 `__dict__` 外泄 `_sa_instance_state` 到 API/报告 | `_manifest_dict()` 显式字段；测试断言序列化后不含 ORM 状态 |
| 17 | 单位卡只登记简体形 ⇒ 繁体史料里 `畝/兩/錢/頃/貫/銀兩` 全部 `UNIT_NOT_DEFINED`（规则其实存在） | `historical_units.json` 加 `aliases`，`unit_cards/parse_quantity/_select` 按正字查规则；诊断串仍显示原文写法 |
| 18 | 从 UI 写 API Key 的三条链路**全部是断的**：`putSecret()` 打 `PUT /api/models/secrets`（该路由不存在，真实为 `PUT /api/models/providers/{id}/secret` + 字段 `api_key`）；创建 provider 把密钥放在 `secret` 字段而模型只认 `api_key`，Pydantic 静默丢键却显示成功；`secretStatus()` 把响应喂给 `normalizeList()`，而数组键叫 `refs` 不在其清单里 ⇒ Secret 状态表恒空，且表格读根本不存在的 `configured/source/hint`；密钥输入框是 `type="text"`（明文可见） | 路径/字段对齐真实契约，`password` 输入，`SecretStatus` 按真实 payload 渲染 store/persistence/ref/后端 note；新增 `test_secrets_status_reports_the_store_and_never_the_value`（**两侧**：注入 in-memory 必须翻 `persistent=false` 并出现 "NOT persisted"，还原后必须消失）；`npx tsc --noEmit` 干净 |
| 19 | `GET /api/models/secrets/status` 自己去读全局 secret store，而写入用的是 registry 注入的那个 ⇒ 一旦有别的 store 被注入，端点会描述一个并没有产生该 ref 的库（同一事实两处表示） | 端点改为 `registry.secrets()`；测试用 monkeypatch 证明这个区别（旧写法在该断言下必红） |
| 20 | 安装包比源码陈旧一天，且文档写"安装包启动外壳**并托管本地后端**"——实测包内 8 项只有壳与卸载器（`resources: [] / externalBin: []`） | 从最终源码重建（11:30，1,946,994 B，内嵌 dist 已含 #18 修复，`grep` 实证）；`docs/INSTALL_AND_RUN.md` §3/§6 改为逐条实测事实（含 `7z l` 清单、后端须单独运行、后端缺席时 UI 报 `BACKEND_UNREACHABLE`、卸载不动后端进程与数据） |
| 21 | `hcis/adapters/external_benchmarks.py`（CBDB/WHG/CHGIS/Seshat/LoC/Smithsonian，800+ 行）**没有任何调用者**：services/routes/scripts/tests 里 `ExternalBenchmarkRegistry` 与 `persist_external_candidates` 引用数为 0；而 `PlaceResolutionService._gazetteer_candidates()` 正在读一张没人写的表 ⇒ "外部基准已接入"只是关于不可达代码的说法 | 新增生产入口 `hcis/api/routes/external.py`（`GET /api/external/providers`、`POST /api/external/candidates`、`GET /api/external/candidates`）并挂进 `main.py` 的 OPTIONAL_ROUTERS；`tests/integration/test_external_candidates_api.py` 9 项经 HTTP（stub 只在 policy 的 client 缝上，不打真网络）；前端实体页新增「外部基准候选」区块并按地名/人名实查 |
| 22 | `AdapterRegistry._kwargs()` 给 `external_benchmarks` 传 `session_factory`，而 `ExternalBenchmarkRegistry.__init__` 不收该参 ⇒ 构造必抛 TypeError，组件被永久钉在 `UNAVAILABLE`（健康报告因此说谎：原因写成网络/探测失败，其实是装配错误） | 从注入清单里移除该组件并写明理由；`test_registry_can_construction_check_external_benchmarks_at_all` 断言 detail 里不得出现 `TypeError` |
| 23 | 生产端与消费端对 `ExternalCandidate.kind` 的理解不一致：适配器写 `gazetteer/biography/historical_dataset`，而 `place_resolution` 过滤 `kind=="PLACE"`、`entity_resolution` 过滤 `kind=="PERSON"` ⇒ 即使有候选也永远读不到 | 路由在写入时按**请求语义**打 `kind`（PLACE/PERSON/DATASET），上游类别保留在 `provider_kind`；`persist_external_candidates` 同时改为按内容派生 id 幂等（重查是同一条证据的再取，不是第二条） |
| 24 | `GET /api/entities` 返回扁平 `{id,label,mentions:int}`，而列表页读 `e.entity.entity_id`、`e.mentions.length` ⇒ 该页在真实数据上必然抛错，此前从未被浏览器打开过（走查只到列表路由且 seed 为空时静默通过）；实体详情页的"生成来源"卡片更是硬写 `qwen2.5:7b-instruct / entity@1.1 / RUN-1001` 假 provenance | 列表端点改为整页 3 次聚合查询并同时给出 `entity_id/canonical_label/source_count_raw/source_count_independent/mentions/claims`（两种拼写都保留以兼容既有消费者）；详情端点补 `provenance`（取自真实 `ExtractionRun`，无记录时明说"无法证明"）与 timeline/events/unresolved_candidates/independent_clusters；`test_entity_detail_payload_carries_every_field_the_page_reads` + `test_entities_list_returns_the_flat_rows_the_screen_renders` 逐键断言；走查量具新增实体列表非空、详情页渲染、外部候选点击三项（`http_4xx_and_5xx` 一并记录） |
| 25 | 四个详情页在真实数据上全崩（AUDITOR 用扩展后的走查量具抓出）：claim / event / fact / conflict——路由返回嵌套 `{claim,source,location}`，页面读扁平 `c.confidence/c.locator/c.supporting`；`undefined.toFixed` / `undefined.length` 抛出；claim 路由还带一句硬编码假"来源原话" `某来源声称某件事` | 四个端点改为按前端契约出扁平负载（`_claim_view` / event / fact / conflict），证据对象统一走 `api/views.evidence_ref`；删除假句子；`statement` 明确标注"由记录字段拼装，非原文句子"；`test_event_and_conflict_detail_answer_their_page_contracts` + `test_claim_detail_answers_the_flat_contract_the_page_renders` 逐键断言，走查量具加进 4 个详情页（先取真实 id 再打开） |
| 26 | **FactCandidate 没有可查询的证据链接**：真实库实测 `evidence=2742` 行、`fact_candidate_id` 非空 **0** 行、`fact_candidates=1138` ⇒ "每条结论能回到证据"在事实层断裂（`Evidence`→`DependencyEdge` 有边，行上没有外键，页面按 `Evidence.fact_candidate_id` 查就什么也查不到） | `link_claim_evidence()` 增 `fact_candidate_id` 形参，事实聚合处按**记录的取值侧**写 `SUPPORTS/CONTRADICTS`（不再一律 SUPPORTS），并在写证据前 `flush()`（两表无 mapper 关系，`autoflush=False` 下子行先 INSERT 触发 FK 失败）；重播种后实测 `facts=245 / 带事实链接的 evidence=237` |
| 27 | 存储身份三方可被绕过：`workspace.verify()` 的 DB 比对只在调用方传了 `expected_workspace_id` 时执行 ⇒ 用 `HCIS_WORKSPACE_ROOT` 直接解析（无指针文件）时，A 工作区的 marker + B 工作区的数据库被判 `READY`，`/api/storage/status` 报 READY 并**真的在写别人的库**（本会话实测复现：`components.database` 指向 `real_workspace`，`workspace_id` 却是新建的 ui_workspace id） | 比对基准改为"marker 自己的 workspace_id 兜底"，两侧校准（同一调用在自洽工作区必须仍然干净，否则只是全盘拒绝）；`test_no_pointer_cannot_serve_a_foreign_database`；既有 5 项恒传 expected 的测试正是这个洞没被发现的原因 |
| 28 | 首页一条 console 404 长期"不可复现"，因为 console 行不带 URL；本轮给量具加 `page.on("response")` 后实测**整个走查 0 条 4xx 响应**——它是 Chromium 自动请求 `/favicon.ico` 而 `frontend/` 既无 `public/` 也无图标引用（响应事件不经过页面监听器） | 加入 `frontend/public/favicon.ico`（取自 Tauri 应用图标，2,395 B）与 `<link rel="icon">`；复跑 83 项检查 **0 失败、0 条 4xx**，此前的"不可复现"改为有据可查 |

## 5. 尚未完成 / 已知不达标

见 `KNOWN_LIMITATIONS.md` 与 `SELF_AUDIT_REPORT.md`。要点：AUDITOR 干净副本上的确定性套件
**637 通过 / 0 跳过 / 0 失败**（`pytest -q -rs`，无 SKIPPED 行），锁定契约 15 文件哈希未变；
真实史料 HARD GATE 在同副本全新工作区跑通（A–H、J、K 为真，**I 为 `BLOCKED_EXTERNAL`**）；
真实后端 UI 走查 **83 项 / 0 失败**；封板一致性检查 `scripts/final_seal.py` 14 项 / 0 失败。
`RELEASE_STATUS=PASS` 只是脚本自报，交付结论以 `SELF_AUDIT_REPORT.md` 的 `CONDITIONAL PASS` 为准：
真实 OpenAI 兼容端点、Smithsonian key、MinerU/T-Res/DeezyMatch/MapReader 资源与上游源码克隆受本机条件限制
（`BLOCKED_EXTERNAL` / `RESOURCES_MISSING`）；谱系阈值过度合并、伪异文对齐、明史戶口数字未匹配、
`石` 的大/小口径未按时间地点分规则、流式传输未实现、安装包不含后端是**能力/质量缺口**而非环境问题。
