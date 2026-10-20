/**
 * Frontend mirror of the locked backend contracts.
 * Source of truth: backend/hcis/core/enums.py (HARD LOCK), backend/hcis/domain/models.py,
 * backend/hcis/api/contracts.py, and the RC0 API contract in the orchestrator brief.
 * Enum member spellings here are copied verbatim — never rename them in the UI layer.
 */

export type FactStatus =
  | "VERIFIED" | "PROBABLE" | "DISPUTED" | "POSSIBLE" | "UNSUPPORTED" | "UNKNOWN";

export type ClaimEpistemicStatus =
  | "ASSERTED" | "REPORTED" | "RUMORED" | "INFERRED" | "DENIED" | "UNCERTAIN";

export type MissingnessStatus =
  | "ABSENT" | "UNKNOWN" | "NOT_RECORDED" | "LOST_SOURCE" | "UNOBSERVABLE" | "PARTIALLY_OBSERVED";

export type JobStatus =
  | "QUEUED" | "RUNNING" | "SUCCEEDED" | "FAILED" | "CANCELLED" | "DEGRADED"
  | "BLOCKED_EXTERNAL" | "BLOCKED_PRIVACY_POLICY" | "BLOCKED_BUDGET_POLICY";

export type SourceRelationType =
  | "CITES" | "COPIES" | "DERIVES_FROM" | "TRANSLATES" | "EDITS" | "ABRIDGES" | "REPRINTS"
  | "POSSIBLY_DEPENDS_ON";

export type ObservationType = "DIRECT" | "PROXY" | "ADMINISTRATIVE" | "ESTIMATE";

export type PrivacyClass = "LOCAL_ONLY" | "LOCAL_PREFERRED" | "CLOUD_ALLOWED";

export type RoutingMode = "FIXED" | "PREFERRED_WITH_FALLBACK" | "AUTO";

export type AcquisitionMode =
  | "AUTO_DOWNLOAD" | "METADATA_AND_LINK" | "DISCOVERY_ONLY" | "BLOCKED_RIGHTS" | "BLOCKED_AUTH";

export type AuthenticityStatus =
  | "AUTHENTIC" | "PROBABLY_AUTHENTIC" | "DISPUTED" | "FORGERY_SUSPECTED" | "UNKNOWN";

export type GenealogyStatus = "VERIFIED" | "PROBABLE" | "POSSIBLE" | "DISPUTED" | "UNKNOWN";

export type ModelHealth =
  | "READY" | "DEGRADED" | "UNAVAILABLE" | "AUTH_ERROR" | "RATE_LIMITED" | "CAPABILITY_MISMATCH";

export type StorageState =
  | "OK" | "NOT_INITIALIZED" | "STORAGE_UNAVAILABLE" | "DEGRADED" | "MAINTENANCE";

export const STORAGE_UNAVAILABLE_ACTIONS = [
  "RETRY", "LOCATE_EXISTING_WORKSPACE", "CHOOSE_NEW_LOCATION", "RESTORE_BACKUP",
] as const;
export type StorageAction = (typeof STORAGE_UNAVAILABLE_ACTIONS)[number];

export interface HealthResponse {
  status: string;
  app_version: string;
  schema_version: string;
}

export interface ErrorResponse {
  code: string;
  message: string;
  details?: Record<string, unknown> | null;
}

/** Thrown by the API layer; carries the backend `ErrorResponse.code` so pages can branch on it. */
export class ApiError extends Error {
  code: string;
  httpStatus: number;
  details?: Record<string, unknown> | null;
  constructor(code: string, message: string, httpStatus = 0, details?: Record<string, unknown> | null) {
    super(message);
    this.code = code;
    this.httpStatus = httpStatus;
    this.details = details;
  }
}

/* ---------- storage ---------- */

