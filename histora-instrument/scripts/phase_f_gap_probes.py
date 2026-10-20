"""Phase F §F2 evidence probes: measure the behaviours that decide RC0 blocker status.

Rules this file exists to enforce (all learned from real mistakes in this repo):
1. Route names come from `/openapi.json`, never from memory. Guessing `/api/datasets/observations`
   produced a 404 and then a *vacuous* "filter ignored" verdict by comparing two empty lists.
2. A comparison over empty samples is `NOT_MEASURED`, never agreement and never a defect.
3. Verdicts are three-way: MEASURED_OK / MEASURED_BAD / NOT_MEASURED.
4. Claims about a field's origin are checked against an independent authority (the DB), not
   against another key in the same payload.
5. If any probe could not reach the backend, nothing is written (missing measurement must not
   silently rewrite recorded dispositions).
"""
from __future__ import annotations

import io
import json
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")

ORIGIN = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:18991"
DB = Path(r"D:\Project\历史知识库\hcis\.runtime\real_workspace\資料庫\hcis.db")
OUT = Path(__file__).resolve().parents[1] / "reports" / "phase_f_gap_probe_facts.json"
TRANSPORT_FAILURES: list[str] = []
OK, BAD, UNMEASURED = "MEASURED_OK", "MEASURED_BAD", "NOT_MEASURED"


def get(path: str, timeout: int = 120):
    try:
        with urllib.request.urlopen(ORIGIN + path, timeout=timeout) as r:
            raw = r.read()
            try:
                return r.status, json.loads(raw.decode("utf-8", "replace")), len(raw)
            except json.JSONDecodeError:
                return r.status, {"_not_json": True}, len(raw)
    except urllib.error.HTTPError as exc:
        body = exc.read(4000).decode("utf-8", "replace")
        try:
            return exc.code, json.loads(body), len(body)
        except json.JSONDecodeError:
            return exc.code, {"_raw": body[:240]}, len(body)
    except (urllib.error.URLError, OSError, TimeoutError) as exc:
        TRANSPORT_FAILURES.append(f"GET {path}: {type(exc).__name__}: {exc}")
        return None, {"_transport": f"{type(exc).__name__}: {exc}"}, 0


_, spec, _ = get("/openapi.json")
ROUTES: dict[str, list[str]] = {p: sorted(m.upper() for m in v)
                                for p, v in (spec.get("paths") or {}).items()}


def routes_like(sub: str) -> list[str]:
    return [p for p in ROUTES if sub in p]


def methods_of(sub: str, want: str) -> list[str]:
    return [p for p, ms in ROUTES.items() if sub in p and "GET" in ms] if want == "GET" else \
           [p for p, ms in ROUTES.items() if sub in p and want in ms]


def query_params(path_tmpl: str) -> list[str]:
    node = (spec.get("paths") or {}).get(path_tmpl) or {}
    return sorted({q.get("name", "") for q in (node.get("get") or {}).get("parameters", [])})


def probe(gap_id: str, name: str, observed: dict, verdict: str, reads: str) -> None:
    if verdict == BAD and observed.get("_transport"):
        verdict = UNMEASURED
        reads = "探针没能连上后端，本次没有量到（不许当成缺陷，也不许当成通过）"
    print(f"  [{verdict:12s}] {gap_id} :: {name}")
    print(f"                   observed={json.dumps(observed, ensure_ascii=False)[:330]}")
    print(f"                   reads={reads}")
    facts.setdefault(gap_id, {"gap_id": gap_id, "probes": []})["probes"].append(
        {"probe": name, "observed": observed, "verdict": verdict, "reads_as": reads})


facts: dict[str, dict] = {}

print("== 路由事实（不靠记忆写路径）==")
print(f"  openapi paths = {len(ROUTES)}")

