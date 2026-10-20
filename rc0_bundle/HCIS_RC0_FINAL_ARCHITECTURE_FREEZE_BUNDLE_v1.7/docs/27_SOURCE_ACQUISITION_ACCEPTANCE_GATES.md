# Source Acquisition Acceptance Gates

## A0 Registry
- official provider registry exists
- each provider has verified endpoint + policy URL + mode

## A1 API-first
When official API/IIIF/OAI/SRU exists, HCIS uses it before HTML crawling.

## A2 Rights
No download before RightsDecision.

`RIGHTS_UNKNOWN` cannot AUTO_DOWNLOAD.

## A3 Access Controls
HCIS must not bypass:
- login
- paywall
- CAPTCHA
- robots
- rate limiting
- authorization tokens

## A4 Provenance
Downloaded SourceVersion stores:
- institution/provider
- collection
- external ID
- persistent ID
- URL
- rights/license
- connector version
- retrieval timestamp
- metadata snapshot
- checksum

## A5 Dedup
- same file checksum not duplicated
- same work different edition/version remains distinguishable

## A6 Rate Limits
429 honors Retry-After/backoff.
Per-provider concurrency bounded.

## A7 Real Provider Tests
At least two live official providers must be tested in RC0:
- metadata search
- result normalization
- rights decision

At least one provider must complete:
official search → permitted download → Source Vault import.

If network unavailable:
`ACQUISITION_RUNTIME=BLOCKED_EXTERNAL`
but core application may still pass non-acquisition gates only if release explicitly declares acquisition feature blocked.

## A8 Discovery-only
Restricted provider results can be stored as metadata/link without claiming local source ingestion.

## A9 Source Gap Search
System can create an acquisition task from:
- disputed fact
- single-source claim
- missing observation
without biasing only toward confirmatory evidence.

## A10 Privacy
LOCAL_ONLY source raw text is never sent externally merely to search institutions.
