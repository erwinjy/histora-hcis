# HCIS RC0 — Model Control Report

锁定契约未改：`model_control/contracts.py`（`ModelProvider` 6 方法、`ModelCapabilities`、
`ProviderHealth`、`SecretStore`）与 `tests/acceptance/test_model_privacy.py` 保持原样且通过。

## 1. 真实 Provider 与模型发现（实测）

Ollama 运行于 `127.0.0.1:11434`，`/api/tags` 实测发现 **5 个模型**：

```
orcarouter/Qwen3.8-27B-Uncensored:q4_K_M   (27.3B, capabilities: completion/vision/tools/thinking)
qwen3.8:27b
smtek/Qwen3.8-27B:Q3_K_XL-16gb
qwen3:8b
moondream:latest
```

发现链路：`ModelRegistry.check_provider_health()` → `discover()` → 写入 `ModelProfile`
（`capabilities_json` + `capability_source`，来源可为 PROVIDER_METADATA / BUILT_IN_REGISTRY /
USER_OVERRIDE / CAPABILITY_PROBE）。

## 2. 真实调用与计量（非代理证据）

`scripts/real_corpus_run.py` 用 `ModelControlService.run_task("ENTITY_EXTRACTION", ...)`
对两个已安装模型各发起一次**真实**结构化抽取（LOCAL_ONLY 隐私档位）：

| model | status | profile | usage |
|---|---|---|---|
| qwen3:8b | SUCCEEDED | mp-963463e6acf1ae9 | input 75 / output 39 tokens，`usage_unavailable=False`，request_id 记录 |
| moondream:latest | SUCCEEDED | mp-dbcb1e31f6e7f766 | input 139 / output 39 tokens |

`model_calls_recorded=2`（`ModelCall` 表实际行数）。定价未配置 ⇒ `estimated_cost=null`
（不伪造成本；provider 不返回 token 时须标 `usage_unavailable`）。

模型选择策略已记录而非隐藏：本机 27B 模型单次调用耗时数分钟，故运行脚本按 `_size_rank`
选较小模型，并把 `models_chosen_for_live_calls` 写入证据。

## 3. 隐私与硬门禁（实测）

- `ModelRouter.route(source_privacy="LOCAL_ONLY", ..., candidates=[CLOUD])` →
  `PermissionError: BLOCKED_PRIVACY_POLICY`（锁定 acceptance test + 服务级路径均覆盖：
  `tests/adversarial/test_item11_23_27_model_gateway_hard_rules.py`）。
- 真实语料 `privacy_class` 由 Vault 记录（LOCAL_ONLY / LOCAL_PREFERRED / CLOUD_ALLOWED），
  服务从 **Source 行**解析隐私，而不是信任调用方传参——防止另一入口绕过。
- 能力门在**发出请求前**判定（vision / embeddings / json_schema），并有测试断言 transport
  从未被调用。

## 4. 任务级路由

14 个 RC0 TaskClass（`core/enums_ext.TaskClass`，另留 2 个 FUTURE_*）支持
FIXED / PREFERRED_WITH_FALLBACK / AUTO；AUTO 次序为
privacy → capability → health → task policy → complexity → benchmark → context → cost/latency。
实测 `per_task_routing_local_only`：三个任务类在 LOCAL_ONLY 下均被路由到同一本地 profile
（唯一满足条件的本地模型），符合预期而非写死。

## 5. OpenAI 兼容 / 原生 Provider

- `OpenAICompatibleProvider`（自定义 base_url + API Key + `/models` 发现 + 不支持发现时手工
  Model ID，标 `discovery=manual`）由本地 stub 服务端到端验证：
  `tests/integration/test_model_control_openai_compat_stub.py`。
- **真实云端到端未达成**：本机无任何可用云 Key，且 `huggingface.co` 不可达、
  `www.loc.gov` / `api.si.edu` 返回 403（实测）。因此门禁 **G20/M2 记 `BLOCKED_EXTERNAL`**，
  不得计入 PASS。
- OpenAI native / Anthropic / Gemini / Custom 保留同一 `ModelProvider` 接口实现位；
  业务代码不直接 import 厂商 SDK。
- Secret 只存 `secret_ref`（`keychain://` / 文件加密 store），DB 普通字段无明文 Key。

### 5.1 Secret 存放位置的可答性（本轮补齐）

`GET /api/models/secrets/status` 是"我的 Key 到底存在哪、重启还在不在"的唯一回答处：
返回 `backend`（store 类名）、`scheme`、`persistent`、`providers_with_secrets`、逐 provider 的
`refs[{provider_id, scheme, ref}]` 与一句 `note`，**永不返回密钥值**。`persistent` 不是猜的：
它取自 `registry.secrets()`——即 registry 真正写入用的那个 store——而不是另外去读全局单例，
否则一旦有别的 store 被注入，端点就会描述一个并没有产生该 ref 的库。
本机默认 store 是 `CompositeSecretStore`（keyring 可用则优先，另含 file vault + in-memory 兜底），
实测 `persistent=true`。

