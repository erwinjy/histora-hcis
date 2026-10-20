/**
 * 首页 — deliberately minimal (spec 09): drag & drop, current processing,
 * search box, a little system status. No complex dashboard.
 */
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, IS_MOCK } from "../api/client";
import { useResource } from "../hooks";
import type { HealthResponse, JobSummary, StorageStatus } from "../types";
import { Chip, ErrorState, MockFlag, PrivacyChip } from "../ui";

export default function Home({ storage }: { storage: StorageStatus }) {
  const nav = useNavigate();
  const [q, setQ] = useState("");
  const [dropped, setDropped] = useState<{ name: string; size: number }[]>([]);
  const [over, setOver] = useState(false);
  const [path, setPath] = useState("");
  const [localOnly, setLocalOnly] = useState(true);
  const [importing, setImporting] = useState<string | null>(null);
  const [importError, setImportError] = useState<string | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const health = useResource(() => api.health(), []);

  const jobs = useResource(() => api.listJobs(), []);
  const active = (jobs.data ?? []).filter((j) => j.status === "RUNNING" || j.status === "QUEUED" || j.status === "DEGRADED");

  // live progress while anything is running
  useEffect(() => {
    if (!active.length) return;
    const id = setInterval(() => jobs.reload(), 2500);
    return () => clearInterval(id);
  }, [active.length]);

  const submitImport = async (p: string) => {
    if (!p.trim()) return;
    setImporting(p); setImportError(null);
    try {
      const r = await api.importSource(p.trim(), localOnly);
      nav(`/jobs/${r.job_id}`);
    } catch (e) { setImportError((e as Error).message); setImporting(null); }
  };

  return (
    <div className="stack">
      <MockFlag />

      <div className={`drop${over ? " over" : ""}`}
        onDragOver={(e) => { e.preventDefault(); setOver(true); }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault(); setOver(false);
          const fs = Array.from(e.dataTransfer.files).map((f) => ({ name: f.name, size: f.size }));
          setDropped((d) => [...d, ...fs]);
          if (fs[0]) setPath(fs[0].name);
        }}>
        <div className="big">把历史材料拖进来</div>
        <div className="hint">
          PDF / 扫描影像 / 文本 / 表格。剩下的事情——保存原始版本、解析页面与表格、定位 SourceLocation、识别实体/时间/事件、
          抽取 Claim、建立 Evidence、发现冲突与异文、来源血缘、结构化 Observation、索引检索——由系统自动完成。<b>你不需要手工维护知识图谱。</b>
        </div>
        <div className="row" style={{ justifyContent: "center", marginTop: 10 }}>
          <button className="btn" onClick={() => fileRef.current?.click()}>选择文件</button>
          <input ref={fileRef} type="file" multiple hidden onChange={(e) => {
            const fs = Array.from(e.target.files ?? []).map((f) => ({ name: f.name, size: f.size }));
            setDropped((d) => [...d, ...fs]); if (fs[0]) setPath(fs[0].name);
          }} />
          <Link className="btn ghost" to="/sources">史料库</Link>
        </div>
        {IS_MOCK && <div className="small muted" style={{ marginTop: 6 }}>fixture 模式：拖入/选择只会模拟登记，不读取磁盘、不写入任何文件。</div>}
      </div>

      {dropped.length > 0 && (
        <div className="card stack">
          <h4>待入库文件</h4>
          {dropped.map((f) => (
            <div key={f.name} className="row">
              <span className="mono" style={{ flex: 1 }}>{f.name}</span>
              <span className="small muted">{(f.size / 1024).toFixed(0)} KB</span>
              <label className="check"><input type="radio" name="imp" checked={path === f.name} onChange={() => setPath(f.name)} /> 选中</label>
            </div>
          ))}
          <label className="field"><span>入库路径（Tauri 下用原生对话框给出绝对路径；浏览器沙箱只能给出文件名）</span>
            <input className="mono" value={path} onChange={(e) => setPath(e.target.value)} />
          </label>
          <div className="row">
            <label className="check"><input type="checkbox" checked={localOnly} onChange={(e) => e.target.checked !== localOnly && setLocalOnly(e.target.checked)} /> local_only（隐私：LOCAL_ONLY，禁止任何云端处理）</label>
            <button className="btn primary sm" disabled={!path.trim() || !!importing} onClick={() => submitImport(path)}>
              {importing ? "提交中…" : "开始处理"}
            </button>
          </div>
          {importError && <div className="notice bad small">{importError}</div>}
        </div>
      )}

      <div className="card stack">
        <h4>搜索</h4>
        <form className="row" onSubmit={(e) => { e.preventDefault(); nav(`/research?q=${encodeURIComponent(q)}`); }}>
          <input type="search" style={{ flex: 1 }} placeholder="人物、事件、Claim、原文词句、异文、Observation…" value={q} onChange={(e) => setQ(e.target.value)} />
          <button className="btn primary">搜索</button>
        </form>
        <div className="small muted">结果在「搜索 / 研究」中，每条命中都可一键跳到原始位置。</div>
      </div>

      <div className="card stack">
        <div className="row"><h3>当前处理</h3><span className="spacer" /><Chip value={active.length ? "RUNNING" : "IDLE"} tone={active.length ? "info" : "muted"} label={active.length ? `${active.length} 个任务` : "空闲"} /></div>
        {jobs.error ? <ErrorState error={jobs.error} onRetry={jobs.reload} /> : jobs.loading && !jobs.data ? <div className="small muted">读取任务队列…</div> : active.length === 0 ? (
          <div className="small muted">没有进行中的任务。<Link to="/jobs">查看全部处理任务</Link></div>
        ) : (
          active.map((j) => <JobLine key={j.job_id} job={j} />)
        )}
      </div>

      <div className="card">
        <div className="row">
          <h3 className="nowrap">系统状态</h3>
          <Chip value={storage.state} tone={storage.state === "OK" ? "ok" : "bad"} label={`STORAGE ${storage.state}`} />
          <PrivacyChip value={localOnly ? "LOCAL_ONLY" : "LOCAL_PREFERRED"} />
          <span className="small muted mono">
            workspace {storage.workspace_id?.slice(0, 8) ?? "—"} · free {storage.free_bytes == null ? "—" : `${(storage.free_bytes / 1024 ** 3).toFixed(0)}GB`}
          </span>
          <span className="spacer" />
          <span className="small muted mono">
            {health.data ? `${health.data.status} · app ${health.data.app_version} · schema ${health.data.schema_version}` : health.error ? "后端未响应" : "检测中…"}
          </span>
          <Link className="btn sm" to="/settings">设置</Link>
        </div>
        {health.error && <div className="notice warn small" style={{ marginTop: 6 }}>{(health.error as Error).message}</div>}
        <div className="small muted" style={{ marginTop: 4 }}>这里只放少量状态；详细指标在「处理任务」与「设置 → Model Control Center」。</div>
      </div>
    </div>
  );
}

function JobLine({ job }: { job: JobSummary }) {
  return (
    <div className="item">
      <div className="item-main">
        <div className="item-title">
          <Link to={`/jobs/${job.job_id}`} className="mono">{job.job_id}</Link> · {job.kind}
          <span style={{ marginLeft: 6 }}><Chip value={job.status} /></span>
          {job.source_version_id && <span className="mono small muted"> {job.source_version_id}</span>}
        </div>
        {job.blocking_reason && <div className="notice bad small" style={{ marginTop: 4 }}>{job.blocking_reason}</div>}
        {job.stage && <div className="item-meta">stage {job.stage}</div>}
        <div className="progress" style={{ marginTop: 5 }}><i style={{ width: `${Math.round(job.progress * 100)}%` }} /></div>
      </div>
    </div>
  );
}

export type { HealthResponse };
