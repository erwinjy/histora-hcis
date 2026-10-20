"""StructuredDatasetAdapter -- CSV/XLSX historical evidence ingestion.

This is the adapter that decides whether "structured evidence" can enter the
knowledge base at all, so its rules are the rules of docs/07:

* Every value keeps its **original text**. Numbers are never silently coerced:
  ``original_value`` is always exactly what the cell said (thousands separators,
  full-width digits, ``闕``, ``--``, ``約一万`` ...) and the parsed numeric, if
  any, lives beside it in ``parsed_value`` with the method used.
* Every record is **locatable**: ``sheet / table / row_index / column_index /
  cell_ref`` plus a ready-made ``source_location`` block matching the locked
  ``SourceLocation`` columns (``page, block_id, paragraph_id, char_start,
  char_end, sheet, row, column, cell, quote_hash, locator_json``), so clicking
  an Observation returns to the original cell or row.
* **Rows are never dropped.** A cell that cannot be parsed still produces a
  record, carrying its own ``errors`` list; the run reports parse errors per row
  instead of losing evidence (silently losing a row is how a dataset looks
  "clean" while an anomaly disappears).
* Column semantics (time / place / variable / value / min / max / unit /
  definition / group / source_note) are **inferred with a confidence and the
  named heuristic that fired**, and the user may correct them with ``mapping``.
  Correction is always optional: no row may require manual labelling.
* Registered population stays registered population: a column whose header or
  definition says 戶/籍/帳/奏/上報/registered becomes ``ADMINISTRATIVE`` with the
  definition preserved, never ``DIRECT``, because
  ``registered_population == real_population`` is forbidden by docs/07 §5.
* No identity decisions. ``place`` is a surface form, never a resolved entity;
  ``PlaceResolver`` and the calendar engine own those steps.

Fallbacks, per docs/04: pandas + openpyxl are the locked primary; when pandas is
missing CSV is read with stdlib ``csv`` (values are raw strings, which is
actually *more* faithful); when openpyxl is missing XLSX reports
``RESOURCES_MISSING`` rather than guessing.

The adapter reads files only. It never writes into the Source Vault and never
mutates the input path.
"""
from __future__ import annotations

import csv
import datetime as _dt
import io
import json
import os
import re
import unicodedata
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

from hcis.adapters.contracts import AdapterHealth

__all__ = [
    "StructuredDatasetAdapter",
    "ROLE_KEYWORDS",
    "ROLES",
    "infer_roles",
    "parse_time_expression",
    "parse_numeric_text",
    "infer_observation_type",
]

# --------------------------------------------------------------------------- #
# roles + keyword vocabulary (traditional, simplified and English surfaces)
# --------------------------------------------------------------------------- #
ROLES = ("time", "place", "variable", "value", "min", "max", "unit",
         "definition", "group", "source_note")

#: role -> list of (keyword, weight). Keywords cover both written registers of
#: Chinese historical sources; matching is done on normalised text.
ROLE_KEYWORDS: dict[str, list[tuple[str, float]]] = {
    "time": [
        ("年份", 1.0), ("年度", 0.95), ("年代", 0.9), ("时间", 0.85), ("時間", 0.85),
        ("日期", 0.9), ("时期", 0.7), ("時期", 0.7), ("纪年", 0.8), ("紀年", 0.8),
        ("岁", 0.4), ("年", 0.55), ("西元", 0.8), ("公元", 0.8),
        ("year", 1.0), ("date", 0.95), ("time", 0.8), ("era", 0.7), ("campaign", 0.4),
    ],
    "place": [
        ("地点", 1.0), ("地點", 1.0), ("地名", 0.95), ("地区", 0.85), ("地區", 0.85),
        ("区域", 0.8), ("區域", 0.8), ("府", 0.7), ("州", 0.65), ("县", 0.7),
        ("縣", 0.7), ("省", 0.7), ("乡", 0.6), ("鄉", 0.6), ("里", 0.4),
        ("行政", 0.6), ("place", 1.0), ("location", 0.95), ("county", 0.9),
        ("prefecture", 0.9), ("province", 0.85), ("region", 0.8), ("gazetteer", 0.7),
    ],
    "variable": [
        ("指标", 1.0), ("指標", 1.0), ("变量", 0.95), ("變量", 0.95), ("项目", 0.7),
        ("項目", 0.7), ("条目", 0.7), ("類別", 0.7), ("类别", 0.7), ("measure", 0.9),
        ("indicator", 1.0), ("variable", 0.95), ("item", 0.7), ("category", 0.65),
        ("series", 0.6),
    ],
    "value": [
        ("数值", 1.0), ("數值", 1.0), ("数值", 1.0), ("值", 0.6), ("数量", 0.9),
        ("數值", 1.0), ("人口", 0.85), ("戶数", 0.8), ("户数", 0.8), ("戶數", 0.8),
        ("田亩", 0.75), ("賦役", 0.7), ("稅", 0.65), ("额", 0.6), ("額", 0.6),
        ("value", 1.0), ("count", 0.9), ("amount", 0.9), ("population", 0.9),
        ("total", 0.8), ("households", 0.85), ("acres", 0.7), ("tax", 0.7),
        ("precipitation", 0.8), ("temperature", 0.8),
    ],
    "min": [("最小", 1.0), ("下限", 0.95), ("低值", 0.8), ("最低", 0.9),
            ("min", 1.0), ("lower", 0.9), ("from", 0.4)],
    "max": [("最大", 1.0), ("上限", 0.95), ("高值", 0.8), ("最高", 0.9),
            ("max", 1.0), ("upper", 0.9), ("to", 0.4)],
    "unit": [("单位", 1.0), ("單位", 1.0), ("计量单位", 1.0), ("計量單位", 1.0),
             ("unit", 1.0), ("uom", 0.9)],
    "definition": [("定义", 1.0), ("定義", 1.0), ("口径", 0.9), ("口徑", 0.9),
                   ("含义", 0.8), ("含義", 0.8), ("统计口径", 0.95), ("definition", 1.0),
                   ("caliber", 0.7), ("scope", 0.5)],
    "group": [("组别", 1.0), ("組別", 1.0), ("群体", 0.9), ("群體", 0.9), ("户等", 0.9),
              ("戶等", 0.9), ("等级", 0.7), ("等級", 0.7), ("阶层", 0.85), ("階層", 0.85),
              ("性别", 0.7), ("性別", 0.7), ("group", 1.0), ("cohort", 0.9),
              ("sex", 0.6), ("status", 0.5)],
    "source_note": [("出处", 1.0), ("出处", 1.0), ("資料來源", 1.0), ("资料来源", 1.0),
                    ("来源", 0.85), ("來源", 0.85), ("备注", 0.7), ("備註", 0.7),
                    ("注释", 0.7), ("註釋", 0.7), ("source", 0.9), ("citation", 0.9),
                    ("note", 0.7), ("reference", 0.75), ("provenance", 0.85)],
}

#: units recognised as *historical* Chinese units; presence of one in a numeric
#: column is evidence that the column carries a measurement (and that the unit
#: must be kept original, never converted here).
HISTORICAL_UNITS = (
    "石", "斗", "升", "合", "勺", "兩", "两", "錢", "钱", "分", "里", "亩", "畝",
    "頃", "顷", "丈", "尺", "寸", "引", "斤", "觔", "鈞", "担", "擔", "斛", "萬",
    "万", "億", "亿", "貫", "贯", "文", "緡", "缗", "口", "丁", "戶", "户", "社",
    "頃畝", "里至", "摄氏度", "毫米", "毫米降水",
)

ADMINISTRATIVE_MARKERS = ("戶", "户", "籍", "帳", "账", "奏", "上報", "上报", "登記",
                          "登记", "registered", "registered population", "納粮", "编审",
                          "编审", "report", "returns", "taxable")
PROXY_MARKERS = ("樹輪", "树轮", "年輪", "年轮", "石筍", "石笋", "湖芯", "冰芯",
                 "珊瑚", "孢子", "花粉", "旱澇", "旱涝", "proxy", "dendro", "speleothem",
                 "ice core", "sediment core")
ESTIMATE_MARKERS = ("估", "推", "約", "约", "approx", "estimate", "projected", "概算",
                    "臆", "合理推定")

_NUM_RE = re.compile(r"^[-+]?\d[\d,，.．\s]*(?:\.\d+)?$")
_PERCENT = ("%", "％", "百分之")

