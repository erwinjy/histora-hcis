"""Locate real corpus material for the HCIS RC0 real-world HARD GATE.

Probes official/legitimate endpoints and reports what is actually reachable,
so the corpus plan is based on measured reachability rather than assumption.
"""
import json
import httpx

UA = "HCIS-RC0/0.1 (real-corpus reachability probe; research use, local install) python-httpx"


def api(params):
    r = httpx.get("https://commons.wikimedia.org/w/api.php",
                  params={**params, "format": "json"},
                  headers={"User-Agent": UA}, timeout=40)
    r.raise_for_status()
    return r.json()


def search_files(term, limit=10):
    d = api({"action": "query", "list": "search", "srsearch": term,
             "srnamespace": "6", "srlimit": str(limit)})
    return [it["title"] for it in d.get("query", {}).get("search", [])]


def imageinfo(titles, iiprop="url|size|mime|extmetadata"):
    d = api({"action": "query", "titles": "|".join(titles),
             "prop": "imageinfo", "iiprop": iiprop})
    out = []
    for v in d.get("query", {}).get("pages", {}).values():
        for ii in v.get("imageinfo", []):
            em = ii.get("extmetadata", {})
            out.append({
                "title": v["title"],
                "mime": ii.get("mime"),
                "bytes": ii.get("size"),
                "w": ii.get("width"),
                "h": ii.get("height"),
                "url": ii.get("url"),
                "license": (em.get("LicenseShortName") or {}).get("value"),
                "usagebasis": (em.get("UsageTerms") or {}).get("value"),
                "artist": ((em.get("Artist") or {}).get("value") or "")[:80],
            })
    return out


queries = ["Siku Quanshu", "四庫全書", "Ming dynasty book", "永樂大典",
           "Song Shi Gujin Yicong", "Chinese old book scan", "明季北略", "萬曆"]
found = {}
for q in queries:
    try:
        found[q] = search_files(q)
    except Exception as e:
        found[q] = [f"ERROR {type(e).__name__}: {e}"]

print("=== commons file search hits ===")
for q, t in found.items():
    print(f"\n[{q}]")
    for x in t[:8]:
        print("   ", x)

interesting = []
for q, t in found.items():
    for x in t:
        if x.startswith("ERROR"):
            continue
        if x.lower().endswith((".pdf", ".djvu", ".png", ".jpg", ".jpeg", ".tif", ".tiff")):
            interesting.append(x)
interesting = list(dict.fromkeys(interesting))[:20]

print("\n=== imageinfo for candidate files ===")
for rec in imageinfo(interesting[:12]):
    print(json.dumps(rec, ensure_ascii=False))
