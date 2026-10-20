"""ResearchRun: reproducible answers and run-to-run explanation.

A run records the state of the knowledge it was produced from — not "the
database as it is now" — so a later reader can answer *why the conclusion
changed* instead of guessing (docs/35, P0-8, adversarial item 43).
"""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.ids import det_id, rand_id
from hcis.core.versions import build_versions, sha256_of, third_party_lock_version
from hcis.domain.models import (Claim, Evidence, FactCandidate, ModelCall, Observation, ResearchQuestion,
                                ResearchRun, SourceLocation, SourceVersion, TaskRoutingPolicy)
from hcis.domain.models_ext import ResearchRunManifest, SourceSnapshot


class ResearchRunService:
    def __init__(self, db: Session):
        self.db = db

    # ------------------------------------------------------------------- snapshot
    def create_snapshot(self, scope: dict | None = None) -> dict:
        scope = scope or {}
        versions = list(self.db.scalars(select(SourceVersion)).all())
        if scope.get("source_version_ids"):
            wanted = set(scope["source_version_ids"])
            versions = [v for v in versions if v.id in wanted]
        manifest = {
            "workspace_id": (scope.get("workspace_id")),
            "versions": sorted([[v.id, v.sha256, v.privacy_class] for v in versions]),
            "counts": {"source_versions": len(versions),
                       "claims": self.db.query(Claim).count(),
                       "observations": self.db.query(Observation).count(),
                       "facts": self.db.query(FactCandidate).count()},
        }
        snapshot_id = det_id("snapshot", sha256_of(manifest))
        row = self.db.get(SourceSnapshot, snapshot_id)
        if row is None:
            self.db.add(SourceSnapshot(id=snapshot_id, workspace_id=scope.get("workspace_id"),
                                       manifest_json=manifest, content_hash=sha256_of(manifest),
                                       source_version_ids=[v.id for v in versions],
                                       counts_json=manifest["counts"]))
            self.db.commit()
        return {"snapshot_id": snapshot_id, "content_hash": sha256_of(manifest),
                "counts": manifest["counts"]}

    # ------------------------------------------------------------------------ run
    def record_run(self, *, query: str, research_question_id: str | None = None,
                   result: dict | None = None, scope: dict | None = None,
                   model_info: dict | None = None,
                   routing_policy_version: str | None = None) -> dict:
        if research_question_id and self.db.get(ResearchQuestion, research_question_id) is None:
            raise KeyError(research_question_id)
        scope = scope or {"workspace_id": (self.db.get(_meta_model(), "workspace_id") or {}).value
                          if self.db.get(_meta_model(), "workspace_id") else None}
        snapshot = self.create_snapshot(scope)
        claims = [c.id for c in self.db.scalars(select(Claim)).all()]
        observations = [o.id for o in self.db.scalars(select(Observation)).all()]
        evidence = [e.id for e in self.db.scalars(select(Evidence)).all()]
        facts = [f.id for f in self.db.scalars(select(FactCandidate)).all()]
        claim_payload = sorted([[c.id, c.epistemic_status, c.predicate, c.subject_ref]
                               for c in self.db.scalars(select(Claim)).all()])
        observation_payload = sorted([[o.id, o.variable, str(o.original_value_json), o.observation_type]
                                      for o in self.db.scalars(select(Observation)).all()])
        fact_payload = sorted([[f.id, f.status, f.subject_ref, f.predicate]
                               for f in self.db.scalars(select(FactCandidate)).all()])
        calls = [{"id": m.id, "task_class": m.task_class, "provider_id": m.provider_id,
                  "model_profile_id": m.model_profile_id, "status": m.status,
                  "input_tokens": m.input_tokens, "output_tokens": m.output_tokens,
                  "latency_ms": m.latency_ms, "estimated_cost": m.estimated_cost,
                  "metadata": m.metadata_json}
                 for m in self.db.scalars(select(ModelCall)).all()]
        versions = build_versions()
        policy_version = routing_policy_version or self.routing_policy_version()
        # a run is an event, not a derived state: identical inputs in the same
        # minute must still produce two separately auditable rows
        run_id = rand_id()
        run = ResearchRun(id=run_id, research_question_id=research_question_id, query=query,
                          source_snapshot_id=snapshot["snapshot_id"],
                          evidence_set_hash=sha256_of(sorted(evidence)),
                          routing_policy_version=policy_version,
                          result_json={"result": result or {}, "counts": {
                              "claims": len(claims), "observations": len(observations),
                              "evidence": len(evidence), "facts": len(facts)},
                              "fact_status": {f[0]: f[1] for f in fact_payload}})
        self.db.add(run)
        manifest = ResearchRunManifest(
            id=det_id("run-manifest", run_id), research_run_id=run_id,
            claim_set_hash=sha256_of(claim_payload), observation_set_hash=sha256_of(observation_payload),
            entity_resolution_hash=sha256_of(sorted(claims)),
            genealogy_hash=sha256_of(sorted([[r.id, r.relation_type, r.status]
                                             for r in self.db.scalars(select(_relation_model())).all()])),
            model_calls_json=calls,
            prompt_versions_json={c["id"]: (c.get("metadata") or {}).get("prompt_version") for c in calls},
            rule_versions_json={"rules": versions["extraction_schema_version"]},
            parser_versions_json=(model_info or {}).get("parser_versions", {}),
            schema_versions_json={"database": versions["database_schema_version"],
                                  "locked": versions["locked_schema_revision"],
                                  "extension": versions["extension_schema_revision"]},
            application_version=versions["application_version"],
            third_party_lock_version=versions["third_party_lock_version"],
            routing_policy_version=policy_version,
            uncertainty_summary_json=self._uncertainty(fact_payload),
            generated_at=datetime.now(timezone.utc))
        self.db.add(manifest)
        self.db.commit()
        return {"research_run_id": run_id, "snapshot_id": snapshot["snapshot_id"],
                "evidence_set_hash": run.evidence_set_hash,
                "claim_set_hash": sha256_of(claim_payload),
                "observation_set_hash": sha256_of(observation_payload),
                # `ResearchRun` 自己没有 generated_at 列（映射里只有 created_at），
                # 这次运行真正的"生成于"事件写在**同一次事务里的 manifest.generated_at**（专列）。
                # 早先这里读 `run.created_at` —— 用行的创建时间宣布一次生成的发生时刻，
                # 与 GAP-E4 同一形状；即便当前两侧同值，语义也是错的，所以换成专列，
                # 专列缺失时发 null，绝不回落到 created_at。
                "generated_at": manifest.generated_at.isoformat() if manifest.generated_at else None}

    def run_view(self, run_id: str) -> dict:
        run = self.db.get(ResearchRun, run_id)
        if run is None:
            raise KeyError(run_id)
        manifest = self.db.scalars(select(ResearchRunManifest).where(
            ResearchRunManifest.research_run_id == run_id)).first()
        snapshot = self.db.get(SourceSnapshot, run.source_snapshot_id) if run.source_snapshot_id else None
        return {"run": {"id": run.id, "query": run.query, "question_id": run.research_question_id,
                        "snapshot_id": run.source_snapshot_id,
                        "evidence_set_hash": run.evidence_set_hash,
                        "routing_policy_version": run.routing_policy_version,
                        "result": run.result_json, "created_at": run.created_at.isoformat()
                        if run.created_at else None},
                "manifest": _manifest_dict(manifest),
                "snapshot": {"content_hash": snapshot.content_hash, "counts": snapshot.counts_json}
                if snapshot else None}


    # ----------------------------------------------------------------------- diff
    def diff(self, run_a_id: str, run_b_id: str) -> dict:
        a, b = self.run_view(run_a_id), self.run_view(run_b_id)
        if not a["manifest"] or not b["manifest"]:
            raise ValueError("both runs need a reproducibility manifest to compare")
        ma, mb = a["manifest"], b["manifest"]
        changed_claims = [] if ma["claim_set_hash"] == mb["claim_set_hash"] else \
            [{"reason": "claim set hash differs", "a": ma["claim_set_hash"][:12],
              "b": mb["claim_set_hash"][:12]}]
        changed_observations = [] if ma["observation_set_hash"] == mb["observation_set_hash"] else \
            [{"reason": "observation set hash differs"}]
        snapshot_a = self.db.get(SourceSnapshot, a["run"]["snapshot_id"]) if a["run"]["snapshot_id"] else None
        snapshot_b = self.db.get(SourceSnapshot, b["run"]["snapshot_id"]) if b["run"]["snapshot_id"] else None
        ids_a = set((snapshot_a.source_version_ids or []) if snapshot_a else [])
        ids_b = set((snapshot_b.source_version_ids or []) if snapshot_b else [])
        models_a = {(c.get("provider_id"), c.get("model_profile_id")) for c in ma["model_calls_json"]}
        models_b = {(c.get("provider_id"), c.get("model_profile_id")) for c in mb["model_calls_json"]}
        fact_status_a = (a["run"]["result"] or {}).get("fact_status", {})
        fact_status_b = (b["run"]["result"] or {}).get("fact_status", {})
        conclusion_changes = [{"fact_id": key, "from": fact_status_a.get(key), "to": fact_status_b.get(key)}
                              for key in sorted(set(fact_status_a) | set(fact_status_b))
                              if fact_status_a.get(key) != fact_status_b.get(key)]
        why = self._why(conclusion_changes, changed_claims, changed_observations, models_a, models_b,
                        ma, mb, ids_a, ids_b)
        return {"added_sources": sorted(ids_b - ids_a), "removed_sources": sorted(ids_a - ids_b),
                "changed_claims": changed_claims, "changed_observations": changed_observations,
                "changed_models": [{"from": sorted(str(m) for m in models_a),
                                    "to": sorted(str(m) for m in models_b)}] if models_a != models_b else [],
                "changed_routing_policy": [ma.get("routing_policy_version"), mb.get("routing_policy_version")]
                                          if ma.get("routing_policy_version") != mb.get("routing_policy_version")
                                          else [],
                "changed_third_party_lock": [ma.get("third_party_lock_version"),
                                             mb.get("third_party_lock_version")]
                                            if ma.get("third_party_lock_version") !=
                                               mb.get("third_party_lock_version") else [],
                "conclusion_changes": conclusion_changes,
                "explanation": why}

    @staticmethod
    def _why(conclusion_changes, changed_claims, changed_observations, models_a, models_b,
             ma, mb, ids_a, ids_b) -> list[str]:
        out = []
        if ids_a != ids_b:
            out.append(f"source set changed: {len(ids_b - ids_a)} added, {len(ids_a - ids_b)} removed "
                       f"between the two runs")
        if changed_claims:
            out.append("the claim set changed, so at least one source is now read differently")
        if changed_observations:
            out.append("the observation set changed (new or re-parsed quantitative data)")
        if models_a != models_b:
            out.append("different models/providers served the extraction: "
                       f"{sorted(str(m) for m in models_a)} -> {sorted(str(m) for m in models_b)}")
        if ma.get("rule_versions_json") != mb.get("rule_versions_json"):
            out.append("rule versions differ, so the deterministic extractors changed")
        if ma.get("parser_versions_json") != mb.get("parser_versions_json"):
            out.append("parser versions differ, so segmentation/structure changed")
        if conclusion_changes:
            out.append("conclusion status moved for "
                       f"{len(conclusion_changes)} fact candidate(s): " +
                       ", ".join(f"{c['fact_id'][:8]}:{c['from']}→{c['to']}" for c in conclusion_changes[:5]))
        if not out:
            out.append("no material difference detected between the two recorded states")
        return out

    def routing_policy_version(self) -> str:
        policies = sorted([[p.task_class, p.mode, p.primary_model_profile_id or "",
                            tuple(p.fallback_model_profile_ids or []), p.privacy_requirement]
                           for p in self.db.scalars(select(TaskRoutingPolicy)).all()])
        return sha256_of(policies)[:16] if policies else "NO_POLICY"

    @staticmethod
    def _uncertainty(fact_payload: list) -> dict:
        statuses = [f[1] for f in fact_payload]
        return {"fact_status_counts": {s: statuses.count(s) for s in sorted(set(statuses))},
                "unknown_or_disputed_share": round(
                    sum(1 for s in statuses if s in ("UNKNOWN", "DISPUTED")) / max(1, len(statuses)), 3),
                "interpretation": "UNKNOWN and DISPUTED are legitimate results, not failures"}