_FULLWIDTH_TABLE = {ord(c): ord(c) - 0xFEE0 for c in "０１２３４５６７８９．，％"}
_CN_DIGITS = {"零": 0, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7,
              "八": 8, "九": 9, "壹": 1, "貳": 2, "叁": 3, "肆": 4, "伍": 5, "陸": 6,
              "柒": 7, "捌": 8, "玖": 9, "两": 2, "兩": 2}
_CN_UNITS = {"十": 10, "百": 100, "千": 1000, "萬": 10000, "万": 10000, "億": 10**8, "亿": 10**8}

_EMPTY_TOKENS = {"", "na", "n/a", "nan", "null", "none", "-", "--", "—", "–", "─",
                 "無", "无", "空", "未詳", "未详", "not available", "missing"}
_GAP_TOKENS = {"闕", "阙", "缺", "lost", "illegible", "缺損", "損", "空白", "未記錄"}

_ISO_FULL = re.compile(r"(\d{4})[-/年．](\d{1,2})[-/月．](\d{1,2})日?")
_ISO_MONTH = re.compile(r"(\d{4})[-/年．](\d{1,2})月?")
_YEAR_RANGE = re.compile(r"(\d{4})\s*[-–—~至到～]\s*(\d{4})")
_BARE_YEAR = re.compile(r"(?<![\d.])(\d{3,4})(?![\d.])")
_BC = re.compile(r"(?:公元前|西元前|西元前|BC|BCE)\s*(\d{1,4})", re.I)
_REIGN = re.compile(
    r"([\u4e00-\u9fff]{2,4})(?:元|第?)([0-9]{1,3}|[一二三四五六七八九十百零壹貳叁肆伍陸柒捌玖]{1,6})年?")
_REIGN_KNOWN = ("萬曆", "万历", "康熙", "雍正", "乾隆", "嘉慶", "嘉庆", "道光", "咸豐", "咸丰",
                "光緒", "光绪", "宣統", "宣统", "洪武", "永樂", "永乐", "成化", "嘉靖", "崇禎",
                "崇祯", "貞觀", "贞观", "開元", "开元", "天寶", "天宝", "慶曆", "庆历", "紹興",
                "绍兴", "淳熙", "至元", "大德", "延祐", "至正", "至順", "至顺", "泰定", "皇慶",
                "至治", "寶應", "廣德", "建中", "貞元", "永貞", "元和", "長慶", "大和", "會昌",
                "大中", "咸通", "乾符", "廣明", "中和", "景福", "文書", "明治", "大正", "昭和")
_MONTH_NAMES = {"正月": 1, "二月": 2, "三月": 3, "四月": 4, "五月": 5, "六月": 6,
                "七月": 7, "八月": 8, "九月": 9, "十月": 10, "十一月": 11, "十二月": 12,
                "閏正月": 1, "閏二月": 2}

_UNIT_IN_TEXT = re.compile(r"(?:約|大约|大約)?\s*([\d,，.．]+)\s*(石|斗|升|兩|两|錢|钱|斤|畝|亩|頃|顷|貫|贯|文|里|丈|尺|引|擔|担|斛|鈞|钧|萬|万|億|亿|%|％|毫米|攝氏度|摄氏度|°C)")


# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #
def normalize_text(value: Any) -> str:
    """Full-width to half-width for digits/punctuation, NFKC-normalised.

    The *original* string is always kept alongside; this is only used for
    matching so that ``１９２５年`` and ``1925年`` behave alike.
    """
    if value is None:
        return ""
    text = str(value).translate(_FULLWIDTH_TABLE)
    try:
        text = unicodedata.normalize("NFKC", text)
    except Exception:
        pass
    return text.strip()


def _lower(value: Any) -> str:
    return normalize_text(value).lower()


def column_letter(index_1based: int) -> str:
    """1 -> A, 27 -> AA (Excel convention, so ``cell_ref`` is verifiable)."""
    n = int(index_1based)
    out = ""
    while n > 0:
        n, rem = divmod(n - 1, 26)
        out = chr(65 + rem) + out
    return out or "A"


def cn_numeral_to_int(text: str) -> int | None:
    """三/十/二十三/一百零八 -> int. Used only to *describe* a reign year, never
    to decide a date."""
    t = normalize_text(text)
    if not t:
        return None
    if t.isdigit():
        return int(t)
    total = 0
    current = 0
    seen = False
    for ch in t:
        if ch in _CN_DIGITS:
            current = _CN_DIGITS[ch]
            seen = True
        elif ch in _CN_UNITS:
            unit = _CN_UNITS[ch]
            if unit >= 10000:
                total = (total + (current or 1)) * unit
            else:
                total += (current or 1) * unit
            current = 0
            seen = True
        else:
            return None
    if not seen:
        return None
    return total + current


# --------------------------------------------------------------------------- #
# value parsing -- original text always survives
# --------------------------------------------------------------------------- #
def parse_numeric_text(raw: Any) -> dict:
    """Return a ``parsed_value`` dict without discarding anything.

    kind: number | percent | text | empty | gap | error
    """
    out: dict[str, Any] = {"raw": "" if raw is None else str(raw), "kind": "text",
                           "numeric": None, "coerced": False, "method": None,
                           "notes": []}
    if raw is None:
        out["kind"] = "empty"
        out["raw"] = None
        out["notes"].append("None cell (empty)")
        return out
    if isinstance(raw, bool):
        out["kind"] = "boolean"
        out["numeric"] = 1.0 if raw else 0.0
        out["coerced"] = True
        out["method"] = "bool->0/1"
        return out
    if isinstance(raw, (_dt.datetime, _dt.date, _dt.time)):
        out["kind"] = "date"
        out["text"] = raw.isoformat()
        out["notes"].append("native date object from spreadsheet engine")
        return out
    if isinstance(raw, (int, float)):
        if isinstance(raw, float) and (raw != raw or raw in (float("inf"), float("-inf"))):
            out["kind"] = "error"
            out["notes"].append("non-finite float")
            return out
        out["kind"] = "number"
        out["numeric"] = float(raw)
        out["text"] = repr(raw)
        out["notes"].append("numeric cell: original_text is the engine's own value; no string coercion applied")
        return out

    text = str(raw)
    stripped = text.strip()
    if stripped.lower() in _EMPTY_TOKENS or normalize_text(stripped).lower() in _EMPTY_TOKENS:
        out["kind"] = "empty"
        out["notes"].append(f"empty-token:{stripped}")
        return out
    if stripped in _GAP_TOKENS or normalize_text(stripped) in _GAP_TOKENS:
        out["kind"] = "gap"
        out["notes"].append(f"source explicitly marks this cell as missing:{stripped}")
        return out

    cleaned = normalize_text(stripped)
    approx = False
    for marker in ("約", "约", "大约", "大約", "~", "≈", "approx."):
        if cleaned.lower().startswith(marker.lower()):
            approx = True
            cleaned = cleaned[len(marker):].strip()
            out["notes"].append(f"approximation marker:{marker}")
            break
    if cleaned.startswith("="):
        cleaned = cleaned[1:]
    percent = any(p in cleaned for p in _PERCENT)
    cleaned = cleaned.replace("%", "").replace("％", "")
    # trailing unit inside the same cell (e.g. "1,234 石")
    unit_m = re.search(r"([^\d\s.,]+)\s*$", cleaned)
    if unit_m and not _NUM_RE.match(cleaned):
        maybe = unit_m.group(1)
        if any(u in maybe for u in HISTORICAL_UNITS) or len(maybe) <= 4:
            out["inline_unit"] = maybe
            cleaned = cleaned[:unit_m.start()].strip()
    candidate = cleaned.replace(",", "").replace("，", "").replace("．", ".").replace(" ", "")
    candidate = candidate.replace("，", ".") if candidate.count("，") == 1 and "." not in candidate else candidate
    if candidate.startswith("+"):
        candidate = candidate[1:]
    try:
        num = float(candidate)
    except (TypeError, ValueError):
        # Chinese numeral quantities are NOT coerced here -- that is philology
        # (docs/34) and needs a rule version recorded against it.
        if stripped and all(c in _CN_DIGITS or c in _CN_UNITS or c in "十百千萬万亿" for c in stripped):
            out["kind"] = "text"
            out["text"] = stripped
            out["notes"].append("chinese-numeral-quantity:left as text (needs metrology rule version)")
            return out
        out["kind"] = "text"
        out["text"] = stripped
        if out.get("inline_unit"):
            out["kind"] = "number" if out["numeric"] is not None else "text"
        return out
    out["kind"] = "percent" if percent else "number"
    out["numeric"] = num / 100.0 if percent else num
    out["coerced"] = True
    out["method"] = "strip-separators" + ("-percent/100" if percent else "") + ("-approx-marked" if approx else "")
    out["percent"] = percent
    out["approx"] = approx
    return out


