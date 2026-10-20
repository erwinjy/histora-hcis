/**
 * 审计 — 变更轨迹、派生层状态、重算入口、人工裁决记录。
 * 任何派生对象都要能回答：由哪个模型/provider/版本/prompt/rule 产生。
 */
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { useResource } from "../hooks";
import { Chip, Empty, ErrorState, EvidenceCard, JsonPre, Loading, MockFlag, PageHead } from "../ui";

export default function Audit() {
  const [sp, setSp] = useSearchParams();
  const [objectRef, setObjectRef] = useState(sp.get("object_ref") ?? "");
  const [versionId, setVersionId] = useState(sp.get("source_version_id") ?? "");
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const st = useResource(() => api.audit(sp.get("object_ref") ?? undefined), [sp.get("object_ref")]);
  const derived = useResource(() => api.derivedStatus(), []);
  const adj = useResource(() => api.adjudications(), []);
  const deps = useResource(() => (objectRef.trim()
    ? api.dependencies(objectRef.trim())
    : Promise.resolve({ ref: "", upstream: [], downstream: [] })), [objectRef.trim()]);

  useEffect(() => {
    const n = new URLSearchParams();
    if (objectRef.trim()) n.set("object_ref", objectRef.trim());
    setSp(n, { replace: true });
  }, [objectRef]);

  const rebuild = async (kind: string) => {
    setBusy(kind); setMsg(null);
    try { setMsg(JSON.stringify(await api.rebuildDerived(kind))); derived.reload(); }
    catch (e) { setMsg((e as Error).message); }
    finally { setBusy(null); }
  };

  const reset = async (reprocess: boolean) => {
    if (!versionId.trim()) { setMsg("請先填寫 source_version_id"); return; }
    const key = reprocess ? "reset-rebuild" : "reset-delete";
    setBusy(key); setMsg(null);
    try {
      setMsg(JSON.stringify(await api.resetDerived(versionId.trim(), reprocess)));
      derived.reload();
    }
    catch (e) { setMsg((e as Error).message); }
    finally { setBusy(null); }
  };

  return (
    <div>
      <MockFlag />
      <PageHead
        title="审计"
        sub="谁、在何时、基于哪条证据改了什么；派生层何时构建、是否过期。原始记录永不被审计操作改写。"
        right={<div className="inputs">
          <button className="btn sm" disabled={busy !== null} onClick={() => rebuild("all")}>{busy === "all" ? "重建中…" : "重建全部派生层"}</button>
        </div>}
      />

      <div className="card row" style={{ marginBottom: 12 }}>
        <b>对象过滤 object_ref：</b>
        <input className="mono" style={{ flex: 1 }} value={objectRef} placeholder="claim:CLM-001 / entity:ENT-001 / conflict:CFL-001 / fact_candidate:FC-001 / job:JOB-1001" onChange={(e) => setObjectRef(e.target.value)} />
        {["claim:CLM-001", "entity:ENT-001", "conflict:CFL-002", "derived:graph"].map((x) => <button key={x} className="btn sm ghost mono" onClick={() => setObjectRef(x)}>{x}</button>)}
        <button className="btn sm ghost" onClick={() => setObjectRef("")}>全部</button>
      </div>

      {msg && <div className="notice ok small mono" style={{ marginBottom: 10 }}>{msg}</div>}

      <div className="cols side">
        <div>
          <section className="block">
            <div className="block-title"><span>变更轨迹 audit trail</span><span className="count">{st.data?.length ?? 0}</span></div>
            {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : (st.data ?? []).length === 0 ? <Empty title="此对象无审计记录" hint="无记录 ≠ 无变更。" /> : (
              st.data!.map((a) => (
                <div key={a.entry_id} className="card">
                  <div className="row">
                    <Chip value={a.action} tone={/BLOCK|SPLIT|FAIL/.test(a.action) ? "bad" : /MERGE|ADJUDICATE|RECOMPUTE/.test(a.action) ? "info" : "muted"} />
                    <b>{a.object_label}</b>
                    <span className="mono small muted">{a.object_ref}</span>
                    <span className="spacer" />
                    <span className="mono small">{a.at.replace("T", " ")}</span>
                    <span className="chip muted">{a.actor}</span>
                  </div>
                  <div className="kv" style={{ marginTop: 6 }}>
                    <span className="k">before</span><span className="v">{a.before ?? "—"}</span>
                    <span className="k">after</span><span className="v">{a.after ?? "—"}</span>
                    <span className="k">reason</span><span className="v">{a.reason ?? "—"}</span>
                  </div>
                  {(a.evidence_refs ?? []).map((e) => <div key={e.evidence_id} style={{ marginTop: 6 }}><EvidenceCard ev={e} /></div>)}
                  {a.evidence_ref_ids?.length ? (
                    <div className="row small mono muted" style={{ marginTop: 6 }}>
                      證據引用：{a.evidence_ref_ids.map((id) => <span key={id} className="chip muted">{id}</span>)}
                    </div>
                  ) : null}
                </div>
              ))
            )}
          </section>

          <section className="block">
            <div className="block-title"><span>人工裁决 adjudications</span><span className="count">{adj.data?.length ?? 0}</span></div>
            {adj.error ? <ErrorState error={adj.error} /> : adj.loading ? <Loading /> : (adj.data ?? []).length === 0 ? <Empty title="无裁决记录" /> : (
              adj.data!.map((a) => (
                <div key={a.adjudication_id} className="card">
                  <div className="row"><Chip value={a.decision} tone="info" /><span className="mono small">{a.adjudication_id} · {a.object_ref}</span><span className="small muted">{a.adjudicated_at}</span></div>
                  <div className="small">{a.rationale}</div>
                  {(a.evidence_refs ?? []).map((e) => <div key={e.evidence_id} style={{ marginTop: 4 }}><EvidenceCard ev={e} /></div>)}
                  {a.evidence_ref_ids?.length ? (
                    <div className="row small mono muted" style={{ marginTop: 4 }}>
                      證據引用：{a.evidence_ref_ids.map((id) => <span key={id} className="chip muted">{id}</span>)}
                    </div>
                  ) : null}
                </div>
              ))
            )}
          </section>
        </div>

        <div className="stack">
          <div className="card">
            <h3>派生层状态 derived</h3>
            {derived.error ? <ErrorState error={derived.error} onRetry={derived.reload} /> : derived.loading ? <Loading /> : (
              <table className="t">
                <thead><tr><th>kind</th><th>built</th><th>upstream</th><th>状态</th><th className="num">记录</th><th></th></tr></thead>
                <tbody>{(derived.data ?? []).map((d) => (
                  <tr key={d.kind}>
                    <td className="mono">{d.kind}</td>
                    <td className="mono small">{d.built_at?.replace("T", " ") ?? "—"}</td>
                    <td className="mono small">{d.upstream_version ?? "—"}</td>
                    <td><span title={d.stale_basis ?? ""}>{d.stale === null || d.stale === undefined
                      ? <Chip value="未量测" tone="muted" />
                      : d.stale ? <Chip value="STALE" tone="warn" />
                        : <Chip value="FRESH" tone="ok" />}</span></td>
                    <td className="num">{d.record_count.toLocaleString()}</td>
                    <td>{["fts", "graph"].includes(d.kind)
                      ? <button className="btn sm ghost" disabled={busy === d.kind} onClick={() => rebuild(d.kind)}>{busy === d.kind ? "…" : "重建"}</button>
                      : <span className="small muted">無單獨重建動作</span>}</td>
                  </tr>
                ))}</tbody>
              </table>
            )}
            <div className="small muted" style={{ marginTop: 6 }}>
              重建只作用於派生層：fts/graph 是純派生视图；而「刪除並重建某版本的派生層」會連同該版本的
              Claim/Observation/日期/數量一起刪除並由原始史料重新推導（同一內容得到同一 id）。
              Source Vault 的位元組在任何一步都不被改寫。
            </div>
          </div>

          <div className="card">
            <h3>派生層刪除與重建（按 SourceVersion）</h3>
            <div className="inputs">
              <input className="mono" style={{ flex: 1 }} value={versionId} placeholder="source_version_id"
                onChange={(e) => setVersionId(e.target.value)} />
              <button className="btn sm" disabled={busy !== null} onClick={() => reset(true)}
              >{busy === "reset-rebuild" ? "重建中…" : "刪除並重建"}</button>
              <button className="btn sm ghost" disabled={busy !== null} onClick={() => reset(false)}
              >{busy === "reset-delete" ? "刪除中…" : "僅刪除派生層"}</button>
            </div>
            <div className="small muted" style={{ marginTop: 6 }}>
              POST /api/derived/reset · 原始史料位元組不變；重建由不可變的 vault 復現全部派生層。
            </div>
          </div>

          <div className="card">
            <h3>依賴視圖（只讀）</h3>
            <div className="small muted">
              GET /api/dependencies/&lt;ref&gt;：直接查 dependency_edges。沒有 object_ref 時不顯示任何「影響面」數字——
              預覽必須是真的，不能是样例。
            </div>
            {objectRef.trim()
              ? <JsonPre value={deps.data ?? { loading: true }} />
              : <div className="small muted" style={{ marginTop: 6 }}>請在上方填入 object_ref（如 claim:&lt;id&gt;、segment id、source_version_id）。</div>}
          </div>

          <div className="card">
            <h3>模型决策审计</h3>
            <div className="small">每条派生记录带 provider / model / version / prompt / rule / run id。见<Link to="/settings/models"> Model Control Center</Link>。</div>
            <div style={{ marginTop: 6 }}><Link className="btn sm ghost" to="/jobs">任务事件流（含 escalation 原因）→</Link></div>
          </div>
        </div>
      </div>
    </div>
  );
}
