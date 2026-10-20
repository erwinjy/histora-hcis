"""Historical Text / Philology Engine (docs/34, P0-7).

Two invariants dominate this module and both are exercised by tests:

1. **No in-place edits.** Everything this engine produces is a
   ``TextNormalizationCandidate`` row that keeps ``original_text`` and proposes
   ``normalized_text``; the source layer / original image is never rewritten.
2. **An OCR correction is never a ``TextualVariant``.** Only genuinely different
   readings of *different original source versions* may become variants. The
   discriminator (:meth:`PhilologyEngine.classify_divergence`) decides from
   provenance, and when provenance is missing or ambiguous it answers UNKNOWN —
   which is the honest default, not a fallback to "variant".

Rule data is shipped in ``hcis/data/{variant_characters, traditional_simplified,
taboo_characters_ming, place_aliases}.json``. Ming taboo (避讳) rows in particular
are explicitly ``UNVERIFIED_CANDIDATE`` and the engine refuses to auto-accept them.
"""
from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Optional

from hcis.core.enums_ext import (NormalizationChangeType, VariantType, WITNESS_LAYER_ALIASES,
                                WITNESS_LAYER_TYPES)
from hcis.core.versions import build_versions, sha256_of

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
ENGINE_NAME = "hcis.philology"
RULE_VERSION = "philology_rc0_1"

# Layer kinds that carry original evidence vs. machine/derived output — the one
# shared definition, plus the legacy spellings this engine has long accepted.
ORIGINAL_BEARING_KINDS = set(WITNESS_LAYER_TYPES) | set(WITNESS_LAYER_ALIASES)
DERIVED_KINDS = {"OCR", "OCR_LAYER", "MODEL_SUGGESTION", "NORMALIZED_TEXT", "TRANSLATION",
                 "MODERN_LANGUAGE_EXPLANATION"}

# 形近字 confusion candidates for OCR correction. This is a *candidate* list, not a
# claim about any specific print: every hit stays CANDIDATE with confidence <= 0.5.
OCR_CONFUSION_PAIRS: dict[str, list[str]] = {
    "己": ["已", "巳", "巴"], "已": ["己", "巳"], "巳": ["己", "已", "乙"],
    "日": ["曰", "目"], "曰": ["日", "目"], "月": ["日", "用"],
    "人": ["入", "八"], "入": ["人", "八"],
    "木": ["本", "未", "末"], "本": ["木", "末"], "未": ["末", "木"], "末": ["未", "木"],
    "王": ["玉", "主"], "士": ["土", "干"], "土": ["士", "干"],
    "干": ["于", "于", "平"], "于": ["干", "乎"],
    "万": ["方", "力"], "方": ["万"], "千": ["十", "于"], "十": ["千", "一"],
    "三": ["二", "工"], "二": ["三", "工"],
    "且": ["目", "具"], "具": ["具"], "戊": ["戌", "戍"], "戌": ["戊", "戍"], "戍": ["戊", "戌"],
    "甲": ["由", "申"], "申": ["由", "甲"],
    "之": ["乏", "出"], "尔": ["尓", "你"], "奇": ["寄"], "黄": ["皇"],
}

# very common 句末 particles used only to *propose* punctuation / segmentation
SENTENCE_FINAL_PARTICLES = "也矣焉耳乎哉歟與邪耶兮"
PAUSE_PARTICLES = ("夫", "蓋", "然則", "故", "是故", "若夫", "至若")

_TONGJIA_GROUPS = [
    # (current, old/borrowed, note) — 古今字/通假 as CANDIDATE only, no auto-accept
    ("悅", "说", "說/悅 古今字（『学而時時』之『说』讀悅）"),
    ("返", "反", "反/返 古今字"),
    ("智", "知", "知/智 古今字"),
    ("邀", "要", "要/邀 通假（須上下文判定，誤判風險高）"),
    ("詳", "翔", "翔/詳 通假（未核校，極低置信）"),
]

MULTI_CHAR_GUARD = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")


@dataclass
class Candidate:
    """One proposed normalization. Never applied in place."""
    id: str
    source_layer_id: Optional[str]
    source_location_id: Optional[str]
    original_text: str
    normalized_text: str
    change_type: str
    rule_id: str
    rule_version: str
    confidence: float
    evidence: dict
    status: str = "CANDIDATE"
    model_profile_id: Optional[str] = None
    extraction_run_id: Optional[str] = None
    span: Optional[dict] = None
    derived: bool = True
    original_immutable: bool = True
    warnings: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return dict(self.__dict__)

    def as_row_kwargs(self) -> dict:
        return {
            "id": self.id, "source_layer_id": self.source_layer_id,
            "source_location_id": self.source_location_id, "original_text": self.original_text,
            "normalized_text": self.normalized_text, "change_type": self.change_type,
            "rule_id": self.rule_id, "rule_version": self.rule_version,
            "model_profile_id": self.model_profile_id, "confidence": self.confidence,
            "evidence_json": self.evidence, "status": self.status,
            "extraction_run_id": self.extraction_run_id,
        }