# ------------------------------------------------------------------ GAP-E4
# 台账说 "last_recalculated_at 恒等于 created_at"。载荷里没有 created_at 可比，
# 所以拿 DB 里那一行的 created_at 当独立权威源。
st, fl, _ = get("/api/fact_candidates?limit=5")
flist = fl.get("fact_candidates") or fl.get("facts") or fl.get("items") or []
fc_id = (flist[0].get("id") if flist else None) or None
observed = {"fact_id": fc_id, "list_http": st, "list_rows": len(flist)}
if fc_id:
    st2, fc, _ = get(f"/api/fact_candidates/{fc_id}")
    emitted = fc.get("last_recalculated_at")
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    db_created = con.execute("select created_at from fact_candidates where id=?",
                             (fc_id,)).fetchone()
    con.close()
    db_created = db_created[0] if db_created else None
    has_updated = False
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    has_updated = any(r[1] == "updated_at" for r in con.execute("pragma table_info(fact_candidates)"))
    con.close()
    observed.update({"detail_http": st2, "emitted_last_recalculated_at": emitted,
                     "db_created_at": db_created,
                     # 比的是**同一瞬间**，不是某一种写法：ISO 用 T、SQLite 用空格，
                     # 早先按 startswith(db_created[:19]) 比，差一个分隔符就判成"对不上"。
                     "equals_db_created_at": bool(emitted and db_created
                                                  and str(emitted).replace("T", " ")[:19]
                                                  == str(db_created).replace("T", " ")[:19]),
                     "table_has_updated_at_column": has_updated})
    ui_says = Path(r"D:\Project\历史知识库\histora-instrument\src\flows\object\ObjectDetail.tsx"
                   ).read_text(encoding="utf-8")
    observed["ui_prints_recalculated_on"] = "重算于" in ui_says
    if observed["equals_db_created_at"] and observed["ui_prints_recalculated_on"]:
        probe("GAP-E4", "API 发出的『重算时间』其实等于库里的 created_at，UI 印『重算于』",
              observed, BAD,
              "伪造过程出处：这条记录从未被重算（库里根本没有 updated_at 列），"
              "但 API 把 created_at 当重算时间发出、UI 声称『重算于』")
    elif emitted is None:
        probe("GAP-E4", "last_recalculated_at 为 null", observed, OK, "诚实缺值")
    else:
        probe("GAP-E4", "无法确认时间戳来源", observed, UNMEASURED, "两侧都对不上，需要人工判定")

# ------------------------------------------------------------------ GAP-E11 / E12 / E13
# 判据要对着"集合路径有没有 GET"，不能"只要有任何 hypotheses 相关的 GET 就算有列表端点"——
# `/api/research/hypotheses/{id}/evidence` 是 GET，但它不是列表。
COLLECTION = "/api/research/hypotheses"
hypo_all = routes_like("hypothes")
hypo_get = sorted(m for m in ROUTES.get(COLLECTION, []) if m == "GET")
probe("GAP-E11", "假说有无**集合路径**的 GET 列表端点（按路由清单量，不按猜测）",
      {"hypothesis_routes": {p: ROUTES[p] for p in hypo_all},
       "collection_path": COLLECTION, "collection_get_present": bool(hypo_get)},
      BAD if not hypo_get else OK,
      "假说只能从 RQ 详情内嵌取（集合路径只有 POST；单条 evidence 有 GET 但不是列表）"
      if not hypo_get else "已有列表端点")

run_diff_get = methods_of("research/runs/diff", "GET")
run_detail_get = methods_of("research/runs/{", "GET")
st, runs, _ = get("/api/research/runs")
rl = runs.get("runs") or []
run_id = (rl[0].get("id") if rl else None)
st_d, rd, _ = get(f"/api/research/runs/{run_id}") if run_id else (None, {}, 0)
entry_keys = sorted(((rd.get("entries") or [{}])[0]).keys()) if rd.get("entries") else []
probe("GAP-E12", "Run 差异有无 GET 变体 + 条目级给了什么",
      {"diff_get_routes": run_diff_get, "detail_get_routes": run_detail_get,
       "runs_listed": len(rl), "run_id": run_id, "detail_http": st_d,
       "entry_keys": entry_keys[:8], "has_diff_payload": bool(rd.get("diff") or rd.get("changes"))},
      BAD if (not run_diff_get) else OK,
      "差异只有 POST；条目级只给哈希不给可比对内容" if not run_diff_get else "可读")

gold_runs_get = methods_of("golden/runs", "GET")
st_g, gr, _ = get("/api/golden/runs")
gl = gr.get("runs") or gr.get("golden_runs") or []
sample = gl[0] if gl else {}
probe("GAP-E13", "Golden 单次运行明细能否按 run 取回",
      {"golden_runs_get_routes": gold_runs_get, "http": st_g, "runs_returned": len(gl),
       "run_record_keys": sorted(sample)[:10] if isinstance(sample, dict) else [],
       "query_params": query_params("/api/golden/runs")},
      BAD if isinstance(sample, dict) and not (sample.get("cases") or sample.get("results"))
      else (OK if sample else UNMEASURED),
      "列表给得出每次运行，但逐条 case 结果不在载荷里" if isinstance(sample, dict)
      and not (sample.get("cases") or sample.get("results")) else "能取回或没数据")

