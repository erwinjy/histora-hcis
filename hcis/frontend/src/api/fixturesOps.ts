/* ============================================================================
 * HCIS RC0 — MOCK FIXTURES (part 2: model control / acquisition / research)
 * SYNTHETIC FIXTURES ONLY — see the header of fixtures.ts. Never cite as
 * real-data validation. Model usage figures, provider endpoints and acquisition
 * candidates are invented sample payloads with provider ids like `ollama`,
 * never evidence that a real provider was contacted.
 * ==========================================================================*/

import type {
  AcquisitionCandidate, AcquisitionProvider, BenchmarkRun, BudgetPolicy, CoverageCell,
  GoldenCase, Hypothesis, MemoryEntry, ModelProfile, Provider, RegressionRun, ResearchQuestion,
  ResearchRun, RoutingPreview, RoutingRow, RunDiff, SourceGap, UsageRow,
} from "../types";
import { ev } from "./fixtures";

/* ----------------------------------------------------------- model control */

export const providers: Provider[] = [
  { provider_id: "PRV-OLLAMA", name: "Ollama (本地)", provider_type: "OLLAMA", base_url: "http://127.0.0.1:11434", locality: "LOCAL", enabled: true, secret_status: { configured: false, source: "ENV", hint: null }, health: "READY", latency_ms: 12, model_count: 3 },
  { provider_id: "PRV-LLAMACPP", name: "llama.cpp server (本地)", provider_type: "LOCAL_HTTP", base_url: "http://127.0.0.1:8080", locality: "LOCAL", enabled: true, secret_status: { configured: false, source: "ENV", hint: null }, health: "DEGRADED", latency_ms: 31, model_count: 1 },
  { provider_id: "PRV-OPENAI", name: "OpenAI 兼容端点", provider_type: "OPENAI_COMPATIBLE", base_url: "https://api.example-llm.test/v1", locality: "CLOUD", enabled: true, secret_status: { configured: true, source: "OS_KEYRING", hint: "keyring: hcis/prv-openai (••••尾4=fixture)" }, health: "READY", latency_ms: 480, model_count: 2 },
  { provider_id: "PRV-ANTHROPIC", name: "Anthropic", provider_type: "ANTHROPIC", base_url: "https://api.anthropic.test", locality: "CLOUD", enabled: false, secret_status: { configured: false, source: "MISSING", hint: "未配置密钥：provider 不可用" }, health: "AUTH_ERROR", latency_ms: null, model_count: 0 },
];

export const modelProfiles: ModelProfile[] = [
  { model_profile_id: "MP-1", provider_id: "PRV-OLLAMA", model_id: "qwen2.5:7b-instruct", discovered: true, capabilities: ["TEXT", "JSON_SCHEMA"], status: "READY", context_length: 32_768, cost_per_1k_input: 0, cost_per_1k_output: 0 },
  { model_profile_id: "MP-2", provider_id: "PRV-OLLAMA", model_id: "qwen2.5:3b", discovered: true, capabilities: ["TEXT"], status: "READY", context_length: 32_768, cost_per_1k_input: 0, cost_per_1k_output: 0 },
  { model_profile_id: "MP-3", provider_id: "PRV-OLLAMA", model_id: "llava:13b", discovered: true, capabilities: ["VISION", "TEXT"], status: "READY", context_length: 4_096, cost_per_1k_input: 0, cost_per_1k_output: 0 },
  { model_profile_id: "MP-4", provider_id: "PRV-LLAMACPP", model_id: "gemma-3-4b-it", discovered: false, capabilities: ["TEXT"], status: "DEGRADED", context_length: 8_192, cost_per_1k_input: 0, cost_per_1k_output: 0 },
  { model_profile_id: "MP-5", provider_id: "PRV-OPENAI", model_id: "gpt-4o-mini", discovered: true, capabilities: ["TEXT", "JSON_SCHEMA", "EMBEDDING", "RERANK"], status: "READY", context_length: 128_000, cost_per_1k_input: 0.15, cost_per_1k_output: 0.6 },
  { model_profile_id: "MP-6", provider_id: "PRV-OPENAI", model_id: "manuel-declare-128k", discovered: false, capabilities: ["TEXT"], status: "UNAVAILABLE", context_length: null, cost_per_1k_input: null, cost_per_1k_output: null },
];

