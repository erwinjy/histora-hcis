# HCIS Model Control Center — Source of Truth

Model Control Center 是 HCIS 一级基础设施，不得简化成“一个 API Key 输入框”。

## 1. Provider Types

必须支持：

### Local
- OllamaProvider
- OpenAICompatibleLocalProvider
  - LM Studio
  - vLLM
  - llama.cpp server
  - 其他兼容服务

### Cloud
- OpenAICompatibleProvider
- OpenAIProvider hook
- AnthropicProvider hook
- GeminiProvider hook
- CustomProvider hook

RC0 强制真正实现：
- OllamaProvider
- OpenAICompatibleProvider
- MockProvider

其余原生 Provider 至少保留 Adapter contract，可在后续版本实现。

## 2. Provider Profile

每个 Provider Profile 必须独立保存：

- provider_id
- display_name
- provider_type
- base_url
- auth_type
- secret_ref
- organization/project optional
- local_or_cloud
- enabled
- timeout
- max_concurrency
- rate_limit settings
- created_at
- updated_at

API Key 不得明文保存在数据库普通字段。
优先：
- OS keychain / credential vault
- encrypted local secret storage

数据库只保存 `secret_ref`。

## 3. Model Discovery

### Ollama
必须支持：
- 自动查询本地已安装模型
- 显示 model name
- size/parameter info（若 provider 返回）
- modified_at
- capability probe
- pull status（只读发现即可；是否支持 pull 可后续）

### OpenAI-compatible
必须支持：
- `/models` 自动发现（若 API 支持）
- 若不支持，允许用户手工添加 Model ID
- 手工添加时标 `discovery=manual`

## 4. Model Profile

每个模型独立保存：

- model_profile_id
- provider_id
- model_id
- display_name
- enabled
- local_or_cloud
- context_window
- max_output_tokens
- supports_text
- supports_vision
- supports_structured_output
- supports_json_schema
- supports_tools
- supports_embeddings
- supports_rerank
- supports_reasoning
- supports_streaming
- supports_batch
- cost_input_per_million optional
- cost_output_per_million optional
- privacy_class
- benchmark scores
- last_health_check
- status

能力信息来源可为：
- provider metadata
- built-in registry
- user override
- capability probe

必须记录 `capability_source`。

## 5. Task Classes

至少定义：

- DOCUMENT_METADATA
- STRUCTURE_RECONSTRUCTION
- ENTITY_EXTRACTION
- ENTITY_RESOLUTION
- TIME_NORMALIZATION
- PLACE_RESOLUTION
- EVENT_EXTRACTION
- CLAIM_EXTRACTION
- SOURCE_CRITICISM
- VARIANT_ANALYSIS
- CONFLICT_ANALYSIS
- TABLE_SEMANTIC_MAPPING
- PROXY_INTERPRETATION
- RESEARCH_SYNTHESIS
- FUTURE_CAUSAL_REASONING
- FUTURE_COUNTERFACTUAL

## 6. Task Routing Modes

每个 Task Class 支持：

### FIXED
固定模型。

### PREFERRED_WITH_FALLBACK
首选模型失败后按 fallback chain。

### AUTO
Model Router 根据：
- capability
- privacy
- local/cloud policy
- task complexity
- context requirement
- benchmark score
- latency
- cost
- availability
- recent failure rate

自动选择。

## 7. Privacy Rules

SourceVersion 可有：

- LOCAL_ONLY
- LOCAL_PREFERRED
- CLOUD_ALLOWED

Model Router 必须硬限制：

### LOCAL_ONLY
禁止：
- cloud LLM
- cloud embedding
- cloud OCR
- cloud rerank

无本地合适模型时：
`BLOCKED_PRIVACY_POLICY`

不得偷偷 fallback 到云端。

## 8. Complexity Escalation

允许：

```text
Tier 0 deterministic
↓
Tier 1 small/local
↓ confidence low
Tier 2 stronger local / medium cloud
↓ unresolved
Tier 3 strongest permitted model
```

每次 escalation 必须记录原因。

## 9. Capability Gate

任务发送前必须检查：

例如：
- Vision task → supports_vision
- JSON Schema extraction → supports_json_schema or validated repair path
- Embedding → supports_embeddings

能力不匹配不得直接调用后再猜结果。

## 10. Model Health

每个 Provider/Model：
- reachable
- auth valid
- latency
- model available
- structured output test
- context/basic completion probe

状态：
- READY
- DEGRADED
- UNAVAILABLE
- AUTH_ERROR
- RATE_LIMITED
- CAPABILITY_MISMATCH

## 11. Fallback

Fallback 必须：
- 同隐私级别或更严格
- 满足能力要求
- 记录 fallback reason
- 不造成无限重试

## 12. Usage Accounting

每次调用记录：

- request_id
- task_class
- provider
- model
- source refs
- local/cloud
- input tokens
- output tokens
- cached tokens optional
- latency
- estimated cost
- status
- retry_count
- fallback_from
- prompt/rule version
- created_at

若 Provider 不返回 token：
- 标 `usage_unavailable`
- 不得伪造精确 token。

## 13. Cost Control

允许用户设置：
- monthly budget
- daily budget
- per-task max cost
- cloud disabled
- local-only mode

超预算：
`BLOCKED_BUDGET_POLICY`

## 14. Model Benchmark

HCIS 应支持小型内部 benchmark corpus：

测试：
- entity extraction
- entity resolution
- claim extraction
- hearsay classification
- structured output validity
- historical Chinese text understanding

保存：
- accuracy-like score
- JSON validity
- latency
- cost
- failure rate

Auto Router 可引用 benchmark，但不得把 benchmark score 当历史真值。

## 15. Model Settings UI

Settings → Models：

### Providers
- Add Provider
- Edit
- Enable/Disable
- Test Connection
- Secret status

### Local Models
自动显示 Ollama models。

### API Models
显示 provider model list/manual models。

### Routing
表格：
Task Class | Mode | Primary | Fallback | Privacy | Notes

### Usage
- today tokens
- today cost
- per model
- per task
- failure/fallback rate

## 16. Auditability

任何派生 Claim / Entity / Event 等必须能显示：
- 哪个模型生成
- provider
- model version/name
- prompt/rule version
- extraction_run_id

换模型后旧结果不能“神秘改变”，必须通过 Reprocess/Recalculate 创建新派生版本。
