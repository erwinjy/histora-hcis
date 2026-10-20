"""Search query planner (docs/24 §5, §15; gates A9/A10).

Two responsibilities that are usually kept apart, which is exactly the point:

1. **Expansion.** One research subject is described differently by different
   institutions, in different languages, and under different historical names.
   袁崇焕 is 袁元素 in his courtesy name, 袁督师 by the office that made him
   famous, "Yuan Chonghuan" in pinyin, "Yuen Chonghwan" in Wade-Giles, and
   "Yuan Chonghuan (1584-1630)" in a library authority file. A search that only
   uses the string the user typed will silently return "no evidence" where the
   evidence is on the shelf.

   Every expansion records *original query, expanded query, the rule (or model)
   that produced it, the language, and the reason*, so a null result can be
   distinguished from an unsearched result.

2. **Privacy.** A LOCAL_ONLY source's text never leaves the machine. For those
   sources the plan is produced by local rule tables only (model-based expansion
   is refused), and what may go out is a short list of minimal search terms —
   names, place forms, dates — never a paragraph. ``assert_minimal_outbound`` is
   the invariant the tests prove.

Expansion is deliberately not "more words": the outbound list is capped, and
capped at *terms*, not at *query length*, because an unbounded query string is
how a private document ends up in someone else's search log.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Iterable

from hcis.core.enums import PrivacyClass

RULE_VERSION = "query-planner-rules-1.0"

# --------------------------------------------------------------------------- #
# limits (privacy invariants)
# --------------------------------------------------------------------------- #
MAX_OUTBOUND_TERMS = 6
MAX_OUTBOUND_TERM_CHARS = 64
MAX_OUTBOUND_TERM_WORDS = 6
MIN_TERM_CHARS = 2


class PrivacyViolationError(RuntimeError):
    def __init__(self, message: str, detail: dict | None = None):
        super().__init__(message)
        self.detail = detail or {}

    def to_dict(self) -> dict:
        return {"error": "PRIVACY_VIOLATION", "reason": str(self), **self.detail}


class ExpansionError(RuntimeError):
    pass


# --------------------------------------------------------------------------- #
# curated alias knowledge (Late Ming, docs/reference ERA_01)
# --------------------------------------------------------------------------- #
# language tags follow BCP-47-ish short forms and are recorded provenance on the
# plan/query row.  NOTE: nothing routes by them today -- registry languages are
# metadata for health reporting, and no connector reads plan.language.  Claiming
# "zh-Hans goes to Chinese catalogues" would describe an intention, not a wire.
ALIAS_KB: dict[str, dict[str, Any]] = {
    "袁崇焕": {
        "canonical": "袁崇焕",
        "kind": "person",
        "life": ("1584", "1630"),
        "variants": [
            ("袁元素", "zh-Hant", "COURTESY_NAME", "字元素：同时代文集与奏疏以其表字称之"),
            ("袁元素", "zh-Hans", "COURTESY_NAME_SCRIPT_NORMALISED", "表字'元素'的简体写法"),
            ("袁督师", "zh-Hans", "OFFICE_HONORIFIC", "以兵部尚书/督师辽东之职称，明末史料与笔记常用"),
            ("袁督师", "zh-Hant", "OFFICE_HONORIFIC", "同上，繁体写法"),
            ("袁樶", "zh-Hant", "GRAPHIC_VARIANT", "实录与刻本中偶见的异写字形，需在检索时一并尝试"),
            ("Yuan Chonghuan", "en", "ROMANISATION_PINYIN", "Pinyin standard form used by Western catalogues"),
            ("Yuen Chong-hwan", "en", "ROMANISATION_WADE_GILES",
             "Wade-Giles form used in older English-language catalogues and sinological records"),
            ("Yuan Chung-huan", "en", "ROMANISATION_WADE_GILES_ALT", "Alternate Wade-Giles hyphenation"),
            ("Yuan Chonghuan (1584-1630)", "en", "AUTHORITY_FORM",
             "Library authority heading with life dates, used by LoC-style catalogs"),
            ("袁崇焕 (1584-1630)", "zh-Hans", "AUTHORITY_FORM_DATES", "馆藏规范检索词附生卒年"),
        ],
        "related_works": [("《辽事》", "zh-Hans", "RELATED_WORK", "其辽东奏议与记事常以'辽事'为题流传"),
                          ("辽东", "zh-Hans", "THEME_PLACE", "其事迹之地理范围，用于扩检边务档案")],
    },
    "孙承宗": {
        "canonical": "孙承宗",
        "kind": "person",
        "life": ("1563", "1638"),
        "variants": [
            ("孙承宗", "zh-Hant", "SCRIPT_VARIANT", "繁体写法，台湾与海外馆藏多用"),
            ("孙师相", "zh-Hans", "OFFICE_HONORIFIC", "以大学士（师相）之称见于明末笔记"),
            ("Sun Chengzong", "en", "ROMANISATION_PINYIN", "Pinyin form"),
            ("Sun Ch'eng-tsung", "en", "ROMANISATION_WADE_GILES", "Wade-Giles form in older catalogues"),
            ("高阳", "zh-Hans", "PLACE_ORIGIN", "孙承宗为北直隶保定府高阳人，文集称《高阳集》"),
            ("《督师纪略》", "zh-Hans", "RELATED_WORK", "其督师辽东之奏议辑本"),
            ("《鹿江集》", "zh-Hans", "RELATED_WORK", "孙承宗文集"),
        ],
        "related_works": [],
    },
    "卢象升": {
        "canonical": "卢象升",
        "kind": "person",
        "life": ("1600", "1643"),
        "variants": [
            ("盧象升", "zh-Hant", "SCRIPT_VARIANT", "繁体写法"),
            ("卢建斗", "zh-Hans", "COURTESY_NAME", "字升甫/建斗，明人文集多以其字称"),
            ("Lu Xiangsheng", "en", "ROMANISATION_PINYIN", "Pinyin form"),
            ("Lu Hsiang-sheng", "en", "ROMANISATION_WADE_GILES", "Wade-Giles form"),
            ("《卢忠武公集》", "zh-Hans", "POSTHUMOUS_TITLE_COLLECTION", "谥忠武后之文集题名"),
        ],
        "related_works": [],
    },
    "杨嗣昌": {
        "canonical": "杨嗣昌",
        "kind": "person",
        "life": ("1596", "1641"),
        "variants": [
            ("楊嗣昌", "zh-Hant", "SCRIPT_VARIANT", "繁体写法"),
            ("杨凫臣", "zh-Hans", "COURTESY_NAME", "字凫琇/凫臣，文集题其字"),
            ("Yang Sichang", "en", "ROMANISATION_PINYIN", "Pinyin form"),
            ("Yang Ssu-ch'ang", "en", "ROMANISATION_WADE_GILES", "Wade-Giles form"),
            ("《杨襄敏公全集》", "zh-Hans", "POSTHUMOUS_TITLE_COLLECTION", "其文集题名"),
            ("四正封攻", "zh-Hans", "POLICY_TERM", "其围剿战略术语，用于检制度与军事档案"),
        ],
        "related_works": [],
    },
    "魏忠贤": {
        "canonical": "魏忠贤",
        "kind": "person",
        "life": ("1568", "1627"),
        "variants": [
            ("魏忠賢", "zh-Hant", "SCRIPT_VARIANT", "繁体写法"),
            ("《酌中志》", "zh-Hans", "RELATED_WORK", "刘若愚记天启内廷，载魏忠贤事"),
            ("逆案", "zh-Hans", "POLICY_TERM", "崇祯朝定魏忠贤逆案，检官方档案之关键词"),
            ("Wei Zhongxian", "en", "ROMANISATION_PINYIN", "Pinyin form"),
            ("Wei Chung-hsien", "en", "ROMANISATION_WADE_GILES", "Wade-Giles form"),
        ],
        "related_works": [],
    },
    "李自成": {
        "canonical": "李自成",
        "kind": "person",
        "life": ("1606", "1645"),
        "variants": [
            ("闯王", "zh-Hans", "HONORIFIC_TITLE", "明末农民军之称号，官方文书与私记皆用"),
            ("李自成 (1606-1645)", "zh-Hans", "AUTHORITY_FORM_DATES", "馆藏规范检索词"),
            ("Li Zicheng", "en", "ROMANISATION_PINYIN", "Pinyin form"),
            ("Li Tzu-ch'eng", "en", "ROMANISATION_WADE_GILES", "Wade-Giles form"),
        ],
        "related_works": [("《明季北略》", "zh-Hans", "RELATED_WORK", "计六奇记甲申之变")],
    },
    "崇祯": {
        "canonical": "崇祯",
        "kind": "reign_title",
        "life": ("1627", "1644"),
        "variants": [
            ("崇禎", "zh-Hant", "SCRIPT_VARIANT", "繁体写法"),
            ("庄烈帝", "zh-Hans", "POSTHUMOUS_NAME", "清所上庙号/谥号，见于《明史》"),
            ("思宗", "zh-Hans", "TEMPLE_NAME", "南明所上庙号"),
            ("Chongzhen", "en", "ROMANISATION_PINYIN", "Pinyin reign-title form"),
            ("Ch'ung-chen", "en", "ROMANISATION_WADE_GILES", "Wade-Giles form"),
            ("1628-1644", "und", "REIGN_TO_CE_RANGE", "崇祯纪年换算为公历区间，用于时间限定"),
        ],
        "related_works": [("《崇祯长编》", "zh-Hans", "RELATED_WORK", "崇朝编年史料"),
                          ("《国榷》", "zh-Hans", "RELATED_WORK", "谈迁编年史，与实录交叉验证")],
    },
    "明实录": {
        "canonical": "明实录",
        "kind": "work",
        "variants": [
            ("明實錄", "zh-Hant", "SCRIPT_VARIANT", "繁体写法"),
            ("《明神宗实录》", "zh-Hans", "SPECIFIC_VERITABLES", "万历朝实录，晚明核心官方记录"),
            ("《明熹宗实录》", "zh-Hans", "SPECIFIC_VERITABLES", "天启朝实录"),
            ("Ming shi lu", "en", "ROMANISATION_PINYIN", "Pinyin title form used in catalogues"),
            ("Veritables Records of the Ming", "fr", "TRANSLATED_TITLE",
             "Gallica/BnF catalogue heading for the Ming Veritable Records"),
        ],
        "related_works": [],
    },
    "辽饷": {
        "canonical": "辽饷",
        "kind": "fiscal_term",
        "variants": [
            ("遼饟", "zh-Hant", "SCRIPT_AND_GRAPHIC_VARIANT", "繁体会典写法"),
            ("九厘饷", "zh-Hans", "SYNONYM_RATE_NAME", "辽饷按亩加派九厘之又称"),
            ("Ming frontier levy", "en", "GLOSS_TRANSLATION", "英文描述性检索词，用于英文馆藏"),
            ("三饷", "zh-Hans", "SUPERSET_TERM", "辽饷/剿饷/练饷合称，用于财政档案扩检"),
        ],
        "related_works": [],
    },
}

# Terms a user may type that map into the KB by a normalised key.
_LOOKUP: dict[str, str] = {}
for _canon, _entry in ALIAS_KB.items():
    for _v, _lang, _rule, _reason in _entry["variants"]:
        _LOOKUP.setdefault(_v.strip(), _canon)
    _LOOKUP.setdefault(_entry["canonical"], _canon)
    for _v, _lang, _rule, _reason in _entry.get("related_works", []):
        _LOOKUP.setdefault(re.sub(r"[《》]", "", _v), _canon)

# A compact curated script-mapping table. This is *not* a full OpenCC
# implementation: it covers the characters the corpus work actually needs, and
# anything unmapped is passed through unchanged and flagged in the plan so the
# gap is visible rather than silently "translated".
T2S = {
    "袁": "袁", "崇": "崇", "煥": "焕", "樶": "椓", "孫": "孙", "承": "承",
    "師": "师", "相": "相", "盧": "卢", "象": "象", "升": "升", "楊": "杨",
    "嗣": "嗣", "昌": "昌", "魏": "魏", "忠": "忠", "賢": "贤", "李": "李",
    "自": "自", "成": "成", "闖": "闯", "王": "王", "禎": "祯", "莊": "庄",
    "烈": "烈", "廟": "庙", "號": "号", "實": "实", "錄": "录", "遼": "辽",
    "饟": "饷", "餉": "饷", "三": "三", "紀": "纪", "略": "略", "鹿": "鹿",
    "江": "江", "集": "集", "襄": "襄", "敏": "敏", "公": "公", "全": "全",
    "蓋": "盖", "四": "四", "正": "正", "封": "封", "攻": "攻", "逆": "逆",
    "案": "案", "酌": "酌", "中": "中", "志": "志", "長": "长", "編": "编",
    "國": "国", "榷": "榷", "神": "神", "宗": "宗", "熹": "熹", "光": "光",
    "緝": "缉", "萬": "万", "曆": "历", "督": "督", "元素": "元素",
    # RC1-ACQ-A9-3: these pairs are what the variant detector actually reads.  The
    # corpus is Late Ming famine/rebellion material, so the relief/pricing/place
    # characters are the ones a subject line really carries.
    "陝": "陕", "糧": "粮", "價": "价", "賑": "赈", "災": "灾", "濟": "济",
    "縣": "县", "鎮": "镇", "關": "关", "義": "义", "禮": "礼", "銀": "银",
    "變": "变", "饑": "饥", "餓": "饿", "實": "实", "錄": "录", "紀": "纪",
}

# A character that differs between scripts is evidence; one that both scripts
# share (崇, 西, 民 …) is not.  Anything that appears on both sides of the table
# is dropped from both marker sets rather than being counted for whichever helps.
_T_DIFF = {k for k, v in T2S.items() if len(k) == 1 and k != v}
_S_DIFF = {v for k, v in T2S.items() if len(k) == 1 and k != v}
_TRADITIONAL_MARKERS = frozenset(_T_DIFF - _S_DIFF)
_SIMPLIFIED_MARKERS = frozenset(_S_DIFF - _T_DIFF)


def to_simplified(text: str) -> tuple[str, bool]:
    """Map traditional → simplified for known chars.

    Returns (text, fully_mapped) so an unmapped char can never masquerade as a
    successful normalisation.
    """
    out = []
    fully = True
    for ch in text:
        mapped = T2S.get(ch)
        if mapped is None:
            fully = fully and ch.isascii()
            out.append(ch)
        else:
            out.append(mapped)
    return "".join(out), fully


# Romanisation of the *query* itself is only useful for the terms we know; for
# unknown CJK input we emit the pinyin-less variant and mark it as a gap.
_CJK_RE = re.compile(r"[\u3400-\u9fff]")
_LATIN_RE = re.compile(r"[A-Za-z][A-Za-z'\- ]{2,}")
_DATE_RANGE_RE = re.compile(r"(1[56]\d{2})\s*[-–—~至]\s*(1[56]\d{2})")
_QUOTE_RE = re.compile(r"[《》\"'“”‘’]|\[[^\]]*\]")


def normalise_term(text: str) -> str:
    cleaned = _QUOTE_RE.sub("", text or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


@dataclass
class ExpandedQuery:
    """One expansion, with the audit fields docs/24 §5 demands."""

    original_query: str
    expanded_query: str
    expansion_rule: str
    language: str
    reason: str
    generated_by: str = f"LOCAL_RULES:{RULE_VERSION}"
    model_version: str | None = None

    def to_dict(self) -> dict:
        return {"original_query": self.original_query,
                "expanded_query": self.expanded_query,
                "expansion_rule": self.expansion_rule,
                "language": self.language,
                "reason": self.reason,
                "generated_by": self.generated_by,
                "model_version": self.model_version}


@dataclass
class QueryPlan:
    """What goes out, what stays in, and why."""

    original_query: str
    expanded_queries: list[ExpandedQuery] = field(default_factory=list)
    language: str = "zh"
    reason: str = ""
    privacy_class: str = PrivacyClass.LOCAL_PREFERRED.value
    outbound_terms: list[str] = field(default_factory=list)
    scope: dict = field(default_factory=dict)
    intent: str = "INDEPENDENT"
    source_gap_ref: str | None = None
    generated_by: str = f"LOCAL_RULES:{RULE_VERSION}"
    notes: list[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    # ------------------------------------------------------------------ #
    @property
    def expanded_query(self) -> str:
        return " OR ".join(_quote(t) for t in self.outbound_terms)

    def to_dict(self) -> dict:
        return {
            "id": None,
            "user_query": self.original_query,
            "expanded_query": self.expanded_query,
            "expanded_queries": [e.to_dict() for e in self.expanded_queries],
            "language": self.language,
            "scope": self.scope,
            "source_gap_ref": self.source_gap_ref,
            "intent": self.intent,
            "privacy_json": {
                "privacy_class": self.privacy_class,
                "outbound_terms": self.outbound_terms,
                "raw_source_text_sent": False,
                "rule": ("LOCAL_ONLY: local rule expansion only; minimal terms outbound; "
                         "no source paragraphs" if self.privacy_class == PrivacyClass.LOCAL_ONLY.value
                         else "outbound query is search terms only"),
            },
            "generated_by": self.generated_by,
            "reason": self.reason,
            "notes": self.notes,
            "created_at": self.created_at.isoformat(),
        }


def _quote(term: str) -> str:
    return f'"{term}"' if _CJK_RE.search(term) or " " in term else term


# --------------------------------------------------------------------------- #
# planning
# --------------------------------------------------------------------------- #
def lookup_entry(term: str) -> tuple[str, dict] | None:
    cleaned = normalise_term(term)
    canon = _LOOKUP.get(cleaned)
    if canon:
        return canon, ALIAS_KB[canon]
    simplified, _ = to_simplified(cleaned)
    canon = _LOOKUP.get(simplified)
    if canon:
        return canon, ALIAS_KB[canon]
    # substring hit: "关于袁崇焕的奏疏" should still find 袁崇焕
    for known, entry_name in _LOOKUP.items():
        if len(known) >= 2 and known in cleaned:
            return entry_name, ALIAS_KB[entry_name]
    return None


def plan_query(user_query: str, *, privacy_class: str = PrivacyClass.LOCAL_PREFERRED.value,
               scope: dict | None = None, intent: str = "INDEPENDENT",
               source_gap_ref: str | None = None, provider_hint: str | None = None,
               max_terms: int = MAX_OUTBOUND_TERMS,
               allow_model_expansion: bool = True) -> QueryPlan:
    """Build an auditable, privacy-bounded search plan."""
    privacy_class = str(privacy_class)
    if not user_query or not user_query.strip():
        raise ExpansionError("EMPTY_QUERY")
    original = normalise_term(user_query)
    plan = QueryPlan(original_query=original, privacy_class=privacy_class,
                    scope=dict(scope or {}), intent=intent,
                    source_gap_ref=source_gap_ref,
                    language=_detect_language(original))
    if privacy_class == PrivacyClass.LOCAL_ONLY.value and allow_model_expansion:
        # Not a crash on intent: model expansion is *skipped*, and the plan says so,
        # so the audit trail shows the privacy rule bit.
        plan.notes.append("MODEL_EXPANSION_SKIPPED_FOR_LOCAL_ONLY")

    entry = lookup_entry(original)
    seen: set[str] = {original}
    terms: list[str] = [original]
    if entry:
        canon, kb = entry
        if canon not in seen:
            seen.add(canon)
            terms.append(canon)
            plan.expanded_queries.append(ExpandedQuery(
                original, canon, "CANONICAL_AUTHORITY_FORM", plan.language,
                f"检索词命中本地异名表规范条目：{kb.get('kind', 'unknown')}"))
        for variant, lang, rule, reason in kb["variants"]:
            if variant in seen:
                continue
            seen.add(variant)
            terms.append(variant)
            plan.expanded_queries.append(ExpandedQuery(
                original, variant, rule, lang, reason,
                generated_by=f"LOCAL_RULES:{RULE_VERSION}"))
        for variant, lang, rule, reason in kb.get("related_works", []):
            bare = normalise_term(variant)
            if bare in seen:
                continue
            seen.add(bare)
            terms.append(bare)
            plan.expanded_queries.append(ExpandedQuery(
                original, bare, rule, lang, reason, generated_by=f"LOCAL_RULES:{RULE_VERSION}"))
    else:
        # script normalisation still applies to unknown terms
        simplified, fully = to_simplified(original)
        if simplified != original:
            terms.append(simplified)
            plan.expanded_queries.append(ExpandedQuery(
                original, simplified, "TRADITIONAL_SIMPLIFIED_NORMALISATION", "zh-Hans",
                "繁体输入之简体写法，用于跨馆藏检；未映射字形已原样保留"
                if not fully else "繁体→简体转换完成"))
        plan.notes.append(f"NO_ALIAS_ENTRY_FOR:{original}:仅做字形归一，异名扩展存在缺口")

    # date ranges from the query text become an explicit time scope, not a term
    m = _DATE_RANGE_RE.search(original)
    if m:
        plan.scope.setdefault("time", {"start": m.group(1), "end": m.group(2)})
        plan.expanded_queries.append(ExpandedQuery(
            original, f"{m.group(1)}-{m.group(2)}", "DATE_RANGE_TO_SCOPE", "und",
            "公历区间写入 scope 而非关键词，避免年份字符串污染机构目录检索"))

    # Latin phrases already typed are kept as-is (they are what a Western catalogue
    # indexes); nothing else is invented.
    if provider_hint:
        plan.notes.append(f"PROVIDER_HINT:{provider_hint}")

    plan.outbound_terms = _bound_outbound(terms, privacy_class=privacy_class, max_terms=max_terms)
    plan.reason = _plan_reason(plan, had_entry=bool(entry))
    return plan


def _bound_outbound(terms: list[str], *, privacy_class: str, max_terms: int) -> list[str]:
    out: list[str] = []
    for term in terms:
        t = normalise_term(term)
        if not t or len(t) < MIN_TERM_CHARS or t in out:
            continue
        if len(out) >= max_terms:
            break
        out.append(t)
    if privacy_class == PrivacyClass.LOCAL_ONLY.value:
        out = [t for t in out if _is_minimal(t)] or out[:1]
        out = out[:max(2, max_terms // 2)]
    return out


def _is_minimal(term: str) -> bool:
    if len(term) > MAX_OUTBOUND_TERM_CHARS:
        return False
    if _CJK_RE.search(term):
        # CJK has no spaces; cap by character count instead of word count
        return len(re.sub(r"[\s，。、；：（）()《》]", "", term)) <= 12
    return len(term.split()) <= MAX_OUTBOUND_TERM_WORDS


def is_searchable_term(term: str) -> bool:
    """Public form of the planner's own outbound limits.

    Callers that must hand a *subject* to the planner use this instead of
    re-implementing the two invariants (and therefore instead of drifting away
    from them). It never relaxes anything: it is the same predicate
    ``assert_minimal_outbound`` enforces, plus the minimum-length rule.
    """
    t = normalise_term(str(term or ""))
    if not t or len(t) < MIN_TERM_CHARS:
        return False
    if len(t) > MAX_OUTBOUND_TERM_CHARS:
        return False
    if _CJK_RE.search(t) and len(t) > 12:
        return False
    return _is_minimal(t)


def subject_from_text(text: str) -> str:
    """Project a searchable subject out of a longer piece of product text.

    This exists because the gap producer writes human sentences
    ("hypothesis '<statement>' rests on fewer than two independent witnesses")
    while the outbound invariants refuse sentences. Nothing is invented here:
    the result is always a contiguous segment of ``text``, chosen as the first
    segment that the planner itself would accept. Returns "" when no segment
    qualifies, so the caller must refuse instead of guessing a term.
    """
    raw = str(text or "")
    for segment in re.split(r"[，。；：、！？（）()《》\u3000\s;:,.!?\"']+", raw):
        candidate = normalise_term(segment)
        if is_searchable_term(candidate):
            return normalise_term(candidate)
    return ""


def _grounded_in(candidate: str, raw: str) -> bool:
    """True only when ``candidate`` is traceable to text we were given: the exact
    term, its script-normalised form, or the canonical/variant of the same
    authority entry must appear in ``raw``. This is what keeps subject projection
    from becoming term invention."""
    if not candidate:
        return False
    forms = {candidate, to_simplified(candidate)[0]}
    entry = lookup_entry(candidate)
    if entry:
        forms.add(entry[0])
        forms.add(to_simplified(entry[0])[0])
        for variant, _lang, _rule, _reason in entry[1].get("variants", []):
            forms.add(variant)
    haystack_forms = {raw, to_simplified(raw)[0]}
    return any(f and any(f in hf for hf in haystack_forms) for f in forms)


def derive_subject(text: str, *, scope_places=(),
                   privacy_class: str = PrivacyClass.LOCAL_PREFERRED.value
                   ) -> tuple[str, str | None]:
    """Turn a piece of knowledge-state text into an outbound-acceptable subject.

    No new language machinery: the preferred branch delegates to
    ``derive_terms_from_source_text`` — the product's existing local keyword
    extractor, which only ever emits names the rule table already knows — and
    then keeps the first term that the planner's own invariants accept **and**
    that is traceable back to the text it was given. The remaining branches are
    conservative fallbacks over text the product already wrote (a contiguous
    segment, or a place the gap's own scope names). Returns ``("", None)`` when
    nothing qualifies, so the caller must refuse instead of inventing a term.
    """
    raw = str(text or "")
    if raw.strip():
        try:
            derived = derive_terms_from_source_text(raw, privacy_class=privacy_class)
        except (ExpansionError, PrivacyViolationError):
            derived = None
        for term in (getattr(derived, "outbound_terms", []) or []):
            candidate = normalise_term(str(term or ""))
            if candidate and is_searchable_term(candidate) and _grounded_in(candidate, raw):
                return candidate, f"LOCAL_KEYWORD_EXTRACTOR:{candidate}"
        for key in sorted({k for k in _LOOKUP if k and k in raw}, key=lambda k: (-len(k), k)):
            entry = lookup_entry(key)
            for candidate in (normalise_term(key),
                              normalise_term(entry[0]) if entry else None):
                if candidate and is_searchable_term(candidate) and _grounded_in(candidate, raw):
                    return candidate, f"ALIAS_KB_HIT:{key}"
    segment = subject_from_text(raw)
    if segment:
        return segment, "TEXT_SEGMENT"
    for place in scope_places:
        token = normalise_term(str(place or ""))
        if token and is_searchable_term(token) and _grounded_in(token, raw):
            return token, "SCOPE_PLACE"
    return "", None


def _plan_reason(plan: QueryPlan, *, had_entry: bool) -> str:
    if had_entry:
        return (f"本地异名表命中规范条目，扩展 {len(plan.expanded_queries)} 条检索词，"
                f"覆盖繁简、表字、职衔、拼音与韦氏拼音；向外仅发送 {len(plan.outbound_terms)} 个最小检索词")
    return (f"本地异名表未命中'{plan.original_query}'，仅执行字形归一；"
            f"存在异名覆盖缺口，空结果不可解读为无证据")


def _detect_language(text: str) -> str:
    if _CJK_RE.search(text):
        # The old rule asked only "did simplification change nothing?" -- which is
        # true for text that is already Simplified and for neutral text alike, so
        # 崇祯陕西粮价 came out labelled zh-Hant.  Count variant-bearing characters
        # on each side instead, and refuse to pick a script when the evidence is
        # absent or contradicted (RC1-ACQ-A9-3).
        trad = sum(1 for ch in text if ch in _TRADITIONAL_MARKERS)
        hans = sum(1 for ch in text if ch in _SIMPLIFIED_MARKERS)
        if trad and not hans:
            return "zh-Hant"
        if hans and not trad:
            return "zh-Hans"
        return "zh"
    if re.search(r"[àâçéèêëîïôûùüÿœ]", text, re.IGNORECASE):
        return "fr"
    if re.search(r"[äöüß]", text, re.IGNORECASE):
        return "de"
    if _LATIN_RE.search(text):
        return "en"
    return "und"


# --------------------------------------------------------------------------- #
# privacy enforcement
# --------------------------------------------------------------------------- #
def assert_minimal_outbound(plan: QueryPlan, *, source_text: str | None = None) -> None:
    """Prove that what leaves the machine is terms, not the user's documents."""
    if len(plan.outbound_terms) > MAX_OUTBOUND_TERMS:
        raise PrivacyViolationError(
            f"OUTBOUND_TERM_BUDGET_EXCEEDED:{len(plan.outbound_terms)}>{MAX_OUTBOUND_TERMS}",
            {"terms": plan.outbound_terms})
    for term in plan.outbound_terms:
        if len(term) > MAX_OUTBOUND_TERM_CHARS:
            raise PrivacyViolationError(
                f"OUTBOUND_TERM_TOO_LONG:{term[:16]}… ({len(term)} chars)",
                {"max_chars": MAX_OUTBOUND_TERM_CHARS})
        if "\n" in term or "\r" in term:
            raise PrivacyViolationError("OUTBOUND_TERM_CONTAINS_NEWLINE", {"term": term})
        if _CJK_RE.search(term) and len(term) > 12:
            raise PrivacyViolationError(
                f"OUTBOUND_CJK_TERM_TOO_LONG:{term} (likely a sentence, not a term)",
                {"max_cjk_chars": 12})
    if plan.privacy_class == PrivacyClass.LOCAL_ONLY.value and source_text:
        body = re.sub(r"\s+", "", source_text)
        for term in plan.outbound_terms:
            compact = re.sub(r"\s+", "", term)
            if len(compact) > 1 and compact in body and len(body) > 200:
                # A term lifted verbatim out of a long private text is only
                # acceptable while it stays a *name-sized* fragment.
                if len(compact) > 12:
                    raise PrivacyViolationError(
                        f"LOCAL_ONLY_SOURCE_FRAGMENT_LEAK:{term}",
                        {"term_length": len(compact), "max_allowed": 12})


def outbound_payload(plan: QueryPlan) -> dict:
    """Exactly what would be sent to an institution — nothing else.

    Used by the privacy test and recorded in audit events so a reviewer can
    compare 'what we said' with 'what the user had'.
    """
    return {
        "query": plan.outbound_terms,
        "expanded_query": plan.expanded_query,
        "scope": {k: v for k, v in plan.scope.items() if k in ("time", "place", "type")},
        "language": plan.language,
        "privacy_class": plan.privacy_class,
        "has_source_text": False,
    }


def derive_terms_from_source_text(source_text: str, *, privacy_class: str,
                                 max_terms: int = MAX_OUTBOUND_TERMS) -> QueryPlan:
    """Keyword extraction for gap-driven search, executed locally.

    For LOCAL_ONLY material we only ever emit terms that our own rule table
    already knows (i.e. names of public historical figures and documented work
    titles). Private detail — a paragraph, a family name we do not know, a place
    mentioned once — is *not* forwarded, and the plan records that it was
    withheld instead of quietly dropping it.
    """
    privacy_class = str(privacy_class)
    hits: list[str] = []
    withheld: list[str] = []
    for known in ALIAS_KB:
        if known in source_text or to_simplified(known)[0] in to_simplified(source_text)[0]:
            hits.append(known)
    for m in re.finditer(r"[《][^》]{2,20}[》]", source_text):
        title = m.group(0).strip("《》")
        if title in _LOOKUP or title in ALIAS_KB:
            hits.append(title)
        else:
            withheld.append(title)
    for m in _DATE_RANGE_RE.finditer(source_text):
        hits.append(f"{m.group(0)}")

    plan = QueryPlan(original_query=" ".join(hits[:3]) or "LOCAL_DERIVED_QUERY",
                     privacy_class=privacy_class,
                     language="zh",
                     intent="INDEPENDENT",
                     notes=[f"DERIVED_FROM_LOCAL_SOURCE_TEXT:{len(source_text)}chars"])
    for term in dict.fromkeys(hits):
        sub = plan_query(term, privacy_class=privacy_class, max_terms=max_terms)
        plan.expanded_queries.extend(sub.expanded_queries)
        for t in sub.outbound_terms:
            if t not in [e for e in plan.outbound_terms]:
                plan.outbound_terms.append(t)
    plan.outbound_terms = plan.outbound_terms[:max_terms]
    if withheld:
        plan.notes.append(f"WITHHELD_UNKNOWN_TITLES:{len(withheld)}:"
                          "unrecognised titles in private text are not sent outbound")
    plan.reason = ("本地抽取的最小检索词；原文段落不外发（docs/24 §15, gate A10）"
                   if privacy_class == PrivacyClass.LOCAL_ONLY.value
                   else "由来源文本抽取的检索词，原文未随查询发送")
    assert_minimal_outbound(plan, source_text=source_text)
    return plan


# --------------------------------------------------------------------------- #
# gap-driven planning (docs/24 §12, gate A9)
# --------------------------------------------------------------------------- #
GAP_INTENTS = ("CONFIRMING", "CONTRADICTING", "INDEPENDENT")


def plan_for_gap(gap: dict, *, privacy_class: str = PrivacyClass.LOCAL_PREFERRED.value,
                 max_terms: int = MAX_OUTBOUND_TERMS) -> list[QueryPlan]:
    """Always three-sided.

    Searching only for corroboration is how a knowledge base turns into an
    echo chamber; docs/24 §12 forbids it explicitly, so a gap produces one plan
    per intent and the intent is carried into the stored query row.
    """
    subject = normalise_term(gap.get("subject") or "")
    if not subject:
        # Deliberately no fallback to ``description``: the description is a
        # sentence *we* wrote about our own bookkeeping ("missing evidence: …",
        # "no contradicting evidence has been sought for …"), and shipping its
        # English boilerplate to an institution would put words into an outbound
        # query that the knowledge state never contained.
        raise ExpansionError("GAP_HAS_NO_SUBJECT")
    if not is_searchable_term(subject):
        # Refusing here is the honest outcome: the caller handed us a sentence,
        # and inventing a shorter keyword to get past the invariant would put
        # words into an outbound query that the knowledge state never contained.
        raise ExpansionError(
            f"GAP_SUBJECT_NOT_SEARCHABLE:{len(subject)}chars;derive a compact subject "
            "via derive_subject() from the statement or the gap scope")
    plans: list[QueryPlan] = []
    for intent in GAP_INTENTS:
        plan = plan_query(subject, privacy_class=privacy_class, intent=intent,
                         source_gap_ref=gap.get("id"), scope=gap.get("scope") or {},
                         max_terms=max_terms)
        plan.reason += f" | intent={intent}: {INTENT_RATIONALE[intent]}"
        plan.notes.append(f"GAP_TYPE:{gap.get('gap_type', 'UNKNOWN')}")
        if gap.get("subject_origin"):
            plan.notes.append(f"SUBJECT_ORIGIN:{gap['subject_origin']}")
        if intent == "CONTRADICTING":
            plan.notes.append("COUNTER_EVIDENCE_QUERY:同一事件之异见/敌方/后世考订记录")
        if intent == "INDEPENDENT":
            plan.notes.append("INDEPENDENT_QUERY:不同编纂系统/不同机构之异本")
        plans.append(plan)
    return plans


INTENT_RATIONALE = {
    "CONFIRMING": "核对同一记载是否由独立系统重复（确认支持）",
    "CONTRADICTING": "主动搜寻相反记载、敌对方叙事与后世考订（搜寻反驳）",
    "INDEPENDENT": "搜寻编纂源流不同的独立文本，以降低依赖性簇（搜寻独立证据）",
}


def knowledge_providers_for(plan: QueryPlan) -> list[str]:
    """Route the plan's languages to providers that actually index them."""
    langs = {e.language for e in plan.expanded_queries}
    out: list[str] = []
    if langs & {"fr", "la"}:
        out += ["bnf_gallica", "europeana"]
    if langs & {"de"}:
        out += ["europeana"]
    if langs & {"en"}:
        out += ["loc_us", "smithsonian_oa", "europeana"]
    if langs & {"zh-Hans", "zh-Hant", "zh"}:
        out += ["sinica_ihp", "npm_tw", "bnf_gallica"]
    return list(dict.fromkeys(out)) or ["europeana", "loc_us"]


def alias_coverage(terms: Iterable[str]) -> dict:
    """How much of the subject vocabulary the local table can actually expand —
    the metric that tells us when a null search means 'nothing' vs 'unsearched'."""
    terms = list(terms)
    known = [t for t in terms if lookup_entry(t)]
    return {"queried": len(terms), "covered_by_alias_table": len(known),
            "coverage": round(len(known) / len(terms), 4) if terms else 0.0,
            "uncovered": [t for t in terms if not lookup_entry(t)],
            "rule_version": RULE_VERSION}