const TASKS = [
  "DOCUMENT_METADATA", "STRUCTURE_RECONSTRUCTION", "ENTITY_EXTRACTION", "ENTITY_RESOLUTION",
  "TIME_NORMALIZATION", "PLACE_RESOLUTION", "EVENT_EXTRACTION", "CLAIM_EXTRACTION",
  "SOURCE_CRITICISM", "VARIANT_ANALYSIS", "CONFLICT_ANALYSIS", "TABLE_SEMANTIC_MAPPING",
  "PROXY_INTERPRETATION", "RESEARCH_SYNTHESIS", "FUTURE_CAUSAL_REASONING", "FUTURE_COUNTERFACTUAL",
];

export const routingRows: RoutingRow[] = TASKS.map((t, i) => ({
  task_class: t,
  mode: i % 3 === 0 ? "FIXED" : i % 3 === 1 ? "PREFERRED_WITH_FALLBACK" : "AUTO",
  primary: i % 4 === 0 ? "qwen2.5:7b-instruct" : i % 4 === 2 ? "gpt-4o-mini" : "qwen2.5:3b",
  fallback: i % 2 === 0 ? ["qwen2.5:7b-instruct", "gpt-4o-mini"] : ["qwen2.5:3b"],
  privacy: i % 5 === 0 ? "SOURCE_POLICY" : i % 5 === 1 ? "LOCAL_ONLY" : "LOCAL_PREFERRED",
  notes: t === "FUTURE_CAUSAL_REASONING" ? "RC0 仅保留 hook，不调用。" : t === "TIME_NORMALIZATION" ? "确定性规则优先，模型仅补充。" : null,
}));

export const routingPreviews: RoutingPreview[] = [
  { task_class: "CLAIM_EXTRACTION", chosen: "qwen2.5:7b-instruct", blocked: false, block_reason: null, escalation_path: [{ tier: 1, model: "qwen2.5:3b", reason: "default" }, { tier: 2, model: "qwen2.5:7b-instruct", reason: "confidence_below_threshold(0.5)" }] },
  { task_class: "SOURCE_CRITICISM", chosen: null, blocked: true, block_reason: "BLOCKED_PRIVACY_POLICY：SourceVersion=LOCAL_ONLY，且本地无 supports_vision 合格模型。禁止静默云端 fallback。", escalation_path: [{ tier: 0, model: "rule:criticism@1.2", reason: "deterministic" }, { tier: 1, model: "—", reason: "no local capable model → 停止" }] },
];

export const usageRows: UsageRow[] = [
  { day: "2026-10-05", task_class: "CLAIM_EXTRACTION", provider: "ollama", model: "qwen2.5:7b-instruct", locality: "LOCAL", calls: 412, input_tokens: 1_843_200, output_tokens: 221_000, cost_usd: 0, failures: 3, fallbacks: 12 },
  { day: "2026-10-05", task_class: "TABLE_SEMANTIC_MAPPING", provider: "ollama", model: "qwen2.5:3b", locality: "LOCAL", calls: 88, input_tokens: 301_000, output_tokens: 40_100, cost_usd: 0, failures: 6, fallbacks: 9 },
  { day: "2026-10-05", task_class: "VARIANT_ANALYSIS", provider: "openai_compatible", model: "gpt-4o-mini", locality: "CLOUD", calls: 24, input_tokens: 96_000, output_tokens: 18_400, cost_usd: 0.0254, failures: 1, fallbacks: 2 },
  { day: "2026-10-04", task_class: "OCR", provider: "ollama", model: "llava:13b", locality: "LOCAL", calls: 1_040, input_tokens: 0, output_tokens: 0, cost_usd: 0, failures: 41, fallbacks: 0 },
  { day: "2026-10-04", task_class: "SOURCE_CRITICISM", provider: "openai_compatible", model: "gpt-4o-mini", locality: "CLOUD", calls: 5, input_tokens: 12_000, output_tokens: 2_100, cost_usd: 0.0031, failures: 5, fallbacks: 0 },
];

