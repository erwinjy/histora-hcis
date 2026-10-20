# Core Data Model

## Source
逻辑来源。

## SourceVersion
具体扫描/刻本/点校/数字版本。

必须包含：
- id
- source_id
- sha256
- immutable_path
- filename
- mime
- edition
- language
- source_type
- license
- metadata_json
- created_at

## SourceLocation
统一定位：
- source_version_id
- page
- image_region
- block_id
- paragraph_id
- char_start/end
- sheet
- table
- row
- column
- cell
- quote_hash

## SourceRelation
来源血缘/传播边：
- CITES
- COPIES
- DERIVES_FROM
- TRANSLATES
- EDITS
- ABRIDGES
- REPRINTS
- POSSIBLY_DEPENDS_ON

必须：
- valid time
- evidence
- confidence
- status

## SourceCriticismProfile
- authenticity_status
- contemporaneity
- author_role
- directness
- independence_status
- transmission_quality
- known_biases
- survival_bias_notes
- censorship_or_editing_notes
- assessment_confidence

## TextualVariant / VariantGroup
- source_location(s)
- normalized locus
- variant text/value
- variant_type
- suspected_ocr_error
- suspected_editorial_change
- confidence
- evidence

## Segment
原文解析块：
- title/body/note/quote/table/etc
- layout
- SourceLocation

## Entity
类型：
PERSON / PLACE / ORGANIZATION / INSTITUTION / TECHNOLOGY / CONCEPT / RESOURCE / OTHER

## EntityMention
每次原文出现。

## Alias
异名/字/号/官称/异体/旧称。

## EventCandidate
- time interval
- locations
- participants
- event type
- confidence
- status

## Claim
定义：

> 某个 SourceVersion 在某 SourceLocation 声称某件事。

必须：
- subject
- predicate
- object/value
- qualifiers
- epistemic_status
- certainty
- SourceLocation
- extractor version

epistemic_status:
- ASSERTED
- REPORTED
- RUMORED
- INFERRED
- DENIED
- UNCERTAIN

## Evidence
- SUPPORTS
- CONTRADICTS
- CONTEXTUALIZES
- INDIRECT

Evidence 必须能指：
- Claim
- Observation
- Source
- SourceRelation

## FactCandidate
独立于 Claim。
必须：
- status
- confidence
- supporting evidence
- contradicting evidence
- reconstruction method
- last recalculated

status:
VERIFIED / PROBABLE / DISPUTED / POSSIBLE / UNSUPPORTED / UNKNOWN

## ConflictGroup
同一问题互斥/不同值/不同日期/不同身份的 Claim/Observation。

## Observation
完整结构：

- variable
- original_value
- parsed_value
- value_min/max
- unit_original
- unit_normalized
- definition
- time_start/end
- place_ref
- group_ref
- observation_type
- DIRECT / PROXY / ADMINISTRATIVE / ESTIMATE
- coverage
- spatial_resolution
- temporal_resolution
- measurement_uncertainty
- source_location
- method
- confidence

## ProxyInterpretation
将 proxy 解释成潜在历史变量时：
- proxy_observation_id
- target_variable
- interpretation_method
- assumptions
- confidence
- uncertainty
不得把 Proxy 自动改写成直接观测。

## Relation
所有关系必须支持：
- time
- place
- evidence
- confidence
- status

## MissingnessState
- ABSENT
- UNKNOWN
- NOT_RECORDED
- LOST_SOURCE
- UNOBSERVABLE
- PARTIALLY_OBSERVED

缺失不能自动等同于 ABSENT。

## Job
queued/running/succeeded/failed/cancelled/degraded/blocked_external

## AuditEvent
ingest/merge/split/relink/recalc/path-change/schema/model/parser/source-correction。

## DependencyEdge
derived object -> upstream object。

## WorkspaceIdentity
workspace_id + storage roots + schema version。

## MERGE
不删除原实体；canonical mapping + evidence + relink + audit + stale/recalc。

## SPLIT
建立新实体，按 mention/evidence 分配；不能复制全部旧关系；无法判定内容为 UNKNOWN。
