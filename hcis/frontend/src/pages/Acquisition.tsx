/**
 * 史料采集 Source Acquisition (spec 09 §Source Acquisition + spec 24 §14).
 * 官方搜索 / 候选 / 下载队列 / Discovery-only / 来源机构 / 许可证 rights / 采集历史。
 * DISCOVERY_ONLY、BLOCKED_RIGHTS、RIGHTS_UNKNOWN 必须各自显式渲染，
 * 绝不把「仅发现」条目显示成已入库的本地来源。
 */
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { useResource } from "../hooks";
import type { AcquisitionCandidate } from "../types";
import { Chip, Empty, ErrorState, JsonPre, Loading, MockFlag, PageHead, PrivacyChip } from "../ui";

const TABS = ["官方资料搜索", "候选资料", "下载队列", "Discovery-only", "来源机构", "许可证 / rights", "采集历史"];

export default function Acquisition() {
  const [sp] = useSearchParams();
  const [tab, setTab] = useState("候选资料");
  const gapObject = sp.get("gap_object");

  return (
    <div>
      <MockFlag />
      <PageHead
        title="史料采集"
        sub="从图书馆/档案馆/研究机构/开放数据平台自动发现相关史料。权利门优先：默认只保存 metadata 与链接；不确定即 RIGHTS_UNKNOWN，不自动批量下载。系统绝不绕过登录、付费墙、CAPTCHA、robots 或速率限制。"
        right={<Link className="btn sm" to="/research?tab=来源缺口">来源缺口 →</Link>}
      />
      {gapObject && (
        <div className="notice" style={{ marginBottom: 10 }}>
          由知识库缺口发起的检索：<span className="mono">{gapObject}</span> —— 同时检索 confirming / contradicting / independent 三类来源，不只为凑佐证。
        </div>
      )}
      <div className="tabs">
        {TABS.map((t) => <button key={t} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>{t}</button>)}
      </div>

      {tab === "官方资料搜索" && <SearchTab />}
      {tab === "候选资料" && <CandidatesTab />}
      {tab === "下载队列" && <QueueTab />}
      {tab === "Discovery-only" && <DiscoveryTab />}
      {tab === "来源机构" && <InstitutionsTab />}
      {tab === "许可证 / rights" && <RightsTab />}
      {tab === "采集历史" && <HistoryTab />}
    </div>
  );
}

function SearchTab() {
  const providers = useResource(() => api.acqProviders(), []);
  const [picked, setPicked] = useState<string[]>([]);
  const [q, setQ] = useState("崇祯二年 京营 兵额");
  const [autoOnly, setAutoOnly] = useState(false);
  const [time, setTime] = useState("1627-1644");
  const [place, setPlace] = useState("京师");
  const [type, setType] = useState("MILITARY_ROLL");
  const [results, setResults] = useState<AcquisitionCandidate[] | null>(null);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const run = async () => {
    setBusy(true); setErr(null);
    try { setResults(await api.acqSearch(picked.length ? picked : (providers.data ?? []).map((p) => p.provider_id), q, { time, place, type, auto_download_only: autoOnly })); }
    catch (e) { setErr((e as Error).message); }
    finally { setBusy(false); }
  };

  return (
    <div className="stack">
      <div className="card">
        <div className="row">
          <input type="search" style={{ flex: 1 }} value={q} onChange={(e) => setQ(e.target.value)} placeholder="检索词（系统只发送最小必要搜索词，不发送你的私人原文段落）" />
          <button className="btn primary" disabled={busy} onClick={run}>{busy ? "检索中…" : "搜索官方来源"}</button>
        </div>
        <div className="row" style={{ marginTop: 8 }}>
          <span className="small muted">provider 过滤：</span>
          {(providers.data ?? []).map((p) => (
            <label key={p.provider_id} className="check">
              <input type="checkbox" checked={picked.includes(p.provider_id)} onChange={() => setPicked((c) => c.includes(p.provider_id) ? c.filter((x) => x !== p.provider_id) : [...c, p.provider_id])} />
              {p.name}{p.discovery_only && <span className="chip unknown loud" style={{ marginLeft: 4 }}>DISCOVERY_ONLY</span>}
            </label>
          ))}
        </div>
        <div className="row" style={{ marginTop: 8 }}>
          <label className="field"><span>时间</span><input value={time} onChange={(e) => setTime(e.target.value)} /></label>
          <label className="field"><span>地点</span><input value={place} onChange={(e) => setPlace(e.target.value)} /></label>
          <label className="field"><span>类型</span><input value={type} onChange={(e) => setType(e.target.value)} /></label>
          <label className="check" style={{ alignSelf: "end" }}>
            <input type="checkbox" checked={autoOnly} onChange={(e) => setAutoOnly(e.target.checked)} /> 仅允许自动下载的来源
          </label>
        </div>
        <div className="small muted" style={{ marginTop: 6 }}>隐私：私人 Source 内容不会被自动发给外部机构；LOCAL_ONLY 材料的关键词在本地生成查询。</div>
      </div>
      {err && <ErrorState error={{ code: "SEARCH_FAILED", message: err } as never} />}
      {results && (
        <div className="card">
          <h3>结果（{results.length}）· 规范化后</h3>
          {results.map((c) => <CandidateRow key={c.candidate_id} c={c} onChanged={() => setResults((r) => r)} />)}
        </div>
      )}
    </div>
  );
}