class PhilologyEngine:
    def __init__(self, data_dir: Optional[Path] = None, *, model_profile_id: Optional[str] = None):
        self.data_dir = Path(data_dir) if data_dir else DATA_DIR
        self.variants_doc = json.loads((self.data_dir / "variant_characters.json").read_text(encoding="utf-8"))
        self.tradsimp_doc = json.loads((self.data_dir / "traditional_simplified.json").read_text(encoding="utf-8"))
        self.taboo_doc = json.loads((self.data_dir / "taboo_characters_ming.json").read_text(encoding="utf-8"))
        self.places_doc = json.loads((self.data_dir / "place_aliases.json").read_text(encoding="utf-8"))
        self.model_profile_id = model_profile_id
        self.rule_version = RULE_VERSION
        self.load_warnings: list[str] = []
        self.variant_map = self._build_variant_map()
        self.ts_map = self._build_ts_map()
        self.taboo_map = self._build_taboo_map()
        self.place_map = self._build_place_map()

    # ------------------------------------------------------------------ #
    # data loading (rejects malformed / multi-char entries loudly)
    # ------------------------------------------------------------------ #
    def _build_variant_map(self) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for group in self.variants_doc.get("groups", []):
            standard = (group.get("standard") or "").strip()
            status = group.get("status")
            if status == "REJECTED_EXAMPLE":
                continue
            if len(standard) != 1 or not MULTI_CHAR_GUARD.match(standard):
                self.load_warnings.append(f"VARIANT_STANDARD_REJECTED:{standard!r}")
                continue
            for variant in group.get("variants", []):
                variant = (variant or "").strip()
                if len(variant) != 1 or variant == standard:
                    self.load_warnings.append(f"VARIANT_FORM_REJECTED:{variant!r}")
                    continue
                out.setdefault(variant, {"standard": standard, "group": group,
                                         "kind": group.get("kind", "VARIANT")})
        return out

    def _build_ts_map(self) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for pair in self.tradsimp_doc.get("pairs", []):
            trad = (pair.get("traditional") or "").strip()
            simp = (pair.get("simplified") or "").strip()
            if pair.get("identity") or trad == simp:
                continue
            if len(trad) != 1 or len(simp) != 1:
                self.load_warnings.append(f"TS_ENTRY_MULTI_CHAR_REJECTED:{trad!r}->{simp!r}")
                continue
            out.setdefault(trad, {"simplified": simp, "pair": pair})
            if pair.get("ambiguous_reverse"):
                out.setdefault(simp, {"traditional": trad, "pair": pair, "reverse_ambiguous": True})
        return out

    def _build_taboo_map(self) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for row in list(self.taboo_doc.get("pre_ming_general", [])) + list(self.taboo_doc.get("ming_specific", [])):
            char = (row.get("taboo_char") or "").strip()
            if len(char) != 1:
                self.load_warnings.append(f"TABOO_ENTRY_NON_SINGLE_CHAR_SKIPPED:{char!r}")
                continue
            if not row.get("substitution"):
                self.load_warnings.append(f"TABOO_ENTRY_WITHOUT_SUBSTITUTION:{row.get('id')}")
                continue
            out.setdefault(char, {"rows": []})
            out[char]["rows"].append(row)
        return out

    def _build_place_map(self) -> dict[str, dict]:
        out: dict[str, dict] = {}
        for row in self.places_doc.get("aliases", []):
            alias = (row.get("alias") or "").strip()
            if not alias:
                continue
            out.setdefault(alias, {"rows": []})
            out[alias]["rows"].append(row)
        return out

    # ------------------------------------------------------------------ #
    # helpers
    # ------------------------------------------------------------------ #
    @staticmethod
    def snapshot(text: str) -> str:
        """Hash of an original layer's content — used to prove nothing was mutated."""
        return sha256_of({"text": text})

    def _candidate(self, original: str, normalized: str, change_type: str, *, rule_id: str,
                   confidence: float, evidence: dict, source_layer_id: Optional[str] = None,
                   source_location_id: Optional[str] = None, span: Optional[dict] = None,
                   status: str = "CANDIDATE", extraction_run_id: Optional[str] = None,
                   warnings: Optional[list] = None) -> Candidate:
        return Candidate(
            id=str(uuid.uuid4()), source_layer_id=source_layer_id,
            source_location_id=source_location_id, original_text=original, normalized_text=normalized,
            change_type=str(change_type), rule_id=rule_id, rule_version=self.rule_version,
            confidence=round(float(confidence), 4), evidence=evidence, status=status,
            model_profile_id=self.model_profile_id, extraction_run_id=extraction_run_id, span=span,
            warnings=list(warnings or []))

    @staticmethod
    def _spans(text: str, needle: str) -> list[dict]:
        out, start = [], 0
        while True:
            idx = text.find(needle, start)
            if idx < 0:
                return out
            out.append({"start": idx, "end": idx + len(needle)})
            start = idx + 1

    # ------------------------------------------------------------------ #
    # detectors — each returns CANDIDATES, never edits
    # ------------------------------------------------------------------ #
    def detect_variant_characters(self, text: str, **kw) -> list[Candidate]:
        out = []
        for variant, info in self.variant_map.items():
            if info.get("kind") == "TONGJIA":
                continue
            for span in self._spans(text, variant):
                group = info["group"]
                out.append(self._candidate(
                    variant, info["standard"], NormalizationChangeType.VARIANT_CHARACTER,
                    rule_id=f"VC:{variant}->{info['standard']}@{self.rule_version}",
                    confidence=float(group.get("confidence", 0.5)),
                    evidence={"dataset": "variant_characters.json", "note": group.get("note"),
                              "verification_status": self.variants_doc["_meta"]["verification_status"],
                              "distinct_from_textual_variant": "同一字之异形，不是版本异文",
                              "source_of_truth": self.variants_doc["_meta"]["honesty_note"]},
                    span=span, **kw))
        return out

    def detect_traditional_simplified(self, text: str, *, direction: str = "TO_SIMPLIFIED",
                                      **kw) -> list[Candidate]:
        out = []
        for char, info in self.ts_map.items():
            if direction == "TO_SIMPLIFIED" and "simplified" not in info:
                continue
            if direction == "TO_TRADITIONAL" and "traditional" not in info:
                continue
            target = info.get("simplified") if direction == "TO_SIMPLIFIED" else info.get("traditional")
            source = char if direction == "TO_SIMPLIFIED" else char
            if source not in text:
                continue
            for span in self._spans(text, source):
                conf = float(info["pair"].get("confidence", 0.8))
                warnings = []
                if info.get("reverse_ambiguous"):
                    conf = min(conf, 0.35)
                    warnings.append("AMBIGUOUS_REVERSE_MAPPING: 一对多简化，反向不可唯一还原（如 发<-髮/發）")
                out.append(self._candidate(
                    source, target, NormalizationChangeType.TRADITIONAL_SIMPLIFIED,
                    rule_id=f"TS:{source}->{target}@{self.rule_version}", confidence=conf,
                    evidence={"dataset": "traditional_simplified.json",
                              "ambiguous_reverse": info["pair"].get("ambiguous_reverse"),
                              "verification_status": self.tradsimp_doc["_meta"]["verification_status"],
                              "source_of_truth": self.tradsimp_doc["_meta"]["policy"]},
                    span=span, warnings=warnings, **kw))
        return out

    def _taboo_phrases(self, row: dict) -> list[tuple[str, str]]:
        """Parse an example like 『正月 → 端月；姮娥 → 嫦娥』 into (avoided_form, original_form).

        Phrase-level rules are what make taboo detection safe: a single-char
        substitution (元<-玄) would otherwise fire on every 元 in a text.
        """
        pairs: list[tuple[str, str]] = []
        example = str(row.get("example") or "")
        for match in re.finditer(r"([^\s；;，,（）()]+)\s*(?:→|->)\s*([^\s；;，,（）()]+)", example):
            left, right = match.group(1), match.group(2)
            # 形如 "恒山 → 常山"：左为本字组，右为讳改组
            pairs.append((right, left))
        for match in re.finditer(r"[「『]?([^\s』」；;，,]+)[』」]?\s*作\s*[「『]?([^\s』」；;，,]+)", example):
            pairs.append((match.group(1), match.group(2)))   # 「世民」作「代宗」式描述
        seen, out = set(), []
        for pair in pairs:
            if pair in seen or pair[0] == pair[1]:
                continue
            seen.add(pair)
            out.append(pair)
        return out

    def detect_taboo(self, text: str, *, avoider: Optional[str] = None, dynasty: Optional[str] = None,
                     allow_single_char_restore: bool = False, **kw) -> list[Candidate]:
        """避讳 candidates. Restoring an avoided form is only proposed at phrase level
        unless the caller explicitly opts into single-char restoration (which floods)."""
        out: list[Candidate] = []
        all_rows = [row for info in self.taboo_map.values() for row in info["rows"]]
        for row in all_rows:
            if avoider and avoider not in str(row.get("avoider", "")):
                continue
            if dynasty and dynasty not in str(row.get("dynasty", "")):
                continue
            char = (row.get("taboo_char") or "").strip()
            substitution = str(row.get("substitution") or "").split("／")[0].split("？")[0].strip()
            conf = float(row.get("confidence", 0.2))
            base_warnings = []
            if row.get("requires_expert_review") or row.get("no_auto_accept"):
                base_warnings.append("EXPERT_REVIEW_REQUIRED: 该讳例未经史料逐条核校，禁止自动接受")
                conf = min(conf, 0.35)
            evidence = {"taboo_row": row, "verification_status": row.get("verification_status"),
                        "requires_expert_review": bool(row.get("requires_expert_review")),
                        "source_of_truth": row.get("source"), "method": row.get("method")}
            # (a) phrase-level restoration: 端月 -> 正月, 常山 -> 恒山, 神武门 -> 玄武门
            for avoided, original in self._taboo_phrases(row):
                for span in self._spans(text, avoided):
                    out.append(self._candidate(
                        avoided, original, NormalizationChangeType.TABOO_CHARACTER,
                        rule_id=f"TABOO_RESTORE:{row.get('id')}@{self.rule_version}", confidence=conf,
                        evidence={**evidence, "direction": "讳改词还原本字", "phrase_pair": [avoided, original]},
                        span=span, warnings=list(base_warnings), **kw))
            # (b) single-char evidence that the text *avoids* the taboo char at all
            if char and len(char) == 1:
                for span in self._spans(text, char):
                    out.append(self._candidate(
                        char, substitution if len(substitution) == 1 else "(缺笔/空字，不可表达)",
                        NormalizationChangeType.TABOO_CHARACTER,
                        rule_id=f"TABOO_PRESENT:{row.get('id')}@{self.rule_version}",
                        confidence=max(0.05, conf - 0.1),
                        evidence={**evidence, "direction": "文本出现当避之字（是否讳改须按时代判定）"},
                        span=span, warnings=list(base_warnings) +
                        ["缺笔/空字之讳在文本层不可表达，只能提示"], **kw))
            # (c) opt-in single-char restoration, deliberately low confidence
            if allow_single_char_restore and substitution and len(substitution) == 1 and len(char) == 1:
                for span in self._spans(text, substitution):
                    out.append(self._candidate(
                        substitution, char, NormalizationChangeType.TABOO_CHARACTER,
                        rule_id=f"TABOO_RESTORE_SINGLE:{row.get('id')}@{self.rule_version}",
                        confidence=max(0.05, conf * 0.5),
                        evidence={**evidence, "direction": "单字还原（高风险）"},
                        span=span, warnings=list(base_warnings) +
                        ["SINGLE_CHAR_RESTORE_NEEDS_CONTEXT: 单字还原极易误判，默认关闭"], **kw))
        return out

    def detect_tongjia(self, text: str, **kw) -> list[Candidate]:
        out = []
        for current, old, note in _TONGJIA_GROUPS:
            for span in self._spans(text, old):
                out.append(self._candidate(
                    old, current, NormalizationChangeType.OTHER,
                    rule_id=f"TONGJIA:{old}->{current}@{self.rule_version}", confidence=0.2,
                    evidence={"kind": "通假/古今字", "note": note,
                              "verification_status": "UNVERIFIED_CANDIDATE",
                              "why_other": "NormalizationChangeType 无 TONGJIA 值（locked enum 不可加值），"
                                           "故归 OTHER 并在 evidence.kind 标注"},
                    span=span, warnings=["TONGJIA_READING_UNVERIFIED: 通假判定须专业核校，禁止自动接受"], **kw))
        return out

    def detect_ocr_corrections(self, ocr_text: str, *, reference_text: Optional[str] = None,
                               span_confidence: Optional[dict[str, float]] = None, **kw) -> list[Candidate]:
        """Compare an OCR layer against scan truth / a transcription of the SAME version.

        Without a reference, only internal signals are used: low-confidence spans plus
        形近字 confusion — and those stay CANDIDATE (confidence <= 0.4), because an
        unreferenced guess is not evidence.
        """
        out: list[Candidate] = []
        if reference_text is not None:
            if len(reference_text) != len(ocr_text):
                # position-wise comparison needs alignment; do a conservative LCS-free
                # walk only for equal-length strings and otherwise flag spans by window
                for cand in self._diff_by_window(ocr_text, reference_text, **kw):
                    out.append(cand)
                return out
            for i, (a, b) in enumerate(zip(reference_text, ocr_text)):
                if a == b:
                    continue
                likely = a in OCR_CONFUSION_PAIRS.get(b, []) or b in OCR_CONFUSION_PAIRS.get(a, [])
                evidence = {"comparison": "scan_truth vs ocr_layer of the same source version",
                            "reference_char": a, "ocr_char": b,
                            "shape_confusion_pair": likely,
                            "classification": VariantType.OCR_ERROR_CANDIDATE,
                            "why_not_textual_variant": "差异来自 OCR 层与同一版本的扫描真值，"
                                                       "不是两个原始版本之间的异文（docs/34 硬规则）"}
                out.append(self._candidate(
                    b, a, NormalizationChangeType.OCR_CORRECTION,
                    rule_id=f"OCR_DIFF@{self.rule_version}",
                    confidence=0.85 if likely else 0.6,
                    evidence=evidence, span={"start": i, "end": i + 1},
                    warnings=[] if likely else ["SHAPE_CONFUSION_UNLISTED: 非形近表内差异，"
                                                "仍可能是真实异体/讹字，须人工判定"], **kw))
            return out
        conf_map = span_confidence or {}
        for wrong, alts in OCR_CONFUSION_PAIRS.items():
            for alt in alts:
                for span in self._spans(ocr_text, alt):
                    given = float(conf_map.get(alt, 0.35))
                    out.append(self._candidate(
                        alt, wrong, NormalizationChangeType.OCR_CORRECTION,
                        rule_id=f"OCR_SHAPE_{alt}->{wrong}@{self.rule_version}",
                        confidence=min(0.4, given),
                        evidence={"signal": "形近字候选，无比对真值",
                                  "ocr_confidence_given": given,
                                  "classification": VariantType.OCR_ERROR_CANDIDATE,
                                  "not_evidence": True},
                        span=span,
                        warnings=["NO_REFERENCE_TEXT: 无扫描真值，仅候选不可接受"], **kw))
        return out

    def _diff_by_window(self, ocr_text: str, reference_text: str, **kw) -> list[Candidate]:
        """Unequal-length comparison: align on the longest common prefix/suffix and
        report the differing middle as ONE candidate pair (never a per-char guess)."""
        pre = 0
        while pre < min(len(ocr_text), len(reference_text)) and ocr_text[pre] == reference_text[pre]:
            pre += 1
        suf = 0
        while suf < min(len(ocr_text), len(reference_text)) - pre and \
                ocr_text[len(ocr_text) - 1 - suf] == reference_text[len(reference_text) - 1 - suf]:
            suf += 1
        mid_ref = reference_text[pre:len(reference_text) - suf]
        mid_ocr = ocr_text[pre:len(ocr_text) - suf]
        if not mid_ref and not mid_ocr:
            return []
        return [self._candidate(
            mid_ocr or "(空)", mid_ref or "(空)", NormalizationChangeType.OCR_CORRECTION,
            rule_id=f"OCR_DIFF_WINDOW@{self.rule_version}", confidence=0.55,
            evidence={"comparison": "same-version scan truth vs ocr layer (length differs)",
                      "aligned_prefix_len": pre, "aligned_suffix_len": suf,
                      "classification": VariantType.OCR_ERROR_CANDIDATE,
                      "why_not_textual_variant": "同一版本之 OCR 与真值差异，非版本异文"},
            span={"start": pre, "end": len(ocr_text) - suf},
            warnings=["SPAN_NOT_CHAR_LEVEL: 长度不等，只能整段提出候选"], **kw)]

    def restore_punctuation(self, text: str, **kw) -> list[Candidate]:
        out = []
        for i, ch in enumerate(text):
            if ch in SENTENCE_FINAL_PARTICLES:
                nxt = text[i + 1] if i + 1 < len(text) else ""
                if nxt and nxt not in "。，、；：！？.!?;:" and i + 1 < len(text):
                    out.append(self._candidate(
                        ch, ch + "。", NormalizationChangeType.PUNCTUATION,
                        rule_id=f"PUNCT_AFTER_PARTICLE_{ch}@{self.rule_version}", confidence=0.3,
                        evidence={"rule": "句末助词后提议加句号（derived，非原文所有）",
                                  "next_char": nxt},
                        span={"start": i, "end": i + 1},
                        warnings=["PUNCTUATION_IS_DERIVED: 古籍原文无标点，不得回写原层"], **kw))
        return out

    def segment_sentences(self, text: str, **kw) -> list[Candidate]:
        """Sentence segmentation candidates (TOKENIZATION). Existing punctuation wins."""
        out = []
        parts = re.split(r"([。！？；])", text)
        if len(parts) > 1:
            pos, idx = 0, 0
            for piece in parts:
                if not piece:
                    continue
                if piece in "。！？；":
                    pos += len(piece)
                    continue
                out.append(self._candidate(
                    piece, piece.strip(), NormalizationChangeType.TOKENIZATION,
                    rule_id=f"SEGMENT_BY_PUNCT@{self.rule_version}", confidence=0.8,
                    evidence={"rule": "按既有句读切分", "index": idx},
                    span={"start": pos, "end": pos + len(piece)}, **kw))
                pos += len(piece)
                idx += 1
            return out
        # unpunctuated classical text: propose cuts after sentence-final particles only
        pos, idx = 0, 0
        buf = ""
        for i, ch in enumerate(text):
            buf += ch
            if ch in SENTENCE_FINAL_PARTICLES and (i + 1 >= len(text) or text[i + 1] not in SENTENCE_FINAL_PARTICLES):
                out.append(self._candidate(buf, buf, NormalizationChangeType.TOKENIZATION,
                                          rule_id=f"SEGMENT_BY_PARTICLE@{self.rule_version}", confidence=0.25,
                                          evidence={"rule": "无标点文本：依句末助词提议断句（低置信）",
                                                    "index": idx},
                                          span={"start": pos, "end": i + 1},
                                          warnings=["SEGMENTATION_CANDIDATE_ONLY: 断句为推论，不可回写原文"], **kw))
                pos, buf, idx = i + 1, "", idx + 1
        if buf:
            out.append(self._candidate(buf, buf, NormalizationChangeType.TOKENIZATION,
                                       rule_id=f"SEGMENT_TAIL@{self.rule_version}", confidence=0.25,
                                       evidence={"rule": "残段", "index": idx},
                                       span={"start": pos, "end": pos + len(buf)}, **kw))
        return out

    def normalize_person_names(self, text: str, *, alias_map: Optional[dict[str, str]] = None,
                               session=None, **kw) -> list[Candidate]:
        """Person-name normalization from a caller-supplied alias map or the Alias table.

        No built-in person gazetteer is shipped: inventing one would be fabrication, so
        without evidence the engine returns nothing and the caller records a SourceGap.
        """
        out = []
        mapping = dict(alias_map or {})
        if session is not None:
            from hcis.domain.models import Alias
            for row in session.query(Alias).filter(Alias.alias_type.in_(["PERSON", "NAME", "字", "號", "谥"])).all():
                entity = session.get(__import__("hcis.domain.models", fromlist=["Entity"]).Entity, row.entity_id)
                if entity is not None:
                    mapping.setdefault(row.label, entity.canonical_label)
        for surface, canonical in mapping.items():
            for span in self._spans(text, surface):
                if surface == canonical:
                    continue
                out.append(self._candidate(
                    surface, canonical, NormalizationChangeType.PERSON_NAME_NORMALIZATION,
                    rule_id=f"PERSON_ALIAS:{surface}@{self.rule_version}", confidence=0.6,
                    evidence={"alias_map_source": "caller_supplied_or_aliases_table",
                              "same_name_two_persons_risk": "同姓名两人必须由实体消解裁决，规范化只提候选",
                              "not_entity_merge": True},
                    span=span,
                    warnings=["NORMALIZATION_IS_NOT_ENTITY_MERGE: 归名不等于归并实体（docs/14 对抗项 1）"], **kw))
        return out

    def normalize_place_names(self, text: str, *, as_of_year: Optional[int] = None, **kw) -> list[Candidate]:
        out = []
        for alias, rows in self.place_map.items():
            for span in self._spans(text, alias):
                for row in rows:
                    start = row.get("valid_time_start")
                    end = row.get("valid_time_end")
                    in_scope = True
                    if as_of_year is not None and start and end:
                        in_scope = int(start) <= as_of_year <= int(end)
                    if not in_scope:
                        continue
                    canonical = row.get("canonical") or ""
                    warnings = []
                    if canonical.startswith("（") or "非政区" in canonical or "泛称" in str(row.get("note", "")):
                        warnings.append("NOT_AN_ADMINISTRATIVE_UNIT: 叙述性泛称，规范化不得将其实体化")
                    if row.get("note"):
                        warnings.append(str(row["note"]))
                    conf = float(row.get("confidence", 0.4))
                    if as_of_year is None and start and end:
                        conf = max(0.1, conf - 0.15)
                        warnings.append("TIME_UNSPECIFIED: 同名异域/称谓随时代变，未给年代则下调置信")
                    out.append(self._candidate(
                        alias, canonical, NormalizationChangeType.PLACE_NAME_NORMALIZATION,
                        rule_id=f"PLACE_ALIAS:{alias}@{self.rule_version}", confidence=conf,
                        evidence={"place_row": row, "verification_status": self.places_doc["_meta"]["verification_status"],
                                  "source_of_truth": self.places_doc["_meta"]["honesty_note"]},
                        span=span, warnings=warnings, **kw))
        return out

    def normalize_numbers(self, text: str, **kw) -> list[Candidate]:
        out = []
        from hcis.services.calendar_engine import chinese_numeral_to_int
        for match in re.finditer(r"[〇零一二三四五六七八九十百千万萬亿億壹贰叁肆伍陆柒捌玖拾佰仟]{2,}", text):
            token = match.group(0)
            value = chinese_numeral_to_int(token)
            if value is None:
                continue
            out.append(self._candidate(
                token, str(value), NormalizationChangeType.NUMBER_CORRECTION,
                rule_id=f"NUMERAL_DIGITIZE:{token}@{self.rule_version}", confidence=0.75,
                evidence={"rule": "汉字数字->阿拉伯数字（推导，不覆盖原文）", "parsed_value": value},
                span={"start": match.start(), "end": match.end()},
                warnings=["DIGITIZATION_IS_DERIVED: 原文数字写法必须保留"], **kw))
        return out

    def correct_sexagenary(self, text: str, **kw) -> list[Candidate]:
        """干支 writing errors: 已巳/巳巳 -> 己巳, and illegal pairs like 甲丑.

        Illegal pairs are never repaired automatically: the engine proposes the two
        nearest legal names and lets a human decide (docs/34 SEXAGENARY_CORRECTION).
        """
        from hcis.services.calendar_engine import CYCLE60, STEMS, BRANCHES
        out = []
        pattern = re.compile(r"([甲乙丙丁戊己庚辛壬癸巳已])([子丑寅卯辰巳午未申酉戌亥])")
        for match in pattern.finditer(text):
            token = match.group(0)
            if token in CYCLE60:
                continue
            stem, branch = match.group(1), match.group(2)
            fixes: list[tuple[str, str]] = []
            if stem in ("已", "巳"):
                # 己/已/巳 形近是干支最常见的讹写；只在能落回合法干支时才提候选
                for guess in ("己", "已", "巳"):
                    target = guess + branch
                    if target in CYCLE60 and target != token:
                        fixes.append((target, f"{stem}({branch}位) 形近致误，候选 {target}"))
            if not fixes and stem in STEMS and branch in BRANCHES and (STEMS.index(stem) % 2) != \
                    (BRANCHES.index(branch) % 2):
                same_stem = [n for n in CYCLE60 if n[0] == stem]
                same_branch = [n for n in CYCLE60 if n[1] == branch]
                for cand in (same_stem[:1] + same_branch[:1]):
                    fixes.append((cand, f"干支不合法：{stem} 与 {branch} 奇偶不配，"
                                       f"只能提出同干/同支候选 {cand} 供人工判定"))
            for target, why in fixes:
                out.append(self._candidate(
                    token, target, NormalizationChangeType.SEXAGENARY_CORRECTION,
                    rule_id=f"SEXAGENARY_FIX:{token}->{target}@{self.rule_version}", confidence=0.4,
                    evidence={"reason": why, "cycle60_sha256": sha256_of(CYCLE60),
                              "illegal_pair": token not in CYCLE60},
                    span={"start": match.start(), "end": match.end()},
                    warnings=["SEXAGENARY_REPAIR_NOT_AUTO_ACCEPTED: 干支校正必须人工确认"], **kw))
        return out

    # ------------------------------------------------------------------ #
    # aggregate pass
    # ------------------------------------------------------------------ #
    def normalize(self, text: str, *, source_layer_id: Optional[str] = None,
                  source_location_id: Optional[str] = None, language: Optional[str] = None,
                  extract_ocr: bool = False, as_of_year: Optional[int] = None,
                  person_alias_map: Optional[dict] = None, extraction_run_id: Optional[str] = None,
                  include: Optional[Iterable[str]] = None) -> dict:
        """Full philology pass. Returns candidates + a derived proposed text.

        ``text`` is never modified: ``proposed_text`` is a NEW string assembled only from
        accepted-candidate-able substitutions, and ``original_sha256`` proves the input
        is untouched.
        """
        original_sha = self.snapshot(text)
        scope = set(include) if include else None
        common = {"source_layer_id": source_layer_id, "source_location_id": source_location_id,
                  "extraction_run_id": extraction_run_id}
        steps = {
            "VARIANT_CHARACTER": lambda: self.detect_variant_characters(text, **common),
            "TRADITIONAL_SIMPLIFIED": lambda: self.detect_traditional_simplified(text, **common),
            "TABOO_CHARACTER": lambda: self.detect_taboo(text, **common),
            "OTHER": lambda: self.detect_tongjia(text, **common),
            "PUNCTUATION": lambda: self.restore_punctuation(text, **common),
            "TOKENIZATION": lambda: self.segment_sentences(text, **common),
            "PERSON_NAME_NORMALIZATION": lambda: self.normalize_person_names(text, alias_map=person_alias_map, **common),
            "PLACE_NAME_NORMALIZATION": lambda: self.normalize_place_names(text, as_of_year=as_of_year, **common),
            "NUMBER_CORRECTION": lambda: self.normalize_numbers(text, **common),
            "SEXAGENARY_CORRECTION": lambda: self.correct_sexagenary(text, **common),
        }
        candidates: list[Candidate] = []
        for name, fn in steps.items():
            if scope and name not in scope:
                continue
            try:
                candidates.extend(fn())
            except Exception as exc:  # a broken detector must not lose the original
                candidates.append(self._candidate(
                    text[:80], "", NormalizationChangeType.OTHER,
                    rule_id=f"DETECTOR_FAILED:{name}@{self.rule_version}", confidence=0.0,
                    evidence={"error": str(exc), "detector": name}, status="UNKNOWN", **common))
        if extract_ocr:
            candidates.extend(self.detect_ocr_corrections(text, **common))
        proposed = _apply_non_overlapping(text, candidates)
        return {
            "original_text": text,
            "original_sha256": original_sha,
            "original_immutable": True,
            "proposed_text": proposed,
            "proposed_is_derived": True,
            "language": language,
            "candidates": [c.as_dict() for c in candidates],
            "counts_by_change_type": _tally(candidates),
            "engine": {"name": ENGINE_NAME, "rule_version": self.rule_version, **build_versions()},
            "data_load_warnings": self.load_warnings,
        }

    # ------------------------------------------------------------------ #
    # OCR error vs genuine textual variant (docs/34 hard rule)
    # ------------------------------------------------------------------ #
    def classify_divergence(self, *, text_a: str, text_b: str, provenance_a: dict, provenance_b: dict,
                            context: Optional[dict] = None) -> dict:
        """Decide between OCR_ERROR_CANDIDATE and GENUINE_TEXTUAL_VARIANT from provenance.

        The decision never looks at how different the two strings are: only at whether
        each side is an original-bearing witness of the *same* or of *different* source
        versions. That is what keeps an OCR misscanning out of TextualVariant.
        """
        def kind_of(p: dict) -> str:
            raw = str(p.get("kind") or p.get("layer_type") or "").upper()
            if raw in ORIGINAL_BEARING_KINDS:
                return "ORIGINAL_BEARING"
            if raw in DERIVED_KINDS:
                return "DERIVED"
            return "UNKNOWN_PROVENANCE"

        ka, kb = kind_of(provenance_a), kind_of(provenance_b)
        v_a, v_b = provenance_a.get("source_version_id"), provenance_b.get("source_version_id")
        same_version = bool(v_a and v_b and v_a == v_b)
        different_versions = bool(v_a and v_b and v_a != v_b)
        base = {
            "text_a": text_a, "text_b": text_b,
            "provenance_a": {**provenance_a, "resolved": ka},
            "provenance_b": {**provenance_b, "resolved": kb},
            "same_source_version": same_version, "different_source_versions": different_versions,
            "original_immutable": True,
        }
        # case 1: a derived (OCR) reading vs the scan truth / transcription of the SAME version
        if "DERIVED" in (ka, kb) and "ORIGINAL_BEARING" in (ka, kb) and (same_version or not (v_a and v_b)):
            if same_version or (v_a is None or v_b is None):
                base.update({
                    "classification": VariantType.OCR_ERROR_CANDIDATE,
                    "becomes_textual_variant": False,
                    "reason": "一侧为派生层（OCR/模型输出），另一侧为同一原始版本的真值：差异属于识别错误候选，"
                              "依 docs/34 不得立 TextualVariant",
                    "confidence": 0.85 if same_version else 0.55,
                    "next_action": "产出 OCR_CORRECTION 候选并交人工复核；不得写入 textual_variants",
                })
                return base
        # case 2: two original-bearing witnesses of DIFFERENT source versions
        if ka == "ORIGINAL_BEARING" and kb == "ORIGINAL_BEARING" and different_versions:
            base.update({
                "classification": VariantType.GENUINE_TEXTUAL_VARIANT,
                "becomes_textual_variant": True,
                "reason": "两侧均为原始承继层（不同 source_version 的扫描/抄本），差异是真实的文本异文",
                "confidence": 0.8,
                "next_action": "可写入 TextualVariant（variant_group_id 由异文位置决定）",
                "variant_group_id": sha256_of({"a": text_a, "b": text_b,
                                               "versions": sorted([v_a, v_b])})[:32],
            })
            return base
        # case 3: both derived -> not evidence of anything
        if ka == "DERIVED" and kb == "DERIVED":
            base.update({"classification": VariantType.UNKNOWN, "becomes_textual_variant": False,
                         "reason": "两侧皆为派生层（如两个 OCR 引擎），不可立异文；需原始版本真值",
                         "confidence": 0.0, "next_action": "REQUIRE_ORIGINAL_WITNESS"})
            return base
        # case 4: same version, both original bearing -> transcription divergence
        if ka == "ORIGINAL_BEARING" and kb == "ORIGINAL_BEARING" and same_version:
            base.update({"classification": VariantType.TRANSCRIPTION_DIVERGENCE,
                         "becomes_textual_variant": False,
                         "reason": "同一 source_version 的两份转录不一致：属转录分歧，不是版本异文",
                         "confidence": 0.5, "next_action": "REVIEW_TRANSCRIPTION"})
            return base
        base.update({"classification": VariantType.UNKNOWN, "becomes_textual_variant": False,
                     "reason": "PROVENANCE_INSUFFICIENT: 无法判定两侧是否原始版本 -> 不立异文，"
                               "也不可当作 OCR 结论", "confidence": 0.0,
                     "next_action": "REQUIRE_PROVENANCE"})
        return base

    def variants_from_genuine_divergences(self, verdicts: Iterable[dict], *,
                                         source_location_id: Optional[str] = None) -> list[dict]:
        """Emit TextualVariant rows ONLY for GENUINE_TEXTUAL_VARIANT verdicts."""
        rows = []
        for verdict in verdicts:
            if verdict.get("classification") != VariantType.GENUINE_TEXTUAL_VARIANT:
                continue
            group = verdict.get("variant_group_id") or sha256_of(verdict)[:32]
            for side in ("a", "b"):
                rows.append({
                    "id": str(uuid.uuid4()), "variant_group_id": group,
                    "source_location_id": source_location_id or verdict.get(f"source_location_id_{side}"),
                    "variant_text": verdict[f"text_{side}"],
                    "variant_type": VariantType.GENUINE_TEXTUAL_VARIANT,
                    "confidence": float(verdict.get("confidence", 0.0)),
                    "_provenance": {f"source_{side}": verdict[f"provenance_{side}"]},
                })
        return rows

    # ------------------------------------------------------------------ #
    # persistence
    # ------------------------------------------------------------------ #
    def persist(self, session, result: dict, *, extraction_run_id: Optional[str] = None,
                actor: str = "PHILOLOGY_ENGINE") -> dict:
        """Write candidates as rows + an audit event. Never touches the source layer."""
        from hcis.domain.models import AuditEvent
        from hcis.domain.models_ext import TextNormalizationCandidate

        ids = []
        for cand in result.get("candidates", []):
            row = TextNormalizationCandidate(
                id=cand["id"], source_layer_id=cand.get("source_layer_id"),
                source_location_id=cand.get("source_location_id"),
                original_text=cand["original_text"], normalized_text=cand["normalized_text"],
                change_type=cand["change_type"], rule_id=cand.get("rule_id"),
                rule_version=cand.get("rule_version"), model_profile_id=cand.get("model_profile_id"),
                confidence=float(cand.get("confidence", 0.0)),
                evidence_json={"evidence": cand.get("evidence"), "warnings": cand.get("warnings"),
                               "span": cand.get("span"), "derived": cand.get("derived", True),
                               "original_sha256": result.get("original_sha256")},
                status=cand.get("status", "CANDIDATE"),
                extraction_run_id=extraction_run_id or cand.get("extraction_run_id"))
            session.add(row)
            ids.append(row.id)
        session.add(AuditEvent(id=str(uuid.uuid4()), event_type="PHILOLOGY_NORMALIZATION", actor=actor,
                               object_ref=result.get("source_layer_id"),
                               details_json={"original_sha256": result.get("original_sha256"),
                                             "candidate_count": len(ids),
                                             "original_immutable": True,
                                             "counts_by_change_type": result.get("counts_by_change_type")}))
        session.flush()
        return {"candidate_ids": ids, "original_sha256": result.get("original_sha256")}

    def coverage(self) -> dict:
        return {"variant_pairs": len(self.variant_map), "trad_simp_pairs": len(self.ts_map),
                "taboo_chars": len(self.taboo_map),
                "taboo_pre_ming": len(self.taboo_doc.get("pre_ming_general", [])),
                "taboo_ming": len(self.taboo_doc.get("ming_specific", [])),
                "place_aliases": len(self.place_map), "tongjia_groups": len(_TONGJIA_GROUPS),
                "ocr_confusion_chars": len(OCR_CONFUSION_PAIRS),
                "auto_accept_forbidden": sorted({r.get("id") for r in
                                                 self.taboo_doc.get("ming_specific", [])
                                                 if r.get("no_auto_accept")}),
                "load_warnings": self.load_warnings,
                "rule_version": self.rule_version,
                "dataset_hashes": {k: sha256_of(v) for k, v in
                                   {"variant_characters": self.variants_doc,
                                    "traditional_simplified": self.tradsimp_doc,
                                    "taboo": self.taboo_doc, "places": self.places_doc}.items()}}


