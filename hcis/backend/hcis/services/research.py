"""Research questions and competing hypotheses.

The rule implemented here: explanations stay separate and individually testable.
Nothing merges competing hypotheses into a comfortable "multi-factor" answer, and
every hypothesis keeps its supporting, contradicting and missing evidence
(docs/31, F048, adversarial item 39).
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.enums_ext import GapType, HypothesisStatus
from hcis.core.ids import det_id
from hcis.domain.models import Claim, CoverageCell, FactCandidate, Hypothesis, Observation, ResearchQuestion
from hcis.domain.models_ext import SourceGap
from hcis.services.coverage import CoverageEngine
from hcis.services.epistemics import EpistemicService


def _level_counts(cells: list[CoverageCell]) -> dict[str, int]:
    """coverage_level 是字符串列，直接对字符串取属性会 AttributeError。"""
    counts: dict[str, int] = {}
    for cell in cells:
        level = cell.coverage_level or "UNKNOWN"
        counts[level] = counts.get(level, 0) + 1
    return counts


class ResearchService:
    def __init__(self, db: Session):
        self.db = db
        self.coverage = CoverageEngine(db)
        self.epistemic = EpistemicService(db)

    # ------------------------------------------------------------ questions
    def create_question(self, question: str, *, scope_time=None, scope_place=None,
                        scope_entities=None, status: str = "OPEN") -> dict:
        question_id = det_id("rq", question.strip().lower())
        row = self.db.get(ResearchQuestion, question_id)
        if row is None:
            row = ResearchQuestion(id=question_id, question=question.strip(), status=status,
                                   scope_json={"time": scope_time, "place": scope_place,
                                               "entities": scope_entities or []})
            self.db.add(row)
            self.db.commit()
        return {"research_question_id": question_id, "status": row.status,
                "scope": row.scope_json, "hypotheses": self.hypotheses_for(question_id)}

    def question_view(self, question_id: str) -> dict:
        row = self.db.get(ResearchQuestion, question_id)
        if row is None:
            raise KeyError(question_id)
        hypotheses = self.hypotheses_for(question_id)
        coverage = self.db.scalars(select(CoverageCell)).all()
        gaps = self.db.scalars(select(SourceGap).where(SourceGap.status == "OPEN")).all()
        runs = self.db.scalars(select(_run_model().id).where(_run_model().research_question_id == question_id)).all()
        return {"question": row.question, "status": row.status, "scope_json": row.scope_json,
                "hypotheses": hypotheses,
                "coverage_summary": _level_counts(coverage),
                "open_gaps": len(gaps), "research_run_ids": list(runs)}

    # ------------------------------------------------------------ hypotheses
    def add_hypothesis(self, research_question_id: str, statement: str, *,
                       status: str = HypothesisStatus.OPEN.value,
                       falsification_conditions: list[str] | None = None,
                       supporting_evidence: list[str] | None = None,
                       contradicting_evidence: list[str] | None = None) -> dict:
        # hypothesis_type 曾在此处被接受后丢弃（既不落库也不参与逻辑）。
        # 已按 Phase E 决定删除该无效输入；真要区分假说类型时另提 Contract Change。
        if self.db.get(ResearchQuestion, research_question_id) is None:
            raise KeyError(research_question_id)
        hypothesis_id = det_id("hypothesis", research_question_id, statement.strip().lower())
        payload = {
            "supporting": supporting_evidence or [],
            "contradicting": contradicting_evidence or [],
            "missing": [],
            "alternative_hypotheses": [],
        }
        row = self.db.get(Hypothesis, hypothesis_id)
        if row is None:
            row = Hypothesis(id=hypothesis_id, research_question_id=research_question_id,
                             statement=statement.strip(), status=status, evidence_json=payload,
                             falsification_conditions=falsification_conditions or [])
            self.db.add(row)
        else:
            row.status = status
            row.evidence_json = {**row.evidence_json, **payload}
            row.falsification_conditions = falsification_conditions or row.falsification_conditions
        self._link_alternatives(research_question_id, hypothesis_id)
        self.db.commit()
        return {"hypothesis_id": hypothesis_id, "status": row.status,
                "falsification_conditions": row.falsification_conditions,
                "competing_hypotheses_kept_separate": True}

    def attach_evidence(self, hypothesis_id: str, *, supporting=None, contradicting=None,
                        missing=None) -> dict:
        row = self.db.get(Hypothesis, hypothesis_id)
        if row is None:
            raise KeyError(hypothesis_id)
        payload = dict(row.evidence_json or {})
        for bucket, values in (("supporting", supporting), ("contradicting", contradicting),
                               ("missing", missing)):
            if values:
                merged = list(dict.fromkeys(list(payload.get(bucket) or []) + list(values)))
                payload[bucket] = merged
        row.evidence_json = payload
        self.db.commit()
        return {"hypothesis_id": hypothesis_id, "evidence": payload,
                "status": self.evaluate(hypothesis_id)["status"]}

    def evaluate(self, hypothesis_id: str) -> dict:
        """Status follows the evidence balance; a hypothesis with contradicting
        evidence can never read as SUPPORTED."""
        row = self.db.get(Hypothesis, hypothesis_id)
        if row is None:
            raise KeyError(hypothesis_id)
        payload = row.evidence_json or {}
        supporting = list(payload.get("supporting") or [])
        contradicting = list(payload.get("contradicting") or [])
        missing = list(payload.get("missing") or [])
        cluster_support = self._independent_clusters(supporting)
        cluster_counter = self._independent_clusters(contradicting)
        if contradicting:
            status = HypothesisStatus.DISPUTED.value if cluster_counter >= cluster_support \
                else HypothesisStatus.WEAKENED.value
        elif cluster_support >= 2:
            status = HypothesisStatus.SUPPORTED.value
        elif supporting:
            status = HypothesisStatus.OPEN.value
        else:
            status = HypothesisStatus.UNKNOWN.value
        confidence = 0.0
        if supporting or contradicting:
            confidence = round(max(0.0, min(0.9,
                                            (cluster_support - 0.8 * cluster_counter) /
                                            max(1, cluster_support + cluster_counter))), 3)
        row.status = status
        row.evidence_json = {**payload, "last_evaluation": {
            "status": status, "independent_support_clusters": cluster_support,
            "independent_contradicting_clusters": cluster_counter, "confidence": confidence,
            "evaluated_at": datetime.now(timezone.utc).isoformat()}}
        self.db.commit()
        gaps = self.emit_gaps(row, missing=missing, contradicting=contradicting,
                              cluster_support=cluster_support)
        return {"hypothesis_id": hypothesis_id, "status": status, "confidence": confidence,
                "supporting": supporting, "contradicting": contradicting, "missing": missing,
                "independent_support_clusters": cluster_support,
                "independent_contradicting_clusters": cluster_counter,
                "falsification_conditions": row.falsification_conditions,
                "source_gap_ids": gaps,
                "note": "competing explanations are kept separate; nothing here is merged into a "
                        "single multi-factor story"}

    def falsified(self, hypothesis_id: str, *, observation_ref: str, note: str) -> dict:
        row = self.db.get(Hypothesis, hypothesis_id)
        if row is None:
            raise KeyError(hypothesis_id)
        row.status = HypothesisStatus.REJECTED.value
        payload = dict(row.evidence_json or {})
        payload.setdefault("falsifications", []).append({"observation": observation_ref, "note": note,
                                                         "at": datetime.now(timezone.utc).isoformat()})
        row.evidence_json = payload
        self.db.commit()
        return {"hypothesis_id": hypothesis_id, "status": row.status}

    def hypotheses_for(self, question_id: str) -> list[dict]:
        rows = self.db.scalars(select(Hypothesis).where(
            Hypothesis.research_question_id == question_id)).all()
        return [{"id": h.id, "statement": h.statement, "status": h.status,
                 "evidence": h.evidence_json,
                 "falsification_conditions": h.falsification_conditions} for h in rows]

    def _link_alternatives(self, question_id: str, hypothesis_id: str) -> None:
        # pending rows are invisible to session.get() here (autoflush is off), so
        # flush first and skip any sibling that still cannot be resolved
        self.db.flush()
        siblings = [h.id for h in self.db.scalars(select(Hypothesis).where(
            Hypothesis.research_question_id == question_id, Hypothesis.id != hypothesis_id)).all()]
        row = self.db.get(Hypothesis, hypothesis_id)
        if row is not None:
            payload = dict(row.evidence_json or {})
            payload["alternative_hypotheses"] = siblings
            row.evidence_json = payload
        for sibling_id in siblings:
            sibling = self.db.get(Hypothesis, sibling_id)
            if sibling is None:
                continue
            data = dict(sibling.evidence_json or {})
            data["alternative_hypotheses"] = list(dict.fromkeys(data.get("alternative_hypotheses", [])
                                                                + [hypothesis_id]))
            sibling.evidence_json = data

    def _independent_clusters(self, refs: list[str]) -> int:
        if not refs:
            return 0
        index = self.coverage.cluster_index()
        versions: set[str] = set()
        for ref in refs:
            for version_id in self._versions_for_ref(str(ref)):
                versions.add(index.get(version_id, version_id))
        return len(versions) or (1 if refs else 0)

    def _versions_for_ref(self, ref: str) -> list[str]:
        claim = self.db.get(Claim, ref)
        if claim is not None:
            location = self.db.get(_location_model(), claim.source_location_id)
            return [location.source_version_id] if location else []
        observation = self.db.get(Observation, ref)
        if observation is not None:
            location = self.db.get(_location_model(), observation.source_location_id)
            return [location.source_version_id] if location else []
        fact = self.db.get(FactCandidate, ref)
        if fact is not None:
            return [vid for vid in self.db.scalars(select(_location_model().source_version_id).where(
                _location_model().id.in_((fact.object_json or {}).get("source_location_ids") or []))).all()]
        evidence = self.epistemic  # evidence refs may be Evidence ids
        from hcis.domain.models import Evidence
        row = self.db.get(Evidence, ref)
        if row is not None:
            for candidate in (row.claim_id, row.observation_id, row.fact_candidate_id):
                if candidate:
                    return self._versions_for_ref(str(candidate))
        return []

    def emit_gaps(self, hypothesis: Hypothesis, *, missing: list[str], contradicting: list[str],
                  cluster_support: int) -> list[str]:
        gaps: list[str] = []
        places = self._question_places(hypothesis.research_question_id)
        if cluster_support < 2:
            gaps.append(self._gap(hypothesis.id, GapType.MISSING_INDEPENDENT_EVIDENCE,
                                  f"hypothesis '{hypothesis.statement[:60]}' rests on fewer than two "
                                  f"independent witnesses ({cluster_support})",
                                  statement=hypothesis.statement, places=places))
        if not contradicting:
            gaps.append(self._gap(hypothesis.id, GapType.MISSING_CONTRADICTING_EVIDENCE,
                                  f"no contradicting evidence has been sought for '{hypothesis.statement[:60]}'; "
                                  f"confirmation-only search is not acceptable",
                                  statement=hypothesis.statement, places=places))
        for item in missing:
            gaps.append(self._gap(hypothesis.id, GapType.MISSING_OBSERVATION,
                                  f"missing evidence: {item}",
                                  statement=item, places=places))
        return gaps

    def _question_places(self, question_id: str) -> list[str]:
        from hcis.domain.models import ResearchQuestion
        row = self.db.get(ResearchQuestion, question_id)
        scope = (row.scope_json or {}) if row else {}
        place = scope.get("place")
        if isinstance(place, str):
            return [place]
        return [str(p) for p in (place or [])]

    def _gap(self, hypothesis_id: str, gap_type: GapType, description: str, *,
              statement: str = "", places=()) -> str:
        gap_id = det_id("gap", hypothesis_id, gap_type.value, description[:80])
        # The gap used to be created with no searchable subject at all, so the
        # acquisition planner received the whole sentence as an outbound term and
        # its own privacy invariants refused it — no research-state gap could
        # ever start a search. The subject is now taken from text this service
        # already holds (the statement, else the declared place names), and its
        # provenance is recorded next to it. A gap that yields no searchable term
        # keeps subject=None so the refusal stays honest.
        from hcis.acquisition.query_planner import derive_subject  # local: avoid import cycle
        # Only the statement (or the declared missing observation) is a legitimate
        # source for a search subject. The English wrapper sentence below is our
        # own bookkeeping, and it contains words short enough to look searchable
        # ("hypothesis") — sending those to an institution would be noise dressed
        # up as a query.
        subject, origin = derive_subject(statement, scope_places=tuple(places))
        dimension = {"hypothesis_id": hypothesis_id,
                     "subject": subject or None,
                     "subject_origin": origin,
                     "statement_excerpt": statement[:80]}
        if self.db.get(SourceGap, gap_id) is None:
            self.db.add(SourceGap(id=gap_id, gap_type=gap_type.value, description=description,
                                  dimension_json=dimension,
                                  related_refs_json=[hypothesis_id], severity="MEDIUM", status="OPEN",
                                  created_by="HYPOTHESIS_ENGINE"))
            self.db.commit()
        else:
            existing = self.db.get(SourceGap, gap_id)
            if subject and not (existing.dimension_json or {}).get("subject"):
                existing.dimension_json = {**(existing.dimension_json or {}), **dimension}
                self.db.commit()
        return gap_id


def _run_model():
    from hcis.domain.models import ResearchRun
    return ResearchRun


def _location_model():
    from hcis.domain.models import SourceLocation
    return SourceLocation