function CandidatesTab() {
  const st = useResource(() => api.acqCandidates(), []);
  const [sel, setSel] = useState<string[]>([]);
  const [msg, setMsg] = useState<string | null>(null);
  const rows = st.data ?? [];

  const toggle = (id: string) => setSel((s) => s.includes(id) ? s.filter((x) => x !== id) : [...s, id]);

  return (
    <div className="stack">
      <div className="card row">
        <b>批量动作：</b>
        <button className="btn sm" disabled={!sel.length} onClick={async () => setMsg(JSON.stringify(await api.acqRights(sel)))}>检查 rights</button>
        <button className="btn sm" disabled={!sel.length} onClick={async () => setMsg(JSON.stringify(await api.acqDownload(sel)))}>下载选中（rights 允许才执行）</button>
        <button className="btn sm ghost" disabled={!sel.length} onClick={async () => setMsg(JSON.stringify(await api.acqRights(sel)))}>仅导入 metadata</button>
        <span className="spacer" />
        <button className="btn sm ghost" onClick={st.reload}>刷新</button>
      </div>
      {msg && <div className="notice small mono" style={{ maxHeight: 140, overflow: "auto" }}>{msg}</div>}
      {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : rows.length === 0 ? <Empty title="无候选" hint="先在「官方资料搜索」发起检索。" /> : (
        rows.map((c) => (
          <div key={c.candidate_id} className="card">
            <div className="row">
              <input type="checkbox" checked={sel.includes(c.candidate_id)} onChange={() => toggle(c.candidate_id)} />
              <b>{c.title}</b>
              <Chip value={c.acquisition_mode} />
              <Chip value={c.download_state} tone={stateTone(c.download_state)} />
              <span className="spacer" />
              <span className="mono small muted">{c.candidate_id}</span>
            </div>
            <div className="kv" style={{ marginTop: 6 }}>
              <span className="k">机构 / 馆藏</span><span className="v">{c.institution}{c.repository ? ` · ${c.repository}` : ""}</span>
              <span className="k">时间 / 类型</span><span className="v">{c.date_label ?? "—"} · {c.source_class ?? "—"}</span>
              <span className="k">rights</span><span className="v"><Chip value={c.rights.rights_status} /> license {c.rights.license ?? "—"} · download_allowed={String(c.rights.download_allowed)} · analysis_allowed={String(c.rights.analysis_allowed)} · redistribution={String(c.rights.redistribution_allowed)} · attribution={String(c.rights.attribution_required)}</span>
              <span className="k">policy 来源</span><span className="v">{c.rights.policy_source ?? "—"} · checked {c.rights.policy_checked_at ?? "—"}</span>
              <span className="k">identifier</span><span className="v mono">{c.identifier}</span>
              <span className="k">检索来源</span><span className="v mono">{c.search_origin ?? "—"}{c.gap_ref ? ` · gap ${c.gap_ref}` : ""}</span>
            </div>

            <div className="block-title" style={{ marginTop: 8 }}><span>为什么推荐</span></div>
            <ul style={{ margin: "0 0 0 18px" }}>
              {c.why_recommended.map((w, i) => <li key={i} className="small">{w.reason} <span className="chip mono muted">weight {w.weight.toFixed(2)}</span></li>)}
            </ul>

            {modeNote(c) }

            <div className="row" style={{ marginTop: 6 }}>
              <a className="btn sm ghost" href={c.landing_url} target="_blank" rel="noreferrer">机构落地页 ↗</a>
              <button className="btn sm" disabled={!c.rights.download_allowed} onClick={async () => setMsg(JSON.stringify(await api.acqDownload([c.candidate_id])))}>下载</button>
              <button className="btn sm" disabled={c.imported_source_id != null} onClick={async () => { const r = await api.acqImport(c.candidate_id); setMsg(JSON.stringify(r)); st.reload(); }}>导入为本地来源</button>
              {c.imported_source_id && <Link className="chip ok" to={`/sources/${c.imported_source_id}`}>已入库 {c.imported_source_id}</Link>}
            </div>
          </div>
        ))
      )}
    </div>
  );
}

