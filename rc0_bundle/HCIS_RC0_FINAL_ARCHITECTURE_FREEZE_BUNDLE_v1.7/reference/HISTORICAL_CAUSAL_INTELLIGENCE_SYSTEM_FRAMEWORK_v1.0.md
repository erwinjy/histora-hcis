# HCIS — Historical Causal Intelligence System
## MASTER FRAMEWORK v1.0
### 历史因果智能系统总纲 / Source of Truth

**PROJECT:** HCIS — Historical Causal Intelligence System  
**DOCUMENT:** Master Framework / 总体框架文件  
**VERSION:** 1.0  
**STATUS:** BASELINE / SOURCE OF TRUTH  
**LANGUAGE:** Chinese (Primary)  
**PURPOSE:** 作为后续架构、数据模型、Agent、开发、测试、审计、版本演进的最高约束文件。  

---

# 0. 文档权威性（Document Authority）

本文件定义 HCIS 的不可偏离目标、认识论、历史世界模型、核心数据边界、因果推理规则、反事实纪律、版本演进路线及架构治理原则。

任何后续实现——包括但不限于：

- Qwen / Codex / Claude / GPT / Gemini 等 Agent 实施方案
- 数据库设计
- RAG / 检索系统
- 知识图谱
- OCR / 文档解析
- 历史实体识别
- 历史研究 Agent
- 因果推理 Agent
- 历史模拟系统
- UI / 客户端
- API / 服务端
- 数据迁移
- 模型替换
- 自动审计

如与本文件冲突，应默认判定为：

> **ARCHITECTURE_DRIFT = FAIL**

除非经过显式、版本化、可审计的 Framework Revision 正式批准。

本文件不是“产品介绍”，而是 HCIS 的长期 **Source of Truth**。

---

# 1. 系统使命（Mission）

HCIS 不是普通历史知识库、百科、RAG、问答机器人或历史小说生成器。

HCIS 的目标是：

> **从原始历史材料出发，自动构建一个可追溯、可验证、可持续修正、可多源交叉佐证、可解释因果关系，并最终能够形成 Historical World Model 的历史因果智能系统。**

其最终目标不是仅回答：

> “发生了什么？”

而是逐步回答：

> “我们凭什么知道它发生了？”  
> “当时的人知道什么、误以为什么？”  
> “为什么会发生？”  
> “结构性压力、个人决策、偶然事件分别起了多大作用？”  
> “世界不同层级如何相互影响？”  
> “哪些因素是关键敏感节点？”  
> “如果某一变量改变，哪些结果可能变化，哪些趋势仍然难以改变？”

---

# 2. 用户与系统责任边界

## 2.1 用户唯一核心职责

用户原则上只负责：

> **提供原始历史材料。**

材料包括但不限于：

- PDF
- TXT
- EPUB
- DOCX
- 图片
- 扫描古籍
- 古地图
- 碑刻
- 奏疏
- 实录
- 地方志
- 宗谱
- 户籍
- 税册
- 军籍
- 财政数据
- 粮价数据
- 气象/古气候数据
- 考古报告
- 人口数据
- Excel / CSV
- GIS 数据
- 天文数据
- 论文
- 图像
- 表格
- 数据集
- 数据库导出
- 其他可以反映历史状态的资料

## 2.2 系统必须自动承担

用户不应被要求长期承担以下知识工程工作：

- 手工分类史料
- 手工填写作者与年代
- 手工拆卷、拆章
- 手工维护人物
- 手工识别人名异称
- 手工判断同名人物
- 手工整理事件
- 手工打大量标签
- 手工建立人物关系
- 手工建立时间线
- 手工建立因果关系
- 手工维护证据链
- 手工判断史料冲突
- 手工维护知识图谱

这些均属于系统职责。

系统应自动完成：

```text
Raw Sources
→ Document Understanding
→ Historical Entity Resolution
→ Claim Extraction
→ Evidence Construction
→ Observation / Proxy Interpretation
→ Fact Reconstruction
→ Relationship Modeling
→ World State Reconstruction
→ Causal Analysis
→ Historical World Model
```

---

# 3. 不可妥协的最高原则

## 3.1 Evidence First

所有重要历史结论必须能够回溯至证据。

标准链路：

```text
Conclusion
→ Fact / Interpretation
→ Claim
→ Evidence
→ Source
→ Exact Location in Source
```

禁止：

- 只有 AI 总结，没有证据位置
- AI 常识直接写入事实层
- 训练数据印象覆盖用户史料
- “听起来合理”自动升级成事实

---

## 3.2 Uncertainty First

系统必须允许：

