/**
 * 处理任务 — pipelines/jobs. 状态、阶段、阻塞原因、模型升级理由、产物（可点回对象）。
 * BLOCKED_PRIVACY_POLICY / DEGRADED 等必须原样显示，不能显示成成功或空白。
 */
import { useEffect } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import { useResource } from "../hooks";
import type { JobDetail, JobSummary } from "../types";
import { Chip, Empty, ErrorState, JsonPre, Loading, MockFlag, PageHead } from "../ui";

export default function Jobs() {
  const { jobId } = useParams();
  return jobId ? <JobDetailPage id={jobId} /> : <JobList />;
}

function JobList() {
  const st = useResource(() => api.listJobs(), []);
  useEffect(() => {
    if (!(st.data ?? []).some((j) => j.status === "RUNNING" || j.status === "QUEUED")) return;
    const id = setInterval(() => st.reload(), 3000);
    return () => clearInterval(id);
  }, [st.data, st.reload]);

  return (
    <div>
      <MockFlag />
      <PageHead
        title="处理任务"
        sub="导入后的自动炼化：保存原始版本 → 解析页/表 → 建 SourceLocation → 识别实体/时间/事件 → 抽 Claim → 建 Evidence → 找冲突与异文 → 建血缘。错误透明可见，不假装成功。"
        right={<Link className="btn" to="/">拖入新材料</Link>}
      />
      {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : (st.data ?? []).length === 0 ? (
        <Empty title="尚无任务" hint="导入任一材料后系统会自动排队处理。" />
      ) : (
        <table className="t">
          <thead><tr><th>job</th><th>kind</th><th>状态</th><th>来源版本</th><th>进度</th><th>阶段</th><th>创建</th></tr></thead>
          <tbody>
            {st.data!.map((j) => <JobRow key={j.job_id} j={j} />)}
          </tbody>
        </table>
      )}
    </div>
  );
}

function JobRow({ j }: { j: JobSummary }) {
  return (
    <tr>
      <td><Link className="mono" to={`/jobs/${j.job_id}`}>{j.job_id}</Link></td>
      <td>{j.kind}</td>
      <td>
        <Chip value={j.status} />
        {j.blocking_reason && <div className="small" style={{ color: "var(--bad)", marginTop: 2 }}>{j.blocking_reason}</div>}
        {j.error && <div className="small muted mono">{j.error}</div>}
      </td>
      <td className="mono">{j.source_version_id ? <Link to={`/reader/${j.source_version_id}`}>{j.source_version_id}</Link> : "—"}</td>
      <td><div className="progress"><i style={{ width: `${Math.round(j.progress * 100)}%` }} /></div><span className="mono small">{Math.round(j.progress * 100)}%</span></td>
      <td>{j.stage ?? "—"}</td>
      <td className="mono small">{j.created_at?.slice(0, 19).replace("T", " ")}</td>
    </tr>
  );
}

