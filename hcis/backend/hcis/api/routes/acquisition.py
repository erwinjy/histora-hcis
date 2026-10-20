"""Source Acquisition API routes (docs/24 §14 user controls; Level-B extension).

Mounted by the application's own router assembly — this file never edits
``hcis/main.py``. The surface mirrors what the acquisition page needs: search
official sources, filter providers, see rights, download only what is permitted,
import metadata only, review history, and read the audit trail.

Two endpoint-level rules are worth stating because they are the ones an API
caller would otherwise get wrong:

* ``POST /download`` refuses anything whose stored ``acquisition_mode`` is not
  ``AUTO_DOWNLOAD`` and answers **202 with the refusal** rather than 500: a
  rights refusal is a correct, expected outcome (gate A8), not a server fault.
* ``POST /gap-search`` is three-sided by construction (confirming / contradicting /
  independent), and the response says so, so a client cannot accidentally use it
  as a corroboration machine (gate A9).
"""
from __future__ import annotations

import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.acquisition.connectors import ProviderBlockedError
from hcis.acquisition.http_policy import HttpPolicyError, RobotsDisallowedError
from hcis.acquisition.query_planner import ExpansionError, PrivacyViolationError
from hcis.acquisition.registry import PROVIDERS, registry_snapshot
from hcis.acquisition.rights import RightsRefusalError
from hcis.acquisition.service import (AcquisitionFlowError, AcquisitionService,
                                     HandoffIntegrityError, JobNotFoundError,
                                     StagedFileMissing, TargetLibraryError)
from hcis.core.enums_ext import AcquisitionState, GapType
from hcis.domain.models import AcquisitionCandidate
from hcis.domain.models_ext import AcquisitionEvent, AcquisitionJob, SourceGap, SourceWatch
from hcis.api.deps import get_session

router = APIRouter(prefix="/api/acquisition", tags=["acquisition"])


def _service(session: Session) -> AcquisitionService:
    return AcquisitionService(session)


# --------------------------------------------------------------------------- #
# registry / health (A0)
# --------------------------------------------------------------------------- #
@router.get("/providers")
def providers(session: Session = Depends(get_session)):
    """The official provider registry, including which entries are blocked and why."""
    _service(session).ensure_providers_synced()
    return registry_snapshot()


@router.post("/health")
async def health(body: dict | None = None, session: Session = Depends(get_session)):
    providers_requested = (body or {}).get("providers")
    return await _service(session).health_all(providers=providers_requested)


@router.get("/limits")
def limits():
    from hcis.acquisition import ratelimit

    return {"per_provider": ratelimit.summarise(),
            "defaults": {pid: cfg.to_dict() for pid, cfg in
                         ratelimit.PROVIDER_RATE_LIMIT_DEFAULTS.items()}}


# --------------------------------------------------------------------------- #
# search
# --------------------------------------------------------------------------- #
@router.post("/search")
async def search(body: dict, session: Session = Depends(get_session)):
    query = (body or {}).get("query") or (body or {}).get("q")
    if not query and not (body or {}).get("terms"):
        raise HTTPException(422, detail={"code": "QUERY_REQUIRED"})
    providers = (body or {}).get("providers")
    unknown = [p for p in (providers or []) if p not in PROVIDERS]
    if unknown:
        raise HTTPException(422, detail={"code": "UNKNOWN_PROVIDER", "providers": unknown})
    service = _service(session)
    try:
        summary = await service.run_search(
            query or (body or {}).get("terms"),
            providers=providers,
            privacy_class=(body or {}).get("privacy_class"),
            intent=(body or {}).get("intent", "INDEPENDENT"),
            scope=(body or {}).get("scope") or {},
            limit=int((body or {}).get("limit") or 10))
    except PrivacyViolationError as exc:
        raise HTTPException(451, detail={"code": "PRIVACY_VIOLATION", **exc.to_dict()}) from exc
    except ProviderBlockedError as exc:
        raise HTTPException(502, detail={"code": "BLOCKED_EXTERNAL", **exc.to_dict()}) from exc
    return summary