- VERIFIED
- PROBABLE
- DISPUTED
- POSSIBLE
- UNSUPPORTED
- UNKNOWN

“不知道”是合法输出。

系统不得为了“回答完整”而虚构确定性。

---

## 3.3 Observation ≠ Interpretation

必须严格区分：

```text
原始史料
↓
史料主张 Claim
↓
Observation
↓
Fact Judgment
↓
Interpretation
↓
Causal Judgment
↓
Behavioral / Psychological Explanation
↓
Counterfactual
```

层级越向下，不确定性原则上越高。

---

## 3.4 Source Independence Matters

证据数量不等于独立证据数量。

若：

```text
Source A
↓ copied by
Source B
↓ quoted by
Source C
```

则不能计算为三个独立来源。

---

## 3.5 Contemporary Meaning First

历史概念必须优先按当时时代语境解释。

禁止用现代词义、现代国家概念、现代伦理结构直接覆盖历史语义。

---

## 3.6 Absence of Evidence ≠ Evidence of Absence

以下必须区分：

- 没有发生
- 未被记录
- 记录已失传
- 记录未保存
- 当事群体缺乏书写能力
- 材料被销毁
- 当前尚未发现资料

---

## 3.7 Simulation Must Be Calibrated

历史模拟和反事实不能只靠语言模型生成叙事。

必须经过：

- 历史回测
- 已知事件预测测试
- 隐藏史料测试
- 敏感性测试
- 不确定性传播
- 分叉距离控制

---

# 4. HCIS 的七个历史世界

系统不是一个平面知识图谱，而是七个互相关联的历史世界。

## 4.1 Source World — 史料世界

描述“我们拥有什么材料”。

包括：

- 原始文献
- 版本
- 抄本
- 刊本
- 翻译本
- 点校本
- 扫描件
- 数字化本
- OCR 本
- 数据集
- 图像
- 表格
- 地图
- 器物记录

---

## 4.2 Observation World — 观测世界

历史真实世界无法直接被今天观察。

我们拥有的是各种历史“传感器”留下的 Observation。

例如真实人口无法直接观察，但可以通过：

- 户籍
- 税册
- 宗谱
- 墓葬
- 城市规模
- 粮食消费
- 田亩
- 军籍

进行估计。

---

## 4.3 Objective World — 客观历史世界

系统对过去客观状态的最佳重建，包括：

- 人
- 组织
- 地点
- 事件
- 资源
- 人口
- 经济
- 气候
- 军事
- 技术
- 疾病
- 制度
- 世界状态

注意：

> Objective World 仍然是“基于证据重建的估计”，而不是绝对真理。

---

## 4.4 Subjective World — 主观认知世界

历史人物做决策时依赖的不是今天已知的真实世界，而是他们当时感知到的世界。

必须记录：

- Known Information
- Unknown Information
- False Information
- Rumor
- Belief
- Information Delay
- Confidence
- Fear
- Trust
- Expectations

---

## 4.5 Social World — 社会互动世界

包括：

- 人际关系
- 家庭
- 宗族
- 官僚
- 军队
- 市场
- 商帮
- 公司
- 宗教组织
- 学术共同体
- 阶层
- 社会网络
- 国际网络

---

## 4.6 Causal World — 因果世界

包括：

- 因果机制
- 反馈回路
- 路径依赖
- 阈值
- 滞后
- 脆弱性
- 韧性
- 冲击传播
- 涌现
- 结构压力
- 人类能动性
- 偶然性

---

## 4.7 Counterfactual World — 反事实世界

处理“如果没有发生 X，会怎样”。

必须遵守严格纪律，禁止无限自由叙事。

---

# 5. Historical Evidence Universe — 历史多源证据宇宙

HCIS 不把传统文字史料视为唯一核心。

所有能够观测历史世界状态的数据均是一等证据源。

## 5.1 Narrative Evidence

- 正史
- 实录
- 起居注
- 奏疏
- 日记
- 私人笔记
- 游记
- 文集
- 地方志
- 外交文书

## 5.2 Administrative Evidence

- 户籍
- 黄册
- 鱼鳞图册
- 税册
- 军籍
- 司法档案
- 官员档案
- 仓储记录
- 土地登记

## 5.3 Economic Evidence

- 粮价
- 工资
- 地价
- 房价
- 盐价
- 银价
- 铜钱价格
- 贸易量
- 税收
- 关税
- 信贷
- 利率

## 5.4 Demographic Evidence

- 户数
- 口数
- 出生
- 死亡
- 婚姻
- 年龄结构
- 性别结构
- 迁徙
- 宗谱

