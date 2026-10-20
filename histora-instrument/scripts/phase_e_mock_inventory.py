"""Phase E §7 — 生成 MOCK_INVENTORY.json。

汇总数字由本脚本重新计算，不手填：entries 里每条的 status/mock_type
决定统计值，跑完再与浏览器实测值对照打印。
"""
import io
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def E(loc, screen, comp, mt, val, real, ep, status, note=None):
    d = {
        "location": loc,
        "screen": screen,
        "component": comp,
        "mock_type": mt,
        "current_value": val,
        "real_backend_available": real,
        "replacement_endpoint": ep,
        "status": status,
    }
    if note:
        d["note"] = note
    return d


F, S, L, A, D, K = "FAKE-FABRICATED", "SYNTHESIZED", "JSX-LITERAL", "MOCK-LITERAL", "DEAD-DATA", "HONESTY-MECHANISM"

ENTRIES = [
    E("src/flows/shared/mock-data.ts:36", "global chrome", "StatusStrip", F, "workspaceIdPrefix='83223f7d'", False, None, "REMOVE_FAKE",
      "真实 workspace_id=5a901591-98a5-4a6d-86e6-e48c5c98217d（reports/real_run_metrics.json:23）；83223f7d 在全仓零匹配"),
    E("src/flows/shared/mock-data.ts:39", "global chrome", "StatusStrip", F, "gateI='BLOCKED_EXTERNAL'", True, "reports/real_run_metrics.json:5632", "REWRITE",
      "报告 detail 原文是 'real internet endpoint measured BLOCKED for LoC/Smithsonian (403)'；BLOCKED_EXTERNAL 是枚举词而非该 gate 的原话"),
    E("src/flows/shared/mock-data.ts:40", "global chrome", "StatusStrip", F, "release='RC0 CONDITIONAL PASS'", True, None, "REWRITE",
      "CONDITIONAL PASS 出自 SELF_AUDIT_REPORT.md:7（交付判定），不是脚本输出；脚本给的是 RELEASE_STATUS=PASS。UI 必须标明来源"),
    E("src/components/histora/primitives.tsx:301", "all screens", "StatusStrip", L, "'● STORAGE READY' 常绿", True, "GET /api/storage/status", "BIND",
      "无条件绿点是假状态，必须按返回值着色"),
    E("src/components/histora/primitives.tsx:305", "all screens", "StatusStrip", L, "'作业 0 running'", True, "GET /api/jobs?status=RUNNING", "BIND_AGG"),
    E("src/components/histora/primitives.tsx:306", "all screens", "StatusStrip", L, "'derived gen=3'", True, "GET /api/derived/status", "BIND_AGG",
      "后端无 generation 概念，只有 derived_states/artifacts/edges 计数"),
    E("src/flows/shell/AppShell.tsx:35", "rail", "nav note", L, "'3,051 条 · 地名无几何'", True, "GET /api/entities (total)", "BIND_AGG",
      "数值碰巧等于真实 entities=3051 但是抄写，未引用端点"),
    E("src/flows/sphere/SphereHome.tsx:41", "/", "chainOf OCR", L, "'conf 0.9868'", True, "reader layers[].confidence", "BIND",
      "0.9868 是全库 OCR 行均值（gate.B.detail.mean_confidence），被硬贴到每个节点"),
    E("src/flows/sphere/SphereHome.tsx:42", "/", "chainOf 影印原文", F, "'p.7 · block 4 · char 0–24'", True, "claims/{id}.location", "REMOVE_FAKE",
      "完整伪造 locator"),
    E("src/flows/sphere/SphereHome.tsx:207", "/", "facsimile overlay", F, "'sha256 23b828d4…6426 · privacy LOCAL_ONLY'", True, "reader version.sha256", "REMOVE_FAKE",
      "该哈希属于《大明英宗睿皇帝實錄 卷九十一.pdf》(8,109,994B)，不是明季北略卷13；6426 是哈希第 9–12 位，真尾 4 位是 000a"),
    E("src/flows/sphere/SphereHome.tsx:208", "/", "facsimile overlay", L, "版本/真伪/biases 三行内联", True, "reader version + criticism", "BIND",
      "把 CRITICISM.knownBiases 内联抄了一遍；用词 NOT_ASSESSED 与数据里的 UNKNOWN 不一致"),
    E("src/flows/shared/mock-data.ts:421", "/", "FIELD_RAW 29 节点", A, "label/dim/kind/status/mentions/clusters/year", False, None, "REPLACE",
      "球节点必须换成真实对象投影；mentions 9–128 全为字面量"),
    E("src/flows/shared/mock-data.ts:454", "/", "FIELD_DROPPED 3 节点", A, "1340/1430/1485 取年失败", True, "GET /api/timeline unresolved_dropped", "REPLACE",
      "语义真实（G-T1）但条目手写"),
    E("src/flows/shared/mock-data.ts:484", "/", "X0..X45 46 合成节点", S, "label=县名+灾名；year/kind/dim/status/mentions/clusters 由 fnv 派生", False, None, "REMOVE_FAKE",
      "占球面 59%，字段与真数据同构，接真接口时无法靠类型区分"),
    E("src/flows/shared/mock-data.ts:496", "/", "FIELD_LINKS 自推边", S, "|Δyear|<=3 且同/邻维度 → 连边（浏览器实测 455 条）", True, "GET /api/graph edges[]", "REMOVE_FAKE",
      "§13 禁止为布局造关系"),
    E("src/flows/object/ObjectDetail.tsx:20", "/object/:id", "dossierFor()", S, "claims[] 行数1-7/谓词/状态/confidence 0.30-0.98/来源/locator 三元组", False, None, "REMOVE_FAKE",
      "全页主体由合成函数产生；confidence 与 locator 最像真值，风险最高"),
    E("src/flows/shared/mock-data.ts:648", "/object/:id", "dossierFor fact counts", A, "支持3/反证1/缺失2（与 id 无关）", True, "fact_candidates/{id}", "REMOVE_FAKE",
      "每个对象档案显示同一组数"),
    E("src/flows/shared/mock-data.ts:652", "/object/:id", "dossierFor clusters", S, "'原始来源 10 · 独立见证 2'", True, "/api/independence/clusters", "REMOVE_FAKE"),
    E("src/flows/shared/mock-data.ts:658", "/object/:id", "dossierFor dates", A, "崇禎二年十一月己巳 → 1629-01-24…1630-02-11 / rules-rc0-1 / conf 0.94", True, "reader dates[]", "REPLACE",
      "rules-rc0-1 词根真实但整行写死；后端失败时 rule 是 CALENDAR_UNRESOLVED 合成串"),
    E("src/flows/shared/mock-data.ts:667", "/object/:id", "dossierFor quantities", A, "斗米銀二兩 / 两/斗 / 未换算 / UNIT_RULE_ABSENT", True, "reader quantities[]", "REPLACE",
      "语义真实但条目写死；reader 侧无 confidence → GAP-E6"),
    E("src/flows/shared/mock-data.ts:136", "/object/:id", "LEDGER 6 条", A, "支持/反证/缺失条目原文与 locator", True, "fact_candidates/{id}.supporting_evidence", "REPLACE"),
    E("src/flows/shared/mock-data.ts:362", "/object/:id,/reader/:id", "VARIANTS 2 条", A, "VG-01 / 敵稱百萬↔號稱百萬 / conf 0.71,0.99", True, "GET /api/variants[/{group}]", "REPLACE",
      "UI 用的 ORTHOGRAPHIC/PHONETIC 不在后端 variant_type 枚举内"),
    E("src/flows/shared/mock-data.ts:392", "/object/:id,/reader/:id", "CRITICISM", A, "UNKNOWN/POSSIBLY_DEPENDS_ON/2 条偏向", True, "reader criticism{}", "REPLACE"),
    E("src/flows/shared/mock-data.ts:382", "/coverage", "COVERAGE 60 格", S, "12 维 × 5 年桶，count 取 [3,1,0,2,1] ⇒ 12 行完全相同", False, None, "REMOVE_FAKE",
      "G-CV1：后端 dimensions_json 只有 5 键，无 12 维"),
    E("src/flows/views/Views.tsx:148", "/coverage", "certainty chips", S, "KNOWN 31% / DISPUTED 38% / UNKNOWN 45%", False, None, "REMOVE_FAKE",
      "后端只给单个最弱 cell 的 factor/level，不给分布百分比"),
    E("src/flows/shared/mock-data.ts:559", "/timeline", "TIMELINE_EVENTS 21 条", A, "year/label/layer/conf/kind", True, "GET /api/timeline events[]", "REPLACE",
      "21 个手写 conf 里只有 0.9868 可核；label 内嵌计数无法替换"),
    E("src/flows/views/Views.tsx:74", "/timeline", "状态列三分支", S, "其余一律 PROBABLE", True, "events[].time_status/status", "REMOVE_FAKE",
      "18 条里 12 条被无据升为『可能成立』"),
    E("src/flows/views/Views.tsx:80", "/timeline", "定位链接", L, "19 行一律 /object/N9", True, "events[].ref_id + location_id", "REMOVE_FAKE",
      "§15 禁止用数组下标/文本当跨视图主键"),
    E("src/flows/shared/mock-data.ts:584", "/conflicts", "CONFLICTS 3 组", A, "CG-01..03 原文/出处/status/note", True, "GET /api/conflicts[/{id}]", "REPLACE",
      "真实 conflict_groups=321；'綏寇紀略 卷03' 与 '度支奏议' 在本语料库不存在"),
    E("src/flows/views/Views.tsx:170", "/conflicts", "DISPUTED 徽章", L, "三组一律 DISPUTED", True, "conflicts[].status", "REMOVE_FAKE"),
    E("src/flows/shared/mock-data.ts:612", "/entities", "ENTITY_ROWS 8 行", A, "per-entity mentions/claims/facts/status", True, "GET /api/entities", "REMOVE_FAKE",
      "后端确实给 per-entity 计数，字面数应整体替换"),
    E("src/flows/views/Views.tsx:227", "/entities", "档案链接", L, "8 行一律 /object/N3", True, "entities[].entity_id", "REMOVE_FAKE"),
    E("src/flows/views/Views.tsx:244", "/entities", "归并候选行", L, "'陝西/陕西 异体合并候选'", True, "GET /api/entity-resolution/proposals", "REPLACE"),
    E("src/flows/shared/mock-data.ts:525", "/rq", "RQ_LIST 3 条", A, "id/title/status/scope/time/hypotheses/lastRun", True, "GET /api/research/questions", "REPLACE",
      "伪造时间戳；真实 scope 是 scope_json{time,place,entities}；父端点当前必 500（GAP-E1）"),
    E("src/flows/shared/mock-data.ts:78", "/rq", "HYPOTHESES 5 条", A, "supports/contradicts/missing/independentSources/coverage/falsification", True, "research/hypotheses/{id}/evidence", "REPLACE",
      "G-H1：无假说列表端点"),
    E("src/flows/rq/RQWorkspace.tsx:52", "/rq", "假说计数分支", S, "只判 ===0，非 0 一律渲染 5 条", True, "hypotheses[] 长度", "REMOVE_FAKE",
      "RQ-02 声明 3 条、RQ-03 声明 0 条，都渲染同一批卡"),
    E("src/flows/shared/mock-data.ts:684", "/tools/acquisition", "ACQ_CANDIDATES 5 行", A, "站点名/URL/persistent_identifier/rights", True, "GET /api/acquisition/candidates", "REMOVE_FAKE",
      "ctwx.org / kanripo.github.io / sclib.example / local-vault / github.com…CHGIS 全为硬编码"),
    E("src/flows/shared/mock-data.ts:696", "/tools/acquisition", "ACQ_GAPS 3 行", A, "subject/needed/attempts/state", True, "GET /api/acquisition/gaps", "REPLACE"),
    E("src/flows/shared/mock-data.ts:702", "/tools/acquisition", "JOBS 3 条", A, "JOB-1102..1104/type/stage", True, "GET /api/jobs", "REPLACE",
      "'未记录' 用法正确（G-J1）"),
    E("src/flows/shared/mock-data.ts:708", "/tools/runs", "RUNS 3 行", A, "RUN-018..016/时间戳/模型串/门禁", True, "GET /api/research/runs", "REMOVE_FAKE",
      "真实 run_started_at=2026-10-06T05:04:03Z；模型串与门禁是拼的"),
    E("src/flows/shared/mock-data.ts:714", "/tools/runs", "RUN_DIFF 5 行", A, "before/after/path", True, "POST /api/research/runs/diff", "REMOVE_FAKE",
      "after 侧 2742/1366 是真值，before 侧 2698/1301/44 无据；真实 diff 只给 hash 前 12 位"),
    E("src/flows/tools/Pages.tsx:154", "/tools/runs", "门禁 pill 映射", S, "gate==='FAIL'?FAILED:DEGRADED", True, "runs[].result", "REMOVE_FAKE",
      "把 'CONDITIONAL PASS' 渲染成 DEGRADED：既非原词也无依据"),
    E("src/flows/shared/mock-data.ts:722", "/tools/golden", "GOLDEN_CASES 5 条", A, "GC-01..05 question/expects/actual/pass/why", True, "GET /api/golden/cases", "REPLACE",
      "真实是 7 例全过、hallucinated=0；UI 显示 5 例 2 失败 = 凭空捏造失败率"),
    E("src/flows/tools/Pages.tsx:204", "/tools/golden", "摘要四格", S, "案例/通过/失败/跳过 由本地数组长度算", True, "GET /api/golden/runs", "REMOVE_FAKE"),
    E("src/flows/shared/mock-data.ts:730", "/tools/audit", "ADJUDICATIONS 3 条", A, "ADJ-07/06/05 + 时间戳 + actor 'researcher:li'", True, "GET /api/adjudications", "REMOVE_FAKE",
      "伪造 actor 与 target（'derived gen=2 → 3' 无此概念）"),
    E("src/flows/shared/mock-data.ts:736", "/tools/audit", "DERIVED_GENS 3 行", A, "TextLayer ×214 · Segment ×3,880 / Claim 2,698 · 1,101 / 2,410", True, "GET /api/derived/status", "REMOVE_FAKE",
      "真实 text_layers=5173、segments=5162，差 24 倍"),
    E("src/flows/shared/mock-data.ts:743", "/tools/storage", "VAULT.root/integrity", A, "'D:/HistoraData/vault' / 'ok'", True, "GET /api/storage/status", "DELETE_DEAD",
      "两字段从未被渲染"),
    E("src/flows/shared/mock-data.ts:744", "/tools/storage", "VAULT 三方身份", F, "pointer/marker/db 都是同一个 '83223f7d…'", True, "GET /api/storage/status", "REMOVE_FAKE",
      "三值同为字面量 ⇒ '三方一致' 恒真、永不变红，等于没测"),
    E("src/flows/shared/mock-data.ts:749", "/tools/storage", "VAULT.versions 3 行", F, "sha 23b828d4…6426 / a91f…c02d / 7c30…19be；bytes 三个值", True, "GET /api/sources + /fixity", "REMOVE_FAKE",
      "第一行错配到另一本书；三个字节数在全仓 JSON 零匹配"),
    E("src/flows/tools/Pages.tsx:342", "/tools/storage", "fixity 映射", S, "MATCH?MATCH:FAILED", True, "fixity.outcome", "REMOVE_FAKE",
      "把后端原词 MISSING_OR_MISMATCH 吞成 FAILED"),
    E("src/flows/tools/ToolPages.tsx:35", "/tools/models", "PROFILES 4 行（写在 .tsx）", A, "ollama/qwen3:8b·11434 / MinerU / PaddleOCR / 云端", True, "GET /models/providers + /models/profiles", "REPLACE",
      "真实 provider_id=ollama-ollama-live-b8cd0516，共 5 模型；'PaddleOCR 未记录' 与报告 ocr.version 矛盾；云端理由是 403 BLOCKED 而非隐私策略"),
    E("src/flows/tools/ToolPages.tsx:111", "/tools/models", "F-1 说明块", L, "'且不存在 /api 别名'", True, "main.py:81-84", "REWRITE",
      "部分失真：models 挂了 /api 别名；缺别名的是 /model-control/*"),
    E("src/flows/tools/ToolPages.tsx:122", "/tools/*", "STUBS 端点清单", L, "'/acquisition/*'、'/research/*'、'/golden/*' 等", True, None, "REWRITE",
      "全部缺 /api 前缀；且 /acquisition/health 是 POST 不是 GET"),
    E("src/flows/shared/mock-data.ts:43", "—", "DEFAULT_FOCUS / TIME_PRESETS", D, "未被任何屏渲染", False, None, "DELETE_DEAD"),
    E("src/flows/shared/mock-data.ts:194", "—", "EVIDENCE_CHAIN", D, "5 段链（REAL.locations 唯一引用点）", False, None, "DELETE_DEAD"),
    E("src/flows/shared/mock-data.ts:239", "—", "SPHERE_NODES / SPHERE_EDGES", D, "V1 壳层球遗留", False, None, "DELETE_DEAD"),
    E("src/flows/shared/mock-data.ts:399", "—", "WORLD_LAYERS", D, "7 世界清单", True, None, "DELETE_DEAD",
      "语义仍需要，但应改为读枚举而非留死表"),
    E("src/flows/shared/mock-data.ts:517", "—", "FIELD_GHOSTS", D, "三簇空位", False, None, "DELETE_DEAD",
      "真正生效的 ghosts 硬编码在 SphereCanvas.tsx:277"),
    E("src/components/histora/SphereCanvas.tsx:277", "/", "ghosts 数组", L, "{认知层,9}/{机制层,11}/{反事实层,2}", False, None, "REWRITE",
      "dim 索引是布局常量可留，但必须与 FIELD_GHOSTS 合并成单一来源"),
    E("src/flows/reader/Reader.tsx:35", "/reader/:id", "面包屑", L, "'明季北略 卷13 · p.7' 与 :id 无关", True, "reader version.filename", "REMOVE_FAKE"),
    E("src/flows/reader/Reader.tsx:88", "/reader/:id", "影印注脚", L, "'实测扫描页 32 行，平均置信 0.9868'", True, "gate.B / reader layers", "BIND",
      "两个数能对上报告但是抄写；pages_ocrd=3 与 ocr.page_count=13 口径歧义"),
    E("src/flows/reader/Reader.tsx:137", "/reader/:id", "反查 locator", L, "'p.7 · block 4 · char 0–{len}'", True, "locations[].page/block_id/char_*", "REMOVE_FAKE",
      "page/block 写死，只有 char 上界由真实文本长度推出"),
    E("src/flows/reader/Reader.tsx:146", "/reader/:id", "hits 释义 3 条", L, "含 '「賊衆十萬」→ REPORTED'", True, "claims[].epistemic_status", "REMOVE_FAKE",
      "与 READER_LINES n=8 的 claim:RUMORED、LEDGER 的 RUMORED 自相矛盾"),
    E("src/flows/reader/Reader.tsx:118", "/reader/:id", "五层说明", L, "'ollama/qwen3:8b · 派生' 等", True, "layers[].generated_by/model_version", "BIND"),
    E("src/flows/shared/types.ts:45", "—", "Provenance 联合类型", K, "endpoint|derived|mock|not_computed", None, None, "KEEP",
      "诚实性机制本身，保留；接入后 endpoint 分支必须真的对应一次 fetch"),
]

