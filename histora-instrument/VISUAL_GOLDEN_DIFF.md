# VISUAL_GOLDEN_DIFF — Phase D Visual Golden ↔ Phase E Real-Backend UI

对照物：
* **Phase D 基准**：`design-shots/deep_*.png`、`design-shots/tool_*.png`、`design-shots/shell_*.png`、
  `design-shots/react_V3_*.png`（Phase D 封板时的视觉金样）。
* **Phase E 现状**：`design-shots/phase_e/*.png`（批 1）与 `design-shots/phase_e2/*.png`（批 2）。

规则（Owner 批 2 §8）：本文件**不是截图说明**，是逐屏的"改了什么 / 为什么非改不可 / 影响哪条契约"。
Category 只允许六个值，任何一栏写"更好看/顺手优化"都算 FAIL。

**未改动项先说清楚**（这才是"没有 redesign"的证据）：设计 token（`--canvas/--raised/--t1..t4/
--chip*/--accentline`）、字族与 `readout` 等宽数字、球体的三维布局与配色映射、面板三级层次
（L1 头 / L2 面板 / L3 行）、间距刻度、圆角、图标集（lucide）、竖排文本渲染、时间轴证据带、
球→档案→阅读器的下钻顺序 —— 全部沿用 Phase D，Phase E 只改**数据绑定与状态词**，
不改视觉语言。

