"""Derived-layer text preprocessing for acquired digital transcriptions.

Real digital editions arrive wrapped in editorial markup (Wikisource templates,
transclusion stubs, category tags, link syntax). Cleaning belongs in a derived
NORMALIZED_TEXT layer with recorded normalization candidates; the acquired bytes
in the vault are never rewritten.
"""
from __future__ import annotations

import re

from sqlalchemy.orm import Session

from hcis.core.enums_ext import CandidateStatus, NormalizationChangeType, TextLayerType
from hcis.core.ids import det_id
from hcis.domain.models import SourceLocation, TextLayer
from hcis.domain.models_ext import RuleVersion, TextNormalizationCandidate

WIKITEXT_RULE_VERSION = "wikitext-clean-1"

TEMPLATE_RE = re.compile(r"\{\{[^{}]*?\}\}", re.IGNORECASE | re.DOTALL)
NESTED_TEMPLATE_RE = re.compile(r"\{\{([^{}]*?)\}\}", re.IGNORECASE | re.DOTALL)
HTML_TAG_RE = re.compile(r"</?(?:div|span|p|br|small|big|center|gallery|includeonly|noinclude)[^>]*>",
                         re.IGNORECASE)
CATEGORY_RE = re.compile(r"\[\[[Cc]ategory:[^\]]*\]\]")
IMAGE_RE = re.compile(r"\[\[[Ii]mage?:[^\]]*\]\]|\[\[[Ff]ile:[^\]]*\]\]")
LINK_RE = re.compile(r"\[\[(?:[^\]|]*\|)?([^\]|#]*)(?:#[^\]|]*)?(?:\|([^\]]*))?\]\]")
COMMENT_RE = re.compile(r"<!--.*?-->", re.DOTALL)
REF_RE = re.compile(r"<ref[^>]*>.*?</ref>|<ref[^/>]*/>", re.DOTALL | re.IGNORECASE)
Hiero_RE = re.compile(r"\{\{lang\|[^}]*\}\}")


def strip_wikitext(text: str) -> str:
    """Return reading text with markup removed but original characters kept.

    Traditional/Simplified forms, taboo-name forms and variant characters are
    left exactly as the source has them; philological normalisation is a separate
    layer with its own evidence.
    """
    if not text:
        return ""
    out = COMMENT_RE.sub("", text)
    out = REF_RE.sub("", out)
    out = Hiero_RE.sub("", out)
    for _ in range(6):                       # templates can nest
        stripped = NESTED_TEMPLATE_RE.sub("", out)
        if stripped == out:
            break
        out = stripped
    out = TEMPLATE_RE.sub("", out)
    out = CATEGORY_RE.sub("", out)
    out = IMAGE_RE.sub("", out)
    out = HTML_TAG_RE.sub(" ", out)
    out = LINK_RE.sub(lambda m: (m.group(2) or m.group(1) or ""), out)
    out = re.sub(r"'''?+", "", out)
    out = out.replace("——", "—").replace("－", "")
    lines = [line.strip() for line in out.splitlines()]
    kept = [line for line in lines if line and not line.startswith(("#redirect", "|", "=="))]
    cleaned = "\n".join(kept)
    return re.sub(r"\n{3,}", "\n\n", cleaned).strip()


def markup_changed(original: str, cleaned: str) -> bool:
    return (original or "") != (cleaned or "")


class WikitextService:
    def __init__(self, db: Session):
        self.db = db

    def ensure_rule_version(self) -> RuleVersion:
        row_id = det_id("rule-version", "wikitext", "clean", WIKITEXT_RULE_VERSION)
        if self.db.get(RuleVersion, row_id) is None:
            self.db.add(RuleVersion(id=row_id, kind="text_preprocessor", name="wikitext-clean",
                                    version=WIKITEXT_RULE_VERSION,
                                    content_sha256=det_id("sha", __doc__ or ""),
                                    notes="removes MediaWiki markup; never alters source characters"))
            self.db.commit()
        return self.db.get(RuleVersion, row_id)

    def normalize_layer(self, layer_id: str) -> dict:
        """Create a NORMALIZED_TEXT layer derived from an acquired markup layer."""
        from hcis.services.structure import StructureService
        source_layer = self.db.get(TextLayer, layer_id)
        if source_layer is None:
            raise KeyError(layer_id)
        location = self.db.get(SourceLocation, source_layer.source_location_id)
        cleaned = strip_wikitext(source_layer.content or "")
        self.ensure_rule_version()
        result = {"layer_id": layer_id, "normalized_layer_id": None, "changed": False}
        if not markup_changed(source_layer.content or "", cleaned):
            return result
        structure = StructureService(self.db)
        made = structure.add_text_layer(location.source_version_id, cleaned,
                                        TextLayerType.NORMALIZED_TEXT.value,
                                        source_layer.language or "lzh",
                                        page=location.page, block_id=location.block_id,
                                        char_start=0, char_end=len(cleaned),
                                        parent_layer_id=layer_id,
                                        generated_by=f"wikitext-clean@{WIKITEXT_RULE_VERSION}",
                                        confidence=0.95,
                                        locator_extra={"preprocess_rule": WIKITEXT_RULE_VERSION,
                                                       "original_chars": len(source_layer.content or ""),
                                                       "normalized_chars": len(cleaned)})
        candidate_id = det_id("norm", layer_id, NormalizationChangeType.TOKENIZATION.value,
                              made["layer_id"])
        if self.db.get(TextNormalizationCandidate, candidate_id) is None:
            self.db.add(TextNormalizationCandidate(
                id=candidate_id, source_layer_id=layer_id, source_location_id=location.id,
                original_text=(source_layer.content or "")[:400], normalized_text=cleaned[:400],
                change_type=NormalizationChangeType.TOKENIZATION.value,
                rule_id=WIKITEXT_RULE_VERSION, rule_version=WIKITEXT_RULE_VERSION,
                confidence=0.95,
                evidence_json={"reason": "acquired digital edition carries MediaWiki markup",
                               "chars_removed": len(source_layer.content or "") - len(cleaned)},
                status=CandidateStatus.ACCEPTED.value))
            self.db.commit()
        segmented = structure.segment_version(location.source_version_id, made["layer_id"], cleaned,
                                              source_layer.language or "lzh")
        result.update({"normalized_layer_id": made["layer_id"], "changed": True,
                       "segments": segmented["total"]})
        return result

    def annotate_version(self, source_version_id: str) -> dict:
        from hcis.services.philology import PhilologyService    # optional collaborator
        result = PhilologyService(self.db).annotate_version(source_version_id)
        return result