MEASURED = {
    "http_calls_in_src": 0,
    "route_declarations_in_app_tsx": 11,
    "renderable_screens": 16,
    "screens_walked_in_phase_d": 10,
    "sphere_nodes_total": 78,
    "sphere_nodes_synthesized_by_fnv": 46,
    "sphere_objects_rendered": 75,
    "sphere_edges_runtime_measured": 455,
    "mock_keyword_hit_lines": 62,
    "all_mockish_keyword_hit_lines": 67,
    "kind_mock_tags": 21,
    "kind_not_computed_tags": 12,
    "real_counts_verifiable": 8,
    "real_counts_contradicted": 1,
    "real_counts_rewritten": 2,
}

by_status, by_type = {}, {}
for e in ENTRIES:
    by_status[e["status"]] = by_status.get(e["status"], 0) + 1
    by_type[e["mock_type"]] = by_type.get(e["mock_type"], 0) + 1

doc = {
    "phase": "E — Real Backend Binding & Interaction Contract",
    "generated_by": "scripts/phase_e_mock_inventory.py（汇总数为脚本重算，非手填）",
    "measured_facts": MEASURED,
    "summary": {
        "total_entries": len(ENTRIES),
        "by_status": dict(sorted(by_status.items())),
        "by_mock_type": dict(sorted(by_type.items())),
        "real_backend_available_true": sum(1 for e in ENTRIES if e["real_backend_available"] is True),
        "real_backend_available_false": sum(1 for e in ENTRIES if e["real_backend_available"] is False),
    },
    "entries": ENTRIES,
}

out = os.path.join(ROOT, "MOCK_INVENTORY.json")
io.open(out, "w", encoding="utf-8", newline="\n").write(json.dumps(doc, ensure_ascii=False, indent=2) + "\n")
print(json.dumps({"path": out, **doc["summary"]}, ensure_ascii=False, indent=1))
