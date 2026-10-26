import { useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { EmptyState, GapNote, Panel, ProvenanceTag } from '@/components/histora/primitives';
import {
  api,
  type HypothesisEvidence,
  type HypothesisRow,
  type ResearchQuestionDetail,
} from '@/api/client';
import { classifyHypothesisRefs, hypothesisStatements, useRemote, type RefResolution } from '@/api/live';
import { researchOps, type CreatedQuestion } from '@/api/writeOps';
import { WriteButton, WriteOutcome, useWrite } from '@/flows/shared/writeAction';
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

/** 证伪条件在库里可能是数组，也可能是早期客户端写进去的字符串（后端不校验形状）。
 *  这里统一归一，**不因为形状不对就把整页打崩** —— 那次是实测到的一次白屏。 */
const conditionsOf = (value: unknown): string[] => {
  if (Array.isArray(value)) return value.map((item) => String(item)).filter((s) => s.trim());
  if (typeof value === 'string') {
    return value.split(/[\n;；]+/).map((s) => s.trim()).filter(Boolean);
  }
  return [];
};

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
  const conditions = conditionsOf(hypothesis.falsification_conditions);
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
        {conditions.length ? (
          <ul className="flex flex-col gap-0.5 text-[11px] leading-relaxed text-t3">
            {conditions.map((c, i) => <li key={i}>{c}</li>)}
          </ul>
        ) : (
          <span className="text-[11px] text-gap">未记录</span>
        )}
      </div>
    </article>
  );
}

/** 登记一条真研究问题（PHASE 2 工作流 8）。
 *  成功之后**导航到新建那条**，让地址栏与内容一致 —— 停在原地会让人以为没写成。 */
function CreateQuestionForm({ onCreated }: { onCreated: () => void }) {
  const navigate = useNavigate();
  const [question, setQuestion] = useState('');
  const [scopeTime, setScopeTime] = useState('');
  const [scopePlace, setScopePlace] = useState('');
  const write = useWrite<CreatedQuestion>();

  return (
    <Panel title="登记一条研究问题"
           meta={<span className="readout text-[10px] text-t4">POST /api/research/questions</span>}>
      <div className="flex flex-col gap-2">
        <label className="flex flex-col gap-1 text-[11.5px] text-t2">
          <span className="text-t3">问题（必填）</span>
          <Textarea value={question} onChange={(e) => setQuestion(e.target.value)} rows={2}
                    className="text-[12px]" placeholder="例如 15 世纪江南粮价波动的驱动因素是什么" />
        </label>
        <div className="grid grid-cols-2 gap-2">
          <label className="flex flex-col gap-1 text-[11.5px] text-t2">
            <span className="text-t3">时间作用域（可空）</span>
            <Input value={scopeTime} onChange={(e) => setScopeTime(e.target.value)}
                   className="readout text-[11.5px]" placeholder="例如 1400-1500" />
          </label>
          <label className="flex flex-col gap-1 text-[11.5px] text-t2">
            <span className="text-t3">地点作用域（可空）</span>
            <Input value={scopePlace} onChange={(e) => setScopePlace(e.target.value)}
                   className="text-[11.5px]" placeholder="例如 江南" />
          </label>
        </div>
        <p className="text-[10.5px] leading-relaxed text-t4">
          留空就是留空：不发 <span className="readout">scope_time</span> 这个键，
          也不会替用户填一个默认年代。后端会把它记成 null，界面显示"未记录"。
        </p>
        <WriteButton label="登记这个问题" state={write.state}
                     blockedReason={question.trim() ? null : '问题文本还没填'}
                     onSubmit={async () => {
                       const created = await write.run(() => researchOps.createQuestion({
                         question,
                         ...(scopeTime.trim() ? { scope_time: scopeTime.trim() } : {}),
                         ...(scopePlace.trim() ? { scope_place: scopePlace.trim() } : {}),
                       }), 'POST /api/research/questions');
                       if (created?.research_question_id) {
                         onCreated();
                         navigate(`/rq/${encodeURIComponent(created.research_question_id)}`);
                       }
                     }} />
        <WriteOutcome state={write.state}
                      describe={(d) => `${d.research_question_id} · ${d.status}`} />
      </div>
    </Panel>
  );
}

/** 给当前问题加一条假说（PHASE 2 工作流 8 的第二段）。
 *  **不发** hypothesis_type：后端显式 422 拒它（"收了就丢"属假能力），
 *  带上它等于替用户造一个必然失败的请求。 */
