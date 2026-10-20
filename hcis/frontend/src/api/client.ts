/**
 * HCIS API layer.
 *
 * Two modes, chosen at build time by env var:
 *  - default: same-origin requests, proxied by Vite to the FastAPI backend
 *    (http://127.0.0.1:8765). Set VITE_HCIS_API_BASE to override for the packaged
 *    Tauri shell where the frontend is not served by the backend.
 *  - VITE_HCIS_MOCK=1: serve bundled fixtures from src/api/fixtures*.ts.
 *    Mock mode is a UI development aid ONLY. It is loud about it: `IS_MOCK` is
 *    rendered as a banner in the app so no fixture screen can be mistaken for
 *    real extraction results.
 */

import { ApiError } from "../types";
import type {
  AcquisitionCandidate, AcquisitionProvider, Adjudication, AuditEntry, BackupRecord, BenchmarkRun,
  BudgetPolicy, Claim, ClaimSummary, ConflictDetail, ConflictSummary, CoverageCell, DatasetPayload,
  DerivedStatus, EntityDetail, EntityListRow, EventDetail, EventSummary, ExternalCandidateRow, ExternalCandidateSearch, FactCandidate, FactCandidateSummary,
  FixityRecord, GenealogyGraph, GoldenCase, GraphPayload, HealthResponse, JobDetail, JobSummary,
  Locus, MemoryEntry, ModelProfile, Observation, Provider, ReaderPage, RegressionRun, ResearchQuestion,
  ResearchRun, RoutingPreview, RoutingRow, RunDiff, SecretsStatus, SearchHit, Source, SourceGap, SourceVersion,
  StorageStatus, TimelineItem, UsageRow, VariantGroup,
} from "../types";
import * as F from "./fixtures";
import * as O from "./fixturesOps";

export const IS_MOCK = import.meta.env.VITE_HCIS_MOCK === "1";
/**
 * In the Tauri shell the bundled dist/ is served from the app's own origin, so a
 * same-origin "/api" would 404. Detect that and point straight at the local
 * backend unless VITE_HCIS_API_BASE overrides it. In `npm run dev` we stay
 * same-origin and let the Vite proxy forward to 127.0.0.1:8765.
 */
const IS_TAURI = typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
export const API_BASE = (import.meta.env.VITE_HCIS_API_BASE
  ?? (IS_TAURI ? "http://127.0.0.1:8765" : "")).replace(/\/$/, "");
/** Mock-only knob so the storage screens can be exercised: ok | not_initialized | unavailable */
export const MOCK_STORAGE = import.meta.env.VITE_HCIS_MOCK_STORAGE ?? "ok";

/* ------------------------------------------------------------------ utils -- */

/**
 * The backend list envelope is not frozen, so accept every plausible shape:
 * a bare array, or {items|results|data|hits|observations|sources|jobs|…}.
 */
export function normalizeList<T>(payload: unknown): T[] {
  if (Array.isArray(payload)) return payload as T[];
  if (payload && typeof payload === "object") {
    const o = payload as Record<string, unknown>;
    for (const key of ["items", "results", "data", "hits", "records", "entries", "observations", "sources", "jobs", "claims", "events", "candidates", "backups", "layers", "segments", "variants"]) {
      if (Array.isArray(o[key])) return o[key] as T[];
    }
  }
  return [];
}

export function firstOf<T>(payload: unknown, key: string, fallback: T): T {
  const o = payload as Record<string, unknown> | null;
  return o && key in o ? (o[key] as T) : fallback;
}

const qs = (params: Record<string, string | number | boolean | null | undefined>) => {
  const usp = new URLSearchParams();
  Object.entries(params).forEach(([k, v]) => {
    if (v !== null && v !== undefined && v !== "") usp.set(k, String(v));
  });
  const s = usp.toString();
  return s ? `?${s}` : "";
};

/* ------------------------------------------------------------------ mock --- */

type Handler = (m: RegExpExecArray, body?: unknown, query?: Record<string, string>) => unknown;
const routes: [string, RegExp, Handler][] = [];
const on = (method: string, pattern: RegExp, h: Handler) => routes.push([method, pattern, h]);

const claimSummaryOf = (c: Claim): ClaimSummary => ({
  claim_id: c.claim_id, text: c.text, epistemic_status: c.epistemic_status, subject_ref: c.subject_ref,
  predicate: c.predicate, confidence: c.confidence, locator_label: c.locator_label,
  source_title: c.source_title, version_id: c.version_id,
});

/** Attach claims whose locus falls on the requested page, per spec "claims from current locus". */
function readerPage(versionId: string, page: number): ReaderPage {
  const pages = F.readerPages[versionId];
  if (!pages || pages.length === 0) throw new ApiError("NOT_FOUND", `无 reader 数据：${versionId}`, 404);
  // Fixture pages are keyed by their real page number, not by array index.
  const pageNumberOf = (p: ReaderPage) => p.segments[0]?.locus.page ?? 1;
  let idx = pages.findIndex((p) => pageNumberOf(p) === page);
  if (idx < 0) {
    // nearest available fixture page; the UI still shows the requested page number
    idx = pages.reduce((best, p, i) =>
      Math.abs(pageNumberOf(p) - page) < Math.abs(pageNumberOf(pages[best]) - page) ? i : best, 0);
  }
  const base = pages[idx];
  const shownPage = pageNumberOf(base);
  const claims = F.claims
    .filter((c) => c.version_id === versionId && (c.locator.page ?? shownPage) === shownPage)
    .map(claimSummaryOf);
  const variants = base.variants.length
    ? base.variants
    : F.variantGroups.flatMap((g) => g.readings.filter((r) => r.version_id === versionId));
  return { ...base, claims, variants };
}

function mockStorage(): StorageStatus {
  if (MOCK_STORAGE === "not_initialized") return F.storageNotInitialized;
  if (MOCK_STORAGE === "unavailable") return F.storageUnavailable;
  return F.storageOk;
}