## 5.5 Archaeological Evidence

- 遗址
- 墓葬
- 器物
- 钱币
- 武器
- 陶瓷
- 城市层
- 火灾层
- 战争破坏层

## 5.6 Environmental Evidence

- 树轮
- 冰芯
- 石笋
- 湖芯
- 孢粉
- 冰川
- 物候
- 河湖水位
- 洪水记录
- 干旱记录

## 5.7 Biological Evidence

- 人骨
- 动物骨
- 古 DNA
- 病原体 DNA
- 营养指标
- 创伤

## 5.8 Astronomical / Physical Evidence

- 日食
- 月食
- 彗星
- 超新星
- 地震
- 火山
- 陨石

## 5.9 Multimodal Evidence

- 古地图
- 碑刻
- 印章
- 钱币图像
- 绘画
- 手稿
- 账本
- 照片
- 表格
- 版式结构

---

# 6. Source Criticism — 史料批判系统

## 6.1 Authenticity

系统必须评估：

- 真伪
- 伪书
- 伪文书
- 后世改写
- 政治性伪造

## 6.2 Transmission

记录：

```text
Original
→ Manuscript
→ Edition
→ Reprint
→ Modern Collation
→ OCR
```

## 6.3 Source Genealogy

识别来源之间：

- 引用
- 抄录
- 转述
- 同源
- 派生

## 6.4 Textual Variants

必须保存：

- 异文
- 脱字
- 衍字
- 校勘
- OCR 疑误
- 不同版本差异

## 6.5 Archival Survival Bias

系统必须明确建模：

> 今天幸存下来的资料不是过去社会所有声音的随机样本。

---

# 7. Claim / Evidence / Fact 三层分离

## 7.1 Claim

任何史料内容首先只表示：

> “该来源声称 X。”

而不是：

> “X 是事实。”

## 7.2 Evidence

Claim 可以成为某个历史判断的：

- supporting evidence
- contradicting evidence
- contextual evidence
- indirect evidence

## 7.3 Fact Candidate

只有经过：

- 多源比对
- 来源独立性
- 版本分析
- 时间距离
- 作者位置
- 偏差评估
- 外部证据
- 反证检查

之后，才可以升级为 Historical Fact Candidate。

---

# 8. Missingness Model — 历史缺失模型

必须支持：

```text
ABSENT
UNKNOWN
NOT_RECORDED
LOST_SOURCE
UNOBSERVABLE
PARTIALLY_OBSERVED
```

禁止把缺失值自动填补成事实。

---

# 9. Historical Semantic Layer

概念必须具有时间与空间属性。

例如：

```text
“中国”
“天下”
“百姓”
“士”
“党”
“军”
“夷”
```

不同时间含义不同。

结构应支持：

```text
Concept
+ Time
+ Place
+ Social Context
+ Source Context
```

---

# 10. Historical Entity Resolution

系统自动处理：

- 名
- 字
- 号
- 官称
- 爵位
- 籍贯称
- 尊称
- 贬称
- 同名异人
- 异名同人

必须支持：

```text
MERGE
SPLIT
RELINK
RECALCULATE
```

任何实体修正后，依赖关系必须可重算。

---

# 11. 历史时间模型

系统必须同时保存：

- 原始纪年
- 年号
- 干支
- 阴历/月相
- 公历映射
- 模糊时间
- 时间区间
- 时间可信度

禁止只保存转换后的现代日期。

---

# 12. Historical GIS

所有地点均为：

```text
Place(t)
```

而非永久静态坐标。

需要支持：

- 历史地名
- 现代映射
- 行政区划变化
- 国界变化
- 河道变化
- 海岸线变化
- 城市范围变化
- 道路
- 航线
- 驿站

---

# 13. HCIS 十二个一级世界维度

## 13.1 Population

- 人口
- 家庭
- 年龄
- 性别
- 生育
- 死亡
- 迁徙
- 劳动力
- 城市化

## 13.2 Environment

- 气候
- 水文
- 生态
- 灾害
- 疾病
- 营养
- 环境承载力

## 13.3 Resources

- 土地
- 粮食
- 水
- 木材
- 燃料
- 金属
- 马匹
- 原材料

## 13.4 Technology

科技史为一级核心驱动维度，不得降级为普通 Domain Module。

包括：

- 科学知识
- 技术原理
- 发明
- 工程
- 冶金
- 农业技术
- 军事技术
- 航海
- 医疗
- 印刷
- 通信
- 制造
- 标准化

## 13.5 Infrastructure

