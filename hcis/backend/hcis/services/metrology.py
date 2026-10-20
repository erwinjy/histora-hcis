"""Historical Metrology / Currency Engine (docs/29, P0-2).

The point of this module is that a historical unit is **not a constant**:

* ``HistoricalUnit`` cards carry ``valid_time`` / ``valid_place`` /
  ``institutional_context`` / ``official_or_practical`` / ``definition`` / evidence;
* ``ConversionRule`` rows carry ``factor_min / factor_expected / factor_max``,
  uncertainty and a version, and are selected by (time, place, context, condition);
* silver↔copper-cash ratios live in ``currency_rates.json`` as time/place-scoped
  historical data — there is no global ratio anywhere in this module;
* the original value and unit are immutable and every normalized number is
  explicitly labelled a derived estimate.

When the shipped data cannot support a conversion the engine answers
``UNKNOWN`` with a machine-readable reason instead of falling back to a modern
constant. 石 is exercised deliberately: 大石/小石 (official vs private granary
mouth) and 荒/熟 (unhusked-damp vs cleaned-dry) must give different ranges, and
an unqualified 「石」 must surface the ambiguity rather than resolve it.
"""
from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

from hcis.core.versions import build_versions, sha256_of

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
ENGINE_NAME = "hcis.metrology"
RULE_VERSION = "metrology_rc0_1"

STATUS_CANDIDATE = "CANDIDATE"
STATUS_UNKNOWN = "UNKNOWN"

MODERN_TARGET_UNITS = {"LITRE", "GRAM", "KILOGRAM", "METRE", "SQUARE_METRE",
                       "COPPER_CASH_WEN", "COPPER_CASH_GUAN", "SILVER_TAEL", "GOLD_TAEL",
                       "PAPER_BAOCHAO", "MURE"}

# Default modern anchor per declared quantity type. QUANTITY_PACK / CURRENCY_COUNT have
# no modern physical anchor in this dataset, so they stay UNKNOWN unless the caller asks
# for a concrete target (e.g. 引->斤, 贯->文).
DEFAULT_TARGETS_BY_TYPE = {
    "VOLUME": ["LITRE"],
    "MASS": ["GRAM", "KILOGRAM"],
    "LENGTH": ["METRE"],
    "AREA": ["SQUARE_METRE"],
    "CURRENCY": ["COPPER_CASH_WEN"],
    "CURRENCY_COUNT": ["COPPER_CASH_WEN"],
    "QUANTITY_PACK": [],
}

# 荒/熟 (and related) condition axes. Values are labels only; the *rules* decide.
CONDITION_ALIASES = {
    "荒": "荒", "潮": "荒", "湿": "荒", "帶殻": "荒", "带壳": "荒", "未晒": "荒", "毛": "荒",
    "熟": "熟", "晒": "熟", "乾": "熟", "干": "熟", "净": "熟", "米": "熟", "粞": "熟",
}
_LARGE_SMALL_CONTEXTS = {
    "大石": "GRANARY_OFFICIAL_大石", "官石": "GRANARY_OFFICIAL_大石", "仓石": "GRANARY_OFFICIAL_大石",
    "小石": "PRIVATE_SMALL_小石", "民石": "PRIVATE_SMALL_小石", "减耗石": "PRIVATE_SMALL_小石",
}

# NOTE: 两 is deliberately NOT in the numeral class: "银一百两" must parse as value=100 unit=两,
# while "半斤八两" style idioms are handled by the unit table, not by number arithmetic.
_NUM_RE = re.compile(
    r"(?P<num>[零一二三四五六七八九十百千万萬壹贰叁肆伍陆柒捌玖拾佰仟0-9,.]+)\s*(?P<unit>[^\s0-9，,]{1,6})?")

_DIGITS = {"〇": 0, "零": 0, "○": 0, "一": 1, "壹": 1, "二": 2, "贰": 2, "三": 3, "叁": 3, "四": 4,
           "肆": 4, "五": 5, "伍": 5, "六": 6, "陆": 6, "七": 7, "柒": 7, "八": 8, "捌": 8, "九": 9, "玖": 9}
_MULT = {"十": 10, "拾": 10, "百": 100, "佰": 100, "千": 1000, "仟": 1000}
_BIG = {"万": 10000, "萬": 10000, "亿": 100000000, "億": 100000000}


def parse_chinese_number(text: str) -> Optional[float]:
    """五万 / 三万二千 / 壹佰两-ish numerals and arabic strings -> number, else None."""
    raw = (text or "").strip()
    if not raw:
        return None
    cleaned = raw.replace(",", "").replace("，", "")
    if re.fullmatch(r"\d+(\.\d+)?", cleaned):
        return float(cleaned)
    total, section, current, seen = 0.0, 0.0, 0.0, False
    for ch in cleaned:
        if ch in _DIGITS:
            current = _DIGITS[ch]
            seen = True
        elif ch in _MULT:
            unit = _MULT[ch]
            seen = True
            section += (current if current else 1.0) * unit
            current = 0.0
        elif ch in _BIG:
            unit = _BIG[ch]
            seen = True
            total = (total + section + (current if current else 1.0)) * unit
            section, current = 0.0, 0.0
        else:
            return None
    if not seen:
        return None
    return total + section + current