@router.get("/candidates")
def candidates(session: Session = Depends(get_session),
               provider_id: str | None = Query(None),
               mode: str | None = Query(None),
               auto_download_only: bool = Query(False),
               limit: int = Query(50, ge=1, le=500)):
    """Candidate list with the filters the UI offers (docs/24 §14)."""
    stmt = select(AcquisitionCandidate)
    if provider_id:
        stmt = stmt.where(AcquisitionCandidate.provider_id == provider_id)
    if mode:
        stmt = stmt.where(AcquisitionCandidate.acquisition_mode == mode)
    if auto_download_only:
        stmt = stmt.where(AcquisitionCandidate.acquisition_mode == "AUTO_DOWNLOAD")
    rows = session.scalars(stmt.limit(limit)).all()
    return {"count": len(rows),
            "candidates": [{"candidate_id": r.id, "provider_id": r.provider_id,
                            "external_id": r.external_id,
                            "persistent_identifier": r.persistent_identifier,
                            "title": r.title, "acquisition_mode": r.acquisition_mode,
                            "relevance": r.relevance, "rights": r.rights_json,
                            "landing_url": (r.metadata_json or {}).get("landing_url"),
                            "media_url": (r.metadata_json or {}).get("media_url"),
                            "duplicate_status": (r.metadata_json or {}).get("duplicate_status"),
                            "retrieval_method": (r.metadata_json or {}).get("retrieval_method")}
                           for r in rows]}


@router.get("/candidates/{candidate_id}")
def candidate_detail(candidate_id: str, session: Session = Depends(get_session)):
    row = session.get(AcquisitionCandidate, candidate_id)
    if row is None:
        raise HTTPException(404, detail={"code": "CANDIDATE_NOT_FOUND"})
    decisions = session.scalars(select(AcquisitionJob).where(
        AcquisitionJob.candidate_id == candidate_id)).all()
    from hcis.domain.models_ext import DedupDecision
    dedup = session.scalars(select(DedupDecision).where(
        DedupDecision.candidate_id == candidate_id)).all()
    return {"candidate": {k: v for k, v in row.__dict__.items() if k != "_sa_instance_state"},
            "jobs": [{"job_id": j.id, "state": j.state, "checksum": j.checksum,
                      "bytes": j.bytes_downloaded} for j in decisions],
            "dedup": [{"layer": d.layer, "outcome": d.outcome, "matched": d.matched_candidate_id,
                       "evidence": d.evidence_json} for d in dedup]}


# --------------------------------------------------------------------------- #
# rights
# --------------------------------------------------------------------------- #
@router.post("/rights/{candidate_id}")
def rights(candidate_id: str, session: Session = Depends(get_session),
           refresh: bool = Query(False)):
    """Read back or re-derive the RightsDecision for one candidate."""
    try:
        return _service(session).evaluate_rights(candidate_id, force_refresh=refresh)
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "CANDIDATE_NOT_FOUND"}) from exc


