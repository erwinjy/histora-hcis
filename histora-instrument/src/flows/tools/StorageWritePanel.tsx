/**
 * 库与工作区的写入面板（D1-3 PHASE 2 / PHASE 5）。
 *
 * Owner 的三条要求在这里落成结构，不是落成注释：
 *  1. 用户必须能自己选研究数据目录 —— 所以所有路径输入框**默认是空的**，
 *     绝不预填开发根 `D:\Project\历史知识库`，也不预填任何盘符；
 *     把开发根烘进产品等于要求每个用户都有 D 盘。
 *  2. 不可用的动作要禁用并说明原因，不留死按钮 —— 由 `WriteButton` 统一处理。
 *  3. 写入成功之后必须把列表**重新读一遍**，让界面显示的是库里的新状态，
 *     而不是本地 state 里乐观拼出来的一行。
 */
import { useState } from 'react';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Checkbox } from '@/components/ui/checkbox';
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from '@/components/ui/select';
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from '@/components/ui/table';
import { Panel } from '@/components/histora/primitives';
import { api, type LibraryRow } from '@/api/client';
import { useRemote } from '@/api/live';
import {
  LIBRARY_STATUSES, LIBRARY_TYPES, UNAVAILABLE_OPERATIONS, libraryOps, workspaceOps,
  type LibraryStatus, type LibraryType,
} from '@/api/writeOps';
import { WriteButton, ConfirmWriteButton, WriteOutcome, useWrite } from '@/flows/shared/writeAction';

const PATH_PLACEHOLDER = '例如 E:\\史料库\\primary（留空则不发请求）';

function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <label className="flex flex-col gap-1 text-[11.5px] text-t2">
      <span className="text-t3">{label}</span>
      {children}
      {hint ? <span className="text-[10.5px] leading-relaxed text-t4">{hint}</span> : null}
    </label>
  );
}

/** 注册 / 认领一个资料库。 */
function LibraryRegister({ onWritten }: { onWritten: () => void }) {
  const [root, setRoot] = useState('');
  const [name, setName] = useState('');
  const [kind, setKind] = useState<LibraryType>('SOURCE');
  const [readOnly, setReadOnly] = useState(false);
  const [priority, setPriority] = useState('0');
  const [mode, setMode] = useState<'register' | 'discover'>('register');
  const write = useWrite<Record<string, unknown>>();

  const missing = [
    !root.trim() ? 'root' : null,
    mode === 'register' && !name.trim() ? 'name' : null,
  ].filter(Boolean) as string[];

  const submit = async () => {
    const priorityNumber = Number.parseInt(priority, 10);
    const outcome = mode === 'discover'
      ? await write.run(() => libraryOps.discover(root), 'POST /api/libraries/discover')
      : await write.run(() => libraryOps.register({
        root, name, library_type: kind, read_only: readOnly,
        priority: Number.isNaN(priorityNumber) ? 0 : priorityNumber,
      }), 'POST /api/libraries/register');
    if (outcome) onWritten();
  };

  return (
    <div className="flex flex-col gap-2.5">
      <div className="flex flex-wrap items-center gap-2">
        <Button size="sm" variant={mode === 'register' ? 'default' : 'outline'}
                onClick={() => setMode('register')} className="readout text-[11px]">注册新库</Button>
        <Button size="sm" variant={mode === 'discover' ? 'default' : 'outline'}
                onClick={() => setMode('discover')} className="readout text-[11px]">
          认领已有库（带 marker）
        </Button>
      </div>
      <Field label="库根目录（由你选，不预填任何路径）"
             hint="目录不存在、盘符不在场、或没有写权限时，后端会按名拒绝（例如 LIBRARY_ROOT_*），界面原样显示。">
        <Input value={root} onChange={(e) => setRoot(e.target.value)} placeholder={PATH_PLACEHOLDER}
               className="readout text-[11.5px]" spellCheck={false} />
      </Field>
      {mode === 'register' ? (
        <div className="grid grid-cols-3 gap-2">
          <Field label="名称"><Input value={name} onChange={(e) => setName(e.target.value)}
                                    className="text-[11.5px]" placeholder="例如 明清档案primary" /></Field>
          <Field label="类型">
            <Select value={kind} onValueChange={(v) => setKind(v as LibraryType)}>
              <SelectTrigger className="readout h-8 text-[11.5px]"><SelectValue /></SelectTrigger>
              <SelectContent>
                {LIBRARY_TYPES.map((t) => <SelectItem key={t} value={t} className="readout text-[11.5px]">{t}</SelectItem>)}
              </SelectContent>
            </Select>
          </Field>
          <Field label="优先级"><Input value={priority} onChange={(e) => setPriority(e.target.value)}
                                      className="readout text-[11.5px]" inputMode="numeric" /></Field>
        </div>
      ) : (
        <p className="text-[11px] leading-relaxed text-t3">
          认领用于"从别的机器拷来的盘"：目录里已有库 marker 时按 marker 里的身份接管，
          没有 marker 也没有注册记录时后端回 <span className="readout">LIBRARY_NOT_DISCOVERABLE</span>。
        </p>
      )}
      {mode === 'register' ? (
        <label className="flex items-center gap-2 text-[11.5px] text-t2">
          <Checkbox checked={readOnly} onCheckedChange={(v) => setReadOnly(v === true)} />
          只读库（写入会被硬拒，不是警告）
        </label>
      ) : null}
      <WriteButton label={mode === 'discover' ? '认领这个库' : '注册这个库'} state={write.state}
                   onSubmit={submit}
                   blockedReason={missing.length ? `还没填：${missing.join('、')}` : null} />
      <WriteOutcome state={write.state}
                    describe={(d) => JSON.stringify(d).slice(0, 220)} />
    </div>
  );
}