def parse_time_expression(raw: Any) -> dict:
    """Describe a time expression without pretending to resolve a calendar.

    Returns ``{time_original, time_start, time_end, time_granularity,
    time_start_year, time_end_year, reign_title, reign_year, resolution,
    notes}``. Anything that needs the reign-title table stays ``unresolved``
    with the extracted reign title/year carried forward so the calendar engine
    can finish the job.
    """
    text = "" if raw is None else str(raw)
    out: dict[str, Any] = {"time_original": text or None, "time_start": None,
                           "time_end": None, "time_granularity": None,
                           "time_start_year": None, "time_end_year": None,
                           "reign_title": None, "reign_year": None,
                           "reign_year_text": None, "resolution": "unresolved",
                           "calendar_system": None, "notes": []}
    if not text.strip() or text.strip().lower() in _EMPTY_TOKENS:
        out["resolution"] = "absent"
        return out

    norm = normalize_text(text)

    bc = _BC.search(norm)
    if bc:
        year = -int(bc.group(1))
        out.update(time_start=f"{abs(year):04d}-01-01", time_end=f"{abs(year):12345}12-31",
                   time_start_year=year, time_end_year=year, time_granularity="YEAR",
                   resolution="resolved", calendar_system="gregorian_proleptic")
        out["time_start"] = f"{abs(year):04d}-01-01"
        out["time_end"] = f"{abs(year):04d}-12-31"
        out["notes"].append("before-common-era year kept negative")
        return out

    m = _ISO_FULL.search(norm)
    if m:
        y, mo, d = (int(g) for g in m.groups())
        if 1 <= mo <= 12 and 1 <= d <= 31:
            start = _dt.date(y, mo, 1).replace(day=d)
            out.update(time_start=start.isoformat(), time_end=start.isoformat(),
                       time_start_year=y, time_end_year=y, time_granularity="DAY",
                       resolution="resolved", calendar_system="gregorian")
            return out
    m = _ISO_MONTH.search(norm)
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        if 1 <= mo <= 12:
            last = (_dt.date(y + (mo == 12), (mo % 12) + 1, 1) - _dt.timedelta(days=1)).isoformat()
            out.update(time_start=f"{y:04d}-{mo:02d}-01", time_end=last,
                       time_start_year=y, time_end_year=y, time_granularity="MONTH",
                       resolution="resolved", calendar_system="gregorian")
            return out

    rng = _YEAR_RANGE.search(norm)
    if rng:
        a, b = int(rng.group(1)), int(rng.group(2))
        if a <= b:
            out.update(time_start=f"{a:04d}-01-01", time_end=f"{b:04d}-12-31",
                       time_start_year=a, time_end_year=b, time_granularity="RANGE",
                       resolution="resolved")
            return out

    # reign-era expression, e.g. 萬曆三年 / 乾隆十二年五月
    for known in _REIGN_KNOWN:
        if known in norm:
            idx = norm.index(known)
            tail = norm[idx + len(known):]
            ym = re.match(r"\s*(元|第)?\s*([0-9]{1,3}|[一二三四五六七八九十百零]{1,6})", tail)
            out["reign_title"] = known
            if ym:
                out["reign_year_text"] = ym.group(2)
                out["reign_year"] = cn_numeral_to_int(ym.group(2))
            mm = next((v for k, v in _MONTH_NAMES.items() if k in tail), None)
            out["time_granularity"] = "MONTH" if mm else "YEAR"
            out["calendar_system"] = "chinese_lunar_reign"
            out["resolution"] = "unresolved"
            out["notes"].append(
                f"reign era detected ({known} {out.get('reign_year_text')}); needs ReignEra conversion rule")
            if mm:
                out["notes"].append(f"lunar month name present -> month {mm} (approx)")
            return out

    years = [int(g) for g in _BARE_YEAR.findall(norm)]
    years = [y for y in years if 800 <= y <= 2100 or -2000 <= y < 0]
    if years:
        y = max(years, key=years.count) if len(set(years)) > 1 else years[0]
        out.update(time_start=f"{y:04d}-01-01", time_end=f"{y:04d}-12-31",
                   time_start_year=y, time_end_year=y, time_granularity="YEAR",
                   resolution="resolved", calendar_system="proleptic_year_only")
        if len(set(years)) > 1:
            out["notes"].append(f"multiple year-like tokens {sorted(set(years))}; majority pick applied")
        return out

    out["notes"].append("no year-like or reign-like pattern found")
    return out


def infer_observation_type(*texts: Any) -> dict:
    """DIRECT / PROXY / ADMINISTRATIVE / ESTIMATE from header + definition text.

    Precedence matters: an *administrative* register that is also an estimate is
    still administrative, because docs/07 §5 forbids letting a registered count
    silently become a real population.
    """
    joined = " ".join(normalize_text(t) for t in texts if t)
    low = joined.lower()
    hits: dict[str, list[str]] = {"ADMINISTRATIVE": [], "PROXY": [], "ESTIMATE": [], "DIRECT": []}
    for marker in ADMINISTRATIVE_MARKERS:
        if marker and marker.lower() in low:
            hits["ADMINISTRATIVE"].append(marker)
    for marker in PROXY_MARKERS:
        if marker.lower() in low:
            hits["PROXY"].append(marker)
    for marker in ESTIMATE_MARKERS:
        if marker.lower() in low:
            hits["ESTIMATE"].append(marker)
    if hits["ADMINISTRATIVE"]:
        return {"observation_type": "ADMINISTRATIVE",
                "basis": "administrative markers " + ",".join(sorted(set(hits["ADMINISTRATIVE"]))[:4]),
                "markers": sorted(set(hits["ADMINISTRATIVE"]))}
    if hits["PROXY"]:
        return {"observation_type": "PROXY",
                "basis": "proxy markers " + ",".join(sorted(set(hits["PROXY"]))[:4]),
                "markers": sorted(set(hits["PROXY"]))}
    if hits["ESTIMATE"]:
        return {"observation_type": "ESTIMATE",
                "basis": "estimate markers " + ",".join(sorted(set(hits["ESTIMATE"]))[:4]),
                "markers": sorted(set(hits["ESTIMATE"]))}
    return {"observation_type": "DIRECT", "basis": "no administrative/proxy/estimate marker",
            "markers": []}


# --------------------------------------------------------------------------- #
# role inference
# --------------------------------------------------------------------------- #
@dataclass
class ColumnProfile:
    index: int                     # 1-based physical column index
    letter: str
    header: str
    values: list[Any] = field(default_factory=list)
    non_empty: int = 0
    numeric: int = 0
    date_like: int = 0
    place_like: int = 0
    unique: int = 0
    max_text_len: int = 0

    @property
    def total(self) -> int:
        return len(self.values)

    def ratios(self) -> dict:
        denom = max(self.non_empty, 1)
        return {"numeric": self.numeric / denom, "date": self.date_like / denom,
                "place": self.place_like / denom, "missing": (self.total - self.non_empty) / max(self.total, 1),
                "unique_ratio": self.unique / denom}

    def as_dict(self) -> dict:
        r = self.ratios()
        return {"column_index": self.index, "column_letter": self.letter, "header": self.header,
                "non_empty": self.non_empty, "unique": self.unique, "total_rows": self.total,
                "numeric_ratio": round(r["numeric"], 4), "date_ratio": round(r["date"], 4),
                "place_ratio": round(r["place"], 4), "missing_ratio": round(r["missing"], 4),
                "unique_ratio": round(r["unique_ratio"], 4), "max_text_len": self.max_text_len}


_PLACE_SUFFIXES = ("府", "州", "縣", "县", "省", "道", "路", "衛", "卫", "厅", "廳",
                   "鄉", "乡", "里", "鎮", "镇", "市", "區", "区", "國", "国", "郡", "邑")


