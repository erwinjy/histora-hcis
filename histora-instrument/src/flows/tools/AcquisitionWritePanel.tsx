/**
 * 采集链路的写入面板（D1-3 PHASE 2 工作流 4/5/6）。
 *
 * 三条动作按产品自己的分期语义排列，不合并：
 *  - 选目的地（`POST /api/acquisition/jobs/{job_id}/target`）只写一条记录，不下载不导入；
 *  - 执行（`POST /api/acquisition/download`）才真的取字节；
 *  - 交给 Vault（`POST /api/acquisition/import`）才落进 Source Vault。
 * 界面上把它们摆成三步，是因为后端就是这么分的：把"选了目的地"显示成"已开始下载"
 * 就是把没发生的事说成发生了。
 *
 * 重试走 `download` 的 **job_id** 形状而不是 candidate_id —— 后端明确写了：
 * 重试若开第二个作业，就可以另挑一个目的地，所以不允许。
 */
import { useState } from 'react';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import {
  Select, SelectContent, SelectItem, SelectTrigger, SelectValue,
} from '@/components/ui/select';
import { Panel } from '@/components/histora/primitives';
import { api } from '@/api/client';
import { useRemote } from '@/api/live';
import { acquisitionOps } from '@/api/writeOps';
import { WriteButton, WriteOutcome, useWrite } from '@/flows/shared/writeAction';

function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <label className="flex flex-col gap-1 text-[11.5px] text-t2">
      <span className="text-t3">{label}</span>
      {children}
      {hint ? <span className="text-[10.5px] leading-relaxed text-t4">{hint}</span> : null}
    </label>
  );
}

