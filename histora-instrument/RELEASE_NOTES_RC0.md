# RELEASE NOTES — HCIS RC0

一句话：**这是一个"能跑、能追、能审、且知道自己不知道什么"的历史知识库 RC0。**
它不声称自己完成了换算、因果层、反事实层或地图定位 —— 那些在
`KNOWN_LIMITATIONS_RC0.md` 与 `RC1_BACKLOG.md` 里逐条写着，并带当场量到的证据。

版本：application `0.2.0` / database schema `0002`（`/health` 实测回读）。
裁决日期：2026-10-11。机器可读的口径见 `RC0_RELEASE_MANIFEST.json`
（本次 `overall=PASS`，且 `not_claimed` 与 `measured` 同等重要）。

---

## 一、这次 release 的验收是怎么算的

Phase F 的判据不是"功能列表勾完"，而是 20 条 RC0 Critical Invariants + 10 个门，
每一项都必须有**当场产生的读数**；量不到的记 `NOT_MEASURED`，绝不改成通过。

| 门 | 结果 | 证据 |
|---|---|---|
| RC0 关键不变量（20 项） | **不变量=20/20** PASS，0 FAIL，0 NOT_MEASURED | `reports/rc0_release_invariants.json` |
| 工作区身份安全（13 项） | PASS，`USER_GLOBAL_STATE_MUTATIONS=0` | `reports/rc0_workspace_safety.json` |
| Reader 发布门 | PASS：要求 4 条真链，实测完成 8 条；安全越界失败 0 项 | `reports/rc0_reader_gate.json` |
| 隐私路由（LOCAL_ONLY） | PASS：9 步全绿，含正向对照与 `BLOCKED_PRIVACY_POLICY` 留痕 | `reports/rc0_privacy_gate.json` |
| 反伪造 | PASS：FAIL=0（WARN 1 条已登记处置） | `reports/rc0_anti_fabrication.json` |
| 时间戳语义全库扫描 | `verdict=NO_CANDIDATE`（无未裁决的借时间写法） | `reports/rc0_timestamp_semantics_scan.json` |
| 浏览器走查（真实语料实例） | PASS：19 屏可渲染，`failed=0`，7 个真实 id 被解析使用，最空的一屏也有 416 字 | `reports/rc0_browser_real.json` |
| 浏览器走查（空实例） | PASS：12 屏，3 屏 `SKIPPED_NO_DATA`（不编造 id），语料逐类计数全 0 且没有语料格报通过 | `reports/rc0_browser_empty.json` |
| 桌面构建清单 | PASS：freshness 与 build_inputs 均 PASS | `desktop/RC0_DESKTOP_BUILD_MANIFEST.json` |
| 桌面启动门（真跑 exe） | PASS：19/19 步，重启后身份/库路径一致，不碰用户指针 | `reports/rc0_desktop_launch.json` |
| OCR 打包诚实性 | PASS：9/9，两个实例各说各的（见第四节） | `reports/rc0_ocr_honesty.json` |
| 外部地名/几何诚实性 | PASS：9/9（库里几何列 0，前端硬编码坐标 0） | `reports/rc0_external_geo.json` |
| 干净环境 | **PARTIAL**：`CLEAN_MACHINE` 保持 NOT_MEASURED（§F18.1） | `reports/rc0_clean_environment.json` |
| Code Lock v2.0 | PASS：15 个 Level-A 文件逐字节复算一致 | `hcis/scripts/verify_code_lock.py` |

全套后端测试（一次整树跑）：**778 个测试通过**（`778 passed`）、failed=0、errors=0、skipped=1，
用时 365.86 s。命令与摘要行记在 `reports/rc0_test_suite.json`。
唯一那条 skip 是"符号链接逃逸"用例（本机无建链权限），改由"解析后越界"用例覆盖，
写在 `KNOWN_LIMITATIONS_RC0.md` 的 GAP-E16 相关条目里。

---

## 二、这个版本真正能做的事（都有可点开的链）

- **原件不可变 + 可回证**：史料进 Vault 后按内容寻址保存；影印页有真字节出口
  （Range 206 / 越界 416 / ETag 304，吐出字节的 sha256 与库内记录一致，实测）。
- **Claim ≠ FactCandidate ≠ Observation ≠ Interpretation**：四层分离由验收测试钉住，
  并在不变量第 1、3、4 项复算；事实页现在能列出真实可解析的证据
  （同时公开 `evidence_aggregation`，不冒充"事实级直接证据行"）。
