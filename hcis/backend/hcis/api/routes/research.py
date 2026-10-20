"""Research workspace: questions, hypotheses, coverage, gaps, runs, golden corpus, memory."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.api.deps import get_session
from hcis.domain.models import CoverageCell
from hcis.domain.models_ext import SourceGap
from hcis.services.coverage import CoverageEngine
from hcis.services.golden import GoldenService
from hcis.services.memory import MemoryBuilder
from hcis.services.research import ResearchService
from hcis.services.research_run import ResearchRunService

router = APIRouter(prefix="/api", tags=["research"])


# ------------------------------------------------------------------------ questions
@router.get("/research/questions")
def list_questions(session: Session = Depends(get_session)):
    from hcis.domain.models import ResearchQuestion
    rows = session.scalars(select(ResearchQuestion)).all()
    return {"questions": [{"id": q.id, "question": q.question, "status": q.status,
                           "scope": q.scope_json} for q in rows]}


@router.post("/research/questions")
def create_question(request: dict, session: Session = Depends(get_session)):
    if not (request or {}).get("question"):
        raise HTTPException(422, detail={"code": "QUESTION_REQUIRED"})
    return ResearchService(session).create_question(
        request["question"], scope_time=request.get("scope_time"),
        scope_place=request.get("scope_place"), scope_entities=request.get("scope_entities"),
        status=request.get("status", "OPEN"))


@router.get("/research/questions/{question_id}")
def question_detail(question_id: str, session: Session = Depends(get_session)):
    try:
        return ResearchService(session).question_view(question_id)
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "QUESTION_NOT_FOUND"}) from exc


# ----------------------------------------------------------------------- hypotheses
@router.post("/research/hypotheses")
def add_hypothesis(request: dict, session: Session = Depends(get_session)):
    if "hypothesis_type" in request:
        # 该字段历史上"收了就丢"，属假能力。现在显式拒绝，而不是继续静默丢弃。
        raise HTTPException(422, detail={"code": "HYPOTHESIS_TYPE_NOT_SUPPORTED",
                                         "message": "hypothesis_type is not stored or used; "
                                                    "remove it or propose a contract change"})
    try:
        return ResearchService(session).add_hypothesis(
            request["research_question_id"], request["statement"],
            status=request.get("status", "OPEN"),
            falsification_conditions=request.get("falsification_conditions"),
            supporting_evidence=request.get("supporting_evidence"),
            contradicting_evidence=request.get("contradicting_evidence"))
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "QUESTION_NOT_FOUND"}) from exc


@router.patch("/research/hypotheses/{hypothesis_id}")
def patch_hypothesis(hypothesis_id: str, request: dict, session: Session = Depends(get_session)):
    service = ResearchService(session)
    outcome = service.attach_evidence(hypothesis_id, supporting=request.get("supporting_evidence"),
                                      contradicting=request.get("contradicting_evidence"),
                                      missing=request.get("missing_evidence"))
    if request.get("falsified"):
        outcome = service.falsified(hypothesis_id, observation_ref=str(request["falsified"].get("ref", "")),
                                    note=str(request["falsified"].get("note", "")))
    return outcome


@router.get("/research/hypotheses/{hypothesis_id}/evidence")
def hypothesis_evidence(hypothesis_id: str, session: Session = Depends(get_session)):
    try:
        return ResearchService(session).evaluate(hypothesis_id)
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "HYPOTHESIS_NOT_FOUND"}) from exc


# -------------------------------------------------------------------------- coverage
@router.get("/coverage")
def coverage(scope_key: str = "GLOBAL", session: Session = Depends(get_session)):
    """按 scope 取 cell。**不再回落全库**：

    旧写法是 `matching or rows` —— 传一个不存在的 scope_key 会拿到"所有 scope 的
    全部 cell"（实测 395 → 790），筛选框看起来生效了，数据却是全集。
    现在筛不到就返回 0 条并说明有哪些已知 scope，空就是空。
    """
    rows = session.scalars(select(CoverageCell)).all()
    matching = [r for r in rows if (r.dimensions_json or {}).get("scope_key") == scope_key]
    known = sorted({str((r.dimensions_json or {}).get("scope_key")) for r in rows})
    return {"cells": [{"id": c.id, "dimensions": c.dimensions_json, "source_count_raw": c.source_count_raw,
                       "source_count_independent": c.source_count_independent,
                       "claim_count": c.claim_count, "observation_count": c.observation_count,
                       "coverage_level": c.coverage_level} for c in matching],
            "total": len(matching), "matched": len(matching), "scope_key": scope_key,
            "known_scopes": known, "fallback_applied": False,
            "note": (None if matching else
                     f"scope_key={scope_key} 下没有任何 cell（不是回落全库；已知 scope："
                     f"{known}）"),
            "rule": "coverage counts independent clusters; many copied sources are not abundant evidence"}


@router.get("/coverage/{cell_id}/evidence")
def coverage_cell_evidence(cell_id: str, scope_key: str = "GLOBAL",
                           session: Session = Depends(get_session)):
    """一格的逐证据出处（§7）：成员由**同一套分桶函数**算回，不按计数猜对象。

    响应里带 recompute 对照与 drift 标记：重算的计数/等级落不回存的那一行，
    就明说漂移，让 UI 显示"未同步"，而不是拿一份可能过期的成员清单冒充这格的证据。
    """
    from hcis.domain.models import Evidence

    cell = session.get(CoverageCell, cell_id)
    if cell is None:
        raise HTTPException(404, detail={"code": "COVERAGE_CELL_NOT_FOUND", "cell_id": cell_id})
    stored_scope = str((cell.dimensions_json or {}).get("scope_key") or "GLOBAL")
    engine = CoverageEngine(session)
    members = engine.cell_members(cell_id=cell_id, scope_key=stored_scope)
    recomputed = members["recomputed"]
    stored = {"source_count_raw": cell.source_count_raw,
              "source_count_independent": cell.source_count_independent,
              "claim_count": cell.claim_count, "observation_count": cell.observation_count,
              "coverage_level": cell.coverage_level}
    drift = {k: [stored.get(k), recomputed.get(k)] for k in stored if stored.get(k) != recomputed.get(k)}

    claim_ids = [c.id for c, _ in members["claims"]]
    obs_ids = [o.id for o, _ in members["observations"]]
    evidence_rows = []
    if claim_ids or obs_ids:
        from sqlalchemy import or_

        conds = []
        if claim_ids:
            conds.append(Evidence.claim_id.in_(claim_ids))
        if obs_ids:
            conds.append(Evidence.observation_id.in_(obs_ids))
        evidence_rows = session.scalars(select(Evidence).where(or_(*conds))).all()
    versions = members["raw_versions"]
    return {
        "cell": {"id": cell.id, "dimensions": cell.dimensions_json, **stored},
        "scope_key_used": stored_scope,
        "why": {"rule": "等级只按**独立来源簇数**判，不按原始条数",
                "independent_clusters": cell.source_count_independent,
                "raw_versions": cell.source_count_raw,
                "thresholds": members["level_rule"],
                "level": cell.coverage_level},
        "claims": [{"claim_id": c.id, "subject_ref": c.subject_ref, "predicate": c.predicate,
                    "epistemic_status": c.epistemic_status, "confidence": c.confidence,
                    "source_location_id": c.source_location_id,
                    "source_version_id": loc.source_version_id}
                   for c, loc in members["claims"]],
        "observations": [{"observation_id": o.id, "variable": o.variable,
                          "observation_type": o.observation_type,
                          "place_ref": o.place_ref, "time_start": o.time_start,
                          "source_location_id": o.source_location_id,
                          "source_version_id": loc.source_version_id}
                         for o, loc in members["observations"]],
        "evidence": [{"evidence_id": e.id, "evidence_type": e.evidence_type,
                      "claim_id": e.claim_id, "observation_id": e.observation_id,
                      "confidence": e.confidence} for e in evidence_rows],
        "sources": [{"source_version_id": v} for v in versions],
        "independence_clusters": [{"representative_version_id": c} for c in members["clusters"]],
        "evidence_families_present": members["evidence_families"],
        "missing_families": sorted({"NARRATIVE", "QUANTITATIVE", "ADMINISTRATIVE", "PROXY",
                                    "MATERIAL", "ARCHAEOLOGICAL"} - set(members["evidence_families"])),
        "consistency": {"recomputed": recomputed, "stored": stored, "drift": drift,
                        "in_sync": not drift},
        "counts": {"claims": len(claim_ids), "observations": len(obs_ids),
                   "evidence": len(evidence_rows), "sources": len(versions)},
    }


@router.post("/coverage/recompute")
def recompute_coverage(scope_key: str = "GLOBAL", session: Session = Depends(get_session)):
    return CoverageEngine(session).compute(scope_key=scope_key)


@router.get("/coverage/certainty")
def certainty(time_bucket: str | None = None, place: str | None = None, scope_key: str = "GLOBAL",
              session: Session = Depends(get_session)):
    return CoverageEngine(session).certainty_factor(time_bucket=time_bucket, place=place,
                                                    scope_key=scope_key)


# ------------------------------------------------------------------------------ gaps
@router.get("/gaps")
def list_gaps(status: str | None = "OPEN", session: Session = Depends(get_session)):
    rows = session.scalars(select(SourceGap)).all()
    if status:
        rows = [r for r in rows if r.status == status]
    return {"gaps": [{"id": g.id, "gap_type": g.gap_type, "description": g.description,
                      "dimension": g.dimension_json, "severity": g.severity, "status": g.status,
                      "created_by": g.created_by, "acquisition_query_id": g.acquisition_query_id}
                     for g in rows]}


@router.post("/gaps")
def create_gap(request: dict, session: Session = Depends(get_session)):
    gap_id = CoverageEngine(session)._gap(request.get("related_ref", "manual"),
                                          request.get("gap_type", "SINGLE_SOURCE"),
                                          request.get("description", ""))
    return {"source_gap_id": gap_id, "status": "OPEN"}


# ------------------------------------------------------------------------ research runs
@router.post("/research/runs")
def create_run(request: dict, session: Session = Depends(get_session)):
    if not (request or {}).get("query"):
        raise HTTPException(422, detail={"code": "QUERY_REQUIRED"})
    return ResearchRunService(session).record_run(
        query=request["query"], research_question_id=request.get("research_question_id"),
        result=request.get("result"), scope=request.get("scope"),
        model_info=request.get("model_info"),
        routing_policy_version=request.get("routing_policy_version"))


@router.get("/research/runs")
def list_runs(session: Session = Depends(get_session)):
    from hcis.domain.models import ResearchRun
    rows = session.scalars(select(ResearchRun).order_by(ResearchRun.created_at.desc())).all()
    return {"runs": [{"id": r.id, "query": r.query, "question_id": r.research_question_id,
                      "evidence_set_hash": r.evidence_set_hash,
                      "routing_policy_version": r.routing_policy_version,
                      "created_at": r.created_at.isoformat() if r.created_at else None} for r in rows]}


@router.get("/research/runs/{run_id}")
def run_detail(run_id: str, session: Session = Depends(get_session)):
    try:
        return ResearchRunService(session).run_view(run_id)
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "RUN_NOT_FOUND"}) from exc


@router.post("/research/runs/diff")
def run_diff(request: dict, session: Session = Depends(get_session)):
    try:
        return ResearchRunService(session).diff(request["run_a"], request["run_b"])
    except KeyError as exc:
        raise HTTPException(404, detail={"code": "RUN_NOT_FOUND"}) from exc
    except ValueError as exc:
        raise HTTPException(409, detail={"code": "RUN_NOT_COMPARABLE", "reason": str(exc)}) from exc


@router.post("/research/snapshot")
def snapshot(request: dict | None, session: Session = Depends(get_session)):
    return ResearchRunService(session).create_snapshot(request or {})


# ----------------------------------------------------------------------------- golden
@router.get("/golden/cases")
def golden_cases(session: Session = Depends(get_session)):
    service = GoldenService(session)
    if not service.cases():
        service.seed_from_fixtures()
    return {"cases": service.cases(), "task_classes": sorted({c["task_class"] for c in service.cases()})}


@router.post("/golden/seed")
def golden_seed(session: Session = Depends(get_session)):
    return GoldenService(session).seed_from_fixtures()


@router.post("/golden/regression")
def golden_regression(request: dict, session: Session = Depends(get_session)):
    component = (request or {}).get("component") or "hcis-core-rules"
    to_version = (request or {}).get("to_version")
    if not to_version:
        raise HTTPException(422, detail={"code": "TO_VERSION_REQUIRED"})
    try:
        return GoldenService(session).run_regression(
            component=component, to_version=to_version, from_version=request.get("from_version"),
            golden_corpus_version=request.get("golden_corpus_version", "1"),
            thresholds=request.get("thresholds"))
    except ValueError as exc:
        raise HTTPException(409, detail={"code": "CORPUS_EMPTY", "reason": str(exc)}) from exc


@router.get("/golden/runs")
def golden_runs(component: str | None = None, session: Session = Depends(get_session)):
    return {"runs": GoldenService(session).history(component)}


# ----------------------------------------------------------------------------- memory
@router.get("/memory")
def memory(level: str | None = None, session: Session = Depends(get_session)):
    return {"memories": MemoryBuilder(session).list_memories(level)}


@router.post("/memory/build")
def memory_build(request: dict | None, session: Session = Depends(get_session)):
    request = request or {}
    return MemoryBuilder(session).build(time_start=request.get("time_start"),
                                        time_end=request.get("time_end"))


@router.post("/memory/context")
def memory_context(request: dict, session: Session = Depends(get_session)):
    return MemoryBuilder(session).retrieve_context(
        time_start=(request or {}).get("time_start"), time_end=(request or {}).get("time_end"),
        place=(request or {}).get("place"), question=(request or {}).get("question"),
        include_levels=(request or {}).get("include_levels"))
