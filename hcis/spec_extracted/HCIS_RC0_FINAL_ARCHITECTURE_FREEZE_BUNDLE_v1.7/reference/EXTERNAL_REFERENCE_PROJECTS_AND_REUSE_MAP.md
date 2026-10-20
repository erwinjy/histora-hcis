# External Reference Projects & Reuse Map

This file records the mature projects HCIS should reuse or learn from. It prevents future Agents from rebuilding known solutions or forgetting validated reference work.

## A. Direct / Adapter Reuse in RC0

### MinerU
Role: document parsing / structured locators.
Policy: direct adapter integration, pinned upstream version.

### PaddleOCR
Role: OCR / document vision fallback, including Chinese historical-document use cases.
Policy: direct adapter integration.

### DeezyMatch
Role: noisy/variant string candidate matching.
Policy: candidate generation only; never authoritative identity resolution.

### T-Res
Role: historical toponym recognition/linking pipeline.
Policy: reuse pipeline concepts/code behind a replaceable KB adapter.

### MapReader
Role: historical map image analysis.
Policy: lazy optional adapter.

### NetworkX
Role: derived graph projection/analysis.
Policy: graph cache/view, not truth store.

---

## B. External Data / Benchmark Providers

### CBDB — China Biographical Database
Use: historical person aliases, offices, places and relationship candidates.
Policy: read-only external benchmark; preserve licensing/provenance; HCIS must still create entities from primary sources.

### WHG — World Historical Gazetteer
Use: historical place reconciliation and linked gazetteer data.
Policy: external gazetteer adapter; preserve upstream license/attribution.

### CHGIS — China Historical GIS
Use: Chinese historical administrative/geographic benchmark.
Policy: optional external/user-provided data under applicable license; do not silently redistribute.

### OpenHistoricalMap
Use: historical spatial reference and global historical map context.
Policy: external spatial source, provenance required.

### Seshat Global History Databank
Use: world-state variable design, historical quantitative data, uncertainty coding, crisis/resilience comparisons.
Policy: primarily methodology/benchmark in RC0; optional licensed datasets later.

---

## C. Architecture / Method Reference (do not blindly vendor)

### HoloSim
Use: spatially explicit agent-based historical modelling, calibration against historical observations.
HCIS relevance: V4 Historical World Model and simulation/backtesting.

### Living with Machines
Use: overall historical NLP/ML workflow; parent reference for T-Res, DeezyMatch, MapReader.
HCIS relevance: automatic source refinery methodology.

### EventKG
Use: event-centric temporal knowledge graph and source-dependent temporal relations.
HCIS relevance: Event schema/temporal relation design; extend with Claim/Evidence/epistemics.

### SNAC — Social Networks and Archival Context
Use: person/family/organization/archive linkage.
HCIS relevance: people–organization–source network design.

### Pelagios / Place Attestation ontology
Use: source-attested place statements and historical place semantics.
HCIS relevance: Source → Claim → Place(t), provenance-aware gazetteer design.

### ORBIS
Use: historical transport cost/time/logistics modelling.
HCIS relevance: future Logistics/Infrastructure/Capacity model.

### Mapping the Republic of Letters
Use: correspondence, travel, intellectual and information networks.
HCIS relevance: future Knowledge/Communication/Information diffusion graph.

---

## D. Reuse Rule

Before implementing a new subsystem, Agent must check this map and answer:

1. Is there a mature direct-reuse component?
2. Is there an external benchmark/data source?
3. Is there an established reference schema/method?
4. What HCIS-specific layer remains genuinely unique?

HCIS-specific work should focus on:
- immutable source/provenance
- Claim/Evidence/Fact separation
- Source criticism/genealogy
- Objective vs perceived world
- uncertainty/epistemics
- long-horizon memory
- causal identification
- bounded counterfactual/world modelling
