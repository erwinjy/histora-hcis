# KNOWN LIMITATIONS — HCIS RC0

只写**这次 RC0 交付里确实存在、且没有被修好冒充过去**的限制。
每条都带：分类、当场量到的证据、对读者的实际影响、以及为什么它不算 RC0 blocker。
分类词表（封闭）：`RC0_ACCEPTED_LIMITATION / BLOCKED_EXTERNAL / BLOCKED_CONTRACT / RC1_DEFERRED`。
禁止词：`UNKNOWN / LATER / TODO / TEMP / MAYBE`。

已经修好的东西不在这里（见 `FIXED_HISTORY.md`）：GAP-E4 / E28 / E29 / E30 / E31 / E32
都是本轮实测发现的缺陷，已修复并登记，不重复列为"限制"。

---

## 一、外部数据授权缺失（BLOCKED_EXTERNAL，1 条）

### GAP-E15 — 地名没有几何，地图只能画"未定位带"
- 实测（`reports/rc0_external_geo.json`，2026-10-11）：被服务的库里 88 张表，
  **几何列 = 0**；抽样 200 个实体里带任何几何的 = 0；`/api/places/geometries` 404，
  路由清单里 place_like_routes = []。
- 内部 gazetteer 自述 `pool_origin=DEMO_SEED_ONLY`（records=4），
  `place_aliases.json` 31 条里 **0 条含坐标**；T-Res 组件 `RESOURCES_MISSING`
  （锁定的 commit 未在本机 checkout）。
- 影响：任何"在某地图上点出一个点"的期待都不成立；地点只能以文本 + 出处形式出现。
- 为什么不是 blocker：RC0 的判据是"不许伪造"。这里没有伪造坐标（三层实测都为 0），
  也没有把文本地名画成坐标。要出真几何必须有 WHG/CHGIS 一类授权数据 ⇒ 外部条件，不是代码问题。
- 需要 Owner 决定：是否申请/采购授权数据（RC1）。

---

## 二、需要改 Level A 契约才能彻底解决的（BLOCKED_CONTRACT，3 条）

这三条的现状都是"界面不编，后端确实没有"。修它要动锁定文件（领域列 / 枚举），
按 Code Lock Policy 必须先有被接受的 `CONTRACT_CHANGE_PROPOSAL.md`。

### GAP-E3 — 12 个认知维度不落库
- 球面只画后端真有的维度（反伪造扫描 FAIL=0），未把 12 维画成已存在。
- 影响：维度覆盖比框架文档窄；读者看到的是真子集。

### GAP-E22 — Job 没有 started_at / finished_at / artifacts 列
- UI 一律显示『未记录』，不显示假耗时（Phase F 时间戳语义扫描 `verdict=NO_CANDIDATE`）。
- 影响：作业耗时与产物清单不可回证。

### GAP-E23 — Hypothesis 没有 hypothesis_type 列
- 前端没有任何读取方（`src/flows` 里 grep hypothesis_type 命中 0），
  后端入参不落库已在类型注释里写明。
- 影响：假说不带类型维度。

---

## 三、RC0 接受的口径限制（RC0_ACCEPTED_LIMITATION，6 条）

### GAP-E14 / G-CV1 — Coverage 的"哪一次计算、哪一版规则"读不回来
- 实测：cell→evidence 有出口，成员可由同一套分桶函数算回（`in_sync=true`，
  独立簇 1 / 原始 8，claims 2318 / evidence 3633）。
- 缺的是 `calculation_id / rule_version / computed_at` 的历史可读回（要加列 ⇒ Level A）。
- 影响：读者能验证"现在算得对不对"，不能验证"上周那次算的是哪版规则"。

### GAP-E26 — 全局图快照仍然没有服务端 limit / 分页
- 实测：`GET /api/graph` 无过滤时 47,602,659 字节（28,777 节点 / 64,225 边），
  契约参数只有 `hops / node / research_question_id / scope`。
- 已经做的：球侧改为按作用域加载 + 客户端确定序截断，并显示"视图截断"。
- 影响：直接要全库快照的客户端仍会拿到几十 MB。

