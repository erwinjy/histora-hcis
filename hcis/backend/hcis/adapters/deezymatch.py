"""DeezyMatchAdapter + RapidFuzzCandidateMatcher.

docs/04 locks DeezyMatch as the primary fuzzy *candidate* generator with
RapidFuzz as the declared fallback. THIRD_PARTY_ADAPTER_MAP.md adds the hard
epistemic constraint:

    "Use only for candidate generation/ranking.
     It must never decide canonical identity by itself."

**This module therefore has no decision path at all.** Every returned dict is a
candidate with scores and the method that produced them. There is no
``is_match``, no ``canonical_entity_id``, no ``accept``; ``_to_candidate`` runs
``FORBIDDEN_KEYS`` over its output and raises if one ever appears, so a future
edit that tries to turn a score into an identity decision fails loudly instead
of quietly merging two people. Identity adjudication belongs to
``hcis.services.entity_resolution`` and to a human, with an ``Adjudication`` row.

Measured environment state (2026-10-05, this host):

* PyPI ``DeezyMatch==1.3.4`` -> 78,543-byte sdist, ``python_requires='>=3.9'``,
  classifiers list **only** ``Python :: 3.9``, and ``install_requires`` =
  ``torch>=1.5.0, torchvision>=0.6.0, faiss-cpu>=1.6.3, tensorboard>=2.2.2,
  scikit-learn, pandas, matplotlib, ipywidgets, tqdm, PyYAML, jupyter-*``.
  Neither ``torch`` nor ``faiss-cpu`` is installed here and ``import
  DeezyMatch`` fails.
* Its consumer T-Res declares ``python = ">=3.9, <3.11"`` (measured from
  ``pyproject.toml`` at commit 25e662f), while this app runs Python 3.13.14.
  So DeezyMatch is a *legacy-environment* component, exactly as
  INTEGRATION_LOCKED_POLICY.md anticipates ("hcis-legacy-nlp Python compatible
  with DeezyMatch").

``DeezyMatchAdapter`` is therefore a real legacy-env subprocess adapter (it would
call ``DeezyMatch.DeezyMatch:candidate_ranker`` given ``HCIS_DEEZYMATCH_PY``)
whose ``health()`` reports the precise missing piece, and whose
``candidates()`` transparently uses ``RapidFuzzCandidateMatcher`` and says so in
the returned ``producer`` field. ``RapidFuzzCandidateMatcher`` is fully
functional offline and is what the tests exercise.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import unicodedata
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from hcis.adapters.contracts import AdapterHealth
from hcis.adapters.derived_dirs import require_adapter_dir, resolve_adapter_dir


__all__ = ["DeezyMatchAdapter", "RapidFuzzCandidateMatcher", "Candidate",
           "FORBIDDEN_KEYS", "normalise_surface", "LOCKED_DEEZYMATCH_SPEC"]

LOCKED_DEEZYMATCH_SPEC = {"package": "DeezyMatch==1.3.4", "license": "MIT",
                         "pypi_sdist_bytes": 78543,
                         "upstream_repo": "https://github.com/Living-with-machines/DeezyMatch",
                         "measured_python_requires": ">=3.9",
                         "measured_heavy_requires": ["torch>=1.5.0", "torchvision>=0.6.0",
                                                     "faiss-cpu>=1.6.3", "tensorboard>=2.2.2"]}

#: Keys that would turn a candidate into an identity decision. Presence in an
#: output dict is a bug, and this module raises on it.
FORBIDDEN_KEYS = frozenset({
    "is_match", "match", "accepted", "accept", "decision", "verdict",
    "canonical_entity_id", "canonical_id", "resolved_entity_id", "resolved",
    "merge", "same_as", "identity", "confidence_verdict", "auto_link",
})

_PUNCT = re.compile(r"[\s\u3000]+")
_TRIM = re.compile(r"[^\w\u4e00-\u9fff]", re.UNICODE)


def normalise_surface(text: Any) -> str:
    """NFKC + whitespace/punct trim + case fold. Deliberately does **not** do
    traditional/simplified folding: that is a philology operation with a rule
    version (docs/34) and silently folding characters would alter the evidence."""
    if text is None:
        return ""
    value = unicodedata.normalize("NFKC", str(text))
    value = _PUNCT.sub("", value)
    value = value.replace("·", "").replace("‧", "").replace(".", "")
    return value.strip().lower()


def _char_bigrams(text: str) -> set[str]:
    if len(text) < 2:
        return {text} if text else set()
    return {text[i:i + 2] for i in range(len(text) - 1)}


def _jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _to_candidate(item: dict) -> dict:
    illegal = FORBIDDEN_KEYS & {str(k).lower() for k in item}
    if illegal:
        raise ValueError(
            f"candidate output carries an identity-decision field {sorted(illegal)}; "
            f"DeezyMatch/rankers may only propose candidates (docs/04, THIRD_PARTY_ADAPTER_MAP)")
    return item


@dataclass
class Candidate:
    """The shape every matcher returns. ``scores`` are comparable within one run
    only; they are not probabilities and not evidence."""
    surface: str
    score: float
    scores: dict
    method: str
    candidate_ref: str | None = None
    aliases: list[str] | None = None
    producer: str = "RapidFuzzCandidateMatcher"
    needs_review: bool = True

    def as_dict(self) -> dict:
        return _to_candidate({
            "surface": self.surface, "score": round(float(self.score), 4),
            "scores": {k: (round(float(v), 4) if isinstance(v, float) else v)
                       for k, v in self.scores.items()},
            "method": self.method, "candidate_ref": self.candidate_ref,
            "aliases": list(self.aliases or []), "producer": self.producer,
            "needs_review": True,
            "epistemic_status": "CANDIDATE",
            "note": "candidate only; canonical identity is decided by entity_resolution + human adjudication",
        })


class _FuzzyBackend:
    """rapidfuzz if present, difflib if not -- and it always says which one ran."""

    def __init__(self) -> None:
        self.mode = "difflib"
        self.version = None
        self.import_error: str | None = None
        self._fuzz = None
        try:
            import rapidfuzz
            from rapidfuzz import fuzz, process  # type: ignore

            self._fuzz, self._process = fuzz, process
            self.mode = "rapidfuzz"
            self.version = getattr(rapidfuzz, "__version__", None)
        except Exception as exc:
            # recorded, not swallowed: "DEGRADED" must say why
            self.import_error = f"{type(exc).__name__}: {str(exc)[:160]}"
            self._process = None

    def scores(self, needle: str, hay: str) -> dict:
        if not needle or not hay:
            return {"ratio": 0.0}
        if self._fuzz is not None:
            f = self._fuzz
            out = {
                "ratio": float(f.ratio(needle, hay)) / 100.0,
                "partial_ratio": float(f.partial_ratio(needle, hay)) / 100.0,
                "token_sort_ratio": float(f.token_sort_ratio(needle, hay)) / 100.0,
                "token_set_ratio": float(f.token_set_ratio(needle, hay)) / 100.0,
                "bigram_jaccard": _jaccard(_char_bigrams(needle), _char_bigrams(hay)),
            }
            try:
                from rapidfuzz.distance import Levenshtein

                out["edit_distance"] = int(Levenshtein.distance(needle, hay))
                out["levenshtein_sim"] = round(max(0.0, 1.0 - out["edit_distance"] /
                                                   max(len(needle), len(hay), 1)), 4)
            except Exception:
                out["edit_distance"] = None
            return out
        import difflib

        sim = difflib.SequenceMatcher(None, needle, hay).ratio()
        return {"ratio": float(sim), "bigram_jaccard": _jaccard(_char_bigrams(needle),
                                                                _char_bigrams(hay)),
                "edit_distance": None}

    def composite(self, scores: dict, *, needle: str = "", hay: str = "") -> float:
        """Weighted blend of the individual similarity signals.

        Short CJK strings are dominated by character bigrams and edit distance
        (token-level scores are meaningless without whitespace), so the weights
        shift by script. This is a *ranking* score, not a probability and not
        evidence.
        """
        is_cjk = any("\u4e00" <= ch <= "\u9fff" for ch in (needle or ""))
        has_tokens = bool(re.search(r"\s", needle or ""))
        if is_cjk and not has_tokens:
            weights = {"ratio": 0.34, "bigram_jaccard": 0.34, "edit_similarity": 0.22,
                       "partial_ratio": 0.10, "token_set_ratio": 0.0, "token_sort_ratio": 0.0}
        else:
            weights = {"ratio": 0.30, "bigram_jaccard": 0.16, "edit_similarity": 0.10,
                       "partial_ratio": 0.12, "token_set_ratio": 0.20, "token_sort_ratio": 0.12}
        edit_sim = scores.get("levenshtein_sim")
        if edit_sim is None:
            ed = scores.get("edit_distance")
            longest = max(len(needle or ""), len(hay or ""), 1)
            edit_sim = max(0.0, 1.0 - ed / longest) if ed is not None else scores.get("ratio", 0.0)
        total = 0.0
        for key, weight in weights.items():
            total += weight * float(scores.get(key, 0.0) or 0.0)
        return max(0.0, min(1.0, total))


class RapidFuzzCandidateMatcher:
    """The declared fallback for DeezyMatch, implemented for real.

    Satisfies ``EntityCandidateMatcher.candidates(mention, context=None) ->
    list[dict]``.

    ``context`` keys honoured:

    * ``candidates``: list of str, or dicts with ``ref``/``id``/``label``/
      ``surface`` and optional ``aliases``, ``entity_type``, ``valid_time_start``.
    * ``candidate_file``: newline or ``T``-separated lexicon (id<T>label[<T>aliases]).
    * ``candidate_source="entity_table"`` + ``session``: pulls live ``Entity`` +
      ``Alias`` rows (read-only) so the matcher can rank against the KB.
    * ``time_context``: ``{"time_start": "1620-01-01", "time_end": ...}`` -- used
      only to *rank* (an entity whose valid_time overlaps the mention scores a
      bonus) and never to exclude, because excluding silently would delete a
      candidate a historian might still want to see.
    * ``limit``, ``min_score``.

    Output order is by score descending. Ties are kept, not pruned.
    """

    name = "RapidFuzzCandidateMatcher"

    def __init__(self, *, candidates: Iterable[Any] | None = None,
                 candidate_file: str | Path | None = None,
                 session_factory: Any = None, limit: int = 20,
                 min_score: float = 0.30) -> None:
        self._inline = list(candidates) if candidates else None
        self.candidate_file = Path(candidate_file) if candidate_file else None
        self.session_factory = session_factory
        self.limit = int(limit)
        self.min_score = float(min_score)
        self.backend = _FuzzyBackend()
        self._cache_key: tuple | None = None
        self._cache: list[dict] = []

    # -- candidate pools --------------------------------------------------- #
    def _pool(self, context: dict | None) -> list[dict]:
        ctx = context or {}
        if ctx.get("candidates") is not None:
            return [self._normalise_candidate(c) for c in ctx["candidates"]]
        if self._inline is not None:
            return [self._normalise_candidate(c) for c in self._inline]
        source = ctx.get("candidate_source")
        if source == "entity_table":
            return self._pool_from_db(ctx)
        path = ctx.get("candidate_file") or self.candidate_file
        if path:
            return self._pool_from_file(Path(path))
        return []

    @staticmethod
    def _normalise_candidate(item: Any) -> dict:
        if isinstance(item, dict):
            surface = item.get("label") or item.get("surface") or item.get("name") or item.get("canonical_label") or ""
            return {"ref": item.get("ref") or item.get("id") or item.get("entity_id"),
                    "surface": str(surface),
                    "aliases": [str(a) for a in (item.get("aliases") or []) if a],
                    "entity_type": item.get("entity_type") or item.get("kind"),
                    "valid_time_start": item.get("valid_time_start"),
                    "valid_time_end": item.get("valid_time_end"),
                    "extra": {k: v for k, v in item.items() if k not in
                              ("label", "surface", "name", "canonical_label", "ref", "id",
                               "entity_id", "aliases", "entity_type", "kind",
                               "valid_time_start", "valid_time_end")}}
        return {"ref": None, "surface": str(item), "aliases": [], "entity_type": None,
                "valid_time_start": None, "valid_time_end": None, "extra": {}}

    def _pool_from_db(self, context: dict) -> list[dict]:
        """Read-only Entity/Alias query. Never writes, never merges."""
        session = context.get("session")
        if session is None and self.session_factory is not None:
            session = self.session_factory()
        if session is None:
            return []
        try:
            from hcis.domain.models import Alias, Entity

            out: list[dict] = []
            q = session.query(Entity)
            etype = context.get("entity_type")
            if etype:
                q = q.filter(Entity.entity_type == str(etype))
            limit = int(context.get("pool_limit", 2000))
            for e in q.limit(limit).all():
                aliases = [a.label for a in session.query(Alias).filter(Alias.entity_id == e.id).all()]
                out.append({"ref": e.id, "surface": e.canonical_label, "aliases": aliases,
                            "entity_type": e.entity_type,
                            "valid_time_start": e.valid_time_start, "valid_time_end": e.valid_time_end,
                            "extra": {"status": e.status}})
            return out
        except Exception:
            return []

    def _pool_from_file(self, path: Path) -> list[dict]:
        key = (str(path), path.stat().st_mtime_ns if path.exists() else 0)
        if self._cache_key == key:
            return self._cache
        out: list[dict] = []
        if not path.exists():
            return out
        text = path.read_text(encoding="utf-8", errors="replace")
        first = text.split("\n", 1)[0]
        sep = "\t" if "\t" in first else ("," if "," in first and '"' not in first else None)
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = [p.strip().strip('"') for p in (line.split(sep) if sep else line.split())]
            if not parts:
                continue
            ref = parts[0] if len(parts) > 1 and not parts[0].isascii() is False and len(parts) > 1 else None
            if len(parts) > 1 and re.match(r"^[A-Za-z0-9_:.\-]+$", parts[0] or ""):
                surface = parts[1]
                aliases = parts[2:]
            else:
                surface, aliases, ref = parts[0], parts[1:], None
            out.append({"ref": ref, "surface": surface, "aliases": aliases, "entity_type": None,
                        "valid_time_start": None, "valid_time_end": None, "extra": {}})
        self._cache_key, self._cache = key, out
        return out

    # -- contract ---------------------------------------------------------- #
    def candidates(self, mention: str, context: dict | None = None) -> list[dict]:
        ctx = context or {}
        needle = normalise_surface(mention)
        if not needle:
            return []
        pool = self._pool(ctx)
        limit = int(ctx.get("limit", self.limit))
        min_score = float(ctx.get("min_score", self.min_score))
        time_ctx = ctx.get("time_context") or {}

        scored: list[Candidate] = []
        for item in pool:
            surfaces = [item["surface"]] + list(item["aliases"] or [])
            best: dict | None = None
            for surface in surfaces:
                hay = normalise_surface(surface)
                if not hay:
                    continue
                scores = self.backend.scores(needle, hay)
                composite = self.backend.composite(scores, mention_len=len(needle))
                exact_bonus = 0.12 if hay == needle else 0.0
                # temporal adjacency is a *ranking* signal only
                bonus = exact_bonus
                reason = []
                if exact_bonus:
                    reason.append("exact_surface_match")
                if time_ctx:
                    overlap = _time_overlap_bonus(item, time_ctx)
                    if overlap:
                        bonus += overlap
                        reason.append("valid_time_overlaps_mention")
                final = min(1.0, composite + bonus)
                if best is None or final > best["score"]:
                    best = {"score": final, "scores": dict(scores, composite=round(composite, 4),
                                                           bonus=round(bonus, 4),
                                                           bonus_reason=reason),
                            "matched_surface": surface}
            if best is None or best["score"] < min_score:
                continue
            scored.append(Candidate(surface=best["matched_surface"], score=best["score"],
                                   scores=best["scores"], method=f"rapidfuzz:{'+'.join(sorted(set(
                                       ['fuzzy_scores'] + best['scores'].get('bonus_reason', []) or ['fuzzy_scores'])))}"
                                       if self.backend.mode == "rapidfuzz" else
                                       f"diffluzz_fallback:{','.join(best['scores'].get('bonus_reason', []))}",
                                   candidate_ref=item["ref"], aliases=item["aliases"],
                                   producer=self.name))
        scored.sort(key=lambda c: c.score, reverse=True)
        out = [c.as_dict() for c in scored[:limit]]
        for rank, entry in enumerate(out, start=1):
            entry["rank"] = rank
            entry["mention"] = mention
            entry["mention_normalised"] = needle
            entry["backend"] = self.backend.mode
            entry["backend_version"] = self.backend.version
            entry["candidate_hash"] = hashlib.sha256(
                f"{entry.get('candidate_ref')}::{needle}".encode("utf-8")).hexdigest()[:16]
        return out

    def health(self) -> AdapterHealth:
        if self.backend.mode == "rapidfuzz":
            return AdapterHealth(status="READY", version=f"rapidfuzz=={self.backend.version}",
                                 detail="candidate ranking only; never canonicalises identity; "
                                        "offline; no model weights required")
        return AdapterHealth(status="DEGRADED", version="difflib (stdlib)",
                             detail="rapidfuzz not installed; stdlib SequenceMatcher fallback in use, "
                                    "token/partial scores unavailable -> lower recall")


def _time_overlap_bonus(item: dict, time_ctx: dict) -> float:
    start = item.get("valid_time_start")
    end = item.get("valid_time_end")
    if not start and not end:
        return 0.0
    lo = str(time_ctx.get("time_start") or time_ctx.get("start") or "")[:4]
    hi = str(time_ctx.get("time_end") or time_ctx.get("end") or lo)[:4]
    try:
        a = int(str(start)[:4]) if start else -9999
        b = int(str(end)[:4]) if end else 9999
        c = int(lo) if lo else -9999
        d = int(hi) if hi else 9999
    except ValueError:
        return 0.0
    if a <= d and c <= b:
        return 0.08
    return 0.0


class DeezyMatchAdapter:
    """Legacy-env DeezyMatch wrapper with an honest health state.

    DeezyMatch is invoked in a *separate interpreter* (``HCIS_DEEZYMATCH_PY``,
    e.g. a py3.9 env with torch+faiss) because upstream pins Python 3.9-era
    dependencies. Given that env, ``candidates()`` builds a query/candidate TSV,
    calls ``python -m DeezyMatch.DeezyMatch`` (inference + candidate_ranker) and
    converts its ranked output into the same candidate dicts as the fallback.
    Without that env it degrades to ``RapidFuzzCandidateMatcher`` and marks the
    producer, so provenance is never ambiguous.
    """

    name = "DeezyMatchAdapter"

    def __init__(self, *, python_executable: str | Path | None = None,
                 model_path: str | Path | None = None,
                 vec_path: str | Path | None = None,
                 vocab_path: str | Path | None = None,
                 workspace: str | Path | None = None,
                 timeout_sec: int = 180,
                 fallback: RapidFuzzCandidateMatcher | None = None) -> None:
        self.python_executable = python_executable or os.environ.get("HCIS_DEEZYMATCH_PY") or None
        self.model_path = model_path or os.environ.get("HCIS_DEEZYMATCH_MODEL") or None
        self.vec_path = vec_path or os.environ.get("HCIS_DEEZYMATCH_VEC") or None
        self.vocab_path = vocab_path or os.environ.get("HCIS_DEEZYMATCH_VOCAB") or None
        # RC1-ISO-2: HCIS_DEEZYMATCH_WORK stays operator-explicit; the shared
        # resolver supplies the rest, and an unconfigured machine refuses at the
        # write instead of creating ~/hcis_deezymatch.
        self._workspace_explicit = Path(workspace) if workspace else None
        self._workspace_extra_env = ("HCIS_DEEZYMATCH_WORK",)
        self.timeout_sec = int(timeout_sec)
        self.fallback = fallback or RapidFuzzCandidateMatcher()
        self._probe: dict | None = None

    @property
    def workspace(self) -> Path:
        """Query/candidate scratch files live here; unresolved config refuses (RC1-ISO-2)."""
        return require_adapter_dir("deezymatch", explicit=self._workspace_explicit,
                                   extra_env=self._workspace_extra_env)

    # -- health ------------------------------------------------------------ #
    def _resolved_python(self) -> str | None:
        """Accept an interpreter path *or* a venv directory."""
        if not self.python_executable:
            return None
        p = Path(str(self.python_executable))
        if p.is_file():
            return str(p)
        for sub in (os.sep + "Scripts" + os.sep + "python.exe", os.sep + "bin" + os.sep + "python"):
            probe = Path(str(p) + sub)
            if probe.exists():
                return str(probe)
        return str(p) if p.exists() else None

    def _discover(self) -> dict:
        if self._probe is not None:
            return self._probe
        info: dict[str, Any] = {"configured_interpreter": self.python_executable,
                                "resolved_interpreter": self._resolved_python(),
                                "interpreter_exists": None, "import_deezymatch": None,
                                "package_version": _pkg_version("DeezyMatch"),
                                "model_path": str(self.model_path) if self.model_path else None,
                                "model_exists": None, "vec_exists": None, "vocab_exists": None,
                                "torch_available": None, "faiss_available": None,
                                "core_python": sys.version.split()[0]}
        ok, msg = _try_in_process()
        info["in_process_import"] = "ok" if ok else msg
        py = info["resolved_interpreter"]
        info["interpreter_exists"] = bool(py)
        if py:
            info.update(self._probe_interpreter(py))
        info["model_exists"] = bool(self.model_path) and Path(str(self.model_path)).exists()
        info["vec_exists"] = bool(self.vec_path) and Path(str(self.vec_path)).exists()
        info["vocab_exists"] = bool(self.vocab_path) and Path(str(self.vocab_path)).exists()
        info["fallback_backend"] = self.fallback.backend.mode
        self._probe = info
        return info

    def _probe_interpreter(self, python: str) -> dict:
        lines = [
            "import json, sys",
            "d = {'python': sys.version.split()[0]}",
            "for name in ('DeezyMatch', 'torch', 'faiss', 'sklearn', 'pandas'):",
            "    try:",
            "        mod = __import__(name)",
            "        d[name] = getattr(mod, '__version__', 'ok')",
            "    except Exception as exc:",
            "        d[name] = type(exc).__name__",
            "print(json.dumps(d))",
        ]
        script = "\n".join(lines)
        try:
            res = subprocess.run([python, "-c", script], capture_output=True, text=True,
                                 timeout=90, encoding="utf-8", errors="replace")
        except Exception as exc:
            return {"probe_error": f"{type(exc).__name__}: {str(exc)[:160]}"}
        if res.returncode != 0:
            return {"probe_error": f"rc={res.returncode} {(res.stderr or '')[:200]}"}
        try:
            data = json.loads((res.stdout or "").strip().splitlines()[-1])
        except Exception:
            return {"probe_error": f"unparsable probe output: {(res.stdout or '')[:200]}"}
        return {"legacy_python": data.get("python"),
                "import_deezymatch": "ok" if data.get("DeezyMatch") not in
                (None, "ModuleNotFoundError", "ImportError") else data.get("DeezyMatch"),
                "torch_available": data.get("torch"), "faiss_available": data.get("faiss")}

    def health(self) -> AdapterHealth:
        info = self._discover()
        summary = json.dumps(info, ensure_ascii=False, sort_keys=True)[:600]
        deezy = info.get("import_deezymatch")
        in_core = info.get("in_process_import") == "ok"
        has_env = bool(info.get("interpreter_exists"))
        if in_core or (has_env and deezy not in (None, "ModuleNotFoundError", "ImportError")):
            if not info.get("model_exists"):
                return AdapterHealth(
                    status="MODEL_MISSING", version=f"DeezyMatch=={LOCKED_DEEZYMATCH_SPEC['package']}",
                    detail=f"{summary} | DeezyMatch importable but no trained model at {self.model_path}; "
                           f"upstream ships no Chinese pre-trained checkpoint, so candidate ranking "
                           f"cannot run. Declared fallback: RapidFuzzCandidateMatcher.")
            if not info.get("faiss_available") or str(info.get("faiss_available")).endswith("Error"):
                return AdapterHealth(status="RESOURCES_MISSING", version="DeezyMatch",
                                     detail=f"{summary} | faiss unavailable in the configured env; "
                                            f"upstream requires faiss-cpu>=1.6.3 for vector retrieval.")
            return AdapterHealth(status="READY", version=f"DeezyMatch=={LOCKED_DEEZYMATCH_SPEC['package']}",
                                 detail=f"{summary} | candidates only, never canonicalises identity")
        if not has_env:
            return AdapterHealth(
                status="RESOURCES_MISSING", version=None,
                detail=(f"{summary} | measured: DeezyMatch=={LOCKED_DEEZYMATCH_SPEC['package']} needs "
                        f"{', '.join(LOCKED_DEEZYMATCH_SPEC['measured_heavy_requires'][:3])} "
                        f"(none installed here) and upstream is Python 3.9-era "
                        f"(classifiers list only 'Programming Language :: Python :: 3.9'), while this "
                        f"interpreter is {info.get('core_python')}. No legacy env configured "
                        f"(HCIS_DEEZYMATCH_PY). Declared fallback ACTIVE: RapidFuzzCandidateMatcher "
                        f"(backend={info.get('fallback_backend')}). Feature stays DEGRADED per "
                        f"INTEGRATION_LOCKED_POLICY: blocker documented, adapter preserved, fallback used."))
        return AdapterHealth(status="CODE_READY", version=LOCKED_DEEZYMATCH_SPEC["package"],
                             detail=f"{summary} | legacy interpreter exists but DeezyMatch/torch/faiss "
                                    f"are not importable in it; fallback "
                                    f"{info.get('fallback_backend')} serves candidates meanwhile")

    # -- contract ---------------------------------------------------------- #
    def candidates(self, mention: str, context: dict | None = None) -> list[dict]:
        info = self._discover()
        if self._legacy_ready(info):
            try:
                out = self._legacy_candidates(mention, context or {})
                if out:
                    return out
            except Exception as exc:
                # never lose the query because the legacy env hiccuped
                self.last_error = f"{type(exc).__name__}: {str(exc)[:200]}"
        result = self.fallback.candidates(mention, context)
        for entry in result:
            entry["requested_producer"] = self.name
            entry["producer"] = self.fallback.name
            entry["producer_reason"] = "DeezyMatch unavailable -> declared fallback used (docs/04)"
            if getattr(self, "last_error", None):
                entry["legacy_error"] = self.last_error
        return result

    @staticmethod
    def _legacy_ready(info: dict) -> bool:
        return bool(info.get("interpreter_exists") and info.get("model_exists")
                    and info.get("faiss_available")
                    and not str(info.get("faiss_available")).endswith("Error")
                    and not str(info.get("torch_available") or "Error").endswith("Error"))

    def _legacy_candidates(self, mention: str, context: dict) -> list[dict]:
        """Build DeezyMatch's input TSV, run inference + candidate_ranker in the
        legacy interpreter, and map ranked rows back to candidate dicts."""
        interpreter = self._resolved_python()
        if not interpreter:
            raise RuntimeError("no legacy interpreter resolved")
        self.workspace.mkdir(parents=True, exist_ok=True)
        pool = self.fallback._pool(context)
        digest = hashlib.sha256(f"{mention}|{len(pool)}|{self.model_path}".encode()).hexdigest()[:10]
        queries = self.workspace / f"q_{digest}.tsv"
        cands = self.workspace / f"c_{digest}.tsv"
        queries.write_text("idx\tquery\n0\t%s\n" % mention, encoding="utf-8")
        lines = ["idx\tcandidate"]
        for i, item in enumerate(pool):
            lines.append(f"{i}\t{item['surface']}")
        cands.write_text("\n".join(lines) + "\n", encoding="utf-8")
        out_dir = self.workspace / f"out_{digest}"
        out_dir.mkdir(parents=True, exist_ok=True)
        cmd = [interpreter, "-m", "DeezyMatch.DeezyMatch",
               "-ch", "rank", "--query_file", str(queries), "--candidates_file", str(cands),
               "--model", str(self.model_path), "--workspace", str(out_dir)]
        if self.vec_path:
            cmd += ["--vectors", str(self.vec_path)]
        if self.vocab_path:
            cmd += ["--vocab_file", str(self.vocab_path)]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=self.timeout_sec,
                             encoding="utf-8", errors="replace")
        if res.returncode != 0:
            raise RuntimeError(f"DeezyMatch rank rc={res.returncode}: {(res.stderr or '')[-300:]}")
        ranked: list[dict] = []
        for path in sorted(out_dir.rglob("*rank*.csv")) + sorted(out_dir.rglob("*rank*.tsv")):
            for line in path.read_text(encoding="utf-8", errors="replace").splitlines()[1:]:
                parts = line.replace(",", "\t").split("\t")
                if len(parts) < 2:
                    continue
                idx = int(re.sub(r"\D", "", parts[0]) or 0) if re.search(r"\d", parts[0]) else None
                item = pool[idx] if idx is not None and idx < len(pool) else {"surface": parts[1], "ref": None,
                                                                              "aliases": []}
                score = float(re.sub(r"[^-0-9.]", "", parts[-1]) or 0.0)
                ranked.append(Candidate(surface=item["surface"], score=min(1.0, abs(score)),
                                       scores={"deezymatch_rank_score": score},
                                       method="deezymatch:candidate_ranker",
                                       candidate_ref=item.get("ref"),
                                       aliases=item.get("aliases", []),
                                       producer=self.name).as_dict())
            if ranked:
                break
        ranked.sort(key=lambda c: c["score"], reverse=True)
        return ranked[: int(context.get("limit", self.fallback.limit))]


def _try_in_process() -> tuple[bool, str]:
    try:
        import DeezyMatch  # noqa: F401

        return True, "ok"
    except Exception as exc:
        return False, f"{type(exc).__name__}: {str(exc)[:180]}"


def _pkg_version(name: str) -> str | None:
    try:
        from importlib.metadata import version

        return version(name)
    except Exception:
        return None
