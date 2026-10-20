# Future Schema Hooks — V2/V3/V4 Compatibility

RC0 不要求实现这些推理引擎，但数据库迁移与 stable-ID 设计必须预留。

## WorldState
key:
- time interval
- location
- group
- dimension
- variable/value/range
- evidence refs
- uncertainty

## InformationSet
某 Actor 在时间 T：
- known
- unknown
- false/rumored
- source/channel
- delay
- confidence

## Belief
- actor
- proposition
- belief strength
- valid time
- evidence

## Decision
- actor
- available alternatives
- chosen action
- constraints
- incentives
- information_set_id

## CausalRelation
- cause
- effect
- causal_type
- lag
- mechanism
- assumptions
- confidence
- counterevidence

## FeedbackLoop
多个 CausalRelation 的 loop。

## Shock
- type
- time/space
- magnitude
- propagation

## Scenario
反事实/模拟分支入口。

## Compatibility Rule

RC0 现有对象必须：
- stable IDs
- time intervals
- place refs
- evidence refs
- uncertainty
使未来这些对象可以引用，而非必须重建全部历史数据。

## HistoricalMemory
用于跨几十年/几百年的分层时间记忆：
- EVENT
- ANNUAL
- PERIOD
- LONG_CYCLE
必须带 evidence、uncertainty、dependency refs，不得只是自由文本摘要。

## AlternativeExplanation
允许保存竞争解释而不是强制合并为单一故事。
