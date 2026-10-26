/**
 * 写端点表 —— 由 desktop/d1/gen_write_endpoints.py 从 hcis/backend 源码派生。
 * 不要手改：手抄路径表正是设计文档 §8 点名的旧病（22 个方法与后端不符），
 * PHASE 1 又量出不发布那套有 11 条写路径对不上今天的后端。
 * 重生成：python -X utf8 desktop/d1/gen_write_endpoints.py
 *
 * 生成时刻：2026-10-21T16:11:35+00:00
 * 后端树摘要：d3f8807d9f6e001cf3a99d4f9bf352f4b6c0452185dc5aba2156b6adb862ed40（236 个 py 文件，与封板身份 d3f8807d9f6e… 一致）
 * 每条 endpoint 的 handlers 是它在后端源码里的 file:line，可逐条复核。
 */

export type WriteVerb = "POST" | "PUT" | "PATCH" | "DELETE";

export interface WriteEndpoint {
  readonly verb: WriteVerb;
  readonly path: string;
  readonly params: readonly string[];
  readonly handlers: readonly string[];
}

export const WRITE_ENDPOINT_GENERATION = {
  at: "2026-10-21T16:11:35+00:00",
  backendTreeSha256: "d3f8807d9f6e001cf3a99d4f9bf352f4b6c0452185dc5aba2156b6adb862ed40",
  backendPythonFiles: 236,
  endpointCount: 87,
  byVerb: { POST: 70, PUT: 6, PATCH: 5, DELETE: 6 },
} as const;

