"""End-to-end acquisition pipeline against a real (temporary) database.

Nothing here touches the network: connectors are driven by an httpx MockTransport
carrying real provider response shapes. What is real is the pipeline — schema,
state machine, rights gate, dedup decisions, staging bytes, hashes and the vault
hand-off — which is what gate A7's *"at least one provider must complete official
search → permitted download → Source Vault import"* is testing structurally.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import httpx
import pytest
from sqlalchemy import select

from hcis.acquisition.connectors import EuropeanaConnector, ProviderBlockedError
from hcis.acquisition.http_policy import build_user_agent
from hcis.acquisition.rights import RightsRefusalError
from hcis.acquisition.service import (ACQUISITION_TRANSITIONS, AcquisitionFlowError,
                                     AcquisitionService, HandoffIntegrityError,
                                     assert_acquisition_transition,
                                     stage_download_bytes)
from hcis.core.enums import AcquisitionMode, JobStatus, PrivacyClass
from hcis.core.enums_ext import AcquisitionState, GapType, RightsStatus
from hcis.domain.models import AcquisitionCandidate, AuditEvent, Job, SourceVersion
from hcis.domain.models_ext import (AcquisitionEvent, AcquisitionJob, AcquisitionQuery,
                                   DedupDecision, SourceGap)

MEDIA_BYTES = b"\xff\xd8\xff" + b"fake-jpeg-payload" * 40
MEDIA_SHA = hashlib.sha256(MEDIA_BYTES).hexdigest()

SEARCH_FIXTURE = {
    "apikey": "api2demo", "success": True, "totalResults": 2, "requestNumber": 999,
    "items": [
        {"id": "/9200579/open1", "type": "IMAGE", "title": ["Yuen Ming Yuen, China"],
         "rights": ["http://creativecommons.org/licenses/by/4.0/"],
         "dcCreator": ["John Thomson"], "year": ["1871"], "language": ["en"],
         "dataProvider": ["Wellcome Collection"],
         "edmIsShownAt": ["https://wellcomecollection.org/works/open1"],
         "edmIsShownBy": ["https://iiif.test/open1.jpg"], "score": 9.0},
        {"id": "/670/restricted1", "type": "IMAGE", "title": ["Ming-Gräber"],
         "rights": ["http://rightsstatements.org/vocab/InC-EDU/1.0/"],
         "dataProvider": ["Deutsche Fotothek"],
         "edmIsShownAt": ["https://fotothek.test/obj/2"],
         "edmIsShownBy": ["https://fotothek.test/2.jpg"]},
    ],
}


def mock_client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(transport=httpx.MockTransport(handler),
                             headers={"User-Agent": build_user_agent()})


def default_handler(request: httpx.Request) -> httpx.Response:
    path = request.url.path
    if path.endswith("/robots.txt"):
        return httpx.Response(404, text="")
    if path.endswith("/search.json"):
        return httpx.Response(200, json=SEARCH_FIXTURE)
    if path.endswith("/open1.jpg"):
        return httpx.Response(200, content=MEDIA_BYTES, headers={"content-type": "image/jpeg"})
    return httpx.Response(404, text="not found")


@pytest.fixture
def service(session, tmp_path, workspace):
    """A service in a workspace that has been *booted* the way the product boots.

    PHASE L3.2 routes a download through the Library Registry, and the product always
    has at least one library by the time acquisition can run: ``init_db`` registers the
    workspace root as a PRIMARY library and binds it to the workspace.  A test service
    built straight on ``create_all`` skipped that step, so it had a database but no
    writable destination at all -- which L3.2 correctly answers with a named refusal
    rather than by inventing a location.  Registering here reproduces the real
    precondition instead of loosening the code that checks for it.
    """
    from hcis.core.settings import settings
    from hcis.core.db import stamp_identity
    from hcis.storage.libraries import ensure_primary

    # boot order, reproduced: the database first says which workspace it belongs to,
    # then the registry registers that root and binds it.  L3.2 reads the destination
    # question off the rows themselves, so a fixture that skipped the stamp would be
    # handing the product a database that cannot answer "whose am I".
    stamp_identity(session, workspace["workspace_id"], settings.schema_version,
                   settings.app_version)
    ensure_primary(session, Path(workspace["paths"].root),
                   project_id=workspace["workspace_id"])
    connector = EuropeanaConnector()
    connector._client = mock_client(default_handler)
    connector._owns_client = True
    svc = AcquisitionService(session, connectors={"europeana": connector},
                            staging_root=tmp_path / "staging",
                            privacy_class=PrivacyClass.LOCAL_PREFERRED.value)
    yield svc
    import asyncio

    asyncio.run(connector.aclose())


@pytest.fixture
def primary_destination(service, session, workspace):
    """The destination the product's own boot created, read back from the registry.

    PHASE L3.2 refuses to execute a download whose ``target_library_id`` was never
    recorded, so these tests record one the way the product does -- through
    :meth:`assign_target_library` -- instead of writing the column by hand.
    """
    from hcis.storage.libraries import LibraryRegistry

    rows = LibraryRegistry(session).list("PRIMARY")
    assert rows, "boot registers the workspace root as a PRIMARY library"
    return rows[0].library_id


async def queue_record_and_download(service, candidate_id, library_id):
    """Queue -> record the destination -> execute.  The product's order, in one place."""
    queued = service.enqueue_download(candidate_id)
    job_id = queued["job_id"]
    service.assign_target_library(job_id, target_library_id=library_id)
    return queued, await service.perform_download(job_id)