# --------------------------------------------------------------------------- #
# download / import
# --------------------------------------------------------------------------- #
@router.post("/download")
async def download(body: dict, session: Session = Depends(get_session)):
    """Queue and perform one download — only if the stored rights decision allows it.

    Two shapes, and they mean different things.  ``candidate_id`` asks the product to
    open a *new* job for that record.  ``job_id`` executes a job that already exists --
    which is what makes "record the destination, then download" and "retry the failed
    job" reachable over HTTP instead of only in-process.  A retry that created a second
    job would also be free to choose a second destination, so it must not.
    """
    candidate_id = (body or {}).get("candidate_id")
    job_id = (body or {}).get("job_id")
    if candidate_id and job_id:
        raise HTTPException(422, detail={"code": "CANDIDATE_OR_JOB_NOT_BOTH"})
    service = _service(session)
    if job_id:
        try:
            outcome = await service.execute_queued_download(str(job_id))
        except KeyError as exc:
            raise HTTPException(404, detail={"code": "JOB_NOT_FOUND"}) from exc
        except AcquisitionFlowError as exc:
            raise HTTPException(409, detail={"code": str(exc)}) from exc
        except RightsRefusalError as exc:
            return {"accepted": False, "job_id": job_id,
                    "refusal": exc.to_dict(), "state": AcquisitionState.BLOCKED_RIGHTS.value}
        except ProviderBlockedError as exc:
            raise HTTPException(502, detail={"code": "BLOCKED_EXTERNAL", **exc.to_dict()}) from exc
        except (RobotsDisallowedError, HttpPolicyError) as exc:
            raise HTTPException(451, detail={"code": "HTTP_POLICY_REFUSAL",
                                             **exc.to_dict()}) from exc
        except TargetLibraryError as exc:
            raise HTTPException(409, detail=exc.to_dict()) from exc
        except Exception as exc:
            # the same mapping the candidate branch applies: a retry must not be able to
            # fail *differently* from a first attempt, and an exhausted transport leaving
            # this branch as a bare 500 would be RC1-STO-8 all over again
            raise HTTPException(502, detail={"code": "DOWNLOAD_FAILED",
                                             "reason": f"{type(exc).__name__}: {exc}",
                                             "job_id": job_id}) from exc
        return {"accepted": True, "executed": True, "job_id": str(job_id),
                **_public_download_body(outcome)}
    if not candidate_id:
        raise HTTPException(422, detail={"code": "CANDIDATE_ID_REQUIRED"})
    queued = service.enqueue_download(candidate_id, created_by=(body or {}).get("actor", "USER"))
    if queued.get("status") != AcquisitionState.QUEUED_DOWNLOAD.value:
        # A policy refusal is an answered question, not a failure.
        return {"accepted": False, **queued}
    job_id = queued["job_id"]
    if (body or {}).get("execute", True) is False:
        return {"accepted": True, "executed": False, **queued}
    try:
        outcome = await service.perform_download(job_id)
    except RightsRefusalError as exc:
        return {"accepted": False, "job_id": job_id,
                "refusal": exc.to_dict(), "state": AcquisitionState.BLOCKED_RIGHTS.value}
    except ProviderBlockedError as exc:
        raise HTTPException(502, detail={"code": "BLOCKED_EXTERNAL", **exc.to_dict()}) from exc
    except (RobotsDisallowedError, HttpPolicyError) as exc:
        raise HTTPException(451, detail={"code": "HTTP_POLICY_REFUSAL", **exc.to_dict()}) from exc
    except TargetLibraryError as exc:
        # a destination that cannot be honoured is a conflict about the *record*, not a
        # provider failure: nothing was contacted and nothing was written, so it must
        # not be dressed up as a 502 from the far side
        raise HTTPException(409, detail=exc.to_dict()) from exc
    except Exception as exc:
        raise HTTPException(502, detail={"code": "DOWNLOAD_FAILED",
                                         "reason": f"{type(exc).__name__}: {exc}",
                                         "job_id": job_id}) from exc
    return {"accepted": True, "executed": True, "job_id": job_id,
            **_public_download_body(outcome)}


#: drive-letter roots, UNC roots, and leading-slash POSIX absolute paths
_ABSOLUTE_TOKEN = re.compile(r"(?:[A-Za-z]:[\\/]|\\\\|(?<=\s)/)[^\s'\"<>|]*")


#: RC1-L33-8 (Owner L3.3-a.1).  What a caller may be told about staged bytes: identity,
#  a Library-relative location, byte count -- never the mount point.  An allow-list rather
#  than a deny-list, because a field added to the internal dict later must not leak by
#  accident, and an HTTP body is copied into proxy logs, browser history and support bundles.
_STAGING_PUBLIC_KEYS = ("sha256", "size", "bytes", "provider_id", "mime_type", "staged_at",
                        "target_library_id", "staging_relative_path", "resumable",
                        "artifact_name", "capacity_determinable")