def looks_like_place(text: Any) -> bool:
    norm = normalize_text(text)
    if not norm or len(norm) > 40:
        return False
    if any(ch.isdigit() for ch in norm):
        return False
    if norm.endswith(_PLACE_SUFFIXES):
        return True
    return bool(re.search(r"[省市區县州府]$", norm))


def score_role(header: str, profile: ColumnProfile) -> tuple[str, float, str]:
    """Return (role, confidence, heuristic). Confidence is deliberately modest:
    the mapping wizard exists because these are *candidates*."""
    low = _lower(header)
    evidence: list[str] = []
    best_role, best_score = "value", 0.0
    for role, keywords in ROLE_KEYWORDS.items():
        score = 0.0
        matched = []
        for kw, weight in keywords:
            k = _lower(kw)
            if not k:
                continue
            if low == k:
                score = max(score, weight)
                matched.append(k + "=exact")
            elif k in low:
                # keyword buried in a long header is weaker
                score = max(score, weight * (0.75 if len(low) <= 2 * len(k) else 0.6))
                matched.append(k)
        if score:
            evidence.append(f"{role}:{score:.2f}[{','.join(matched[:3])}]")
            if score > best_score:
                best_score, best_role = score, role
    r = profile.ratios()

    # content evidence adjusts, never overrules, the header
    if best_role == "time":
        adj = min(0.25, r["date"] * 0.25)
        best_score = min(0.99, best_score + adj)
        evidence.append(f"time+content-date:{r['date']:.2f}")
    elif best_role == "place":
        adj = min(0.25, r["place"] * 0.25)
        best_score = min(0.99, best_score + adj)
        evidence.append(f"place+content-admin-suffix:{r['place']:.2f}")
    elif best_role == "value":
        if r["numeric"] >= 0.6:
            best_score = min(0.95, best_score + 0.3)
            evidence.append(f"value+content-numeric:{r['numeric']:.2f}")
    elif best_role == "variable" and r["unique_ratio"] < 0.5 and r["numeric"] < 0.2:
        best_score = min(0.9, best_score + 0.05)
        evidence.append("variable+low-cardinality-text")

    # no header at all -> pure content guess
    if best_score == 0.0:
        if r["numeric"] >= 0.7:
            best_role, best_score = "value", 0.45
            evidence.append(f"no-header:numeric-dominant:{r['numeric']:.2f}")
        elif r["date"] >= 0.5:
            best_role, best_score = "time", 0.4
            evidence.append(f"no-header:date-dominant:{r['date']:.2f}")
        elif r["place"] >= 0.4:
            best_role, best_score = "place", 0.4
            evidence.append(f"no-header:place-dominant:{r['place']:.2f}")
        else:
            best_role, best_score = "variable", 0.2
            evidence.append("no-header:default-text")

    # a long free-text column is a note/definition, not a measurement
    if profile.max_text_len > 60 and r["numeric"] < 0.3 and best_role in ("definition", "source_note", "variable"):
        best_score = min(0.9, best_score + 0.05)
        evidence.append("long-text-column")

    return best_role, round(float(max(0.05, best_score)), 3), " | ".join(evidence[:4]) or "no-evidence"


def infer_roles(profiles: list[ColumnProfile]) -> tuple[dict, dict]:
    """Assign roles with exclusivity: a column takes one role, and a role that
    is contested goes to its best claimant."""
    scored = []
    for p in profiles:
        role, conf, heuristic = score_role(p.header, p)
        scored.append({"profile": p, "role": role, "confidence": conf, "heuristic": heuristic})

    assigned: dict[int, dict] = {}
    by_role: dict[str, list[dict]] = defaultdict(list)
    for item in scored:
        by_role[item["role"]].append(item)

    contested_roles: dict[str, list[str]] = {}
    for role, items in by_role.items():
        if role in ("variable",):
            continue  # many variable columns are legitimate
        items.sort(key=lambda d: d["confidence"], reverse=True)
        keep = items[0]
        assigned[keep["profile"].index] = dict(keep, role=role)
        if len(items) > 1:
            contested_roles[role] = [f"col_{i['profile'].letter}({i['confidence']:.2f})" for i in items[1:]]

    # columns without an exclusive winner keep their second-best guess but are
    # marked so the UI can show them as suggestions, not decisions
    leftovers = [s for s in scored if s["profile"].index not in assigned]
    for item in leftovers:
        assigned[item["profile"].index] = dict(item)
    return {str(k): v for k, v in assigned.items()}, contested_roles  # type: ignore[return-value]


# --------------------------------------------------------------------------- #
# loading
# --------------------------------------------------------------------------- #
@dataclass
class SheetGrid:
    name: str
    rows: list[list[Any]]
    engine: str
    source_format: str

    @property
    def n_rows(self) -> int:
        return len(self.rows)

    @property
    def n_cols(self) -> int:
        return max((len(r) for r in self.rows), default=0)


def _is_blank_row(row: Iterable[Any]) -> bool:
    for v in row:
        if v is None:
            continue
        if isinstance(v, str) and (not v.strip() or _lower(v) in _EMPTY_TOKENS):
            continue
        return False
    return True


def _read_csv(path: Path, encoding: str | None, delimiter: str | None) -> SheetGrid:
    """stdlib csv first: it hands back *exactly* the text in the file, which is
    what docs/07 demands for original_value."""
    raw = path.read_bytes()
    encodings = [encoding] if encoding else []
    for guess in ("utf-8-sig", "utf-8", "gb18030", "cp936", "big5", "cp1252", "latin-1"):
        if guess not in encodings:
            encodings.append(guess)
    text = None
    used = None
    decode_error = None
    for enc in encodings:
        try:
            text = raw.decode(enc)
            used = enc
            break
        except UnicodeDecodeError as exc:
            decode_error = exc
    if text is None:
        raise ValueError(f"CSV_DECODE_FAILED:{path.name}:{decode_error}")
    dialect_delim = delimiter
    if dialect_delim is None:
        try:
            dialect_delim = csv.Sniffer().sniff(text[:4096], delimiters=",;\t|").delimiter
        except csv.Error:
            dialect_delim = ","
    rows = list(csv.reader(io.StringIO(text), delimiter=dialect_delim))
    width = max((len(r) for r in rows), default=0)
    padded = [r + [None] * (width - len(r)) for r in rows]
    return SheetGrid(name="CSV", rows=padded, engine=f"stdlib-csv:{used}:delim={dialect_delim!r}",
                     source_format="CSV")


def _read_xlsx(path: Path) -> SheetGrid | None:
    try:
        import openpyxl
    except Exception:
        return None
    wb = openpyxl.load_workbook(str(path), read_only=True, data_only=True)
    grids: list[SheetGrid] = []
    try:
        for ws in wb.worksheets:
            rows: list[list[Any]] = []
            for row in ws.iter_rows(values_only=True):
                rows.append(list(row))
            width = max((len(r) for r in rows), default=0)
            rows = [r + [None] * (width - len(r)) for r in rows]
            grids.append(SheetGrid(name=ws.title, rows=rows,
                                   engine=f"openpyxl:{openpyxl.__version__}", source_format="XLSX"))
    finally:
        wb.close()
    return grids[0] if len(grids) == 1 else grids


def read_grids(source_path: str | Path, *, encoding: str | None = None,
               delimiter: str | None = None) -> tuple[list[SheetGrid], list[dict]]:
    """Return (grids, errors). Never raises for an unreadable file: an error
    entry is returned so the caller can report DEGRADED."""
    errors: list[dict] = []
    path = Path(source_path)
    if not path.exists():
        return [], [{"code": "FILE_NOT_FOUND", "detail": str(path)}]
    if not path.is_file():
        return [], [{"code": "NOT_A_FILE", "detail": str(path)}]
    suffix = path.suffix.lower()
    try:
        if suffix in (".csv", ".tsv", ".txt"):
            return [_read_csv(path, encoding, delimiter)], errors
        if suffix in (".xlsx", ".xlsm"):
            result = _read_xlsx(path)
            if result is None:
                return [], [{"code": "RESOURCES_MISSING",
                             "detail": "openpyxl is required to read XLSX; stdlib fallback covers CSV only"}]
            if isinstance(result, list):
                return result, errors
            return [result], errors
        if suffix == ".xls":
            return [], [{"code": "UNSUPPORTED_FORMAT",
                         "detail": "legacy .xls needs xlrd which is not part of the locked stack"}]
        return [], [{"code": "UNSUPPORTED_FORMAT", "detail": f"unhandled extension {suffix}"}]
    except Exception as exc:
        errors.append({"code": exc.__class__.__name__, "detail": str(exc)[:300]})
        return [], errors


