/**
 * Entity Page (spec 09 §Entity Page — all 11 mandatory blocks).
 * The page must show BOTH source_count_raw and source_count_independent:
 * showing only "how many sources support this" is the named spec failure.
 */
import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import { useResource } from "../hooks";
import { ApiError } from "../types";
import type { EntityDetail as EntityDetailPayload, ExternalCandidateRow, ExternalCandidateSearch } from "../types";
import {
  ActionForm, Block, Chip, Empty, ErrorState, EvidenceCard, EvidenceList, Loading, MockFlag,
  OrigDate, PageHead, ProvenanceFoot, SourceCounts,
} from "../ui";

export default function EntityDetail() {
  const { entityId = "ENT-001" } = useParams();
  const st = useResource(() => api.getEntity(entityId), [entityId]);

  if (st.loading && !st.data) return <><MockFlag /><Loading label={`读取实体 ${entityId}…`} /></>;
  if (st.error) return <><MockFlag /><ErrorState error={st.error} onRetry={st.reload} /></>;
  const e = st.data!;
  const ent = e.entity;

  return (
    <div>
      <MockFlag />
      <PageHead
        title={<>{ent.canonical_label}<span className="mono muted small"> · {ent.entity_id}</span></>}
        sub={
          <span className="row" style={{ gap: 6 }}>
            <Chip value={ent.entity_type} tone="info" />
            <Chip value={ent.status} />
            <span className="chip mono muted">confidence {ent.confidence.toFixed(2)}（系统评估，非历史真值概率）</span>
            <span className="small muted">有效时间 {ent.valid_time_start ?? "—"} → {ent.valid_time_end ?? "—"}；{ent.canonical_entity_id ? `规范指向 ${ent.canonical_entity_id}` : "本记录即规范实体"}</span>
          </span>
        }
        right={<div className="inputs"><Link className="btn sm" to="/entities">← 列表</Link><Link className="btn sm" to={`/graph?node=${ent.entity_id}`}>图谱邻域</Link><Link className="btn sm ghost" to={`/audit?object_ref=entity:${ent.entity_id}`}>审计</Link></div>}
      />

      <div className="law-banner">
        本页所有结论都来自史料<b>主张</b>的聚合，不是自动认定的历史事实。每条 mention / claim / evidence 都可一键回到原始句子。
      </div>

      <div className="cols side">
        <div>
          <Block title="来源计数：raw 与 independent 必须同时看" count={`${e.source_count_raw} / ${e.source_count_independent}`}>
            <SourceCounts raw={e.source_count_raw} independent={e.source_count_independent} clusters={e.independent_clusters} />
          </Block>

          <Block title="别名 aliases" count={e.aliases.length}>
            <div className="card row">
              {e.aliases.length === 0 ? <Empty title="无别名记录" /> : e.aliases.map((a) => (
                <span key={a.alias_id} className="chip muted" title={a.alias_id}>{a.label}<span className="mono small"> · {a.alias_type ?? "—"}</span></span>
              ))}
            </div>
          </Block>

          <Block title="提及 mentions（每条 → 原文位置）" count={e.mentions.length}>
            {e.mentions.length === 0 ? <Empty title="无 mention 记录" /> : e.mentions.map((m) => (
              <div key={m.mention_id} className="item">
                <div className="item-main">
                  <div className="item-title">「{m.surface}」 <span className="chip mono muted">{m.mention_id}</span> <span className="chip mono muted">conf {m.confidence.toFixed(2)}</span></div>
                  <EvidenceCard ev={m.evidence} />
                </div>
              </div>
            ))}
          </Block>

          <Block title="未解析候选 unresolved candidates" count={e.unresolved_candidates.length}>
            {e.unresolved_candidates.length === 0 ? <Empty title="没有未解析候选" hint="这不代表已穷尽——只是当前没有待处理项。" /> : (
              <table className="t">
                <thead><tr><th>surface</th><th>原因</th><th className="num">置信</th><th></th></tr></thead>
                <tbody>{e.unresolved_candidates.map((c) => (
                  <tr key={c.candidate_id}>
                    <td><b>{c.surface}</b><div className="mono small muted">{c.candidate_id}</div></td>
                    <td>{c.reason}</td>
                    <td className="num">{c.confidence.toFixed(2)}</td>
                    <td><button className="btn sm" onClick={() => api.relinkEntity(ent.entity_id).then(() => st.reload())}>触发 relink（派生重算）</button></td>
                  </tr>
                ))}</tbody>
              </table>
            )}
          </Block>

          <ExternalCandidates ent={ent} />

          <Block title="时间线 timeline" count={e.timeline.length}>
            {e.timeline.length === 0 ? <Empty title="无时间线条目" /> : (
              <div className="tl">
                {e.timeline.map((t) => (
                  <div key={t.item_id} className={`tl-item${t.time_status === "UNKNOWN" ? " unknown" : ""}`}>
                    <OrigDate
                      original={t.original_time} normalizedStart={t.normalized_start} normalizedEnd={t.normalized_end}
                      ruleVersion={t.rule_version} status={t.time_status} evidence={t.evidence}
                    />
                    <div className="row small" style={{ marginTop: 4 }}>
                      <Chip value={t.kind} tone="info" />
                      <Link to={t.kind === "EVENT" ? `/events/${t.ref_id}` : t.kind === "CLAIM" ? `/claims/${t.ref_id}` : `/datasets/?obs=${t.ref_id}`}>{t.label}</Link>
                      {t.place && <span className="muted">· {t.place}</span>}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Block>

          <Block title="相关事件 events" count={e.events.length}>
            {e.events.length === 0 ? <Empty title="无相关事件" /> : e.events.map((ev2) => (
              <div key={ev2.event_id} className="item">
                <div className="item-main">
                  <div className="item-title"><Link to={`/events/${ev2.event_id}`}>{ev2.label}</Link> <Chip value={ev2.status} /></div>
                  <div className="item-meta">{ev2.event_type ?? "—"} · 原文时间 {ev2.time_start ?? "—"} → {ev2.time_end ?? "—"}</div>
                </div>
              </div>
            ))}
          </Block>

          <Block title="主张 claims" count={e.claims.length}>
            {e.claims.length === 0 ? <Empty title="无 claim" /> : (
              <table className="t">
                <thead><tr><th>text</th><th>认知状态</th><th>位置</th><th className="num">置信</th></tr></thead>
                <tbody>{e.claims.map((c) => (
                  <tr key={c.claim_id}>
                    <td><Link to={`/claims/${c.claim_id}`}>{c.text}</Link><div className="mono small muted">{c.claim_id} · {c.source_title}</div></td>
                    <td><Chip value={c.epistemic_status} /></td>
                    <td className="mono small">{c.locator_label}</td>
                    <td className="num">{c.confidence.toFixed(2)}</td>
                  </tr>
                ))}</tbody>
              </table>
            )}
          </Block>

          <Block title="原始证据 evidence" count={e.evidence.length}>
            <EvidenceList items={e.evidence} />
          </Block>

          <Block title="合并/拆分审计 merge & split audit" count={e.merge_split_audit.length}>
            {e.merge_split_audit.length === 0 ? <Empty title="无合并/拆分操作" /> : e.merge_split_audit.map((a) => (
              <div key={a.audit_id} className="item">
                <div className="item-main">
                  <div className="row">
                    <Chip value={a.action} tone={a.action === "SPLIT" ? "warn" : "info"} />
                    <span className="mono small">{a.audit_id}</span>
                    <span className="small muted">{a.at} · {a.by}</span>
                    <span className="small">{a.source_entity_ids.join(", ")} → {a.target_entity_id}</span>
                  </div>
                  <div className="item-sub">{a.reason}</div>
                  {a.evidence_refs.map((er) => <EvidenceCard key={er.evidence_id} ev={er} />)}
                </div>
              </div>
            ))}
          </Block>
        </div>

        <div className="stack">
          <div className="card stack">
            <h3>实体消解操作</h3>
            <div className="small muted">合并/拆分是需要证据的动作：必须填写理由与 evidence refs，并写入审计。原始 mention 记录不被删除。</div>
            <ActionForm
              title="Merge 合并到规范实体"
              fields={[
                { name: "source_entity_ids", label: "被合并 entity id（逗号分隔）", placeholder: "ENT-101,ENT-001" },
                { name: "canonical_entity_id", label: "规范 entity id", placeholder: "ENT-001" },
                { name: "reason", label: "理由", type: "textarea", placeholder: "官职与时间一致…" },
                { name: "evidence_refs", label: "evidence refs（逗号分隔）", placeholder: "EVD-202" },
              ]}
              submitLabel="提交合并"
              onSubmit={(v) => api.mergeEntities({
                source_entity_ids: v.source_entity_ids?.split(/[,，\s]+/).filter(Boolean),
                canonical_entity_id: v.canonical_entity_id,
                reason: v.reason,
                evidence_refs: v.evidence_refs?.split(/[,，\s]+/).filter(Boolean),
              })}
            />
            <div className="divider" />
            <ActionForm
              title="Split 拆分"
              fields={[
                { name: "new_entities", label: "新实体（label:type，逗号分隔）", placeholder: "周延儒(万历):PERSON" },
                { name: "assignments", label: "mention 分配（id=新序号，逗号分隔）", placeholder: "M-1=0,M-2=1" },
                { name: "reason", label: "理由", type: "textarea" },
              ]}
              submitLabel="提交拆分"
              onSubmit={(v) => api.splitEntity({
                source_entity_id: ent.entity_id,
                new_entities: v.new_entities?.split(",").map((s) => { const [label, entity_type] = s.split(":"); return { label: label?.trim(), entity_type: entity_type?.trim() ?? "PERSON" }; }),
                assignments: v.assignments?.split(",").map((s) => { const [k, val] = s.split("="); return { mention_id: k?.trim(), index: Number(val) }; }),
                reason: v.reason,
              })}
            />
          </div>

          <div className="card">
            <h3>生成来源</h3>
            <div className="small muted">该实体为派生结果；<Link to={`/audit?object_ref=entity:${ent.entity_id}`}>审计轨迹</Link>记录了产生它的模型/规则版本。</div>
            {e.provenance
              ? <ProvenanceFoot p={e.provenance} />
              : <div className="small">后端没有给出该实体的生成代次记录（ExtractionRun 缺席），因此无法说明是哪个模型/提示词版本产生的。</div>}
            {e.provenance?.note && <div className="small muted" style={{ marginTop: 4 }}>{e.provenance.note}</div>}
          </div>

          <div className="card">
            <h3>为什么两个计数都要看</h3>
            <div className="small">
              若 raw = {e.source_count_raw} 而 independent = {e.source_count_independent}，说明部分来源共用同一上游。
              把它们当作 {e.source_count_raw} 个独立证据会<b>虚增可信度</b>。系统按血缘聚簇后再计权。
            </div>
            <div style={{ marginTop: 6 }}><Link className="btn sm" to={`/graph?scope=genealogy:${ent.entity_id}`}>查看来源血缘 →</Link></div>
          </div>
        </div>
      </div>
    </div>
  );
}

/**
 * External benchmark candidates (CBDB / WHG / CHGIS / Seshat / Wikidata).
 *
 * These are the only rows the product can get from outside HCIS, and they are
 * candidates forever: nothing here may be merged into the entity without an
 * explicit adjudication, so the block shows provider state and licence rather
 * than a confidence the upstream never gave us.
 */
function ExternalCandidates({ ent }: { ent: EntityDetailPayload["entity"] }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [answer, setAnswer] = useState<ExternalCandidateSearch | null>(null);
  const [stored, setStored] = useState<ExternalCandidateRow[]>([]);

  const run = async (kind: "PLACE" | "PERSON") => {
    setBusy(true); setError(null);
    try {
      const result = await api.externalSearch({ query: ent.canonical_label, kind, hcis_ref: ent.entity_id });
      setAnswer(result);
      setStored((await api.externalCandidates(kind, ent.entity_id)).items);
    } catch (err) {
      setError((err as ApiError).message ?? String(err));
    } finally {
      setBusy(false);
    }
  };

  return (
    <Block title="外部基准候选（CBDB / WHG / CHGIS / Seshat / Wikidata）"
      count={answer ? answer.candidates_returned.length : undefined}>
      <div className="row" style={{ marginBottom: 6 }}>
        <button className="btn sm" disabled={busy} onClick={() => run("PLACE")}>{busy ? "检索中…" : "按地名检索外部候选"}</button>
        <button className="btn sm ghost" disabled={busy} onClick={() => run("PERSON")}>按人名检索外部候选</button>
        <span className="small muted">检索会用本实体的规范名「{ent.canonical_label}」去问外部库；结果只写入候选表，不改动实体记录。</span>
      </div>
      {error && <ErrorState error={new ApiError("EXTERNAL_SEARCH_FAILED", error)} onRetry={() => run("PLACE")} />}
      {answer && (
        <div className="stack">
          <div className="kv">
            <span className="k">status</span><span className="v"><Chip value={answer.status} tone={answer.status === "OK" ? "ok" : "warn"} /></span>
            <span className="k">answered</span><span className="v mono">{answer.providers_answered.join(", ") || "—"}</span>
            <span className="k">blocked</span><span className="v mono">{answer.providers_blocked.join(", ") || "—"}</span>
            <span className="k">stored</span><span className="v">{String(answer.stored_this_call)} 条（本次新增）</span>
          </div>
          <table className="t">
            <thead><tr><th>provider</th><th>状态</th><th>原因 /  licence</th><th className="num">候选</th></tr></thead>
            <tbody>{Object.entries(answer.per_provider).map(([pid, info]) => (
              <tr key={pid}>
                <td className="mono">{pid}</td>
                <td><Chip value={String(info.status)} tone={info.status === "OK" ? "ok" : "muted"} /></td>
                <td className="small">{String(info.reason ?? "—")}</td>
                <td className="num">{String(info.candidate_count ?? 0)}</td>
              </tr>
            ))}</tbody>
          </table>
          {stored.length > 0 && (
            <div>
              <div className="small muted" style={{ marginBottom: 4 }}>已入库候选（永远是候选；合并需要显式裁定）</div>
              {stored.slice(0, 12).map((row) => (
                <div key={row.external_candidate_id} className="item">
                  <div className="item-main">
                    <div className="item-title">{row.label ?? "（无标签）"}
                      <span className="chip mono muted">{row.provider_id}</span>
                      {row.external_id && <span className="chip mono muted">{row.external_id}</span>}
                    </div>
                    <div className="item-meta small">licence：{row.license ?? "—"} · 取回时间 {row.retrieved_at ?? "—"} · conf {row.match_confidence.toFixed(2)}</div>
                    {typeof (row.payload as Record<string, unknown> | null)?.geometry_warning === "string" && (
                      <div className="small warn">{String((row.payload as Record<string, unknown>).geometry_warning)}</div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
      {!answer && !error && <Empty title="尚未检索外部候选" hint="外部库不可用时会把原因写进状态表，不会显示空结果假装查过。" />}
    </Block>
  );
}