- 道路
- 运河
- 港口
- 桥梁
- 水利
- 仓储
- 城市
- 驿站
- 通信基础设施

## 13.6 Economy

- 生产
- 市场
- 贸易
- 货币
- 金融
- 信贷
- 利率
- 价格
- 工资
- 全球供应链

## 13.7 Distribution

- 土地分配
- 财富
- 收入
- 税负
- 阶层
- 权力
- 教育机会
- 资源集中度
- 不平等

## 13.8 Institutions

- 法律
- 产权
- 税制
- 官制
- 土地制度
- 军制
- 科举
- 正式制度
- 非正式制度

## 13.9 Organizations

- 国家
- 官僚机构
- 军队
- 企业
- 商帮
- 宗族
- 村社
- 宗教组织
- 学术共同体
- 政治集团

## 13.10 Information

- 信息
- 教育
- 识字
- 出版
- 知识传播
- 媒体
- 谣言
- 宣传
- 情报
- 认知

## 13.11 Culture & Legitimacy

- 宗教
- 思想
- 礼法
- 价值观
- 荣誉
- 耻辱
- 身份
- 政权合法性
- 集体认同

## 13.12 Security

- 战争
- 军队
- 治安
- 军事技术
- 后勤
- 士气
- 国际竞争
- 边疆安全

---

# 14. Technology & Knowledge System

技术必须按完整生命周期建模：

```text
Discovery / Invention
↓
Transmission
↓
Adoption
↓
Adaptation
↓
Scaling
↓
Standardization
↓
Institutional Integration
↓
Historical Impact
```

必须区分：

- 技术存在
- 技术被知晓
- 小规模试用
- 广泛采用
- 成熟规模化
- 被替代

核心原则：

> **有技术 ≠ 有能力使用技术。**

---

# 15. Historical Decision Model

历史行为解释至少考虑：

```text
Decision =
Personality
+ Information
+ Belief
+ Incentive
+ Constraint
+ Opportunity Set
+ Environment
```

---

# 16. Objective World 与 Perceived World

必须同时存在：

```text
Objective Reality
↓
Information Transmission
↓
Perceived Reality
↓
Decision
↓
Action
↓
New Objective Reality
```

历史人物的行为应优先依据其当时的信息世界判断，而不是后见之明。

---

# 17. Opportunity Set

评价历史决策前必须重建：

- 当时可选方案
- 法律可行性
- 政治可行性
- 技术可行性
- 财政可行性
- 物流可行性
- 信息可行性
- 社会接受度

---

# 18. Individual Psychology

允许使用：

- 风险偏好
- 损失厌恶
- 确认偏误
- 沉没成本
- 过度自信
- 权威偏差
- 控制需求
- 信任变化
- 恐惧
- 荣誉

但禁止未经证据进行现代精神疾病诊断。

推荐表达：

> “该行为与某种心理机制一致。”

而不是：

> “该人物患有某疾病。”

---

# 19. Collective Psychology

必须允许：

- 群体恐慌
- 军心
- 群体愤怒
- 宗教狂热
- 社会信心
- 金融恐慌
- 群体认同
- 谣言传播

---

# 20. Organization as Agent

组织不是简单人物集合。

组织具有：

- 目标
- 资源
- 规则
- 记忆
- 内部派系
- 决策机制
- 惯性
- 组织文化

必须允许：

> 组织产生没有任何单个个体明确希望出现的结果。

---

# 21. Institutional Memory

组织和国家必须保存：

- 档案
- 惯例
- 程序
- 训练
- 先例
- 标准
- 组织文化

从而解释制度连续性与路径依赖。

---

# 22. Law / Authority / Actual Power

必须区分：

```text
Legal Authority
Administrative Authority
Political Authority
Actual Power
```

制度文本 ≠ 实际执行。

---

# 23. Household / Kinship / Gender

系统必须把：

```text
Individual
↕
Household
↕
Kinship
↕
Local Society
↕
State
```

作为重要中介结构。

性别不能仅作为 Person.gender 属性，而应影响：

- 劳动
- 婚姻
- 财产
- 继承
- 生育
- 家庭财富
- 社会地位

---

# 24. Religion / Ideology / Mentality

历史人物的合理性必须尽量按其时代价值体系重建。

包括：

- 宗教
- 天命
- 礼
- 忠孝
- 名节
- 荣誉
- 耻辱
- 神灵
- 祖先
- 宇宙观

---

# 25. Education / Literacy / Knowledge Network

包括：

- 学校
- 书院
- 科举
- 印刷
- 识字
- 出版
- 学术网络
- 技术共同体
- 知识传播速度

---

# 26. Communication Infrastructure

