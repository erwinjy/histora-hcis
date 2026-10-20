# Model Control Data Model

## ProviderProfile
- id
- name
- provider_type
- base_url
- secret_ref
- locality: LOCAL/CLOUD
- enabled
- timeout_ms
- max_concurrency
- config_json

## ModelProfile
- id
- provider_id
- model_id
- capabilities_json
- context_window
- max_output_tokens
- pricing_json
- benchmark_json
- status
- capability_source
- last_checked_at

## TaskRoutingPolicy
- task_class
- mode
- primary_model_profile_id
- fallback_model_profile_ids[]
- privacy_requirement
- min_capabilities
- max_cost
- complexity_thresholds

## ModelCall
- request_id
- extraction_run_id
- task_class
- provider_id
- model_profile_id
- source_refs
- input_tokens
- output_tokens
- latency_ms
- estimated_cost
- status
- error_code
- retry_count
- fallback_from
- prompt_version
- created_at

## ModelBenchmarkRun
- benchmark_id
- model_profile_id
- benchmark_version
- metrics_json
- run_at

## Secret Handling
API secret content must not live in ModelProfile/ProviderProfile plain text.
Use secret_ref to OS credential store/encrypted secret store.
