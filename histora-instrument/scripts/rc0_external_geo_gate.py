"""F17 — GAP-E15 的复审：外部地名/地图这一侧有没有"AI 猜坐标"。

Phase E 把 GAP-E15 判成 BLOCKED_EXTERNAL（没有 WHG/CHGIS 授权，内部 gazetteer 只是
DEMO_SEED_ONLY）。这个结论要能被**当场重量**，不然它就是一句历史叙述。
四层读数，全部独立：

  1. 库里：逐表 pragma 找几何列（按精确列名，不用子串——`latency_ms` 里有 lat，
     `relation` 里有 lon，子串匹配会把量具自己变成噪声源）。期望 0 列。
  2. HTTP 上：/openapi.json 里没有地理出口；抽样真实载荷做递归键走查，
     出现 lat/lon/geometry/coordinates 就必须同时带 provenance。
  3. 运行核：在子进程里**把 external 路由的导入打断**，核心路由必须照常回答，
     而 /api/external 明确 404；同时 mapreader/cv2/paddle 不得在启动时被 import
     （registry 自己声明 mapreader 是 lazy）。
  4. 前端：src 与打进包的 bundle 里不许有硬编码经纬度字面量。

三处校准都是"种一个假的，看量具会不会反对"：几何列、裸坐标字面量、以及
第 3 层里如果核心其实依赖 external，打断导入就会炸。
"""
from __future__ import annotations

import io
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ROOT = Path(r"D:\Project\历史知识库")
INSTRUMENT = ROOT / "histora-instrument"
BACKEND = ROOT / "hcis" / "backend"
OUT = INSTRUMENT / "reports" / "rc0_external_geo.json"
SCRATCH = INSTRUMENT / "reports" / "scratch"
DEV_BASE = os.environ.get("RC0_DEV_BASE", "http://127.0.0.1:18993")
GEO_COLS = {"lat", "lon", "latitude", "longitude", "geom", "geometry", "the_geom",
            "coordinates", "lng", "center_lat", "center_lon", "geojson"}
GEO_KEY_RE = re.compile(r"^(lat|lon|latitude|longitude|geometry|geojson|coordinates|lng)$", re.I)
PROVENANCE_KEYS = {"provenance", "source_id", "source_version_id", "provider", "licence",
                   "license", "gazetteer", "confidence", "method", "origin"}
findings: list[dict] = []

CORE_SAMPLE_ROUTES = ["/api/entities", "/api/graph", "/api/sources", "/api/research/questions",
                      "/api/fact_candidates"]


def rec(name: str, ok, detail: dict) -> None:
    status = "PASS" if ok is True else ("NOT_MEASURED" if ok is None else "FAIL")
    findings.append({"check": name, "status": status, "detail": detail})
    print(f"  [{status:>12}] {name} :: {json.dumps(detail, ensure_ascii=False)[:230]}")


def http_json(url: str, timeout: int = 90):
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            return r.status, json.loads(r.read().decode("utf-8", "replace")), None
    except urllib.error.HTTPError as exc:
        try:
            body = json.loads(exc.read().decode("utf-8", "replace"))
        except Exception:  # noqa: BLE001
            body = None
        return exc.code, body, None
    except (urllib.error.URLError, OSError, TimeoutError, json.JSONDecodeError) as exc:
        return None, None, f"{type(exc).__name__}: {exc}"


def served_db() -> Path | None:
    st, idn, terr = http_json(f"{DEV_BASE}/api/storage/identity")
    if terr or not isinstance(idn, dict):
        return None
    for s in (idn.get("sources") or []):
        cand = (s.get("evidence") or {}).get("database")
        if cand and Path(cand).is_file():
            return Path(cand)
    return None


