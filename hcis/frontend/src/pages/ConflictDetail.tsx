/**
 * Conflict 详情：对立两侧并排；少数意见不折叠。
 * 每侧都直接带原始证据卡（1 次点击到原文）。
 */
import { useParams } from "react-router-dom";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { useResource } from "../hooks";
import { ActionForm, Chip, Empty, ErrorState, EvidenceCard, Loading, Missingness, MockFlag, PageHead } from "../ui";

export default function ConflictDetail() {
  const { conflictId = "CFL-001" } = useParams();
  const st = useResource(() => api.getConflict(conflictId), [conflictId]);

  if (st.loading && !st.data) return <><MockFlag /><Loading /></>;
  if (st.error) return <><MockFlag /><ErrorState error={st.error} onRetry={st.reload} /></>;
  const c = st.data!;
  const supports = c.members.filter((m) => m.stance === "SUPPORTS");
  const against = c.members.filter((m) => m.stance === "CONTRADICTS");
  const neither = c.members.filter((m) => m.stance === "NEITHER");

  return (
    <div>
      <MockFlag />
      <PageHead
        title={<>{c.summary}<span className="mono muted small"> · {c.conflict_id}</span></>}
        sub={<span className="row" style={{ gap: 6 }}>
          <Chip value={c.status} />
          <span className="mono small">topic {c.topic_key}</span>
          <span className="chip mono muted">{c.member_count} 成员 / {c.sides} 侧</span>
          <span className="small muted">并排展示，少数意见默认可见。</span>
        </span>}
        right={<div className="inputs"><Link className="btn sm" to="/conflicts">← 冲突与异文</Link></div>}
      />

      <div className="notice" style={{ marginBottom: 12 }}>
        血缘说明：{c.genealogy_note}
      </div>

      <div className="grid" style={{ gridTemplateColumns: "repeat(auto-fit, minmax(320px,1fr))", alignItems: "start" }}>
        <SidePanel title={`支持侧 SUPPORTS (${supports.length})`} tone="ok" members={supports} />
        <SidePanel title={`反对侧 CONTRADICTS (${against.length})`} tone="bad" members={against} />
        {neither.length > 0 && <SidePanel title={`中立/口径 NEITHER (${neither.length})`} tone="muted" members={neither} />}
      </div>

      <section className="block" style={{ marginTop: 18 }}>
        <div className="block-title"><span>少数读法 minority readings（强制可见）</span><span className="count">{c.minority_readings.length}</span></div>
        {c.minority_readings.length === 0 ? <Empty title="本冲突无被压制的少数读法" hint="列表为空不等于历史上没有少数意见。" /> : c.minority_readings.map((m, i) => (
          <div key={i} className="card">
            <div className="row"><b>{m.label}</b><span className="chip loud warn">少数意见</span></div>
            <div className="small muted">{m.note}</div>
            <EvidenceCard ev={m.evidence} />
          </div>
        ))}
      </section>

      <div className="cols side" style={{ marginTop: 18 }}>
        <section className="block">
          <div className="block-title"><span>已有裁决 adjudications</span><span className="count">{c.adjudications.length}</span></div>
          {c.adjudications.length === 0 ? <Empty title="尚无人工裁决" hint="系统不会替你「解决」争议；DISPUTED 会保留。" /> : c.adjudications.map((a) => (
            <div key={a.adjudication_id} className="card">
              <div className="row"><Chip value={a.decision} tone="info" /><span className="mono small">{a.adjudication_id}</span><span className="small muted">{a.adjudicated_at}</span></div>
              <div className="small">{a.rationale}</div>
              {a.evidence_refs?.map((e) => <EvidenceCard key={e.evidence_id} ev={e} />)}
              {a.evidence_ref_ids?.length ? (
                <div className="row small mono muted" style={{ marginTop: 4 }}>
                  證據引用：{a.evidence_ref_ids.map((id) => <span key={id} className="chip muted">{id}</span>)}
                </div>
              ) : null}
            </div>
          ))}
        </section>

        <div className="stack">
          <div className="card">
            <h3>登记裁决</h3>
            <div className="small muted">裁决必须给出理由与证据引用，并写入审计；不会删除任何原始记录。</div>
            <ActionForm
              title="Adjudication"
              fields={[
                { name: "decision", label: "决定", type: "select", options: ["KEEP_DISPUTED", "PREFER_MAJORITY_WITH_NOTE", "NEED_MORE_SOURCES", "TREAT_AS_OCR_ARTIFACT"] },
                { name: "rationale", label: "理由", type: "textarea", placeholder: "为何这样处理，剩余不确定性是什么…" },
                { name: "evidence_refs", label: "证据引用（逗号分隔）", placeholder: "EVD-105,EVD-104" },
              ]}
              submitLabel="提交裁决"
              note={<span>object_ref = <span className="mono">conflict:{c.conflict_id}</span></span>}
              onSubmit={(v) => api.adjudicate({
                object_ref: `conflict:${c.conflict_id}`,
                decision: v.decision,
                rationale: v.rationale,
                evidence_refs: (v.evidence_refs ?? "").split(/[,，\s]+/).filter(Boolean),
              }).then(() => st.reload())}
            />
          </div>

          <div className="card">
            <h3>未决缺失</h3>
            <Missingness value={c.unresolved_missingness} />
            <div style={{ marginTop: 8 }}><Link className="btn sm" to={`/acquisition?gap_object=conflict:${c.conflict_id}`}>据此缺口发起采集检索 →</Link></div>
          </div>
        </div>
      </div>
    </div>
  );
}

function SidePanel({ title, tone, members }: { title: string; tone: "ok" | "bad" | "muted"; members: import("../types").ConflictDetail["members"] }) {
  return (
    <div className="card">
      <div className="row"><span className={`chip ${tone}`}>{title}</span></div>
      {members.length === 0 ? <Empty title="此侧无成员" hint="空侧不等于无争议。" /> : members.map((m) => (
        <div key={m.ref_id} style={{ marginTop: 8 }}>
          <div className="row">
            <Chip value={m.ref_kind} tone="info" />
            <Link to={m.ref_kind === "CLAIM" ? `/claims/${m.ref_id}` : m.ref_kind === "FACT_CANDIDATE" ? `/facts/${m.ref_id}` : `/datasets/?obs=${m.ref_id}`}>{m.label}</Link>
            <span className="mono small muted">{m.ref_id}</span>
          </div>
          <div className="small muted">{m.weight_note}</div>
          <EvidenceCard ev={m.evidence} />
        </div>
      ))}
    </div>
  );
}
