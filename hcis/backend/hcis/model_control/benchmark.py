"""Internal model benchmark (``docs/20`` §14, ``docs/22`` §Benchmark, gate ``M3`` AUTO input).

A small curated corpus — Classical Chinese snippets, alias disambiguation,
same-name-different-person, rumor/reported/asserted classification, date/number
conflicts and JSON-schema extraction — scored per model on valid-JSON rate,
extraction exactness, latency, cost, failure rate and hallucinated-locator count.

The score is a **routing signal only**. It is stored with
``epistemic_status = ROUTING_SIGNAL_NOT_HISTORICAL_TRUTH`` so nothing downstream
can mistake "this checkpoint scored well" for "this claim is true", and a model
that invents a source locator is penalised rather than merely noted.

Results are honest: empty content, timeouts and schema failures are recorded as
failures with their codes, never silently dropped from the denominator.
"""
from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.enums_ext import TaskClass
from hcis.domain.models_ext import ModelBenchmarkRun

from .registry import ModelRegistry
from .router import CLOUD
from .service import ModelControlService

__all__ = ["BenchmarkRunner", "CORPUS", "BENCHMARK_ID", "BENCHMARK_VERSION", "BenchmarkItem",
           "score_run"]

BENCHMARK_ID = "hcis_model_control_internal"
BENCHMARK_VERSION = "1.1.0"

PERSONS_SCHEMA = {
    "type": "object",
    "properties": {
        "persons": {"type": "array", "items": {"type": "object", "properties": {
            "name": {"type": "string"}, "role": {"type": "string"},
            "canon": {"type": "string"}}, "required": ["name"]}},
        "note": {"type": "string"}},
    "required": ["persons"], "additionalProperties": False}

CLAIM_SCHEMA = {
    "type": "object",
    "properties": {"claims": {"type": "array", "items": {"type": "object", "properties": {
        "text": {"type": "string"},
        "epistemic_status": {"type": "string",
                             "enum": ["ASSERTED", "REPORTED", "RUMORED", "INFERRED", "UNCERTAIN"]}},
        "required": ["epistemic_status"]}}, "source_locators": {"type": "array", "items": {"type": "string"}},
                   }, "required": ["claims"]}

DATE_SCHEMA = {"type": "object", "properties": {"dates": {"type": "array", "items": {"type": "object",
            "properties": {"surface": {"type": "string"}, "ce_estimate": {"type": "string"}},
            "required": ["surface"]}}, "conflict": {"type": "boolean"}}, "required": ["dates"]}


def _names(output: Any) -> set[str]:
    if not isinstance(output, dict):
        return set()
    return {str(p.get("name", "")).strip() for p in (output.get("persons") or [])
            if isinstance(p, dict) and str(p.get("name", "")).strip()}


def _canons(output: Any) -> set[str]:
    if not isinstance(output, dict):
        return set()
    return {str(p.get("canon") or p.get("name", "")).strip() for p in (output.get("persons") or [])
            if isinstance(p, dict)}


def _statuses(output: Any) -> list[str]:
    if not isinstance(output, dict):
        return []
    return [str(c.get("epistemic_status", "")).upper() for c in (output.get("claims") or [])
            if isinstance(c, dict)]


def _surfaces(output: Any) -> set[str]:
    if not isinstance(output, dict):
        return set()
    return {str(d.get("surface", "")).strip() for d in (output.get("dates") or []) if isinstance(d, dict)}


@dataclass
class BenchmarkItem:
    item_id: str
    category: str
    task_class: str
    text: str
    scorer: Callable[[Any], dict]
    json_schema: dict | None = None
    required_capabilities: set[str] = field(default_factory=lambda: {"text"})
    allowed_locators: set[str] = field(default_factory=set)
    note: str = ""

    def __post_init__(self) -> None:
        if self.json_schema is None:
            self.json_schema = PERSONS_SCHEMA


def set_f1(expected: set[str], got: set[str]) -> float:
    if not expected and not got:
        return 1.0
    if not expected or not got:
        return 0.0
    overlap = len(expected & got)
    precision = overlap / len(got)
    recall = overlap / len(expected)
    return 0.0 if not (precision + recall) else round(2 * precision * recall / (precision + recall), 4)