def _artifact_name(value: object) -> str | None:
    text = str(value or "").replace("\\", "/").strip()
    return text.rsplit("/", 1)[-1] if text else None


def _public_staging(staged: dict) -> dict:
    source = dict(staged or {})
    public = {key: source[key] for key in _STAGING_PUBLIC_KEYS if key in source}
    if source.get("path"):
        public["artifact_name"] = _artifact_name(source["path"])
    if source.get("sidecar"):
        public["sidecar_name"] = _artifact_name(source["sidecar"])
    return public


def _public_download_body(outcome: dict) -> dict:
    body = dict(outcome or {})
    if "staged" in body:
        body["staged"] = _public_staging(body.get("staged") or {})
    return body


def _public_job_file(*, download_path: object, checksum: object, bytes_downloaded: object,
                     target_library_id: object) -> dict:
    """The same four facts the file row holds, minus the location nobody may publish."""
    return {"artifact_name": _artifact_name(download_path), "recorded": bool(download_path),
            "sha256": checksum, "bytes": bytes_downloaded,
            "target_library_id": target_library_id,
            "location": "LIBRARY_ID_PLUS_RELATIVE_PATH"}


#: what a caller may be told about one physical copy of a blob (RC1-L33-8).  ``absolute_path``
#  is in the registry's own answer because in-process readers -- the Reader, the fixity
#  checker -- genuinely need a path to open; publishing it in a response body instead says
#  where the institution keeps its drives, and goes stale on a remount, while
#  ``library_id`` + ``relative_path`` answers the same question and keeps working.
_LOCATION_PUBLIC_KEYS = ("location_id", "library_id", "relative_path", "availability_status",
                         "read_only", "library_read_only", "library_status", "dedup_action",
                         "physical_copies_removed")


def _public_blob(blob):
    if not isinstance(blob, dict):
        return blob
    public = {key: value for key, value in blob.items() if key != "locations"}
    public["locations"] = [{key: value for key, value in location.items()
                            if key in _LOCATION_PUBLIC_KEYS}
                           for location in (blob.get("locations") or [])]
    return public


def _public_handoff_answer(answer: dict) -> dict:
    body = dict(answer or {})
    if "blob" in body:
        body["blob"] = _public_blob(body.get("blob"))
    return body


def _redact_paths(text: object) -> str:
    """Strip absolute locations out of a reason string, leaving its shape behind.

    RC1-L33-1 (Owner §3).  A refusal may say *what kind* of location failed -- that is what
    a caller can act on -- but not the operator's drive, home directory or Source Vault
    root, because the product's own answer to "where do these bytes live" is a Library
    identity plus a relative path, not a path this API is entitled to publish and which
    would be stale the moment the volume is remounted elsewhere.
    """
    return _ABSOLUTE_TOKEN.sub(
        lambda m: f"<absolute-path-redacted:{len(m.group(0))}chars>", str(text))


