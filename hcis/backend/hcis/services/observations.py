"""CSV/XLSX historical datasets into the Observation pipeline.

A table row is a source location just like a paragraph is: every Observation
keeps its sheet, row, column and cell, and the original cell string is never
overwritten by a parsed number (docs/07, Gate G8).
"""
from __future__ import annotations

import csv
import re
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.enums import ObservationType
from hcis.services import upsert
from hcis.core.enums_ext import CandidateStatus, GapType, NormalizationChangeType, TaskClass
from hcis.core.ids import det_id
from hcis.domain.models import (AuditEvent, DependencyEdge, Observation, SourceLocation)
from hcis.domain.models_ext import (DatasetIngestReport, ExtractionRun, ProxyInterpretation)
from hcis.services import edges
from hcis.services.source_vault import SourceVaultService

ROLE_SYNONYMS = {
    "time": ["year", "date", "time", "period", "年", "年代", "年份", "年號", "年号", "年度", "日期",
             "時", "時間", "时期", "期間", "岁", "歲", "紀", "西元", "公元", "干支", "月", "日"],
    "time_end": ["end_year", "to_year", "止", "截止", "截至", "末年"],
    "place": ["place", "location", "region", "county", "prefecture", "country", "nation", "地理", "地方",
              "地", "地点", "地點", "所在", "府", "州", "縣", "县", "州縣", "府縣", "府名", "州名", "縣名",
              "省名", "地名", "區", "区域", "區域", "地區", "省分", "省", "國", "國家", "国家", "政區",
              "直隸", "籍隸"],
    "group": ["group", "population_group", "class", "status", "群体", "組別", "身分", "身份", "户等",
              "戶等", "等第", "色役", "民種"],
    "variable": ["variable", "indicator", "item", "category", "指标", "指標", "項目", "名目", "變數",
                 "戶口", "户口", "戶數", "户数", "口數", "口数", "人口", "田土", "田地", "稅糧",
                 "粮饷", "糴价", "米價", "物價", "價額"],
    "value": ["value", "amount", "number", "count", "數", "数", "數值", "数値", "額", "值", "數量",
              "總數", "总数", "總額", "實數", "數額", "金額"],
    "value_min": ["min", "low", "minimum", "下限", "最低"],
    "value_max": ["max", "high", "maximum", "上限", "最高"],
    "unit": ["unit", "units", "單位", "单位", "単位", "計量單位", "计量单位"],
    "definition": ["definition", "description", "note", "notes", "釋義", "释义", "定义", "說明",
                   "说明", "按語", "考釋", "注", "小注", "備註", "附註", "備考", "註釋"],
    "observation_type": ["observation_type", "type", "kind", "類型", "类型", "性质", "性質"],
    "source_note": ["source", "provenance", "資料來源", "出处", "出處", "資料"],
}

ADMINISTRATIVE_MARKERS = ["戶", "户", "籍", "冊", "册", "額", "额", "编审", "審", "奏銷", "奏销",
                          "dereg", "registered", "taxable", "納粮", "丁口"]
PROXY_MARKERS = ["proxy", "樹輪", "树轮", "tree_ring", "石笋", "湖芯", "冰芯", "index", "指數", "代理"]
ESTIMATE_MARKERS = ["估", "約", "约", "estimate", "approx"]

POPULATION_VARIABLES = ["population", "人口", "戶口", "户口", "戶數", "户数", "丁口", "人丁", "民數"]


def infer_role(header: str) -> tuple[str, float]:
    normalized = re.sub(r"[\s_\-()（）]", "", str(header or "")).lower()
    if not normalized:
        return "unknown", 0.0
    for role, synonyms in ROLE_SYNONYMS.items():
        for synonym in synonyms:
            token = synonym.lower()
            if normalized == token:
                return role, 0.95
            if token and token in normalized and len(token) >= 2:
                return role, 0.7
            if normalized in token and len(normalized) >= 2:
                return role, 0.6
    return "unknown", 0.0