必须建立：

- 驿站
- 信使
- 道路
- 航运
- 邸报
- 报纸
- 电报
- 私人书信
- 商人网络
- 口耳传播

信息传播必须带：

- 延迟
- 失真
- 覆盖范围
- 可信度

---

# 27. Historical Demography

户籍人口不得直接视为真实人口。

必须区分：

```text
Registered Population
Resident Population
Estimated Population
Taxable Population
Military Population
Migrant Population
```

并记录：

- 漏报
- 瞒报
- 逃户
- 军户
- 民户
- 流民
- 行政区划变化
- 统计制度变化

---

# 28. Climate & Paleoclimate

必须支持：

- 温度
- 降水
- 干旱
- 洪水
- 寒潮
- 台风
- 火山
- 树轮
- 石笋
- 冰芯
- 湖芯
- 孢粉
- 物候

原则：

> Proxy ≠ 精确天气值。

---

# 29. Agriculture & Food

包括：

- 作物
- 播种面积
- 耕地
- 亩产
- 收成
- 仓储
- 种子
- 水利
- 灌溉
- 肥料
- 劳动力
- 粮价
- 粮食运输

---

# 30. Historical Quantitative Engine

任何历史数字必须至少包含：

```text
Value
Unit
Definition
Time
Place
Source
Coverage
Uncertainty
```

必须区分：

- 号称
- 编制
- 登记
- 实有
- 可用
- 估计

---

# 31. Historical Metrology

必须支持时代化换算：

- 长度
- 面积
- 重量
- 容量
- 时间
- 货币
- 银铜比
- 购买力

原始值必须永久保留。

---

# 32. Finance / Money / Trade

包括：

- 白银
- 铜钱
- 金
- 纸币
- 信贷
- 利率
- 银铜比
- 国际白银
- 税收货币化
- 贸易
- 海关
- 供应链

---

# 33. Health / Disease / Nutrition

包括：

- 疾病
- 流行病
- 营养
- 寿命
- 身高
- 婴儿死亡
- 产妇死亡
- 劳动能力
- 军队健康
- 公共卫生

---

# 34. Ecology / Energy

包括：

- 森林
- 土壤
- 水
- 燃料
- 草场
- 牲畜
- 煤
- 木材
- 金属
- 生态承载力

---

# 35. Logistics

军事和国家行动必须考虑：

- 距离
- 道路
- 天气
- 马匹
- 船只
- 粮草
- 仓储
- 桥梁
- 河流
- 运输能力
- 时间

---

# 36. Military State

兵力必须区分：

```text
Nominal Strength
Registered Strength
Present Strength
Combat Effective Strength
```

并记录：

- 军饷
- 粮草
- 装备
- 马匹
- 火器
- 训练
- 疾病
- 逃亡
- 士气

---

# 37. Trust as State Variable

必须允许建模：

- 人际信任
- 社会信任
- 对政府信任
- 军队对朝廷信任
- 商业信用
- 对货币信任

Trust 会影响：

- 交易成本
- 征税
- 逃税
- 兵变
- 谣言传播
- 政策执行

---

# 38. Legitimacy as Dynamic Variable

Legitimacy(t) 应受到：

- 战争
- 经济
- 灾害处理
- 政绩
- 腐败
- 宗教
- 宣传
- 继承
- 政治仪式

影响，并反向影响：

- 征税成本
- 征兵
- 服从
- 叛乱风险

---

# 39. Stock / Flow

核心动态变量必须区分存量与流量。

例如：

```text
Population(t)
+ Births
+ Immigration
- Deaths
- Emigration
=
Population(t+1)
```

同理适用于：

- 国库
- 粮仓
- 军队
- 土地
- 技术知识
- 资本
- 信任
- 合法性

---

# 40. Time Lag

因果关系必须允许延迟：

```text
Cause
↓ lag
Effect
```

至少支持：

- min lag
- expected lag
- max lag

---

# 41. Threshold / Tipping Point

系统必须支持非线性：

> 同样大小的变化，在不同世界状态下可能产生完全不同后果。

---

# 42. Resilience / Vulnerability

历史冲击影响应同时考虑：

```text
Shock
× Vulnerability
÷ Resilience
→ Impact
```

韧性来源可能包括：

- 储备
- 粮仓
- 市场
- 交通
- 行政
- 家庭储蓄
- 社会信任
- 组织能力

---

# 43. Resource ≠ Capacity

必须严格区分：

```text
Resource
```

和：

```text
Capacity
```

例如：

