import type { ReactNode } from 'react';
import { Badge } from '@/components/ui/badge';
import { Separator } from '@/components/ui/separator';
import { Tooltip, TooltipContent, TooltipTrigger } from '@/components/ui/tooltip';
import { GAPS, type GapId } from '@/flows/shared/gaps';
import { api } from '@/api/client';
import type { GateRow } from '@/api/client';
import { useRemote } from '@/api/live';
import type { EmptyKind, FactStatus, Provenance, TextLayerType } from '@/flows/shared/types';
import { cn } from '@/lib/utils';

/* ==========================================================================
   A · INSTRUMENT 的诚实性原语。所有屏共用，规则集中在这里：
   1) 认识论状态用「成对 chip（填充+文字，比值≥4.58）+ 形状」表达，颜色不参与维度；
   2) 任何数字必须挂 provenance；没有出处的数字显示为「未记录」而不是 0；
   3) 「未计算」用灰阶 45° 斜纹 + 虚线，不用颜色；
   4) 空态分三成因，各自给下一步动作。
   ========================================================================== */

type StatusKey = ClaimOrFactStatus;
type ClaimOrFactStatus = FactStatus | 'ASSERTED' | 'REPORTED' | 'RUMORED' | 'INFERRED' | 'DENIED' | 'UNCERTAIN';

const CHIP: Record<StatusKey, { cls: string; label: string }> = {
  VERIFIED: { cls: 'bg-chipsupport-bg text-chipsupport', label: '已证' },
  PROBABLE: { cls: 'bg-chipsupport-bg text-chipsupport', label: '可能成立' },
  DISPUTED: { cls: 'bg-chipdisputed-bg text-chipdisputed', label: '争议并存' },
  POSSIBLE: { cls: 'bg-chipdisputed-bg text-chipdisputed', label: '可能' },
  UNSUPPORTED: { cls: 'bg-chipoppose-bg text-chipoppose', label: '无支持' },
  DENIED: { cls: 'bg-chipoppose-bg text-chipoppose', label: '被否定' },
  UNKNOWN: { cls: 'bg-chipunknown-bg text-chipunknown', label: '未知' },
  ASSERTED: { cls: 'bg-chipobserve-bg text-chipobserve', label: '史料直陈' },
  REPORTED: { cls: 'bg-chipobserve-bg text-chipobserve', label: '据称' },
  RUMORED: { cls: 'bg-chipdisputed-bg text-chipdisputed', label: '传闻' },
  INFERRED: { cls: 'bg-chipinferred-bg text-chipinferred', label: '系统推断' },
  UNCERTAIN: { cls: 'bg-chipunknown-bg text-chipunknown', label: '存疑' },
};

/** 形状语法：与颜色正交，色盲与灰度打印下仍可辨 */
export function ShapeGlyph({ kind, className }: { kind: string; className?: string }) {
  const base = 'inline-block shrink-0 align-middle';
  switch (kind) {
    case 'claim':
      return <span aria-hidden className={cn(base, 'size-2.5 rounded-full border border-current', className)} />;
    case 'fact':
      return <span aria-hidden className={cn(base, 'size-2.5 rounded-full bg-current', className)} />;
    case 'fact_candidate':
      return <span aria-hidden className={cn(base, 'size-2.5 rounded-full hatch-fact border border-current', className)} />;
    case 'observation':
      return <span aria-hidden className={cn(base, 'size-2.5', className)} style={{ background: 'currentColor' }} />;
    case 'place':
    case 'event':
      return <span aria-hidden className={cn(base, 'size-2.5 rotate-45 border border-current', className)} />;
    case 'organization':
      return (
        <span
          aria-hidden
          className={cn(base, 'size-2.5 border border-current', className)}
          style={{ clipPath: 'polygon(25% 0,75% 0,100% 50%,75% 100%,25% 100%,0 50%)' }}
        />
      );
    default:
      return <span aria-hidden className={cn(base, 'size-2.5 rounded-full border border-current', className)} />;
  }
}

export function StatusChip({ status, shape }: { status: StatusKey; shape?: string }) {
  const c = CHIP[status];
  if (!c) {
    // 后端真实值可能不在 12 项词表里（CANDIDATE / SUPPORTS / OPEN / DRAFT …）。
    // 崩溃或悄悄套用别的颜色都不行：原样显示真实状态词，并声明它不在词表内。
    return (
      <Badge variant="outline" className="gap-1.5 border-line-strong px-1.5 font-normal readout text-t3">
        {shape ? <ShapeGlyph kind={shape} /> : null}
        词表外状态
        <span className="opacity-90">· {String(status ?? '未记录')}</span>
      </Badge>
    );
  }
  return (
    <Badge variant="outline" className={cn('gap-1.5 border-transparent px-1.5 font-normal readout', c.cls)}>
      {shape ? <ShapeGlyph kind={shape} /> : null}
      {c.label}
      <span className="opacity-70">· {status}</span>
    </Badge>
  );
}