class StructuredObservationService:
    def __init__(self, db: Session):
        self.db = db

    # --------------------------------------------------------------------- reading
    def _adapter(self):
        try:
            from hcis.adapters.registry import get_adapter
            adapter = get_adapter("structured_dataset")
            if adapter is not None:
                return adapter
        except Exception:
            pass
        return None

    def read_table(self, path: Path, sheet: str | None = None) -> dict:
        """Prefer the locked structured adapter; fall back to openpyxl/pandas so
        the pipeline is never blocked by adapter wiring."""
        adapter = self._adapter()
        if adapter is not None:
            try:
                parsed = adapter.parse(str(path), mapping=None)
                if isinstance(parsed, dict) and parsed.get("tables"):
                    return parsed
            except Exception as exc:
                self._record_adapter_failure(path, exc)
        return _native_read(path, sheet)

    def _record_adapter_failure(self, path: Path, exc: Exception) -> None:
        self.db.add(AuditEvent(id=det_id("audit", "adapter", str(path), str(exc)[:60]),
                               event_type="ADAPTER_FALLBACK", actor="SYSTEM", object_ref=str(path),
                               details_json={"error": f"{type(exc).__name__}: {exc}"[:200],
                                             "fallback": "native_reader"}))
        self.db.commit()

    # -------------------------------------------------------------------- mapping
    def infer_mapping(self, table: dict) -> dict:
        headers = table.get("headers") or []
        mapping = {}
        for index, header in enumerate(headers):
            role, confidence = infer_role(header)
            mapping[str(header)] = {"column_index": index, "role": role, "confidence": confidence,
                                    "inferred_by": "header_synonym_v1"}
        value_columns = [h for h, meta in mapping.items() if meta["role"] == "value"]
        wide_value_columns = [h for h, meta in mapping.items() if meta["role"] == "unknown"]
        return {"headers": headers, "mapping": mapping, "layout": "long" if value_columns else "wide",
                "candidate_value_columns": value_columns or wide_value_columns,
                "unresolved_headers": [h for h, m in mapping.items() if m["role"] == "unknown"]}

    # ---------------------------------------------------------------------- ingest
    def ingest(self, source_version_id: str, mapping: dict | None = None,
               sheet: str | None = None) -> dict:
        version = self.db.get(_model().SourceVersion, source_version_id)
        if version is None:
            raise KeyError(source_version_id)
        path = _source_bytes(self.db, version)
        if not path.exists():
            raise FileNotFoundError(f"vault bytes missing for {source_version_id}: {path}")
        payload = self.read_table(path, sheet=sheet)
        tables = payload.get("tables") or [payload]
        run = self._start_run(source_version_id)
        totals = {"observations": 0, "rows": 0, "parse_errors": 0, "unresolved_time": 0,
                  "unresolved_place": 0, "unresolved_unit": 0, "sheets": 0, "administrative": 0,
                  "proxy": 0, "estimate": 0, "direct": 0, "duplicate_candidates": 0,
                  "unit_conflicts": [], "missingness": {}}
        seen_signatures: set[tuple] = set()
        for table in tables:
            sheet_name = table.get("sheet") or table.get("name") or "table"
            totals["sheets"] += 1
            inferred = self.infer_mapping(table)
            effective = self._merge_mapping(inferred, mapping)
            for row in table.get("rows") or []:
                totals["rows"] += 1
                try:
                    created = self._write_row(source_version_id, sheet_name, row, effective, totals,
                                              seen_signatures)
                    totals["observations"] += created
                except Exception as exc:
                    totals["parse_errors"] += 1
                    totals.setdefault("row_errors", []).append(
                        {"row": row.get("row_index"), "error": f"{type(exc).__name__}: {exc}"[:160]})
        self._finish_run(run, totals)
        report_id = self._report(source_version_id, totals, mapping or inferred.get("mapping"))
        return {"status": "SUCCEEDED" if not totals["parse_errors"] else "DEGRADED",
                "report_id": report_id, **{k: v for k, v in totals.items() if k != "row_errors"},
                "row_errors": totals.get("row_errors", [])[:20], "mapping": effective}

    def _merge_mapping(self, inferred: dict, override: dict | None) -> dict:
        if not override:
            return inferred
        merged = {"headers": inferred["headers"], "mapping": dict(inferred["mapping"]),
                  "layout": inferred["layout"], "candidate_value_columns":
                      inferred["candidate_value_columns"], "unresolved_headers": []}
        for header, role in override.items():
            if header in merged["mapping"]:
                merged["mapping"][header] = {**merged["mapping"][header],
                                             "role": role if isinstance(role, str) else role.get("role"),
                                             "confidence": 1.0, "inferred_by": "USER_OVERRIDE"}
        value_cols = [h for h, m in merged["mapping"].items() if m["role"] == "value"]
        if value_cols:
            merged["candidate_value_columns"] = value_cols
            merged["layout"] = "long"
        return merged

    def _write_row(self, source_version_id: str, sheet: str, row: dict, mapping: dict,
                   totals: dict, seen: set) -> int:
        row_index = row.get("row_index")
        cells = row.get("cells") or {}
        roles = {header: meta["role"] for header, meta in mapping["mapping"].items()}
        base = {"time": _first(_get(cells, roles, "time")), "time_end": _first(_get(cells, roles, "time_end")),
                "place": _first(_get(cells, roles, "place")), "group": _first(_get(cells, roles, "group")),
                "definition": " / ".join(_get(cells, roles, "definition")),
                "source_note": " / ".join(_get(cells, roles, "source_note")),
                "declared_type": _first(_get(cells, roles, "observation_type"))}
        value_headers = mapping["candidate_value_columns"] if mapping["layout"] == "wide" \
            else [h for h, role in roles.items() if role == "value"]
        variable_default = _first(_get(cells, roles, "variable"))
        created = 0
        for header in value_headers:
            original_value = cells.get(header)
            if original_value in (None, ""):
                continue
            column_index = mapping["mapping"].get(header, {}).get("column_index")
            variable = variable_default or (header if mapping["layout"] == "wide" else "value")
            unit = _first(_get(cells, roles, "unit")) or _unit_from_text(str(original_value))
            parsed = _parse_number(str(original_value))
            location_id = det_id("loc-cell", source_version_id, sheet, row_index, column_index, header)
            if self.db.get(SourceLocation, location_id) is None:
                self.db.add(SourceLocation(
                    id=location_id, source_version_id=source_version_id, sheet=sheet,
                    row=row_index, column=column_index,
                    cell=_cell_reference(row_index, column_index), quote_hash=_quote_hash(str(original_value)),
                    locator_json={"granularity": "CELL", "table": sheet, "column_header": header}))
                self.db.flush()
            signature = (source_version_id, sheet, variable, str(original_value), base.get("time"),
                         base.get("place"))
            if signature in seen:
                totals["duplicate_candidates"] += 1
                continue
            seen.add(signature)
            observation_type, reason = classify_observation(
                str(variable) + " " + str(base["definition"]) + " " + str(original_value),
                unit, base["declared_type"])
            key = det_id("observation", source_version_id, sheet, row_index, header, variable)
            if upsert.ensure_row(self.db, Observation(
                    id=key, source_location_id=location_id, variable=str(variable),
                    original_value_json={"raw": str(original_value), "column_header": header,
                                         "source_note": base["source_note"]},
                    parsed_value_json={"value": parsed, "min": _parse_number(_first(_get(cells, roles, "value_min"))),
                                       "max": _parse_number(_first(_get(cells, roles, "value_max"))),
                                       "conversion_status": "UNNORMALIZED"},
                    unit_original=unit, unit_normalized=None, definition=base["definition"] or reason,
                    time_start=_normalize_time(base["time"]), time_end=_normalize_time(base["time_end"]),
                    place_ref=base["place"], group_ref=base["group"], observation_type=observation_type,
                    coverage=base["definition"][:400] if base["definition"] else None,
                    uncertainty_json={"basis": reason, "declared_type": base["declared_type"],
                                      "parsed": parsed is not None},
                    confidence=0.85 if parsed is not None else 0.6), key):
                edges.ensure_edge(self.db, key, location_id, "OBSERVED_AT")
                created += 1
                totals[{"ADMINISTRATIVE": "administrative", "PROXY": "proxy", "ESTIMATE": "estimate",
                        "DIRECT": "direct"}[observation_type]] += 1
                if observation_type == ObservationType.PROXY.value:
                    self._add_proxy_interpretation(key, variable, base)
            if not base["time"]:
                totals["unresolved_time"] += 1
            if not base["place"]:
                totals["unresolved_place"] += 1
            if not unit:
                totals["unresolved_unit"] += 1
            elif unit and unit not in str(totals.setdefault("units_seen", [])):
                totals.setdefault("units_seen", []).append(unit)
        return created

    def _add_proxy_interpretation(self, observation_id: str, variable, base: dict) -> None:
        target = _proxy_target(str(variable) + " " + str(base["definition"]))
        self.db.add(ProxyInterpretation(
            id=det_id("proxy-interp", observation_id, target), proxy_observation_id=observation_id,
            target_variable=target, interpretation_method="UNVALIDATED_PROXY_MAPPING",
            assumptions_json=["the proxy is assumed to respond monotonically to the target variable",
                              "local calibration for this period and place has not been established"],
            value_json={"status": "NOT_DERIVED"}, confidence=0.0,
            uncertainty_json={"reason": "proxy relationship uncalibrated; kept as a candidate"},
            status=CandidateStatus.CANDIDATE.value))

    # ------------------------------------------------------------------- reporting
    def _report(self, source_version_id: str, totals: dict, mapping) -> str:
        # one report per ingest run, keyed to the second: a re-run inside the same
        # second overwrites its own report instead of dying on a UNIQUE collision
        # (which used to fail the whole OBSERVATION stage after a derived reset)
        report_id = det_id("dataset-report", source_version_id,
                           datetime.now(timezone.utc).isoformat()[:19])
        fields = dict(
            id=report_id, source_version_id=source_version_id, row_count=totals["rows"],
            observation_count=totals["observations"], parse_error_count=totals["parse_errors"],
            missingness_json={k: v for k, v in totals.items() if k.startswith("unresolved")},
            duplicate_candidates_json=[{"count": totals["duplicate_candidates"]}],
            unit_conflicts_json=[{"unit": u} for u in totals.get("unit_conflicts", [])],
            unresolved_time_count=totals["unresolved_time"],
            unresolved_place_count=totals["unresolved_place"],
            unresolved_unit_count=totals["unresolved_unit"],
            mapping_json=mapping if isinstance(mapping, dict) else {"mapping": mapping},
            quality_json={k: v for k, v in totals.items()
                          if k in ("administrative", "proxy", "estimate", "direct", "sheets")})
        existing = self.db.get(DatasetIngestReport, report_id)
        if existing is None:
            self.db.add(DatasetIngestReport(**fields))
        else:
            for key, value in fields.items():
                if key != "id":
                    setattr(existing, key, value)
        self.db.commit()
        return report_id

    def preview(self, source_version_id: str, sheet: str | None = None, limit: int = 50) -> dict:
        version = self.db.get(_model().SourceVersion, source_version_id)
        if version is None:
            raise KeyError(source_version_id)
        payload = self.read_table(_source_bytes(self.db, version), sheet=sheet)
        tables = payload.get("tables") or [payload]
        first = tables[0]
        inferred = self.infer_mapping(first)
        observations = self.db.scalars(select(Observation).where(
            Observation.source_location_id.in_(select(SourceLocation.id).where(
                SourceLocation.source_version_id == source_version_id)))).all()
        report = self.db.scalars(select(DatasetIngestReport).where(
            DatasetIngestReport.source_version_id == source_version_id).order_by(
            DatasetIngestReport.created_at.desc())).first()
        rows = first.get("rows") or []
        headers = inferred["headers"] or []
        # one entry per column, in the shape the dataset reader renders
        mapping_rows = []
        for header, meta in (inferred["mapping"] or {}).items():
            role = meta.get("role")
            column_type = next((o.observation_type for o in observations
                                if str((o.original_value_json or {}).get("column_header")) == str(header)),
                               None)
            mapping_rows.append({
                "variable": str(header), "column_index": meta.get("column_index"),
                "role": role, "value_column": header if role == "value" else None,
                "time_column": header if role == "time" else None,
                "place_column": header if role == "place" else None,
                "unit_column": header if role == "unit" else None,
                "group_column": header if role == "group" else None,
                "definition_column": header if role == "definition" else None,
                "observation_type": column_type or "UNKNOWN",
                "confidence": meta.get("confidence"),
                "status": "UNKNOWN" if role == "unknown" else "INFERRED",
                "inferred_by": meta.get("inferred_by")})
        quality = []
        if report is not None:
            summary = _report_dict(report)
            quality.append({"code": "ROW_COUNT", "message": f"{summary['row_count']} rows read",
                            "rows_affected": summary["row_count"]})
            for key, label in (("unresolved_time", "時間未解析"), ("unresolved_place", "地點未解析"),
                               ("unresolved_unit", "單位未解析")):
                if summary.get(key):
                    quality.append({"code": key.upper(), "message": f"{label} {summary[key]} 列",
                                    "rows_affected": summary[key]})
            if summary.get("parse_error_count"):
                quality.append({"code": "PARSE_ERRORS", "message": f"{summary['parse_error_count']} 列讀取失敗",
                                "rows_affected": summary["parse_error_count"]})
        return {"source_version_id": source_version_id,
                "sheets": [{"name": t.get("sheet") or t.get("name") or f"table{i + 1}",
                            "row_count": len(t.get("rows") or []),
                            "column_count": len(t.get("headers") or headers)}
                           for i, t in enumerate(tables)],
                "headers": headers,
                "table_preview": {"sheet": (tables[0].get("sheet") or tables[0].get("name") or "table"),
                                  "header": list(headers),
                                  "rows": [[(row.get("cells") or {}).get(h) for h in headers] for row in rows[:limit]],
                                  "row_indices": [row.get("row_index") for row in rows[:limit]],
                                  "total_rows": sum(len(t.get("rows") or []) for t in tables)},
                "inferred_mapping": mapping_rows, "layout": inferred["layout"],
                "unresolved_headers": inferred["unresolved_headers"],
                "rows_preview": rows[:limit],
                "observation_count": len(observations),
                "unresolved": {"time": sum(1 for o in observations if not o.time_start),
                               "place": sum(1 for o in observations if not o.place_ref),
                               "unit": sum(1 for o in observations if not o.unit_original)},
                "ingest_report": _report_dict(report) if report else None,
                "quality_report": quality}

    def cell_of(self, observation_id: str) -> dict:
        observation = self.db.get(Observation, observation_id)
        if observation is None:
            raise KeyError(observation_id)
        location = self.db.get(SourceLocation, observation.source_location_id)
        return {"observation_id": observation_id, "sheet": location.sheet, "row": location.row,
                "column": location.column, "cell": location.cell,
                "original_value": observation.original_value_json,
                "source_version_id": location.source_version_id}

    def _start_run(self, source_version_id: str) -> ExtractionRun:
        from hcis.core.versions import build_versions
        run = ExtractionRun(id=det_id("run", "structured", source_version_id,
                                      datetime.now(timezone.utc).isoformat()),
                            task_class=TaskClass.TABLE_SEMANTIC_MAPPING.value,
                            source_version_id=source_version_id, status="RUNNING",
                            parser_version="structured-native-1",
                            extraction_schema_version=build_versions()["extraction_schema_version"],
                            application_version=build_versions()["application_version"])
        self.db.add(run)
        self.db.commit()
        return run

    def _finish_run(self, run: ExtractionRun, totals: dict) -> None:
        run.counts_json = {k: v for k, v in totals.items() if isinstance(v, int)}
        run.status = "SUCCEEDED" if not totals["parse_errors"] else "DEGRADED"
        run.finished_at = datetime.now(timezone.utc)
        self.db.commit()


