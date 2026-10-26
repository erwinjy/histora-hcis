/**
 * 状态变更操作（D1-3 PHASE 2）。
 *
 * 四条硬规则，与 `client.ts` 同源：
 * 1. 路径与动词一律取自 `writeEndpoints.ts`（由后端源码派生）。手抄路径正是设计文档
 *    §8 点名的旧病：不发布那套 UI 有 11 条写路径对不上今天的后端。
 * 2. 响应类型只声明**已经实测到的键**。没量过的一律 `Record<string, unknown>`，
 *    由调用方按"未记录"显示 —— 先声明"希望有的键"就是伪造。
 * 3. 必填项在发请求之前就地校验，并抛出**具名**的 `WRITE_INPUT_INVALID`；
 *    不做静默补默认值（`severity ?? "MEDIUM"` 这类写法会把"用户没填"变成"用户选了中"）。
 * 4. 后端拒绝时原样透出它的 code（`HYPOTHESIS_TYPE_NOT_SUPPORTED`、
 *    `TARGET_LIBRARY_ALREADY_SELECTED` …），不翻译、不改写、不吞。
 */
import { sendJson } from "./client";

/** 已在 PHASE 2-0 探针里实测到的响应形状（POST /api/research/questions）。 */
export interface CreatedQuestion {
  research_question_id: string;
  status: string;
  scope: { time: unknown; place: unknown; entities: unknown };
  hypotheses: unknown[];
}

export type LibraryType = "PRIMARY" | "SOURCE" | "DERIVED" | "ARCHIVE";
export type LibraryStatus = "ONLINE" | "OFFLINE" | "READ_ONLY" | "UNAVAILABLE" | "DEGRADED";

export const LIBRARY_TYPES: readonly LibraryType[] =
  ["PRIMARY", "SOURCE", "DERIVED", "ARCHIVE"];
export const LIBRARY_STATUSES: readonly LibraryStatus[] =
  ["ONLINE", "OFFLINE", "READ_ONLY", "UNAVAILABLE", "DEGRADED"];

export class WriteValidationError extends Error {
  readonly code = "WRITE_INPUT_INVALID";
  readonly field: string;
  readonly reason: string;
  constructor(field: string, reason: string) {
    super(`WRITE_INPUT_INVALID: ${field} — ${reason}`);
    this.field = field;
    this.reason = reason;
  }
}

function required(value: unknown, field: string): string {
  if (typeof value !== "string" || value.trim().length === 0) {
    throw new WriteValidationError(field, "必填，且不能是空白");
  }
  return value.trim();
}

function oneOf<T extends string>(value: unknown, allowed: readonly T[], field: string): T {
  const hit = allowed.find((entry) => entry === value);
  if (!hit) {
    throw new WriteValidationError(field,
      `只接受 ${allowed.join(" | ")}，收到 ${JSON.stringify(value) ?? "空"}`);
  }
  return hit;
}

/* ------------------------------------------------------------------ 工作区 */

export const workspaceOps = {
  /** 在一个空目录上建工作区。root 由用户选，绝不预填开发根。 */
  initialize: (root: string, components?: Record<string, string>) => sendJson<Record<string, unknown>>(
    "POST", "/api/workspace/initialize",
    { body: components ? { root: required(root, "root"), components } : { root: required(root, "root") } }),

  /** 认领一个已经存在的工作区（换机器 / 换盘之后的那一步）。 */
  locate: (root: string) => sendJson<Record<string, unknown>>(
    "POST", "/api/workspace/locate", { body: { root: required(root, "root") } }),

  /** 把某一个组件（数据库 / Source Vault / 派生目录）指到用户选的位置。 */
  setComponent: (component: string, path: string) => sendJson<Record<string, unknown>>(
    "POST", "/api/workspace/component",
    { body: { component: required(component, "component"), path: required(path, "path") } }),

  verify: () => sendJson<Record<string, unknown>>("POST", "/api/workspace/verify"),
  backup: () => sendJson<Record<string, unknown>>("POST", "/api/workspace/backup"),
};

/* ------------------------------------------------------------------ 资料库 */

