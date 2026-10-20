import { useMemo } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Badge } from '@/components/ui/badge';
import { EmptyState, GapNote, Panel, ProvenanceTag } from '@/components/histora/primitives';
import {
  api,
  type HypothesisEvidence,
  type HypothesisRow,
  type ResearchQuestionDetail,
} from '@/api/client';
import { classifyHypothesisRefs, hypothesisStatements, useRemote, type RefResolution } from '@/api/live';
import { cn } from '@/lib/utils';

/* ==========================================================================
   RQWorkspace —— 竞争假说并置，不裁决。
   每条假说必须同时给出：支持 / 反证 / 缺失 / 独立簇 / 证伪条件。
   Phase E：全部字段来自 GET /api/research/questions(/{id})，界面不补任何数。
   ========================================================================== */

const BUCKETS = ['supporting', 'contradicting', 'missing'] as const;
const ALL_BUCKETS = [...BUCKETS, 'alternative_hypotheses'] as const;

const cov = (c: string) =>
  c === 'LOW' ? 'text-chipdisputed' : c === 'MEDIUM' ? 'text-chipobserve' : c === 'HIGH' ? 'text-chipsupport' : 'text-gap';

const refCls: Record<RefResolution['kind'], string> = {
  evidence: 'text-chipsupport',
  claim: 'text-chipobserve',
  fact_candidate: 'text-chipdisputed',
  observation: 'text-chipobserve',
  alternative_hypothesis: 'text-accentline',
  resolving: 'text-t4',
  unresolvable: 'text-gap',
};

const REF_LABEL: Record<RefResolution['kind'], string> = {
  evidence: '证据行',
  claim: '主张',
  fact_candidate: '事实候选',
  observation: '观测',
  alternative_hypothesis: '竞争假说',
  resolving: '解析中',
  unresolvable: '无法解析',
};

const refsOf = (evidence: HypothesisEvidence | null, bucket: (typeof ALL_BUCKETS)[number]): string[] =>
  (evidence?.[bucket] ?? []).filter((r): r is string => typeof r === 'string');

function ScopeValue({ value }: { value: unknown }) {
  if (value === null || value === undefined || value === '') return <span className="text-gap">未记录</span>;
  if (Array.isArray(value)) return <>{value.map((v, i) => <span key={i} className="mr-1">{String(v)}</span>)}</>;
  if (typeof value === 'object') {
    const entries = Object.entries(value as Record<string, unknown>);
    if (!entries.length) return <span className="text-gap">未记录</span>;
    return <>{entries.map(([k, v]) => <span key={k} className="mr-2">{k}={String(v)}</span>)}</>;
  }
  return <>{String(value)}</>;
}

function RefList({ resolutions }: { resolutions: RefResolution[] }) {
  if (!resolutions.length) return <div className="text-[11px] text-t4">（无记录）</div>;
  return (
    <ul className="flex flex-col gap-1">
      {resolutions.map((r) => (
        <li key={r.ref} className="flex items-baseline gap-1.5 text-[11px]">
          <span className={cn('readout shrink-0', refCls[r.kind])}>{REF_LABEL[r.kind]}</span>
          <span className="truncate font-mono text-[10.5px] text-t2" title={r.ref}>
            {r.kind === 'alternative_hypothesis' && r.detail ? r.detail : r.ref}
          </span>
          {'detail' in r && r.detail && r.kind !== 'alternative_hypothesis' ? (
            <span className="shrink-0 text-t4">{r.detail}</span>
          ) : null}
          {r.kind === 'unresolvable' ? (
            <span className="shrink-0 text-gap" title={r.tried.join(' | ')}>
              断点：{r.tried.length} 处 404/错误
            </span>
          ) : null}
        </li>
      ))}
    </ul>
  );
}

