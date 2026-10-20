"""One-off rewiring: route every DependencyEdge insert through hcis.services.edges."""
from pathlib import Path
import ast

BACKEND = Path("D:/Project/历史知识库/hcis/backend")

edits = [
    ("hcis/services/knowledge.py",
     """            key = (derived_ref, upstream, relation)
            if key in self._edge_keys:
                continue
            edge_id = det_id("dep", derived_ref, upstream, relation)
            exists = self.db.execute(select(DependencyEdge.id).where(
                DependencyEdge.id == edge_id)).first()
            if exists is None:
                self.db.add(DependencyEdge(id=edge_id, derived_ref=derived_ref,
                                           upstream_ref=upstream, relation=relation))
                self._edge_keys.add(key)""",
     """            key = (derived_ref, upstream, relation)
            if key in self._edge_keys:
                continue
            if edges.ensure_edge(self.db, derived_ref, upstream, relation) is not None:
                self._edge_keys.add(key)"""),
    ("hcis/services/epistemics.py",
     """            edge_id = det_id("dep", evidence_id, claim_id, "EVIDENCES")
            if self.db.execute(select(DependencyEdge.id).where(
                    DependencyEdge.id == edge_id)).first() is None:
                self.db.add(DependencyEdge(id=edge_id, derived_ref=evidence_id, upstream_ref=claim_id,
                                           relation="EVIDENCES"))""",
     """            edges.ensure_edge(self.db, evidence_id, claim_id, "EVIDENCES")"""),
    ("hcis/services/epistemics.py",
     """                edge_id = det_id("dep", fact_id, evidence_id, "SUPPORTED_BY")
                if self.db.execute(select(DependencyEdge.id).where(
                        DependencyEdge.id == edge_id)).first() is None:
                    self.db.add(DependencyEdge(id=edge_id, derived_ref=fact_id, upstream_ref=evidence_id,
                                               relation="SUPPORTED_BY"))""",
     """                edges.ensure_edge(self.db, fact_id, evidence_id, "SUPPORTED_BY")"""),
    ("hcis/services/knowledge.py",
     "from hcis.services import extraction, engines",
     "from hcis.services import edges, engines, extraction"),
    ("hcis/services/epistemics.py",
     "from hcis.services.epistemic import claim_can_auto_verify",
     "from hcis.services import edges\nfrom hcis.services.epistemic import claim_can_auto_verify"),
    ("hcis/services/variants.py",
     """                self.db.add(DependencyEdge(id=det_id("dep", variant_id, segment.id, "DERIVED_FROM"),
                                           derived_ref=variant_id, upstream_ref=segment.id,
                                           relation="DERIVED_FROM"))""",
     """                edges.ensure_edge(self.db, variant_id, segment.id, "DERIVED_FROM")"""),
    ("hcis/services/variants.py",
     "from hcis.services.epistemics import EpistemicService",
     "from hcis.services import edges\nfrom hcis.services.epistemics import EpistemicService"),
    ("hcis/services/observations.py",
     """                self.db.add(DependencyEdge(id=det_id("dep", key, location_id, "OBSERVED_AT"),
                                           derived_ref=key, upstream_ref=location_id,
                                           relation="OBSERVED_AT"))""",
     """                edges.ensure_edge(self.db, key, location_id, "OBSERVED_AT")"""),
    ("hcis/services/observations.py",
     "from hcis.services.source_vault import SourceVaultService",
     "from hcis.services import edges\nfrom hcis.services.source_vault import SourceVaultService"),
]

for rel, old, new in edits:
    path = BACKEND / rel
    text = path.read_text(encoding="utf-8")
    if old not in text:
        print("MISS", rel, old.splitlines()[0][:60])
        continue
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="")
    ast.parse(path.read_text(encoding="utf-8"))
    print("rewired", rel)

# residual direct inserts must be zero
for rel in ("hcis/services/knowledge.py", "hcis/services/epistemics.py", "hcis/services/variants.py",
            "hcis/services/observations.py"):
    text = (BACKEND / rel).read_text(encoding="utf-8")
    leftovers = [line.strip()[:70] for line in text.splitlines() if "db.add(DependencyEdge(" in line]
    print(rel, "leftover direct edge inserts:", leftovers)
