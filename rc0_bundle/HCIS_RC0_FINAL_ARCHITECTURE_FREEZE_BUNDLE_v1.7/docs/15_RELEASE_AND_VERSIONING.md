# Release & Versioning

Track separately:

- Framework Version
- Bundle Version
- Application Version
- DB Schema Version
- Extraction Schema Version
- Third-party Lock Version
- Model/Prompt/Rule Version

## Required build metadata

`BUILD_MANIFEST.json`:
- git commit
- app version
- schema version
- framework version
- third-party resolved versions
- build time
- OS/Python/Node/Rust
- checksums

## Release states

- DEV
- RC
- BLOCKED_EXTERNAL
- FAIL
- PASS

`BLOCKED_EXTERNAL` cannot be presented as PASS.

## Framework change

Implementation Agent cannot silently alter Master Framework.
Requires explicit Framework Change Proposal.
