# External Benchmarks & Data Providers

这些不是 HCIS Truth Store。

## Provider Interfaces

### ExternalBiographyProvider
用于 CBDB 等：
- search_person()
- get_alias_candidates()
- get_office_candidates()
- get_source_metadata()

### ExternalGazetteerProvider
用于 WHG / CHGIS / OHM：
- search_place()
- reconcile()
- get_geometry()
- get_valid_time()
- get_license/provenance()

### ExternalHistoricalDatasetProvider
用于 Seshat 等：
- dataset metadata
- variable definitions
- time/place coverage
- license
- provenance

## Rules

1. 外部结果进入 `ExternalCandidate` / `ExternalObservation`。
2. 不得覆盖 HCIS Source-derived object。
3. 必须保存 provider、retrieved_at、license、upstream IDs。
4. 外部 provider 不可用时，HCIS 核心仍能运行。
5. CBDB/CHGIS 等不得被偷偷全量 vendor。