def classify_observation(context: str, unit: str | None, declared: str | None) -> tuple[str, str]:
    """Decide DIRECT / PROXY / ADMINISTRATIVE / ESTIMATE honestly.

    Registered-population figures must stay ADMINISTRATIVE — treating a tax
    register as a census of real people is the specific error this guards.
    """
    text = context or ""
    lowered = text.lower()
    if declared:
        candidate = str(declared).strip().upper()
        if candidate in {o.value for o in ObservationType}:
            return candidate, f"declared observation_type={candidate}"
    if any(marker.lower() in lowered for marker in PROXY_MARKERS):
        return ObservationType.PROXY.value, "measurement is a proxy indicator, not the target variable"
    if any(marker in text for marker in ADMINISTRATIVE_MARKERS):
        return ObservationType.ADMINISTRATIVE.value, ("figure comes from registration/book-keeping "
                                                     "and is not a direct count of the phenomenon")
    if any(marker.lower() in lowered for marker in ESTIMATE_MARKERS):
        return ObservationType.ESTIMATE.value, "figure is qualified as an approximation"
    return ObservationType.DIRECT.value, "stated directly"


def is_population_variable(variable: str) -> bool:
    return any(token in str(variable).lower() for token in POPULATION_VARIABLES)


def _proxy_target(text: str) -> str:
    if any(token in text for token in ["樹輪", "tree_ring", "輪寬", "年輪"]):
        return "climate_moisture_temperature"
    if "石笋" in text or "stalagmite" in text.lower():
        return "precipitation"
    if "湖芯" in text:
        return "hydroclimate"
    return "unspecified_target_variable"


