# HCIS RC0 — Real World Run Report（真实史料运行报告）

**生产脚本：** `scripts/real_corpus_run.py`（每次运行先删除 `.runtime/` 再重建工作区 ⇒ 下表全部是**一次干净运行**的结果，不是累加）
**机器可读全量证据：** `reports/real_run_metrics.json`（本报告所依据的这次运行 `2026-10-06T05:04:03Z → 05:12Z`）
**运行位置（重要）：** 这次运行发生在 **AUDITOR 干净副本** `D:/Project/历史知识库/.audit_copy`，
用的是副本自己的代码、副本自己的全新 workspace/vault/DB；主树与副本经 `tree_identity.py` 证明字节相同
（394 文件，清单摘要 `e8e2ca49…`），`reports/real_run_metrics.json` 已原样镜像回主树。
在此之前主树还跑过一次（03:07Z），其数字已在 §2/§5 作废并替换——**本轮修掉了"FactCandidate 没有证据链接"
这一条，evidence 计数与 `evidence_linked_to_facts` 都是修复后才有的量**（见 `SELF_AUDIT_REPORT.md` §3.2）。
**抓取与权限记录：** `corpus/provenance.json`（逐条 institution / collection / external_id / PID / landing / media / rights / retrieval_method / connector_version / sha256）
**自报口径：** 脚本内 `REAL_CORPUS_CORE / RELEASE_STATUS` 只是脚本级判定；交付结论见 `SELF_AUDIT_REPORT.md`。

## 0. 环境与存储（实测）

| 项 | 值 |
|---|---|
| App / Schema | 0.2.0 / 0002（锁定 0001 + 增量 0002） |
| Framework | v1.0 + Long-Horizon Addendum v1.1，bundle v1.7；Code Lock 15 文件 `verify_code_lock.py` = PASS |
| Python | 3.13（`C:\Users\手艺人\AppData\Local\Programs\Python\Python313`） |
| OCR | paddleocr 3.7.0 + paddlepaddle 3.1.1，PP-OCRv6_medium_det/rec |
| Workspace | `…\.audit_copy\.runtime\real_workspace\歷史知識庫 工作區`（中文 + 空格 + 非系统盘 D:） |
| 组件分离 | 資料庫 / 史料庫 / 派生庫 / 快取 / 日誌 / 備份 各自独立目录，`storage.components` 全部就绪 |
| DB | 45,600,768 bytes（单次运行）；`integrity=ok`，`foreign_keys=ON`，WAL |
| 阶段耗时（秒） | narratives 161.09 / ocr 36.5 / model_control 22.21 / acquisition 14.69 / cross_source 10.49 / coverage_research 2.59 / second_run_diff 2.32 / structured 1.65 / workspace 0.52 / golden 0.03 |

## 1. 真实材料（不是 fixture）

| 材料 | 角色 | SHA-256（前 12） | rights |
|---|---|---|---|
| 明季北略 卷01 / 卷13 / 卷16（計六奇） | 叙事 | 6d7f7f51bdfc / adb4150cde00 / d9a14daf8872 | 原作文献公有领域；页面 CC BY-SA 4.0 |
| 崇禎長編 卷001 / 卷033 | 叙事（交叉见证） | 02210ff7b0df / 0fad932943bc | 同上 |
| 國榷 卷一百四（談遷） | 叙事（第三见证） | a0580f116f74 | 同上 |
| 明史 卷77（食貨一） | 量化原始文本 | 5d9e4e55ec89 | 同上 |
| 明史（四庫全書本）卷077 | **同书不同版** | 28c7b059e99f | Public domain |
| Harvard-Yenching《大明英宗睿皇帝實錄》卷九十一 PDF（13 页） | **真实扫描** | 23b828d46426 | Public domain |
| CADAL《明儒言行錄》卷一 djvu | 真实扫描 | 2842c93eddb5 | Public domain |
| World Bank WDI `SP.POP.TOTL` CHN 1820–1900（66 行） | 结构化历史数据 | 7e57ffb970 9a2a… | CC BY 4.0 |

## 2. Gate A — 真实叙事端到端