/** 工作区级的动作：认领 / 校验 / 备份 / 组件改址。 */
function WorkspaceActions({ onWritten }: { onWritten: () => void }) {
  const [root, setRoot] = useState('');
  const [component, setComponent] = useState('');
  const [componentPath, setComponentPath] = useState('');
  const locate = useWrite<Record<string, unknown>>();
  const verify = useWrite<Record<string, unknown>>();
  const backup = useWrite<Record<string, unknown>>();
  const setComp = useWrite<Record<string, unknown>>();

  return (
    <div className="flex flex-col gap-3">
      <Field label="工作区根目录（换机器 / 换盘之后认领用）"
             hint="这里不预填开发根：产品不许把 D:\Project\历史知识库 当成用户必须有的位置。">
        <Input value={root} onChange={(e) => setRoot(e.target.value)}
               placeholder="例如 F:\\Histora\\workspace" className="readout text-[11.5px]" spellCheck={false} />
      </Field>
      <div className="flex flex-wrap items-start gap-3">
        <div className="flex flex-col gap-1">
          <WriteButton label="认领这个工作区" state={locate.state}
                       blockedReason={root.trim() ? null : '还没填 root'}
                       onSubmit={async () => {
                         const done = await locate.run(() => workspaceOps.locate(root),
                           'POST /api/workspace/locate');
                         if (done) onWritten();
                       }} />
          <WriteOutcome state={locate.state} describe={(d) => JSON.stringify(d).slice(0, 200)} />
        </div>
        <div className="flex flex-col gap-1">
          <WriteButton label="校验工作区" state={verify.state}
                       onSubmit={async () => {
                         const done = await verify.run(() => workspaceOps.verify(),
                           'POST /api/workspace/verify');
                         if (done) onWritten();
                       }} />
          <WriteOutcome state={verify.state} describe={(d) => JSON.stringify(d).slice(0, 200)} />
        </div>
        <div className="flex flex-col gap-1">
          <WriteButton label="做一次备份" state={backup.state}
                       onSubmit={async () => {
                         const done = await backup.run(() => workspaceOps.backup(),
                           'POST /api/workspace/backup');
                         if (done) onWritten();
                       }} />
          <WriteOutcome state={backup.state} describe={(d) => JSON.stringify(d).slice(0, 200)} />
        </div>
      </div>
      <div className="grid grid-cols-2 gap-2 border-t border-line/70 pt-2">
        <Field label="组件名"><Input value={component} onChange={(e) => setComponent(e.target.value)}
                                    className="readout text-[11.5px]" placeholder="例如 source_vault" /></Field>
        <Field label="组件新位置"><Input value={componentPath} onChange={(e) => setComponentPath(e.target.value)}
                                        className="readout text-[11.5px]" placeholder={PATH_PLACEHOLDER} /></Field>
      </div>
      <div className="flex flex-col gap-1">
        <WriteButton label="把这个组件指到新位置" state={setComp.state}
                     blockedReason={component.trim() && componentPath.trim()
                       ? null : '组件名与新位置都要填'}
                     onSubmit={async () => {
                       const done = await setComp.run(
                         () => workspaceOps.setComponent(component, componentPath),
                         'POST /api/workspace/component');
                       if (done) onWritten();
                     }} />
        <WriteOutcome state={setComp.state} describe={(d) => JSON.stringify(d).slice(0, 200)} />
      </div>
    </div>
  );
}