on("GET", /^\/health$/, () => F.health);
on("GET", /^\/api\/storage\/status$/, () => mockStorage());
on("POST", /^\/api\/workspace\/initialize$/, (_m, b) => ({ ...F.storageOk, workspace_root: (b as { root?: string })?.root ?? null, state: "OK", workspace_id: "ws-fixture-newly-initialised" }));
on("POST", /^\/api\/workspace\/locate$/, (_m, b) => ({ ...F.storageOk, workspace_root: (b as { root?: string })?.root ?? null, state: "OK" }));
on("POST", /^\/api\/workspace\/component$/, (_m, b) => ({ ok: true, echo: b, note: "fixture：未实际搬迁" }));
on("POST", /^\/api\/workspace\/verify$/, () => ({ ok: true, checked: ["workspace.json", "database", "source_vault", "derived", "cache", "logs", "backups"], failures: [], integrity_check: "ok", workspace_id_match: true, checked_at: "2026-10-05T04:00:00Z" }));
on("POST", /^\/api\/workspace\/backup$/, () => ({ ok: true, backup_id: "BK-FIXTURE", path: "D:/历史知识库/hcis-workspace/backups/BK-FIXTURE.zip", checksum: "fixture:be0001…", size_bytes: 903_000_000 }));
on("POST", /^\/api\/workspace\/restore$/, (_m, b) => ({ ok: true, restored_from: (b as { backup_path?: string })?.backup_path ?? null, note: "fixture：未实际恢复" }));
on("GET", /^\/api\/workspace\/backups$/, () => F.backups);

on("GET", /^\/api\/sources$/, () => F.sources);
on("GET", /^\/api\/sources\/([^/]+)$/, (m) => {
  const s = F.sources.find((x) => x.source_id === m[1]);
  if (!s) throw new ApiError("NOT_FOUND", `source 不存在：${m[1]}`, 404);
  return { ...s, versions: Object.values(F.sourceVersions).filter((v) => v.source_id === s.source_id), recent_claims: F.claims.filter((c) => c.source_id === s.source_id).map(claimSummaryOf) };
});
on("POST", /^\/api\/sources\/import$/, (_m, b) => ({
  job_id: "JOB-NEW", source_id: "SRC-001",
  version_id: "SV-001", filename: String((b as { path?: string })?.path ?? "unknown").split(/[\\/]/).pop(),
  note: "fixture：模拟导入，未写入任何文件。",
}));
on("GET", /^\/api\/source_versions\/([^/]+)\/reader$/, (m, _b, q) => readerPage(m[1], Number(q?.page ?? 1)));
on("GET", /^\/api\/source_versions\/([^/]+)$/, (m) => {
  const v = F.sourceVersions[m[1]];
  if (!v) throw new ApiError("NOT_FOUND", `version 不存在：${m[1]}`, 404);
  return v;
});
on("POST", /^\/api\/sources\/([^/]+)\/privacy$/, (m, b) => ({ source_id: m[1], privacy_class: (b as { privacy_class?: string })?.privacy_class ?? "LOCAL_PREFERRED", applied_to_versions: Object.keys(F.sourceVersions).filter((k) => F.sourceVersions[k].source_id === m[1]) }));
on("GET", /^\/api\/sources\/([^/]+)\/fixity$/, (m) => {
  const vs = Object.keys(F.sourceVersions).filter((k) => F.sourceVersions[k].source_id === m[1]);
  return vs.map((v) => F.fixity[v] ?? { version_id: v, recorded_sha256: F.sourceVersions[v].sha256, computed_sha256: F.sourceVersions[v].sha256, state: "MATCH", checked_at: "2026-10-05T02:11:00Z", immutable_path: `D:/历史知识库/hcis-workspace/source vault/史料庫/${m[1]}/${v}` });
});
on("GET", /^\/api\/locations\/([^/]+)$/, (m) => {
  const l = F.locations[m[1]];
  if (!l) throw new ApiError("NOT_FOUND", `locus 不存在：${m[1]}`, 404);
  return { location_id: m[1], ...l, version: F.sourceVersions[l.version_id] };
});
on("GET", /^\/api\/layers\/([^/]+)\/trace$/, (m) => {
  const t = F.layerTraces[m[1]];
  if (!t) throw new ApiError("NO_TRACE", "该层无派生链（可能本身即原文层）", 404);
  return t;
});

on("POST", /^\/api\/pipeline\/narrative$/, (_m, b) => ({ job_id: "JOB-1001", kind: "PIPELINE_NARRATIVE", status: "QUEUED", source_version_id: (b as { source_version_id?: string })?.source_version_id ?? null }));
on("POST", /^\/api\/pipeline\/structured$/, (_m, b) => ({ job_id: "JOB-1002", kind: "PIPELINE_STRUCTURED", status: "QUEUED", source_version_id: (b as { source_version_id?: string })?.source_version_id ?? null }));
const jobSummaryOf = (j: JobDetail): JobSummary => ({
  job_id: j.job_id, kind: j.kind, status: j.status, source_version_id: j.source_version_id,
  created_at: j.created_at, started_at: j.started_at, finished_at: j.finished_at,
  progress: j.progress, stage: j.stage, error: j.error, blocking_reason: j.blocking_reason,
});
on("GET", /^\/api\/jobs$/, () => F.jobs.map(jobSummaryOf));
on("GET", /^\/api\/jobs\/([^/]+)$/, (m) => {
  const j = F.jobs.find((x) => x.job_id === m[1]);
  if (!j) throw new ApiError("NOT_FOUND", `job 不存在：${m[1]}`, 404);
  return j;
});
on("GET", /^\/api\/jobs\/([^/]+)\/events$/, (m) => F.jobs.find((x) => x.job_id === m[1])?.events ?? []);
on("POST", /^\/api\/jobs\/([^/]+)\/cancel$/, (m) => ({ job_id: m[1], status: "CANCELLED" }));
on("POST", /^\/api\/jobs\/([^/]+)\/retry$/, (m) => ({ job_id: m[1], retried_as: `${m[1]}-r2`, status: "QUEUED" }));