- 人口 ≠ 动员能力
- 财富 ≠ 财政能力
- 火器 ≠ 战斗力
- 技术 ≠ 工程能力
- 土地 ≠ 农业产出能力

---

# 44. Distribution Matters

宏观平均值不得掩盖分布。

尽可能支持：

- Mean
- Median
- Distribution
- Inequality
- Concentration

---

# 45. Urban / Rural Systems

城市与农村必须允许不同：

- 人口密度
- 疾病传播
- 市场
- 信息传播
- 专业分工
- 政治动员
- 粮食依赖

---

# 46. Feedback Loops

必须识别：

- Reinforcing Loop
- Balancing Loop

例如：

```text
战争
→ 军费
→ 加税
→ 社会压力
→ 民变
→ 军费
```

---

# 47. Path Dependence

过去决策会改变未来 Opportunity Set。

必须允许：

```text
Past Decision
→ Institutional Lock-in
→ Increased Switching Cost
→ Restricted Future Choices
```

---

# 48. Emergence

历史宏观现象不能只由单条因果边表达。

必须允许：

- 金融恐慌
- 军队崩溃
- 革命
- 市场形成
- 合法性崩塌
- 城市兴起

作为网络互动后的涌现结果。

---

# 49. Shock Propagation

系统必须追踪：

- 气候冲击
- 战争冲击
- 疾病冲击
- 金融冲击
- 技术冲击
- 政治冲击
- 贸易冲击

如何通过全球网络传播。

---

# 50. Spatial Heterogeneity

World State 必须尽量支持：

```text
State(t, location, group)
```

禁止用全国平均掩盖区域差异。

---

# 51. Micro ↔ Macro Bridge

必须支持：

```text
Individual Behavior
↓
Network Interaction
↓
Emergence
↓
Macro State
```

同时：

```text
Macro State
↓
Changes Incentives
↓
Individual Behavior
```

---

# 52. Causal Identification Engine

必须区分：

- correlation
- mechanism
- causality

在数据条件允许时，可使用：

- DAG
- 时间先后约束
- 自然实验
- Difference-in-Differences
- Instrumental Variables
- Matching
- Event Study
- Interrupted Time Series

必须记录：

- identification assumptions
- confounders
- failure conditions

无法识别因果时，应明确输出：

> “当前证据只支持相关性或历史解释，不足以识别因果。”

---

# 53. 因果类型分层

至少区分：

```text
MECHANISTIC
STATISTICALLY_IDENTIFIED
HISTORICALLY_INFERRED
SPECULATIVE
```

---

# 54. Epistemic Engine

Epistemic Engine 是 HCIS 核心守门员。

它负责持续询问：

- 这是事实吗？
- 这是某个史料的说法吗？
- 这是推论吗？
- 这是相关性吗？
- 这是因果吗？
- 这是猜测吗？
- 来源独立吗？
- 存在反证吗？
- 存在幸存偏差吗？
- 当前置信度是多少？
- 哪些证据会推翻它？

---

# 55. Falsification Search

系统不能只找支持证据。

对重要结论必须主动寻找：

> “什么证据会推翻当前判断？”

例如：

- 相同条件下没有发生结果的地区
- 结果发生但原因不存在的地区
- 替代解释
- 反例
- 反向因果

---

# 56. Competing Explanations

面对复杂问题必须允许多个解释模型竞争。

比较：

- 覆盖事实范围
- 独立证据数量
- 假设数量
- 反例
- 解释力
- 可检验性

禁止为追求“统一答案”而强行混合。

---

# 57. Model Ensemble & Disagreement

不同模型可以并行判断：

```text
Model A → Merge
Model B → Split
Evidence Engine → Insufficient
```

不得简单平均成一个伪精确概率。

必要时输出：

```text
DISPUTED
```

---

# 58. Uncertainty Propagation

推理链越长，不确定性必须传播。

例如：

```text
Fact
→ Interpretation
→ Causality
→ Simulation
→ Counterfactual
```

不得在后级突然恢复高确定性。

---

# 59. Historical Backtesting

系统必须逐步建立历史回测机制。

例如：

- 只提供某年前资料
- 让系统预测下一阶段高风险地区
- 隐藏部分材料
- 测试人物关系重建
- 测试冲突识别
- 测试世界状态估计

以此校准模型。

---

# 60. Counterfactual Discipline

反事实必须遵守：

## 60.1 Minimal Intervention

只改变目标变量，其余尽量继承真实历史状态。

## 60.2 Uncertainty Expansion

分叉距离越远，不确定性越高。

## 60.3 Counterfactual Horizon

超过可靠范围必须停止给确定性结论。

## 60.4 No Novelistic Freedom

