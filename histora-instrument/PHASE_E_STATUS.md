# PHASE E STATUS — 最终度量报告（Batch 2 收口）

时间：2026-10-09。除注明外，所有数字来自**审计树**
`D:\AUDIT_E2\历史知识库`（整树复制、逐文件 sha256 核对）内的实际运行；
不引用实现树此前生成的 PASS。凡"未量到"一律写未量测，不写成通过。

---

## 1. Source tree identity

| 项 | 值 |
|---|---|
| 源树 | `D:\Project\历史知识库` |
| 审计树 | `D:\AUDIT_E2\历史知识库` |
| 交付副本 | `D:\Project\历史知识库` |
| 核对方法 | `os.walk(followlinks=False)` + `os.lstat` + 逐文件 sha256 |
| 文件 / 字节（排除 `hcis/.runtime`） | 25,771 / 1,980,328,667 两侧相同 |
| 哈希核对 | 25,771 个文件全部比对 |
| 判定 | **COPY_IDENTICAL**（only_in_src=0 only_in_dst=0 size_mismatch=0 hash_mismatch=0） |
| 明确排除项 | `hcis/.runtime`（本机运行时数据；副本 marker 的绝对路径必须改写才算独立） |
| reparse point | 0 / 0 |

## 2. Files changed

本批（Batch 2）改动/新增 **46 个文件**（`find -newermt 2026-10-09`，排除 `__pycache__`）：
后端 7（含 3 个新文件）、后端测试 5（全新）、前端 10、量具脚本 11、
工具/浏览器探针 7、桌面 4、报告 5（含本文件与审计/实施/视觉差分/Gap 台账）。
另有 `vite.config.ts`（dev 代理）与 `reports/*.json` 若干。

## 3. Routes / Screens

| 项 | 值 |
|---|---|
| OpenAPI 声明路径 | **159** |
| 前端声明路由 | 11（含 `*` 兜底） |
| 参数化路由 | 4 |
| 工具页 id | 6 |
| 可渲染屏（自动枚举，不写死） | **19** |
| 实测 URL | 19 |
| 跳过 | 0（实现树同源代理下）；exe 空库时 3 条参数化屏 `SKIPPED_NO_DATA` |

## 4. Real endpoints（本批新增的只读出口，全部 Level B）

| 端点 | 用途 |
|---|---|
| `GET /api/gates` | runtime / research_corpus / delivery 三类门禁分离 |
| `GET /api/storage/identity` | 三方工作区身份 + `root_agreement` 根一致性 |
| `GET /api/sources/versions/{id}/content` | 原件字节（ETag=sha256、真 206/416、privacy、边界） |
| `GET /api/coverage/{cell_id}/evidence` | 一格的等级理由 + 逐证据成员（同套分桶函数算回） |
| `GET /api/coverage` 行为修正 | 未知 scope 不再回落全库 |
| `reader.page_image` 形状修正 | 去掉本机绝对路径，改给同源 `content_url` |

## 5. Anti-fabrication

```
scanned=16 files | FAIL=0 | WARN=1（已登记处置）
verified_endpoint_labels=17（按 client.ts 段集相等核验，不是"见字面量就放行"）
baseline 19/19 全部处置：16 LABEL_NOW_VERIFIED / 1 PRESENT_AND_DISPOSITIONED / 2 NO_LONGER_EMITTED
门禁退出码 0
```
扫描器自身校准：**59/59**（每条规则可抓可放；核验器两侧差分；对照源为空时必须不通过）。
`mock-data.ts` 已删除；`MockBadge` 与 `Provenance` 的 `mock` 态已从词表移除（grep=0）。
合成历史对象 = **0**（`SYNTH_HISTORY` FAIL 规则 43→0，`fnv` 仅存于布局用途）。

## 6. Workspace identity

| 实例 | verdict | measured | consistent | root_agreement |
|---|---|---|---|---|
| 审计树后端（env 覆盖根、无指针文件） | `PARTIALLY_MEASURED` | **2 / 3** | `null` | 2026-10-09 量到 `MISMATCH` ⇒ 复核为**检查器恒红**（见 §15.1），2026-10-10 修规则后复量 `MATCH` |
| 干净构建的 exe（自建工作区） | `MEASURED_MATCH` | 3 / 3 | `true` | `MATCH`（组件嵌套在工作区根内，这一形态一直是绿且是真绿） |
| **原树工作区、指针修复后（2026-10-10，`:18973`）** | `MEASURED_MATCH` | **3 / 3** | `true` | `MATCH`，三票同为 `cdb97444…` |