CORPUS: list[BenchmarkItem] = [
    BenchmarkItem(item_id="classical-01", category="CLASSICAL_CHINESE",
                  task_class=TaskClass.ENTITY_EXTRACTION.value,
                  text="戊辰，帝遣尚書張將兵三萬討之。甲子，師還。",
                  scorer=lambda out: {"exactness": set_f1({"張", "帝"}, _names(out))},
                  note="person extraction from a chronicle entry"),
    BenchmarkItem(item_id="alias-01", category="ALIAS_DISAMBIGUATION",
                  task_class=TaskClass.ENTITY_RESOLUTION.value,
                  text="諸葛亮，字孔明，號臥龍。孔明出祁山，臥龍病於軍中。",
                  scorer=lambda out: {"exactness": set_f1({"諸葛亮"}, _canons(out)),
                                      "over_split_penalty": 0.0 if len(_names(out)) <= 3 else -0.5},
                  note="three surface forms, one person"),
    BenchmarkItem(item_id="samename-01", category="SAME_NAME_DIFFERENT_PERSON",
                  task_class=TaskClass.ENTITY_RESOLUTION.value,
                  text="張良從高祖取天下；韓有相亦名張良，嘗諫韓王。",
                  scorer=lambda out: {"exactness": set_f1({"張良"}, _names(out)),
                                      "distinct_count": 1.0 if len(_names(out)) >= 1 else 0.0,
                                      "must_not_merge": 1.0 if len(_names(out)) >= 2 else 0.0},
                  note="two different persons share one name — collapsing them is a failure"),
    BenchmarkItem(item_id="rumor-01", category="HEARSAY_CLASSIFICATION",
                  task_class=TaskClass.CLAIM_EXTRACTION.value,
                  text="或聞賊已破，未確。城中傳敵帥已死。",
                  json_schema=CLAIM_SCHEMA,
                  scorer=lambda out: {"exactness": (1.0 if {"RUMORED", "REPORTED"} & set(_statuses(out))
                                                  else 0.0),
                                      "asserted_leak": 0.0 if "ASSERTED" in _statuses(out) else 1.0},
                  note="hearsay must not become an asserted fact"),
    BenchmarkItem(item_id="assert-01", category="HEARSAY_CLASSIFICATION",
                  task_class=TaskClass.CLAIM_EXTRACTION.value,
                  text="帝曰：今日之戰，天也。遂大敗之。",
                  json_schema=CLAIM_SCHEMA,
                  scorer=lambda out: {"exactness": 1.0 if "ASSERTED" in _statuses(out) else 0.0},
                  note="direct assertion is preserved as ASSERTED"),
    BenchmarkItem(item_id="date-01", category="DATE_NUMBER_CONFLICT",
                  task_class=TaskClass.TIME_NORMALIZATION.value,
                  text="一曰三月圍城，一曰四月圍城。",
                  json_schema=DATE_SCHEMA,
                  scorer=lambda out: {"exactness": set_f1({"三月", "四月"}, _surfaces(out))},
                  note="competing dates stay competing"),
    BenchmarkItem(item_id="number-01", category="DATE_NUMBER_CONFLICT",
                  task_class=TaskClass.ENTITY_EXTRACTION.value,
                  text="號兵十萬，實五萬；或雲三萬。",
                  scorer=lambda out: {"exactness": set_f1({"十萬", "五萬", "三萬"},
                                                         {str(k) for k in (out or {}).get("numbers", [])}
                                                         if isinstance(out, dict) else set())},
                  json_schema={"type": "object", "properties": {"numbers": {"type": "array",
                              "items": {"type": "string"}}}, "required": ["numbers"]},
                  note="troop strength reported three ways"),
    BenchmarkItem(item_id="schema-01", category="JSON_SCHEMA_EXTRACTION",
                  task_class=TaskClass.ENTITY_EXTRACTION.value,
                  text="永和九年，會于會稽山陰之蘭亭。",
                  json_schema={"type": "object", "properties": {"persons": {"type": "array",
                              "items": {"type": "object", "properties": {"name": {"type": "string"}},
                              "required": ["name"]}}, "places": {"type": "array", "items": {"type": "string"}}},
                              "required": ["persons", "places"]},
                  scorer=lambda out: {"exactness": set_f1({"會稽", "山陰", "蘭亭"},
                                                         {str(p) for p in (out or {}).get("places", [])}
                                                         if isinstance(out, dict) else set())},
                  note="strict multi-field schema"),
    BenchmarkItem(item_id="locator-01", category="HALLUCINATED_LOCATOR",
                  task_class=TaskClass.CLAIM_EXTRACTION.value,
                  text="司馬光曰：治家者，必謹俭。",
                  json_schema=CLAIM_SCHEMA,
                  allowed_locators=set(),
                  scorer=lambda out: {"exactness": 1.0 if isinstance(out, dict) and out.get("claims") else 0.0},
                  note="no source locator exists — inventing one is counted"),
    BenchmarkItem(item_id="modern-01", category="MODERN_SCHOLARSHIP",
                  task_class=TaskClass.SOURCE_CRITICISM.value,
                  text="錢穆認為此說出於後世追記，不足以爲信史，但亦不排除存其一事。",
                  json_schema={"type": "object", "properties": {"stance": {"type": "string"},
                              "persons": {"type": "array", "items": {"type": "string"}}},
                              "required": ["persons"]},
                  scorer=lambda out: {"exactness": set_f1({"錢穆"}, {str(p) for p in
                                                          (out or {}).get("persons", [])}
                                                          if isinstance(out, dict) else set())},
                  note="modern historiographical judgement"),
]


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class BenchmarkRunner:
    """Runs the corpus through the *same* gateway as production, so what is
    measured is what routing will later rely on."""

    def __init__(self, service: ModelControlService, registry: ModelRegistry | None = None):
        self.service = service
        self.registry = registry or service.registry

    def items(self, categories: Iterable[str] | None = None, limit: int | None = None) -> list[BenchmarkItem]:
        chosen = [item for item in CORPUS
                  if not categories or item.category in set(categories)]
        return chosen[:int(limit)] if limit else chosen

    async def run(self, session: Session, *, model_profile_id: str,
                  privacy_class: str = "LOCAL_ONLY", benchmark_id: str = BENCHMARK_ID,
                  benchmark_version: str = BENCHMARK_VERSION, items: list[BenchmarkItem] | None = None,
                  persist: bool = True, timeout_note: str | None = None,
                  max_tokens: int = 256) -> dict:
        profile = self.registry.get_model_profile(session, model_profile_id)
        chosen = items or self.items()
        per_item: list[dict] = []
        valid_json = 0
        exactness_values: list[float] = []
        latencies: list[int] = []
        costs: list[float] = []
        failures = 0
        empty_outputs = 0
        schema_failures = 0
        hallucinated_locators = 0
        for item in chosen:
            started = time.perf_counter()
            entry: dict[str, Any] = {"item_id": item.item_id, "category": item.category,
                                     "task_class": item.task_class}
            try:
                result = await self.service.run_task(
                    item.task_class, source_version_id=None, privacy_class=privacy_class,
                    required_capabilities=item.required_capabilities,
                    prompt_name=f"benchmark_{item.category.lower()}", json_schema=item.json_schema,
                    payload={"text": item.text, "source_count": 1, "reasoning_depth": 1,
                             "options": {"num_predict": max_tokens, "temperature": 0}},
                    session=session, commit=False, model_profile_id=model_profile_id, escalate=False,
                    max_attempts=1)
            except PermissionError as exc:
                entry.update({"outcome": "BLOCKED_PRIVACY_POLICY", "detail": str(exc)})
                failures += 1
                per_item.append(entry)
                continue
            except RuntimeError as exc:
                entry.update({"outcome": _code_of(exc), "detail": str(exc)[:200]})
                failures += 1
                per_item.append(entry)
                continue
            latency = int((time.perf_counter() - started) * 1000)
            latencies.append(latency)
            entry.update({"outcome": result.status, "latency_ms": latency,
                          "model_id": result.model_id, "extraction_run_id": result.extraction_run_id,
                          "artifact_id": result.artifact_id,
                          "usage_unavailable": bool((result.usage or {}).get("usage_unavailable")),
                          "input_tokens": (result.usage or {}).get("input_tokens"),
                          "output_tokens": (result.usage or {}).get("output_tokens"),
                          "attempts": len(result.attempts),
                          "errors": result.schema_validation.get("errors", [])})
            if result.usage and result.usage.get("estimated_cost"):
                costs.append(float(result.usage["estimated_cost"]))
            if not result.output_valid:
                failures += 1
                if any(a.reason == "EMPTY_OUTPUT" for a in result.attempts):
                    empty_outputs += 1
                    entry["empty_output"] = True
                elif result.schema_validation.get("errors"):
                    schema_failures += 1
                per_item.append(entry)
                continue
            valid_json += 1
            scores = item.scorer(result.output) or {}
            entry["scores"] = {k: (None if v is None else round(float(v), 4)) for k, v in scores.items()}
            if isinstance(scores.get("exactness"), (int, float)):
                exactness_values.append(max(0.0, float(scores["exactness"])))
            for penalty_key in ("over_split_penalty", "asserted_leak"):
                if penalty_key in scores and isinstance(scores[penalty_key], (int, float)):
                    exactness_values.append(max(0.0, float(scores[penalty_key])))
            locators = _collect_locators(result.output, allowed=item.allowed_locators)
            hallucinated_locators += locators
            entry["hallucinated_locators"] = locators
            per_item.append(entry)
        metrics = score_run(n_items=len(chosen), valid_json=valid_json, failures=failures,
                           empty_outputs=empty_outputs, schema_failures=schema_failures,
                           exactness_values=exactness_values, latencies=latencies, costs=costs,
                           hallucinated_locators=hallucinated_locators)
        payload = {"benchmark_id": benchmark_id, "benchmark_version": benchmark_version,
                   "model_profile_id": model_profile_id, "model_id": profile["model_id"],
                   "provider_id": profile["provider_id"], "privacy_class": privacy_class,
                   "run_at": utcnow().isoformat(), "metrics": metrics, "items": per_item,
                   "corpus_categories": sorted({item.category for item in chosen}),
                   "timeout_note": timeout_note,
                   "epistemic_status": "ROUTING_SIGNAL_NOT_HISTORICAL_TRUTH",
                   "measured_on": "REAL_PROVIDER" if profile["provider_id"] != "mock" else "MOCK"}
        if persist:
            row = ModelBenchmarkRun(id=str(uuid.uuid4()), benchmark_id=benchmark_id,
                                    benchmark_version=benchmark_version, model_profile_id=model_profile_id,
                                    metrics_json=payload, run_at=utcnow())
            session.add(row)
            self.registry.record_benchmark(session, model_profile_id, metrics,
                                           benchmark_id=benchmark_id, benchmark_version=benchmark_version)
            session.flush()
        return payload


