/**
 * 冲突与异文 (spec 09 §Conflict & Variant)：
 * 不同来源/版本必须并排展示；禁止默认隐藏少数意见。
 * 三个 tab：冲突 / 异文组 / 来源血缘。
 */
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { useResource } from "../hooks";
import type { VariantGroup } from "../types";
import { Chip, Empty, ErrorState, EvidenceCard, Loading, MockFlag, PageHead } from "../ui";

export default function Conflicts() {
  const [sp] = useSearchParams();
  const conflicts = useResource(() => api.listConflicts(), []);
  const variants = useResource(() => api.listVariants(sp.get("variant") ?? undefined), []);
  const genealogy = useResource(() => api.getGenealogy(sp.get("scope") ?? "era:1627-1644"), [sp.get("scope")]);

  return (
    <div>
      <MockFlag />
      <PageHead
        title="冲突与异文"
        sub="并排显示不同来源与版本。少数读法默认展示，绝不折叠、绝不平均成虚假精确。OCR 派生差异标为 OCR_ERROR_CANDIDATE，不冒充古籍异文。"
      />

      <section className="block">
        <div className="block-title"><span>冲突 Conflicts</span><span className="count">{conflicts.data?.length ?? 0}</span></div>
        {conflicts.error ? <ErrorState error={conflicts.error} /> : conflicts.loading ? <Loading /> : (conflicts.data ?? []).length === 0 ? <Empty title="无冲突记录" /> : (
          <div className="grid c2">
            {conflicts.data!.map((c) => (
              <div key={c.conflict_id} className="card">
                <div className="row"><b><Link to={`/conflicts/${c.conflict_id}`}>{c.summary}</Link></b><Chip value={c.status} /></div>
                <div className="item-meta mono">{c.conflict_id} · topic {c.topic_key} · 成员 {c.member_count} · 对立侧 {c.sides}</div>
                <div style={{ marginTop: 6 }}><Link className="btn sm" to={`/conflicts/${c.conflict_id}`}>并排查看 →</Link></div>
              </div>
            ))}
          </div>
        )}
      </section>

      <section className="block">
        <div className="block-title"><span>异文组 Variant groups（并排读法）</span><span className="count">{variants.data?.length ?? 0}</span></div>
        {variants.error ? <ErrorState error={variants.error} /> : variants.loading ? <Loading /> : (variants.data ?? []).length === 0 ? <Empty title="无异文组" /> : (
          <div className="stack">{variants.data!.map((g) => <VariantGroupView key={g.group_id} g={g} />)}</div>
        )}
      </section>

      <section className="block">
        <div className="block-title"><span>来源血缘 Genealogy（为何不能重复计权）</span></div>
        {genealogy.error ? <ErrorState error={genealogy.error} /> : genealogy.loading ? <Loading /> : !genealogy.data ? null : (
          <div className="grid c2">
            {genealogy.data.clusters.map((cl) => (
              <div key={cl.cluster_id} className="card">
                <div className="row"><Chip value={cl.cluster_id} tone="info" /><b>{cl.label}</b></div>
                <ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>
                  {cl.members.map((m) => <li key={m.source_id}><Link to={`/sources/${m.source_id}`}>{m.source_title}</Link> <Chip value={m.status} /></li>)}
                </ul>
              </div>
            ))}
            <div className="card">
              <h4>关系边 relations</h4>
              {genealogy.data.edges.map((ed) => (
                <div key={ed.relation_id} className="item">
                  <div className="item-main">
                    <div className="row">
                      <span className="mono">{ed.from} → {ed.to}</span>
                      <Chip value={ed.type} tone="info" /><Chip value={ed.status} />
                      <span className="chip mono muted">conf {ed.confidence.toFixed(2)}</span>
                    </div>
                    <div className="small muted">状态非 VERIFIED 时不得当作确证：仅相似度不足以证明抄袭。</div>
                    {ed.evidence.map((ev2) => <EvidenceCard key={ev2.evidence_id} ev={ev2} />)}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>
    </div>
  );
}

function VariantGroupView({ g }: { g: VariantGroup }) {
  return (
    <div className="card">
      <div className="row">
        <b>{g.group_id}</b>
        <span className="mono small muted">{g.locus_label}</span>
        <span className="chip muted">{g.witness_count}  witnesses</span>
        <span className="chip ok">少数读法已并列</span>
      </div>
      <div className="meta-line">对齐 locus：{g.aligned_locus}</div>
      <div className="grid c2" style={{ marginTop: 10 }}>
        {g.readings.map((r) => (
          <div key={r.variant_id} className={`ev ${r.variant_type === "OCR_ERROR_CANDIDATE" ? "counterevidence" : ""}`}>
            <div className="ev-head">
              <Chip value={r.variant_type} />
              <span className="ev-src">{r.source_title} · {r.edition ?? "—"}</span>
              <Link className="ev-loc mono" to={`/reader/${r.version_id}?page=${r.locator.page ?? 1}`}>{r.locator_label}</Link>
            </div>
            <div className="ev-quote">{r.variant_text}</div>
            <div className="small muted" style={{ marginTop: 4 }}>{r.support_note}</div>
            <div className="ev-foot">
              <span className="chip mono muted">conf {r.confidence.toFixed(2)}</span>
              <Link className="btn sm" to={`/reader/${r.version_id}?page=${r.locator.page ?? 1}&q=${encodeURIComponent(r.variant_text.slice(0, 12))}`}>看原文 →</Link>
            </div>
          </div>
        ))}
      </div>
      <div className="notice" style={{ marginTop: 8 }}>
        判定：<b>{g.analysis.classification}</b> · {g.analysis.note} · 各版原文均保留，未覆盖。
      </div>
    </div>
  );
}
