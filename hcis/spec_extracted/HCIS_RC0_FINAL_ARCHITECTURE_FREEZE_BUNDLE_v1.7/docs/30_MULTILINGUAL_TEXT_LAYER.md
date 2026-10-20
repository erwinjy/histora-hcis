# Multilingual Text Layer

## Goal
同一 SourceLocation 可以拥有多个派生文本层。

## TextLayer types
- ORIGINAL_IMAGE
- TRANSCRIPTION
- OCR
- NORMALIZED_TEXT
- TRANSLATION
- MODERN_LANGUAGE_EXPLANATION

## Each TextLayer
- layer_id
- source_location
- layer_type
- language
- script
- parent_layer_id
- generated_by
- model/translator
- version
- confidence
- created_at

## Languages
Architecture must support:
- Classical Chinese
- Modern Chinese
- Manchu
- Korean/Hanmun
- Japanese
- Portuguese
- Spanish
- Latin
- English
- other extensible languages

## Claim Provenance
Claim must record which text layer it was extracted from.

If extracted from translation:
- preserve link to original text layer
- display translation provenance
- do not treat translation as original evidence

## Translation
Translation is derivative and recomputable.
