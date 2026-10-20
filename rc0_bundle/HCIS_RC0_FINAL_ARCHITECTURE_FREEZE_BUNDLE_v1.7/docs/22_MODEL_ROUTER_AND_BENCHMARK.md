# Model Router & Benchmark

## Routing priority

1. Privacy hard constraint
2. Required capability
3. Availability/health
4. Task-specific user policy
5. Complexity tier
6. Benchmark quality
7. Context window
8. Cost/latency preference

Privacy/capability are HARD constraints.
Cost/latency are preferences unless user budget creates a hard block.

## Complexity Score

Router may compute 0–100 using:
- text length
- number of entities/candidates
- ambiguity
- number of sources
- conflict count
- required reasoning depth

Suggested:
- 0–30 local small
- 31–70 medium
- 71–100 strongest permitted

Do not treat thresholds as epistemic truth; user can configure.

## Escalation

If:
- schema repair exhausted
- confidence below threshold
- model disagreement
- entity ambiguity remains

escalate to stronger permitted model.

## Benchmark Corpus

Must include:
- Classical Chinese snippets
- modern Chinese historical scholarship snippets
- alias disambiguation
- same-name different-person cases
- rumor/reported/asserted claims
- date/number conflicts
- JSON schema extraction

Metrics:
- extraction exactness / curated score
- valid JSON %
- hallucinated SourceLocation count (must be zero)
- latency
- cost
- failure rate