| # | Screen | Phase D 金样里是什么 | Phase E 现在是什么 | 为什么必须改（不是审美） | Category | 用户影响 | 契约影响 |
|---|---|---|---|---|---|---|---|
| 1 | Research Home / Knowledge Sphere | 球上有节点与连线，角标写着"16/21 节点"等；底部出处标 `GET /api/graph?research_question_id=… · GET /api/{object}/{id}` | 节点/边只来自作用域投影的真实行（`node_id`+`ref_id`），无换算纪年的对象画在球外壳并写明"无换算纪年 N 条"；截断时显示"视图截断 N/M"；底部出处改为只标 `GET /api/graph?research_question_id=…`，并写明"下钻屏各自标注自己的具体路由" | 后端不存在 `/api/{object}/{id}` 这种按变量路由的调用（真实是按 kind 走具体路由），标签与实际调用脱节就是假出处；合成历史节点被 Owner 升格为 release gate | ANTI_FABRICATION_REQUIRED | 读者看到的每个节点都能点回真对象；不再把"没年份"误读成"年份为 0" | 反伪造门禁 SYNTH_HISTORY/ENDPOINT_LITERAL；`/api/graph` 作用域契约（GAP-E2） |
| 2 | Research Question 列表/详情 | 有假研究问题与固定假说卡 | 列表与详情取 `GET /api/research/questions[/{id}]`；假说证据走 `GET /api/research/hypotheses/{id}/evidence`；解析不到的 ref 显示"未解析"而不是静默变空；`coverage_summary` 明确标注它是**全库口径** | 假说是竞争关系，把"没解析成功"画成"没有证据"会直接改变研究结论 | BACKEND_CONTRACT_REQUIRED / ANTI_FABRICATION_REQUIRED | 用户能区分"确实无证据"与"取不到/未解析" | GAP-E1 / GAP-E11 / GAP-E24 |
| 3 | Object Inspector（`/object/:id`） | 卡片带写死的置信度、locator、sha 片段与 `[mock]` 角标 | 逐列绑真实响应字段；未知状态词走"词表外状态 · <后端原词>"兜底；证据行可点（`GET /api/evidence/{id}`）；缺值显示未记录（不填 0） | 写死的出处等于伪造证据链；`mock` 态已从词表删除 | ANTI_FABRICATION_REQUIRED / BACKEND_CONTRACT_REQUIRED | 每张卡都能追到后端行；不再出现"看起来像证据"的装饰 | GAP-E5 / GAP-E25；`Provenance` 类型去掉 `mock` |
| 4 | Reader（`/reader/:id`） | 影印栏是"结构示意"占位，出处写着 `明季北略 卷13 / p.7 / 23b828d4…6426 / OCR conf 0.9868` 这类固定值 | 影印栏按 `page_image.content_url` 真取同源字节：PDF 用浏览器自带渲染、图像用 `<img>`；取不到时显示"原始影印当前不可读取 + 实测 HTTP 状态"；版面框按 `image_region.bbox`/`ocr_boxes` 原样列出（坐标 + 坐标空间 + 置信），**只有能算出位置时才叠加**；无框时写"精确图像区域未记录" | 固定 locator/sha/置信是伪造出处；绝对路径给浏览器既读不到又泄漏机器布局；有真框却报"未记录"是把精度报没了 | ANTI_FABRICATION_REQUIRED / BACKEND_CONTRACT_REQUIRED / EMPTY_STATE_REQUIRED | 用户能看到真原件，也能看清"这一条只到字符级/页级" | GAP-E16 / G-R1（新字节出口）；G-L1（缺失显名）；§6 精度阶梯 |
| 5 | Timeline | 时间轴条目与年份来自 fixture | 条目取 `GET /api/timeline`；只统计能量出的换算纪年，`unresolved_dropped` 常驻显示；EVENT 时间全为 null 时显示未记录而不是补年份 | 补年份=造历史事实 | ANTI_FABRICATION_REQUIRED / EMPTY_STATE_REQUIRED | 空档被解释为"取年失败"，不是"那年没事" | G-T1 仍开放（13–15 世纪正则） |
| 6 | Coverage | 12×5 假矩阵 + 31%/38%/45% 写死分布 | 矩阵只画后端真有的 cell（实测维度只有 `claim`/`observation`），无组合显示"未计算"且明确"不等于 0"；选中格新增"为什么是这个等级"+逐证据成员（`GET /api/coverage/{cell_id}/evidence`）；scope 不命中返回 0 条并列出已知 scope | 假矩阵把"没落库的 10 个维度"伪装成已存在；等级不可解释就是不可审计；筛选回落全库是量具级假绿 | ANTI_FABRICATION_REQUIRED / BACKEND_CONTRACT_REQUIRED / EMPTY_STATE_REQUIRED | 一格能追到真实主张/观测/证据行；筛选不命中不再伪装成"全都有" | GAP-E3（12 维 BLOCKED_CONTRACT）/ GAP-E8 已修 / GAP-E14 部分修 / G-CV3 已修 |
| 7 | Conflicts | fixture 冲突组 | 取 `GET /api/conflicts[/{id}]`，成员为真实 ref；无数据走 EmptyState | 同上 | BACKEND_CONTRACT_REQUIRED / EMPTY_STATE_REQUIRED | 争议并存关系可回指 | — |
| 8 | Entities | fixture 实体表 | 取 `GET /api/entities?entity_type=` 与 `entity-resolution/proposals`；`total` 用后端真值（实测 3051 是真数，不是写死） | 门禁曾把真实 total 当"写死计数"误报，已改为按端点值核验 | BUG_FIX / BACKEND_CONTRACT_REQUIRED | 计数可信 | 反伪造 FAKE_COUNT 规则口径 |
| 9 | Models（`/tools/models`） | 一张写死的四行表：`ollama/qwen3:8b`、"已发现 · 11434"、"RESOURCES_MISSING（上游未克隆）"、"BLOCKED_PRIVACY_POLICY · 绝不静默回落" | 整张伪造表删除；改为逐行渲染 `GET /model-control/routing`、`GET /models/profiles`、`GET /models/providers`、`GET /model-control/summary` 的真实返回，空则未记录；F-1 说明改成后端事实（`/models/*` 有 `/api` 别名，`/model-control/*` 没有） | 把"策略取值真实"当借口保留写死模型名与在线状态，仍是伪造运行状态；且原表把不存在的 `GET /model-control/profiles` 当出处 | ANTI_FABRICATION_REQUIRED / BACKEND_CONTRACT_REQUIRED | 模型页不再有"看起来在线"的假行 | F-1；FAKE_MODEL_ID 规则命中数 1→0 |
| 10 | Acquisition（`/tools/acquisition`） | 端点清单 + fixture 候选行 | 候选/缺口/限额/Provider 全部走 `/api/acquisition/*`；作业状态走 `/api/jobs`；`Job` 无起止时间列 ⇒ 耗时与产物显示未记录（GAP-E22） | 补列属 Level A，不能改；只能显名未记录 | BACKEND_CONTRACT_REQUIRED / EMPTY_STATE_REQUIRED | 阻断态显名（BLOCKED_RIGHTS 等） | GAP-E20 仍开放（候选删行会 500） |
| 11 | Runs（`/tools/runs`） | 写死的 run 列表与 diff | run 列表走 `GET /api/research/runs[/{id}]`；diff 仍是 POST-only（GET 变体未做，GAP-E12），页面不再展示编造的字段级差异 | 书签式 diff 需要新端点，未做就不许画 | BACKEND_CONTRACT_REQUIRED / ANTI_FABRICATION_REQUIRED | 看不到假 diff | GAP-E12 NOT_IMPLEMENTED |
| 12 | Golden（`/tools/golden`） | 案例数与通过率写死 | 案例走 `GET /api/golden/cases`、历史走 `/api/golden/runs`；跳过数不再写 0 冒充，未知即未记录 | 判别力验收禁止"以跳过冒充通过" | ANTI_FABRICATION_REQUIRED / EMPTY_STATE_REQUIRED | 通过率可追到真 run | GAP-E13 NOT_IMPLEMENTED（单次明细取不回） |
| 13 | Audit（`/tools/audit`） | 裁决留痕 fixture | 走 `GET /api/audit`、`/api/adjudications`、`/api/dependencies/{ref}`、`/api/derived/status` | — | BACKEND_CONTRACT_REQUIRED | 影响面逐点可查，20 条 examples 不冒充全量 | G-D1 仍开放（无分页） |
| 14 | Storage（`/tools/storage`） | "工作区身份三方一致"三格来自 mock，并写死 `三方一致 ⇒ 可以服务` | 三格改为 `GET /api/storage/identity` 真读数：配置指针 / workspace.json / 库内 `hcis_meta.workspace_id`；实测本实例 2/3（env 覆盖下没有指针文件）⇒ 显示"2 / 3 已量测"、`consistent=null`、四态徽章 PARTIALLY_MEASURED；只有 3/3 同值才允许"一致"并画绿 | "没量全却说一致"是 §3 要消灭的唯一目标 | ANTI_FABRICATION_REQUIRED / BACKEND_CONTRACT_REQUIRED | 不再把两票相同读成三方一致 | GAP-E27 已修；GAP-E22 无关但同页 |
| 15 | StatusStrip（全局底栏） | 写死 `Gate I PASS` / `CONDITIONAL PASS`，并有"仍带 mock 角标的读数未接"字样 | 三组门禁来自 `GET /api/gates`：`运行门禁 N/M`、`语料门禁 N/M`、交付侧只在真读到声明时显示 `交付构建 CONDITIONAL PASS · scope=delivery_build · 非当前工作区实时测量`，读不到就显示"交付状态未加载"；MockBadge 组件与 `mock` 出处态整体删除 | 交付构建的判定不是当前工作区的实时状态；继承旧 PASS 冒充本机刚验过是 §2 的靶子 | ANTI_FABRICATION_REQUIRED / BACKEND_CONTRACT_REQUIRED | 底栏不再出现无来源的绿 | GAP-E9 已修 |
| 16 | 全站（运行形态） | 页面里带 `[mock]` 角标与 fixture 横幅 | API base 改为**同源相对路径**（构建期 `VITE_HCIS_API` 可覆盖），vite dev 加 `/api|/model-control|/models|/health` 代理；桌面 exe 由后端同进程托管 `dist` | 绝对默认值让"从别的端口打开"变成跨源，请求被 CORS 拦掉，而诚实的 UI 会把拦截画成未接入 —— 于是逐屏检查照样全绿（假绿）。这是打包/运行形态问题，不是视觉选择 | PACKAGING_RUNTIME_REQUIRED / BUG_FIX | 页面在 dev、同源代理、exe 三种形态下都真连后端 | 浏览器走查新增 console/CORS 判据 |