7 份叙事/版本材料走完整链：Vault → TRANSCRIPTION →（wikitext 清洗为 NORMALIZED_TEXT 派生层）→ Segments → Entity/Mention/Alias → Time(Historical Calendar)/Place → Event → Claim → Evidence → Conflict → FactCandidate → Criticism → Genealogy → Variant → Coverage → Index。

**全库实测（单次运行）：**

```
source_versions 10   source_locations 5239   text_layers 5173   segments 5162
entities 3051        entity_mentions 3855    aliases 3051       event_candidates 1661
claims 2742          evidence 4108          historical_dates 100 historical_quantities 2079
observations 66      fact_candidates 1132   conflict_groups 321  source_relations 36
criticism_profiles 8 textual_variants 132   dependency_edges 41154
evidence_linked_to_facts 1366               verified_facts 0
```

> `evidence` 从上一轮的 2742 涨到 4108、并新增 `evidence_linked_to_facts` / `verified_facts` 两个量，
> 是 AUDITOR 本轮修掉的 P1：**FactCandidate 此前没有任何可查询的证据行**
> （实测 `evidence=2742 / 带 fact_candidate_id = 0 / fact_candidates=1138`），
> 页面与任何下游查询按 `Evidence.fact_candidate_id` 取证据都会拿到空集，
> "每条结论能回到证据"在事实层是断的。修复后按记录取值分别写 `SUPPORTS / CONTRADICTS`，
> 并把这两个量变成 `scripts/final_seal.py` 的封板断言（`>0` 且 `verified_facts==0`）。

> 与上一轮（10,292 segments / 5,119 claims）差异的原因已查明并修复：**SEGMENT 阶段此前非幂等**——它对"承载单个 segment 的子层"再次分段，重跑一次就多造一批派生行。现按"该层是否已是某 segment 的载体"跳过（`workers/pipeline.py:stage_segment`），并由 `tests/adversarial/test_item12_13_derived_delete_and_stale.py` 锁定：删除→重建必须得到**同一批确定性 id**，第二次重建行数不再增长。

每个叙事 Job = `DEGRADED`（非 FAILED、非假 SUCCEEDED）：唯一降级阶段是 `PHILOLOGY`（单版本材料无对校依据），`OCR/TEXT_LAYER` 为 `SKIPPED`，其余全 `SUCCEEDED`。

认识论分层实测：claim 状态含 `ASSERTED / REPORTED / RUMORED / UNCERTAIN`（例：`聞賊衆十萬` → REPORTED，`或云` → RUMORED）；`claim_can_auto_verify` 恒 False，故 1132 个 FactCandidate 中无一由传闻自动升为 `VERIFIED`。

## 3. Gate B — 真实扫描 OCR

对 Harvard-Yenching 扫描（13 页）渲染 170 dpi 并送 PaddleOCR：

- 3 页 **32 行**，bbox + 逐行置信度持久化；平均 0.9868，最高 0.999551；
- 正确繁体输出，例如 `大明英宗睿皇帝實錄卷之九十一`、`太廟遣中官祭司竈之神命陝西管粮官勘實`、`事中楊信民奏通州直抵南京`；
- OCR 文本进 **OCR 派生层**（parent=页面层），`locator_json` 带 `source_image` + 逐行 bbox；PDF 字节 SHA-256 校验未变，原始输出另存 `ParsedArtifact`；
- 已知限制：版心/页码噪声（第 1 页仅 2 行 `(4)`、`91`），未做竖排列序重排。

## 4. Gate C — 真实结构化数据

World Bank 官方 REST → 本地 CSV → 结构化链 7 阶段**全部 SUCCEEDED**（含此前因缺实现而永久 DEGRADED 的 `UNIT_TIME_PLACE`）：

- 列角色推断：`country→place(0.95)`、`year→time(0.95)`、`indicator_code/indicator_name→variable`、`value→value(0.95)`、`unit→unit`、`definition→definition`、`source→source_note`；
- **66 条 Observation**，`observation_type` 全为 `ESTIMATE`（定义含 "estimates" ⇒ 分类器如实判定，未冒充 DIRECT）；
- `unresolved_time / unresolved_place / unresolved_unit` 均为 0；每条可回指 sheet/row/column/cell（`/api/datasets/{v}/observations` 与 `/api/datasets/observations/{id}/cell`）。
- 修复说明：此前同一文件产出 **198 条** Observation，其中大部分是把 `country="China"` 当作数值列产生的空值行——`infer_role` 曾让 `"count" ⊂ "country"` 命中 value。现在数值行只剩 66 条真实人口数（例 `735400000`），`place="China"`、`time="1966"` 正确挂到该行。