def _year(value: Any) -> Optional[int]:
    if value is None:
        return None
    text = str(value).strip()
    m = re.search(r"-?\d{3,4}", text)
    return int(m.group(0)) if m else None


def _overlaps(start: Optional[int], end: Optional[int], point: Optional[int]) -> bool:
    if point is None:
        return True                      # caller did not date it: keep, but flag later
    if start is None and end is None:
        return True
    if start is not None and point < start:
        return False
    if end is not None and point > end:
        return False
    return True


_BROAD_SCOPES = {"中国", "明", "清", "元", "宋", "唐", "金", "辽", "明/清中国", "明/清",
                 "南明", "民国", "全中国", "全国统一", "明初", "明后期", "清前期"}


def _place_match(rule_place: Optional[str], place: Optional[str]) -> str:
    """EXACT / SUBSTRING / BROAD / ABSENT / UNRELATED.

    BROAD    : the rule is scoped to a dynasty/polity (明, 清, 中国) rather than to a
               locality, so it is applicable anywhere inside it, but the regional
               difference it cannot express must stay flagged.
    ABSENT   : one side named no place -> the difference cannot be eliminated.
    UNRELATED: both name specific, disjoint localities (广东 vs 京师) -> not applicable;
               used only as a last resort with a penalty and never by :meth:`exchange`.
    """
    if not rule_place:
        return "ABSENT"
    if not place:
        return "ABSENT"
    rp, qp = str(rule_place), str(place)
    if rp == qp:
        return "EXACT"
    core = rp.split("（")[0].split("(")[0].strip()
    if core and (core in qp or qp in core):
        return "SUBSTRING"
    if core in _BROAD_SCOPES:
        return "BROAD"
    for part in re.split(r"[/、\-]", core):
        if part.strip() in _BROAD_SCOPES:
            return "BROAD"
    tokens = {t for t in re.split(r"[、/（）()，,\s-]+", rp) if t}
    if any(t and (t in qp or qp in t) for t in tokens):
        return "SUBSTRING"
    return "UNRELATED"


@dataclass
class UnitCard:
    name: str
    quantity_type: str
    valid_time_start: Optional[str]
    valid_time_end: Optional[str]
    valid_place: Optional[str]
    institutional_context: Optional[str]
    official_or_practical: str
    definition: Optional[str]
    evidence_refs: list
    verification_status: str
    confidence: float
    requires_context: bool = False
    no_conversion_reason: Optional[str] = None
    aliases: list = None  # type: ignore[assignment]
    raw: dict = None  # type: ignore[assignment]


