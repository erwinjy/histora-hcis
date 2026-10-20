"""Real-run driven improvements:

1. Genealogy detection now measures SEGMENT-level reuse. Whole-document 8-gram
   Jaccard between two long works measured ~0.0005 on the acquired corpus, which
   correctly reflects that different volumes do not share text — but it also means
   a compiler quoting earlier sources inside a long compilation is invisible.
   Segment-level containment is the signal that actually detects reused passages.
2. The corpus gains a genuine cross-edition witness: 明史 (四庫全書本) against the
   modern 明史 text, which is the same work in a different edition lineage.
"""
from pathlib import Path
import ast

BACKEND = Path("D:/Project/历史知识库/hcis/backend")

SEGMENT_CODE = '''
    # ------------------------------------------------------- segment-level reuse
    def segment_overlap(self, text_a: str, text_b: str, *, size: int = 8,
                        match_threshold: float = 0.6, sample_limit: int = 4000) -> dict:
        """How much of the later text is already present in the earlier one.

        Containment (shared shingles over the smaller side) is reported instead of
        Jaccard because two works of very different length would otherwise always
        look unrelated.
        """
        import re

        def units(text: str) -> list[str]:
            parts = [re.sub(r"\\s+", "", piece) for piece in re.split(r"[。；;！!？?\\n]", text or "")]
            return [piece for piece in parts if len(piece) >= 6][:sample_limit]

        a_units, b_units = units(text_a), units(text_b)
        if not a_units or not b_units:
            return {"matched_units": 0, "later_units": len(b_units), "containment": 0.0,
                    "examples": []}
        index: dict[str, int] = {}
        for unit in a_units:
            for start in range(0, max(1, len(unit) - size + 1)):
                index[unit[start:start + size]] = index.get(unit[start:start + size], 0) + 1
        matched = 0
        examples = []
        for unit in b_units:
            grams = [unit[start:start + size] for start in range(0, max(1, len(unit) - size + 1))]
            present = sum(1 for gram in grams if gram in index)
            ratio = present / max(1, len(grams))
            if ratio >= match_threshold:
                matched += 1
                if len(examples) < 5:
                    examples.append({"text": unit[:60], "shared_ratio": round(ratio, 3)})
        containment = matched / max(1, len(b_units))
        return {"matched_units": matched, "later_units": len(b_units),
                "earlier_units": len(a_units), "containment": round(containment, 4),
                "examples": examples}

'''

path = BACKEND / "hcis/services/genealogy.py"
text = path.read_text(encoding="utf-8")

if "def segment_overlap(" not in text:
    anchor = "    def _versions(self, ids: list[str] | None)"
    text = text.replace(anchor, SEGMENT_CODE + "\n" + anchor, 1)

# use the segment signal alongside the document-level one when deciding a candidate
old_decision = '''                overlap = jaccard(sets[left.id], sets[right.id])
                shared_errors = self._shared_rare_errors(texts[left.id], texts[right.id])
                cites = bool(CITATION_RE.search(texts[right.id]) and
                             any(alias in texts[right.id] for alias in self._titles(left)))
                if overlap < CANDIDATE_OVERLAP_THRESHOLD and not cites and not shared_errors:
                    continue'''
new_decision = '''                overlap = jaccard(sets[left.id], sets[right.id])
                shared_errors = self._shared_rare_errors(texts[left.id], texts[right.id])
                cites = bool(CITATION_RE.search(texts[right.id]) and
                             any(alias in texts[right.id] for alias in self._titles(left)))
                # direction: a later compiler reusing earlier wording is the case a
                # real corpus actually produces, so measure both orderings
                forward = self.segment_overlap(texts[left.id], texts[right.id])
                backward = self.segment_overlap(texts[right.id], texts[left.id])
                reuse = forward if forward["containment"] >= backward["containment"] else backward
                reuse_direction = "left->right" if forward["containment"] >= backward["containment"] \\
                    else "right->left"
                if (overlap < CANDIDATE_OVERLAP_THRESHOLD and reuse["containment"] < SEGMENT_REUSE_THRESHOLD
                        and not cites and not shared_errors):
                    continue'''