/** 出处标注：hover 展开完整说明；这是本方向对"每个数字都要能问出处"的落实 */
function provenanceView(p: Provenance): { text: string; cls: string; title: string; note: string } {
  switch (p.kind) {
    case 'endpoint':
      return { text: p.ref, cls: 'text-support', title: '真实端点字段', note: '' };
    case 'derived':
      return { text: p.ref, cls: 'text-inferred', title: '派生层：可重建，不可单独作证据', note: p.ref };
    case 'not_computed': {
      const g = p.gap ? GAPS[p.gap] : undefined;
      return {
        text: '未计算',
        cls: 'text-unknown',
        title: g ? `${g.short} —— ${g.detail}` : '后端无该字段',
        note: g ? `${g.id} ${g.short}` : '后端无该字段',
      };
    }
  }
}

export function ProvenanceTag({ p }: { p: Provenance }) {
  const v = provenanceView(p);
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <span
          className={cn('readout cursor-help text-[10.5px] underline decoration-dotted underline-offset-2', v.cls)}
          style={p.kind === 'not_computed' ? { border: '1px dashed var(--edge-mid)', padding: '0 3px' } : undefined}
        >
          [{v.text}]
        </span>
      </TooltipTrigger>
      <TooltipContent className="max-w-[360px] font-mono text-[11px] leading-relaxed">
        {v.title}
      </TooltipContent>
    </Tooltip>
  );
}

export function Readout({
  label,
  value,
  unit,
  provenance,
  size = 'md',
  className,
}: {
  label: string;
  value: string | number;
  unit?: string;
  provenance: Provenance;
  size?: 'hero' | 'md' | 'sm';
  className?: string;
}) {
  return (
    <div className={cn('flex flex-col gap-1', className)}>
      <span className="text-[11px] tracking-wide text-t3 uppercase">{label}</span>
      <div className="flex items-baseline gap-1.5">
        <span
          className={cn(
            'readout text-t1',
            size === 'hero' && 'text-[40px] leading-none',
            size === 'md' && 'text-[20px]',
            size === 'sm' && 'text-[14px]',
          )}
        >
          {value}
        </span>
        {unit ? <span className="text-[11px] text-t3">{unit}</span> : null}
        <ProvenanceTag p={provenance} />
      </div>
    </div>
  );
}

/** 缺口/降级说明：必须带编号，不能只是一句"暂无数据" */
export function GapNote({ id, extra, className }: { id: GapId; extra?: string; className?: string }) {
  const g = GAPS[id];
  return (
    <div
      className={cn('not-computed flex flex-col gap-1 px-2.5 py-2 text-[11.5px] leading-relaxed', className)}
      role="note"
    >
      <div className="flex items-center gap-2">
        <span className="readout text-gap">{g.id}</span>
        <span className="text-t1">{g.short}</span>
        <Badge variant="outline" className="border-edgemid px-1 text-[10px] text-t3 readout">
          {g.level}
        </Badge>
      </div>
      <p className="text-t2">{g.detail}</p>
      <p className="text-t3">
        <span className="readout text-t2">UI 降级：</span>
        {g.fallback}
        {extra ? ` ${extra}` : ''}
      </p>
    </div>
  );
}

const EMPTY_COPY: Record<EmptyKind, { title: string; hint: string; action: string;
                                      unavailable: string }> = {
  EMPTY_IN_DB: {
    title: '库里确实没有',
    hint: '当前筛选条件下 0 条记录。若你预期有，请放宽时间带或清除维度筛选。',
    action: '放宽时间范围',
    unavailable: '这个视图没有接放宽时间范围的动作：它的时间带由上层作用域决定，'
      + '请到研究问题或球体上改作用域，而不是在这里点。',
  },
  NOT_QUERIED: {
    title: '尚未查询',
    hint: '该视图还没有发起请求。可能因为你还没选定作用域，或按需加载尚未触发。',
    action: '现在查询',
    unavailable: '这个视图没有接"现在查询"的动作：它按作用域自动取数，'
      + '选定研究问题之后会自己发起请求。',
  },
  NOT_IMPLEMENTED: {
    title: '后端未提供',
    hint: '这个视图需要的字段在当前 Contract 里不存在，已登记为缺口等待产品 Owner 决定，不用假数据填充。',
    action: '查看缺口说明',
    unavailable: '这一屏没有接缺口说明的出口：缺口登记在 gaps 表里，'
      + '需要产品 Owner 决定契约，不是这里能点开的东西。',
  },
};