class MetrologyEngine:
    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = Path(data_dir) if data_dir else DATA_DIR
        self.units_doc = json.loads((self.data_dir / "historical_units.json").read_text(encoding="utf-8"))
        self.rules_doc = json.loads((self.data_dir / "conversion_rules.json").read_text(encoding="utf-8"))
        self.fx_doc = json.loads((self.data_dir / "currency_rates.json").read_text(encoding="utf-8"))
        self.rules = [r for r in self.rules_doc["rules"]]
        self.units = [UnitCard(
            name=u["unit_name"], quantity_type=u["quantity_type"],
            valid_time_start=u.get("valid_time_start"), valid_time_end=u.get("valid_time_end"),
            valid_place=u.get("valid_place"), institutional_context=u.get("institutional_context"),
            official_or_practical=u.get("official_or_practical", "UNKNOWN"),
            definition=u.get("definition"), evidence_refs=list(u.get("evidence_refs") or []),
            verification_status=u.get("verification_status", "UNKNOWN"),
            confidence=float(u.get("confidence", 0.0)),
            requires_context=bool(u.get("requires_context")),
            no_conversion_reason=u.get("no_conversion_reason"),
            # a Ming table writes 畝/兩/錢; the card is authored in one spelling, and
            # the other spellings of the same unit are aliases, not separate units
            aliases=list(u.get("aliases") or []), raw=u) for u in self.units_doc["units"]]
        self.rates = [r for r in self.fx_doc["rates"]]
        self.rule_version = RULE_VERSION

    # ------------------------------------------------------------------ #
    # time resolution (a reign-year string is data, not a caller obligation)
    # ------------------------------------------------------------------ #
    def resolve_time(self, value: Any) -> Optional[int]:
        """CE year from ``1630``, ``"1630年"``, ``"崇祯二年"`` or ``"万历十年"``.

        Reign-title resolution reuses the shipped reign-era table so a metrology caller
        can pass the date exactly as the source writes it. The answer is still only a
        CANDIDATE year (reign-year windows are year-scoped, never day-scoped).
        """
        direct = _year(value)
        if direct is not None:
            return direct
        text = str(value or "").strip()
        if not text:
            return None
        try:
            from hcis.services.calendar_engine import CalendarRuleStore, chinese_numeral_to_int
        except Exception:  # pragma: no cover
            return None
        store = getattr(self, "_calendar_store", None)
        if store is None:
            store = self._calendar_store = CalendarRuleStore()
        match = re.search(r"([\u4e00-\u9fff]{2,4})(元|[\u4e00-\u9fff\d]{1,4})年", text)
        if match:
            era = store.era(match.group(1))
            if era:
                number = 1 if match.group(2) == "元" else chinese_numeral_to_int(match.group(2))
                if number:
                    return era.start_ce + number - 1
        return None

    def default_targets(self, quantity_type: Optional[str]) -> list[str]:
        """Preferred modern anchor per quantity type, taken from the unit card, not from code."""
        return list(DEFAULT_TARGETS_BY_TYPE.get(quantity_type or "", []))

    # ------------------------------------------------------------------ #
    # unit cards
    # ------------------------------------------------------------------ #
    def unit_cards(self, name: str) -> list[UnitCard]:
        wanted = (name or "").strip()
        if not wanted:
            return []
        return [u for u in self.units
                if u.name == wanted or wanted in (u.aliases or [])]

    def resolve_unit_card(self, name: str, *, place: Optional[str] = None,
                          time: Any = None, context: Optional[str] = None) -> dict:
        cards = self.unit_cards(name)
        if not cards:
            return {"status": STATUS_UNKNOWN, "reason": f"UNIT_NOT_DEFINED:{name}", "cards": []}
        year = _year(time)
        scored = []
        for card in cards:
            in_time = _overlaps(_year(card.valid_time_start), _year(card.valid_time_end), year)
            place_state = _place_match(card.valid_place, place)
            ctx_state = ("EXACT" if context and card.institutional_context and
                         str(context) in str(card.institutional_context) else
                         ("ABSENT" if not context else "MISMATCH"))
            score = (2 if in_time else 0) + (2 if place_state in ("EXACT", "SUBSTRING") else 0) \
                + (1 if ctx_state == "EXACT" else 0)
            scored.append((score, card, {"in_time": in_time, "place_match": place_state,
                                         "context_match": ctx_state}))
        scored.sort(key=lambda t: -t[0])
        return {"status": "RESOLVED" if scored[0][2]["in_time"] else "TIME_OUT_OF_SCOPE",
                "best": scored[0][1].raw, "cards": [s[1].raw for s in scored],
                "discrimination": [{"unit": s[1].name, "context": s[1].institutional_context,
                                    "why": s[2]} for s in scored]}

    # ------------------------------------------------------------------ #
    # parsing
    # ------------------------------------------------------------------ #
    def parse_quantity(self, text: str) -> dict:
        raw = text if isinstance(text, str) else str(text)
        out = {"original_text": raw, "value_expression": None, "numeric_value": None,
               "unit": None, "quantity_type": None, "condition": None, "commodity": None,
               "institutional_context": None, "unresolved_candidate": None, "warnings": []}
        known_units = {u.name for u in self.units}
        known_units |= {alias for u in self.units for alias in (u.aliases or [])}
        fallback = None
        for m in _NUM_RE.finditer(raw):
            num_txt = (m.group("num") or "").strip()
            unit_txt = (m.group("unit") or "").strip()
            if not num_txt and not unit_txt:
                continue
            value = parse_chinese_number(num_txt)
            if value is None or not unit_txt:
                continue
            candidate_units = [name for name in known_units if unit_txt.startswith(name)]
            resolved = max(candidate_units, key=len) if candidate_units else unit_txt
            if resolved in known_units:
                fallback = (value, resolved, num_txt, unit_txt)
                break
            if fallback is None:
                fallback = (value, resolved, num_txt, unit_txt)
        if fallback is None:
            out["warnings"].append("NO_PARSEABLE_QUANTITY")
            return out
        value, unit, num_txt, raw_unit = fallback
        if unit not in known_units:
            out["unresolved_candidate"] = {"value_expression": num_txt, "unit": unit}
            out["warnings"].append(f"UNIT_NOT_DEFINED:{unit}")
            out["warnings"].append("NO_PARSEABLE_QUANTITY")
            return out
        out["value_expression"] = num_txt
        out["numeric_value"] = int(value) if float(value).is_integer() else value
        out["unit"] = unit
        # leading commodity word (米/粮/盐/银/谷/豆…) kept as context, not consumed as unit
        head = raw[:raw.find(num_txt)].strip() if num_txt in raw else ""
        for token in ("米", "粮", "粮米", "谷", "豆", "盐", "银", "金", "麦"):
            if token in head or token in raw:
                out["commodity"] = token
                break
        for token, cond in (("荒", "荒"), ("潮", "荒"), ("带壳", "荒"), ("帶殻", "荒"),
                            ("熟", "熟"), ("晒", "熟"), ("净", "熟")):
            if token in raw:
                out["condition"] = cond
                break
        for token, ctx in _LARGE_SMALL_CONTEXTS.items():
            if token in raw:
                out["institutional_context"] = ctx
                break
        if out["institutional_context"] is None and unit in ("石", "斛"):
            out["warnings"].append("SHI_CONTEXT_UNSPECIFIED")
        if raw_unit != unit:
            out["warnings"].append(f"UNIT_NORMALISED_FROM:{raw_unit}->TO:{unit}")
        cards = self.unit_cards(unit)
        out["quantity_type"] = cards[0].quantity_type if cards else None
        return out

    # ------------------------------------------------------------------ #
    # rule selection
    # ------------------------------------------------------------------ #
    def matching_rules(self, from_unit: str, to_unit: str, *, time: Any = None, place: Optional[str] = None,
                       context: Optional[str] = None, condition: Optional[str] = None,
                       strict_place: bool = False, notes: Optional[list[str]] = None) -> list[dict]:
        year = self.resolve_time(time)
        hits: list[dict] = []
        for rule in self.rules:
            if rule.get("status") == STATUS_UNKNOWN:
                continue
            if rule["from_unit"] != from_unit or rule["to_unit"] != to_unit:
                continue
            if not _overlaps(_year(rule.get("valid_time_start")), _year(rule.get("valid_time_end")), year):
                continue
            state = _place_match(rule.get("valid_place"), place)
            if state == "UNRELATED":
                if strict_place:
                    continue
                variant = dict(rule)
                variant["_place_penalty"] = True
                hits.append(variant)
                continue
            if state in ("ABSENT", "BROAD") and place:
                rule = dict(rule)
                rule["_place_loose"] = state
            if condition and rule.get("condition") and rule["condition"] != condition:
                continue
            if context and rule.get("institutional_context") and rule["institutional_context"] != context:
                if _context_conflict(rule, context):
                    continue
            hits.append(rule)
        # a regionally unrelated rule must never dilute a set that already has applicable ones
        clean = [r for r in hits if not r.get("_place_penalty")]
        if clean and len(clean) < len(hits):
            if notes is not None:
                notes.append("PLACE_SCOPE_DISCARDED: 地区不相干的规则已剔除，不并入本地区的比值区间")
            hits = clean
        elif notes is not None and hits and all(r.get("_place_penalty") for r in hits):
            notes.append("PLACE_SCOPE_UNRELATED_FALLBACK: 只能借用他区规则，置信度减半，须人工复核")
        elif notes is not None and place is None and any(r.get("_place_loose") for r in hits):
            notes.append("PLACE_UNSPECIFIED: 未给地点，规则的地区差不可消，区间只在该规则适用范围内成立")
        return hits

    def _unknown_rules_for(self, from_unit: str, to_unit: str) -> list[dict]:
        return [r for r in self.rules if r.get("status") == "UNKNOWN"
                and r["from_unit"] == from_unit and (to_unit is None or r["to_unit"] == to_unit)]

    # ------------------------------------------------------------------ #
    # normalization
    # ------------------------------------------------------------------ #
    def normalize(self, value: Any, unit: str, *, target_unit: Optional[str] = None,
                  time: Any = None, place: Optional[str] = None, context: Optional[str] = None,
                  condition: Optional[str] = None, commodity: Optional[str] = None,
                  quantity_type: Optional[str] = None,
                  source_location_id: Optional[str] = None) -> dict:
        """Return a derived-estimate record; the original value/unit are echoed unchanged."""
        try:
            amount = float(value)
        except (TypeError, ValueError):
            parsed = self.parse_quantity(str(value))
            amount = parsed["numeric_value"]
            unit = unit or parsed["unit"]
            time = time if time is not None else None
            context = context or parsed["institutional_context"]
            condition = condition or parsed["condition"]
            commodity = commodity or parsed["commodity"]
            if amount is None:
                return self._unknown(unit=unit, reason="VALUE_UNPARSEABLE",
                                     original={"value": value, "unit": unit})
        unit = (unit or "").strip()
        original = {"value": amount, "unit": unit, "raw_expression": None}
        cards = self.unit_cards(unit)
        notes: list[str] = []
        if not cards:
            return self._unknown(unit=unit, reason=f"UNIT_NOT_DEFINED:{unit}", original=original)

        if context is None:
            for token, ctx in _LARGE_SMALL_CONTEXTS.items():
                if token and token in unit:
                    context = ctx
        condition = CONDITION_ALIASES.get(condition or "", condition)

        needs_ctx = any(c.requires_context for c in cards)
        if needs_ctx and not context:
            notes.append("AMBIGUOUS_UNIT_CONTEXT: 该单位有多个制度口径（如 大石/小石），未指定者按并集处理")
        if (unit in ("石", "斛")) and not condition and target_unit in ("KILOGRAM", None):
            notes.append("CONDITION_UNSPECIFIED: 荒/熟（未舂潮湿 vs 净干）会改变同一石数的实质量")

        selected = self._select(unit, target_unit, amount=amount, time=time, place=place,
                               context=context, condition=condition, notes=notes)
        if selected["status"] == STATUS_UNKNOWN:
            return self._unknown(unit=unit, reason=selected["reason"], original=original, notes=notes,
                                 cards=cards, time=time, place=place, target_unit=target_unit)

        fmin, fexp, fmax = selected["factor"]
        rule_ids = selected.get("rule_ids") or []
        record = {
            "original_value_json": {"value": amount, "unit": unit, "quantity_type": quantity_type
                                    or cards[0].quantity_type, "commodity": commodity,
                                    "condition": condition, "institutional_context": context},
            "original_unit": unit,
            "quantity_type": quantity_type or cards[0].quantity_type,
            "normalized_range_json": {
                "min": _mul(amount, fmin), "expected": _mul(amount, fexp), "max": _mul(amount, fmax),
                "unit": selected["to_unit"], "is_derived_estimate": True,
                "not_original_evidence": True,
                "relative_band_width": _rel_width(fmin, fmax),
            },
            "normalized_unit": selected["to_unit"],
            "conversion_rule_id": rule_ids[0] if rule_ids else None,
            "conversion_rule_ids": rule_ids,
            "conversion_chain": selected.get("chain"),
            "rule_version": self.rule_version,
            "rule_versions": {rid: self.rule_version for rid in rule_ids},
            "time_scope": {"requested": time, "resolved_year": self.resolve_time(time)},
            "place_scope": place,
            "institutional_context": context,
            "condition": condition,
            "uncertainty": {
                "kind": selected.get("uncertainty_kind", "RULE_BAND"),
                "components": selected.get("uncertainty_components", []),
                "note": selected.get("uncertainty_note", ""),
                "multiple_rules_merged": selected.get("multi_rule", False),
            },
            "confidence": selected["confidence"],
            "status": STATUS_CANDIDATE,
            "evidence": [{"dataset": "hcis/data/conversion_rules.json",
                          "rule_ids": rule_ids,
                          "unit_definition": cards[0].definition,
                          "unit_evidence_refs": cards[0].evidence_refs,
                          "verification_status": cards[0].verification_status,
                          "rule_status": STATUS_CANDIDATE}],
            "assumptions": notes,
            "original_immutable": True,
            "is_derived_estimate": True,
            "source_location_id": source_location_id,
            "engine": {"name": ENGINE_NAME, **build_versions()},
        }
        return record

    def normalize_expression(self, text: str, *, target_unit: Optional[str] = None, time: Any = None,
                             place: Optional[str] = None, condition: Optional[str] = None,
                             context: Optional[str] = None) -> dict:
        parsed = self.parse_quantity(text)
        rec = self.normalize(parsed["numeric_value"] if parsed["numeric_value"] is not None else text,
                             parsed["unit"] or "", target_unit=target_unit, time=time, place=place,
                             context=context or parsed["institutional_context"],
                             condition=condition or parsed["condition"],
                             commodity=parsed["commodity"], quantity_type=parsed["quantity_type"])
        rec.setdefault("original_value_json", {})["raw_expression"] = parsed["original_text"]
        rec["parse"] = parsed
        return rec

    # -- internals ------------------------------------------------------- #
    def _select(self, unit: str, target_unit: Optional[str], *, amount: float, time: Any,
                place: Optional[str], context: Optional[str], condition: Optional[str],
                notes: list[str]) -> dict:
        """Direct rule, else a multi-hop chain through the decimal ladder."""
        cards = self.unit_cards(unit)
        asked = unit
        if cards:
            # rules are keyed by the canonical unit name: a traditional 畝 must reach
            # the 亩 ladder, otherwise the card resolves and the rule does not, which
            # left every traditional source UNNORMALISED
            unit = cards[0].name
        quantity_type = cards[0].quantity_type if cards else None
        direct = self.matching_rules(unit, target_unit, time=time, place=place,
                                     context=context, condition=condition,
                                     notes=notes) if target_unit else []
        if not direct and target_unit is None:
            # default target = the modern anchor declared for this unit's quantity type in the
            # shipped rules — never an implicit modern constant living in code
            for candidate_target in self.default_targets(quantity_type):
                probe = [r for r in self.matching_rules(unit, candidate_target, time=time, place=place,
                                                        context=context, condition=condition, notes=notes)
                         if r.get("factor_expected") is not None]
                if probe:
                    direct = probe
                    target_unit = candidate_target
                    break
            else:
                target_unit = None
        if direct:
            merged = self._merge(direct, notes)
            if target_unit is None:
                target_unit = direct[0]["to_unit"]
            merged["to_unit"] = target_unit
            return merged
        if target_unit:
            chain = self._chain(unit, target_unit, time=time, place=place, context=context,
                                condition=condition)
            if chain:
                return chain
        unknown = self._unknown_rules_for(unit, target_unit)
        if unknown:
            notes.append(f"RULE_DECLARED_UNKNOWN: {unknown[0]['id']} -> "
                         f"{unknown[0].get('uncertainty', {}).get('unknown_reason', '')}")
            return {"status": STATUS_UNKNOWN, "reason": unknown[0]["id"] + ":"
                    + str(unknown[0].get("uncertainty", {}).get("unknown_reason", "NO_SCOPED_RULE"))}
        return {"status": STATUS_UNKNOWN,
                "reason": f"NO_TIME_PLACE_SCOPED_RULE:{asked}->{target_unit}"}

    @staticmethod
    def _merge(rules: list[dict], notes: list[str]) -> dict:
        factors = [(r["factor_min"], r["factor_expected"], r["factor_max"]) for r in rules
                   if r.get("factor_expected") is not None]
        if not factors:
            return {"status": STATUS_UNKNOWN, "reason": "RULE_HAS_NO_FACTOR"}
        fmin = min(f[0] for f in factors)
        fmax = max(f[2] for f in factors)
        fexp = sum(f[1] for f in factors) / len(factors)
        if len({(r.get("institutional_context"), r.get("condition")) for r in rules}) > 1:
            notes.append("AMBIGUOUS_CONVERSION: 多条语境不同的规则同时命中，区间取并集而非择一")
        conf = max(float(r.get("confidence", 0.0)) for r in rules)
        if len(factors) > 1:
            conf = max(0.05, conf - 0.05)
        if any(r.get("_place_penalty") for r in rules):
            conf = max(0.05, conf * 0.5)
        return {"status": STATUS_CANDIDATE,
                "factor": (fmin, fexp, fmax),
                "chain": None,
                "rule_ids": [r["id"] for r in rules],
                "uncertainty_kind": (rules[0].get("uncertainty", {}) or {}).get("kind", "RULE_BAND"),
                "uncertainty_components": [str((r.get("uncertainty", {}) or {}).get("note", ""))
                                           for r in rules],
                "uncertainty_note": str((rules[0].get("uncertainty", {}) or {}).get("kind", "")),
                "multi_rule": len(rules) > 1,
                "confidence": conf,
                "to_unit": rules[0]["to_unit"]}

    def _chain(self, start: str, goal: str, *, time: Any, place: Optional[str],
               context: Optional[str], condition: Optional[str], max_hops: int = 4) -> Optional[dict]:
        """BFS through unit graph; multiplies bands and accumulates rule ids."""
        from collections import deque
        queue = deque([(start, (1.0, 1.0, 1.0), [None], 0.9, [start])])
        seen = {start}
        while queue:
            node, (fmin, fexp, fmax), ids, conf, path = queue.popleft()
            if len(path) > max_hops + 1:
                continue
            for rule in self.rules:
                if rule["from_unit"] != node or rule.get("factor_expected") is None:
                    continue
                nxt = rule["to_unit"]
                if nxt in seen:
                    continue
                if not _overlaps(_year(rule.get("valid_time_start")), _year(rule.get("valid_time_end")),
                                 _year(time)):
                    continue
                if _place_match(rule.get("valid_place"), place) in ("UNRELATED",):
                    continue
                if condition and rule.get("condition") and rule["condition"] != condition:
                    continue
                nf = (fmin * rule["factor_min"], fexp * rule["factor_expected"], fmax * rule["factor_max"])
                nids = ids + [rule["id"]]
                nconf = conf * float(rule.get("confidence", 0.5) or 0.5)
                if nxt == goal:
                    return {"status": STATUS_CANDIDATE, "factor": nf,
                            "chain": path + [nxt],
                            "rule_ids": [i for i in nids if i],
                            "uncertainty_kind": "COMPOUND_CHAIN",
                            "uncertainty_components": [f"path={'->'.join(path + [nxt])}"],
                            "uncertainty_note": "换算经多跳，不确定度相乘放大，只能作推导性估计",
                            "multi_rule": False, "confidence": max(0.05, min(0.9, nconf)),
                            "to_unit": goal}
                seen.add(nxt)
                queue.append((nxt, nf, nids, nconf, path + [nxt]))
        return None

    def _unknown(self, *, unit: Optional[str], reason: str, original: dict, notes: Optional[list] = None,
                 cards: Optional[list] = None, time: Any = None, place: Optional[str] = None,
                 target_unit: Optional[str] = None) -> dict:
        return {
            "original_value_json": original if isinstance(original, dict) else {"raw": original},
            "original_unit": unit,
            "quantity_type": (cards[0].quantity_type if cards else None),
            "normalized_range_json": {"min": None, "expected": None, "max": None,
                                      "unit": target_unit, "is_derived_estimate": False,
                                      "reason": reason},
            "normalized_unit": target_unit,
            "conversion_rule_id": None,
            "rule_version": self.rule_version,
            "time_scope": {"requested": time, "resolved_year": self.resolve_time(time)},
            "place_scope": place,
            "uncertainty": {"kind": "NO_RULE", "unknown_reason": reason,
                            "policy": "docs/29: 无带时间/空间限定的规则即 UNKNOWN，不回退现代常数"},
            "confidence": 0.0,
            "status": STATUS_UNKNOWN,
            "unknown_reason": reason,
            "assumptions": list(notes or []),
            "original_immutable": True,
            "is_derived_estimate": False,
            "engine": {"name": ENGINE_NAME, **build_versions()},
        }

    # ------------------------------------------------------------------ #
    # currency exchange (never a global constant)
    # ------------------------------------------------------------------ #
    def exchange(self, amount: Any, from_currency: str, to_currency: str, *, time: Any,
                 place: Optional[str] = None) -> dict:
        """Time/place-scoped historical exchange. Missing scope -> UNKNOWN."""
        year = self.resolve_time(time)
        original = {"value": amount, "from": from_currency, "to": to_currency}
        if year is None:
            return self._unknown(unit=from_currency, reason="EXCHANGE_REQUIRES_TIME_DOCS29",
                                 original=original, target_unit=to_currency, time=time, place=place)
        hits = []
        for rate in self.rates:
            if rate["from_currency"] != from_currency or rate["to_currency"] != to_currency:
                continue
            if not _overlaps(_year(rate.get("time_start")), _year(rate.get("time_end")), year):
                continue
            state = _place_match(rate.get("place"), place)
            if state in ("UNRELATED",):
                continue
            hits.append((rate, state))
        # fall back: cross through 铜钱 (e.g. 关平两 -> 文 already exists) or the reverse ratio
        if not hits:
            reverse = [(r, _place_match(r.get("place"), place)) for r in self.rates
                       if r["from_currency"] == to_currency and r["to_currency"] == from_currency
                       and _overlaps(_year(r.get("time_start")), _year(r.get("time_end")), year)
                       and _place_match(r.get("place"), place) != "UNRELATED" and r.get("ratio_expected")]
            if reverse:
                hits = [({"id": f"{r['id']}#RECIPROCAL", "from_currency": from_currency,
                          "to_currency": to_currency,
                          "ratio_min": _safe_recip(r["ratio_max"]),
                          "ratio_expected": _safe_recip(r["ratio_expected"]),
                          "ratio_max": _safe_recip(r["ratio_min"]),
                          "place": r.get("place"), "basis": "reciprocal of " + str(r.get("basis")),
                          "evidence_refs": list(r.get("evidence_refs") or []),
                          "uncertainty": {"kind": "RECIPROCAL_DERIVED",
                                          "note": "由反向历史比价取倒数，仍属时间/空间限定数据"},
                          "version": r.get("version", "1"), "status": STATUS_CANDIDATE,
                          "confidence": float(r.get("confidence", 0.2)) * 0.8}, st) for r, st in reverse]
        if not hits:
            available = sorted({(r["from_currency"], r["to_currency"], r.get("time_start"), r.get("place"))
                                for r in self.rates if r["from_currency"] == from_currency})
            return self._unknown(unit=from_currency,
                                 reason=f"NO_TIME_PLACE_SCOPED_RATE:{from_currency}->{to_currency}@{year}",
                                 original=original, target_unit=to_currency, time=time, place=place,
                                 notes=[f"available_scopes={available[:6]}"])
        specificity = {"EXACT": 3, "SUBSTRING": 2, "BROAD": 1, "ABSENT": 0}
        best = max(hits, key=lambda h: specificity.get(h[1], 0))
        top = specificity.get(best[1], 0)
        exact_only = [h for h in hits if specificity.get(h[1], 0) == top] or hits
        if best[1] in ("BROAD", "ABSENT") and place:
            notes_extra = [f"PLACE_SCOPE_{best[1]}: 没有比该地点更精确的比价行，地区差不可消"]
        else:
            notes_extra = []
        rmin = min(float(r["ratio_min"]) for r, _ in exact_only if r.get("ratio_min") is not None) \
            if any(r.get("ratio_min") is not None for r, _ in exact_only) else None
        rmax = max(float(r["ratio_max"]) for r, _ in exact_only if r.get("ratio_max") is not None) \
            if any(r.get("ratio_max") is not None for r, _ in exact_only) else None
        rexp_values = [float(r["ratio_expected"]) for r, _ in exact_only if r.get("ratio_expected") is not None]
        if not rexp_values:
            return self._unknown(unit=from_currency,
                                 reason=f"RATE_ROW_HAS_NO_RATIO:{[r['id'] for r, _ in exact_only]}",
                                 original=original, target_unit=to_currency, time=time, place=place)
        rexp = sum(rexp_values) / len(rexp_values)
        try:
            value = float(amount)
        except (TypeError, ValueError):
            parsed = self.parse_quantity(str(amount))
            value = float(parsed["numeric_value"] or 0.0)
        notes = list(notes_extra) + ["exchange ratio is historical data, not a constant: "
                 f"scope=({best[0].get('time_start')},{best[0].get('time_end')}, {best[0].get('place')})"]
        if len(exact_only) > 1:
            notes.append("AMBIGUOUS_EXCHANGE_SCOPE: 多条重叠区段的比价并存，区间取并集")
        if place is None:
            notes.append("PLACE_UNSPECIFIED: 未给地点，比价的地区差不可消")
        return {
            "original_value_json": {"value": value, "unit": from_currency},
            "original_unit": from_currency,
            "quantity_type": "CURRENCY_EXCHANGE",
            "normalized_range_json": {"min": _mul(value, rmin), "expected": _mul(value, rexp),
                                      "max": _mul(value, rmax), "unit": to_currency,
                                      "is_derived_estimate": True, "not_original_evidence": True},
            "normalized_unit": to_currency,
            "conversion_rule_id": best[0]["id"],
            "rate_scope": {"time_start": best[0].get("time_start"), "time_end": best[0].get("time_end"),
                           "place": best[0].get("place"), "matched": best[1]},
            "rule_version": self.rule_version,
            "uncertainty": {"kind": (best[0].get("uncertainty", {}) or {}).get("kind", "HISTORICAL_RANGE"),
                            "note": (best[0].get("uncertainty", {}) or {}).get("note", ""),
                            "ratio_band": {"min": rmin, "expected": rexp, "max": rmax}},
            "confidence": float(best[0].get("confidence", 0.0)),
            "status": STATUS_CANDIDATE,
            "evidence": [{"source": best[0].get("basis"), "refs": best[0].get("evidence_refs"),
                          "verification_status": best[0].get("verification_status", "SECONDARY_UNCOLLATED")}],
            "assumptions": notes,
            "original_immutable": True,
            "is_derived_estimate": True,
            "engine": {"name": ENGINE_NAME, **build_versions()},
        }

    def rate_scopes(self, from_currency: str, to_currency: str) -> list[dict]:
        return [r for r in self.rates if r["from_currency"] == from_currency and r["to_currency"] == to_currency]

    # ------------------------------------------------------------------ #
    # locked-row shaping + persistence
    # ------------------------------------------------------------------ #
    def to_historical_quantity(self, record: dict, *, source_location_id: Optional[str] = None) -> dict:
        """Shape into the LOCKED ``HistoricalQuantity`` columns (no new columns)."""
        rng = record.get("normalized_range_json") or {}
        return {
            "id": str(uuid.uuid4()),
            "source_location_id": source_location_id or record.get("source_location_id"),
            "original_value_json": record.get("original_value_json") or {},
            "original_unit": record.get("original_unit"),
            "quantity_type": record.get("quantity_type"),
            "normalized_range_json": {**rng, "rule_version": record.get("rule_version"),
                                      "status": record.get("status"),
                                      "confidence": record.get("confidence"),
                                      "uncertainty": record.get("uncertainty"),
                                      "assumptions": record.get("assumptions", []),
                                      "is_derived_estimate": record.get("is_derived_estimate", False)},
            "normalized_unit": record.get("normalized_unit"),
            "conversion_rule_id": record.get("conversion_rule_id"),
        }

    def persist(self, session, record: dict, *, source_location_id: Optional[str] = None,
                source_version_id: Optional[str] = None, actor: str = "METROLOGY_ENGINE") -> dict:
        from hcis.domain.models import AuditEvent, HistoricalQuantity
        from hcis.domain.models_ext import ParsedArtifact

        row = self.to_historical_quantity(record, source_location_id=source_location_id)
        session.add(HistoricalQuantity(**row))
        artifact = ParsedArtifact(
            id=str(uuid.uuid4()), source_version_id=source_version_id, kind="METROLOGY_NORMALIZATION",
            payload_json=record, component=ENGINE_NAME, component_version=self.rule_version,
            diagnostics_json={"status": record.get("status"),
                              "unknown_reason": record.get("unknown_reason")})
        session.add(artifact)
        session.add(AuditEvent(id=str(uuid.uuid4()), event_type="METROLOGY_NORMALIZATION", actor=actor,
                               object_ref=row["id"],
                               details_json={"original_value_json": row["original_value_json"],
                                             "original_unit": row["original_unit"],
                                             "conversion_rule_id": row["conversion_rule_id"],
                                             "original_immutable": True,
                                             "rule_version_sha256": sha256_of(row["normalized_range_json"])}))
        session.flush()
        return {"historical_quantity": row, "artifact_id": artifact.id}

    # ------------------------------------------------------------------ #
    # dataset integrity report (used by tests and by the API)
    # ------------------------------------------------------------------ #
    def coverage(self) -> dict:
        by_type: dict[str, int] = {}
        for card in self.units:
            by_type[card.quantity_type] = by_type.get(card.quantity_type, 0) + 1
        declared_unknown = [r["id"] for r in self.rules if r.get("status") == STATUS_UNKNOWN]
        return {"units": len(self.units), "rules": len(self.rules), "rates": len(self.rates),
                "units_by_quantity_type": by_type,
                "rules_declared_unknown": declared_unknown,
                "all_rules_candidate": all(r.get("status") in (STATUS_CANDIDATE, STATUS_UNKNOWN)
                                           for r in self.rules),
                "all_rates_candidate": all(r.get("status") in (STATUS_CANDIDATE, STATUS_UNKNOWN)
                                           for r in self.rates),
                "rule_version": self.rule_version,
                "dataset_hashes": {"historical_units": sha256_of(self.units_doc),
                                   "conversion_rules": sha256_of(self.rules_doc),
                                   "currency_rates": sha256_of(self.fx_doc)}}


def _mul(value: float, factor: Optional[float]) -> Optional[float]:
    if factor is None:
        return None
    return round(value * factor, 6)


def _rel_width(fmin: Optional[float], fmax: Optional[float]) -> Optional[float]:
    if not fmin or not fmax or fmin == 0:
        return None
    return round((fmax - fmin) / fmin, 4)


def _safe_recip(x: Optional[float]) -> Optional[float]:
    try:
        return None if not x else round(1.0 / float(x), 6)
    except (TypeError, ZeroDivisionError):
        return None


def _context_conflict(rule: dict, context: str) -> bool:
    rc = str(rule.get("institutional_context") or "")
    if not rc:
        return False
    return rc != context and not _context_match_soft(rule, context)


def _context_match_soft(rule: dict, context: str) -> bool:
    rc = str(rule.get("institutional_context") or "")
    return bool(rc) and (context in rc or rc in context or rc.split("_")[-1] == context.split("_")[-1])


__all__ = ["MetrologyEngine", "UnitCard", "parse_chinese_number", "RULE_VERSION"]
