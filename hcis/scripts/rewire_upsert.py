"""One-off rewiring: every deterministic derived-row insert goes through
hcis.services.upsert.ensure_row, which is safe under autoflush=False."""
from pathlib import Path
import ast

BACKEND = Path("D:/Project/历史知识库/hcis/backend")

edits = [
    # knowledge: _add_once itself was built on session.get(), which cannot see pending rows
    ("hcis/services/knowledge.py",
     """        key = (table, row_id)
        if key in self._pending_ids:
            return False
        if self.db.get(type(obj), row_id) is not None:
            self._pending_ids.add(key)
            return False
        self._pending_ids.add(key)
        self.db.add(obj)
        return True""",
     """        key = (table, row_id)
        if key in self._pending_ids:
            return False
        added = upsert.ensure_row(self.db, obj, row_id)
        if added:
            self._pending_ids.add(key)
        return added"""),
    ("hcis/services/knowledge.py",
     "from hcis.services import edges, engines, extraction",
     "from hcis.services import edges, engines, extraction, upsert"),
    # epistemics: same helper
    ("hcis/services/epistemics.py",
     """        key = (table, row_id)
        if key in self._pending_ids:
            return False
        if self.db.get(type(obj), row_id) is not None:
            self._pending_ids.add(key)
            return False
        self._pending_ids.add(key)
        self.db.add(obj)
        return True""",
     """        key = (table, row_id)
        if key in self._pending_ids:
            return False
        added = upsert.ensure_row(self.db, obj, row_id)
        if added:
            self._pending_ids.add(key)
        return added"""),
    ("hcis/services/epistemics.py",
     "from hcis.services import edges",
     "from hcis.services import edges, upsert"),
    # conflict groups + their missingness rows
    ("hcis/services/epistemics.py",
     """            if self.db.get(ConflictGroup, conflict_id) is None:
                self.db.add(ConflictGroup(
                    id=conflict_id, topic_key=topic,
                    member_refs=[c.id for c in group], status=FactStatus.DISPUTED.value))
                self.db.add(MissingnessState(
                    id=det_id("missing", "topic", topic), subject_ref=conflict_id,
                    dimension="value", status="PARTIALLY_OBSERVED",
                    reason="sources disagree; no adjudication recorded yet",
                    evidence_refs_json=[c.id for c in group], confidence=0.5,
                    last_evaluated=datetime.now(timezone.utc)))
                created += 1""",
     """            if upsert.ensure_row(self.db, ConflictGroup(
                    id=conflict_id, topic_key=topic,
                    member_refs=[c.id for c in group], status=FactStatus.DISPUTED.value), conflict_id):
                upsert.ensure_row(self.db, MissingnessState(
                    id=det_id("missing", "topic", topic), subject_ref=conflict_id,
                    dimension="value", status="PARTIALLY_OBSERVED",
                    reason="sources disagree; no adjudication recorded yet",
                    evidence_refs_json=[c.id for c in group], confidence=0.5,
                    last_evaluated=datetime.now(timezone.utc)),
                    det_id("missing", "topic", topic))
                created += 1"""),
    # variants: group + reading inserts
    ("hcis/services/epistemics.py",
     """        variant_id = det_id("variant", variant_group_id, source_location_id, variant_text)
        if self.db.get(TextualVariant, variant_id) is None:
            self.db.add(TextualVariant(id=variant_id, variant_group_id=variant_group_id,
                                       source_location_id=source_location_id, variant_text=variant_text,
                                       variant_type=variant_type, confidence=confidence))
            self.db.commit()
        return variant_id""",
     """        variant_id = det_id("variant", variant_group_id, source_location_id, variant_text)
        upsert.ensure_row(self.db, TextualVariant(
            id=variant_id, variant_group_id=variant_group_id, source_location_id=source_location_id,
            variant_text=variant_text, variant_type=variant_type, confidence=confidence), variant_id)
        self.db.commit()
        return variant_id"""),
    ("hcis/services/epistemics.py",
     """        group_id = det_id("variant-group", normalized_locus, sorted(location_ids))
        if self.db.get(VariantGroup, group_id) is None:
            self.db.add(VariantGroup(id=group_id, normalized_locus=normalized_locus,
                                     anchor_source_version_id=anchor_version_id, anchor_text=anchor_text,
                                     member_location_ids=location_ids,
                                     status=RelationStatus.POSSIBLE.value, confidence=confidence,
                                     detection_method=detection_method))
            self.db.commit()
        return group_id""",
     """        group_id = det_id("variant-group", normalized_locus, sorted(location_ids))
        upsert.ensure_row(self.db, VariantGroup(
            id=group_id, normalized_locus=normalized_locus, anchor_source_version_id=anchor_version_id,
            anchor_text=anchor_text, member_location_ids=location_ids,
            status=RelationStatus.POSSIBLE.value, confidence=confidence,
            detection_method=detection_method), group_id)
        self.db.commit()
        return group_id"""),
    # genealogy relations
    ("hcis/services/genealogy.py",
     """                relation_id = det_id("relation", later.id, relation_type, earlier.id)
                if self.db.get(SourceRelation, relation_id) is None:
                    self.db.add(SourceRelation(""",
     """                relation_id = det_id("relation", later.id, relation_type, earlier.id)
                if upsert.ensure_row(self.db, SourceRelation("""),
    # structured observations
    ("hcis/services/observations.py",
     """            if self.db.get(Observation, key) is None:
                self.db.add(Observation(""",
     """            if upsert.ensure_row(self.db, Observation("""),
]