export interface StorageStatus {
  state: StorageState;
  workspace_id: string | null;
  workspace_root: string | null;
  components: Record<string, ComponentStatus>;
  sizes: Record<string, number>;
  free_bytes: number | null;
  problems: Problem[];
  warnings: Warning[];
  allowed_actions: string[];
  maintenance_paused: boolean;
}

export interface ComponentStatus {
  path: string | null;
  present: boolean;
  writable: boolean;
  kind?: "SQLITE_LOCAL" | "REMOVABLE_LOCAL" | "NETWORK_SHARE";
  wal_enabled?: boolean;
}
export interface Problem { code: string; message: string; component?: string; }
export interface Warning { code: string; message: string; component?: string; }

export interface BackupRecord {
  backup_id: string;
  path: string;
  created_at: string;
  app_version: string;
  schema_version: string;
  workspace_id: string;
  checksum: string;
  size_bytes: number;
}

/* ---------- sources ---------- */

export interface Source {
  source_id: string;
  canonical_title: string;
  source_type: string | null;
  language: string | null;
  version_count: number;
  latest_version_id: string | null;
  privacy_class: PrivacyClass;
  created_at: string;
}

export interface SourceCriticism {
  source_version_id: string;
  authenticity_status: AuthenticityStatus;
  independence_status: GenealogyStatus;
  contemporaneity: string | null;
  directness: string | null;
  known_biases: string[];
  transmission_notes: string | null;
  survival_bias_notes: string | null;
  confidence: number;
}

export interface SourceVersion {
  version_id: string;
  source_id: string;
  filename: string;
  edition: string | null;
  sha256: string;
  mime_type: string | null;
  privacy_class: PrivacyClass;
  page_count: number;
  criticism: SourceCriticism;
}

/** Epistemic locus. Either text coords (page/block/para/char) or dataset coords (sheet/row/col/cell). */
export interface Locus {
  source_version_id: string;
  page?: number | null;
  block_id?: string | null;
  paragraph_id?: string | null;
  char_start?: number | null;
  char_end?: number | null;
  sheet?: string | null;
  row?: number | null;
  column?: number | null;
  cell?: string | null;
  locator_json?: Record<string, unknown>;
}

export interface TextLayer {
  layer_id: string;
  layer_type: "ORIGINAL" | "OCR" | "NORMALIZED" | "TRANSLATION";
  language: string;
  script: string | null;
  content: string;
  parent_layer_id: string | null;
  generated_by: string | null;
  model_version: string | null;
  confidence: number | null;
  is_derived: boolean;
  derivation_note?: string | null;
}

export interface Segment {
  segment_id: string;
  source_location_id: string;
  layer_id: string;
  text: string;
  locus: Locus;
}

export interface ReaderPage {
  version: SourceVersion;
  sha256: string;
  edition: string | null;
  privacy_class: PrivacyClass;
  criticism: SourceCriticism;
  page_image_url: string | null;
  layers: TextLayer[];
  segments: Segment[];
  variants: TextualVariant[];
  claims: ClaimSummary[];
}

export interface FixityRecord {
  version_id: string;
  recorded_sha256: string;
  computed_sha256: string;
  state: "MATCH" | "MISMATCH" | "MISSING_FILE" | "NOT_CHECKED";
  checked_at: string | null;
  immutable_path: string;
}

/* ---------- knowledge objects ---------- */

export interface EvidenceRef {
  evidence_id: string;
  source_id: string;
  source_title: string;
  version_id: string;
  edition?: string | null;
  locator: Locus;
  locator_label: string;
  /** RAW ORIGINAL text. Always rendered first, verbatim. */
  original_text: string;
  original_language: string;
  /** Derived layers, rendered second and labelled as derived. */
  derived_text?: string | null;
  derived_layer_type?: TextLayer["layer_type"] | null;
  layer_id: string;
  relation: "SUPPORTS" | "CONTRADICTS" | "CONTEXT" | "QUOTED" | "COUNTEREVIDENCE";
  independence_cluster: string;
  confidence: number;
  extracted_by?: string | null;
  rule_version?: string | null;
}

