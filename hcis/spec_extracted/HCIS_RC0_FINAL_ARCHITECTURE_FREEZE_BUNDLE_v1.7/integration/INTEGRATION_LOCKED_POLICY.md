# Integration-Locked Policy v1.7

## Locked components

Primary:
- MinerU
- PaddleOCR
- DeezyMatch
- T-Res
- MapReader
- NetworkX
- pandas/openpyxl for structured evidence

## Rule

Agent may not replace these just because another library is easier.

If blocked:
1. document blocker,
2. preserve adapter,
3. use declared fallback,
4. keep feature DEGRADED,
5. continue unrelated work.

## Environment isolation

Recommended:
- hcis-core Python 3.12
- hcis-mineru dedicated env/service
- hcis-paddleocr dedicated env if needed
- hcis-legacy-nlp Python compatible with DeezyMatch
- hcis-tres dedicated env
- hcis-mapreader dedicated env

## Reproducibility

Every repo must end in an exact commit SHA in:
`third_party/third_party.lock.resolved.json`

If no release is pinned (e.g. T-Res):
- first bootstrap resolves branch once;
- writes exact SHA;
- future bootstrap MUST reuse exact SHA unless `--update` / explicit review.

## Resource awareness

T-Res code alone is not enough.
Health check must distinguish:
- CODE_READY
- RESOURCES_MISSING
- MODEL_MISSING
- READY

Missing T-Res resources must not pretend READY.

## License

Bootstrap must copy upstream LICENSE/NOTICE into:
`third_party/licenses/<component>/`

No summary can replace original license text.
