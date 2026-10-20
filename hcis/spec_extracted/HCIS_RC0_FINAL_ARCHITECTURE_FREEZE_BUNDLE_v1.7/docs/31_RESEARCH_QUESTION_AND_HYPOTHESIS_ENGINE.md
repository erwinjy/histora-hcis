# Research Question / Hypothesis Engine

## ResearchQuestion
- id
- question
- scope_time
- scope_place
- scope_entities
- status
- created_at
- research_run refs

## Hypothesis
- id
- research_question_id
- statement
- hypothesis_type
- status
- supporting_evidence
- contradicting_evidence
- missing_evidence
- alternative_hypotheses
- falsification_conditions
- confidence
- last_evaluated

## Status
- OPEN
- SUPPORTED
- WEAKENED
- DISPUTED
- REJECTED
- UNKNOWN

## Rule
HCIS must not collapse all explanations into generic “multiple factors”.

Each competing explanation should remain separately testable.

## Source Acquisition Integration
ResearchQuestion/Hypothesis may generate SourceGap tasks:
- missing supporting evidence
- missing contradicting evidence
- missing independent evidence
- missing coverage dimension

Search must not be confirmation-only.