function stateTone(s: string): "ok" | "warn" | "bad" | "unknown" | "info" | "muted" {
  if (s === "READY") return "ok";
  if (s === "DOWNLOADING" || s === "QUEUED" || s === "IMPORTING") return "info";
  if (s === "DISCOVERY_ONLY") return "unknown";
  if (s.startsWith("BLOCKED") || s === "FAILED") return "bad";
  return "muted";
}

function modeNote(c: AcquisitionCandidate) {
  if (c.acquisition_mode === "DISCOVERY_ONLY" || c.download_state === "DISCOVERY_ONLY") {
    return <div className="notice" style={{ marginTop: 6 }}>此条目<b>仅被发现</b>（需登录/订阅/禁止自动化抓取）：没有本地副本，不得显示为已采集来源。系统不会绕过认证或 CAPTCHA。</div>;
  }
  if (c.rights.rights_status === "BLOCKED_RIGHTS") {
    return <div className="notice bad" style={{ marginTop: 6 }}>权利门阻断：<b>BLOCKED_RIGHTS</b>。仅保留 metadata 与链接。</div>;
  }
  if (c.rights.rights_status === "RIGHTS_UNKNOWN") {
    return <div className="notice warn" style={{ marginTop: 6 }}>权利不确定：<b>RIGHTS_UNKNOWN</b> → 默认允许发现/保存 metadata+link，禁止自动批量下载。个人非商业使用 ≠ 拥有批量下载权。</div>;
  }
  return null;
}

function CandidateRow({ c, onChanged }: { c: AcquisitionCandidate; onChanged: () => void }) {
  const [open, setOpen] = useState(false);
  return (
    <div className="item" style={{ display: "block" }}>
      <div className="row">
        <b>{c.title}</b><Chip value={c.acquisition_mode} /><Chip value={c.download_state} tone={stateTone(c.download_state)} />
        <span className="spacer" /><button className="btn sm ghost" onClick={() => setOpen((v) => !v)}>{open ? "收起" : "详情"}</button>
      </div>
      <div className="small muted">{c.institution} · {c.date_label ?? "—"} · rights {c.rights.rights_status}</div>
      <div className="block-title" style={{ marginTop: 6 }}><span>为什么推荐</span></div>
      <ul style={{ margin: "4px 0 0 18px" }}>
        {c.why_recommended.map((w, i) => <li key={i} className="small">{w.reason} <span className="chip mono muted">weight {w.weight.toFixed(2)}</span></li>)}
      </ul>
      {modeNote(c)}
      {open && <>
        <JsonPre value={c} />
        <button className="btn sm ghost" onClick={onChanged}>刷新状态</button>
      </>}
    </div>
  );
}

