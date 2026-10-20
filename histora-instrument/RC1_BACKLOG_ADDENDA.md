# RC1 BACKLOG ADDENDA（Phase F 封板之后新增，不属于 RC0 交付物）

Owner 裁决（2026-10-11）：RC0 保持封存，`RC0_RELEASE_STATUS = PASS`；
**不为本项改动 RC0 的源码、manifest、EXE 或 final seal**。
本文件因此是**新增文件**，而不是对已封板 `RC1_BACKLOG.md` 的编辑 ——
后者被 `RC0_RELEASE_MANIFEST.json` 逐文件摘要收录，改它就等于改封板物。

> 事实澄清（免得这里被当成"已经登记过了"）：Owner 要求"保留既有的 RC1_BACKLOG 条目"，
> 但 `RC1_BACKLOG.md` 在封板时**并没有**这一条；它当时只出现在
> `PHASE_F_RC0_CLOSURE_REPORT.md` §16 与审计信封
> `reports/rc0_independent_audit.json → notes.A6_label_token_not_pinned`。
> 本 addendum 是它的正式登记处。

---

## A1. 隐私阻断的"呈现合同"要有回归测试（RC1 开工首批）

现状（RC0 实测）：隐私**决策**本身有测试钉住 —— 把 `model_control/router.py` 的
LOCAL_ONLY 判据改成 `return False` 后，`tests/acceptance/test_model_privacy.py`
立刻 `1 failed`。缺的是**给读者看的那一层的合同**：把
`BLOCKED_PRIVACY_POLICY` 这个串整体改名（例如改成 `ALLOWED_BY_ATTACK`）时，
验收测试仍然 rc=0。也就是说"被隐私策略挡下"这件事的呈现方式没有被测住，
可以被悄悄改写成 `PROVIDER_ERROR` / `UNAVAILABLE` / 通用失败而不被发现。

### 验收标准（六条，逐条要能各自变红）

1. **决策仍被挡**：`LOCAL_ONLY` + 存在可用云端候选时，路由决策仍是 blocked
   （这条已有，保留）。
2. **稳定的 `reason_code`**：决策/台账里的机器可读原因码恒为
   `BLOCKED_PRIVACY_POLICY`（按名断言，不许"任意非空字符串"）。
3. **读者可见消息非空**：面向读者的 message 去空白后长度 > 0，且不是 `"null"`、
   `"None"`、`"{}"` 之类的假非空。
4. **呈现语义类别仍是"隐私策略阻断"**：判定要落在语义类别上（例如
   `presentation_category == PRIVACY_POLICY_BLOCKED`），而不是比对一句中文原文。
5. **不许退化成别的类别**：同一用例要断言它**不是** `PROVIDER_ERROR`、
   不是 `UNAVAILABLE`、不是通用 failure —— 把类别改成这三个中的任意一个，
   测试必须按名变红（三条各自校准）。
6. **不锁完整本地化句子**：除非该确切文本被显式声明为公开合同
   （写进契约文档并标注"逐字承诺"），否则测试**不得**断言完整译文；
   只锁语义类别 + 原因码 + 非空。

### 落地位置（不改 Level A）

- 生产侧：`hcis/backend/hcis/model_control/router.py`（决策与原因码）、
  `hcis/backend/hcis/api/routes/model_control.py`（对外呈现与台账读取）。
  若需要新增一个语义类别字段，先在 `api/contracts.py` 之外以读侧派生字段落地；
  要把它升成契约字段则属 **Level A** ⇒ 必须另提
  `CONTRACT_CHANGE_PROPOSAL.md`，未批准前不许改。
- 测试侧：扩展 `tests/acceptance/test_model_privacy.py`（该文件在 Code Lock 的
  15 个锁定文件里 ⇒ 属于 Level A）。**因此本项要动它之前先走契约变更流程**；
  或者把新用例放在 `tests/integration/` 下的新文件里（Level B/C），
  用生产入口而非私有 slot。
- 门禁侧：加一条双向标定进 `scripts/verify_rc0_privacy_gate.py` 的同类门
  （改名原因码 ⇒ 必红；退化成 `PROVIDER_ERROR` ⇒ 必红；正常情形 ⇒ 绿）。

### 不许做的事

- 不许为了"有测试"而把断言写成 `assert reason` 这种真值检查（恒真）。
- 不许把完整中文句子写进断言，然后在译文变化时改测试 —— 那是把呈现细节
  伪装成合同。
- 不许回头改 RC0 的任何封板物来"顺手补上"。