def _tally(candidates: list[Candidate]) -> dict:
    out: dict[str, int] = {}
    for c in candidates:
        out[c.change_type] = out.get(c.change_type, 0) + 1
    return out


# Punctuation / segmentation / OCR candidates are never folded into the proposed text:
# they add or re-cut material (or are unreferenced guesses) instead of substituting a
# confirmed glyph for a confirmed glyph. Low-confidence or expert-review-flagged
# candidates (taboo, 通假, ambiguous reversals) are excluded too: a derived proposal may
# only ever carry substitutions the shipped data supports confidently.
NEVER_APPLIED = {NormalizationChangeType.PUNCTUATION, NormalizationChangeType.TOKENIZATION,
                 NormalizationChangeType.OCR_CORRECTION}
APPLY_MIN_CONFIDENCE = 0.6


def _apply_non_overlapping(text: str, candidates: list[Candidate]) -> str:
    """Assemble a *derived* proposal string from equal-length, non-overlapping
    substitutions. The input is never mutated; the original layer stays separate."""
    usable = [c for c in candidates
              if c.span
              and c.change_type not in NEVER_APPLIED
              and c.confidence >= APPLY_MIN_CONFIDENCE
              and not c.warnings
              and len(c.original_text) == (c.span["end"] - c.span["start"])
              and len(c.normalized_text) == len(c.original_text)
              and text[c.span["start"]:c.span["end"]] == c.original_text]
    usable.sort(key=lambda c: c.span["start"])
    out, cursor = [], 0
    for cand in usable:
        start, end = cand.span["start"], cand.span["end"]
        if start < cursor:
            continue                      # overlapping proposals are dropped, not merged
        out.append(text[cursor:start])
        out.append(cand.normalized_text)
        cursor = end
    out.append(text[cursor:])
    return "".join(out)


__all__ = ["PhilologyEngine", "Candidate", "RULE_VERSION", "OCR_CONFUSION_PAIRS"]