export interface ClaimSummary {
  claim_id: string;
  text: string;
  epistemic_status: ClaimEpistemicStatus;
  subject_ref: string | null;
  predicate: string | null;
  confidence: number;
  locator_label: string;
  source_title: string;
  version_id: string;
}

export interface Claim {
  claim_id: string;
  text: string;
  epistemic_status: ClaimEpistemicStatus;
  subject_ref: string | null;
  subject_label: string | null;
  predicate: string | null;
  object_json: Record<string, unknown>;
  confidence: number;
  extraction_run_id: string | null;
  source_location_id: string;
  locator: Locus;
  locator_label: string;
  /** 原文引文 — the exact original snippet. */
  quote: string;
  original_language: string;
  source_id: string;
  source_title: string;
  version_id: string;
  edition: string | null;
  privacy_class?: PrivacyClass;
  criticism: SourceCriticism;
  supporting: EvidenceRef[];
  contradicting: EvidenceRef[];
  related_fact_candidates: FactCandidateSummary[];
  conflicts: { conflict_id: string; topic_key: string; status: string }[];
  variants: TextualVariant[];
  provenance: Provenance;
}

export interface Provenance {
  provider: string | null;
  model_name: string | null;
  model_version: string | null;
  prompt_version: string | null;
  rule_version: string | null;
  extraction_run_id: string | null;
  /** null when the producing run row carries no completion timestamp */
  created_at: string | null;
  derived: boolean;
}

export interface FactCandidateSummary {
  fact_candidate_id: string;
  statement: string;
  status: FactStatus;
  confidence: number;
  independent_cluster_count: number;
  raw_source_count: number;
}

export interface FactCandidate {
  fact_candidate_id: string;
  statement: string;
  status: FactStatus;
  confidence: number;
  method_version: string | null;
  last_recalculated_at: string | null;
  supporting_evidence: EvidenceRef[];
  contradicting_evidence: EvidenceRef[];
  independent_clusters: IndependentCluster[];
  raw_source_count: number;
  missingness: MissingnessStatus | null;
  counterevidence_refs: EvidenceRef[];
  falsification_notes: string[];
  alternative_explanations: { id: string; note: string }[];
  claims: ClaimSummary[];
  provenance: Provenance;
}

export interface IndependentCluster {
  cluster_id: string;
  label: string;
  members: { source_id: string; source_title: string; relation: SourceRelationType | null; status: GenealogyStatus }[];
}

/** One row of GET /api/entities — flat, with both counts the list screen must show. */
export interface EntityListRow {
  entity_id: string;
  entity_type: string;
  canonical_label: string;
  status: string;
  confidence: number;
  canonical_entity_id: string | null;
  mentions: number;
  claims: number;
  source_count_raw: number;
  source_count_independent: number;
}

export interface EntityDetail {
  entity: {
    entity_id: string;
    entity_type: string;
    canonical_label: string;
    status: string;
    confidence: number;
    valid_time_start: string | null;
    valid_time_end: string | null;
    canonical_entity_id: string | null;
  };
  aliases: { alias_id: string; label: string; alias_type: string | null }[];
  mentions: { mention_id: string; surface: string; confidence: number; locator: Locus; locator_label: string; evidence: EvidenceRef }[];
  unresolved_candidates: { candidate_id: string; surface: string; reason: string; confidence: number }[];
  timeline: TimelineItem[];
  events: EventSummary[];
  claims: ClaimSummary[];
  evidence: EvidenceRef[];
  source_count_raw: number;
  source_count_independent: number;
  independent_clusters: IndependentCluster[];
  merge_split_audit: MergeSplitAuditEntry[];
  /** which ExtractionRun produced this entity — absent when the DB cannot say */
  provenance?: (Provenance & { note?: string | null }) | null;
}

export interface MergeSplitAuditEntry {
  audit_id: string;
  action: "MERGE" | "SPLIT" | "RELINK";
  at: string;
  by: string;
  reason: string;
  source_entity_ids: string[];
  target_entity_id: string;
  evidence_refs: EvidenceRef[];
}