/** 已注册库的读+改：状态切换与就地校验。 */
type LibraryVerification = {
  library_id?: string;
  registered_status?: string;
  live_availability?: {
    state?: string; reason?: string; root_exists?: boolean; is_dir?: boolean;
    marker_present?: boolean; identity_match?: boolean | null;
    writable?: boolean | null; read_only?: boolean | null;
  };
  content_availability?: {
    state?: string; locations?: number; present?: number; missing?: number;
    unchecked?: number; missing_locations?: { relative_path?: string; reason?: string }[];
  };
};

function liveTone(state: string | undefined): string {
  if (state === 'ACCESSIBLE') return 'text-chipsupport';
  if (state === 'ROOT_READ_ONLY') return 'text-chipdisputed';
  if (state) return 'text-chipoppose';
  return 'text-t4';
}

function LibraryLiveCell({ verification, error }: {
  verification: LibraryVerification | undefined;
  error: { code?: string | null; status?: number | null; detail?: string | null } | null;
}) {
  if (error) {
    return (
      <span className="readout text-[10.5px] text-chipoppose">
        实测失败 {error.code ?? ''}{error.status ? ` HTTP ${error.status}` : ''}
      </span>
    );
  }
  if (!verification) return <span className="text-[10.5px] text-t4">实测中…</span>;
  const live = verification.live_availability ?? {};
  const content = verification.content_availability ?? {};
  const missing = content.missing ?? 0;
  return (
    <div className="flex flex-col gap-0.5 text-[10.5px] leading-relaxed">
      <span className="readout">
        <span className="text-t4">本次实测：</span>
        <b className={liveTone(live.state)}>{live.state ?? 'UNVERIFIED'}</b>
        {live.reason ? <span className="ml-1 text-t3">{live.reason}</span> : null}
      </span>
      <span className="readout text-t3">
        物理副本：<b className={missing ? 'text-chipoppose' : content.locations ? 'text-chipsupport' : 'text-t4'}>
          {content.state ?? 'UNVERIFIED'}
        </b>
        {typeof content.locations === 'number'
          ? `（在场 ${content.present ?? 0} / 登记 ${content.locations}`
            + (missing ? ` · 缺 ${missing}` : '')
            + (content.unchecked ? ` · 未查 ${content.unchecked}` : '') + '）'
          : null}
      </span>
      {missing ? (
        <span className="text-chipdisputed">
          缺的是这一库的副本，不等于全部史料损坏；其他库只要还有一份可达，Reader 仍能读。
        </span>
      ) : null}
    </div>
  );
}