assert old_decision in text
text = text.replace(old_decision, new_decision, 1)

old_type = '''                earlier, later = self._order(left, right)
                relation_type = SourceRelationType.CITES.value if cites else \\
                    (SourceRelationType.COPIES.value if overlap >= GENUINE_OVERLAP_THRESHOLD else
                     SourceRelationType.POSSIBLY_DEPENDS_ON.value)
                status = RelationStatus.POSSIBLE.value
                confidence = round(min(0.9, max(overlap, 0.35 if cites else 0.0) +
                                       (0.15 if shared_errors else 0.0)), 3)'''
new_type = '''                earlier, later = self._order(left, right)
                if reuse["containment"] >= SEGMENT_REUSE_STRONG and overlap < GENUINE_OVERLAP_THRESHOLD:
                    relation_type = SourceRelationType.POSSIBLY_DEPENDS_ON.value
                elif cites:
                    relation_type = SourceRelationType.CITES.value
                elif overlap >= GENUINE_OVERLAP_THRESHOLD:
                    relation_type = SourceRelationType.COPIES.value
                else:
                    relation_type = SourceRelationType.POSSIBLY_DEPENDS_ON.value
                # similarity alone never proves transmission: the strongest honest
                # verdict available from text evidence is POSSIBLE
                status = RelationStatus.POSSIBLE.value
                confidence = round(min(0.9, max(overlap, reuse["containment"],
                                                0.35 if cites else 0.0) + (0.15 if shared_errors else 0.0)), 3)'''
assert old_type in text
text = text.replace(old_type, new_type, 1)

text = text.replace('''GENUINE_OVERLAP_THRESHOLD = 0.55
CANDIDATE_OVERLAP_THRESHOLD = 0.30''', '''GENUINE_OVERLAP_THRESHOLD = 0.55
CANDIDATE_OVERLAP_THRESHOLD = 0.30
# measured on the acquired real corpus: whole-document 8-gram Jaccard between two
# long works is ~0.0005, so segment-level containment is the usable signal
SEGMENT_REUSE_THRESHOLD = 0.02
SEGMENT_REUSE_STRONG = 0.15''', 1)

text = text.replace('''                evidence_json=[{"kind": "text_overlap", "value": round(overlap, 4)},
                                       {"kind": "citation_marker", "value": cites},
                                       {"kind": "shared_rare_error", "value": shared_errors[:5]},
                                       {"kind": "method", "value": "shingle_jaccard_v1"}]), relation_id):''',
'''                    evidence_json=[{"kind": "text_overlap", "value": round(overlap, 4)},
                                   {"kind": "segment_reuse", "value": reuse["containment"],
                                    "matched_units": reuse["matched_units"],
                                    "later_units": reuse["later_units"],
                                    "direction": reuse_direction,
                                    "examples": reuse["examples"]},
                                   {"kind": "citation_marker", "value": cites},
                                   {"kind": "shared_rare_error", "value": shared_errors[:5]},
                                   {"kind": "method", "value": "shingle_jaccard+segment_containment_v2"}]),
                    relation_id):''', 1)

path.write_text(text, encoding="utf-8", newline="")
ast.parse(text)
print("genealogy: segment-level reuse detection added")

# --- corpus: add a genuine cross-edition witness
runner = Path("D:/Project/历史知识库/hcis/scripts/fetch_real_corpus.py")
rtext = runner.read_text(encoding="utf-8")
if "明史 (四庫全書本)/卷001" not in rtext:
    rtext = rtext.replace('''    ("明史/卷77", "Ming Shi juan 77 (Shihuo zhi I)", "structured_source_text"),''',
'''    ("明史/卷77", "Ming Shi juan 77 (Shihuo zhi I)", "structured_source_text"),
    # same work, different edition lineage: the real cross-version witness for
    # textual-variant and genealogy detection
    ("明史 (四庫全書本)/卷077", "Ming Shi (Siku Quanshu edition) juan 77", "narrative_edition"),''')
runner.write_text(rtext, encoding="utf-8", newline="")
ast.parse(rtext)
print("fetcher: cross-edition witness queued")