export const libraryOps = {
  register: (input: { root: string; name: string; library_type: LibraryType;
                      read_only?: boolean; priority?: number }) =>
    sendJson<Record<string, unknown>>("POST", "/api/libraries/register", {
      body: {
        root: required(input.root, "root"),
        name: required(input.name, "name"),
        library_type: oneOf(input.library_type, LIBRARY_TYPES, "library_type"),
        read_only: input.read_only ?? false,
        priority: input.priority ?? 0,
      },
    }),

  /** 认领一个自带 marker 的库（别的机器上拷来的盘）。 */
  discover: (root: string) => sendJson<Record<string, unknown>>(
    "POST", "/api/libraries/discover", { body: { root: required(root, "root") } }),

  verify: (library_id: string) => sendJson<Record<string, unknown>>(
    "POST", "/api/libraries/{library_id}/verify",
    { params: { library_id: required(library_id, "library_id") } }),

  /** 库搬家：身份是那一行记录，不是路径。 */
  updateRoot: (library_id: string, new_root: string) => sendJson<Record<string, unknown>>(
    "POST", "/api/libraries/{library_id}/root",
    { params: { library_id: required(library_id, "library_id") },
      body: { new_root: required(new_root, "new_root") } }),

  setStatus: (library_id: string, status: LibraryStatus, reason?: string) =>
    sendJson<Record<string, unknown>>("POST", "/api/libraries/{library_id}/status", {
      params: { library_id: required(library_id, "library_id") },
      body: { status: oneOf(status, LIBRARY_STATUSES, "status"), reason: reason ?? "" },
    }),
};

/* ------------------------------------------------------------------ 采集 */

export const acquisitionOps = {
  /** 只记录目的地，不做别的（PHASE L3.1 的语义；选目的地与执行是两件事）。 */
  assignTarget: (job_id: string, target_library_id: string) => sendJson<Record<string, unknown>>(
    "POST", "/api/acquisition/jobs/{job_id}/target",
    { params: { job_id: required(job_id, "job_id") },
      body: { target_library_id: required(target_library_id, "target_library_id") } }),

  /** 把已暂存的文件交给 Source Vault。target_library_id 不填就是不填——
   *  产品明确不替调用方挑目的地，前端也不许替它挑。 */
  importJob: (job_id: string, target_library_id?: string) => sendJson<Record<string, unknown>>(
    "POST", "/api/acquisition/import",
    { body: target_library_id
        ? { job_id: required(job_id, "job_id"), target_library_id: required(target_library_id, "target_library_id") }
        : { job_id: required(job_id, "job_id") } }),

  /** 两种形状含义不同：candidate_id 开新作业，job_id 执行已有作业（重试走这条，
   *  因为重试若开第二个作业就可以另挑一个目的地）。 */
  downloadByCandidate: (candidate_id: string) => sendJson<Record<string, unknown>>(
    "POST", "/api/acquisition/download",
    { body: { candidate_id: required(candidate_id, "candidate_id") } }),
  downloadByJob: (job_id: string) => sendJson<Record<string, unknown>>(
    "POST", "/api/acquisition/download",
    { body: { job_id: required(job_id, "job_id") } }),

  createGap: (input: { gap_type: string; description: string; subject: string;
                       dimension?: string; severity?: string }) =>
    sendJson<Record<string, unknown>>("POST", "/api/acquisition/gaps", {
      body: {
        gap_type: required(input.gap_type, "gap_type"),
        description: required(input.description, "description"),
        subject: required(input.subject, "subject"),
        ...(input.dimension ? { dimension: input.dimension } : {}),
        ...(input.severity ? { severity: input.severity } : {}),
      },
    }),
};

/* ------------------------------------------------------------------ 史料 */

/** 本地文件直接导入 Source Vault（P4 补的入口）。
 *
 *  后端约束（sources.py:33-49）：路径先过 `path_policy.evaluate_import_path`，
 *  只有落在**已注册的 PRIMARY/SOURCE 库、受控 staging、或显式受信目录**里的文件才允许导入；
 *  否则回 403 `SOURCE_IMPORT_PATH_NOT_ALLOWED`（拒绝里不带解析后的路径）。
 *  返回值是**同步结果**，不是作业：source_id / source_version_id / sha256 / vault_path 当场就有。
 */
