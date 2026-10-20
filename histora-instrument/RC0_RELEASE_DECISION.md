# RC0 RELEASE DECISION — HCIS / Histora

**裁决：`RC0_PASS`**
裁决时间：2026-10-11（所有数字都是当天实测；信封路径逐项列出，可复跑）

机器可读的对应关系：`RC0_RELEASE_MANIFEST.json`（`overall=PASS`）与
`reports/rc0_final_seal.json`（`status=PASS`，18/18 项，0 problems）。
本文件只写"判了什么 + 依据哪条读数"，不复述过程。

---

## 一、RC0_PASS 的前置条件逐条对账

| # | 前置条件 | 结果 | 读数来源 |
|---|---|---|---|
| 1 | RC0_BLOCKER = 0 | ✅ 0 条 | `PHASE_F_GAP_DISPOSITION.json`（50 条：FIXED 18 / ACCEPTED 6 / RC1 22 / CONTRACT 3 / EXTERNAL 1） |
| 2 | full suite = 0 fail | ✅ 778 passed / 0 failed / 0 errors / 1 skipped（365.86 s） | `reports/rc0_test_suite.json` |
| 3 | contract = 0 fail | ✅ 73 例，failures=0（warnings=5，全是"响应多出键"的 additive 偏差） | `reports/phase_e_contract_tests.json` |
| 4 | release invariants PASS | ✅ **不变量=20/20**，0 FAIL，0 NOT_MEASURED | `reports/rc0_release_invariants.json` |
| 5 | anti-fabrication FAIL=0 | ✅ FAIL=0，WARN=1 已登记处置 | `reports/rc0_anti_fabrication.json` |
| 6 | evidence trace breakpoint=0 | ✅ 反查 12 条主张、断点 0；`LOCATOR_REVERSE_TRACE=PASS`；`PIXEL_REGION_TRACE=DATA_PRESENT_BUT_NOT_ON_ANY_CLAIM_LOCUS` | `reports/phase_e_reverse_trace.json`、`reports/rc0_reader_gate.json` |
| 7 | workspace safety PASS | ✅ 13/13 | `reports/rc0_workspace_safety.json` |
| 8 | global user state mutation = 0 | ✅ `USER_GLOBAL_STATE_MUTATIONS=0`（逐文件摘要前后对账） | 同上 |
| 9 | privacy PASS | ✅ 9 步全绿，含正向对照与 `BLOCKED_PRIVACY_POLICY` 留痕 | `reports/rc0_privacy_gate.json` |
| 10 | Reader source bytes PASS | ✅ 要 4 条真链，实测 8 条；越界失败 0 项 | `reports/rc0_reader_gate.json` |
| 11 | browser empty PASS | ✅ 12 屏 + 3 屏 `SKIPPED_NO_DATA`，failed=0，语料格无一报通过 | `reports/rc0_browser_empty.json` |
| 12 | browser real PASS | ✅ 19 屏、7 个真实 id、failed=0、最空一屏 416 字 | `reports/rc0_browser_real.json` |
| 13 | desktop build PASS | ✅ `sha256=4b21e8dd…` / 28,182,650 B；freshness + build_inputs 均 PASS | `desktop/RC0_DESKTOP_BUILD_MANIFEST.json` |
| 14 | desktop launch PASS | ✅ 19/19 步（含重启持久化、用户指针不动、交付树复原） | `reports/rc0_desktop_launch.json` |
| 15 | clean auditor PASS | ✅ 独立副本 3,997 文件；17/17 推翻尝试全部被抓；攻击后逐文件摘要回到原样 | `reports/rc0_independent_audit.json`、`RC0_RELEASE_AUDIT.md` |
| 16 | Code Lock PASS | ✅ 15 个 Level-A 文件当场复算一致 | `hcis/scripts/verify_code_lock.py` |
| 17 | Bootstrap PASS | ✅ 当场复算 | `hcis/scripts/verify_bootstrap.py` |
| 18 | final seal PASS | ✅ 18 项全过、0 problems、无过期信封、封板窗口内 455 文件零变动 | `reports/rc0_final_seal.json` |

---

## 二、这一版**没有**声称的东西（不许被读成"其实做到了"）

1. **`CLEAN_MACHINE = NOT_MEASURED`**。§F18.1：本机是开发机（装了 Python/Node/paddle，
   已有真实工作区与 `%APPDATA%\HCIS` 指针），不是物理全新的 Windows 主机 ⇒ 永远不许写 PASS。
   已量的最近证据：整棵 `dist/HCIS`（1643 文件 / 269,851,044 B）搬到项目之外、
   洗净环境变量后能起、同源吐 UI、五个可选路由挂载、假用户目录里 0 个 HCIS 写的文件、
   包内没有开发机绝对路径 —— 见 `reports/rc0_clean_environment.json`。
2. **桌面包里没有 OCR / 地图 CV**。同一组件在源码检出上是 `READY`，在交付 exe 里是
   `RESOURCES_MISSING`；两个读数并记，不合并成一个绿灯（`reports/rc0_ocr_honesty.json`）。
3. **地名没有几何**（`BLOCKED_EXTERNAL`：库里 88 张表 0 个坐标列，别名表 31 条 0 坐标，
   gazetteer 自述 `DEMO_SEED_ONLY`）。地图只能是不定位带；不许 AI 猜坐标。
4. **三条需要改 Level A 契约**（`BLOCKED_CONTRACT`）：12 认知维度落库、Job 时间戳/产物列、
   Hypothesis 类型列。未提交提案并被接受前不动锁定文件。
5. **没有真重算时间就写 `null`**：`last_recalculated_at` 保持 null；全库时间戳语义扫描
   `verdict=NO_CANDIDATE`（`reports/rc0_timestamp_semantics_scan.json`）。
6. **像素级区域追踪只在有 bbox 处成立**；无 bbox 处显示 `NOT_AVAILABLE`，不画高亮。
7. **独立审计复现不了语料相关项**：审计副本刻意用全新的空工作区，因此那 9 项在副本里是
   `NOT_MEASURED`（不是 FAIL，也不是借实现侧的绿）。语料相关的 20/20 是在被服务的真实
   实例上量的，两条路各自独立，不互相冒充。

---

## 三、口径与限制条件

- 本轮所有"通过"都是**当场测量**：旧报告里的 PASS 一律不继承（Phase E 基线只作为
  被复算的对象，见 `reports/rc0_*.json` 的 `measured_at`）。
- 台账只增不删：本轮新发现并修好的 6 条（GAP-E4 / E28 / E29 / E30 / E31 / E32）
  全部带修复证据 + 双向回归测试，逐条写在 `FIXED_HISTORY.md`；
  同期"看着像产品缺陷、其实是量具缺陷"的修订也留在同一文件里 ——
  **量具一改，它产出的历史数字作废重测**（本轮桌面与浏览器数字全部重跑过）。
- `RC0_ACCEPTED_LIMITATION` 的 6 条与 `RC1_DEFERRED` 的 22 条分别见
  `KNOWN_LIMITATIONS_RC0.md` 与 `RC1_BACKLOG.md`，不混用分类词。

---

## 四、可以交付什么、不可以交付什么

**可以**：一个能双击运行的 Windows 目录版（`desktop/dist/HCIS`）、一个能自证的读侧
（Claim→证据→位置→原件字节）、一套可复跑的收口链（§F 的门禁脚本 + 封板 + 审计）。

**不可以**：把 RC0 说成"研究层完整"（因果/反事实/认知层没有实现，UI 也没画它们）、
把"能追到原件"说成"能定位到像素"、把"开发机可跑 OCR"说成"桌面包可跑 OCR"。