export const budget: BudgetPolicy = {
  daily_limit_usd: 0.50, monthly_limit_usd: 8.00, cloud_allowed: true, block_on_limit: true,
  spent_today_usd: 0.0285, spent_month_usd: 1.41,
};

export const benchmarkRuns: BenchmarkRun[] = [
  { run_id: "BMR-9", component: "claim_extraction", at: "2026-10-04T02:00:00Z", cases: 60, passed: 52, failed: 8, note: "golden corpus v3；benchmark 分数不是历史真值。" },
  { run_id: "BMR-8", component: "time_normalization", at: "2026-10-01T02:00:00Z", cases: 40, passed: 39, failed: 1, note: "干支/朔闰规则回归。" },
];

/* ------------------------------------------------------------- acquisition */

export const acquisitionProviders: AcquisitionProvider[] = [
  { provider_id: "ACQ-NNCL", name: "中华古籍资源库（国家图书馆）", institution: "中国国家图书馆", kind: "IIIF", access: "OPEN", health: "READY", rate_note: "1 req/2s；禁止批量抓取", discovery_only: false },
  { provider_id: "ACQ-HARVYENCHING", name: "哈佛燕京图书馆数字馆藏", institution: "Harvard-Yenching Library", kind: "OAI_PMH", access: "OPEN", health: "READY", rate_note: "OAI 60 req/min", discovery_only: false },
  { provider_id: "ACQ-NPH", name: "台北故宫博物院文献丛刊", institution: "National Palace Museum (Taipei)", kind: "IIIF", access: "SUBSCRIPTION", health: "DEGRADED", rate_note: null, discovery_only: true },
  { provider_id: "ACQ-OPENUPL", name: "官方开放数据平台（历史户籍统计）", institution: "National Bureau of Statistics (open data)", kind: "DATASET_API", access: "LOGIN_REQUIRED", health: "UNAVAILABLE", rate_note: "429 后须尊重 retry-after", discovery_only: true },
];