**blocker（如实保留）：** 「明史·食貨志 戶口」派生表仍未匹配到数字，
`blockers: [{where: ming_household_table, reason: "no numeric 戶/口 figures matched in the acquired 明史/卷77 text"}]`。

## 5. Gate D/E — 跨源谱系与异文

10 个 SourceVersion 两两比较，`source_relations` 36 条（全为 `POSSIBLY_DEPENDS_ON`，状态 `POSSIBLE`，带段落级重合证据与方向），独立簇 **2**：

- 机制达成（raw vs independent 计数、`IndependenceCluster`、coverage certainty 用簇数而非原始条数）；
- **但阈值过宽**：`SEGMENT_REUSE_THRESHOLD=0.02` 把同书不同卷、甚至把 Wikisource 文本与《明英宗實錄》扫描并入同一见证簇（簇代表 `File:Harvard drs 12666360…` 内含 `Ming Ji Bei Lue juan 1`）。10 份本应至少 5–7 个独立见证的材料被压成 2 簇 ⇒ 过度合并会**低估**独立性，但仍属错误判定，见 `KNOWN_LIMITATIONS.md`。
- 异文：16 个版本对共 **78 条 readings / 39 组**，`ocr_error_candidates=0`；类别由**层 provenance** 决定，形近字（三/五、己/已…）只降置信度不改类别（`class_decided_by: "layer provenance, not character shape"`）。
- 冲突：`topics_examined=1132`、`claims_considered=2742`，全库 `conflict_groups=321`；显式再跑一次 `detect_conflicts` 得到 `conflicts_created=0`（同确定性 id ⇒ 已存在，不重复造），不同数字/日期并存为 `DISPUTED`，未强行统一。

## 6. Gate F–K 摘要（详见各自报告）

| 门禁 | 结论 | 实测依据 |
|---|---|---|
| F ≥2 官方 Provider 在线搜索 | **达成** | europeana 返回 3 条（`live_searches` 含样本标题与归一化字段）、sinica_ihp 返回 4 条；loc_us / smithsonian_oa / npm_tw / commons_media 逐条记 `BLOCKED_EXTERNAL`（robots 拒 / 403 需 key / 无 search 端点） |
| G 允许下载 → Vault | 达成（机制见报告说明） | 真实入库材料含 institution/rights/URL/SHA-256；PD 扫描 `23b828d46426…` 已入 Vault；引擎自身 AUTO_DOWNLOAD 路径由 mock 官方响应在 `tests/integration/test_acquisition_pipeline.py` 验证，本轮**未**对真实许可媒体执行自动下载 |
| H Ollama 多模型发现/切换 | 达成 | 发现并落库 5 模型（含 `locality=LOCAL`、capabilities、size/quantization），2 次真实调用 SUCCEEDED 且 token 使用落 `ModelCall`；LOCAL_ONLY 越云 → `BLOCKED_PRIVACY_POLICY` |
| I 真实 OpenAI 兼容端点 | **BLOCKED_EXTERNAL** | 本机无云 Key；仅本地 stub 覆盖；LoC/Smithsonian 实测 403 |
| J Golden Regression | 达成 | 7/7、`hallucinated_locator_count=0`、晋升门 `CANDIDATE_APPROVED`（对抗降级版本会把晋升判为 BLOCKED） |
| K ResearchRun 可复现 | 达成 | 两次运行的 manifest 哈希逐项一致，`diff` 结论 "no material difference"，manifest 无 ORM 状态泄漏 |

## 7. UI 逐路由真实后端走查

`frontend/tools/browser_real_sweep.mjs`（playwright-core + 本机 chromium）对 15 条路由 + 派生层删除/重建交互断言：
`reports/ui_sweep.json` = 56 项检查，55 通过，1 项为首页一条不可复现的 console 404（隔离复跑无失败响应）。此轮发现并修复了「按 fixture 形状写页面」造成的一批真实缺陷（详见 `SELF_AUDIT_REPORT.md`）。
