# External Benchmark Adapter Contract

## Biography
CBDB-like provider.

Output candidates include:
- external id
- label
- aliases
- time
- places
- offices
- source metadata
- license/provenance

## Gazetteer
WHG/CHGIS-like provider.

Output:
- external id
- historical names
- valid time
- geometry
- parent admin
- source/license

## Historical Dataset
Seshat-like provider.

Output:
- variable definitions
- time/place coverage
- values
- uncertainty
- source provenance
- license

All external outputs are `candidate/external`, never HCIS verified facts by default.
