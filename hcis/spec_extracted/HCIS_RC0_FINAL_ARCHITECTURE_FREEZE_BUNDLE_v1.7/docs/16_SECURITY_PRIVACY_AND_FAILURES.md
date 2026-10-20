# Security, Privacy & Failure Handling

## local_only

Every SourceVersion can be:
`local_only=true`

Model Gateway must enforce:
- no cloud extraction
- no cloud embedding
- no cloud OCR
unless user explicitly changes policy.

## Raw model outputs

Store outside core truth tables:
- raw response
- error
- schema validation result
- model version
- prompt/rule version

## Fail-safe

Partial worker failure:
- Source remains intact
- job state visible
- no silent success
- upstream valid outputs remain
- downstream dependent outputs not marked current

## Model hallucination containment

LLM output is candidate/extraction only.
It cannot:
- invent SourceLocation
- invent missing page
- invent external citation
- silently turn inference into observation
