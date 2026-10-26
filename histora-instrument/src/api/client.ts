/**
 * HCIS 真实后端客户端（Phase E §3）。
 *
 * 三条硬规则：
 * 1. 类型只描述**实测到的响应键**（来源：reports/phase_e_endpoint_shapes.json），
 *    不描述"希望有的键"。后端没给的字段一律不声明。
 * 2. 缺值就是 null / undefined，由 UI 显示"未记录 / 未计算 / 未接入"；
 *    本文件**不做任何默认值填充**（`x ?? 0`、`?? 0.82` 这类写法在这里是伪造）。
 * 3. 错误必须带后端的 code 词表（detail.code），UI 按原词显示，不翻译。
 */

import { fillPath, writeEndpoint, type WriteVerb } from "./writeEndpoints";

/** 默认同源。这个包既被 vite dev 服务，也被后端 / 桌面 exe 直接托管。
 *  过去写死 `http://127.0.0.1:8765`，后果是：只要页面不是从后端 CORS 白名单里的
 *  端口打开（比如走 4180 同源代理，或 exe 换了端口），每一个请求都被浏览器拦掉，
 *  而界面又会诚实地把失败渲染成"未接入 / 未记录"—— 于是全站走查照样全绿。
 *  要指到别的后端：构建期设 VITE_HCIS_API。 */
const BASE: string = (import.meta.env?.VITE_HCIS_API as string | undefined) ?? "";

export class ApiError extends Error {
  status: number;
  code: string;
  detail: Record<string, unknown>;
  constructor(status: number, code: string, detail: Record<string, unknown>, message: string) {
    super(message);
    this.status = status;
    this.code = code;
    this.detail = detail;
  }
}

export type Query = Record<string, string | number | boolean | null | undefined>;

/** BASE 为 ""（同源）时，相对路径要对着页面 origin 解析；
 *  非浏览器环境（脚本直接 import 本模块）退回本机默认后端。 */
const ORIGIN: string =
  typeof window !== "undefined" && window.location?.origin
    ? window.location.origin
    : "http://127.0.0.1:8765";

/** 把一次已完成的响应读成 JSON 或抛出具名 ApiError。读写共用同一套解析，
 *  免得两条路径对"非 JSON""无 code 的 4xx"给出不一致的说法。 */
async function readJsonResponse<T>(res: Response, path: string): Promise<T> {
  const text = await res.text();
  let data: unknown = null;
  try {
    data = text ? JSON.parse(text) : null;
  } catch {
    if (!res.ok) throw new ApiError(res.status, `HTTP_${res.status}`, { body: text.slice(0, 200) }, path);
    throw new ApiError(res.status, "NON_JSON_RESPONSE", { body: text.slice(0, 200) }, path);
  }
  if (!res.ok) {
    const detail = (data as { detail?: unknown })?.detail;
    if (detail && typeof detail === "object" && !Array.isArray(detail)) {
      const d = detail as Record<string, unknown>;
      throw new ApiError(res.status, String(d.code ?? `HTTP_${res.status}`), d, path);
    }
    throw new ApiError(res.status, `HTTP_${res.status}`, { detail }, path);
  }
  return data as T;
}

export async function getJson<T>(path: string, query?: Query): Promise<T> {
  const url = new URL(BASE + path, ORIGIN);
  for (const [k, v] of Object.entries(query ?? {})) {
    if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
  }
  let res: Response;
  try {
    res = await fetch(url.toString(), { headers: { accept: "application/json" } });
  } catch (e) {
    throw new ApiError(0, "BACKEND_UNREACHABLE", { url: url.toString() },
      `后端不可达：${(e as Error).message}`);
  }
  return readJsonResponse<T>(res, path);
}

/* ------------------------------------------------- 写传输（D1-3 PHASE 2 新增） */

/** 归属凭据的存放处：外壳在导航成功后写进 sessionStorage，**不经 HTTP 下发**，
 *  所以同机其他进程读不到它。取不到就是取不到——不猜、不回落、不静默降级成只读。 */
const OWNER_STORAGE_KEY = "histora.ownerNonce";
export const OWNER_HEADER = "x-histora-owner";

export function ownerCredential(): string | null {
  try {
    if (typeof sessionStorage === "undefined") return null;
    const value = sessionStorage.getItem(OWNER_STORAGE_KEY);
    return value && value.length > 0 ? value : null;
  } catch {
    return null;
  }
}

/** 界面在动手之前先问一句"这次写入有没有可能成功"。
 *  用来把不可用的动作**禁用并说明原因**，而不是留一个点了才报错的死按钮。 */
