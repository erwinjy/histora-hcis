# HCIS RC0 Final Architecture-Freeze Audited Bundle v1.7

**Project:** HCIS — Historical Causal Intelligence System  
**Bundle:** RC0 Audit-Repaired Integration-Locked  
**Bundle Version:** 1.3  
**Application Target Version:** 0.1.0-rc0  
**Framework:** HCIS Master Framework v1.0 + Long-Horizon Memory Addendum v1.1  
**Reference Era 01:** Late Ming 1572–1644, core 1627–1644

本包是在多轮内审、修复并最终通过 9+1 轮执行包审计（含 Model Control Center 专项）后的正式 Agent 执行基线。目标不是继续讨论架构，而是让 Agent 一次性搭出一个能真实运行、能吃真实史料、能暴露问题的 HCIS RC0。

## 强制结果

真实完成：

`原始史料/结构化数据 → Immutable Source Vault → Parser/OCR → Structure → Source Criticism → Entity/Time/Place → Event → Claim → Evidence → Conflict → Search/Timeline/Graph/UI`

并同时打通：

`CSV/XLSX/Structured Data → Observation/Proxy → Evidence`

## v1.7 修复

- Source Genealogy / SourceRelation
- Textual Variants
- Source Authenticity / Transmission / Bias
- Structured Evidence ingestion: CSV/XLSX
- Observation / Proxy 完整 Schema
- Future World Model schema hooks
- Evidence-first UI Source of Truth
- External Benchmark adapters
- T-Res lock reproducibility
- third-party health/resource checks
- Workspace identity
- Derived/Cache relocation rules
- Real Corpus HARD GATE
- Structured-data HARD GATE
- Scan/OCR HARD GATE
- Source genealogy / variant adversarial tests

## 绝对原则

- 用户只负责提供原始材料。
- 原始 Source 不可变。
- Claim ≠ Fact。
- Evidence First。
- UNKNOWN / DISPUTED 是合法结果。
- 派生知识必须可重算。
- 数据库存储位置必须可自定义。
- 没有真实史料成功运行，不得 `SELF_AUDIT=PASS`。
- 没有真实结构化历史数据成功导入，不得 `SELF_AUDIT=PASS`。
- 没有真实扫描/OCR案例成功运行，不得 `SELF_AUDIT=PASS`。

执行入口：

`RUN_AGENT_PROMPT.txt`

## v1.7 Model Control Center

新增正式 Model Control Center：
- Ollama 本地模型自动发现
- OpenAI-compatible API 多 Provider
- Native OpenAI / Anthropic / Gemini Adapter hooks
- 多模型 Profile
- 任务级模型绑定
- 自动模型路由
- 模型能力标签
- local-only 隐私硬限制
- Token / cost / latency 统计
- 健康检查 / fallback
- 模型基准测试与路由评分

## v1.7 Source Acquisition Engine

新增：
- 官方机构资料自动发现
- API / IIIF / SRU / OAI-PMH / RSS / Sitemap / permitted HTML Connector
- 自动下载公开且允许下载的资料
- 受限资源 Discovery-only
- 许可证/rights/access condition 强制记录
- 机构/馆藏/永久标识符保存
- 跨站去重
- Query Expansion
- Acquisition Queue
- Source Gap Search
- Source Watch hooks
- 官方机构优先级

## v1.7 Architecture Freeze P0

本版加入并锁定最后 8 个 P0：

1. Historical Calendar Engine
2. Historical Metrology / Currency Engine
3. Multilingual Text Layer
4. Research Question / Hypothesis Engine
5. Golden Corpus / Regression
6. Evidence Coverage Engine
7. Historical Text / Philology Engine
8. Research Run / Reproducibility

从 v1.7 开始，RC0 架构冻结。后续原则：
**停止继续扩规格，进入真实开发与真实史料运行。**
