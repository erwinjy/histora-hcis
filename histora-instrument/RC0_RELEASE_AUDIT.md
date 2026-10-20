# RC0 RELEASE AUDIT — 独立审计

生成时间：2026-10-11T11:28:12+00:00
审计树：`D:\AUDIT_F\历史知识库`（独立配置 `D:\AUDIT_F\cfg` /
独立工作区 `D:\AUDIT_F\workspace` / 端口 18998）
结论：**PASS**

## 独立性
* 复制 3999 个文件，与源码树逐文件 (路径, 大小) 对账：
  `identity_matches_source = True`
* 副本里的审计脚本 ROOT 已被改写指向副本自身：['verify_rc0_release_invariants.py', 'rc0_release_docs_check.py', 'rc0_desktop_manifest.py', 'rc0_external_geo_gate.py', 'rc0_timestamp_semantics_scan.py', 'rc0_test_suite_envelope.py']
* 后端实例：自己的配置目录与工作区；`borrowed_implementer_db = False`
* 代码级复现（都在副本里跑）：Code Lock `{"rc": 0, "tail": ["  \"status\": \"PASS\",", "  \"errors\": []", "}"]}`；
  全量测试 `{"rc": 0, "verdict": "PASS", "counts": {"passed": 778, "failed": 0, "errors": 0, "skipped": 1, "xfailed": 0, "xpassed": 0}, "envelope": {"path": "D:\\`；
  时间戳扫描 `{"rc": 0, "verdict": "NO_CANDIDATE"}`
* 不变量在审计副本里重跑：`{"rc": 1, "counts": {"PASS": 10, "NOT_MEASURED": 9}, "envelope": {"path": "D:\\AUDIT_F\\\u5386\u53f2\u77e5\u8bc6\u5e93\\histora-instrument\\reports\\rc0_release_invariants.json", "present": true, "size": 9765, "fresh_thi`

## 推翻尝试（§F22 点名项 + 两条反向标定）
| 攻击 | 结果 | 读数 |
|---|---|---|
| A2 fabricated evidence id (Evidence dead id) | DETECTED | {"nodes": ["tests/integration/test_phase_e_evidence_ids_are_real.py", "tests/integration/test_phase_f_fact_evidence_reach.py"], "mutated_rc": 1, "summary": "4 failed, 3 p |
| A5 越界路径被 _inside_vault 拒绝（含绝对路径与 ../） | DETECTED | {"probe": {"rejected_count": 3, "total": 3, "inside_allowed": true}, "rc": 0, "tail": ""} |
| A5b 撤掉守卫后同一探针立刻报泄漏（证明那一格有牙） | DETECTED | {"probe_after_removal": {"rejected_count": 0, "total": 3, "inside_allowed": true}, "byte_exact_restore": true} |
| A6 审计发现：策略原因 token 未被测试钉住（如实登记，不粉饰） | DETECTED | {"label_mutation_rc": 0, "conclusion": "这是'量具有洞'而不是'产品造假'；已写进审计结论与 RC1 项"} |
| A6b 撤掉 LOCAL_ONLY 判据后隐私验收测试必须变红 | DETECTED | {"decision_mutation_rc": 1, "tail": "1 failed in 0.07s", "byte_exact_restore": true} |
| A7 optional router omission (缺席必须点名，不许静默) | DETECTED | {"gates_route_state": {"mounted": false, "reason": "ModuleNotFoundError: No module named 'hcis.api.routes.gates'"}, "api_gates_http": 404, "module_restored": true} |
| A8 cross-origin failure (陌生 Origin 不被放行) | DETECTED | {"origin_sent": "http://evil.example", "allow_origin_header": null, "http": 200} |
| A13 backend 停机时探针拒绝下结论（不覆盖旧信封、不写通过） | DETECTED | {"probes_rc": 3, "tail": ["                   observed={\"health_routes\": [], \"carriers\": {}, \"optional_routers\": null, \"philology_present_in_payload\": null}", "   |
| A11 假图边被不变量第 14 项拦下 | DETECTED | {"item14": "FAIL", "rc2": 1, "edge_planted": true} |
| A12 假坐标列被几何扫描器抓到 | DETECTED | {"geo_gate_status": "FAIL", "geometry_columns": {"entities": {"columns": ["latitude"], "rows_with_value": 0, "total_rows": 0}}, "geo_gate_rc": 1} |
| A1 GAP-E4 的假重算时间被扫描器拦下 | DETECTED | {"verdict_after_attack": "FAIL", "rc": 1, "byte_exact_restore": true} |
| A3 测试改写用户指针会被会话护栏拦下 | DETECTED | {"rc": 1, "guard_message_present": true, "real_appdata_untouched": true} |
| A15 假 OCR READY 被诚实性测试拦下 | DETECTED | {"mutated_rc": 1, "tail": ["1 failed, 2 passed, 1 warning in 3.91s"], "byte_exact_restore": true} |
| A9 stale UI bundle 被新鲜度判据拦下 | DETECTED | {"bundle_found": true, "after_renaming": {"manifest_status": "FAIL", "freshness": {"bundle_name_matches": false, "bundle_hash_matches": true, "stale_bundle_present": true |
| A10 stale Python package（输入比 exe 新）被 build_inputs 拦下 | DETECTED | {"verdict": "FAIL", "reason": "有构建输入比 exe 新 ⇒ exe 不含那次改动", "mtime_restored": true} |
| A16 文档里的假不变量条数被核对器拦下 | DETECTED | {"rc": 1, "tail": ["", "Release docs check: FAIL  {'PASS': 9, 'FAIL': 3, 'NOT_MEASURED': 0}", "→ D:\\AUDIT_F\\历史知识库\\histora-instrument\\reports\\rc0_release_docs_check.j |
| A14 空实例不许靠空集合相等变绿 | DETECTED | {"not_measured_items": 9, "green_corpus_items": [], "statuses": {"01_claim_fact_separation": "PASS", "c02_evidence_pk_resolvable": "NOT_MEASURED", "03_fact_to_evidence":  |

统计：detected=17 / total=17；
未被抓到：[]；量不到：[]。

## 攻击之后的复原
[
 {
  "file": "hcis/backend/hcis/api/views.py",
  "identical_to_source": true
 },
 {
  "file": "hcis/backend/hcis/api/routes/sources.py",
  "identical_to_source": true
 },
 {
  "file": "hcis/backend/hcis/api/routes/model_control.py",
  "identical_to_source": true
 },
 {
  "file": "hcis/backend/hcis/api/routes/knowledge.py",
  "identical_to_source": true
 },
 {
  "file": "hcis/backend/hcis/adapters/paddleocr.py",
  "identical_to_source": true
 },
 {
  "file": "histora-instrument/RELEASE_NOTES_RC0.md",
  "identical_to_source": true
 }
]

用户全局状态（`%APPDATA%\HCIS`）在整轮审计前后一致：
`True`

## 审计没有复现的部分（诚实记录）
["语料相关不变量（审计副本是独立空工作区，这里刻意不借实现侧的库）", "exe 启动（审计副本没有重打 exe：Desktop 构建/启动由实现侧信封与 §F14/F15 的 sha 绑定）"]
