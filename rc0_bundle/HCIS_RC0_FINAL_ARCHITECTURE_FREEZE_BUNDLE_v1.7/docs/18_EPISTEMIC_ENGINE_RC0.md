# RC0 Epistemic Engine

RC0 must implement the minimum epistemic guardrails even before V2/V3 reasoning.

## Mandatory distinctions

- Source text
- Claim
- Observation
- FactCandidate
- Interpretation candidate
- Unknown / Missing
- Conflict

## Missingness

Support at least:
- ABSENT
- UNKNOWN
- NOT_RECORDED
- LOST_SOURCE
- UNOBSERVABLE
- PARTIALLY_OBSERVED

No evidence must never be silently converted to ABSENT.

## Evidence aggregation

Show both:
- raw supporting source count
- independent source-cluster count

## Falsification hooks

Important FactCandidates must support:
- counterevidence refs
- “what would falsify this” notes/hooks
- unresolved alternative explanation refs

RC0 does not need autonomous causal falsification, but the schema cannot discard counterevidence.

## Model disagreement

If multiple extractors/models disagree:
- retain outputs and versions
- create disagreement/conflict
- do not average into false precision

## Confidence

Confidence is model/system assessment, not probability of metaphysical truth.
UI must not display false precision without explanation.