# --------------------------------------------------------------------------- #
# A0 registry
# --------------------------------------------------------------------------- #
def test_registry_is_synced_into_the_locked_provider_table(session, service):
    report = service.ensure_providers_synced()
    from hcis.domain.models import SourceProvider

    row = session.get(SourceProvider, "sinica_ihp")
    assert row is not None
    assert row.default_acquisition_mode == AcquisitionMode.DISCOVERY_ONLY.value
    assert row.rights_policy_url.startswith("https://")
    assert row.endpoints_json["rate_limit"]["requests_per_minute"] <= 60
    assert report["total"] >= 6


# --------------------------------------------------------------------------- #
# A1/A6/A2 search → normalize → dedup → rights, all persisted
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_run_search_stores_query_candidates_rights_and_dedup_layers(session, service):
    summary = await service.run_search("袁崇焕", providers=["europeana"])

    query = session.get(AcquisitionQuery, summary["query_id"])
    assert query is not None
    assert query.user_query == "袁崇焕"
    assert len(query.expanded_queries_json) >= 4, "expansion must be recorded"
    assert query.privacy_json["raw_source_text_sent"] is False

    rows = session.scalars(select(AcquisitionCandidate)).all()
    assert len(rows) == 2
    by_mode = {r.acquisition_mode for r in rows}
    assert AcquisitionMode.AUTO_DOWNLOAD.value in by_mode
    assert by_mode & {AcquisitionMode.BLOCKED_RIGHTS.value, AcquisitionMode.BLOCKED_AUTH.value}

    open_row = next(r for r in rows if r.acquisition_mode == AcquisitionMode.AUTO_DOWNLOAD.value)
    assert open_row.rights_json["rights_status"] == RightsStatus.OPEN_LICENSE.value
    assert open_row.rights_json["download_allowed"] is True
    assert open_row.rights_json["policy_source"], "A2: every decision states its source"
    assert open_row.metadata_json["institutional_collection"] == "Wellcome Collection"
    assert open_row.metadata_json["landing_url"].startswith("https://")

    dedup_rows = session.scalars(select(DedupDecision)).all()
    layers = {d.layer for d in dedup_rows}
    assert len(layers) >= 4, f"layered decisions recorded: {layers}"
    assert {"IDENTIFIER", "CANONICAL_URL", "CONTENT_HASH", "BIBLIOGRAPHIC_FINGERPRINT"} <= layers

    events = session.scalars(select(AcquisitionEvent)).all()
    kinds = {e.event_type for e in events}
    assert {"QUERY_PLANNED", "CANDIDATE_DISCOVERED", "SEARCH_COMPLETED"} <= kinds
    assert summary["providers"]["europeana"]["status"] == "OK"
    assert summary["providers"]["europeana"]["search_meta"]["total_records"] == 2


