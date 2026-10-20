# Research Run / Reproducibility

## ResearchRun
Every important analytical answer can be persisted as a reproducible run.

Fields:
- research_run_id
- research_question_id
- query
- source_snapshot_id
- evidence_set_hash
- claim_set_hash
- observation_set_hash
- model routing policy version
- exact provider/model calls
- prompt/rule versions
- parser/schema versions
- application version
- third-party lock version
- generated_at
- result artifact
- uncertainty summary

## ResearchRunDiff
Compare two runs:
- new/removed sources
- new/removed claims
- changed entity resolutions
- changed observations
- changed source genealogy
- changed model/rules
- conclusion changes

## Goal
HCIS must answer:

> Why did this conclusion change?

## Snapshot
Support:
- metadata snapshot
- evidence snapshot
- full workspace snapshot hook

A ResearchRun must never rely on “current database state” without version/snapshot references.
