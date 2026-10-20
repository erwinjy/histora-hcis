# Source Acquisition Connector Contract

```python
class SourceAcquisitionConnector:
    def provider_info(self) -> ProviderInfo: ...
    def health_check(self) -> ProviderHealth: ...
    def search(self, query: AcquisitionQuery) -> list[AcquisitionCandidate]: ...
    def get_item(self, external_id: str) -> AcquisitionCandidate: ...
    def get_rights(self, candidate) -> RightsDecision: ...
    def download(self, candidate, target_stream) -> DownloadResult: ...
```

## RightsDecision

```python
class RightsDecision:
    rights_status: str
    license: str | None
    download_allowed: bool
    analysis_allowed: bool | None
    redistribution_allowed: bool | None
    attribution_required: bool | None
    policy_source: str | None
    reason: str
```

## Required RC0 Connectors

Implement:
- LibraryOfCongressConnector
- SmithsonianOpenAccessConnector
- EuropeanaConnector
- GallicaConnector
- NationalPalaceMuseumConnector

Implement discovery adapter:
- AcademiaSinicaDiscoveryConnector

## Generic Protocol Adapters

Also provide reusable:
- IIIFConnectorBase
- OAIPMHConnectorBase
- SRUConnectorBase
- RESTJSONConnectorBase
- SPARQLConnectorBase

Future institutions should reuse these rather than custom-scraping each site.
