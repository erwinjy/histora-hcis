"""Job facade used by the API layer.

Runs a job to completion inside the call for the single-user local app, while
every stage outcome is persisted so an interrupted or degraded job can be
resumed stage-by-stage rather than recomputed from scratch.
"""
from __future__ import annotations

from sqlalchemy.orm import Session

from hcis.core.settings import settings
from hcis.services.recompute import mark_descendants_stale
from hcis.workers.engine import JobEngine
from hcis.workers.pipeline import (NARRATIVE_STAGES, STRUCTURED_STAGES, registry_narrative,
                                   registry_structured)


def start_narrative(db: Session, source_version_id: str, *, stages: list[str] | None = None,
                    model_info: dict | None = None, run: bool = True) -> dict:
    engine = JobEngine(db)
    payload = {"source_version_id": source_version_id, "model_info": model_info or {}}
    job = engine.enqueue("NARRATIVE_PIPELINE", payload, stages=stages or NARRATIVE_STAGES,
                         source_version_id=source_version_id)
    if not run:
        return {"job_id": job.id, "status": job.status, "queued": True}
    result = engine.run(job.id, registry_narrative(), max_retries=settings.max_retries)
    return {"job_id": job.id, "status": result["status"], "stages": result["stages"],
            "degraded": result["degraded"], "blocked": result["blocked"], "failed": result["failed"]}


def start_structured(db: Session, source_version_id: str, *, mapping: dict | None = None,
                     sheet: str | None = None, run: bool = True) -> dict:
    engine = JobEngine(db)
    payload = {"source_version_id": source_version_id, "mapping": mapping or {}, "sheet": sheet}
    job = engine.enqueue("STRUCTURED_PIPELINE", payload, stages=STRUCTURED_STAGES,
                         source_version_id=source_version_id)
    if not run:
        return {"job_id": job.id, "status": job.status, "queued": True}
    result = engine.run(job.id, registry_structured(), max_retries=settings.max_retries)
    return {"job_id": job.id, "status": result["status"], "stages": result["stages"],
            "degraded": result["degraded"], "blocked": result["blocked"], "failed": result["failed"]}


def start_pending(db: Session, limit: int = 5) -> list[dict]:
    engine = JobEngine(db)
    results = []
    for job in engine.board(status="QUEUED", limit=limit):
        registry = registry_narrative() if job["job_type"] == "NARRATIVE_PIPELINE" \
            else registry_structured()
        results.append(engine.run(job["id"], registry, max_retries=settings.max_retries))
    return results


def recompute_upstream(db: Session, upstream_ref: str) -> dict:
    affected = mark_descendants_stale(upstream_ref, reason=f"manual recompute requested for {upstream_ref}",
                                      session=db)
    return {"upstream_ref": upstream_ref, "descendants_marked_stale": len(affected),
            "refs": affected[:50], "recompute_required_before_use": True}
