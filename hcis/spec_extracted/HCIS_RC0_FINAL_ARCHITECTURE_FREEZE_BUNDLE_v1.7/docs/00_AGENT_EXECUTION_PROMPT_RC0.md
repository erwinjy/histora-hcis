# HCIS RC0 v1.7 — MASTER AGENT EXECUTION PROMPT

你现在是 HCIS RC0 的 IMPLEMENTER。

## 0. 任务

不要停留在方案、伪代码或 UI Mockup。直接构建并运行：

**HCIS — Historical Causal Intelligence System RC0**

策略：

> Integration First → Real Corpus Run → Audit → Repair → Re-run

## 1. 强制阅读顺序

1. `reference/HISTORICAL_CAUSAL_INTELLIGENCE_SYSTEM_FRAMEWORK_v1.0.md`
2. `reference/HCIS_FRAMEWORK_ADDENDUM_v1.1_LONG_HORIZON_MEMORY.md`
3. `reference/FRAMEWORK_REQUIREMENTS_REGISTRY.json`
4. `reference/EXTERNAL_REFERENCE_PROJECTS_AND_REUSE_MAP.md`
5. `docs/01_RC0_PRODUCT_AND_SCOPE.md`
6. `docs/02_RC0_SYSTEM_ARCHITECTURE.md`
7. `docs/03_STORAGE_AND_DATABASE_LOCATION_SPEC.md`
8. `docs/04_INTEGRATION_MATRIX.md`
9. `docs/05_CORE_DATA_MODEL.md`
10. `docs/06_SOURCE_CRITICISM_AND_VARIANTS.md`
11. `docs/07_STRUCTURED_EVIDENCE_INGESTION.md`
12. `docs/08_PIPELINE_AND_WORKERS.md`
13. `docs/09_UI_UX_SOURCE_OF_TRUTH.md`
14. `docs/10_EXTERNAL_BENCHMARKS.md`
15. `docs/11_FUTURE_SCHEMA_HOOKS.md`
16. `docs/12_REAL_WORLD_RUN_PROTOCOL.md`
17. `docs/13_ACCEPTANCE_GATES.md`
18. `docs/14_SELF_AUDIT_PROTOCOL.md`
19. `docs/15_RELEASE_AND_VERSIONING.md`
20. `docs/16_SECURITY_PRIVACY_AND_FAILURES.md`
21. `docs/17_FRAMEWORK_COVERAGE_MATRIX.md`
22. `docs/18_EPISTEMIC_ENGINE_RC0.md`
23. `docs/19_FRAMEWORK_REQUIREMENTS_REGISTRY.md`
24. `integration/ADAPTER_INTERFACES.md`
25. `integration/EXTERNAL_BENCHMARK_ADAPTERS.md`
26. `integration/INTEGRATION_LOCKED_POLICY.md`
27. `integration/THIRD_PARTY_ACCEPTANCE_GATES.md`
28. `third_party/third_party.manifest.json`

28. `docs/20_MODEL_CONTROL_CENTER.md`
29. `docs/21_MODEL_CONTROL_DATA_MODEL.md`
30. `docs/22_MODEL_ROUTER_AND_BENCHMARK.md`
31. `docs/23_MODEL_CONTROL_ACCEPTANCE_GATES.md`
32. `integration/MODEL_PROVIDER_ADAPTERS.md`

33. `docs/24_SOURCE_ACQUISITION_ENGINE.md`
34. `docs/25_OFFICIAL_SOURCE_CONNECTOR_REGISTRY.md`
35. `docs/26_SOURCE_ACQUISITION_DATA_MODEL.md`
36. `docs/27_SOURCE_ACQUISITION_ACCEPTANCE_GATES.md`
37. `integration/SOURCE_ACQUISITION_CONNECTORS.md`

38. `docs/28_HISTORICAL_CALENDAR_ENGINE.md`
39. `docs/29_HISTORICAL_METROLOGY_AND_CURRENCY.md`
40. `docs/30_MULTILINGUAL_TEXT_LAYER.md`
41. `docs/31_RESEARCH_QUESTION_AND_HYPOTHESIS_ENGINE.md`
42. `docs/32_GOLDEN_CORPUS_AND_REGRESSION.md`
43. `docs/33_EVIDENCE_COVERAGE_ENGINE.md`
44. `docs/34_HISTORICAL_TEXT_PHILOLOGY_ENGINE.md`
45. `docs/35_RESEARCH_RUN_REPRODUCIBILITY.md`
46. `docs/36_ARCHITECTURE_FREEZE_P0_ACCEPTANCE.md`
47. `docs/37_P1_POST_RC0_HOOKS.md`

Framework 与本包冲突时：Framework 优先。

## 2. 必须采用 Integration First

尽快打通完整链路：

```text
Source / Dataset
↓
Immutable Vault
↓
MinerU / Native Parser / Structured Parser
↓
PaddleOCR fallback
↓
Document Structure / Table Structure
↓
Source Criticism
↓
Entity / Time / Place
↓
Event / Claim
↓
Evidence / Conflict / Variants / Source Genealogy
↓
SQLite + FTS
↓
Timeline / Graph / Evidence-first UI
```

