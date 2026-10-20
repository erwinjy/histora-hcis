# Source Acquisition Data Model

## SourceProvider
- id
- name
- institution
- jurisdiction
- connector_type
- endpoints_json
- auth_type
- status
- rate_limit_json
- rights_policy_url
- default_acquisition_mode
- last_verified_at
- connector_version

## AcquisitionQuery
- id
- user_query
- expanded_query
- language
- scope
- source_gap_ref optional
- generated_by
- created_at

## AcquisitionCandidate
- id
- provider_id
- external_id
- persistent_identifier
- title
- creator
- date
- metadata_json
- landing_url
- media_url
- rights_json
- relevance
- duplicate_of optional
- acquisition_mode
- discovered_at

## AcquisitionJob
- id
- candidate_id
- state
- download_path temporary
- bytes_downloaded
- expected_size
- checksum
- retry_count
- error
- created_at
- finished_at

## AcquisitionEvent
Audit events:
- query
- candidate discovered
- rights decision
- download
- skip
- import
- duplicate
- failure
