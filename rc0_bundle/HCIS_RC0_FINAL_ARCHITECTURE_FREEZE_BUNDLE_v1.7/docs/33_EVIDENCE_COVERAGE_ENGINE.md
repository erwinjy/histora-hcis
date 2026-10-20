# Evidence Coverage Engine

## Goal
HCIS must know what it does NOT know.

## Coverage dimensions
- time
- place
- social group
- gender
- institution
- source type
- evidence family
- topic/world dimension
- independent source cluster count
- observational resolution

## CoverageCell
- dimensions
- source_count_raw
- source_count_independent
- claim_count
- observation_count
- bias profile
- missingness
- confidence
- last_calculated

## Coverage Levels
- HIGH
- MEDIUM
- LOW
- VERY_LOW
- UNKNOWN

## Rule
Low evidence coverage must reduce answer certainty.

Do not infer “well known” from many dependent sources.

## Integration
CoverageGap
→ SourceGap
→ Source Acquisition Engine

Examples:
- 1638 Shaanxi peasant life low coverage
- women / non-elite voice absent
- local price series incomplete