`2/3` 与 `3/3` 的差别不是产品变了，而是**第三个变量**：`%APPDATA%\HCIS\app.json` 这个全局指针
在不在、说的是不是同一个工作区。指针缺席 ⇒ 如实 `NOT_MEASURED` 一票 ⇒ `PARTIALLY_MEASURED 2/3`；
指针存在且同值 ⇒ `MEASURED_MATCH 3/3`。中间还量到过第三种状态：指针被我自己的测试写成
pytest 临时工作区 ⇒ `MEASURED_MISMATCH 3/3`（`consistent=false`）—— 检查如实报警，
修复过程与守卫见 §22 第 3 条。三种状态都是**读出来的**，没有一种是靠改词表得到的。

UI 显示 `2 / 3 已量测` 与四态徽章（灰/斜纹，不画绿）；只有 3/3 同值才允许"一致"。
`runtime` 解析值是 marker 的投影，**不计票**。

## 7. Gates

```
runtime:          3 SUCCEEDED / 2 DEGRADED / 1 NOT_MEASURED
research_corpus:  6 SUCCEEDED / 1 NOT_MEASURED
delivery:         4 SUCCEEDED（scope=delivery_build，applies_to_current_workspace=false）
```
`DEGRADED` 是真实读数：`philology` 未挂载、`adapters.health_all` 不存在（ImportError 原文照抄）。
`model_runtime` 显式 `NOT_MEASURED`（本请求不做外部探测）。
exe 空工作区：corpus 7 项全 `NOT_MEASURED`，delivery 4 项全 `NOT_MEASURED` ⇒ UI 显示"交付状态未加载"。

## 8. Evidence trace

`LOCATOR_REVERSE_TRACE = PASS`：走通 12 条真实主张，
**break_points = 0**，char_start/char_end 两端一致，锚点命中 ≥1。
专项链路（审计树实测）：`rq_to_sphere` 21 节点/42 边、抽样 12 个 ref_id 全部回指成功；
`fact_to_evidence` supporting=40 且带 id 的 40 条全部可解引用；`claim_to_reader` 锚点命中=1。

## 9. Reader original source

真工作区实测：`200 / 8,109,994 字节`，
**吐出字节的 sha256 == 库里记录的 sha256**，`Content-Type: application/pdf`，
`ETag="{sha256}"`，`Accept-Ranges: bytes`，`Range: bytes=0-9` → 真 206（10 字节），
越界 Range → 416，`If-None-Match` → 304。
副本/审计工作区：`403 OUTSIDE_SOURCE_VAULT`（marker 的 immutable_path 在库外）——
按设计拒读，且响应不回显任何本机路径。
安全测试 **27 项**（含 6 种穿越形态、UNC、file URI、绝对路径、双编码、
库内链接解析后越界、privacy 回环限制、只读性字节比对）。

## 10. Reverse trace

```
LOCATOR_REVERSE_TRACE = PASS
PIXEL_REGION_TRACE    = DATA_PRESENT_BUT_NOT_ON_ANY_CLAIM_LOCUS
```
普查 10 个版本 / **5,207 个 locus**：**3 个带真实 OCR 行框**（页面像素坐标 + 置信），
其中 **0 个挂在主张上**。
精度阶梯 `real bbox > OCR boxes > char range > block > page > version only`，
只按记录里真有的东西判级；底页像素尺寸无出口 ⇒ **有框也不做像素叠加**，只列数据。
浏览器侧 7 项判定通过（含"有框 locus 不许叠、无框 locus 必须写『精确图像区域未记录』"）。

## 11. Coverage provenance

`GET /api/coverage/{cell_id}/evidence` 实测：
`level=VERY_LOW`，独立簇 1 / 原始 8，成员 claims=2318、evidence=3633，
`consistency.in_sync=true`、`drift={}`，`why.thresholds` 给出 ≥12/≥6/≥3/≥1 的判级依据。
未知 scope：`total=0`、`fallback_applied=false`、`known_scopes=["GLOBAL","REAL_RUN"]`
（旧行为实测是 395 → 790 的回落放大，已消除）。
§7.3 测试 **9 项**：zero / one / many / unresolved_time / unresolved_place /
未知 cell 404 / 漂移必须 `in_sync=false` / 证据 id 可解引用 / 源版本可解引用。