function QueueTab() {
  const st = useResource(() => api.acqJobs(), []);
  const rows = (st.data ?? []) as { job_id: string; candidate_id: string; title: string; state: string; progress: number; bytes_done: number; bytes_total: number; rate_limited: boolean }[];
  return (
    <div className="stack">
      <div className="small muted">每 provider 独立速率限制（rps/rpm/concurrency/retry-after/backoff）；429 与 503 必须尊重服务端要求。</div>
      {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : rows.length === 0 ? <Empty title="队列为空" /> : (
        <table className="t">
          <thead><tr><th>job</th><th>candidate</th><th>状态</th><th>进度</th><th>字节</th><th>速率限制</th></tr></thead>
          <tbody>{rows.map((r) => (
            <tr key={r.job_id}>
              <td className="mono">{r.job_id}</td>
              <td>{r.title}<div className="mono small muted">{r.candidate_id}</div></td>
              <td><Chip value={r.state} tone={stateTone(r.state)} /></td>
              <td><div className="progress"><i style={{ width: `${Math.round((r.progress ?? 0) * 100)}%` }} /></div></td>
              <td className="mono small">{((r.bytes_done ?? 0) / 1048576).toFixed(1)} / {((r.bytes_total ?? 0) / 1048576).toFixed(1)} MB</td>
              <td>{r.rate_limited ? <Chip value="RATE_LIMITED" tone="warn" /> : <span className="small muted">—</span>}</td>
            </tr>
          ))}</tbody>
        </table>
      )}
    </div>
  );
}

function DiscoveryTab() {
  const st = useResource(() => api.acqCandidates(), []);
  const rows = (st.data ?? []).filter((c) => c.acquisition_mode === "DISCOVERY_ONLY" || c.acquisition_mode === "METADATA_AND_LINK" || !c.rights.download_allowed);
  return (
    <div className="stack">
      <div className="notice">此区仅列出<b>已发现但未获取</b>的条目。它们不是本地来源，不参与证据计数，也不会出现在史料库中。</div>
      {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : rows.length === 0 ? <Empty title="无仅发现条目" /> : rows.map((c) => (
        <div key={c.candidate_id} className="card">
          <div className="row"><b>{c.title}</b><Chip value={c.acquisition_mode} /><Chip value={c.rights.rights_status} /><span className="chip loud unknown">NOT IN LOCAL VAULT</span></div>
          <div className="small">{c.institution} · {c.repository ?? "—"} · {c.date_label ?? "—"}</div>
          <div className="small mono muted">{c.landing_url}</div>
          {modeNote(c)}
          <div className="row" style={{ marginTop: 6 }}>
            <a className="btn sm" href={c.landing_url} target="_blank" rel="noreferrer">到机构页面人工查阅 ↗</a>
            <button className="btn sm ghost" onClick={async () => api.acqRights([c.candidate_id])}>复检 rights</button>
          </div>
        </div>
      ))}
    </div>
  );
}

