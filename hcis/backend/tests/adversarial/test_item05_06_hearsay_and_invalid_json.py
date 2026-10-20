"""Adversarial items 5 and 6 — hearsay extracted as asserted; invalid model JSON.

Item 5 is Gate G4 at the extraction boundary: a sentence that begins 聞/或云 must
arrive as REPORTED/RUMORED, and the pipeline must record *why*. Item 6 is Gate G11:
a model response that fails its schema may never become a core row.
"""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest
from sqlalchemy import select

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
import conftest_extra as extra  # noqa: E402

from hcis.core.enums import ClaimEpistemicStatus, FactStatus  # noqa: E402
from hcis.core.enums_ext import TaskClass  # noqa: E402
from hcis.domain.models import Claim, Entity, FactCandidate, ModelCall, Observation  # noqa: E402
from hcis.domain.models_ext import DerivedState, ExtractionRun, ParsedArtifact  # noqa: E402
from hcis.services.extraction import extract_claims  # noqa: E402
from hcis.services.knowledge import KnowledgeWriter  # noqa: E402

db = extra.db
runtime_env = extra.runtime_env

HEARSAY_LINES = [
    ("聞賊衆十萬，號稱百萬，圍開封城。", ClaimEpistemicStatus.REPORTED),
    ("或云其已死，未可知也。", ClaimEpistemicStatus.RUMORED),
    ("戶部奏稱陝西大旱。", ClaimEpistemicStatus.REPORTED),
]
# a first-hand witness sentence, to prove the classifier is not just saying
# "not ASSERTED" to everything it sees
ASSERTION_LINE = "予親見虜兵入牆子嶺，京師戒嚴。"


@pytest.fixture
def hearsay_source(runtime_env, db):
    text = "\n".join(line for line, _ in HEARSAY_LINES) + "\n" + ASSERTION_LINE + "\n"
    imported = extra.ingest_text(db, runtime_env["root"], text, "傳聞.txt", title="傳聞測試")
    extra.run_pipeline(db, imported["source_version_id"], stages=["PARSE", "SEGMENT", "CLAIM", "FACT"])
    return {"db": db, "version_id": imported["source_version_id"]}


def test_hearsay_sentences_are_never_recorded_as_assertions(hearsay_source):
    session = hearsay_source["db"]
    claims = session.scalars(select(Claim)).all()
    assert claims, "the hearsay segments must still produce claims"
    seen = 0
    for line, expected in HEARSAY_LINES:
        matched = [c for c in claims if (c.object_json or {}).get("quote", "").startswith(line[:6])]
        if not matched:
            continue  # the conservative extractor produced no triple for this sentence
        seen += 1
        claim = matched[0]
        assert claim.epistemic_status == expected.value, (line, claim.epistemic_status)
        assert claim.object_json["_extraction"]["status_markers"], claim.object_json
    assert seen >= 2, f"too few hearsay sentences produced claims: {seen}"
    # the invariant itself: no hearsay marker ever yields ASSERTED
    for claim in claims:
        quote = (claim.object_json or {}).get("quote", "")
        markers = claim.object_json["_extraction"]["status_markers"] or []
        if any(m in quote for m in ("聞", "或云", "相傳", "奏稱", "傳聞")):
            assert claim.epistemic_status != ClaimEpistemicStatus.ASSERTED.value, (quote, markers)


def test_assertion_is_still_asserted(hearsay_source):
    """The allow path: the classifier is not simply returning non-ASSERTED for all."""
    session = hearsay_source["db"]
    authored = [c for c in session.scalars(select(Claim)).all()
                if ASSERTION_LINE[:6] in (c.object_json or {}).get("quote", "")]
    assert authored, [c.object_json for c in session.scalars(select(Claim)).all()]
    assert authored[0].epistemic_status == ClaimEpistemicStatus.ASSERTED.value, authored[0].object_json
    assert "witness" in authored[0].object_json["_extraction"]["status_rationale"]


def test_hearsay_claim_count_is_reported_by_the_writer(runtime_env, db):
    imported = extra.ingest_text(db, runtime_env["root"], "聞賊衆十萬，圍開封城。\n", "count.txt",
                                 title="計數")
    extra.run_pipeline(db, imported["source_version_id"], stages=["PARSE", "SEGMENT"])
    counts = KnowledgeWriter(db).extract_version(imported["source_version_id"])
    assert counts["claims"] >= 1, counts
    assert counts.get("hearsay_claims", 0) >= 1, counts


def test_no_verified_fact_from_hearsay_only(hearsay_source):
    session = hearsay_source["db"]
    facts = session.scalars(select(FactCandidate)).all()
    assert facts
    for fact in facts:
        assert fact.status != FactStatus.VERIFIED.value, fact.__dict__
        if fact.object_json.get("hearsay_only"):
            assert fact.status in (FactStatus.UNKNOWN.value, FactStatus.POSSIBLE.value,
                                   FactStatus.DISPUTED.value), fact.__dict__