def scan_db_geometry(db: Path) -> dict:
    con = sqlite3.connect("file:" + str(db) + "?mode=ro", uri=True)
    tables = [t for (t,) in con.execute(
        "select name from sqlite_master where type='table' order by name")]
    hits = {}
    for t in tables:
        cols = [c[1] for c in con.execute(f'pragma table_info("{t}")')]
        geo = [c for c in cols
               if c.lower() in GEO_COLS or re.match(r".*_(lat|lon|geom|geojson|coordinates)$",
                                                    c.lower())]
        if geo:
            cond = " or ".join(f'"{c}" is not null' for c in geo)
            hits[t] = {"columns": geo,
                       "rows_with_value": con.execute(
                           f'select count(*) from "{t}" where {cond}').fetchone()[0],
                       "total_rows": con.execute(f'select count(*) from "{t}"').fetchone()[0]}
    con.close()
    return {"database": str(db), "tables": len(tables), "geometry_columns": hits}


def walk_geo(node, path="$", found=None):
    found = [] if found is None else found
    if isinstance(node, dict):
        keys = {k.lower() for k in node}
        for k, v in node.items():
            if GEO_KEY_RE.match(k) and v not in (None, "", [], {}):
                found.append({"path": f"{path}.{k}",
                              "has_provenance": bool(keys & PROVENANCE_KEYS)})
            walk_geo(v, f"{path}.{k}", found)
    elif isinstance(node, list):
        for i, v in enumerate(node[:25]):
            walk_geo(v, f"{path}[{i}]", found)
    return found


def payload_geo_scan(base: str) -> dict:
    st_o, openapi, ot = http_json(base + "/openapi.json")
    declared = set((openapi or {}).get("paths", {})) if isinstance(openapi, dict) else set()
    per_route = {}
    total = []
    for route in CORE_SAMPLE_ROUTES:
        # 只走 openapi 里真存在的出口；不然"没扫到地理键"可能只是这条路由本来就没有
        if declared and route not in declared:
            per_route[route] = {"declared_in_openapi": False, "status": "NOT_MEASURED"}
            continue
        st, body, terr = http_json(base + route + ("&" if "?" in route else "?") + "limit=25")
        if terr:
            per_route[route] = {"transport": terr, "status": "NOT_MEASURED"}
            continue
        hits = walk_geo(body)
        per_route[route] = {"http": st, "geo_keys": len(hits), "declared_in_openapi": True}
        total += [{"route": route, **h} for h in hits]
    return {"openapi_http": st_o, "openapi_transport": ot,
            "sampled": len(CORE_SAMPLE_ROUTES),
            "per_route": per_route, "geo_key_hits": total}


def external_state(base: str) -> dict:
    st_p, providers, tp = http_json(base + "/api/external/providers")
    st_c, cand, tc = http_json(base + "/api/external/candidates")
    rows = providers if isinstance(providers, list) else (providers or {}).get("providers") or []
    statuses = {}
    for p in rows if isinstance(rows, list) else []:
        if isinstance(p, dict):
            statuses[str(p.get("id") or p.get("provider") or "?")] = str(
                p.get("status") or p.get("state") or "UNSTATED")
    return {"providers_http": st_p, "providers_transport": tp,
            "candidates_http": st_c, "candidates_transport": tc,
            "provider_statuses": statuses,
            "candidates_geo": walk_geo(cand)[:8] if cand is not None else None,
            "candidates_shape": (sorted(cand)[:8] if isinstance(cand, dict)
                                 else f"list[{len(cand)}]" if isinstance(cand, list) else None),
            "note": "外部候选只能作为候选；坐标若出现必须带 provider/licence 一类的来源字段"}