export interface EventSummary {
  event_id: string;
  label: string;
  event_type: string | null;
  time_start: string | null;
  time_end: string | null;
  status: string;
}

export interface EventDetail {
  event: EventSummary & { description: string | null; provenance: Provenance };
  time_range: HistoricalDateView[];
  places: { place_id: string; label: string; unresolved: boolean; evidence?: EvidenceRef }[];
  actors: { entity_id: string; label: string; role: string; confidence: number }[];
  claims: ClaimSummary[];
  supporting_evidence: EvidenceRef[];
  contradicting_evidence: EvidenceRef[];
  unresolved_issues: { code: string; message: string; missingness?: MissingnessStatus }[];
  conflicts: ConflictSummary[];
  variants: TextualVariant[];
}

export interface HistoricalDateView {
  date_id: string | null;
  original_expression: string;
  calendar_system: string | null;
  reign_title: string | null;
  reign_year: number | null;
  normalized_start: string | null;
  normalized_end: string | null;
  conversion_rule_id: string | null;
  rule_version: string | null;
  confidence: number;
  status: "CONFIRMED" | "INFERRED" | "DISPUTED" | "UNKNOWN";
  uncertainty_note: string | null;
  locus: Locus | null;
  evidence?: EvidenceRef;
}

export interface HistoricalQuantityView {
  quantity_id: string | null;
  original_value: string;
  original_unit: string;
  quantity_type: string | null;
  normalized_range: string | null;
  normalized_unit: string | null;
  conversion_rule_id: string | null;
  rule_version: string | null;
  uncertainty_note: string | null;
  status: "CONFIRMED" | "INFERRED" | "DISPUTED" | "UNKNOWN";
  evidence?: EvidenceRef;
}

export interface TextualVariant {
  variant_id: string;
  variant_group_id: string;
  variant_text: string;
  variant_type: "TEXTUAL_VARIANT" | "OCR_ERROR_CANDIDATE" | "EDITORIAL_CHANGE" | "UNKNOWN";
  confidence: number;
  locator: Locus;
  locator_label: string;
  source_title: string;
  version_id: string;
  edition: string | null;
}

export interface VariantGroup {
  group_id: string;
  locus_label: string;
  aligned_locus: string;
  witness_count: number;
  readings: (TextualVariant & { support_note: string })[];
  analysis: { classification: string; note: string; minority_kept: true };
}

export interface ConflictSummary {
  conflict_id: string;
  topic_key: string;
  status: FactStatus;
  member_count: number;
  sides: number;
  summary: string;
}

export interface ConflictDetail extends ConflictSummary {
  members: {
    ref_id: string;
    ref_kind: "CLAIM" | "OBSERVATION" | "FACT_CANDIDATE" | "DATE" | "QUANTITY";
    label: string;
    stance: "SUPPORTS" | "CONTRADICTS" | "NEITHER";
    evidence: EvidenceRef;
    independence_cluster: string;
    weight_note: string;
  }[];
  genealogy_note: string;
  minority_readings: { label: string; evidence: EvidenceRef; note: string }[];
  adjudications: Adjudication[];
  unresolved_missingness: MissingnessStatus | null;
}

export interface Adjudication {
  adjudication_id: string;
  object_ref: string;
  decision: string;
  rationale: string;
  adjudicated_at: string;
  evidence_refs?: EvidenceRef[];
  evidence_ref_ids?: string[];
}

export interface GenealogyNode {
  source_version_id: string;
  source_id: string;
  title: string;
  edition: string | null;
  sha256: string;
  authenticity: AuthenticityStatus;
}

export interface GenealogyGraph {
  scope: string;
  nodes: GenealogyNode[];
  edges: { relation_id: string; from: string; to: string; type: SourceRelationType; status: GenealogyStatus; confidence: number; evidence: EvidenceRef[] }[];
  clusters: IndependentCluster[];
}

