"""Historical Calendar Engine (docs/28, P0-1).

Guarantees this module is responsible for:

* the **original expression is never overwritten** — every returned record keeps
  ``original_expression`` verbatim and only ever *adds* a normalized interval;
* every conversion carries ``conversion_rule_id`` + rule version + the explicit
  assumption list + an uncertainty object + a confidence (docs/28 "Any conversion
  must record rule/version, assumptions, uncertainty");
* where the data does not support a single day, the engine returns a **range** or
  ``UNKNOWN`` with a machine-readable reason instead of inventing a date;
* the sexagenary day-cycle anchor, the lunar-table authority policy and the
  平朔/定朔 (大统历 vs 时宪历) choice are visible in the output, not hidden.

Astronomy is deliberately modest: the new-moon and solar-longitude series are
validated at runtime against the published dates shipped in
``hcis/data/lunar_months.json`` (:meth:`CalendarEngine.self_test`). Rows that are
only rule output are flagged ``evidence_backed=False`` and widen the emitted
band; the engine never claims table-level authority it has not got.
"""
from __future__ import annotations

import json
import math
import re
import uuid
from dataclasses import dataclass, field
from datetime import date, timedelta
from pathlib import Path
from typing import Any, Optional

from hcis.core.enums_ext import CandidateStatus
from hcis.core.versions import build_versions, sha256_of

DATA_DIR = Path(__file__).resolve().parents[1] / "data"

ENGINE_NAME = "hcis.calendar_engine"
RULE_VERSION = "calendar_rc0_1"

CALENDAR_LUNAR_MING = "CHINESE_LUNISOLAR_MING"
CALENDAR_LUNAR_QING = "CHINESE_LUNISOLAR_QING_SHIXIAN"
CALENDAR_GREGORIAN = "GREGORIAN"
CALENDAR_JULIAN = "JULIAN"
CALENDAR_FUZZY = "FUZZY_HISTORICAL"
CALENDAR_UNKNOWN = "UNKNOWN"

GREGORIAN_SWitCHOVER = date(1582, 10, 15)

MEAN_SYNODIC = 29.530588861
NM_JD0 = 2451550.09766          # new moon k=0 (Meeus ch.49 principal moments, epoch 2000-01-06)
JDN_TO_ORDINAL = 1721425        # JDN = date.toordinal() + JDN_TO_ORDINAL (2000-01-01 -> 2451545)
CHINA_TZ_HOURS = 8.0
ZHONGQI_LONGITUDES = [(270 + 30 * i) % 360 for i in range(12)]

STEMS = "甲乙丙丁戊己庚辛壬癸"
BRANCHES = "子丑寅卯辰巳午未申酉戌亥"
CYCLE60 = [STEMS[i % 10] + BRANCHES[i % 12] for i in range(60)]

_SIMPLE = {"〇": 0, "零": 0, "一": 1, "壹": 1, "二": 2, "贰": 2, "两": 2, "兩": 2, "三": 3, "叁": 3,
           "四": 4, "肆": 4, "五": 5, "伍": 5, "六": 6, "陆": 6, "七": 7, "柒": 7, "八": 8, "捌": 8,
           "九": 9, "玖": 9}
_UNITS = {"十": 10, "拾": 10, "百": 100, "佰": 100, "千": 1000, "仟": 1000, "萬": 10000, "万": 10000}

MONTH_NAMES = {"正": 1, "一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8,
               "九": 9, "十": 10, "十一": 11, "冬": 11, "十二": 12, "腊": 12, "端": 1}
_SEASON_MONTHS = {"春": (1, 2, 3), "夏": (4, 5, 6), "秋": (7, 8, 9), "冬": (10, 11, 12)}

APPROXIMATE_TERMS = {
    "初": {"kind": "DECAD", "month_days": (1, 10), "note": "初/早期数：一月之初十日（上旬）"},
    "上旬": {"kind": "DECAD", "month_days": (1, 10), "note": "上旬=朔后十日"},
    "中旬": {"kind": "DECAD", "month_days": (11, 20), "note": "中旬"},
    "下旬": {"kind": "DECAD", "month_days": (21, 30), "note": "下旬"},
    "旬": {"kind": "DECAD", "month_days": (1, 10), "note": "旬=十日之节，未指上下则以上旬为候选并保留歧义"},
    "朔": {"kind": "DAY", "month_days": (1, 1), "note": "朔=月之日（初一）"},
    "first": {"kind": "DAY", "month_days": (1, 1), "note": "month first day"},
    "望": {"kind": "DAY", "month_days": (15, 16), "note": "望=满月，通常十五或十六（望 day 随定朔漂移，须给区间）"},
    "既望": {"kind": "DAY", "month_days": (16, 17), "note": "既望=望明天，通常十六"},
    "晦": {"kind": "MONTH_END", "month_days": (29, 30), "note": "晦=月之末日，随月大小 29/30 不定"},
    "弦": {"kind": "DAY", "month_days": (7, 9), "note": "弦=上弦/下弦，未分则给宽区间"},
    "上弦": {"kind": "DAY", "month_days": (8, 9), "note": "上弦约初八初九"},
    "下弦": {"kind": "DAY", "month_days": (22, 24), "note": "下弦约廿二廿三"},
    "春": {"kind": "SEASON", "months": (1, 2, 3), "note": "春=孟春至季春（农历正月—三月）"},
    "夏": {"kind": "SEASON", "months": (4, 5, 6), "note": "夏=四月—六月"},
    "秋": {"kind": "SEASON", "months": (7, 8, 9), "note": "秋=七月—九月"},
    "冬": {"kind": "SEASON", "months": (10, 11, 12), "note": "冬=十月—十二月（《春秋》冬即十月之属，须保留歧义）"},
    "是岁": {"kind": "YEAR_ANCHOR", "note": "是岁=本年，须回指上文已确立之年；无上下文则 UNKNOWN"},
    "来年": {"kind": "YEAR_RELATIVE", "delta": 1, "note": "来年=次年（相对上文纪年）"},
    "明年": {"kind": "YEAR_RELATIVE", "delta": 1, "note": "明年=次年"},
    "去年": {"kind": "YEAR_RELATIVE", "delta": -1, "note": "去年=上年"},
    "前年": {"kind": "YEAR_RELATIVE", "delta": -2, "note": "前年"},
    "后年": {"kind": "YEAR_RELATIVE", "delta": 2, "note": "后年"},
    "岁除": {"kind": "DAY", "month_days": (30, 30), "months": (12, 12), "note": "岁除=腊月末日"},
}



# --------------------------------------------------------------------------- #
# small helpers
# --------------------------------------------------------------------------- #
def load_dataset(name: str) -> dict:
    """Read one shipped JSON dataset. Refuses to invent a default when missing."""
    path = DATA_DIR / name
    if not path.exists():
        raise FileNotFoundError(f"HCIS_DATA_MISSING:{name}")
    return json.loads(path.read_text(encoding="utf-8"))


def chinese_numeral_to_int(text: str) -> Optional[int]:
    """一 / 十二 / 廿三 / 三万 -> int. Returns None when the string is not a numeral."""
    text = (text or "").strip()
    if not text:
        return None
    if text.isdigit():
        return int(text)
    total, section, current = 0, 0, 0
    seen = False
    for ch in text:
        if ch in _SIMPLE:
            current = _SIMPLE[ch]
            seen = True
        elif ch in _UNITS:
            unit = _UNITS[ch]
            seen = True
            if unit == 10000:
                total = (total + section + (current or 1)) * unit
                section, current = 0, 0
            elif unit >= 10:
                section += (current if current else 1) * unit
                current = 0
            else:
                return None
        elif ch == "卅":
            section += 30
            current = 0
            seen = True
        elif ch == "廿":
            section += 20
            current = 0
            seen = True
        else:
            return None
    if not seen:
        return None
    return total + section + current