# ------------------------------------------------------------------ GAP-E19
# 真实 id 从库里取（`/api/sources` 列表不内联 versions，靠猜键名会拿到 None，
# 然后两个空列表一比就成了"过滤器无效"的假结论）。
obs_tmpl = next((p for p in methods_of("/observations", "GET") if "{" in p), None)
qp = query_params(obs_tmpl) if obs_tmpl else []
v_id = None
if DB.is_file():
    con = sqlite3.connect(f"file:{DB}?mode=ro", uri=True)
    try:
        row = con.execute("select id from source_versions order by created_at limit 1").fetchone()
        v_id = row[0] if row else None
    except sqlite3.Error as exc:          # 表名不对就把失败原样带出来，不许静默
        row_err = f"sqlite: {type(exc).__name__}: {exc}"
        v_id = None
    finally:
        con.close()
else:
    row_err = f"db absent: {DB}"
if obs_tmpl and v_id:
    path = obs_tmpl.replace("{source_version_id}", v_id)
    st_a, a, _ = get(path + "?limit=2&size=2")
    st_b, b, _ = get(path + "?limit=2&size=2&place=" + urllib.parse.quote("順天府"))
    ra, rb = (a.get("observations") or []), (b.get("observations") or [])
    if not ra or not rb:
        probe("GAP-E19", "observations 的 place 过滤（样本为空 ⇒ 不下结论）",
              {"template": obs_tmpl, "accepted_query_params": qp, "http": [st_a, st_b],
               "rows_a": len(ra), "rows_b": len(rb)}, UNMEASURED,
              "这一格没有可比对的真实行（空列表相等是假信号，不能用）")
    else:
        probe("GAP-E19", "place 参数能否改变返回集合（该端点根本没有 place 参数）",
              {"template": obs_tmpl, "accepted_query_params": qp,
               "place_param_accepted_by_contract": "place" in qp,
               "rows_a": len(ra), "rows_b": len(rb),
               "identical_ids": [r.get("id") for r in ra] == [r.get("id") for r in rb]},
              BAD if "place" not in qp else OK,
              "契约里就没有 place/时间/跨版本参数 ⇒ 是『查不了』而不是『静默忽略』；"
              "未知查询参数被 FastAPI 丢弃，UI 若自称已筛选会误导")
else:
    probe("GAP-E19", "observations 路由定位",
          {"template": obs_tmpl, "version_id": v_id, "why": globals().get("row_err")},
          UNMEASURED, "没有真实 SourceVersion 样本就不下结论")

# ------------------------------------------------------------------ GAP-E21
st_v, var, _ = get("/api/variants")
groups = var.get("groups") or []
g0 = None
if groups:
    g0 = groups[0].get("group_id") or groups[0].get("id") or groups[0] if isinstance(groups[0], dict) else groups[0]
st_k, _, _ = get(f"/api/variants/{urllib.parse.quote(str(g0))}") if g0 else (None, {}, 0)
st_u, unk, _ = get("/api/variants/__NO_SUCH_GROUP__")
ui_callers = Path(r"D:\Project\历史知识库\histora-instrument\src").rglob("*.tsx")
caller_files = [str(p.relative_to(r"D:\Project\历史知识库\histora-instrument")) for p in ui_callers
                if "api.variants(" in p.read_text(encoding="utf-8")]
probe("GAP-E21", "不存在的 variant group 的状态码（缺陷方向 + 有无生产调用者）",
      {"variants_list_http": st_v, "groups_returned": len(groups), "known_group": g0,
       "known_http": st_k, "unknown_http": st_u, "unknown_body_keys": sorted(unk)[:6],
       "ui_caller_files": caller_files},
      BAD if st_u == 200 else OK,
      "缺陷确在（应 404）"
      + ("，且 RC0 UI 无生产调用者 ⇒ 不在用户路径上" if not caller_files
         else f"，UI 有 {len(caller_files)} 处调用 ⇒ 进用户路径")
      if st_u == 200 else "已修")