@pytest.mark.asyncio
async def test_a_second_run_detects_the_stored_candidate_as_a_duplicate(session, service):
    first = await service.run_search("Ming", providers=["europeana"])
    first_ids = {c["candidate_id"] for p in first["providers"].values()
                 for c in p.get("candidates_detail", [])}
    second = await service.run_search("Ming", providers=["europeana"])
    duplicates = [c for p in second["providers"].values()
                  for c in p.get("candidates_detail", [])
                  if c["duplicate_status"] == "DUPLICATE"]
    assert duplicates, "a repeated harvest must not silently create a second copy"
    matched = {d.matched_candidate_id for d in session.scalars(select(DedupDecision)).all()
               if d.outcome == "DUPLICATE"}
    assert matched & first_ids


# --------------------------------------------------------------------------- #
# A2/A8: rights gate on the queue
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_enqueue_download_refuses_a_restricted_candidate_and_records_the_reason(session, service):
    summary = await service.run_search("Ming", providers=["europeana"])
    restricted = next(c for p in summary["providers"].values()
                      for c in p["candidates_detail"]
                      if c["acquisition_mode"] != AcquisitionMode.AUTO_DOWNLOAD.value)
    result = service.enqueue_download(restricted["candidate_id"])

    assert result["status"] in (AcquisitionState.BLOCKED_RIGHTS.value,
                               AcquisitionState.BLOCKED_AUTH.value)
    assert "refusal" in result and result["rights_decision"]["download_allowed"] is False
    job = session.get(AcquisitionJob, result["job_id"])
    assert job.state == result["status"]
    locked = session.get(Job, result["job_id"])
    assert locked.status in (JobStatus.DEGRADED.value, JobStatus.BLOCKED_EXTERNAL.value)
    audit = session.scalars(select(AuditEvent).where(
        AuditEvent.event_type == "ACQUISITION_DOWNLOAD_REFUSED")).all()
    assert audit, "the refusal must be auditable (docs/24 §16)"
    assert result["stored_as"] in ("METADATA_AND_LINK", "DISCOVERY_ONLY")


@pytest.mark.asyncio
async def test_candidate_without_any_rights_decision_cannot_be_queued(session, service):
    await service.run_search("Ming", providers=["europeana"])
    row = session.scalars(select(AcquisitionCandidate)).first()
    row.rights_json = {}
    session.commit()
    with pytest.raises(RightsRefusalError):
        service.enqueue_download(row.id)


# --------------------------------------------------------------------------- #
# A4/A7: permitted download → staging → vault hand-off
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_permitted_download_produces_hashed_staged_file_and_full_provenance(session, service,
                                                                                  workspace, primary_destination):
    summary = await service.run_search("Ming", providers=["europeana"])
    permitted = next(c for p in summary["providers"].values() for c in p["candidates_detail"]
                    if c["acquisition_mode"] == AcquisitionMode.AUTO_DOWNLOAD.value)
    queued, outcome = await queue_record_and_download(
        service, permitted["candidate_id"], primary_destination)
    assert queued["status"] == AcquisitionState.QUEUED_DOWNLOAD.value
    staged = outcome["staged"]
    assert staged["sha256"] == MEDIA_SHA
    assert staged["size"] == len(MEDIA_BYTES)
    assert Path(staged["path"]).read_bytes() == MEDIA_BYTES

    job = session.get(AcquisitionJob, queued["job_id"])
    assert job.state == AcquisitionState.IMPORTING.value
    assert job.checksum == MEDIA_SHA
    assert job.bytes_downloaded == len(MEDIA_BYTES)
    provenance = outcome["provenance"]
    for key in ("provider", "source_url", "downloaded_at", "rights", "retrieval_method",
                "connector_version", "original_metadata_snapshot", "sha256"):
        assert key in provenance, f"provenance missing {key}"

    # PHASE L3.2: a vault root has to be one the registry can attribute to a writable
    # Library.  This one is under the workspace root, which boot registered as the
    # PRIMARY library, so the import is authorised -- an unrelated directory that no
    # library owns is refused outright (see the L2 seam test for that half).
    # PHASE L3.2: the destination recorded on the job *is* the vault root.  Naming one
    # in the call is no longer a way to redirect a recorded destination -- it has to be
    # the recorded Library's own root or the import refuses by name.
    handoff = service.import_to_vault_handoff(queued["job_id"])
    assert handoff["status"] == "IMPORTED"
    version = session.get(SourceVersion, handoff["source_version_id"])
    assert version.sha256 == MEDIA_SHA
    assert version.metadata_json["acquisition"]["provider_id"] == "europeana"
    assert version.metadata_json["rights_decision"]["license"] == "CC-BY-4.0"
    assert version.metadata_json["provenance"]["institutional_collection"] == "Wellcome Collection"
    assert session.get(AcquisitionJob, queued["job_id"]).state == AcquisitionState.READY.value
    assert session.get(Job, queued["job_id"]).status == JobStatus.SUCCEEDED.value


