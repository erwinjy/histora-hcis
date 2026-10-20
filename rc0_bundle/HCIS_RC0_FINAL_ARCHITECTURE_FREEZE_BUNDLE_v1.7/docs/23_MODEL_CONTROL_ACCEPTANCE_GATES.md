# Model Control Acceptance Gates

## M0 Provider Management
- add/edit/disable provider
- secret not stored plaintext in ordinary DB columns

## M1 Ollama
- automatically discovers installed local models
- model health visible
- user can select among multiple local models

## M2 OpenAI-compatible
- custom base URL
- API key
- model discovery or manual model ID
- test connection

## M3 Per-task Routing
- each Task Class can use a different model
- FIXED / PREFERRED_WITH_FALLBACK / AUTO

## M4 Privacy
LOCAL_ONLY source can never be sent to cloud.
Attempt must produce BLOCKED_PRIVACY_POLICY.

## M5 Capability
Vision/embedding/structured output capability checked before call.

## M6 Fallback
- bounded
- same privacy level
- reason logged

## M7 Usage
- model/provider/task
- tokens if available
- latency
- cost if pricing configured
- retries/fallback

## M8 Reproducibility
Every derived object references extraction run + model/provider/prompt/rule version.

## M9 Budget
Configured budget can block cloud calls.

## M10 Model Change
Changing model does not overwrite old derived knowledge silently.
Reprocess creates a new derivation/version.

## M11 Offline
With all cloud providers disabled, HCIS still works using local eligible models where capabilities exist.

## M12 Architecture Drift
FAIL if:
- one hardcoded model in domain logic
- API key plaintext in ordinary config/DB
- cloud fallback bypasses LOCAL_ONLY
- provider SDK imported directly throughout business services