/* ---------- timeline / graph / search ---------- */

export interface TimelineItem {
  item_id: string;
  kind: "EVENT" | "CLAIM" | "OBSERVATION";
  label: string;
  original_time: string;
  normalized_start: string | null;
  normalized_end: string | null;
  time_status: "CONFIRMED" | "INFERRED" | "DISPUTED" | "UNKNOWN";
  rule_version: string | null;
  place: string | null;
  ref_id: string;
  version_id?: string | null;
  /** absent when the record has no resolvable SourceLocation — the screen says so */
  evidence?: EvidenceRef;
}

export interface GraphNode {
  node_id: string;
  kind: "ENTITY" | "EVENT" | "PLACE" | "SOURCE";
  label: string;
  entity_type?: string | null;
}

export interface GraphEdge {
  edge_id: string;
  from: string;
  to: string;
  relation: string;
  derived: true;
  confidence: number;
  evidence: EvidenceRef[];
}

export interface GraphPayload {
  scope: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  derived_at: string | null;
  rebuild_required: boolean;
  neighborhood?: { center: string; nodes: GraphNode[]; edges: GraphEdge[] };
}

export interface SearchHit {
  hit_id: string;
  kind: "SOURCE" | "CLAIM" | "ENTITY" | "EVENT" | "OBSERVATION" | "VARIANT" | "FACT_CANDIDATE";
  ref_id: string;
  title: string;
  snippet: string;
  locator_label: string;
  version_id: string;
  locator: Locus;
  original_text: string;
}

/* ---------- jobs / pipelines ---------- */

export interface JobSummary {
  job_id: string;
  kind: string;
  status: JobStatus;
  source_version_id: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  progress: number;
  stage: string | null;
  error: string | null;
  blocking_reason: string | null;
}

export interface JobEvent {
  seq: number;
  at: string;
  stage: string;
  level: "INFO" | "WARN" | "ERROR";
  message: string;
  model?: string | null;
  escalation_reason?: string | null;
}

export interface JobDetail extends JobSummary {
  events: JobEvent[];
  artifacts: { kind: string; ref_id: string; label: string }[];
  usage: { input_tokens: number; output_tokens: number; cost_usd: number; provider: string; model: string };
}

/* ---------- datasets ---------- */

export interface DatasetPayload {
  source_version_id: string;
  sheets: { name: string; row_count: number; column_count: number }[];
  table_preview: { sheet: string; header: string[]; rows: (string | number | null)[][]; total_rows: number };
  inferred_mapping: {
    variable: string; observation_type: ObservationType; value_column: string | null;
    time_column: string | null; place_column: string | null; unit_column: string | null;
    confidence: number; status: "INFERRED" | "CONFIRMED" | "DISPUTED" | "UNKNOWN";
  }[];
  quality_report: { code: string; message: string; rows_affected: number }[];
  observation_count: number;
  unresolved: { time: number; place: number; unit: number };
}

export interface Observation {
  observation_id: string;
  variable: string;
  observation_type: ObservationType;
  original_value: string;
  original_unit: string | null;
  parsed_value: string | null;
  parsed_unit: string | null;
  /** the derived band the estimate came with: min/expected/max + its own unit */
  parsed_range?: { min?: number | null; expected?: number | null; max?: number | null;
                   unit?: string | null; is_derived_estimate?: boolean } | null;
  conversion_status?: string | null;
  conversion_rule_id?: string | null;
  definition: string | null;
  time: HistoricalDateView | null;
  place: string | null;
  place_unresolved: boolean;
  coverage: string | null;
  uncertainty_note: string | null;
  confidence: number;
  locator: Locus;
  sheet: string;
  cell_label: string;
  source_title: string;
  source_language?: string | null;
  version_id: string;
  unit_unresolved: boolean;
}

/* ---------- models ---------- */

