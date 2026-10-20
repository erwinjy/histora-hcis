# HCIS RC0 — Source Acquisition Engine Report

对应要求：docs/25（Source Acquisition）、门禁 A1–A8；证据来源：`reports/real_run_metrics.json → acquisition`、
`tests/integration/test_acquisition_pipeline.py`（18 项）、`tests/adversarial/test_item2x_*`、
`scripts/fetch_real_corpus.py` 与 `corpus/provenance.json`（真实抓取记录）。

## 1. 实现范围

- 协议优先级（`enums_ext.PROTOCOL_PRIORITY`）：REST/JSON > IIIF > OAI-PMH > SRU > SPARQL > bulk > RSS > sitemap > 允许的 HTML；
  实现于 `hcis/acquisition/protocols/`，连接器在 `hcis/acquisition/connectors.py`：
  LoC、Smithsonian OA、Europeana、BnF/Gallica、National Palace Museum（TW）、Academia Sinica IHP、Wikimedia Commons 索引。
- Provider 注册表（`hcis/acquisition/providers.py`）带 `default_acquisition_mode`、rights policy URL、端点表；
  `RightsDecision` 网关（`rights.py`）：`RIGHTS_UNKNOWN ⇒ 永不 AUTO_DOWNLOAD`；`DISCOVERY_ONLY` provider 的 `download()` 直接抛
  `RightsRefusalError`。
- 抓取策略（`http_policy.py`）：诚实 UA（含联系方式）、按 host 节流 + 退避、遵守 `Retry-After`、
  per-host `robots.txt` 缓存、媒体类型与字节上限、**读不到 robots 时 fail closed**。
- 状态机（`service.py` + 锁定 `Job`/`JobStatus`）：`DISCOVERING→CANDIDATE→RIGHTS_CHECK→QUEUED_DOWNLOAD→DOWNLOADING→IMPORTING→READY`
  与 `BLOCKED_RIGHTS / BLOCKED_AUTH / FAILED / DISCOVERY_ONLY`；每个 AcquisitionJob 与一条锁定 `Job` 严格配对。
- 分层去重（`DedupDecision`：IDENTIFIER / CANONICAL_URL / CONTENT_HASH / BIBLIOGRAPHIC_FINGERPRINT）+ Source Gap Search
  （确认向、反驳向、独立见证向各建 `SourceGap`）+ `SourceWatch` 增量监视 + `AcquisitionEvent` 事件流。
- Vault 交接：`import_to_vault_handoff()` 调 `SourceVaultService.ingest()`（不复制其逻辑），哈希不符 ⇒ `HANDOFF_HASH_MISMATCH` 抛错；
  交接后只用 `annotate_ingest_metadata()` **追加** provenance，并显式拒绝改写 `sha256/immutable_path/filename/source_id`。

## 2. 本轮真实在线测量（2026-10-06，逐条见 metrics）

| Provider | health 实测 | search 实测 | 结论 |
|---|---|---|---|
| `europeana` | `DEGRADED`（探测请求被 400 拒，见 §4） | **3 条候选**（含 `sample_titles`、归一化字段、rights） | 在线可用 ⇒ 计入 Gate F |
| `sinica_ihp` | `CODE_READY`（DISCOVERY_ONLY；三个入口 robots 均拒） | **4 条候选** | 在线可用 ⇒ 计入 Gate F |
| `bnf_gallica` | `READY`（HTTP 200 返回人機驗證頁） | 0 条 | 如实记 `SRU blocked → 降级到可应答接口`，不计通过 |
| `loc_us` | `BLOCKED_EXTERNAL` `ROBOTS_DISALLOWED:https://www.loc.gov/search/` | 拒 | 外部策略阻断（不是崩溃、也不是绕过） |
| `smithsonian_oa` | `BLOCKED_EXTERNAL` HTTP 403（`API_KEY_MISSING`） | 拒 | 需用户自备 key ⇒ `BLOCKED_EXTERNAL` |
| `npm_tw` | `BLOCKED_EXTERNAL` | 拒 | 外部阻断 |
| `commons_media` | `UNAVAILABLE: NO_ENDPOINT_REGISTERED` | 拒 | 注册表缺该 provider 的 search 端点（诚实报缺，不做兜底猜测） |

