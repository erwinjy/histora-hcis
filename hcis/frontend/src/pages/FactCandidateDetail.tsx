/**
 * FactCandidate Page (spec 09 §FactCandidate Page):
 * reconstruction status · supporting · contradicting · independent source clusters ·
 * last recalculated · method/version. 外加 falsification hooks 与反证（spec 18）。
 */
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import { useResource } from "../hooks";
import { Block, Chip, Empty, ErrorState, EvidenceList, FactStatusChip, Loading, Missingness, MockFlag, PageHead, ProvenanceFoot, SourceCounts } from "../ui";

export default function FactCandidateDetail() {
  const { factId = "FC-001" } = useParams();
  const st = useResource(() => api.getFactCandidate(factId), [factId]);

  if (st.loading && !st.data) return <><MockFlag /><Loading /></>;
  if (st.error) return <><MockFlag /><ErrorState error={st.error} onRetry={st.reload} /></>;
  const f = st.data!;

  return (
    <div>
      <MockFlag />
      <PageHead
        title={<>{f.statement}<span className="mono muted small"> · {f.fact_candidate_id}</span></>}
        sub={<span className="row" style={{ gap: 6 }}>
          <FactStatusChip value={f.status} />
          <span className="chip mono muted">confidence {f.confidence.toFixed(2)}（系统评估）</span>
          <span className="small muted">FactCandidate = 系统对「是否成立」的当前评估；它仍不是既定事实，DISPUTED/UNSUPPORTED 会一直显示。</span>
        </span>}
        right={<div className="inputs">
          <button className="btn sm" onClick={() => api.recompute(`fact_candidate:${f.fact_candidate_id}`).then(() => st.reload())}>重算 recompute</button>
          <Link className="btn sm ghost" to={`/audit?object_ref=fact_candidate:${f.fact_candidate_id}`}>审计</Link>
        </div>}
      />

      <div className="cols side">
        <div>
          <Block title="来源计数（raw 与独立簇并列）" count={`${f.raw_source_count} / ${f.independent_clusters.length}`}>
            <SourceCounts raw={f.raw_source_count} independent={f.independent_clusters.length} clusters={f.independent_clusters} />
          </Block>

          <Block title="支持证据" count={f.supporting_evidence.length}>
            <EvidenceList items={f.supporting_evidence} />
          </Block>

          <Block title="反对证据" count={f.contradicting_evidence.length}>
            <EvidenceList items={f.contradicting_evidence} empty="当前无记录的反证（≠ 无反证）" />
          </Block>

          <Block title="反证与 falsification 条件（spec 18）" count={f.falsification_notes.length}>
            <div className="card stack">
              {f.counterevidence_refs.length > 0 && (
                <div>
                  <b className="small">counterevidence refs</b>
                  <EvidenceList items={f.counterevidence_refs} />
                </div>
              )}
              {f.falsification_notes.length === 0 ? <Empty title="尚未登记 falsification 条件" /> : f.falsification_notes.map((n, i) => (
                <div key={i} className="notice small">若 {n}</div>
              ))}
              {f.alternative_explanations.map((a) => (
                <div key={a.id} className="notice warn small"><span className="mono">{a.id}</span> 替代解释：{a.note}</div>
              ))}
            </div>
          </Block>

          <Block title="缺失状态 missingness">
            <div className="card"><Missingness value={f.missingness} /></div>
          </Block>

          <Block title="相关 Claim" count={f.claims.length}>
            <div className="card">
              {f.claims.map((c) => (
                <div key={c.claim_id} className="item">
                  <div className="item-main">
                    <div className="item-title"><Link to={`/claims/${c.claim_id}`}>{c.text}</Link> <Chip value={c.epistemic_status} /></div>
                    <div className="item-meta mono">{c.source_title} · {c.locator_label}</div>
                  </div>
                </div>
              ))}
            </div>
          </Block>
        </div>

        <div className="stack">
          <div className="card kv">
            <span className="k">reconstruction status</span><span className="v"><FactStatusChip value={f.status} /></span>
            <span className="k">last recalculated</span><span className="v mono">{f.last_recalculated_at ?? "—"}</span>
            <span className="k">method / version</span><span className="v mono">{f.method_version ?? "—"}</span>
            <span className="k">raw source count</span><span className="v">{f.raw_source_count}</span>
            <span className="k">independent clusters</span><span className="v"><b style={{ color: "var(--accent)" }}>{f.independent_clusters.length}</b></span>
          </div>

          <div className="card">
            <h3>生成方式</h3>
            <ProvenanceFoot p={f.provenance} />
          </div>

          <div className="card">
            <h3>为什么状态是 {f.status}</h3>
            <div className="small">
              {f.status === "DISPUTED"
                ? "存在互相矛盾的证据，且部分来源共用同一上游；系统保留争议而不是取平均值。"
                : f.status === "UNSUPPORTED"
                  ? "现有证据不足以支持；系统不会因「有来源提到」而升级。"
                  : "聚合后的当前评估，随证据变化会重算并留下版本。"}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
