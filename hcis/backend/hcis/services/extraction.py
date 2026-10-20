"""Rule-based Tier-0/Tier-1 extraction from Segments.

Deterministic extraction runs first and always; a model-backed extractor can be
attached per task class through the Model Control Center. The rules below are
deliberately conservative about epistemic status: a source *saying* something is
never the same as HCIS establishing it (Gate G4).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from hcis.core.enums import ClaimEpistemicStatus, ObservationType

# Classical-Chinese hearsay and attribution markers. These drive epistemic
# status: 聞/傳/或云 are reported speech, not assertion.
RUMOR_MARKERS = ["或云", "或曰", "或言", "相傳", "相传", "譚者", "説者", "说者", "傳聞", "传闻",
                 "偽言", "伪言", "詐稱", "诈称", "詐言", "诈言", "謠言", "谣言", "浮言", "傳言"]
REPORTED_MARKERS = ["聞", "闻", "據", "据", "報曰", "報曰", "奏稱", "奏称", "疏稱", "疏称",
                    "道稱", "号稱", "号称", "声言", "賊稱", "贼称", "虜報", "虏报", "口稱", "口称",
                    "自稱", "自称", "稱", "称"]
DOUBT_MARKERS = ["恐", "疑", "未必", "未可知", "不知所", "似", "倘", "或者"]
DENIAL_MARKERS = ["非", "豈", "岂", "未嘗", "未尝", "妄", "謗", "谤", "誣", "诬", "不足信", "無此事"]
AUTHORIAL_ASSERTION = ["史臣曰", "赞曰", "論曰", "臣等按", "謹按", "按"]
EYEWITNESS = ["予親見", "余親見", "目擊", "親見", "余目", "予目"]

CJK_NUM = {"〇": 0, "零": 0, "一": 1, "二": 2, "兩": 2, "两": 2, "三": 3, "四": 4, "五": 5,
           "六": 6, "七": 7, "八": 8, "九": 9, "十": 10, "百": 100, "千": 1000, "萬": 10000,
           "万": 10000}
CJK_UNITS = {"萬": 10000, "千": 1000, "百": 100, "十": 10}

OFFICES = ["巡撫", "巡抚", "總督", "总督", "閣部", "閣臣", "部臣", "尚書", "尚书", "侍郎", "都御史",
           "御史", "給事中", "給事", "編修", "編脩", "總兵", "总兵", "副將", "副将", "參將", "参将",
           "游擊", "游击", "守備", "守备", "千總", "千总", "把總", "把总", "提督", "鎮撫", "巡按",
           "布政使", "按察使", "知府", "知州", "知縣", "知县", "縣丞", "主簿", "教諭", "訓導"]

PLACE_SUFFIX = ["京師", "京师", "省", "府", "州", "縣", "县", "衛", "卫", "所", "堡", "關", "关",
                "鎮", "镇", "營", "营", "司", "道", "鄉", "乡", "里", "屯", "城", "池", "山", "川",
                "河", "濟", "济", "北", "南", "東", "東", "西"]

SURNAMES = ["李", "朱", "張", "张", "王", "劉", "刘", "陳", "陈", "楊", "杨", "趙", "赵", "黃", "黄",
            "周", "吳", "吴", "徐", "孫", "孙", "馬", "马", "鄭", "郑", "袁", "龔", "龚", "許", "许",
            "呂", "吕", "施", "田", "胡", "寇", "高", "郭", "林", "何", "羅", "罗", "鄭", "梁", "宋",
            "唐", "韓", "韓", "冯", "馮", "鄧", "邓", "曹", "彭", "曾", "肖", "謝", "谢", "鄒", "邹",
            "熊", "金", "陸", "陆", "魏", "崔", "潘", "汪", "范", "方", "石", "姚", "沈", "任", "姜",
            "賈", "贾", "傅", "祝", "戴", "夏", "鍾", "钟", "徐", "邱", "熊", "閔", "解", "強", "强",
            "柴", "毛", "華", "阮", "藍", "溫", "温", "庄", "嚴", "严", "鞏"]

EVENT_PREDICATES = {
    "攻": "SIEGE", "圍": "SIEGE", "围": "SIEGE", "陷": "CITY_FALLEN", "克": "CITY_TAKEN",
    "破": "CITY_TAKEN", "拔": "CITY_TAKEN", "下": "CITY_TAKEN", "入": "ENTRY",
    "大敗": "BATTLE", "败": "BATTLE", "戰": "BATTLE", "战": "BATTLE", "殲": "ANNIHILATION", "歼": "ANNIHILATION",
    "殺": "KILLING", "杀": "KILLING", "斬": "EXECUTION", "斩": "EXECUTION", "剮": "EXECUTION", "磔": "EXECUTION",
    "擒": "CAPTURE", "虜": "CAPTURE", "虏": "CAPTURE", "獲": "CAPTURE", "获": "CAPTURE",
    "降": "SURRENDER", "遁": "ROUT", "走": "ROUT", "潰": "ROUT", "溃": "ROUT",
    "反": "REBELLION", "亂": "DISORDER", "乱": "DISORDER", "寇": "RAID", "掠": "RAID", "劫": "RAID",
    "死之": "DEATH", "死": "DEATH", "沒": "DEATH", "殉": "DEATH", "自盡": "DEATH", "自尽": "DEATH",
    "饥": "FAMINE", "饑": "FAMINE", "旱": "DROUGHT", "蝗": "LOCUST", "疫": "EPIDEMIC",
    "地震": "EARTHQUAKE", "霜": "FROST", "雪": "SNOW", "洪水": "FLOOD", "水": "FLOOD",
    "蠲": "TAX_REMISSION", "免": "TAX_REMISSION", "賑": "RELIEF", "赈": "RELIEF",
    "加派": "TAX_INCREASE", "征": "LEVY", "餉": "TRIBUTE", "饷": "TRIBUTE",
    "開市": "MARKET", "閉": "CLOSED", "議罪": "IMPEACHMENT", "下獄": "IMPRISONMENT", "下狱": "IMPRISONMENT",
    "逮": "ARREST", "繫": "IMPRISONMENT", "系": "IMPRISONMENT", "誅": "EXECUTION", "诛": "EXECUTION",
}

REIGN_TITLES_MING = ["洪武", "建文", "永樂", "永乐", "洪熙", "宣德", "正統", "正统", "景泰", "天順",
                    "天顺", "成化", "弘治", "正德", "嘉靖", "隆慶", "隆庆", "萬曆", "万历", "泰昌",
                    "天啟", "天启", "崇禎", "崇祯", "弘光", "隆武", "紹武", "绍武", "永曆", "永历"]

HEXAGENARY = "甲乙丙丁戊己庚辛壬癸"
BRANCHES = "子丑寅卯辰巳午未申酉戌亥"
LUNAR_DAYS = ["朔", "望", "晦", "既望", "旦", "翼日", "翌日"]

GREGORIAN_RE = re.compile(r"(?P<y>1[5-8]\d{2}|16[0-4]\d)[-\./](?P<m>\d{1,2})(?:[-\.](?P<d>\d{1,2}))?")
NUM_PHRASE_RE = re.compile(
    r"(?P<raw>[〇零一二兩两三四五五六七八九十百千萬万]{1,8})\s*(?P<unit>[人戶户口石斗升兩两錢金銀匹萬里畝頃])?")


def _split_ambiguity_liang(raw: str, unit: str | None) -> tuple[str, str | None]:
    """二萬兩 is 'twenty thousand taels', not 'twenty-thousand-and-two'.

    兩/两 is both the numeral two and a weight unit, so a trailing 兩 directly
    after a place-value character is read as the unit.
    """
    if unit or not raw or len(raw) < 2:
        return raw, unit
    if raw[-1] in "兩两" and raw[-2] in "萬万千百九十斗升石":
        return raw[:-1], raw[-1]
    return raw, unit


@dataclass
class Extraction:
    kind: str
    payload: dict = field(default_factory=dict)
    offset: tuple[int, int] = (0, 0)
    confidence: float = 0.0
    rule: str = ""


def parse_cjk_number(raw: str) -> int | None:
    """Parse a Classical Chinese numeral. Returns None rather than guessing when
    the string is not a number, so 萬曆 never becomes 10000.

    Place-value rule: 十百千 accumulate into a section, and 萬 multiplies
    everything accumulated so far — which is why 二萬 is 20000, not 10000.
    """
    raw = raw.strip()
    if not raw or any(ch not in CJK_NUM for ch in raw):
        return None
    total = 0
    section = 0
    number = 0
    seen = False
    for ch in raw:
        value = CJK_NUM[ch]
        if value >= 10:
            seen = True
            if value == 10000:
                total += (section + number) or 1
                total *= 10000
                section = 0
            else:
                section += (number or 1) * value
            number = 0
        else:
            number = value
    result = total + section + number
    if not seen and result == 0:
        return None
    return result if result > 0 else None


def classify_epistemic_status(text: str) -> tuple[str, str, list[str]]:
    """Return (status, rationale, markers) for a segment.

    Order matters: rumor beats report beats doubt beats authorial assertion.
    """
    compact = re.sub(r"\s", "", text or "")
    hits = {m for m in RUMOR_MARKERS if m in compact}
    if hits:
        return (ClaimEpistemicStatus.RUMORED.value,
                "segment contains transmitted-speech markers", sorted(hits))
    hits = {m for m in REPORTED_MARKERS if m in compact}
    if hits:
        return (ClaimEpistemicStatus.REPORTED.value,
                "segment attributes the statement to another source", sorted(hits))
    hits = {m for m in DOUBT_MARKERS if m in compact}
    if hits:
        return (ClaimEpistemicStatus.UNCERTAIN.value, "segment hedges the claim", sorted(hits))
    hits = {m for m in DENIAL_MARKERS if m in compact}
    if hits:
        return (ClaimEpistemicStatus.DENIED.value, "segment denies the proposition", sorted(hits))
    hits = {m for m in EYEWITNESS if m in compact}
    if hits:
        return (ClaimEpistemicStatus.ASSERTED.value, "first-hand witness statement", sorted(hits))
    hits = {m for m in AUTHORIAL_ASSERTION if m in compact}
    if hits:
        return (ClaimEpistemicStatus.ASSERTED.value, "editorial/authorial assertion layer", sorted(hits))
    return (ClaimEpistemicStatus.ASSERTED.value, "declarative statement, no hedge detected", [])


def extract_entities(text: str) -> list[Extraction]:
    out: list[Extraction] = []
    seen: set[tuple[str, int]] = set()
    for surname in set(SURNAMES):
        for match in re.finditer(re.escape(surname) + r"[一-鿿]{1,2}", text or ""):
            surface = match.group(0)
            if len(surface) < 2 or surface[-1] in PLACE_SUFFIX:
                continue
            key = (surface, match.start())
            if key in seen:
                continue
            seen.add(key)
            out.append(Extraction("PERSON", {"surface": surface, "entity_type": "PERSON"},
                                  (match.start(), match.end()), 0.55, "surname_pattern"))
    for match in re.finditer(r"《(?P<title>[^》]{1,30})》", text or ""):
        out.append(Extraction("WORK", {"surface": match.group("title"), "entity_type": "CONCEPT"},
                              (match.start("title"), match.end("title")), 0.8, "book_mark_title"))
    for office in OFFICES:
        for match in re.finditer(re.escape(office), text or ""):
            out.append(Extraction("INSTITUTION", {"surface": office, "entity_type": "INSTITUTION"},
                                  (match.start(), match.end()), 0.5, "office_vocabulary"))
    return out


NON_NAME_HEAD = set("賊虏虜寇兵官軍我军我敵流匪乱亂大已既又亦復再更將方即且遂乃因循引率領督讨討征進退追破撃殺斩斬圍围陷拔降遁走溃潰死没沒至自同與共各皆俱時其今彼會適旋")


def _trim_place_head(surface: str) -> str:
    """Drop leading verbs/nouns that are not part of the toponym: 賊陷平陽府 must
    yield 平陽府, not 賊陷平陽府."""
    trimmed = surface
    while len(trimmed) > 2 and trimmed[0] in NON_NAME_HEAD:
        trimmed = trimmed[1:]
    return trimmed


def extract_places(text: str) -> list[Extraction]:
    out = []
    # The prefix is optional: 京師 and 開封城 have to be findable when the toponym
    # starts a clause ("，京師戒嚴"), which a mandatory 2-6 characters could not do.
    pattern = re.compile(r"[一-鿿]{0,6}?(?:" + "|".join(re.escape(s) for s in
                                                       ["京師", "省", "府", "州", "縣", "卫", "衛",
                                                        "關", "鎮", "營", "道", "城", "嶺", "堡",
                                                        "驛", "津", "塞"]) + ")")
    for match in pattern.finditer(text or ""):
        whole = match.group(0)
        surface = _trim_place_head(whole)
        if len(surface) < 2:
            continue
        # offsets have to point at the trimmed toponym, not at the run of
        # characters the regex consumed before it
        start = match.start() + whole.find(surface)
        out.append(Extraction("PLACE", {"surface": surface, "entity_type": "PLACE"},
                              (start, start + len(surface)), 0.5,
                              "administrative_suffix"))
    return out


def extract_time(text: str) -> list[Extraction]:
    out = []
    compact = text or ""
    for reign in REIGN_TITLES_MING:
        for match in re.finditer(re.escape(reign) + r"(?P<year>[一-鿿十百\d]{1,4})年"
                                 + r"(?P<rest>[一二三四五六七八九十冬春]{1,3}月|十[一二]{1,2}月|閏[一二三四五六七八九十]{1,3}月|閏?[\d一二三四五六七八九十]{1,3}月)?"
                                 + r"(?P<day>[一-鿿十廿]{1,3}日|" + "[" + HEXAGENARY + BRANCHES + "]{2}日|[" +
                                 "".join(LUNAR_DAYS) + "]+)?" + r"(?P<tail>[^\s。；，,]{0,10})",
                                 compact):
            out.append(Extraction("HISTORICAL_DATE", {
                "original_expression": match.group(0), "reign_title": reign,
                "reign_year_raw": match.group("year"), "month_raw": match.group("rest"),
                "day_raw": match.group("day"), "calendar_system": "ChineseLunisolar",
                "trailing": match.group("tail"),
            }, (match.start(), match.end()), 0.75, "reign_year_pattern"))
    for match in re.finditer(r"[" + HEXAGENARY + "][" + BRANCHES + "](?=[日])", compact):
        out.append(Extraction("SEXAGENARY_DAY", {"original_expression": match.group(0)},
                              (match.start(), match.end()), 0.6, "sexagenary_day"))
    for match in GREGORIAN_RE.finditer(compact):
        out.append(Extraction("HISTORICAL_DATE", {
            "original_expression": match.group(0), "calendar_system": "Gregorian",
            "normalized_start": match.group(0)}, (match.start(), match.end()), 0.9, "gregorian_pattern"))
    for approx in ["是歲", "是岁", "明年", "来年", "未幾", "未几", "俄而", "頃之", "顷之", "初，", "及是"]:
        for match in re.finditer(re.escape(approx), compact):
            out.append(Extraction("APPROXIMATE_TIME", {"original_expression": approx},
                                  (match.start(), match.end()), 0.35, "approximate_expression"))
    return out


def extract_events(text: str) -> list[Extraction]:
    out = []
    for predicate, event_type in EVENT_PREDICATES.items():
        for match in re.finditer(re.escape(predicate), text or ""):
            out.append(Extraction("EVENT", {"predicate": predicate, "event_type": event_type},
                                  (match.start(), match.end()), 0.5, "event_predicate_lexicon"))
    return out


def extract_quantity(text: str) -> list[Extraction]:
    out = []
    for match in NUM_PHRASE_RE.finditer(text or ""):
        raw, unit = _split_ambiguity_liang(match.group("raw"), match.group("unit"))
        value = parse_cjk_number(raw)
        if value is None or value == 0:
            continue
        synthetic = match
        out.append(Extraction("QUANTITY", {
            "original_value": raw + (unit or ""), "parsed_value": value, "original_unit": unit,
            "quantity_type": _quantity_type2(text, match.end("raw"), unit, raw),
            "in_flattering_context":
                any(m in (text or "") for m in ["號稱", "号称", "声言", "詐稱", "诈称", "自稱", "自称", "聞", "传"]),
        }, (match.start("raw"), match.end()), 0.6, "cjk_numeral"))
    return out


def _quantity_type2(context: str, end: int, unit: str | None, raw: str) -> str:
    """Classify a numeral by its explicit unit first, then by the immediate
    trailing words — a surrounding window mislabels 三千石 inside a sentence
    about troops as troop strength."""
    if unit:
        if unit in "石斗升合":
            return "GRAIN"
        if unit in "兩两錢金銀鏹镪贯文":
            return "MONETARY"
        if unit in "畝頃顷":
            return "LAND"
        if unit == "里":
            return "DISTANCE"
        if unit in "人戶口":
            return "POPULATION"
        if unit == "匹":
            return "TEXTILE"
    window = context[end:end + 4]
    if any(word in window for word in ["兵", "賊", "贼", "眾", "众", "騎", "骑", "卒", "馬", "马"]):
        return "MILITARY_STRENGTH"
    if any(word in window for word in ["戶", "户", "口", "民", "丁"]):
        return "POPULATION"
    if any(word in window for word in ["銀", "银", "糧", "粮", "米", "豆", "草"]):
        return "FISCAL"
    if any(word in window for word in ["田", "地"]):
        return "LAND"
    return "UNCLASSIFIED"


def extract_claims(segment_text: str, *, subject_hints=None, layer_id=None) -> list[Extraction]:
    """Turn one sentence-level segment into candidate claims.

    Every claim keeps the segment's original characters and its epistemic status;
    a hearsay sentence yields REPORTED/RUMORED and can never be promoted to a
    verified fact by this layer (that rule lives in the locked epistemic guard).
    """
    text = (segment_text or "").strip()
    if len(text) < 4:
        return []
    status, rationale, markers = classify_epistemic_status(text)
    subjects = [e.payload["surface"] for e in extract_entities(text)]
    places = [e.payload["surface"] for e in extract_places(text)]
    events = extract_events(text)
    quantities = extract_quantity(text)
    times = extract_time(text)
    out: list[Extraction] = []
    predicate = events[0] if events else None
    if predicate is None and not quantities:
        return out
    subject = (subject_hints or {}).get("subject") or (subjects[0] if subjects else
                                                       (places[0] if places else None))
    object_payload = {
        "value": quantities[0].payload if quantities else None,
        "object_entities": subjects[1:4],
        "place": places[0] if places else None,
        "time_expressions": [t.payload["original_expression"] for t in times][:3],
        "quote": text,
    }
    out.append(Extraction("CLAIM", {
        "subject": subject, "predicate": predicate.payload["predicate"] if predicate else
        (quantities[0].payload.get("quantity_type") if quantities else None),
        "object": object_payload, "epistemic_status": status, "status_rationale": rationale,
        "status_markers": markers, "layer_id": layer_id,
    }, (0, len(text)), 0.6 if predicate else 0.45, "sentence_triple_pattern"))
    for quantity in quantities[1:]:
        out.append(Extraction("CLAIM", {
            "subject": subject, "predicate": quantity.payload.get("quantity_type"),
            "object": {"value": quantity.payload, "quote": text},
            "epistemic_status": status, "status_rationale": rationale,
            "status_markers": markers, "layer_id": layer_id,
        }, quantity.offset, 0.5, "additional_quantity_triple"))
    return out


def observation_type_for_value(text: str, quantity: dict) -> tuple[str, str]:
    """Choose the observation class honestly instead of defaulting to DIRECT.

    Registered-population figures stay ADMINISTRATIVE and never silently become
    real population (Gate G8); an estimate stays an estimate.
    """
    window = text or ""
    if any(w in window for w in ["戶", "户", "冊", "册", "籍", "编审", "奏銷", "奏销", "原額", "额"]):
        return ObservationType.ADMINISTRATIVE.value, "figure comes from registration/tax books"
    if any(w in window for w in ["料", "歲額", "约", "約", "僅", "據估算"]):
        return ObservationType.ESTIMATE.value, "figure is qualified as approximate"
    if any(w in window for w in ["號稱", "号称", "声言", "詐", "诈"]):
        return ObservationType.ESTIMATE.value, "figure is a self-reported or announced strength"
    return ObservationType.DIRECT.value, "stated without qualification in this segment"