## 12. Tests

| 范围 | 结果 |
|---|---|
| 全量确定性套件 run 1（审计树，独立进程） | **748 passed / 1 skipped / 0 failed**，292.56s |
| 全量确定性套件 run 2 | **748 passed / 1 skipped / 0 failed**，277.89s |
| Phase E 专项集成测试（8 文件） | 98 passed / 1 skipped |
| 唯一 skip | Windows 无特权建符号链接 ⇒ 改由 `_inside_vault` 的"解析后越界"用例覆盖同一分支 |

## 13. Contract tests

`73 例 / 0 失败 / 5 警告`。警告全是"后端多给了未声明的键"（契约表按实测键声明，
多给必须显名而不是自动放行）。

## 14. Browser sweep

`declared=11 parameterized=4 renderable=19 tested=19 failed=0`。
每屏判据：`pageerror=0`、`console error=0`、无非预期 4xx/5xx、
无 `undefined`/`NaN`/`[object Object]`、非空白、无横向溢出、无死链、无 mock 角标、
无旧伪造值。2 条按设计拒读的 403 记入 `expected_refusals`（不静默忽略）。
专项 **15 checks / 0 failed / verdict=PASS**（`reports/phase_e_specials.json`）。

## 15. Clean-copy audit

见 `PHASE_E_AUDIT_REPORT.md`。审计中抓到并修掉一处真问题：
**半搬迁的副本工作区会静默打开原树的数据库**（`HCIS_WORKSPACE_ROOT` 只改根，
marker 的逐组件绝对路径仍指原树）。处置 = 改写审计 marker 路径 +
新增 `root_agreement` 检查与 2 条测试 + Storage 页"根一致"徽章。

## 15.1 这项检查本身是错的（2026-10-10 复量时发现并修掉）

写报告时我在 §6/§11.2 记的是"审计树 `root_agreement=MATCH`"。**那句话不成立**：
2026-10-10 用只读探针（`histora-instrument/scripts/probe_root_agreement.py`，直接调产品自己的
`_root_agreement`，不重写逻辑）在三个真实实例上复量，得到的是：

| 实例 | 组件是否在工作区目录内 | 修规则前 | 修规则后 |
|---|---|---|---|
| 原树 real_workspace | **0 / 6**（`資料庫`/`史料庫` 与工作区目录平级） | `MISMATCH` | `MATCH` |
| 审计副本 phase_e_copy | **0 / 6**（同上形状） | `MISMATCH` | `MATCH` |
| exe 自建 runtime/workspace | 6 / 6（嵌套） | `MATCH` | `MATCH` |

原因是我把判据写成"marker 声明的每个组件路径必须落在解析根**之内**"，
而 `LocalWorkspaceManager` 的类注释明确写着 "Component paths may live elsewhere"，
真机 bootstrap 的形状恰恰是"工作区目录 + 平级的 資料庫/史料庫/…"。
⇒ **一个在每个正常实例上都红的检查等于没有检查**，而且它只在我自己那套
tmp 布局（组件嵌套）里绿过，所以两条测试都过了却没发现问题 —— 典型的"只朝一个方向过的检查"。

修法（Level B，未碰 Level A；`verify_code_lock.py` 改后仍 `PASS`）：
判据改为"是不是同一棵树"——组件要么嵌在解析根内，要么与解析根一起挂在 marker 自己那个根的
父目录之下；两者都不成立（marker 指向另一棵树）才 `MISMATCH`。
补了**反方向**的第三条测试 `test_root_agreement_tolerates_the_shipped_sibling_layout`
（复刻真机的平级布局，断言 `MATCH`，并断言"组件确实不在工作区目录内"以证明不是放宽成什么都不查）；
原有跨树测试 `test_root_agreement_flags_a_half_relocated_copy` 仍断言 `MISMATCH`（字段名改为
`root_path` + `components_tree`）。identity 18 条 + gates + coverage 共 **44 passed**。

