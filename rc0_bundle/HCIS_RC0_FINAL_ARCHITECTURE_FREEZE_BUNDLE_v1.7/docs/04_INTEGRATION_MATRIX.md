# Integration Matrix

| Capability | Locked Primary | Fallback | Truth role |
|---|---|---|---|
| PDF/doc parse | MinerU | Native/PyMuPDF | parsed derivative |
| OCR | PaddleOCR | degraded/no OCR | parsed derivative |
| Fuzzy candidate | DeezyMatch | RapidFuzz | candidate only |
| Place resolution | T-Res adapter | internal + gazetteer | candidate only |
| Historical map CV | MapReader | disabled/lazy | observation helper |
| Graph | NetworkX | relational queries | derived projection |
| Full text | SQLite FTS5 | SQL fallback | derived index |
| Vector | optional FAISS/Qdrant | off | derived index |
| LLM | OpenAI-compatible | Ollama | extractor/reasoner |
| Structured dataset | pandas/openpyxl/csv | Python stdlib | parsed derivative |

## HCIS-owned core

第三方不能代替：

- Source Vault
- SourceVersion/Location
- Source Genealogy
- Source Criticism
- Textual Variants
- Claim
- Evidence
- FactCandidate
- Conflict
- Observation
- Epistemic status
- Recompute dependency
- Audit
