/* ============================================================================
 * HCIS RC0 — MOCK FIXTURES (part 1: storage / sources / reader / knowledge)
 *
 * >>> THESE ARE SYNTHETIC FIXTURES, NOT REAL DATA. <<<
 * Hand-written sample objects used only to render and drive the UI while the
 * FastAPI backend is being built. Loaded exclusively when VITE_HCIS_MOCK=1.
 * None of this passed through an extraction pipeline; none of it is evidence
 * about an actual historical source; nothing shown from these fixtures may be
 * reported as real-data validation of HCIS.
 *
 * They are Late-Ming flavoured (spec reference era 1572-1644) on purpose, so the
 * spec's hardest epistemic cases are exercised: original-first calendar display,
 * raw vs independent source counts (三本同源), OCR_ERROR_CANDIDATE vs genuine
 * variant, minority readings kept visible, LOCAL_ONLY privacy blocking, and
 * DISCOVERY_ONLY / BLOCKED_RIGHTS acquisition states.
 * ==========================================================================*/

import type {
  AuditEntry, Claim, ConflictDetail, DatasetPayload, DerivedStatus, EntityDetail,
  EventDetail, EvidenceRef, FactCandidate, FixityRecord, GenealogyGraph, GraphPayload,
  JobDetail, Locus, Observation, ReaderPage, SearchHit, Source, SourceVersion,
  StorageStatus, TimelineItem, VariantGroup, HealthResponse,
} from "../types";
/** Fixture-only convenience: build an EvidenceRef with sane defaults. Exported for fixturesOps. */
export function ev(p: Partial<EvidenceRef> & Pick<EvidenceRef, "evidence_id" | "original_text" | "locator_label">): EvidenceRef {
  return {
    evidence_id: p.evidence_id,
    source_id: p.source_id ?? "SRC-001",
    source_title: p.source_title ?? "《崇祯长编》(fixture)",
    version_id: p.version_id ?? "SV-001",
    edition: p.edition ?? "写本扫描",
    locator: p.locator ?? { source_version_id: p.version_id ?? "SV-001", page: 1 },
    locator_label: p.locator_label,
    original_text: p.original_text,
    original_language: p.original_language ?? "lzh",
    derived_text: p.derived_text ?? null,
    derived_layer_type: p.derived_layer_type ?? null,
    layer_id: p.layer_id ?? "LAY-001",
    relation: p.relation ?? "SUPPORTS",
    independence_cluster: p.independence_cluster ?? "CLU-1",
    confidence: p.confidence ?? 0.9,
    extracted_by: p.extracted_by ?? "rule:calendar-lunar@v3.2",
    rule_version: p.rule_version ?? "v3.2",
  };
}

const loc = (v: string, x: Partial<Locus>): Locus => ({ source_version_id: v, ...x });

/* ---------------------------------------------------------------- storage -- */

export const storageOk: StorageStatus = {
  state: "OK",
  workspace_id: "6f1c9a20-4d3b-4d59-9a2f-000000000rc0" as unknown as string,
  workspace_root: "D:/历史知识库/hcis-workspace",
  components: {
    database: { path: "D:/历史知识库/hcis-workspace/database/hcis.db", present: true, writable: true, kind: "SQLITE_LOCAL", wal_enabled: true },
    source_vault: { path: "D:/历史知识库/hcis-workspace/source vault/史料庫", present: true, writable: true, kind: "REMOVABLE_LOCAL" },
    derived: { path: "D:/历史知识库/hcis-workspace/derived", present: true, writable: true },
    cache: { path: "D:/历史知识库/hcis-workspace/cache", present: true, writable: true },
    logs: { path: "D:/历史知识库/hcis-workspace/logs", present: true, writable: true },
    backups: { path: "D:/历史知识库/hcis-workspace/backups", present: true, writable: true },
  },
  sizes: {
    database: 38_417_408, source_vault: 5_632_126_976, derived: 128_974_848,
    cache: 41_943_040, logs: 3_145_728, backups: 902_551_552,
  },
  free_bytes: 274_877_906_944,
  problems: [],
  warnings: [
    { code: "NETWORK_ADJACENT_PATH", message: "Vault 位于可移动磁盘；拔出时进入 STORAGE_UNAVAILABLE，不会静默变空库。", component: "source_vault" },
    { code: "WAL_DISABLED_HINT", message: "若将 Vault 迁至 SMB/NAS，需停用 WAL（EXPERIMENTAL）。", component: "database" },
  ],
  allowed_actions: ["VERIFY", "BACKUP", "MOVE_COMPONENT", "RETRY"],
  maintenance_paused: false,
};

export const storageNotInitialized: StorageStatus = {
  state: "NOT_INITIALIZED",
  workspace_id: null,
  workspace_root: null,
  components: {},
  sizes: {},
  free_bytes: 274_877_906_944,
  problems: [{ code: "NO_WORKSPACE", message: "尚未选择 Workspace Root。" }],
  warnings: [],
  allowed_actions: ["INITIALIZE", "LOCATE_EXISTING_WORKSPACE", "RESTORE_BACKUP"],
  maintenance_paused: false,
};

export const storageUnavailable: StorageStatus = {
  state: "STORAGE_UNAVAILABLE",
  workspace_id: "6f1c9a20-4d3b-4d59-9a2f-rc0-fix",
  workspace_root: "E:/HCIS 工作区",
  components: {
    database: { path: "E:/HCIS 工作区/database/hcis.db", present: false, writable: false, kind: "REMOVABLE_LOCAL" },
    source_vault: { path: "E:/HCIS 工作区/source vault", present: false, writable: false, kind: "REMOVABLE_LOCAL" },
  },
  sizes: {},
  free_bytes: null,
  problems: [
    { code: "DRIVE_MISSING", message: "卷 E:/（HCIS 工作区）当前不可访问；workspace_id 已记录，不会新建空库冒充。", component: "database" },
  ],
  warnings: [],
  allowed_actions: ["RETRY", "LOCATE_EXISTING_WORKSPACE", "CHOOSE_NEW_LOCATION", "RESTORE_BACKUP"],
  maintenance_paused: true,
};

export const backups = [
  { backup_id: "BK-2026-1004-2211", path: "D:/历史知识库/hcis-workspace/backups/BK-2026-1004-2211.zip", created_at: "2026-10-04T22:11:04Z", app_version: "0.2.0", schema_version: "rc0.17", workspace_id: "6f1c9a20-4d3b-4d59-9a2f-rc0-fix", checksum: "sha256:3aa9e0c1…fixture", size_bytes: 902_551_552 },
  { backup_id: "BK-2026-0928-0801", path: "D:/历史知识库/hcis-workspace/backups/BK-2026-0928-0801.zip", created_at: "2026-09-28T08:01:22Z", app_version: "0.2.0", schema_version: "rc0.16", workspace_id: "6f1c9a20-4d3b-4d59-9a2f-rc0-fix", checksum: "sha256:77c1b2d9…fixture", size_bytes: 887_276_525 },
];

/* ---------------------------------------------------------------- sources -- */

export const sources: Source[] = [
  { source_id: "SRC-001", canonical_title: "《崇祯长编》", source_type: "VERITABLE_DRAFT", language: "lzh", version_count: 2, latest_version_id: "SV-001", privacy_class: "LOCAL_ONLY", created_at: "2026-09-30T10:02:00Z" },
  { source_id: "SRC-002", canonical_title: "《国榷》", source_type: "CHRONICLE", language: "lzh", version_count: 1, latest_version_id: "SV-002", privacy_class: "LOCAL_PREFERRED", created_at: "2026-09-30T11:20:00Z" },
  { source_id: "SRC-003", canonical_title: "《明季北略》", source_type: "NARRATIVE", language: "lzh", version_count: 1, latest_version_id: "SV-003", privacy_class: "CLOUD_ALLOWED", created_at: "2026-10-01T09:15:00Z" },
  { source_id: "SRC-004", canonical_title: "《昌平州志·赋役》档册", source_type: "LOCAL_GAZETTEER", language: "lzh", version_count: 1, latest_version_id: "SV-004", privacy_class: "LOCAL_ONLY", created_at: "2026-10-01T14:40:00Z" },
  { source_id: "SRC-005", canonical_title: "崇祯十年京营粮价册（表格）", source_type: "STRUCTURED_TABLE", language: "zh", version_count: 1, latest_version_id: "SV-005", privacy_class: "LOCAL_ONLY", created_at: "2026-10-02T08:00:00Z" },
  { source_id: "SRC-006", canonical_title: "传教士书信集（拉丁/法文）", source_type: "MISSIONARY_LETTER", language: "la", version_count: 1, latest_version_id: "SV-006", privacy_class: "CLOUD_ALLOWED", created_at: "2026-10-02T19:30:00Z" },
];

const crit = (v: string, over: Partial<SourceVersion["criticism"]> = {}): SourceVersion["criticism"] => ({
  source_version_id: v,
  authenticity_status: over.authenticity_status ?? "PROBABLY_AUTHENTIC",
  independence_status: over.independence_status ?? "PROBABLE",
  contemporaneity: over.contemporaneity ?? "当代抄本，崇祯朝史馆材料",
  directness: over.directness ?? "二手编纂",
  known_biases: over.known_biases ?? ["elite-writing bias", "state-archive bias"],
  transmission_notes: over.transmission_notes ?? "四库禁毁本系统，传抄链未完全重建。",
  survival_bias_notes: over.survival_bias_notes ?? "北方州县档册保存率极低，缺失不得记为 ABSENT。",
  confidence: over.confidence ?? 0.62,
});

