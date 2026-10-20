# HCIS Source Acquisition Engine — Source of Truth

## 1. Goal

HCIS 不应只分析用户手工下载的材料。

系统必须能够从：
- 图书馆
- 博物馆
- 档案馆
- 大学
- 研究机构
- 官方开放数据平台

自动发现与采集与当前研究对象相关的历史材料。

流程：

```text
Research Question / Source Gap
↓
Query Planner
↓
Official Source Registry
↓
Search Connectors
↓
Result Normalization
↓
Rights / Access Policy
↓
Dedup / Relevance Ranking
↓
Download or Discovery-only
↓
Immutable Source Vault
↓
Existing HCIS Analysis Pipeline
```

## 2. Acquisition Modes

### AUTO_DOWNLOAD
仅在以下条件成立：
- 公开可访问；
- 站点/API 明确提供下载或开放媒体；
- rights/license/access policy 允许；
- 未触发 robots/ToS/速率限制；
- 文件类型受支持。

### METADATA_AND_LINK
仅保存：
- metadata
- institutional landing page
- persistent identifier
- rights
- access condition

不自动下载媒体。

### DISCOVERY_ONLY
用于：
- 需要登录
- 机构订阅
- 不明确是否允许批量抓取
- 明确禁止自动化下载
- 仅网页阅览
- CAPTCHA / access control

禁止绕过：
- 登录
- paywall
- CAPTCHA
- token restrictions
- rate limit
- robots policy
- access controls

## 3. Connector Protocols

优先级：

1. Official REST/JSON API
2. IIIF Presentation/Image API
3. OAI-PMH
4. SRU/SRW
5. SPARQL / Linked Open Data
6. Official bulk datasets
7. RSS/Atom
8. Sitemap
9. Permitted HTML discovery

不得默认用 headless browser 爬整站。

## 4. Official Source Registry

每个 Source Provider：
- provider_id
- institution
- country/region
- connector_type
- base_endpoint
- search capability
- media capability
- auth requirement
- rate limit
- rights policy URL
- default acquisition mode
- supported languages
- source categories
- last_verified_at
- connector_version
- status

## 5. Search Query Planner

输入可来自：
- 人物
- 事件
- 地名
- 时段
- 制度
- 技术
- 文献名称
- 未解决 Claim
- Source Gap

自动产生多语言/异名查询：

例：
`袁崇焕`
→ 袁崇焕 / 袁元素 / 袁督师
→ Yuan Chonghuan
→ relevant historical title variants

Query expansion 必须保存：
- original query
- expanded query
- expansion rule/model
- language
- reason

## 6. Result Normalization

统一 `AcquisitionCandidate`：

- provider_id
- institutional_collection
- title
- creator
- date
- description
- subjects
- language
- identifier
- persistent_identifier
- landing_url
- media_url
- metadata_url
- rights
- license
- access_condition
- format
- file_size optional
- relevance score
- duplicate status
- retrieval_method

## 7. Provenance

下载成功后 SourceVersion 必须记录：
- provider
- institutional collection
- source URL
- persistent identifier
- downloaded_at
- rights/license
- retrieval method
- connector version
- original metadata snapshot
- SHA-256

“来自官方机构网站”只是 provenance，不意味着其内容自动成为 Fact。

## 8. Deduplication

分层去重：
1. persistent identifier / ARK / DOI / catalog id
2. canonical URL
3. SHA-256
4. bibliographic fingerprint
5. perceptual hash for images
6. title/creator/date similarity

不同 edition/version 不得错误合并。
相同作品不同版本 → Source + multiple SourceVersions / related Sources.

## 9. Rights & License Gate

每个 candidate 必须产生：

- rights_status
- license
- download_allowed
- analysis_allowed
- redistribution_allowed
- attribution_required
- policy_source
- policy_checked_at

若不确定：
`RIGHTS_UNKNOWN`

默认：
- 允许发现/保存 metadata/link
- 禁止自动批量下载

个人非商业使用不等于自动拥有批量下载权。

## 10. Rate Limiting

每 provider 独立：
- requests_per_second
- requests_per_minute
- concurrency
- retry-after
- exponential backoff

429 / 503 尊重服务端要求。

## 11. Acquisition Queue

Job state：
- DISCOVERING
- CANDIDATE
- RIGHTS_CHECK
- QUEUED_DOWNLOAD
- DOWNLOADING
- IMPORTING
- READY
- DISCOVERY_ONLY
- BLOCKED_RIGHTS
- BLOCKED_AUTH
- FAILED

## 12. Source Gap Search

HCIS 可以从当前知识库自动发现缺口：

例：
- 某事件只有一份来源
- 某人物身份 DISPUTED
- 某年份人口 observation 缺失
- 某 Claim 缺独立来源

生成 AcquisitionTask：
- what evidence is missing
- target time/place/person/event
- preferred source class
- candidate institutions
- query plan

不得为了“补足证据”只搜索支持当前结论的材料。
必须同时搜索：
- confirming
- contradicting
- independent
来源。

## 13. Source Watch Hook

未来可以监控机构新增公开资料：
- 新数字化馆藏
- 新开放数据
- 新目录记录

RC0 可保留 hook，不要求后台持续运行。

## 14. User Controls

Source Acquisition 页面：
- Search official sources
- providers filter
- time/place/type filter
- Auto-download allowed only
- Discovery-only results
- Download selected
- Import metadata only
- acquisition history
- rights/license view

## 15. Privacy

用户的私人 Source 内容不得被自动发送给外部搜索机构。

Query Planner 若使用 Source 派生关键词：
- LOCAL_ONLY source → 本地生成 query
- 只向外发送最小必要搜索词
- 不发送原始段落，除非用户政策允许

## 16. Auditability

任何自动下载必须能回答：
- 为什么搜索它
- 从哪找到
- 哪个 connector
- 什么 rights
- 为什么允许下载
- 下载时的 URL/identifier
- 文件 hash