export const WRITE_ENDPOINTS: readonly WriteEndpoint[] = [
  { verb: "DELETE", path: "/api/graph", params: [], handlers: ["api/routes/search.py:215"] },
  { verb: "DELETE", path: "/api/libraries/{library_id}/projects/{project_id}", params: ["library_id", "project_id"], handlers: ["api/routes/libraries.py:173"] },
  { verb: "DELETE", path: "/api/models/providers/{provider_id}", params: ["provider_id"], handlers: ["api/routes/models.py:165 (alias)"] },
  { verb: "DELETE", path: "/api/models/providers/{provider_id}/secret", params: ["provider_id"], handlers: ["api/routes/models.py:239 (alias)"] },
  { verb: "DELETE", path: "/models/providers/{provider_id}", params: ["provider_id"], handlers: ["api/routes/models.py:165"] },
  { verb: "DELETE", path: "/models/providers/{provider_id}/secret", params: ["provider_id"], handlers: ["api/routes/models.py:239"] },
  { verb: "PATCH", path: "/api/models/profiles/{model_profile_id}/capabilities", params: ["model_profile_id"], handlers: ["api/routes/models.py:354 (alias)"] },
  { verb: "PATCH", path: "/api/models/providers/{provider_id}", params: ["provider_id"], handlers: ["api/routes/models.py:150 (alias)"] },
  { verb: "PATCH", path: "/api/research/hypotheses/{hypothesis_id}", params: ["hypothesis_id"], handlers: ["api/routes/research.py:66"] },
  { verb: "PATCH", path: "/models/profiles/{model_profile_id}/capabilities", params: ["model_profile_id"], handlers: ["api/routes/models.py:354"] },
  { verb: "PATCH", path: "/models/providers/{provider_id}", params: ["provider_id"], handlers: ["api/routes/models.py:150"] },
  { verb: "POST", path: "/api/acquisition/download", params: [], handlers: ["api/routes/acquisition.py:161"] },
  { verb: "POST", path: "/api/acquisition/gap-search", params: [], handlers: ["api/routes/acquisition.py:463"] },
  { verb: "POST", path: "/api/acquisition/gaps", params: [], handlers: ["api/routes/acquisition.py:447"] },
  { verb: "POST", path: "/api/acquisition/health", params: [], handlers: ["api/routes/acquisition.py:57"] },
  { verb: "POST", path: "/api/acquisition/import", params: [], handlers: ["api/routes/acquisition.py:317"] },
  { verb: "POST", path: "/api/acquisition/jobs/{job_id}/target", params: ["job_id"], handlers: ["api/routes/acquisition.py:399"] },
  { verb: "POST", path: "/api/acquisition/rights/{candidate_id}", params: ["candidate_id"], handlers: ["api/routes/acquisition.py:148"] },
  { verb: "POST", path: "/api/acquisition/search", params: [], handlers: ["api/routes/acquisition.py:75"] },
  { verb: "POST", path: "/api/acquisition/watches", params: [], handlers: ["api/routes/acquisition.py:494"] },
  { verb: "POST", path: "/api/acquisition/watches/{watch_id}/check", params: ["watch_id"], handlers: ["api/routes/acquisition.py:514"] },
  { verb: "POST", path: "/api/adjudications", params: [], handlers: ["api/routes/audit.py:85"] },
  { verb: "POST", path: "/api/conflicts/detect", params: [], handlers: ["api/routes/knowledge.py:902"] },
  { verb: "POST", path: "/api/coverage/recompute", params: [], handlers: ["api/routes/research.py:180"] },
  { verb: "POST", path: "/api/derived/rebuild", params: [], handlers: ["api/routes/audit.py:254"] },
  { verb: "POST", path: "/api/derived/reset", params: [], handlers: ["api/routes/audit.py:113"] },
  { verb: "POST", path: "/api/entities/merge", params: [], handlers: ["api/routes/knowledge.py:99"] },
  { verb: "POST", path: "/api/entities/split", params: [], handlers: ["api/routes/knowledge.py:110"] },
  { verb: "POST", path: "/api/entities/{entity_id}/relink", params: ["entity_id"], handlers: ["api/routes/knowledge.py:123"] },
  { verb: "POST", path: "/api/external/candidates", params: [], handlers: ["api/routes/external.py:55"] },
  { verb: "POST", path: "/api/gaps", params: [], handlers: ["api/routes/research.py:204"] },
  { verb: "POST", path: "/api/golden/regression", params: [], handlers: ["api/routes/research.py:271"] },
  { verb: "POST", path: "/api/golden/seed", params: [], handlers: ["api/routes/research.py:266"] },
  { verb: "POST", path: "/api/graph/rebuild", params: [], handlers: ["api/routes/search.py:210"] },
  { verb: "POST", path: "/api/jobs/run", params: [], handlers: ["api/routes/jobs.py:142"] },
  { verb: "POST", path: "/api/jobs/{job_id}/cancel", params: ["job_id"], handlers: ["api/routes/jobs.py:147"] },
  { verb: "POST", path: "/api/jobs/{job_id}/retry", params: ["job_id"], handlers: ["api/routes/jobs.py:157"] },
  { verb: "POST", path: "/api/libraries/discover", params: [], handlers: ["api/routes/libraries.py:115"] },
  { verb: "POST", path: "/api/libraries/register", params: [], handlers: ["api/routes/libraries.py:102"] },
  { verb: "POST", path: "/api/libraries/{library_id}/projects", params: ["library_id"], handlers: ["api/routes/libraries.py:159"] },
  { verb: "POST", path: "/api/libraries/{library_id}/root", params: ["library_id"], handlers: ["api/routes/libraries.py:146"] },
  { verb: "POST", path: "/api/libraries/{library_id}/status", params: ["library_id"], handlers: ["api/routes/libraries.py:189"] },
  { verb: "POST", path: "/api/libraries/{library_id}/verify", params: ["library_id"], handlers: ["api/routes/libraries.py:134"] },
  { verb: "POST", path: "/api/memory/build", params: [], handlers: ["api/routes/research.py:297"] },
  { verb: "POST", path: "/api/memory/context", params: [], handlers: ["api/routes/research.py:304"] },
  { verb: "POST", path: "/api/models/profiles/manual", params: [], handlers: ["api/routes/models.py:338 (alias)"] },
  { verb: "POST", path: "/api/models/profiles/{model_profile_id}/enable", params: ["model_profile_id"], handlers: ["api/routes/models.py:402 (alias)"] },
  { verb: "POST", path: "/api/models/profiles/{model_profile_id}/probe", params: ["model_profile_id"], handlers: ["api/routes/models.py:367 (alias)"] },
  { verb: "POST", path: "/api/models/providers", params: [], handlers: ["api/routes/models.py:125 (alias)"] },
  { verb: "POST", path: "/api/models/providers/{provider_id}/discover", params: ["provider_id"], handlers: ["api/routes/models.py:281 (alias)"] },
  { verb: "POST", path: "/api/models/providers/{provider_id}/enable", params: ["provider_id"], handlers: ["api/routes/models.py:177 (alias)"] },
  { verb: "POST", path: "/api/models/providers/{provider_id}/test", params: ["provider_id"], handlers: ["api/routes/models.py:303 (alias)"] },
  { verb: "POST", path: "/api/pipeline/narrative", params: [], handlers: ["api/routes/jobs.py:34"] },
  { verb: "POST", path: "/api/pipeline/structured", params: [], handlers: ["api/routes/jobs.py:43"] },
  { verb: "POST", path: "/api/recompute", params: [], handlers: ["api/routes/audit.py:277"] },
  { verb: "POST", path: "/api/research/hypotheses", params: [], handlers: ["api/routes/research.py:48"] },
  { verb: "POST", path: "/api/research/questions", params: [], handlers: ["api/routes/research.py:29"] },
  { verb: "POST", path: "/api/research/runs", params: [], handlers: ["api/routes/research.py:213"] },
  { verb: "POST", path: "/api/research/runs/diff", params: [], handlers: ["api/routes/research.py:242"] },
  { verb: "POST", path: "/api/research/snapshot", params: [], handlers: ["api/routes/research.py:252"] },
  { verb: "POST", path: "/api/search/reindex", params: [], handlers: ["api/routes/search.py:220"] },
  { verb: "POST", path: "/api/sources/import", params: [], handlers: ["api/routes/sources.py:33"] },
  { verb: "POST", path: "/api/sources/{source_version_id}/privacy", params: ["source_version_id"], handlers: ["api/routes/sources.py:247"] },
  { verb: "POST", path: "/api/workspace/backup", params: [], handlers: ["api/routes/storage.py:257"] },
  { verb: "POST", path: "/api/workspace/component", params: [], handlers: ["api/routes/storage.py:203"] },
  { verb: "POST", path: "/api/workspace/initialize", params: [], handlers: ["api/routes/storage.py:181"] },
  { verb: "POST", path: "/api/workspace/locate", params: [], handlers: ["api/routes/storage.py:193"] },
  { verb: "POST", path: "/api/workspace/restore", params: [], handlers: ["api/routes/storage.py:289"] },
  { verb: "POST", path: "/api/workspace/verify", params: [], handlers: ["api/routes/storage.py:243"] },
  { verb: "POST", path: "/model-control/benchmarks/run", params: [], handlers: ["api/routes/model_control.py:307"] },
  { verb: "POST", path: "/model-control/budget/evaluate", params: [], handlers: ["api/routes/model_control.py:287"] },
  { verb: "POST", path: "/model-control/derivations/stale", params: [], handlers: ["api/routes/model_control.py:329"] },
  { verb: "POST", path: "/model-control/prompts", params: [], handlers: ["api/routes/model_control.py:230"] },
  { verb: "POST", path: "/model-control/tasks/run", params: [], handlers: ["api/routes/model_control.py:179"] },
  { verb: "POST", path: "/models/profiles/manual", params: [], handlers: ["api/routes/models.py:338"] },
  { verb: "POST", path: "/models/profiles/{model_profile_id}/enable", params: ["model_profile_id"], handlers: ["api/routes/models.py:402"] },
  { verb: "POST", path: "/models/profiles/{model_profile_id}/probe", params: ["model_profile_id"], handlers: ["api/routes/models.py:367"] },
  { verb: "POST", path: "/models/providers", params: [], handlers: ["api/routes/models.py:125"] },
  { verb: "POST", path: "/models/providers/{provider_id}/discover", params: ["provider_id"], handlers: ["api/routes/models.py:281"] },
  { verb: "POST", path: "/models/providers/{provider_id}/enable", params: ["provider_id"], handlers: ["api/routes/models.py:177"] },
  { verb: "POST", path: "/models/providers/{provider_id}/test", params: ["provider_id"], handlers: ["api/routes/models.py:303"] },
  { verb: "PUT", path: "/api/models/profiles/{model_profile_id}/pricing", params: ["model_profile_id"], handlers: ["api/routes/models.py:390 (alias)"] },
  { verb: "PUT", path: "/api/models/providers/{provider_id}/secret", params: ["provider_id"], handlers: ["api/routes/models.py:192 (alias)"] },
  { verb: "PUT", path: "/model-control/budget", params: [], handlers: ["api/routes/model_control.py:270"] },
  { verb: "PUT", path: "/model-control/routing/{task_class}", params: ["task_class"], handlers: ["api/routes/model_control.py:133"] },
  { verb: "PUT", path: "/models/profiles/{model_profile_id}/pricing", params: ["model_profile_id"], handlers: ["api/routes/models.py:390"] },
  { verb: "PUT", path: "/models/providers/{provider_id}/secret", params: ["provider_id"], handlers: ["api/routes/models.py:192"] },
];

