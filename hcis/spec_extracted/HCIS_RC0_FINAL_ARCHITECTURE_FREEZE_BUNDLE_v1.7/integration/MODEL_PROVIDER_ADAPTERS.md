# Model Provider Adapter Contract

```python
class ModelProvider:
    def list_models(self) -> list[ProviderModel]: ...
    def health_check(self) -> ProviderHealth: ...
    def complete(self, request) -> CompletionResult: ...
    def structured_extract(self, request, json_schema) -> StructuredResult: ...
    def embed(self, request) -> EmbeddingResult: ...
    def capabilities(self, model_id) -> ModelCapabilities: ...
```

## Required RC0 Implementations

### OllamaProvider
- list local models
- complete/chat
- structured extraction via validated JSON path
- embeddings if selected model supports
- health
- capability probe

### OpenAICompatibleProvider
Config:
- base_url
- API key secret_ref
- optional headers
- model discovery if supported
- manual model IDs

### MockProvider
Deterministic testing.

## Optional Native Hooks
- OpenAIProvider
- AnthropicProvider
- GeminiProvider

They must implement the same business interface.
No HCIS domain service may import a provider SDK directly.
