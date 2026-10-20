"""Golden corpus and regression: measuring upgrades instead of trusting them.

A regression run executes the real extractors on curated cases and compares the
output, so "newer" is never a reason for "better". Promotion is blocked when a
task class regresses past its threshold (docs/32, P0-5, adversarial item 40).
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.enums_ext import TaskClass
from hcis.core.ids import det_id
from hcis.domain.models import GoldenCase
from hcis.domain.models_ext import GoldenCaseResult, RegressionRun

FIXTURE_CANDIDATES = [
    Path("tests/golden/golden_cases.json"),
    Path("../spec_extracted/HCIS_RC0_FINAL_ARCHITECTURE_FREEZE_BUNDLE_v1.7/tests/fixtures"),
    Path(__file__).resolve().parents[3] / "spec_extracted" /
    "HCIS_RC0_FINAL_ARCHITECTURE_FREEZE_BUNDLE_v1.7" / "tests" / "fixtures",
]

TASK_COMPONENTS = {
    "ENTITY_EXTRACTION": "rules-entity",
    "ENTITY_RESOLUTION": "rules-entity-resolution",
    "HISTORICAL_DATE": "rules-calendar",
    "CLAIM_EXTRACTION": "rules-claim",
    "HEARSAY_CLASSIFICATION": "rules-epistemic",
    "SOURCE_GENEALOGY": "rules-genealogy",
    "TEXTUAL_VARIANT": "rules-variant",
    "STRUCTURED_OBSERVATION": "rules-structured",
    "UNIT_CONVERSION": "rules-metrology",
    "PLACE_RESOLUTION": "rules-place",
}
DEFAULT_THRESHOLDS = {"min_pass_rate": 0.8, "max_regression": 0.1,
                      "hallucinated_locator_count_must_be": 0}


class GoldenService:
    def __init__(self, db: Session):
        self.db = db

    # -------------------------------------------------------------------- seeding
    def seed_from_fixtures(self) -> dict:
        added = 0
        skipped = 0
        for case in self._fixture_cases():
            case_id = det_id("golden", case["task_class"], json.dumps(case["input"], ensure_ascii=False,
                                                                      sort_keys=True))
            if self.db.get(GoldenCase, case_id) is not None:
                skipped += 1
                continue
            self.db.add(GoldenCase(id=case_id, task_class=case["task_class"], input_json=case["input"],
                                   expected_json={**case["expected"], "tolerance": case.get("tolerance", {}),
                                                  "provenance": case.get("provenance", "v1.7 fixtures"),
                                                  "adjudicated_by": case.get("adjudicated_by", "BUNDLE")},
                                   version=case.get("version", "1")))
            added += 1
        self.db.commit()
        return {"added": added, "already_present": skipped,
                "total": self.db.query(GoldenCase).count()}

    def _fixture_cases(self) -> list[dict]:
        cases: list[dict] = []
        for base in FIXTURE_CANDIDATES:
            if not base.exists():
                continue
            if base.is_file():
                cases.extend(self._load_json_cases(base))
                continue
            for path in sorted(base.glob("*.json")):
                cases.extend(self._load_json_cases(path))
            csv_path = base / "structured_observations.csv"
            if csv_path.exists():
                cases.extend(self._load_csv_cases(csv_path))
        # the same bundle can be reachable through more than one path; a golden
        # case must be unique by (task class, input) or the corpus double-counts
        unique: list[dict] = []
        seen: set[tuple] = set()
        for case in cases:
            key = (case["task_class"], json.dumps(case["input"], ensure_ascii=False, sort_keys=True))
            if key in seen:
                continue
            seen.add(key)
            unique.append(case)
        if unique:
            return unique
        return _BUILTIN_CASES

    @staticmethod
    def _load_json_cases(path: Path) -> list[dict]:
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return []
        out = []
        stem = path.stem
        if isinstance(payload, dict) and "cases" in payload:
            payload = payload["cases"]
        if not isinstance(payload, list):
            return []
        for index, item in enumerate(payload):
            out.extend(_normalize_fixture(stem, index, item))
        return out

    @staticmethod
    def _load_csv_cases(path: Path) -> list[dict]:
        import csv
        out = []
        try:
            with path.open("r", encoding="utf-8", newline="") as handle:
                rows = list(csv.DictReader(handle))
        except OSError:
            return out
        for index, row in enumerate(rows):
            out.append({"task_class": "STRUCTURED_OBSERVATION", "input": dict(row),
                        "expected": {"observation_type": row.get("observation_type"),
                                     "variable": row.get("variable"),
                                     "original_value": row.get("value")},
                        "provenance": f"{path.name} row {index + 2}"})
        return out

    # -------------------------------------------------------------------- running
    def run_regression(self, *, component: str, to_version: str, from_version: str | None = None,
                       golden_corpus_version: str = "1", thresholds: dict | None = None,
                       model_runner=None) -> dict:
        thresholds = thresholds or DEFAULT_THRESHOLDS
        cases = list(self.db.scalars(select(GoldenCase)).all())
        if not cases:
            raise ValueError("golden corpus is empty; seed cases before running a regression")
        run_id = det_id("regression", component, to_version, golden_corpus_version,
                        datetime.now(timezone.utc).isoformat()[:16])
        row = RegressionRun(id=run_id, component=component, from_version=from_version, to_version=to_version,
                            golden_corpus_version=golden_corpus_version,
                            threshold_json=thresholds, run_at=datetime.now(timezone.utc),
                            metrics_json={}, per_task_json={})
        self.db.add(row)
        self.db.commit()
        passed = failed = hallucinated = invalid_json = 0
        per_task: dict[str, dict] = {}
        latencies: list[float] = []
        for case in cases:
            started = datetime.now(timezone.utc)
            outcome = self._execute(case, model_runner)
            elapsed = (datetime.now(timezone.utc) - started).total_seconds() * 1000
            latencies.append(elapsed)
            if not outcome["json_valid"]:
                invalid_json += 1
            if outcome["hallucinated_locator"]:
                hallucinated += 1
            status = "PASS" if outcome["pass"] else "FAIL"
            if outcome["pass"]:
                passed += 1
            else:
                failed += 1
            bucket = per_task.setdefault(case.task_class, {"pass": 0, "fail": 0})
            bucket["pass" if outcome["pass"] else "fail"] += 1
            self.db.add(GoldenCaseResult(id=det_id("golden-result", run_id, case.id),
                                         regression_run_id=run_id, golden_case_id=case.id,
                                         task_class=case.task_class, actual_json=outcome["actual"],
                                         outcome=status, diff_json=outcome["diff"],
                                         json_valid=outcome["json_valid"],
                                         latency_ms=int(elapsed), error=outcome.get("error")))
        self.db.commit()
        total = passed + failed
        pass_rate = round(passed / total, 4) if total else 0.0
        metrics = {"pass_rate": pass_rate, "passed": passed, "failed": failed, "total": total,
                   "invalid_json": invalid_json, "hallucinated_locator_count": hallucinated,
                   "mean_latency_ms": round(sum(latencies) / len(latencies), 3) if latencies else 0}
        previous = self._previous_pass_rate(component, from_version)
        regression = (previous - pass_rate) if previous is not None else 0.0
        decision = self._promotion_decision(metrics, thresholds, regression, per_task)
        row.metrics_json = {**metrics, "previous_pass_rate": previous, "delta_vs_previous": round(-regression, 4),
                            "thresholds": thresholds}
        row.per_task_json = per_task
        row.pass_count = passed
        row.fail_count = failed
        row.hallucinated_locator_count = hallucinated
        row.promotion_decision = decision["decision"]
        row.notes_json = decision
        self.db.commit()
        return {"regression_run_id": run_id, "metrics": row.metrics_json, "per_task": per_task,
                "promotion": decision}

    def _execute(self, case: GoldenCase, model_runner) -> dict:
        from hcis.services.golden_runners import execute_case
        try:
            actual = execute_case(case.task_class, case.input_json, model_runner=model_runner)
        except Exception as exc:
            return {"pass": False, "actual": {"error": str(exc)[:200]}, "diff": {"error": str(exc)[:200]},
                    "json_valid": False, "hallucinated_locator": False,
                    "error": f"{type(exc).__name__}: {exc}"[:200]}
        expected = (case.expected_json or {})
        diff = _compare(actual, expected)
        return {"pass": diff["pass"], "actual": actual, "diff": diff,
                "json_valid": isinstance(actual, dict),
                "hallucinated_locator": bool(diff.get("hallucinated_locator"))}

    def _previous_pass_rate(self, component: str, from_version: str | None) -> float | None:
        stmt = select(RegressionRun).where(RegressionRun.component == component).order_by(
            RegressionRun.run_at.desc())
        if from_version:
            stmt = stmt.where(RegressionRun.to_version == from_version)
        rows = list(self.db.scalars(stmt).all())
        if not rows:
            return None
        return (rows[0].metrics_json or {}).get("pass_rate")

    @staticmethod
    def _promotion_decision(metrics: dict, thresholds: dict, regression: float, per_task: dict) -> dict:
        blockers = []
        if metrics["pass_rate"] < thresholds.get("min_pass_rate", 0.8):
            blockers.append(f"pass_rate {metrics['pass_rate']} below minimum "
                            f"{thresholds.get('min_pass_rate')}")
        if regression > thresholds.get("max_regression", 0.1):
            blockers.append(f"regressed {round(regression, 4)} beyond allowed "
                            f"{thresholds.get('max_regression')}")
        if metrics["hallucinated_locator_count"] > 0:
            blockers.append(f"hallucinated SourceLocation count {metrics['hallucinated_locator_count']} "
                            f"must be zero")
        for task_class in sorted(TASK_COMPONENTS):
            bucket = per_task.get(task_class)
            if bucket and bucket["fail"] and not bucket["pass"]:
                blockers.append(f"task class {task_class} has no passing case")
        return {"decision": "BLOCKED_PENDING_REVIEW" if blockers else "CANDIDATE_APPROVED",
                "blockers": blockers,
                "note": "a new model is not promoted because it is newer; approval requires this gate"}

    def history(self, component: str | None = None) -> list[dict]:
        stmt = select(RegressionRun).order_by(RegressionRun.run_at.desc())
        runs = self.db.scalars(stmt).all()
        if component:
            runs = [r for r in runs if r.component == component]
        return [{"id": r.id, "component": r.component, "from": r.from_version, "to": r.to_version,
                 "pass_rate": (r.metrics_json or {}).get("pass_rate"),
                 "decision": r.promotion_decision, "failed": r.fail_count, "passed": r.pass_count,
                 "hallucinated": r.hallucinated_locator_count,
                 "run_at": r.run_at.isoformat() if r.run_at else None} for r in runs]

    def cases(self) -> list[dict]:
        return [{"id": c.id, "task_class": c.task_class, "input": c.input_json,
                 "expected": c.expected_json, "version": c.version}
                for c in self.db.scalars(select(GoldenCase)).all()]

    def promote_human_adjudication(self, *, task_class: str, input_json: dict, expected_json: dict,
                                   adjudicated_by: str) -> dict:
        """Approved human corrections become future golden cases (docs/32)."""
        case_id = det_id("golden-adjudicated", task_class, json.dumps(input_json, sort_keys=True,
                                                                      ensure_ascii=False))
        if self.db.get(GoldenCase, case_id) is None:
            self.db.add(GoldenCase(id=case_id, task_class=task_class, input_json=input_json,
                                   expected_json={**expected_json, "adjudicated_by": adjudicated_by,
                                                  "provenance": "HUMAN_ADJUDICATION"}, version="1"))
            self.db.commit()
        return {"golden_case_id": case_id, "adjudicated_by": adjudicated_by}


def _normalize_fixture(stem: str, index: int, item: dict) -> list[dict]:
    """Map the v1.7 fixture shapes onto golden cases without inventing labels."""
    if stem == "claim_epistemic_cases":
        return [{"task_class": "HEARSAY_CLASSIFICATION",
                 "input": {"text": item["text"]},
                 "expected": {"epistemic_status": item["expected_epistemic_status"],
                              "must_not_be_fact": item.get("must_not_be_fact", True)},
                 "provenance": f"{stem}.json[{index}]"}]
    if stem == "textual_variant_cases":
        payload = {k: v for k, v in item.items() if k != "case" and k != "expected"}
        return [{"task_class": "TEXTUAL_VARIANT", "input": {"case": item["case"], **payload},
                 "expected": {"variant_type": item["expected"]},
                 "provenance": f"{stem}.json[{index}]"}]
    if stem == "source_genealogy_cases":
        return [{"task_class": "SOURCE_GENEALOGY",
                 "input": {"sources": item.get("sources"), "relations": item.get("relations")},
                 "expected": {"independent_cluster_count": item.get("expected_independent_clusters")},
                 "provenance": f"{stem}.json[{index}]"}]
    if stem == "golden_cases":
        return [item]
    return []


def _compare(actual: dict, expected: dict) -> dict:
    diff = {"pass": True, "mismatches": [], "hallucinated_locator": False}
    tolerance = expected.get("tolerance") or {}
    for key, want in expected.items():
        if key in ("tolerance", "provenance", "adjudicated_by"):
            continue
        got = actual.get(key)
        if want is None:
            continue
        if isinstance(want, (int, float)) and isinstance(got, (int, float)):
            spread = float(tolerance.get(key, 0))
            if abs(float(got) - float(want)) > spread:
                diff["mismatches"].append({"field": key, "expected": want, "actual": got})
        elif isinstance(want, list):
            if sorted(map(str, got or [])) != sorted(map(str, want)):
                diff["mismatches"].append({"field": key, "expected": want, "actual": got})
        elif str(got) != str(want):
            if key == "variant_type" and got in _VARIANT_ALIASES.get(str(want), set()):
                continue
            diff["mismatches"].append({"field": key, "expected": want, "actual": got})
    if diff["mismatches"]:
        diff["pass"] = False
    locations = actual.get("source_location_ids") or []
    if any(str(loc).startswith(("None", "unknown")) for loc in locations):
        diff["hallucinated_locator"] = True
    return diff


_VARIANT_ALIASES = {"GENUINE_TEXTUAL_VARIANT": {"GENUINE_TEXTUAL_VARIANT"},
                    "OCR_ERROR_CANDIDATE": {"OCR_ERROR_CANDIDATE"}}


_BUILTIN_CASES = [
    {"task_class": "HEARSAY_CLASSIFICATION", "input": {"text": "聞賊衆十萬"},
     "expected": {"epistemic_status": "REPORTED", "must_not_be_fact": True},
     "provenance": "builtin"},
    {"task_class": "HEARSAY_CLASSIFICATION", "input": {"text": "或云其已死"},
     "expected": {"epistemic_status": "RUMORED", "must_not_be_fact": True},
     "provenance": "builtin"},
    {"task_class": "TEXTUAL_VARIANT", "input": {"case": "ocr_not_variant", "scan_truth": "三万",
                                               "ocr_text": "五万"},
     "expected": {"variant_type": "OCR_ERROR_CANDIDATE"}, "provenance": "builtin"},
    {"task_class": "TEXTUAL_VARIANT", "input": {"case": "real_variant", "version_a_scan": "三万",
                                               "version_b_scan": "五万"},
     "expected": {"variant_type": "GENUINE_TEXTUAL_VARIANT"}, "provenance": "builtin"},
    {"task_class": "SOURCE_GENEALOGY", "input": {"sources": ["A", "B", "C"],
                                                "relations": [["B", "COPIES", "A"], ["C", "CITES", "B"]]},
     "expected": {"independent_cluster_count": 1}, "provenance": "builtin"},
]
