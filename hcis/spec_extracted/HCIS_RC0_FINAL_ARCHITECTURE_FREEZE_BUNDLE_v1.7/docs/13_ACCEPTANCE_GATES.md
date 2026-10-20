# RC0 v1.7 Acceptance Gates

## G0 Package / Build
- clean install
- migrations
- app launch
- backend health

## G1 Workspace/Storage
- configurable locations
- Chinese path
- persistence
- workspace_id
- DB relocation
- rollback
- missing drive protection
- no silent empty DB
- Derived/Cache relocation

## G2 Immutable Source
- hash
- immutable bytes
- Source/SourceVersion
- dedupe
- derived deletion never deletes source

## G3 Provenance
- Segment → SourceLocation
- Claim → SourceLocation
- Observation → row/cell SourceLocation
- Evidence → source/claim/observation
- UI evidence jump

## G4 Claim ≠ Fact
- separate storage
- separate semantics
- separate UI labels

## G5 Source Criticism
- SourceCriticismProfile
- authenticity status
- independence status
- transmission notes

## G6 Source Genealogy
- SourceRelation
- independent cluster count
- copied sources do not inflate independence

## G7 Textual Variants
- VariantGroup
- OCR error distinguished from real variant

## G8 Structured Evidence
- CSV
- XLSX
- Observation
- unit/time/place/group
- proxy/direct distinction
- registered population not auto-converted to population fact

## G9 Uncertainty
UNKNOWN / DISPUTED / model disagreement / low-confidence.

## G10 Entity
alias/candidate/MERGE/SPLIT/RELINK/RECALCULATE.

## G11 Failure Safety
invalid model JSON, OCR failure, parser failure, bad dataset row cannot pollute core data.

## G12 Conflict
conflicting claims/observations coexist.

## G13 Recompute
derived delete/rebuild; version tracked; incremental stale propagation.

## G14 Privacy
local-only source cannot go cloud.

## G15 Third-party
locked versions; health/version status; fallback; dependency isolation.

## G16 UI Evidence-first
1–2 clicks from Entity/Event/Claim/Fact/Observation to evidence.

## G17 Future Compatibility
stable IDs/time/place/evidence hooks allow future WorldState/etc.

## G18 Real Corpus HARD GATE
real narrative + real OCR + real structured + cross-source all completed.

## G19 Architecture Drift
direct FAIL if:
- user must manually maintain core knowledge
- Vector DB becomes truth store
- source overwritten
- Claim/Fact collapsed
- provenance dropped
- uncertainty dropped
- Source Genealogy omitted
- structured evidence omitted
- DB path hardcoded
- real-corpus requirement bypassed

## G20 Model Control Center
必须通过 `docs/23_MODEL_CONTROL_ACCEPTANCE_GATES.md` 全部 CORE 项。

## G21 Model Privacy / Reproducibility
- local-only hard enforcement
- model/provider/prompt version trace
- no silent overwrite after model change

## G22 Source Acquisition Engine
必须通过 `docs/27_SOURCE_ACQUISITION_ACCEPTANCE_GATES.md`。

## G23 Architecture Freeze P0
必须通过 `docs/36_ARCHITECTURE_FREEZE_P0_ACCEPTANCE.md`。

## G24 Architecture Freeze
v1.7 之后不得因“想到新功能”继续扩大 RC0；除非真实运行暴露 blocker。
