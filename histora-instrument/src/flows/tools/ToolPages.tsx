import { Badge } from '@/components/ui/badge';
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui/table';
import { EmptyState, GapNote, Panel, ProvenanceTag } from '@/components/histora/primitives';
import { api } from '@/api/client';
import { useRemote } from '@/api/live';
import type { GapId } from '@/flows/shared/gaps';
import { cn } from '@/lib/utils';

/* ==========================================================================
   模型控制页。Phase E：策略 / 模型 / provider 全部来自 /model-control/* 与 /models/*。
   后端没有的量写「未记录」，不写死示例模型名或示例状态。
   ========================================================================== */

const modeCls: Record<string, string> = {
  FIXED: 'border-transparent bg-chipsupport-bg text-chipsupport',
  PREFERRED_WITH_FALLBACK: 'border-transparent bg-chipobserve-bg text-chipobserve',
  AUTO: 'border-transparent bg-chipunknown-bg text-chipunknown',
  DISABLED: 'not-computed text-gap',
};

const text = (v: unknown): string => (v === null || v === undefined || v === '' ? '未记录' : String(v));
const rowsOf = (d: unknown, key: string): Array<Record<string, unknown>> => {
  if (!d || typeof d !== 'object') return [];
  const value = (d as Record<string, unknown>)[key];
  return Array.isArray(value) ? value.filter((x): x is Record<string, unknown> => !!x && typeof x === 'object') : [];
};

function Err({ remote, what }: {
  remote: { state: string; status: number | null; code: string | null };
  what: string;
}) {
  if (remote.state !== 'error') return null;
  return (
    <p className="mb-2 text-[11px] text-gap">
      {what} 读取失败：HTTP {remote.status ?? '网络失败'} · {remote.code ?? '—'} —— 本页不显示推测值。
    </p>
  );
}