没有污染的结论：`root_agreement` **不参与三方身份计票**，也没有任何 gate 读它
（`grep root_agreement hcis/backend` 只有该路由与这三条测试），所以 §3 的 `2/3 PARTIALLY_MEASURED`
与 §2 的门禁三类分离不受这次修正影响；受影响的是我报告里的那句 MATCH，已按上表改正。
UI 侧 `Pages.tsx` 的"根一致"徽章读的是端点返回值，无需改动即跟着变正。

## 16. Desktop EXE

干净构建（审计树 `desktop/`）：`HCIS.exe` 28,180,325 字节，
spec 断言 `收集 hcis 子模块 125 个，必需项全部在场`（缺项即 `SystemExit`）；
`model_control/acquisition/models/external/gates` 全部 mounted，`philology=false`（模块本就不存在）；
`/api/gates` 200、`/api/storage/identity` 200（3/3 MATCH）、工作区自建且 `root_agreement=MATCH`；
OCR 缺依赖诚实报 `UNAVAILABLE`；字节出口拒绝穿越与越界；
浏览器 smoke **12/12 PASS**，3 条参数化屏如实 `SKIPPED_NO_DATA`。
实现树交付副本：`D:\Project\历史知识库\desktop\dist\HCIS\HCIS.exe`。

### 16.1 副本同步与重打包（2026-10-10，含本节全部修正后的码）

批 2 的 §3–§7 改动 + 本日 §22 的五处修正都同步进了交付副本，同步后逐文件哈希比对：
`diff_trees.py` 报 **differ=0**（"只在原树"的 1 个文件就是这份 diff 报告自己），
`verify_copy_identity.py --all-hashes` 报 **COPY_IDENTICAL / 25,571 个文件逐一 SHA256 相同 / 0 缺 0 多**
（显式排除的只有派生与实例态：`desktop/dist`、`desktop/build`、`*.log`、`hcis/.runtime/`、
`desktop/shots*`、`reports/scratch/`、`.gitignore`，并按类跳过 `__pycache__`/`.pytest_cache`）。
副本内独立复验：`verify_code_lock.py` `PASS`；Phase E 五个集成文件在最终代码上 **76 passed / 1 skipped**
（加 `adapters` 门禁那条测试之前是 75 passed / 1 skipped，两次都记）；
`npx tsc -b --force` 退出 0。重打包产物（三个版本的字节数都留着，因为被浏览器验收的是最后一版）：
`28,163,062`（2026-10-09 首次 GIT 构建，批 2 §3–§7 之前）→ `28,180,555`（同步批 2 §3–§7 后）→
**`28,180,843` = 含 §22 三处修正的最终版，也是下面 12/12 验收实际跑的那一份**；
`SPEC OK：收集 hcis 子模块 125 个，必需项全部在场`；
**新鲜度用哈希证明**（打进包里的 bundle 的 md5 == `histora-instrument/dist/assets/index-EqcaCsab.js`
的 md5，不是靠 mtime 猜）。
双击实例实测：`/api/storage/identity` → `MEASURED_MATCH 3/3`、`consistent=true`、
`root_agreement=MATCH`；`/api/gates` runtime 6 条 = 3 SUCCEEDED / 2 DEGRADED（philology 未挂载、
适配器 7/13 未就绪且**点名**）/ 1 NOT_MEASURED；真浏览器逐路由 **12/12 PASS、0 failed**，
3 条参数化屏如实 `SKIPPED_NO_DATA`（该实例是空工作区，不编造 id）。
旧包保留为 `desktop/dist_prev_20261010/`（没有删）。

## 17. Code Lock

`verify_code_lock.py` → `{"status":"PASS","errors":[]}`，15 个 Level-A 文件哈希与清单一致。
本批未改任何 Level-A 文件（新逻辑放在 `hcis/storage/identity.py`、
`hcis/api/routes/*`、`hcis/services/coverage.py`）。

## 18. Bootstrap

`verify_bootstrap.py` → `{"status":"PASS","errors":[]}`，
用独立 `HCIS_APP_CONFIG_DIR=D:\AUDIT_E2\bootstrap_cfg` 与
独立 `HCIS_WORKSPACE_ROOT=D:\AUDIT_E2\bootstrap_ws`。

## 19. Visual Golden diff