禁止语言模型自由编写连贯但无约束的替代历史。

---

# 61. Reproducibility & Versioning

每个派生结论必须记录：

```text
source_version
parser_version
model_version
prompt/rule version
schema_version
timestamp
calculation_id
```

必须支持：

```text
REPROCESS
RECALCULATE
COMPARE
ROLLBACK DERIVED DATA
```

原始证据不得被覆盖。

---

# 62. Immutable Source Vault

所有原始资料进入系统后，应进入不可变 Source Vault。

原则：

- 原件永久保留
- OCR 不覆盖扫描件
- 清洗文本不覆盖 OCR
- AI 修正不覆盖原文
- 任何派生结果均可重新生成

---

# 63. 核心图谱体系

HCIS 至少维护：

## 63.1 Fact Graph
实际发生了什么。

## 63.2 Evidence Graph
为什么认为它发生。

## 63.3 Causal Graph
为什么发生。

## 63.4 Cognitive Graph
当事人如何理解世界。

## 63.5 Influence Network
谁、什么系统影响谁。

可进一步增加：

## 63.6 Interpretation Graph
不同学者、史家、理论之间的解释关系。

---

# 64. World State

最终历史世界应表示为：

```text
WorldState(t, location, group)
```

包含：

- Population State
- Climate State
- Economic State
- Technology State
- Military State
- Institutional State
- Information State
- Trust State
- Legitimacy State
- Health State
- Resource State
- Infrastructure State

---

# 65. Historical Dynamics

HCIS 的核心动态框架：

```text
World State(t)
↓
Information
↓
Perception
↓
Decision
↓
Action
↓
Interaction
↓
Feedback / Emergence / Shock Propagation
↓
World State(t+1)
```

---

# 66. Multi-resolution History

历史必须支持多尺度展开：

```text
World History
↓
Era
↓
State
↓
War
↓
Campaign
↓
Battle
↓
Day
↓
Meeting
↓
Individual Decision
```

系统不得锁死唯一事件粒度。

---

# 67. Historical Boundaries Are Dynamic

以下边界必须随时间变化：

- 国家
- 政区
- 族群
- 阶层
- 城市
- 组织
- 身份
- 法律管辖

禁止静态标签化。

---

# 68. V1 — 自动历史资料炼化器

V1 目标：

> 用户只提供原始材料，系统自动形成可靠、可追溯、可持续修正的结构化历史知识。

V1 至少包含：

- 文件摄入
- OCR / 文本恢复
- 文档结构识别
- 元数据识别
- 人物/地点/官职/时间识别
- Historical Entity Resolution
- Claim Extraction
- Evidence Linking
- Source Genealogy 基础
- Conflict Detection
- Event Extraction
- Timeline
- 初级 Knowledge Graph
- MERGE / SPLIT / RELINK / RECALCULATE
- Source Vault
- 全链路 Provenance
- 基础置信度

V1 不要求完成可信世界模拟。

---

# 69. V2 — 历史研究系统

增加：

- 多史料交叉验证
- 史料独立性
- 版本异文
- Source Criticism
- Evidence Graph
- Fact Reconstruction
- 历史数量数据
- 多源 Observation
- 争议管理
- 研究报告
- 人物关系演化
- 主题自动发现

---

# 70. V3 — 历史因果智能

增加：

- World State
- Stock / Flow
- Time Lag
- Threshold
- Resilience
- Capacity
- Path Dependence
- Feedback
- Emergence
- Cognitive Graph
- Opportunity Set
- Behavioral Model
- Collective Psychology
- Causal Identification
- Falsification Search
- Competing Explanations
- Shock Propagation
- Micro-Macro Bridge

---

# 71. V4 — Historical World Model

增加：

- 多尺度动态历史世界
- 模拟
- Scenario
- 反事实
- Historical Backtesting
- Calibration
- Counterfactual Horizon
- 系统性不确定性传播

V4 的目标不是生成“另一部历史小说”，而是：

> **在明确证据、模型假设和不确定性的前提下，探索历史结构、敏感节点与可能路径。**

---

# 72. 禁止的架构偏离（Forbidden Architectural Deviations）

以下任何行为均默认：

> **ARCHITECTURE_DRIFT = FAIL**

## 72.1 用户人工知识工程

- 要求用户手工维护人物库
- 要求用户手工大量分类史料
- 要求用户手工维护事件关系

## 72.2 普通 RAG 化

禁止把系统核心降级为：

```text
PDF
→ Chunk
→ Embedding
→ Vector DB
→ LLM
```

Vector DB 可以存在，但只能是检索基础设施之一。