@router.post("/import")
def import_handoff(body: dict, session: Session = Depends(get_session)):
    """Hand the staged file to the Source Vault (vault code is called, not copied).

    ``target_library_id`` is the PHASE L2 seam: naming a library makes it the
    destination, and a read-only/missing library is refused by name with the job left
    untouched.  Not naming one keeps the previous behaviour -- L2 never picks a
    destination on the caller's behalf (that decision is L3).
    """
    job_id = (body or {}).get("job_id")
    if not job_id:
        raise HTTPException(422, detail={"code": "JOB_ID_REQUIRED"})
    if not isinstance(job_id, str):
        # RC1-STO-8: a job id that is not text is a bad request.  Handed to
        # ``session.get`` it raised inside SQLAlchemy and surfaced as HTTP 500 with a
        # traceback, which is the wrong code and an internal-state leak at once.  The
        # type name is reported because it answers the caller's question; the value is
        # not echoed.
        raise HTTPException(422, detail={"code": "JOB_ID_MALFORMED",
                                         "input_shape": type(job_id).__name__})
    try:
        return _public_handoff_answer(_service(session).import_to_vault_handoff(
            job_id, vault_root=(body or {}).get("vault_root"),
            ingest=bool((body or {}).get("ingest", True)),
            target_library_id=(body or {}).get("target_library_id")))
    except JobNotFoundError:
        # RC1-STO-8: an unknown job is answered the same way every other unknown-job
        # route answers it -- 404 with the canonical code.  The name is caught, not
        # ``KeyError``, so a ``KeyError`` from deeper inside the vault write cannot be
        # dressed up as "that job does not exist" when it plainly does.
        raise HTTPException(404, detail={"code": "JOB_NOT_FOUND"}) from None
    except TargetLibraryError as exc:
        # RC1-L33-3 / Owner §14: one semantics for one class of answer.  A destination
        # refusal is the same kind of event as a refusal on ``/download`` -- the request
        # named something that cannot be honoured -- so both are 409 with the named code.
        # An HTTP 200 carrying ``status: HANDOFF_REFUSED`` invited exactly the mistake the
        # Owner's rules forbid: reading a status code as a business success.
        raise HTTPException(409, detail=exc.to_dict()) from exc
    except HandoffIntegrityError as exc:
        raise HTTPException(409, detail=exc.to_dict()) from exc
    except StagedFileMissing as exc:
        # RC1-L33-1: the refusal's own structured fields, so the caller learns *why*
        # there is nothing to import without learning where the staging area is.
        raise HTTPException(409, detail=exc.to_dict()) from exc
    except FileNotFoundError as exc:
        raise HTTPException(409, detail={"code": "STAGED_FILE_MISSING",
                                         "reason": _redact_paths(str(exc))}) from exc
    except RuntimeError as exc:
        raise HTTPException(409, detail={"code": "HANDOFF_VERIFICATION_FAILED",
                                         "reason": _redact_paths(str(exc))}) from exc


@router.get("/jobs/{job_id}")
def job_detail(job_id: str, session: Session = Depends(get_session)):
    row = session.get(AcquisitionJob, job_id)
    if row is None:
        raise HTTPException(404, detail={"code": "JOB_NOT_FOUND"})
    events = session.scalars(select(AcquisitionEvent).where(
        AcquisitionEvent.job_id == job_id)).all()
    # PHASE L3.2: where the bytes went, whether they are finished, and which Library
    # owns them -- read from the staging area itself, so a restarted process can answer
    # the same question a crashed one left behind.
    staging = _service(session).staging_report(job_id)
    return {"job_id": row.id, "candidate_id": row.candidate_id, "state": row.state,
            # RC1-L33-8: the recorded location is not a public field.  The artifact is named
            # by digest and by the Library it belongs to; ``staging`` below already answers
            # "where, relative to that Library" with no mount point in it.
            "file": _public_job_file(download_path=row.download_path,
                                    checksum=row.checksum,
                                    bytes_downloaded=row.bytes_downloaded,
                                    target_library_id=row.target_library_id),
            "bytes_downloaded": row.bytes_downloaded,
            "expected_size": row.expected_size, "checksum": row.checksum,
            "retry_count": row.retry_count, "error": row.error_json,
            "rights_decision": row.rights_decision_json,
            "imported_source_version_id": row.imported_source_version_id,
            "target_library_id": row.target_library_id, "staging": staging,
            "events": [{"type": e.event_type, "detail": e.detail_json,
                        "at": e.created_at.isoformat() if e.created_at else None}
                       for e in events]}


@router.post("/jobs/{job_id}/target")
def assign_target_library(job_id: str, body: dict, session: Session = Depends(get_session)):
    """Record the destination Library for one acquisition job -- nothing else.

    PHASE L3.1: this writes ``acquisition_jobs.target_library_id`` and one ledger
    event.  It does not stage, download, import, re-target the vault, or move a job
    through its state machine; choosing a destination and *acting on* it are
    different phases (L3.2/L3.3), and proving the record survives a restart has to
    happen before anything depends on it.
    """
    target_library_id = (body or {}).get("target_library_id")
    if not target_library_id:
        raise HTTPException(422, detail={"code": "TARGET_LIBRARY_ID_REQUIRED"})
    try:
        return _service(session).assign_target_library(
            job_id, target_library_id=str(target_library_id),
            selected_by=str((body or {}).get("selected_by") or "USER"))
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "JOB_NOT_FOUND"}) from exc
    except TargetLibraryError as exc:
        raise HTTPException(409, detail=exc.to_dict()) from exc