on("GET", /^\/api\/datasets\/([^/]+)$/, (m) => {
  const d = F.datasets[m[1]];
  if (d) return d;
  // 非表格来源：仍返回一个明确的结构，让 UI 显示「此版本不是表格」而不是空白
  return { source_version_id: m[1], sheets: [], table_preview: { sheet: "", header: [], rows: [], total_rows: 0 }, inferred_mapping: [], quality_report: [{ code: "NOT_TABULAR", message: "该 SourceVersion 非结构化表格。", rows_affected: 0 }], observation_count: 0, unresolved: { time: 0, place: 0, unit: 0 } } satisfies DatasetPayload;
});
on("GET", /^\/api\/datasets\/([^/]+)\/observations$/, (m) => F.observations.filter((o) => o.version_id === m[1] || m[1] === "SV-005" || m[1] === "SV-004"));

on("GET", /^\/api\/entities$/, (_m, _b, q) => {
  const query = (q?.query ?? "").toLowerCase();
  const type = q?.type;
  // fixture mode mirrors the real flat row shape (mock mode is a UI aid, not evidence)
  return F.entities
    .filter((e) => (!type || e.entity.entity_type === type) && (!query || e.entity.canonical_label.toLowerCase().includes(query) || e.aliases.some((a) => a.label.toLowerCase().includes(query))))
    .map((e) => ({ entity_id: e.entity.entity_id, entity_type: e.entity.entity_type,
                   canonical_label: e.entity.canonical_label, status: e.entity.status,
                   confidence: e.entity.confidence, canonical_entity_id: e.entity.canonical_entity_id ?? null,
                   mentions: e.mentions.length, claims: e.claims.length,
                   source_count_raw: e.source_count_raw,
                   source_count_independent: e.source_count_independent }));
});
on("GET", /^\/api\/entities\/([^/]+)$/, (m) => {
  const e = F.entities.find((x) => x.entity.entity_id === m[1]);
  if (e) return e;
  if (m[1] === "ENT-102") return { ...F.entities[1], entity: { ...F.entities[1].entity, entity_id: "ENT-102", canonical_label: "周延儒（万历同名，拆分结果）" } } satisfies EntityDetail;
  throw new ApiError("NOT_FOUND", `entity 不存在：${m[1]}`, 404);
});
on("POST", /^\/api\/entities\/merge$/, (_m, b) => ({ ok: true, echo: b, audit_id: "AUD-M-NEW", note: "fixture：未写入知识库" }));
on("POST", /^\/api\/entities\/split$/, (_m, b) => ({ ok: true, echo: b, audit_id: "AUD-S-NEW", new_entity_ids: ["ENT-102"], note: "fixture" }));
on("POST", /^\/api\/entities\/([^/]+)\/relink$/, (m) => ({ ok: true, entity_id: m[1], note: "fixture：派生重链，原始记录未改动" }));

on("GET", /^\/api\/events$/, () => F.eventSummaries);
on("GET", /^\/api\/events\/([^/]+)$/, (m) => {
  const e = F.events.find((x) => x.event.event_id === m[1]);
  if (e) return e;
  if (m[1] === "EVT-002") return { ...F.events[0], event: { ...F.events[0].event, event_id: "EVT-002", label: "京师解严", status: "UNKNOWN" }, unresolved_issues: [{ code: "TIME_UNRESOLVED", message: "「十二月」未定位到日；不得推定。" }], time_range: [] } satisfies EventDetail;
  throw new ApiError("NOT_FOUND", `event 不存在：${m[1]}`, 404);
});

on("GET", /^\/api\/claims$/, () => F.claims.map(claimSummaryOf));
on("GET", /^\/api\/claims\/([^/]+)$/, (m) => {
  const c = F.claims.find((x) => x.claim_id === m[1]);
  if (!c) throw new ApiError("NOT_FOUND", `claim 不存在：${m[1]}`, 404);
  return { ...c, privacy_class: F.sourceVersions[c.version_id]?.privacy_class };
});
on("GET", /^\/api\/fact_candidates$/, () => F.factSummaries);
on("GET", /^\/api\/fact_candidates\/([^/]+)$/, (m) => {
  const f = F.factCandidates.find((x) => x.fact_candidate_id === m[1]);
  if (!f) throw new ApiError("NOT_FOUND", `fact candidate 不存在：${m[1]}`, 404);
  return f;
});
const conflictSummaryOf = (c: ConflictDetail): ConflictSummary => ({ conflict_id: c.conflict_id, topic_key: c.topic_key, status: c.status, member_count: c.member_count, sides: c.sides, summary: c.summary });
on("GET", /^\/api\/conflicts$/, () => F.conflicts.map(conflictSummaryOf));
on("GET", /^\/api\/conflicts\/([^/]+)$/, (m) => {
  const c = F.conflicts.find((x) => x.conflict_id === m[1]);
  if (!c) throw new ApiError("NOT_FOUND", `conflict 不存在：${m[1]}`, 404);
  return c;
});
on("GET", /^\/api\/variants$/, (_m, _b, q) => (q?.scope ? F.variantGroups.filter((g) => g.group_id === q.scope) : F.variantGroups));
on("GET", /^\/api\/variants\/([^/]+)$/, (m) => {
  const g = F.variantGroups.find((x) => x.group_id === m[1]);
  if (!g) throw new ApiError("NOT_FOUND", `variant group 不存在：${m[1]}`, 404);
  return g;
});
on("GET", /^\/api\/genealogy\/([^/]+)$/, (m) => ({ ...F.genealogy, scope: m[1] }) satisfies GenealogyGraph);