@pytest.mark.asyncio
async def test_handoff_refuses_when_the_staged_bytes_do_not_match_the_recorded_hash(session, service, primary_destination):
    summary = await service.run_search("Ming", providers=["europeana"])
    permitted = next(c for p in summary["providers"].values() for c in p["candidates_detail"]
                    if c["acquisition_mode"] == AcquisitionMode.AUTO_DOWNLOAD.value)
    queued, outcome = await queue_record_and_download(
        service, permitted["candidate_id"], primary_destination)
    job = session.get(AcquisitionJob, queued["job_id"])
    job.checksum = "0" * 64
    session.commit()
    # L3.3-a §6/§14: the byte-identity refusal is named by *what* disagreed, and it is a
    # distinct domain error rather than any RuntimeError that happens to carry a string.
    with pytest.raises(HandoffIntegrityError) as raised:
        service.import_to_vault_handoff(queued["job_id"])
    assert raised.value.code == "STAGED_HASH_MISMATCH", raised.value.code
    detail = raised.value.detail
    assert detail["expected_sha256"] == "0" * 64, detail
    assert detail["sha256_measured"] == MEDIA_SHA, detail
    assert detail["provider_checksum_present"] is True, detail
    # refusing the identity must not have left a version, a link, or a READY job behind
    assert session.get(AcquisitionJob, queued["job_id"]).imported_source_version_id is None
    assert session.get(AcquisitionJob, queued["job_id"]).state != AcquisitionState.READY.value
    assert session.scalar(select(SourceVersion.id).where(
        SourceVersion.sha256 == MEDIA_SHA)) is None


@pytest.mark.asyncio
async def test_a_hand_edited_mode_cannot_smuggle_a_download_past_the_gate(session, service, primary_destination):
    """The gate re-reads the stored *decision*, not the mutable mode column."""
    summary = await service.run_search("Ming", providers=["europeana"])
    restricted = next(c for p in summary["providers"].values() for c in p["candidates_detail"]
                     if c["acquisition_mode"] != AcquisitionMode.AUTO_DOWNLOAD.value)
    row = session.get(AcquisitionCandidate, restricted["candidate_id"])
    row.acquisition_mode = AcquisitionMode.AUTO_DOWNLOAD.value
    session.commit()
    with pytest.raises(RightsRefusalError):
        (await queue_record_and_download(service, row.id, primary_destination))[1]


