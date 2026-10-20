# Third-Party Acceptance Gates v1.7

## Every adapter
- exact version/commit visible
- health state visible
- failure reason visible
- no mutation of Source Vault
- unrelated HCIS functions survive component failure

## MinerU
- one real PDF parsed
- SourceLocation preserved
- fallback tested

## PaddleOCR
- one real scan processed
- bbox/confidence persisted
- derived-only

## DeezyMatch
- noisy candidate matching works
- never auto-canonicalizes identity

## T-Res
- exact SHA persisted
- repeated bootstrap reuses same SHA
- resource status differentiates CODE_READY vs RESOURCES_MISSING
- KB replaceable

## MapReader
- lazy
- application startup independent of MapReader availability

## NetworkX
- graph rebuild from DB
- graph deletion never deletes truth

## Structured stack
- CSV + XLSX parse
- row/cell SourceLocation
- data-quality report