on("GET", /^\/api\/search$/, (_m, _b, q) => {
  const needle = (q?.q ?? "").trim().toLowerCase();
  if (!needle) return F.searchHits;
  const hitKind = (k: string) => k.toLowerCase() === needle || `${k}` === needle;
  return F.searchHits.filter((h) => hitKind(h.kind) || h.title.toLowerCase().includes(needle) || h.snippet.toLowerCase().includes(needle) || h.original_text.toLowerCase().includes(needle));
});
on("GET", /^\/api\/timeline$/, (_m, _b, q) => {
  const place = q?.place;
  return F.timeline.filter((t) => !place || t.place === place) satisfies TimelineItem[];
});
on("GET", /^\/api\/graph$/, (_m, _b, q) => {
  const node = q?.node;
  if (!node) return F.graphPayload;
  const edges = F.graphPayload.edges.filter((e) => e.from === node || e.to === node);
  const ids = new Set<string>([node]);
  edges.forEach((e) => { ids.add(e.from); ids.add(e.to); });
  return { ...F.graphPayload, nodes: F.graphPayload.nodes.filter((n) => ids.has(n.node_id)), edges, neighborhood: { center: node, nodes: F.graphPayload.nodes.filter((n) => ids.has(n.node_id)), edges } } satisfies GraphPayload;
});
on("POST", /^\/api\/graph\/rebuild$/, () => ({ ok: true, job_id: "JOB-GRAPH-1", note: "fixture：派生视图重建" }));
on("DELETE", /^\/api\/graph$/, () => ({ ok: true, deleted: "derived graph only", raw_preserved: true }));

on("GET", /^\/api\/models\/providers$/, () => O.providers);
on("POST", /^\/api\/models\/providers$/, (_m, b) => ({ ok: true, provider_id: "PRV-NEW", echo: b }));
on("PATCH", /^\/api\/models\/providers\/([^/]+)$/, (m) => ({ ok: true, provider_id: m[1] }));
on("DELETE", /^\/api\/models\/providers\/([^/]+)$/, (m) => ({ ok: true, provider_id: m[1] }));
on("POST", /^\/api\/models\/providers\/([^/]+)\/test$/, (m) => ({ provider_id: m[1], health: "READY", latency_ms: 210, checks: { reachable: true, auth_valid: true, structured_output: true, completion_probe: true }, message: "fixture：未实际发起网络请求。" }));
on("POST", /^\/api\/models\/providers\/([^/]+)\/discover$/, (m) => (m[1] === "PRV-OLLAMA" ? O.localModelDiscovery : { provider_id: m[1], models: [], discovered_at: "2026-10-05T01:00:00Z", note: "该 provider 不支持模型发现，请手工登记 model id。" }));
on("GET", /^\/api\/models\/profiles$/, () => O.modelProfiles);
on("POST", /^\/api\/models\/profiles$/, (_m, b) => ({ ok: true, model_profile_id: "MP-NEW", echo: b }));
on("PATCH", /^\/api\/models\/profiles\/([^/]+)$/, (m) => ({ ok: true, model_profile_id: m[1] }));
on("DELETE", /^\/api\/models\/profiles\/([^/]+)$/, (m) => ({ ok: true, model_profile_id: m[1] }));
on("GET", /^\/api\/models\/secrets\/status$/, () => ({
  backend: "InMemorySecretStore", scheme: "memory", persistent: false,
  providers_with_secrets: O.providers.filter((p) => p.secret_status.configured).length,
  refs: O.providers.filter((p) => p.secret_status.configured)
    .map((p) => ({ provider_id: p.provider_id, scheme: "memory", ref: `memory://hcis/provider/${p.provider_id}` })),
  note: "fixture：真实后端会说明密钥库类名与是否跨重启持久。",
} satisfies SecretsStatus));
on("PUT", /^\/api\/models\/providers\/([^/]+)\/secret$/, (m) => ({
  provider_id: m[1], configured: true, secret_ref: `memory://hcis/provider/${m[1]}`,
  note: "fixture：密钥未写入任何位置，且永不回显。",
}));
on("GET", /^\/api\/models\/routing$/, () => O.routingRows);
on("PUT", /^\/api\/models\/routing$/, (_m, b) => ({ ok: true, echo: b, routing_policy_version: "routing@v9", note: "fixture" }));
on("POST", /^\/api\/models\/routing\/preview$/, (_m, b) => {
  const body = (b ?? {}) as { task_class?: string; source_privacy?: string };
  const blocked = body.source_privacy === "LOCAL_ONLY" && (body.task_class === "SOURCE_CRITICISM" || body.task_class === "OCR");
  return {
    task_class: body.task_class ?? "CLAIM_EXTRACTION",
    chosen: blocked ? null : "qwen2.5:7b-instruct",
    blocked,
    block_reason: blocked ? "BLOCKED_PRIVACY_POLICY：LOCAL_ONLY 禁止云端调用，且本地无满足能力要求的模型。不静默 fallback。" : null,
    escalation_path: [{ tier: 0, model: "rule:deterministic", reason: "cheap path" }, { tier: 1, model: "qwen2.5:3b", reason: "default local" }, { tier: 2, model: "qwen2.5:7b-instruct", reason: "confidence_below_threshold(0.5)" }],
  };
});
on("GET", /^\/api\/models\/usage$/, () => O.usageRows);
on("GET", /^\/api\/models\/budget$/, () => O.budget);
on("PUT", /^\/api\/models\/budget$/, (_m, b) => ({ ok: true, echo: b, note: "fixture" }));
on("POST", /^\/api\/models\/benchmark\/run$/, () => ({ ok: true, run_id: "BMR-NEW", note: "fixture：未运行真实 benchmark" }));
on("GET", /^\/api\/models\/benchmark$/, () => O.benchmarkRuns);
on("POST", /^\/api\/models\/healthcheck$/, () => ({ ok: true, results: O.providers.map((p) => ({ provider_id: p.provider_id, health: p.health, latency_ms: p.latency_ms })) }));

