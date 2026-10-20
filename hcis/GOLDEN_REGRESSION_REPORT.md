# HCIS RC0 — Golden Regression Report

对应要求：docs/32（Golden Case / Regression）、门禁 J；证据：`reports/real_run_metrics.json → golden_regression`、
`hcis/services/golden.py`、`hcis/services/golden_runners.py`，以及测试
`tests/adversarial/test_items12_43_remaining_hard_rules.py`、
`tests/adversarial/test_item09_copied_source_does_not_inflate_independence.py`、
`tests/adversarial/test_item07_08_42_ocr_versus_variant.py`、
`tests/integration/test_end_to_end_pipeline.py`、`tests/acceptance/test_architecture_freeze_objects.py`。

## 1. 语料与运行器

7 条 `GoldenCase`（`seed_from_fixtures()`，`promote_human_adjudication()` 可把人审纠错升为未来用例，provenance=`HUMAN_ADJUDICATION`）：

| task_class | 条数 | 断言要点 |
|---|---|---|
| `HEARSAY_CLASSIFICATION` | 2 | `聞/或云` 类句必须落 `REPORTED/RUMORED`，且**不得**产出 `VERIFIED` FactCandidate |
| `SOURCE_GENEALOGY` | 1 | 同书不同版必须归入同一独立簇、不同书保持分簇；输出 raw vs independent 两个计数 |
| `TEXTUAL_VARIANT` | 2 | 两原始版本分歧 = `GENUINE_TEXTUAL_VARIANT`；同层 OCR 分歧 = `OCR_ERROR_CANDIDATE`；形近只降置信度 |
| `STRUCTURED_OBSERVATION` | 2 | 单元格定位（sheet/row/column/cell）+ 原值不被归一化覆盖 + 无规则单位不得出现现代数值 |

`golden_runners.py` 对每条用例跑真实服务函数（不是字符串比对桩），并逐条检查
`expected` 的 locator 是否指向库中**确实存在**的 SourceLocation——这就是 `hallucinated_locator_count` 的定义。

## 2. 本轮实测（2026-10-06T03:12Z）

```
regression_run_id 8fd6655c-15ca-51aa-99ff-88cb63823d8d   component hcis-core-rules → rules-rc0-1
pass_rate 1.0   passed 7   failed 0   invalid_json 0   hallucinated_locator_count 0   mean_latency_ms 0.224
thresholds {min_pass_rate: 0.8, max_regression: 0.1, hallucinated_locator_count_must_be: 0}
per_task   HEARSAY_CLASSIFICATION 2/2 · SOURCE_GENEALOGY 1/1 · TEXTUAL_VARIANT 2/2 · STRUCTURED_OBSERVATION 2/2
promotion  CANDIDATE_APPROVED  blockers []
```

第二次运行（`from=rules-rc0-1 → rules-rc0-1-adversarial`）同样 7/7、`hallucinated=0`，
`history` 两条 `RegressionRun` 均在库可查（含 `component/from/to/pass_rate/decision`）。

**必须说清的一点：** 本轮的 "adversarial" 版本标识并不改变被测实现，因此两次都通过只证明
「运行器稳定 + 无幻觉定位」，**不**证明晋升门会拦下真实退步。拦截能力由测试证明：
`tests/adversarial/test_items12_43_remaining_hard_rules.py::test_item40_upgrade_gate_blocks_on_regression`
注入一个在某一 task_class 上退步的 runner 后，
断言 `promotion.decision == "BLOCKED_PENDING_REVIEW"` 且 `blockers` 非空（同文件 L264–287）。

## 3. 晋升门语义

`GoldenService._promotion()`：任一条件不满足即 `BLOCKED_PENDING_REVIEW` ——
`pass_rate < min_pass_rate`、相对上一版本的退步幅度 `> max_regression`、
`hallucinated_locator_count > 0`、以及按 task_class 出现的**新增失败**。
判定随 `RegressionRun` 落库，`history()` 可回溯；新模型不会因为"更新"而被晋升。

## 4. 已知不足

- 用例总量仅 7，覆盖面（多语言层、历法边界、货币换算）仍薄；`corpus/` 里已有真实材料可继续派生用例。
- `STRUCTURED_OBSERVATION` 用例断言的是"单元格可回溯 + 原值不被改写"，尚未断言"换算区间必须随 rule 版本变化"（与 `KNOWN_LIMITATIONS.md` 的石制判别问题同源）。
- 运行器为确定性规则路径；接入真实模型后需把 `model_runner` 参数与 `provider/model/prompt/rule` 版本一并写入 `RegressionRun`，才能比较"模型 A vs 模型 B"。
