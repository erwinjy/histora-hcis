> Histora (HCIS) — Visual Golden + Interaction Spec · 交付包
>
> 状态：**设计交付（Phase 1）**。本轮**不改生产源码**、**不改后端 Domain Model / Schema / Contract**。
> 后端缺字段一律写进 `../UI_CONTRACT_GAP_REPORT.md` 等 Owner 决定。
> 判定：**CONDITIONAL PASS 的 RC0** 之上的设计基线（见 §5）。

---

## 0. 这套文档是什么 / 不是什么

**是**：开发团队可以直接照着实现的设计合同（信息架构、导航、设计令牌、组件规范、8 个 Visual Golden 页面族、
3 条端到端交互路径、数据真实性规则、缺口报告）。

**不是**：产品重设计。所有页面都绑定 HCIS **已经存在**的对象（Source / SourceVersion / SourceLocation /
SourceRelation / SourceCriticismProfile / TextualVariant / TextLayer / Segment / Entity / EntityMention /
Alias / EventCandidate / Claim / Observation / Evidence / FactCandidate / ConflictGroup / HistoricalDate /
HistoricalQuantity / ResearchQuestion / Hypothesis / CoverageCell / GoldenCase / ResearchRun /
ProviderProfile / ModelProfile / TaskRoutingPolicy / ModelCall / SourceProvider / AcquisitionCandidate /
Job / AuditEvent / DependencyEdge）。对象语义与 7 条研究合同（Claim ≠ Fact、Observation ≠ Interpretation、
Raw Immutable、Derived Rebuildable、Independence Matters、Uncertainty First、Evidence First）
**原样继承，本包不重新定义**。

**文件表**

| 文件 | 内容 | 交付项 |
|---|---|---|
| `README.md` | 本文件：范围、索引、Mock 声明规则 | — |
| `00_information_architecture.md` | 七个世界 → 视图投影、21 页面归组、导航与 URL 焦点向量 | 1, 2 |
| `01_design_system.md` | 色（含实测对比度）、字、距、层次、动效、密度、无障碍 | 3–6 |
| `02_components.md` | Panel / Table / Filter / Inspector / Chip / EvidenceCard / 空态 等 18 个组件规范 | 7 |
| `03_workspace_and_sphere.md` | Research Workspace + Knowledge Sphere Visual Golden | 8, 9 |
| `04_source_world.md` | 史料库 · 古籍阅读器 · Source Acquisition | 10, 16 |
| `05_observation_world.md` | 数据集 · Timeline · Historical Map | 11, 12 |
| `06_objective_causal.md` | Claims & Evidence · Conflict/异文 · Causal Graph · Hypothesis Workspace | 13, 14, 15 |
| `07_meta_pages.md` | Jobs · Models · Audit · ResearchRun 与 Diff · Settings | 17, 18, 19 |
| `08_interaction_flows.md` | 3 条真实研究路径（逐步、含状态与失败态） | 25 |
| `tokens/histora-tokens.json` | 设计令牌（可直接进 Tailwind/CSS 变量） | 3–6 |
| `prototype/histora-workspace-prototype.html` | 可交互原型（真联动，非静态图） | 25 |

---

## 1. 设计立场（一句话版）

Histora 的 UI 不是"数据库的界面"，也不是"聊天机器人"。
它是**同一个历史世界的多个投影**之间的导航器：史料 / 人物 / 地点 / 时间 / 事件 / 数据 / 证据 / 反证 / 假说 / 因果
是同一对象的不同视图，视图之间由一条**焦点向量（Focus Vector）**联动，
而任何一条结论都能在 **1–2 次点击**内落回原始影印页或原始数据单元格。

科技感来源被明确限定为四件事：**数据关系本身、空间结构、交互深度、实时联动**。
任何只为"看起来先进"的元素，按 §28 要求删除。本文档里每个视觉决策后面都跟着一句它的研究理由。

---

## 2. 七世界 → 视图投影模型

七个世界**不是七个页面，更不是一个大知识图谱**。它们是同一条研究链上的不同认识论层，
UI 用"层"而非"图"来表达（避免 §4 警告的"混成普通知识图谱"）：

| 世界 | 层名（UI 用词） | 承载对象 | 默认可见性 |
|---|---|---|---|
| 1 Source World | `源层 / SOURCE` | Source, SourceVersion, SourceLocation, TextLayer, Segment, TextualVariant, SourceCriticismProfile | 阅读器主层；Sphere 第三层 |
| 2 Observation World | `观测层 / OBSERVATION` | Observation, HistoricalQuantity, HistoricalDate | 数据集 + Timeline 连续变量轨道 |
| 3 Objective World | `重建层 / RECONSTRUCTION` | Claim, Evidence, FactCandidate, ConflictGroup, EventCandidate | Workspace 主面板；Sphere 第二层 |
| 4 Subjective World | `认知层 / COGNITION` | Belief / InformationSet / Decision / Action（RC0 为预留表） | **默认关闭 + 显式标注"未计算"**（见缺口 G-S1） |
| 5 Social World | `关系层 / RELATION` | Entity(ORG/INSTITUTION), EntityMention, Alias, SourceRelation | Graph 的机构/人物邻域 |
| 6 Causal World | `机制层 / MECHANISM` | CausalRelation / FeedbackLoop / Shock（RC0 为预留表） | 只允许显示"已记录的关系"，否则**空态**（缺口 G-C1） |
| 7 Counterfactual World | `反事实层 / COUNTERFACTUAL` | Scenario / AlternativeExplanation / HistoricalMemory（预留表） | 独立抽屉 + 约束面板 + **MOCK 水印**（缺口 G-K1） |