export const sourceVersions: Record<string, SourceVersion> = {
  "SV-001": { version_id: "SV-001", source_id: "SRC-001", filename: "chongzhen_changbian_v1.djvu", edition: "写本扫描卷卅一", sha256: "fixture:1f3ac9…SV001", mime_type: "image/vnd.djvu", privacy_class: "LOCAL_ONLY", page_count: 412, criticism: crit("SV-001") },
  "SV-002": { version_id: "SV-002", source_id: "SRC-002", filename: "guo_que_scan.pdf", edition: "岳麓书社排印本", sha256: "fixture:9b2de0…SV002", mime_type: "application/pdf", privacy_class: "LOCAL_PREFERRED", page_count: 880, criticism: crit("SV-002", { directness: "二手，引《长编》" }) },
  "SV-003": { version_id: "SV-003", source_id: "SRC-003", filename: "mingji_beilue_ocr.pdf", edition: "商务印书馆本", sha256: "fixture:55aa11…SV003", mime_type: "application/pdf", privacy_class: "CLOUD_ALLOWED", page_count: 640, criticism: crit("SV-003", { independence_status: "DISPUTED" }) },
  "SV-004": { version_id: "SV-004", source_id: "SRC-004", filename: "changping_fuye.dcu.pdf", edition: "地方档册抄本", sha256: "fixture:7c44be…SV004", mime_type: "application/pdf", privacy_class: "LOCAL_ONLY", page_count: 62, criticism: crit("SV-004", { independence_status: "VERIFIED", directness: "一手行政记录" }) },
  "SV-005": { version_id: "SV-005", source_id: "SRC-005", filename: "jing_grain_prices.xlsx", edition: "录入表 v2", sha256: "fixture:e210ff…SV005", mime_type: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", privacy_class: "LOCAL_ONLY", page_count: 0, criticism: crit("SV-005", { independence_status: "UNKNOWN" }) },
  "SV-006": { version_id: "SV-006", source_id: "SRC-006", filename: "missionary_letters_1630.pdf", edition: "巴黎原刊", sha256: "fixture:ab4419…SV006", mime_type: "application/pdf", privacy_class: "CLOUD_ALLOWED", page_count: 210, criticism: crit("SV-006", { independence_status: "PROBABLE", known_biases: ["outsider perspective", "confessional framing"] }) },
};

export const fixity: Record<string, FixityRecord> = {
  "SV-001": { version_id: "SV-001", recorded_sha256: "fixture:1f3ac9…SV001", computed_sha256: "fixture:1f3ac9…SV001", state: "MATCH", checked_at: "2026-10-05T02:11:00Z", immutable_path: "D:/历史知识库/hcis-workspace/source vault/史料庫/SRC-001/SV-001.djvu" },
  "SV-003": { version_id: "SV-003", recorded_sha256: "fixture:55aa11…SV003", computed_sha256: "fixture:000000…mismatch", state: "MISMATCH", checked_at: "2026-10-05T02:11:00Z", immutable_path: "D:/历史知识库/hcis-workspace/source vault/史料庫/SRC-003/SV-003.pdf" },
};

/* --------------------------------------------------------------- reader --- */

export const readerPages: Record<string, ReaderPage[]> = {
  "SV-001": [
    {
      version: sourceVersions["SV-001"], sha256: sourceVersions["SV-001"].sha256,
      edition: sourceVersions["SV-001"].edition, privacy_class: "LOCAL_ONLY",
      criticism: sourceVersions["SV-001"].criticism,
      page_image_url: null,
      layers: [
        { layer_id: "LAY-001", layer_type: "ORIGINAL", language: "lzh", script: "hanzi", content: "崇祯二年十一月己巳，虏骑薄都城，京营兵三万列阵于外城之外。", parent_layer_id: null, generated_by: null, model_version: null, confidence: null, is_derived: false },
        { layer_id: "LAY-002", layer_type: "OCR", language: "lzh", script: "hanzi", content: "崇祯二年十一月己巳，虏骑薄都城，京营兵五万列阵于外城之外。", parent_layer_id: "LAY-001", generated_by: "provider:ollama / adapter:paddleocr", model_version: "ocr-2.4", confidence: 0.71, is_derived: true, derivation_note: "派生层：OCR 结果，非原始证据。数字与影像不一致，已建 OCR_ERROR_CANDIDATE。" },
        { layer_id: "LAY-003", layer_type: "NORMALIZED", language: "zh", script: "hans", content: "崇祯二年十一月己巳（推定 1629-12-14），敌骑抵达京城，京营兵三万列阵于外城之外。", parent_layer_id: "LAY-001", generated_by: "rule:normalizer@v1.9", model_version: null, confidence: 0.88, is_derived: true, derivation_note: "派生层：繁简规范化 + 异体字统一。语义未变。" },
      ],
      segments: [
        { segment_id: "SEG-001", source_location_id: "SLOC-001", layer_id: "LAY-001", text: "崇祯二年十一月己巳，虏骑薄都城，京营兵三万列阵于外城之外。", locus: loc("SV-001", { page: 312, block_id: "b1", paragraph_id: "p1", char_start: 0, char_end: 33 }) },
        { segment_id: "SEG-002", source_location_id: "SLOC-002", layer_id: "LAY-001", text: "兵科给事中上言：城守之兵实不满二万。", locus: loc("SV-001", { page: 312, block_id: "b2", paragraph_id: "p1", char_start: 0, char_end: 18 }) },
        { segment_id: "SEG-003", source_location_id: "SLOC-003", layer_id: "LAY-001", text: "十二月，虏退，京师解严。", locus: loc("SV-001", { page: 313, block_id: "b1", paragraph_id: "p1", char_start: 0, char_end: 12 }) },
      ],
      variants: [],
      claims: [],
    },
    {
      version: sourceVersions["SV-001"], sha256: sourceVersions["SV-001"].sha256,
      edition: sourceVersions["SV-001"].edition, privacy_class: "LOCAL_ONLY",
      criticism: sourceVersions["SV-001"].criticism,
      page_image_url: null,
      layers: [
        { layer_id: "LAY-010", layer_type: "ORIGINAL", language: "lzh", script: "hanzi", content: "崇祯二年十二月，论功行赏，督阁诸臣各加秩有差。", parent_layer_id: null, generated_by: null, model_version: null, confidence: null, is_derived: false },
      ],
      segments: [
        { segment_id: "SEG-010", source_location_id: "SLOC-010", layer_id: "LAY-010", text: "崇祯二年十二月，论功行赏，督阁诸臣各加秩有差。", locus: loc("SV-001", { page: 314, block_id: "b1", paragraph_id: "p1", char_start: 0, char_end: 24 }) },
      ],
      variants: [], claims: [],
    },
  ],
  "SV-002": [
    {
      version: sourceVersions["SV-002"], sha256: sourceVersions["SV-002"].sha256,
      edition: sourceVersions["SV-002"].edition, privacy_class: "LOCAL_PREFERRED",
      criticism: sourceVersions["SV-002"].criticism, page_image_url: null,
      layers: [
        { layer_id: "LAY-020", layer_type: "ORIGINAL", language: "lzh", script: "hanzi", content: "十一月己巳，建虏分道入大安口，兵号十万。", parent_layer_id: null, generated_by: null, model_version: null, confidence: null, is_derived: false },
      ],
      segments: [
        { segment_id: "SEG-020", source_location_id: "SLOC-020", layer_id: "LAY-020", text: "十一月己巳，建虏分道入大安口，兵号十万。", locus: loc("SV-002", { page: 401, block_id: "b1", paragraph_id: "p2", char_start: 0, char_end: 20 }) },
      ],
      variants: [
        { variant_id: "VAR-002", variant_group_id: "VG-001", variant_text: "兵号十万", variant_type: "TEXTUAL_VARIANT", confidence: 0.6, locator: loc("SV-002", { page: 401, paragraph_id: "p2" }), locator_label: "《国榷》排印本 p.401 · p2", source_title: "《国榷》", version_id: "SV-002", edition: "岳麓书社排印本" },
      ],
      claims: [],
    },
  ],
  "SV-003": [
    {
      version: sourceVersions["SV-003"], sha256: sourceVersions["SV-003"].sha256,
      edition: sourceVersions["SV-003"].edition, privacy_class: "CLOUD_ALLOWED",
      criticism: sourceVersions["SV-003"].criticism, page_image_url: null,
      layers: [
        { layer_id: "LAY-030", layer_type: "ORIGINAL", language: "lzh", script: "hanzi", content: "京兵三万，列于外城；或传其数倍于彼，不可信。", parent_layer_id: null, generated_by: null, model_version: null, confidence: null, is_derived: false },
      ],
      segments: [
        { segment_id: "SEG-030", source_location_id: "SLOC-030", layer_id: "LAY-030", text: "京兵三万，列于外城；或传其数倍于彼，不可信。", locus: loc("SV-003", { page: 88, block_id: "b1", paragraph_id: "p1", char_start: 0, char_end: 22 }) },
      ],
      variants: [
        { variant_id: "VAR-003", variant_group_id: "VG-001", variant_text: "或传其数倍于彼，不可信", variant_type: "EDITORIAL_CHANGE", confidence: 0.5, locator: loc("SV-003", { page: 88, paragraph_id: "p1" }), locator_label: "《明季北略》商务本 p.88 · p1", source_title: "《明季北略》", version_id: "SV-003", edition: "商务印书馆本" },
      ],
      claims: [],
    },
  ],
  "SV-006": [
    {
      version: sourceVersions["SV-006"], sha256: sourceVersions["SV-006"].sha256,
      edition: sourceVersions["SV-006"].edition, privacy_class: "CLOUD_ALLOWED",
      criticism: sourceVersions["SV-006"].criticism, page_image_url: null,
      layers: [
        { layer_id: "LAY-060", layer_type: "ORIGINAL", language: "la", script: "latin", content: "Mense undecimo, hostes urben obsederunt; miliiam sint triginta ferme.", parent_layer_id: null, generated_by: null, model_version: null, confidence: null, is_derived: false },
        { layer_id: "LAY-061", layer_type: "TRANSLATION", language: "zh", script: "hans", content: "十一月，敌围城；兵约三万。", parent_layer_id: "LAY-060", generated_by: "provider:ollama / qwen2.5:7b", model_version: "trans-1.3", confidence: 0.55, is_derived: true, derivation_note: "派生层：现代译文，不是原始证据。回指 LAY-060 拉丁原文。译文不得作为独立来源计入。" },
      ],
      segments: [
        { segment_id: "SEG-060", source_location_id: "SLOC-060", layer_id: "LAY-060", text: "Mense undecimo, hostes urben obsederunt; miliiam sint triginta ferme.", locus: loc("SV-006", { page: 41, block_id: "b1", paragraph_id: "p1", char_start: 0, char_end: 68 }) },
      ],
      variants: [], claims: [],
    },
  ],
};

export const locations: Record<string, { locus: Locus; label: string; original_text: string; version_id: string; source_title: string }> = {
  "SLOC-001": { locus: loc("SV-001", { page: 312, block_id: "b1", paragraph_id: "p1", char_start: 0, char_end: 33 }), label: "《崇祯长编》写本 p.312 · b1/p1 · 字0–33", original_text: "崇祯二年十一月己巳，虏骑薄都城，京营兵三万列阵于外城之外。", version_id: "SV-001", source_title: "《崇祯长编》" },
  "SLOC-002": { locus: loc("SV-001", { page: 312, block_id: "b2", paragraph_id: "p1" }), label: "《崇祯长编》写本 p.312 · b2/p1", original_text: "兵科给事中上言：城守之兵实不满二万。", version_id: "SV-001", source_title: "《崇祯长编》" },
  "SLOC-020": { locus: loc("SV-002", { page: 401, block_id: "b1", paragraph_id: "p2" }), label: "《国榷》排印本 p.401 · p2", original_text: "十一月己巳，建虏分道入大安口，兵号十万。", version_id: "SV-002", source_title: "《国榷》" },
  "SLOC-030": { locus: loc("SV-003", { page: 88, block_id: "b1", paragraph_id: "p1" }), label: "《明季北略》商务本 p.88 · p1", original_text: "京兵三万，列于外城；或传其数倍于彼，不可信。", version_id: "SV-003", source_title: "《明季北略》" },
  "SLOC-040": { locus: loc("SV-004", { sheet: "崇祯十年粮价", row: 12, column: 3, cell: "C12" }), label: "《昌平州志·赋役》sheet「崇祯十年粮价」C12 (行12,列3)", original_text: "粟米每石价银七钱五分", version_id: "SV-004", source_title: "《昌平州志·赋役》档册" },
  "SLOC-060": { locus: loc("SV-006", { page: 41, paragraph_id: "p1" }), label: "传教士书信集 p.41 · p1（拉丁原文）", original_text: "Mense undecimo, hostes urben obsederunt; miliiam sint triginta ferme.", version_id: "SV-006", source_title: "传教士书信集（拉丁/法文）" },
};

export const layerTraces: Record<string, { layer_id: string; chain: { layer_id: string; layer_type: string; language: string; excerpt: string; derived: boolean; generated_by: string | null }[] }> = {
  "LAY-061": {
    layer_id: "LAY-061",
    chain: [
      { layer_id: "LAY-061", layer_type: "TRANSLATION", language: "zh", excerpt: "十一月，敌围城；兵约三万。", derived: true, generated_by: "provider:ollama / qwen2.5:7b (trans-1.3)" },
      { layer_id: "LAY-060", layer_type: "ORIGINAL", language: "la", excerpt: "Mense undecimo, hostes urben obsederunt; miliiam sint triginta ferme.", derived: false, generated_by: null },
    ],
  },
  "LAY-002": {
    layer_id: "LAY-002",
    chain: [
      { layer_id: "LAY-002", layer_type: "OCR", language: "lzh", excerpt: "崇祯二年十一月己巳，虏骑薄都城，京营兵五万列阵于外城之外。", derived: true, generated_by: "adapter:paddleocr (ocr-2.4)" },
      { layer_id: "LAY-001", layer_type: "ORIGINAL", language: "lzh", excerpt: "崇祯二年十一月己巳，虏骑薄都城，京营兵三万列阵于外城之外。", derived: false, generated_by: null },
    ],
  },
};

/* ---------------------------------------------------------------- claims -- */

const prov = (model: string | null, run: string, derived: boolean, rule = "v3.2") => ({
  provider: model ? "ollama" : null, model_name: model, model_version: model ? "qwen2.5:7b-instruct" : null,
  prompt_version: "claim-extract@1.4", rule_version: rule, extraction_run_id: run, created_at: "2026-10-03T06:20:00Z", derived,
});

export const claims: Claim[] = [
  {
    claim_id: "CLM-001",
    text: "京营兵三万列阵于外城之外",
    epistemic_status: "ASSERTED",
    subject_ref: "ENT-002", subject_label: "京营",
    predicate: "has_troops",
    object_json: { value: 30000, unit_original: "万" },
    confidence: 0.74, extraction_run_id: "RUN-1001", source_location_id: "SLOC-001",
    locator: loc("SV-001", { page: 312, block_id: "b1", paragraph_id: "p1", char_start: 12, char_end: 33 }),
    locator_label: "《崇祯长编》写本 p.312 · b1/p1 · 字12–33",
    quote: "京营兵三万列阵于外城之外",
    original_language: "lzh",
    source_id: "SRC-001", source_title: "《崇祯长编》", version_id: "SV-001", edition: "写本扫描卷卅一",
    criticism: sourceVersions["SV-001"].criticism,
    supporting: [
      ev({ evidence_id: "EVD-101", original_text: "京营兵三万列阵于外城之外", locator_label: "《崇祯长编》p.312 b1/p1 字12–33", locator: loc("SV-001", { page: 312, paragraph_id: "p1", char_start: 12, char_end: 33 }), relation: "SUPPORTS" }),
      ev({ evidence_id: "EVD-102", source_id: "SRC-002", source_title: "《国榷》", version_id: "SV-002", edition: "岳麓书社排印本", layer_id: "LAY-020", original_text: "十一月己巳，建虏分道入大安口，兵号十万。", locator_label: "《国榷》p.401 p2", locator: loc("SV-002", { page: 401, paragraph_id: "p2" }), relation: "SUPPORTS", independence_cluster: "CLU-1", confidence: 0.4 }),
      ev({ evidence_id: "EVD-103", source_id: "SRC-003", source_title: "《明季北略》", version_id: "SV-003", edition: "商务印书馆本", layer_id: "LAY-030", original_text: "京兵三万，列于外城", locator_label: "《明季北略》p.88 p1", locator: loc("SV-003", { page: 88, paragraph_id: "p1" }), relation: "SUPPORTS", independence_cluster: "CLU-1", confidence: 0.45 }),
      ev({ evidence_id: "EVD-104", source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", version_id: "SV-004", edition: "地方档册抄本", layer_id: "LAY-040", original_text: "招募官军月粮支给册，崇祯二年十二月，实发兵三万一千二百。", locator_label: "档册 sheet「兵额」D8", locator: loc("SV-004", { sheet: "兵额", row: 8, column: 4, cell: "D8" }), relation: "SUPPORTS", independence_cluster: "CLU-2", confidence: 0.7 }),
    ],
    contradicting: [
      ev({ evidence_id: "EVD-105", original_text: "兵科给事中上言：城守之兵实不满二万。", locator_label: "《崇祯长编》p.312 b2/p1", locator: loc("SV-001", { page: 312, block_id: "b2", paragraph_id: "p1" }), relation: "CONTRADICTS", independence_cluster: "CLU-1", confidence: 0.66 }),
      ev({ evidence_id: "EVD-106", source_id: "SRC-006", source_title: "传教士书信集", version_id: "SV-006", edition: "巴黎原刊", layer_id: "LAY-060", original_language: "la", original_text: "Mense undecimo, hostes urben obsederunt; miliiam sint triginta ferme.", derived_text: "十一月，敌围城；兵约三万。（译文，派生）", derived_layer_type: "TRANSLATION", locator_label: "书信集 p.41 p1", locator: loc("SV-006", { page: 41, paragraph_id: "p1" }), relation: "CONTEXT", independence_cluster: "CLU-3", confidence: 0.35 }),
    ],
    related_fact_candidates: [{ fact_candidate_id: "FC-001", statement: "崇祯二年冬京师守军约三万", status: "DISPUTED", confidence: 0.51, independent_cluster_count: 2, raw_source_count: 4 }],
    conflicts: [{ conflict_id: "CFL-001", topic_key: "troops:capital:1629", status: "DISPUTED" }],
    variants: [
      { variant_id: "VAR-001", variant_group_id: "VG-001", variant_text: "京营兵三万（影像）／京营兵五万（OCR）", variant_type: "OCR_ERROR_CANDIDATE", confidence: 0.9, locator: loc("SV-001", { page: 312, paragraph_id: "p1", char_start: 12, char_end: 33 }), locator_label: "《崇祯长编》p.312 b1/p1", source_title: "《崇祯长编》", version_id: "SV-001", edition: "写本扫描卷卅一" },
    ],
    provenance: prov("qwen2.5:7b", "RUN-1001", true),
  },
  {
    claim_id: "CLM-002",
    text: "入塞虏骑兵号十万（传闻）",
    epistemic_status: "RUMORED",
    subject_ref: "EVT-001", subject_label: "己巳之变",
    predicate: "reported_strength",
    object_json: { value: 100000, hedge: "号" },
    confidence: 0.28, extraction_run_id: "RUN-1001", source_location_id: "SLOC-020",
    locator: loc("SV-002", { page: 401, block_id: "b1", paragraph_id: "p2", char_start: 12, char_end: 20 }),
    locator_label: "《国榷》排印本 p.401 · p2 · 字12–20",
    quote: "兵号十万",
    original_language: "lzh",
    source_id: "SRC-002", source_title: "《国榷》", version_id: "SV-002", edition: "岳麓书社排印本",
    criticism: sourceVersions["SV-002"].criticism,
    supporting: [ev({ evidence_id: "EVD-110", source_id: "SRC-002", source_title: "《国榷》", version_id: "SV-002", layer_id: "LAY-020", original_text: "建虏分道入大安口，兵号十万。", locator_label: "《国榷》p.401 p2", locator: loc("SV-002", { page: 401, paragraph_id: "p2" }), relation: "SUPPORTS", independence_cluster: "CLU-1", confidence: 0.28 })],
    contradicting: [ev({ evidence_id: "EVD-111", source_id: "SRC-003", source_title: "《明季北略》", version_id: "SV-003", layer_id: "LAY-030", original_text: "或传其数倍于彼，不可信。", locator_label: "《明季北略》p.88 p1", locator: loc("SV-003", { page: 88, paragraph_id: "p1" }), relation: "CONTRADICTS", independence_cluster: "CLU-1", confidence: 0.5 })],
    related_fact_candidates: [{ fact_candidate_id: "FC-002", statement: "己巳之变入塞兵力号十万（存疑）", status: "UNSUPPORTED", confidence: 0.22, independent_cluster_count: 1, raw_source_count: 2 }],
    conflicts: [{ conflict_id: "CFL-002", topic_key: "invaders:strength:1629", status: "DISPUTED" }],
    variants: [],
    provenance: prov("qwen2.5:7b", "RUN-1001", true),
  },
  {
    claim_id: "CLM-003",
    text: "城守之兵实不满二万",
    epistemic_status: "REPORTED",
    subject_ref: "ENT-002", subject_label: "京营",
    predicate: "has_troops",
    object_json: { value: 20000, hedge: "不满", speaker: "兵科给事中" },
    confidence: 0.6, extraction_run_id: "RUN-1002", source_location_id: "SLOC-002",
    locator: loc("SV-001", { page: 312, block_id: "b2", paragraph_id: "p1", char_start: 6, char_end: 18 }),
    locator_label: "《崇祯长编》写本 p.312 · b2/p1 · 字6–18",
    quote: "兵科给事中上言：城守之兵实不满二万。",
    original_language: "lzh",
    source_id: "SRC-001", source_title: "《崇祯长编》", version_id: "SV-001", edition: "写本扫描卷卅一",
    criticism: sourceVersions["SV-001"].criticism,
    supporting: [ev({ evidence_id: "EVD-120", original_text: "兵科给事中上言：城守之兵实不满二万。", locator_label: "《崇祯长编》p.312 b2/p1", locator: loc("SV-001", { page: 312, block_id: "b2", paragraph_id: "p1" }), relation: "SUPPORTS", independence_cluster: "CLU-1", confidence: 0.6 })],
    contradicting: [ev({ evidence_id: "EVD-121", source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", version_id: "SV-004", layer_id: "LAY-040", original_text: "招募官军月粮支给册，崇祯二年十二月，实发兵三万一千二百。", locator_label: "档册 sheet「兵额」D8", locator: loc("SV-004", { sheet: "兵额", row: 8, column: 4, cell: "D8" }), relation: "CONTRADICTS", independence_cluster: "CLU-2", confidence: 0.7 })],
    related_fact_candidates: [{ fact_candidate_id: "FC-001", statement: "崇祯二年冬京师守军约三万", status: "DISPUTED", confidence: 0.51, independent_cluster_count: 2, raw_source_count: 4 }],
    conflicts: [{ conflict_id: "CFL-001", topic_key: "troops:capital:1629", status: "DISPUTED" }],
    variants: [],
    provenance: prov(null, "RUN-1002", false, "rule:claim-report@2.1"),
  },
  {
    claim_id: "CLM-004",
    text: "崇祯十年京畿米价每石约七钱五分银",
    epistemic_status: "INFERRED",
    subject_ref: null, subject_label: null,
    predicate: "price_per_shi",
    object_json: { value: 0.75, unit_original: "两/石", unit_normalized: "两/石" },
    confidence: 0.44, extraction_run_id: "RUN-1003", source_location_id: "SLOC-040",
    locator: loc("SV-004", { sheet: "崇祯十年粮价", row: 12, column: 3, cell: "C12" }),
    locator_label: "档册 sheet「崇祯十年粮价」C12（行12 列3）",
    quote: "粟米每石价银七钱五分",
    original_language: "lzh",
    source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", version_id: "SV-004", edition: "地方档册抄本",
    criticism: sourceVersions["SV-004"].criticism,
    supporting: [ev({ evidence_id: "EVD-130", source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", version_id: "SV-004", layer_id: "LAY-041", original_text: "粟米每石价银七钱五分", locator_label: "sheet「崇祯十年粮价」C12", locator: loc("SV-004", { sheet: "崇祯十年粮价", row: 12, column: 3, cell: "C12" }), relation: "SUPPORTS", independence_cluster: "CLU-2", confidence: 0.8, rule_version: "metrology@v1.4" })],
    contradicting: [],
    related_fact_candidates: [{ fact_candidate_id: "FC-003", statement: "崇祯十年京畿米价每石约0.75两", status: "PROBABLE", confidence: 0.66, independent_cluster_count: 1, raw_source_count: 1 }],
    conflicts: [],
    variants: [],
    provenance: prov("qwen2.5:7b", "RUN-1003", true, "metrology@v1.4"),
  },
  {
    claim_id: "CLM-005",
    text: "传教士所称守军约三万",
    epistemic_status: "DENIED",
    subject_ref: "ENT-002", subject_label: "京营",
    predicate: "has_troops",
    object_json: { value: 30000, basis: "translation" },
    confidence: 0.2, extraction_run_id: "RUN-1004", source_location_id: "SLOC-060",
    locator: loc("SV-006", { page: 41, block_id: "b1", paragraph_id: "p1" }),
    locator_label: "传教士书信集 p.41 · p1（拉丁原文）",
    quote: "miliiam sint triginta ferme（拉丁原文）",
    original_language: "la",
    source_id: "SRC-006", source_title: "传教士书信集（拉丁/法文）", version_id: "SV-006", edition: "巴黎原刊",
    criticism: sourceVersions["SV-006"].criticism,
    supporting: [],
    contradicting: [ev({ evidence_id: "EVD-140", source_id: "SRC-006", source_title: "传教士书信集", version_id: "SV-006", layer_id: "LAY-060", original_language: "la", original_text: "Mense undecimo, hostes urben obsederunt; miliiam sint triginta ferme.", derived_text: "十一月，敌围城；兵约三万。（译文层，派生）", derived_layer_type: "TRANSLATION", locator_label: "书信集 p.41 p1", locator: loc("SV-006", { page: 41, paragraph_id: "p1" }), relation: "COUNTEREVIDENCE", independence_cluster: "CLU-3", confidence: 0.3 })],
    related_fact_candidates: [{ fact_candidate_id: "FC-001", statement: "崇祯二年冬京师守军约三万", status: "DISPUTED", confidence: 0.51, independent_cluster_count: 2, raw_source_count: 4 }],
    conflicts: [{ conflict_id: "CFL-001", topic_key: "troops:capital:1629", status: "DISPUTED" }],
    variants: [],
    provenance: prov("qwen2.5:7b", "RUN-1004", true, "trans-1.3"),
  },
];

export const claimSummary = (c: Claim) => ({
  claim_id: c.claim_id, text: c.text, epistemic_status: c.epistemic_status,
  subject_ref: c.subject_ref, predicate: c.predicate, confidence: c.confidence,
  locator_label: c.locator_label, source_title: c.source_title, version_id: c.version_id,
});

/* --------------------------------------------------------------- entities -- */

export const entities: EntityDetail[] = [
  {
    entity: { entity_id: "ENT-001", entity_type: "PERSON", canonical_label: "周延儒", status: "DISPUTED", confidence: 0.58, valid_time_start: "崇祯朝", valid_time_end: null, canonical_entity_id: null },
    aliases: [
      { alias_id: "AL-1", label: "周揆", alias_type: "HONORIFIC" },
      { alias_id: "AL-2", label: "周挞石", alias_type: "VARIANT_SPELLING" },
      { alias_id: "AL-3", label: "延儒", alias_type: "SHORT_FORM" },
    ],
    mentions: [
      { mention_id: "M-1", surface: "周延儒", confidence: 0.91, locator: loc("SV-001", { page: 312, paragraph_id: "p1" }), locator_label: "《崇祯长编》p.312 b1/p1", evidence: ev({ evidence_id: "EVD-201", original_text: "督师周延儒驻通州的记载", locator_label: "《崇祯长编》p.312 b1/p1", locator: loc("SV-001", { page: 312, paragraph_id: "p1" }) }) },
      { mention_id: "M-2", surface: "周揆", confidence: 0.64, locator: loc("SV-002", { page: 402, paragraph_id: "p1" }), locator_label: "《国榷》p.402 p1", evidence: ev({ evidence_id: "EVD-202", source_id: "SRC-002", source_title: "《国榷》", version_id: "SV-002", layer_id: "LAY-020", original_text: "周揆督诸军援京师", locator_label: "《国榷》p.402 p1", locator: loc("SV-002", { page: 402, paragraph_id: "p1" }), confidence: 0.6 }) },
      { mention_id: "M-3", surface: "周延儒", confidence: 0.55, locator: loc("SV-003", { page: 89, paragraph_id: "p2" }), locator_label: "《明季北略》p.89 p2", evidence: ev({ evidence_id: "EVD-203", source_id: "SRC-003", source_title: "《明季北略》", version_id: "SV-003", layer_id: "LAY-030", original_text: "周延儒以客兵守垜楼", locator_label: "《明季北略》p.89 p2", locator: loc("SV-003", { page: 89, paragraph_id: "p2" }), confidence: 0.5 }) },
    ],
    unresolved_candidates: [
      { candidate_id: "UC-1", surface: "周延儒（同名）", reason: "万历朝另有同名进士，实体消解证据不足", confidence: 0.31 },
      { candidate_id: "UC-2", surface: "揆臣", reason: "称谓残缺，可能是指周延儒亦可能是毕自严", confidence: 0.22 },
    ],
    timeline: [
      { item_id: "TI-1", kind: "EVENT", label: "己巳之变·督军援京师", original_time: "崇祯二年十一月己巳", normalized_start: "1629-12-14", normalized_end: "1629-12-14", time_status: "INFERRED", rule_version: "calendar-lunar@v3.2", place: "京师", ref_id: "EVT-001", evidence: ev({ evidence_id: "EVD-210", original_text: "崇祯二年十一月己巳，虏骑薄都城", locator_label: "《崇祯长编》p.312 b1/p1", locator: loc("SV-001", { page: 312, paragraph_id: "p1" }) }) },
      { item_id: "TI-2", kind: "CLAIM", label: "称守军三万", original_time: "崇祯二年十二月", normalized_start: "1630-01-01", normalized_end: null, time_status: "UNKNOWN", rule_version: null, place: null, ref_id: "CLM-001", evidence: ev({ evidence_id: "EVD-211", original_text: "京营兵三万列阵于外城之外", locator_label: "《崇祯长编》p.312 b1/p1 字12–33", locator: loc("SV-001", { page: 312, char_start: 12, char_end: 33 }) }) },
    ],
    events: [{ event_id: "EVT-001", label: "己巳之变（清军入塞，京师戒严）", event_type: "MILITARY_SIEGE", time_start: "崇祯二年十一月己巳", time_end: "崇祯二年十二月", status: "PROBABLE" }],
    claims: [claimSummary(claims[0]), claimSummary(claims[2]), claimSummary(claims[4])],
    evidence: [
      ev({ evidence_id: "EVD-201", original_text: "督师周延儒驻通州的记载", locator_label: "《崇祯长编》p.312 b1/p1", locator: loc("SV-001", { page: 312, paragraph_id: "p1" }) }),
      ev({ evidence_id: "EVD-202", source_id: "SRC-002", source_title: "《国榷》", version_id: "SV-002", layer_id: "LAY-020", original_text: "周揆督诸军援京师", locator_label: "《国榷》p.402 p1", locator: loc("SV-002", { page: 402, paragraph_id: "p1" }), independence_cluster: "CLU-1" }),
      ev({ evidence_id: "EVD-203", source_id: "SRC-003", source_title: "《明季北略》", version_id: "SV-003", layer_id: "LAY-030", original_text: "周延儒以客兵守垜楼", locator_label: "《明季北略》p.89 p2", locator: loc("SV-003", { page: 89, paragraph_id: "p2" }), independence_cluster: "CLU-1" }),
      ev({ evidence_id: "EVD-204", source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", version_id: "SV-004", layer_id: "LAY-040", original_text: "督师门下援兵名册，崇祯二年十二月", locator_label: "档册 sheet「兵额」D8", locator: loc("SV-004", { sheet: "兵额", row: 8, column: 4, cell: "D8" }), independence_cluster: "CLU-2" }),
      ev({ evidence_id: "EVD-205", source_id: "SRC-006", source_title: "传教士书信集", version_id: "SV-006", layer_id: "LAY-060", original_language: "la", original_text: "Dux Zhou exercitum in urbem duxit.", locator_label: "书信集 p.42 p1", locator: loc("SV-006", { page: 42, paragraph_id: "p1" }), independence_cluster: "CLU-3" }),
    ],
    // 核心设计律：raw 与 independent 必须同时显示
    source_count_raw: 5,
    source_count_independent: 2,
    independent_clusters: [
      { cluster_id: "CLU-1", label: "上游：《崇祯长编》史馆稿", members: [
        { source_id: "SRC-001", source_title: "《崇祯长编》", relation: null, status: "VERIFIED" },
        { source_id: "SRC-002", source_title: "《国榷》", relation: "CITES", status: "VERIFIED" },
        { source_id: "SRC-003", source_title: "《明季北略》", relation: "DERIVES_FROM", status: "PROBABLE" },
      ] },
      { cluster_id: "CLU-2", label: "独立：地方行政档册", members: [{ source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", relation: null, status: "VERIFIED" }] },
      { cluster_id: "CLU-3", label: "独立：外人记述", members: [{ source_id: "SRC-006", source_title: "传教士书信集", relation: null, status: "POSSIBLE" }] },
    ],
    merge_split_audit: [
      { audit_id: "AUD-M1", action: "MERGE", at: "2026-10-03T07:40:00Z", by: "user", reason: "「周揆」与「周延儒」指向同一人：官职与时间一致", source_entity_ids: ["ENT-101", "ENT-001"], target_entity_id: "ENT-001", evidence_refs: [ev({ evidence_id: "EVD-202", source_id: "SRC-002", source_title: "《国榷》", version_id: "SV-002", layer_id: "LAY-020", original_text: "周揆督诸军援京师", locator_label: "《国榷》p.402 p1", locator: loc("SV-002", { page: 402, paragraph_id: "p1" }) })] },
      { audit_id: "AUD-S1", action: "SPLIT", at: "2026-10-03T08:05:00Z", by: "user", reason: "万历朝同名进士不应并入，拆分至 ENT-102", source_entity_ids: ["ENT-001"], target_entity_id: "ENT-102", evidence_refs: [] },
    ],
  },
  {
    entity: { entity_id: "ENT-002", entity_type: "ORGANIZATION", canonical_label: "京营", status: "UNKNOWN", confidence: 0.4, valid_time_start: null, valid_time_end: null, canonical_entity_id: null },
    aliases: [{ alias_id: "AL-10", label: "三大营", alias_type: "COLLECTIVE" }],
    mentions: [], unresolved_candidates: [{ candidate_id: "UC-10", surface: "京兵", reason: "可能指京营亦可能指援兵", confidence: 0.35 }],
    timeline: [],
    events: [{ event_id: "EVT-001", label: "己巳之变（清军入塞，京师戒严）", event_type: "MILITARY_SIEGE", time_start: "崇祯二年十一月己巳", time_end: "崇祯二年十二月", status: "PROBABLE" }],
    claims: [claimSummary(claims[0]), claimSummary(claims[2]), claimSummary(claims[4])],
    evidence: [ev({ evidence_id: "EVD-220", original_text: "京营兵三万列阵于外城之外", locator_label: "《崇祯长编》p.312 b1/p1", locator: loc("SV-001", { page: 312, char_start: 12, char_end: 33 }) })],
    source_count_raw: 4,
    source_count_independent: 2,
    independent_clusters: [
      { cluster_id: "CLU-1", label: "上游：《崇祯长编》史馆稿", members: [
        { source_id: "SRC-001", source_title: "《崇祯长编》", relation: null, status: "VERIFIED" },
        { source_id: "SRC-002", source_title: "《国榷》", relation: "CITES", status: "VERIFIED" },
        { source_id: "SRC-003", source_title: "《明季北略》", relation: "DERIVES_FROM", status: "PROBABLE" },
      ] },
      { cluster_id: "CLU-2", label: "独立：地方行政档册", members: [{ source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", relation: null, status: "VERIFIED" }] },
    ],
    merge_split_audit: [],
  },
  {
    entity: { entity_id: "ENT-003", entity_type: "PLACE", canonical_label: "大安口", status: "UNKNOWN", confidence: 0.5, valid_time_start: null, valid_time_end: null, canonical_entity_id: null },
    aliases: [], mentions: [
      { mention_id: "M-30", surface: "大安口", confidence: 0.7, locator: loc("SV-002", { page: 401, paragraph_id: "p2" }), locator_label: "《国榷》p.401 p2", evidence: ev({ evidence_id: "EVD-230", source_id: "SRC-002", source_title: "《国榷》", version_id: "SV-002", layer_id: "LAY-020", original_text: "建虏分道入大安口", locator_label: "《国榷》p.401 p2", locator: loc("SV-002", { page: 401, paragraph_id: "p2" }) }) },
    ],
    unresolved_candidates: [{ candidate_id: "UC-30", surface: "大安口", reason: "古今地名未匹配坐标，PLACE_RESOLUTION 仍为 UNKNOWN", confidence: 0.2 }],
    timeline: [], events: [{ event_id: "EVT-001", label: "己巳之变", event_type: "MILITARY_SIEGE", time_start: "崇祯二年十一月己巳", time_end: null, status: "PROBABLE" }],
    claims: [claimSummary(claims[1])],
    evidence: [ev({ evidence_id: "EVD-230", source_id: "SRC-002", source_title: "《国榷》", version_id: "SV-002", layer_id: "LAY-020", original_text: "建虏分道入大安口", locator_label: "《国榷》p.401 p2", locator: loc("SV-002", { page: 401, paragraph_id: "p2" }) })],
    source_count_raw: 1, source_count_independent: 1,
    independent_clusters: [{ cluster_id: "CLU-1", label: "上游：《崇祯长编》史馆稿", members: [{ source_id: "SRC-002", source_title: "《国榷》", relation: "CITES", status: "VERIFIED" }] }],
    merge_split_audit: [],
  },
];

/* ----------------------------------------------------------------- events -- */

export const events: EventDetail[] = [
  {
    event: { event_id: "EVT-001", label: "己巳之变（清军入塞，京师戒严）", event_type: "MILITARY_SIEGE", time_start: "崇祯二年十一月己巳", time_end: "崇祯二年十二月", status: "PROBABLE", description: "崇祯二年冬，入塞军事行动直抵京师，戒严月余。", provenance: prov("qwen2.5:7b", "RUN-1001", true) },
    time_range: [
      { date_id: "HD-1", original_expression: "崇祯二年十一月己巳", calendar_system: "LUNAR_SEXAGENARY", reign_title: "崇祯", reign_year: 2, normalized_start: "1629-12-14", normalized_end: "1629-12-14", conversion_rule_id: "cal-lunar-3", rule_version: "calendar-lunar@v3.2", confidence: 0.78, status: "INFERRED", uncertainty_note: "干支推定 ±1 日；朔闰表版本差异可能导致 1 日偏移。", locus: loc("SV-001", { page: 312, paragraph_id: "p1" }) },
      { date_id: "HD-2", original_expression: "十二月", calendar_system: "LUNAR", reign_title: "崇祯", reign_year: 2, normalized_start: "1630-01-06", normalized_end: "1630-02-03", conversion_rule_id: "cal-lunar-3", rule_version: "calendar-lunar@v3.2", confidence: 0.6, status: "CONFIRMED", uncertainty_note: "月级区间，未定位到日。", locus: loc("SV-001", { page: 313, paragraph_id: "p1" }) },
    ],
    places: [
      { place_id: "ENT-003", label: "大安口", unresolved: true },
      { place_id: "P-1", label: "京师", unresolved: false, evidence: ev({ evidence_id: "EVD-240", original_text: "虏骑薄都城", locator_label: "《崇祯长编》p.312 b1/p1", locator: loc("SV-001", { page: 312, paragraph_id: "p1" }) }) },
    ],
    actors: [
      { entity_id: "ENT-001", label: "周延儒", role: "COMMANDER", confidence: 0.62 },
      { entity_id: "ENT-002", label: "京营", role: "DEFENDER", confidence: 0.71 },
    ],
    claims: [claimSummary(claims[0]), claimSummary(claims[1]), claimSummary(claims[2])],
    supporting_evidence: [
      ev({ evidence_id: "EVD-241", original_text: "崇祯二年十一月己巳，虏骑薄都城", locator_label: "《崇祯长编》p.312 b1/p1", locator: loc("SV-001", { page: 312, paragraph_id: "p1" }) }),
      ev({ evidence_id: "EVD-242", source_id: "SRC-002", source_title: "《国榷》", version_id: "SV-002", layer_id: "LAY-020", original_text: "建虏分道入大安口", locator_label: "《国榷》p.401 p2", locator: loc("SV-002", { page: 401, paragraph_id: "p2" }) }),
    ],
    contradicting_evidence: [
      ev({ evidence_id: "EVD-243", source_id: "SRC-003", source_title: "《明季北略》", version_id: "SV-003", layer_id: "LAY-030", original_text: "或传其数倍于彼，不可信。", locator_label: "《明季北略》p.88 p1", locator: loc("SV-003", { page: 88, paragraph_id: "p1" }), relation: "CONTRADICTS" }),
    ],
    unresolved_issues: [
      { code: "TIME_PARTIAL", message: "仅定位到月级区间的事件节点共 3 处。", missingness: "PARTIALLY_OBSERVED" },
      { code: "PLACE_UNRESOLVED", message: "大安口坐标未解析（PLACE_RESOLUTION = UNKNOWN）。", missingness: "UNKNOWN" },
      { code: "NO_INDEPENDENT_COUNT", message: "入塞总兵力缺独立来源，不可记为 ABSENT。", missingness: "NOT_RECORDED" },
    ],
    conflicts: [{ conflict_id: "CFL-001", topic_key: "troops:capital:1629", status: "DISPUTED", member_count: 4, sides: 2, summary: "京师守军兵额：三万／不满二万／三万一千二百" }],
    variants: [],
  },
];

export const eventSummaries = events.map((e) => ({ ...e.event }));

/* --------------------------------------------------------- fact candidates -- */

export const factCandidates: FactCandidate[] = [
  {
    fact_candidate_id: "FC-001",
    statement: "崇祯二年冬京师守军约三万",
    status: "DISPUTED", confidence: 0.51, method_version: "aggregator@v2.1",
    last_recalculated_at: "2026-10-04T03:12:00Z",
    supporting_evidence: [
      ev({ evidence_id: "EVD-101", original_text: "京营兵三万列阵于外城之外", locator_label: "《崇祯长编》p.312 b1/p1 字12–33", locator: loc("SV-001", { page: 312, char_start: 12, char_end: 33 }) }),
      ev({ evidence_id: "EVD-104", source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", version_id: "SV-004", layer_id: "LAY-040", original_text: "招募官军月粮支给册，崇祯二年十二月，实发兵三万一千二百。", locator_label: "档册 sheet「兵额」D8", locator: loc("SV-004", { sheet: "兵额", row: 8, column: 4, cell: "D8" }), independence_cluster: "CLU-2" }),
    ],
    contradicting_evidence: [
      ev({ evidence_id: "EVD-105", original_text: "兵科给事中上言：城守之兵实不满二万。", locator_label: "《崇祯长编》p.312 b2/p1", locator: loc("SV-001", { page: 312, block_id: "b2", paragraph_id: "p1" }), relation: "CONTRADICTS" }),
    ],
    independent_clusters: [
      { cluster_id: "CLU-1", label: "上游：《崇祯长编》史馆稿", members: [
        { source_id: "SRC-001", source_title: "《崇祯长编》", relation: null, status: "VERIFIED" },
        { source_id: "SRC-002", source_title: "《国榷》", relation: "CITES", status: "VERIFIED" },
        { source_id: "SRC-003", source_title: "《明季北略》", relation: "DERIVES_FROM", status: "PROBABLE" }] },
      { cluster_id: "CLU-2", label: "独立：地方行政档册", members: [{ source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", relation: null, status: "VERIFIED" }] },
    ],
    raw_source_count: 4,
    missingness: "PARTIALLY_OBSERVED",
    counterevidence_refs: [ev({ evidence_id: "EVD-105", original_text: "城守之兵实不满二万", locator_label: "《崇祯长编》p.312 b2/p1", locator: loc("SV-001", { page: 312, block_id: "b2", paragraph_id: "p1" }), relation: "COUNTEREVIDENCE" })],
    falsification_notes: ["若户部实发月粮册显示支粮军额低于二万，本候选降级为 UNSUPPORTED。", "若《长编》与档册被证为同一上游，则独立簇数降为 1，置信度需重算。"],
    alternative_explanations: [{ id: "ALT-1", note: "「三万」可能是号兵/额兵口径差异，而非实数（需 TABLE_SEMANTIC_MAPPING 复核）。" }],
    claims: [claimSummary(claims[0]), claimSummary(claims[2]), claimSummary(claims[4])],
    provenance: prov(null, "RUN-AGG-7", false, "aggregator@v2.1"),
  },
  {
    fact_candidate_id: "FC-002",
    statement: "己巳之变入塞兵力号十万",
    status: "UNSUPPORTED", confidence: 0.22, method_version: "aggregator@v2.1",
    last_recalculated_at: "2026-10-04T03:12:00Z",
    supporting_evidence: [ev({ evidence_id: "EVD-110", source_id: "SRC-002", source_title: "《国榷》", version_id: "SV-002", layer_id: "LAY-020", original_text: "兵号十万。", locator_label: "《国榷》p.401 p2", locator: loc("SV-002", { page: 401, paragraph_id: "p2" }) })],
    contradicting_evidence: [ev({ evidence_id: "EVD-111", source_id: "SRC-003", source_title: "《明季北略》", version_id: "SV-003", layer_id: "LAY-030", original_text: "或传其数倍于彼，不可信。", locator_label: "《明季北略》p.88 p1", locator: loc("SV-003", { page: 88, paragraph_id: "p1" }), relation: "CONTRADICTS" })],
    independent_clusters: [{ cluster_id: "CLU-1", label: "上游：《崇祯长编》史馆稿", members: [{ source_id: "SRC-002", source_title: "《国榷》", relation: "CITES", status: "VERIFIED" }] }],
    raw_source_count: 2, missingness: "UNKNOWN",
    counterevidence_refs: [], falsification_notes: ["「号」为自称兵力，不宜作实数。"],
    alternative_explanations: [], claims: [claimSummary(claims[1])],
    provenance: prov(null, "RUN-AGG-7", false, "aggregator@v2.1"),
  },
  {
    fact_candidate_id: "FC-003",
    statement: "崇祯十年京畿米价每石约 0.75 两银",
    status: "PROBABLE", confidence: 0.66, method_version: "aggregator@v2.1",
    last_recalculated_at: "2026-10-04T03:12:00Z",
    supporting_evidence: [ev({ evidence_id: "EVD-130", source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", version_id: "SV-004", layer_id: "LAY-041", original_text: "粟米每石价银七钱五分", locator_label: "sheet「崇祯十年粮价」C12", locator: loc("SV-004", { sheet: "崇祯十年粮价", row: 12, column: 3, cell: "C12" }), rule_version: "metrology@v1.4" })],
    contradicting_evidence: [],
    independent_clusters: [{ cluster_id: "CLU-2", label: "独立：地方行政档册", members: [{ source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", relation: null, status: "VERIFIED" }] }],
    raw_source_count: 1, missingness: "PARTIALLY_OBSERVED",
    counterevidence_refs: [],
    falsification_notes: ["需第二个独立地点/年份的记录才能升为 VERIFIED。"],
    alternative_explanations: [{ id: "ALT-3", note: "七钱五分可能是折银税率而非市价（定义歧义）。" }],
    claims: [claimSummary(claims[3])],
    provenance: prov(null, "RUN-AGG-7", false, "aggregator@v2.1"),
  },
];

export const factSummaries = factCandidates.map((f) => ({
  fact_candidate_id: f.fact_candidate_id, statement: f.statement, status: f.status,
  confidence: f.confidence, independent_cluster_count: f.independent_clusters.length,
  raw_source_count: f.raw_source_count,
}));

/* ---------------------------------------------------- conflicts & variants -- */

export const conflicts: ConflictDetail[] = [
  {
    conflict_id: "CFL-001", topic_key: "troops:capital:1629", status: "DISPUTED", member_count: 4, sides: 2,
    summary: "京师守军兵额：三万 vs 不满二万 vs 实发三万一千二百",
    members: [
      { ref_id: "CLM-001", ref_kind: "CLAIM", label: "京营兵三万列阵于外城之外", stance: "SUPPORTS", independence_cluster: "CLU-1", weight_note: "史馆叙述口径；与另两条同簇，不重复计权。", evidence: ev({ evidence_id: "EVD-101", original_text: "京营兵三万列阵于外城之外", locator_label: "《崇祯长编》p.312 b1/p1 字12–33", locator: loc("SV-001", { page: 312, char_start: 12, char_end: 33 }) }) },
      { ref_id: "CLM-003", ref_kind: "CLAIM", label: "城守之兵实不满二万", stance: "CONTRADICTS", independence_cluster: "CLU-1", weight_note: "臣工奏言，具政治动机；少数意见，必须保留可见。", evidence: ev({ evidence_id: "EVD-105", original_text: "兵科给事中上言：城守之兵实不满二万。", locator_label: "《崇祯长编》p.312 b2/p1", locator: loc("SV-001", { page: 312, block_id: "b2", paragraph_id: "p1" }), relation: "CONTRADICTS" }) },
      { ref_id: "OBS-101", ref_kind: "OBSERVATION", label: "实发兵三万一千二百（月粮支给）", stance: "SUPPORTS", independence_cluster: "CLU-2", weight_note: "行政一手记录，独立簇，权重最高。", evidence: ev({ evidence_id: "EVD-104", source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", version_id: "SV-004", layer_id: "LAY-040", original_text: "招募官军月粮支给册，崇祯二年十二月，实发兵三万一千二百。", locator_label: "档册 sheet「兵额」D8", locator: loc("SV-004", { sheet: "兵额", row: 8, column: 4, cell: "D8" }), independence_cluster: "CLU-2" }) },
      { ref_id: "CLM-005", ref_kind: "CLAIM", label: "传教士所称守军约三万", stance: "SUPPORTS", independence_cluster: "CLU-3", weight_note: "译文为派生层，不作为原始证据计权。", evidence: ev({ evidence_id: "EVD-140", source_id: "SRC-006", source_title: "传教士书信集", version_id: "SV-006", layer_id: "LAY-060", original_language: "la", original_text: "miliiam sint triginta ferme", derived_text: "兵约三万。（译文，派生层）", derived_layer_type: "TRANSLATION", locator_label: "书信集 p.41 p1", locator: loc("SV-006", { page: 41, paragraph_id: "p1" }), independence_cluster: "CLU-3" }) },
    ],
    genealogy_note: "CLU-1 三源同出史馆稿：raw=4，independent=3 簇（其中 CLU-1 只计一权）。",
    minority_readings: [{ label: "「实不满二万」", note: "少数意见，默认展示，不折叠、不平均。", evidence: ev({ evidence_id: "EVD-105", original_text: "城守之兵实不满二万。", locator_label: "《崇祯长编》p.312 b2/p1", locator: loc("SV-001", { page: 312, block_id: "b2", paragraph_id: "p1" }), relation: "CONTRADICTS" }) }],
    adjudications: [],
    unresolved_missingness: "PARTIALLY_OBSERVED",
  },
  {
    conflict_id: "CFL-002", topic_key: "invaders:strength:1629", status: "DISPUTED", member_count: 2, sides: 2,
    summary: "入塞兵力：号十万 vs 被视为不可信传闻",
    members: [
      { ref_id: "CLM-002", ref_kind: "CLAIM", label: "兵号十万", stance: "SUPPORTS", independence_cluster: "CLU-1", weight_note: "自称兵力（号），非实数口径。", evidence: ev({ evidence_id: "EVD-110", source_id: "SRC-002", source_title: "《国榷》", version_id: "SV-002", layer_id: "LAY-020", original_text: "兵号十万。", locator_label: "《国榷》p.401 p2", locator: loc("SV-002", { page: 401, paragraph_id: "p2" }) }) },
      { ref_id: "CLM-002b", ref_kind: "CLAIM", label: "或传其数倍于彼，不可信", stance: "CONTRADICTS", independence_cluster: "CLU-1", weight_note: "同源系统的质疑按语。", evidence: ev({ evidence_id: "EVD-111", source_id: "SRC-003", source_title: "《明季北略》", version_id: "SV-003", layer_id: "LAY-030", original_text: "或传其数倍于彼，不可信。", locator_label: "《明季北略》p.88 p1", locator: loc("SV-003", { page: 88, paragraph_id: "p1" }), relation: "CONTRADICTS" }) },
    ],
    genealogy_note: "两源同簇 CLU-1，冲突实质为口径差异，非独立反证。",
    minority_readings: [],
    adjudications: [
      { adjudication_id: "ADJ-1", object_ref: "conflict:CFL-002", decision: "KEEP_DISPUTED", rationale: "「号」为自称，保留为传闻，不升为事实候选。", adjudicated_at: "2026-10-04T05:00:00Z", evidence_refs: [ev({ evidence_id: "EVD-110", source_id: "SRC-002", source_title: "《国榷》", version_id: "SV-002", layer_id: "LAY-020", original_text: "兵号十万。", locator_label: "《国榷》p.401 p2", locator: loc("SV-002", { page: 401, paragraph_id: "p2" }) })] },
    ],
    unresolved_missingness: "UNKNOWN",
  },
];

export const variantGroups: VariantGroup[] = [
  {
    group_id: "VG-001", locus_label: "崇祯二年十一月己巳条·兵数", aligned_locus: "SV-001 p.312 b1/p1 ⇄ SV-002 p.401 p2 ⇄ SV-003 p.88 p1",
    witness_count: 3,
    readings: [
      { variant_id: "VAR-001", variant_group_id: "VG-001", variant_text: "京营兵三万", variant_type: "TEXTUAL_VARIANT", confidence: 0.8, locator: loc("SV-001", { page: 312, paragraph_id: "p1", char_start: 12, char_end: 20 }), locator_label: "《崇祯长编》写本影像 p.312", source_title: "《崇祯长编》", version_id: "SV-001", edition: "写本扫描卷卅一", support_note: "原始影像所见，正读。" },
      { variant_id: "VAR-001b", variant_group_id: "VG-001", variant_text: "京营兵五万", variant_type: "OCR_ERROR_CANDIDATE", confidence: 0.9, locator: loc("SV-001", { page: 312, paragraph_id: "p1", char_start: 12, char_end: 20 }), locator_label: "《崇祯长编》OCR 层 p.312", source_title: "《崇祯长编》", version_id: "SV-001", edition: "OCR 派生文本", support_note: "派生 OCR 与影像不一致 → 这是 OCR_ERROR_CANDIDATE，不是古籍异文（spec 06 §5）。" },
      { variant_id: "VAR-002", variant_group_id: "VG-001", variant_text: "兵号十万", variant_type: "TEXTUAL_VARIANT", confidence: 0.6, locator: loc("SV-002", { page: 401, paragraph_id: "p2" }), locator_label: "《国榷》排印本 p.401", source_title: "《国榷》", version_id: "SV-002", edition: "岳麓书社排印本", support_note: "口径不同（敌兵 vs 守军），少数读法仍并列。" },
      { variant_id: "VAR-003", variant_group_id: "VG-001", variant_text: "或传其数倍于彼，不可信", variant_type: "EDITORIAL_CHANGE", confidence: 0.5, locator: loc("SV-003", { page: 88, paragraph_id: "p1" }), locator_label: "《明季北略》商务本 p.88", source_title: "《明季北略》", version_id: "SV-003", edition: "商务印书馆本", support_note: "编者按语，可能为编辑改动而非传本异文。" },
    ],
    analysis: { classification: "OCR_ERROR_CANDIDATE + TEXTUAL_VARIANT 混合，已分列", note: "各版原文均保留，未覆盖任何读法。", minority_kept: true },
  },
  {
    group_id: "VG-002", locus_label: "崇祯十年粮价·单位", aligned_locus: "SV-004 sheet「崇祯十年粮价」C12",
    witness_count: 1,
    readings: [
      { variant_id: "VAR-020", variant_group_id: "VG-002", variant_text: "七钱五分", variant_type: "TEXTUAL_VARIANT", confidence: 0.85, locator: loc("SV-004", { sheet: "崇祯十年粮价", row: 12, column: 3, cell: "C12" }), locator_label: "档册 C12", source_title: "《昌平州志·赋役》档册", version_id: "SV-004", edition: "抄本", support_note: "折色/实价口径未定。" },
      { variant_id: "VAR-021", variant_group_id: "VG-002", variant_text: "七钱五分（疑似「五钱七分」倒写）", variant_type: "UNKNOWN", confidence: 0.2, locator: loc("SV-004", { sheet: "崇祯十年粮价", row: 13, column: 3, cell: "C13" }), locator_label: "档册 C13", source_title: "《昌平州志·赋役》档册", version_id: "SV-004", edition: "抄本", support_note: "无法判定，保持 UNKNOWN，不强行归类。" },
    ],
    analysis: { classification: "UNKNOWN（不可判定）", note: "系统未指定正读。", minority_kept: true },
  },
];

/* ------------------------------------------------------------- genealogy --- */

export const genealogy: GenealogyGraph = {
  scope: "era:1627-1644",
  nodes: [
    { source_version_id: "SV-001", source_id: "SRC-001", title: "《崇祯长编》", edition: "写本扫描卷卅一", sha256: "fixture:1f3ac9…SV001", authenticity: "PROBABLY_AUTHENTIC" },
    { source_version_id: "SV-002", source_id: "SRC-002", title: "《国榷》", edition: "岳麓书社排印本", sha256: "fixture:9b2de0…SV002", authenticity: "AUTHENTIC" },
    { source_version_id: "SV-003", source_id: "SRC-003", title: "《明季北略》", edition: "商务印书馆本", sha256: "fixture:55aa11…SV003", authenticity: "DISPUTED" },
    { source_version_id: "SV-004", source_id: "SRC-004", title: "《昌平州志·赋役》档册", edition: "地方档册抄本", sha256: "fixture:7c44be…SV004", authenticity: "PROBABLY_AUTHENTIC" },
    { source_version_id: "SV-006", source_id: "SRC-006", title: "传教士书信集", edition: "巴黎原刊", sha256: "fixture:ab4419…SV006", authenticity: "AUTHENTIC" },
  ],
  edges: [
    { relation_id: "REL-1", from: "SV-002", to: "SV-001", type: "CITES", status: "VERIFIED", confidence: 0.95, evidence: [ev({ evidence_id: "EVD-301", source_id: "SRC-002", source_title: "《国榷》", version_id: "SV-002", layer_id: "LAY-020", original_text: "按：崇祯长编云……", locator_label: "《国榷》p.401 注", locator: loc("SV-002", { page: 401, paragraph_id: "note1" }) })] },
    { relation_id: "REL-2", from: "SV-003", to: "SV-001", type: "DERIVES_FROM", status: "PROBABLE", confidence: 0.6, evidence: [ev({ evidence_id: "EVD-302", source_id: "SRC-003", source_title: "《明季北略》", version_id: "SV-003", layer_id: "LAY-030", original_text: "京兵三万，列于外城（与《长编》字句重合，含相同罕见讹字「垜」）", locator_label: "《明季北略》p.88 p1", locator: loc("SV-003", { page: 88, paragraph_id: "p1" }) })] },
    { relation_id: "REL-3", from: "SV-006", to: "SV-001", type: "POSSIBLY_DEPENDS_ON", status: "UNKNOWN", confidence: 0.15, evidence: [ev({ evidence_id: "EVD-303", source_id: "SRC-006", source_title: "传教士书信集", version_id: "SV-006", layer_id: "LAY-060", original_language: "la", original_text: "ex relationibus quae nuntii attulerunt", locator_label: "书信集 p.41 p1", locator: loc("SV-006", { page: 41, paragraph_id: "p1" }) })] },
  ],
  clusters: [
    { cluster_id: "CLU-1", label: "上游：《崇祯长编》史馆稿", members: [
      { source_id: "SRC-001", source_title: "《崇祯长编》", relation: null, status: "VERIFIED" },
      { source_id: "SRC-002", source_title: "《国榷》", relation: "CITES", status: "VERIFIED" },
      { source_id: "SRC-003", source_title: "《明季北略》", relation: "DERIVES_FROM", status: "PROBABLE" }] },
    { cluster_id: "CLU-2", label: "独立：地方行政档册", members: [{ source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", relation: null, status: "VERIFIED" }] },
    { cluster_id: "CLU-3", label: "独立：外人记述", members: [{ source_id: "SRC-006", source_title: "传教士书信集", relation: null, status: "POSSIBLE" }] },
  ],
};

/* ---------------------------------------------------------------- datasets */

export const datasets: Record<string, DatasetPayload> = {
  "SV-005": {
    source_version_id: "SV-005",
    sheets: [
      { name: "崇祯十年粮价", row_count: 214, column_count: 7 },
      { name: "兵额", row_count: 46, column_count: 5 },
      { name: "漕粮实征", row_count: 88, column_count: 6 },
    ],
    table_preview: {
      sheet: "崇祯十年粮价",
      header: ["年份原文", "州县", "米价原文", "单位原文", "折银", "备注", "行号"],
      rows: [
        ["崇祯十年", "昌平州", "七钱五分", "银/石", 0.75, "市价", 12],
        ["崇祯十年", "昌平州", "五钱", "银/石", 0.5, "平抑价", 13],
        ["崇祯十一年", "顺义县", "一两二钱", "银/石", 1.2, "斗后", 21],
        ["崇祯十一年", "昌平州", "（缺）", null, null, "原档虫蛀", 22],
        ["崇祯十二年", "顺义县", "八钱", "银/石", 0.8, "", 31],
      ],
      total_rows: 214,
    },
    inferred_mapping: [
      { variable: "grain_price_silver_per_shi", observation_type: "DIRECT", value_column: "米价原文", time_column: "年份原文", place_column: "州县", unit_column: "单位原文", confidence: 0.72, status: "INFERRED" },
      { variable: "troop_strength", observation_type: "ADMINISTRATIVE", value_column: "实发兵", time_column: "年份原文", place_column: null, unit_column: null, confidence: 0.4, status: "DISPUTED" },
    ],
    quality_report: [
      { code: "MERGED_CELLS", message: "「崇祯十年」列头合并单元格，已按区间展开。", rows_affected: 18 },
      { code: "UNIT_UNRESOLVED", message: "单位原文含「石/仓石/斗」混用，未换算。", rows_affected: 9 },
      { code: "TIME_UNRESOLVED", message: "农历月日缺朔闰表匹配。", rows_affected: 4 },
      { code: "PLACE_UNRESOLVED", message: "「州」级地名与今地名映射缺失。", rows_affected: 3 },
    ],
    observation_count: 412,
    unresolved: { time: 4, place: 3, unit: 9 },
  },
};

export const observations: Observation[] = [
  {
    observation_id: "OBS-001", variable: "grain_price_silver_per_shi", observation_type: "DIRECT",
    original_value: "七钱五分", original_unit: "银/石", parsed_value: "0.75", parsed_unit: "两/石",
    definition: "市价（非折色税则）", time: { date_id: "HD-9", original_expression: "崇祯十年", calendar_system: "LUNAR_YEAR", reign_title: "崇祯", reign_year: 10, normalized_start: "1637-02-04", normalized_end: "1638-01-23", conversion_rule_id: "cal-lunar-3", rule_version: "calendar-lunar@v3.2", confidence: 0.9, status: "CONFIRMED", uncertainty_note: "年级区间，未定位到月。", locus: loc("SV-005", { sheet: "崇祯十年粮价", row: 12, cell: "A12" }) },
    place: "昌平州", place_unresolved: false, coverage: "州级",
    uncertainty_note: "原文「七钱五分」→ 0.75 两，换算规则 metrology@v1.4。",
    confidence: 0.8,
    locator: loc("SV-005", { sheet: "崇祯十年粮价", row: 12, column: 3, cell: "C12" }),
    sheet: "崇祯十年粮价", cell_label: "C12（行12 列3）", source_title: "崇祯十年京营粮价册", version_id: "SV-005", unit_unresolved: false,
  },
  {
    observation_id: "OBS-101", variable: "troop_strength", observation_type: "ADMINISTRATIVE",
    original_value: "三万一千二百", original_unit: "名", parsed_value: "31200", parsed_unit: "人",
    definition: "月粮实发兵额（可能与「京营」口径不同）",
    time: { date_id: "HD-11", original_expression: "崇祯二年十二月", calendar_system: "LUNAR", reign_title: "崇祯", reign_year: 2, normalized_start: "1630-01-06", normalized_end: "1630-02-03", conversion_rule_id: "cal-lunar-3", rule_version: "calendar-lunar@v3.2", confidence: 0.6, status: "INFERRED", uncertainty_note: "月级区间。", locus: loc("SV-004", { sheet: "兵额", row: 8, cell: "A8" }) },
    place: null, place_unresolved: true, coverage: null,
    uncertainty_note: "「实发」是否含老弱，档册未说明。",
    confidence: 0.7,
    locator: loc("SV-004", { sheet: "兵额", row: 8, column: 4, cell: "D8" }),
    sheet: "兵额", cell_label: "D8（行8 列4）", source_title: "《昌平州志·赋役》档册", version_id: "SV-004", unit_unresolved: false,
  },
  {
    observation_id: "OBS-002", variable: "grain_price_silver_per_shi", observation_type: "DIRECT",
    original_value: "一两二钱", original_unit: "银/石", parsed_value: "1.2", parsed_unit: "两/石",
    definition: "斗后价格", time: { date_id: "HD-10", original_expression: "崇祯十一年", calendar_system: "LUNAR_YEAR", reign_title: "崇祯", reign_year: 11, normalized_start: "1638-01-24", normalized_end: "1639-02-11", conversion_rule_id: "cal-lunar-3", rule_version: "calendar-lunar@v3.2", confidence: 0.9, status: "CONFIRMED", uncertainty_note: null, locus: loc("SV-005", { sheet: "崇祯十年粮价", row: 21, cell: "A21" }) },
    place: "顺义县", place_unresolved: false, coverage: "县级", uncertainty_note: null, confidence: 0.78,
    locator: loc("SV-005", { sheet: "崇祯十年粮价", row: 21, column: 3, cell: "C21" }),
    sheet: "崇祯十年粮价", cell_label: "C21（行21 列3）", source_title: "崇祯十年京营粮价册", version_id: "SV-005", unit_unresolved: false,
  },
  {
    observation_id: "OBS-004", variable: "grain_price_silver_per_shi", observation_type: "DIRECT",
    original_value: "（缺）", original_unit: null, parsed_value: null, parsed_unit: null,
    definition: "原档虫蛀致缺", time: { date_id: null, original_expression: "崇祯十一年", calendar_system: null, reign_title: "崇祯", reign_year: 11, normalized_start: null, normalized_end: null, conversion_rule_id: null, rule_version: null, confidence: 0, status: "UNKNOWN", uncertainty_note: "归一化失败：缺原文数值，不得推定。", locus: null },
    place: "昌平州", place_unresolved: false, coverage: null,
    uncertainty_note: "缺失记录为 LOST_SOURCE / 物理损毁，非 ABSENT。", confidence: 0,
    locator: loc("SV-005", { sheet: "崇祯十年粮价", row: 22, column: 3, cell: "C22" }),
    sheet: "崇祯十年粮价", cell_label: "C22（行22 列3）", source_title: "崇祯十年京营粮价册", version_id: "SV-005", unit_unresolved: true,
  },
];

/* ---------------------------------------------------------- timeline/graph */

export const timeline: TimelineItem[] = [
  { item_id: "TI-1", kind: "EVENT", label: "清军入大安口", original_time: "崇祯二年十一月己巳", normalized_start: "1629-12-14", normalized_end: "1629-12-14", time_status: "INFERRED", rule_version: "calendar-lunar@v3.2", place: "大安口", ref_id: "EVT-001", evidence: ev({ evidence_id: "EVD-242", source_id: "SRC-002", source_title: "《国榷》", version_id: "SV-002", layer_id: "LAY-020", original_text: "十一月己巳，建虏分道入大安口", locator_label: "《国榷》p.401 p2", locator: loc("SV-002", { page: 401, paragraph_id: "p2" }) }) },
  { item_id: "TI-2", kind: "CLAIM", label: "京营兵三万列阵", original_time: "崇祯二年十一月己巳", normalized_start: "1629-12-14", normalized_end: null, time_status: "INFERRED", rule_version: "calendar-lunar@v3.2", place: "京师", ref_id: "CLM-001", evidence: ev({ evidence_id: "EVD-101", original_text: "京营兵三万列阵于外城之外", locator_label: "《崇祯长编》p.312 b1/p1", locator: loc("SV-001", { page: 312, char_start: 12, char_end: 33 }) }) },
  { item_id: "TI-3", kind: "OBSERVATION", label: "实发兵三万一千二百", original_time: "崇祯二年十二月", normalized_start: "1630-01-06", normalized_end: "1630-02-03", time_status: "INFERRED", rule_version: "calendar-lunar@v3.2", place: null, ref_id: "OBS-101", evidence: ev({ evidence_id: "EVD-104", source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", version_id: "SV-004", layer_id: "LAY-040", original_text: "招募官军月粮支给册，崇祯二年十二月，实发兵三万一千二百。", locator_label: "档册 sheet「兵额」D8", locator: loc("SV-004", { sheet: "兵额", row: 8, column: 4, cell: "D8" }), independence_cluster: "CLU-2" }) },
  { item_id: "TI-4", kind: "EVENT", label: "京师解严", original_time: "十二月", normalized_start: null, normalized_end: null, time_status: "UNKNOWN", rule_version: null, place: "京师", ref_id: "EVT-002", evidence: ev({ evidence_id: "EVD-244", original_text: "十二月，虏退，京师解严。", locator_label: "《崇祯长编》p.313 b1/p1", locator: loc("SV-001", { page: 313, paragraph_id: "p1" }) }) },
  { item_id: "TI-5", kind: "OBSERVATION", label: "昌平州米价每石七钱五分", original_time: "崇祯十年", normalized_start: "1637-02-04", normalized_end: "1638-01-23", time_status: "CONFIRMED", rule_version: "calendar-lunar@v3.2", place: "昌平州", ref_id: "OBS-001", evidence: ev({ evidence_id: "EVD-130", source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", version_id: "SV-005", layer_id: "LAY-041", original_text: "粟米每石价银七钱五分", locator_label: "sheet「崇祯十年粮价」C12", locator: loc("SV-005", { sheet: "崇祯十年粮价", row: 12, column: 3, cell: "C12" }), independence_cluster: "CLU-2" }) },
];

export const graphPayload: GraphPayload = {
  scope: "event:EVT-001",
  nodes: [
    { node_id: "ENT-001", kind: "ENTITY", label: "周延儒", entity_type: "PERSON" },
    { node_id: "ENT-002", kind: "ENTITY", label: "京营", entity_type: "ORGANIZATION" },
    { node_id: "ENT-003", kind: "ENTITY", label: "大安口", entity_type: "PLACE" },
    { node_id: "EVT-001", kind: "EVENT", label: "己巳之变" },
    { node_id: "SRC-001", kind: "SOURCE", label: "《崇祯长编》" },
    { node_id: "SRC-004", kind: "SOURCE", label: "《昌平州志》档册" },
  ],
  edges: [
    { edge_id: "E-1", from: "ENT-001", to: "EVT-001", relation: "PARTICIPATED_IN", derived: true, confidence: 0.62, evidence: [ev({ evidence_id: "EVD-201", original_text: "督师周延儒驻通州的记载", locator_label: "《崇祯长编》p.312 b1/p1", locator: loc("SV-001", { page: 312, paragraph_id: "p1" }) })] },
    { edge_id: "E-2", from: "ENT-002", to: "EVT-001", relation: "DEFENDED", derived: true, confidence: 0.71, evidence: [ev({ evidence_id: "EVD-101", original_text: "京营兵三万列阵于外城之外", locator_label: "《崇祯长编》p.312 b1/p1 字12–33", locator: loc("SV-001", { page: 312, char_start: 12, char_end: 33 }) })] },
    { edge_id: "E-3", from: "ENT-003", to: "EVT-001", relation: "OCCURRED_AT", derived: true, confidence: 0.5, evidence: [ev({ evidence_id: "EVD-230", source_id: "SRC-002", source_title: "《国榷》", version_id: "SV-002", layer_id: "LAY-020", original_text: "建虏分道入大安口", locator_label: "《国榷》p.401 p2", locator: loc("SV-002", { page: 401, paragraph_id: "p2" }) })] },
    { edge_id: "E-4", from: "EVT-001", to: "SRC-004", relation: "DOCUMENTED_BY", derived: true, confidence: 0.7, evidence: [ev({ evidence_id: "EVD-104", source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", version_id: "SV-004", layer_id: "LAY-040", original_text: "招募官军月粮支给册，崇祯二年十二月，实发兵三万一千二百。", locator_label: "档册 sheet「兵额」D8", locator: loc("SV-004", { sheet: "兵额", row: 8, column: 4, cell: "D8" }), independence_cluster: "CLU-2" })] },
    // 少数意见也必须是可见的边（不许图谱“好看地”丢弃异见）
    { edge_id: "E-5", from: "ENT-002", to: "EVT-001", relation: "DISPUTED_STRENGTH", derived: true, confidence: 0.6, evidence: [ev({ evidence_id: "EVD-105", original_text: "兵科给事中上言：城守之兵实不满二万。", locator_label: "《崇祯长编》p.312 b2/p1", locator: loc("SV-001", { page: 312, block_id: "b2", paragraph_id: "p1" }), relation: "CONTRADICTS" })] },
  ],
  derived_at: "2026-10-04T03:20:00Z",
  rebuild_required: false,
};

/* ---------------------------------------------------------------- search --- */

export const searchHits: SearchHit[] = [
  { hit_id: "SH-1", kind: "CLAIM", ref_id: "CLM-001", title: "京营兵三万列阵于外城之外", snippet: "…虏骑薄都城，【京营兵三万】列阵于外城之外。", locator_label: "《崇祯长编》p.312 b1/p1 字12–33", version_id: "SV-001", locator: loc("SV-001", { page: 312, char_start: 12, char_end: 33 }), original_text: "京营兵三万列阵于外城之外" },
  { hit_id: "SH-2", kind: "SOURCE", ref_id: "SRC-001", title: "《崇祯长编》", snippet: "崇祯二年十一月己巳，虏骑薄都城……", locator_label: "写本扫描卷卅一 · 412 页", version_id: "SV-001", locator: loc("SV-001", { page: 312 }), original_text: "崇祯二年十一月己巳，虏骑薄都城" },
  { hit_id: "SH-3", kind: "ENTITY", ref_id: "ENT-001", title: "周延儒", snippet: "别名：周揆、延儒；mentions 3 处，独立簇 2。", locator_label: "《崇祯长编》p.312", version_id: "SV-001", locator: loc("SV-001", { page: 312 }), original_text: "督师周延儒驻通州的记载" },
  { hit_id: "SH-4", kind: "OBSERVATION", ref_id: "OBS-001", title: "grain_price = 七钱五分 银/石", snippet: "崇祯十年 · 昌平州 · 粟米每石价银七钱五分", locator_label: "sheet「崇祯十年粮价」C12", version_id: "SV-005", locator: loc("SV-005", { sheet: "崇祯十年粮价", row: 12, column: 3, cell: "C12" }), original_text: "粟米每石价银七钱五分" },
  { hit_id: "SH-5", kind: "VARIANT", ref_id: "VAR-001b", title: "异文/OCR：京营兵五万", snippet: "OCR 派生层与影像不一致 → OCR_ERROR_CANDIDATE。", locator_label: "《崇祯长编》OCR 层 p.312", version_id: "SV-001", locator: loc("SV-001", { page: 312, char_start: 12, char_end: 20 }), original_text: "京营兵五万" },
  { hit_id: "SH-6", kind: "EVENT", ref_id: "EVT-001", title: "己巳之变", snippet: "崇祯二年十一月己巳，入塞军事行动直抵京师。", locator_label: "《崇祯长编》p.312", version_id: "SV-001", locator: loc("SV-001", { page: 312 }), original_text: "崇祯二年十一月己巳，虏骑薄都城" },
];

/* ------------------------------------------------------------------ jobs --- */

export const jobs: JobDetail[] = [
  {
    job_id: "JOB-1001", kind: "PIPELINE_NARRATIVE", status: "SUCCEEDED", source_version_id: "SV-001",
    created_at: "2026-10-03T06:00:00Z", started_at: "2026-10-03T06:00:02Z", finished_at: "2026-10-03T06:21:40Z",
    progress: 1, stage: "done", error: null, blocking_reason: null,
    events: [
      { seq: 1, at: "2026-10-03T06:00:04Z", stage: "INGEST", level: "INFO", message: "SHA256 记录，写入不可变 Vault。" },
      { seq: 2, at: "2026-10-03T06:04:11Z", stage: "OCR", level: "WARN", message: "「三万」识别为「五万」，已生成 OCR_ERROR_CANDIDATE。", model: "adapter:paddleocr" },
      { seq: 3, at: "2026-10-03T06:12:02Z", stage: "CLAIM_EXTRACTION", level: "INFO", message: "Tier1 置信度 0.44 → 升级 Tier2。", model: "qwen2.5:7b", escalation_reason: "confidence_below_threshold(0.5)" },
      { seq: 4, at: "2026-10-03T06:21:38Z", stage: "DONE", level: "INFO", message: "生成 5 claims / 3 entities / 1 event。" },
    ],
    artifacts: [
      { kind: "CLAIM", ref_id: "CLM-001", label: "京营兵三万列阵于外城之外" },
      { kind: "ENTITY", ref_id: "ENT-001", label: "周延儒" },
      { kind: "EVENT", ref_id: "EVT-001", label: "己巳之变" },
    ],
    usage: { input_tokens: 184_320, output_tokens: 22_100, cost_usd: 0, provider: "ollama", model: "qwen2.5:7b" },
  },
  {
    job_id: "JOB-1002", kind: "PIPELINE_STRUCTURED", status: "RUNNING", source_version_id: "SV-005",
    created_at: "2026-10-05T01:44:00Z", started_at: "2026-10-05T01:44:03Z", finished_at: null,
    progress: 0.62, stage: "TABLE_SEMANTIC_MAPPING", error: null, blocking_reason: null,
    events: [{ seq: 1, at: "2026-10-05T01:50:00Z", stage: "TABLE_SEMANTIC_MAPPING", level: "INFO", message: "合并单元格展开；9 行单位未解析。" }],
    artifacts: [{ kind: "OBSERVATION", ref_id: "OBS-001", label: "grain_price 七钱五分" }],
    usage: { input_tokens: 40_100, output_tokens: 3_200, cost_usd: 0, provider: "ollama", model: "qwen2.5:7b" },
  },
  {
    job_id: "JOB-1003", kind: "PIPELINE_NARRATIVE", status: "BLOCKED_PRIVACY_POLICY", source_version_id: "SV-001",
    created_at: "2026-10-04T09:12:00Z", started_at: "2026-10-04T09:12:01Z", finished_at: "2026-10-04T09:12:09Z",
    progress: 0.1, stage: "CLOUD_OCR_ATTEMPT", error: null,
    blocking_reason: "SourceVersion 为 LOCAL_ONLY，云端 OCR 被硬限制拒绝；本地无可用视觉模型。系统未静默降级到云端。",
    events: [{ seq: 1, at: "2026-10-04T09:12:08Z", stage: "MODEL_ROUTING", level: "ERROR", message: "BLOCKED_PRIVACY_POLICY：无本地合格模型，任务停止而非云端 fallback。" }],
    artifacts: [],
    usage: { input_tokens: 0, output_tokens: 0, cost_usd: 0, provider: "—", model: "—" },
  },
  {
    job_id: "JOB-1004", kind: "PIPELINE_NARRATIVE", status: "DEGRADED", source_version_id: "SV-003",
    created_at: "2026-10-04T12:00:00Z", started_at: "2026-10-04T12:00:02Z", finished_at: "2026-10-04T12:31:00Z",
    progress: 1, stage: "done", error: null, blocking_reason: null,
    events: [{ seq: 1, at: "2026-10-04T12:30:55Z", stage: "FIXITY", level: "ERROR", message: "Vault 内文件 SHA256 与记录不一致：派生结果保留，但标记 DEGRADED，需人工确认。" }],
    artifacts: [{ kind: "CLAIM", ref_id: "CLM-005", label: "传教士所称守军约三万" }],
    usage: { input_tokens: 90_000, output_tokens: 8_000, cost_usd: 0.04, provider: "openai_compatible", model: "gpt-4o-mini" },
  },
  {
    job_id: "JOB-1005", kind: "GRAPH_REBUILD", status: "FAILED", source_version_id: null,
    created_at: "2026-10-05T00:10:00Z", started_at: "2026-10-05T00:10:01Z", finished_at: "2026-10-05T00:10:40Z",
    progress: 0.3, stage: "EDGE_BUILD", error: "sqlite WAL 中断：可移动磁盘 E:/ 拔出。", blocking_reason: "DRIVE_MISSING",
    events: [{ seq: 1, at: "2026-10-05T00:10:39Z", stage: "EDGE_BUILD", level: "ERROR", message: "写入失败，旧图保持有效（未删除唯一副本）。" }],
    artifacts: [], usage: { input_tokens: 0, output_tokens: 0, cost_usd: 0, provider: "—", model: "—" },
  },
];

/* ----------------------------------------------------------------- audit --- */

export const auditTrail: AuditEntry[] = [
  { entry_id: "AUE-1", at: "2026-10-04T03:12:00Z", actor: "system", action: "RECOMPUTE", object_ref: "fact_candidate:FC-001", object_label: "崇祯二年冬京师守军约三万", before: "PROBABLE 0.62", after: "DISPUTED 0.51", reason: "新增独立簇 CLU-2 证据，同时出现反证。", evidence_refs: [ev({ evidence_id: "EVD-104", source_id: "SRC-004", source_title: "《昌平州志·赋役》档册", version_id: "SV-004", layer_id: "LAY-040", original_text: "实发兵三万一千二百", locator_label: "档册 sheet「兵额」D8", locator: loc("SV-004", { sheet: "兵额", row: 8, column: 4, cell: "D8" }), independence_cluster: "CLU-2" })] },
  { entry_id: "AUE-2", at: "2026-10-03T08:05:00Z", actor: "user", action: "ENTITY_SPLIT", object_ref: "entity:ENT-001", object_label: "周延儒", before: "含万历同名进士 mentions", after: "拆出 ENT-102", reason: "同名不同人；官职时间不匹配。", evidence_refs: [ev({ evidence_id: "EVD-202", source_id: "SRC-002", source_title: "《国榷》", version_id: "SV-002", layer_id: "LAY-020", original_text: "周揆督诸军援京师", locator_label: "《国榷》p.402 p1", locator: loc("SV-002", { page: 402, paragraph_id: "p1" }) })] },
  { entry_id: "AUE-3", at: "2026-10-04T05:00:00Z", actor: "user", action: "ADJUDICATE", object_ref: "conflict:CFL-002", object_label: "入塞兵力号十万", before: "OPEN", after: "KEEP_DISPUTED", reason: "「号」为自称兵力。", evidence_refs: [] },
  { entry_id: "AUE-4", at: "2026-10-02T19:31:00Z", actor: "system", action: "MODEL_ESCALATION", object_ref: "job:JOB-1001", object_label: "narrative pipeline", before: "tier1 qwen2.5:3b conf=0.44", after: "tier2 qwen2.5:7b conf=0.74", reason: "confidence_below_threshold(0.5)，同隐私级别 escalation。", evidence_refs: [] },
  { entry_id: "AUE-5", at: "2026-10-04T09:12:09Z", actor: "system", action: "PRIVACY_BLOCK", object_ref: "job:JOB-1003", object_label: "云端 OCR 尝试", before: null, after: "BLOCKED_PRIVACY_POLICY", reason: "SourceVersion privacy_class=LOCAL_ONLY。", evidence_refs: [] },
];

export const derivedStatus: DerivedStatus[] = [
  { kind: "graph", built_at: "2026-10-04T03:20:00Z", upstream_version: "sv-index@118", stale: false, record_count: 1_244 },
  { kind: "fts_index", built_at: "2026-10-04T03:21:00Z", upstream_version: "sv-index@118", stale: false, record_count: 8_900 },
  { kind: "coverage", built_at: "2026-10-02T01:00:00Z", upstream_version: "sv-index@116", stale: true, record_count: 132 },
  { kind: "fact_candidates", built_at: "2026-10-04T03:12:00Z", upstream_version: "aggregator@v2.1", stale: false, record_count: 41 },
];

export const health: HealthResponse = { status: "ok", app_version: "0.2.0", schema_version: "rc0.17" };

