/* 真实数据层：把后端响应投影成界面可用的对象，并且只投影后端真的给了的东西。
 *
 * 规则（Owner §2）：允许合成布局（球面角度、半径、alpha、动画），
 * 禁止合成历史知识（名称、纪年、置信、来源数、簇数、关系、地理）。
 * 因此本文件里每一个字段都要能说出它来自哪个响应键；取不到就是 null，
 * 由界面渲染成「未记录 / 未计算 / 不可达」，绝不填猜测值。
 */
import { useCallback, useEffect, useRef, useState } from 'react';

import {
  ApiError,
  type GraphPayload,
  type ResearchQuestionDetail,
  type TimelineItem,
} from './client';

/* ---------------------------------------------------------------- 状态外壳 */

export type RemoteState = 'loading' | 'ok' | 'empty' | 'error';

export interface Remote<T> {
  state: RemoteState;
  data: T | null;
  /** 出错时保留真实 HTTP 状态码与后端 code，界面要显示它而不是显示假数据 */
  status: number | null;
  code: string | null;
  detail: string | null;
  reload: () => void;
}

export function useRemote<T>(loader: () => Promise<T>, deps: unknown[], isEmpty?: (data: T) => boolean): Remote<T> {
  const [state, setState] = useState<{ remote: Remote<T> }>({
    remote: { state: 'loading', data: null, status: null, code: null, detail: null, reload: () => {} },
  });
  const seq = useRef(0);
  const load = loader;

  const run = useCallback(() => {
    const ticket = ++seq.current;
    setState((prev) => ({ remote: { ...prev.remote, state: 'loading', status: null, code: null, detail: null } }));
    load()
      .then((data) => {
        if (ticket !== seq.current) return;
        setState({
          remote: {
            state: isEmpty?.(data) ? 'empty' : 'ok',
            data,
            status: 200,
            code: null,
            detail: null,
            reload: run,
          },
        });
      })
      .catch((error: unknown) => {
        if (ticket !== seq.current) return;
        const apiError = error instanceof ApiError ? error : null;
        setState({
          remote: {
            state: 'error',
            data: null,
            status: apiError?.status ?? null,
            code: apiError?.code ?? (error instanceof Error ? error.name : 'UNKNOWN'),
            detail: detailText(apiError?.detail ?? null) ?? String(error),
            reload: run,
          },
        });
      });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  useEffect(() => {
    run();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [run]);

  return state.remote;
}

/** 只在没有值时才用；值存在时绝不替换，避免把 0 当成缺失 */
export const absentOrNull = (v: string | null | undefined): string | null =>
  v === null || v === undefined || v === '' ? null : v;

/* ------------------------------------------------------------ 球体真实投影 */

/** 只有这些 kind 是历史知识对象；DERIVED/UPSTREAM 只是依赖边端点，不是对象 */
export const KNOWLEDGE_KINDS = [
  'CLAIM',
  'OBSERVATION',
  'FACT_CANDIDATE',
  'EVIDENCE',
  'ENTITY',
  'EVENT',
  'MENTION',
  'ALIAS',
  'SOURCE',
  'SOURCE_VERSION',
  'LOCATION',
] as const;

export type KnowledgeKind = (typeof KNOWLEDGE_KINDS)[number];

export interface SphereObject {
  refId: string;
  nodeId: string;
  kind: KnowledgeKind;
  /** 真实标签（来自行本身或时间线条目）；null 表示后端没给名称 */
  label: string | null;
  labelOrigin: 'graph' | 'timeline' | null;
  status: string | null;
  confidence: number | null;
  /** 只有换算过的纪年才算数；没有就是未纪年，不猜 */
  year: number | null;
  timeStatus: string | null;
  place: string | null;
  versionId: string | null;
  locationId: string | null;
}

export interface SphereRelation {
  from: string;
  to: string;
  relation: string;
  confidence: number | null;
}

export interface SphereView {
  objects: SphereObject[];
  relations: SphereRelation[];
  /** 视图截断是布局决定，必须报出真实总数，不能让界面冒充全库 */
  populationNodes: number;
  populationEdges: number;
  truncated: boolean;
  kinds: Record<string, number>;
  unlabeled: number;
  undated: number;
  scope: {
    researchQuestionId?: string;
    hops?: number;
    seedCount?: number;
    seedsInProjection?: number;
    unresolvedRefs?: string[];
    alternativeHypothesisRefs?: string[];
    reason?: string | null;
  };
  projection: { engine: string; derivedAt: string | null; rebuildRequired: boolean; snapshotStatus: string | null };
}

/** node_id 可能带 "<类>:" 前缀；路由只认裸行 id，所以一律用 ref_id，不剥前缀猜测 */
const refOf = (node: { ref_id?: string | null; node_id: string }): string | null =>
  node.ref_id ? node.ref_id : null;

const isPlaceholderLabel = (label: string | null | undefined, kind: string): boolean =>
  !label || label === kind || label === 'UNRESOLVED_REF';

export function projectSphere(
  payload: GraphPayload,
  timeline: TimelineItem[],
  cap: number,
): SphereView {
  const byRef = new Map<string, TimelineItem>();
  for (const item of timeline) if (item.ref_id) byRef.set(item.ref_id, item);

  const objects: SphereObject[] = [];
  const kinds: Record<string, number> = {};
  let unlabeled = 0;
  let undated = 0;

  for (const node of payload.nodes) {
    const kind = node.kind as KnowledgeKind;
    if (!KNOWLEDGE_KINDS.includes(kind)) continue;
    const refId = refOf(node);
    if (!refId) continue; // 连裸行 id 都没有的对象不进球
    const timed = byRef.get(refId);
    const graphLabel = isPlaceholderLabel(node.label, node.kind) ? null : (node.label as string);
    const timelineLabel = timed && !isPlaceholderLabel(timed.label, kind) ? timed.label : null;
    const label = graphLabel ?? timelineLabel;
    if (!label) unlabeled += 1;
    const year = timed?.year ?? null;
    if (year === null) undated += 1;
    objects.push({
      refId,
      nodeId: node.node_id,
      kind,
      label,
      labelOrigin: graphLabel ? 'graph' : timelineLabel ? 'timeline' : null,
      status: node.status ?? (typeof node.attributes?.epistemic_status === 'string' ? node.attributes.epistemic_status : null),
      confidence: typeof node.attributes?.confidence === 'number' ? node.attributes.confidence : null,
      year,
      timeStatus: timed?.time_status ?? null,
      place: timed?.place ?? null,
      versionId: timed?.version_id ?? null,
      locationId: timed?.location_id ?? null,
    });
    kinds[kind] = (kinds[kind] ?? 0) + 1;
  }

  // 截断顺序必须是确定的，否则每次刷新球都在换对象；这里按 (kind, ref_id) 字典序
  objects.sort((a, b) => (a.kind === b.kind ? a.refId.localeCompare(b.refId) : a.kind.localeCompare(b.kind)));
  const shown = objects.slice(0, cap);
  const shownRefs = new Set(shown.map((o) => o.refId));

  const relations: SphereRelation[] = [];
  for (const edge of payload.edges) {
    const relation = edge.relation || edge.edge_type;
    if (!relation || relation === 'UNKNOWN') continue;
    const a = edge.source ?? edge.from;
    const b = edge.target ?? edge.to;
    if (!a || !b) continue;
    // 边的两端也要是真实对象；端点解析不到的边不进球（不是"画一条线"的问题，是它连的不是对象）
    const fromRef = payload.nodes.find((n) => n.node_id === a)?.ref_id;
    const toRef = payload.nodes.find((n) => n.node_id === b)?.ref_id;
    if (!fromRef || !toRef) continue;
    if (!shownRefs.has(fromRef) || !shownRefs.has(toRef)) continue;
    relations.push({
      from: fromRef,
      to: toRef,
      relation,
      confidence: typeof edge.confidence === 'number' && edge.confidence > 0 ? edge.confidence : null,
    });
  }

  return {
    objects: shown,
    relations,
    populationNodes: payload.node_count,
    populationEdges: payload.edge_count,
    truncated: objects.length > shown.length,
    kinds,
    unlabeled,
    undated,
    scope: {
      researchQuestionId: payload.research_question_id,
      hops: payload.hops,
      seedCount: payload.seed_count,
      seedsInProjection: payload.seeds_in_projection,
      unresolvedRefs: payload.unresolved_refs,
      alternativeHypothesisRefs: payload.alternative_hypothesis_refs,
      reason: payload.reason,
    },
    projection: {
      engine: payload.projection_engine,
      derivedAt: payload.derived_at,
      rebuildRequired: payload.rebuild_required,
      snapshotStatus: payload.snapshot_status,
    },
  };
}

/* ------------------------------------------------- 假说证据引用的真实分类 */

export type RefResolution =
  | { ref: string; kind: 'alternative_hypothesis'; detail: string | null }
  | { ref: string; kind: 'evidence'; detail: string | null; originKind: string | null }
  | { ref: string; kind: 'claim'; detail: string | null; status: string | null }
  | { ref: string; kind: 'fact_candidate'; detail: string | null; status: string | null }
  | { ref: string; kind: 'observation'; detail: string | null }
  /** 解析尚未完成时的显式状态：界面不许把它显示成"无法解析" */
  | { ref: string; kind: 'resolving'; tried: [] }
  /** 每条 404 都要留下断在哪一步，界面显示"引用无法解析 + 真实 id" */
  | { ref: string; kind: 'unresolvable'; tried: string[] };

/** 后端 detail 是对象；界面要一行可读文本，所以取它真实存在的键，取不到就整段序列化 */
function detailText(detail: Record<string, unknown> | null): string | null {
  if (!detail) return null;
  for (const key of ['message', 'reason', 'detail', 'code']) {
    const value = detail[key];
    if (typeof value === 'string' && value) return value;
  }
  return JSON.stringify(detail).slice(0, 240);
}

/**
 * 假说卡里的每条引用都要按真实表解析。`alternative_hypotheses` 存的是假说行 id，
 * 不是"解析失败"——这一点先前被量具自己误报过，必须按名区分。
 *
 * 分类依据只用真实响应：本问题的假说行 + 该问题作用域的图投影（节点 kind/ref_id）
 * + 后端自己声明的 unresolved_refs / alternative_hypothesis_refs。
 * 不靠"逐个 404 探测"：那会让页面加载期产生一串与缺陷无关的 404，
 * 界面也无法区分"这里真的断了"和"我只是在猜类型"。
 */
export function classifyHypothesisRefs(
  refs: string[],
  scope: {
    hypotheses?: Record<string, string>;
    nodes?: GraphPayload['nodes'];
    alternativeRefs?: string[];
    unresolvedRefs?: string[];
  },
): RefResolution[] {
  const nodeKind = new Map<string, string>();
  for (const node of scope.nodes ?? []) {
    const ref = node.ref_id ? node.ref_id : null;
    if (ref && !nodeKind.has(ref)) nodeKind.set(ref, node.kind);
  }
  const alternative = new Set([...(scope.alternativeRefs ?? []), ...Object.keys(scope.hypotheses ?? {})]);
  const unresolved = new Set(scope.unresolvedRefs ?? []);

  return refs.map((ref): RefResolution => {
    if (alternative.has(ref)) {
      return { ref, kind: 'alternative_hypothesis', detail: scope.hypotheses?.[ref] ?? null };
    }
    const kind = nodeKind.get(ref);
    switch (kind) {
      case 'CLAIM': {
        const node = (scope.nodes ?? []).find((n) => n.ref_id === ref);
        const status = typeof node?.attributes?.epistemic_status === 'string' ? node.attributes.epistemic_status : null;
        return { ref, kind: 'claim', detail: node?.label && node.label !== 'CLAIM' ? node.label : null, status };
      }
      case 'EVIDENCE':
        return { ref, kind: 'evidence', detail: null, originKind: 'EVIDENCE' };
      case 'OBSERVATION':
        return { ref, kind: 'observation', detail: null };
      case 'FACT_CANDIDATE': {
        const node = (scope.nodes ?? []).find((n) => n.ref_id === ref);
        return { ref, kind: 'fact_candidate', detail: null, status: node?.status ?? null };
      }
      default:
        break;
    }
    if (unresolved.has(ref)) {
      return { ref, kind: 'unresolvable', tried: ['后端作用域解析：该 id 不在任何知识表里（unresolved_refs）'] };
    }
    return {
      ref,
      kind: 'unresolvable',
      tried: ['不在本问题作用域的图投影节点里，也未列入 alternative_hypothesis_refs'],
    };
  });
}

export function hypothesisStatements(detail: ResearchQuestionDetail | null): Record<string, string> {
  const map: Record<string, string> = {};
  for (const h of detail?.hypotheses ?? []) map[h.id] = h.statement;
  return map;
}