export const sourceOps = {
  importFile: (input: {
    path: string; local_only?: boolean; privacy_class?: string; source_type?: string;
    language?: string; title?: string; license?: string;
  }) =>
    sendJson<{
      source_id: string; source_version_id: string; sha256: string; deduplicated: boolean;
      vault_path: string; privacy_class: string; import_root_kind: string;
      import_library_id: string | null;
    }>("POST", "/api/sources/import", {
      body: {
        path: required(input.path, "path"),
        local_only: input.local_only ?? true,
        ...(input.privacy_class ? { privacy_class: input.privacy_class } : {}),
        ...(input.source_type ? { source_type: input.source_type } : {}),
        ...(input.language ? { language: input.language } : {}),
        ...(input.title ? { title: input.title } : {}),
        ...(input.license ? { license: input.license } : {}),
      },
    }),
};

/* ------------------------------------------------------------------ 研究 */

export const researchOps = {
  createQuestion: (input: { question: string; scope_time?: string; scope_place?: string;
                            scope_entities?: string[]; status?: string }) =>
    sendJson<CreatedQuestion>("POST", "/api/research/questions", {
      body: {
        question: required(input.question, "question"),
        ...(input.scope_time ? { scope_time: input.scope_time } : {}),
        ...(input.scope_place ? { scope_place: input.scope_place } : {}),
        ...(input.scope_entities?.length ? { scope_entities: input.scope_entities } : {}),
        ...(input.status ? { status: input.status } : {}),
      },
    }),

  /** 注意：**不发** hypothesis_type。后端显式 422 拒它（"收了就丢"属假能力），
   *  前端替用户带上这个字段就等于制造一个必然失败的请求。 */
  addHypothesis: (input: { research_question_id: string; statement: string;
                           status?: string;
                           falsification_conditions?: string | string[] }) => {
    const conditions = (Array.isArray(input.falsification_conditions)
      ? input.falsification_conditions
      : String(input.falsification_conditions ?? '').split(/[\n;；]+/))
      .map((item) => item.trim()).filter(Boolean);
    return sendJson<Record<string, unknown>>("POST", "/api/research/hypotheses", {
      body: {
        // 发**数组**：后端不校验形状，字符串会被原样存回、把界面渲染打崩（实测过一次）。
        research_question_id: required(input.research_question_id, "research_question_id"),
        statement: required(input.statement, "statement"),
        ...(input.status ? { status: input.status } : {}),
        ...(conditions.length ? { falsification_conditions: conditions } : {}),
      },
    });
  },

  /** 记录一次研究运行。后端返回的主键叫 `research_run_id`（不是 run_id），界面照它显示与跳转。 */
  createRun: (input: { query: string; research_question_id?: string }) =>
    sendJson<{ research_run_id: string; snapshot_id: string; evidence_set_hash: string;
               claim_set_hash: string; observation_set_hash: string;
               generated_at: string | null }>("POST", "/api/research/runs", {
      body: {
        query: required(input.query, "query"),
        ...(input.research_question_id
          ? { research_question_id: input.research_question_id } : {}),
      },
    }),

  /** 比较两次运行。只读语义，但后端挂在 POST 上（body 里带两个 id）。 */
  diffRuns: (runA: string, runB: string) =>
    sendJson<Record<string, unknown>>("POST", "/api/research/runs/diff", {
      body: { run_a: required(runA, "run_a"), run_b: required(runB, "run_b") },
    }),
};

/* ------------------------------------------------------------------ 裁决 */

export const auditOps = {
  /** 人工纠偏是一条 override 记录，原始史料字节不动（后端在响应里自己这么说）。 */
  recordAdjudication: (input: { object_type: string; object_ref: string; action: string;
                                reason: string; before?: Record<string, unknown>;
                                after?: Record<string, unknown>; lock_level?: string }) =>
    sendJson<Record<string, unknown>>("POST", "/api/adjudications", {
      body: {
        object_type: required(input.object_type, "object_type"),
        object_ref: required(input.object_ref, "object_ref"),
        action: required(input.action, "action"),
        reason: required(input.reason, "reason"),
        before: input.before ?? {},
        after: input.after ?? {},
        ...(input.lock_level ? { lock_level: input.lock_level } : {}),
      },
    }),
};