function AddHypothesisForm({ questionId, onCreated }: {
  questionId: string | null;
  onCreated: () => void;
}) {
  const [statement, setStatement] = useState('');
  const [falsification, setFalsification] = useState('');
  const write = useWrite<Record<string, unknown>>();

  return (
    <div className="mt-3 flex flex-col gap-2 border-t border-line/70 pt-2.5">
      <h4 className="text-[12px] text-t1">加一条假说</h4>
      <label className="flex flex-col gap-1 text-[11.5px] text-t2">
        <span className="text-t3">陈述（必填）</span>
        <Textarea value={statement} onChange={(e) => setStatement(e.target.value)} rows={2}
                  className="text-[12px]" placeholder="例如 粮价波动主要由漕运中断驱动" />
      </label>
      <label className="flex flex-col gap-1 text-[11.5px] text-t2">
        <span className="text-t3">证伪条件（可空）</span>
        <Input value={falsification} onChange={(e) => setFalsification(e.target.value)}
               className="text-[11.5px]" placeholder="什么样的证据会推翻它" />
      </label>
      <WriteButton label="登记这条假说" state={write.state}
                   blockedReason={!questionId ? '当前没有选定的研究问题'
                     : statement.trim() ? null : '假说陈述还没填'}
                   onSubmit={async () => {
                     if (!questionId) return;
                     const created = await write.run(() => researchOps.addHypothesis({
                       research_question_id: questionId,
                       statement,
                       ...(falsification.trim()
                         ? { falsification_conditions: falsification.trim() } : {}),
                     }), 'POST /api/research/hypotheses');
                     if (created) onCreated();
                   }} />
      <WriteOutcome state={write.state} describe={(d) => JSON.stringify(d).slice(0, 200)} />
    </div>
  );
}

/** 记录一次研究运行 + 比较两次运行（P4 补的入口）。
 *
 *  后端把 run 当**事件**：同样的输入在同一分钟也要留两条可审的行；返回主键叫
 *  `research_run_id`。所以这里显示的是后端回的那个 id 与 generated_at，不自己拼一条"运行成功"。
 *  比较是只读语义、但后端挂在 POST 上（body 带两个 run id），失败会回 RUN_NOT_COMPARABLE。
 */
function RunRecorder({ questionId, questionText }: {
  questionId: string;
  questionText: string;
}) {
  const [query, setQuery] = useState('');
  const [runA, setRunA] = useState('');
  const [runB, setRunB] = useState('');
  const runWrite = useWrite<{ research_run_id: string; generated_at: string | null;
                              evidence_set_hash: string; snapshot_id: string }>();
  const diffWrite = useWrite<Record<string, unknown>>();
  const recorded = runWrite.state.data ?? null;

  return (
    <div className="flex flex-col gap-2 border-t border-line/70 pt-2">
      <h4 className="text-[12px] text-t1">记录一次研究运行</h4>
      <label className="flex flex-col gap-1 text-[11.5px] text-t2">
        <span className="text-t3">这次要回答的查询（留空就用本问题的文本）</span>
        <Textarea value={query} onChange={(e) => setQuery(e.target.value)} rows={2}
                  className="text-[12px]" placeholder={questionText} />
      </label>
      <WriteButton label="记录这次运行" state={runWrite.state}
                   onSubmit={async () => {
                     const done = await runWrite.run(
                       () => researchOps.createRun({
                         query: query.trim() || questionText,
                         research_question_id: questionId,
                       }),
                       'POST /api/research/runs', 'researchOps.createRun');
                     if (done?.research_run_id) {
                       setRunA((prev) => prev || done.research_run_id);
                     }
                   }} />
      <WriteOutcome state={runWrite.state}
                    describe={(d) => `${d.research_run_id} · ${d.generated_at ?? '未记录生成时刻'}`} />
      {recorded ? (
        <Link to={`/runs/${recorded.research_run_id}`}
              className="readout w-fit border border-accentline bg-selection/35 px-2 py-0.5 text-[10.5px] text-accentline">
          打开这次运行的详情 →
        </Link>
      ) : null}
      <div className="grid grid-cols-2 gap-2 border-t border-line/70 pt-2">
        <label className="flex flex-col gap-1 text-[11.5px] text-t2">
          <span className="text-t3">运行 A</span>
          <Input value={runA} onChange={(e) => setRunA(e.target.value)}
                 className="readout text-[11.5px]" spellCheck={false} />
        </label>
        <label className="flex flex-col gap-1 text-[11.5px] text-t2">
          <span className="text-t3">运行 B</span>
          <Input value={runB} onChange={(e) => setRunB(e.target.value)}
                 className="readout text-[11.5px]" spellCheck={false} />
        </label>
      </div>
      <WriteButton label="比较这两次运行" state={diffWrite.state}
                   blockedReason={runA.trim() && runB.trim() ? null : '两个运行 id 都要填'}
                   onSubmit={async () => {
                     await diffWrite.run(() => researchOps.diffRuns(runA.trim(), runB.trim()),
                       'POST /api/research/runs/diff', 'researchOps.diffRuns');
                   }} />
      <WriteOutcome state={diffWrite.state} describe={(d) => JSON.stringify(d).slice(0, 260)} />
    </div>
  );
}