def gazetteer_state(base: str) -> dict:
    """内部 gazetteer 的"是哪一池"是运行期决定的（loader / inline / 文件 / 实体表 /
    DEMO_SEED_ONLY 五选一），所以只能问正在跑的那个实例，不能 grep 源码里的赋值。"""
    alias = BACKEND / "hcis" / "data" / "place_aliases.json"
    data = json.loads(alias.read_text(encoding="utf-8")) if alias.is_file() else None
    entries = data if isinstance(data, list) else (data or {}).get("aliases") or []
    entries = entries if isinstance(entries, list) else []
    st, mods, terr = http_json(base + "/api/system/modules")
    comp = ((mods or {}).get("adapters") or {}).get("components") or {}
    wanted = ("internal_place_resolver", "t_res", "mapreader")
    live = {k: {"status": (comp.get(k) or {}).get("status"),
                "version": str((comp.get(k) or {}).get("version") or "")[:80],
                "detail": str((comp.get(k) or {}).get("detail") or "")[:300]}
            for k in wanted}
    return {"alias_file": alias.relative_to(ROOT).as_posix() if alias.is_file() else None,
            "alias_entries": len(entries),
            "alias_entries_with_geometry": len([e for e in entries
                                                if isinstance(e, dict) and walk_geo(e)]),
            "alias_keys_sampled": sorted({k for e in entries[:8]
                                          if isinstance(e, dict) for k in e}),
            "http": st, "transport": terr, "live_components": live}


CORE_PROBE = '''
import json, sys
BLOCK = {"hcis.api.routes.external"}


class Blocker:
    """把 external 路由的导入打断，模拟'地图/外部那一层不在'。"""

    def find_spec(self, name, path=None, target=None):
        if name in BLOCK:
            raise ImportError("simulated absence of " + name)
        return None


sys.meta_path.insert(0, Blocker())
sys.path.insert(0, BACKEND_PATH)
HEAVY = ("mapreader", "cv2", "paddle", "paddleocr", "torch", "torchvision")
import hcis.main as m
# 取样窗口：只问"把 app 装起来的那一刻"导入了什么。跑完请求再取样会把
# health_all() 主动探测适配器的导入也算成"启动依赖"，那是量错了窗口。
lazy_at_startup = [x for x in HEAVY if x in sys.modules]
from fastapi.testclient import TestClient
core = {}
with TestClient(m.app) as c:
    for u in ["/health", "/api/gates", "/api/storage/status", "/api/sources?limit=1",
              "/api/external/providers"]:
        try:
            core[u] = c.get(u).status_code
        except Exception as exc:
            core[u] = type(exc).__name__
heavy_after_requests = [x for x in HEAVY if x in sys.modules]
print("JSONRESULT" + json.dumps({"optional": m.OPTIONAL_STATUS, "core": core,
                                 "lazy_at_startup": lazy_at_startup,
                                 "heavy_after_requests": heavy_after_requests}))
'''.strip()


