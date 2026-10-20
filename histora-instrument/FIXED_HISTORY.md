# FIXED HISTORY — 到 RC0 为止真正修掉的东西

这份文件的用途只有一个：**失败历史不许被删除或改名**。
每条写三件事：当时怎么暴露的、改了什么、现在用什么证据钉住它不会回去。
状态一律 `FIXED`，且不进 `KNOWN_LIMITATIONS_RC0.md`（修好了就不能再当"限制"挂着）。

机器可读的对应关系在 `PHASE_F_GAP_DISPOSITION.json`（本次 `FIXED` 共 18 条）
与 `CURRENT_GAP_STATUS.json`（16 条当场复算的检查，failed = 0）。

---

## 一、Phase F 本轮（2026-10-11）实测新发现的 6 条

### GAP-E4 — `last_recalculated_at` 恒等于 `created_at`
- 暴露方式：Owner 在 F7 之前的裁决里点名；随后写成 `verify_rc0_release_invariants.py`
  的第 4 项与 `rc0_timestamp_semantics_scan.py` 全库扫描。
- 根因：`fact_candidates` 根本没有 `updated_at` 列，读模型却写
  `updated_at or created_at` ⇒ 每条事实都被标成"重算于建库那一刻"。
- 修法（最小）：没有真重算时间就返回 `null`；UI 显示『未记录』。
  明确禁止的三种"糊过去"：把 created_at 改名、按 method_version 猜时间、按 ResearchRun 时间猜时间。
- 钉住它：`tests/integration/test_phase_f_timestamp_honesty.py` 6 条
  （含 null 合同、UI 文案、把旧回退搬回来的红校准、映射列的 tripwire、AST 级守卫）；
  扫描器 `verdict=NO_CANDIDATE`，标定 `reports/rc0_timestamp_scan_calibration.json` 13/13。

### GAP-E28 — 事实详情页是证据死端
- 暴露方式：F13 之前的一次不变量复跑：真实库里 2742 条证据行 **0 条**写过
  `fact_candidate_id`，而同一份事实响应写着 `raw_source_count=433` ⇒ 数字在、可点开的证据不在。
- 修法：读模型按事实自己存下的 `source_location_ids` 把主张与其证据读回，
  并在载荷里公开 `evidence_aggregation`（含 `direct_fact_evidence_rows=0`），
  不冒充"直接链接"。
- 钉住它：`tests/integration/test_phase_f_fact_evidence_reach.py` 3 条
  （有位置 ⇒ 能解析出真证据 id；没位置 ⇒ 必须仍为空且不编聚合；伪造 id ⇒ 仍 404）。
- 仍然留下的：管道不写 `Evidence.fact_candidate_id` ⇒ 事实级直接证据行这个关系仍不存在（RC1，可能涉 Level A）。

### GAP-E29 — `/api/gates` 遇到非绝对数据库路径时 500
- 暴露方式：F13-A 给"空工作区"用了 MSYS 风格根目录 ⇒ `Path(db).as_uri()` 抛 `ValueError`，
  而那一支只接 `sqlite3.Error` ⇒ 整个端点 500，浏览器里 12/12 屏各带一条 console error。
- 修法：先判绝对性；`ValueError/OSError` ⇒ 该格 `NOT_MEASURED(PATH_NOT_ABSOLUTE)`，
  其余五格不被牵连（修的时候差点写成 `return out` 把另外五格一起吞掉——已避免）。
- 钉住它：`tests/integration/test_phase_f_gate_robustness.py` 双向 2 条
  （相对路径 ⇒ 六行齐全 + NOT_MEASURED；绝对路径 ⇒ SUCCEEDED 且当场数出的表数 == 1）。

### GAP-E30 — `/api/system/modules` 把探针自己的 ImportError 写成组件状态
- 暴露方式：准备 F16 的 OCR 诚实性检查时，问"这个包里有没有 OCR"，
  拿到的却是 `{status: UNAVAILABLE, reason: "cannot import name 'health_all'"}`。
  `health_all` 是 `AdapterRegistry` 的方法而不是模块函数 ⇒ 每次必崩，
  而崩被包装成"很像诚实的不可用"，于是组件表永远读不到。
- 修法：改用 `get_registry().health_all()`；测量崩 ⇒ `NOT_MEASURED`（不再借用组件词表）。
- 钉住它：`tests/integration/test_phase_f_modules_adapters_honesty.py` 3 条
  （13 行组件表与 summary 桶互相对账；把 `health_all` 打坏的红校准；
  READY 说法必须能被 `find_spec` 这条独立通道复核）。
  exe 侧复测在 `reports/rc0_desktop_launch.json`（13 行、`adapters_top_status=null`）。

### GAP-E31 — `database_created_at` 每次启动被重写成 `now()`
- 暴露方式：F15 桌面重启门——同一个 exe 两次启动后 workspace marker 字节变了，
  逐字段一比只有 `database_created_at` 在动，而库文件摘要前后一致。
  即"创建时间"其实是"最后一次启动时间"（`init_db()` 每次都调 `mark_database_created()`）。
- 修法：戳只写第一次（`previous or now()`），并回 `restamped` 标志；保护语义不变。
- 钉住它：`tests/integration/test_phase_f_database_stamp_honesty.py` 2 条
  （二次调用 ⇒ `ALREADY_STAMPED` 且时间不动；删库 ⇒ 仍报
  `MISSING_AFTER_CREATION / DATABASE_FILE_MISSING`）。
  红校准：把 `mark_database_created` 改回无条件 `now()` ⇒ 该测试必红（实测 rc=1）。

