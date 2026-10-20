# Framework Requirements Registry

Total requirements: **95**

| ID | Requirement | Classification | Execution mapping |
|---|---|---|---|
| F001 | Document Authority | POLICY | Master Framework controls architecture drift |
| F002 | User only supplies source material | RC0_CORE | No manual core knowledge maintenance |
| F003 | Evidence First | RC0_CORE | Every claim/observation/evidence traceable |
| F004 | Uncertainty First | RC0_CORE | UNKNOWN/DISPUTED and uncertainty fields |
| F005 | Observation != Interpretation | RC0_CORE | Separate Claim/Observation/FactCandidate |
| F006 | Source Independence | RC0_CORE | SourceRelation + independent clusters |
| F007 | Contemporary Meaning | RC0_HOOK | CONCEPT entity + semantic-time future extension |
| F008 | Absence != evidence of absence | RC0_CORE | Missingness states |
| F009 | Simulation calibrated | FUTURE | Real-world gate now; simulation later |
| F010 | Source World | RC0_CORE | Source/Version/Vault |
| F011 | Observation World | RC0_CORE | Observation/Proxy |
| F012 | Objective World | RC0_HOOK | FactCandidate now; WorldState future |
| F013 | Subjective World | FUTURE_HOOK | InformationSet/Belief |
| F014 | Social World | RC0_HOOK | Entities/relations |
| F015 | Causal World | FUTURE_HOOK | CausalRelation/Feedback/Shock |
| F016 | Counterfactual World | FUTURE_HOOK | Scenario |
| F017 | Narrative evidence | RC0_CORE | Document pipeline |
| F018 | Administrative/economic/demographic evidence | RC0_CORE | CSV/XLSX Observation |
| F019 | Archaeological evidence | RC0_HOOK | Multimodal Source/Observation |
| F020 | Environmental/biological/astronomical evidence | RC0_HOOK | Observation/Proxy generic schema |
| F021 | Multimodal evidence | RC0_CORE | Image/PDF/OCR + MapReader adapter |
| F022 | Authenticity | RC0_CORE | SourceCriticismProfile |
| F023 | Transmission/Genealogy | RC0_CORE | SourceRelation |
| F024 | Textual Variants | RC0_CORE | TextualVariant/VariantGroup |
| F025 | Survival Bias | RC0_CORE | SourceCriticismProfile notes |
| F026 | Claim/Evidence/Fact separation | RC0_CORE | Separate objects/tables |
| F027 | Missingness Model | RC0_CORE | Epistemic Engine |
| F028 | Historical Semantic Layer | RC0_HOOK | CONCEPT + time/context |
| F029 | Entity Resolution | RC0_CORE | alias/candidate/merge/split/relink |
| F030 | Historical Time | RC0_CORE | original expression + normalized interval |
| F031 | Historical GIS | RC0_CORE | Place + resolver + valid time hook |
| F032 | 12 first-class world dimensions | FUTURE_HOOK | WorldState dimensions registry |
| F033 | Technology first-class | RC0_HOOK | TECHNOLOGY entity; not optional domain module |
| F034 | Decision/Opportunity/Psychology | FUTURE_HOOK | Decision/InformationSet/Belief |
| F035 | Organization as Agent/Institutional Memory | FUTURE_HOOK | Organization + HistoricalMemory |
| F036 | Law/Household/Religion/Education/Communication | RC0_HOOK | typed entities/relations; future world state |
| F037 | Demography/Climate/Agriculture/Finance/Health/Ecology | RC0_CORE | generic structured Observation + units |
| F038 | Logistics/Military | RC0_HOOK | typed variables/Observation |
| F039 | Trust/Legitimacy | FUTURE_HOOK | WorldState variables |
| F040 | Stock/Flow | FUTURE_HOOK | WorldState relationship hooks |
| F041 | Time Lag/Threshold/Resilience/Capacity | FUTURE_HOOK | CausalRelation/WorldState hooks |
| F042 | Distribution/Urban-Rural | FUTURE_HOOK | group/location aware Observation |
| F043 | Feedback/Path Dependence/Emergence/Shock | FUTURE_HOOK | causal hooks |
| F044 | Spatial Heterogeneity | RC0_CORE | time/place/group on Observation and relations |
| F045 | Micro-Macro Bridge | FUTURE_HOOK | actor/group/world refs |
| F046 | Causal Identification | FUTURE | reserved schema; not RC0 algorithm |
| F047 | Epistemic Engine | RC0_CORE | docs/18 + data separation |
| F048 | Falsification/Competing Explanations | RC0_HOOK | counterevidence/alternative refs |
| F049 | Model Disagreement | RC0_CORE | retain multiple outputs/conflicts |
| F050 | Uncertainty Propagation | FUTURE_HOOK | uncertainty fields/dependencies |
| F051 | Historical Backtesting | FUTURE | real-world test foundation |
| F052 | Counterfactual Discipline | FUTURE | Scenario hook only |
| F053 | Reproducibility/Versioning | RC0_CORE | versions/build manifest/lock |
| F054 | Immutable Source Vault | RC0_CORE | hard gate |
| F055 | Fact/Evidence/Causal/Cognitive/Influence/Interpretation graphs | RC0_HOOK | graph projection now; typed future edges |
| F056 | WorldState/Dynamics | FUTURE_HOOK | stable refs |
| F057 | Multi-resolution History | FUTURE_HOOK | event/time hierarchy + memory addendum |
| F058 | Dynamic Boundaries | RC0_HOOK | valid time/place on entities/relations |
| F059 | V1 refinery | RC0_CORE | entire RC0 scope |
| F060 | V2/V3/V4 evolution | POLICY | future hooks and migration rules |
| F061 | Forbidden deviations | RC0_CORE | Gate G19 |
| F062 | Domain module rules | POLICY | extend variables, not arbitrary new worlds |
| F063 | Architecture governance/change control | POLICY | Framework change required |
| F064 | Hierarchical Long-Horizon Memory | FUTURE_HOOK | Framework Addendum v1.1 |
| F065 | Incremental Reprocessing | RC0_CORE | DependencyEdge + stale/recompute |
| F066 | Strategic Interaction / Game Theory | FUTURE_HOOK | Decision/InformationSet + Framework Addendum v1.1 |
| F067 | Behavioral Economics / Psychology | FUTURE_HOOK | Belief/Decision/Interpretation hooks + Addendum |
| F068 | Global Interdependence | FUTURE_HOOK | time/place-aware observations, shocks, relations |
| F069 | Sensitivity / Butterfly Effects | FUTURE_HOOK | threshold/contingency/sensitivity future causal layer |
| F070 | External Mature Project Reuse | POLICY | EXTERNAL_REFERENCE_PROJECTS_AND_REUSE_MAP.md |
| F071 | Multi-provider Model Control Center | RC0_CORE | docs/20-23 + provider adapters |
| F072 | Local Model Discovery and Selection | RC0_CORE | Ollama model discovery + UI |
| F073 | Per-task Model Routing | RC0_CORE | TaskRoutingPolicy |
| F074 | Model Capability Labels | RC0_CORE | ModelProfile capabilities |
| F075 | Model Privacy Enforcement | RC0_CORE | LOCAL_ONLY routing hard gate |
| F076 | Model Usage/Cost Accounting | RC0_CORE | ModelCall records |
| F077 | Model Benchmark/Escalation | RC0_HOOK | benchmark + AUTO router |
| F078 | Provider Secret Safety | RC0_CORE | secret_ref / OS keychain |
| F079 | Official Source Acquisition Engine | RC0_CORE | docs/24-27 |
| F080 | API/IIIF/OAI-PMH/SRU First | RC0_CORE | official connector protocol order |
| F081 | Rights-aware Auto Download | RC0_CORE | RightsDecision gate |
| F082 | Institutional Provenance Preservation | RC0_CORE | AcquisitionCandidate -> SourceVersion metadata |
| F083 | Cross-provider Deduplication | RC0_CORE | persistent ID/hash/bibliographic fingerprint |
| F084 | Source Gap Search | RC0_CORE | AcquisitionTask from disputed/missing evidence |
| F085 | Restricted Resource Discovery-only | RC0_CORE | DISCOVERY_ONLY access mode |
| F086 | Source Watch | FUTURE_HOOK | institution update monitoring hook |
| F087 | Historical Calendar Engine | RC0_CORE | docs/28 |
| F088 | Historical Metrology / Currency Engine | RC0_CORE | docs/29 |
| F089 | Multilingual Text Layer | RC0_CORE | docs/30 |
| F090 | Research Question / Hypothesis Engine | RC0_CORE | docs/31 |
| F091 | Golden Corpus / Regression | RC0_CORE | docs/32 |
| F092 | Evidence Coverage Engine | RC0_CORE | docs/33 |
| F093 | Historical Text / Philology Engine | RC0_CORE | docs/34 |
| F094 | Research Run / Reproducibility | RC0_CORE | docs/35 |
| F095 | Architecture Freeze after v1.7 | POLICY | real-world execution before more speculative scope |
