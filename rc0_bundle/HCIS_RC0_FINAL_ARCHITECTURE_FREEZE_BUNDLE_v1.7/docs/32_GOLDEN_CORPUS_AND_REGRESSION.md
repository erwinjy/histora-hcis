# Golden Corpus / Regression System

## Goal
Model/parser/rule upgrades must be measurable.

## GoldenCase
- id
- task_class
- input refs
- expected structured output
- tolerance
- provenance
- adjudicated_by
- version

## Initial task classes
- ENTITY_EXTRACTION
- ENTITY_RESOLUTION
- HISTORICAL_DATE
- CLAIM_EXTRACTION
- HEARSAY_CLASSIFICATION
- SOURCE_GENEALOGY
- TEXTUAL_VARIANT
- STRUCTURED_OBSERVATION
- UNIT_CONVERSION
- PLACE_RESOLUTION

## RegressionRun
- component/model version
- golden corpus version
- pass/fail
- per-task metrics
- json validity
- latency
- cost
- errors

## Upgrade Gate
Any model/parser/rule upgrade must run regression.

A new model is not “better” merely because newer.
If critical benchmark regresses beyond threshold:
- block automatic promotion
- mark candidate
- require review

## User Corrections
Approved human adjudications can become future Golden Cases.
