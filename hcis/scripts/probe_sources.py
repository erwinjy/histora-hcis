import json, sys
import httpx

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36 HCIS-RC0/0.1"}

targets = [
    ("commons_search", "https://commons.wikimedia.org/w/api.php",
     {"action": "query", "list": "search", "srsearch": "Siku Quanshu", "srnamespace": "6", "format": "json", "srlimit": "5"}),
    ("commons_search_cn", "https://commons.wikimedia.org/w/api.php",
     {"action": "query", "list": "search", "srsearch": "四庫全書", "srnamespace": "6", "format": "json", "srlimit": "5"}),
    ("commons_imageinfo", "https://commons.wikimedia.org/w/api.php",
     {"action": "query", "titles": "File:Song Shi (Gujin Yicong edition).pdf", "prop": "imageinfo",
      "iiprop": "url|size|mime|extmetadata", "format": "json"}),
    ("europeana_search", "https://api.europeana.eu/record/v2/search.json",
     {"wskey": "api2demo", "query": "Ming dynasty", "rows": "2"}),
    ("ctext_mingjibeilue", "https://ctext.org/searchbooks.pl",
     {"if": "gb", "searchu": "明季北略"}),
]

for name, url, params in targets:
    try:
        r = httpx.get(url, params=params, headers=UA, timeout=30, follow_redirects=True)
        print(f"[{r.status_code}] {name} {url} -> {len(r.content)} bytes")
        if r.status_code == 200 and "json" in (r.headers.get("content-type") or ""):
            d = r.json()
            if "query" in d and "search" in d["query"]:
                for it in d["query"]["search"][:5]:
                    print("    title:", it["title"])
            if "query" in d and "pages" in d["query"]:
                for k, v in d["query"]["pages"].items():
                    for ii in v.get("imageinfo", []):
                        print("    ", v["title"], ii.get("mime"), ii.get("size"), ii.get("width"), "x", ii.get("height"))
                        print("    url:", ii.get("url"))
                        em = ii.get("extmetadata", {})
                        print("    license:", (em.get("LicenseShortName") or {}).get("value"))
            if "results" in d:
                print("    totalResults:", d.get("totalResults"))
    except Exception as e:
        print(f"[ERR] {name} {type(e).__name__}: {str(e)[:200]}")