`VISUAL_GOLDEN_DIFF.md`：16 行逐屏差分（含 StatusStrip 与全站运行形态），
每行 Category 只取 `ANTI_FABRICATION_REQUIRED / BACKEND_CONTRACT_REQUIRED /
EMPTY_STATE_REQUIRED / BUG_FIX / ACCESSIBILITY / PACKAGING_RUNTIME_REQUIRED` 之一。
无一行以"更好看/顺手优化"为理由；Phase D 的 token、球体布局、图例、面板层次、
状态 chip 双编码均未改动。

## 20. Remaining gaps（45 条全部在册，未删除）

```
FIXED 12 · PARTIALLY_FIXED 10 · NOT_IMPLEMENTED 19 · BLOCKED_CONTRACT 3 · BLOCKED_EXTERNAL 1
机械复查 11 项全部可重现
```
仍开放且影响可读能力的主要项：GAP-E12（run diff 只 POST）、E13（golden 明细取不回）、
E14（cell 不自带 calculation_id/rule_version/computed_at）、E19（观测过滤参数被静默忽略 —
**当前无任何生产 UI 走这条参数路径**，故不构成在用界面上的假绿，但已登记为危险形态）、
E20（候选行被删时 500）、E21（未知 variant group 返回 200+null）、
E26（全局图快照 53,217,124 字节无 limit）、F-2（philology 长期 mounted:false）、
G-C1/G-S1/G-D1/G-H4/G-E1/G-K1/G-MEM1（无写入者/无端点/无分页）。

## 21. RC1 deferred

| Gap | 为什么只能推 |
|---|---|
| GAP-E3 12 维度落库 | 需要改 `domain/models.py` / 枚举 = Level A |
| GAP-E22 / G-J1 作业起止与产物 | 同上（`jobs` 实测无这些列） |
| GAP-E23 / G-H2 `hypothesis_type` | 同上（`hypotheses` 实测无该列） |
| GAP-E14 / G-CV1 cell 自证计算世代 | 外键列属 Level A；成员与等级理由已由新出口自证 |
| GAP-E15 / G-M1 地名几何 | 外部底图数据与授权（WHG/CHGIS）；内部 gazetteer records=4 且 `pool_origin=DEMO_SEED_ONLY` |
| GAP-E26 全局图 limit | 非核心：球已按作用域加载并显名"视图截断" |
| GAP-E6 quantities 置信度 | 本工作区 quantities 实测为空，无从证实也无从证伪 |
| 桌面 exe 的 OCR 链 | paddle/paddleocr/cv2 约 500MB 未打包 ⇒ 界面显式 UNAVAILABLE |

## 22. 结项后自查抓到的五件事（2026-10-10，都是实测不是推测）

结项口径没变（§23 的 CONDITIONAL PASS 仍然成立），但复量时抓到五个真问题，
其中三处是**我自己的量具**，一处是**我的测试越界改了用户机器状态**，
一处是**生成报告里写死的话**：

1. **`root_agreement` 恒红**（见 §15.1）——只朝一个方向过的检查，已改判据 + 补反向测试。
2. **`adapters` 门禁恒红且从未量到过任何东西**：`gates.py` 写的是
   `from hcis.adapters.registry import health_all`，而 `health_all` 是
   `AdapterRegistry` 的**方法**（registry.py:190），模块级入口是 `get_registry()`。
   ⇒ 每次必然 `ImportError`，源码跑与打包跑**两侧同报**（ Differential 证据：
   `127.0.0.1:18971` 源码实例与 exe 实例的 reason 完全一致），所以不是打包问题而是产品缺陷。
   已改为 `get_registry().health_all()`，并按真实形状取 `detail.components`（原先还假设它是扁平 dict）。
   修后实测：exe 里这一条现在给出 **`未就绪 7/13：deezymatch、external_benchmarks、
   internal_place_resolver、mapreader、mineru、paddleocr …`** —— 有分子分母、有名字，能反证。
   配套测试 `test_adapters_gate_measures_instead_of_always_import_error` 断言
   "状态与 READY 计数互证"，并且**不写死状态词表**（我第一版按 grep 到的两个值断言闭集，
   被真实数据打回：现场还有 `DEGRADED`、`RESOURCES_MISSING`）。gates 文件 **18 passed**。
   异常分支的状态从 `DEGRADED` 改成 `FAILED`：量具自己坏了不该长得像"测出了降级"。