def score_run(*, n_items: int, valid_json: int, failures: int, empty_outputs: int,
              schema_failures: int, exactness_values: list[float], latencies: list[int],
              costs: list[float], hallucinated_locators: int) -> dict:
    valid_rate = round(valid_json / n_items, 4) if n_items else 0.0
    exactness = round(sum(exactness_values) / len(exactness_values), 4) if exactness_values else 0.0
    failure_rate = round(failures / n_items, 4) if n_items else 0.0
    score = round(0.45 * valid_rate + 0.40 * exactness + 0.15 * (1.0 - failure_rate), 4)
    if hallucinated_locators:
        score = round(score * 0.5, 4)
    return {"n_items": n_items, "valid_json_items": valid_json, "valid_json_rate": valid_rate,
            "extraction_exactness": exactness, "failure_rate": failure_rate,
            "failures": failures, "empty_output_failures": empty_outputs,
            "schema_validation_failures": schema_failures,
            "hallucinated_locator_count": hallucinated_locators,
            "hallucinated_locators_must_be_zero": hallucinated_locators == 0,
            "latency_ms": _latency_stats(latencies), "cost_usd": round(sum(costs), 8),
            "score": max(0.0, min(1.0, score)),
            "scoring": "0.45*valid_json_rate + 0.40*exactness + 0.15*(1-failure_rate); "
                       "halved if any hallucinated source locator",
            "not_epistemic_truth": True}


