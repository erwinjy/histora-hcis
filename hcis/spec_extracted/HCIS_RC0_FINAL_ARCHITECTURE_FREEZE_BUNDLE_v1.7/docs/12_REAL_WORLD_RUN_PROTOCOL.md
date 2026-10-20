# RC0 Real World Run Protocol — HARD GATE

## 1. Narrative Corpus

优先：
1. 《明季北略》
2. 《国榷》
3. 《崇祯长编》

至少 1 份**真实历史叙事资料**（完整作品或具有实质规模的真实片段）成功走端到端。

## 2. Cross-source

至少 2 个真实 Source 同时进入：
- entity resolution
- event/claim comparison
- conflict/source-independence analysis

## 3. OCR

至少 1 个真实扫描页：
- image/PDF scan
- PaddleOCR or active OCR Adapter
- persisted bbox/confidence
- SourceLocation
- OCR text vs source image trace

## 4. Structured Historical Data

至少 1 份真实 CSV/XLSX 历史数据：
可为：
- 人口
- 粮价
- 气候
- 财政
- 军事
- 贸易

必须产生 Observation，并可以点击回原 cell/row。

## 5. Source Genealogy / Variant

至少验证机制：
- real source relation / real variant 优先；
- 若真实 corpus 暂无明确例子，可使用 adversarial fixture；
但 narrative/OCR/structured/cross-source 不能用 fixture 替代。

## 6. Metrics

`RC0_REAL_WORLD_RUN_REPORT.md` 至少：

- environment
- app version
- framework version
- third-party resolved versions
- model/provider
- source hashes
- storage paths
- parse success
- OCR pages/errors
- segment count
- entities
- false/missed merge samples
- events
- claims
- claims with locator %
- observations
- unresolved units/time/place
- conflicts
- source genealogy candidates
- variants
- invalid model outputs
- failed/degraded jobs
- token/API usage
- processing time
- DB growth
- reprocess time
- bottlenecks

## 7. Release Rule

缺少任一：
- real narrative
- real OCR
- real structured dataset
- real cross-source comparison

则：

`RELEASE_STATUS=BLOCKED_EXTERNAL`

且：

`SELF_AUDIT!=PASS`

禁止伪造或以 pending 绕过。