def _get(cells: dict, roles: dict[str, str], role: str) -> list:
    return [cells.get(header) for header, header_role in roles.items()
            if header_role == role and cells.get(header) not in (None, "")]


def _first(values: list):
    clean = [v for v in values if v not in (None, "")]
    return clean[0] if clean else None


def _parse_number(value) -> float | int | None:
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return value
    text = str(value).replace(",", "").replace("，", "").strip()
    match = re.search(r"-?\d+(?:\.\d+)?", text)
    if not match:
        from hcis.services.extraction import parse_cjk_number
        parsed = parse_cjk_number(re.sub(r"[^\u4e00-\u9fff〇]", "", text))
        return parsed
    number = float(match.group(0))
    return int(number) if number.is_integer() else number


def _unit_from_text(text: str) -> str | None:
    match = re.search(r"(石|斗|升|合|兩|两|錢|钱|斤|畝|亩|頃|顷|里|丈|尺|匹|引|貫|贯|文|銀|银|人|口|戶|户|度|級|级|index|指數)", text)
    return match.group(1) if match else None


def _normalize_time(value) -> str | None:
    if value in (None, ""):
        return None
    text = str(value).strip()
    if text.isdigit() and len(text) <= 4:
        return text.zfill(4)
    return text


def _cell_reference(row_index, column_index) -> str | None:
    if row_index is None or column_index is None:
        return None
    letters = ""
    index = int(column_index)
    while index >= 0:
        letters = chr(ord("A") + index % 26) + letters
        index = index // 26 - 1
    return f"{letters}{int(row_index) + 1}"