/** Owner PHASE 2 第 2 条：后端没有创建研究项目的契约，只有库↔项目的绑定。
 *  这里显式登记为 UNAVAILABLE，界面据此**禁用**动作并说明原因，不做死按钮，
 *  也不用别的写操作假装能建项目。 */
export const UNAVAILABLE_OPERATIONS = [
  {
    operation: "创建研究项目",
    missing_contract: "POST /api/projects（或等价）",
    what_exists_instead: "POST /api/libraries/{library_id}/projects 只做库↔项目绑定，"
      + "项目本身要靠 ACTIVE_PROJECT / HCIS_PROJECT_ID 的环境口径存在",
    level_a_change_required: "待评估：项目身份涉及封板契约",
    owner_approval_required: true,
  },
  {
    operation: "新建 / 编辑 Claim（史料主张）",
    missing_contract: "POST/PATCH /api/claims —— 需要 source_location_id、text_layer_id、"
      + "subject_ref、predicate、object_json、epistemic_status、confidence",
    what_exists_instead: "Claim 只由 CLAIM 阶段的流水线生成（services/knowledge.py）；"
      + "界面只读，人工意见走 POST /api/adjudications 记录，不改写 Claim 本身",
    level_a_change_required: "是：Claim 模型在 domain/models.py（Level-A 封板）",
    owner_approval_required: true,
  },
  {
    operation: "新建 Evidence（证据）",
    missing_contract: "POST /api/evidence —— 需要 evidence_type、claim_id/observation_id/"
      + "fact_candidate_id/source_relation_id、confidence",
    what_exists_instead: "Evidence 由认识论服务在流水线里生成（services/epistemics.py）；"
      + "GET /api/evidence/{id} 只读",
    level_a_change_required: "是：Evidence 模型在 domain/models.py（Level-A 封板）",
    owner_approval_required: true,
  },
  {
    operation: "新建 Observation（结构化观测）",
    missing_contract: "POST /api/datasets/observations —— 需要 source_location_id、variable、"
      + "original_value_json、parsed_value_json、单位/定义/时间/地点/群体、observation_type、"
      + "coverage、uncertainty_json、confidence",
    what_exists_instead: "Observation 由结构化流水线生成（services/observations.py）；"
      + "界面只读 GET /api/datasets/{id}/observations",
    level_a_change_required: "是：Observation 模型在 domain/models.py（Level-A 封板）",
    owner_approval_required: true,
  },
  {
    operation: "改 FactCandidate 状态（把 Claim 提升为 Fact）",
    missing_contract: "POST /api/fact_candidates/{id}/status —— 需要 status、confidence、"
      + "method_version 与一次可审计的裁决引用",
    what_exists_instead: "FactCandidate.status 只由 reconstruct_facts(FACT 阶段)写"
      + "（services/epistemics.py:146-199）；POST /api/adjudications 只记录裁决，"
      + "**不会**改 FactCandidate，也不会把 Claim 提升为 Fact",
    level_a_change_required: "是：FactCandidate 模型在 domain/models.py（Level-A 封板）",
    owner_approval_required: true,
  },
  {
    operation: "新建 Interpretation（代理诠释）",
    missing_contract: "POST /api/interpretations —— 需要 proxy_observation_id、target_variable、"
      + "interpretation_method、assumptions_json、value_json、confidence、uncertainty_json、"
      + "status、model_version、prompt_version",
    what_exists_instead: "ProxyInterpretation 由结构化观测服务生成；"
      + "GET /api/datasets/... 只读",
    level_a_change_required: "否：模型在 domain/models_ext.py；但需要新的路由与服务",
    owner_approval_required: true,
  },
  {
    operation: "新建因果关系（CausalRelation）",
    missing_contract: "POST /api/causal/relations —— 需要 cause_ref、effect_ref、causal_type、"
      + "lag、mechanism、assumptions_json、confidence、counterevidence_refs_json、enabled；"
      + "目前连 GET 都没有",
    what_exists_instead: "模型在场（domain/models_ext.py:654）但没有任何路由；"
      + "图谱里的边来自派生重算，不是人工因果判断",
    level_a_change_required: "否：模型在 models_ext.py；需要新路由并定义审计语义",
    owner_approval_required: true,
  },
] as const;