export interface Provider {
  provider_id: string;
  name: string;
  provider_type: "OLLAMA" | "LOCAL_HTTP" | "OPENAI_COMPATIBLE" | "ANTHROPIC" | "CUSTOM";
  base_url: string | null;
  locality: "LOCAL" | "CLOUD";
  enabled: boolean;
  secret_status: { configured: boolean; source: "OS_KEYRING" | "ENV" | "MISSING"; hint: string | null };
  health: ModelHealth;
  latency_ms: number | null;
  model_count: number;
}

export interface ModelProfile {
  model_profile_id: string;
  provider_id: string;
  model_id: string;
  discovered: boolean;
  capabilities: string[];
  status: ModelHealth;
  context_length: number | null;
  cost_per_1k_input: number | null;
  cost_per_1k_output: number | null;
}

export interface RoutingRow {
  task_class: string;
  mode: RoutingMode;
  primary: string | null;
  fallback: string[];
  privacy: string;
  notes: string | null;
}

export interface RoutingPreview {
  task_class: string;
  chosen: string | null;
  blocked: boolean;
  block_reason: string | null;
  escalation_path: { tier: number; model: string; reason: string }[];
}

/** GET /api/models/secrets/status — where keys live. Values are never in this payload. */
export interface SecretRefRow {
  provider_id: string;
  scheme: string | null;
  ref: string | null;
}

export interface SecretsStatus {
  backend: string;
  scheme: string | null;
  persistent: boolean;
  providers_with_secrets: number;
  refs: SecretRefRow[];
  note: string;
}

/** External benchmark candidates (CBDB / WHG / CHGIS / Seshat / Wikidata). */
export interface ExternalCandidateRow {
  external_candidate_id: string;
  provider_id: string;
  kind: string;
  label: string | null;
  external_id: string | null;
  license: string | null;
  retrieved_at: string | null;
  hcis_ref: string | null;
  match_confidence: number;
  provenance: Record<string, unknown> | null;
  payload: Record<string, unknown> | null;
}

export interface ExternalCandidateSearch {
  status: string;
  kind: string;
  query: string;
  candidates_returned: Record<string, unknown>[];
  stored_this_call: number;
  providers_answered: string[];
  providers_blocked: string[];
  per_provider: Record<string, { status: string; reason: string | null; candidate_count: number | null }>;
  epistemic_status: string;
  is_hcis_verified_fact: boolean;
  may_be_used_as_truth: boolean;
}

export interface UsageRow {
  day: string;
  task_class: string;
  provider: string;
  model: string;
  locality: "LOCAL" | "CLOUD";
  calls: number;
  input_tokens: number;
  output_tokens: number;
  cost_usd: number;
  failures: number;
  fallbacks: number;
}

export interface BudgetPolicy {
  daily_limit_usd: number | null;
  monthly_limit_usd: number | null;
  cloud_allowed: boolean;
  block_on_limit: boolean;
  spent_today_usd: number;
  spent_month_usd: number;
}

export interface BenchmarkRun {
  run_id: string;
  component: string;
  at: string;
  cases: number;
  passed: number;
  failed: number;
  note: string;
}

/* ---------- acquisition ---------- */

export interface AcquisitionProvider {
  provider_id: string;
  name: string;
  institution: string;
  kind: "IIIF" | "OAI_PMH" | "DATASET_API" | "SPARQL" | "SCRAPED_CATALOG";
  access: "OPEN" | "LOGIN_REQUIRED" | "SUBSCRIPTION";
  health: "READY" | "DEGRADED" | "UNAVAILABLE";
  rate_note: string | null;
  discovery_only: boolean;
}