export function writeAvailability(): { available: boolean; reason: string | null } {
  if (typeof window === "undefined" || !ownerCredential()) {
    return {
      available: false,
      reason: "本次会话没有归属凭据（x-histora-owner）。写入受本机访问控制保护，"
        + "凭据只由桌面外壳注入；请从桌面应用重开本页面。",
    };
  }
  return { available: true, reason: null };
}

/** 发一次真实的状态变更请求。路径与动词必须命中 `writeEndpoints.ts` 的派生表，
 *  命中不了当场抛 —— 手抄路径正是设计文档 §8 点名的旧病，不许在这里复发。 */
export async function sendJson<T>(
  verb: WriteVerb,
  pathTemplate: string,
  options: { params?: Record<string, string | number>; body?: unknown; query?: Query } = {},
): Promise<T> {
  const endpoint = writeEndpoint(verb, pathTemplate);
  const path = fillPath(endpoint, options.params ?? {});
  const credential = ownerCredential();
  if (!credential) {
    throw new ApiError(0, "OWNER_CREDENTIAL_UNAVAILABLE", { verb, path: endpoint.path },
      writeAvailability().reason ?? "缺少归属凭据");
  }
  const url = new URL(BASE + path, ORIGIN);
  for (const [k, v] of Object.entries(options.query ?? {})) {
    if (v !== undefined && v !== null && v !== "") url.searchParams.set(k, String(v));
  }
  let res: Response;
  try {
    res = await fetch(url.toString(), {
      method: verb,
      headers: { accept: "application/json", "content-type": "application/json",
        [OWNER_HEADER]: credential },
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  } catch (e) {
    throw new ApiError(0, "BACKEND_UNREACHABLE", { url: url.toString(), verb },
      `后端不可达：${(e as Error).message}`);
  }
  return readJsonResponse<T>(res, `${verb} ${path}`);
}

/* ------------------------------------------------------------------ 类型 */

/** GET /api/gates（GAP-E9）——三类门禁严格分离。
 *  status 词表由后端给出（vocabulary），前端不新增状态词。 */
export interface GateRow {
  gate: string;
  status: string;
  group: string;
  source: string;
  scope: string;
  measured_at: string;
  applies_to_current_workspace: boolean;
  reason: string | null;
  detail: unknown;
}

/** GET /api/storage/identity（§3 / GAP-E27）——身份三方核验。
 *  verdict 词表封闭；consistent 在没量满时是 null，不是 false。 */
export interface IdentitySource {
  key: string;
  label: string;
  status: string;
  value: string | null;
  display: string;
  reason: string | null;
  evidence: Record<string, unknown>;
}

export interface StorageIdentity {
  measured: number;
  expected: number;
  consistent: boolean | null;
  verdict: string;
  missing: string[];
  distinct_values: string[];
  sources: IdentitySource[];
  runtime_resolution: {
    state: string;
    workspace_id: string | null;
    workspace_root: string | null;
    derived_from: string;
    counts_as_independent_source: boolean;
    note: string;
  } | null;
  independence_note: string;
  measured_at: string | null;
  ui_label: string;
  may_claim_agreement: boolean;
  storage_state: string;
  /** 解析根 vs marker 自己声明的根/组件路径（三方 id 相同也可能这里不一致） */
  root_agreement: {
    status: string;
    resolved_root: string | null;
    declared_root: string | null;
    disagreements: Array<Record<string, unknown>>;
    reason: string | null;
    counts_as_independent_source: boolean;
  };
}

export interface GatesPayload {
  workspace_id: string | null;
  measured_at: string;
  vocabulary: string[];
  scopes: string[];
  groups: { runtime: GateRow[]; research_corpus: GateRow[]; delivery: GateRow[] };
  counts: Record<string, Record<string, number>>;
  semantics: Record<string, string>;
  no_inheritance: string;
}

export interface StorageStatus {
  state: string;
  workspace_id: string | null;
  workspace_root: string | null;
  problems: string[];
  warnings: string[];
  first_run_complete: boolean;
  maintenance_paused: boolean;
  components: Record<string, string>;
  /** 真实响应里就有这两组字节数（/api/storage/status 实测） */
  sizes?: Record<string, number>;
  free_bytes?: Record<string, number>;
}

export interface ResearchQuestionRow {
  id: string;
  question: string;
  status: string;
  scope: { time?: unknown; place?: unknown; entities?: string[] } | null;
}

export interface HypothesisEvaluation {
  status: string;
  independent_support_clusters: number;
  independent_contradicting_clusters: number;
  confidence: number;
  evaluated_at: string;
}

/** 后端把三类 ref 都存成裸字符串数组，另在评估时塞进 last_evaluation（对象，不是数组） */
export interface HypothesisEvidence {
  supporting?: string[];
  contradicting?: string[];
  missing?: string[];
  alternative_hypotheses?: string[];
  last_evaluation?: HypothesisEvaluation;
  falsifications?: Array<Record<string, unknown>>;
}

export interface HypothesisRow {
  id: string;
  statement: string;
  status: string;
  evidence: HypothesisEvidence | null;
  /** 后端不校验这个字段的形状：早期客户端发的是字符串，会原样存回来。渲染前必须归一（见 RQWorkspace 的 conditionsOf）。 */
  falsification_conditions: string[] | string | null;
}

export interface ResearchQuestionDetail {
  question: string;
  status: string;
  scope_json: { time?: unknown; place?: unknown; entities?: string[] } | null;
  hypotheses: HypothesisRow[];
  coverage_summary: Record<string, number>;
  open_gaps: number;
  research_run_ids: string[];
}

export interface GraphNode {
  node_id: string;
  /** 裸行 id：知识路由只认它（node_id 可能带 "<类>:" 前缀，不许前端猜着剥） */
  ref_id: string | null;
  label: string | null;
  /** 关系型回退直接给 kind；NetworkX 投影由 id 前缀还原（G-G1 修复面） */
  kind: string;
  entity_type: string | null;
  evidence_refs: string[];
  status: string | null;
  attributes: Record<string, unknown>;
}

export interface GraphEdge {
  edge_id: string;
  from: string | null;
  to: string | null;
  source: string | null;
  target: string | null;
  relation: string;
  edge_type: string;
  derived: boolean;
  confidence: number;
  evidence: Array<Record<string, unknown> | { evidence_id: string }>;
  evidence_refs: unknown[];
}

export interface GraphPayload {
  scope: string;
  nodes: GraphNode[];
  edges: GraphEdge[];
  derived_at: string | null;
  rebuild_required: boolean;
  projection_engine: string;
  snapshot_status: string | null;
  truth_counts: Record<string, number> | null;
  node_count: number;
  edge_count: number;
  derived_only: true;
  note: string;
  /** 仅带 research_question_id 时存在 */
  scope_applied?: boolean;
  research_question_id?: string;
  hops?: number;
  hypothesis_count?: number;
  seed_count?: number;
  seeds_in_projection?: number;
  unresolved_refs?: string[];
  /** alternative_hypotheses 桶里解析到的真实假说行 id（不是"解析失败"） */
  alternative_hypothesis_refs?: string[];
  hypotheses_in_scope?: number;
  matched?: number;
  reason?: string | null;
  neighborhood?: { center: string; nodes: GraphNode[]; edges: GraphEdge[] };
}

export interface ClaimRow {
  claim_id: string;
  id: string;
  subject: string | null;
  predicate: string | null;
  epistemic_status: string;
  confidence: number;
  text: string;
  object: Record<string, unknown> | null;
  location_id: string | null;
  layer_id: string | null;
  source_version_id: string | null;
  source_title: string | null;
  locator_label: string;
  evidence: unknown | null;
}

export interface FactSummary {
  id: string;
  subject: string | null;
  predicate: string | null;
  status: string;
  confidence: number;
  method_version: string | null;
  raw_source_count: number | null;
  independent_cluster_count: number | null;
  hearsay_only: boolean | null;
}

export interface EvidenceRef {
  /** null 表示"这条记载目前没有对应 Evidence 行"，UI 不得画成可点进的活链接 */
  evidence_id: string | null;
  source_id: string | null;
  source_title: string | null;
  version_id: string | null;
  edition: string | null;
  /** 注意：不含 SourceLocation.id，也不含 bbox（GAP-E10） */
  locator: Record<string, unknown> | null;
  locator_label: string;
  original_text: string;
  original_language: string;
  layer_id: string;
  relation: string | null;
  /** 后端多数视图硬编码 "—"（G-EV1） */
  independence_cluster: string;
  confidence: number | null;
}

/** GET /api/evidence/{id} —— Phase E 补的 Level B 只读路径，键与后端实测一致 */
export interface EvidenceDetail {
  evidence: {
    id: string;
    evidence_type: string;
    confidence: number | null;
    claim_id: string | null;
    observation_id: string | null;
    fact_candidate_id: string | null;
    source_relation_id: string | null;
    created_at: string | null;
  };
  origin: {
    kind: "CLAIM" | "OBSERVATION" | string | null;
    id: string | null;
    source_location_id: string | null;
    unresolved_reason: string | null;
  };
  source: EvidenceRef | null;
  links: {
    claim_resolved: boolean;
    observation_resolved: boolean;
    fact_candidate_resolved: boolean;
    source_relation_resolved: boolean;
  };
  fact_candidate: {
    id: string;
    subject: string | null;
    predicate: string | null;
    status: string | null;
    confidence: number | null;
  } | null;
  source_relation: {
    id: string;
    relation_type: string;
    status: string | null;
    confidence: number | null;
    from_source_version_id: string;
    to_source_version_id: string;
  } | null;
  next_hops: {
    source_version: string | null;
    reader: string | null;
    location: string | null;
    fact_candidate: string | null;
    claim: string | null;
    observation: string | null;
  };
  source_id: string | null;
  banner: string;
}

export interface FactDetail extends FactSummary {
  fact_candidate_id: string;
  statement: string;
  last_recalculated_at: string | null;
  supporting_evidence: Array<EvidenceRef | null>;
  contradicting_evidence: Array<EvidenceRef | null>;
  counterevidence_refs: Array<EvidenceRef | null>;
  falsification_notes: string[];
  alternative_explanations: unknown[];
  claims: Array<Record<string, unknown>>;
  independent_clusters: Array<Record<string, unknown>>;
  missingness: string | null;
  conflict_groups: string[];
  provenance: Record<string, unknown>;
  banner: string;
}

export interface ClaimDetail {
  claim_id: string;
  text: string;
  epistemic_status: string;
  subject_ref: string | null;
  subject_label: string | null;
  predicate: string | null;
  object_json: Record<string, unknown>;
  confidence: number;
  source_location_id: string | null;
  locator: Record<string, unknown>;
  locator_label: string;
  quote: string | null;
  original_language: string | null;
  source_id: string | null;
  source_title: string | null;
  version_id: string | null;
  edition: string | null;
  privacy_class: string | null;
  criticism: Record<string, unknown>;
  supporting: Array<EvidenceRef | null>;
  contradicting: Array<EvidenceRef | null>;
  related_fact_candidates: FactSummary[];
  conflicts: Array<Record<string, unknown>>;
  variants: Array<Record<string, unknown>>;
  provenance: Record<string, unknown>;
  location: { id: string | null; page: number | null; block_id: string | null;
              char_start: number | null; char_end: number | null; quote: string | null } | null;
  layer_provenance: Record<string, unknown>;
  evidence: Array<{ id: string; type: string; confidence: number }>;
  hearsay_guard: { can_auto_verify: boolean; reason: string };
}

export interface EntityRow {
  entity_id: string;
  id: string;
  type: string;
  entity_type: string;
  label: string;
  canonical_label: string;
  status: string | null;
  confidence: number | null;
  canonical_entity_id: string | null;
  mentions: number;
  source_count_raw: number;
  source_count_independent: number;
  claims: number;
}

export interface TimelineItem {
  item_id: string;
  kind: string;
  label: string;
  ref_id: string | null;
  original_time: string | null;
  calendar_system: string | null;
  reign_title: string | null;
  reign_year: number | null;
  normalized_start: string | null;
  normalized_end: string | null;
  time_status: string;
  rule_version: string | null;
  confidence: number | null;
  year: number | null;
  year_end: number | null;
  place: string | null;
  places: string[];
  version_id: string | null;
  location_id: string | null;
  claim_count: number;
  /** 后端只在能解析出证据时才加这个键（形状陷阱，必须用 in 判断） */
  evidence?: EvidenceRef;
}

export interface CoverageCell {
  id: string;
  dimensions: { dimension?: string; bucket?: string; scope_key?: string;
                source_types?: string[]; evidence_families?: string[] };
  source_count_raw: number;
  source_count_independent: number;
  claim_count: number;
  observation_count: number;
  coverage_level: string;
}

export interface SourceRow {
  source_id: string;
  source_version_id: string;
  title: string | null;
  source_type: string | null;
  language: string | null;
  filename: string;
  sha256: string;
  privacy_class: string;
  edition: string | null;
  license: string | null;
  immutable_path: string;
  created_at: string | null;
  counts: { segments: number; claims: number; observations: number };
  authenticity_status: string;
  independence_status: string;
}

export interface ReaderPayload {
  version: { id: string; sha256: string; filename: string; edition: string | null;
             privacy_class: string; license: string | null; metadata: Record<string, unknown> };
  /** 只有本地路径或 null —— 没有 HTTP 字节出口（G-R1） */
  /** §5 之后只给同源字节出口 URL；本机绝对路径不再出现在响应里 */
  page_image: {
    kind: string;
    content_url: string;
    sha256: string;
    mime_type: string | null;
    privacy_class: string | null;
    page: number | null;
    note?: string;
  } | null;
  layers: Array<{ id: string; type: string; language: string | null; script: string | null;
                  parent_layer_id: string | null; generated_by: string | null;
                  model_version: string | null; confidence: number | null;
                  location_id: string; content: string | null }>;
  layer_types_available: string[];
  segments: Array<{ id: string; type: string | null; content: string | null;
                    location_id: string; layer_id: string | null; metadata: Record<string, unknown> }>;
  claims: Array<{ id: string; subject: string | null; predicate: string | null;
                  epistemic_status: string; confidence: number; location_id: string;
                  layer_id: string | null; object: Record<string, unknown> }>;
  variants: Array<{ id: string; group: string | null; text: string | null; type: string | null;
                    confidence: number; location_id: string | null }>;
  dates: Array<{ id: string; original: string; system: string | null; reign_title: string | null;
                 reign: string | null; reign_year: number | null; normalized: (string | null)[];
                 rule: string | null; confidence: number }>;
  quantities: Array<{ id: string; original_value: Record<string, unknown>; original_unit: string | null;
                      type: string | null; normalized: Record<string, unknown> | null;
                      normalized_unit: string | null; rule: string | null }>;
  criticism: Record<string, unknown>;
  genealogy: Record<string, unknown>;
  /** locations[].locator 是 locator_json，可能含 image_region.bbox / ocr_boxes */
  locations: Array<{ id: string; page: number | null; block_id: string | null;
                     char_start: number | null; char_end: number | null; sheet: string | null;
                     row: number | null; column: number | null; cell: string | null;
                     locator: Record<string, unknown> }>;
}

export interface JobRow {
  job_id: string;
  id?: string;
  kind: string;
  job_type?: string;
  status: string;
  source_version_id: string | null;
  stage: string | null;
  current_stage?: string | null;
  stages: Record<string, unknown>;
  progress: number | null;
  progress_basis: string | null;
  created_at: string | null;
  /** 后端无该列，恒 null（G-J1）；UI 必须显示"未记录" */
  started_at: string | null;
  finished_at: string | null;
  started_at_note?: string;
  error: string | null;
  error_detail: Record<string, unknown> | null;
  blocking_reason: string | null;
}

export interface DerivedStatus {
  stale: { stale_total: number; by_type: Record<string, number>;
           examples: Array<{ ref: string; type: string; reason: string }> };
  artifacts: number;
  derived_states: number;
  edges: number;
  layers: Array<{ kind: string; record_count: number; built_at: string | null;
                  upstream_version: string | null; stale: boolean | null; stale_basis: string }>;
}

export interface RoutingPolicy {
  task_class: string;
  mode: "FIXED" | "PREFERRED_WITH_FALLBACK" | "AUTO" | string;
  primary_model_profile_id: string | null;
  fallback_model_profile_ids: string[];
  privacy_requirement: string | null;
  policy_id: string;
  seeded_default?: boolean;
  notes?: string | null;
}

export interface ExternalCandidate {
  external_candidate_id: string;
  provider_id: string;
  kind: string;
  label: string | null;
  external_id: string | null;
  license: string | null;
  retrieved_at: string | null;
  hcis_ref: string | null;
  match_confidence: number | null;
  provenance: string | null;
  /** 几何只可能在这里，且带 MODERN_ONLY 警告（G-M1） */
  payload: Record<string, unknown>;
}

/* --------------------------------------------------------------- 端点封装 */

/** GET /api/coverage —— scope 不命中时不再回落全库（GAP-E8 已修） */
export interface CoveragePayload {
  cells: CoverageCell[];
  total: number;
  matched: number;
  scope_key: string;
  known_scopes: string[];
  fallback_applied: boolean;
  note: string | null;
  rule: string;
}

export interface CoverageCellEvidence {
  cell: {
    id: string;
    dimensions: Record<string, unknown>;
    source_count_raw: number | null;
    source_count_independent: number | null;
    claim_count: number | null;
    observation_count: number | null;
    coverage_level: string;
  };
  scope_key_used: string;
  why: {
    rule: string;
    independent_clusters: number | null;
    raw_versions: number | null;
    thresholds: Array<{ at_least: number; level: string }>;
    level: string;
  };
  claims: Array<Record<string, unknown>>;
  observations: Array<Record<string, unknown>>;
  evidence: Array<{
    evidence_id: string;
    evidence_type: string;
    claim_id: string | null;
    observation_id: string | null;
    confidence: number | null;
  }>;
  sources: Array<{ source_version_id: string }>;
  independence_clusters: Array<{ representative_version_id: string }>;
  evidence_families_present: string[];
  missing_families: string[];
  consistency: {
    recomputed: Record<string, unknown>;
    stored: Record<string, unknown>;
    drift: Record<string, unknown[]>;
    in_sync: boolean;
  };
  counts: { claims: number; observations: number; evidence: number; sources: number };
}

/* ------------------------------------------------------------------ 客户端 */

/** GET /api/libraries —— 键由 D1-3 PHASE 2 的实测形状派生
 *  （`preflight/reports/d1_3/D1_3_READ_SHAPES.json`），不是照着希望写的。 */
export interface LibraryRow {
  library_id: string;
  name: string;
  root_path: string;
  library_type: string;
  status: string;
  read_only: boolean;
  priority: number;
  created_at: string;
  last_verified_at: string;
  marker_schema_version: string;
  availability_reason: string | null;
}

export interface LibraryList {
  libraries: LibraryRow[];
  count: number;
  project_id: string | null;
  bindings: Record<string, LibraryRow[]>;
  allowed_roles: string[];
  allowed_statuses: string[];
}

export const api = {
  storageStatus: () => getJson<StorageStatus>("/api/storage/status"),
  /** 三类门禁清单：runtime / research_corpus / delivery，见 gates.py 的口径 */
  gates: () => getJson<GatesPayload>("/api/gates"),
  /** 工作区身份三方核验：读现有状态，不写任何东西 */
  storageIdentity: () => getJson<StorageIdentity>("/api/storage/identity"),
  systemModules: () => getJson<Record<string, unknown>>("/api/system/modules"),
  /** 真实构建版本：/health 是后端唯一直接吐 app/schema 的端点（无 /api 前缀） */
  versions: () => getJson<{ status: string; app_version: string; schema_version: string }>("/health"),

  /** 资料库注册表。注意后端**没有** GET /api/acquisition/jobs（实测 404），
   *  作业列表走 /api/jobs，单个采集作业才走 /api/acquisition/jobs/{id}。 */
  libraries: () => getJson<LibraryList>("/api/libraries"),
  libraryDetail: (id: string) =>
    getJson<{ library: LibraryRow; verification: Record<string, unknown> }>(
      `/api/libraries/${encodeURIComponent(id)}`),
  workspaceBackups: () =>
    getJson<{ backups: Record<string, unknown>[]; directory: string }>("/api/workspace/backups"),
  /** 单个采集作业与它已记录的目的地。响应键尚未实测，因此不声明具体字段：
   *  界面按"未记录"显示缺席的键，不猜形状。 */
  acquisitionJob: (id: string) =>
    getJson<Record<string, unknown>>(`/api/acquisition/jobs/${encodeURIComponent(id)}`),
  acquisitionJobTarget: (id: string) =>
    getJson<Record<string, unknown>>(`/api/acquisition/jobs/${encodeURIComponent(id)}/target`),

  researchQuestions: () => getJson<{ questions: ResearchQuestionRow[] }>("/api/research/questions"),
  researchQuestion: (id: string) =>
    getJson<ResearchQuestionDetail>(`/api/research/questions/${encodeURIComponent(id)}`),
  hypothesisEvidence: (id: string) =>
    getJson<Record<string, unknown>>(`/api/research/hypotheses/${encodeURIComponent(id)}/evidence`),

  graph: (q?: { scope?: string; node?: string; research_question_id?: string; hops?: number }) =>
    getJson<GraphPayload>("/api/graph", q),

  claims: (q?: { epistemic_status?: string; limit?: number }) =>
    getJson<{ claims: ClaimRow[]; banner: string }>("/api/claims", q),
  claim: (id: string) => getJson<ClaimDetail>(`/api/claims/${encodeURIComponent(id)}`),

  facts: (q?: { status?: string; limit?: number }) =>
    getJson<{ facts: FactSummary[] }>("/api/fact_candidates", q),
  fact: (id: string) => getJson<FactDetail>(`/api/fact_candidates/${encodeURIComponent(id)}`),

  evidence: (id: string) => getJson<EvidenceDetail>(`/api/evidence/${encodeURIComponent(id)}`),

  observationCell: (id: string) =>
    getJson<Record<string, unknown>>(`/api/datasets/observations/${encodeURIComponent(id)}/cell`),

  entities: (q?: { query?: string; entity_type?: string; limit?: number }) =>
    getJson<{ entities: EntityRow[]; total: number }>("/api/entities", q),
  entity: (id: string) => getJson<Record<string, unknown>>(`/api/entities/${encodeURIComponent(id)}`),
  entityCandidates: (id: string) =>
    getJson<Record<string, unknown>>(`/api/entities/${encodeURIComponent(id)}/candidates`),
  mergeProposals: () => getJson<Record<string, unknown>>("/api/entity-resolution/proposals"),

  events: (q?: { limit?: number }) => getJson<{ events: Array<Record<string, unknown>> }>("/api/events", q),
  event: (id: string) => getJson<Record<string, unknown>>(`/api/events/${encodeURIComponent(id)}`),

  timeline: (q?: { date_from?: number; date_to?: number; place?: string; limit?: number }) =>
    getJson<{ events: TimelineItem[]; total: number; unresolved_dropped: number; display_rule: string }>(
      "/api/timeline", q),

  coverage: (q?: { scope_key?: string }) =>
    getJson<CoveragePayload>("/api/coverage", q),
  /** §7 一格的逐证据出处：成员由后端同一套分桶函数算回，不是按计数猜 */
  coverageCellEvidence: (cellId: string) =>
    getJson<CoverageCellEvidence>(`/api/coverage/${encodeURIComponent(cellId)}/evidence`),
  certainty: (q?: { time_bucket?: string; place?: string; scope_key?: string }) =>
    getJson<Record<string, unknown>>("/api/coverage/certainty", q),
  gaps: (q?: { status?: string }) =>
    getJson<{ gaps: Array<Record<string, unknown>> }>("/api/gaps", q),

  conflicts: () => getJson<{ conflicts: Array<Record<string, unknown>> }>("/api/conflicts"),
  conflict: (id: string) => getJson<Record<string, unknown>>(`/api/conflicts/${encodeURIComponent(id)}`),
  variants: () => getJson<{ groups: Array<Record<string, unknown>> }>("/api/variants"),

  independenceClusters: () =>
    getJson<{ clusters: Array<Record<string, unknown>>; note: string }>("/api/independence/clusters"),
  genealogy: (scope: string) =>
    getJson<Record<string, unknown>>(`/api/genealogy/${encodeURIComponent(scope)}`),

  sources: (q?: { limit?: number }) => getJson<{ sources: SourceRow[]; count: number }>("/api/sources", q),
  source: (id: string) => getJson<Record<string, unknown>>(`/api/sources/${encodeURIComponent(id)}`),
  sourceVersion: (id: string) =>
    getJson<Record<string, unknown>>(`/api/sources/versions/${encodeURIComponent(id)}`),
  reader: (versionId: string, q?: { page?: number; layer_id?: string }) =>
    getJson<ReaderPayload>(`/api/sources/${encodeURIComponent(versionId)}/reader`, q),
  location: (id: string) => getJson<Record<string, unknown>>(`/api/sources/locations/${encodeURIComponent(id)}`),
  layerTrace: (id: string) =>
    getJson<Record<string, unknown>>(`/api/sources/layers/${encodeURIComponent(id)}/trace`),
  /** 双形状：正常 {outcome,…}，异常 {status:"STORAGE_UNAVAILABLE",reason} 且 HTTP 200 */
  fixity: (versionId: string) =>
    getJson<Record<string, unknown>>(`/api/sources/${encodeURIComponent(versionId)}/fixity`),

  jobs: (q?: { status?: string; limit?: number }) => getJson<{ jobs: JobRow[] }>("/api/jobs", q),
  job: (id: string) => getJson<Record<string, unknown>>(`/api/jobs/${encodeURIComponent(id)}`),

  runs: () => getJson<{ runs: Array<Record<string, unknown>> }>("/api/research/runs"),
  run: (id: string) => getJson<Record<string, unknown>>(`/api/research/runs/${encodeURIComponent(id)}`),
  goldenRuns: (q?: { component?: string }) =>
    getJson<{ runs: Array<Record<string, unknown>> }>("/api/golden/runs", q),
  goldenCases: () =>
    getJson<{ cases: Array<Record<string, unknown>>; task_classes: string[] }>("/api/golden/cases"),

  audit: (q?: { object_ref?: string; event_type?: string; limit?: number }) =>
    getJson<{ events: Array<Record<string, unknown>> }>("/api/audit", q),
  adjudications: (q?: { object_ref?: string }) =>
    getJson<{ adjudications: Array<Record<string, unknown>> }>("/api/adjudications", q),
  derivedStatus: () => getJson<DerivedStatus>("/api/derived/status"),
  dependencies: (ref: string) =>
    getJson<Record<string, unknown>>(`/api/dependencies/${encodeURIComponent(ref)}`),

  acquisitionProviders: () => getJson<Record<string, unknown>>("/api/acquisition/providers"),
  acquisitionCandidates: (q?: { provider_id?: string; mode?: string; limit?: number }) =>
    getJson<Record<string, unknown>>("/api/acquisition/candidates", q),
  acquisitionGaps: (q?: { status?: string; limit?: number }) =>
    getJson<Record<string, unknown>>("/api/acquisition/gaps", q),
  acquisitionLimits: () => getJson<Record<string, unknown>>("/api/acquisition/limits"),

  externalProviders: () => getJson<Record<string, unknown>>("/api/external/providers"),
  externalCandidates: (q?: { kind?: string; hcis_ref?: string; limit?: number }) =>
    getJson<{ count: number; items: ExternalCandidate[]; epistemic_status: string; note: string }>(
      "/api/external/candidates", q),

  routing: () =>
    getJson<{ policies: RoutingPolicy[]; task_classes: string[]; modes: string[] }>("/model-control/routing"),
  modelSummary: () => getJson<Record<string, unknown>>("/model-control/summary"),
  budget: () => getJson<Record<string, unknown>>("/model-control/budget"),
  usage: (q?: { scope?: string }) => getJson<Record<string, unknown>>("/model-control/usage", q),
  modelProviders: () => getJson<{ providers: Array<Record<string, unknown>> }>("/models/providers"),
  modelProfiles: (q?: { provider_id?: string; locality?: string }) =>
    getJson<{ models: Array<Record<string, unknown>> }>("/models/profiles", q),
  secretsStatus: () => getJson<Record<string, unknown>>("/models/secrets/status"),
};

/* ------------------------------------------------------------ 形状容错 */

/** 后端可能整个不给这个键（如 timeline.evidence）；用 in 判断，别用 ?? */
export function hasKey(obj: unknown, key: string): boolean {
  return !!obj && typeof obj === "object" && key in (obj as Record<string, unknown>);
}

/** 只用于"确实没有值"的显示，绝不返回编造的默认值 */
export function knownOr<T>(value: T | null | undefined, marker: "未记录" | "未计算" | "未接入" | "未知")
  : { kind: "value"; value: T } | { kind: "absent"; marker: typeof marker } {
  return value === null || value === undefined
    ? { kind: "absent", marker }
    : { kind: "value", value };
}

/** 一条真实版面框。space 说明它在哪个坐标空间里 —— 不知道空间就不能往像素上叠。 */
export interface RegionBox {
  box: [number, number, number, number];
  space: string;
  confidence: number | null;
  text: string | null;
  origin: "image_region" | "ocr_boxes";
}

const isBox4 = (v: unknown): v is [number, number, number, number] =>
  Array.isArray(v) && v.length === 4 && v.every((n) => typeof n === "number");

/** 版面框提取：真实 bbox 与 OCR 行框都算，一个都没有才返回 []。
 *  早期版本只认 locator.image_region.bbox，于是带 ocr_boxes 的定位被当成
 *  "精确区域未记录" —— 那是把**已有**的精度报没了，同样是假。 */
export function regionsOf(locator: Record<string, unknown> | undefined | null): RegionBox[] {
  if (!locator) return [];
  const out: RegionBox[] = [];
  const region = locator.image_region as { bbox?: unknown; coordinate_space?: string } | undefined;
  if (region && isBox4(region.bbox)) {
    out.push({ box: region.bbox, space: region.coordinate_space ?? "UNKNOWN",
               confidence: null, text: null, origin: "image_region" });
  }
  const boxes = locator.ocr_boxes as Array<Record<string, unknown>> | undefined;
  if (Array.isArray(boxes)) {
    for (const b of boxes) {
      if (b && isBox4(b.bbox)) {
        out.push({ box: b.bbox,
                   space: String(b.coordinate_space ?? locator.coordinate_space ?? "OCR_PAGE_PIXELS"),
                   confidence: typeof b.confidence === "number" ? b.confidence : null,
                   text: typeof b.text === "string" ? b.text : null,
                   origin: "ocr_boxes" });
      }
    }
  }
  return out;
}

/** 精度阶梯：只按记录里真有的东西判级。
 *  locator 自己声明的 granularity（如 PAGE_BLOCK）只说明"靠哪些字段锚定"，
 *  不是精度天花板 —— 有真坐标却报成 BLOCK，等于把已有的精度报没了。
 *  禁止的是"没有坐标却估一个框"。 */
export const LADDER = ["REAL_BBOX", "OCR_BOXES", "CHAR_RANGE", "BLOCK", "PAGE", "VERSION_ONLY"] as const;
export type Precision = (typeof LADDER)[number];

export function precisionOf(locator: Record<string, unknown> | undefined | null,
                            row: { char_start?: number | null; char_end?: number | null;
                                   block_id?: string | null; page?: number | null }): Precision {
  const regions = regionsOf(locator);
  if (regions.some((r) => r.origin === "image_region")) return "REAL_BBOX";
  if (regions.length) return "OCR_BOXES";
  if (row.char_start != null && row.char_end != null) return "CHAR_RANGE";
  if (row.block_id) return "BLOCK";
  if (row.page != null) return "PAGE";
  return "VERSION_ONLY";
}