export function EmptyState({
  kind,
  gap,
  onAction,
}: {
  kind: EmptyKind;
  gap?: GapId;
  onAction?: () => void;
}) {
  const c = EMPTY_COPY[kind];
  return (
    <div className="flex flex-col items-start gap-2 border border-line bg-sunken p-4">
      <div className="flex items-center gap-2">
        <ShapeGlyph kind="claim" className="text-t3" />
        <span className="text-[14px] text-t1">{c.title}</span>
        <Badge variant="outline" className="border-edgeweak px-1 text-[10px] text-t4 readout">
          {kind}
        </Badge>
      </div>
      <p className="max-w-[460px] text-[12px] leading-relaxed text-t2">{c.hint}</p>
      {kind === 'NOT_IMPLEMENTED' && gap ? <GapNote id={gap} /> : null}
      {/* 没有 handler 就不许渲染成一个能点的按钮：点了没反应比明确禁用更坏，
          因为它让人以为是产品卡住了。禁用时把**准确原因**写在 title 与文案里。 */}
      {onAction ? (
        <button
          type="button"
          onClick={onAction}
          className="readout mt-1 border border-edgestrong px-2 py-1 text-[11.5px] text-accentline hover:bg-overlay"
        >
          {c.action} →
        </button>
      ) : (
        <button
          type="button"
          disabled
          title={c.unavailable}
          aria-disabled="true"
          className="readout mt-1 cursor-not-allowed border border-line px-2 py-1 text-[11.5px] text-t4"
        >
          {c.action}（不可用）
        </button>
      )}
      {!onAction ? (
        <p className="max-w-[460px] text-[11px] leading-relaxed text-t4">{c.unavailable}</p>
      ) : null}
    </div>
  );
}

/** L1 面板：1px 边框 + 内高光，禁止阴影堆叠；标题栏常驻 */
export function Panel({
  title,
  meta,
  right,
  children,
  className,
  bodyClassName,
}: {
  title: string;
  meta?: ReactNode;
  right?: ReactNode;
  children: ReactNode;
  className?: string;
  bodyClassName?: string;
}) {
  return (
    <section className={cn('panel-l1 flex min-w-0 flex-col', className)}>
      <header className="flex h-8 items-center justify-between gap-3 border-b border-line px-3">
        <div className="flex min-w-0 items-center gap-2">
          <h2 className="truncate text-[12px] tracking-[0.08em] text-t2 uppercase">{title}</h2>
          {meta}
        </div>
        {right}
      </header>
      <div className={cn('min-w-0 flex-1 p-3', bodyClassName)}>{children}</div>
    </section>
  );
}