def _quote_hash(text: str) -> str:
    import hashlib
    return hashlib.sha256(re.sub(r"\s+", "", text).encode("utf-8")).hexdigest()


def _native_read(path: Path, sheet: str | None) -> dict:
    suffix = path.suffix.lower()
    if suffix in (".csv", ".tsv", ".txt"):
        return _read_csv(path, delimiter="\t" if suffix == ".tsv" else ",")
    if suffix in (".xlsx", ".xlsm", ".xls"):
        return _read_excel(path, sheet)
    raise ValueError(f"unsupported structured dataset format: {suffix}")


def _read_csv(path: Path, delimiter: str = ",") -> dict:
    for encoding in ("utf-8-sig", "utf-8", "gb18030", "cp936"):
        try:
            with path.open("r", encoding=encoding, newline="") as handle:
                reader = csv.reader(handle, delimiter=delimiter)
                rows = list(reader)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise UnicodeDecodeError("csv", b"", 0, 1, "no supported encoding")
    if not rows:
        return {"sheet": path.stem, "headers": [], "rows": []}
    headers = [h.strip() for h in rows[0]]
    out = []
    for index, raw in enumerate(rows[1:], start=1):
        cells = {headers[i]: (raw[i].strip() if i < len(raw) else None) for i in range(len(headers))}
        out.append({"row_index": index, "cells": cells})
    return {"sheet": path.stem, "headers": headers, "rows": out, "encoding": encoding}


