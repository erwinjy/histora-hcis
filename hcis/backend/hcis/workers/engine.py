"""Persistent job engine.

State changes go through the locked transition table in ``workers.job_state``;
a stage failure degrades or blocks the job instead of reporting success, and
resumability is by recorded stage rather than by in-memory position (Gate G11).
"""
from __future__ import annotations

import traceback
from datetime import datetime, timezone
from typing import Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.enums import JobStatus
from hcis.core.enums_ext import WorkerRole
from hcis.core.ids import det_id, rand_id
from hcis.domain.models import AuditEvent, Job
from hcis.domain.models_ext import JobEvent
from hcis.storage.runtime import MaintenancePaused, get_runtime
from hcis.workers.job_state import assert_transition

StageFn = Callable[[Session, Job, dict], dict]


class JobEngine:
    def __init__(self, db: Session):
        self.db = db

    def enqueue(self, job_type: str, payload: dict, *, stages: list[str] | None = None,
                source_version_id: str | None = None) -> Job:
        job = Job(id=rand_id(), job_type=job_type, status=JobStatus.QUEUED.value,
                  payload_json={"payload": payload, "stages": stages or [], "stage_results": {},
                                "current_stage": None, "source_version_id": source_version_id,
                                "attempt": 0})
        self.db.add(job)
        self.db.commit()
        self.event(job, "QUEUED", None, JobStatus.QUEUED.value, {"stages": stages or []})
        return job

    def transition(self, job: Job, target: JobStatus, detail: dict | None = None) -> Job:
        assert_transition(JobStatus(job.status), JobStatus(target))
        job.status = target.value
        if target in (JobStatus.FAILED, JobStatus.DEGRADED, JobStatus.BLOCKED_EXTERNAL,
                      JobStatus.BLOCKED_PRIVACY_POLICY, JobStatus.BLOCKED_BUDGET_POLICY):
            job.error_json = detail or {}
        self.db.commit()
        self.event(job, "STATUS", job.payload_json.get("current_stage"), target.value, detail or {})
        return job

    def event(self, job: Job, stage: str, worker_role: str | None, status: str,
              detail: dict) -> JobEvent:
        row = JobEvent(id=rand_id(), job_id=job.id, stage=stage, worker_role=worker_role,
                       status=status, attempt=int(job.payload_json.get("attempt", 0)),
                       detail_json=_jsonable(detail))
        self.db.add(row)
        self.db.commit()
        return row

    # --------------------------------------------------------------------- running
    def run(self, job_id: str, registry: dict[str, tuple[WorkerRole, StageFn]],
            max_retries: int = 2) -> dict:
        job = self.db.get(Job, job_id)
        if job is None:
            raise KeyError(job_id)
        payload = job.payload_json or {}
        stages = payload.get("stages") or list(registry.keys())
        try:
            get_runtime().gate.check(f"job:{job.job_type}")
        except MaintenancePaused as exc:
            self.transition(job, JobStatus.QUEUED, {"paused": str(exc)})
            return {"job_id": job.id, "status": job.status, "reason": str(exc)}
        if job.status in (JobStatus.SUCCEEDED.value, JobStatus.CANCELLED.value):
            return {"job_id": job.id, "status": job.status, "reason": "terminal"}
        self.transition(job, JobStatus.RUNNING, {"stages": stages})
        results = dict(payload.get("stage_results") or {})
        degraded = blocked = failed = 0
        job.payload_json = {**payload, "stage_results": results, "attempt": payload.get("attempt", 0) + 1}
        self.db.commit()
        for stage in stages:
            if stage in results and results[stage].get("status") in ("SUCCEEDED", "REUSED"):
                continue
            role, function = _resolve_stage(registry.get(stage))
            if function is None:
                results[stage] = {"status": "SKIPPED", "reason": "no implementation registered"}
                degraded += 1
                self.event(job, stage, None, JobStatus.DEGRADED.value, {"reason": "unregistered stage"})
                continue
            attempts = 0
            while True:
                attempts += 1
                try:
                    context = {"job_id": job.id, "stage": stage, "source_version_id":
                               job.payload_json.get("source_version_id")}
                    outcome = function(self.db, job, {**(job.payload_json.get("payload") or {}),
                                                      "stage_results": results, "context": context})
                    outcome = _jsonable(outcome or {})
                    status = outcome.get("status", "SUCCEEDED")
                    results[stage] = outcome
                    if status == "DEGRADED":
                        degraded += 1
                    elif status in ("BLOCKED_EXTERNAL", "BLOCKED_PRIVACY_POLICY", "BLOCKED_BUDGET_POLICY"):
                        blocked += 1
                    self.event(job, stage, role.value if role else None, status, outcome)
                    job.payload_json = {**job.payload_json, "stage_results": results}
                    self.db.commit()
                    break
                except Exception as exc:  # stage isolation: source stays intact
                    try:
                        self.db.rollback()      # discard only the failed stage's partial writes
                    except Exception:
                        pass
                    job = self.db.get(Job, job.id)
                    detail = {"error": f"{type(exc).__name__}: {exc}",
                              "traceback": traceback.format_exc()[-1200:], "attempt": attempts}
                    self.event(job, stage, role.value if role else None, JobStatus.FAILED.value, detail)
                    if attempts > max_retries:
                        results[stage] = {"status": "FAILED", **detail}
                        failed += 1
                        job.payload_json = {**job.payload_json, "stage_results": results}
                        self.db.commit()
                        break
        if failed:
            self.transition(job, JobStatus.FAILED, {"failed_stages": [s for s, r in results.items()
                                                                      if r.get("status") == "FAILED"]})
        elif blocked:
            kind = next((r.get("status") for r in results.values()
                         if str(r.get("status", "")).startswith("BLOCKED")), "BLOCKED_EXTERNAL")
            self.transition(job, JobStatus(kind))
        elif degraded:
            self.transition(job, JobStatus.DEGRADED, {"degraded_stages": [
                s for s, r in results.items() if r.get("status") == "DEGRADED"]})
        else:
            self.transition(job, JobStatus.SUCCEEDED)
        return {"job_id": job.id, "status": job.status, "stages": results,
                "degraded": degraded, "blocked": blocked, "failed": failed}

    def run_pending(self, registry: dict, limit: int = 10, max_retries: int = 2) -> list[dict]:
        out = []
        for job in self.db.scalars(select(Job).where(Job.status == JobStatus.QUEUED.value).limit(limit)).all():
            out.append(self.run(job.id, registry, max_retries=max_retries))
        return out

    def cancel(self, job_id: str) -> dict:
        job = self.db.get(Job, job_id)
        if job is None:
            raise KeyError(job_id)
        if job.status in (JobStatus.SUCCEEDED.value,):
            raise ValueError(f"cannot cancel a {job.status} job")
        self.transition(job, JobStatus.CANCELLED, {"cancelled_by": "USER"})
        return {"job_id": job.id, "status": job.status}

    def retry(self, job_id: str) -> dict:
        job = self.db.get(Job, job_id)
        if job is None:
            raise KeyError(job_id)
        if job.status not in (JobStatus.FAILED.value, JobStatus.BLOCKED_EXTERNAL.value,
                              JobStatus.BLOCKED_PRIVACY_POLICY.value, JobStatus.BLOCKED_BUDGET_POLICY.value):
            raise ValueError(f"job in {job.status} is not retryable")
        payload = dict(job.payload_json or {})
        payload["stage_results"] = {k: v for k, v in (payload.get("stage_results") or {}).items()
                                    if v.get("status") == "SUCCEEDED"}
        job.payload_json = payload
        self.transition(job, JobStatus.QUEUED, {"retry_requested": True})
        return {"job_id": job.id, "status": job.status, "resumable_stages": list(payload["stage_results"])}

    # -------------------------------------------------------------------- reporting
    def board(self, status: str | None = None, limit: int = 200) -> list[dict]:
        stmt = select(Job).order_by(Job.created_at.desc()).limit(limit)
        rows = list(self.db.scalars(stmt).all())
        if status:
            rows = [j for j in rows if j.status == status]
        return [{"id": j.id, "job_type": j.job_type, "status": j.status,
                 "source_version_id": (j.payload_json or {}).get("source_version_id"),
                 "current_stage": (j.payload_json or {}).get("current_stage"),
                 "planned_stages": (j.payload_json or {}).get("stages") or [],
                 "stages": {k: v.get("status") for k, v in ((j.payload_json or {}).get("stage_results") or {}).items()},
                 "error": j.error_json, "created_at": j.created_at.isoformat() if j.created_at else None}
                for j in rows]

    def events(self, job_id: str) -> list[dict]:
        rows = self.db.scalars(select(JobEvent).where(JobEvent.job_id == job_id).order_by(
            JobEvent.created_at)).all()
        return [{"stage": r.stage, "worker": r.worker_role, "status": r.status, "attempt": r.attempt,
                 "detail": r.detail_json, "at": r.created_at.isoformat() if r.created_at else None}
                for r in rows]


def _resolve_stage(entry):
    """Accept either ``stage -> (role, fn)`` or ``stage -> fn``."""
    if entry is None:
        return None, None
    if isinstance(entry, tuple):
        role, function = entry
        return role, function
    if callable(entry):
        return getattr(entry, "worker_role", None), entry
    return None, None


def _jsonable(payload: dict) -> dict:
    """Stage results are persisted as JSON, so anything non-serializable is
    stringified rather than dropped — losing a diagnostic would hide a failure."""
    out = {}
    for key, value in (payload or {}).items():
        if isinstance(value, (str, int, float, bool, type(None), list, dict)):
            try:
                datetime.now(timezone.utc).isoformat()
                out[key] = _shrink(value)
            except Exception:
                out[key] = str(value)
        else:
            out[key] = str(value)
    return out


def _shrink(value, depth: int = 0):
    if depth > 4:
        return str(value)[:200]
    if isinstance(value, dict):
        return {str(k): _shrink(v, depth + 1) for k, v in list(value.items())[:200]}
    if isinstance(value, list):
        return [_shrink(v, depth + 1) for v in value[:200]]
    if isinstance(value, str):
        return value[:2000]
    return value