on("GET", /^\/api\/acquisition\/providers$/, () => O.acquisitionProviders);
on("POST", /^\/api\/acquisition\/providers\/([^/]+)\/health$/, (m) => ({ provider_id: m[1], health: "READY", robots_respected: true, rate_limit: "1 req/2s (provider 声明)" }));
on("POST", /^\/api\/acquisition\/search$/, (_m, b) => ({ ok: true, query: (b as { query?: string })?.query ?? "", provider_ids: (b as { provider_ids?: string[] })?.provider_ids ?? [], candidates: O.candidates, note: "fixture：未发起任何外部请求；结果不是真实馆藏记录。" }));
on("GET", /^\/api\/acquisition\/candidates$/, (_m, _b, q) => (q?.status ? O.candidates.filter((c) => c.download_state === q.status) : O.candidates));
on("POST", /^\/api\/acquisition\/rights$/, (_m, b) => ({ ok: true, checked: (b as { candidate_ids?: string[] })?.candidate_ids ?? [], rights: O.candidates.map((c) => ({ candidate_id: c.candidate_id, rights_status: c.rights.rights_status, download_allowed: c.rights.download_allowed })) }));
on("POST", /^\/api\/acquisition\/download$/, (_m, b) => {
  const ids = (b as { candidate_ids?: string[] })?.candidate_ids ?? [];
  const blocked = O.candidates.filter((c) => ids.includes(c.candidate_id) && !c.rights.download_allowed);
  return {
    ok: blocked.length === 0, job_ids: ids.filter((id) => !blocked.some((b2) => b2.candidate_id === id)).map((id) => `DLQ-${id}`),
    refused: blocked.map((c) => ({ candidate_id: c.candidate_id, reason: `${c.rights.rights_status}：download_allowed=false，拒绝自动下载（发现/元数据仍保留）。` })),
  };
});
on("POST", /^\/api\/acquisition\/import$/, (_m, b) => {
  const id = (b as { candidate_id?: string })?.candidate_id ?? "";
  const c = O.candidates.find((x) => x.candidate_id === id);
  if (c && !c.rights.download_allowed) throw new ApiError("RIGHTS_BLOCKED", `${c.rights.rights_status}：不可导入为本地来源。`, 403);
  return { ok: true, source_id: "SRC-001", version_id: "SV-001", candidate_id: id, note: "fixture" };
});
on("GET", /^\/api\/acquisition\/jobs$/, () => O.candidates.filter((c) => c.download_state === "DOWNLOADING" || c.download_state === "READY").map((c) => ({ job_id: `DLQ-${c.candidate_id}`, candidate_id: c.candidate_id, title: c.title, state: c.download_state, progress: c.download_state === "DOWNLOADING" ? 0.44 : 1, bytes_done: 41_943_040, bytes_total: 95_419_648, rate_limited: false })));
on("GET", /^\/api\/acquisition\/history$/, () => O.acquisitionHistory);
on("POST", /^\/api\/acquisition\/gap_search$/, (_m, b) => ({ ok: true, echo: b, searched: { confirming: 3, contradicting: 2, independent: 4 }, note: "缺口检索同时搜索支持/反对/独立来源。" }));
on("GET", /^\/api\/gaps$/, () => O.gaps);
on("POST", /^\/api\/gaps$/, (_m, b) => ({ ok: true, gap_id: "GAP-NEW", echo: b }));

on("GET", /^\/api\/research\/questions$/, () => O.questions);
on("POST", /^\/api\/research\/questions$/, (_m, b) => ({ ok: true, question_id: "RQ-NEW", echo: b }));
on("GET", /^\/api\/research\/questions\/([^/]+)$/, (m) => {
  const q = O.questions.find((x) => x.question_id === m[1]);
  if (!q) throw new ApiError("NOT_FOUND", `question 不存在：${m[1]}`, 404);
  return { question: q, hypotheses: O.hypotheses.filter((h) => h.research_question_id === m[1]), runs: O.runs.filter((r) => r.research_question_id === m[1]), gaps: O.gaps } satisfies Record<string, unknown>;
});
on("POST", /^\/api\/research\/hypotheses$/, (_m, b) => ({ ok: true, hypothesis_id: "HYP-NEW", echo: b }));
on("PATCH", /^\/api\/research\/hypotheses\/([^/]+)$/, (m) => ({ ok: true, hypothesis_id: m[1] }));
on("GET", /^\/api\/research\/hypotheses\/([^/]+)\/evidence$/, (m) => {
  const h = O.hypotheses.find((x) => x.hypothesis_id === m[1]);
  if (!h) throw new ApiError("NOT_FOUND", `hypothesis 不存在：${m[1]}`, 404);
  return { hypothesis: h, supporting: h.supporting, contradicting: h.contradicting, gaps: O.gaps.filter((g) => g.object_ref.includes("FC-")) } satisfies Record<string, unknown>;
});
on("GET", /^\/api\/coverage$/, () => O.coverageCells);
on("POST", /^\/api\/coverage\/recompute$/, () => ({ ok: true, job_id: "JOB-COV-1", recomputed_cells: O.coverageCells.length }));
on("POST", /^\/api\/research\/runs$/, (_m, b) => ({ ok: true, run_id: "RUN-2002", echo: b, note: "fixture" }));
on("GET", /^\/api\/research\/runs\/([^/]+)$/, (m) => {
  const r = O.runs.find((x) => x.run_id === m[1]);
  if (!r) throw new ApiError("NOT_FOUND", `run 不存在：${m[1]}`, 404);
  return r;
});
on("POST", /^\/api\/research\/runs\/diff$/, () => O.runDiff);
on("GET", /^\/api\/golden\/cases$/, () => O.goldenCases);
on("POST", /^\/api\/golden\/regression$/, (_m, b) => ({ ok: true, echo: b, run_id: "RG-NEW", note: "fixture：未运行真实回归" }));
on("GET", /^\/api\/golden\/runs$/, () => O.regressionRuns);
on("GET", /^\/api\/memory$/, (_m, _b, q) => (q?.level ? O.memoryEntries.filter((e) => e.level === q.level) : O.memoryEntries));