⇒ **Gate F（≥2 官方 provider 完成在线搜索）达成**：`live_searches` 记录 provider、connector、条数、样本标题、
归一化键与 rights 判定，`gate.F_two_live_providers.detail.searches` 即为其证据（此前该字段是空壳，已修正量具）。

## 3. 允许下载 → Vault 的真实证据链（Gate G）

- 本轮真实入库材料全部由 `scripts/fetch_real_corpus.py` 取得：逐条记录
  institution / collection / external_id / persistent_identifier / landing_url / media_url / rights /
  retrieval_method / connector_version / retrieved_at / metadata snapshot / sha256，
  并且**只有 rights 判定允许时才下载**（PD 扫描经 Wikimedia Commons 取得）。
- 引擎自身的 AUTO_DOWNLOAD 通路在 `tests/integration/test_acquisition_pipeline.py` 中以**真实响应形状**（httpx.MockTransport，
  形状取自官方文档/真实样本）验证：hash 校验、staged 文件、完整 provenance、拒绝受限候选并留审计、
  改 `acquisition_mode` 不能绕过存储的 rights 判定、robots 拒绝即终止、Job 与 AcquisitionJob 始终配对。
- 本轮**没有**对某个真实"允许下载"媒体跑引擎的自动下载；报告不把它写成已完成，Gate G 的 `mechanism` 字段同样写明这一点。

## 4. 本轮修复（都是行为缺陷，不是重构）

1. **robots 拒绝被 fallback 绕过**：`EuropeanaConnector.download()` 原先把 `RobotsDisallowedError` 与网络错误同列捕获，
   然后改从 Europeana 自有媒体端点重取同一资产——正是 Gate A3 禁止的绕过。现 robots 判定为终局（`connectors.py`，
   有测试锁定 `ROBOTS_DISALLOWED_AT_DOWNLOAD_TIME` 且不留 staged 文件）。
2. **非法自迁移**：`enqueue_download` 的拒绝路径先 `_create_pair([RIGHTS_CHECK, BLOCKED_RIGHTS])` 再
   `_advance(BLOCKED_RIGHTS)` ⇒ `BLOCKED_RIGHTS → BLOCKED_RIGHTS` 抛错，拒绝动作本身崩溃。现只走到 `RIGHTS_CHECK`
   再由拒绝完成迁移；手改 `acquisition_mode` 与存储判定矛盾时改抛 `RIGHTS_DECISION_FORBIDS_DOWNLOAD`（先落审计再抛）。
3. **Vault 交接写坏**：交接代码把 `ingest()` 返回的 dict 当 ORM 行用（`version.metadata_json` 崩）。
   改为 `ingest()` + `annotate_ingest_metadata()`，并把 candidate 的馆藏/持久标识合并进 provenance（只补缺，不覆盖已测得的事实）。
4. **健康探测本身就是坏请求**：对 search 端点不带 `query` ⇒ Europeana 返回 400，被误记为 `BLOCKED_EXTERNAL`。
   现探测带最小合法参数，且 400/405/422 归为 `DEGRADED:PROBE_REQUEST_REFUSED_*`（我们的请求错，不是供应商阻断我们）。

## 5. 仍未做到

- `commons_media` 缺 search 端点注册；Smithsonian 需用户 key；LoC/中研院入口被各自 robots 拒（策略即如此，不改）。
- 引擎 AUTO_DOWNLOAD 尚未对真实许可媒体跑通（见 §3）。
- 跨 provider 的规范化字段仍有 provider 私有键（`europeana_*`），未做统一映射表。
