# P1 Hooks — Do Not Block RC0

These are reserved, not mandatory before RC0 runtime:

## Source Vault Fixity
- periodic hash verification
- bit rot / missing file detection
- primary/backup vault consistency

## Human Adjudication
- correction record
- reason/evidence
- soft lock / hard lock
- model rerun respects explicit adjudication

## Confidence Calibration
- raw confidence
- calibrated confidence
- task/model-specific calibration

Do not expand these into large subsystems before real RC0 usage unless a blocker emerges.