function JobDetailPage({ id }: { id: string }) {
  const st = useResource(() => api.getJob(id), [id]);
  useEffect(() => {
    if (st.data && (st.data.status === "RUNNING" || st.data.status === "QUEUED")) {
      const t = setInterval(() => st.reload(), 2500);
      return () => clearInterval(t);
    }
  }, [st.data, st.reload]);

  if (st.loading && !st.data) return <Loading label={`读取 ${id}…`} />;
  if (st.error) return <ErrorState error={st.error} onRetry={st.reload} />;
  const j = st.data as JobDetail;

  return (
    <div>
      <MockFlag />
      <PageHead
        title={<span className="mono">{j.job_id}</span>}
        sub={<span>{j.kind} · <Chip value={j.status} /> · {j.source_version_id && <Link className="mono" to={`/reader/${j.source_version_id}`}>{j.source_version_id}</Link>}</span>}
        right={
          <div className="inputs">
            {(j.status === "RUNNING" || j.status === "QUEUED") && (
              <button className="btn danger sm" onClick={async () => { await api.cancelJob(j.job_id); st.reload(); }}>取消</button>
            )}
            {(j.status === "FAILED" || j.status === "DEGRADED" || j.status.startsWith("BLOCKED")) && (
              <button className="btn primary sm" onClick={async () => { const r = await api.retryJob(j.job_id); st.setData({ ...j, ...(r as object) } as JobDetail); }}>重试</button>
            )}
            <Link className="btn sm" to="/jobs">← 列表</Link>
          </div>
        }
      />

      <div className="card" style={{ marginBottom: 12 }}>
        <div className="progress" style={{ height: 8 }}><i style={{ width: `${Math.round(j.progress * 100)}%` }} /></div>
        <div className="row small muted" style={{ marginTop: 6 }}>
          <span>进度 {Math.round(j.progress * 100)}% · stage {j.stage ?? "—"}</span>
          <span>开始 {j.started_at ?? "—"}</span><span>结束 {j.finished_at ?? "—"}</span>
        </div>
        {j.blocking_reason && <div className="notice bad" style={{ marginTop: 8 }}>阻塞原因：{j.blocking_reason}</div>}
        {j.error && <div className="notice bad" style={{ marginTop: 8 }}>错误：{j.error}</div>}
      </div>

      <div className="cols side">
        <div className="card">
          <h3>事件流 events</h3>
          <div className="small muted">含模型升级（escalation）原因；每次 escalation 都必须记录理由。</div>
          <div className="tl" style={{ marginTop: 10 }}>
            {(j.events ?? []).map((e) => (
              <div key={e.seq} className={`tl-item${e.level === "ERROR" ? " disputed" : ""}`}>
                <div className="row">
                  <span className="mono small muted">{e.at.slice(11, 19)}</span>
                  <span className="chip mono muted">{e.stage}</span>
                  <Chip value={e.level} tone={e.level === "ERROR" ? "bad" : e.level === "WARN" ? "warn" : "muted"} />
                  {e.model && <span className="mono small">{e.model}</span>}
                </div>
                <div className="small">{e.message}</div>
                {e.escalation_reason && <div className="meta-line">escalation: {e.escalation_reason}</div>}
              </div>
            ))}
          </div>
          {!j.events?.length && <Empty title="无事件记录" />}
        </div>

        <div className="stack">
          <div className="card">
            <h3>产物 artifacts（点击直达对象）</h3>
            {j.artifacts.length === 0 ? <Empty title="无产物" /> : j.artifacts.map((a) => (
              <div key={`${a.kind}:${a.ref_id}`} className="item">
                <div className="item-main">
                  <div className="item-title">
                    <Chip value={a.kind} tone="info" />{" "}
                    {a.kind === "CLAIM" ? <Link to={`/claims/${a.ref_id}`}>{a.label}</Link>
                      : a.kind === "ENTITY" ? <Link to={`/entities/${a.ref_id}`}>{a.label}</Link>
                        : a.kind === "EVENT" ? <Link to={`/events/${a.ref_id}`}>{a.label}</Link>
                          : a.kind === "OBSERVATION" ? <Link to={`/datasets/${j.source_version_id}?obs=${a.ref_id}`}>{a.label}</Link>
                            : <span>{a.label}</span>}
                    <span className="mono small muted"> {a.ref_id}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>

          <div className="card">
            <h3>用量 usage</h3>
            <div className="kv">
              <span className="k">provider / model</span><span className="v">{j.usage.provider} / {j.usage.model}</span>
              <span className="k">input tokens</span><span className="v">{j.usage.input_tokens.toLocaleString()}</span>
              <span className="k">output tokens</span><span className="v">{j.usage.output_tokens.toLocaleString()}</span>
              <span className="k">cost</span><span className="v">${j.usage.cost_usd.toFixed(4)}</span>
            </div>
            <div style={{ marginTop: 6 }}><Link className="btn sm" to="/settings/models#usage">Model Control Center →</Link></div>
          </div>

          <div className="card"><h4>原始 job 记录</h4><JsonPre value={j} /></div>
        </div>
      </div>
    </div>
  );
}