export const candidates: AcquisitionCandidate[] = [
  {
    candidate_id: "CND-1", provider_id: "ACQ-NNCL", provider_name: "中华古籍资源库", institution: "中国国家图书馆",
    repository: "善本古籍阅览室", title: "《崇祯长编》残卷（写本）", date_label: "崇祯朝写本", source_class: "VERITABLE_DRAFT",
    identifier: "nncl-gj-000123", landing_url: "https://example.org/nncl/gj/000123",
    rights: { rights_status: "CLEARED", license: "Public Domain（作品本身）", download_allowed: true, analysis_allowed: true, redistribution_allowed: false, attribution_required: true, policy_source: "站点使用条款（fixture）", policy_checked_at: "2026-10-05T00:20:00Z" },
    acquisition_mode: "AUTO_DOWNLOAD", download_state: "READY",
    why_recommended: [
      { reason: "覆盖当前缺口：崇祯二年京师兵额的独立一手记录", weight: 0.9 },
      { reason: "时间/地点与 EVT-001 匹配", weight: 0.7 },
      { reason: "明确的公有领域声明，允许下载与分析", weight: 0.6 },
    ],
    gap_ref: "GAP-001", imported_source_id: "SRC-001", search_origin: "query:崇祯长编 京营 兵额",
  },
  {
    candidate_id: "CND-2", provider_id: "ACQ-HARVYENCHING", provider_name: "哈佛燕京图书馆", institution: "Harvard-Yenching Library",
    repository: "Chinese Rare Books", title: "《明季北略》初刻本", date_label: "清初刻本", source_class: "NARRATIVE",
    identifier: "hyccd-3000456", landing_url: "https://example.org/harvard-yenching/3000456",
    rights: { rights_status: "RIGHTS_UNKNOWN", license: null, download_allowed: false, analysis_allowed: true, redistribution_allowed: false, attribution_required: true, policy_source: "馆方条款未明确批量抓取", policy_checked_at: "2026-10-05T00:22:00Z" },
    acquisition_mode: "METADATA_AND_LINK", download_state: "NOT_STARTED",
    why_recommended: [{ reason: "可能保留与《长编》不同的读法（异文对齐）", weight: 0.8 }, { reason: "RIGHTS_UNKNOWN：默认只保存 metadata/链接，不自动下载", weight: 0.5 }],
    gap_ref: "GAP-002", imported_source_id: null, search_origin: "query:明季北略 初刻本",
  },
  {
    candidate_id: "CND-3", provider_id: "ACQ-NPH", provider_name: "台北国立故宫博物院", institution: "National Palace Museum (Taipei)",
    repository: "中文图书丛刊", title: "《昌平州志》赋役卷", date_label: "清刻本", source_class: "LOCAL_GAZETTEER",
    identifier: "nph-778899", landing_url: "https://example.org/npm/778899",
    rights: { rights_status: "BLOCKED_RIGHTS", license: "授权仅限机构内阅览", download_allowed: false, analysis_allowed: false, redistribution_allowed: false, attribution_required: true, policy_source: "订阅条款（禁止自动化下载）", policy_checked_at: "2026-10-05T00:25:00Z" },
    acquisition_mode: "BLOCKED_RIGHTS", download_state: "BLOCKED_RIGHTS",
    why_recommended: [{ reason: "内容高度相关，但权利门阻断了自动获取", weight: 0.85 }],
    gap_ref: "GAP-003", imported_source_id: null, search_origin: "gap_search:GAP-003",
  },
  {
    candidate_id: "CND-4", provider_id: "ACQ-OPENUPL", provider_name: "官方开放数据平台", institution: "National Bureau of Statistics (open data)",
    repository: "历史统计专栏", title: "明代户籍与田亩统计（需登录）", date_label: "现代整理数据", source_class: "DATASET",
    identifier: "openupl-hist-12", landing_url: "https://example.org/stat/hist/12",
    rights: { rights_status: "RESTRICTED", license: "非商业个人使用", download_allowed: false, analysis_allowed: true, redistribution_allowed: false, attribution_required: true, policy_source: "需登录且禁止批量抓取", policy_checked_at: "2026-10-05T00:28:00Z" },
    acquisition_mode: "DISCOVERY_ONLY", download_state: "DISCOVERY_ONLY",
    why_recommended: [{ reason: "填补崇祯十年人口观测缺口", weight: 0.75 }, { reason: "需要登录：系统不会绕过认证或 CAPTCHA", weight: 0.4 }],
    gap_ref: "GAP-001", imported_source_id: null, search_origin: "gap_search:GAP-001",
  },
  {
    candidate_id: "CND-5", provider_id: "ACQ-HARVYENCHING", provider_name: "哈佛燕京图书馆", institution: "Harvard-Yenching Library",
    repository: "Microfilm", title: "登州府崇祯朝军册微缩", date_label: "崇祯朝", source_class: "MILITARY_ROLL",
    identifier: "hyccd-mf-0099", landing_url: "https://example.org/harvard-yenching/mf/0099",
    rights: { rights_status: "CLEARED", license: "CC0（元数据）/ 影像公有领域", download_allowed: true, analysis_allowed: true, redistribution_allowed: true, attribution_required: false, policy_source: "馆藏开放声明", policy_checked_at: "2026-10-05T00:30:00Z" },
    acquisition_mode: "AUTO_DOWNLOAD", download_state: "DOWNLOADING",
    why_recommended: [{ reason: "潜在独立簇：地方军事一手记录", weight: 0.9 }],
    gap_ref: "GAP-001", imported_source_id: null, search_origin: "query:登州 军册 崇祯",
  },
];