# --------------------------------------------------------------------------- #
# table block detection (a sheet can hold several logical tables)
# --------------------------------------------------------------------------- #
@dataclass
class TableBlock:
    table_id: str
    sheet: str
    header_row_index: int | None    # 1-based physical
    columns: list[ColumnProfile]
    rows: list[tuple[int, list[Any]]]   # (physical 1-based row index, values)

    def as_dict(self) -> dict:
        return {"table_id": self.table_id, "sheet": self.sheet,
                "header_row_index": self.header_row_index,
                "data_row_count": len(self.rows),
                "column_count": len(self.columns),
                "first_data_row": self.rows[0][0] if self.rows else None,
                "last_data_row": self.rows[-1][0] if self.rows else None}


def _header_score(row: list[Any]) -> tuple[float, list[str]]:
    cells = [normalize_text(c) for c in row]
    non_empty = [c for c in cells if c]
    if not non_empty:
        return 0.0, cells
    short = [c for c in non_empty if len(c) <= 24]
    unique = len(set(non_empty))
    numericish = sum(1 for c in non_empty if _NUM_RE.match(normalize_text(c)))
    score = 0.5 * (len(short) / len(non_empty)) + 0.3 * (unique / len(non_empty)) \
        + 0.2 * (1 - numericish / len(non_empty))
    return round(score, 4), cells


def detect_tables(grid: SheetGrid, *, header_rows: int | None = None) -> list[TableBlock]:
    """Split on fully blank rows; inside each block find the header row (first
    row that looks like labels, else the block is header-less)."""
    blocks: list[tuple[int, list[tuple[int, list[Any]]]]] = []
    current: list[tuple[int, list[Any]]] = []
    for i, row in enumerate(grid.rows, start=1):
        if _is_blank_row(row):
            if current:
                blocks.append((current[0][0], current))
                current = []
            continue
        current.append((i, row))
    if current:
        blocks.append((current[0][0], current))

    tables: list[TableBlock] = []
    width = grid.n_cols
    for n, (start, rows) in enumerate(blocks, start=1):
        header_index: int | None = None
        header_cells = [f"col_{column_letter(c)}" for c in range(1, width + 1)]
        data_rows = rows
        if header_rows is not None:
            # explicit: first `header_rows` physical rows of the block are header
            hdr_rows = rows[:max(1, header_rows)]
            joined = []
            for j in range(width):
                parts = [normalize_text(r[1][j]) if j < len(r[1]) else "" for r in hdr_rows]
                parts = [p for p in parts if p]
                joined.append("/".join(parts) if parts else f"col_{column_letter(j + 1)}")
            header_cells = joined
            header_index = hdr_rows[-1][0] if hdr_rows else None
            data_rows = rows[len(hdr_rows):]
        else:
            best = (-1.0, 0)
            for probe in rows[:3]:
                score, _ = _header_score(probe[1])
                if score > best[0]:
                    best = (score, probe[0])
            score, cells = _header_score(dict.fromkeys([]) if False else rows[0][1])
            if best[0] >= 0.55 or (rows and _header_score(rows[0][1])[0] >= 0.4):
                header_index = best[1]
                for probe in rows[:3]:
                    if probe[0] == header_index:
                        _, cells = _header_score(probe[1])
                        header_cells = [c if c else f"col_{column_letter(j + 1)}"
                                        for j, c in enumerate(cells)]
                        break
                data_rows = [r for r in rows if r[0] != header_index]
            else:
                header_cells = [f"col_{column_letter(j + 1)}" for j in range(width)]
        if not data_rows:
            data_rows = []
        profiles: list[ColumnProfile] = []
        for j in range(width):
            values = [(r[1][j] if j < len(r[1]) else None) for r in data_rows]
            p = ColumnProfile(index=j + 1, letter=column_letter(j + 1),
                              header=header_cells[j] if j < len(header_cells) else column_letter(j + 1),
                              values=values)
            non_empty_vals = [v for v in values if not (v is None or (isinstance(v, str) and not v.strip()))]
            p.non_empty = len(non_empty_vals)
            p.unique = len({normalize_text(v) for v in non_empty_vals})
            p.max_text_len = max((len(normalize_text(v)) for v in non_empty_vals), default=0)
            for v in non_empty_vals:
                parsed = parse_numeric_text(v)
                if parsed["kind"] in ("number", "percent"):
                    p.numeric += 1
                if parse_time_expression(v)["resolution"] == "resolved":
                    p.date_like += 1
                if looks_like_place(v):
                    p.place_like += 1
            profiles.append(p)
        tables.append(TableBlock(table_id=f"{grid.name}#{n}", sheet=grid.name,
                                 header_row_index=header_index, columns=profiles, rows=data_rows))
    return tables


# --------------------------------------------------------------------------- #
# mapping resolution
# --------------------------------------------------------------------------- #
def profile_of(table: TableBlock, index: int) -> ColumnProfile:
    for c in table.columns:
        if c.index == index:
            return c
    raise KeyError(index)


def find_column(table: TableBlock, key: Any) -> ColumnProfile | None:
    """Accept header text, 1-based index, Excel letter, or 'B'/'2' style."""
    if key is None:
        return None
    if isinstance(key, ColumnProfile):
        return key
    if isinstance(key, int):
        return next((c for c in table.columns if c.index == key), None)
    s = str(key).strip()
    norm = normalize_text(s)
    for c in table.columns:
        if c.letter.upper() == s.upper():
            return c
        if _lower(c.header) == _lower(norm):
            return c
        if _lower(c.header).startswith(_lower(norm)) and len(norm) >= 2:
            return c
    if s.isdigit():
        return next((c for c in table.columns if c.index == int(s)), None)
    return None