3. **测试套件把用户机器上的全局配置指针改写了**（P1，我自己的测试造成）：
   `%APPDATA%\HCIS\app.json` 里 `components.database` 指向
   `C:\Users\…\Temp\pytest-of-手艺人\pytest-403\test_full_read_returns_real_by0\历史 workspace 测试\…`
   （一个早已消失的 tmp 工作区），`storage_state` 是 `IDENTITY_MISMATCH`。
   写它的不是某个"没隔离的测试"那么轻：产品码有**四条**会落全局指针的路径
   （`StorageRuntime.initialize/adopt/relocate/_record_error` 都调 `save()`），
   而 `tests/conftest.py` 从头到尾**没有任何** `HCIS_APP_CONFIG_DIR` 隔离 ——
   尽管该文件第一句 docstring 就承诺 "no test can touch a real user workspace"。
   处置三件：
   - 用产品自己的 `LocalWorkspaceManager._marker_components` 从真 marker 重写指针
     （`workspace_id` 由被污染的 `74f72c14…` 复原为 `cdb97444…`，组件路径 6/6 存在），
     受损文件先备份为 `%APPDATA%\HCIS\app.json.damaged-20261010.bak`，脚本
     `histora-instrument/scripts/repair_global_pointer.py`。
   - `tests/conftest.py` 加会话级 autouse 守卫 `global_pointer_untouched`：
     先把真实指针字节快照 → 强制 `HCIS_APP_CONFIG_DIR` 到会话 tmp → 收尾**比对字节**，
     不一致即整个会话红。
   - 校准这个守卫**不是恒绿**：临时插一个故意绕过 env、直接给真实文件尾append 3 字节的探针，
     守卫如实报 `before=852B after=855B` 红；随后从快照还原、删除探针文件。
   - 后果复核：全量套件两次跑完后 `app.json` 仍是 `sha256[:16]=89e4adce425ade5f`（与修复后快照一致），
     身份端点从"被污染造成的 3/3 MISMATCH"回到真值——exe 实例 `MEASURED_MATCH 3/3`。
     这条也解释了 §6 里 `2/3 PARTIALLY_MEASURED` 与后来 `3/3` 的差别：
     **指针文件在不在**是第三个变量，之前那次量到的是"指针尚未被写过"的机器状态。

4. **台账重建脚本会把"连不上后端"当成"量到不合格"**（写坏了已登记的处置）：
   `scripts/phase_e_gap_status.py` 的判据是 `"FIXED" if st == 200 else "NOT_IMPLEMENTED"`，
   而 `http_json` 在传输失败时返回 `st=None`。我按清理计划停掉审计后端之后再跑这个脚本，
   它就把 7 条 FIXED **静默改写**成 NOT_IMPLEMENTED（FIXED 12→5），还顺手把
   `checks_failed` 填了 7 条 —— 台账从"量出来的"变成"没后端猜出来的"。
   修法：区分"传输失败"与"HTTP 非 200"，前者记进 `TRANSPORT_FAILURES` 并
   **写盘前一律拒绝**（`/health` 预检 + 收尾二次拦截），处置表保持上一份真量测的结果；
   校准这个新守卫时又暴露它自己的假阳性：二进制字节出口的响应被 `json.loads` 拒掉，
   被判成"连不上"而 BLOCKED —— 已改用只取状态码的 `http_status()`，
   并把 JSONDecodeError 归为"探针形状错"而不是"没量到"。
   重跑（对活着的 `:18973`）后处置表回到登记的基线：
   **FIXED 12 / PARTIALLY_FIXED 10 / NOT_IMPLEMENTED 19 / BLOCKED_CONTRACT 3 / BLOCKED_EXTERNAL 1，
   45 条、11 项机械复核 0 失败、transport_failures=[]**。
5. **生成式报告里有一句写死的话**：GAP-E16 的证据固定印着"本实例是副本工作区 ⇒ 按设计 403"，
   这句话在副本实例上成立、在原件实例上是假的（同一探针在原件工作区量到的是 200）。
   改成按本次实测生成：现在写的是
   `content → 200（本实例直接给原件字节：8109994 字节）`，403/410 才走拒绝话术。