export const gaps: SourceGap[] = [
  { gap_id: "GAP-001", object_ref: "fact_candidate:FC-003", object_label: "崇祯十年京畿米价每石约 0.75 两", kind: "SINGLE_SOURCE", what_is_missing: "仅 1 个来源（CLU-2），缺独立于史馆系统的价格记录。", target_time: "崇祯十年", target_place: "昌平州/顺义县", preferred_source_class: "地方档册/账簿", candidate_institutions: ["中国国家图书馆", "Harvard-Yenching"], query_plan: ["崇祯十年 粮价 档册", "昌平 州志 赋役", "prices Beijing 1637 ledger"], searches_for: { confirming: 3, contradicting: 2, independent: 4 }, status: "SEARCHED" },
  { gap_id: "GAP-002", object_ref: "conflict:CFL-001", object_label: "京师守军兵额冲突", kind: "NO_INDEPENDENT_SOURCE", what_is_missing: "支持侧 3 源同簇，需异源兵额。", target_time: "崇祯二年十二月", target_place: "京师", preferred_source_class: "MILITARY_ROLL", candidate_institutions: ["台北故宫", "Harvard-Yenching"], query_plan: ["京营 兵额 崇祯二年", "tu men register 1629"], searches_for: { confirming: 2, contradicting: 2, independent: 3 }, status: "OPEN" },
  { gap_id: "GAP-003", object_ref: "entity:ENT-001", object_label: "周延儒（身份 DISPUTED）", kind: "DISPUTED_IDENTITY", what_is_missing: "同名进士需分拆证据。", target_time: null, target_place: null, preferred_source_class: "传记/进士题名录", candidate_institutions: ["中国国家图书馆"], query_plan: ["周延儒 进士 万历"], searches_for: { confirming: 1, contradicting: 2, independent: 2 }, status: "OPEN" },
];

export const acquisitionHistory = [
  { at: "2026-10-05T00:31:00Z", candidate_id: "CND-5", action: "DOWNLOAD", provider: "ACQ-HARVYENCHING", url: "https://example.org/harvard-yenching/mf/0099.tif", hash: "fixture:cc119a…", result: "DOWNLOADING", connector: "IIIF", rights_at_time: "CLEARED", why: "gap_search:GAP-001 → 潜在独立簇" },
  { at: "2026-10-05T00:26:00Z", candidate_id: "CND-3", action: "BLOCKED", provider: "ACQ-NPH", url: "https://example.org/npm/778899", hash: null, result: "BLOCKED_RIGHTS", connector: "IIIF", rights_at_time: "BLOCKED_RIGHTS", why: "政策禁止自动化下载；仅保留 metadata/链接" },
  { at: "2026-10-04T22:40:00Z", candidate_id: "CND-1", action: "IMPORT", provider: "ACQ-NNCL", url: "https://example.org/nncl/gj/000123", hash: "fixture:1f3ac9…SV001", result: "IMPORTED → SRC-001", connector: "IIIF", rights_at_time: "CLEARED", why: "为什么搜索它：兵额缺口；导入时 SHA256 已锁定" },
];

/* ---------------------------------------------------------------- research */

export const questions: ResearchQuestion[] = [
  { question_id: "RQ-1", question: "崇祯二年京师守军实际兵力是否被系统性高估？", scope: { time: "1629-1630", place: "京师", topic: "troop_strength" }, status: "OPEN", hypothesis_count: 2, run_count: 3, created_at: "2026-10-03T05:00:00Z" },
  { question_id: "RQ-2", question: "崇祯十年京畿粮价上涨与军事征发的关联？", scope: { time: "1637", place: "昌平州" }, status: "OPEN", hypothesis_count: 1, run_count: 1, created_at: "2026-10-02T09:00:00Z" },
];

