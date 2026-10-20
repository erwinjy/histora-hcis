"""Source criticism assessment.

Authenticity is never inferred from a title that sounds authoritative, and
transmission/survival bias must be recorded as epistemic metadata rather than
used to rewrite what the source says (docs/06, Gate G5).
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from hcis.core.enums_ext import AuthenticityStatus, IndependenceStatus, RelationStatus
from hcis.domain.models import (SourceCriticismProfile, SourceLocation, SourceRelation,
                                SourceVersion)
from hcis.services.epistemics import EpistemicService
from hcis.services.genealogy import GenealogyService

TRANSMISSION_MARKERS = ["轉寫", "轉写", "傳抄", "传抄", "影印", "景寫", "摹本", "補闕", "补阙",
                        "缺頁", "缺页", "殘", "残", "闕文", "阙文"]
EDITION_MARKERS = ["點校本", "点校本", "整理本", "校勘記", "校勘记", "影印本", "刻本", "抄本", "稿本"]
BIAS_VOCABULARY = {
    "elite_writing_bias": ["士大夫", "官僚", "進士", "进士", "紳士", "绅士", "儒"],
    "state_archive_bias": ["實錄", "实录", "會典", "会典", "奏疏", "題本", "题本", "官方"],
    "gender_silence": ["婦", "妇", "女", "貞", "贞", "妾", "尼"],
    "class_silence": ["流民", "饑民", "饥民", "灶戶", "灶户", "軍戶", "军户", "丐", "盜", "盗"],
    "archival_destruction": ["兵燁", "毀", "毁", "散佚", "亡佚", "殘缺"],
}
CENSORSHIP_MARKERS = ["避諱", "避讳", "刪", "删", "改削", "忌"]


class CriticismService:
    def __init__(self, db: Session):
        self.db = db
        self.epistemic = EpistemicService(db)

    def assess(self, source_version_id: str) -> dict:
        version = self.db.get(SourceVersion, source_version_id)
        if version is None:
            raise KeyError(source_version_id)
        text = self._text(source_version_id)
        metadata = version.metadata_json or {}
        authenticity = self._authenticity(version, metadata)
        contemporaneity = self._contemporaneity(text, metadata)
        directness = self._directness(text, metadata)
        biases = self._biases(text)
        transmission = self._transmission(text, metadata, version)
        censorship = self._censorship(text)
        survival = self._survival(text, metadata)
        independence = self._independence(source_version_id)
        confidence = round(min(0.9, 0.15 + 0.15 * sum(
            1 for value in (contemporaneity, directness, transmission, survival) if value) +
            (0.2 if authenticity != AuthenticityStatus.UNKNOWN.value else 0.0)), 3)
        profile = self.epistemic.profile_version(
            source_version_id,
            engine_hints={"authenticity_status": authenticity, "independence_status": independence,
                          "contemporaneity": contemporaneity, "directness": directness,
                          "known_biases": biases, "transmission_notes": transmission,
                          "survival_bias_notes": survival, "assessment_confidence": confidence})
        return {"profile_id": profile["profile_id"], "authenticity_status": authenticity,
                "independence_status": independence, "contemporaneity": contemporaneity,
                "directness": directness, "known_biases": biases, "transmission": transmission,
                "survival_bias": survival, "censorship": censorship, "confidence": confidence,
                "character_count": len(text)}

    def _text(self, source_version_id: str) -> str:
        from hcis.domain.models import Segment
        rows = self.db.scalars(select(Segment.content).join(
            SourceLocation, SourceLocation.id == Segment.source_location_id).where(
            SourceLocation.source_version_id == source_version_id)).all()
        return "\n".join(rows)

    @staticmethod
    def _authenticity(version: SourceVersion, metadata: dict) -> str:
        declared = str(metadata.get("source_authenticity_status") or metadata.get(
            "metadata", {}).get("source_authenticity_status") or "").upper()
        if declared in {a.value for a in AuthenticityStatus} and declared != AuthenticityStatus.UNKNOWN.value:
            return declared
        # Nothing here decides AUTHENTIC from a title: without evidence the
        # status stays UNKNOWN, which is a legitimate RC0 result.
        return AuthenticityStatus.UNKNOWN.value

    @staticmethod
    def _contemporaneity(text: str, metadata: dict) -> str | None:
        declared = metadata.get("contemporaneity") or metadata.get("metadata", {}).get("contemporaneity")
        if declared:
            return str(declared)
        mentions = [token for token in ["崇禎", "崇祯", "天啟", "天启", "萬曆", "万历", "弘光", "隆武"]
                    if token in text]
        if not mentions:
            return None
        latest = max(mentions, key=lambda m: ["萬曆", "万历", "天啟", "天启", "崇禎", "崇祯",
                                             "弘光", "隆武"].index(m))
        return (f"references {latest}; contemporaneity of the writing itself is unverified "
                f"against a dated witness")

    @staticmethod
    def _directness(text: str, metadata: dict) -> str | None:
        if metadata.get("directness"):
            return str(metadata["directness"])
        if any(marker in text for marker in ["親見", "亲见", "目擊", "目击", "余在", "予在"]):
            return "EYEWITNESS_CANDIDATE"
        if any(marker in text for marker in ["據", "据", "聞", "闻", "出《", "引《"]):
            return "DERIVED_CANDIDATE"
        return None

    @staticmethod
    def _biases(text: str) -> list[dict]:
        found = []
        for bias, tokens in BIAS_VOCABULARY.items():
            hits = sum(text.count(token) for token in tokens)
            if hits:
                found.append({"bias": bias, "observed_terms": hits,
                              "note": "vocabulary frequency is a hint, not a measurement of silence"})
        found.append({"bias": "unassessed_dimensions",
                      "note": "gender and non-elite silence cannot be detected from presence alone; "
                              "absence of a group in a source is not proof the group was absent"})
        return found

    @staticmethod
    def _transmission(text: str, metadata: dict, version: SourceVersion) -> str | None:
        notes = [marker for marker in TRANSMISSION_MARKERS if marker in text]
        editions = [marker for marker in EDITION_MARKERS if marker in (version.edition or "")
                    or marker in str(metadata.get("edition", ""))]
        if notes or editions:
            return (f"transmission markers {notes[:4]}; edition evidence {editions[:2]}; "
                    f"copy-chain fidelity unquantified")
        return None

    @staticmethod
    def _censorship(text: str) -> list[str]:
        return [marker for marker in CENSORSHIP_MARKERS if marker in text][:6]

    @staticmethod
    def _survival(text: str, metadata: dict) -> str | None:
        if metadata.get("survival_bias_notes"):
            return str(metadata["survival_bias_notes"])
        damaged = [marker for marker in ["殘", "残", "缺", "佚", "燼"] if marker in text]
        return (f"survival indicators {damaged[:3]}; what did not survive is unobservable"
                if damaged else None)

    def _independence(self, source_version_id: str) -> str:
        relations = self.db.scalars(select(SourceRelation).where(
            (SourceRelation.from_source_version_id == source_version_id) |
            (SourceRelation.to_source_version_id == source_version_id))).all()
        if not relations:
            return IndependenceStatus.UNKNOWN.value
        dependent = [r for r in relations if r.relation_type in (
            "COPIES", "DERIVES_FROM", "EDITS", "ABRIDGES", "REPRINTS", "POSSIBLY_DEPENDS_ON")]
        if dependent and all(r.status == RelationStatus.VERIFIED.value for r in dependent):
            return IndependenceStatus.DEPENDENT.value
        return IndependenceStatus.PARTIALLY_INDEPENDENT.value