## 逐屏"没有无理由漂移"的自证

本轮**没有**改的东西（若在 Phase E 截图里看到差异，即为 FAIL）：主色与语义色映射、字号阶梯、
面板边框/阴影、球体半径与相机、图例条目集合（视觉聚类力不进气泡图例）、竖排阅读方向、
状态 chip 的"填充 + 文字"双编码、`not-computed` 斜纹样式。

Phase E 里所有可见变化都落在上面 16 行内，且每行的 Category 都是"契约/反伪造/空态/缺陷/无障碍/打包运行"
六类之一 —— 无一行是"优化视觉"。

## 无障碍相关的两处（唯一允许的 ACCESSIBILITY 类改动）

| 位置 | 改动 | 理由 |
|---|---|---|
| 版面框叠加开关 | 按钮带 `aria-pressed`，且框列表以文本形式列出坐标与置信 | 纯视觉叠加对读屏无效；数据必须可读 |
| 身份四态徽章 | 状态词本身入文（PARTIALLY_MEASURED 等），颜色只是冗余 | 不允许"只靠绿/红传达结论" |

## 复核方式

* 逐屏真后端走查：`node tools/phase_e_sweep.mjs`（路由自动枚举，19 屏 0 失败，
  报告 `reports/phase_e_real_ui_sweep.json`）。
* 像素级反查诚实性：`node tools/reverse_trace_probe.mjs`（7 项判定，含"有框也不许瞎叠"）。
* 原件字节渲染：`node tools/reader_bytes_probe.mjs <origin> <version_id>`
  （真 PDF 8,109,994 字节经出口进 `<iframe>`，截图 `design-shots/phase_e2/reader_source_bytes.png`）。
* 身份面板 DOM/API 对照：`node tools/identity_probe.mjs`（8 项，含"未量满不得出现 MEASURED_MATCH"）。
