from pathlib import Path
import json, sys, hashlib

ROOT=Path(__file__).resolve().parent.parent
errors=[]

required=[
"README.md","RUN_AGENT_PROMPT.txt",
"reference/HISTORICAL_CAUSAL_INTELLIGENCE_SYSTEM_FRAMEWORK_v1.0.md",
"reference/HCIS_FRAMEWORK_ADDENDUM_v1.1_LONG_HORIZON_MEMORY.md",
"reference/FRAMEWORK_REQUIREMENTS_REGISTRY.json",
"reference/EXTERNAL_REFERENCE_PROJECTS_AND_REUSE_MAP.md",
"docs/00_AGENT_EXECUTION_PROMPT_RC0.md",
"docs/03_STORAGE_AND_DATABASE_LOCATION_SPEC.md",
"docs/05_CORE_DATA_MODEL.md",
"docs/06_SOURCE_CRITICISM_AND_VARIANTS.md",
"docs/07_STRUCTURED_EVIDENCE_INGESTION.md",
"docs/09_UI_UX_SOURCE_OF_TRUTH.md",
"docs/12_REAL_WORLD_RUN_PROTOCOL.md",
"docs/13_ACCEPTANCE_GATES.md",
"docs/14_SELF_AUDIT_PROTOCOL.md",
"docs/18_EPISTEMIC_ENGINE_RC0.md",
"docs/20_MODEL_CONTROL_CENTER.md",
"docs/23_MODEL_CONTROL_ACCEPTANCE_GATES.md",
"docs/24_SOURCE_ACQUISITION_ENGINE.md",
"docs/27_SOURCE_ACQUISITION_ACCEPTANCE_GATES.md",
"docs/28_HISTORICAL_CALENDAR_ENGINE.md",
"docs/29_HISTORICAL_METROLOGY_AND_CURRENCY.md",
"docs/30_MULTILINGUAL_TEXT_LAYER.md",
"docs/31_RESEARCH_QUESTION_AND_HYPOTHESIS_ENGINE.md",
"docs/32_GOLDEN_CORPUS_AND_REGRESSION.md",
"docs/33_EVIDENCE_COVERAGE_ENGINE.md",
"docs/34_HISTORICAL_TEXT_PHILOLOGY_ENGINE.md",
"docs/35_RESEARCH_RUN_REPRODUCIBILITY.md",
"docs/36_ARCHITECTURE_FREEZE_P0_ACCEPTANCE.md",
"integration/SOURCE_ACQUISITION_CONNECTORS.md",
"config/source_provider_registry.json",
"integration/MODEL_PROVIDER_ADAPTERS.md",
"schemas/source_relation.schema.json",
"schemas/textual_variant.schema.json",
"schemas/source_criticism.schema.json",
"schemas/observation.schema.json",
"schemas/missingness.schema.json",
"integration/INTEGRATION_LOCKED_POLICY.md",
"integration/EXTERNAL_BENCHMARK_ADAPTERS.md",
"third_party/third_party.manifest.json",
"scripts/bootstrap_third_party.ps1","scripts/bootstrap_third_party.sh"
]
for r in required:
    if not (ROOT/r).exists(): errors.append("missing:"+r)

# JSON validity.
for p in list((ROOT/"schemas").glob("*.json"))+[ROOT/"third_party/third_party.manifest.json",ROOT/"reference/FRAMEWORK_REQUIREMENTS_REGISTRY.json"]:
    try: json.loads(p.read_text(encoding="utf-8"))
    except Exception as e: errors.append(f"json:{p.name}:{e}")

# Config required literal checks (stdlib only).
cfg=(ROOT/"config/defaults.yaml").read_text(encoding="utf-8")
for needle in ["bundle_version: 1.7","workspace_id:","source_genealogy: true","structured_xlsx: true","require_real_cross_source: true"]:
    if needle not in cfg: errors.append("config:"+needle)

coverage={
"Claim ≠ Fact":["docs/00_AGENT_EXECUTION_PROMPT_RC0.md","docs/13_ACCEPTANCE_GATES.md"],
"SourceRelation":["docs/05_CORE_DATA_MODEL.md"],
"TextualVariant":["docs/05_CORE_DATA_MODEL.md"],
"BLOCKED_EXTERNAL":["docs/12_REAL_WORLD_RUN_PROTOCOL.md"],
"SELF_AUDIT!=PASS":["docs/12_REAL_WORLD_RUN_PROTOCOL.md"],
"workspace_id":["docs/03_STORAGE_AND_DATABASE_LOCATION_SPEC.md"],
"HistoricalMemory":["reference/HCIS_FRAMEWORK_ADDENDUM_v1.1_LONG_HORIZON_MEMORY.md"],
"NOT_RECORDED":["docs/18_EPISTEMIC_ENGINE_RC0.md"]
}
for needle,paths in coverage.items():
    if not any(needle in (ROOT/p).read_text(encoding="utf-8") for p in paths):
        errors.append("coverage:"+needle)

# Ensure superseded ambiguous docs are not present.
for obsolete in ["docs/06_REAL_WORLD_RUN_PROTOCOL.md","docs/07_ACCEPTANCE_GATES.md","docs/08_SELF_AUDIT_PROTOCOL.md"]:
    if (ROOT/obsolete).exists(): errors.append("obsolete:"+obsolete)

# Requirements registry completeness.
try:
    reg=json.loads((ROOT/"reference/FRAMEWORK_REQUIREMENTS_REGISTRY.json").read_text(encoding="utf-8"))
    if len(reg.get("requirements",[])) < 95: errors.append("requirements_registry_too_small")
except Exception as e:
    errors.append("requirements_registry:"+str(e))

print(json.dumps({"status":"PASS" if not errors else "FAIL","errors":errors},ensure_ascii=False,indent=2))
sys.exit(0 if not errors else 1)