def test_extract_claims_keeps_the_original_wording_and_the_rationale():
    payload = extract_claims("或云其已死，未可知也")[0].payload
    assert payload["epistemic_status"] == ClaimEpistemicStatus.RUMORED.value
    assert payload["object"]["quote"] == "或云其已死，未可知也"
    assert "transmitted-speech" in payload["status_rationale"]
    assert payload["status_markers"] == ["或云"]


# --------------------------------------------------------------------------- #
# item 6 — invalid model output
# --------------------------------------------------------------------------- #
SCHEMA = {"type": "object", "properties": {"persons": {"type": "array",
          "items": {"type": "object", "properties": {"name": {"type": "string"}},
          "required": ["name"]}}}, "required": ["persons"]}


def _gateway(session, responses):
    from hcis.model_control.providers import MockProvider
    from hcis.model_control.registry import ModelRegistry
    from hcis.model_control.secrets import InMemorySecretStore
    from hcis.model_control.service import ModelControlService
    from hcis.model_control.usage import BudgetGuard, UsageLedger

    secrets = InMemorySecretStore()
    registry = ModelRegistry(secret_store=secrets)
    provider = registry.create_provider(session, name="bad-json-provider", provider_type="mock",
                                        base_url="mock://bad", locality="LOCAL", enabled=True)
    profile = registry.register_manual_model(session, provider["provider_id"], "broken-model",
                                             capabilities={"text": True, "vision": False,
                                                           "structured_output": True,
                                                           "json_schema": True, "tools": False,
                                                           "embeddings": False, "reasoning": False})
    registry.set_model_status(session, profile["model_profile_id"], "READY")
    service = ModelControlService(registry=registry, ledger=UsageLedger(), budget=BudgetGuard(UsageLedger()),
                                  secret_store=secrets,
                                  provider_factory=lambda s, pid, mid: MockProvider(models=[mid],
                                                                                    responses=responses))
    return service, provider["provider_id"]


def test_invalid_model_json_writes_no_core_rows(runtime_env, db):
    """Schema-invalid answers may only live in ParsedArtifact, never in claims/entities."""
    before = {name: db.query(model).count() for name, model in
              (("claims", Claim), ("entities", Entity), ("observations", Observation),
               ("facts", FactCandidate))}
    service, provider_id = _gateway(db, [{"message": {"content": '{"not_persons": 1}'}},
                                         {"message": {"content": "抱歉，我無法輸出 JSON"}},
                                         {"message": {"content": '{"persons": "不是清單"}'}}])
    result = asyncio.run(service.run_task(TaskClass.ENTITY_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                          required_capabilities={"text"}, json_schema=SCHEMA,
                                          payload={"text": "張良、蕭何"}, session=db, commit=False))
    assert result.output_valid is False
    assert result.schema_validation["valid"] is False
    assert result.status in ("FAILED", "DEGRADED"), result.status
    after = {name: db.query(model).count() for name, model in
             (("claims", Claim), ("entities", Entity), ("observations", Observation),
              ("facts", FactCandidate))}
    assert after == before, (before, after)

    run_row = db.get(ExtractionRun, result.extraction_run_id)
    assert run_row is not None and run_row.status in ("FAILED", "DEGRADED"), run_row.__dict__
    artifacts = db.scalars(select(ParsedArtifact).where(
        ParsedArtifact.diagnostics_json["extraction_run_id"].as_string() == result.extraction_run_id)).all()
    assert artifacts, "the rejected raw output must still be auditable"
    calls = db.scalars(select(ModelCall).where(
        ModelCall.metadata_json["extraction_run_id"].as_string() == result.extraction_run_id)).all()
    assert calls, "every rejected attempt must leave a call record"
    assert any(c.status == "SCHEMA_INVALID" for c in calls), [c.status for c in calls]
    assert any(c.metadata_json.get("schema_valid") is False for c in calls), \
        [c.metadata_json.get("schema_valid") for c in calls]


def test_valid_model_json_does_write_through_the_gateway_but_not_into_truth(db):
    """The allow path of item 6: a well-formed answer is returned and attributed,
    and it is still the pipeline — not the model — that decides what becomes a row."""
    service, _provider = _gateway(db, [{"message": {"content": '{"persons": [{"name": "張良"}]}'}}])
    result = asyncio.run(service.run_task(TaskClass.ENTITY_EXTRACTION.value, privacy_class="LOCAL_ONLY",
                                          required_capabilities={"text"}, json_schema=SCHEMA,
                                          payload={"text": "張良"}, session=db, commit=False))
    assert result.status == "SUCCEEDED", result.as_dict()
    assert result.output_valid and result.schema_validation["valid"]
    assert db.query(Claim).count() == 0 and db.query(Entity).count() == 0
    assert db.query(ParsedArtifact).count() >= 1
    state = db.scalars(select(DerivedState)).first()
    assert state is None or state.derived_type  # no half-written freshness row
