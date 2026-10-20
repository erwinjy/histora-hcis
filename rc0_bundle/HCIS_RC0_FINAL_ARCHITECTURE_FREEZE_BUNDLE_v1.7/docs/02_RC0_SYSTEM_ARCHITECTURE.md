# RC0 System Architecture

```text
Tauri 2 + React/TypeScript
        │
        ▼
Local FastAPI
        │
 ┌──────┼────────────┬────────────┬──────────────┐
 ▼      ▼            ▼            ▼              ▼
Storage Job Engine   Parsers      Knowledge       Model Gateway
 │      │            │            Store           │
 │      │            ├ MinerU     ├ SQLite/FTS5   ├ OpenAI-compatible
 │      │            ├ Native     ├ Relations     ├ Ollama
 │      │            ├ OCR        ├ Provenance    └ Mock
 │      │            └ Structured └ Graph Projection
 │      │
 │      └ persistent/resumable
 ▼
User-selected Workspace
```

## 核心分层

### Immutable Layer
- Source files
- SourceVersion bytes
- checksums

### Parsed Layer
- pages
- blocks
- OCR
- table cells
- dataset rows

### Epistemic Layer
- Claim
- Evidence
- Conflict
- SourceCriticism
- SourceGenealogy
- TextualVariant
- FactCandidate

### Semantic Layer
- Entity
- Event
- Relation
- Observation

### Derived Index Layer
- FTS
- embeddings
- graph projection
- cache

Derived Index 可全部删除并重建。

## Adapter Boundary

必须有：

- DocumentParserAdapter
- OCRAdapter
- StructuredDatasetAdapter
- ModelProvider
- EmbeddingProvider
- EntityCandidateMatcher
- PlaceResolver
- ExternalBiographyProvider
- ExternalGazetteerProvider
- ExternalHistoricalDatasetProvider
- GraphProjection
- VectorSearchAdapter

核心业务层不得直接依赖具体厂商实现。

## Incremental Recompute

所有派生对象记录：
- upstream IDs
- extraction_run_id
- parser/model/rule/schema version
- created_at
- stale status

上游变化只增量重算受影响对象。

## Model Control Center
See docs/20-23. Model Gateway is governed by Provider Profiles, Model Profiles, task routing, privacy and usage accounting.

## Source Acquisition Engine
Official-source discovery/download sits upstream of Source Vault.
Only files permitted by RightsDecision enter automatic download.
Discovery-only metadata never masquerades as locally acquired evidence.