def int_to_chinese_numeral(value: int) -> str:
    digits = "零一二三四五六七八九"
    if value < 10:
        return digits[value]
    if value < 20:
        return "十" + (digits[value % 10] if value % 10 else "")
    if value < 100:
        return digits[value // 10] + "十" + (digits[value % 10] if value % 10 else "")
    if value < 1000:
        return digits[value // 100] + "百" + (int_to_chinese_numeral(value % 100) if value % 100 else "")
    return f"{value}"


_LUNAR_DAY_RE = re.compile(
    r"(初[一二三四五六七八九十]|卅|三十|廿[一二三四五六七八九]?|二十[一二三四五六七八九]?|"
    r"十[一二三四五六七八九]?)[日号]?")


def _parse_lunar_day(text: str) -> tuple[Optional[int], Optional[str]]:
    """初一 / 初十 / 十一 / 二十 / 廿三 / 三十 / 卅 (optionally +日) -> (day, token)."""
    for match in _LUNAR_DAY_RE.finditer(text):
        token = match.group(1)
        if token == "卅":
            value: Optional[int] = 30
        elif token == "廿":
            value = 20
        elif token.startswith("初"):
            value = chinese_numeral_to_int(token[1:])
        elif token.startswith("廿"):
            value = 20 + (chinese_numeral_to_int(token[1:]) or 0)
        else:
            value = chinese_numeral_to_int(token)
        if value is not None and 1 <= value <= 30:
            return value, match.group(0)
    return None, None


def julian_civil_to_gregorian(year: int, month: int, day: int) -> date:
    """Proleptic-Julian civil date -> proleptic-Gregorian civil date (same JDN)."""
    a = (14 - month) // 12
    y = year + 4800 - a
    m = month + 12 * a - 3
    jdn = day + (153 * m + 2) // 5 + 365 * y + y // 4 - 32083
    return date.fromordinal(jdn - JDN_TO_ORDINAL)


def gregorian_to_julian_civil(day: date) -> date:
    """Proleptic-Gregorian civil date -> the Julian civil date of the same instant."""
    jdn = day.toordinal() + JDN_TO_ORDINAL
    a = jdn + 32082
    b = (4 * a + 3) // 1461
    c = a - (1461 * b) // 4
    d = (5 * c + 2) // 153
    dom = c - (153 * d + 2) // 5 + 1
    month = d + 3 - 12 * (d // 10)
    year = b - 4800 + d // 10
    return date(year, month, dom)


class Sexagenary:
    """干支 cycles. Day cycle is a pure continuous count; the anchor is shipped data."""

    def __init__(self, dataset: Optional[dict] = None, offset: Optional[int] = None):
        self._data = dataset or load_dataset("hexagenary.json")
        self.stems = self._data["stems"]
        self.branches = self._data["branches"]
        self.cycle = self._data["cycle60"]
        self.day_offset = self._data["day_cycle"]["offset"] if offset is None else offset
        self.competing_offsets = self._data["day_cycle"].get("competing_offsets", [])
        self.year_formula_base = 4

    # -- arithmetic ------------------------------------------------------- #
    @staticmethod
    def jdn(day: date) -> int:
        return day.toordinal() + JDN_TO_ORDINAL

    @staticmethod
    def date_from_jdn(jdn: int) -> date:
        return date.fromordinal(jdn - JDN_TO_ORDINAL)

    def day_index(self, day: date, offset: Optional[int] = None) -> int:
        return (self.jdn(day) + (self.day_offset if offset is None else offset)) % 60

    def day_name(self, day: date, offset: Optional[int] = None) -> str:
        return self.cycle[self.day_index(day, offset)]

    def index_of_name(self, name: str) -> Optional[int]:
        name = (name or "").strip()
        return self.cycle.index(name) if name in self.cycle else None

    def is_legal_name(self, name: str) -> bool:
        return (name or "").strip() in self.cycle

    def parity_legal(self, name: str) -> bool:
        """甲丑-style names are impossible: stem and branch must share parity."""
        if len(name) != 2 or name[0] not in STEMS or name[1] not in BRANCHES:
            return False
        return (STEMS.index(name[0]) % 2) == (BRANCHES.index(name[1]) % 2)

    def day_occurrences(self, name: str, start: date, end: date,
                        offset: Optional[int] = None) -> list[date]:
        """Every civil day in [start, end] carrying ``name``. Empty list = no such day."""
        idx = self.index_of_name(name)
        if idx is None:
            return []
        out, cur = [], start
        span = (end - start).days
        for k in range(max(span + 1, 0)):
            cur = start + timedelta(days=k)
            if self.day_index(cur, offset) == idx:
                out.append(cur)
        return out

    def year_index(self, ce_year: int) -> int:
        return (ce_year - self.year_formula_base) % 60

    def year_name(self, ce_year: int) -> str:
        return self.cycle[self.year_index(ce_year)]

    def shift_day(self, name: str, delta: int) -> Optional[str]:
        idx = self.index_of_name(name)
        return None if idx is None else self.cycle[(idx + delta) % 60]

    def anchor_documentation(self, offset: Optional[int] = None) -> dict:
        off = self.day_offset if offset is None else offset
        doc = dict(self._data["day_cycle"])
        doc["offset_in_use"] = off
        doc["rule_version"] = self._data["_meta"]["rule_version"]
        doc["content_sha256"] = sha256_of(self._data["day_cycle"])
        return doc


# --------------------------------------------------------------------------- #
# astronomy
# --------------------------------------------------------------------------- #
def _sun_apparent_longitude(jd: float) -> float:
    """Low-precision apparent solar longitude (deg). Validated against published
    冬至 dates by :func:`CalendarEngine.self_test` (docs/28 month-11 anchor)."""
    T = (jd - 2451545.0) / 36525.0
    L0 = 280.46646 + 36000.76983 * T + 0.0003032 * T * T
    M = math.radians(357.52911 + 35999.05029 * T - 0.0001537 * T * T)
    C = ((1.914602 - 0.004817 * T - 0.000014 * T * T) * math.sin(M)
         + (0.019993 - 0.000101 * T) * math.sin(2 * M)
         + 0.000289 * math.sin(3 * M))
    omega = math.radians(125.04 - 1934.136 * T)
    return (L0 + C - 0.00569 - 0.00478 * math.sin(omega)) % 360.0


def _solve_longitude(target: float, jd_lo: float, jd_hi: float) -> Optional[float]:
    def f(jd):
        d = (_sun_apparent_longitude(jd) - target) % 360.0
        return d - 360.0 if d > 180 else d
    lo, hi, flo = jd_lo, jd_hi, f(jd_lo)
    if flo * f(hi) > 0:
        return None
    for _ in range(70):
        mid = (lo + hi) / 2.0
        fm = f(mid)
        if flo * fm <= 0:
            hi = mid
        else:
            lo, flo = mid, fm
    return (lo + hi) / 2.0


def winter_solstice_jd(ce_year: int) -> Optional[float]:
    approx = date(ce_year, 12, 21).toordinal() + JDN_TO_ORDINAL
    return _solve_longitude(270.0, approx - 6, approx + 6)


def jd_to_civil_day(jd: float, tz_hours: float = CHINA_TZ_HOURS) -> date:
    """Civil (calendar) day in which an ephemeris instant falls, at UTC+tz."""
    x = jd + 0.5 + tz_hours / 24.0
    z = math.floor(x)
    frac = x - z
    alpha = math.floor((z - 1867216.25) / 36524.25)
    a = z + 1 + alpha - math.floor(alpha / 4)
    b = a + 1524
    c = math.floor((b - 122.1) / 365.25)
    d = math.floor(365.25 * c)
    e = math.floor((b - d) / 30.6001)
    dayf = b - d - math.floor(30.6001 * e) + frac
    month = int(e - 1 if e < 14 else e - 13)
    year = int(c - 4716 if month > 2 else c - 4715)
    return date(year, month, math.floor(dayf))


def new_moon_jd(k: int, mode: str = "true") -> float:
    """k-th new moon (k=0 at 2000-01-06). ``mean`` = 平朔, ``true`` = 定朔."""
    if mode == "mean":
        return NM_JD0 + MEAN_SYNODIC * k
    if mode not in ("true", "meeus_truncated"):
        raise ValueError(f"UNKNOWN_NEW_MOON_MODE:{mode}")
    T = k / 1236.85
    jde = (NM_JD0 + 29.530588861 * k + 0.0015437 * T * T
           - 0.000000150 * T ** 3 + 0.00000000073 * T ** 4)
    E = 1 - 0.002516 * T - 0.00000741 * T * T
    M = math.radians(2.5534 + 29.10535669 * T - 0.0000218 * T * T + 0.00000011 * T ** 3)
    Mp = math.radians(201.5647 + 385.81693528 * T + 0.0107438 * T * T
                      + 0.00001239 * T ** 3 - 0.00000005859 * T ** 4)
    F = math.radians(160.7108 + 390.67050274 * T - 0.0103253 * T * T
                     - 0.000012423 * T ** 3 + 0.0000226 * T ** 4)
    corr = (-0.40720 * math.sin(Mp) + 0.17241 * E * math.sin(M)
            + 0.01608 * math.sin(2 * Mp) + 0.01039 * math.sin(2 * F)
            + 0.00739 * E * math.sin(M - Mp) - 0.00514 * E * math.sin(M + Mp)
            + 0.00208 * E * E * math.sin(2 * M) - 0.00111 * math.sin(Mp - 2 * F)
            - 0.00057 * math.sin(Mp + 2 * F) + 0.00056 * E * math.sin(2 * M + Mp)
            - 0.00041 * math.sin(M + 2 * Mp) + 0.00042 * math.sin(3 * Mp)
            + 0.00033 * E * math.sin(3 * M + Mp))
    return jde + corr


def new_moon_index_near(jd: float) -> int:
    return round((jd - NM_JD0) / MEAN_SYNODIC)


def new_moon_civil_day(k: int, mode: str = "true") -> date:
    return jd_to_civil_day(new_moon_jd(k, mode))


class LunarMonthAlgorithm:
    """置闰 / 月序 by rule: 冬至所在月为十一月, 无中气之月为闰月.

    Two modes are computed and compared. 平朔 is the 大统历-style mean count
    (the calendar actually in use before 1645), 定朔 the true-new-moon count used
    by the 时宪历 and by modern 历表. Divergence between them is reported, not
    resolved by fiat.
    """

    MODES = ("true", "mean")

    def __init__(self, tz_hours: float = CHINA_TZ_HOURS):
        self.tz = tz_hours

    def shuo(self, k: int, mode: str = "true") -> date:
        return jd_to_civil_day(new_moon_jd(k, mode), self.tz)

    def month_of_day(self, day: date, mode: str = "true") -> int:
        k = new_moon_index_near(day.toordinal() + JDN_TO_ORDINAL)
        while self.shuo(k, mode) > day:
            k -= 1
        while self.shuo(k + 1, mode) <= day:
            k += 1
        return k

    def zhongqi_in_month(self, k: int, mode: str = "true") -> list[float]:
        a = new_moon_jd(k, mode)
        b = new_moon_jd(k + 1, mode)
        la, lb = _sun_apparent_longitude(a), _sun_apparent_longitude(b)
        span = (lb - la) % 360.0
        found = []
        for target in ZHONGQI_LONGITUDES:
            if (target - la) % 360.0 <= span:
                hit = _solve_longitude(target, a - 1.0, b + 1.0)
                if hit is not None and a <= hit < b:
                    found.append(hit)
        return found

    def winter_solstice_month_index(self, ce_year: int, mode: str = "true") -> Optional[int]:
        ws = winter_solstice_jd(ce_year)
        if ws is None:
            return None
        ws_day = jd_to_civil_day(ws, self.tz)
        base = new_moon_index_near(ws)
        for cand in range(base - 3, base + 2):
            if self.shuo(cand, mode) <= ws_day < self.shuo(cand + 1, mode):
                return cand
        return None

    def _walk_labels(self, k11: int, count: int, mode: str = "true") -> dict[int, tuple[int, bool]]:
        """Month numbers for the months following (and including) a 冬至 month.

        Rule: 冬至所在月=十一月; the first month without a 中气 after it is the leap
        month and repeats the previous number. Only exact for 定气置闰; the 大统历
        used 平气, which is why 置闰 is never presented as authoritative.
        """
        out: dict[int, tuple[int, bool]] = {k11: (11, False)}
        prev, leap_used = 11, False
        for k in range(k11 + 1, k11 + count):
            if (not leap_used) and not self.zhongqi_in_month(k, mode):
                leap_used = True
                out[k] = (prev, True)
            else:
                prev = 12 if prev == 11 else (1 if prev == 12 else prev + 1)
                out[k] = (prev, False)
        return out

    def month_map(self, lunar_year: int, mode: str = "true") -> dict[int, tuple[int, bool]]:
        """k -> (month_number, is_leap) for the months *belonging to* lunar_year.

        The 正月 of lunar_year is the first month whose 朔 falls in that lunar year,
        so months 11/12 of lunar_year sit at the END of the range (civil Dec of
        lunar_year and Jan of lunar_year+1) — not at the head of the walk.
        """
        start = self.new_year_day(lunar_year, mode)
        end = self.new_year_day(lunar_year + 1, mode)
        if start is None or end is None:
            return {}
        k_start = self.month_of_day(start, mode)
        k_end = self.month_of_day(end, mode)
        k11 = self.winter_solstice_month_index(lunar_year - 1, mode)
        if k11 is None:
            return {}
        labels = self._walk_labels(k11, (k_end + 2) - k11, mode)
        return {k: labels[k] for k in range(k_start, k_end) if k in labels}

    def new_year_day(self, lunar_year: int, mode: str = "true") -> Optional[date]:
        k11 = self.winter_solstice_month_index(lunar_year - 1, mode)
        if k11 is None:
            return None
        labels = self._walk_labels(k11, 8, mode)
        for k in sorted(labels):
            if labels[k] == (1, False):
                return self.shuo(k, mode)
        return None

    def month_sequence(self, lunar_year: int, mode: str = "true", months: int = 15):
        """[(k, month_number, is_leap, shuo_day, next_shuo_day)] of lunar_year."""
        return [(k, num, is_leap, self.shuo(k, mode), self.shuo(k + 1, mode))
                for k, (num, is_leap) in sorted(self.month_map(lunar_year, mode).items())]

    def month_window(self, lunar_year: int, month: int, leap: bool = False,
                     mode: str = "true") -> Optional[tuple[date, date]]:
        for k, (num, is_leap) in sorted(self.month_map(lunar_year, mode).items()):
            if num == month and is_leap == leap:
                return self.shuo(k, mode), self.shuo(k + 1, mode) - timedelta(days=1)
        return None

    def leap_month(self, lunar_year: int, mode: str = "true") -> Optional[int]:
        for k, (num, is_leap) in sorted(self.month_map(lunar_year, mode).items()):
            if is_leap:
                return num
        return None

    def boundary_margin_days(self, k: int, mode: str = "true") -> Optional[float]:
        """Smallest gap (days) between a 中气 instant and either edge of month k.

        A margin under ~1.5 days means the 置闰/月序 decision for this month is inside
        the accuracy of the shipped new-moon series, so the caller must widen the band
        or answer UNKNOWN instead of pretending precision.
        """
        a, b = new_moon_jd(k, mode), new_moon_jd(k + 1, mode)
        best: Optional[float] = None
        for target in ZHONGQI_LONGITUDES:
            hit = _solve_longitude(target, a - 33.0, b + 33.0)
            if hit is None:
                continue
            for edge in (a, b):
                d = abs(hit - edge)
                if d <= 33.0 and (best is None or d < best):
                    best = d
        return None if best is None else round(best, 3)


# --------------------------------------------------------------------------- #
# rule / table store
# --------------------------------------------------------------------------- #
@dataclass
class ReignEra:
    reign_title: str
    start_ce: int
    end_ce: int
    sovereign: Optional[str] = None
    dynastic_name: Optional[str] = None
    yuan_start_uncertainty_days: int = 60
    confidence: float = 0.0
    source: Optional[str] = None
    needs_review: bool = False
    not_a_reign_title: bool = False
    variant_names: list = field(default_factory=list)
    raw: dict = field(default_factory=dict)

    @property
    def rule_id(self) -> str:
        return f"REIGN:{self.reign_title}@{RULE_VERSION}"


class CalendarRuleStore:
    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = Path(data_dir) if data_dir else DATA_DIR
        self.eras: dict[str, ReignEra] = {}
        self.lunar: dict = {}
        self.sexagenary_data: dict = {}
        self.reload()

    def reload(self) -> None:
        eras_raw = json.loads((self.data_dir / "reign_eras_ming.json").read_text(encoding="utf-8"))
        self.eras = {}
        for row in eras_raw["eras"]:
            era = ReignEra(
                reign_title=row["reign_title"], start_ce=int(row["start_ce"]),
                end_ce=int(row["end_ce"]), sovereign=row.get("sovereign"),
                dynastic_name=row.get("dynastic_name"),
                yuan_start_uncertainty_days=int(row.get("yuan_start_uncertainty_days", 60)),
                confidence=float(row.get("confidence", 0.0)), source=row.get("source"),
                needs_review=bool(row.get("needs_review")),
                not_a_reign_title=bool(row.get("not_a_reign_title")),
                variant_names=list(row.get("variant_names") or []), raw=row)
            self.eras[era.reign_title] = era
            for alias in era.variant_names:
                if isinstance(alias, str) and alias:
                    self.eras.setdefault(alias, era)
        self.eras_raw = eras_raw
        self.lunar = json.loads((self.data_dir / "lunar_months.json").read_text(encoding="utf-8"))
        self.sexagenary_data = json.loads((self.data_dir / "hexagenary.json").read_text(encoding="utf-8"))

    # -- lookups ---------------------------------------------------------- #
    def era(self, title: str) -> Optional[ReignEra]:
        return self.eras.get((title or "").strip())

    def lunar_row(self, ce_year: int) -> Optional[dict]:
        for row in self.lunar.get("rows", []):
            if int(row.get("ce_year", -1)) == ce_year:
                return row
        return None

    def validated_lunar_row(self, ce_year: int) -> Optional[dict]:
        for row in self.lunar.get("validation_rows", []):
            if int(row.get("ce_year", -1)) == ce_year:
                return row
        return None

    def calibration_datums(self) -> list[dict]:
        return list(self.lunar.get("calibration_datums", []))


# --------------------------------------------------------------------------- #
# decomposition + candidates
# --------------------------------------------------------------------------- #
@dataclass
class DateDecomposition:
    original_expression: str
    calendar_system: str = CALENDAR_UNKNOWN
    reign_title: Optional[str] = None
    reign_year: Optional[int] = None
    ce_year_candidates: list = field(default_factory=list)
    lunar_month: Optional[int] = None
    leap_month: Optional[bool] = None
    lunar_day: Optional[int] = None
    sexagenary_day: Optional[str] = None
    sexagenary_year: Optional[str] = None
    approximate_expression: Optional[str] = None
    approximate_kind: Optional[str] = None
    gregorian: Optional[str] = None
    julian: Optional[str] = None
    fuzzy: Optional[dict] = None
    relative_to: Optional[dict] = None
    unrecognized_tokens: list = field(default_factory=list)
    warnings: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in self.__dict__.items()}


class CalendarEngine:
    """Parse + convert historical dates. Read-only with respect to the original."""

    def __init__(self, store: Optional[CalendarRuleStore] = None, *,
                 day_anchor_offset: Optional[int] = None, tz_hours: float = CHINA_TZ_HOURS):
        self.store = store or CalendarRuleStore()
        self.sexagenary = Sexagenary(self.store.sexagenary_data, offset=day_anchor_offset)
        self.algorithm = LunarMonthAlgorithm(tz_hours=tz_hours)
        self.rule_version = RULE_VERSION
        self._validation_cache: Optional[dict] = None

    # ------------------------------------------------------------------ #
    # parsing
    # ------------------------------------------------------------------ #
    def parse(self, expression: str, *, context: Optional[dict] = None) -> DateDecomposition:
        raw = expression if isinstance(expression, str) else str(expression)
        text = raw.strip()
        dec = DateDecomposition(original_expression=raw)
        if not text:
            dec.warnings.append("EMPTY_EXPRESSION")
            return dec

        rest = text
        # 1. reign title + year number --------------------------------- #
        m = re.search(r"([^{，,。;；\s]{2,4}?)(元|[一二三四五六七八九十廿卅\d]+)年", rest)
        if m:
            title = m.group(1)
            year_txt = m.group(2)
            era = self.store.era(title)
            if era is not None and not era.not_a_reign_title:
                dec.reign_title = era.reign_title
                dec.reign_year = 1 if year_txt == "元" else chinese_numeral_to_int(year_txt)
                if dec.reign_year is None:
                    dec.warnings.append(f"REIGN_YEAR_UNPARSED:{year_txt}")
                elif dec.reign_year == 1 and year_txt != "元":
                    dec.warnings.append("YUAN_NIAN_NOT_USED_FOR_FIRST_YEAR")
                rest = rest.replace(m.group(0), " ", 1)
            elif era is not None and era.not_a_reign_title:
                dec.warnings.append(f"NOT_A_REIGN_TITLE:{title}")
                dec.unrecognized_tokens.append(m.group(0))
                rest = rest.replace(m.group(0), " ", 1)
            else:
                # unknown reign title: keep verbatim, never guess
                dec.unrecognized_tokens.append(m.group(0))
                dec.warnings.append(f"UNKNOWN_REIGN_TITLE:{title}")
                rest = rest.replace(m.group(0), " ", 1)

        # 2. 干支 year (e.g. 己巳年) ------------------------------------- #
        m = re.search(r"([甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥])年", rest)
        if m:
            dec.sexagenary_year = m.group(1)
            if not self.sexagenary.is_legal_name(dec.sexagenary_year):
                dec.warnings.append(f"ILLEGAL_SEXAGENARY_NAME:{dec.sexagenary_year}")
            rest = rest.replace(m.group(0), " ", 1)

        # 3. leap + lunar month ----------------------------------------- #
        m = re.search(r"(闰\s*)?([正一二三四五六七八九十冬腊]{1,2})月", rest)
        if m:
            dec.leap_month = bool(m.group(1))
            token = m.group(2)
            dec.lunar_month = MONTH_NAMES.get(token)
            if dec.lunar_month is None:
                dec.warnings.append(f"UNRECOGNISED_MONTH_TOKEN:{token}")
            rest = rest.replace(m.group(0), " ", 1)
        else:
            dec.leap_month = None

        # 4. sexagenary day (bare, not followed by 年) ------------------- #
        for cand in re.finditer(r"([甲乙丙丁戊己庚辛壬癸][子丑寅卯辰巳午未申酉戌亥])", rest):
            token = cand.group(1)
            if token == dec.sexagenary_year:
                continue
            if dec.sexagenary_day is None:
                dec.sexagenary_day = token
                if not self.sexagenary.parity_legal(token):
                    dec.warnings.append(f"ILLEGAL_SEXAGENARY_NAME:{token}")
                rest = (rest[:cand.start()] + " " + rest[cand.end():]).strip()
                break

        # 5. lunar day number / approximate terms ------------------------ #
        day_value, day_token = _parse_lunar_day(rest)
        if day_value is not None:
            dec.lunar_day = day_value
            rest = rest.replace(day_token, " ", 1)

        for term, spec in APPROXIMATE_TERMS.items():
            if term and term in rest:
                dec.approximate_expression = dec.approximate_expression or term
                dec.approximate_kind = spec["kind"]
                rest = rest.replace(term, " ", 1)
                break

        # 6. explicit calendar-system markers ---------------------------- #
        for marker, system in (("儒略", CALENDAR_JULIAN), ("Julian", CALENDAR_JULIAN),
                               ("格里高", CALENDAR_GREGORIAN), ("Gregorian", CALENDAR_GREGORIAN),
                               ("公历", CALENDAR_GREGORIAN), ("西历", CALENDAR_GREGORIAN),
                               ("阳历", CALENDAR_GREGORIAN)):
            if marker in rest:
                dec.calendar_system = system
                rest = rest.replace(marker, " ", 1)

        # 7. proleptic Gregorian / Julian ISO input ----------------------- #
        m = re.search(r"(\d{4})[-/年](\d{1,2})[-/月](\d{1,2})日?", rest)
        if m:
            y, mo, d = (int(x) for x in m.groups())
            try:
                if dec.calendar_system == CALENDAR_JULIAN:
                    dec.julian = date(y, mo, d).isoformat()
                    dec.gregorian = julian_civil_to_gregorian(y, mo, d).isoformat()
                else:
                    dec.gregorian = date(y, mo, d).isoformat()
                    dec.calendar_system = CALENDAR_GREGORIAN
                rest = rest.replace(m.group(0), " ", 1)
            except ValueError:
                dec.warnings.append("ISO_DATE_OUT_OF_RANGE")

        if dec.approximate_kind in ("SEASON", "DECAD", "YEAR_ANCHOR", "YEAR_RELATIVE"):
            dec.calendar_system = CALENDAR_FUZZY if dec.calendar_system == CALENDAR_UNKNOWN else dec.calendar_system

        leftovers = re.sub(r"[\s，。、；：,.;:（）()「」『』\[\]-]+", "", rest)
        if leftovers:
            dec.unrecognized_tokens.append(leftovers)
            dec.warnings.append(f"UNRECOGNISED_RESIDUE:{leftovers}")

        if dec.calendar_system == CALENDAR_UNKNOWN:
            if dec.reign_title or dec.lunar_month or dec.sexagenary_day or dec.sexagenary_year:
                dec.calendar_system = self._default_lunar_system(dec)
        dec.relative_to = dict(context or {})
        if dec.approximate_expression in ("是岁", "来年", "明年", "去年", "前年", "后年") and not context:
            dec.warnings.append("RELATIVE_EXPRESSION_WITHOUT_ANCHOR_YEAR")
        return dec

    def _default_lunar_system(self, dec: DateDecomposition) -> str:
        if dec.reign_title:
            era = self.store.era(dec.reign_title)
            if era and era.end_ce >= 1645:
                return CALENDAR_LUNAR_QING
            return CALENDAR_LUNAR_MING
        return CALENDAR_LUNAR_MING

    # ------------------------------------------------------------------ #
    # conversion
    # ------------------------------------------------------------------ #
    def convert(self, expression: str, *, context: Optional[dict] = None) -> list[dict]:
        """Return one or more candidate normalized intervals.

        The list is ordered best-supported first. Nothing here mutates the input;
        ``original_expression`` is echoed verbatim into every candidate.
        """
        dec = self.parse(expression, context=context)
        candidates = self._candidates_for(dec, context=context)
        for cand in candidates:
            cand["original_expression"] = dec.original_expression
            cand["decomposition"] = dec.as_dict()
            cand["rule_version"] = self.rule_version
            cand.setdefault("engine", {"name": ENGINE_NAME, **build_versions()})
        return candidates

    # -- internals ------------------------------------------------------- #
    def _lunar_year_of(self, dec: DateDecomposition, context: Optional[dict]) -> Optional[int]:
        if dec.reign_title and dec.reign_year:
            era = self.store.era(dec.reign_title)
            if era:
                return era.start_ce + dec.reign_year - 1
        if dec.sexagenary_year:
            idx = self.sexagenary.index_of_name(dec.sexagenary_year)
            if idx is not None:
                anchor = (context or {}).get("ce_year") or (dec.reign_year and 0)
                lo = int(anchor) - 60 if anchor else 1368
                hi = int(anchor) + 120 if anchor else 1722
                return [y for y in range(lo, hi) if (y - 4) % 60 == idx]
        if (context or {}).get("lunar_year"):
            return int(context["lunar_year"])
        return None

    def _candidates_for(self, dec: DateDecomposition, *, context: Optional[dict] = None) -> list[dict]:
        out: list[dict] = []
        assumptions_base = self._assumptions(dec)

        # 0. explicit Gregorian / Julian input --------------------------- #
        if dec.gregorian:
            d = date.fromisoformat(dec.gregorian)
            out.append(self._candidate(d.isoformat(), d.isoformat(), basis="OBSERVED_GREGORIAN",
                                       precision="DAY", rule_id=f"CR_GREGORIAN_IDENTITY@{RULE_VERSION}",
                                       confidence=0.98, assumptions=assumptions_base,
                                       uncertainty={"band_days": 0, "reason": "输入即格里历民用日"}))
            if dec.calendar_system != CALENDAR_GREGORIAN:
                out[0]["warnings"] = ["CALENDAR_SYSTEM_MISMATCH"]
            return out

        lunar_years = self._lunar_year_of(dec, context)
        if isinstance(lunar_years, int) and not isinstance(lunar_years, bool):
            lunar_years = [lunar_years]
        # 来年/明年/去年 are relative to the anchor year already established above
        if dec.approximate_kind == "YEAR_RELATIVE" and dec.approximate_expression in APPROXIMATE_TERMS:
            delta = APPROXIMATE_TERMS[dec.approximate_expression]["delta"]
            base = int((context or {}).get("lunar_year") or (context or {}).get("ce_year") or 0)
            if lunar_years:
                lunar_years = [int(y) + delta for y in lunar_years]
            elif base:
                lunar_years = [base + delta]
        if isinstance(lunar_years, list) and lunar_years and isinstance(lunar_years[0], list):
            lunar_years = [y for row in lunar_years for y in (row if isinstance(row, list) else [row])]

        # 1. reign-year-only (year window) -------------------------------- #
        if not lunar_years:
            unknown_reign = next((w for w in dec.warnings if w.startswith("UNKNOWN_REIGN_TITLE")), None)
            if unknown_reign:
                out.append(self._unknown_candidate(
                    reason=f"{unknown_reign}: 该年号不在本构建所带年号表内，绝不按猜测换算",
                    assumptions=assumptions_base,
                    extra={"unrecognized_tokens": dec.unrecognized_tokens,
                           "shipped_titles": sorted({e.reign_title for e in self.store.eras.values()
                                                     if not e.not_a_reign_title})[:12]}))
                return out
            if dec.reign_title:
                era = self.store.era(dec.reign_title)
                out.append(self._unknown_candidate(
                    reason="REIGN_YEAR_UNRESOLVED",
                    assumptions=assumptions_base,
                    extra={"era": era.raw if era else None}))
            else:
                out.append(self._unknown_candidate(reason="NO_DATING_TOKEN_FOUND",
                                                   assumptions=assumptions_base))
            return out

        for lunar_year in lunar_years:
            out.extend(self._candidates_for_year(dec, lunar_year, assumptions_base, context))
        out.sort(key=lambda c: (-c["confidence"], c["status"] != CandidateStatus.CANDIDATE))
        return out

    def _assumptions(self, dec: DateDecomposition) -> list[str]:
        a = [
            "civil day boundary = local midnight at UTC+8 (see lunar_months.json._meta.timezone_note)",
            "the sexagenary day cycle is continuous; anchor offset "
            f"{self.sexagenary.day_offset} with index 0 = 甲子 (hexagenary.json.day_cycle, status=CANDIDATE)",
        ]
        if dec.calendar_system in (CALENDAR_LUNAR_MING, CALENDAR_UNKNOWN) and self._in_ming_range(dec):
            a.append("Ming dates are read against 《大统历》(平朔/平气 tendency); the modern 定朔/定气 "
                     "reconstruction used here may differ by a whole month label or by one day in the 朔")
        else:
            a.append("post-1645 dates follow 《时宪历》定朔定气, which is what this rule implements")
        if dec.leap_month is False:
            a.append("month is explicitly non-leap (未书闰)")
        if dec.leap_month is None and dec.lunar_month:
            a.append("no 闰 marker in the expression, but the year's 置闰 is not table-backed: "
                     "a 闰 same-number month may exist")
        return a

    def _in_ming_range(self, dec: DateDecomposition) -> bool:
        if not dec.reign_title:
            return True
        era = self.store.era(dec.reign_title)
        return bool(era and era.start_ce < 1645)

    def _candidates_for_year(self, dec: DateDecomposition, lunar_year: int,
                             assumptions: list[str], context: Optional[dict]) -> list[dict]:
        cands: list[dict] = []
        row = self.store.validated_lunar_row(lunar_year) or self.store.lunar_row(lunar_year)
        evidence_backed = bool(row and row.get("evidence_backed"))
        band = 0 if evidence_backed else 1
        local_assumptions = list(assumptions)
        if not evidence_backed:
            local_assumptions.append(
                f"lunar table row for {lunar_year} is COMPUTED_BY_RULE (authority="
                f"{(row or {}).get('authority', 'ABSENT')}), not an历表, so a ±1 day band is applied")

        # year-only window (lowest precision, always available) ---------- #
        if dec.reign_title and dec.reign_year:
            era = self.store.era(dec.reign_title)
            if era:
                year_start = self._year_window(lunar_year)
                if year_start:
                    s, e = year_start
                    unc = {"band_days": era.yuan_start_uncertainty_days,
                           "reason": "改元之日多在年内某月，元年区间按年外不确定度放宽"}
                    cands.append(self._candidate(
                        s.isoformat(), e.isoformat(), basis="REIGN_YEAR_WINDOW", precision="YEAR",
                        rule_id=era.rule_id, confidence=min(0.9, era.confidence),
                        assumptions=[f"reign era from {era.source}"] + local_assumptions,
                        uncertainty=unc,
                        extra={"era": era.raw, "lunar_year": lunar_year}))
        else:
            ws = self._year_window(lunar_year)
            if ws:
                s, e = ws
                cands.append(self._candidate(s.isoformat(), e.isoformat(), basis="LUNAR_YEAR_WINDOW",
                                             precision="YEAR", rule_id=f"CR_LUNAR_YEAR@{RULE_VERSION}",
                                             confidence=0.55, assumptions=local_assumptions,
                                             uncertainty={"band_days": 2 + band, "reason": "农历年区间"}))

        if dec.lunar_month is None:
            # a season / relative-year phrase may stand alone (e.g. 「崇祯二年冬」「是岁」):
            # it still deserves a coarse candidate, but never a day-level one.
            if dec.approximate_kind in ("SEASON", "DECAD", "YEAR_ANCHOR", "YEAR_RELATIVE"):
                season = APPROXIMATE_TERMS.get(dec.approximate_expression or "", {})
                months = season.get("months")
                if dec.approximate_kind == "SEASON" and months:
                    starts = [self.algorithm.month_window(lunar_year, m, False, "true") for m in months]
                    starts = [w for w in starts if w]
                    if starts:
                        s, e = starts[0][0], starts[-1][1]
                        cands.append(self._candidate(
                            s.isoformat(), e.isoformat(), basis="APPROXIMATE_SEASON", precision="SEASON",
                            rule_id=f"CR_APPROX_SEASON@{RULE_VERSION}", confidence=0.35,
                            assumptions=local_assumptions + [season.get("note", "")],
                            uncertainty={"band_days": 3, "reason": "季节词跨数朔望月，且季节所指月份本身有争议"}))
                    else:
                        cands.append(self._unknown_candidate(
                            reason=f"SEASON_WINDOW_UNRESOLVED:{dec.approximate_expression}",
                            assumptions=local_assumptions))
                elif dec.approximate_kind in ("YEAR_ANCHOR", "YEAR_RELATIVE"):
                    anchored = bool((context or {}).get("lunar_year") or (context or {}).get("ce_year")
                                    or dec.reign_title)
                    if not anchored:
                        cands.append(self._unknown_candidate(
                            reason=f"RELATIVE_YEAR_NEEDS_ANCHOR:{dec.approximate_expression}",
                            assumptions=local_assumptions + [
                                "是岁/来年 指上文纪年；无上下文即不可换算，不得臆测"]))
                    else:
                        for cand in cands:
                            cand["assumptions"].append(
                                f"RELATIVE_YEAR_RESOLVED_TO_{lunar_year}: 上文纪年取自 context/年号")
            return cands

        # month window, both modes --------------------------------------- #
        windows: list[tuple[str, tuple[date, date], bool]] = []
        for mode in LunarMonthAlgorithm.MODES:
            win = self.algorithm.month_window(lunar_year, dec.lunar_month, bool(dec.leap_month), mode)
            if win:
                windows.append((mode, win, evidence_backed))
        if not windows:
            cands.append(self._unknown_candidate(
                reason=f"LUNAR_MONTH_WINDOW_UNRESOLVED:{lunar_year}:{dec.lunar_month}"
                       f"{'(闰)' if dec.leap_month else ''}",
                assumptions=local_assumptions,
                extra={"leap_month_of_year_computed": self.algorithm.leap_month(lunar_year),
                       "table_row": row}))
            return cands

        merged_start = min(w[1][0] for w in windows)
        merged_end = max(w[1][1] for w in windows)
        disagreement = len({(w[1][0].isoformat()) for w in windows}) > 1
        margins = [self.algorithm.boundary_margin_days(self.algorithm.month_of_day(merged_start, mode), mode)
                   for mode, _, _ in windows]
        tight_margin = min([m for m in margins if m is not None] or [99.0])
        if tight_margin < 1.5:
            band += 1
            local_assumptions.append(
                f"该月月首与最近中气相距仅 {tight_margin} 日，落在本历算系列的精度之内：月序/置闰本身可疑，"
                "band 已加 1 日")
        if dec.leap_month:
            local_assumptions.append(
                "求的是闰月：置闰需要历表支持；本构建的 中气置闰 规则实测仅 "
                f"{self.self_test()['leap_month']['hits']}/"
                f"{self.self_test()['leap_month']['total']}，故闰月一律不具单点权威")
        if disagreement:
            local_assumptions.append(
                "平朔(大统历式)与定朔(时宪历式)两种算法给出的同月月首不一致，区间取二者之并，"
                "不可择一冒充精度")
        confidence = 0.75 if evidence_backed and not disagreement else (0.5 if not disagreement else 0.35)

        # 1a. month + lunar day number ----------------------------------- #
        if dec.lunar_day:
            day = self._add_lunar_day(merged_start, dec.lunar_day, merged_end)
            if day is None:
                cands.append(self._unknown_candidate(
                    reason=f"LUNAR_DAY_BEYOND_MONTH:{dec.lunar_day}", assumptions=local_assumptions))
            else:
                span_days = (merged_end - merged_start).days + 1
                # a numbered day is anchored to the month start, so the band is
                # driven by the month-start uncertainty (and by 月大小 for 29/30)
                band_days = band + (1 if disagreement else 0) + (1 if dec.lunar_day >= span_days else 0)
                cands.append(self._candidate(
                    day.isoformat(), day.isoformat(), basis="LUNAR_DAY_NUMBER", precision="DAY",
                    rule_id=f"CR_LUNAR_DAY@{RULE_VERSION}", confidence=max(0.2, confidence - 0.1 * band_days),
                    assumptions=local_assumptions,
                    uncertainty={"band_days": band_days,
                                 "reason": "朔日不确定度 + 月大小(29/30)不确定度",
                                 "extends_to": [self._shift(day, -band_days).isoformat(),
                                                self._shift(day, band_days).isoformat()]},
                    widen=True))
        # 1b. month + sexagenary day ------------------------------------- #
        if dec.sexagenary_day:
            hits: list[date] = []
            cur = merged_start
            while cur <= merged_end:
                if self.sexagenary.day_name(cur) == dec.sexagenary_day:
                    hits.append(cur)
                cur = self._shift(cur, 1)
            if hits:
                for hit in hits:
                    cands.append(self._candidate(
                        hit.isoformat(), hit.isoformat(), basis="SEXAGENARY_DAY_IN_MONTH", precision="DAY",
                        rule_id=f"CR_SEXAGENARY_DAY@{RULE_VERSION}",
                        confidence=max(0.25, confidence - 0.05),
                        assumptions=local_assumptions,
                        uncertainty={"band_days": band + (1 if disagreement else 0),
                                     "reason": "干支日为连续计数，不确定度全部来自月首与历法选择",
                                     "extends_to": [self._shift(hit, -(band + 1)).isoformat(),
                                                    self._shift(hit, band + 1).isoformat()]},
                        widen=True,
                        extra={"sexagenary_day": dec.sexagenary_day}))
            else:
                conflict = self._month_conflict_alternatives(dec, lunar_year, merged_start, merged_end,
                                                             local_assumptions)
                cands.append(self._unknown_candidate(
                    reason=(f"SEXAGENARY_DAY_NOT_IN_MONTH_WINDOW:{dec.sexagenary_day}"
                            f"@{merged_start.isoformat()}..{merged_end.isoformat()}"),
                    assumptions=local_assumptions + [
                        "干支日与月序矛盾时，引擎不得平移干支以求好看：原样保留并记冲突，"
                        "再单列『或为邻月』『或为他锚』两类候选"],
                    extra={"conflict": True, "alternatives": conflict,
                           "table_row": row,
                           "anchor_documentation": self.sexagenary.anchor_documentation()}))
        # 1c. approximate expression ------------------------------------- #
        if dec.approximate_kind:
            cands.extend(self._approximate_candidates(dec, merged_start, merged_end, local_assumptions, band))
        # 1d. month-only interval (never dropped, it is the safe answer) -- #
        cands.append(self._candidate(
            merged_start.isoformat(), merged_end.isoformat(), basis="LUNAR_MONTH_WINDOW",
            precision="MONTH", rule_id=f"CR_LUNAR_MONTH_WINDOW@{RULE_VERSION}",
            confidence=confidence, assumptions=local_assumptions,
            uncertainty={"band_days": band + (1 if disagreement else 0),
                         "reason": "月首朔日的不确定度", "modes": [m for m, _, _ in windows],
                         "zhongqi_boundary_margin_days": tight_margin,
                         "mode_divergence": disagreement},
            extra={"month": dec.lunar_month, "leap": dec.lunar_month if dec.leap_month else None}))
        return cands

    # -- approximate ------------------------------------------------------ #
    def _approximate_candidates(self, dec: DateDecomposition, m_start: date, m_end: date,
                                assumptions: list[str], band: int) -> list[dict]:
        term = dec.approximate_expression
        spec = APPROXIMATE_TERMS.get(term, {})
        kind = spec.get("kind")
        out: list[dict] = []
        if kind == "DECAD":
            lo, hi = spec["month_days"]
            s = self._shift(m_start, lo - 1)
            e = min(self._shift(m_start, hi - 1), m_end)
            out.append(self._candidate(s.isoformat(), e.isoformat(), basis="APPROXIMATE_DECAD",
                                       precision="RANGE", rule_id=f"CR_APPROX_DECAD@{RULE_VERSION}",
                                       confidence=0.45, assumptions=assumptions + [spec["note"]],
                                       uncertainty={"band_days": band + 1, "reason": "初/旬只限定旬，不定日"}))
        elif kind == "DAY":
            lo, hi = spec["month_days"]
            s = self._shift(m_start, lo - 1)
            e = min(self._shift(m_start, hi - 1), m_end)
            out.append(self._candidate(s.isoformat(), e.isoformat(), basis="APPROXIMATE_PHRASE",
                                       precision="RANGE", rule_id=f"CR_APPROX_PHRASE@{RULE_VERSION}",
                                       confidence=0.5, assumptions=assumptions + [spec["note"]],
                                       uncertainty={"band_days": band + 1, "reason": "望/朔/晦随定朔漂移"}))
        elif kind == "MONTH_END":
            out.append(self._candidate(m_end.isoformat(), m_end.isoformat(), basis="APPROXIMATE_PHRASE",
                                       precision="DAY", rule_id=f"CR_APPROX_HUI@{RULE_VERSION}",
                                       confidence=0.4, assumptions=assumptions + [spec["note"]],
                                       uncertainty={"band_days": 1, "reason": "月大小 29/30 未知",
                                                    "extends_to": [self._shift(m_end, -1).isoformat(),
                                                                   m_end.isoformat()]},
                                       widen=False))
        elif kind == "SEASON":
            months = spec.get("months") or ()
            season_year = m_start.year
            first = self.algorithm.month_window(season_year, months[0], False, "true") if months else None
            last = self.algorithm.month_window(season_year, months[-1], False, "true") if months else None
            if first and last:
                s, e = first[0], last[1]
                out.append(self._candidate(s.isoformat(), e.isoformat(), basis="APPROXIMATE_SEASON",
                                           precision="SEASON", rule_id=f"CR_APPROX_SEASON@{RULE_VERSION}",
                                           confidence=0.35, assumptions=assumptions + [spec["note"]],
                                           uncertainty={"band_days": 3, "reason": "季节词跨三朔望月，且历法季节月序本身有争议"}))
            else:
                out.append(self._unknown_candidate(reason=f"SEASON_WINDOW_UNRESOLVED:{term}",
                                                   assumptions=assumptions))
        return out

    # -- conflict exploration -------------------------------------------- #
    def _month_conflict_alternatives(self, dec: DateDecomposition, lunar_year: int,
                                     m_start: date, m_end: date, assumptions: list[str]) -> list[dict]:
        """When 干支日 does not occur inside the computed month, offer the two
        honest explanations instead of a fabricated date."""
        alt: list[dict] = []
        name = dec.sexagenary_day
        # (i) neighbour month: the label may differ from the modern reconstruction
        for offset in (-1, 1):
            k = self.algorithm.month_of_day(m_start) + offset
            s = self.algorithm.shuo(k)
            e = self.algorithm.shuo(k + 1) - timedelta(days=1)
            hits = self.sexagenary.day_occurrences(name, s, e) if name else []
            if hits:
                for hit in hits:
                    alt.append(self._candidate(
                        hit.isoformat(), hit.isoformat(),
                        basis=f"ADJACENT_MONTH_SEXAGENARY_{offset:+d}", precision="DAY",
                        rule_id=f"CR_SEXAGENARY_CONFLICT_ADJACENT@{RULE_VERSION}", confidence=0.25,
                        assumptions=assumptions + [
                            f"月序标签可能与现代重构相差一月（置闰/历法差异），故 {name} 落在偏移 {offset} 的月内"],
                        uncertainty={"band_days": 2, "reason": "仅为冲突解释候选，非权威换算"},
                        extra={"conflict_alternative": True, "month_label_disagreement": True,
                               "as_written_month_window": [m_start.isoformat(), m_end.isoformat()]}))
        # (ii) alternative day anchor
        for comp in self.sexagenary.competing_offsets:
            off = comp.get("offset")
            if off is None:
                continue
            cur = m_start
            while cur <= m_end:
                if self.sexagenary.cycle[self.sexagenary.day_index(cur, off)] == name:
                    alt.append(self._candidate(
                        cur.isoformat(), cur.isoformat(), basis="ALTERNATIVE_DAY_ANCHOR", precision="DAY",
                        rule_id=f"CR_SEXAGENARY_ANCHOR_{off}@{RULE_VERSION}",
                        confidence=float(comp.get("confidence", 0.2)),
                        assumptions=assumptions + [f"采用竞争锚 offset={off}: {comp.get('reason', '')}"],
                        uncertainty={"band_days": 1, "reason": "锚点本身为 CANDIDATE"},
                        extra={"conflict_alternative": True, "anchor_offset": off}))
                    break
                cur = self._shift(cur, 1)
        return alt

    # -- year window ------------------------------------------------------ #
    def _year_window(self, lunar_year: int) -> Optional[tuple[date, date]]:
        s = self.algorithm.new_year_day(lunar_year)
        nxt = self.algorithm.new_year_day(lunar_year + 1)
        if s and nxt:
            return s, nxt - timedelta(days=1)
        if s:
            return s, self._shift(s, 383)
        return None

    @staticmethod
    def _shift(d: date, days: int) -> date:
        return d + timedelta(days=days)

    @staticmethod
    def _add_lunar_day(month_start: date, lunar_day: int, month_end: date) -> Optional[date]:
        candidate = month_start + timedelta(days=lunar_day - 1)
        return candidate if candidate <= month_end else None

    # -- candidate constructors ------------------------------------------ #
    def _candidate(self, start: str, end: str, *, basis: str, precision: str, rule_id: str,
                   confidence: float, assumptions: list[str], uncertainty: dict,
                   extra: Optional[dict] = None, widen: bool = False) -> dict:
        band = int(uncertainty.get("band_days", 0) or 0)
        if widen and band:
            s = self._shift(date.fromisoformat(start), -band).isoformat()
            e = self._shift(date.fromisoformat(end), band).isoformat()
        else:
            s, e = start, end
        return {
            "original_expression": None,                      # filled by convert()
            "normalized_start": s,
            "normalized_end": e,
            "exact_point_start": start,
            "exact_point_end": end,
            "calendar_system": "PROLEPTIC_GREGORIAN_UTC8_CIVIL_DAY",
            "basis": basis,
            "precision": precision,
            "conversion_rule_id": rule_id,
            "rule_version": self.rule_version,
            "assumptions": list(dict.fromkeys(assumptions)),
            "uncertainty": {**uncertainty, "band_days": band},
            "confidence": round(max(0.0, min(1.0, confidence)), 3),
            "status": CandidateStatus.CANDIDATE,
            "unknown_reason": None,
            "original_immutable": True,
            "is_derived_estimate": True,
            "evidence": [{"dataset": "hcis/data", "rule_version": self.rule_version}],
            "conflicts": [],
            **(extra or {}),
        }

    def _unknown_candidate(self, *, reason: str, assumptions: list[str],
                           extra: Optional[dict] = None) -> dict:
        payload = {
            "original_expression": None,
            "decomposition": None,
            "normalized_start": None,
            "normalized_end": None,
            "exact_point_start": None,
            "exact_point_end": None,
            "calendar_system": CALENDAR_UNKNOWN,
            "basis": "UNKNOWN",
            "precision": "UNKNOWN",
            "conversion_rule_id": f"CR_UNKNOWN@{RULE_VERSION}",
            "rule_version": self.rule_version,
            "assumptions": list(dict.fromkeys(assumptions)),
            "uncertainty": {"band_days": None, "reason": reason,
                            "policy": "docs/28: no source-backed table row (or an unresolved conflict) "
                                      "-> UNKNOWN; never invent a precise day"},
            "confidence": 0.0,
            "status": "UNKNOWN",
            "unknown_reason": reason,
            "original_immutable": True,
            "is_derived_estimate": True,
            "evidence": [{"dataset": "hcis/data", "rule_version": self.rule_version}],
            "conflicts": ["SEXAGENARY_MONTH_CONFLICT"] if "SEXAGENARY_DAY_NOT_IN_MONTH_WINDOW" in reason else [],
        }
        payload.update(extra or {})
        return payload

    # ------------------------------------------------------------------ #
    # locked-row shaping + persistence
    # ------------------------------------------------------------------ #
    def to_historical_date(self, expression: str, *, source_location_id: Optional[str] = None,
                           context: Optional[dict] = None) -> dict:
        """Shape the best candidate into the LOCKED ``HistoricalDate`` columns.

        The locked table has no lunar/leap/sexagenary/approximate/conversion_version
        columns, so those live in the additive decomposition artifact written by
        :meth:`persist` — never by adding columns to the locked table.
        """
        cands = self.convert(expression, context=context)
        primary = cands[0] if cands else None
        if primary is None:
            raise ValueError("NO_CANDIDATE")
        dec = primary["decomposition"]
        return {
            "id": str(uuid.uuid4()),
            "source_location_id": source_location_id,
            "original_expression": primary["original_expression"],
            "calendar_system": dec.get("calendar_system"),
            "reign_title": dec.get("reign_title"),
            "reign_year": dec.get("reign_year"),
            "normalized_start": primary["normalized_start"],
            "normalized_end": primary["normalized_end"],
            "conversion_rule_id": primary["conversion_rule_id"],
            "confidence": primary["confidence"],
            "_additive": {"decomposition": dec, "candidate": {k: v for k, v in primary.items()
                                                              if k != "decomposition"},
                          "alternatives": cands[1:]},
        }

    def persist(self, session, expression: str, *, source_location_id: Optional[str] = None,
                source_version_id: Optional[str] = None, context: Optional[dict] = None,
                actor: str = "CALENDAR_ENGINE") -> dict:
        """Write HistoricalDate + additive decomposition + rule version rows."""
        from hcis.domain.models import AuditEvent, HistoricalDate
        from hcis.domain.models_ext import ParsedArtifact, RuleVersion

        row = self.to_historical_date(expression, source_location_id=source_location_id, context=context)
        additive = row.pop("_additive")
        session.add(HistoricalDate(**row))
        artifact = ParsedArtifact(
            id=str(uuid.uuid4()), source_version_id=source_version_id,
            kind="CALENDAR_DECOMPOSITION", payload_json=additive,
            component=ENGINE_NAME, component_version=self.rule_version,
            model_version=build_versions()["application_version"],
            diagnostics_json={"warnings": additive["decomposition"].get("warnings", [])})
        session.add(artifact)
        self._ensure_rule_version(session, "CALENDAR", additive["candidate"]["conversion_rule_id"],
                                  self.rule_version, {"assumptions": additive["candidate"]["assumptions"],
                                                      "uncertainty": additive["candidate"]["uncertainty"]})
        session.add(AuditEvent(id=str(uuid.uuid4()), event_type="CALENDAR_CONVERSION", actor=actor,
                               object_ref=row["id"],
                               details_json={"original_expression": row["original_expression"],
                                             "normalized_start": row["normalized_start"],
                                             "normalized_end": row["normalized_end"],
                                             "conversion_rule_id": row["conversion_rule_id"],
                                             "original_immutable": True}))
        session.flush()
        return {"historical_date": row, "artifact_id": artifact.id, "candidates": additive["alternatives"]}

    @staticmethod
    def _ensure_rule_version(session, kind: str, name: str, version: str, notes: dict) -> None:
        from hcis.domain.models_ext import RuleVersion
        existing = session.query(RuleVersion).filter_by(kind=kind, name=name, version=version).first()
        if existing is None:
            session.add(RuleVersion(id=str(uuid.uuid4()), kind=kind, name=name, version=version,
                                    content_sha256=sha256_of(notes), notes=json.dumps(notes, ensure_ascii=False)))

    # ------------------------------------------------------------------ #
    # self-test of the astronomy against shipped published dates
    # ------------------------------------------------------------------ #
    def self_test(self) -> dict:
        if self._validation_cache is not None:
            return self._validation_cache
        solar = self.store.lunar.get("solar_term_validation", {})
        solar_hits, solar_miss = 0, []
        for row in solar.get("rows", []):
            js = winter_solstice_jd(int(row["ce_year"]))
            got = jd_to_civil_day(js).isoformat() if js else None
            if got == row["expected"]:
                solar_hits += 1
            else:
                solar_miss.append({"ce_year": row["ce_year"], "computed": got, "expected": row["expected"]})
        new_year_hits, new_year_miss, within_band = 0, [], 0
        rows = self.store.lunar.get("validation_rows", [])
        for row in rows:
            year = int(row["ce_year"])
            expected = row.get("new_year_gregorian")
            if not expected:
                continue
            got = self.algorithm.new_year_day(year, "true")
            if got and got.isoformat() == expected:
                new_year_hits += 1
                within_band += 1
            elif got:
                delta = abs((date.fromisoformat(expected) - got).days)
                if delta <= 1:
                    within_band += 1
                new_year_miss.append({"ce_year": year, "computed": got.isoformat(),
                                      "expected": expected, "abs_error_days": delta})
        leap_hits, leap_miss = 0, []
        for row in rows:
            year = int(row["ce_year"])
            expected = row.get("leap_month")
            if expected is None:
                continue
            got = self.algorithm.leap_month(year, "true")
            if got == expected:
                leap_hits += 1
            else:
                leap_miss.append({"ce_year": year, "computed": got, "expected": expected})
        total = len(rows)
        leap_total = sum(1 for r in rows if r.get("leap_month"))
        self._validation_cache = {
            "solar_term": {"hits": solar_hits, "total": len(solar.get("rows", [])), "misses": solar_miss},
            "new_year": {"hits": new_year_hits, "within_1_day_band": within_band, "total": total,
                         "misses": new_year_miss},
            "leap_month": {"hits": leap_hits, "total": leap_total, "misses": leap_miss,
                           "reliable": bool(leap_total) and leap_hits / leap_total >= 0.9},
            "band_days_declared_for_computed_rows": 1,
            "exact_day_authority": False,
            "leap_month_policy": ("置闰 is UNKNOWN unless an evidence_backed历表 row exists: the 中气置闰 "
                                  "rule is only as good as the 朔 instant, and the shipped series is ±1 day"),
            "conclusion": ("the rule is an approximation with a documented ±1 day band; it may generate "
                           "candidates but may not present a single CE day as verified"),
        }
        return self._validation_cache

    # ------------------------------------------------------------------ #
    # convenience: Julian <-> Gregorian
    # ------------------------------------------------------------------ #
    @staticmethod
    def julian_to_gregorian(day: date) -> date:
        """Civil date given in the Julian calendar -> Gregorian civil date."""
        return julian_civil_to_gregorian(day.year, day.month, day.day)

    @staticmethod
    def gregorian_to_julian(day: date) -> date:
        return gregorian_to_julian_civil(day)

    def lunar_window_for(self, lunar_year: int, month: int, *, leap: bool = False) -> dict:
        """Public month-window probe (used by the API and by tests)."""
        out = {}
        for mode in LunarMonthAlgorithm.MODES:
            out[mode] = self.algorithm.month_window(lunar_year, month, leap, mode)
        row = self.store.validated_lunar_row(lunar_year) or self.store.lunar_row(lunar_year)
        return {"windows": {k: [v[0].isoformat(), v[1].isoformat()] for k, v in out.items() if v},
                "table_row": row,
                "evidence_backed": bool(row and row.get("evidence_backed")),
                "leap_month_computed": {m: self.algorithm.leap_month(lunar_year, m)
                                        for m in LunarMonthAlgorithm.MODES}}


__all__ = ["CalendarEngine", "CalendarRuleStore", "DateDecomposition", "Sexagenary",
           "LunarMonthAlgorithm", "ReignEra", "chinese_numeral_to_int", "int_to_chinese_numeral",
           "load_dataset", "new_moon_jd", "winter_solstice_jd", "jd_to_civil_day",
           "julian_civil_to_gregorian", "gregorian_to_julian_civil",
           "RULE_VERSION", "CYCLE60", "APPROXIMATE_TERMS"]