### GAP-E32 — 桌面启动器忽略显式 `HCIS_WORKSPACE_ROOT`
- 暴露方式：F16 给 exe 传了两个覆盖，本意是把这次测量隔离在 scratch；
  结果 `desktop/dist/HCIS/runtime/workspace/` 里长出一个真工作区，指针也指它 ⇒
  注释承诺的"高级用户可指到别处"没兑现，而且实例状态写进了要交付/打哈希的树。
- 修法：`prepare_env()` 先读覆盖再回退，返回值就是最终生效路径
  （`ensure_workspace()` 拿的正是这个返回值）。
- 钉住它：`tests/integration/test_phase_f_desktop_env_override.py` 2 条
  （给了覆盖 ⇒ 返回值与 env 一致、且 exe 旁边不长出实例目录；
  没给覆盖 ⇒ 钉在 exe 同级 `runtime/`，绝不落 `%APPDATA%\HCIS`）。
  端到端复验：F16 现在把实例建在 scratch，`desktop/dist/HCIS` 跑完后只剩
  `HCIS.exe + _internal`；F15 的重启门仍在默认 `runtime/` 路径上量持久化。

---

## 二、Phase E 及其之前修掉、本轮仍复测为绿的

| 条目 | 当时的问题（一句话） | 现在的复测锚点 |
|---|---|---|
| GAP-E1 | 研究问题详情端点必然 500 | 登记检查 `GET /api/research/questions/{id}` 仍 200 |
| GAP-E2 | 图不能按研究问题/作用域取子图 | 作用域子图节点数 < 全库快照（实测 31,267 全库 vs 作用域子图） |
| GAP-E5 / E25 | 没有按 Evidence id 读的端点；读侧发 `ev:/claim:` 拼装假主键 | 未知 id 必 404；不变量第 2 项 |
| GAP-E8 | `/api/coverage` 无匹配时回落返回全部 | 未知 scope ⇒ 0 条且不回落 |
| GAP-E9 | 门禁/验收结果没有任何 HTTP 出口 | `/api/gates` 三类分离（6/7/4），空实例不假绿 |
| GAP-E10 | `evidence_ref` 拿不到 `SourceLocation.id` | 不变量第 5 项 + 逐跳链实测 |
| GAP-E16 | 影印页像素没有 HTTP 出口 | `reports/rc0_reader_gate.json`：Range 206/416、ETag 304、字节摘要与库内一致 |
| GAP-E27 | 工作区三方身份没有出口 | `/api/storage/identity` 三票 + `root_agreement`，2/3 只能给 PARTIALLY_MEASURED |
| G-CV3 | Coverage 缺 missing_families 逐族出口 | 登记检查仍 200 |
| G-L1 | 版面坐标缺失不声明 | `PIXEL_REGION_TRACE` 明示 NOT_AVAILABLE / 数据在但不在主张定位上 |
| F-1 | 前端调后端不存在的 `/api/models/*` | `client.ts` 里不再出现旧路径（登记检查逐名复算） |

---

## 三、"看起来是产品缺陷、其实是量具缺陷"的修复也要留痕

这类不登记成 Gap（因为产品代码没错），但如果删掉记录，下一轮就会有人拿被污染的旧数字当事实。

- **CORS 假绿**：早期合同核对里 CORS 判定恒过；改为真发带 Origin 的预检再判。
- **可选路由静默缺席**：第一次 PyInstaller 构建时 spec 的 `collect_submodules('hcis')`
  收到 0 个子模块（backend 不在 `sys.path`），所有按字符串挂载的可选路由静默不在包里，
  而构建报成功 ⇒ spec 现在先插路径、再收、再断言必需项齐全（本轮 `SPEC OK：收集 125 个`）。
- **测试改写用户 `%APPDATA%\HCIS\app.json`**：Phase E 发现；现在 conftest 有
  session 级"整目录字节清单"守卫，本轮 `reports/rc0_workspace_safety.json` 复测
  `USER_GLOBAL_STATE_MUTATIONS=0`。
- **`root_agreement` 假阳性**：曾把"同一棵树"当成"同一工作区"，改为逐组件路径比较。
- **门禁里适配器那一格的坏测量**：与 GAP-E30 同族（`health_all` 当模块函数 import），
  已在 `routes/gates.py` 修掉，本轮在 exe 上复测。
- **Gap 登记器把传输失败当"读不到内容"**：`phase_f_gap_probes.py` 现在三值判定
  `OK / BAD / NOT_MEASURED`，有传输失败时**拒绝写结论**并不覆盖旧信封。
- **时间戳扫描器自己的两个盲点**：只认 `–` 不认 `0,50000` 之类的分隔写法、
  UI 正则不吃 `{`；已在标定套件里补成 13/13 双向。
- **F15 曾被并发窗口污染**：一个"已停止"的后台门其实还活着，两轮同时写
  `runtime/` 与同一份信封，导致两格红。现在 F15 开局就断言
  "没有别的 HCIS.exe 在跑"，结束时再断言没有遗留实例。
- **F17/F18 的取样窗口错**：把"跑完 /api/gates 之后再取 sys.modules"当成"启动依赖"
  （paddle/cv2 其实是健康度探测拉进来的）；把 Windows/Edge 自己在假 LOCALAPPDATA 下
  建的 IdentityCache/OneAuth 当成应用污染。两处都改成先证明窗口/归属，再判定。
- **F18 一度复制了带工作区的交付树**：于是"全新首跑"其实是上一轮的 workspace_id。
  现在复制前断言 `dist/HCIS/runtime` 不存在。

> 口径提醒：量具变更后，它产出的历史数字一律作废重测。本轮桌面相关数字全部来自
> 2026-10-11 对 `sha256=4b21e8dd…` 那一个 exe 的实测。
