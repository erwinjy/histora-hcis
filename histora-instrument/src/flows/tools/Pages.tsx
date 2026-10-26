import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { Badge } from '@/components/ui/badge';
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from '@/components/ui/table';
import { EmptyState, GapNote, Panel, ProvenanceTag } from '@/components/histora/primitives';
import { StorageWritePanel } from '@/flows/tools/StorageWritePanel';
import { AcquisitionWritePanel } from '@/flows/tools/AcquisitionWritePanel';
import { SourceImportPanel } from '@/flows/tools/SourceImportPanel';
import { api, type JobRow } from '@/api/client';
import { useRemote } from '@/api/live';
import { cn } from '@/lib/utils';

/* ==========================================================================
   工具页（Phase E：全部接真实端点）。共同纪律：
   状态词表封闭、阻断态必须显名、后端没给的字段写「未记录」，不占位。
   ========================================================================== */

function Crumbs({ to, label, title }: { to: string; label: string; title: string }) {
  return (
    <header className="panel-l1 flex items-center gap-3 px-3 py-2">
      <nav className="flex items-center gap-2 text-[11.5px] text-t3">
        <Link to={to} className="text-accentline hover:underline">{label}</Link>
        <span className="text-edgeweak">›</span>
        <span className="text-t1">{title}</span>
      </nav>
      <span className="readout ml-auto text-[10px] text-t4">读数来自当前工作区真实端点</span>
    </header>
  );
}

const STATE_CLS: Record<string, string> = {
  SUCCEEDED: 'border-transparent bg-chipsupport-bg text-chipsupport',
  RUNNING: 'border-transparent bg-chipobserve-bg text-chipobserve',
  QUEUED: 'border-transparent bg-chipunknown-bg text-chipunknown',
  DEGRADED: 'border-transparent bg-chipdisputed-bg text-chipdisputed',
  FAILED: 'border-transparent bg-chipoppose-bg text-chipoppose',
  SKIPPED: 'not-computed text-gap',
  OPEN: 'border-transparent bg-chipdisputed-bg text-chipdisputed',
  CANDIDATE_APPROVED: 'border-transparent bg-chipsupport-bg text-chipsupport',
  BLOCKED_RIGHTS: 'not-computed text-gap',
  BLOCKED_PRIVACY_POLICY: 'not-computed text-gap',
  BLOCKED_EXTERNAL: 'not-computed text-gap',
  LOCAL_ONLY: 'border-transparent bg-chipunknown-bg text-chipunknown',
  RESTRICTED: 'border-transparent bg-chipdisputed-bg text-chipdisputed',
  PUBLIC: 'border-transparent bg-chipsupport-bg text-chipsupport',
};

/** 身份核验四态。PARTIALLY / NOT_MEASURED 一律不许用绿色 —— 缺测不是通过。 */
const verdictCls: Record<string, string> = {
  MEASURED_MATCH: 'border-transparent bg-chipsupport-bg text-chipsupport',
  MEASURED_MISMATCH: 'border-transparent bg-chipoppose-bg text-chipoppose',
  PARTIALLY_MEASURED: 'not-computed text-gap',
  NOT_MEASURED: 'not-computed text-gap',
};

const Pill = ({ s }: { s: string }) => (
  <Badge variant="outline" className={cn('readout text-[10px]', STATE_CLS[s] ?? 'border-line-strong text-t2')}>
    {s}
  </Badge>
);

const src = (ref: string) => <ProvenanceTag p={{ kind: 'endpoint', ref }} />;
const text = (v: unknown): string => (v === null || v === undefined || v === '' ? '未记录' : String(v));
const rowsOf = (d: unknown, key: string): Array<Record<string, unknown>> => {
  if (!d || typeof d !== 'object') return [];
  const value = (d as Record<string, unknown>)[key];
  return Array.isArray(value) ? value.filter((x): x is Record<string, unknown> => !!x && typeof x === 'object') : [];
};

function Err({ remote, what }: {
  remote: { state: string; status: number | null; code: string | null; detail: string | null };
  what: string;
}) {
  if (remote.state !== 'error') return null;
  return (
    <p className="mb-2 text-[11px] text-gap">
      {what} 读取失败：HTTP {remote.status ?? '网络失败'} · {remote.code ?? '—'} —— 本页不显示推测值。{remote.detail}
    </p>
  );
}

