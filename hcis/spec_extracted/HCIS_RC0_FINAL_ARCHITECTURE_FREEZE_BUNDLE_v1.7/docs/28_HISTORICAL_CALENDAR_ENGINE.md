# Historical Calendar Engine

## Goal
保留历史原始时间表达，并生成可追溯的现代时间映射。

## HistoricalDate
- original_expression
- calendar_system
- reign_title
- reign_year
- lunar_month
- leap_month
- lunar_day
- sexagenary_day
- approximate_expression
- normalized_start
- normalized_end
- conversion_rule_id
- conversion_version
- confidence
- source_location

## Supported Concepts
- Chinese reign years
- lunar dates
- sexagenary cycle
- leap months
- Gregorian
- Julian
- approximate dates: 初、旬、冬、是岁等

## Rule
Never overwrite original date with normalized date.

Any conversion must record:
- rule/version
- assumptions
- uncertainty

## Timeline
Timeline must display original expression + normalized interval.