on("GET", /^\/api\/audit$/, (_m, _b, q) => (q?.object_ref ? F.auditTrail.filter((a) => a.object_ref === q.object_ref) : F.auditTrail));
on("GET", /^\/api\/adjudications$/, () => F.conflicts.flatMap((c) => c.adjudications));
on("POST", /^\/api\/adjudications$/, (_m, b) => {
  const body = (b ?? {}) as Partial<Adjudication>;
  return { ok: true, adjudication_id: "ADJ-NEW", decision: body.decision ?? "KEEP_DISPUTED", echo: b, note: "fixture：裁决未写入知识库" } satisfies Record<string, unknown>;
});
on("POST", /^\/api\/derived\/rebuild$/, (_m, b) => ({ ok: true, kind: (b as { kind?: string })?.kind ?? "all", job_id: "JOB-DERIVED-1" }));
on("POST", /^\/api\/derived\/reset$/, (_m, b) => {
  const body = (b ?? {}) as { source_version_id?: string; reprocess?: boolean };
  return { ok: true, source_version_id: body.source_version_id ?? null, reprocess: body.reprocess ?? true, deleted: {}, kept: { source_versions: 1 }, vault_bytes_present: true, note: "fixture：未連資料庫，僅回顯請求，未刪除任何派生層" } satisfies Record<string, unknown>;
});
on("GET", /^\/api\/derived\/status$/, () => F.derivedStatus);
on("POST", /^\/api\/recompute$/, (_m, b) => ({ ok: true, upstream_ref: (b as { upstream_ref?: string })?.upstream_ref ?? null, affected: { fact_candidates: 1, conflicts: 1, coverage_cells: 2, graph_edges: 4 }, note: "fixture：仅重算派生层，原始记录未改动。" }));

function mockRequest<T>(method: string, path: string, body?: unknown, query?: Record<string, string>): Promise<T> {
  return new Promise((resolve, reject) => {
    setTimeout(() => {
      for (const [m, re, h] of routes) {
        if (m !== method) continue;
        const mm = re.exec(path);
        if (mm) {
          try {
            resolve(h(mm, body, query) as T);
          } catch (e) {
            reject(e);
          }
          return;
        }
      }
      reject(new ApiError("MOCK_ROUTE_MISSING", `mock 未实现该端点：${method} ${path}`, 404));
    }, 90);
  });
}

/* -------------------------------------------------------------- transport -- */

async function realRequest<T>(method: string, path: string, body?: unknown): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method,
      headers: body !== undefined ? { "content-type": "application/json" } : undefined,
      body: body !== undefined ? JSON.stringify(body) : undefined,
    });
  } catch (e) {
    throw new ApiError("BACKEND_UNREACHABLE", `无法连接后端 ${API_BASE || "same-origin"}：${(e as Error).message}（后端是否已在 127.0.0.1:8765 启动？）`, 0);
  }
  const text = await res.text();
  let json: unknown = null;
  try { json = text ? JSON.parse(text) : null; } catch { json = { raw: text }; }
  if (!res.ok) {
    const o = (json ?? {}) as Record<string, unknown>;
    throw new ApiError(
      String(o.code ?? o.detail ?? `HTTP_${res.status}`),
      String(o.message ?? o.detail ?? `${res.status} ${res.statusText} ${path}`),
      res.status,
      (o.details as Record<string, unknown>) ?? null,
    );
  }
  return json as T;
}

export function request<T>(method: string, path: string, opts: { body?: unknown; query?: Record<string, string | number | boolean | null | undefined> } = {}): Promise<T> {
  const query = opts.query as Record<string, string> | undefined;
  const cleanQuery: Record<string, string> = {};
  Object.entries(query ?? {}).forEach(([k, v]) => { if (v !== undefined && v !== null && v !== "") cleanQuery[k] = String(v); });
  const fullPath = `${path}${qs(cleanQuery)}`;
  if (IS_MOCK) return mockRequest<T>(method, path, opts.body, cleanQuery);
  // real mode: encode query into the proxied path
  return realRequest<T>(method, fullPath, opts.body);
}

/* ----------------------------------------------------------------- typed --- */

