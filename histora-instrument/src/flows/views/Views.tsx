import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { Badge } from '@/components/ui/badge';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from '@/components/ui/table';
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from '@/components/ui/select';
import { EmptyState, GapNote, Panel, ProvenanceTag, StatusChip } from '@/components/histora/primitives';
import { api, type CoverageCell, type EntityRow, type TimelineItem } from '@/api/client';
import { useRemote } from '@/api/live';
import { auditOps } from '@/api/writeOps';
import { WriteButton, WriteOutcome, useWrite } from '@/flows/shared/writeAction';
import { cn } from '@/lib/utils';

/* ==========================================================================
   球之外的四个下钻视图（Phase E：全部接真实端点）。共同纪律：
   空档必须说明原因；筛选不命中必须显示 matched:0；后端没有的量写「未计算」。
   ========================================================================== */

const LEVEL_CLS: Record<string, string> = {
  VERY_LOW: 'text-chipdisputed',
  LOW: 'text-chipdisputed',
  MEDIUM: 'text-chipobserve',
  HIGH: 'text-chipsupport',
};

const bucketYear = (bucket: string | undefined): string | undefined => {
  if (!bucket) return undefined;
  const head = bucket.split('|')[0];
  return /^\d+$/.test(head) ? head : undefined;
};
const bucketPlace = (bucket: string | undefined): string | undefined => {
  if (!bucket) return undefined;
  const parts = bucket.split('|');
  return parts.length > 1 && parts[1] && parts[1] !== 'UNRESOLVED_PLACE' ? parts[1] : undefined;
};

function StateLine({ state, code, status, detail }: { state: string; code?: string | null; status?: number | null; detail?: string | null }) {
  if (state !== 'error') return null;
  return (
    <p className="mb-2 text-[11px] text-gap">
      读取失败：HTTP {status ?? '网络失败'} · {code ?? '—'} —— 本页不显示任何推测值。{detail}
    </p>
  );
}