def _manifest_dict(manifest) -> dict | None:
    """Explicit fields only, named as the manifest columns are: ``__dict__`` carries
    SQLAlchemy state, which then travels into API responses and run reports as an
    object repr nobody can read, and ``diff()`` consumes these keys directly."""
    if manifest is None:
        return None
    return {"id": manifest.id, "research_run_id": manifest.research_run_id,
            "claim_set_hash": manifest.claim_set_hash,
            "observation_set_hash": manifest.observation_set_hash,
            "entity_resolution_hash": manifest.entity_resolution_hash,
            "genealogy_hash": manifest.genealogy_hash,
            "model_calls_json": manifest.model_calls_json or [],
            "prompt_versions_json": manifest.prompt_versions_json or {},
            "rule_versions_json": manifest.rule_versions_json or {},
            "parser_versions_json": manifest.parser_versions_json or {},
            "schema_versions_json": manifest.schema_versions_json or {},
            "application_version": manifest.application_version,
            "third_party_lock_version": manifest.third_party_lock_version,
            "routing_policy_version": manifest.routing_policy_version,
            "uncertainty_summary_json": manifest.uncertainty_summary_json or {},
            "generated_at": manifest.generated_at.isoformat() if manifest.generated_at else None,
            "recorded_at": manifest.created_at.isoformat() if manifest.created_at else None}



def _meta_model():
    from hcis.domain.models_ext import HcisMeta
    return HcisMeta


def _relation_model():
    from hcis.domain.models import SourceRelation
    return SourceRelation