@router.get("/jobs/{job_id}/target")
def read_target_library(job_id: str, session: Session = Depends(get_session)):
    """The recorded destination, read back from the row -- identity fields only."""
    try:
        return _service(session).target_library_of(job_id)
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "JOB_NOT_FOUND"}) from exc


# --------------------------------------------------------------------------- #
# gaps (A9)
# --------------------------------------------------------------------------- #
@router.get("/gaps")
def list_gaps(session: Session = Depends(get_session), status: str | None = Query(None),
              limit: int = Query(50, ge=1, le=200)):
    stmt = select(SourceGap)
    if status:
        stmt = stmt.where(SourceGap.status == status)
    rows = session.scalars(stmt.limit(limit)).all()
    return {"count": len(rows),
            "gaps": [{"id": g.id, "gap_type": g.gap_type, "description": g.description,
                      "dimension": g.dimension_json, "severity": g.severity,
                      "status": g.status, "related_refs": g.related_refs_json} for g in rows]}


@router.post("/gaps")
def create_gap(body: dict, session: Session = Depends(get_session)):
    gap_type = (body or {}).get("gap_type")
    if gap_type not in [g.value for g in GapType]:
        raise HTTPException(422, detail={"code": "GAP_TYPE_INVALID",
                                         "allowed": [g.value for g in GapType]})
    if not (body or {}).get("description") or not (body or {}).get("subject"):
        raise HTTPException(422, detail={"code": "GAP_DESCRIPTION_AND_SUBJECT_REQUIRED"})
    gap_id = _service(session).create_gap(
        gap_type=gap_type, description=body["description"], subject=body["subject"],
        dimension=body.get("dimension"), related_refs=body.get("related_refs"),
        severity=body.get("severity", "MEDIUM"),
        created_by=body.get("created_by", "API"))
    return {"gap_id": gap_id, "status": "OPEN"}


@router.post("/gap-search")
async def gap_search(body: dict, session: Session = Depends(get_session)):
    gap = (body or {}).get("gap") or (body or {}).get("gap_id")
    if not gap:
        raise HTTPException(422, detail={"code": "GAP_OR_GAP_ID_REQUIRED"})
    if isinstance(gap, dict) and not gap.get("subject"):
        gap = {**gap, "subject": gap.get("description", "")}
    service = _service(session)
    try:
        return await service.source_gap_search(gap, providers=(body or {}).get("providers"),
                                               privacy_class=(body or {}).get("privacy_class"),
                                               limit=int((body or {}).get("limit") or 10))
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "GAP_NOT_FOUND"}) from exc
    except PrivacyViolationError as exc:
        raise HTTPException(451, detail={"code": "PRIVACY_VIOLATION", **exc.to_dict()}) from exc
    except (RobotsDisallowedError, HttpPolicyError) as exc:
        # An access/robots verdict from one institution is an answered question,
        # never a server fault. Without this mapping the request died as 500 and
        # the whole run's evidence went with it.
        raise HTTPException(451, detail={
            "code": "ROBOTS_DISALLOWED" if isinstance(exc, RobotsDisallowedError)
            else "HTTP_POLICY_REFUSAL", **exc.to_dict()}) from exc
    except ExpansionError as exc:
        raise HTTPException(422, detail={"code": "GAP_SUBJECT_NOT_SEARCHABLE",
                                         "reason": str(exc)}) from exc


