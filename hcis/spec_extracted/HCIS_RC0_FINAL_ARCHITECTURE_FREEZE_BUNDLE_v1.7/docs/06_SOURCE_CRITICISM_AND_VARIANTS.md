# Source Criticism, Genealogy & Textual Variants

## 1. 目标

避免：

> “三本书都这么说” = 三个独立证据

实际上三本可能来自同一上游来源。

## 2. Source Genealogy

系统应自动提出 SourceRelation candidates，依据：
- 明确引用
- 高重合文本
- 相同罕见错误
- 编者说明
- 时间先后
- 引用链

不得仅凭相似度直接确证抄袭。

状态：
- VERIFIED
- PROBABLE
- POSSIBLE
- DISPUTED
- UNKNOWN

## 3. Independence

Evidence Aggregator 必须计算：
- raw source count
- independent source cluster count

不得只显示“支持来源数量”。

## 4. Textual Variants

同一文本不同版本应：
- 保留各版原文；
- 对齐 locus；
- 创建 VariantGroup；
- 不覆盖；
- 标记可能 OCR error / editorial change / genuine variant。

## 5. OCR vs Variant

OCR 文本是派生数据。

如果：
- scan 中为“三万”
- OCR 为“五万”

这是 `OCR_ERROR_CANDIDATE`，不是古籍异文。

若两个原始版本影像分别是“三万”“五万”，才可进入 textual variant。

## 6. Authenticity

SourceCriticismProfile 至少允许：
- AUTHENTIC
- PROBABLY_AUTHENTIC
- DISPUTED
- FORGERY_SUSPECTED
- UNKNOWN

系统不能因为“标题像经典史料”而自动 AUTHENTIC。

## 7. Survival Bias

系统必须允许记录：
- elite-writing bias
- state-archive bias
- geographic survival bias
- gender/class silence
- archival destruction

这属于 epistemic metadata，不直接改写历史事实。
