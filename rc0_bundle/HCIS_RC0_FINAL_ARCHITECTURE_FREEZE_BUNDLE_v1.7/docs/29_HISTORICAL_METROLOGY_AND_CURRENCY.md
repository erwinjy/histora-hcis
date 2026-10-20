# Historical Metrology / Currency Engine

## Goal
历史单位不可按固定现代换算表粗暴转换。

## HistoricalQuantity
- original_value
- original_unit
- time
- place
- source_location
- quantity_type
- definition
- normalized_value_min
- normalized_value_expected
- normalized_value_max
- normalized_unit
- conversion_rule_id
- confidence
- uncertainty

## HistoricalUnit
- unit_name
- quantity_type
- valid_time
- valid_place
- official_or_practical
- definition
- evidence_refs

## ConversionRule
- from_unit
- to_unit
- valid_time
- valid_place
- formula/range
- evidence
- uncertainty
- version

## Currency
Currency exchange is itself historical data.
Examples:
- silver tael
- copper cash
- gold
- paper money

Do not assume fixed silver/copper ratio.

## Hard Rule
Original value/unit is immutable.
Normalized values are derived estimates only.
