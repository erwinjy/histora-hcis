# CONTRACT_CHANGE_PROPOSAL — Phase E（等待 Owner 审批，未实施）

按 `CODE_LOCK_POLICY.md:31-40`，触碰 Level A 必须提案并等待明确接受。
**本阶段没有修改任何 Level A 文件**；`scripts/verify_code_lock.py` 与 `verify_bootstrap.py` 在本轮结束时仍为 PASS。

提案范围只有两项，都是"补列"，**不改任何既有列名、表名、语义或枚举**。

---

## 提案 1 — 给 `Job` 增加真实起止时间与产物清单（对应 GAP-E22 / 旧 G-J1）

**1. Blocker（挡住什么）**
`GET /api/jobs`、`GET /api/jobs/{job_id}` 的 `started_at`/`finished_at` **恒 null**、`artifacts` **恒 `[]`**
（`api/routes/jobs.py:87,133` 显式写死，并附 `started_at_note`）。
受影响界面：`/tools/acquisition` 作业卡、`/tools/audit`、`/tools/runs` 产物区。
Phase E §23 要求"派生重置后 UI 不显示 stale cache"、§25 要求逐路由走查——没有真实起止时间就无法区分
"作业在跑"与"作业早就跑完"。

**2. 为什么现有契约不支持**
`domain/models.py:335-341` 的 `Job` 只有 `id, job_type, status, payload_json, error_json, created_at`。
真实时间戳只存在于 `JobEvent.created_at`（`domain/models_ext.py:567-575`）。
理论上前端可以用 `min(events[].at)` 当开始时间——但那是**用事件流反推作业生命周期**：
① 事件可能缺失（`/api/jobs/{id}/events` 对不存在的 job 返回空数组而非 404）；
② 用前端时间差冒充后端耗时正是既有硬规则禁止的行为（`KNOWN_LIMITATIONS` 与 UI 规范都写明"禁止用前端时间差冒充后端耗时"）。
所以这不是"绕一下就行"，是缺列。

**3. Schema migration**
- Alembic **新增一个 additive 迁移**（沿用 `0002` 之后的编号，不动 `0001` 锁定迁移）：
  `jobs.started_at DATETIME NULL`、`jobs.finished_at DATETIME NULL`、`jobs.artifacts_json JSON NOT NULL DEFAULT '{}'`
- 三列全部可空/带默认 ⇒ 老库直接升级，无需回填
- 写入点：`workers/engine.py` 在状态进入 RUNNING 时写 `started_at`，进入终态时写 `finished_at`；
  产物由各 stage 的 `stage_results` 汇总写入 `artifacts_json`
- 读侧：`api/routes/jobs.py:87` 改为取真实列，取不到仍返回 `null` + 保留 `started_at_note`（**向后兼容关键**）

**4. Backward compatibility**
- 响应**只加键不改键**，`started_at/finished_at/artifacts` 三个键名与语义不变（从"恒空"变成"可能非空"）
- 现有消费方（`hcis/frontend/src/api/client.ts`）读这三个键的代码不需要改；
  其 `started_at_note` 分支仍可能命中（历史 job 就是 null），因此**不能删该字段**
- `TERMINAL_*_STATUSES` 等枚举不动 ⇒ 不触碰 `core/enums.py`（Level A 的另一文件）

**5. Test changes**
- 新增单测：job 进入 RUNNING → `started_at` 非空且单调；进入 SUCCEEDED/FAILED → `finished_at` 非空且 ≥ `started_at`
- 新增**两侧差分**测试：老 job（无事件、列为 NULL）响应仍是 `null` + note；新 job 响应带真实时间
- 新增回归：`/api/jobs/{id}/events` 与 `started_at/finished_at` 一致性（事件首末时刻必须落在区间内）
- 既有 Acceptance test 不删不改（`CODE_LOCK_POLICY.md:9`）
- 派生重置回归（§23）：`POST /api/derived/reset` 后重跑 pipeline，新 job 必须带时间戳，旧 job 时间戳不被改写