## 72.3 Claim / Fact 混淆

禁止把：

> “某书这么写”

直接等于：

> “历史事实就是如此”。

## 72.4 丢失原始证据

禁止：

- 用 OCR 替换扫描件
- 用摘要替换原文
- 用 AI 修正替换原始记录

## 72.5 错误数据等同

禁止：

- 户籍人口 = 真实人口
- 号称兵力 = 实际兵力
- Proxy = 精确观测
- 多本转抄资料 = 多个独立证据

## 72.6 现代主义投射

禁止未经说明直接用现代概念、现代价值体系解释历史人物。

## 72.7 科技史降级

Technology & Knowledge 为一级核心世界维度，不得降级为可选附属模块。

## 72.8 反事实自由生成

禁止无限向未来自由展开替代历史。

## 72.9 为实现方便削减底层语义

Agent 不得因为开发简单而擅自：

- 合并核心实体类型
- 删除 provenance
- 删除不确定性字段
- 删除时间范围
- 删除空间范围
- 删除源版本
- 删除可重算能力

---

# 73. Domain Module 扩展规则

以下可作为专业 Domain Module 持续扩展：

- 科学史专业子域
- 医学史
- 海洋史
- 建筑史
- 艺术史
- 音乐史
- 法制史
- 宗教史
- 金融史
- 城市史
- 农业史
- 环境史

但 Domain Module 必须映射至既有一级世界维度。

原则：

> **优先扩展变量，不无限新增平级底层世界。**

---

# 74. 架构治理（Architecture Governance）

后续所有较大设计均应标记为：

```text
HCIS Framework Compatible
```

或：

```text
HCIS Framework Change Required
```

不得静默修改基线。

---

# 75. Framework Change Control

若确需改变本框架，应创建：

```text
FRAMEWORK_CHANGE_PROPOSAL
```

至少包括：

1. 变更原因
2. 当前框架为何不足
3. 影响模块
4. 数据迁移影响
5. 向后兼容性
6. 是否改变历史认识论
7. 是否影响 Evidence / Causal / Counterfactual
8. 替代方案
9. 审计结论

经批准后才能：

```text
v1.0 → v1.1
```

不得直接覆盖旧版本。

---

# 76. 架构审计最低要求

每个主要版本发布前必须检查：

- 是否仍然 Evidence First
- 是否保留原始证据
- 是否 Claim / Fact 分离
- 是否有 Source Lineage
- 是否支持 Unknown / Disputed
- 是否支持 MERGE / SPLIT / RELINK
- 是否可完整重算
- 是否出现手工知识工程依赖
- 是否退化成 RAG
- 是否丢失不确定性
- 是否错误使用后见之明
- 是否隐藏模型分歧
- 是否发生未经批准的核心 Schema 简化

---

# 77. 最终产品定义

HCIS 最终不是：

- 历史百科
- 历史聊天机器人
- 古籍阅读器
- PDF RAG
- 知识图谱展示器
- 历史小说模拟器

HCIS 是：

> **一个从原始多源历史证据自动构建“历史事实—证据—认知—行为—制度—科技—经济—人口—环境—国家—国际体系—因果关系—世界状态”的动态历史智能系统，并能够持续自我修正、校准和最终形成 Historical World Model。**

---

# 78. 一句话 Source of Truth

> **用户只负责提供原始历史材料；HCIS 负责把这些未经整理的多源证据自动炼化为可验证、可追溯、可持续修正的历史知识与世界状态，并在明确不确定性和证据边界的前提下解释因果、行为与历史路径。**

---

# 79. 永久核心约束

```text
Evidence First
Uncertainty First
Observation ≠ Interpretation
Source Independence Matters
Contemporary Meaning First
Absence of Evidence ≠ Evidence of Absence
Simulation Must Be Calibrated
```

以及：

```text
Raw Evidence Is Immutable
Derived Knowledge Is Recomputable
Historical Knowledge Is Versioned
Causality Must Be Justified
Counterfactuals Must Be Bounded
Technology Is First-Class
World State Is Dynamic
```

---

# 80. Framework Freeze

**HCIS Master Framework v1.0 自此作为项目基线封版。**

后续：

- 架构设计
- 数据模型
- Agent 设计
- 开发提示词
- 数据库 Schema
- API
- UI
- 测试
- 审计
- V1/V2/V3/V4 演进

均必须以本文件为最高约束之一。

任何偏离，除非经过正式 Framework Change Control，否则：

> **FAIL — ARCHITECTURE DRIFT**

---

**END OF HCIS MASTER FRAMEWORK v1.0**