门禁：`tests/integration/test_model_control_api_routes.py::test_secrets_status_reports_the_store_and_never_the_value`
**两侧都测**——注入 `InMemorySecretStore` 时必须翻成 `persistent=false` 且 `note` 含
"NOT persisted"，还原后必须 `persistent=true` 且警告消失；同时断言 ref 的 scheme 等于
`ref` 前缀（同一事实只有一个来源）、明文 Key 不出现在响应文本里。

修 UI 时发现三个真实断链（此前 Settings→Models 页面从未对接过真实端点）：

1. `api.putSecret()` 打的是 `PUT /api/models/secrets`——**该路由不存在**（真实路由是
   `PUT /api/models/providers/{id}/secret`，字段 `api_key`），所以从 UI 写 Key 必然失败。
2. 创建 provider 时表单把密钥放在 `secret` 字段，而 `ProviderCreate` 只认 `api_key`，
   Pydantic 静默忽略未知字段 ⇒ 密钥被无声丢弃，界面却显示成功。
3. `secretStatus()` 把响应喂给 `normalizeList()`，而该 payload 的数组键叫 `refs`、不在
   `normalizeList` 的键清单里 ⇒ 恒返回 `[]`，Secret 状态表永远空白；表格还在读根本不存在的
   `configured/source/hint` 三列。另外密钥输入框是 `type="text"`（明文可见），现改 `password`。

三处均已改：路径/字段对齐真实契约，`SecretStatus` 按真实 payload 渲染 store 名、
持久性 Chip、ref 清单与后端给出的 `note`，写 Key 的表单标题与提示直接引用该 store，
不再硬写"OS keyring"。`npx tsc --noEmit` 干净。

## 6. 预算、Fallback、Benchmark

- 预算：daily / monthly / per-task 上限与 `cloud_allowed=False`、`local_only_mode` →
  超限时 `BLOCKED_BUDGET_POLICY`，在 dispatch 前拦截（有测试）。
- Fallback：有界、隐私同级或更严、记录 `fallback_from` 与原因；不做无限重试。
- AUTO 路由**换掉策略里指定的 primary 时必须留痕**：`_record_primary_fallback()` 把
  `from/to` 的 profile、model、tier、原因（`PRIMARY_NOT_REGISTERED_OR_DISABLED` 或
  `PRIMARY_<health>`）、privacy/task 同时写进 `result.escalation_log` 和
  `diagnostics.policy_primary_skipped`。此前 AUTO 会静默用一个不健康的本地模型顶替 primary
  并仍报 SUCCEEDED——任务没错，但运营者看日志时无法知道自己指定的模型根本没被调用。
- 能力旗标不许被推断出来：`_default_extras()` 只保留声明值，`rerank/streaming/batch`
  未实测一律 `False`（本构建无任何 provider 实现流式），于是要求 streaming 的任务在
  能力门（M4）被挡住，而不是拿到一个兑现不了的传输承诺。
- Benchmark：`model_control/benchmark.py` + GoldenCorpus 联动，产出 per-model
  valid-JSON% / 抽取准确度 / 延迟 / 失败率 / hallucinated-locator 计数；benchmark 分数只用于路由，
  不当作历史真值。

## 7. 可审计性（M8/M10）

派生对象经 `ExtractionRun`（model_id / provider / prompt_version / rule_version /
parser_version / extraction_schema_version / application_version）+ `DerivedState.generation`
标注。本轮修复：派生主键纳入模型/prompt 身份，因此换模型会**新建一代派生**，
旧代仅被标 `is_stale + current_ref`，绝不覆盖——否则"换模型后旧结论去哪了"无法回答。

## 8. 已知未达标（本轮实测口径）

确定性套件在 AUDITOR 干净副本里跑到 **637 通过 / 0 失败 / 0 跳过**（`pytest -q -rs`，无 SKIPPED 行），
其中 Model Control 相关：`tests/acceptance/test_model_privacy.py`（锁定）、
`tests/acceptance_additive/test_model_control_gates.py`、
`tests/adversarial/test_item11_23_27_model_gateway_hard_rules.py`、
`tests/integration/test_model_control_{gateway,api_routes,ollama_live,benchmark_live,openai_compat_stub}.py` 全部通过。
此前"仍有失败项"的描述已随实现收口而作废（量具未变，代码已变，故旧数字不再引用）。

仍真实存在的缺口，不写成本轮通过：

1. **真实云端 OpenAI 兼容端点未跑通**（本机无任何可用云 Key；`huggingface.co` 不可达、
   `www.loc.gov` / `api.si.edu` 实测 403）⇒ Gate I / M2 记 `BLOCKED_EXTERNAL`，只有本地 stub 测试覆盖。
2. **流式与批量传输不存在**：没有 provider 实现 `stream()`，旗标只记录声明值（见 §6），
   要求 streaming 的任务在能力门被拦下——这是能力缺口，不是环境问题。
3. **thinking 型小预算返回空 content** 被如实记为失败（`EMPTY_OUTPUT`），不冒充成功；
   模型选择策略把 `models_chosen_for_live_calls` 写进证据，27B 模型因单次耗时数分钟未被选为实调模型。
4. `GET /api/models/secrets/status` 的持久性由**当前 store 类**决定：本机默认 `CompositeSecretStore`
   ⇒ `persistent=true`；若用户把 store 注入成纯内存，端点必须翻成 `PROCESS_LOCAL` 并警告（测试两侧都钉住）。
