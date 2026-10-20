"""Pipeline triggers and the processing board (Gate G11: failure stays visible)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.api.deps import get_session
from hcis.core.settings import settings
from hcis.domain.models import Job
from hcis.services.pipeline_facade import start_narrative, start_structured
from hcis.workers.engine import JobEngine

router = APIRouter(prefix="/api", tags=["jobs"])


class NarrativeRequest(BaseModel):
    source_version_id: str
    stages: list[str] | None = None
    model_info: dict | None = None


class StructuredRequest(BaseModel):
    source_version_id: str
    mapping: dict[str, str] | None = None
    sheet: str | None = None


class RunNowRequest(BaseModel):
    limit: int = 5


@router.post("/pipeline/narrative")
def pipeline_narrative(request: NarrativeRequest, session: Session = Depends(get_session)):
    try:
        return start_narrative(session, request.source_version_id, stages=request.stages,
                              model_info=request.model_info)
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "SOURCE_VERSION_NOT_FOUND"}) from exc


@router.post("/pipeline/structured")
def pipeline_structured(request: StructuredRequest, session: Session = Depends(get_session)):
    try:
        return start_structured(session, request.source_version_id, mapping=request.mapping,
                               sheet=request.sheet)
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "SOURCE_VERSION_NOT_FOUND"}) from exc


SETTLED_STATUSES = ("SUCCEEDED", "DEGRADED", "SKIPPED", "FAILED")


def _error_text(error) -> str | None:
    """The UI renders ``error`` as text, so a dict never reaches React directly."""
    if not error:
        return None
    if isinstance(error, str):
        return error
    import json as _json
    parts = []
    for key in ("failed_stages", "degraded_stages", "blocked_stages"):
        if error.get(key):
            parts.append(f"{key.replace('_stages', '')}: {','.join(str(x) for x in error[key])}")
    if error.get("reason") or error.get("detail"):
        parts.append(str(error.get("reason") or error.get("detail"))[:240])
    return " · ".join(parts) if parts else _json.dumps(error, ensure_ascii=False, default=str)[:240]


def _job_view(row: dict, events: list[dict] | None = None) -> dict:
    """Project a Job row onto the fields the job screens read."""
    stages = row.get("stages") or {}
    planned = row.get("planned_stages") or list(stages)
    settled = sum(1 for name in planned if str(stages.get(name)) in SETTLED_STATUSES)
    error = row.get("error")
    status = row.get("status")
    blocking = None
    if status in ("DEGRADED", "BLOCKED_EXTERNAL", "BLOCKED_PRIVACY_POLICY") and isinstance(error, dict):
        blocking = _error_text(error)
    view = {"job_id": row.get("id"), "kind": row.get("job_type"), "status": status,
            "source_version_id": row.get("source_version_id"),
            "stage": row.get("current_stage"), "stages": stages,
            "progress": (settled / len(planned)) if planned else 0.0,
            "progress_basis": f"{settled}/{len(planned)} stages settled",
            "created_at": row.get("created_at"),
            "started_at": None, "finished_at": None,
            "started_at_note": "the locked Job table records no start/end stamp; only created_at is real",
            "error": _error_text(error), "error_detail": error, "blocking_reason": blocking,
            # raw names stay available for callers that were written against them
            "id": row.get("id"), "job_type": row.get("job_type"),
            "current_stage": row.get("current_stage")}
    if events is not None:
        view["events"] = events
    return view


def _event_view(index: int, event: dict) -> dict:
    status = str(event.get("status") or "")
    level = ("ERROR" if status in ("FAILED", "ERROR", "BLOCKED")
             else "WARN" if status == "DEGRADED" else "INFO")
    detail = event.get("detail")
    message = detail if isinstance(detail, str) else _error_text(detail) if detail else ""
    return {"seq": index + 1, "stage": event.get("stage"), "status": status, "level": level,
            "attempt": event.get("attempt"), "worker": event.get("worker"),
            "at": event.get("at") or "", "message": message or status,
            "model": (detail or {}).get("model") if isinstance(detail, dict) else None,
            "detail": detail}


@router.get("/jobs")
def list_jobs(status: str | None = None, limit: int = 200, session: Session = Depends(get_session)):
    return {"jobs": [_job_view(row) for row in JobEngine(session).board(status=status, limit=limit)]}


@router.get("/jobs/{job_id}")
def job_detail(job_id: str, session: Session = Depends(get_session)):
    job = session.get(Job, job_id)
    if job is None:
        raise HTTPException(404, detail={"code": "JOB_NOT_FOUND"})
    payload = job.payload_json or {}
    results = payload.get("stage_results") or {}
    row = {"id": job.id, "job_type": job.job_type, "status": job.status,
           "source_version_id": payload.get("source_version_id"),
           "current_stage": payload.get("current_stage"),
           "planned_stages": payload.get("stages") or list(results),
           "stages": {k: (v.get("status") if isinstance(v, dict) else v) for k, v in results.items()},
           "error": job.error_json, "created_at": job.created_at.isoformat() if job.created_at else None}
    events = [_event_view(i, e) for i, e in enumerate(JobEngine(session).events(job_id))]
    view = _job_view(row, events=events)
    view["payload"] = {k: v for k, v in payload.items() if k != "stage_results"}
    view["stage_detail"] = results
    view["artifacts"] = []
    return view


@router.get("/jobs/{job_id}/events")
def job_events(job_id: str, session: Session = Depends(get_session)):
    return {"events": [_event_view(i, e) for i, e in enumerate(JobEngine(session).events(job_id))]}


@router.post("/jobs/run")
def run_pending(request: RunNowRequest, session: Session = Depends(get_session)):
    return {"results": start_pending(session, limit=request.limit)}


@router.post("/jobs/{job_id}/cancel")
def cancel(job_id: str, session: Session = Depends(get_session)):
    try:
        return JobEngine(session).cancel(job_id)
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "JOB_NOT_FOUND"}) from exc
    except ValueError as exc:
        raise HTTPException(409, detail={"code": "ILLEGAL_TRANSITION", "reason": str(exc)}) from exc


@router.post("/jobs/{job_id}/retry")
def retry(job_id: str, session: Session = Depends(get_session)):
    try:
        return JobEngine(session).retry(job_id)
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "JOB_NOT_FOUND"}) from exc
    except ValueError as exc:
        raise HTTPException(409, detail={"code": "NOT_RETRYABLE", "reason": str(exc)}) from exc


def start_pending(session: Session, limit: int = 5) -> list[dict]:
    from hcis.services.pipeline_facade import run_pending_jobs
    return run_pending_jobs(session, limit=limit, max_retries=settings.max_retries)
