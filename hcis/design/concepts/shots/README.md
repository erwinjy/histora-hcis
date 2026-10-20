# 概念屏截图（视觉确认用）

三套方向 × 各自界面，用本机 Playwright Chromium 以 `1600×1000` 视口从 HTML 直出，
**不是设计稿截图**，是可交互文件的实际渲染结果。文件在 `../`：
`concept_A_instrument.html` / `concept_B_codex.html` / `concept_C_strata.html`。
每套都带 `MOCK 数据` 徽标、逐读数的端点/占位标注，以及 `RC0 CONDITIONAL PASS · Gate I BLOCKED_EXTERNAL` 状态条。

| 文件 | 方向 | 界面 | 看什么 |
|---|---|---|---|
| `A1_Research_Workspace.png` | A · INSTRUMENT | 研究工作台 | 研究问题为头 + 5 条竞争假说并置不裁决 + Sphere 缩略 + 证据账本（支持/反证/缺失三列，缺失列不可折叠）+ 右侧常驻证据检查器（七段链） |
| `A2_Knowledge_Sphere.png` | A | 知识球（全屏） | 三层同心壳 = 认识论远近；节点尺寸=证据密度、亮度=置信；因果/认知/反事实三层置灰写「未计算」 |
| `A2x_node_selected.png` | A | 同上·交互后 | 拖拽旋转 + 键盘选中节点 → 检查器七段同时刷新（联动视图，非静态） |
| `A3_Reader.png` | A | 古籍阅读器 | 三栏并置：影印(42%) / 转录(34%) / 侧注(24%)；层身份分行显示不合并（OCR ≠ TRANSCRIPTION ≠ NORMALIZED_TEXT ≠ MODERN） |
| `A3x_line_clicked.png` | A | 同上·交互后 | 点中间任一行的行为 → 左页行框高亮 + 右注展开命中 |
| `B1_论证页.png` | B · CODEX | 论证页（工作台） | 纸墨排版：论证写在页上，脚注即证据回指；朱批=反证、靛青=观测，仅 2 色 |
| `B2_天球仪.png` | B | 天球仪 | 正交投影 engraving 经纬网 + 手写星点，旋转=切认识论层，无 3D 光照 |
| `B3_对读.png` | B | 对读册页 | 对开双竖排页 + 下方 apparatus 校勘脚注带；回指是排版行为（铅线联动） |
| `B1x_after_supfn.png` | B | 交互后 | 点脚注上跳至原文位置 |
| `B2x_after_canvas.png` | B | 交互后 | 天球仪旋转后读数变化 |
| `B3x_after_ln.png` | B | 交互后 | 点行 → 行框铅线联动 |
| `C1_Workspace.png` | C · STRATA | 图层工作台（SPHERE 时空环态） | 左 Layer Manager（7 世界=7 图层，含置灰原因）+ 主画布 + 右属性表 + 底部时间 scrubber 常驻 |
| `C1_sphere_mode.png` | C | 同上·时空环 | 同心环=时间，环带刷度=记录数分位（仅表可读性，不表重要性） |
| `C1_map_mode.png` | C | **MAP 降级态** | 关键诚实设计：地图不可用被明确写成「不是渲染失败，是数据不存在」，逐条列 G-M1/G-M2/G-M3 证据，并给两条退路（列表视图 / 返回 SPHERE） |
| `C1_time_mode.png` | C | TIME 时间片 | 三带（源/观测/重建）+ 线型语法（实线=已观测 … 双斜纹=未计算）+ `unresolved_dropped=3` |
| `C2_reader.png` | C | 图版（阅读器） | 整页图像为 canvas，文本层是可选透明覆盖层；bbox 只在**真有版面坐标**时绘制，无坐标行显示「无版面坐标」绝不补齐 |

## 本轮修掉的两个真实缺陷（截图前自查发现）

1. `concept_A_instrument.html` 切屏逻辑只加类不清 inline style → 三屏叠加显示，A2/A3 与 A1 长得一样。已修（切屏时先 `display:none`）。
2. 同文件阅读器正文取 `l[main]`，而 `main` 是 `TRANSCRIPTION`/`OCR`，数据字段是 `tr`/`ocr` → 正文整列渲染成 **undefined**。已修为字段映射。

## 尚未达成（不要误读）

- 方向 C 只有 **2 个 tab 屏**（Workspace / 图版），Sphere·Map·Time 是同一画布的三种模式，不是三个页面——这是 C 的 IA 主张，也意味着它的"三张界面"口径与 A/B 不同。
- 影印区在 A/B/C 里都是**占位**：后端 `page_image` 返回本地绝对路径且无 StaticFiles 挂载，浏览器拿不到像素（新记缺口 **G-R1**）。
- 所有数值为设计占位；本轮未接后端，不主张任何读数真实。