export function AcquisitionWritePanel() {
  const libraries = useRemote(() => api.libraries(), []);
  const libraryRows = libraries.data?.libraries ?? [];

  const [jobId, setJobId] = useState('');
  const [targetLibrary, setTargetLibrary] = useState('');
  const [candidateId, setCandidateId] = useState('');
  const [gapType, setGapType] = useState('');
  const [gapSubject, setGapSubject] = useState('');
  const [gapDescription, setGapDescription] = useState('');

  const assignTarget = useWrite<Record<string, unknown>>();
  const importJob = useWrite<Record<string, unknown>>();
  const downloadByJob = useWrite<Record<string, unknown>>();
  const downloadByCandidate = useWrite<Record<string, unknown>>();
  const createGap = useWrite<Record<string, unknown>>();
  const jobRead = useWrite<Record<string, unknown>>();

  const writable = libraryRows.filter((row) => !row.read_only);
  const noLibrary = libraryRows.length === 0;

  return (
    <Panel title="写入：目的地 → 执行 → 交给 Vault" meta={
      <span className="readout text-[10px] text-t4">
        POST /api/acquisition/jobs/&#123;job_id&#125;/target · /download · /import · /gaps
      </span>
    }>
      <div className="grid grid-cols-2 gap-3">
        {/* --- 第一步：只记录目的地 */}
        <div className="flex flex-col gap-2 border border-line bg-sunken p-2.5">
          <h4 className="text-[12px] text-t1">1 · 给作业指定目的地库</h4>
          <p className="text-[10.5px] leading-relaxed text-t4">
            这一步只写 <span className="readout">acquisition_jobs.target_library_id</span> 与一条台账事件；
            不下载、不导入、不推进作业状态机。目的地已选过时后端会回
            <span className="readout"> TARGET_LIBRARY_ALREADY_SELECTED</span>，界面原样显示。
          </p>
          <Field label="作业 id">
            <Input value={jobId} onChange={(e) => setJobId(e.target.value)}
                   className="readout text-[11.5px]" placeholder="从下方作业列表里复制" spellCheck={false} />
          </Field>
          <Field label="目的地库"
                 hint={noLibrary ? '注册表里还没有库：先去「库与隐私」注册一个。' : undefined}>
            <Select value={targetLibrary} onValueChange={setTargetLibrary} disabled={noLibrary}>
              <SelectTrigger className="readout h-8 text-[11.5px]">
                <SelectValue placeholder={noLibrary ? '没有可选的库' : '选一个库'} />
              </SelectTrigger>
              <SelectContent>
                {libraryRows.map((row) => (
                  <SelectItem key={row.library_id} value={row.library_id}
                              disabled={row.read_only} className="readout text-[11.5px]">
                    {row.name}（{row.library_type}{row.read_only ? ' · 只读，不可写' : ''}）
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </Field>
          <WriteButton label="记录目的地" state={assignTarget.state}
                       blockedReason={jobId.trim() && targetLibrary ? null : '作业 id 与目的地库都要选'}
                       onSubmit={() => assignTarget.run(
                         () => acquisitionOps.assignTarget(jobId, targetLibrary),
                         'POST /api/acquisition/jobs/{job_id}/target')} />
          <WriteOutcome state={assignTarget.state} describe={(d) => JSON.stringify(d).slice(0, 200)} />
        </div>

        {/* --- 第二步：执行 */}
        <div className="flex flex-col gap-2 border border-line bg-sunken p-2.5">
          <h4 className="text-[12px] text-t1">2 · 执行下载 / 重试</h4>
          <p className="text-[10.5px] leading-relaxed text-t4">
            两种形状含义不同：<b className="text-t2">candidate_id</b> 开一个**新**作业；
            <b className="text-t2">job_id</b> 执行**已有**作业（重试用这条）。
            重试若允许开第二个作业，就可以另挑一个目的地，所以后端不允许。
          </p>
          <Field label="候选 id（开新作业）">
            <Input value={candidateId} onChange={(e) => setCandidateId(e.target.value)}
                   className="readout text-[11.5px]" placeholder="从候选队列里复制" spellCheck={false} />
          </Field>
          <div className="flex flex-wrap items-start gap-3">
            <div className="flex flex-col gap-1">
              <WriteButton label="下载这个候选" state={downloadByCandidate.state}
                           blockedReason={candidateId.trim() ? null : '还没填候选 id'}
                           onSubmit={() => downloadByCandidate.run(
                             () => acquisitionOps.downloadByCandidate(candidateId),
                             'POST /api/acquisition/download')} />
              <WriteOutcome state={downloadByCandidate.state}
                            describe={(d) => JSON.stringify(d).slice(0, 200)} />
            </div>
            <div className="flex flex-col gap-1">
              <WriteButton label="重试已有作业" state={downloadByJob.state}
                           blockedReason={jobId.trim() ? null : '先在左边填作业 id'}
                           onSubmit={() => downloadByJob.run(
                             () => acquisitionOps.downloadByJob(jobId),
                             'POST /api/acquisition/download')} />
              <WriteOutcome state={downloadByJob.state}
                            describe={(d) => JSON.stringify(d).slice(0, 200)} />
            </div>
          </div>
          <p className="text-[10.5px] leading-relaxed text-t4">
            部分下载不会被说成完成；容量与权利判定由后端执行，界面只转述它返回的码。
            可写库 {writable.length} / {libraryRows.length}
            {writable.length < libraryRows.length ? '（只读库已排除）' : ''}。
          </p>
        </div>

        {/* --- 第三步：交给 Vault */}
        <div className="flex flex-col gap-2 border border-line bg-sunken p-2.5">
          <h4 className="text-[12px] text-t1">3 · 把暂存文件交给 Source Vault</h4>
          <p className="text-[10.5px] leading-relaxed text-t4">
            <span className="readout">target_library_id</span> 可以不填 —— 产品明确不替调用方挑目的地，
            前端也不替它挑。只读库或缺失的库会被按名拒绝，作业本身不动。
          </p>
          <Field label="交给哪个库（可留空 = 不指定）">
            <Select value={targetLibrary} onValueChange={setTargetLibrary} disabled={noLibrary}>
              <SelectTrigger className="readout h-8 text-[11.5px]">
                <SelectValue placeholder={noLibrary ? '没有可选的库' : '选一个库，或留空'} />
              </SelectTrigger>
              <SelectContent>
                {libraryRows.map((row) => (
                  <SelectItem key={row.library_id} value={row.library_id} disabled={row.read_only}
                              className="readout text-[11.5px]">
                    {row.name}（{row.library_type}）
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </Field>
          <WriteButton label="导入到 Vault" state={importJob.state}
                       blockedReason={jobId.trim() ? null : '先在左边填作业 id'}
                       onSubmit={() => importJob.run(
                         () => acquisitionOps.importJob(jobId, targetLibrary || undefined),
                         'POST /api/acquisition/import')} />
          <WriteOutcome state={importJob.state} describe={(d) => JSON.stringify(d).slice(0, 200)} />
          <div className="border-t border-line/70 pt-2">
            <WriteButton label="读这个作业的状态" state={jobRead.state}
                         hint="这一条是读，放在这里是因为它是「执行之后看结果」的那一步"
                         blockedReason={jobId.trim() ? null : '还没填作业 id'}
                         onSubmit={() => jobRead.run(
                           () => api.acquisitionJob(jobId), 'GET /api/acquisition/jobs/{job_id}')} />
            <WriteOutcome state={jobRead.state} describe={(d) => JSON.stringify(d).slice(0, 260)} />
          </div>
        </div>

        {/* --- 缺口登记 */}
        <div className="flex flex-col gap-2 border border-line bg-sunken p-2.5">
          <h4 className="text-[12px] text-t1">登记一条证据缺口</h4>
          <p className="text-[10.5px] leading-relaxed text-t4">
            <span className="readout">gap_type</span> 不在后端的 GapType 词表里会回
            <span className="readout"> GAP_TYPE_INVALID</span> 并附**它自己的**允许值列表；
            前端不预先编一份词表，免得两边各说各话。
          </p>
          <div className="grid grid-cols-2 gap-2">
            <Field label="gap_type"><Input value={gapType} onChange={(e) => setGapType(e.target.value)}
                                          className="readout text-[11.5px]" placeholder="按后端词表填" /></Field>
            <Field label="subject"><Input value={gapSubject} onChange={(e) => setGapSubject(e.target.value)}
                                          className="text-[11.5px]" placeholder="这条缺口关于什么" /></Field>
          </div>
          <Field label="description">
            <Textarea value={gapDescription} onChange={(e) => setGapDescription(e.target.value)}
                      className="text-[11.5px]" rows={2} placeholder="缺什么、为什么算缺口" />
          </Field>
          <WriteButton label="登记缺口" state={createGap.state}
                       blockedReason={gapType.trim() && gapSubject.trim() && gapDescription.trim()
                         ? null : 'gap_type / subject / description 都要填'}
                       onSubmit={() => createGap.run(
                         () => acquisitionOps.createGap({
                           gap_type: gapType, description: gapDescription, subject: gapSubject,
                         }), 'POST /api/acquisition/gaps')} />
          <WriteOutcome state={createGap.state} describe={(d) => JSON.stringify(d).slice(0, 200)} />
        </div>
      </div>
      <div className="mt-2 flex items-center gap-2">
        <Button size="sm" variant="outline" className="readout text-[10.5px]"
                onClick={libraries.reload}>重新读取库列表</Button>
        <span className="text-[10.5px] text-t4">
          库列表 {libraries.state === 'loading' ? '读取中…' : `${libraryRows.length} 条`}
          {libraries.state === 'error' ? <span className="readout text-chipoppose"> {libraries.code}</span> : null}
        </span>
      </div>
    </Panel>
  );
}