export function ModelControlPage() {
  const routing = useRemote(() => api.routing(), []);
  const profiles = useRemote(() => api.modelProfiles(), []);
  const providers = useRemote(() => api.modelProviders(), []);
  const summary = useRemote(() => api.modelSummary(), []);

  const policyRows = rowsOf(routing.data, 'policies');
  const modelRows = rowsOf(profiles.data, 'models');
  const providerRows = rowsOf(providers.data, 'providers');
  const byProfileId = new Map(modelRows.map((m) => [String(m.model_profile_id ?? m.id), m]));

  return (
    <div className="flex flex-col gap-3 p-3">
      <Panel
        title="模型控制 · 路由策略"
        right={<span className="readout text-[10px] text-t4">/model-control/* 无 /api 别名 · /models/* 另有 /api/models/* 别名</span>}
      >
        <Err remote={routing} what="routing policies" />
        <div className="readout mb-2 flex flex-wrap gap-2 text-[10.5px] text-t3">
          <span>task_classes {routing.data ? routing.data.task_classes.length : '—'}</span>
          <span>modes {(routing.data?.modes ?? []).join(' / ') || '—'}</span>
          <span>策略 {policyRows.length} 条</span>
          <span>模型 {modelRows.length} 个</span>
          <span>provider {providerRows.length} 个</span>
        </div>
        {!policyRows.length && routing.state === 'ok' ? <EmptyState kind="EMPTY_IN_DB" /> : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>任务类</TableHead><TableHead>模式</TableHead><TableHead>主模型</TableHead>
                <TableHead>兜底</TableHead><TableHead>要求能力</TableHead><TableHead>出处</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {policyRows.map((p) => {
                const primary = byProfileId.get(String(p.primary_model_profile_id ?? ''));
                const fallbacks = Array.isArray(p.fallback_model_profile_ids) ? p.fallback_model_profile_ids : [];
                return (
                  <TableRow key={String(p.task_class ?? p.policy_id)}>
                    <TableCell className="text-t1">{text(p.task_class)}</TableCell>
                    <TableCell>
                      <Badge variant="outline" className={cn('readout', modeCls[String(p.mode ?? 'AUTO')] ?? 'border-line-strong text-t2')}>
                        {text(p.mode)}
                      </Badge>
                    </TableCell>
                    <TableCell className="readout text-[11px] text-t2">
                      {primary ? text(primary.model_id) : text(p.primary_model_profile_id)}
                    </TableCell>
                    <TableCell className="readout text-[10.5px] text-t3">
                      {fallbacks.length ? fallbacks.map((v) => String(v).slice(0, 8)).join(' · ') : '无'}
                    </TableCell>
                    <TableCell className="readout text-[10.5px] text-t3">
                      {Array.isArray(p.required_capabilities) ? p.required_capabilities.join('/') : '未记录'}
                    </TableCell>
                    <TableCell><ProvenanceTag p={{ kind: 'endpoint', ref: 'GET /model-control/routing' }} /></TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        )}
      </Panel>

      <Panel title={`已注册模型（${modelRows.length}）`} right={<ProvenanceTag p={{ kind: 'endpoint', ref: 'GET /models/profiles' }} />}>
        <Err remote={profiles} what="model profiles" />
        {!modelRows.length && profiles.state === 'ok' ? <EmptyState kind="EMPTY_IN_DB" /> : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>model_id</TableHead><TableHead>locality</TableHead><TableHead>状态</TableHead>
                <TableHead>能力来源</TableHead><TableHead>启用</TableHead><TableHead>大小</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {modelRows.map((m) => (
                <TableRow key={String(m.model_profile_id ?? m.id)}>
                  <TableCell className="readout text-[11px] text-t1">{text(m.model_id)}</TableCell>
                  <TableCell className="readout text-[10.5px] text-t2">{text(m.locality)}</TableCell>
                  <TableCell className={String(m.status ?? '').startsWith('BLOCKED') || m.status === 'UNAVAILABLE' ? 'readout text-gap' : 'readout text-t2'}>
                    {text(m.status)}
                  </TableCell>
                  <TableCell className="readout text-[10.5px] text-t3">{text(m.capability_source)}</TableCell>
                  <TableCell className="readout text-[10.5px] text-t3">
                    {m.enabled === true ? 'yes' : m.enabled === false ? 'no' : '未记录'}
                  </TableCell>
                  <TableCell className="readout text-[10.5px] text-t3">
                    {typeof m.size_bytes === 'number' ? `${(m.size_bytes / 1e9).toFixed(2)} GB` : '未记录'}
                  </TableCell>
                </TableRow>
              ))}
            </TableBody>
          </Table>
        )}
        {summary.data ? (
          <p className="readout mt-2 text-[10.5px] text-t4">summary：{JSON.stringify(summary.data).slice(0, 260)}</p>
        ) : null}
      </Panel>

      <Panel title={`Provider（${providerRows.length}）`} right={<ProvenanceTag p={{ kind: 'endpoint', ref: 'GET /models/providers' }} />}>
        <Err remote={providers} what="providers" />
        <div className="flex flex-col gap-1.5 text-[11.5px]">
          {providerRows.map((p) => (
            <div key={String(p.provider_id ?? p.id)} className="flex flex-wrap items-center gap-2 border border-line bg-sunken px-2.5 py-1.5">
              <span className="readout text-t1">{text(p.name)}</span>
              <span className="readout text-[10.5px] text-t3">{text(p.provider_type)}</span>
              <span className="readout text-[10.5px] text-t2">{text(p.locality)}</span>
              <span className="readout min-w-0 flex-1 truncate text-[10px] text-t4" title={String(p.base_url ?? '')}>{text(p.base_url)}</span>
              <span className="readout text-[10.5px] text-t3">状态 {text(p.status)}</span>
            </div>
          ))}
          {!providerRows.length && providers.state === 'ok' ? <EmptyState kind="EMPTY_IN_DB" /> : null}
        </div>
        <p className="mt-2 text-[11.5px] leading-relaxed text-t3">
          硬规则：<b className="text-t1">LOCAL_ONLY 分级下缺模型即失败并显示 BLOCKED_PRIVACY_POLICY</b>，
          不允许为了"跑通"而悄悄改用云模型；缺证据时宁可红着。
          用量与预算另有 <code className="readout text-[10.5px]">GET /model-control/usage</code>、
          <code className="readout text-[10.5px]"> GET /model-control/budget</code>。
        </p>
      </Panel>

      <Panel title="前缀不对称（后端事实，不是前端缺陷）">
        <div className="flex flex-col gap-2">
          <GapNote id="G-J1" extra="（因此耗时/产物类字段按后端真实值显示，缺则未记录）" />
          <div className="not-computed px-2.5 py-2 text-[11.5px] leading-relaxed text-t2">
            <div className="readout mb-1 text-gap">F-1</div>
            <code>/models/*</code> 同时挂在 <code>/api/models/*</code> 别名上，
            而 <code>/model-control/*</code> <b>没有</b> <code>/api</code> 别名。
            本页按各自真实前缀调用；契约检查里有一条专门验证这一点（含 <code>/api/model-control/…</code> 应为 404）。
          </div>
        </div>
      </Panel>
    </div>
  );
}

const IMPLEMENTED_TOOLS = ['acquisition', 'models', 'runs', 'golden', 'audit', 'storage'];

/** 未知工具 id：只说"这个屏不存在"，不列端点清单冒充可用 */
export function ToolStub({ id }: { id: string }) {
  const gapFor = (v: string): GapId | null =>
    v === 'rq' ? 'G-H1' : v === 'timeline' ? 'G-T1' : v === 'coverage' ? 'G-CV1'
      : v === 'conflicts' ? 'G-EV1' : v === 'entities' ? 'G-M1' : null;
  const gap = gapFor(id);
  return (
    <div className="flex flex-col gap-3 p-3">
      <Panel title={`未知工具路由 /tools/${id}`}>
        <p className="text-[11.5px] leading-relaxed text-t2">
          <code className="readout text-[10.5px]">/tools/:id</code> 只实现了 {IMPLEMENTED_TOOLS.join(' · ')}；
          <code className="readout text-[10.5px]">/tools/{id}</code> 不是工具页
          （{id} 在侧栏里是一等视图，路由在别处）。
          本页不列端点清单，以免看起来"该屏已可用"。
        </p>
        <div className="mt-2">{gap ? <GapNote id={gap} /> : null}</div>
      </Panel>
    </div>
  );
}