export function RQWorkspace() {
  const { id } = useParams();
  const questions = useRemote(() => api.researchQuestions(), [], (d) => d.questions.length === 0);
  const rows = questions.data?.questions ?? [];
  // 身份**只**来自 URL。原先是 `id ?? questions[0]?.id`：地址栏没有 id 时静默挑第一条，
  // 于是"我在看哪一个问题"这件事在界面上无处可查，换个读取顺序还会换一条。
  const rqId = id ?? null;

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
      <div className="flex flex-col gap-3 p-3">
        <Panel title="研究问题不可读">
          <EmptyState kind={questions.state === 'empty' ? 'EMPTY_IN_DB' : 'NOT_QUERIED'} />
          <p className="mt-2 text-[11.5px] text-t3">
            {questions.state === 'error'
              ? `GET /api/research/questions → ${questions.status ?? '网络失败'} ${questions.code ?? ''}：${questions.detail ?? ''}`
              : 'research_questions 表为空：本工作区还没有登记研究问题。界面不生成示例问题。'}
          </p>
        </Panel>
        <CreateQuestionForm onCreated={questions.reload} />
      </div>
    );
  }

  // 地址栏没带 id：让用户自己选，不替他挑第一条。
  if (!rqId) {
    return (
      <div className="flex flex-col gap-3 p-3">
        <Panel title={`选择研究问题（库里 ${rows.length} 条）`}
               meta={<span className="readout text-[10px] text-t4">GET /api/research/questions</span>}>
          <p className="mb-2 text-[11.5px] leading-relaxed text-t3">
            这一屏的身份由地址栏决定（<span className="readout">/rq/&#123;id&#125;</span>）。
            没有 id 时不会静默显示某一条 —— 否则"我在看哪个问题"就无处可查。
          </p>
          <ul className="flex flex-col gap-1">
            {rows.map((row) => (
              <li key={row.id}>
                <Link to={`/rq/${encodeURIComponent(row.id)}`}
                      className="flex items-baseline gap-2 border border-line bg-sunken px-2.5 py-1.5 hover:border-accentline">
                  <span className="readout text-[10px] text-t4">{row.id.slice(0, 10)}…</span>
                  <span className="min-w-0 flex-1 truncate text-[12px] text-t1">{row.question}</span>
                  <span className="readout text-[10.5px] text-t3">{row.status}</span>
                </Link>
              </li>
            ))}
          </ul>
        </Panel>
        <CreateQuestionForm onCreated={questions.reload} />
      </div>
    );
  }

  // 带了 id 但库里没有这一条：如实说找不到，不改看别的。
  if (!rows.some((row) => row.id === rqId)) {
    return (
      <div className="flex flex-col gap-3 p-3">
        <Panel title="找不到这条研究问题">
          <p className="text-[11.5px] leading-relaxed text-t2">
            地址栏里的 id <span className="readout text-chipoppose">{rqId.slice(0, 48)}</span>
            不在 <span className="readout">GET /api/research/questions</span> 返回的 {rows.length} 条里。
          </p>
          <p className="mt-1 text-[11px] text-t3">
            界面不会改看第一条冒充它。可能原因：id 抄错、属于另一个工作区、或已被删除。
          </p>
          <Link to="/rq" className="readout mt-2 inline-block border border-line-strong px-2 py-1 text-[11.5px] text-accentline hover:bg-overlay">
            ← 回到问题列表
          </Link>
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
          <AddHypothesisForm questionId={rqId} onCreated={detail.reload} />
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

          <Panel title="运行" meta={<span className="readout text-[10px] text-t4">POST /api/research/runs</span>}>
            <RunRecorder questionId={rqId} questionText={String(view?.question ?? '')} />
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