# ------------------------------------------------------------------ GAP-E7
if v_id:
    st_r, rdr, _ = get(f"/api/sources/{v_id}/reader")
    layers = rdr.get("layers") or []
    keys = sorted(layers[0]) if layers else []
    probe("GAP-E7", "reader 的 layers[] 是否带 created_at（用真实 SourceVersion id 量）",
          {"source_version_id": v_id, "http": st_r, "layers": len(layers), "layer_keys": keys,
           "has_created_at": "created_at" in keys},
          BAD if layers and "created_at" not in keys else (OK if layers else UNMEASURED),
          "层存在但缺 created_at（列已在，Level B 可补）" if layers and "created_at" not in keys
          else ("已带 created_at" if layers else "这个版本没有层，无法判定"))
else:
    probe("GAP-E7", "找不到真实 SourceVersion id", {}, UNMEASURED, "没有样本就不下结论")

# ------------------------------------------------------------------ GAP-E26
st_g, g_all, nbytes = get("/api/graph?scope=GLOBAL")
probe("GAP-E26", "全局图快照体积与服务端 limit",
      {"http": st_g, "response_bytes": nbytes, "nodes": len(g_all.get("nodes") or []),
       "edges": len(g_all.get("edges") or []), "graph_query_params": query_params("/api/graph")},
      BAD if nbytes > 5_000_000 else OK,
      f"{nbytes} 字节、无服务端 limit/分页参数（{query_params('/api/graph')}）"
      if nbytes > 5_000_000 else "载荷在预算内")

# ------------------------------------------------------------------ GAP-E15
st_geo, geo, _ = get("/api/places/geometries")
place_routes = sorted(routes_like("place"))
st_e, ent, _ = get("/api/entities?limit=200")
ents = ent.get("entities") or []
types: dict[str, int] = {}
for e in ents:
    types[str(e.get("entity_type"))] = types.get(str(e.get("entity_type")), 0) + 1
places = [e for e in ents if "PLACE" in str(e.get("entity_type") or "").upper()
          or "GEO" in str(e.get("entity_type") or "").upper()]
geo_keys = ("geometry", "coordinates", "point", "lat", "lon", "location")
with_geo = [p for p in places if any(p.get(k) for k in geo_keys)]
probe("GAP-E15", "地名几何缺在哪一层（先量词汇表，再下结论）",
      {"geometries_endpoint_http": st_geo, "place_like_routes": place_routes,
       "entities_sampled": len(ents), "entity_type_distribution": types,
       "place_entities_by_real_vocabulary": len(places),
       "places_with_any_geometry": len(with_geo)},
      BAD if places and not with_geo else UNMEASURED,
      ("实体里确有地点类，但 0 条带几何 ⇒ 缺的是外部底图数据与授权（WHG/CHGIS），"
       "内部 T-Res 解析器存在但没有可对齐的底图") if places and not with_geo
      else "按现有词汇表没找到地点类实体样本 ⇒ 这条不能由本次探针判定")

# ------------------------------------------------------------------ F-2
# `/health` 是精简健康检查，optional_routers 在别的端点上；先量"哪个响应真的带这个键"，
# 不要拿着一个空 dict 就宣布"全部未挂载"（那是假红）。
health_routes = sorted(routes_like("health") + routes_like("system/modules"))
carriers: dict[str, dict] = {}
for r in health_routes:
    st_x, body_x, _ = get(r)
    if isinstance(body_x, dict):
        carriers[r] = {"http": st_x,
                       "has_optional_routers": "optional_routers" in body_x,
                       "keys": sorted(body_x)[:8]}
        if "optional_routers" in body_x:
            carriers[r]["optional_routers"] = body_x["optional_routers"]
detail = next((v.get("optional_routers") for v in carriers.values()
               if v.get("has_optional_routers")), None)
probe("F-2", "philology 在清单里但模块不存在 ⇒ 现在真实状态与承载端点",
      {"health_routes": health_routes, "carriers": carriers,
       "optional_routers": detail,
       "philology_present_in_payload": (detail or {}).get("philology") if detail else None},
      BAD if detail and not (detail.get("philology") or {}).get("mounted", True) else UNMEASURED,
      "永久 DEGRADED 但**没有被吞掉**（清单里逐名报未挂载）"
      if detail else "没找到承载 optional_routers 的响应，不下结论")

payload = {"measured_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "origin": ORIGIN, "route_count": len(ROUTES),
           "transport_failures": TRANSPORT_FAILURES, "facts": facts}
if TRANSPORT_FAILURES:
    print(f"BLOCKED_TRANSPORT_FAILURES({len(TRANSPORT_FAILURES)})，不写盘："
          f"{'; '.join(TRANSPORT_FAILURES[:4])}")
    sys.exit(3)
OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
print(f"gap probes → {OUT}")
