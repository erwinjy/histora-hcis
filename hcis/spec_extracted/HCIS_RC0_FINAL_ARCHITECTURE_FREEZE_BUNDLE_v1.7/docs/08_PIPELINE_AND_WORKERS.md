# Pipeline & Workers

## Narrative / Document Path

```text
INGEST
→ HASH / VAULT
→ FORMAT
→ PARSE
→ OCR when needed
→ STRUCTURE
→ METADATA CANDIDATES
→ SOURCE CRITICISM CANDIDATES
→ SEGMENTS
→ ENTITY MENTIONS
→ ENTITY RESOLUTION
→ TIME
→ PLACE
→ EVENT
→ CLAIM
→ EVIDENCE
→ CONFLICT
→ SOURCE GENEALOGY / VARIANT DETECTION
→ INDEX / GRAPH
```

## Structured Path

```text
INGEST
→ HASH / VAULT
→ CSV/XLSX parser
→ TABLE/SCHEMA detection
→ COLUMN SEMANTIC CANDIDATES
→ ROW/CELL SourceLocation
→ Observation
→ Unit / Time / Place normalization
→ Proxy Interpretation candidates
→ Evidence / Conflict
→ Index
```

## Worker roles

1. Ingestion
2. DocumentParser
3. OCR
4. Structure
5. Metadata
6. SourceCriticism
7. VariantDetector
8. Entity
9. EntityResolver
10. Temporal
11. PlaceResolver
12. Event
13. Claim
14. StructuredDataset
15. Observation
16. Evidence
17. Conflict
18. SourceGenealogy
19. Index/Graph
20. Recompute

## LLM Safety

Structured model output 必须：
- JSON Schema validate
- invalid → no core write
- raw diagnostics retained
- repair/retry bounded
- exhausted → degraded/failed

## Model routing

Tier 0 deterministic:
hash/schema/units/SQL/FTS/basic table parsing.

Tier 1 local/cheap:
classification/basic extraction.

Tier 2 medium:
entity resolution/event/claim repair.

Tier 3 strong:
hard ambiguity/source comparison.

RC0 不用 LLM 自动生成最终因果事实。

## Architecture-Freeze P0 Workers

21. HistoricalCalendarWorker
22. HistoricalMetrologyWorker
23. TextLayerWorker
24. PhilologyWorker
25. ResearchQuestion/HypothesisService
26. EvidenceCoverageWorker
27. GoldenRegressionRunner
28. ResearchRunService