### G-A1 — 审计条目只能回指 join 得上的证据
- 实测：join 不上的显示『未记录』并给出端点标签；伪造的 affected 卡片已删。
- 影响：审计覆盖面 = 可 join 的那部分，不是"全部影响面"。

### G-EV1 — 裁决留痕的回指是弱关联
- 能回指的按可回指渲染，强 join 未建。
- 影响：读者要顺着两跳才能落到证据。

### F-2 — `philology` 挂在 OPTIONAL_ROUTERS 清单里但模块不存在
- 实测：`/health` 与 `/api/gates` 都逐名报它未挂载（`ModuleNotFoundError`），没有被吞。
- 影响：文本校勘层在这一版里没有实现，且界面明说这点。

### （口径）像素级区域追踪只在有 bbox 处成立
- 实测（`reports/rc0_reader_gate.json`）：`PIXEL_REGION_TRACE =
  DATA_PRESENT_BUT_NOT_ON_ANY_CLAIM_LOCUS`；主张定位是 `CHAR_RANGE`（12 处实测），
  没有 bbox 的位置一律 `NOT_AVAILABLE`，不画像素高亮。
- 影响：Reader 的"跳到原文位置"是字符区间级，不是像素框级。

---

## 四、交付物与环境的诚实口径

### Desktop 包里没有 OCR / 地图 CV 运行时
- 实测（`reports/rc0_ocr_honesty.json`）：spec 明确排除
  `paddle / paddleocr / cv2 / torch / transformers / scipy / sklearn`；
  包内 `_internal` 1823 个条目里这些目录/文件数 = 0；
  该实例自述 `paddleocr = RESOURCES_MISSING`（`paddleocr=None paddlepaddle=None`）。
- 同一时间在源码检出（装了 paddle 的开发机）上量到的是 `READY` ——
  **两个实例各说各的，不合并成一个绿灯**。
- 影响：双击 exe 的人跑不了扫描件的 OCR；OCR 阶段会显式
  `DEGRADED / reason="OCR adapter unavailable"`，不会静默产出空文本层
  （`tests/integration/test_phase_f_ocr_degradation.py` 3 条，含反向标定）。

### CLEAN_MACHINE = NOT_MEASURED
- 实测（`reports/rc0_clean_environment.json`）：本机是开发机（Python 3.13 / Node /
  paddle / 真实工作区指针都在），按 §F18.1 不许写成 PASS。
- 已经做到的最近证据：整棵 `dist/HCIS`（1643 文件 / 269,851,044 字节）搬到项目之外，
  以洗净的环境变量（无 `PYTHONPATH`、无 `HCIS_*`、`PATH` 只留 System32、
  `APPDATA/LOCALAPPDATA/USERPROFILE/TEMP` 指向空目录）启动：`/health` 200、
  同源 UI 200、五个可选路由挂载、`/api/gates` 三类齐全且研究数据格不假绿、
  实例目录落在自己树旁、假用户目录里 **0 个由 HCIS 写的文件**
  （245 个新建里 243 个是 Windows/Edge 自己的 IdentityCache/OneAuth，2 个是临时区），
  包内文本与 exe 二进制里 **没有**开发机绝对路径。
- 仍未量到：真正的全新 Windows 主机（含无管理员权限、Defender 拦截等情形）。

### 工作区/隐私相关的既定边界（不是缺陷，是设计）
- 隐私：`LOCAL_ONLY` 档在云端 provider 可用时仍被拒（实测
  `reports/rc0_privacy_gate.json` 9 步全 PASS，含正向对照与
  `BLOCKED_PRIVACY_POLICY` 留痕）。
- 重算时间：没有真重算时间戳的记录，`last_recalculated_at` 保持 `null`（GAP-E4 的修法）。
- 派生数据可重建、原件不可变：由 `verify_rc0_release_invariants.py` 第 9/10 项在封板时复测。

---

## 五、RC1 才做的事不在这份清单里

`RC1_DEFERRED` 共 22 条（因果层、反事实层、认知层端点、分页、观测跨版本查询、
Golden 明细、外部候选统一出口、时间线世纪取数等）——
逐条见 `RC1_BACKLOG.md` 与 `PHASE_F_GAP_DISPOSITION.json`。
它们不列为"RC0 已知限制"，因为 RC0 从没承诺过这些能力。
