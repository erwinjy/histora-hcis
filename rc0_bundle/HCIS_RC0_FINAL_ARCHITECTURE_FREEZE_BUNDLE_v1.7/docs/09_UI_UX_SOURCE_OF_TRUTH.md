# UI/UX Source of Truth — Evidence First

## 核心设计

首页保持极简。

任何核心历史对象必须在 **1–2 次点击内回到原始证据**。

禁止“图谱很漂亮，但找不到原文”。

## 左侧导航

1. 首页
2. 史料库
3. 数据集
4. 处理任务
5. 人物与实体
6. 事件
7. Claims & Evidence
8. 冲突与异文
9. 时间线
10. 图谱
11. 搜索 / 研究
12. 审计
13. 设置

## 首页

- Drag & Drop
- 当前处理
- 搜索框
- 少量系统状态
- 不放复杂仪表盘

## Source Reader

必须：
- 原始影像/页
- OCR/parsed text
- side-by-side 可选
- SourceVersion
- edition
- SHA256
- SourceCriticism status
- variants
- claims from current locus

## Dataset Reader

- sheet selector
- raw table
- parsed schema
- Observation count
- unresolved time/place/unit
- 点击 Observation 回单元格

## Entity Page

必须：
- canonical entity
- aliases
- mentions
- unresolved candidates
- timeline
- related events
- claims
- evidence
- source count
- independent source cluster count
- merge/split audit

## Event Page

- time range
- places
- actors
- claims
- supporting/contradicting evidence
- unresolved issues
- variants/conflicts

## Claim Page

顶部先显示：

> 这是“某来源的主张”，不是自动认定的历史事实。

显示：
- exact source
- exact source location
- quote/snippet
- epistemic status
- support/contradiction
- related FactCandidate

## FactCandidate Page

显示：
- reconstruction status
- supporting evidence
- contradicting evidence
- independent source clusters
- last recalculated
- method/version

## Conflict & Variant

必须并排展示不同来源/版本。
禁止默认隐藏少数意见。

## Graph

Graph 是派生视图。
每条 edge 点开必须能查看 evidence。

## Settings → Storage

必须显示：
- workspace_id
- DB path/size
- Vault path/size
- Derived
- Cache
- free space
- verify / backup / move

## Settings → Models

必须提供 Model Control Center：
- Providers
- Local Models
- API Models
- Routing
- Usage
- Budget/Privacy

Ollama 模型自动发现。
不同任务可以绑定不同模型。

## Source Acquisition

Navigation:
- 官方资料搜索
- 候选资料
- 下载队列
- Discovery-only
- 来源机构
- 许可证/rights
- 采集历史

每个候选必须显示：
机构、馆藏、时间、类型、rights、下载状态、为什么推荐。

## Research Workspace
- Research Questions
- Hypotheses
- Evidence Coverage
- Source Gaps
- Research Runs
- Run Comparison

## Calendar / Metrology display
Historical values always show original form first, normalized estimate second.

## Text Layers
Reader allows switching:
Original / OCR / Normalized / Translation.