# --------------------------------------------------------------------------- #
# A3: bypass is not on the table
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_robots_disallowal_stops_a_download_even_for_open_metadata(session, tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/robots.txt"):
            return httpx.Response(200, text="User-agent: *\nDisallow: /media\n")
        if request.url.path.endswith("/search.json"):
            return httpx.Response(200, json={**SEARCH_FIXTURE, "items": [
                {**SEARCH_FIXTURE["items"][0], "edmIsShownBy": ["https://iiif.test/media/x.jpg"]}]})
        return httpx.Response(200, content=MEDIA_BYTES, headers={"content-type": "image/jpeg"})

    connector = EuropeanaConnector()
    connector._client = mock_client(handler)
    service = AcquisitionService(_session_factory_session(tmp_path),
                                connectors={"europeana": connector},
                                staging_root=tmp_path / "staging")
    summary = await service.run_search("Ming", providers=["europeana"])
    detail = summary["providers"]["europeana"]["candidates_detail"]
    assert detail, "search itself is still allowed"
    candidate = session_candidate = detail[0]
    with pytest.raises(Exception) as excinfo:
        await connector.download(
            {"candidate_id": candidate["candidate_id"], "provider_id": "europeana",
             "title": candidate["title"], "media_url": "https://iiif.test/media/x.jpg",
             "rights": ["http://creativecommons.org/licenses/by/4.0/"],
             "rights_decision": {"rights_status": "OPEN_LICENSE", "license": "CC-BY-4.0",
                                 "download_allowed": True, "analysis_allowed": True,
                                 "redistribution_allowed": True, "attribution_required": True,
                                 "policy_source": "https://pro.europeana.eu", "reason": "test"}},
            str(tmp_path / "nope.jpg"))
    assert "ROBOTS" in str(excinfo.value).upper()
    assert not (tmp_path / "nope.jpg").exists(), "a refused download writes no staged bytes"
    await connector.aclose()


def _session_factory_session(tmp_path):
    """A second isolated session for the two-database case in the robots test."""
    import sys

    from sqlalchemy.orm import sessionmaker

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))  # backend/tests
    from conftest import build_engine

    engine = build_engine(Path(tmp_path) / "second.db")
    return sessionmaker(bind=engine, expire_on_commit=False)()


# --------------------------------------------------------------------------- #
# state machine
# --------------------------------------------------------------------------- #
def test_illegal_acquisition_transitions_are_rejected():
    with pytest.raises(AcquisitionFlowError):
        assert_acquisition_transition(AcquisitionState.CANDIDATE, AcquisitionState.READY)
    with pytest.raises(AcquisitionFlowError):
        assert_acquisition_transition(AcquisitionState.READY, AcquisitionState.DOWNLOADING)
    assert_acquisition_transition(AcquisitionState.QUEUED_DOWNLOAD, AcquisitionState.DOWNLOADING)


def test_every_state_has_a_declared_successor():
    for state in AcquisitionState:
        assert state in ACQUISITION_TRANSITIONS


@pytest.mark.asyncio
async def test_job_and_acquisition_job_stay_paired(session, service, primary_destination):
    summary = await service.run_search("Ming", providers=["europeana"])
    permitted = next(c for p in summary["providers"].values() for c in p["candidates_detail"]
                    if c["acquisition_mode"] == AcquisitionMode.AUTO_DOWNLOAD.value)
    queued, outcome = await queue_record_and_download(
        service, permitted["candidate_id"], primary_destination)
    service.import_to_vault_handoff(queued["job_id"])
    locked = session.get(Job, queued["job_id"])
    job = session.get(AcquisitionJob, queued["job_id"])
    assert locked.job_type == "SOURCE_ACQUISITION"
    assert job.state == AcquisitionState.READY.value and locked.status == JobStatus.SUCCEEDED.value


def tmp_vault(session) -> Path:
    return Path(session.bind.engine.url.database).parent / "vault"


# --------------------------------------------------------------------------- #
# A9 gap search
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_gap_search_records_three_intents_and_never_one(session, service):
    gap_id = service.create_gap(gap_type=GapType.SINGLE_SOURCE,
                                description="袁崇焕下狱仅见一种记载", subject="袁崇焕")
    result = await service.source_gap_search(gap_id, providers=["europeana"])
    assert sorted(result["intents_covered"]) == ["CONFIRMING", "CONTRADICTING", "INDEPENDENT"]
    rows = session.scalars(select(AcquisitionQuery)).all()
    intents = sorted({q.intent for q in rows})
    assert set(intents) >= {"CONFIRMING", "CONTRADICTING", "INDEPENDENT"}
    assert all(q.source_gap_ref == gap_id for q in rows)
    gap = session.get(SourceGap, gap_id)
    assert gap.status == "SEARCHED"