function InstitutionsTab() {
  const st = useResource(() => api.acqProviders(), []);
  return (
    <div className="stack">
      {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : (
        <table className="t">
          <thead><tr><th>机构 / provider</th><th>协议</th><th>访问</th><th>健康</th><th>速率</th><th>模式</th><th>动作</th></tr></thead>
          <tbody>{(st.data ?? []).map((p) => (
            <tr key={p.provider_id}>
              <td><b>{p.name}</b><div className="small muted">{p.institution}</div><div className="mono small">{p.provider_id}</div></td>
              <td className="mono">{p.kind}</td>
              <td><Chip value={p.access} tone={p.access === "OPEN" ? "ok" : "warn"} /></td>
              <td><Chip value={p.health} /></td>
              <td className="small">{p.rate_note ?? "—"}</td>
              <td>{p.discovery_only ? <span className="chip loud unknown">DISCOVERY_ONLY</span> : <span className="chip ok">可获取</span>}</td>
              <td><button className="btn sm" onClick={async () => api.acqProviderHealth(p.provider_id)}>健康检查</button></td>
            </tr>
          ))}</tbody>
        </table>
      )}
    </div>
  );
}

function RightsTab() {
  const st = useResource(() => api.acqCandidates(), []);
  const rows = st.data ?? [];
  const groups = ["CLEARED", "RIGHTS_UNKNOWN", "BLOCKED_RIGHTS", "RESTRICTED"];
  return (
    <div className="stack">
      <div className="grid c2">
        {groups.map((g) => {
          const list = rows.filter((c) => c.rights.rights_status === g);
          return (
            <div key={g} className="card">
              <div className="row"><Chip value={g} /><b>{list.length} 条</b></div>
              {list.length === 0 ? <Empty title="无条目" /> : list.map((c) => (
                <div key={c.candidate_id} className="item"><div className="item-main">
                  <div className="item-title">{c.title}</div>
                  <div className="item-meta">license {c.rights.license ?? "—"} · download={String(c.rights.download_allowed)} · analysis={String(c.rights.analysis_allowed)} · redistribution={String(c.rights.redistribution_allowed)} · attribution={String(c.rights.attribution_required)}</div>
                  <div className="item-meta mono">policy {c.rights.policy_source ?? "—"} @ {c.rights.policy_checked_at ?? "—"}</div>
                </div></div>
              ))}
            </div>
          );
        })}
      </div>
      <div className="notice small">不确定即 RIGHTS_UNKNOWN：允许发现/保存 metadata+link，禁止自动批量下载。个人非商业使用不等于拥有批量下载权。</div>
    </div>
  );
}

function HistoryTab() {
  const st = useResource(() => api.acqHistory(), []);
  const rows = (st.data ?? []) as { at: string; candidate_id: string; action: string; provider: string; url: string; hash: string | null; result: string; connector: string; rights_at_time: string; why: string }[];
  return (
    <div className="stack">
      <div className="small muted">每次自动采集都要能回答：为什么搜索它 / 从哪找到 / 哪个 connector / 什么 rights / 为什么允许下载 / 下载时 URL / 文件 hash。</div>
      {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : rows.length === 0 ? <Empty title="无采集历史" /> : (
        <table className="t">
          <thead><tr><th>时间</th><th>动作</th><th>provider/connector</th><th>URL / identifier</th><th>hash</th><th>rights</th><th>为什么</th></tr></thead>
          <tbody>{rows.map((r, i) => (
            <tr key={i}>
              <td className="mono small">{r.at.slice(0, 19).replace("T", " ")}</td>
              <td><Chip value={r.action} tone={r.action === "BLOCKED" ? "bad" : r.action === "IMPORT" ? "ok" : "info"} /><div className="mono small muted">{r.candidate_id}</div></td>
              <td className="small">{r.provider}<div className="mono small muted">{r.connector}</div></td>
              <td className="mono small trunc" style={{ maxWidth: 220 }} title={r.url}>{r.url}</td>
              <td className="mono small">{r.hash ?? "—"}</td>
              <td><Chip value={r.rights_at_time} /></td>
              <td className="small">{r.why}</td>
            </tr>
          ))}</tbody>
        </table>
      )}
      <div className="row"><span className="small muted">本地隐私：</span><PrivacyChip value="LOCAL_ONLY" /><span className="small muted">私人原文段落不会外发。</span></div>
    </div>
  );
}