def _read_excel(path: Path, sheet: str | None) -> dict:
    from openpyxl import load_workbook
    workbook = load_workbook(path, read_only=True, data_only=True)
    tables = []
    for name in ([sheet] if sheet else workbook.sheetnames):
        if name not in workbook.sheetnames:
            continue
        worksheet = workbook[name]
        rows_iter = worksheet.iter_rows(values_only=True)
        try:
            header_row = next(rows_iter)
        except StopIteration:
            continue
        headers = [str(h).strip() if h is not None else f"col{i}" for i, h in enumerate(header_row)]
        out = []
        for index, raw in enumerate(rows_iter, start=1):
            if raw is None or all(v in (None, "") for v in raw):
                continue
            cells = {headers[i]: (raw[i] if i < len(raw) else None) for i in range(len(headers))}
            out.append({"row_index": index, "cells": cells})
        tables.append({"sheet": name, "headers": headers, "rows": out})
    workbook.close()
    return {"tables": tables, "sheets": [t["sheet"] for t in tables]}


def _report_dict(report) -> dict:
    """Explicit field list: a model instance's __dict__ carries SQLAlchemy state
    which is not JSON serializable."""
    return {"id": report.id, "row_count": report.row_count, "observation_count": report.observation_count,
            "parse_error_count": report.parse_error_count, "missingness": report.missingness_json,
            "unresolved_time": report.unresolved_time_count,
            "unresolved_place": report.unresolved_place_count,
            "unresolved_unit": report.unresolved_unit_count, "mapping": report.mapping_json,
            "quality": report.quality_json,
            "created_at": report.created_at.isoformat() if report.created_at else None}


def _model():
    from hcis.domain import models
    return models


def _source_bytes(session, version) -> Path:
    """Where a version's bytes are, according to the library registry.

    ``source_versions.immutable_path`` is not consulted: a copy that lives on a second
    or offline library is found through ContentBlob -> PhysicalLocation, and a copy
    that cannot be reached raises a named BlobError (CONTENT_OFFLINE / NO_LOCATION)
    rather than opening a stale path and reporting a read error as a source problem.
    """
    from hcis.storage.vault_registry import VaultRegistry

    path, _evidence = VaultRegistry(session).bytes_path(version)
    return path