function HypothesisCard({
  hypothesis,
  refMap,
  resolving,
}: {
  hypothesis: HypothesisRow;
  refMap: Record<string, RefResolution>;
  resolving: boolean;
}) {
  const evidence = hypothesis.evidence;
  const evaluation = evidence?.last_evaluation ?? null;
  const alternatives = refsOf(evidence, 'alternative_hypotheses');
  const pick = (refs: string[]) =>
    refs.map((r) => refMap[r] ?? { ref: r, kind: resolving ? 'resolving' : 'unresolvable', tried: resolving ? ['解析中'] : ['尚未解析'] } as RefResolution);

  return (
    <article className="flex flex-col gap-2 border border-line bg-sunken p-2.5">
      <div className="flex items-baseline gap-2">
        <h3 className="text-[13.5px] leading-snug text-t1">{hypothesis.statement}</h3>
      </div>
      <div className="readout text-[10px] text-t4" title={hypothesis.id}>
        {hypothesis.id} · status <b className="text-t2">{hypothesis.status}</b>
      </div>
      <dl className="grid grid-cols-2 gap-x-3 gap-y-1 text-[11.5px]">
        <dt className="text-t4">支持</dt><dd className="readout text-chipsupport">{refsOf(evidence, 'supporting').length}</dd>
        <dt className="text-t4">反证</dt><dd className="readout text-chipoppose">{refsOf(evidence, 'contradicting').length}</dd>
        <dt className="text-t4">缺失</dt><dd className="readout text-chipdisputed">{refsOf(evidence, 'missing').length}</dd>
        <dt className="text-t4">独立支持簇</dt>
        <dd className="readout text-t2">{evaluation ? evaluation.independent_support_clusters : <span className="text-gap">未评估</span>}</dd>
        <dt className="text-t4">独立反证簇</dt>
        <dd className="readout text-t2">{evaluation ? evaluation.independent_contradicting_clusters : <span className="text-gap">未评估</span>}</dd>
        <dt className="text-t4">评估结论</dt>
        <dd className={cn('readout', evaluation ? cov(evaluation.status) || 'text-t2' : 'text-gap')}>
          {evaluation ? evaluation.status : <span className="text-gap">未评估</span>}
        </dd>
      </dl>
      {evaluation ? (
        <div className="readout text-[10px] text-t4">
          评估于 {evaluation.evaluated_at} · confidence {evaluation.confidence}
          <ProvenanceTag p={{ kind: 'derived', ref: 'Hypothesis.evidence_json.last_evaluation' }} />
        </div>
      ) : null}

      <div className="flex flex-col gap-1.5 border-t border-line pt-1.5">
        {BUCKETS.map((bucket) => (
          <div key={bucket}>
            <div className="readout text-[10px] text-t4">
              {bucket === 'supporting' ? '支持引用' : bucket === 'contradicting' ? '反证引用' : '缺失引用'}
            </div>
            <RefList resolutions={pick(refsOf(evidence, bucket))} />
          </div>
        ))}
        {alternatives.length ? (
          <div>
            <div className="readout text-[10px] text-accentline">竞争假说（按真实假说行解析，不是解析失败）</div>
            <RefList resolutions={pick(alternatives)} />
          </div>
        ) : null}
      </div>

      <div className="mt-auto border-t border-line pt-1.5">
        <span className="readout text-[10px] text-gap">证伪条件：</span>
        {hypothesis.falsification_conditions?.length ? (
          <ul className="flex flex-col gap-0.5 text-[11px] leading-relaxed text-t3">
            {hypothesis.falsification_conditions.map((c, i) => <li key={i}>{c}</li>)}
          </ul>
        ) : (
          <span className="text-[11px] text-gap">未记录</span>
        )}
      </div>
    </article>
  );
}