function LibraryTable({ rows, onChanged }: { rows: LibraryRow[]; onChanged: () => void }) {
  const [selected, setSelected] = useState<string | null>(null);
  const [refresh, setRefresh] = useState(0);
  const bump = () => {
    setRefresh((n) => n + 1);
    onChanged();
  };
  const verifications = useRemote(
    () => Promise.all(rows.map((row) => libraryOps.verify(row.library_id))),
    [refresh, rows.map((row) => row.library_id).join(',')],
  );
  const verificationById = new Map<string, LibraryVerification>(
    ((verifications.data ?? []) as Record<string, unknown>[]).map(
      (item) => [String(item.library_id ?? ''), item as LibraryVerification]),
  );
  const [status, setStatus] = useState<LibraryStatus>('ONLINE');
  const [reason, setReason] = useState('');
  const [newRoot, setNewRoot] = useState('');
  const setStatusWrite = useWrite<Record<string, unknown>>();
  const verifyWrite = useWrite<Record<string, unknown>>();
  const rootWrite = useWrite<Record<string, unknown>>();
  const current = rows.find((row) => row.library_id === selected) ?? null;

  if (!rows.length) {
    return <p className="text-[11.5px] text-t3">注册表里还没有库（后端返回 count=0）。</p>;
  }
  return (
    <div className="flex flex-col gap-2">
      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>名称</TableHead><TableHead>library_id</TableHead>
            <TableHead>类型</TableHead><TableHead>登记状态</TableHead>
            <TableHead>本次实测 / 物理副本</TableHead>
            <TableHead>只读</TableHead><TableHead>根目录</TableHead><TableHead />
          </TableRow>
        </TableHeader>
        <TableBody>
          {rows.map((row) => (
            <TableRow key={row.library_id}>
              <TableCell className="text-t1">{row.name}</TableCell>
              <TableCell className="readout text-[10px] text-t3">{row.library_id.slice(0, 12)}…</TableCell>
              <TableCell className="readout text-[10.5px] text-t2">{row.library_type}</TableCell>
              <TableCell>
                <span className="readout text-[10.5px] text-t2">{row.status}</span>
                <span className="ml-1 text-[10px] text-t4">（登记值，不是实测）</span>
                {row.availability_reason
                  ? <div className="text-[10.5px] text-gap">{row.availability_reason}</div> : null}
              </TableCell>
              <TableCell className="max-w-[360px]">
                <LibraryLiveCell verification={verificationById.get(row.library_id)}
                                 error={verifications.state === 'error'
                                   ? { code: verifications.code, status: verifications.status,
                                       detail: verifications.detail }
                                   : null} />
              </TableCell>
              <TableCell className="readout text-[10.5px] text-t3">{row.read_only ? '是' : '否'}</TableCell>
              <TableCell className="readout max-w-[260px] truncate text-[10px] text-t4"
                         title={row.root_path}>{row.root_path}</TableCell>
              <TableCell>
                <Button size="sm" variant="outline" className="readout text-[10.5px]"
                        onClick={() => setSelected(row.library_id)}>选中</Button>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
      <div className="flex flex-wrap items-center gap-2 text-[10.5px] text-t3">
        <Button size="sm" variant="outline" className="readout text-[10.5px]"
                onClick={bump}>刷新实测状态</Button>
        <span>
          登记状态来自库行；本次实测由 <code className="readout">POST /api/libraries/&#123;id&#125;/verify</code>{' '}
          现场量根目录、marker 身份与每一条物理副本。两者不一致时，以实测为准，不改写登记值。
        </span>
      </div>
      <div className="flex flex-wrap items-end gap-2 border-t border-line/70 pt-2">
        <Field label="改状态">
          <Select value={status} onValueChange={(v) => setStatus(v as LibraryStatus)}>
            <SelectTrigger className="readout h-8 w-[150px] text-[11.5px]"><SelectValue /></SelectTrigger>
            <SelectContent>
              {LIBRARY_STATUSES.map((s) => (
                <SelectItem key={s} value={s} className="readout text-[11.5px]">{s}</SelectItem>))}
            </SelectContent>
          </Select>
        </Field>
        <Field label="原因（写进库状态历史）">
          <Input value={reason} onChange={(e) => setReason(e.target.value)} className="text-[11.5px]"
                 placeholder="例如 外置盘已拔出" />
        </Field>
        <div className="flex flex-col gap-1">
          <WriteButton label="写入状态" state={setStatusWrite.state}
                       blockedReason={current ? null : '先在表里选中一个库'}
                       onSubmit={async () => {
                         if (!current) return;
                         const done = await setStatusWrite.run(
                           () => libraryOps.setStatus(current.library_id, status, reason || undefined),
                           'POST /api/libraries/{library_id}/status');
                         if (done) bump();
                       }} />
          <WriteOutcome state={setStatusWrite.state} describe={(d) => JSON.stringify(d).slice(0, 180)} />
        </div>
        <div className="flex flex-col gap-1">
          <WriteButton label="就地校验这个库" state={verifyWrite.state}
                       blockedReason={current ? null : '先在表里选中一个库'}
                       onSubmit={async () => {
                         if (!current) return;
                         const done = await verifyWrite.run(
                           () => libraryOps.verify(current.library_id),
                           'POST /api/libraries/{library_id}/verify');
                         if (done) bump();
                       }} />
          <WriteOutcome state={verifyWrite.state} describe={(d) => JSON.stringify(d).slice(0, 180)} />
        </div>
      </div>
      <div className="flex flex-wrap items-end gap-2 border-t border-line/70 pt-2">
        <Field label="把选中的库指到新根目录（身份不变）"
               hint="先把目录连同 .histora-library.json 一起搬到新位置，再来这里改指；没有 marker 的目标会被后端按名拒（LIBRARY_MARKER_MISSING）。只改库这一行记的物理路径，Source / SourceVersion / 字节不搬家也不复制 —— 产品不宣称自动迁移。">
          <Input value={newRoot} onChange={(e) => setNewRoot(e.target.value)}
                 className="readout min-w-[320px] text-[11.5px]" spellCheck={false}
                 placeholder="例如 F:\\史料库\\primary（留空则不发请求）" />
        </Field>
        <div className="flex flex-col gap-1">
          <ConfirmWriteButton label="改指这个库的根" state={rootWrite.state}
                              what={current
                                ? `将把 ${current.name}（${current.library_id.slice(0, 12)}…）`
                                  + ` 的根从 ${current.root_path} 改到 ${newRoot || '（还没填）'}；`
                                  + '再次点击才发请求。'
                                : '先选中一个库。'}
                              blockedReason={!current ? '先在表里选中一个库'
                                : newRoot.trim() ? null : '新根目录还没填'}
                              onSubmit={async () => {
                                if (!current) return;
                                const done = await rootWrite.run(
                                  () => libraryOps.updateRoot(current.library_id, newRoot.trim()),
                                  'POST /api/libraries/{library_id}/root',
                                  'libraryOps.updateRoot');
                                if (done) bump();
                              }} />
          <WriteOutcome state={rootWrite.state}
                        describe={(d) => JSON.stringify(d).slice(0, 220)} />
        </div>
      </div>
    </div>
  );
}

/** 工作区这一侧的真实读数：根、数据库与各组件的实际落点；未配置时才给"建"的入口。
 *
 *  P4 才加这一段，理由有两个：PHASE 4 要求"应用内能看到真实的库/数据库位置"；
 *  而 `workspaceOps.initialize` 一直有操作没有入口 —— 只有 first_run_complete 为假时才该出现，
 *  一个已配置好的应用里摆一个"建工作区"按钮只会让人误点出第二个工作区。 */
function WorkspaceStateAndInit({ onWritten }: { onWritten: () => void }) {
  const status = useRemote(() => api.storageStatus(), []);
  const [root, setRoot] = useState('');
  const write = useWrite<Record<string, unknown>>();
  const value = status.data;
  const configured = value?.first_run_complete === true;

  return (
    <div className="flex flex-col gap-2 border border-line bg-sunken p-2.5">
      <div className="flex flex-wrap items-center gap-2">
        <h4 className="text-[12px] text-t1">工作区与数据库落点</h4>
        <span className="readout text-[10px] text-t4">GET /api/storage/status</span>
      </div>
      {status.state === 'error' ? (
        <p className="text-[11.5px] text-chipoppose">
          <span className="readout">{status.code}</span>
          {status.status ? <span className="readout text-t4"> HTTP {status.status}</span> : null}
          <span className="text-t2">　{status.detail}</span>
        </p>
      ) : !value ? <p className="text-[11.5px] text-t3">读取中…</p> : (
        <div className="flex flex-col gap-1 text-[11px] leading-relaxed">
          <div className="text-t3">状态 <span className="readout text-t1">{value.state}</span>
            {' · '}workspace_id <span className="readout text-t1">{value.workspace_id ?? '未记录'}</span>
            {' · '}首配完成 <span className="readout text-t1">{String(value.first_run_complete)}</span>
          </div>
          <div className="text-t3">工作区根
            <span className="readout ml-1 break-all text-t2">{value.workspace_root ?? '未记录'}</span>
          </div>
          <div className="flex flex-col gap-0.5">
            {Object.entries(value.components ?? {}).map(([key, where]) => (
              <div key={key} className="text-t3">
                组件 <span className="readout text-t1">{key}</span>
                <span className="readout ml-1 break-all text-t2">{where}</span>
              </div>
            ))}
            {!Object.keys(value.components ?? {}).length
              ? <span className="text-t3">后端没有交出组件落点（components 为空）</span> : null}
          </div>
        </div>
      )}
      {!configured && value ? (
        <div className="flex flex-wrap items-end gap-2 border-t border-line/70 pt-2">
          <Field label="在一个空目录上建工作区"
                 hint="首配屏没走完时这里可以补；已配置的工作区不会被这里覆盖（后端会按名拒）。">
            <Input value={root} onChange={(e) => setRoot(e.target.value)}
                   className="readout min-w-[320px] text-[11.5px]" spellCheck={false}
                   placeholder="例如 F:\\Histora\\workspace（留空则不发请求）" />
          </Field>
          <div className="flex flex-col gap-1">
            <ConfirmWriteButton label="在这里建工作区" state={write.state}
                                what={`将在 ${root || '（还没填）'} 建工作区并登记；再次点击才发请求。`}
                                blockedReason={root.trim() ? null : '目录还没填'}
                                onSubmit={async () => {
                                  const done = await write.run(
                                    () => workspaceOps.initialize(root.trim()),
                                    'POST /api/workspace/initialize',
                                    'workspaceOps.initialize');
                                  if (done) onWritten();
                                }} />
            <WriteOutcome state={write.state} describe={(d) => JSON.stringify(d).slice(0, 200)} />
          </div>
        </div>
      ) : null}
    </div>
  );
}

export function StorageWritePanel() {
  const libraries = useRemote(() => api.libraries(), []);
  const rows = libraries.data?.libraries ?? [];
  const reload = libraries.reload;

  return (
    <Panel title="写入：工作区与资料库" meta={
      <span className="readout text-[10px] text-t4">
        GET /api/libraries · POST /api/workspace/* · POST /api/libraries/*
      </span>
    }>
      <div className="flex flex-col gap-3">
        {libraries.state === 'error' ? (
          <p className="text-[11.5px] text-chipoppose">
            <span className="readout">{libraries.code}</span>
            {libraries.status ? <span className="readout text-t4"> HTTP {libraries.status}</span> : null}
            <span className="text-t2">　{libraries.detail}</span>
          </p>
        ) : null}
        <div className="grid grid-cols-2 gap-3">
          <div className="flex flex-col gap-2 border border-line bg-sunken p-2.5">
            <h4 className="text-[12px] text-t1">资料库</h4>
            <LibraryRegister onWritten={reload} />
          </div>
          <div className="flex flex-col gap-2 border border-line bg-sunken p-2.5">
            <h4 className="text-[12px] text-t1">工作区</h4>
            <WorkspaceActions onWritten={reload} />
          </div>
        </div>
        <WorkspaceStateAndInit onWritten={reload} />
        <div className="flex flex-col gap-2 border border-line bg-sunken p-2.5">
          <div className="flex items-center justify-between">
            <h4 className="text-[12px] text-t1">
              已注册库 <span className="readout text-t4">{libraries.data?.count ?? '未读取'}</span>
            </h4>
            <Button size="sm" variant="outline" className="readout text-[10.5px]" onClick={reload}>
              重新读取
            </Button>
          </div>
          {libraries.state === 'loading'
            ? <p className="text-[11.5px] text-t3">读取中…</p>
            : <LibraryTable rows={rows} onChanged={reload} />}
          <p className="text-[10.5px] leading-relaxed text-t4">
            当前项目 <span className="readout">{libraries.data?.project_id ?? '未设置'}</span>；
            允许角色 <span className="readout">{(libraries.data?.allowed_roles ?? []).join('/') || '未读取'}</span>；
            允许状态 <span className="readout">{(libraries.data?.allowed_statuses ?? []).join('/') || '未读取'}</span>。
          </p>
        </div>
        <div className="flex flex-col gap-1.5 border border-line bg-sunken p-2.5">
          <h4 className="text-[12px] text-gap">后端没有契约，因此不可用</h4>
          {UNAVAILABLE_OPERATIONS.map((item) => (
            <div key={item.operation} className="flex flex-col gap-0.5 text-[11px] leading-relaxed text-t3">
              <span className="text-t2">
                <b className="text-t1">{item.operation}</b>
                　<span className="readout text-gap">UNAVAILABLE</span>
              </span>
              <span>缺失契约：<span className="readout">{item.missing_contract}</span></span>
              <span>现有的替代：{item.what_exists_instead}</span>
              <span>
                是否涉及 Level-A：{item.level_a_change_required}；
                需 Owner 批准：{item.owner_approval_required ? '是' : '否'}
              </span>
            </div>
          ))}
        </div>
      </div>
    </Panel>
  );
}