硬规则：**每一层有独立的显示开关，且在画面角标上写出当前开了哪几层**。
不同层的节点**永不混为无边色的相似外观**——层的区别先靠**形状语法**（§01 D6）再靠颜色。

---

## 3. 页面 → 视图角色

`00_information_architecture.md` 里给出 21 个一级页面的完整归组与端点绑定。此处只声明角色差异：

- **Research Workspace 是唯一的"研究主页"**，其余页面在它内部以 Linked View 存在（可全屏化）。
- 独立页面（史料库、阅读器、数据集…）是 Workspace 的**同一视图的全屏形态**，
  不是另一套实现——避免"两套 UI 漂移"，这是产品可持续的唯一保险。
- Home / Settings / Models / Audit 属于系统层，不参与焦点向量（但可以下钻进入研究层）。

---

## 4. 数据真实性（本包的第一纪律）

§21 是硬规则，落成四条可执行纪律：

1. **状态词表封闭**：`VERIFIED / PROBABLE / DISPUTED / POSSIBLE / UNSUPPORTED / UNKNOWN`
   （事实层）与 `ASSERTED / REPORTED / RUMORED / INFERRED / DENIED / UNCERTAIN`（主张层）
   只能原样出现；缺值一律显示 `未计算 / NOT_MEASURED`，不许显示 `0`、`—` 之外的任何猜测值。
2. **空 ≠ 无**：任何"空集"必须区分 `库里确实 0 条` 与 `未查询 / 查询失败 / 端点未实现`，
   三种空态各有独立文案（§02 C14）。这是本产品设计里最容易撒谎的一处。
3. **Mock 必须可辨**：本包的所有示例数据（晚明 1572–1644 / 崇祯 1627–1644 /
   "为什么 1630 年代陕西农民起义迅速扩大？"）在原型里全部带 `MOCK` 角标 + 悬浮显示
   "该数字为设计占位，非 Histora 真实研究结果"；HTML 顶部有全局 MOCK 横幅，且打印/截图时仍在。
4. **禁止的视觉**：假 confidence 百分比、假 impact preview、假地图点、假因果边、假实体指标、
   假 provenance。凡此种种在 §23 下只能变成一条 `UI_CONTRACT_GAP_REPORT` 条目。

---

## 5. 与当前真实状态对齐（不许写成最终发行版）

规格假设的可用能力来自已封板的事实；不可假设的部分明确降级：

| 事实 | 对 UI 的约束 |
|---|---|
| `pytest 637 passed / 0 failed / 0 skipped`；`REAL_CORPUS_CORE=PASS`；真实后端 UI Sweep `83/83`；`Final Seal 14/14`；`Code Lock PASS`；`Bootstrap PASS` | 后端对象可视为已实现，页面绑定按真实端点写 |
| 整体状态 = **RC0 CONDITIONAL PASS** | 所有交付文案禁止出现"最终版/正式版/已完成发行"；统一写 `RC0` |
| 外部获取 **Gate I = BLOCKED_EXTERNAL**（真实云端 OpenAI 兼容端点未通） | Acquisition / Models 页面必须把"外部端点未验证"显示为一等操作状态，不是隐藏 |
| Standalone Installer **尚未封装后端**（NSIS 只含前端壳，实测包内 8 项无 Python 运行时） | 桌面壳首屏必须能区分"后端未运行"（`BACKEND_UNREACHABLE`）与"数据为空"，并给出启动指引 |
| 真实地名库缺席：内部 gazetteer 实测 `records=4, pool_origin=DEMO_SEED_ONLY`；WHG/CHGIS/T-Res `RESOURCES_MISSING`；上游源码未克隆（github 不可达） | Historical Map 在无几何数据时必须**拒绝画图**并说明原因（§05 M3），不得用示意点代替 |
| 明史戶口数字未匹配（`blockers: ming_household_table`）；谱系阈值过度合并；伪异文对齐；`石` 的大小石口径未按时间地点分规则 | 相应面板显示"已知缺陷"角标并可跳转到 `KNOWN_LIMITATIONS.md` 对应条目 |
| `FactCandidate` 证据链接本轮才修通（`evidence_linked_to_facts=1366 / fact_candidates=1132`；`verified_facts=0`） | Evidence Rail 的事实→证据回溯路径是**已实现**能力，可作为原型主链 |
| `streaming/batch` 未实现；`LOCAL_ONLY` 云端绕过被硬拦；能力旗标只记声明值 | Models 页必须能显示"该能力旗标从未被测量"而不是假绿 |
| V2/V3 十张预留表（WorldState/InformationSet/Belief/Decision/CausalRelation/FeedbackLoop/Shock/Scenario/HistoricalMemory/AlternativeExplanation）`enabled=False` 且无生产者 | 主观/因果/反事实三层按 §2 规定：UI 有位置、开关默认关、状态为"未计算"，并列出缺口编号 |

---

## 6. 阅读顺序建议

Owner / 前端负责人：`README → 00 → 03 → UI_CONTRACT_GAP_REPORT`（先决定要不要补 Contract）。
视觉/组件实现：`01 → 02 → tokens/histora-tokens.json`。
交互评审：`prototype/histora-workspace-prototype.html` + `08`（两条一起看，原型可点击复现流程）。
后端：只需读 `UI_CONTRACT_GAP_REPORT.md`。
