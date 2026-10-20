# HCIS RC0 — Research Run Reproducibility Report

对应要求：docs/31（Research Question / Hypothesis）、docs/08（增量重算）、门禁 K；
证据：`reports/real_run_metrics.json → research / reproducibility`、`hcis/services/{research,research_run,recompute,memory}.py`。

## 1. 研究层实测

```
research_question_id 7638daea-435e-561a-919c-012686b3b80d   status OPEN
hypothesis           4269e6b9-…  status OPEN  confidence 0.9
                     supporting=2  contradicting=0  missing=[]  independent_support_clusters=1
                     falsification_conditions=["若登記類來源顯示同期實際兵力明顯更大則此說明被削弱"]
                     source_gap_ids=2
coverage             cells 395 · gaps_created 395 · levels {VERY_LOW: 395}
certainty            factor 0.4  level VERY_LOW  raw_source_count 407  independent_cluster_count 1
                     reason "weakest matching cell has 1 independent cluster(s)"
```

要点：置信度不是按"材料条数"抬高的 —— `CoverageEngine` 用 **独立簇数**（`IndependenceCluster`）而不是 raw 计数，
`raw=407 / independent=1` 这种组合被如实评为 `VERY_LOW`（并且这一"1 簇"本身部分是谱系过度合并的结果，见 §4）。

## 2. 可复现记录（manifest）

`ResearchRunService.record_run()` 在写入锁定 `research_runs`（query / source_snapshot_id / evidence_set_hash /
routing_policy_version / result_json）之外，写 `ResearchRunManifest`：

```
claim_set_hash · observation_set_hash · entity_resolution_hash · genealogy_hash
model_calls_json · prompt_versions_json · rule_versions_json · parser_versions_json
schema_versions_json · application_version · third_party_lock_version · routing_policy_version
uncertainty_summary_json · generated_at / recorded_at
```

本轮两次运行（`run_one 2da186d2-…`、`run_two 3062f5d9-…`，中间重跑 evidence 与 fact 重建）：

```
diff = {added_sources: [], removed_sources: [], changed_claims: [], changed_observations: [],
        changed_models: [], changed_routing_policy: [], changed_third_party_lock: [],
        conclusion_changes: [], explanation: ["no material difference detected between the two recorded states"]}
manifest_two.claim_set_hash         c6ba11e6175253ae12e3ad17444cb10a90d3d650eaff961dbe9755e8fa6d1c05
manifest_two.observation_set_hash   371aaf62d7f6c86e13bc8ef899aa4dbba6ae631fc69d320407202f8768bb84f1
manifest_two.entity_resolution_hash 637b76312ed455a3c7a82d4414ff4241a2bf001a9d601e3d7e601a018ec85052
manifest_two.genealogy_hash         cc818dffa061befd9cae63fa35fe19d6ae324ec1fa881219404e6de9bace1b17
```

即：**同一份输入两次跑，结论与派生集合逐位相同**；变化会被归因到"来源集合 / claim / observation / model / rule / parser / lock"
哪一项上（`_why()` 生成人话解释，不是只报 diff 布尔）。

## 3. 增量重算（不是全量重跑）

- 每条派生行都写 `DependencyEdge(derived_ref → upstream_ref)`（本轮 39,743 条）：
  mention/claim/date/quantity/event 均回到 segment、source_location 与 **source_version**；
  单位换算成功后额外写 `USES_RULE → conversion-rule:<id>`（`metrology_link.py`）。
- `recompute.descendants()` 为 BFS、深度上限 12、**环安全**，且不把查询节点算作自己的后代；
  `mark_descendants_stale()` 会连带标记住变化点本身（它确实需要重算，但不是自己的后代）。
- `DerivedState` 承载 `generation / is_stale / stale_reason / extraction_run_id / upstream_versions_json`：
  上游（parser / model / rule）变化 ⇒ 只标 stale，不改写事实表；新运行**追加**世代而不是覆盖旧代
  （`tests/adversarial/test_item12_13_derived_delete_and_stale.py`、
  `tests/adversarial/test_items12_43_remaining_hard_rules.py` 的 item25 段）。
- 长时程记忆：`services/memory.py` 提供 Event/Annual/Period/Long-cycle 四层派生记忆的读写与
  `HistoricalMemory` 保留钩子（`enabled=False` 但可被稳定 ID 引用），RC0 不产出最终世界状态。

## 4. 已知不足（不粉饰）

1. `descendants()` 每次把 `dependency_edges` 全表读入内存建邻接（39k 条 ≈ 数十 MB、毫秒级，但**语料放大后是 O(E) 内存**），
   应改为按层 SQL 递归。
2. 谱系独立簇当前把 10 个版本压成 2 簇（含把 Wikisource 文本与《明英宗實錄》扫描并簇），
   使 certainty 过度保守 —— 见 `KNOWN_LIMITATIONS.md`。
3. Hypothesis 的 `supporting/contradicting` 仍靠 `topic_key` 匹配，跨表述召回不足；
   `missing` 为空不等于"无缺口"（395 个 gap 存在，但未自动挂到该假设上）。
4. 单位/历法换算的 rule 版本升级会标 stale，但 RC0 没有实现"自动重算 job"，需人工点 `POST /api/recompute`
   或 `POST /api/derived/reset`（后者按 SourceVersion 删除派生并由 vault 重建）。