**6. Rollback**
- 该迁移只做 `add_column`，回滚 = `drop column`（SQLite 需重建表；因此回滚脚本用"新建表 + 拷贝 + 改名"，
  且必须在 `PRAGMA foreign_keys=ON` 下按既有 `fix_derived_delete_order.py` 教训排序）
- 回滚后 `api/routes/jobs.py` 的读侧要一并回退到写死 null —— 因此**读侧改动必须放在同一 PR**，
  避免"列已删但代码还在读"的半吊子状态

**风险**：低。纯 additive，无既有语义变化。

---

## 提案 2 — `Hypothesis.hypothesis_type` 要么落库、要么删参数（对应 GAP-E23 / 旧 G-H2）

**1. Blocker**
`ResearchService.add_hypothesis(..., hypothesis_type="CAUSAL")`（`services/research.py:58-59`）接受该参数，
但构造 `Hypothesis(...)` 时完全没用它（`:74-76`），表也无该列（`domain/models.py:236-243`），
且**没有任何读端点返回它**。结果：`/rq/:id` 的假说卡无法显示假说类型；
而 `POST /api/research/hypotheses` 会**假装接受了**一个被丢弃的字段——这是接口层面的静默失真。

**2. 为什么现有契约不支持**
`evidence_json` 只有 `supporting/contradicting/missing/alternative_hypotheses` 四桶，
`status` 是评估状态，`falsification_conditions` 是条件列表。没有一处能表达"这是因果型/机制型/叙事型假说"。
把它塞进 `evidence_json` 是**滥用现有列**（该列语义已定），所以只有两条路：补列，或删参数。

**3. Schema migration（方案 A：补列）**
- additive 迁移：`hypotheses.hypothesis_type VARCHAR NULL`
- 写入：`services/research.py:74-76` 构造时带上；读侧 `services/research.py:162-164` 返回该键
- 取值集合**复用现有词表**（若 `core/enums_ext.py` 已有假说类型枚举则引用它；**不新建 enum**，
  以免触碰 `core/enums.py` 的 Level A 边界）——若不存在该枚举，则本列先按自由字符串 + 校验白名单实现，
  并在下一版决定是否升为 enum（那是**另一次提案**）
- **方案 B（更省）**：删掉 `hypothesis_type` 参数与 route 传参（`api/routes/research.py:53`），
  接口不再假装接受。方案 B **不触碰 Level A**，只需改 service/route

**4. Backward compatibility**
- 方案 A：响应加键；POST 请求体不变 → 兼容
- 方案 B：**破坏性**——已有调用方若真的传了这个字段，行为从"静默丢弃"变成"字段被忽略且不再声明"，
  语义上其实没变（本来就被丢），但 OpenAPI schema 会变

**5. Test changes**
- 方案 A：造一条 hypothesis，断言 `hypothesis_type` **存进去并取得出来**（当前代码写不进去，测试必然先红——
  这正是它该被抓住的原因）；再加"同一问题下不同类型假说"的区分测试
- 方案 B：断言请求体里带 `hypothesis_type` 时返回 422 或被显式忽略（**必须二选一，不许保持"收了就丢"**，
  与旧报告 G-H2 的措辞一致）
- 两者都要跑全部 Acceptance + Adversarial（`CODE_LOCK_POLICY.md:38`）

**6. Rollback**
- 方案 A：`drop column`（同 SQLite 重建表流程）；读侧回退
- 方案 B：纯代码回退，无迁移

**我的建议**：**先走方案 B**（不碰 Level A、立刻消除静默失真），把方案 A 留到真的需要按类型区分假说的研究场景再说。

---

## 需要 Owner 拍板的三件事

1. 提案 1（Job 三列）：**批准 / 拒绝**。不批则 Phase E 相关字段永久显示"未记录"（UI 已按此实现）。
2. 提案 2 走 **方案 A（补列，Level A）** 还是 **方案 B（删参数，非 Level A）**。
3. GAP-E9（门禁状态要不要开 `GET /api/gates`）：批则 UI 可显示实时门禁；不批则底部状态条改为
   "结论来自交付报告，非本工作区实时状态"的静态免责文案（我已按不批实现）。

未获答复前，我按**最保守路径**继续：不改任何 Level A 文件，上述字段一律显示"未计算/未记录"。