export function RQWorkspace() {
  const { id } = useParams();
  const questions = useRemote(() => api.researchQuestions(), [], (d) => d.questions.length === 0);
  const rqId = id ?? questions.data?.questions[0]?.id ?? null;

  const detail = useRemote(
    () => (rqId ? api.researchQuestion(rqId) : Promise.reject(new Error('NO_QUESTION_ID'))),
    [rqId],
  );
  const view: ResearchQuestionDetail | null = detail.data;

  const allRefs = useMemo(() => {
    const refs: string[] = [];
    for (const h of view?.hypotheses ?? []) {
      for (const bucket of BUCKETS) refs.push(...refsOf(h.evidence, bucket));
      refs.push(...refsOf(h.evidence, 'alternative_hypotheses'));
    }
    return Array.from(new Set(refs));
  }, [view]);

  // 作用域投影用来判定每条 ref 的真实类别：不靠逐个 404 探测（那会在加载期
  // 造出一串与缺陷无关的 404，界面也分不清"真断了"和"我在猜"）
  const scoped = useRemote(
    () => (rqId ? api.graph({ research_question_id: rqId, hops: 1 }) : Promise.reject(new Error('NO_QUESTION_ID'))),
    [rqId],
  );
  const resolutions = useMemo(
    () => classifyHypothesisRefs(allRefs, {
      hypotheses: hypothesisStatements(view),
      nodes: scoped.data?.nodes,
      alternativeRefs: scoped.data?.alternative_hypothesis_refs,
      unresolvedRefs: scoped.data?.unresolved_refs,
    }),
    [allRefs, view, scoped.data],
  );
  const refMap = useMemo(
    () => Object.fromEntries(resolutions.map((r) => [r.ref, r])) as Record<string, RefResolution>,
    [resolutions],
  );

  if (questions.state === 'loading' || detail.state === 'loading') {
    return <div className="p-3 text-[12px] text-t3">正在读取真实研究问题…</div>;
  }

  if (questions.state === 'error' || questions.state === 'empty') {
    return (
      <div className="p-3">
        <Panel title="研究问题不可读">
          <EmptyState kind={questions.state === 'empty' ? 'EMPTY_IN_DB' : 'NOT_QUERIED'} />
          <p className="mt-2 text-[11.5px] text-t3">
            {questions.state === 'error'
              ? `GET /api/research/questions → ${questions.status ?? '网络失败'} ${questions.code ?? ''}：${questions.detail ?? ''}`
              : 'research_questions 表为空：本工作区还没有登记研究问题。界面不生成示例问题。'}
          </p>
        </Panel>
      </div>
    );
  }

  if (detail.state === 'error') {
    return (
      <div className="p-3">
        <Panel title={`研究问题 ${rqId ?? ''} 读取失败`}>
          <p className="text-[11.5px] text-gap">
            GET /api/research/questions/{'{id}'} → HTTP {detail.status ?? '网络失败'} · code={detail.code ?? '—'}
          </p>
          <p className="mt-1 text-[11.5px] text-t3">{detail.detail}</p>
        </Panel>
      </div>
    );
  }

  const coverageTotal = Object.values(view?.coverage_summary ?? {}).reduce((a, b) => a + b, 0);

  return (
    <div className="flex flex-col gap-3 p-3">
      <header className="panel-l1 px-3 py-2.5">
        <div className="flex items-start gap-3">
          <div className="min-w-0">
            <nav className="flex items-center gap-2 text-[11.5px] text-t3">
              <Link to="/" className="text-accentline hover:underline">SPHERE</Link>
              <span className="text-edgeweak">›</span>
              <span>研究问题</span>
              <span className="text-edgeweak">›</span>
              <span className="truncate font-mono text-[10.5px] text-t2" title={rqId ?? ''}>{rqId}</span>
            </nav>
            <h1 className="mt-1 text-[20px] font-medium text-t1">{view?.question}</h1>
            <div className="readout mt-1 flex flex-wrap items-center gap-3 text-[10.5px] text-t3">
              <span>状态 <b className="text-t1">{view?.status}</b></span>
              <span>时 <ScopeValue value={view?.scope_json?.time} /></span>
              <span>地 <ScopeValue value={view?.scope_json?.place} /></span>
              <span>实体 <ScopeValue value={view?.scope_json?.entities} /></span>
              <span>假说 {view?.hypotheses.length ?? 0}</span>
              <span>缺口 <b className="text-t1">{view?.open_gaps ?? '未记录'}</b></span>
              <span>关联 Run {(view?.research_run_ids.length ?? 0) > 0 ? view?.research_run_ids.length : '无'}</span>
              <ProvenanceTag p={{ kind: 'endpoint', ref: 'GET /api/research/questions/{id}' }} />
            </div>
          </div>
          <div className="ml-auto flex shrink-0 items-center gap-2">
            <Badge variant="outline" className="readout border-line-strong text-t3">并置不裁决</Badge>
          </div>
        </div>
        {view?.research_run_ids.length ? (
          <div className="mt-2 flex flex-wrap gap-1.5">
            {view.research_run_ids.map((runId) => (
              <Link
                key={runId}
                to={`/runs/${runId}`}
                className="readout border border-line-strong px-2 py-0.5 text-[10.5px] text-t3 hover:border-accentline hover:text-t1"
                title={runId}
              >
                RUN {runId.slice(0, 8)}
              </Link>
            ))}
          </div>
        ) : null}
      </header>

      <div className="grid grid-cols-[minmax(0,1fr)_340px] gap-3">
        <Panel title={`竞争假说（${view?.hypotheses.length ?? 0} 条）`}
          meta={<span className="readout text-[10px] text-t4">后端在问题详情内嵌 hypotheses</span>}>
          {!view?.hypotheses.length ? (
            <EmptyState kind="EMPTY_IN_DB" />
          ) : (
            <div className="grid grid-cols-2 gap-2.5 xl:grid-cols-3">
              {view.hypotheses.map((h) => (
                <HypothesisCard key={h.id} hypothesis={h} refMap={refMap}
                  resolving={scoped.state === 'loading'} />
              ))}
            </div>
          )}
          {scoped.state === 'error' ? (
            <p className="mt-2 text-[11px] text-gap">
              作用域投影不可读（HTTP {scoped.status ?? '网络失败'} · {scoped.code ?? '—'}）——
              引用仍按真实字符串显示，类别标为无法判定。
            </p>
          ) : null}
          <p className="mt-2.5 text-[11px] leading-relaxed text-t3">
            系统<b className="text-t2">不输出"最可能假说"的单一分数</b>：
            覆盖与独立性不足以排序时，任何排序都是伪造的结论。
          </p>
        </Panel>

        <aside className="flex flex-col gap-3">
          <Panel title="本问题的覆盖摘要">
            {coverageTotal ? (
              <div className="flex flex-col gap-1.5">
                {Object.entries(view?.coverage_summary ?? {}).map(([level, count]) => (
                  <div key={level} className="flex items-baseline justify-between gap-2 text-[11.5px]">
                    <span className={cn('readout', cov(level))}>{level}</span>
                    <span className="readout text-t1">{count}</span>
                  </div>
                ))}
                <div className="readout mt-1 text-[10px] text-gap">
                  口径提示：coverage_summary 统计的是全库 CoverageCell，不是本问题作用域（GAP-E24）
                </div>
              </div>
            ) : (
              <EmptyState kind="EMPTY_IN_DB" />
            )}
          </Panel>

          <Panel title="本问题当前的硬限制">
            <div className="flex flex-col gap-2">
              <GapNote id="G-CV1" />
              <GapNote id="G-C1" />
              <GapNote id="G-H1" />
            </div>
          </Panel>

          <Panel title="关联视图">
            <div className="flex flex-col gap-1.5">
              <Link to="/" className="readout border border-accentline bg-selection/35 px-2.5 py-1.5 text-[11.5px] text-accentline">在球上查看此作用域</Link>
              <Link to="/timeline" className="readout border border-line-strong px-2.5 py-1.5 text-[11.5px] text-t2 hover:border-accentline hover:text-t1">时间轴（含取年失败）</Link>
              <Link to="/coverage" className="readout border border-line-strong px-2.5 py-1.5 text-[11.5px] text-t2 hover:border-accentline hover:text-t1">覆盖与缺口矩阵</Link>
              <Link to="/conflicts" className="readout border border-line-strong px-2.5 py-1.5 text-[11.5px] text-t2 hover:border-accentline hover:text-t1">冲突组（并存不裁决）</Link>
              <Link to="/entities" className="readout border border-line-strong px-2.5 py-1.5 text-[11.5px] text-t2 hover:border-accentline hover:text-t1">实体清单</Link>
            </div>
          </Panel>
        </aside>
      </div>
    </div>
  );
}