export const api = {
  health: () => request<HealthResponse>("GET", "/health"),

  storageStatus: () => request<StorageStatus>("GET", "/api/storage/status"),
  initWorkspace: (root: string, components?: Record<string, string>) => request<StorageStatus>("POST", "/api/workspace/initialize", { body: components ? { root, components } : { root } }),
  locateWorkspace: (root: string) => request<StorageStatus>("POST", "/api/workspace/locate", { body: { root } }),
  setComponent: (component: string, path: string) => request<{ ok: boolean }>("POST", "/api/workspace/component", { body: { component, path } }),
  verifyWorkspace: () => request<Record<string, unknown>>("POST", "/api/workspace/verify"),
  backupWorkspace: () => request<Record<string, unknown>>("POST", "/api/workspace/backup"),
  restoreWorkspace: (backup_path: string) => request<Record<string, unknown>>("POST", "/api/workspace/restore", { body: { backup_path } }),
  listBackups: () => request<BackupRecord[]>("GET", "/api/workspace/backups").then(normalizeList<BackupRecord>),

  listSources: () => request<Source[]>("GET", "/api/sources").then(normalizeList<Source>),
  getSource: (id: string) => request<Record<string, unknown>>("GET", `/api/sources/${id}`),
  getVersion: (id: string) => request<SourceVersion>("GET", `/api/source_versions/${id}`),
  getReader: (id: string, page: number) => request<ReaderPage>("GET", `/api/source_versions/${id}/reader`, { query: { page } }),
  getLocation: (id: string) => request<Record<string, unknown>>("GET", `/api/locations/${id}`),
  traceLayer: (id: string) => request<{ layer_id: string; chain: { layer_id: string; layer_type: string; language: string; excerpt: string; derived: boolean; generated_by: string | null }[] }>("GET", `/api/layers/${id}/trace`),
  importSource: (path: string, local_only: boolean, source_type?: string, language?: string) =>
    request<{ job_id: string; source_id?: string; version_id?: string }>("POST", "/api/sources/import", { body: { path, local_only, source_type, language } }),
  setPrivacy: (id: string, privacy_class: string) => request<Record<string, unknown>>("POST", `/api/sources/${id}/privacy`, { body: { privacy_class } }),
  getFixity: (id: string) => request<FixityRecord[]>("GET", `/api/sources/${id}/fixity`).then(normalizeList<FixityRecord>),

  runNarrative: (source_version_id: string) => request<JobSummary>("POST", "/api/pipeline/narrative", { body: { source_version_id } }),
  runStructured: (source_version_id: string, mapping?: unknown) => request<JobSummary>("POST", "/api/pipeline/structured", { body: mapping ? { source_version_id, mapping } : { source_version_id } }),
  listJobs: () => request<JobSummary[]>("GET", "/api/jobs").then(normalizeList<JobSummary>),
  getJob: (id: string) => request<JobDetail>("GET", `/api/jobs/${id}`),
  jobEvents: (id: string) => request<JobDetail["events"]>("GET", `/api/jobs/${id}/events`).then(normalizeList<JobDetail["events"][number]>),
  cancelJob: (id: string) => request<Record<string, unknown>>("POST", `/api/jobs/${id}/cancel`),
  retryJob: (id: string) => request<Record<string, unknown>>("POST", `/api/jobs/${id}/retry`),

  getDataset: (versionId: string) => request<DatasetPayload>("GET", `/api/datasets/${versionId}`),
  getObservations: (versionId: string, page = 1) => request<Observation[]>("GET", `/api/datasets/${versionId}/observations`, { query: { page } }).then(normalizeList<Observation>),

  listEntities: (query?: string, type?: string) => request<EntityListRow[]>("GET", "/api/entities", { query: { query, type } }).then(normalizeList<EntityListRow>),
  getEntity: (id: string) => request<EntityDetail>("GET", `/api/entities/${id}`),
  mergeEntities: (body: unknown) => request<Record<string, unknown>>("POST", "/api/entities/merge", { body }),
  splitEntity: (body: unknown) => request<Record<string, unknown>>("POST", "/api/entities/split", { body }),
  relinkEntity: (id: string) => request<Record<string, unknown>>("POST", `/api/entities/${id}/relink`),

  listEvents: () => request<EventSummary[]>("GET", "/api/events").then(normalizeList<EventSummary>),
  getEvent: (id: string) => request<EventDetail>("GET", `/api/events/${id}`),

  listClaims: () => request<ClaimSummary[]>("GET", "/api/claims").then(normalizeList<ClaimSummary>),
  getClaim: (id: string) => request<Claim>("GET", `/api/claims/${id}`),
  listFactCandidates: () => request<FactCandidateSummary[]>("GET", "/api/fact_candidates").then(normalizeList<FactCandidateSummary>),
  getFactCandidate: (id: string) => request<FactCandidate>("GET", `/api/fact_candidates/${id}`),
  listConflicts: () => request<ConflictSummary[]>("GET", "/api/conflicts").then(normalizeList<ConflictSummary>),
  getConflict: (id: string) => request<ConflictDetail>("GET", `/api/conflicts/${id}`),
  listVariants: (scope?: string) => request<VariantGroup[]>("GET", "/api/variants", { query: { scope } }).then(normalizeList<VariantGroup>),
  getGenealogy: (scope: string) => request<GenealogyGraph>("GET", `/api/genealogy/${scope}`),

  search: (q: string, limit = 50) => request<SearchHit[]>("GET", "/api/search", { query: { q, limit } }).then(normalizeList<SearchHit>),
  timeline: (from?: string, to?: string, place?: string) => request<TimelineItem[]>("GET", "/api/timeline", { query: { from, to, place } }).then(normalizeList<TimelineItem>),
  graph: (scope: string, node?: string) => request<GraphPayload>("GET", "/api/graph", { query: { scope, node } }),
  rebuildGraph: () => request<Record<string, unknown>>("POST", "/api/graph/rebuild"),
  clearGraph: () => request<Record<string, unknown>>("DELETE", "/api/graph"),

  providers: () => request<Provider[]>("GET", "/api/models/providers").then(normalizeList<Provider>),
  createProvider: (body: unknown) => request<Record<string, unknown>>("POST", "/api/models/providers", { body }),
  patchProvider: (id: string, body: unknown) => request<Record<string, unknown>>("PATCH", `/api/models/providers/${id}`, { body }),
  deleteProvider: (id: string) => request<Record<string, unknown>>("DELETE", `/api/models/providers/${id}`),
  testProvider: (id: string) => request<Record<string, unknown>>("POST", `/api/models/providers/${id}/test`),
  discoverProvider: (id: string) => request<Record<string, unknown>>("POST", `/api/models/providers/${id}/discover`),
  modelProfiles: () => request<ModelProfile[]>("GET", "/api/models/profiles").then(normalizeList<ModelProfile>),
  createModelProfile: (body: unknown) => request<Record<string, unknown>>("POST", "/api/models/profiles", { body }),
  patchModelProfile: (id: string, body: unknown) => request<Record<string, unknown>>("PATCH", `/api/models/profiles/${id}`, { body }),
  deleteModelProfile: (id: string) => request<Record<string, unknown>>("DELETE", `/api/models/profiles/${id}`),
  putSecret: (provider_id: string, api_key: string) =>
    request<Record<string, unknown>>("PUT", `/api/models/providers/${provider_id}/secret`, { body: { api_key } }),
  secretStatus: () => request<SecretsStatus>("GET", "/api/models/secrets/status"),
  routing: () => request<RoutingRow[]>("GET", "/api/models/routing").then(normalizeList<RoutingRow>),
  putRouting: (body: unknown) => request<Record<string, unknown>>("PUT", "/api/models/routing", { body }),
  routingPreview: (task_class: string, source_privacy: string) =>
    request<RoutingPreview>("POST", "/api/models/routing/preview", { body: { task_class, source_privacy } }),
  usage: (from?: string, to?: string, group_by?: string) => request<UsageRow[]>("GET", "/api/models/usage", { query: { from, to, group_by } }).then(normalizeList<UsageRow>),
  budget: () => request<BudgetPolicy>("GET", "/api/models/budget"),
  putBudget: (body: unknown) => request<Record<string, unknown>>("PUT", "/api/models/budget", { body }),
  externalProviders: () => request<Record<string, unknown>>("GET", "/api/external/providers"),
  externalSearch: (body: { query: string; kind: string; hcis_ref?: string; provider_ids?: string[] }) =>
    request<ExternalCandidateSearch>("POST", "/api/external/candidates", { body }),
  externalCandidates: (kind: string, hcis_ref?: string) =>
    request<{ count: number; items: ExternalCandidateRow[] }>("GET", "/api/external/candidates",
      { query: { kind, hcis_ref } }),
  runBenchmark: () => request<Record<string, unknown>>("POST", "/api/models/benchmark/run"),
  benchmarks: () => request<BenchmarkRun[]>("GET", "/api/models/benchmark").then(normalizeList<BenchmarkRun>),
  healthcheckModels: () => request<Record<string, unknown>>("POST", "/api/models/healthcheck"),

  acqProviders: () => request<AcquisitionProvider[]>("GET", "/api/acquisition/providers").then(normalizeList<AcquisitionProvider>),
  acqProviderHealth: (id: string) => request<Record<string, unknown>>("POST", `/api/acquisition/providers/${id}/health`),
  acqSearch: (provider_ids: string[], query: string, filters?: Record<string, unknown>) =>
    request<AcquisitionCandidate[]>("POST", "/api/acquisition/search", { body: { provider_ids, query, filters } }).then(normalizeList<AcquisitionCandidate>),
  acqCandidates: (status?: string) => request<AcquisitionCandidate[]>("GET", "/api/acquisition/candidates", { query: { status } }).then(normalizeList<AcquisitionCandidate>),
  acqRights: (candidate_ids: string[]) => request<Record<string, unknown>>("POST", "/api/acquisition/rights", { body: { candidate_ids } }),
  acqDownload: (candidate_ids: string[]) => request<Record<string, unknown>>("POST", "/api/acquisition/download", { body: { candidate_ids } }),
  acqImport: (candidate_id: string) => request<Record<string, unknown>>("POST", "/api/acquisition/import", { body: { candidate_id } }),
  acqJobs: () => request<Record<string, unknown>[]>("GET", "/api/acquisition/jobs").then(normalizeList<Record<string, unknown>>),
  acqHistory: () => request<Record<string, unknown>[]>("GET", "/api/acquisition/history").then(normalizeList<Record<string, unknown>>),
  gapSearch: (body: { gap_id?: string; object_ref?: string }) => request<Record<string, unknown>>("POST", "/api/acquisition/gap_search", { body }),
  listGaps: () => request<SourceGap[]>("GET", "/api/gaps").then(normalizeList<SourceGap>),

  questions: () => request<ResearchQuestion[]>("GET", "/api/research/questions").then(normalizeList<ResearchQuestion>),
  createQuestion: (question: string, scope?: Record<string, unknown>) => request<Record<string, unknown>>("POST", "/api/research/questions", { body: { question, scope } }),
  getQuestion: (id: string) => request<Record<string, unknown>>("GET", `/api/research/questions/${id}`),
  createHypothesis: (body: unknown) => request<Record<string, unknown>>("POST", "/api/research/hypotheses", { body }),
  patchHypothesis: (id: string, body: unknown) => request<Record<string, unknown>>("PATCH", `/api/research/hypotheses/${id}`, { body }),
  hypothesisEvidence: (id: string) => request<Record<string, unknown>>("GET", `/api/research/hypotheses/${id}/evidence`),
  coverage: (scope?: string) => request<CoverageCell[]>("GET", "/api/coverage", { query: { scope } }).then(normalizeList<CoverageCell>),
  recomputeCoverage: () => request<Record<string, unknown>>("POST", "/api/coverage/recompute"),
  createRun: (body: { question_id?: string; query?: string }) => request<Record<string, unknown>>("POST", "/api/research/runs", { body }),
  getRun: (id: string) => request<ResearchRun>("GET", `/api/research/runs/${id}`),
  diffRuns: (run_a: string, run_b: string) => request<RunDiff>("POST", "/api/research/runs/diff", { body: { run_a, run_b } }),
  goldenCases: () => request<GoldenCase[]>("GET", "/api/golden/cases").then(normalizeList<GoldenCase>),
  goldenRegression: (component: string, to_version: string) => request<Record<string, unknown>>("POST", "/api/golden/regression", { body: { component, to_version } }),
  goldenRuns: () => request<RegressionRun[]>("GET", "/api/golden/runs").then(normalizeList<RegressionRun>),
  memory: (level?: string) => request<MemoryEntry[]>("GET", "/api/memory", { query: { level } }).then(normalizeList<MemoryEntry>),

  audit: (object_ref?: string) => request<AuditEntry[]>("GET", "/api/audit", { query: { object_ref } }).then(normalizeList<AuditEntry>),
  adjudications: () => request<Adjudication[]>("GET", "/api/adjudications").then(normalizeList<Adjudication>),
  adjudicate: (body: unknown) => request<Record<string, unknown>>("POST", "/api/adjudications", { body }),
  rebuildDerived: (kind: string) => request<Record<string, unknown>>("POST", "/api/derived/rebuild", { body: { kind } }),
  resetDerived: (source_version_id: string, reprocess = true) =>
    request<Record<string, unknown>>("POST", "/api/derived/reset", { body: { source_version_id, reprocess } }),
  derivedStatus: () => request<DerivedStatus[]>("GET", "/api/derived/status").then(normalizeList<DerivedStatus>),
  recompute: (upstream_ref: string) => request<Record<string, unknown>>("POST", "/api/recompute", { body: { upstream_ref } }),
  dependencies: (ref: string) => request<{ ref: string; upstream: string[]; downstream: string[] }>(
    "GET", `/api/dependencies/${encodeURIComponent(ref)}`),
};

export type { EntityDetail, Locus };