@pytest.mark.asyncio
async def test_a_one_sided_gap_plan_is_refused(session, service, monkeypatch):
    """Corroboration-only search is refused even if a caller patches the planner."""
    import hcis.acquisition.service as svc_module
    from hcis.acquisition.query_planner import plan_query

    def one_sided(gap, **kwargs):
        plan = plan_query(gap["subject"], intent="CONFIRMING")
        return [plan]

    monkeypatch.setattr(svc_module, "plan_for_gap", one_sided)
    with pytest.raises(AcquisitionFlowError) as excinfo:
        await service.source_gap_search({"subject": "袁崇焕", "gap_type": "SINGLE_SOURCE"},
                                       providers=["europeana"])
    assert "GAP_SEARCH_NOT_THREE_SIDED" in str(excinfo.value)


# --------------------------------------------------------------------------- #
# blocked providers are reported, not hidden
# --------------------------------------------------------------------------- #
@pytest.mark.asyncio
async def test_blocked_provider_becomes_blocked_external_with_evidence(session, tmp_path):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/robots.txt"):
            return httpx.Response(404, text="")
        return httpx.Response(403, text="<html>Just a moment...</html>")

    connector = EuropeanaConnector()
    connector._client = mock_client(handler)
    service = AcquisitionService(session, connectors={"europeana": connector},
                                staging_root=tmp_path / "staging")
    summary = await service.run_search("Ming", providers=["europeana"])
    result = summary["providers"]["europeana"]
    assert result["status"] == JobStatus.BLOCKED_EXTERNAL.value
    assert result["blocked"]["http_status"] == 403
    assert summary["blocked_external"] == ["europeana"]
    events = session.scalars(select(AcquisitionEvent).where(
        AcquisitionEvent.event_type == "PROVIDER_BLOCKED")).all()
    assert events, "the block must be in the audit trail"
    await connector.aclose()


# --------------------------------------------------------------------------- #
# staging hand-off function
# --------------------------------------------------------------------------- #
def test_stage_download_bytes_is_content_addressed_and_verified(tmp_path):
    result = stage_download_bytes(MEDIA_BYTES, provider_id="europeana",
                                 external_id="/9200579/open1", filename="open1.jpg",
                                 staging_root=tmp_path, mime_type="image/jpeg",
                                 provenance={"sha256": MEDIA_SHA})
    assert result["sha256"] == MEDIA_SHA
    assert result["size"] == len(MEDIA_BYTES)
    assert Path(result["path"]).read_bytes() == MEDIA_BYTES
    assert Path(result["path"]).parent.name == MEDIA_SHA[:24]
    assert Path(result["sidecar"]).exists()
    sidecar = json.loads(Path(result["sidecar"]).read_text(encoding="utf-8"))
    assert sidecar["provenance"]["sha256"] == MEDIA_SHA


def test_stage_download_bytes_rejects_a_truncated_write(tmp_path, monkeypatch):
    """If the file on disk is not what we hashed, staging must fail loudly."""
    import hcis.acquisition.service as svc_module

    original = svc_module.sha256_of_file

    def corrupted(path):
        path.write_bytes(b"truncated")
        return original(path)

    monkeypatch.setattr(svc_module, "sha256_of_file", corrupted)
    with pytest.raises(RuntimeError, match="STAGING_VERIFICATION_FAILED"):
        stage_download_bytes(MEDIA_BYTES, provider_id="europeana", external_id="x",
                            filename="x.jpg", staging_root=tmp_path)


@pytest.mark.asyncio
async def test_source_watch_hook_is_registered_and_not_polled(session, service):
    watch = service.register_watch(provider_id="europeana",
                                  query={"terms": ["袁崇焕"]}, cadence="MANUAL")
    assert watch["status"] == "HOOK_ONLY"
    row = session.get(__import__("hcis.domain.models_ext", fromlist=["SourceWatch"]).SourceWatch,
                     watch["watch_id"])
    assert row.provider_id == "europeana" and row.last_checked_at is None
