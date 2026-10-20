"""Three product fixes found by the adversarial suite.

1. graph_fallback.build() referenced SourceVersion without importing it.
2. recompute.descendants() built the BFS queue wrongly, so a single seed unpacked
   into two elements and every transitive query raised ValueError.
3. Re-extraction with a different model produced no new rows, because derived ids
   ignored the producing model/prompt. Model Control gate M10 requires that a model
   change creates a NEW derivation while the old one stays auditable, so the
   extraction identity now participates in the derived key and the superseded
   generation is recorded instead of being lost.
"""
from pathlib import Path
import ast

BACKEND = Path("D:/Project/历史知识库/hcis/backend")

# 1 ---------------------------------------------------------------- graph import
path = BACKEND / "hcis/derived/graph_fallback.py"
text = path.read_text(encoding="utf-8")
text = text.replace(
    "from hcis.domain.models import (Alias, Claim, DependencyEdge, Entity, EntityMention, Evidence,\n"
    "                                EventCandidate, FactCandidate, Observation, SourceLocation,\n"
    "                                SourceRelation)",
    "from hcis.domain.models import (Alias, Claim, DependencyEdge, Entity, EntityMention, Evidence,\n"
    "                                EventCandidate, FactCandidate, Observation, SourceLocation,\n"
    "                                SourceRelation, SourceVersion)")
path.write_text(text, encoding="utf-8", newline="")
ast.parse(text)
print("graph_fallback imports SourceVersion:", "SourceVersion)" in text)

# 2 ------------------------------------------------------------ descendants queue
path = BACKEND / "hcis/services/recompute.py"
text = path.read_text(encoding="utf-8")
text = text.replace("    queue = deque((upstream_ref, 0))", "    queue = deque([(upstream_ref, 0)])")
path.write_text(text, encoding="utf-8", newline="")
ast.parse(text)
print("recompute queue fixed:", "deque([(upstream_ref, 0)])" in text)

# 3 ------------------------------------------- per-derivation extraction identity
path = BACKEND / "hcis/services/knowledge.py"
text = path.read_text(encoding="utf-8")

text = text.replace('''    def extract_version(self, source_version_id: str, *, job_id: str | None = None,
                        model_info: dict | None = None, skip_kinds: set[str] | None = None) -> dict:''',
'''    def _identity(self, run: ExtractionRun | None) -> str:
        """Extraction identity: model, provider and prompt/rule version.

        Two different models reading the same passage are two different
        derivations, so the identity must be part of the derived key — otherwise a
        model change silently produces nothing and the previous answer is the only
        thing left to audit.
        """
        if run is None:
            return "rules"
        return "|".join(str(part or "") for part in
                        (run.model_id, run.provider_id, run.model_profile_id,
                         run.prompt_version, run.rule_version, run.parser_version))

    def extract_version(self, source_version_id: str, *, job_id: str | None = None,
                        model_info: dict | None = None, skip_kinds: set[str] | None = None) -> dict:''')

# claims: identity-scoped id + explicit extraction_run_id + supersede bookkeeping
text = text.replace('''        for item in extraction.extract_claims(text, layer_id=segment.text_layer_id):
            payload = item.payload
            claim_id = det_id("claim", location.id, payload.get("predicate"), item.offset[0],
                              payload.get("subject") or "")
            if self.db.get(Claim, claim_id) is not None:
                continue''',
'''        for item in extraction.extract_claims(text, layer_id=segment.text_layer_id):
            payload = item.payload
            identity = self._identity(run)
            claim_id = det_id("claim", location.id, payload.get("predicate"), item.offset[0],
                              payload.get("subject") or "", identity)
            if self.db.get(Claim, claim_id) is not None:
                continue''')
text = text.replace('''                object_json=object_json, epistemic_status=payload["epistemic_status"],
                confidence=item.confidence, extraction_run_id=None))
            self.register_dependency(claim_id, [segment.id, location.id, segment.text_layer_id])
            self.mark_derived(claim_id, "Claim", {"segment": segment.id,
                                                  "layer": segment.text_layer_id}, None)''',
'''                object_json=object_json, epistemic_status=payload["epistemic_status"],
                confidence=item.confidence, extraction_run_id=run.id if run else None))
            self.register_dependency(claim_id, [segment.id, location.id, segment.text_layer_id])
            self.mark_derived(claim_id, "Claim", {"segment": segment.id,
                                                  "layer": segment.text_layer_id},
                              run.id if run else None)
            self._supersede_prior_generation(claim_id, "Claim")''')

text = text.replace('''    def _write_claims(self, text: str, segment: Segment, location: SourceLocation, counts: dict) -> int:''',
'''    def _supersede_prior_generation(self, new_ref: str, kind: str) -> None:
        """Point the previous derivation of the same proposition at the new one.

        The old row is kept: an audit must be able to show what an earlier model
        concluded, not only what the current one does.
        """
        stable = str(new_ref).rsplit("|", 1)[0] if "|" in str(new_ref) else str(new_ref)
        row = self.db.get(DerivedState, det_id("derived-state", new_ref))
        if row is None:
            return
        prefix = f"{kind.lower()}-"
        for prior in self.db.scalars(select(DerivedState).where(
                DerivedState.derived_type == kind,
                DerivedState.derived_ref != new_ref,
                DerivedState.derived_ref.like(f"{prefix}%")).all()):
            prior_claim = self.db.get(Claim, prior.derived_ref)
            if prior_claim is None:
                continue
            same_proposition = (prior_claim.source_location_id ==
                                self.db.get(Claim, new_ref).source_location_id and
                                prior_claim.predicate == self.db.get(Claim, new_ref).predicate)
            if same_proposition and prior.current_ref != new_ref:
                prior.is_stale = True
                prior.stale_reason = "superseded by a newer extraction generation"
                prior.current_ref = new_ref

    def _write_claims(self, text: str, segment: Segment, location: SourceLocation, counts: dict,
                      run: ExtractionRun | None = None) -> int:''')
text = text.replace('''                counts["claims"] += self._write_claims(text, segment, location, counts)''',
'''                counts["claims"] += self._write_claims(
                    text, segment, location, counts,
                    runs.get(TaskClass.CLAIM_EXTRACTION.value))''')
text = text.replace('''                counts["claims"] += self._write_claims(text, segment, location, counts)
''', '''                counts["claims"] += self._write_claims(
                    text, segment, location, counts, runs.get(TaskClass.CLAIM_EXTRACTION.value))
''')
path.write_text(text, encoding="utf-8", newline="")
ast.parse(text)
print("knowledge: extraction identity wired;", "_supersede_prior_generation" in text)
print("remaining direct claim add sites without identity:",
      text.count('object_json=object_json, epistemic_status'))