export function Timeline() {
  const remote = useRemote(() => api.timeline({ limit: 2000 }), []);
  const items = remote.data?.events ?? [];
  const dated = useMemo(() => items.filter((i) => typeof i.year === 'number'), [items]);
  const undated = useMemo(() => items.filter((i) => typeof i.year !== 'number'), [items]);
  const [minYear, maxYear] = useMemo(() => {
    const years = dated.map((i) => i.year as number);
    return years.length ? [Math.min(...years), Math.max(...years)] : [0, 1];
  }, [dated]);
  const kinds = useMemo(() => Array.from(new Set(items.map((i) => i.kind))), [items]);

  const cell = (e: TimelineItem) => (
    <span key={e.item_id} className="absolute" style={{ left: `${(((e.year as number) - minYear) / Math.max(1, maxYear - minYear)) * 100}%`, top: kinds.indexOf(e.kind) * 44 + 6 }}>
      <i className={cn('block h-[22px] w-[2px]',
        e.confidence === null || e.confidence === undefined ? 'bg-gap'
          : e.confidence > 0.85 ? 'bg-support' : e.confidence > 0.55 ? 'bg-observe' : 'bg-disputed')} />
      <em className="readout absolute left-1 top-[-2px] w-max max-w-[220px] truncate text-[9.5px] not-italic text-t3" title={e.original_time ?? e.label}>
        {(e.original_time ?? e.label ?? '（无原始纪年表述）').slice(0, 18)}
      </em>
    </span>
  );

  return (
    <div className="flex flex-col gap-3 p-3">
      <Panel title={remote.data ? `时间轴 ${minYear} — ${maxYear}（后端换算纪年）` : '时间轴'}
        meta={<span className="readout text-[10px] text-t4">{remote.data ? `${dated.length} 条有纪年 · ${undated.length} 条无` : '读取中'}</span>}>
        <StateLine state={remote.state} code={remote.code} status={remote.status} detail={remote.detail} />
        {!dated.length && remote.state === 'ok' ? <EmptyState kind="EMPTY_IN_DB" /> : (
          <div className="relative mb-3 h-[132px] border-b border-line">
            {kinds.slice(0, 3).map((k, band) => (
              <div key={k} className="absolute left-0 right-0 h-[38px] border-t border-line/60" style={{ top: band * 44 }}>
                <span className="readout absolute -top-4 left-0 text-[9.5px] text-t4">{k}（后端 kind）</span>
              </div>
            ))}
            {dated.map(cell)}
          </div>
        )}
        <div className="readout flex justify-between text-[10px] text-t4">
          <span>{minYear}</span><span>{Math.round((minYear + maxYear) / 2)}</span><span>{maxYear}</span>
        </div>
        <p className="mt-2 text-[11px] leading-relaxed text-t3">
          分带按后端返回的 <code className="readout text-[10.5px]">kind</code> 分，不自行归层。
          显示规则：<span className="text-t2">{remote.data?.display_rule ?? '未读取'}</span>
          <ProvenanceTag p={{ kind: 'endpoint', ref: 'GET /api/timeline → display_rule' }} />
        </p>
        <div className="mt-3 flex items-center gap-2 border border-dashed border-edge/60 bg-sunken px-2.5 py-2">
          <span className="readout text-[10.5px] text-gap">unresolved_dropped = {remote.data?.unresolved_dropped ?? '未读取'}</span>
          <span className="text-[11.5px] text-t2">
            取年失败的条目被后端整体丢弃并计数；空档<b>不代表"那个时代无事发生"</b>。
            {undated.length ? ` 另有 ${undated.length} 条返回了但无 year 字段。` : ''}
          </span>
          <ProvenanceTag p={{ kind: 'not_computed', gap: 'G-T1' }} />
        </div>
      </Panel>

      <Panel title={`条目明细（${items.length} 条真实返回）`}>
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>公元</TableHead><TableHead>原始纪年表述</TableHead><TableHead>换算区间</TableHead>
              <TableHead>类别</TableHead><TableHead>时间状态</TableHead><TableHead>置信</TableHead>
              <TableHead>地</TableHead><TableHead />
            </TableRow>
          </TableHeader>
          <TableBody>
            {items.slice(0, 200).map((e) => (
              <TableRow key={e.item_id}>
                <TableCell className="readout text-t1">{e.year ?? <span className="text-gap">未纪年</span>}</TableCell>
                <TableCell className="original max-w-[220px] truncate text-[13px] text-t2" title={e.original_time ?? ''}>
                  {e.original_time ?? <span className="text-gap">未记录</span>}
                </TableCell>
                <TableCell className="readout text-[10.5px] text-t3">
                  {e.normalized_start ?? '未换算'}{e.normalized_end && e.normalized_end !== e.normalized_start ? ` … ${e.normalized_end}` : ''}
                </TableCell>
                <TableCell><Badge variant="outline" className="readout border-line-strong text-chipunknown">{e.kind}</Badge></TableCell>
                <TableCell><StatusChip status={e.time_status as never} shape="claim" /></TableCell>
                <TableCell className="readout text-t3">{e.confidence === null || e.confidence === undefined ? '未记录' : e.confidence.toFixed(2)}</TableCell>
                <TableCell className="max-w-[140px] truncate text-t3">{e.place ?? '未定位'}</TableCell>
                <TableCell className="flex items-center gap-2">
                  <Link to={`/object/${e.ref_id}?kind=${e.kind}`} className="readout text-[10.5px] text-link hover:underline">对象 →</Link>
                  {e.location_id && e.version_id ? (
                    <Link to={`/reader/${e.version_id}?loc=${e.location_id}`} className="readout text-[10.5px] text-link hover:underline">原文 →</Link>
                  ) : null}
                </TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <p className="mt-2 text-[11px] text-t3">
          时间状态一律按后端 <code className="readout text-[10.5px]">time_status</code> 显示；
          UNKNOWN 不会被界面升格成 PROBABLE。规则版本 {items[0]?.rule_version ?? '未记录'}。
        </p>
      </Panel>
    </div>
  );
}

export function Coverage() {
  const cellsRemote = useRemote(() => api.coverage(), []);
  const [selected, setSelected] = useState<CoverageCell | null>(null);
  const cellEvid = useRemote(
    () => (selected ? api.coverageCellEvidence(selected.id) : Promise.reject(new Error('NO_CELL'))),
    [selected?.id ?? 'none'],
  );
  const cells = cellsRemote.data?.cells ?? [];
  const dims = useMemo(() => Array.from(new Set(cells.map((c) => c.dimensions.dimension ?? '未标注'))), [cells]);
  // 列序按真实计数排，不按字符串：字典序会把 1960|China 这类观测桶排在前面，
  // 而承载最多主张的 UNRESOLVED_TIME|UNRESOLVED_PLACE 被挤出可见列
  const buckets = useMemo(() => {
    const weight = new Map<string, number>();
    for (const c of cells) {
      const b = c.dimensions.bucket ?? 'UNRESOLVED';
      weight.set(b, (weight.get(b) ?? 0) + c.claim_count + c.observation_count);
    }
    return Array.from(new Set(cells.map((c) => c.dimensions.bucket ?? 'UNRESOLVED')))
      .sort((a, b) => (weight.get(b) ?? 0) - (weight.get(a) ?? 0) || a.localeCompare(b));
  }, [cells]);
  const BUCKET_CAP = 14;
  const certainty = useRemote(
    () => api.certainty(selected ? { time_bucket: bucketYear(selected.dimensions.bucket), place: bucketPlace(selected.dimensions.bucket) } : {}),
    [selected?.id ?? 'none'],
  );

  const countOf = (dim: string, bucket: string) => {
    const cell = cells.find((c) => (c.dimensions.dimension ?? '未标注') === dim && (c.dimensions.bucket ?? 'UNRESOLVED') === bucket);
    if (!cell) return null;
    return dim === 'observation' ? cell.observation_count : cell.claim_count;
  };

  return (
    <div className="flex flex-col gap-3 p-3">
      <Panel title="证据覆盖矩阵"
        meta={<span className="readout text-[10px] text-t4">{cellsRemote.data ? `${cells.length}/${cellsRemote.data.total} cell` : '读取中'}</span>}>
        <StateLine state={cellsRemote.state} code={cellsRemote.code} status={cellsRemote.status} detail={cellsRemote.detail} />
        <div className="mb-2 flex items-center gap-2 border border-dashed border-edge/60 bg-sunken px-2.5 py-2 text-[11.5px] text-t2">
          <span className="readout text-gap">G-CV1</span>
          后端 CoverageCell 实际只落 <code className="readout text-[10.5px]">dimension=claim|observation</code> 两类；
          12 维未落库 ⇒ 本页只画后端真有的维度，不补 12×5 空壳。
          <ProvenanceTag p={{ kind: 'endpoint', ref: 'GET /api/coverage → rule' }} />
        </div>
        {!cells.length && cellsRemote.state === 'ok' ? <EmptyState kind="EMPTY_IN_DB" /> : (
          <div className="overflow-auto">
            <table className="w-full border-collapse text-[11.5px]">
              <thead>
                <tr>
                  <th className="w-[110px] border-b border-line px-2 py-1.5 text-left font-normal text-t4">维度 \ 时间带|地点</th>
                  {buckets.slice(0, 14).map((b) => (
                    <th key={b} className="border-b border-line px-2 py-1.5 text-left font-normal readout text-[10px] text-t4">{b}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {dims.map((dim) => (
                  <tr key={dim}>
                    <td className="border-b border-line/60 px-2 py-1.5 text-t2">{dim}</td>
                    {buckets.slice(0, BUCKET_CAP).map((b) => {
                      const v = countOf(dim, b);
                      const cell = cells.find((c) => (c.dimensions.dimension ?? '未标注') === dim && (c.dimensions.bucket ?? 'UNRESOLVED') === b);
                      return (
                        <td key={b} className="border-b border-line/60 px-1 py-1">
                          <button
                            type="button"
                            disabled={!cell}
                            onClick={() => cell && setSelected(cell)}
                            title={cell ? `${dim} · ${b} · ${v} 条 · ${cell.coverage_level}` : '该组合后端没有 cell（未计算，不是 0）'}
                            className={cn('readout grid h-7 w-full place-items-center border text-[10.5px]',
                              cell ? 'cursor-pointer border-line bg-sunken text-t2 hover:border-accentline' : 'not-computed text-gap')}
                            style={cell ? { background: `color-mix(in srgb, var(--sem-observe) ${Math.round((0.08 + Math.min(0.42, (v ?? 0) / 2400)) * 100)}%, transparent)` } : undefined}
                          >
                            {cell ? v : '未计算'}
                          </button>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <p className="mt-2 text-[11px] text-t3">
          列按真实计数排序，只显示前 {BUCKET_CAP} / {buckets.length} 个 bucket（视图截断，不是后端只有这些）。
          格子里的「未计算」= 后端没有这个组合的 cell；<b className="text-t2">它不等于 0</b>。
          scope 不命中时后端现在返回 0 条并说明已知 scope（GAP-E8 已修：
          <code className="readout text-[10.5px]">fallback_applied=false</code>），
          当前 scope {cellsRemote.data?.scope_key ?? '—'} 命中 {cellsRemote.data?.matched ?? '—'} 格。
        </p>
      </Panel>

      <div className="grid grid-cols-2 gap-3">
        <Panel title="选中 cell 为什么是这个等级 · 逐证据出处"
          right={selected ? <ProvenanceTag p={{ kind: 'endpoint', ref: 'GET /api/coverage/{cell_id}/evidence' }} /> : undefined}>
          {selected ? (
            <div className="flex flex-col gap-1.5 text-[11.5px]">
              <div className="readout text-[10.5px] text-t2">{selected.id}</div>
              <div className="text-t1">{selected.dimensions.dimension} · {selected.dimensions.bucket}</div>
              <div className="text-t3">scope_key={selected.dimensions.scope_key ?? '未记录'} · 等级 <span className={cn('readout', LEVEL_CLS[selected.coverage_level] ?? 'text-t3')}>{selected.coverage_level}</span></div>
              <div className="text-t2">原始来源 {selected.source_count_raw} · 独立来源 {selected.source_count_independent}</div>
              <div className="text-t2">主张 {selected.claim_count} · 观测 {selected.observation_count}</div>
              <div className="text-t3">source_types={(selected.dimensions.source_types ?? []).join('/') || '未记录'}</div>
              <div className="text-t3">evidence_families={(selected.dimensions.evidence_families ?? []).join('/') || '未记录'}</div>

              {cellEvid.state === 'loading' ? <p className="text-[11px] text-t3">正在按同一套分桶函数取这一格的成员…</p> : null}
              {cellEvid.state === 'error' ? (
                <p className="text-[11px] text-gap">
                  该 Coverage Cell 尚无逐证据 provenance 出口：
                  {cellEvid.code ?? cellEvid.status ?? '不可达'}（不是"没有证据"，是取不到）
                </p>
              ) : null}
              {cellEvid.data ? (() => {
                const ev = cellEvid.data!;
                return (
                  <div className="flex flex-col gap-1.5 border-t border-line/70 pt-1.5">
                    <div className="text-t1">
                      为什么是 {ev.why.level}：{ev.why.rule} —— 独立簇 {ev.why.independent_clusters ?? '未记录'}，
                      阈值 {ev.why.thresholds.map((t) => `≥${t.at_least}=${t.level}`).join(' / ')}
                    </div>
                    {!ev.consistency.in_sync ? (
                      <div className="not-computed px-2 py-1 text-[11px] text-gap">
                        成员重算与存的那一行对不上（漂移：{JSON.stringify(ev.consistency.drift)}）⇒
                        下面的清单标为"未同步"，不冒充这一格的当前证据
                      </div>
                    ) : null}
                    <div className="text-t3">
                      成员：主张 {ev.counts.claims} · 观测 {ev.counts.observations} · 证据行 {ev.counts.evidence} · 版本 {ev.counts.sources}
                    </div>
                    <ul className="flex flex-col gap-1">
                      {ev.evidence.slice(0, 6).map((e) => (
                        <li key={e.evidence_id} className="flex items-center gap-2 border border-line bg-sunken px-2 py-1">
                          <span className="readout text-[10px] text-t4">{e.evidence_type}</span>
                          <Link to={`/object/${e.evidence_id}?kind=EVIDENCE`}
                            className="readout text-[10.5px] text-accentline">{e.evidence_id.slice(0, 12)}…</Link>
                          <span className="ml-auto readout text-[10px] text-t3">
                            conf {e.confidence ?? '未记录'}
                          </span>
                        </li>
                      ))}
                      {ev.evidence.length === 0 ? (
                        <li className="text-[11px] text-gap">这一格没有独立登记的 Evidence 行（计数只来自主张/观测本身）</li>
                      ) : null}
                    </ul>
                    <div className="flex flex-wrap gap-1">
                      {ev.claims.slice(0, 6).map((c) => (
                        <Link key={String(c.claim_id)} to={`/object/${c.claim_id}?kind=CLAIM`}
                          className="readout border border-line bg-sunken px-1.5 py-0.5 text-[10px] text-t2 hover:border-accentline">
                          claim {String(c.claim_id).slice(0, 8)}…
                        </Link>
                      ))}
                      {ev.observations.slice(0, 4).map((o) => (
                        /* 后端没有 GET /api/observations/{id}（只有 /api/datasets/observations/{id}/cell），
                           所以这里不给可点的链接：点进去只会得到 NO_ENDPOINT_FOR_KIND。 */
                        <span key={String(o.observation_id)}
                          title="观测 OBSERVATION 没有详情端点（后端只有 /api/datasets/observations/{id}/cell），不可点进对象档案"
                          className="readout cursor-not-allowed border border-line bg-sunken px-1.5 py-0.5 text-[10px] text-gap">
                          obs {String(o.observation_id).slice(0, 8)}…（无详情端点）
                        </span>
                      ))}
                    </div>
                    <div className="text-[11px] text-t3">
                      缺的证据家族：{ev.missing_families.join(' / ') || '无'} ·
                      独立簇代表版本 {ev.independence_clusters.length} 个
                    </div>
                  </div>
                );
              })() : null}
              <ProvenanceTag p={{ kind: 'endpoint', ref: 'GET /api/coverage → cells[]' }} />
            </div>
          ) : <EmptyState kind="NOT_QUERIED" gap="G-CV1" />}
        </Panel>
        <Panel title="确定性分布">
          {certainty.state === 'ok' && certainty.data ? (
            <div className="flex flex-col gap-1.5 text-[11.5px] text-t2">
              <div className="flex items-center gap-2">
                <span className="readout text-t4">factor</span>
                <span className="readout border border-line bg-sunken px-2 py-0.5">{String(certainty.data.factor ?? '未记录')}</span>
                <span className="readout border border-line bg-sunken px-2 py-0.5">{String(certainty.data.level ?? '未记录')}</span>
              </div>
              <div>cells {String(certainty.data.cells ?? '未记录')} · 原始来源 {String(certainty.data.raw_source_count ?? '未记录')} · 独立簇 {String(certainty.data.independent_cluster_count ?? '未记录')}</div>
              <div className="text-t3">{String(certainty.data.reason ?? '无理由记录')}</div>
              <ProvenanceTag p={{ kind: 'endpoint', ref: 'GET /api/coverage/certainty' }} />
            </div>
          ) : certainty.state === 'error' ? (
            <p className="text-[11px] text-gap">certainty 读取失败：{certainty.code ?? certainty.status ?? '—'}</p>
          ) : (
            <p className="text-[11px] text-t3">读取中…</p>
          )}
          <p className="mt-2 text-[11px] text-t3">不确定度是<b className="text-t2">一等信息</b>，必须常驻；比例只能来自端点，不能由界面拼。</p>
        </Panel>
      </div>
    </div>
  );
}

interface ConflictMember {
  ref_id?: string;
  ref_kind?: string;
  label?: string;
  stance?: string;
  evidence?: {
    evidence_id: string | null;
    source_title: string | null;
    locator_label: string;
    original_text: string;
    confidence: number | null;
    relation: string | null;
    independence_cluster: string;
    version_id: string | null;
  };
}

/** 对一组冲突记一条人工裁决。
 *
 *  后端只把这条当**记录**：写 Adjudication + 一条审计事件，不改写任何 Claim / FactCandidate，
 *  也不会把 Claim 提升成 Fact（服务端自己写着 never an in-place edit of source or derived truth）。
 *  所以这一块旁边必须把这句话写给用户看，免得"裁决过了"被读成"事实成立了"。
 *  四个动作是设计里已经达成共识的词表；后端不校验取值，界面就不替它自由发挥。
 */
const ADJUDICATION_DECISIONS = [
  ['KEEP_DISPUTED', '保持争议'],
  ['PREFER_MAJORITY_WITH_NOTE', '取多数并留注'],
  ['NEED_MORE_SOURCES', '需要更多史料'],
  ['TREAT_AS_OCR_ARTIFACT', '当作 OCR 伪影'],
] as const;

function AdjudicationForm({ conflictId, onRecorded }: {
  conflictId: string;
  onRecorded: () => void;
}) {
  const [decision, setDecision] = useState<string>(ADJUDICATION_DECISIONS[0][0]);
  const [reason, setReason] = useState('');
  const [refs, setRefs] = useState('');
  const write = useWrite<Record<string, unknown>>();

  return (
    <div className="flex flex-col gap-2 border-t border-line/70 pt-2">
      <h4 className="text-[12px] text-t1">记一条人工裁决</h4>
      <div className="grid grid-cols-2 gap-2">
        <label className="flex flex-col gap-1 text-[11.5px] text-t2">
          <span className="text-t3">动作</span>
          <Select value={decision} onValueChange={setDecision}>
            <SelectTrigger className="readout h-8 text-[11.5px]"><SelectValue /></SelectTrigger>
            <SelectContent>
              {ADJUDICATION_DECISIONS.map(([value, label]) => (
                <SelectItem key={value} value={value} className="readout text-[11.5px]">
                  {value}（{label}）
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </label>
        <label className="flex flex-col gap-1 text-[11.5px] text-t2">
          <span className="text-t3">证据引用（逗号分隔，可空）</span>
          <Input value={refs} onChange={(e) => setRefs(e.target.value)}
                 className="readout text-[11.5px]" spellCheck={false}
                 placeholder="例如 evidence:abc123,source_version:def456" />
        </label>
      </div>
      <label className="flex flex-col gap-1 text-[11.5px] text-t2">
        <span className="text-t3">理由（必填，后端缺它直接 422）</span>
        <Textarea value={reason} onChange={(e) => setReason(e.target.value)} rows={2}
                  className="text-[12px]" placeholder="为什么这么裁：依据哪一侧、缺什么、为什么现在裁" />
      </label>
      <WriteButton label="记录这条裁决" state={write.state}
                   blockedReason={reason.trim() ? null : '理由还没填'}
                   onSubmit={async () => {
                     const done = await write.run(
                       () => auditOps.recordAdjudication({
                         object_type: 'conflict',
                         object_ref: `conflict:${conflictId}`,
                         action: decision,
                         reason: reason.trim(),
                       }),
                       'POST /api/adjudications', 'auditOps.recordAdjudication');
                     if (done) onRecorded();
                   }} />
      <WriteOutcome state={write.state} describe={(d) => JSON.stringify(d).slice(0, 200)} />
      <p className="text-[10.5px] leading-relaxed text-t4">
        裁决是「记录」，不是改写：后端只写 Adjudication 与一条审计事件，
        不改 Claim、不改 FactCandidate、也不会把 Claim 提升为 Fact。
        证据引用目前以后端原样保存为准（界面不替它校验是否存在）。
      </p>
    </div>
  );
}

export function Conflicts() {
  const list = useRemote(() => api.conflicts(), [], (d) => !d.conflicts.length);
  const [openId, setOpenId] = useState<string | null>(null);
  const [adjudicated, setAdjudicated] = useState<string | null>(null);
  const detail = useRemote(
    () => (openId ? api.conflict(openId) : Promise.reject(new Error('NO_CONFLICT_SELECTED'))),
    [openId ?? 'none'],
  );

  return (
    <div className="flex flex-col gap-3 p-3">
      <Panel title={`冲突组 · 并存不裁决（${list.data?.conflicts.length ?? '读取中'} 组）`}>
        <StateLine state={list.state} code={list.code} status={list.status} detail={list.detail} />
        {/* useRemote 的 isEmpty 谓词把 0 组标成 empty；只认 ok 会让空列表既不画行
            也不画空态（实测屏上只剩 297 字符）。empty 与 ok 都要走到 EmptyState。 */}
        {!list.data?.conflicts.length && (list.state === 'empty' || list.state === 'ok')
          ? <EmptyState kind="EMPTY_IN_DB" /> : (
          <div className="flex flex-col gap-2.5">
            {(list.data?.conflicts ?? []).slice(0, 40).map((c) => {
              const row = c as Record<string, unknown>;
              const id = String(row.id ?? '');
              return (
                <article key={id} className="border border-line bg-sunken">
                  <header className="flex items-center gap-2 border-b border-line px-2.5 py-1.5">
                    <span className="readout text-[10px] text-t4">{id}</span>
                    <h3 className="text-[13px] text-t1">{String(row.topic ?? '（无 topic_key）')}</h3>
                    <StatusChip status={String(row.status) as never} shape="claim" />
                    <button type="button" onClick={() => setOpenId(id)}
                      className="readout ml-auto border border-line-strong px-2 py-0.5 text-[10.5px] text-t2 hover:border-accentline hover:text-t1">
                      展开两侧 →
                    </button>
                  </header>
                  <div className="px-2.5 py-1.5 text-[11.5px] text-t3">member_count = {String(row.member_count ?? '未记录')}</div>
                </article>
              );
            })}
          </div>
        )}
      </Panel>

      <Panel title={openId ? `冲突详情 ${openId.slice(0, 8)}…` : '冲突详情'}>
        {!openId ? <EmptyState kind="NOT_QUERIED" /> : detail.state === 'error' ? (
          <StateLine state={detail.state} code={detail.code} status={detail.status} detail={detail.detail} />
        ) : detail.state === 'loading' ? <p className="text-[11.5px] text-t3">读取中…</p> : (
          <div className="flex flex-col gap-2">
            <div className="text-[12px] text-t1">{String(detail.data?.summary ?? '无摘要')}</div>
            <div className="readout text-[10.5px] text-t3">
              sides={String(detail.data?.sides ?? '未记录')} · status={String(detail.data?.status ?? '未记录')} ·
              显示规则：{String(detail.data?.display_rule ?? '未记录')}
            </div>
            <div className="grid grid-cols-2 gap-2.5">
              {((detail.data?.members ?? []) as ConflictMember[]).slice(0, 6).map((m, i) => (
                <div key={i} className="border border-line bg-base p-2">
                  <div className="original text-[13.5px] leading-relaxed text-t1">{m.evidence?.original_text || m.label || '（无原文）'}</div>
                  <div className="readout mt-1.5 flex flex-wrap items-center gap-2 text-[10px] text-t3">
                    <span>{m.evidence?.source_title ?? '来源未记录'}</span>
                    {m.evidence?.evidence_id ? (
                      <Link to={`/object/${m.evidence.evidence_id}?kind=EVIDENCE`} className="text-link underline decoration-dotted">
                        {m.evidence.locator_label || '定位'}
                      </Link>
                    ) : <span className="text-gap">{m.evidence?.locator_label || '无 Evidence 行'}</span>}
                    {m.stance ? <StatusChip status={m.stance as never} shape="claim" /> : null}
                    <span>conf {m.evidence?.confidence?.toFixed(2) ?? '未记录'}</span>
                    <span>簇 {m.evidence?.independence_cluster || '未聚类'}</span>
                  </div>
                  <div className="readout mt-1 text-[10px] text-t4">{m.ref_kind} {m.ref_id}</div>
                </div>
              ))}
            </div>
            <p className="text-[11px] text-t3">
              家谱判读：{String(detail.data?.genealogy_note ?? '未记录')}；
              少数读法 {JSON.stringify(detail.data?.minority_readings ?? [])}；
              未决缺失 {JSON.stringify(detail.data?.unresolved_missingness ?? [])}。
              <ProvenanceTag p={{ kind: 'endpoint', ref: 'GET /api/conflicts/{id}' }} />
            </p>
            <GapNote id="G-EV1" />
            {adjudicated ? (
              <p className="text-[11px] leading-relaxed text-chipsupport">
                已记录一条裁决（{adjudicated}）。它出现在审计页的裁决清单里；
                冲突本身与 Claim 都不会因此改写。
              </p>
            ) : null}
            <AdjudicationForm conflictId={openId} onRecorded={() => setAdjudicated(new Date().toISOString())} />
          </div>
        )}
      </Panel>
    </div>
  );
}

export function Entities() {
  const [type, setType] = useState<string | undefined>(undefined);
  const remote = useRemote(() => api.entities({ limit: 60, entity_type: type }), [type ?? 'all']);
  const proposals = useRemote(() => api.mergeProposals(), []);
  const rows = (remote.data?.entities ?? []) as EntityRow[];

  return (
    <div className="flex flex-col gap-3 p-3">
      <Panel title="实体清单"
        meta={<span className="readout text-[10px] text-t4">{remote.data ? `total ${remote.data.total} · 本页 ${rows.length}` : '读取中'}</span>}>
        <StateLine state={remote.state} code={remote.code} status={remote.status} detail={remote.detail} />
        <div className="mb-2 flex items-center gap-1.5">
          {['', 'PERSON', 'PLACE', 'ORG'].map((t) => (
            <button key={t || 'all'} type="button" onClick={() => setType(t || undefined)}
              aria-pressed={(type ?? '') === t}
              className={'readout border px-2 py-0.5 text-[10.5px] ' + ((type ?? '') === t ? 'border-accentline bg-selection/35 text-accentline' : 'border-line-strong text-t3')}>
              {t || '全部'}
            </button>
          ))}
          <ProvenanceTag p={{ kind: 'endpoint', ref: 'GET /api/entities?entity_type=' }} />
        </div>
        {!rows.length && remote.state === 'ok' ? <EmptyState kind="EMPTY_IN_DB" /> : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>标识</TableHead><TableHead>名称</TableHead><TableHead>类别</TableHead>
                <TableHead>提及</TableHead><TableHead>主张</TableHead>
                <TableHead>原始来源</TableHead><TableHead>独立来源</TableHead>
                <TableHead>状态</TableHead><TableHead />
              </TableRow>
            </TableHeader>
            <TableBody>
              {rows.map((e) => (
                <TableRow key={e.entity_id}>
                  <TableCell className="readout text-[10.5px] text-t4" title={e.entity_id}>{e.entity_id.slice(0, 8)}…</TableCell>
                  <TableCell className="text-t1">{e.canonical_label || e.label || <span className="text-gap">未命名</span>}</TableCell>
                  <TableCell><Badge variant="outline" className="readout border-line-strong text-chipunknown">{e.entity_type}</Badge></TableCell>
                  <TableCell className="readout text-t2">{e.mentions}</TableCell>
                  <TableCell className="readout text-t2">{e.claims}</TableCell>
                  <TableCell className="readout text-t2">{e.source_count_raw}</TableCell>
                  <TableCell className="readout text-t2">{e.source_count_independent}</TableCell>
                  <TableCell><StatusChip status={(e.status ?? 'UNKNOWN') as never} shape={e.entity_type === 'PLACE' ? 'place' : e.entity_type === 'ORG' ? 'organization' : 'claim'} /></TableCell>
                  <TableCell>
                    <div className="flex items-center gap-2">
                      <Link to={`/object/${e.entity_id}?kind=ENTITY`} className="readout text-[10.5px] text-link hover:underline">档案 →</Link>
                      {e.entity_type === 'PLACE' ? <span className="readout text-[10px] text-gap">无几何 G-M1</span> : null}
                    </div>
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
        <p className="mt-2 text-[11px] text-t3">
          计数全部来自 <code className="readout text-[10.5px]">/api/entities</code> 的真实字段；
          <b className="text-t2">地名一律不画点</b>：没有任何 GET 端点返回内部地名几何（GAP-E15）。
        </p>
      </Panel>
      <div className="grid grid-cols-2 gap-3">
        <Panel title="实体归并待办">
          {proposals.state === 'ok' ? (
            <div className="flex flex-col gap-2 text-[11.5px] text-t2">
              {JSON.stringify(proposals.data).slice(0, 600) || '（空）'}
              <ProvenanceTag p={{ kind: 'endpoint', ref: 'GET /api/entity-resolution/proposals' }} />
            </div>
          ) : <p className="text-[11px] text-t3">{proposals.state === 'error' ? `读取失败 ${proposals.code ?? proposals.status ?? ''}` : '读取中…'}</p>}
          <div className="mt-2"><GapNote id="G-G1" /></div>
        </Panel>
        <Panel title="外部候选">
          <EmptyState kind="NOT_QUERIED" />
          <p className="mt-2 text-[11px] text-t3">
            <code className="readout text-[10.5px]">GET /api/external/candidates?kind=PLACE</code> 存在但本页未触发；
            未触发就显示空列表会被读成"没有候选"。
          </p>
        </Panel>
      </div>
    </div>
  );
}
