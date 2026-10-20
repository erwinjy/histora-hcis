# Third-Party Adapter Map

## MinerUAdapter
Input: SourceVersion path
Output: normalized DocumentParseResult:
- pages
- blocks
- reading order
- tables
- images
- source coordinates
- parser raw artifact path

## PaddleOCRAdapter
Input: page/image
Output:
- recognized text
- bounding boxes
- confidence
- OCR model/version

## DeezyMatchAdapter
Use only for candidate generation/ranking.
It must never decide canonical identity by itself.

## TResPlaceResolverAdapter
Reuse recognizer/ranker/linker concepts and code where practical.
HCIS must be able to swap the underlying KB from Wikidata to a historical China gazetteer.
Never assume modern coordinates/names are valid for all time periods.

## MapReaderAdapter
Lazy-load only when map/image collections require it.
Do not make core startup depend on ML vision weights.

## NetworkXGraphProjection
Graph is a derived projection.
SQLite/HCIS knowledge objects remain authoritative.
