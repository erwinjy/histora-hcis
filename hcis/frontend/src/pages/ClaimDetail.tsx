/**
 * Claim Page — the page that carries the mandatory banner (spec 09):
 *   「这是"某来源的主张"，不是自动认定的历史事实」
 * Then: exact source, exact source location, quote, epistemic status,
 * support/contradiction, related FactCandidate.
 */
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import { useResource } from "../hooks";
import { Block, Chip, Empty, EpistemicChip, ErrorState, EvidenceCard, EvidenceList, Loading, MockFlag, PageHead, PrivacyChip, ProvenanceFoot, readerHref } from "../ui";

export default function ClaimDetail() {
  const { claimId = "CLM-001" } = useParams();
  const st = useResource(() => api.getClaim(claimId), [claimId]);

  if (st.loading && !st.data) return <><MockFlag /><Loading label={`读取 ${claimId}…`} /></>;
  if (st.error) return <><MockFlag /><ErrorState error={st.error} onRetry={st.reload} /></>;
  const c = st.data!;

  return (
    <div>
      <MockFlag />

      {/* 顶部横幅：规范强制，必须第一屏可见 */}
      <div className="law-banner">
        这是「<b>某来源的主张</b>」，不是自动认定的历史事实。<br />
        <span className="small">来源：{c.source_title}（{c.version_id}）在 {c.locator_label} 上的表述，认知状态 <b>{c.epistemic_status}</b>。系统不会把它自动升格为事实；是否成立见下方 FactCandidate。</span>
      </div>

      <PageHead
        title={c.text}
        sub={<span className="row" style={{ gap: 6 }}>
          <EpistemicChip value={c.epistemic_status} />
          <span className="mono small muted">{c.claim_id}</span>
          <span className="chip mono muted">confidence {c.confidence.toFixed(2)}（系统评估，非历史真值概率）</span>
          {c.privacy_class ? <PrivacyChip value={c.privacy_class} /> : <span className="chip muted mono">privacy —</span>}
        </span>}
        right={<div className="inputs">
          <Link className="btn primary sm" to={readerHref(c.locator, c.quote)}>打开原文位置 →</Link>
          <Link className="btn sm" to="/claims">← Claims</Link>
        </div>}
      />

      <div className="cols side">
        <div>
          <Block title="确切来源 exact source">
            <div className="card kv">
              <span className="k">source</span><span className="v"><Link to={`/sources/${c.source_id}`}>{c.source_title}</Link> <span className="mono muted">{c.source_id}</span></span>
              <span className="k">source_version</span><span className="v mono"><Link to={`/reader/${c.version_id}?page=${c.locator.page ?? 1}`}>{c.version_id}</Link> · edition {c.edition ?? "—"}</span>
              <span className="k">真伪评估</span><span className="v"><Chip value={c.criticism.authenticity_status} /> <Chip value={c.criticism.independence_status} /></span>
              <span className="k">偏倚</span><span className="v">{(c.criticism.known_biases ?? []).join(" · ") || "—"}</span>
            </div>
          </Block>

          <Block title="确切位置 exact source location">
            <div className="card">
              <div className="row">
                <span className="ev-loc mono">{c.locator_label}</span>
                <span className="mono small muted">
                  page {c.locator.page ?? "—"} · block {c.locator.block_id ?? "—"} · para {c.locator.paragraph_id ?? "—"} · char {c.locator.char_start ?? "—"}–{c.locator.char_end ?? "—"}
                </span>
                <span className="spacer" />
                <Link className="btn sm" to={readerHref(c.locator, c.quote)}>在 Reader 中高亮此区间 →</Link>
              </div>
            </div>
          </Block>

          <Block title="引文 quote（原文，先于任何改写）">
            <div className="orig">「{c.quote}」</div>
            <div className="norm">
              <span className="norm-label">派生</span>
              现代汉语改写（仅便于阅读，<b>不可作为证据引用</b>）：{c.text}
            </div>
            <div className="meta-line" style={{ marginTop: 4 }}>原文语言 {c.original_language} · subject {c.subject_label ?? c.subject_ref ?? "—"} · predicate <span className="mono">{c.predicate ?? "—"}</span> · object {JSON.stringify(c.object_json)}</div>
          </Block>

          <Block title={`支持证据 supporting (${c.supporting.length})`}>
            <EvidenceList items={c.supporting} empty="无支持证据记录" />
          </Block>

          <Block title={`反对证据 contradicting (${c.contradicting.length})`}>
            <div className="small muted">反对证据永远与支持证据并列显示，少数意见不折叠。</div>
            <EvidenceList items={c.contradicting} empty="当前无记录的反对证据（≠ 不存在反对证据）" />
          </Block>

          <Block title="相关 FactCandidate（系统对成立与否的评估）" count={c.related_fact_candidates.length}>
            {c.related_fact_candidates.length === 0 ? <Empty title="尚未聚合为 FactCandidate" hint="证据不足时系统不会强行给出结论。" /> : c.related_fact_candidates.map((f) => (
              <div key={f.fact_candidate_id} className="item">
                <div className="item-main">
                  <div className="item-title"><Link to={`/facts/${f.fact_candidate_id}`}>{f.statement}</Link></div>
                  <div className="row" style={{ marginTop: 4 }}>
                    <Chip value={f.status} label={`事实候选状态 ${f.status}`} />
                    <span className="chip mono muted">raw {f.raw_source_count}</span>
                    <span className="chip mono bad">independent {f.independent_cluster_count}</span>
                    <span className="chip mono muted">conf {f.confidence.toFixed(2)}</span>
                    <span className="spacer" />
                    <Link className="btn sm" to={`/facts/${f.fact_candidate_id}`}>打开 →</Link>
                  </div>
                </div>
              </div>
            ))}
          </Block>

          <Block title="冲突与异文" count={c.conflicts.length + c.variants.length}>
            <div className="row">
              {c.conflicts.map((k) => <Link key={k.conflict_id} className="btn sm" to={`/conflicts/${k.conflict_id}`}>冲突 {k.conflict_id} <Chip value={k.status} /></Link>)}
            </div>
            {c.variants.map((v) => (
              <div key={v.variant_id} className="item" style={{ marginTop: 6 }}>
                <div className="item-main">
                  <div className="row"><Chip value={v.variant_type} /><b>{v.variant_text}</b><span className="mono small muted">{v.locator_label}</span></div>
                  {v.variant_type === "OCR_ERROR_CANDIDATE" && <div className="notice warn small">派生 OCR 与原始影像不一致 → <b>OCR_ERROR_CANDIDATE</b>，不是版本异文（spec 06 §5）。</div>}
                  <div style={{ marginTop: 4 }}><Link className="btn sm ghost" to={`/conflicts?variant=${v.variant_group_id}`}>并排查看异文组 →</Link></div>
                </div>
              </div>
            ))}
          </Block>
        </div>

        <div className="stack">
          <div className="card">
            <h3>一键到原文</h3>
            <div className="small muted">Evidence First：从本 Claim 到原始句子只需 1 次点击；到原始影像所在页也在同一页内。</div>
            <div style={{ marginTop: 6 }}><Link className="btn primary sm" to={readerHref(c.locator, c.quote)}>Reader · {c.locator_label} →</Link></div>
          </div>

          <div className="card">
            <h3>此 Claim 的产生方式</h3>
            <ProvenanceFoot p={c.provenance} />
            <div style={{ marginTop: 6 }}><Link className="btn sm ghost" to={`/audit?object_ref=claim:${c.claim_id}`}>审计轨迹 →</Link></div>
          </div>

          <div className="card">
            <h3>模型/规则透明</h3>
            <div className="small">
              {c.provenance.derived
                ? "本条为模型派生结果。更换模型不会改变这条记录；重算将产生新版本并可 diff。"
                : "本条由确定性规则产出。"}
            </div>
            <div style={{ marginTop: 6 }}>
              <button className="btn sm" onClick={() => api.recompute(`claim:${c.claim_id}`).then(() => st.reload())}>重算派生（recompute）</button>
            </div>
          </div>

          {c.supporting[0] && (
            <div className="card">
              <h3>最直接的一条证据</h3>
              <EvidenceCard ev={c.supporting[0]} />
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