/** 每屏底部的「数据出处」折叠带：逐项写清真实端点 vs 设计占位 */
export function DataSourceStrip({ items }: { items: Array<{ label: string; p: Provenance }> }) {
  return (
    <details className="panel-l1 group px-3 py-2">
      <summary className="cursor-pointer list-none text-[11.5px] text-t3 select-none">
        <span className="readout text-t2">数据出处</span> · 本屏 {items.length} 项读数逐项交代（点开核对）
      </summary>
      <table className="mt-2 w-full text-[11.5px]">
        <tbody>
          {items.map((it) => (
            <tr key={it.label} className="border-t border-line/60">
              <td className="py-1 pr-3 align-top text-t2">{it.label}</td>
              <td className="py-1 align-top">
                <ProvenanceTag p={it.p} />
              </td>
              <td className="py-1 pl-3 align-top text-t3">{provenanceView(it.p).note}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}

/** 底部状态条：只报当前工作区的真实读数；没有端点的东西不许冒充实时值 */
export function StatusStrip({ extra }: { extra?: ReactNode }) {
  const storage = useRemote(() => api.storageStatus(), []);
  const versions = useRemote(() => api.versions(), []);
  const running = useRemote(() => api.jobs({ status: 'RUNNING', limit: 50 }), []);
  const derived = useRemote(() => api.derivedStatus(), []);
  const gates = useRemote(() => api.gates(), []);

  const graphLayer = (derived.data?.layers ?? []).find((l) => l.kind === 'graph');
  const data = storage.data;
  const groups = gates.data?.groups;

  /** 一组门禁的可见摘要：绿了几条 / 共几条，其余进 tooltip 逐条列名与原因。
   *  这里不合成任何状态词——status 全部来自后端 vocabulary。 */
  const summary = (rows?: GateRow[]) => {
    if (!rows || !rows.length) return null;
    const green = rows.filter((r) => r.status === 'SUCCEEDED');
    const rest = rows.filter((r) => r.status !== 'SUCCEEDED');
    return { green: green.length, total: rows.length, rest };
  };
  const runtimeSum = summary(groups?.runtime);
  const corpusSum = summary(groups?.research_corpus);
  const verdictRow = groups?.delivery?.find((d) => d.gate === 'declared_verdict');
  const declared = (verdictRow?.detail as { declared_verdict?: string } | undefined)?.declared_verdict;
  // "加载到了"只意味着读到了交付声明本身；读不到就显示未加载，不写死任何结论
  const deliveryLoaded = Boolean(verdictRow && verdictRow.status === 'SUCCEEDED' && declared);

  const gateTip = (rows?: GateRow[]) =>
    (rows ?? []).map((r) => `${r.gate} · ${r.status}${r.reason ? ' · ' + r.reason : ''}`).join('\n');

  return (
    <footer className="flex h-[28px] shrink-0 items-center gap-3 overflow-hidden border-t border-line bg-void px-3 text-[10.5px] whitespace-nowrap text-t3 readout">
      <span className={data?.state === 'READY' ? 'text-support' : 'text-disputed'}>
        ● STORAGE {data?.state ?? (storage.state === 'loading' ? '读取中' : `不可读 ${storage.code ?? storage.status ?? ''}`)}
      </span>
      <Separator orientation="vertical" className="h-3" />
      <span title={data?.workspace_id ?? ''}>workspace {data?.workspace_id ? `${data.workspace_id.slice(0, 8)}…` : '未记录'}</span>
      <span>
        app {versions.data?.app_version ?? '未记录'} / schema {versions.data?.schema_version ?? '未记录'}
      </span>
      <span>作业 {running.data ? running.data.jobs.length : '未读取'} running</span>
      <span>
        派生 {derived.data ? `stale=${derived.data.stale?.stale_total ?? '未报'} · graph ${derived.data.edges ?? '—'} 边` : '未读取'}
        {graphLayer?.built_at ? ` · 快照 ${graphLayer.built_at.slice(0, 19)}` : ''}
      </span>
      <Separator orientation="vertical" className="h-3" />
      {gates.state === 'loading' ? (
        <span>门禁 读取中</span>
      ) : !groups ? (
        <span className="text-gap" title={gates.detail ?? 'GET /api/gates 不可用'}>
          门禁未加载 · 三类状态未知
        </span>
      ) : (
        <>
          <span title={gateTip(groups.runtime)}>
            运行门禁 {runtimeSum ? `${runtimeSum.green}/${runtimeSum.total}` : '无条目'}
          </span>
          <span className={corpusSum && corpusSum.green === corpusSum.total ? 'text-support' : 'text-disputed'}
                title={gateTip(groups.research_corpus)}>
            语料门禁 {corpusSum ? `${corpusSum.green}/${corpusSum.total}` : '无条目'}
          </span>
          <span className="text-gap"
                title={gateTip(groups.delivery) +
                  '\n' + (gates.data?.no_inheritance ?? '')}>
            {/* 交付那一组永远标清它是"构建时的声明"，不是本机刚测出来的 */}
            {deliveryLoaded
              ? `交付构建 ${declared ?? '已读'} · scope=delivery_build · 非当前工作区实时测量`
              : '交付状态未加载'}
          </span>
        </>
      )}
      <span className="ml-auto text-t2">球体/档案/问题屏已接真实后端</span>
      {extra}
    </footer>
  );
}

/** 层身份：五层永不合并，每层自带来源与置信 */
export function LayerTag({ layer, confidence }: { layer: TextLayerType; confidence?: number }) {
  const cls: Record<TextLayerType, string> = {
    ORIGINAL_IMAGE: 'bg-chipunknown-bg text-chipunknown',
    OCR: 'bg-chipobserve-bg text-chipobserve',
    TRANSCRIPTION: 'bg-chipsupport-bg text-chipsupport',
    NORMALIZED_TEXT: 'bg-chipinferred-bg text-chipinferred',
    MODERN: 'bg-chipinferred-bg text-chipinferred',
  };
  return (
    <Badge variant="outline" className={cn('border-transparent px-1.5 readout', cls[layer])}>
      {layer}
      {confidence !== undefined ? ` ${confidence.toFixed(4)}` : ''}
    </Badge>
  );
}