- **反向定位**：Claim → 原文位置 → 原件字节，逐跳实测 8 条链全通；
  定位粒度目前只有 `CHAR_RANGE`（12 处），像素级在没 bbox 处一律 `NOT_AVAILABLE`。
- **模型控制与隐私**：`LOCAL_ONLY` 档在云端 provider 可用时仍然被拒，
  并在决策台账里留 `BLOCKED_PRIVACY_POLICY`（不是只查 UI 文案）。
- **工作区身份三方**：配置指针 / `workspace.json` / 库内 `hcis_meta` 三票，
  量不全就只能给 `PARTIALLY_MEASURED`，界面画『2 / 3 已量测』而不是画绿。
- **门禁自证**：`/api/gates` 三类分离（runtime 6 / research_corpus 7 / delivery 4），
  每个空实例都不许出现假绿的研究数据格；跨工作区的历史 PASS 不被继承。

被服务的真实语料（本次只读复算，workspace `cdb97444…`）：
sources=10、source_versions=10、claims=2742、evidence=2742、fact_candidates=1128、
entities=3051、observations=66、text_layers=5173、source_locations=5239。

---

## 三、桌面交付物（双击可跑的那一个）

- 产物：`desktop/dist/HCIS/HCIS.exe`，28,182,650 字节，
  sha256 前缀 `4b21e8dd…`（完整值在构建清单与启动信封里，两处已核对为同一个）。
- 工具链：Python 3.13.14 + PyInstaller 6.21.0，onedir（不是 onefile，崩了现场还在）。
- 打包断言：`SPEC OK：收集 hcis 子模块 125 个，必需项全部在场`
  —— 这条是 spec 自己算的，不是人写的；第一次打包就是因为这里收到 0 个而静默缺路由。
- 新鲜度：打进包的前端 bundle `index-CcdkRxqQ.js` 与磁盘上那份**同摘要**；
  `build_inputs` 判定 PASS（最新构建输入早于 exe 落盘时刻）。
- 真跑结果：自动建工作区、动态端口、同源吐 UI、`/api/*` 仍明确 404、
  五个可选路由真挂载、越界请求全被拒、重启后同一工作区身份与同一库路径、
  `%APPDATA%\HCIS` 逐文件摘要**前后不变**。

---

## 四、RC0 明确没有的能力（写在这里，免得被当成"应该有"）

1. **桌面包里没有 OCR / 地图 CV 运行时**。同一个 OCR 组件在源码检出上是 `READY`，
   在交付 exe 里是 `RESOURCES_MISSING` —— 两个读数同时记录，不合并成一个绿灯。
2. **地名没有几何**。库里 88 张表 0 个坐标列，`/api/places/geometries` 404；
   内部 gazetteer 自述 `DEMO_SEED_ONLY`。分类是 `BLOCKED_EXTERNAL`（缺授权底图），
   绝不用"AI 猜坐标"填。
3. **`CLEAN_MACHINE = NOT_MEASURED`**。本机是开发机；已做的是"整树搬到项目之外 +
   洗净环境变量启动 + 包内无开发机绝对路径"这类可得的最接近证据，但它不等于全新主机。
4. **三条需要改 Level A 契约才能做的**（`BLOCKED_CONTRACT`）：12 认知维度落库、
   Job 时间戳/产物列、Hypothesis 类型列。未提交提案并被接受前不动锁定文件。
5. **没有真重算时间就不写重算时间**：`last_recalculated_at` 保持 `null`。

---

## 五、台账与数字口径

本轮登记与处置共 50 条：`FIXED=18`、`RC0_ACCEPTED_LIMITATION=6`、`RC1_DEFERRED=22`、
`BLOCKED_CONTRACT=3`、`BLOCKED_EXTERNAL=1`，`RC0_BLOCKER=0`。

- blocker 归零是**修出来的**，不是改名改出来的：本轮新发现的 6 条
  （GAP-E4 / E28 / E29 / E30 / E31 / E32）全部带修复证据 + 双向回归测试，
  逐条写在 `FIXED_HISTORY.md`；
- 失败历史不删：同一文件也记了"看着像产品缺陷、其实是量具缺陷"的修订，
  因为量具一改，它产出的历史数字就作废重测；
- 本轮所有桌面相关数字都来自对同一个 exe（`4b21e8dd…`）的实测。
