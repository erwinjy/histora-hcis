"""Evidence Coverage: knowing what HCIS does not know.

Coverage is computed over independent witness clusters, never raw document
counts, so a corpus of forty dependent reprints reads as thin evidence rather
than as abundance (docs/33, Gate G16, adversarial item 41).
"""
from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.enums_ext import CoverageLevel, GapType
from hcis.core.ids import det_id, rand_id
from hcis.domain.models import Claim, CoverageCell, Observation, SourceLocation, SourceVersion
from hcis.domain.models_ext import CoverageCalculation, IndependenceCluster, SourceGap

DIMENSIONS = ("time", "place", "social_group", "gender", "institution", "source_type",
              "evidence_family", "world_dimension")
LEVEL_THRESHOLDS = ((12, CoverageLevel.HIGH), (6, CoverageLevel.MEDIUM),
                    (3, CoverageLevel.LOW), (1, CoverageLevel.VERY_LOW))
CERTAINTY_FACTOR = {CoverageLevel.HIGH.value: 1.0, CoverageLevel.MEDIUM.value: 0.85,
                    CoverageLevel.LOW.value: 0.65, CoverageLevel.VERY_LOW.value: 0.4,
                    CoverageLevel.UNKNOWN.value: 0.3}


class CoverageEngine:
    def __init__(self, db: Session):
        self.db = db

    def cluster_index(self) -> dict[str, str]:
        index = {}
        for cluster in self.db.scalars(select(IndependenceCluster)).all():
            for member in cluster.member_version_ids or []:
                index[member] = cluster.representative_version_id
        return index

    def compute(self, *, scope_key: str = "GLOBAL", bucket_years: int = 20) -> dict:
        index = self.cluster_index()
        cells: dict[tuple, dict] = defaultdict(lambda: {"raw_versions": set(), "clusters": set(),
                                                        "claims": 0, "observations": 0,
                                                        "source_types": set(), "evidence_families": set()})
        for claim in self.db.scalars(select(Claim)).all():
            location = self.db.get(SourceLocation, claim.source_location_id)
            if location is None:
                continue
            key = self._claim_cell(claim, location, bucket_years)
            bucket = cells[key]
            bucket["raw_versions"].add(location.source_version_id)
            bucket["clusters"].add(index.get(location.source_version_id, location.source_version_id))
            bucket["claims"] += 1
            bucket["evidence_families"].add("NARRATIVE")
            version = self.db.get(SourceVersion, location.source_version_id)
            if version is not None:
                bucket["source_types"].add(_classify_source_type(version))

        for observation in self.db.scalars(select(Observation)).all():
            location = self.db.get(SourceLocation, observation.source_location_id)
            if location is None:
                continue
            key = self._observation_cell(observation, location, bucket_years)
            bucket = cells[key]
            bucket["raw_versions"].add(location.source_version_id)
            bucket["clusters"].add(index.get(location.source_version_id, location.source_version_id))
            bucket["observations"] += 1
            bucket["evidence_families"].add(_evidence_family(observation))
            version = self.db.get(SourceVersion, location.source_version_id)
            if version is not None:
                bucket["source_types"].add(_classify_source_type(version))

        written = []
        gaps = []
        for key, bucket in cells.items():
            dimensions = dict(zip(("dimension", "bucket"), key))
            dimensions["scope_key"] = scope_key
            dimensions["source_types"] = sorted(bucket["source_types"])
            dimensions["evidence_families"] = sorted(bucket["evidence_families"])
            raw = len(bucket["raw_versions"])
            independent = len(bucket["clusters"])
            level = self._level(independent)
            cell_id = det_id("coverage-cell", scope_key, key[0], key[1])
            payload = {"id": cell_id, "dimensions_json": dimensions, "source_count_raw": raw,
                       "source_count_independent": independent, "claim_count": bucket["claims"],
                       "observation_count": bucket["observations"], "coverage_level": level}
            row = self.db.get(CoverageCell, cell_id)
            if row is None:
                self.db.add(CoverageCell(**payload))
            else:
                for k, v in payload.items():
                    if k != "id":
                        setattr(row, k, v)
            written.append(cell_id)
            if level in (CoverageLevel.VERY_LOW.value, CoverageLevel.LOW.value, CoverageLevel.UNKNOWN.value):
                gaps.append(self.record_gap(cell_id=cell_id, dimensions=dimensions, level=level,
                                            scope_key=scope_key))
        calculation_id = rand_id()
        self.db.add(CoverageCalculation(id=calculation_id, scope_key=scope_key, cell_ids=written,
                                        dimensions_json={"dimensions": list(DIMENSIONS)},
                                        bias_profile_json=self._bias_profile(cells),
                                        certainty_modifier=self._scope_modifier(cells),
                                        last_calculated=datetime.now(timezone.utc)))
        self.db.commit()
        return {"cells": len(written), "gaps_created": len(gaps), "scope_key": scope_key,
                "calculation_id": calculation_id,
                "levels": {level.value: sum(1 for cid in written
                                            for cell in [self.db.get(CoverageCell, cid)]
                                            if cell.coverage_level == level.value)
                           for level in (CoverageLevel.HIGH, CoverageLevel.MEDIUM, CoverageLevel.LOW,
                                         CoverageLevel.VERY_LOW)}}

    def _claim_cell(self, claim: Claim, location: SourceLocation, bucket_years: int) -> tuple:
        times = (claim.object_json or {}).get("time_expressions") or []
        year = _first_year(times[0] if times else None)
        bucket = f"{(year // bucket_years) * bucket_years}" if year else "UNRESOLVED_TIME"
        place = (claim.object_json or {}).get("place") or (claim.subject_ref if _looks_like_place(claim) else None)
        return ("claim", f"{bucket}|{place or 'UNRESOLVED_PLACE'}")

    def _observation_cell(self, observation: Observation, location: SourceLocation,
                          bucket_years: int) -> tuple:
        year = _first_year(observation.time_start)
        bucket = f"{(year // bucket_years) * bucket_years}" if year else (observation.time_start or "UNRESOLVED_TIME")
        return ("observation", f"{bucket}|{observation.place_ref or 'UNRESOLVED_PLACE'}")

    def cell_members(self, *, cell_id: str, scope_key: str = "GLOBAL",
                     bucket_years: int = 20) -> dict:
        """把一格拆回成员：用**同一套**分桶函数重算键，而不是按计数猜对象。

        返回里带 recompute 对照（raw/independent/claims/observations 与等级），
        调用方必须能看到"重算是否落回同一格、同一等级"。对不上就是漂移，
        不能拿一份可能过期的成员清单冒充这格的证据。
        """
        index = self.cluster_index()
        claims: list[tuple[Claim, SourceLocation]] = []
        observations: list[tuple[Observation, SourceLocation]] = []
        raw_versions: set[str] = set()
        clusters: set[str] = set()
        families: set[str] = set()
        source_types: set[str] = set()

        def _absorb(location: SourceLocation, family: str) -> None:
            raw_versions.add(location.source_version_id)
            clusters.add(index.get(location.source_version_id, location.source_version_id))
            families.add(family)
            version = self.db.get(SourceVersion, location.source_version_id)
            if version is not None:
                source_types.add(_classify_source_type(version))

        for claim in self.db.scalars(select(Claim)).all():
            location = self.db.get(SourceLocation, claim.source_location_id)
            if location is None:
                continue
            key = self._claim_cell(claim, location, bucket_years)
            if det_id("coverage-cell", scope_key, key[0], key[1]) == cell_id:
                claims.append((claim, location))
                _absorb(location, "NARRATIVE")
        for observation in self.db.scalars(select(Observation)).all():
            location = self.db.get(SourceLocation, observation.source_location_id)
            if location is None:
                continue
            key = self._observation_cell(observation, location, bucket_years)
            if det_id("coverage-cell", scope_key, key[0], key[1]) == cell_id:
                observations.append((observation, location))
                _absorb(location, _evidence_family(observation))

        independent = len(clusters)
        return {"claims": claims, "observations": observations,
                "raw_versions": sorted(raw_versions), "clusters": sorted(clusters),
                "evidence_families": sorted(families), "source_types": sorted(source_types),
                "recomputed": {"source_count_raw": len(raw_versions),
                               "source_count_independent": independent,
                               "claim_count": len(claims), "observation_count": len(observations),
                               "coverage_level": self._level(independent)},
                "level_rule": [{"at_least": t, "level": lv.value} for t, lv in LEVEL_THRESHOLDS]}

    @staticmethod
    def _level(independent_count: int) -> str:
        for threshold, level in LEVEL_THRESHOLDS:
            if independent_count >= threshold:
                return level.value
        return CoverageLevel.UNKNOWN.value if independent_count == 0 else CoverageLevel.VERY_LOW.value

    @staticmethod
    def _bias_profile(cells: dict) -> dict:
        """Record which dimensions are structurally silent — non-elite and
        women's voices are the standing examples for late-Ming narrative."""
        profile = {"silent_dimensions": [], "narrative_only_cells": 0, "observation_only_cells": 0}
        for key, bucket in cells.items():
            families = bucket["evidence_families"]
            if families == {"NARRATIVE"}:
                profile["narrative_only_cells"] += 1
            if families and families <= {"ADMINISTRATIVE", "QUANTITATIVE"}:
                profile["observation_only_cells"] += 1
        for dimension in ("gender", "social_group"):
            if not any(dimension in str(value) for key, value in cells.items()):
                profile["silent_dimensions"].append(dimension)
        profile["interpretation"] = ("silence here reflects survival and recording bias, "
                                     "not evidence that the group was absent")
        return profile

    @staticmethod
    def _scope_modifier(cells: dict) -> float:
        if not cells:
            return CERTAINTY_FACTOR[CoverageLevel.UNKNOWN.value]
        factors = [CERTAINTY_FACTOR[CoverageEngine._level(len(b["clusters"]))] for b in cells.values()]
        return round(sum(factors) / len(factors), 3)

    def certainty_factor(self, *, time_bucket: str | None = None, place: str | None = None,
                         scope_key: str = "GLOBAL") -> dict:
        """Answers must be discounted where coverage is thin, and must say so."""
        rows = self.db.scalars(select(CoverageCell).where(
            CoverageCell.dimensions_json["scope_key"].as_string() == scope_key)).all() \
            if hasattr(CoverageCell.dimensions_json, "__getitem__") else []
        matching = [r for r in rows
                    if (time_bucket is None or time_bucket in str(r.dimensions_json))
                    and (place is None or place in str(r.dimensions_json))]
        if not matching:
            return {"factor": CERTAINTY_FACTOR[CoverageLevel.UNKNOWN.value],
                    "level": CoverageLevel.UNKNOWN.value, "cells": 0,
                    "reason": "no coverage cell matches; treat any conclusion as provisional"}
        worst = min(matching, key=lambda r: r.source_count_independent)
        return {"factor": CERTAINTY_FACTOR.get(worst.coverage_level, 0.3),
                "level": worst.coverage_level, "cells": len(matching),
                "raw_source_count": sum(r.source_count_raw for r in matching),
                "independent_cluster_count": max(r.source_count_independent for r in matching),
                "reason": f"weakest matching cell has {worst.source_count_independent} independent cluster(s)"}

    def record_gap(self, *, cell_id: str, dimensions: dict, level: str,
                   scope_key: str) -> str:
        gap_type = GapType.LOW_COVERAGE_DIMENSION.value
        gap_id = det_id("gap", "coverage", cell_id)
        existing = self.db.get(SourceGap, gap_id)
        from hcis.acquisition.query_planner import derive_subject  # local: avoid import cycle
        # A coverage gap is about one cell, so its searchable subject is that
        # cell's own place token — taken from the bucket the engine computed,
        # not from the English sentence describing the thinness.
        bucket = str((dimensions or {}).get("bucket") or "")
        places = [part for part in bucket.split("|")[1:2] if part]
        subject, origin = derive_subject(" ".join(places), scope_places=places)
        dimension_json = dict(dimensions or {})
        dimension_json["subject"] = subject or None
        dimension_json["subject_origin"] = origin
        dimension_json["coverage_level"] = level
        payload = {"id": gap_id, "gap_type": gap_type,
                   "description": (f"coverage {level} for {dimensions.get('dimension')}/"
                                   f"{dimensions.get('bucket')}: thin independent attestation"),
                   "dimension_json": dimension_json, "related_refs_json": [cell_id],
                   "severity": "HIGH" if level == CoverageLevel.VERY_LOW.value else "MEDIUM",
                   "status": "OPEN", "created_by": "COVERAGE_ENGINE"}
        if existing is None:
            self.db.add(SourceGap(**payload))
        else:
            for key, value in payload.items():
                if key != "id":
                    setattr(existing, key, value)
        return gap_id


def _first_year(text: str | None) -> int | None:
    if not text:
        return None
    import re
    match = re.search(r"(1[0-9]\d{2})", str(text))
    return int(match.group(1)) if match else None


def _looks_like_place(claim: Claim) -> bool:
    return bool(claim.subject_ref) and any(suffix in claim.subject_ref
                                           for suffix in ("府", "州", "縣", "县", "衛", "城", "京"))


def _classify_source_type(version: SourceVersion) -> str:
    metadata = version.metadata_json or {}
    declared = metadata.get("source_type") or metadata.get("metadata", {}).get("document_type")
    if declared:
        return str(declared)
    from hcis.services.source_vault import guess_source_type
    from pathlib import Path
    return guess_source_type(Path(version.filename or ""))


def _evidence_family(observation: Observation) -> str:
    if observation.observation_type == "PROXY":
        return "PROXY"
    if observation.observation_type == "ADMINISTRATIVE":
        return "ADMINISTRATIVE"
    if observation.observation_type == "ESTIMATE":
        return "ESTIMATE"
    return "QUANTITATIVE"