# --------------------------------------------------------------------------- #
# watches (docs/24 §13)
# --------------------------------------------------------------------------- #
@router.post("/watches")
def create_watch(body: dict, session: Session = Depends(get_session)):
    provider_id = (body or {}).get("provider_id")
    if provider_id not in PROVIDERS:
        raise HTTPException(422, detail={"code": "UNKNOWN_PROVIDER"})
    return _service(session).register_watch(provider_id=provider_id,
                                           query=body.get("query") or {},
                                           cadence=body.get("cadence", "MANUAL"))


@router.get("/watches")
def list_watches(session: Session = Depends(get_session)):
    rows = session.scalars(select(SourceWatch)).all()
    return {"count": len(rows),
            "watches": [{"watch_id": w.id, "provider_id": w.provider_id, "query": w.query_json,
                         "cadence": w.cadence, "status": w.status,
                         "last_checked_at": w.last_checked_at.isoformat() if w.last_checked_at else None}
                        for w in rows]}


@router.post("/watches/{watch_id}/check")
async def check_watch(watch_id: str, session: Session = Depends(get_session)):
    service = _service(session)
    try:
        return await service.check_watch(watch_id)
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "WATCH_NOT_FOUND"}) from exc


# --------------------------------------------------------------------------- #
# auditability (A4 / docs/24 §16)
# --------------------------------------------------------------------------- #
@router.get("/events")
def events(session: Session = Depends(get_session), candidate_id: str | None = Query(None),
          job_id: str | None = Query(None), event_type: str | None = Query(None),
          limit: int = Query(100, ge=1, le=500)):
    stmt = select(AcquisitionEvent)
    if candidate_id:
        stmt = stmt.where(AcquisitionEvent.candidate_id == candidate_id)
    if job_id:
        stmt = stmt.where(AcquisitionEvent.job_id == job_id)
    if event_type:
        stmt = stmt.where(AcquisitionEvent.event_type == event_type)
    rows = session.scalars(stmt.limit(limit)).all()
    return {"count": len(rows),
            "events": [{"id": e.id, "type": e.event_type, "query_id": e.query_id,
                        "candidate_id": e.candidate_id, "job_id": e.job_id,
                        "detail": e.detail_json,
                        "at": e.created_at.isoformat() if e.created_at else None}
                       for e in rows]}


@router.get("/evidence/{job_id}")
def download_evidence(job_id: str, session: Session = Depends(get_session)):
    """The answer to 'why is this file in my vault': one assembled record."""
    job = session.get(AcquisitionJob, job_id)
    if job is None:
        raise HTTPException(404, detail={"code": "JOB_NOT_FOUND"})
    candidate = session.get(AcquisitionCandidate, job.candidate_id)
    metadata = candidate.metadata_json or {}
    return {
        "job_id": job.id, "state": job.state,
        "why_searched": metadata.get("why_searched"),
        "query_context": metadata.get("query_context"),
        "found_from": {"provider_id": candidate.provider_id,
                       "endpoint": (metadata.get("provenance") or {}).get("endpoint"),
                       "retrieval_method": metadata.get("retrieval_method"),
                       "retrieval_protocol": metadata.get("retrieval_protocol")},
        "connector": {"class": (PROVIDERS.get(candidate.provider_id).connector_class
                                if PROVIDERS.get(candidate.provider_id) else None),
                      "connector_version": (metadata.get("provenance") or {}).get("connector_version")},
        "rights": job.rights_decision_json or candidate.rights_json,
        "why_allowed": (job.rights_decision_json or candidate.rights_json or {}).get("reason"),
        "downloaded_url": metadata.get("media_url"),
        "landing_url": metadata.get("landing_url"),
        "identifier": candidate.external_id,
        "persistent_identifier": candidate.persistent_identifier,
        "file": _public_job_file(download_path=job.download_path,
                                 checksum=job.checksum, bytes_downloaded=job.bytes_downloaded,
                                 target_library_id=job.target_library_id),
        "source_version_id": job.imported_source_version_id,
        "robots": metadata.get("_robots_verdict"),
        "provenance": metadata.get("provenance"),
        "build_versions": (metadata.get("provenance") or {}).get("build_versions"),
    }