export const hypotheses: Hypothesis[] = [
  {
    hypothesis_id: "HYP-1", research_question_id: "RQ-1",
    statement: "「京营兵三万」为额兵口径而非实数，实数更接近不满二万的奏言。",
    status: "CONTESTED",
    supporting: [ev({ evidence_id: "EVD-105", original_text: "兵科给事中上言：城守之兵实不满二万。", locator_label: "《崇祯长编》p.312 b2/p1", locator: { source_version_id: "SV-001", page: 312, block_id: "b2", paragraph_id: "p1" }, relation: "SUPPORTS" })],
    contradicting: [ev({ evidence_id: "EVD-104", source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", version_id: "SV-004", layer_id: "LAY-040", original_text: "实发兵三万一千二百。", locator_label: "档册 sheet「兵额」D8", locator: { source_version_id: "SV-004", sheet: "兵额", row: 8, column: 4, cell: "D8" }, relation: "CONTRADICTS", independence_cluster: "CLU-2" })],
    falsification_conditions: ["出现独立簇的一手支粮记录且指向三万口径", "证明奏言中的「城守之兵」仅指城上班次而非全部守军"],
    independent_cluster_count: 2, raw_source_count: 4,
  },
  {
    hypothesis_id: "HYP-2", research_question_id: "RQ-1",
    statement: "三源「三万」同出一上游，不能作为三重独立证据。",
    status: "SUPPORTED",
    supporting: [ev({ evidence_id: "EVD-302", source_id: "SRC-003", source_title: "《明季北略》", version_id: "SV-003", layer_id: "LAY-030", original_text: "京兵三万，列于外城（含相同罕见讹字）", locator_label: "《明季北略》p.88 p1", locator: { source_version_id: "SV-003", page: 88, paragraph_id: "p1" } })],
    contradicting: [], falsification_conditions: ["文本对齐显示《明季北略》另有独立祖本"],
    independent_cluster_count: 1, raw_source_count: 3,
  },
];

export const coverageCells: CoverageCell[] = [
  { cell_id: "CV-1", dimensions: { time: "崇祯二年", place: "京师", topic: "troop_strength" }, source_count_raw: 4, source_count_independent: 2, claim_count: 3, observation_count: 1, coverage_level: "THIN", evidence: [ev({ evidence_id: "EVD-101", original_text: "京营兵三万列阵于外城之外", locator_label: "《崇祯长编》p.312 b1/p1", locator: { source_version_id: "SV-001", page: 312, char_start: 12, char_end: 33 } })] },
  { cell_id: "CV-2", dimensions: { time: "崇祯二年", place: "京师", topic: "siege_logistics" }, source_count_raw: 1, source_count_independent: 1, claim_count: 1, observation_count: 0, coverage_level: "SINGLE_SOURCE", evidence: [ev({ evidence_id: "EVD-104", source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", version_id: "SV-004", layer_id: "LAY-040", original_text: "招募官军月粮支给册", locator_label: "档册 sheet「兵额」D8", locator: { source_version_id: "SV-004", sheet: "兵额", row: 8, column: 4, cell: "D8" }, independence_cluster: "CLU-2" })] },
  { cell_id: "CV-3", dimensions: { time: "崇祯三年", place: "登州", topic: "military" }, source_count_raw: 0, source_count_independent: 0, claim_count: 0, observation_count: 0, coverage_level: "NONE", evidence: [] },
  { cell_id: "CV-4", dimensions: { time: "崇祯十年", place: "昌平州", topic: "grain_price" }, source_count_raw: 18, source_count_independent: 1, claim_count: 6, observation_count: 214, coverage_level: "RICH", evidence: [ev({ evidence_id: "EVD-130", source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", version_id: "SV-005", layer_id: "LAY-041", original_text: "粟米每石价银七钱五分", locator_label: "sheet「崇祯十年粮价」C12", locator: { source_version_id: "SV-005", sheet: "崇祯十年粮价", row: 12, column: 3, cell: "C12" }, independence_cluster: "CLU-2", rule_version: "metrology@v1.4" })] },
  { cell_id: "CV-5", dimensions: { time: "天启朝", place: "辽东", topic: "unknown" }, source_count_raw: 2, source_count_independent: 1, claim_count: 0, observation_count: 0, coverage_level: "UNKNOWN", evidence: [] },
];

export const runs: ResearchRun[] = [
  { run_id: "RUN-2001", research_question_id: "RQ-1", query: "京师守军 兵额 独立来源", source_snapshot_id: "SNAP-118", evidence_set_hash: "fixture:hash-2001", routing_policy_version: "routing@v7", created_at: "2026-10-04T04:00:00Z", result: { summary: "4 条主张 / 3 簇 / 1 个未决口径", claim_refs: ["CLM-001", "CLM-003", "CLM-005"], evidence_count: 8, unresolved: 2 } },
  { run_id: "RUN-2002", research_question_id: "RQ-1", query: "京师守军 兵额 独立来源（新增档册后）", source_snapshot_id: "SNAP-121", evidence_set_hash: "fixture:hash-2002", routing_policy_version: "routing@v8", created_at: "2026-10-05T02:00:00Z", result: { summary: "5 条主张 / 3 簇 / FC-001 降为 DISPUTED", claim_refs: ["CLM-001", "CLM-003", "CLM-005", "CLM-002"], evidence_count: 11, unresolved: 1 } },
];

export const runDiff: RunDiff = {
  run_a: "RUN-2001", run_b: "RUN-2002",
  added: [{ ref_id: "EVD-104", label: "档册 D8 实发兵三万一千二百（新增独立簇）" }, { ref_id: "CLM-002", label: "兵号十万" }],
  removed: [{ ref_id: "EVD-140", label: "传教士译文证据（降级为派生层，不计权）" }],
  changed: [{ ref_id: "FC-001", before: "PROBABLE 0.62", after: "DISPUTED 0.51" }],
  snapshot_note: "两次 run 的 source_snapshot_id 不同（SNAP-118 → SNAP-121），差异可复现。",
};

export const goldenCases: GoldenCase[] = [
  { case_id: "GC-1", task_class: "TIME_NORMALIZATION", version: "3", label: "崇祯二年十一月己巳 → 区间", last_result: "PASS" },
  { case_id: "GC-2", task_class: "CLAIM_EXTRACTION", version: "3", label: "「号十万」须标 RUMORED", last_result: "PASS" },
  { case_id: "GC-3", task_class: "VARIANT_ANALYSIS", version: "2", label: "三万/五万 须判为 OCR_ERROR_CANDIDATE", last_result: "FAIL" },
  { case_id: "GC-4", task_class: "ENTITY_RESOLUTION", version: "1", label: "周揆 → 周延儒（不同人不得合并）", last_result: "NOT_RUN" },
];

export const regressionRuns: RegressionRun[] = [
  { run_id: "RG-3", component: "claim_extraction", from_version: "routing@v7", to_version: "routing@v8", at: "2026-10-05T03:00:00Z", passed: 51, failed: 9, regressions: [{ case_id: "GC-3", before: "PASS", after: "FAIL" }] },
];

export const memoryEntries: MemoryEntry[] = [
  { entry_id: "MEM-1", level: "WORKING", label: "当前任务：兵额冲突复核", content: "聚焦 CLU-2 档册口径。", pinned: false, derived: true },
  { entry_id: "MEM-2", level: "EPISODIC", label: "2026-10-04 导入昌平档册", content: "412 observations，9 行单位未解析。", pinned: false, derived: true, evidence: ev({ evidence_id: "EVD-130", source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", version_id: "SV-005", layer_id: "LAY-041", original_text: "粟米每石价银七钱五分", locator_label: "sheet「崇祯十年粮价」C12", locator: { source_version_id: "SV-005", sheet: "崇祯十年粮价", row: 12, column: 3, cell: "C12" } }) },
  { entry_id: "MEM-3", level: "SEMANTIC", label: "口径规则：号兵≠实数", content: "「号」自称兵力一律降权，不得升为事实候选。", pinned: true, derived: false },
];

/* ------------------------------------------------------------------ misc -- */

export const localModelDiscovery = {
  provider_id: "PRV-OLLAMA",
  models: [
    { model_id: "qwen2.5:7b-instruct", size_gb: 4.7, capabilities: ["TEXT", "JSON_SCHEMA"] },
    { model_id: "qwen2.5:3b", size_gb: 2.0, capabilities: ["TEXT"] },
    { model_id: "llava:13b", size_gb: 8.0, capabilities: ["VISION", "TEXT"] },
    { model_id: "bge-m3", size_gb: 1.2, capabilities: ["EMBEDDING"] },
  ],
  discovered_at: "2026-10-05T01:00:00Z",
};
