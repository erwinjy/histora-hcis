# HCIS Framework Addendum v1.1 — Long-Horizon Historical Memory

**Authority:** This addendum extends Master Framework v1.0 and is part of the Source of Truth.

## 1. Problem

HCIS must analyze decades/centuries without relying on an ever-growing LLM context window.

The model must not be expected to “remember all history”.

## 2. Hierarchical Historical Memory

HCIS shall support four logical time scales:

1. **Event Memory** — hours/days/months
2. **Annual State Memory** — year-level state and changes
3. **Period Memory** — reform eras, wars, crisis phases, reign phases
4. **Long-cycle Structural Memory** — decades/centuries: institutions, technology, demography, climate, monetary systems, path dependence

These are derived, evidence-linked memories; none replaces raw evidence.

## 3. Historical Memory Object

Future-compatible object must support:

- memory_id
- memory_level
- valid_time
- place/group
- state_changes
- persistent_effects
- unresolved_disputes
- source_coverage
- evidence_refs
- uncertainty
- generated_by/version
- dependency_refs

## 4. Long-lived Causal Link

A causal/path-dependence relation may span decades.

Support future categories:
- immediate
- medium-term
- structural
- legacy effect
- path dependence

## 5. Incremental Reprocessing

Model/parser/rule upgrade must not require full corpus recomputation unless necessary.

Derived objects maintain dependency edges.
When upstream changes:
- invalidate affected descendants
- recompute selectively
- preserve previous derived versions for audit where configured

## 6. Structured Historical Memory ≠ Free-text Summary

Period/year memories must preserve:
- structured state changes
- evidence
- disputes
- source coverage
- uncertainty

A prose summary alone is insufficient.

## 7. Model Context Strategy

For long-horizon questions, retrieve:
- relevant long-cycle memory
- relevant period states
- critical event chains
- direct raw evidence as needed

Do not blindly stuff the full corpus into the model context.

## 8. RC0 Requirement

RC0 need not generate final Annual/Period/Long-cycle world states, but it must:
- maintain stable time-aware IDs
- maintain DependencyEdge
- expose recomputation infrastructure
- reserve `HistoricalMemory` future schema hook
- avoid architecture that requires full-corpus reprocessing for every correction

## 9. Strategic Interaction / Game Theory

Future HCIS must represent strategic interaction among:
- individuals
- factions
- bureaucracies
- armies
- states
- markets/organizations

A Decision may depend on anticipated reactions by other actors.
Game-theoretic interpretation is an explanatory tool, not automatic proof of motive.

Future hooks should allow:
- actor objectives
- incentives/payoffs
- available strategies
- information asymmetry
- repeated interaction
- coalition/defection
- equilibrium/hypothesis labels
- evidence and uncertainty

## 10. Behavioral Economics / Psychology

Historical decisions may be interpreted using:
- loss aversion
- risk preference
- sunk cost
- confirmation bias
- overconfidence
- authority effects
- trust/fear/status/honor

Such models must be labeled interpretation/hypothesis unless directly supported.
No unsupported clinical diagnosis of historical figures.

## 11. Global Interdependence

Historical worlds are not isolated by modern national boundaries.

World-state and causal models must allow cross-region flows:
- trade
- money/silver
- technology
- information
- migration
- disease
- climate shocks
- war/security competition

Local outcomes may have distant upstream causes and downstream effects.

## 12. Sensitivity / Butterfly Effects

Future causal/simulation layers must distinguish:
- structural pressure
- path dependence
- human agency
- contingency
- high-sensitivity nodes

Small interventions may have large effects only under specific state/threshold conditions.
“Butterfly effect” must not become license for unconstrained storytelling.