/** 按动词+路径模板取一条端点；取不到就抛，绝不回落成一条猜出来的路径。 */
export function writeEndpoint(verb: WriteVerb, path: string): WriteEndpoint {
  const hit = WRITE_ENDPOINTS.find((e) => e.verb === verb && e.path === path);
  if (!hit) {
    throw new Error(`WRITE_ENDPOINT_UNKNOWN: ${verb} ${path} 不在派生表里`);
  }
  return hit;
}

/** 用实参填路径模板。缺参或多参都抛 —— 少填一段会打到别的资源上去。 */
export function fillPath(
  endpoint: WriteEndpoint,
  values: Record<string, string | number>,
): string {
  const missing = endpoint.params.filter(
    (name) => values[name] === undefined || values[name] === null || values[name] === "",
  );
  if (missing.length > 0) {
    throw new Error(`WRITE_PATH_MISSING_PARAM: ${endpoint.verb} ${endpoint.path} 缺 ${missing.join(", ")}`);
  }
  const extra = Object.keys(values).filter((key) => !endpoint.params.includes(key));
  if (extra.length > 0) {
    throw new Error(`WRITE_PATH_UNKNOWN_PARAM: ${endpoint.verb} ${endpoint.path} 多了 ${extra.join(", ")}`);
  }
  return endpoint.path.replace(/\{([^}:]+)(?::[^}]*)?\}/g, (_m, name: string) =>
    encodeURIComponent(String(values[name])));
}