五处都在 Level B（`verify_code_lock.py` 改后仍 `PASS`，15 个锁定文件哈希未动）。
指针修复后的当前工作区实测（`:18973`）：`/api/storage/identity` →
**`MEASURED_MATCH 3/3`、`consistent=true`、`root_agreement=MATCH`**，三票同值 `cdb997…`→
`cdb97444…`；`/api/gates` 的 `real_run_gate_report` 仍是 `NOT_MEASURED`（不继承旧 PASS 的行为没变）。


## 23. Final decision

# **PHASE E STATUS = CONDITIONAL PASS**

满足的（全部为审计树实测）：反伪造 FAIL=0 且 WARN 全处置、合成历史对象=0、
伪造出处/locator/置信/门禁态=0、全量套件两次 0 失败、契约 0 失败、
证据链断点=0、浏览器走查 0 失败、真数据进 DOM 有证、工作区身份诚实、
门禁作用域诚实、Reader 原件字节可用且安全、定位反查诚实、Coverage 诚实、
Code Lock PASS、Bootstrap PASS、clean-copy 审计 PASS、clean-build EXE PASS。

不给无条件 PASS 的原因（都是**已登记的 RC1 gap 或外部依赖**，且每一条都不产生假数据、
不破坏 Evidence First、不泄漏隐私、不误写他人工作区、不留死证据链）：
3 条 BLOCKED_CONTRACT（需 Level A）、1 条 BLOCKED_EXTERNAL（需外部底图与授权）、
19 条 NOT_IMPLEMENTED 的读侧出口缺口。

转无条件 PASS 的最小工作集：
1. Owner 批准 Level A 提案（E3 / E22 / E23 的列与枚举）；
2. Level B 补齐 E12 / E13 / E19 / E20 / E21 / E26（都不需要动领域语义）；
3. 地名几何的外部数据源与授权落定（E15）。

## 保留的失败历史（不得从报告里消失）

批 1 浏览器 19/19 在跨源维度作废（CORS + 诚实空态造成假绿）；反伪造扫描器自身
1↔17 摆动后以 59/59 双侧校准纠正；PyInstaller 曾静默漏收全部可选路由；
`collect_submodules` 需要进程 sys.path 而非 `pathex`；`tsc -p tsconfig.json`
在本工程是空转（应使用 `tsc -b --force`，改正后立刻暴露一个未定义标识符）；
Evidence ID 曾是 `ev:`/`claim:` 伪主键；FactCandidate→Evidence 断链曾被误归因为
"数据状态"；半搬迁副本会静默使用原树数据库；**而我为了抓最后那条问题写的
`root_agreement` 检查自己就是恒红的**（按"组件必须在解析根内"判，撞上真机合法的平级布局，
原树与审计树一起被报 `MISMATCH`，嵌套布局的测试却全绿），2026-10-10 复量三个真实实例才发现，
改判据 + 补反向测试后才可用（§15.1）。同一轮还纠正了我报告里两处不实表述：
把该实例写成 `MATCH`（当时实量是 `MISMATCH`），以及把端点标签数 `17` 当成 `17/19` 的分数。
6. **两条恒红量具 + 一次把处置表改坏的重建**（2026-10-10，详见 §22）：
   `root_agreement` 按"组件必须在解析根内"判，在每个正常实例上恒红；
   `adapters` 门禁 import 了不存在于模块级的 `health_all`，从第一天起就只会报 ImportError；
   台账脚本把"后端连不上"当成"量到不合格"，停掉审计后端后跑一次就把 7 条 FIXED
   静默改成 NOT_IMPLEMENTED（FIXED 12→5），已改成"传输失败一律拒绝写盘"并重新量回基线
   （FIXED 12 / PARTIALLY 10 / NOT_IMPLEMENTED 19 / BLOCKED_CONTRACT 3 / BLOCKED_EXTERNAL 1，
   11 项复核 0 失败）。
7. **我的测试套件改写了用户机器上的全局指针**（`%APPDATA%\HCIS\app.json` 被写成 pytest
   临时工作区，`storage_state=IDENTITY_MISMATCH`），原件备份为
   `app.json.damaged-20261010.bak`，已从真 marker 复原并加了会话级字节比对守卫
   （校准过：故意 append 3 字节会被判红；两次全量套件跑完哈希不变）。
   `tests/conftest.py` 的 docstring 原本写着 "no test can touch a real user workspace"，
   而它并没有实现 —— 这句话现在是**被测出来的**，不是声明的。
