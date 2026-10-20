# Architecture Freeze P0 Acceptance

## P0-1 Calendar
- original date retained
- normalized interval derived
- conversion version recorded
- uncertain dates remain ranges/uncertain

## P0-2 Metrology
- original unit retained
- time/place-specific conversion
- ranges/uncertainty supported
- currency ratio not fixed globally

## P0-3 Multilingual
- multiple TextLayers
- translation links to source layer
- Claim extraction layer recorded

## P0-4 Research/Hypothesis
- ResearchQuestion
- competing Hypotheses
- supporting + contradicting evidence
- falsification condition
- source-gap integration

## P0-5 Golden/Regression
- GoldenCase
- RegressionRun
- model/parser/rule upgrade gate

## P0-6 Evidence Coverage
- time/place/group/source-type coverage
- independent source count
- coverage gap → acquisition task

## P0-7 Philology
- original preserved
- normalization trace
- OCR correction distinguished from textual variant

## P0-8 ResearchRun
- reproducible metadata
- evidence hash/snapshot refs
- run diff
- conclusion-change explanation

Any missing P0 item = ARCHITECTURE_FREEZE_FAIL.