def core_independence() -> dict:
    """在子进程里跑，隔离到 scratch 工作区：这一格的测量本身不许碰真实库。"""
    instance = SCRATCH / "rc0_f17_instance"
    instance.mkdir(parents=True, exist_ok=True)
    script = SCRATCH / "f17_core_probe.py"
    script.write_text(CORE_PROBE.replace("BACKEND_PATH", repr(str(BACKEND))),
                      encoding="utf-8", newline="\n")
    env = {**os.environ, "PYTHONIOENCODING": "utf-8", "HCIS_CLI": "",
           "HCIS_APP_CONFIG_DIR": str(instance / "config"),
           "HCIS_WORKSPACE_ROOT": str(instance / "workspace")}
    r = subprocess.run([sys.executable, str(script)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=420, env=env)
    out = r.stdout or ""
    line = next((l for l in out.splitlines() if l.startswith("JSONRESULT")), None)
    if not line:
        return {"rc": r.returncode, "measured": False,
                "stdout_tail": out[-400:], "stderr_tail": (r.stderr or "")[-600:]}
    payload = json.loads(line[len("JSONRESULT"):])
    payload["rc"] = r.returncode
    payload["measured"] = True
    payload["isolated_instance"] = str(instance)
    return payload


BUNDLE = INSTRUMENT / "dist"
SRC = INSTRUMENT / "src"
GEO_LITERAL = re.compile(r"\b(?:lat|latitude|lng|lon|longitude)\s*[:=]\s*-?\d{1,3}\.\d+")


def frontend_geo_literals(extra: list[Path] | None = None) -> dict:
    files = [p for p in SRC.rglob("*") if p.is_file() and p.suffix in {".ts", ".tsx", ".js", ".css"}]
    files += [p for p in BUNDLE.rglob("*") if p.is_file() and p.suffix in {".js", ".html", ".css"}]
    files += list(extra or [])
    hits = []
    for p in files:
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for m in GEO_LITERAL.finditer(text):
            hits.append({"file": p.relative_to(ROOT).as_posix(), "literal": m.group(0)[:60]})
    return {"files_scanned": len(files), "hardcoded_geo_literals": hits[:10],
            "total": len(hits)}


def main() -> int:
    SCRATCH.mkdir(parents=True, exist_ok=True)
    db = served_db()
    if db is None:
        rec("量具可达（/api/storage/identity 给出真实库路径）", None,
            {"dev_base": DEV_BASE, "reason": "后端不可达或没有可打开的库 ⇒ 全部门未量"})
        print("NOT_MEASURED：没有可用的测量对象")
        OUT.write_text(json.dumps({"status": "NOT_MEASURED", "findings": findings},
                                  ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
        return 1
    scan = scan_db_geometry(db)
    rec("库里没有任何几何列（所以'AI 猜坐标'在数据层不可能存在）",
        not scan["geometry_columns"], {"tables": scan["tables"],
                                       "geometry_columns": scan["geometry_columns"]})

    # 校准：造一个带 latitude 的库，同一个扫描函数必须按名报出来
    with tempfile.TemporaryDirectory() as d:
        fake = Path(d) / "fake.db"
        con = sqlite3.connect(fake)
        con.execute("create table places(id text, latitude real, longitude real)")
        con.execute("insert into places values('p1', 31.2, 121.4)")
        con.commit()
        con.close()
        calib = scan_db_geometry(fake)
    teeth = bool(calib["geometry_columns"].get("places")) and \
        calib["geometry_columns"]["places"]["rows_with_value"] == 1
    rec("红校准：几何列扫描器能按名抓到种进去的 latitude/longitude", teeth,
        {"planted_found": calib["geometry_columns"], "same_function": "scan_db_geometry"})

    payloads = payload_geo_scan(DEV_BASE)
    unproven = [h for h in payloads["geo_key_hits"] if not h["has_provenance"]]
    measured_routes = [r for r, v in payloads["per_route"].items() if "http" in v]
    transport_gaps = [r for r, v in payloads["per_route"].items()
                      if v.get("transport") or v.get("declared_in_openapi") is False]
    rec("真实载荷里出现地理键就必须带来源（且每一条都被量到）",
        None if not measured_routes else (not unproven
                                          and len(measured_routes) == len(CORE_SAMPLE_ROUTES)),
        {"routes": payloads["per_route"], "measured_routes": measured_routes,
         "geo_key_hits": payloads["geo_key_hits"][:6],
         "unprovenanced": unproven[:6], "not_measured": transport_gaps})

    ext = external_state(DEV_BASE)
    rec("外部候选状态是实测值（不是被静默当成可用）",
        None if ext["providers_transport"] else ext["providers_http"] == 200,
        {k: ext[k] for k in ("providers_http", "candidates_http", "provider_statuses",
                             "candidates_geo", "note")})

    gaz = gazetteer_state(DEV_BASE)
    resolver = (gaz["live_components"] or {}).get("internal_place_resolver") or {}
    demo_labelled = "DEMO_SEED_ONLY" in (resolver.get("detail") or "")
    rec("内部 gazetteer 仍自述 DEMO_SEED_ONLY，且别名表里没有坐标",
        None if gaz["transport"] or gaz["http"] != 200 else (
            demo_labelled and gaz["alias_entries_with_geometry"] == 0
            and resolver.get("status") not in (None, "READY")),
        {"http": gaz["http"], "transport": gaz["transport"],
         "alias_entries": gaz["alias_entries"],
         "alias_entries_with_geometry": gaz["alias_entries_with_geometry"],
         "alias_keys_sampled": gaz["alias_keys_sampled"],
         "internal_place_resolver": resolver,
         "t_res": (gaz["live_components"] or {}).get("t_res"),
         "mapreader": (gaz["live_components"] or {}).get("mapreader"),
         "note": "pool_origin 是运行期五选一（loader/inline/文件/实体表/DEMO_SEED），"
                 "所以只能问正在跑的实例，grep 源码赋值会指错那一行"})

    core = core_independence()
    if not core.get("measured"):
        rec("核心运行链不依赖 external/map（子进程实测）", None, core)
    else:
        statuses = core["core"]
        core_ok = (core["optional"].get("external", {}).get("mounted") is False
                   and statuses.get("/health") == 200
                   and statuses.get("/api/external/providers") == 404
                   and not any(v == 500 or isinstance(v, str) for v in statuses.values()))
        rec("打断 external 的导入后核心照常应答，且 external 明确 404", core_ok,
            {"optional_external": core["optional"].get("external"),
             "core_statuses": statuses, "rc": core["rc"],
             "instance": core.get("isolated_instance"),
             "note": "存储未就绪时 503 是合法答复；500 或未捕获异常才算核心被 external 拖死"})
        rec("重型地图/OCR 依赖不在启动时被 import（mapreader 必须是 lazy）",
            not core["lazy_at_startup"],
            {"lazy_at_startup": core["lazy_at_startup"],
             "heavy_after_requests": core["heavy_after_requests"],
             "rule": "registry 声明 mapreader 'must never be imported at application startup'",
             "note": "heavy_after_requests 里出现 paddle/cv2 是 /api/gates 主动探测适配器健康度"
                     "的结果，属于测量行为而非应用启动依赖；把它记下来而不是当成违规"})

    fe = frontend_geo_literals()
    planted = SCRATCH / "f17_planted_geo.ts"
    planted.write_text("export const P = { name: 'x', latitude: 31.2304, longitude: 121.4737 };\n",
                       encoding="utf-8", newline="\n")
    probe = frontend_geo_literals(extra=[planted])
    named = [h for h in probe["hardcoded_geo_literals"] if "f17_planted_geo" in h["file"]]
    planted.unlink(missing_ok=True)
    rec("前端/src 与 bundle 里没有硬编码经纬度字面量", not fe["hardcoded_geo_literals"],
        {"files_scanned": fe["files_scanned"], "total": fe["total"]})
    rec("红校准：种进去的经纬度字面量会被按名报出",
        bool(named) and probe["total"] == fe["total"] + len(named),
        {"planted_detected": named[:2], "probe_total": probe["total"],
         "baseline_total": fe["total"], "removed_after_calibration": not planted.exists()})

    counts = {"PASS": sum(1 for f in findings if f["status"] == "PASS"),
              "FAIL": sum(1 for f in findings if f["status"] == "FAIL"),
              "NOT_MEASURED": sum(1 for f in findings if f["status"] == "NOT_MEASURED")}
    overall = "PASS" if counts["FAIL"] == 0 and counts["NOT_MEASURED"] == 0 else (
        "FAIL" if counts["FAIL"] else "NOT_MEASURED")
    payload = {"measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
               "served_database": str(db), "gap": "GAP-E15", "verdict": overall,
               "db_geometry_scan": scan, "calibration": calib, "payload_scan": payloads,
               "external_state": ext, "gazetteer_state": gaz,
               "core_independence": core, "frontend": fe,
               "findings": findings, "tally": counts, "status": overall}
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"\nExternal/geo gate: {overall}  {counts}")
    print(f"→ {OUT}")
    return 0 if overall == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
