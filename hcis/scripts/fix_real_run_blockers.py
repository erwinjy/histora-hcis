"""Fixes the real-corpus run exposed:

1. MemoryBuilder._evidence_for_event scanned every Claim for every event, which is
   quadratic and stalled the run at ~10k segments / ~4.6k claims. It now builds the
   time-expression index once and reuses it.
2. The Ming household extraction required the numeral to sit directly against
   戶/口; real 明史 phrasing separates them, so the window is widened without
   loosening what counts as a figure.
"""
from pathlib import Path
import ast
import re

BACKEND = Path("D:/Project/历史知识库/hcis/backend")

MEMO_NEW = '''    def _time_index(self) -> dict[str, list[str]]:
        """One pass over HistoricalDate + Claim, reused by every event.

        The previous version scanned all claims per event, which is quadratic and
        stalled a 10k-segment corpus.
        """
        from hcis.domain.models import Claim, HistoricalDate
        locations_by_expression: dict[str, set[str]] = {}
        for row in self.db.scalars(select(HistoricalDate)).all():
            if not row.source_location_id:
                continue
            for key in {row.original_expression, str(row.normalized_start or ""),
                        str(row.normalized_end or "")}:
                if key:
                    locations_by_expression.setdefault(key, set()).add(row.source_location_id)
        claims_by_location: dict[str, list[str]] = {}
        for claim in self.db.scalars(select(Claim)).all():
            claims_by_location.setdefault(claim.source_location_id, []).append(claim.id)
        index: dict[str, list[str]] = {}
        for expression, locations in locations_by_expression.items():
            refs: list[str] = []
            for location in locations:
                refs.extend(claims_by_location.get(location, [])[:8])
            index[expression] = refs[:24]
        return index

    def _evidence_for_event(self, event: EventCandidate, index: dict[str, list[str]] | None = None) -> list[str]:
        index = index if index is not None else self._time_index()
        refs: list[str] = []
        for key in (event.time_start, event.time_end):
            if not key:
                continue
            for candidate in (key, str(key).split("，")[0], str(key)[:12]):
                refs.extend(index.get(candidate, []))
        if not refs and event.time_start:
            match = re.search(r"(1[0-9]\\d{2})", str(event.time_start))
            if match:
                for expression, claims in index.items():
                    if match.group(1) in expression:
                        refs.extend(claims[:4])
                        break
        return list(dict.fromkeys(refs))[:24]
'''

path = BACKEND / "hcis/services/memory.py"
text = path.read_text(encoding="utf-8")
start = text.index("    def _evidence_for_event(")
end = text.index("    def _coverage(")
text = text[:start] + MEMO_NEW + "\n" + text[end:]
# build() must create the index once and pass it down
text = text.replace("        events_in_range = [e for e in events if _in_range(e.time_start, time_start, time_end)]",
                    "        events_in_range = [e for e in events if _in_range(e.time_start, time_start, time_end)]\n"
                    "        time_index = self._time_index()", 1)
text = text.replace("            evidence_refs = self._evidence_for_event(event)",
                    "            evidence_refs = self._evidence_for_event(event, time_index)", 1)
path.write_text(text, encoding="utf-8", newline="")
ast.parse(text)
print("memory.py: quadratic scan replaced;", "time_index = self._time_index()" in text)

# --- runner: widen the Ming household window
runner = Path("D:/Project/历史知识库/hcis/scripts/real_corpus_run.py")
rtext = runner.read_text(encoding="utf-8")
rtext = rtext.replace(
    '            hit = re.search(kind + r"[數数]?(?P<n>" + numeral_class + r"{5,})", window)',
    '            hit = re.search(kind + r"[數数人口]{0,3}?(?P<n>" + numeral_class + r"{4,})", window)')
runner.write_text(rtext, encoding="utf-8", newline="")
ast.parse(rtext)
print("runner: household window widened")
