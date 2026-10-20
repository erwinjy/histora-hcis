# Historical Text / Philology Engine

## Goal
古籍文本规范化必须可追溯，不得偷偷改原文。

## TextNormalizationCandidate
- source_layer_id
- original_text
- normalized_text
- change_type
- rule
- model
- confidence
- evidence
- status

## change_type
- TRADITIONAL_SIMPLIFIED
- VARIANT_CHARACTER
- TABOO_CHARACTER
- OCR_CORRECTION
- PUNCTUATION
- TOKENIZATION
- PERSON_NAME_NORMALIZATION
- PLACE_NAME_NORMALIZATION
- NUMBER_CORRECTION
- SEXAGENARY_CORRECTION
- OTHER

## Layers
Original Image
→ OCR/Transcription
→ Normalization Candidate
→ Accepted Normalized Text

## Rule
Original image/text never changes.

OCR correction must not become TextualVariant unless original source versions actually differ.

## Classical Chinese
Support:
- punctuation restoration
- sentence segmentation
- named-entity boundary candidates
- idiom/archaic term notes

All are derived.