# --------------------------------------------------------------------------- #
# the adapter
# --------------------------------------------------------------------------- #
class StructuredDatasetAdapter:
    """Implements the locked ``StructuredDatasetAdapter`` protocol.

    ``inspect`` -> shape + candidate column semantics.
    ``parse``   -> cell-level records with full provenance and a quality report.

    Both are pure reads. ``parse`` accepts an optional ``mapping`` that overrides
    inferred roles; nothing in the contract requires the user to supply it.
    """

    #: extra unit spellings callers may inject without editing the module
    #: (a mapping may add ``{"units": {"石": {"canonical": "dan", ...}}}``).
    def __init__(self, *, encoding: str | None = None, delimiter: str | None = None,
                 header_rows: int | None = None, emit_empty_cells: bool = False,
                 max_records: int | None = None, include_unmapped_columns: bool = False,
                 locale_units: dict | None = None) -> None:
        self.encoding = encoding or os.environ.get("HCIS_CSV_ENCODING") or None
        self.delimiter = delimiter
        self.header_rows = header_rows
        self.emit_empty_cells = emit_empty_cells
        self.max_records = max_records
        self.include_unmapped_columns = include_unmapped_columns
        self.locale_units = locale_units or {}

    # -- protocol ---------------------------------------------------------- #
    def inspect(self, source_path: str) -> dict:
        return self._inspect(source_path)

    def parse(self, source_path: str, mapping: dict | None = None) -> dict:
        return self._parse(source_path, mapping)

    def health(self) -> AdapterHealth:
        parts = []
        try:
            import pandas as pd
            parts.append(f"pandas=={pd.__version__}")
        except Exception as exc:
            parts.append(f"pandas:MISSING({exc.__class__.__name__})")
        try:
            import openpyxl
            parts.append(f"openpyxl=={openpyxl.__version__}")
            xlsx_ok = True
        except Exception as exc:
            xlsx_ok = False
            parts.append(f"openpyxl:MISSING({exc.__class__.__name__})")
        detail = "; ".join(parts) + "; csv=stdlib (always available)"
        if not xlsx_ok:
            return AdapterHealth(status="RESOURCES_MISSING", version="pandas/openpyxl",
                                 detail=detail + " | XLSX unavailable, CSV only")
        return AdapterHealth(status="READY", version=detail, detail=detail)

    # -- inspect ----------------------------------------------------------- #
    def _inspect(self, source_path: str) -> dict:
        grids, errors = read_grids(source_path, encoding=self.encoding, delimiter=self.delimiter)
        out: dict[str, Any] = {"adapter": "StructuredDatasetAdapter",
                               "source_path": str(source_path), "ok": bool(grids),
                               "sheets": [], "errors": errors}
        if not grids:
            out["status"] = errors[0]["code"] if errors else "EMPTY"
            return out
        for grid in grids:
            tables = detect_tables(grid, header_rows=self.header_rows)
            sheet_info: dict[str, Any] = {"name": grid.name, "engine": grid.engine,
                                          "format": grid.source_format,
                                          "row_count": grid.n_rows, "column_count": grid.n_cols,
                                          "blank_row_count": sum(1 for r in grid.rows if _is_blank_row(r)),
                                          "tables": []}
            for table in tables:
                inferred, contested = infer_roles(table.columns)
                role_summary = {}
                for idx_str, item in inferred.items():
                    role_summary.setdefault(item["role"], []).append({
                        "column_index": item["profile"].index,
                        "column_letter": item["profile"].letter,
                        "header": item["profile"].header,
                        "confidence": item["confidence"],
                        "heuristic": item["heuristic"],
                    })
                # mark which column won each role exclusively
                winners = {}
                for role, items in role_summary.items():
                    items.sort(key=lambda d: d["confidence"], reverse=True)
                    winners[role] = items[0] if items else None
                table_info = table.as_dict()
                table_info.update({
                    "columns": [p.as_dict() for p in table.columns],
                    "dtypes": {p.letter: self._pseudo_dtype(p) for p in table.columns},
                    "candidate_roles": {role: items for role, items in role_summary.items()},
                    "role_assignment": winners,
                    "contested_columns": contested,
                    "unassigned_roles": [r for r in ROLES if r not in winners],
                    "sample_rows": [self._sample_row(table, i) for i in
                                    [r[0] for r in table.rows[:5]]],
                })
                sheet_info["tables"].append(table_info)
            out["sheets"].append(sheet_info)
        out["status"] = "OK"
        out["supported_roles"] = list(ROLES)
        out["mapping_template"] = self.mapping_template(out["sheets"])
        return out

    @staticmethod
    def mapping_template(sheets: list[dict]) -> dict:
        """A ready-to-edit mapping so a correction is one small dict, never a
        per-row labelling chore."""
        per_table = {}
        for sh in sheets:
            for t in sh["tables"]:
                cols = {}
                for role, winner in t["role_assignment"].items():
                    if winner:
                        cols[winner["column_letter"]] = role
                per_table[t["table_id"]] = {"sheet": sh["name"], "columns": cols,
                                            "inferred_only": True}
        return {"tables": per_table, "columns_format": {"<letter|header|index>":
                                                        "time|place|variable|value|min|max|unit|definition|group|source_note|skip"}}

    @staticmethod
    def _pseudo_dtype(profile: ColumnProfile) -> str:
        r = profile.ratios()
        if profile.non_empty == 0:
            return "EMPTY"
        if r["numeric"] >= 0.95:
            all_int = all(float(parse_numeric_text(v)["numeric"]).is_integer()
                          for v in profile.values if parse_numeric_text(v)["kind"] in ("number", "percent"))
            return "INTEGER" if all_int else "DECIMAL"
        if r["numeric"] >= 0.5:
            return "MIXED_NUMERIC"
        if r["date"] >= 0.6:
            return "DATE"
        if r["place"] >= 0.5:
            return "PLACE_LIKE_TEXT"
        if r["unique_ratio"] <= 0.15 and profile.unique <= 20:
            return "CATEGORICAL"
        return "TEXT"

    @staticmethod
    def _sample_row(table: TableBlock, row_index: int) -> dict:
        for idx, values in table.rows:
            if idx == row_index:
                return {"row_index": idx, "cells": {column_letter(j + 1): (None if v is None else str(v))
                                                    for j, v in enumerate(values)}}
        return {"row_index": row_index, "cells": {}}

    # -- parse ------------------------------------------------------------- #
    def _parse(self, source_path: str, mapping: dict | None = None) -> dict:
        mapping = mapping or {}
        grids, errors = read_grids(source_path, encoding=self.encoding, delimiter=self.delimiter)
        started = _dt.datetime.now(_dt.timezone.utc)
        result: dict[str, Any] = {"adapter": "StructuredDatasetAdapter",
                                  "source_path": str(source_path), "ok": bool(grids),
                                  "status": "OK" if grids else (errors[0]["code"] if errors else "EMPTY"),
                                  "errors": errors, "sheets": [], "records": [],
                                  "observations": [], "mapping_applied": {},
                                  "diagnostics": {"engine": None, "encoding": None}}
        self._skipped_empty = 0
        if not grids:
            result["skipped_blank_cell_count"] = 0
            result["quality"] = self._quality(result, started)
            result["degraded"] = True
            return result

        for grid in grids:
            sheet_sel = mapping.get("sheet")
            if sheet_sel and normalize_text(sheet_sel) != normalize_text(grid.name):
                continue
            tables = detect_tables(grid, header_rows=mapping.get("header_rows", self.header_rows))
            table_sel = mapping.get("table")
            sheet_out: dict[str, Any] = {"name": grid.name, "engine": grid.engine, "tables": []}
            for table in tables:
                if table_sel and normalize_text(table_sel) != normalize_text(table.table_id) \
                        and normalize_text(table_sel) != normalize_text(str(len(sheet_out["tables"]) + 1)):
                    continue
                roles = self._resolve(table, mapping)
                records, row_errors = self._records_for_table(source_path, grid, table, roles, mapping)
                if self.max_records:
                    records = records[: self.max_records]
                sheet_out["tables"].append({"table_id": table.table_id, "roles": {
                    role: [{"column_index": p["profile"].index, "column_letter": p["profile"].letter,
                            "header": p["profile"].header, "confidence": p["confidence"],
                            "heuristic": p["heuristic"], "user_set": p.get("user_set", False)}
                           for p in items] for role, items in roles.items()},
                    "record_count": len(records), "data_row_count": len(table.rows),
                    "error_row_count": len(row_errors)})
                result["records"].extend(records)
                result["mapping_applied"][table.table_id] = {role: [p["profile"].letter for p in items]
                                                             for role, items in roles.items()}
            result["sheets"].append(sheet_out)

        result["observations"] = [self._to_observation_shape(r) for r in result["records"]]
        result["skipped_blank_cell_count"] = getattr(self, "_skipped_empty", 0)
        result["counts"] = {"records": len(result["records"]),
                            "sheets": len(result["sheets"]),
                            "tables": sum(len(s["tables"]) for s in result["sheets"]),
                            "parse_error_records": sum(1 for r in result["records"] if r["errors"]),
                            "empty_value_records": sum(1 for r in result["records"]
                                                       if r["parsed_value"]["kind"] in ("empty", "gap"))}
        result["quality"] = self._quality(result, started)
        result["engine"] = result["sheets"][0]["engine"] if result["sheets"] else None
        return result

    def _resolve(self, table: TableBlock, mapping: dict) -> dict[str, list[dict]]:
        per_column: dict[int, dict] = {}
        for p in table.columns:
            _, conf, heuristic = score_role(p.header, p)
            role, conf, heuristic = infer_one(p)
            per_column[p.index] = {"profile": p, "role": role, "confidence": conf, "heuristic": heuristic}

        roles: dict[str, list[dict]] = defaultdict(list)
        skip: set[int] = set()
        col_map = mapping.get("columns") or {}
        if isinstance(col_map, dict):
            pairs = list(col_map.items())
        elif isinstance(col_map, list):
            pairs = [(c.get("column"), c) for c in col_map]
        else:
            pairs = []
        for key, value in pairs:
            target = find_column(table, key)
            if target is None:
                continue
            if isinstance(value, dict):
                role = value.get("role")
                if role:
                    per_column[target.index] = {"profile": target, "role": str(role),
                                                "confidence": float(value.get("confidence", 1.0)),
                                                "heuristic": "USER_MAPPING", "user_set": True}
            else:
                role = str(value)
                per_column[target.index] = {"profile": target, "role": role, "confidence": 1.0,
                                            "heuristic": "USER_MAPPING", "user_set": True}
        for idx, item in list(per_column.items()):
            if item["role"] in ("skip", "ignore"):
                skip.add(idx)

        # exclusivity: value/min/max/place/time/group/definition/unit/source_note
        # get their best claimant; variable may repeat.
        for role in ROLES:
            claimants = [c for c in per_column.values() if c["role"] == role and c["profile"].index not in skip]
            if not claimants:
                continue
            if role in ("variable", "value"):
                roles[role] = sorted(claimants, key=lambda c: c["profile"].index)
            else:
                winner = max(claimants, key=lambda c: (c.get("user_set", False), c["confidence"]))
                roles[role] = [winner]
        if not roles.get("value"):
            # last resort: the most numeric non-role-taken column
            candidates = [c for c in table.columns
                          if c.index not in {r["profile"].index for rs in roles.values() for r in rs}]
            if candidates:
                best = max(candidates, key=lambda c: c.ratios()["numeric"])
                if best.ratios()["numeric"] > 0:
                    roles["value"] = [{"profile": best, "role": "value", "confidence": 0.3,
                                       "heuristic": "fallback:most-numeric-unclaimed-column"}]
        return dict(roles)

    def _records_for_table(self, source_path: str, grid: SheetGrid, table: TableBlock,
                           roles: dict[str, list[dict]], mapping: dict) -> tuple[list[dict], list[dict]]:
        records: list[dict] = []
        row_errors: list[dict] = []
        unit_col = (roles.get("unit") or [None])[0]
        time_col = (roles.get("time") or [None])[0]
        place_col = (roles.get("place") or [None])[0]
        group_col = (roles.get("group") or [None])[0]
        defn_col = (roles.get("definition") or [None])[0]
        note_col = (roles.get("source_note") or [None])[0]
        min_col = (roles.get("min") or [None])[0]
        max_col = (roles.get("max") or [None])[0]
        var_cols = roles.get("variable") or []
        value_cols = roles.get("value") or []
        forced_type = (mapping.get("observation_type") or "").upper() or None

        for row_index, values in table.rows:
            def cell_of(spec) -> tuple[Any, ColumnProfile | None]:
                if not spec:
                    return None, None
                p = spec["profile"]
                return (values[p.index - 1] if p.index - 1 < len(values) else None), p

            errs: list[dict] = []
            raw_time, time_profile = cell_of(time_col)
            time_info = parse_time_expression(raw_time)
            if time_col and time_info["resolution"] == "unresolved" and normalize_text(raw_time):
                errs.append({"code": "TIME_UNRESOLVED",
                             "detail": f"cannot normalise {raw_time!r} without a reign-era conversion rule"})
            raw_place, place_profile = cell_of(place_col)
            place_surface = normalize_text(raw_place) or None
            raw_group, _ = cell_of(group_col)
            raw_defn, _ = cell_of(defn_col)
            raw_note, _ = cell_of(note_col)
            raw_unit, _ = cell_of(unit_col)
            unit_original = normalize_text(raw_unit) or None
            raw_min, _ = cell_of(min_col)
            raw_max, _ = cell_of(max_col)
            parsed_min = parse_numeric_text(raw_min) if raw_min is not None else {"kind": "empty", "numeric": None}
            parsed_max = parse_numeric_text(raw_max) if raw_max is not None else {"kind": "empty", "numeric": None}

            variable_parts = []
            for spec in var_cols:
                v, p = cell_of(spec)
                if normalize_text(v):
                    variable_parts.append(f"{p.header}={normalize_text(v)}")

            for vspec in value_cols:
                vp = vspec["profile"]
                raw_value = values[vp.index - 1] if vp.index - 1 < len(values) else None
                parsed = parse_numeric_text(raw_value)
                if parsed["kind"] == "empty" and not self.emit_empty_cells:
                    # a *blank* cell is optional; an explicit gap token (闕/缺/無) is
                    # evidence of absence and is always emitted below
                    self._skipped_empty += 1
                    continue
                if parsed["kind"] == "error":
                    errs.append({"code": "VALUE_PARSE_FAILED", "detail": parsed["notes"]})
                if parsed["kind"] == "gap":
                    errs.append({"code": "VALUE_GAP_RECORDED",
                                 "detail": f"source marks this cell missing: {parsed['raw']!r}"})

                local_unit = unit_original
                unit_source = "unit_column" if unit_original else None
                if not local_unit and parsed.get("inline_unit"):
                    local_unit = parsed["inline_unit"]
                    unit_source = "inline_in_value"
                if not local_unit:
                    # unit may be declared inside the header, e.g. 人口（萬）
                    hm = re.search(r"[（(]([^）)]{1,8})[）)]", vp.header)
                    if hm and any(u in hm.group(1) for u in HISTORICAL_UNITS + ("%",)):
                        local_unit = hm.group(1)
                        unit_source = "header_parenthetical"

                # a value column with no explicit variable column names the
                # variable after its own header (e.g. "戶数" -> variable 戶数)
                var_text = "/".join(variable_parts) if variable_parts else (vp.header or f"col_{vp.letter}")
                defn_text = normalize_text(raw_defn) or None
                type_basis = infer_observation_type(vp.header, defn_text, raw_note,
                                                    normalize_text(raw_value), var_text)
                obs_type = forced_type or type_basis["observation_type"]
                if forced_type:
                    type_basis = dict(type_basis, basis=f"USER_MAPPING:{forced_type}",
                                      inferred=type_basis["observation_type"])

                uncertainty: dict[str, Any] = {}
                if parsed_min.get("numeric") is not None:
                    uncertainty["min"] = parsed_min["numeric"]
                    uncertainty["min_original"] = parsed_min["raw"]
                if parsed_max.get("numeric") is not None:
                    uncertainty["max"] = parsed_max["numeric"]
                    uncertainty["max_original"] = parsed_max["raw"]
                if parsed.get("approx"):
                    uncertainty["approx_marker"] = True
                if uncertainty.get("min") is not None and uncertainty.get("max") is not None:
                    uncertainty["basis"] = "explicit_min_max_columns"
                elif uncertainty:
                    uncertainty["basis"] = "partial"
                if parsed["kind"] == "gap":
                    uncertainty["basis"] = "source_marks_cell_missing"
                    uncertainty["missingness_status"] = "NOT_RECORDED"

                cell_ref = f"{vp.letter}{row_index}"
                locator = {
                    "sheet": grid.name, "table": table.table_id,
                    "row": row_index, "column": vp.index, "cell": cell_ref,
                    "column_header": vp.header, "header_row_index": table.header_row_index,
                    "role_confidence": vspec["confidence"], "role_heuristic": vspec["heuristic"],
                    "time_column": time_profile.letter if time_profile else None,
                    "place_column": place_profile.letter if place_profile else None,
                    "format": grid.source_format, "engine": grid.engine,
                }
                original_text = parsed["raw"]
                record = {
                    "record_id": stable_record_id(source_path, grid.name, table.table_id, row_index,
                                                  vp.index, variable_parts, obs_type),
                    "source_path": str(source_path),
                    "format": grid.source_format, "engine": grid.engine,
                    "sheet": grid.name, "table": table.table_id,
                    "row_index": row_index, "column_index": vp.index, "cell_ref": cell_ref,
                    "header": vp.header, "column_role": vspec["role"],
                    "variable": var_text,
                    "original_value": original_text,
                    "parsed_value": parsed,
                    "numeric": parsed.get("numeric"),
                    "unit_original": local_unit,
                    "unit_normalized": self._normalize_unit(local_unit, mapping),
                    "unit_source": unit_source,
                    "definition": defn_text,
                    "time_original": time_info["time_original"],
                    "time_start": time_info["time_start"], "time_end": time_info["time_end"],
                    "time_granularity": time_info["time_granularity"],
                    "time_start_year": time_info["time_start_year"],
                    "time_end_year": time_info["time_end_year"],
                    "time_resolution_status": time_info["resolution"],
                    "reign_title": time_info["reign_title"], "reign_year": time_info["reign_year"],
                    "reign_year_text": time_info["reign_year_text"],
                    "calendar_system": time_info["calendar_system"],
                    "place_original": (None if raw_place is None else str(raw_place)),
                    "place": place_surface,
                    "place_ref": None,
                    "group_original": (None if raw_group is None else str(raw_group)),
                    "group": normalize_text(raw_group) or None,
                    "min_original": parsed_min.get("raw"), "max_original": parsed_max.get("raw"),
                    "observation_type": obs_type, "observation_type_basis": type_basis["basis"],
                    "observation_type_markers": type_basis.get("markers", []),
                    "coverage": normalize_text(raw_note) or mapping.get("coverage") or None,
                    "coverage_source": "source_note_column" if normalize_text(raw_note) else (
                        "user_mapping" if mapping.get("coverage") else None),
                    "source_note": normalize_text(raw_note) or None,
                    "uncertainty": uncertainty,
                    "errors": list(errs),
                    "epistemic_notes": self._epistemic_notes(obs_type, parsed, time_info, place_surface),
                    "row_error_count": len(errs),
                    "confidence": round(float(vspec["confidence"]), 3),
                    "source_location": {
                        "sheet": grid.name, "row": row_index, "column": vp.index, "cell": cell_ref,
                        "page": None, "block_id": table.table_id, "paragraph_id": None,
                        "char_start": None, "char_end": None,
                        "quote_hash": sha256_text(original_text if original_text is not None else ""),
                        "locator_json": locator,
                    },
                    "locator_json": locator,
                }
                if self.include_unmapped_columns:
                    record["row_cells"] = {column_letter(j + 1): (None if v is None else str(v))
                                           for j, v in enumerate(values)}
                records.append(record)

            if not value_cols:
                errs.append({"code": "NO_VALUE_COLUMN", "detail": "no numeric or mapped value column in this table"})
            if errs:
                row_errors.append({"row_index": row_index, "errors": errs})
        return records, row_errors

    @staticmethod
    def _epistemic_notes(obs_type: str, parsed: dict, time_info: dict, place: str | None) -> list[str]:
        notes = []
        if obs_type == "ADMINISTRATIVE":
            notes.append("ADMINISTRATIVE: registered/reported count; must NOT be equated with real population (docs/07 §5)")
        if obs_type == "PROXY":
            notes.append("PROXY measurement: requires a separate ProxyInterpretation before any climate claim")
        if parsed["kind"] == "gap":
            notes.append("source marks this cell as missing (NOT_RECORDED, not zero)")
        if parsed.get("approx"):
            notes.append("value carries an approximation marker in its own text")
        if time_info["resolution"] == "unresolved" and time_info["reign_title"]:
            notes.append(f"time kept as reign expression ({time_info['reign_title']}); awaiting calendar engine conversion")
        if not place:
            notes.append("no place on this row: observation is place-unbound, do not attribute silently")
        return notes

    def _normalize_unit(self, unit: str | None, mapping: dict) -> str | None:
        """Optional only. Never invents a magnitude conversion -- it maps a
        spelling to a canonical *name*, and the conversion rule itself must be
        versioned by the metrology engine."""
        if not unit:
            return None
        table = dict(mapping.get("units") or {})
        table.update(self.locale_units)
        key = normalize_text(unit)
        for k, v in table.items():
            if normalize_text(k) == key:
                return v if isinstance(v, str) else (v or {}).get("canonical")
        return None

    def _to_observation_shape(self, r: dict) -> dict:
        """Ready for the locked ``Observation`` table (caller still assigns ids)."""
        return {
            "variable": r["variable"],
            "source_location": r["source_location"],
            "original_value_json": {"raw": r["original_value"], "parsed": r["parsed_value"]},
            "parsed_value_json": {"kind": r["parsed_value"]["kind"], "numeric": r["numeric"],
                                  "coerced": r["parsed_value"].get("coerced", False),
                                  "method": r["parsed_value"].get("method")},
            "unit_original": r["unit_original"], "unit_normalized": r["unit_normalized"],
            "definition": r["definition"], "time_start": r["time_start"], "time_end": r["time_end"],
            "place_ref": r["place_ref"], "group_ref": r["group"],
            "observation_type": r["observation_type"], "coverage": r["coverage"],
            "uncertainty_json": r["uncertainty"], "confidence": r["confidence"],
            "record_id": r["record_id"], "errors": r["errors"],
        }

    def _quality(self, result: dict, started) -> dict:
        records = result.get("records", [])
        missingness: dict[str, dict] = {}
        seen_by_key: dict[tuple, list[str]] = defaultdict(list)
        units_by_variable: dict[str, set] = defaultdict(set)
        unresolved_time = unresolved_place = unresolved_unit = 0
        for r in records:
            for role, rec_key in (("time", "time_original"), ("place", "place"),
                                  ("unit", "unit_original"), ("definition", "definition"),
                                  ("group", "group"), ("source_note", "source_note"),
                                  ("value", "original_value")):
                value = r.get(rec_key)
                key = role
                m = missingness.setdefault(key, {"missing": 0, "total": 0, "gap": 0})
                m["total"] += 1
                if value is None or (isinstance(value, str) and not value.strip()):
                    m["missing"] += 1
                if r["parsed_value"]["kind"] == "gap":
                    m["gap"] += 1
            key = (r["time_start"], r["place"], r["variable"], r["group"])
            seen_by_key[key].append(r["cell_ref"])
            if r["numeric"] is not None:
                if r["time_resolution_status"] == "unresolved":
                    unresolved_time += 1
                if not r["place"]:
                    unresolved_place += 1
                if not r["unit_original"]:
                    unresolved_unit += 1
                units_by_variable[r["variable"]].add(r["unit_original"] or "<none>")

        duplicates = {f"{k[0]}|{k[1]}|{k[2]}|{k[3]}": v for k, v in seen_by_key.items()
                      if len(v) > 1 and any(kk is not None for kk in k)}
        unit_conflicts = [{"variable": var, "units": sorted(u, key=lambda x: (x is None, str(x))),
                           "count": len(u)} for var, u in sorted(units_by_variable.items()) if len(u) > 1]
        parse_error_rows: dict[int, list] = defaultdict(list)
        for r in records:
            for e in r["errors"]:
                parse_error_rows[r["row_index"]].append(e["code"])
        # cells that were entirely blank still count as missing even though no
        # record was emitted for them, otherwise missingness understates the file
        skipped = int(result.get("skipped_blank_cell_count", 0) or 0)
        value_report = missingness.setdefault("value", {"missing": 0, "total": 0, "gap": 0})
        value_report["missing"] = value_report.get("missing", 0) + skipped
        value_report["total"] = value_report.get("total", 0) + skipped
        value_report["blank_without_record"] = skipped
        for m in missingness.values():
            m["missing_ratio"] = round(m["missing"] / max(m["total"], 1), 4)

        return {
            "row_count": len(records),
            "parse_error_count": sum(len(v) for v in parse_error_rows.values()),
            "parse_errors_by_row": [{"row_index": k, "codes": sorted(set(v))}
                                    for k, v in sorted(parse_error_rows.items())][:200],
            "missingness": missingness,
            "duplicate_candidates": [{"key": k, "cells": v} for k, v in
                                     sorted(duplicates.items(), key=lambda kv: -len(kv[1]))[:100]],
            "duplicate_candidate_count": len(duplicates),
            "unit_conflicts": unit_conflicts[:100],
            "unit_conflict_count": len(unit_conflicts),
            "unresolved_time_count": unresolved_time,
            "unresolved_place_count": unresolved_place,
            "unresolved_unit_count": unresolved_unit,
            "gap_marked_cell_count": sum(1 for r in records if r["parsed_value"]["kind"] == "gap"),
            "administrative_record_count": sum(1 for r in records if r["observation_type"] == "ADMINISTRATIVE"),
            "proxy_record_count": sum(1 for r in records if r["observation_type"] == "PROXY"),
            "estimate_record_count": sum(1 for r in records if r["observation_type"] == "ESTIMATE"),
            "direct_record_count": sum(1 for r in records if r["observation_type"] == "DIRECT"),
            "generated_at": started.isoformat(),
        }


# --------------------------------------------------------------------------- #
# module-level helpers used above
# --------------------------------------------------------------------------- #
def infer_one(profile: ColumnProfile) -> tuple[str, float, str]:
    """Single-column role guess with all roles visible (for the mapping UI)."""
    role, conf, heuristic = score_role(profile.header, profile)
    return role, conf, heuristic


def sha256_text(text: str) -> str:
    import hashlib
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def stable_record_id(source_path: str, sheet: str, table: str, row: int, col: int,
                     variable_parts: list[str], obs_type: str) -> str:
    import hashlib
    payload = "::".join([os.path.basename(str(source_path)), sheet, table, str(row), str(col),
                         "/".join(variable_parts), obs_type])
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


