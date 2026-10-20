"""Probe candidate endpoints for the RC0 real-corpus HARD GATE.

Nothing here is asserted as available until this script actually retrieves it;
the report it writes is the evidence base for the real-run report.
"""
from __future__ import annotations

import json
import time
from datetime import datetime, timezone
from pathlib import Path

import httpx

OUT = Path("D:/Project/历史知识库/hcis/.scratch/corpus_probe")
OUT.mkdir(parents=True, exist_ok=True)
UA = "HCIS-RC0/0.2 (https://github.com/local/hcis; non-commercial research; single-user local install)"

TARGETS = {
    "wikisource_zh_api": {
        "url": "https://zh.wikisource.org/w/api.php",
        "params": {"action": "query", "list": "search", "srsearch": "明季北略",
                   "format": "json", "srlimit": "5"},
    },
    "wikisource_zh_raw": {"url": "https://zh.wikisource.org/wiki/%E6%98%8E%E5%AD%A3%E5%8C%97%E7%95%A5"},
    "wikisource_zh_m": {"url": "https://zh.m.wikisource.org/w/api.php",
                        "params": {"action": "query", "list": "search", "srsearch": "明季北略",
                                   "format": "json"}},
    "commons_api": {
        "url": "https://commons.wikimedia.org/w/api.php",
        "params": {"action": "query", "list": "search", "srsearch": "四庫全書",
                   "srnamespace": "6", "format": "json", "srlimit": "5"},
    },
    "commons_search_ming": {
        "url": "https://commons.wikimedia.org/w/api.php",
        "params": {"action": "query", "list": "search", "srsearch": "Ming dynasty veritable records",
                   "srnamespace": "6", "format": "json", "srlimit": "5"},
    },
    "ctext_robots": {"url": "https://ctext.org/robots.txt"},
    "ctext_search_mjbl": {
        "url": "https://ctext.org/searchbooks.pl",
        "params": {"if": "gb", "searchu": "明季北略"},
    },
    "ctext_wiki_mjbl": {"url": "https://ctext.org/wiki.pl?if=gb&res=673006"},
    "europeana_search": {
        "url": "https://api.europeana.eu/record/v2/search.json",
        "params": {"wskey": "api2demo", "query": "Ming", "rows": "3", "profile": "minimalsm"},
    },
    "bnf_sparql": {
        "url": "https://data.bnf.fr/sparql",
        "params": {"query": "SELECT ?s WHERE { ?s a <http://purl.org/vocab/frbr/core#Work> } LIMIT 2",
                   "format": "json"},
    },
    "github_api_repos": {
        "url": "https://api.github.com/search/repositories",
        "params": {"q": "明季北略", "per_page": "3"},
    },
    "github_api_code_mqbl": {
        "url": "https://api.github.com/search/repositories",
        "params": {"q": "chinese classical text ming in:name,description", "per_page": "3"},
    },
    "worldbank_population": {
        "url": "https://api.worldbank.org/v2/country/CHN/indicator/SP.POP.TOTL",
        "params": {"date": "1820:1900", "format": "json", "per_page": "10"},
    },
    "loc_probe": {"url": "https://www.loc.gov/books/?fo=json&c=2&q=china"},
    "smithsonian_probe": {"url": "https://api.si.edu/openaccess/api/v1.0/search?q=ming&api_key=DEMO"},
    "npm_openapi_probe": {"url": "https://openapi.npm.edu.tw/moapi/exhibit/api/1.0/collection/all"},
    "sinica_hanchi_probe": {"url": "https://hanchi.ihp.sinica.edu.tw/"},
    "sinica_ihp_api_probe": {
        "url": "https://ihpdocs.aidp.sinica.edu.tw/toolbox/mingshilu/api.php",
        "params": {"year": 1629, "chich": "崇禎二年", "format": "JSON"},
    },
    "openlibrary_probe": {"url": "https://openlibrary.org/search.json?q=%E6%98%8E%E5%AD%A3%E5%8C%97%E7%95%A5"},
    "archive_probe": {"url": "https://archive.org/advancedsearch.php?q=ming+shih&rows=3&output=json"},
}


def probe(name: str, spec: dict) -> dict:
    started = time.time()
    record = {"name": name, "url": spec["url"], "params": spec.get("params")}
    try:
        with httpx.Client(timeout=35, follow_redirects=True) as client:
            response = client.get(spec["url"], params=spec.get("params"),
                                  headers={"User-Agent": UA})
        record["status"] = response.status_code
        record["elapsed_ms"] = round((time.time() - started) * 1000)
        body = response.text or ""
        record["bytes"] = len(body)
        record["content_type"] = response.headers.get("content-type", "")
        snippet = body[:400].replace("\n", " ")
        record["snippet"] = snippet
        try:
            record["json_top_keys"] = sorted(json.loads(body).keys())[:8]
        except (json.JSONDecodeError, ValueError):
            pass
        (OUT / f"{name}.bin").write_bytes(response.content)
    except Exception as exc:
        record["status"] = "ERROR"
        record["error"] = f"{type(exc).__name__}: {exc}"[:200]
    return record


def main() -> int:
    results = []
    for name, spec in TARGETS.items():
        results.append(probe(name, spec))
        time.sleep(1.2)          # per-host courtesy: never burst a public API
        (OUT / "corpus_probe.json").write_text(
            json.dumps({"generated_at": datetime.now(timezone.utc).isoformat(),
                        "user_agent": UA, "results": results}, ensure_ascii=False, indent=2),
            encoding="utf-8")
    for record in results:
        print(f"{record['name']:26s} {str(record['status']):>7s} "
              f"{record.get('bytes', '')!s:>8s}B  {record.get('error', record.get('snippet', '')[:70])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
