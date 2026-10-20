# Official Source Connector Registry — Initial Verified Set

本清单是初始内置 provider。实现时仍需在首次使用/升级时重新验证接口与条款。

## 1. Library of Congress (United States)

Provider ID: `loc_us`

Capabilities:
- JSON/YAML search API
- collections
- item metadata
- resource metadata
- books
- manuscripts
- maps
- photos
- newspapers
- web archives

Connector:
`LibraryOfCongressConnector`

Protocol:
REST-like JSON endpoints.

Acquisition:
- metadata/search automatic
- media/download only according to item rights/resource availability

---

## 2. Smithsonian Open Access

Provider ID: `smithsonian_oa`

Capabilities:
- public API
- GitHub open metadata
- open media links for eligible public-domain objects
- research datasets / collections

Connector:
`SmithsonianOpenAccessConnector`

Acquisition:
- Open Access/CC0 media may auto-download according to returned rights/media metadata
- restricted objects metadata only

---

## 3. Europeana

Provider ID: `europeana`

Capabilities:
- Search API
- SPARQL
- OAI-PMH
- IIIF/media where available
- metadata aggregation from European cultural institutions

Auth:
API key.

Connector:
`EuropeanaConnector`

Rule:
Europeana item metadata/media rights vary by upstream provider.
Per-item rights must be retained.

---

## 4. Bibliothèque nationale de France — Gallica

Provider ID: `bnf_gallica`

Capabilities:
- SRU search
- IIIF Image API
- IIIF Presentation manifests
- bulk metadata datasets
- OAI-PMH/metadata services

Connector:
`GallicaConnector`

Rule:
Always preserve Gallica/BnF usage conditions and per-resource rights.

---

## 5. National Palace Museum (Taiwan) Open Data

Provider ID: `npm_tw`

Capabilities:
- RESTful Open API
- collection search
- exhibitions
- activities
- videos

Auth:
API key required.

Connector:
`NationalPalaceMuseumConnector`

Rule:
API access does not imply every media object is freely redistributable.
Store returned rights/access metadata.

---

## 6. Academia Sinica / Institute of History and Philology

Provider ID: `sinica_ihp`

Relevant systems:
- Ming Veritable Records / Qing Veritable Records / Joseon records database
- Hanji full-text database
- historical person authority
- Ming military-guard event systems
- digital culture databases

Connector:
`AcademiaSinicaDiscoveryConnector`

Default acquisition:
`DISCOVERY_ONLY` unless a specific service exposes an official API/download right.

Reason:
Multiple systems have different access and licensing models.

HCIS may:
- search/index publicly available metadata where permitted
- preserve authority IDs
- link to institutional pages
- ingest user-authorized downloads

HCIS must not assume bulk crawling/download permission.

---

## 7. Future Registry Candidates

Add only after official-interface verification:
- National Library of China
- National Archives / national libraries
- university rare-book libraries
- museum open-data portals
- national archives
- historical GIS/open-data institutions

Each provider must pass:
- connector verification
- rights policy check
- rate-limit policy
- acquisition-mode classification
before enabling AUTO_DOWNLOAD.
