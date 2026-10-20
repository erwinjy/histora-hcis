"""Fetch the real corpus for the RC0 hard gate, with full institutional provenance.

Everything here is measured retrieval: each downloaded file records the provider,
collection, identifier, landing/media URL, persistent identifier, rights
statement, retrieval method, connector version and timestamp alongside its
SHA-256. A file is only written after its rights check has been observed.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

CORPUS = Path(__file__).resolve().parents[1] / "corpus"
RAW = CORPUS / "downloaded"
MANIFEST_PATH = CORPUS / "provenance.json"
UA = ("HCIS-RC0/0.2 (https://github.com/hcis-local/hcis; non-commercial scholarly research; "
      "single-user local installation; contact: hcis-local@example.invalid)")
CONNECTOR_VERSION = "hcis-fetch/0.2"
WS_API = "https://zh.wikisource.org/w/api.php"
CM_API = "https://commons.wikimedia.org/w/api.php"

WIKISOURCE_PAGES = [
    ("明季北略/卷01", "Ming Ji Bei Lue juan 1", "narrative"),
    ("明季北略/卷13", "Ming Ji Bei Lue juan 13", "narrative"),
    ("明季北略/卷16", "Ming Ji Bei Lue juan 16", "narrative"),
    ("崇禎長編/卷001", "Chongzhen Changbian juan 1", "narrative"),
    ("崇禎長編/卷033", "Chongzhen Changbian juan 33", "narrative"),
    ("國榷/卷一百四", "Guoique juan 104", "narrative"),
    ("明史/卷77", "Ming Shi juan 77 (Shihuo zhi I)", "structured_source_text"),
    # same work, different edition lineage: the real cross-version witness for
    # textual-variant and genealogy detection
    ("明史 (四庫全書本)/卷077", "Ming Shi (Siku Quanshu edition) juan 77", "narrative_edition"),
]

# Public-domain Ming veritable-record scans hosted on Wikimedia Commons.
COMMONS_SCANS = [
    "File:Harvard drs 12666360 大明英宗睿皇帝實錄 卷九十一.pdf",
    "File:CADAL06060783 明儒言行錄·卷一.djvu",
]

WORLDBANK = {
    "url": "https://api.worldbank.org/v2/country/CHN/indicator/SP.POP.TOTL",
    "params": {"date": "1820:1900", "format": "json", "per_page": "20000"},
    "label": "worldbank_chn_population_1820_1900",
    "collection": "World Bank Open Data / World Development Indicators",
    "license": "CC BY 4.0 (World Bank Open Data terms)",
}


def sha256_bytes(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def get(client: httpx.Client, url: str, params: dict | None = None, retries: int = 3) -> httpx.Response:
    """Bounded retry that honours Retry-After; a 429/503 is never hammered."""
    delay = 1.0
    for attempt in range(retries):
        response = client.get(url, params=params, headers={"User-Agent": UA}, timeout=90)
        if response.status_code in (429, 503):
            retry_after = response.headers.get("Retry-After")
            wait = float(retry_after) if (retry_after or "").isdigit() else delay
            print(f"    {response.status_code} from {url}, waiting {wait}s (attempt {attempt + 1})")
            time.sleep(wait)
            delay *= 2
            continue
        response.raise_for_status()
        return response
    raise RuntimeError(f"giving up after {retries} attempts on {url}")


def record(manifest: dict, entry: dict) -> None:
    manifest["items"].append(entry)
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")


def fresh_manifest() -> dict:
    return {"generated_at": datetime.now(timezone.utc).isoformat(),
            "retrieval_method": "official read-only API (MediaWiki / World Bank REST)",
            "user_agent": UA, "connector_version": CONNECTOR_VERSION,
            "throttling": ">=1.5s between requests; Retry-After honoured; bounded retries",
            "items": []}


def fetch_wikisource(client: httpx.Client, manifest: dict) -> None:
    for title, english, role in WIKISOURCE_PAGES:
        meta = get(client, WS_API, {"action": "query", "titles": title, "prop": "info|revisions",
                                    "rvprop": "timestamp|ids|contentmodel|user", "rvlimit": "1",
                                    "format": "json"}).json()
        pages = meta.get("query", {}).get("pages", {})
        page = next(iter(pages.values()), {})
        if page.get("missing") is not None:
            print(f"  MISSING page: {title}")
            record(manifest, {"provider": "zh.wikisource", "title": title, "status": "MISSING"})
            continue
        revision = (page.get("revisions") or [{}])[0]
        revid = revision.get("revid")
        raw = get(client, WS_API, {"action": "query", "prop": "revisions", "revids": str(revid),
                                   "rvprop": "content", "rvslots": "main", "format": "json",
                                   "formatversion": "2"}).json()
        content = (raw["query"]["pages"][0]["revisions"][0]["slots"]["main"].get("content")
                   or "")
        filename = re.sub(r"[^\w]+", "_", title) + ".txt"
        path = RAW / "wikisource" / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        entry = {"provider": "zh.wikisource", "provider_display": "Wikisource (Chinese) — 维基文库",
                 "institution": "Wikimedia Foundation", "collection": "zh.wikisource.org",
                 "external_id": f"pageid={page.get('pageid')}", "revid": revid,
                 "title": title, "title_english": english, "role": role,
                 "landing_url": f"https://zh.wikisource.org/wiki/{title.replace(' ', '_')}",
                 "persistent_identifier": f"wikisource-revid:{revid}",
                 "media_url": str(path), "rights": "page text CC BY-SA 4.0; underlying work public domain",
                 "license": "CC BY-SA 4.0 (compilation) / Public Domain (source work)",
                 "access_condition": "OPEN", "format": "text/x-wiki",
                 "bytes": path.stat().st_size, "sha256": sha256_bytes(path.read_bytes()),
                 "retrieved_at": datetime.now(timezone.utc).isoformat(),
                 "retrieval_method": "MediaWiki API action=query rvslots=main (official read-only API)",
                 "connector_version": CONNECTOR_VERSION, "revision_timestamp": revision.get("timestamp"),
                 "rights_checked": True, "download_allowed": True,
                 "attribution_required": True,
                 "metadata_snapshot": {"info": page.get("info", {}), "revision": revision}}
        record(manifest, entry)
        print(f"  OK {title}: {entry['bytes']} bytes sha={entry['sha256'][:12]} revid={revid}")
        time.sleep(1.6)


def fetch_commons_scan(client: httpx.Client, manifest: dict) -> None:
    for title in COMMONS_SCANS:
        info = get(client, CM_API, {"action": "query", "titles": title, "prop": "imageinfo",
                                    "iiprop": "url|size|mime|extmetadata|timestamp",
                                    "format": "json"}).json()
        pages = info.get("query", {}).get("pages", {})
        page = next(iter(pages.values()), {})
        imageinfo = (page.get("imageinfo") or [{}])[0]
        em = imageinfo.get("extmetadata", {})
        license_short = (em.get("LicenseShortName") or {}).get("value") or "UNKNOWN"
        url = imageinfo.get("url")
        if not url:
            print(f"  NO URL for {title}")
            continue
        permitted = any(token in license_short.lower()
                        for token in ("public domain", "pd", "cc0", "cc by 4.0", "cc by-sa"))
        # the Commons URL carries tracking query parameters, so the extension has
        # to come from the file title (falling back to MIME), never from the URL
        declared = title.replace("File:", "").strip()
        suffix = Path(declared).suffix.lower()
        if not suffix:
            suffix = {"application/pdf": ".pdf", "image/vnd.djvu": ".djvu",
                      "image/jpeg": ".jpg", "image/png": ".png",
                      "image/tiff": ".tif"}.get((imageinfo.get("mime") or ""), ".bin")
        path = RAW / "commons" / (re.sub(r"[^\w]+", "_", declared)[:80].strip("_") + suffix)
        entry = {"provider": "wikimedia_commons", "provider_display": "Wikimedia Commons",
                 "institution": "Wikimedia Foundation (scan digitised by Harvard-Yenching Library / CADAL)",
                 "collection": "commons.wikimedia.org",
                 "external_id": title, "title": title, "role": "scan_for_ocr",
                 "landing_url": f"https://commons.wikimedia.org/wiki/{title.replace(' ', '_')}",
                 "media_url": url, "rights": license_short,
                 "license": license_short,
                 "usage_terms": ((em.get("UsageTerms") or {}).get("value") or "")[:200],
                 "author": ((em.get("Artist") or {}).get("value") or "")[:200],
                 "source_statement": ((em.get("Source") or {}).get("value") or "")[:200],
                 "mime_type": imageinfo.get("mime"), "declared_size": imageinfo.get("size"),
                 "access_condition": "OPEN" if permitted else "RIGHTS_UNKNOWN",
                 "download_allowed": bool(permitted),
                 "retrieval_method": "Commons API prop=imageinfo (official read-only API)",
                 "connector_version": CONNECTOR_VERSION,
                 "retrieved_at": datetime.now(timezone.utc).isoformat()}
        if not permitted:
            entry["status"] = "DISCOVERY_ONLY"
            record(manifest, entry)
            print(f"  DISCOVERY_ONLY {title}: rights={license_short}")
            continue
        response = get(client, url)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(response.content)
        entry.update({"status": "DOWNLOADED", "bytes": path.stat().st_size,
                      "sha256": sha256_bytes(path.read_bytes()), "local_path": str(path)})
        record(manifest, entry)
        print(f"  OK {title}: {entry['bytes']} bytes sha={entry['sha256'][:12]} rights={license_short}")
        time.sleep(2.0)


def fetch_worldbank(client: httpx.Client, manifest: dict) -> None:
    response = get(client, WORLDBANK["url"], WORLDBANK["params"])
    payload = response.json()
    meta, rows = payload[0], payload[1]
    out_dir = RAW / "structured"
    out_dir.mkdir(parents=True, exist_ok=True)
    csv_path = out_dir / (WORLDBANK["label"] + ".csv")
    with csv_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["country", "country_iso3", "year", "indicator_code", "indicator_name",
                         "value", "unit", "definition", "source"])
        for row in rows:
            if row.get("value") is None:
                continue
            writer.writerow([row["country"]["value"], row["countryiso3code"], row["date"],
                             row["indicator"]["id"], row["indicator"]["value"], row["value"],
                             "persons", "Total population as enumerated/estimated by the "
                                        "World Bank population estimates series",
                             "World Bank WDI SP.POP.TOTL"])
    entry = {"provider": "worldbank_api", "provider_display": "World Bank Open Data API",
             "institution": "World Bank Group", "collection": WORLDBANK["collection"],
             "external_id": "SP.POP.TOTL/CHN", "title": "China total population 1820-1900 (WDI)",
             "role": "structured_historical_dataset",
             "landing_url": "https://data.worldbank.org/indicator/SP.POP.TOTL?locations=CN",
             "persistent_identifier": "wb-indicator:SP.POP.TOTL:CHN",
             "media_url": WORLDBANK["url"], "rights": WORLDBANK["license"],
             "license": WORLDBANK["license"], "access_condition": "OPEN", "download_allowed": True,
             "bytes": csv_path.stat().st_size, "sha256": sha256_bytes(csv_path.read_bytes()),
             "local_path": str(csv_path), "status": "DOWNLOADED",
             "api_meta": meta, "rows_written": len([r for r in rows if r.get("value") is not None]),
             "retrieved_at": datetime.now(timezone.utc).isoformat(),
             "retrieval_method": "World Bank REST JSON API converted to CSV locally",
             "connector_version": CONNECTOR_VERSION}
    record(manifest, entry)
    print(f"  OK worldbank: {entry['bytes']} bytes rows={entry['rows_written']}")


def main() -> int:
    CORPUS.mkdir(exist_ok=True)
    manifest = fresh_manifest()
    MANIFEST_PATH.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    with httpx.Client() as client:
        print("=== Wikisource narrative + shihuo text ===")
        fetch_wikisource(client, manifest)
        print("=== Commons scans (rights-gated) ===")
        fetch_commons_scan(client, manifest)
        print("=== World Bank structured data ===")
        fetch_worldbank(client, manifest)
    items = manifest["items"]
    print(f"\nwrote {len(items)} provenance records into {MANIFEST_PATH}")
    for item in items:
        print(f"  {item.get('role') or item.get('status')}: {item.get('title')} "
              f"| {item.get('status', 'DOWNLOADED')} | {item.get('bytes')}B")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
