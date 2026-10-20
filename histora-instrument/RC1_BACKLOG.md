# RC1 BACKLOG — RC0 决定不做的事

规则：Phase F 期间冒出的任何"新能力"想法一律进这里，不进 RC0。
分类词表与处置口径见 `PHASE_F_GAP_DISPOSITION.json`（机器可读，本轮 50 条：
`FIXED 18 / RC0_ACCEPTED_LIMITATION 6 / RC1_DEFERRED 22 / BLOCKED_CONTRACT 3 / BLOCKED_EXTERNAL 1`，
`RC0_BLOCKER = 0`）。

---

## A. RC1_DEFERRED（22 条，逐条带目标）

### A1. 读出口缺失（Level B 就能做，不动契约）
| 条目 | 缺什么 | RC1 目标 |
|---|---|---|
| GAP-E11 | 假说没有列表端点，证据是裸字符串 | 加 `GET /api/research/hypotheses` 列表 + 证据对象化 |
| GAP-E12 | Run 差异只有 POST，条目级只给 hash | 加 `GET` 版 diff，条目级给可读对象 |
| GAP-E13 | Golden 单次运行明细取不回 | 按 run 读 cases |
| GAP-E7 | reader 的 `layers[]` 没有 `created_at` | 读模型补 `created_at`（真列，不是猜） |
| G-D1 | `DependencyEdge` / `DerivedState` 不能分页列出 | 分页列表 |
| G-MEM1 | 记忆/概念图无分页与来源 | 分页 + 来源 |
| G-EXT1 | 外部候选没有统一读取端点 | 候选被接受后落 `Evidence` |

### A2. 查询语义要诚实化
| 条目 | 现状（实测） | RC1 目标 |
|---|---|---|
| GAP-E19 | 观测序列不能按 place/时间/跨版本过滤，且**未知参数被静默忽略** | 要么真过滤，要么显式拒绝未知参数 |
| GAP-E21 | 不存在的 variant group 返回 `200 + null` | 改 404 |
| GAP-E20 | `acquisition/evidence` 在候选行被删时 500 | 先定义 job id 语义（worker job vs acquisition job），再修状态码 |
| GAP-E24 | `coverage_summary` 是全库口径（UI 已标注） | 作用域化计算 |
| G-G1 | graph 节点未逐类带 `kind`，derived 恒 true 的老问题未逐条复核 | 逐类 derived 复核 + 合同测试 |

### A3. 换算与研究层（缺的是能力本身）
| 条目 | 内容 |
|---|---|
| G-T1 | 历元换算：13–15 世纪取不出、地点只做精确匹配 |
| G-E1 | 统一边权字段（合同级） |
| G-H4 | 证伪条件要能被判定（现在只是文本） |
| G-V1 | 假说的 missing 由 Coverage 计算供给（现在是人工声明） |
| GAP-E6 | 度量层 `quantities[].confidence` 落库/读出 |

### A4. 从没实现过的层（RC0 明确没画它们）
| 条目 | 内容 |
|---|---|
| G-C1 | 因果层：无写入者、无读端点（UI 只可能是空态 + 缺口声明） |
| G-S1 | 主观世界 / 认知层：无对象、无端点 |
| G-K1 | 反事实层：无最小出口 |

### A5. 编号悬空，需要 Owner 补描述
- `GAP-E17`、`GAP-E18`：Owner §4 点名的这两个编号在台账里从来没有对应条目。
  本轮按"不许静默丢弃"原则保留为 `RC1_DEFERRED`，`target = 待 Owner 补充描述后归类`。

---

## B. 已修条目的"剩下那一半"（不许被 FIXED 这个词抹平）

- **GAP-E28**：`Evidence.fact_candidate_id` 仍不被管道写入 ⇒ 事实级直接证据行这个
  可查关系依旧不存在；现在的读回是"按事实自己存的 source_location_ids 组"，
  且已在载荷里公开 `evidence_aggregation`。要真关系需动管道/契约（可能 Level A）。
- **GAP-E10 / E16**：底页像素尺寸没有出口 ⇒ 有框也不做像素叠加；
  逐页光栅化仍依赖解析/OCR 适配器。
- **GAP-E5**：读侧仍可能给 `null` evidence_id（诚实缺值）⇒ UI 必须继续显示『未记录』。
- **GAP-E9**：`model_runtime` 那一格在本请求内不做外部探测（显式 `NOT_MEASURED`）。
- **GAP-E26**：全库图快照仍无服务端 limit/分页（实测 47,602,659 字节）。
- **GAP-E14 / G-CV1**：`calculation_id / rule_version / computed_at` 不落库 ⇒
  "这一格是哪次计算、哪版规则"读不回来（补列属 Level A，见 C）。
- **G-A1 / G-EV1**：审计条目与裁决留痕对 Evidence 的强 join 未建。
- **GAP-E29 / E30**：门禁与模块端点不穷举每种损坏形状；由 `final_seal` 复跑兜底。
- **GAP-E31 / E32**：桌面簿记类，若将来要把"库建立时间"或实例位置显示给读者，
  必须同时给出可核对来源。

---

## C. 需要 Owner 裁决的 Level A 提案（BLOCKED_CONTRACT，3 条）

未提交并被接受前，实现侧不许动锁定文件（Code Lock v2.0，15 个 Level-A 文件）：

1. `GAP-E3` — 12 个认知维度落库（`core/enums.py` 枚举 + 领域列 + 迁移）。
2. `GAP-E22` — `Job` 增加 `started_at / finished_at / artifacts`。
3. `GAP-E23` — `Hypothesis` 增加 `hypothesis_type`。

（提案文件：`histora-instrument/CONTRACT_CHANGE_PROPOSAL.md`，按 Policy 要求含
blocker / 为什么现有契约撑不住 / schema 迁移 / 向后兼容 / 测试改动 / 回滚。）

---

## D. 需要外部条件（BLOCKED_EXTERNAL，1 条）

- `GAP-E15` — 地名几何要真出现，必须有 WHG / CHGIS 一类**带授权**的底图数据。
  本轮实测：库里几何列 0、`place_aliases.json` 31 条 0 坐标、内部 gazetteer 自述
  `DEMO_SEED_ONLY`、T-Res 未 checkout。禁止用"AI 猜坐标"填这个洞。

---

## E. 本轮新记的 RC1 工程项（不是缺陷，是取舍的后半段）

1. **桌面实例位置策略**：现在实例目录钉在 exe 同级 `runtime/`（保证不碰用户指针）。
   若装到 `Program Files` 这类只读位置会失败 ⇒ RC1 需要"可写位置选择 + 失败时明说"。
2. **健康度探测的副作用**：`/api/gates`、`/api/system/modules` 会实例化适配器，
   在装了 paddle 的机器上把 `paddle / cv2` 拉进进程（实测 `heavy_after_requests`）。
   应用启动本身是惰性的（`lazy_at_startup = []`）。RC1 应做只读探测而不实例化。
3. **桌面包与 OCR 的分发形态**：本轮 exe 有意排除 `paddle/paddleocr/cv2/torch/...`。
   RC1 需要决定"可选扩展包/首跑下载 + 许可与体积披露"的正式形态。
4. **逐页光栅化出口**：让 `PIXEL_REGION_TRACE` 在真有 bbox 的数据上成为可点的高亮。