export interface AcquisitionCandidate {
  candidate_id: string;
  provider_id: string;
  provider_name: string;
  institution: string;
  repository: string | null;
  title: string;
  date_label: string | null;
  source_class: string | null;
  identifier: string;
  landing_url: string;
  rights: {
    rights_status: "CLEARED" | "RIGHTS_UNKNOWN" | "BLOCKED_RIGHTS" | "RESTRICTED";
    license: string | null;
    download_allowed: boolean;
    analysis_allowed: boolean;
    redistribution_allowed: boolean;
    attribution_required: boolean;
    policy_source: string | null;
    policy_checked_at: string | null;
  };
  acquisition_mode: AcquisitionMode;
  download_state: "NOT_STARTED" | "QUEUED" | "DOWNLOADING" | "IMPORTING" | "READY" | "DISCOVERY_ONLY" | "BLOCKED_RIGHTS" | "BLOCKED_AUTH" | "FAILED";
  why_recommended: { reason: string; weight: number }[];
  gap_ref: string | null;
  imported_source_id: string | null;
  search_origin: string | null;
}

export interface SourceGap {
  gap_id: string;
  object_ref: string;
  object_label: string;
  kind: "SINGLE_SOURCE" | "DISPUTED_IDENTITY" | "MISSING_OBSERVATION" | "NO_INDEPENDENT_SOURCE";
  what_is_missing: string;
  target_time: string | null;
  target_place: string | null;
  preferred_source_class: string | null;
  candidate_institutions: string[];
  query_plan: string[];
  searches_for: { confirming: number; contradicting: number; independent: number };
  status: "OPEN" | "SEARCHED" | "FILLED" | "ABANDONED";
}

/* ---------- research ---------- */

export interface ResearchQuestion {
  question_id: string;
  question: string;
  scope: Record<string, unknown>;
  status: string;
  hypothesis_count: number;
  run_count: number;
  created_at: string;
}

export interface Hypothesis {
  hypothesis_id: string;
  research_question_id: string;
  statement: string;
  status: string;
  supporting: EvidenceRef[];
  contradicting: EvidenceRef[];
  falsification_conditions: string[];
  independent_cluster_count: number;
  raw_source_count: number;
}

export interface CoverageCell {
  cell_id: string;
  dimensions: Record<string, string>;
  source_count_raw: number;
  source_count_independent: number;
  claim_count: number;
  observation_count: number;
  coverage_level: "RICH" | "THIN" | "SINGLE_SOURCE" | "NONE" | "UNKNOWN";
  evidence: EvidenceRef[];
}

export interface ResearchRun {
  run_id: string;
  research_question_id: string | null;
  query: string;
  source_snapshot_id: string | null;
  evidence_set_hash: string | null;
  routing_policy_version: string | null;
  created_at: string;
  result: { summary: string; claim_refs: string[]; evidence_count: number; unresolved: number };
}

export interface RunDiff {
  run_a: string;
  run_b: string;
  added: { ref_id: string; label: string }[];
  removed: { ref_id: string; label: string }[];
  changed: { ref_id: string; before: string; after: string }[];
  snapshot_note: string;
}

export interface GoldenCase {
  case_id: string;
  task_class: string;
  version: string;
  label: string;
  last_result: "PASS" | "FAIL" | "NOT_RUN";
}

export interface RegressionRun {
  run_id: string;
  component: string;
  from_version: string;
  to_version: string;
  at: string;
  passed: number;
  failed: number;
  regressions: { case_id: string; before: string; after: string }[];
}

export interface MemoryEntry {
  entry_id: string;
  level: string;
  label: string;
  content: string;
  pinned: boolean;
  derived: boolean;
  evidence?: EvidenceRef;
}

/* ---------- audit ---------- */

export interface AuditEntry {
  entry_id: string;
  at: string;
  actor: string;
  action: string;
  object_ref: string;
  object_label: string;
  before: string | null;
  after: string | null;
  reason: string | null;
  evidence_refs?: EvidenceRef[];
  /** ids only — the backend does not resolve them into full evidence objects */
  evidence_ref_ids?: string[];
}

export interface DerivedStatus {
  kind: string;
  built_at: string | null;
  upstream_version: string | null;
  /** null means the backend could not measure freshness for this layer. */
  stale: boolean | null;
  record_count: number;
  stale_basis?: string;
}
