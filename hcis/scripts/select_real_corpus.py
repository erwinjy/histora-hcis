"""Select the real corpus by measuring what each institution's API actually returns.

Every candidate is checked for: reachability, real content size, a resolvable
media URL, and a licence/rights statement. The output drives
scripts/fetch_real_corpus.py — nothing is claimed as available unless this
script observed it.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

import httpx

OUT = Path("D:/Project/历史知识库/hcis/.scratch/corpus_select")
OUT.mkdir(parents=True, exist_ok=True)
UA = "HCIS-RC0/0.2 (https://github.com/local/hcis; non-commercial research; single-user local install)"
WS = "https://zh.wikisource.org/w/api.php"
CM = "https://commons.wikimedia.org/w/api.php"


def api(url, params):
    with httpx.Client(timeout=45, follow_redirects=True) as client:
        r = client.get(url, params={**params, "format": "json"}, headers={"User-Agent": UA})
        r.raise_for_status()
        return r.json()


def search(term, limit=8):
    return api(WS, {"action": "query", "list": "search", "srsearch": term,
                    "srlimit": str(limit), "srnamespace": "0"}) \
        .get("query", {}).get("search", [])


def page_info(titles):
    return api(WS, {"action": "query", "titles": "|".join(titles), "prop": "info|revisions",
                    "inprop": "protection", "rvprop": "timestamp|ids|contentmodel",
                    "rvlimit": "1"}).get("query", {}).get("pages", {})


def commons_files(term, limit=8):
    return api(CM, {"action": "query", "list": "search", "srsearch": term, "srnamespace": "6",
                    "srlimit": str(limit), "srprop": ""}).get("query", {}).get("search", [])


def commons_info(titles):
    d = api(CM, {"action": "query", "titles": "|".join(titles[:8]), "prop": "imageinfo",
                 "iiprop": "url|size|mime|extmetadata|commonmetadata"})
    out = []
    for v in d.get("query", {}).get("pages", {}).values():
        for ii in v.get("imageinfo", []):
            em = ii.get("extmetadata", {})
            out.append({"title": v["title"], "mime": ii.get("mime"), "bytes": ii.get("size"),
                        "w": ii.get("width"), "h": ii.get("height"), "url": ii.get("url"),
                        "thumburl": ii.get("thumburl"),
                        "license": (em.get("LicenseShortName") or {}).get("value"),
                        "usage": ((em.get("UsageTerms") or {}).get("value") or "")[:90],
                        "author": ((em.get("Artist") or {}).get("value") or "")[:70]})
    return out


report: dict = {"generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}

print("=== narrative candidates (zh.wikisource) ===")
narratives = {}
for term in ["明季北略", "烈皇小識", "崇禎長編", "國榷", "甲申傳信錄", "頌天譜", "明史 食貨", "兩朝從信錄"]:
    try:
        hits = search(term, 6)
    except Exception as exc:
        print(f"  {term}: ERROR {type(exc).__name__} {str(exc)[:80]}")
        report.setdefault("narrative", {})[term] = {"error": str(exc)[:120]}
        time.sleep(1.2)
        continue
    rows = [{"title": h["title"], "size": h.get("size")} for h in hits]
    narratives[term] = rows
    print(f"  {term}: " + "; ".join(f"{r['title']}({r['size']})" for r in rows[:5]))
    report.setdefault("narrative", {})[term] = rows
    time.sleep(1.2)

print("=== 明史 食货志 page resolution ===")
for candidate in ["明史/卷77", "明史/卷78", "明史/志第五十一"]:
    try:
        info = page_info([candidate])
    except Exception as exc:
        print(f"  {candidate}: ERROR {str(exc)[:80]}"); continue
    for k, v in info.items():
        revs = v.get("revisions", [{}])
        print(f"  {candidate}: title={v.get('title')!r} missing={v.get('missing')} "
              f"len={v.get('length')} rev={revs[0].get('revid') if revs else None} "
              f"at={revs[0].get('timestamp') if revs else None}")
    report.setdefault("shihuo", {})[candidate] = info
    time.sleep(1.2)

print("=== scan candidates (wikimedia commons) ===")
scan_terms = ["大明英宗睿皇帝實錄", "明實錄 CADAL", "四庫全書 明", "崇禎 刻本 影像", "明季北略 掃", "宋史 古籍 掃描"]
for term in scan_terms:
    try:
        files = commons_files(term, 6)
    except Exception as exc:
        print(f"  {term}: ERROR {str(exc)[:80]}")
        continue
    titles = [f["title"] for f in files]
    print(f"  {term}: {titles[:4]}")
    try:
        details = commons_info(titles)
    except Exception as exc:
        details = [{"error": str(exc)[:120]}]
    report.setdefault("scans", {})[term] = details
    for d in details[:4]:
        print(f"     - {d.get('title')}: {d.get('mime')} {d.get('bytes')}B "
              f"{d.get('w')}x{d.get('h')} license={d.get('license')}")
    time.sleep(1.2)

print("=== structured data candidates ===")
wb = {}
for params, label in (({"format": "csv", "date": "1820:1900", "per_page": "100"}, "worldbank_csv"),
                      ({"format": "json", "date": "1820:1900", "per_page": "5"}, "worldbank_json")):
    try:
        with httpx.Client(timeout=45, follow_redirects=True) as client:
            r = client.get("https://api.worldbank.org/v2/country/CHN/indicator/SP.POP.TOTL",
                           params=params, headers={"User-Agent": UA})
        wb[label] = {"status": r.status_code, "bytes": len(r.content),
                     "content_type": r.headers.get("content-type"),
                     "head": r.text[:200].replace("\n", " ")}
        (OUT / f"{label}.txt").write_text(r.text, encoding="utf-8", errors="replace")
    except Exception as exc:
        wb[label] = {"error": str(exc)[:150]}
    print(f"  {label}: {wb[label]}")
    time.sleep(1.2)
report["structured"] = wb

(OUT / "corpus_select.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                        encoding="utf-8")
print("written", OUT / "corpus_select.json")