/* ------------------------------------------------------------------ 采集 */

export function AcquisitionPage() {
  const candidates = useRemote(() => api.acquisitionCandidates({ limit: 50 }), []);
  const gaps = useRemote(() => api.acquisitionGaps({ limit: 50 }), []);
  const jobs = useRemote(() => api.jobs({ limit: 15 }), []);
  const providers = useRemote(() => api.acquisitionProviders(), []);

  const candidateRows = rowsOf(candidates.data, 'candidates');
  const gapRows = rowsOf(gaps.data, 'gaps');
  const jobRows = (jobs.data?.jobs ?? []) as JobRow[];
  const providerData = providers.data as Record<string, unknown> | undefined;
  const providerRows = rowsOf(providerData, 'providers');
  const blockedExternal = Array.isArray(providerData?.blocked_external) ? providerData?.blocked_external.length : '未报';

  return (
    <div className="flex flex-col gap-3 p-3">
      <Crumbs to="/" label="工具" title="史料采集" />
      <Panel title={`候选队列（${candidates.data ? text(candidates.data.count ?? candidateRows.length) : '读取中'} 条）`}
        right={src('GET /api/acquisition/candidates')}>
        <Err remote={candidates} what="candidates" />
        {!candidateRows.length && candidates.state === 'ok' ? <EmptyState kind="EMPTY_IN_DB" /> : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>标识</TableHead><TableHead>provider / URL</TableHead><TableHead>类型</TableHead>
                <TableHead>许可</TableHead><TableHead>状态</TableHead><TableHead>说明</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {candidateRows.map((c) => (
                <TableRow key={String(c.candidate_id ?? c.id)}>
                  <TableCell className="readout text-[10.5px] text-t4">{String(c.candidate_id ?? c.id ?? '').slice(0, 10)}</TableCell>
                  <TableCell>
                    <div className="text-t1">{text(c.provider_id)}</div>
                    <div className="readout max-w-[280px] truncate text-[10px] text-t4" title={String(c.url ?? '')}>{text(c.url)}</div>
                  </TableCell>
                  <TableCell className="readout text-[10.5px] text-t3">{text(c.kind ?? c.item_type)}</TableCell>
                  <TableCell className={c.license ? 'text-t2' : 'text-gap'}>{text(c.license)}</TableCell>
                  <TableCell><Pill s={String(c.state ?? c.status ?? 'UNKNOWN')} /></TableCell>
                  <TableCell className="max-w-[260px] truncate text-[11.5px] text-t3" title={String(c.note ?? c.reason ?? '')}>
                    {text(c.note ?? c.reason)}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
        <p className="mt-2 text-[11.5px] leading-relaxed text-t3">
          三条硬规则由后端执行，界面只转述其真实状态：<b className="text-t2">robots 禁止就不发请求</b>（不换镜像站绕过）；
          <b className="text-t2">许可不明只登记元数据</b>；
          <b className="text-gap">LOCAL_ONLY 需要远程服务时显示 BLOCKED_PRIVACY_POLICY</b>，不静默改用云模型。
          已注册 provider {providerRows.length} 个 · 外部阻断 {String(blockedExternal)} 个。
        </p>
      </Panel>

      <div className="grid grid-cols-[minmax(0,1fr)_360px] gap-3">
        <Panel title={`证据缺口（${gaps.data ? text(gaps.data.count ?? gapRows.length) : '读取中'} 条）`}
          right={src('GET /api/acquisition/gaps')}>
          <Err remote={gaps} what="gaps" />
          {!gapRows.length && gaps.state === 'ok' ? <EmptyState kind="EMPTY_IN_DB" /> : (
            <Table>
              <TableHeader>
                <TableRow><TableHead>类型</TableHead><TableHead>描述</TableHead><TableHead>维度</TableHead><TableHead>状态</TableHead></TableRow>
              </TableHeader>
              <TableBody>
                {gapRows.map((g) => {
                  const dim = (g.dimension ?? {}) as Record<string, unknown>;
                  return (
                    <TableRow key={String(g.id)}>
                      <TableCell className="readout text-[10.5px] text-t2">{text(g.gap_type)}</TableCell>
                      <TableCell className="max-w-[300px] truncate text-[11.5px] text-t3" title={String(g.description ?? '')}>{text(g.description)}</TableCell>
                      <TableCell className="readout text-[10px] text-t4">{text(dim.dimension)} · {text(dim.bucket)}</TableCell>
                      <TableCell><Pill s={String(g.status ?? g.state ?? 'OPEN')} /></TableCell>
                    </TableRow>
                  );
                })}
              </TableBody>
            </Table>
          )}
        </Panel>
        <Panel title="作业" right={src('GET /api/jobs')}>
          <Err remote={jobs} what="jobs" />
          {!jobRows.length && jobs.state === 'ok' ? <EmptyState kind="EMPTY_IN_DB" /> : (
            <div className="flex flex-col gap-1.5">
              {jobRows.map((j) => (
                <div key={j.job_id} className="border border-line bg-sunken px-2.5 py-1.5">
                  <div className="flex items-center gap-2">
                    <span className="readout text-[10px] text-t4">{j.job_id.slice(0, 10)}</span>
                    <span className="readout text-[11px] text-t2">{j.kind}</span>
                    <span className="ml-auto"><Pill s={j.status} /></span>
                  </div>
                  <div className="readout mt-1 text-[10px] text-t3">
                    stage {text(j.current_stage ?? j.stage)} · 创建 {text(j.created_at)} ·
                    进度 {j.progress ?? 0}（{text(j.progress_basis)}）
                  </div>
                  <div className="readout mt-0.5 text-[10px] text-gap">
                    started_at / finished_at：未记录（锁定的 Job 表不存起止时刻）·
                    artifacts：{text(j.started_at_note ?? '见 /api/jobs/{id}/events 的真实事件时刻')}
                  </div>
                  {j.error ? <div className="readout mt-0.5 text-[10px] text-chipoppose">error {text(j.error)}</div> : null}
                  {j.blocking_reason ? <div className="readout mt-0.5 text-[10px] text-gap">blocking {text(j.blocking_reason)}</div> : null}
                </div>
              ))}
            </div>
          )}
          <GapNote id="G-J1" className="mt-2" />
        </Panel>
      </div>

      <SourceImportPanel />
      <AcquisitionWritePanel />
    </div>
  );
}

/* ------------------------------------------------------------ ResearchRun */

export function RunsPage() {
  const { runId } = useParams();
  const runs = useRemote(() => api.runs(), []);
  const runRows = rowsOf(runs.data, 'runs');
  // 不再 `?? runRows[0]`：静默落到第一条会让"我点的是 A"与"界面显示的是 B"同时成立，
  // 而 URL 里的 runId 又对不上 —— 这正是 Owner 点名的那条导航缺陷。
  // 选择完全由 URL 驱动，所以这里不留一份本地 state（两份真相迟早不一致）。
  const requested = runId ?? null;
  const known = runRows.map((r) => String(r.id));
  const active = requested && known.includes(requested) ? requested : null;
  const requestedButAbsent = Boolean(requested) && !active;
  const detail = useRemote(
    () => (active ? api.run(String(active)) : Promise.reject(new Error('NO_RUN_SELECTED'))),
    [active ?? 'none'],
  );
  const manifest = (detail.data?.manifest ?? {}) as Record<string, unknown>;

  return (
    <div className="flex flex-col gap-3 p-3">
      <Crumbs to="/" label="工具" title="ResearchRun 与差异" />
      <Panel title={`运行记录（${runRows.length} 次）`} right={src('GET /api/research/runs')}>
        <Err remote={runs} what="runs" />
        {!runRows.length && runs.state === 'ok' ? <EmptyState kind="EMPTY_IN_DB" /> : (
          <Table>
            <TableHeader>
              <TableRow><TableHead>Run</TableHead><TableHead>问题</TableHead><TableHead>查询</TableHead>
                <TableHead>证据集哈希</TableHead><TableHead>路由策略</TableHead><TableHead>时间</TableHead><TableHead /></TableRow>
            </TableHeader>
            <TableBody>
              {runRows.map((r) => (
                <TableRow key={String(r.id)}
                          className={String(r.id) === active ? 'bg-overlay' : undefined}>
                  <TableCell className="readout text-[10.5px] text-t2">{String(r.id).slice(0, 10)}</TableCell>
                  <TableCell className="readout text-[10px] text-t4" title={String(r.question_id ?? '')}>
                    {/* 研究问题身份要跟着走：链接带上 runId，问题 id 单独可点回 /rq/:id */}
                    {r.question_id
                      ? <Link to={`/rq/${encodeURIComponent(String(r.question_id))}`}
                              className="hover:text-accentline">{text(String(r.question_id).slice(0, 8))}</Link>
                      : <span className="text-gap">未记录</span>}
                  </TableCell>
                  <TableCell className="max-w-[220px] truncate text-[11.5px] text-t1">{text(r.query)}</TableCell>
                  <TableCell className="readout text-[10px] text-t3" title={String(r.evidence_set_hash ?? '')}>
                    {r.evidence_set_hash ? `${String(r.evidence_set_hash).slice(0, 12)}…` : '未记录'}
                  </TableCell>
                  <TableCell className="readout text-[10.5px] text-t2">{text(r.routing_policy_version)}</TableCell>
                  <TableCell className="readout text-[10px] text-t3">{text(r.created_at)}</TableCell>
                  <TableCell>
                    <Link to={`/runs/${encodeURIComponent(String(r.id))}`}
                      className="readout border border-line-strong px-2 py-0.5 text-[10.5px] text-t2 hover:border-accentline hover:text-t1">清单 →</Link>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
      </Panel>

      {requestedButAbsent ? (
        <Panel title="找不到这条运行记录">
          <p className="text-[11.5px] leading-relaxed text-t2">
            请求的 run id <span className="readout text-chipoppose">{String(requested).slice(0, 40)}</span>
            不在 <span className="readout">GET /api/research/runs</span> 返回的 {runRows.length} 条里。
            界面不会改看别的一条冒充它 —— 那会让地址栏与内容不一致。
          </p>
          <p className="mt-1 text-[11px] text-t3">
            可能原因：id 抄错、这条 run 属于另一个工作区、或它还没被写入。
          </p>
        </Panel>
      ) : null}

      <div className="grid grid-cols-2 gap-3">
        <Panel title="可复现清单" right={src('GET /api/research/runs/{id} → manifest')}>
          <Err remote={detail} what="run detail" />
          {Object.keys(manifest).length ? (
            <dl className="grid grid-cols-[140px_minmax(0,1fr)] gap-y-1 text-[11.5px]">
              {Object.entries(manifest).map(([k, v]) => (
                <div key={k} className="contents">
                  <dt className="text-t4">{k}</dt>
                  <dd className="readout break-all text-t2">{typeof v === 'object' ? JSON.stringify(v) : text(v)}</dd>
                </div>
              ))}
            </dl>
          ) : detail.state === 'loading' ? <p className="text-[11.5px] text-t3">读取中…</p>
            : requestedButAbsent ? null
              : <p className="text-[11.5px] text-t3">从上面的列表里选一条运行记录，或直接访问
                <span className="readout"> /runs/&#123;runId&#125;</span>。本页不替你挑第一条。</p>}
        </Panel>
        <Panel title="差异（diff）">
          <div className="flex flex-col gap-2 text-[11.5px] text-t3">
            <p>
              差异端点是 <code className="readout text-[10.5px]">POST /api/research/runs/diff</code>，需要两个 run id；
              本页不自动发写语义请求，因此不显示任何 before/after 对照。
            </p>
            <p>
              任一 run 缺 manifest 时后端返回 <code className="readout text-[10.5px]">RUN_NOT_COMPARABLE</code>；
              界面原样显示该码，不生成假的字段级差异。
            </p>
            <p className="readout text-[10.5px] text-gap">
              条目级 diff 只给 hash 前 12 位，取不回可读对照（见 UI_CONTRACT_GAP_REPORT G-RR2）。
            </p>
          </div>
        </Panel>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ Golden */

export function GoldenPage() {
  const runs = useRemote(() => api.goldenRuns(), []);
  const cases = useRemote(() => api.goldenCases(), []);
  const runRows = rowsOf(runs.data, 'runs');
  const caseRows = rowsOf(cases.data, 'cases');

  return (
    <div className="flex flex-col gap-3 p-3">
      <Crumbs to="/" label="工具" title="Golden 回归（判别力验收）" />
      <Panel title={`运行结果（${runRows.length} 次）`} right={src('GET /api/golden/runs')}>
        <Err remote={runs} what="golden runs" />
        {!runRows.length && runs.state === 'ok' ? <EmptyState kind="EMPTY_IN_DB" /> : (
          <Table>
            <TableHeader>
              <TableRow><TableHead>组件</TableHead><TableHead>from → to</TableHead><TableHead>通过</TableHead>
                <TableHead>失败</TableHead><TableHead>伪造定位</TableHead><TableHead>通过率</TableHead><TableHead>判定</TableHead><TableHead>时间</TableHead></TableRow>
            </TableHeader>
            <TableBody>
              {runRows.map((r) => (
                <TableRow key={String(r.id)}>
                  <TableCell className="text-t2">{text(r.component)}</TableCell>
                  <TableCell className="readout text-[10.5px] text-t3">{text(r.from)} → {text(r.to)}</TableCell>
                  <TableCell className="readout text-chipsupport">{text(r.passed)}</TableCell>
                  <TableCell className="readout text-chipoppose">{text(r.failed)}</TableCell>
                  <TableCell className="readout text-t2">{text(r.hallucinated)}</TableCell>
                  <TableCell className="readout text-t1">{typeof r.pass_rate === 'number' ? `${Math.round(r.pass_rate * 100)}%` : '未记录'}</TableCell>
                  <TableCell><Pill s={String(r.decision ?? 'UNKNOWN')} /></TableCell>
                  <TableCell className="readout text-[10px] text-t3">{text(r.run_at)}</TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
        <p className="mt-2 text-[11px] leading-relaxed text-t3">
          判别力验收问的是"系统能不能<b className="text-t2">区分</b>已知答案的案例"。
          通过数 / 失败数 / 伪造定位数全部来自后端真实计数；条件不具备时判 FAIL 并登记缺口，
          <b className="text-gap">不改写成 PASS，也不许静默跳过</b>。
        </p>
      </Panel>
      <Panel title={`用例（${caseRows.length} 条）`} right={src('GET /api/golden/cases')}>
        <Err remote={cases} what="golden cases" />
        {!caseRows.length && cases.state === 'ok' ? <EmptyState kind="EMPTY_IN_DB" /> : (
          <Table>
            <TableHeader>
              <TableRow><TableHead>任务类</TableHead><TableHead>输入</TableHead><TableHead>期望</TableHead><TableHead>期望出处</TableHead><TableHead>版本</TableHead></TableRow>
            </TableHeader>
            <TableBody>
              {caseRows.map((c) => {
                const expected = (c.expected ?? {}) as Record<string, unknown>;
                return (
                  <TableRow key={String(c.id)}>
                    <TableCell className="text-t2">{text(c.task_class)}</TableCell>
                    <TableCell className="readout max-w-[220px] truncate text-[10.5px] text-t3">{JSON.stringify(c.input)}</TableCell>
                    <TableCell className="readout max-w-[280px] truncate text-[10.5px] text-t3">{JSON.stringify(expected)}</TableCell>
                    <TableCell className="readout text-[10px] text-t4">{text(expected.provenance)} · {text(expected.adjudicated_by)}</TableCell>
                    <TableCell className="readout text-t2">{text(c.version)}</TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        )}
        {cases.data?.task_classes?.length ? (
          <p className="readout mt-2 text-[10.5px] text-t4">task_classes：{cases.data.task_classes.join(' / ')}</p>
        ) : null}
      </Panel>
    </div>
  );
}

/* ------------------------------------------------------------------- Audit */

export function AuditPage() {
  const events = useRemote(() => api.audit({ limit: 60 }), []);
  const adjudications = useRemote(() => api.adjudications(), []);
  const derived = useRemote(() => api.derivedStatus(), []);
  const eventRows = rowsOf(events.data, 'events');
  const adjRows = rowsOf(adjudications.data, 'adjudications');

  return (
    <div className="flex flex-col gap-3 p-3">
      <Crumbs to="/" label="工具" title="审计与裁决" />
      <Panel title={`审计事件（${eventRows.length} 条）`} right={src('GET /api/audit')}>
        <Err remote={events} what="audit" />
        {!eventRows.length && events.state === 'ok' ? <EmptyState kind="EMPTY_IN_DB" /> : (
          <ol className="flex flex-col">
            {eventRows.map((e, i) => (
              <li key={String(e.entry_id)} className="relative border-l border-line-strong pb-3 pl-5">
                <i className="absolute -left-[5px] top-1 h-2.5 w-2.5 rounded-full border border-accentline bg-canvas" />
                <div className="flex items-center gap-2">
                  <span className="readout text-[10px] text-t4">{String(e.entry_id).slice(0, 10)}</span>
                  <span className="text-[13px] text-t1">{text(e.action)}</span>
                  <span className="readout ml-auto text-[10px] text-t3">{text(e.at)}</span>
                </div>
                <div className="readout mt-0.5 text-[11px] text-chipobserve">对象 {text(e.object_label ?? e.object_ref)}</div>
                <div className="readout text-[11px] text-t3">
                  {text(e.actor)} · {text(e.reason)} · before {e.before === null || e.before === undefined ? '未记录' : JSON.stringify(e.before).slice(0, 40)}
                  → after {e.after === null || e.after === undefined ? '未记录' : JSON.stringify(e.after).slice(0, 40)}
                </div>
                {i === 0 ? <span className="sr-only">最新</span> : null}
              </li>
            ))}
          </ol>
        )}
      </Panel>

      <div className="grid grid-cols-2 gap-3">
        <Panel title={`人工裁决（${adjRows.length} 条）`} right={src('GET /api/adjudications')}>
          <Err remote={adjudications} what="adjudications" />
          {!adjRows.length ? <EmptyState kind="EMPTY_IN_DB" /> : (
            <div className="flex flex-col gap-1.5">
              {adjRows.map((a) => (
                <div key={String(a.id ?? a.adjudication_id)} className="border border-line bg-sunken px-2.5 py-1.5 text-[11.5px]">
                  <div className="readout text-[10px] text-t4">{text(a.created_at ?? a.at)} · {text(a.actor)}</div>
                  <div className="text-t1">{text(a.decision ?? a.outcome)}</div>
                  <div className="text-t3">{text(a.reason)}</div>
                </div>
              ))}
            </div>
          )}
        </Panel>
        <Panel title="派生层状态（Derived Rebuildable）" right={src('GET /api/derived/status')}>
          <Err remote={derived} what="derived status" />
          {derived.data ? (
            <div className="flex flex-col gap-1.5 text-[11.5px]">
              <div className="readout text-t2">
                derived_states {derived.data.derived_states} · edges {derived.data.edges} · artifacts {derived.data.artifacts}
              </div>
              <div className="readout text-t3">stale_total {derived.data.stale.stale_total} · by_type {JSON.stringify(derived.data.stale.by_type)}</div>
              {derived.data.layers.map((l) => (
                <div key={l.kind} className="border border-line bg-sunken px-2 py-1">
                  <span className="readout text-[10.5px] text-t2">{l.kind}</span>
                  <span className="readout ml-2 text-[10px] text-t3">{l.record_count} 行 · built {text(l.built_at)}</span>
                  <span className={cn('readout ml-2 text-[10px]', l.stale ? 'text-chipdisputed' : 'text-t4')}>
                    {l.stale === null ? `stale 不可判（${l.stale_basis}）` : l.stale ? 'STALE' : 'FRESH'}
                  </span>
                </div>
              ))}
            </div>
          ) : <p className="text-[11.5px] text-t3">读取中…</p>}
          <p className="mt-2 text-[11px] text-t3">
            重建只重算派生层：<b className="text-t2">Raw 史料不可变</b>。
            "gen=1..3"那种世代表是界面自造的，后端没有这个概念，故不显示。
          </p>
        </Panel>
      </div>
    </div>
  );
}

/* ----------------------------------------------------------------- Storage */

export function StoragePage() {
  const storage = useRemote(() => api.storageStatus(), []);
  const identity = useRemote(() => api.storageIdentity(), []);
  const sources = useRemote(() => api.sources({ limit: 20 }), []);
  const sourceRows = rowsOf(sources.data, 'sources');
  const [sel, setSel] = useState<string | null>(null);
  const active = sel ?? sourceRows[0]?.source_version_id ?? null;
  const fixity = useRemote(
    () => (active ? api.fixity(String(active)) : Promise.reject(new Error('NO_VERSION'))),
    [active ?? 'none'],
  );

  // 先落地成常量再判空：JSX 闭包里的 storage.data 不会被 TS 收窄
  const status = storage.data;
  const id = identity.data;

  return (
    <div className="flex flex-col gap-3 p-3">
      <Crumbs to="/" label="工具" title="库与隐私" />
      <Panel title="工作区身份" right={src('GET /api/storage/identity')}>
        <Err remote={identity} what="identity" />
        {id ? (
          <div className="flex flex-col gap-2 text-[11.5px]">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="outline" className={'readout text-[10.5px] ' + verdictCls[id.verdict]}>
                {id.verdict}
              </Badge>
              <span className="readout text-t1">{id.ui_label}</span>
              <span className="text-t3">
                {id.consistent === true ? '三个来源相同'
                  : id.consistent === false ? '来源之间不同 ⇒ 拒绝当作本工作区服务'
                    : '没量满就不下"一致/不一致"的结论'}
              </span>
            </div>
            <Table>
              <TableHeader>
                <TableRow><TableHead>独立来源</TableHead><TableHead>读取</TableHead>
                  <TableHead>workspace_id</TableHead><TableHead>读取证据</TableHead><TableHead>说明</TableHead></TableRow>
              </TableHeader>
              <TableBody>
                {id.sources.map((s) => (
                  <TableRow key={s.key}>
                    <TableCell className="text-t1">{s.label}</TableCell>
                    <TableCell>
                      <span className={'readout ' + (s.status === 'MEASURED' ? 'text-chipsupport'
                        : s.status === 'FAILED' ? 'text-chipoppose' : 'text-gap')}>{s.status}</span>
                    </TableCell>
                    <TableCell className="readout text-t2">{s.display}</TableCell>
                    <TableCell className="readout min-w-0 max-w-[280px] truncate text-[10px] text-t4"
                               title={JSON.stringify(s.evidence)}>
                      {Object.entries(s.evidence).map(([k, v]) => `${k}=${String(v)}`).join(' · ') || '—'}
                    </TableCell>
                    <TableCell className="text-[11px] text-t3">{s.reason ?? '—'}</TableCell>
                  </TableRow>
                ))}
                <TableRow>
                  <TableCell className="text-t3">runtime 解析结果（不计数）</TableCell>
                  <TableCell className="readout text-t4">{id.runtime_resolution?.state ?? '未记录'}</TableCell>
                  <TableCell className="readout text-t3">{id.runtime_resolution?.workspace_id?.slice(0, 8) ?? '未记录'}</TableCell>
                  <TableCell className="readout text-[10px] text-t4">{id.runtime_resolution?.derived_from ?? '—'}</TableCell>
                  <TableCell className="text-[11px] text-t3">{id.runtime_resolution?.note ?? id.independence_note}</TableCell>
                </TableRow>
              </TableBody>
            </Table>
            <div className="flex flex-wrap items-center gap-2 text-[11px] text-t3">
              <Pill s={status?.state ?? '未读取'} />
              <span className="readout min-w-0 flex-1 truncate" title={status?.workspace_root ?? undefined}>
                {status?.workspace_root ?? '未记录'}
              </span>
              {status?.problems?.length ? <span className="text-gap">problems {JSON.stringify(status.problems)}</span> : null}
              {status?.warnings?.length ? <span className="text-chipdisputed">warnings {JSON.stringify(status.warnings)}</span> : null}
            </div>
            {/* 根一致性：三方 id 全对，也可能 marker 声明的路径落在解析根之外（副本工作区的典型形态） */}
            <div className="flex flex-wrap items-center gap-2 border-t border-line/70 pt-1.5 text-[11px]">
              <Badge variant="outline" className={'readout text-[10px] ' + (id.root_agreement?.status === 'MATCH'
                ? 'border-transparent bg-chipsupport-bg text-chipsupport'
                : id.root_agreement?.status === 'MISMATCH' ? 'border-transparent bg-chipoppose-bg text-chipoppose'
                  : 'not-computed text-gap')}>
                根一致 {id.root_agreement?.status ?? '未量测'}
              </Badge>
              <span className="text-t3">
                {id.root_agreement?.status === 'MISMATCH'
                  ? <>解析根 <code className="readout text-[10px]">{id.root_agreement?.resolved_root}</code> 与 marker 声明不同：
                    {JSON.stringify(id.root_agreement?.disagreements?.slice(0, 2))}</>
                  : id.root_agreement?.reason ?? '解析根与 marker 声明同处一地'}
              </span>
            </div>
          </div>
        ) : <p className="text-[11.5px] text-t3">读取中…</p>}
        <p className="mt-2 text-[11px] leading-relaxed text-t3">
          判定只数三个互相独立的来源：配置指针 app.json、workspace.json 标记、库内
          <code className="readout"> hcis_meta.workspace_id </code>。
          runtime 解析出的 id 是 marker 的投影，再算一票会让 2/3 看起来像 3/3，所以它单列不计数。
          <b className="text-gap"> 缺任何一项都显示「N / 3 已量测」，不画绿、不写「三方一致」</b>；
          只要两个来源读出不同值就直接判红，哪怕第三项还缺。
        </p>
      </Panel>

      <StorageWritePanel />

      <Panel title={`Source Vault 版本与校验（${sourceRows.length} 个版本）`} right={src('GET /api/sources/{v}/fixity')}>
        <Err remote={sources} what="sources" />
        <Table>
          <TableHeader>
            <TableRow><TableHead>标题</TableHead><TableHead>文件</TableHead><TableHead>SHA256</TableHead>
              <TableHead>隐私分级</TableHead><TableHead>许可</TableHead><TableHead>类型</TableHead><TableHead /></TableRow>
          </TableHeader>
          <TableBody>
            {sourceRows.map((s) => (
              <TableRow key={String(s.source_version_id)}>
                <TableCell className="max-w-[200px] truncate text-t1" title={String(s.title ?? '')}>{text(s.title)}</TableCell>
                <TableCell className="readout max-w-[180px] truncate text-[10.5px] text-t3">{text(s.filename)}</TableCell>
                <TableCell className="readout text-[10px] text-t4" title={String(s.sha256 ?? '')}>
                  {s.sha256 ? `${String(s.sha256).slice(0, 12)}…${String(s.sha256).slice(-4)}` : '未记录'}
                </TableCell>
                <TableCell><Pill s={String(s.privacy_class ?? 'UNKNOWN')} /></TableCell>
                <TableCell className={s.license ? 'text-t2' : 'text-gap'}>{text(s.license)}</TableCell>
                <TableCell className="readout text-[10.5px] text-t3">{text(s.source_type)}</TableCell>
                <TableCell>
                  <button type="button" onClick={() => setSel(String(s.source_version_id))}
                    className="readout border border-line-strong px-2 py-0.5 text-[10.5px] text-t2 hover:border-accentline hover:text-t1">校验 →</button>
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        {fixity.state === 'ok' ? (
          <div className="mt-2 flex flex-col gap-1 text-[11.5px]">
            <div className="readout break-all text-t2">{JSON.stringify(fixity.data).slice(0, 500)}</div>
            <p className="text-t3">
              校验由后端对内容寻址文件实算{active ? `（当前版本 ${String(active).slice(0, 10)}…）` : ''}；
              若返回 STORAGE_UNAVAILABLE 会原样显示，不改写成"正常"。
              内容寻址、只读、不可覆盖原始 Source；校验不符只报警并<b className="text-gap">拒绝"修一下哈希"</b>，因为那等于伪造出处。
            </p>
          </div>
        ) : fixity.state === 'error' ? <Err remote={fixity} what="fixity" /> : null}
      </Panel>

      <div className="grid grid-cols-2 gap-3">
        <Panel title="隐私硬规则">
          <ul className="flex flex-col gap-1.5 text-[11.5px] text-t2">
            <li className="border border-line bg-sunken px-2.5 py-1.5">LOCAL_ONLY ⇒ 只走本地；缺模型即 <span className="readout text-gap">BLOCKED_PRIVACY_POLICY</span></li>
            <li className="border border-line bg-sunken px-2.5 py-1.5">不因"跑通"而绕过隐私判定</li>
            <li className="border border-line bg-sunken px-2.5 py-1.5">不把 Vector DB 当真相存储；Vault 不可修改</li>
            <li className="border border-line bg-sunken px-2.5 py-1.5">不静默降低 provenance / uncertainty 要求</li>
          </ul>
        </Panel>
        <Panel title="本原型仍缺的东西">
          <div className="flex flex-col gap-2">
            <GapNote id="G-R1" />
            <GapNote id="G-M1" />
          </div>
        </Panel>
      </div>
    </div>
  );
}