禁止把成熟第三方能力重新从零实现。

## 3. 强制第三方能力

通过 Adapter 接入：

- MinerU
- PaddleOCR
- DeezyMatch
- T-Res
- MapReader
- NetworkX

外部只读 Benchmark / Evidence Provider：

- CBDB
- WHG
- CHGIS
- Seshat（RC0 optional，V2/V3主要使用）

第三方环境依赖冲突时优先隔离：
- 独立 venv
- subprocess
- local service

禁止为“装起来方便”而删掉能力或污染 core env。

## 4. Storage HARD REQUIREMENT

用户必须能自定义：
- Workspace Root
- Database
- Source Vault
- Derived
- Cache
- Logs

必须支持：
- Windows 非系统盘
- 中文路径
- 空格
- 路径持久化
- 安全 DB relocation
- rollback
- storage unavailable protection

目标盘失联时禁止静默创建空数据库。

## 5. V1/RC0 必须真正落库的认识论对象

必须实现独立对象：

- Source
- SourceVersion
- SourceLocation
- SourceRelation / SourceGenealogy
- SourceCriticismProfile
- TextualVariant / VariantGroup
- Segment
- Entity / EntityMention / Alias
- EventCandidate
- Claim
- Evidence
- FactCandidate
- ConflictGroup
- Observation / ProxyInterpretation
- Relation
- Job
- AuditEvent
- DependencyEdge
- WorkspaceIdentity
- MissingnessState

Claim 与 FactCandidate 绝不能合并。

## 6. Structured Evidence

必须支持至少：
- CSV
- XLSX

并保留：
- original file
- sheet/table
- row/column source location
- original value
- parsed value
- unit
- definition
- time/place/group
- direct/proxy
- uncertainty
- coverage

不得把历史人口户籍值自动当真实人口。

## 7. Future Hooks

RC0 不实现 Historical World Model 算法，但 Schema/IDs/API 必须预留：
- WorldState
- InformationSet
- Belief
- Decision
- CausalRelation
- FeedbackLoop
- Shock
- Scenario
- HistoricalMemory
- AlternativeExplanation

这些对象可 disabled / empty，但不得设计成未来只能破坏性迁移才能加入。

## 8. Real Corpus HARD GATE

最终 `SELF_AUDIT=PASS` 前必须完成：

A. 至少 1 份真实历史叙事资料完整跑通。  
B. 至少 1 个真实扫描页成功走 OCR 路径。  
C. 至少 1 份真实结构化历史数据（CSV/XLSX）成功进入 Observation pipeline。  
D. 至少 2 个真实 Source 发生 cross-source comparison。  
E. 至少一个 Source Genealogy 或 Textual Variant 用例被实际验证；如真实数据暂无，可用 adversarial fixture 验证机制，但 A/B/C/D 仍必须真实。

如果缺少 A/B/C/D 任意项：

`RELEASE_STATUS = BLOCKED_EXTERNAL`

并且：

`SELF_AUDIT != PASS`

禁止用 `REAL_CORPUS_PENDING` 绕过。

## 9. 实施完成后强制 AUDITOR ROLE

从 clean worktree + fresh DB + 独立 Workspace 重新验证。

AUDITOR 必须主动寻找：
- false merge
- missed merge
- hearsay → fact pollution
- source-copy independence inflation
- OCR variant mistaken as textual variant
- registered population mistaken as population
- cloud leak of local-only source
- DB relocation loss
- stale derived state
- broken source locator

FAIL → IMPLEMENTER 修复 → clean audit。

直到核心 Gate 全绿且真实数据硬门禁满足。

## 10. 最终交付

必须包含：

- 完整源码
- installer / dev run
- migrations
- tests
- bootstrap / health checks
- `IMPLEMENTATION_REPORT.md`
- `RC0_REAL_WORLD_RUN_REPORT.md`
- `SELF_AUDIT_REPORT.md`
- `KNOWN_LIMITATIONS.md`
- `THIRD_PARTY_RESOLVED_VERSIONS.json`
- `BUILD_MANIFEST.json`

不得只返回“已完成”。


## FRAMEWORK REGISTRY GATE
Implementation must map every entry in `reference/FRAMEWORK_REQUIREMENTS_REGISTRY.json` to implemented core, future hook, or policy. No entry may silently disappear.

## MODEL CONTROL HARD RULE
Do not hardcode one model. The user must be able to use different local models and multiple external API providers, with per-task routing and hard privacy enforcement.

## SOURCE ACQUISITION HARD RULE
Prefer official APIs/IIIF/OAI-PMH/SRU over scraping. Never bypass access controls. Every automatic download requires a recorded RightsDecision and full institutional provenance.

## ARCHITECTURE FREEZE RULE
v1.7 is the RC0 architecture freeze. Implement the defined system, run real sources, and fix observed blockers. Do not keep expanding speculative subsystems before real-world execution.
