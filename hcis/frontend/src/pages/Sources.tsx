/**
 * 史料库 — source list + source detail (versions, fixity, criticism, privacy).
 * Evidence-first: every version row links straight into the Reader at page 1.
 */
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import { useResource } from "../hooks";
import type { PrivacyClass } from "../types";
import { Chip, Empty, ErrorState, Loading, MockFlag, PageHead, PrivacyChip, ProvenanceFoot } from "../ui";

export default function Sources() {
  const { sourceId } = useParams();
  return sourceId ? <SourceDetail id={sourceId} /> : <SourceList />;
}

function SourceList() {
  const [filter, setFilter] = useState<"all" | PrivacyClass>("all");
  const list = useResource(() => api.listSources(), []);
  const rows = (list.data ?? []).filter((s) => filter === "all" || s.privacy_class === filter);

  return (
    <div>
      <MockFlag />
      <PageHead
        title="史料库"
        sub="不可变原始文件 + 各版本（SourceVersion）。导入即锁定 SHA256；派生层可随时重建，原始层永不被覆盖。"
        right={
          <div className="inputs">
            <select value={filter} onChange={(e) => setFilter(e.target.value as "all" | PrivacyClass)}>
              <option value="all">全部隐私级别</option>
              <option value="LOCAL_ONLY">LOCAL_ONLY</option>
              <option value="LOCAL_PREFERRED">LOCAL_PREFERRED</option>
              <option value="CLOUD_ALLOWED">CLOUD_ALLOWED</option>
            </select>
            <Link className="btn" to="/acquisition">从官方机构采集 →</Link>
            <Link className="btn primary" to="/">拖入新材料</Link>
          </div>
        }
      />
      {list.error ? <ErrorState error={list.error} onRetry={list.reload} /> : list.loading ? <Loading /> : rows.length === 0 ? (
        <Empty title="史料库为空" hint="把材料拖到首页即开始自动处理；或在「史料采集」中从官方机构发现候选。空库与「存储不可用」是两种不同状态。" />
      ) : (
        <div className="scroll-x">
          <table className="t">
            <thead><tr><th>来源</th><th>类型</th><th>语言</th><th className="num">版本</th><th>隐私</th><th>最新</th><th>入库</th></tr></thead>
            <tbody>
              {rows.map((s) => (
                <tr key={s.source_id}>
                  <td><Link to={`/sources/${s.source_id}`}><b>{s.canonical_title}</b></Link><div className="mono small muted">{s.source_id}</div></td>
                  <td>{s.source_type ?? "—"}</td>
                  <td className="mono">{s.language ?? "—"}</td>
                  <td className="num">{s.version_count}</td>
                  <td><PrivacyChip value={s.privacy_class} /></td>
                  <td>{s.latest_version_id ? <Link className="mono" to={`/reader/${s.latest_version_id}`}>{s.latest_version_id} →</Link> : "—"}</td>
                  <td className="mono small">{s.created_at?.slice(0, 10)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function SourceDetail({ id }: { id: string }) {
  const d = useResource(() => api.getSource(id), [id]);
  const fixity = useResource(() => api.getFixity(id).catch(() => []), [id]);
  const [privacy, setPrivacy] = useState("");
  const [msg, setMsg] = useState<string | null>(null);

  if (d.loading) return <Loading />;
  if (d.error) return <ErrorState error={d.error} onRetry={d.reload} />;
  const s = d.data as Record<string, never>;
  const versions = (s.versions as import("../types").SourceVersion[]) ?? [];
  const claims = (s.recent_claims as import("../types").ClaimSummary[]) ?? [];

  return (
    <div>
      <MockFlag />
      <PageHead
        title={<>{String(s.canonical_title ?? id)}</>}
        sub={<span className="mono">{String(s.source_id ?? id)} · {String(s.source_type ?? "—")} · language {String(s.language ?? "—")} · 版本 {versions.length}</span>}
        right={<Link className="btn" to="/sources">← 史料库</Link>}
      />

      <div className="cols side">
        <div>
          <div className="card">
            <h3>版本 SourceVersions（各版原文一律保留，不覆盖）</h3>
            <table className="t" style={{ marginTop: 8 }}>
              <thead><tr><th>version</th><th>edition</th><th>SHA256</th><th>隐私</th><th className="num">页</th><th>reader</th></tr></thead>
              <tbody>
                {versions.map((v) => (
                  <tr key={v.version_id}>
                    <td className="mono">{v.version_id}</td>
                    <td>{v.edition ?? "—"}</td>
                    <td className="mono small trunc" style={{ maxWidth: 150 }} title={v.sha256}>{v.sha256}</td>
                    <td><PrivacyChip value={v.privacy_class} /></td>
                    <td className="num">{v.page_count}</td>
                    <td><Link className="btn sm" to={`/reader/${v.version_id}`}>打开 →</Link></td>
                  </tr>
                ))}
              </tbody>
            </table>
            {versions.length === 0 && <Empty title="尚无版本记录" />}
          </div>

          <div className="card">
            <h3>来源批评 SourceCriticism</h3>
            <div className="small muted">系统不会因为「标题像经典史料」就自动判定 AUTHENTIC。</div>
            <div className="stack" style={{ marginTop: 8 }}>
              {versions.map((v) => (
                <div key={v.version_id} className="item">
                  <div className="item-main">
                    <div className="row">
                      <span className="mono">{v.version_id}</span>
                      <Chip value={v.criticism.authenticity_status} label={`真伪 ${v.criticism.authenticity_status}`} />
                      <Chip value={v.criticism.independence_status} label={`独立性 ${v.criticism.independence_status}`} />
                      <span className="chip mono muted">confidence {v.criticism.confidence.toFixed(2)}（系统评估）</span>
                    </div>
                    <div className="item-meta">同时代性：{v.criticism.contemporaneity ?? "—"}</div>
                    <div className="item-meta">直接性：{v.criticism.directness ?? "—"}</div>
                    <div className="item-meta">传播：{v.criticism.transmission_notes ?? "—"}</div>
                    <div className="item-meta">流传偏倚：{v.criticism.survival_bias_notes ?? "—"}</div>
                    <div className="row" style={{ marginTop: 4 }}>
                      <span className="small muted">已知偏倚 epistemic metadata：</span>
                      {(v.criticism.known_biases ?? []).map((b) => <span key={b} className="chip warn">{b}</span>)}
                    </div>
                    <div style={{ marginTop: 6 }}>
                      <Link className="btn sm" to={`/conflicts?scope=${encodeURIComponent(v.source_id)}`}>异文与冲突 →</Link>{" "}
                      <Link className="btn sm ghost" to={`/graph?scope=genealogy:${v.source_id}`}>来源血缘 →</Link>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="card">
            <h3>本来源的 Claim（点击进 Claim 页看原文引证）</h3>
            {claims.length === 0 ? <Empty title="尚无 Claim" hint="尚未对该版本运行叙事管线，或管线未产出主张。" /> : claims.map((c) => (
              <div key={c.claim_id} className="item">
                <div className="item-main">
                  <div className="item-title"><Link to={`/claims/${c.claim_id}`}>{c.text}</Link></div>
                  <div className="item-meta">
                    <Chip value={c.epistemic_status} /> {c.locator_label} · <span className="mono">{c.claim_id}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="stack">
          <div className="card">
            <h3>完整性 Fixity</h3>
            {fixity.loading ? <div className="small muted">校验中…</div> : fixity.error ? <ErrorState error={fixity.error} /> : (
              (fixity.data ?? []).map((f) => (
                <div key={f.version_id} className="item">
                  <div className="item-main">
                    <div className="row"><span className="mono">{f.version_id}</span><Chip value={f.state} /></div>
                    <div className="item-meta">recorded {f.recorded_sha256}</div>
                    <div className="item-meta">computed {f.computed_sha256}</div>
                    <div className="item-meta">checked {f.checked_at ?? "—"}</div>
                    <div className="item-meta trunc" title={f.immutable_path}>path {f.immutable_path}</div>
                    {f.state === "MISMATCH" && <div className="notice bad small">不可变层与记录不一致：原始文件被改动或路径错指。派生结果标记 DEGRADED，绝不静默覆盖。</div>}
                  </div>
                </div>
              ))
            )}
          </div>

          <div className="card stack">
            <h3>隐私 Privacy class</h3>
            <div className="small muted">决定模型路由：LOCAL_ONLY 禁止云端 LLM/embedding/OCR/rerank，无本地合格模型时返回 BLOCKED_PRIVACY_POLICY，不会偷偷走云端。</div>
            <div className="row">
              <select value={privacy} onChange={(e) => setPrivacy(e.target.value)}>
                <option value="">（选择）</option>
                <option value="LOCAL_ONLY">LOCAL_ONLY</option>
                <option value="LOCAL_PREFERRED">LOCAL_PREFERRED</option>
                <option value="CLOUD_ALLOWED">CLOUD_ALLOWED</option>
              </select>
              <button className="btn sm" disabled={!privacy} onClick={async () => {
                const r = await api.setPrivacy(id, privacy);
                setMsg(`已应用于版本：${JSON.stringify(r.applied_to_versions ?? [])}`);
                d.reload();
              }}>应用</button>
            </div>
            {msg && <div className="notice ok small">{msg}</div>}
          </div>

          <div className="card">
            <h3>导入审计</h3>
            <ProvenanceFoot p={{ provider: null, model_name: null, model_version: null, prompt_version: null, rule_version: "ingest@1.0", extraction_run_id: `import:${id}`, created_at: String(s.created_at ?? ""), derived: false }} />
            <div style={{ marginTop: 6 }}><Link className="btn sm" to={`/audit?object_ref=source:${id}`}>查看审计轨迹 →</Link></div>
          </div>

          {versions[0] && (
            <div className="card">
              <h3>原文定位</h3>
              <div className="small muted">
                此頁不预览原文：任何「证据卡」都必须是库里真实的 Segment/Claim，
                而不是拼出来的样例。原文与其页/块/字符偏移请在 Reader 中查看。
              </div>
              <div className="row" style={{ marginTop: 6 }}>
                <Link className="btn sm" to={`/reader/${versions[0].version_id}`}>打开 Reader →</Link>
                <span className="mono small muted">{versions[0].version_id}</span>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
