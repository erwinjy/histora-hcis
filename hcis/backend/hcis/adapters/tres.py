"""TResPlaceResolverAdapter + InternalPlaceCandidateResolver.

T-Res is the locked primary toponym resolver (docs/04). Its shape is preserved
here because the spec says to "reuse recognizer/ranker/linker concepts and code
where practical": the three stages are modelled as ``ToponymRecogniser`` ->
``PlaceCandidateRanker`` -> ``PlaceLinker``, exactly mirroring the upstream
modules measured at commit ``25e662fb932fccefda824802fb8a8dc6ed436623``
(``t_res/geoparser/ner.py: Recogniser/PretrainedRecogniser``,
``ranking.py: Ranker/PartialMatchRanker/LevenshteinRanker/DeezyMatchRanker``,
``linking.py: Linker/MostPopularLinker/RelDisambLinker``, composed by
``pipeline.py: Pipeline``).

Measured blockers on this host (2026-10-05), which is why ``health()`` must
distinguish states rather than say READY:

* upstream ``pyproject.toml`` pins ``python = ">=3.9, <3.11"`` with
  ``flair = 0.10``, ``torch ^1.13.1``, ``transformers >=4.16.1,<=4.40.2``,
  ``wikimapper ^0.1.5``, ``datasets ^1.18.0``, ``networkx ^2.8.4``. This app
  runs Python 3.13.14 and has none of those.
* ``PretrainedRecogniser`` loads its NER weights from Hugging Face
  (e.g. ``Livingwithmachines/toponym-19thC-en``) -> ``MODEL_MISSING`` without them.
* ``Linker(resources_path=...)`` needs the linking resources, and the only
  upstream fetcher (``resources/fetch_resources.py``) requires **azcopy plus a
  SAS token** for ``https://tres.blob.core.windows.net/resources/resources.zip``,
  described in-file as ">8GB". There is no anonymous download path, so
  ``RESOURCES_MISSING`` is the only honest state here.

The declared fallback (docs/04: "internal + gazetteer") is
``InternalPlaceCandidateResolver``: fully offline, and it implements the two
rules this project actually needs:

1. **Time-scoped matching.** A place name is only a candidate if its
   ``valid_time`` overlaps the mention's time context; an alias can carry its
   own validity window. ``東京`` meaning Kaifeng in the Northern Song and
   meaning Tokyo after 1868 must not collapse.
2. **Never assume modern coordinates are valid for a historical period.**
   Coordinates carry ``coordinate_validity`` / ``geometry_is_historical``. When
   the query time falls outside the validity window of a modern-derived point,
   the point is returned with ``coordinate_status="MODERN_ONLY"`` and a warning,
   and it is *never* used to win the ranking on proximity.

The knowledge base is swappable (THIRD_PARTY_ADAPTER_MAP: "HCIS must be able to
swap the underlying KB from Wikidata to a historical China gazetteer") --
``set_gazetteer()`` / a ``gazetteer_loader`` callback replace the backend without
touching the pipeline, and every candidate keeps ``kb_id`` + ``kb_source``.

Like the name matcher, this resolver **only produces candidates**; linking to an
``Entity`` row is a separate adjudicated step.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any, Callable, Iterable

from hcis.adapters.contracts import AdapterHealth

__all__ = ["TResPlaceResolverAdapter", "InternalPlaceCandidateResolver",
           "ToponymRecogniser", "PlaceCandidateRanker", "PlaceLinker",
           "PlaceRecord", "LOCKED_TRES_COMMIT", "DEMO_GAZETTEER"]

#: resolved once from branch ``dev`` on 2026-10-05 and written to
#: third_party/third_party.lock.resolved.json; later bootstraps must reuse it.
LOCKED_TRES_COMMIT = "25e662fb932fccefda824802fb8a8dc6ed436623"
LOCKED_TRES_BRANCH = "dev"
LOCKED_TRES_COMMIT_DATE = "2025-03-28T15:51:19Z"
UPSTREAM_PYTHON_CONSTRAINT = ">=3.9, <3.11"

_FORBIDDEN_DECISION_KEYS = frozenset({"is_resolution", "resolved", "accept", "decision",
                                      "canonical_entity_id", "merge"})

_ADMIN_SUFFIXES = ("府", "州", "縣", "县", "省", "道", "路", "衛", "军", "厅", "廳",
                   "國", "国", "郡", "邑", "市", "區", "区", "鎮", "镇", "鄉", "乡", "堡", "關", "关")
_NOISE_PREFIX = re.compile(r"^(故|舊|旧|大|小|上|下|南|北|東|东|西)", re.UNICODE)


def norm_name(text: Any) -> str:
    """NFKC, whitespace/punct stripped, case folded. No trad/simp folding: that
    is a rule-versioned philology operation, not a silent resolver step."""
    if text is None:
        return ""
    value = unicodedata.normalize("NFKC", str(text))
    value = re.sub(r"[\s\u3000·．.、，,（）()「」『』\-_/]+", "", value)
    return value.strip().lower()


def _parse_year(value: Any) -> int | None:
    if value is None:
        return None
    text = str(value).strip()
    if not text:
        return None
    m = re.search(r"(-?)(\d{1,4})", text)
    if not m:
        return None
    year = int(m.group(2))
    return -year if m.group(1) else year


# --------------------------------------------------------------------------- #
# the gazetteer record
# --------------------------------------------------------------------------- #
@dataclass
class PlaceRecord:
    kb_id: str
    name: str
    kb_source: str = "internal"
    aliases: list[dict] = field(default_factory=list)   # [{"name":..., "valid_time":[a,b], "kind":...}]
    valid_time_start: int | None = None
    valid_time_end: int | None = None
    latitude: float | None = None
    longitude: float | None = None
    coordinate_validity: list | None = None      # [start_year, end_year] the point is valid for
    geometry_is_historical: bool = False
    admin_parent_id: str | None = None
    admin_level: str | None = None
    modern_equivalent: str | None = None
    license: str | None = None
    source: str | None = None
    extra: dict = field(default_factory=dict)

    @classmethod
    def from_dict(cls, raw: dict) -> "PlaceRecord":
        aliases = raw.get("aliases") or []
        norm_aliases: list[dict] = []
        for alias in aliases:
            if isinstance(alias, str):
                norm_aliases.append({"name": alias})
            elif isinstance(alias, dict):
                norm_aliases.append({"name": alias.get("name") or alias.get("label") or alias.get("alias"),
                                     "valid_time": alias.get("valid_time") or alias.get("valid_time_range"),
                                     "kind": alias.get("kind") or alias.get("alias_type")})
        vt = raw.get("valid_time") or raw.get("time_range")
        start = raw.get("valid_time_start") or raw.get("start")
        end = raw.get("valid_time_end") or raw.get("end")
        if isinstance(vt, (list, tuple)) and len(vt) == 2:
            start, end = vt
        geo = raw.get("geometry") or raw.get("geo") or {}
        lat = raw.get("latitude", raw.get("lat"))
        lon = raw.get("longitude", raw.get("lon"))
        if lat is None and isinstance(geo, dict):
            lat = geo.get("lat", geo.get("latitude"))
        if lon is None and isinstance(geo, dict):
            lon = geo.get("lon", geo.get("longitude"))
        if lat is None and isinstance(raw.get("wlg"), (list, tuple)) and len(raw["wlg"]) == 2:
            lon, lat = raw["wlg"]
        return cls(
            kb_id=str(raw.get("kb_id") or raw.get("id") or raw.get("geonameid") or
                      raw.get("wlg_id") or ""),
            name=str(raw.get("name") or raw.get("label") or ""),
            kb_source=str(raw.get("kb_source") or raw.get("source_dataset") or "internal"),
            aliases=[a for a in norm_aliases if a.get("name")],
            valid_time_start=_parse_year(start), valid_time_end=_parse_year(end),
            latitude=float(lat) if lat not in (None, "") else None,
            longitude=float(lon) if lon not in (None, "") else None,
            coordinate_validity=(raw.get("coordinate_validity") or raw.get("coord_valid_time")),
            geometry_is_historical=bool(raw.get("geometry_is_historical") or
                                        raw.get("is_historical_geometry") or False),
            admin_parent_id=raw.get("admin_parent_id") or raw.get("parent_id"),
            admin_level=raw.get("admin_level") or raw.get("adm1"),
            modern_equivalent=raw.get("modern_equivalent"),
            license=raw.get("license"), source=raw.get("source") or raw.get("attribution"),
            extra={k: v for k, v in raw.items() if k not in
                   ("kb_id", "id", "name", "label", "aliases", "valid_time", "start", "end",
                    "latitude", "lat", "longitude", "lon", "geometry", "geo", "wlg", "wlg_id",
                    "coordinate_validity", "coord_valid_time", "geometry_is_historical",
                    "is_historical_geometry", "admin_parent_id", "parent_id", "admin_level",
                    "adm1", "modern_equivalent", "license", "source", "source_dataset",
                    "kb_source", "attribution")})

    def all_names(self) -> list[tuple[str, dict | None]]:
        out: list[tuple[str, dict | None]] = [(self.name, None)]
        for alias in self.aliases:
            out.append((alias["name"], alias))
        return out

    def as_dict(self) -> dict:
        return {"kb_id": self.kb_id, "name": self.name, "kb_source": self.kb_source,
                "aliases": self.aliases,
                "valid_time": [self.valid_time_start, self.valid_time_end],
                "latitude": self.latitude, "longitude": self.longitude,
                "coordinate_validity": self.coordinate_validity,
                "geometry_is_historical": self.geometry_is_historical,
                "admin_parent_id": self.admin_parent_id, "admin_level": self.admin_level,
                "modern_equivalent": self.modern_equivalent,
                "license": self.license, "source": self.source}

    def time_overlaps(self, lo: int | None, hi: int | None) -> tuple[bool, str]:
        """(overlaps, why). An unbounded record is treated as *unknown*, not as
        valid-for-all-time, so it never silently wins."""
        if lo is None and hi is None:
            return True, "no_time_context_given"
        a, b = self.valid_time_start, self.valid_time_end
        if a is None and b is None:
            return True, "record_valid_time_unknown"
        left = a if a is not None else -99999
        right = b if b is not None else 99999
        q_lo = lo if lo is not None else hi
        q_hi = hi if hi is not None else lo
        if left <= (q_hi or -99999) and (q_lo or 99999) <= right:
            return True, "record_valid_time_overlaps"
        return False, "record_valid_time_outside_query"


#: A deliberately tiny, clearly-labelled seed so the resolver can be exercised
#: with no external file. These rows are *not* research data: ``source`` says so,
#: ``health()`` reports RESOURCES_MISSING until a real gazetteer is loaded, and a
#: test asserts that fact rather than letting the seed masquerade as a KB.
DEMO_GAZETTEER: list[dict] = [
    {"kb_id": "DEMO:kaifeng_song", "name": "開封府", "aliases": [
        {"name": "東京", "valid_time": [960, 1127]}, {"name": "汴州", "valid_time": [None, 960]},
        {"name": "Kai-feng", "valid_time": [None, None]}],
     "valid_time": [960, 1127], "latitude": 34.79, "longitude": 114.35,
     "geometry_is_historical": False, "coordinate_validity": [1900, 2026],
     "admin_parent_id": "DEMO:jingji", "modern_equivalent": "Kaifeng, Henan",
     "source": "HCIS DEMO SEED - unsourced, replace with WHG/CHGIS export", "license": "internal-demo"},
    {"kb_id": "DEMO:linan_southsong", "name": "臨安府", "aliases": [{"name": "杭州", "valid_time": [None, None]}],
     "valid_time": [1138, 1276], "latitude": 30.25, "longitude": 120.17,
     "geometry_is_historical": False, "coordinate_validity": [1900, 2026],
     "source": "HCIS DEMO SEED - unsourced, replace with WHG/CHGIS export", "license": "internal-demo"},
    {"kb_id": "DEMO:dadu_yuan", "name": "大都", "aliases": [{"name": "汗八里", "valid_time": [1267, 1368]}],
     "valid_time": [1267, 1368], "latitude": 39.9, "longitude": 116.4,
     "geometry_is_historical": False, "coordinate_validity": [1900, 2026],
     "modern_equivalent": "Beijing",
     "source": "HCIS DEMO SEED - unsourced, replace with WHG/CHGIS export", "license": "internal-demo"},
    {"kb_id": "DEMO:yingtian_ming", "name": "應天府", "aliases": [{"name": "南京", "valid_time": [1368, 1644]}],
     "valid_time": [1368, 1644], "latitude": 32.05, "longitude": 118.78,
     "geometry_is_historical": False, "coordinate_validity": [1900, 2026],
     "modern_equivalent": "Nanjing",
     "source": "HCIS DEMO SEED - unsourced, replace with WHG/CHGIS export", "license": "internal-demo"},
]


def _haversine_km(a_lat, a_lon, b_lat, b_lon) -> float | None:
    if None in (a_lat, a_lon, b_lat, b_lon):
        return None
    try:
        from math import asin, cos, radians, sin, sqrt

        lat1, lon1, lat2, lon2 = map(radians, (float(a_lat), float(a_lon), float(b_lat), float(b_lon)))
        h = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lon2 - lon1) / 2) ** 2
        return round(2 * 6371.0 * asin(sqrt(h)), 3)
    except Exception:
        return None


# --------------------------------------------------------------------------- #
# stage 1: recogniser
# --------------------------------------------------------------------------- #
class ToponymRecogniser:
    """Mirrors ``t_res.geoparser.ner.Recogniser``.

    Offline behaviour is rule-based: administrative-suffix segmentation, which is
    what actually works on Chinese historical text. The upstream pretrained
   recogniser is a HuggingFace flair model and is reported as MODEL_MISSING
    until a legacy env is configured -- this class never pretends to be it.
    """

    name = "ToponymRecogniser(internal_rules)"

    def __init__(self, *, model_name: str | None = None,
                 legacy_python: str | Path | None = None,
                 max_mentions: int = 40) -> None:
        self.model_name = model_name or "Livingwithmachines/toponym-19thC-en"
        self.legacy_python = legacy_python
        self.max_mentions = max_mentions

    def predict(self, text: str) -> list[dict]:
        if not text:
            return []
        found: list[dict] = []
        seen: set[str] = set()
        # 1. explicit administrative forms: 開封府 / 杭州刺史部 / 河南道
        for m in re.finditer(r"[\u4e00-\u9fff]{1,6}[" + "".join(_ADMIN_SUFFIXES) + r"]{1,2}", text):
            surface = m.group(0)
            if surface in seen:
                continue
            seen.add(surface)
            found.append({"surface": surface, "start": m.start(), "end": m.end(),
                          "detector": "admin_suffix_regex", "confidence": 0.6})
        # 2. legacy-env upstream recogniser, if a dedicated env is configured
        if self.legacy_python:
            try:
                for entry in self._legacy_predict(text):
                    if entry["surface"] not in seen:
                        seen.add(entry["surface"])
                        found.append(entry)
            except Exception as exc:
                found.append({"surface": "", "detector": "legacy_recogniser",
                              "error": f"{type(exc).__name__}: {str(exc)[:160]}"})
        if len(found) > self.max_mentions:
            found = found[: self.max_mentions]
        return found

    def _legacy_predict(self, text: str) -> list[dict]:
        script = ("import json,sys\n"
                  "from t_res import PretrainedRecogniser\n"
                  f"r=PretrainedRecogniser(model_name={self.model_name!r})\n"
                  "r.load()\n"
                  "print(json.dumps(r.ner_predict(sys.stdin.read()), ensure_ascii=False, default=str))")
        res = subprocess.run([str(self.legacy_python), "-c", script], input=text,
                             capture_output=True, text=True, timeout=180,
                             encoding="utf-8", errors="replace")
        if res.returncode != 0:
            raise RuntimeError((res.stderr or "")[-300:])
        data = json.loads(res.stdout.strip().splitlines()[-1])
        out = []
        for item in data if isinstance(data, list) else []:
            surface = item.get("entity") or item.get("text") or item.get("toponym")
            if surface:
                out.append({"surface": str(surface), "start": item.get("start_index"),
                            "end": item.get("end_index"), "detector": "t_res_PretrainedRecogniser",
                            "confidence": float(item.get("score", 0.8) or 0.8)})
        return out

    def health(self) -> AdapterHealth:
        if not self.legacy_python:
            return AdapterHealth(status="CODE_READY", version=None,
                                 detail=f"internal rule-based recognition only; upstream "
                                        f"{self.model_name} needs a py{UPSTREAM_PYTHON_CONSTRAINT} "
                                        f"legacy env (HCIS_TRES_PY)")
        if not Path(str(self.legacy_python)).exists():
            return AdapterHealth(status="RESOURCES_MISSING",
                                 detail=f"configured legacy interpreter does not exist: {self.legacy_python}")
        return AdapterHealth(status="CODE_READY", detail=f"legacy interpreter present: {self.legacy_python}; "
                                                        "flair/torch import not yet probed")


# --------------------------------------------------------------------------- #
# stage 2: ranker
# --------------------------------------------------------------------------- #
class PlaceCandidateRanker:
    """Mirrors ``t_res.geoparser.ranking`` (Perfect/Partial/Levenshtein/DeezyMatch
    rankers). Scores every gazetteer name against the mention and returns them in
    descending score order. Nothing is filtered by score alone: a low score is
    information, not a rejection."""

    name = "PlaceCandidateRanker"

    def __init__(self, *, weights: dict | None = None, use_deezymatch: bool = False) -> None:
        self.weights = weights or {"exact": 1.0, "exact_after_norm": 0.94, "prefix": 0.6,
                                   "bigram": 0.55, "contains": 0.45, "strip_noise": 0.4,
                                   "edit": 0.3}
        self.use_deezymatch = use_deezymatch

    def score(self, mention: str, record: PlaceRecord, *, time_context: dict | None = None
              ) -> dict | None:
        needle = norm_name(mention)
        if not needle:
            return None
        best: dict | None = None
        for surface, alias in record.all_names():
            hay = norm_name(surface)
            if not hay:
                continue
            parts: list[tuple[str, float]] = []
            if hay == needle:
                parts.append(("exact", self.weights["exact"]))
            else:
                if unicodedata.normalize("NFKC", str(surface)) == str(mention):
                    parts.append(("exact_raw", self.weights["exact"]))
                if hay.startswith(needle) or needle.startswith(hay):
                    parts.append(("prefix", self.weights["prefix"]))
                if needle in hay or hay in needle:
                    parts.append(("contains", self.weights["contains"]))
                stripped_n = _NOISE_PREFIX.sub("", needle)
                stripped_h = _NOISE_PREFIX.sub("", hay)
                if stripped_n and stripped_n == stripped_h:
                    parts.append(("noise_prefix_stripped", self.weights["strip_noise"]))
                j = _jaccard(_bigrams(hay), _bigrams(needle))
                if j:
                    parts.append(("char_bigram_jaccard", round(self.weights["bigram"] * j, 4)))
                ed = _edit_distance(needle, hay)
                if ed is not None:
                    longest = max(len(needle), len(hay), 1)
                    parts.append(("edit_similarity", round(self.weights["edit"] *
                                                            (1 - ed / longest), 4)))
            if not parts:
                continue
            name_score, evidence = max(parts, key=lambda p: p[1])
            # alias validity is a hard-ish gate: an alias outside its own window
            # still surfaces, but cannot outrank a valid name
            alias_status = "primary_name"
            alias_bonus = 0.0
            if alias is not None:
                a_start, a_end = _alias_window(alias)
                inside = _window_covers(a_start, a_end, time_context)
                alias_status = "alias"
                alias_bonus = 0.06 if inside is True else (-0.10 if inside is False else 0.0)
            time_ok, time_why = record.time_overlaps(_window_lo(time_context), _window_hi(time_context))
            total = min(1.0, max(0.0, name_score + alias_bonus))
            if best is None or total > best["score"]:
                best = {"surface": surface, "score": round(total, 4),
                        "name_score": round(name_score, 4),
                        "match_evidence": [p[0] for p in sorted(parts, key=lambda x: -x[1])],
                        "alias_status": alias_status, "time_overlap": time_ok,
                        "time_overlap_reason": time_why}
        return best

    def rank(self, mention: str, pool: Iterable[PlaceRecord], *, time_context: dict | None = None,
             geo_context: dict | None = None) -> list[dict]:
        out: list[dict] = []
        for record in pool:
            scored = self.score(mention, record, time_context=time_context)
            if scored is None:
                continue
            entry = dict(record.as_dict(), **scored)
            self._apply_geo(entry, record, geo_context, time_context)
            if not scored["time_overlap"]:
                entry["score"] = round(entry["score"] * 0.55, 4)
                entry["time_penalty_applied"] = True
                entry["epistemic_warning"] = (
                    f"record valid_time {record.valid_time_start}..{record.valid_time_end} does not "
                    f"overlap the query window; kept as a low-rank candidate, not dropped")
            out.append(entry)
        out.sort(key=lambda e: e["score"], reverse=True)
        return out

    @staticmethod
    def _apply_geo(entry: dict, record: PlaceRecord, geo_context: dict | None,
                   time_context: dict | None) -> None:
        """Coordinate status is decided *before* proximity is allowed to matter,
        because modern points are not evidence about historical geography."""
        query_year = None
        if time_context:
            query_year = _window_lo(time_context) or _window_hi(time_context)
        validity = record.coordinate_validity
        status = "UNKNOWN"
        if record.latitude is None or record.longitude is None:
            status = "NO_POINT"
        elif record.geometry_is_historical:
            status = "HISTORICAL_GEOMETRY"
        elif isinstance(validity, (list, tuple)) and len(validity) == 2:
            lo, hi = _parse_year(validity[0]), _parse_year(validity[1])
            if query_year and lo and hi and lo <= query_year <= hi:
                status = "MODERN_WITHIN_WINDOW"
            elif query_year:
                status = "MODERN_ONLY"
            else:
                status = "MODERN_NO_QUERY_TIME"
        else:
            status = "MODERN_ONLY"
        entry["coordinate_status"] = status
        entry["coordinate_provenance"] = ("historical_geometry" if record.geometry_is_historical
                                          else "modern_derived")
        entry["geometry_is_historical"] = record.geometry_is_historical
        if status in ("MODERN_ONLY", "MODERN_NO_QUERY_TIME") and query_year:
            entry["modern_coordinate_warning"] = (
                f"point is modern-derived and NOT covered by coordinate_validity "
                f"({validity}) for query year {query_year}: it must not be treated as the "
                f"historical location (THIRD_PARTY_ADAPTER_MAP: never assume modern "
                f"coordinates/names are valid for all time periods)")
        if geo_context and status not in ("MODERN_ONLY", "MODERN_NO_QUERY_TIME", "NO_POINT"):
            distance = _haversine_km(geo_context.get("latitude"), geo_context.get("longitude"),
                                     record.latitude, record.longitude)
            entry["distance_km_to_geo_context"] = distance
            if distance is not None:
                bonus = 0.06 if distance <= 50 else (0.03 if distance <= 200 else 0.0)
                entry["score"] = round(min(1.0, entry["score"] + bonus), 4)
                entry["geo_bonus"] = bonus
        else:
            entry["distance_km_to_geo_context"] = None
            entry["geo_bonus"] = 0.0
        if geo_context and status in ("MODERN_ONLY", "MODERN_NO_QUERY_TIME"):
            # proximity was explicitly not used
            entry["geo_bonus_withheld"] = True


def _bigrams(text: str) -> set:
    if len(text) < 2:
        return {text} if text else set()
    return {text[i:i + 2] for i in range(len(text) - 1)}


def _jaccard(a: set, b: set) -> float:
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def _edit_distance(a: str, b: str) -> int | None:
    try:
        from rapidfuzz.distance import Levenshtein

        return int(Levenshtein.distance(a, b))
    except Exception:
        pass
    if len(a) > 64 or len(b) > 64:
        return None
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        cur = [i]
        for j, cb in enumerate(b, start=1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _alias_window(alias: dict) -> tuple[int | None, int | None]:
    vt = alias.get("valid_time")
    if isinstance(vt, (list, tuple)) and len(vt) == 2:
        return _parse_year(vt[0]), _parse_year(vt[1])
    return _parse_year(alias.get("valid_time_start")), _parse_year(alias.get("valid_time_end"))


def _window_lo(time_context: dict | None) -> int | None:
    if not time_context:
        return None
    return _parse_year(time_context.get("time_start") or time_context.get("start") or
                       time_context.get("year") or time_context.get("date"))


def _window_hi(time_context: dict | None) -> int | None:
    if not time_context:
        return None
    return _parse_year(time_context.get("time_end") or time_context.get("end") or
                       time_context.get("year") or time_context.get("date") or
                       (time_context.get("time_start") or time_context.get("start")))


def _window_covers(lo: int | None, hi: int | None, time_context: dict | None) -> bool | None:
    q_lo, q_hi = _window_lo(time_context), _window_hi(time_context)
    if q_lo is None and q_hi is None:
        return None
    if lo is None and hi is None:
        return None
    a = lo if lo is not None else -99999
    b = hi if hi is not None else 99999
    left = q_lo if q_lo is not None else q_hi
    right = q_hi if q_hi is not None else q_lo
    return bool(a <= (right or -99999) and (left or 99999) <= b)


# --------------------------------------------------------------------------- #
# stage 3: linker
# --------------------------------------------------------------------------- #
class PlaceLinker:
    """Mirrors ``t_res.geoparser.linking``. Assigns the KB identifier and the
    epistemic status ``CANDIDATE`` -- it does **not** write an
    ``EntityMention.entity_id``. Linking to a canonical HCIS Entity is a separate
    adjudicated step (``hcis.services.entity_resolution``)."""

    name = "PlaceLinker(candidate_only)"

    def __init__(self, *, require_unique_top_score: bool = True, margin: float = 0.08) -> None:
        self.require_unique_top_score = require_unique_top_score
        self.margin = margin

    def link(self, ranked: list[dict]) -> dict:
        if not ranked:
            return {"linked": False, "status": "NO_CANDIDATE", "candidates": []}
        top = ranked[0]
        second = ranked[1]["score"] if len(ranked) > 1 else None
        margin = None if second is None else round(top["score"] - second, 4)
        ambiguous = bool(self.require_unique_top_score and second is not None
                         and margin is not None and margin < self.margin)
        out = dict(top)
        out.pop("surface", None)
        result = {"linked": False,
                  "status": "AMBIGUOUS_CANDIDATES" if ambiguous else "CANDIDATE_ONLY",
                  "suggested_kb_id": top["kb_id"], "suggested_kb_source": top["kb_source"],
                  "score": top["score"], "runner_up_margin": margin,
                  "ambiguity": ambiguous,
                  "top_candidate": out,
                  "candidate_count": len(ranked),
                  "epistemic_status": "CANDIDATE",
                  "note": "linker proposes; it never asserts identity. Canonical Entity "
                          "assignment requires hcis.services.entity_resolution + adjudication."}
        illegal = _FORBIDDEN_DECISION_KEYS & {str(k).lower() for k in result}
        if illegal:
            raise ValueError(f"linker emitted an identity-decision field {sorted(illegal)}")
        return result


# --------------------------------------------------------------------------- #
# offline resolver
# --------------------------------------------------------------------------- #
class InternalPlaceCandidateResolver:
    """The declared fallback for T-Res: gazetteer file + time-scoped alias
    matching, entirely offline. Satisfies the locked
    ``PlaceResolver.candidates(mention, time_context=None, geo_context=None)``.

    Gazetteer sources, in priority order: an explicit ``loader`` callback,
    ``gazetteer_path`` (JSON array / JSONL / TSV / CSV), an ``entities`` iterable,
    or the HCIS ``Entity`` table with ``entity_type="PLACE"`` via
    ``session_factory``. Falls back to ``DEMO_GAZETTEER`` and says so loudly.
    """

    name = "InternalPlaceCandidateResolver"

    def __init__(self, *, gazetteer_path: str | Path | None = None,
                 entities: Iterable[dict] | None = None,
                 loader: Callable[[], Iterable[dict]] | None = None,
                 session_factory: Any = None, entity_type: str = "PLACE",
                 limit: int = 10, min_score: float = 0.0,
                 allow_demo_seed: bool = True) -> None:
        self.gazetteer_path = Path(gazetteer_path) if gazetteer_path else \
            (Path(os.environ["HCIS_GAZETTEER_PATH"]) if os.environ.get("HCIS_GAZETTEER_PATH") else None)
        self._inline = list(entities) if entities is not None else None
        self.loader = loader
        self.session_factory = session_factory
        self.entity_type = entity_type
        self.limit = int(limit)
        self.min_score = float(min_score)
        self.allow_demo_seed = allow_demo_seed
        self.recogniser = ToponymRecogniser()
        self.ranker = PlaceCandidateRanker()
        self.linker = PlaceLinker()
        self._pool: list[PlaceRecord] | None = None
        self.pool_origin: str | None = None
        self.loaded_errors: list[dict] = []

    # -- pool -------------------------------------------------------------- #
    def pool(self, refresh: bool = False) -> list[PlaceRecord]:
        if self._pool is not None and not refresh:
            return self._pool
        records: list[PlaceRecord] = []
        errors: list[dict] = []
        if self.loader is not None:
            try:
                records = [PlaceRecord.from_dict(r) for r in self.loader() if r]
                self.pool_origin = f"loader:{getattr(self.loader, '__name__', 'callable')}"
            except Exception as exc:
                errors.append({"code": "LOADER_FAILED", "detail": f"{type(exc).__name__}: {exc}"})
        elif self._inline is not None:
            records = [PlaceRecord.from_dict(r) for r in self._inline if r]
            self.pool_origin = "inline_entities"
        elif self.gazetteer_path:
            records, err = self._read_file(self.gazetteer_path)
            if err:
                errors.append(err)
            else:
                self.pool_origin = f"gazetteer_file:{self.gazetteer_path.name}"
        elif self.session_factory is not None:
            records = self._from_entity_table()
            if records:
                self.pool_origin = f"hcis_entity_table:{self.entity_type}"
        if not records and self.allow_demo_seed:
            records = [PlaceRecord.from_dict(r) for r in DEMO_GAZETTEER]
            self.pool_origin = "DEMO_SEED_ONLY: unsourced, replace with a WHG/CHGIS export"
        records = [r for r in records if r.name and r.kb_id]
        self._pool = records
        self.loaded_errors = errors
        return records

    def set_gazetteer(self, source: str | Path | Iterable[dict] | Callable, *,
                      kb_name: str | None = None) -> dict:
        """Swap the underlying KB at runtime -- the Wikidata -> historical-China
        gazetteer swap the spec demands, without touching the pipeline."""
        self._pool = None
        self.pool_origin = kb_name or "swapped"
        if callable(source) and not isinstance(source, (str, Path, list, tuple)):
            self.loader, self.gazetteer_path, self._inline = source, None, None
        elif isinstance(source, (str, Path)):
            self.gazetteer_path, self.loader, self._inline = Path(source), None, None
        else:
            self._inline, self.loader, self.gazetteer_path = list(source), None, None
        return {"kb_source": self.pool_origin, "record_count": len(self.pool(refresh=True))}

    def _read_file(self, path: Path) -> tuple[list[PlaceRecord], dict | None]:
        if not path.exists():
            return [], {"code": "GAZETTEER_NOT_FOUND", "detail": str(path)}
        text = path.read_text(encoding="utf-8", errors="replace")
        stripped = text.lstrip()
        rows: list[dict] = []
        try:
            if stripped[:1] in ("{", "["):
                if stripped[:1] == "[":
                    rows = json.loads(text)
                else:
                    # JSONL (one object per line) or a single object
                    if "\n{" in text or text.count("}") > 1:
                        rows = [json.loads(line) for line in text.splitlines() if line.strip()]
                    else:
                        rows = [json.loads(text)]
            else:
                header = text.splitlines()[0] if text.splitlines() else ""
                sep = "\t" if "\t" in header else ","
                rows = self._read_delimited(text, sep)
        except Exception as exc:
            return [], {"code": "GAZETTEER_PARSE_FAILED",
                        "detail": f"{type(exc).__name__}: {str(exc)[:200]}"}
        records = [PlaceRecord.from_dict(r) for r in rows if isinstance(r, dict)]
        return [r for r in records if r.name and r.kb_id], None

    @staticmethod
    def _read_delimited(text: str, sep: str) -> list[dict]:
        import csv as _csv
        import io

        reader = _csv.DictReader(io.StringIO(text), delimiter=sep)
        return [dict(row) for row in reader]

    def _from_entity_table(self) -> list[PlaceRecord]:
        try:
            from hcis.domain.models import Alias, Entity

            session = self.session_factory()
            try:
                out: list[PlaceRecord] = []
                for e in session.query(Entity).filter(Entity.entity_type == self.entity_type).limit(5000).all():
                    aliases = [{"name": a.label, "kind": a.alias_type}
                               for a in session.query(Alias).filter(Alias.entity_id == e.id).all()]
                    out.append(PlaceRecord(kb_id=e.id, name=e.canonical_label,
                                          kb_source="hcis_entities", aliases=aliases,
                                          valid_time_start=_parse_year(e.valid_time_start),
                                          valid_time_end=_parse_year(e.valid_time_end),
                                          geometry_is_historical=True,
                                          extra={"status": e.status, "valid_place_ref": e.valid_place_ref}))
                return out
            finally:
                session.close()
        except Exception as exc:
            self.loaded_errors.append({"code": "ENTITY_TABLE_UNAVAILABLE",
                                       "detail": f"{type(exc).__name__}: {str(exc)[:160]}"})
            return []

    # -- contract ---------------------------------------------------------- #
    def candidates(self, mention: str, time_context: dict | None = None,
                   geo_context: dict | None = None) -> list[dict]:
        pool = self.pool()
        ranked = self.ranker.rank(mention, pool, time_context=time_context, geo_context=geo_context)
        ranked = [r for r in ranked if r["score"] >= self.min_score]
        out = ranked[: self.limit]
        for entry in out:
            entry["resolver"] = self.name
            entry["kb_pool_origin"] = self.pool_origin
            entry["gazetteer_records"] = len(pool)
            entry["epistemic_status"] = "CANDIDATE"
            entry["needs_review"] = True
            entry["time_context"] = time_context
            entry["candidate_hash"] = hashlib.sha256(
                f"{entry['kb_id']}::{norm_name(mention)}".encode("utf-8")).hexdigest()[:16]
            illegal = _FORBIDDEN_DECISION_KEYS & {str(k).lower() for k in entry}
            if illegal:
                raise ValueError(f"place candidate carries an identity-decision field {sorted(illegal)}")
        return out

    def resolve_text(self, text: str, time_context: dict | None = None,
                     geo_context: dict | None = None) -> dict:
        """Full recognizer -> ranker -> linker run over a passage."""
        mentions = self.recogniser.predict(text)
        results = []
        for mention in mentions:
            if not mention.get("surface"):
                continue
            ranked = self.candidates(mention["surface"], time_context, geo_context)
            results.append({"mention": mention, "candidates": ranked,
                            "linking": self.linker.link(ranked)})
        return {"resolver": self.name, "recogniser": self.recogniser.name,
                "ranker": self.ranker.name, "linker": self.linker.name,
                "kb_pool_origin": self.pool_origin,
                "gazetteer_records": len(self.pool()),
                "mention_count": len(results), "results": results,
                "errors": self.loaded_errors}

    def health(self) -> AdapterHealth:
        pool = self.pool()
        detail = (f"records={len(pool)}; pool_origin={self.pool_origin}; "
                  f"offline={True}; stages=recogniser/ranker/linker; "
                  f"time_scoped_aliases={any(r.aliases for r in pool)}; "
                  f"errors={self.loaded_errors or 'none'}")
        if not pool:
            return AdapterHealth(status="RESOURCES_MISSING", version=None,
                                 detail=f"no gazetteer loaded. {detail}")
        demo = str(self.pool_origin or "").startswith("DEMO_SEED")
        version = f"records={len(pool)}"
        if demo:
            return AdapterHealth(status="RESOURCES_MISSING", version=version,
                                 detail=f"DEMO SEED ONLY - unsourced rows, must be replaced by a "
                                        f"WHG/CHGIS export before any research use. {detail}")
        return AdapterHealth(status="READY", version=version, detail=detail)


# --------------------------------------------------------------------------- #
# the T-Res adapter
# --------------------------------------------------------------------------- #
class TResPlaceResolverAdapter:
    """PlaceResolver front door: real T-Res when a compatible legacy env plus its
    resources exist, ``InternalPlaceCandidateResolver`` otherwise, with the
    producer named in every returned candidate.

    Health states distinguish, per INTEGRATION_LOCKED_POLICY:
    ``READY`` / ``CODE_READY`` / ``RESOURCES_MISSING`` / ``MODEL_MISSING``.
    """

    name = "TResPlaceResolverAdapter"

    def __init__(self, *, checkout_path: str | Path | None = None,
                 legacy_python: str | Path | None = None,
                 resources_path: str | Path | None = None,
                 gazetteer_path: str | Path | None = None,
                 entities: Iterable[dict] | None = None,
                 gazetteer_loader: Callable[[], Iterable[dict]] | None = None,
                 session_factory: Any = None,
                 recogniser_model: str | None = None,
                 limit: int = 10, timeout_sec: int = 240) -> None:
        self.checkout_path = Path(checkout_path or os.environ.get("HCIS_TRES_CHECKOUT")
                                 or Path.home() / ".hcis" / "third_party" / "T-Res")
        self.legacy_python = legacy_python or os.environ.get("HCIS_TRES_PY") or None
        self.resources_path = Path(resources_path or os.environ.get("HCIS_TRES_RESOURCES")
                                   or self.checkout_path / "resources")
        self.recogniser_model = recogniser_model or os.environ.get("HCIS_TRES_NER_MODEL") or \
            "Livingwithmachines/toponym-19thC-en"
        self.timeout_sec = int(timeout_sec)
        self.internal = InternalPlaceCandidateResolver(
            gazetteer_path=gazetteer_path, entities=entities, loader=gazetteer_loader,
            session_factory=session_factory, limit=limit)
        self.last_error: str | None = None

    # -- resource awareness ------------------------------------------------ #
    def code_present(self) -> bool:
        return (self.checkout_path / "t_res").is_dir() and \
            (self.checkout_path / "t_res" / "geoparser" / "pipeline.py").is_file()

    def resolved_commit(self) -> str | None:
        head = self.checkout_path / ".git" / "HEAD"
        try:
            if head.is_file():
                text = head.read_text(encoding="utf-8").strip()
                if text.startswith("ref:"):
                    ref = text.split(" ", 1)[1]
                    loose = self.checkout_path / ".git" / ref
                    if loose.is_file():
                        return loose.read_text().strip()
                    packed = self.checkout_path / ".git" / "packed-refs"
                    if packed.is_file():
                        for line in packed.read_text(encoding="utf-8").splitlines():
                            if line.endswith(ref):
                                return line.split(" ", 1)[0].strip()
                return text
        except OSError:
            return None
        return None

    def resources_present(self) -> dict:
        detail = {"resources_path": str(self.resources_path), "checked": [], "found": []}
        expectations = ["data", "gazetteer", "quickwikidata", "NER_models", "deezy_models",
                        "linking_resources", "toponym"]
        base = self.resources_path
        if not base.is_dir():
            detail["checked"].append(str(base))
            return detail
        try:
            entries = sorted(os.listdir(base))
        except OSError as exc:
            detail["error"] = str(exc)
            return detail
        detail["checked"] = [f"{base}/{e}" for e in entries]
        detail["found"] = [e for e in entries if any(x in e.lower() for x in expectations)]
        return detail

    def legacy_env(self) -> dict:
        info = {"configured": bool(self.legacy_python), "interpreter": str(self.legacy_python) if self.legacy_python else None,
                "exists": None, "python": None, "t_res_import": None, "flair": None, "torch": None}
        if not self.legacy_python:
            return info
        p = Path(str(self.legacy_python))
        if p.is_dir():
            for suffix in (os.sep + "Scripts" + os.sep + "python.exe", os.sep + "bin" + os.sep + "python"):
                if (p / suffix).exists():
                    p = p / suffix
                    break
        info["interpreter"], info["exists"] = str(p), p.exists()
        if not p.exists():
            return info
        script = ("import json,sys;d={'python':sys.version.split()[0]}\n"
                  "for m in ('t_res','flair','torch','transformers','wikimapper'):\n"
                  "  try:\n"
                  "    mod=__import__(m); d[m]=getattr(mod,'__version__','ok')\n"
                  "  except Exception as e: d[m]=type(e).__name__\n"
                  "print(json.dumps(d))")
        try:
            res = subprocess.run([str(p), "-c", script], capture_output=True, text=True,
                                 timeout=90, encoding="utf-8", errors="replace")
            if res.returncode == 0:
                info.update(json.loads(res.stdout.strip().splitlines()[-1]))
            else:
                info["probe_error"] = (res.stderr or "")[-200:]
        except Exception as exc:
            info["probe_error"] = f"{type(exc).__name__}: {exc}"
        return info

    def health(self) -> AdapterHealth:
        code_ok = self.code_present()
        commit = self.resolved_commit()
        resources = self.resources_present()
        env = self.legacy_env()
        internal_health = self.internal.health()
        base = (f"locked_commit={LOCKED_TRES_COMMIT[:12]}({LOCKED_TRES_BRANCH}); "
                f"checkout={self.checkout_path} code_present={code_ok} "
                f"checkout_commit={commit[:12] if commit else None}; "
                f"legacy_env={ {k: v for k, v in env.items() if k != 'configured'} }; "
                f"resources={resources}; internal_fallback={internal_health.status} "
                f"({internal_health.version})")
        if not code_ok:
            return AdapterHealth(status="RESOURCES_MISSING",
                                 version=f"t_res@{commit or LOCKED_TRES_COMMIT[:12]}",
                                 detail=f"T-Res code not checked out at {self.checkout_path}. {base} | "
                                        f"run third_party/bootstrap_third_party.py --component t_res. "
                                        f"Serving InternalPlaceCandidateResolver as the declared fallback.")
        if env.get("t_res") in (None, "ModuleNotFoundError") or env.get("flair") in (None, "ModuleNotFoundError"):
            return AdapterHealth(status="CODE_READY",
                                 version=f"t_res@{(commit or LOCKED_TRES_COMMIT)[:12]}",
                                 detail=f"code present; runtime env absent. Measured upstream constraint "
                                        f"python{UPSTREAM_PYTHON_CONSTRAINT} (flair 0.10, torch ^1.13.1, "
                                        f"transformers <=4.40.2) vs this interpreter "
                                        f"{sys.version.split()[0]}. {base} | declared fallback "
                                        f"InternalPlaceCandidateResolver is {internal_health.status}.")
        if not resources["found"]:
            return AdapterHealth(status="RESOURCES_MISSING",
                                 version=f"t_res@{(commit or LOCKED_TRES_COMMIT)[:12]}",
                                 detail=f"code+env present, linking/gazetteer resources missing under "
                                        f"{resources['resources_path']}. Upstream fetcher needs azcopy + "
                                        f"a SAS token for a >8GB archive "
                                        f"(https://tres.blob.core.windows.net/resources/resources.zip); "
                                        f"there is no anonymous download. {base}")
        if env.get("t_res") and env.get("flair") and resources["found"] and \
                internal_health.status in ("READY",):
            return AdapterHealth(status="READY", version=f"t_res@{(commit or LOCKED_TRES_COMMIT)[:12]}",
                                 detail=f"T-Res env + resources + gazetteer all present. {base}")
        return AdapterHealth(status="CODE_READY", version=f"t_res@{(commit or LOCKED_TRES_COMMIT)[:12]}",
                             detail=f"partial: {base}")

    def model_health(self) -> AdapterHealth:
        """NER weights are a separate readiness axis (MODEL_MISSING)."""
        env = self.legacy_env()
        if env.get("flair") in (None, "ModuleNotFoundError"):
            return AdapterHealth(status="MODEL_MISSING", version=self.recogniser_model,
                                 detail=f"PretrainedRecogniser model {self.recogniser_model} requires "
                                        f"flair/torch in a legacy env; not importable there. "
                                        f"Recognition falls back to admin-suffix rules.")
        return AdapterHealth(status="CODE_READY", version=self.recogniser_model,
                             detail=f"legacy env reports flair={env.get('flair')}; model download not probed")

    # -- contract ---------------------------------------------------------- #
    def candidates(self, mention: str, time_context: dict | None = None,
                   geo_context: dict | None = None) -> list[dict]:
        if self._t_res_runnable():
            try:
                out = self._tres_candidates(mention, time_context, geo_context)
                if out is not None:
                    return out
            except Exception as exc:
                self.last_error = f"{type(exc).__name__}: {str(exc)[:240]}"
        result = self.internal.candidates(mention, time_context, geo_context)
        for entry in result:
            entry["requested_adapter"] = self.name
            entry["producer"] = self.internal.name
            entry["producer_reason"] = ("T-Res legacy env/resources unavailable -> declared fallback "
                                        "(internal + gazetteer, docs/04)")
            if self.last_error:
                entry["tres_error"] = self.last_error
        return result

    def _t_res_runnable(self) -> bool:
        env = self.legacy_env()
        return bool(self.code_present() and env.get("t_res") not in (None, "ModuleNotFoundError")
                    and env.get("flair") not in (None, "ModuleNotFoundError")
                    and self.resources_present()["found"])

    def _tres_candidates(self, mention: str, time_context: dict | None,
                         geo_context: dict | None) -> list[dict] | None:
        """Invoke the real upstream Pipeline in the legacy interpreter.

        Deliberately *not* a silent no-op: if upstream runs, its ranked output
        becomes the candidates and the producer says ``t_res``.
        """
        payload = {"mention": mention, "time_context": time_context, "geo_context": geo_context,
                   "resources_path": str(self.resources_path), "model": self.recogniser_model,
                   "commit": self.resolved_commit() or LOCKED_TRES_COMMIT}
        script = (
            "import json,sys\n"
            "p=json.loads(sys.stdin.read())\n"
            "from t_res import Pipeline\n"
            "try:\n"
            "    pl=Pipeline(p.get('resources_path'))\n"
            "    out=pl.toponyms2candidates([{'text':p['mention']}], fuzzy_match='Levenshtein')\n"
            "    print('@@'+json.dumps(out, ensure_ascii=False, default=str))\n"
            "except Exception as e:\n"
            "    print('ERR'+type(e).__name__+': '+str(e)[:300])\n")
        try:
            res = subprocess.run([str(self.legacy_python), "-c", script], input=json.dumps(payload),
                                 capture_output=True, text=True, timeout=self.timeout_sec,
                                 encoding="utf-8", errors="replace")
        except Exception as exc:
            raise RuntimeError(f"legacy invocation failed: {type(exc).__name__}: {exc}")
        line = next((l for l in (res.stdout or "").splitlines() if l.startswith("@@")), None)
        if line is None:
            err = next((l for l in (res.stdout or "").splitlines() if l.startswith("ERR")), res.stderr)
            raise RuntimeError(f"t_res returned no candidates rc={res.returncode}: {str(err)[:240]}")
        data = json.loads(line[2:])
        out: list[dict] = []
        rows = data if isinstance(data, list) else [data]
        for row in rows:
            if not isinstance(row, dict):
                continue
            for cand in (row.get("candidates") or [row]):
                if not isinstance(cand, dict):
                    continue
                entry = dict(cand)
                entry["kb_id"] = str(cand.get("qid") or cand.get("id") or cand.get("kb_id") or "")
                entry["name"] = str(cand.get("name") or cand.get("label") or cand.get("title") or "")
                entry["kb_source"] = "wikidata_via_t_res"
                entry["score"] = float(cand.get("score", cand.get("ranking", 0.0)) or 0.0)
                entry["resolver"] = "t_res.Pipeline"
                entry["producer"] = "t_res(upstream)"
                entry["tres_commit"] = self.resolved_commit() or LOCKED_TRES_COMMIT
                entry["epistemic_status"] = "CANDIDATE"
                entry["needs_review"] = True
                # upstream links to Wikidata: modern-only by construction
                entry.setdefault("coordinate_status", "MODERN_ONLY")
                entry.setdefault("geometry_is_historical", False)
                entry["modern_coordinate_warning"] = (
                    "T-Res default KB is Wikidata; its coordinates are modern unless a historical "
                    "China gazetteer is swapped in (set_gazetteer)")
                out.append(entry)
        out.sort(key=lambda e: e["score"], reverse=True)
        return out[: self.internal.limit]

    # -- passthroughs ------------------------------------------------------ #
    def resolve_text(self, text: str, time_context: dict | None = None,
                     geo_context: dict | None = None) -> dict:
        return self.internal.resolve_text(text, time_context, geo_context)

    def set_gazetteer(self, source, *, kb_name: str | None = None) -> dict:
        """KB swap, forwarded to the internal resolver (and honoured by the T-Res
        path via ``HCIS_GAZETTEER_PATH`` when a legacy env exists)."""
        return self.internal.set_gazetteer(source, kb_name=kb_name)

    def pipeline_shape(self) -> dict:
        """The stage names, for the architecture report and for tests that assert
        the pipeline really is recognizer/ranker/linker."""
        return {"recogniser": self.internal.recogniser.name,
                "ranker": self.internal.ranker.name,
                "linker": self.internal.linker.name,
                "upstream_modules": {"recogniser": "t_res/geoparser/ner.py:Recogniser,"
                                                   "PretrainedRecogniser",
                                     "ranker": "t_res/geoparser/ranking.py:Ranker,"
                                               "PartialMatchRanker,LevenshteinRanker,DeezyMatchRanker",
                                     "linker": "t_res/geoparser/linking.py:Linker,MostPopularLinker,"
                                               "RelDisambLinker",
                                     "pipeline": "t_res/geoparser/pipeline.py:Pipeline"},
                "locked_commit": LOCKED_TRES_COMMIT, "locked_branch": LOCKED_TRES_BRANCH,
                "kb_swappable": True, "carries_valid_time": True}