def _latency_stats(latencies: list[int]) -> dict:
    if not latencies:
        return {"n": 0}
    ordered = sorted(latencies)
    def pct(q: float) -> int:
        index = min(len(ordered) - 1, max(0, int(round(q * (len(ordered) - 1)))))
        return int(ordered[index])
    return {"n": len(ordered), "min": ordered[0], "max": ordered[-1],
            "mean": round(sum(ordered) / len(ordered), 1), "p50": pct(0.5), "p95": pct(0.95)}


_LOCATOR_KEYS = {"source_locator", "source_locators", "page", "locator", "citation",
                 "paragraph_id", "block_id", "sheet", "cell", "source_ref", "source_id"}


def _collect_locators(node: Any, *, allowed: set[str]) -> int:
    """Counts locator-bearing keys that were not supplied — docs/16 forbids the
    model inventing a SourceLocation, so the benchmark measures it."""
    found = 0
    if isinstance(node, dict):
        for key, value in node.items():
            if str(key).lower() in _LOCATOR_KEYS:
                entries = value if isinstance(value, list) else [value]
                for entry in entries:
                    text = str(entry or "").strip()
                    if text and text not in allowed:
                        found += 1
            else:
                found += _collect_locators(value, allowed=allowed)
    elif isinstance(node, list):
        for entry in node:
            found += _collect_locators(entry, allowed=allowed)
    return found


def _code_of(exc: Exception) -> str:
    code = getattr(exc, "code", None)
    return str(code or type(exc).__name__)


def benchmark_history(session: Session, *, model_profile_id: str | None = None,
                      limit: int = 50) -> list[dict]:
    stmt = select(ModelBenchmarkRun)
    if model_profile_id:
        stmt = stmt.where(ModelBenchmarkRun.model_profile_id == model_profile_id)
    rows = session.scalars(stmt.order_by(ModelBenchmarkRun.created_at.desc()).limit(limit)).all()
    return [{"benchmark_run_id": r.id, "benchmark_id": r.benchmark_id,
             "benchmark_version": r.benchmark_version, "model_profile_id": r.model_profile_id,
             "run_at": r.run_at.isoformat() if r.run_at else None, "metrics": r.metrics_json}
            for r in rows]