def apply() -> None:
    failures = []
    for rel, old, new in edits:
        path = BACKEND / rel
        text = path.read_text(encoding="utf-8")
        if old not in text:
            failures.append((rel, old.splitlines()[0][:70]))
            continue
        path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="")
        print("rewired", rel, "|", old.splitlines()[0][:56])
    for rel, _ in failures:
        print("MISS", rel)


apply()

# closing parentheses for the two converted multi-arg constructors are added below,
# then every file is parsed to prove the result is valid Python
from re import sub  # noqa: E402

fixups = [
    ("hcis/services/genealogy.py",
     """                                           relation_type=relation_type, status=status,
                    confidence=confidence,
                    evidence_json=[{"kind": "text_overlap", "value": round(overlap, 4)},
                                   {"kind": "citation_marker", "value": cites},
                                   {"kind": "shared_rare_error", "value": shared_errors[:5]},
                                   {"kind": "method", "value": "shingle_jaccard_v1"}]))
                    self.db.add(AuditEvent(""",
     """                    relation_type=relation_type, status=status, confidence=confidence,
                    evidence_json=[{"kind": "text_overlap", "value": round(overlap, 4)},
                                   {"kind": "citation_marker", "value": cites},
                                   {"kind": "shared_rare_error", "value": shared_errors[:5]},
                                   {"kind": "method", "value": "shingle_jaccard_v1"}]), relation_id):
                    self.db.add(AuditEvent("""),
    ("hcis/services/observations.py",
     """                    uncertainty_json={"basis": reason, "declared_type": base["declared_type"],
                                      "parsed": parsed is not None},
                    confidence=0.85 if parsed is not None else 0.6))
                edges.ensure_edge(self.db, key, location_id, "OBSERVED_AT")""",
     """                    uncertainty_json={"basis": reason, "declared_type": base["declared_type"],
                                      "parsed": parsed is not None},
                    confidence=0.85 if parsed is not None else 0.6), key):
                edges.ensure_edge(self.db, key, location_id, "OBSERVED_AT")"""),
]
for rel, old, new in fixups:
    path = BACKEND / rel
    text = path.read_text(encoding="utf-8")
    if old not in text:
        print("FIXUP MISS", rel, old.splitlines()[0][:60])
        continue
    path.write_text(text.replace(old, new, 1), encoding="utf-8", newline="")
    print("fixup applied", rel)

# imports for modules that now reference upsert
extra_imports = {"hcis/services/genealogy.py": "from hcis.services import upsert",
                 "hcis/services/observations.py": "from hcis.services import upsert"}
for rel, line in extra_imports.items():
    path = BACKEND / rel
    text = path.read_text(encoding="utf-8")
    if "upsert" not in text.split("\n\n")[0] and line not in text:
        anchor = next(l for l in text.splitlines() if l.startswith("from hcis."))
        text = text.replace(anchor, anchor + "\n" + line, 1)
        path.write_text(text, encoding="utf-8", newline="")
        print("added import to", rel)

for rel in ("hcis/services/knowledge.py", "hcis/services/epistemics.py", "hcis/services/variants.py",
            "hcis/services/genealogy.py", "hcis/services/observations.py", "hcis/services/upsert.py"):
    text = (BACKEND / rel).read_text(encoding="utf-8")
    try:
        ast.parse(text)
        print("parses OK", rel)
    except SyntaxError as exc:
        print("BROKEN", rel, exc.lineno, exc.msg)
