/**
 * Event Page (spec 09 §Event Page):
 * time range · places · actors · claims · supporting/contradicting evidence ·
 * unresolved issues · variants/conflicts.
 */
import { Link, useParams } from "react-router-dom";
import { api } from "../api/client";
import { useResource } from "../hooks";
import { Block, Chip, Empty, ErrorState, EvidenceList, Loading, MockFlag, Missingness, OrigDate, PageHead, ProvenanceFoot } from "../ui";

export default function EventDetail() {
  const { eventId = "EVT-001" } = useParams();
  const st = useResource(() => api.getEvent(eventId), [eventId]);

  if (st.loading && !st.data) return <><MockFlag /><Loading /></>;
  if (st.error) return <><MockFlag /><ErrorState error={st.error} onRetry={st.reload} /></>;
  const e = st.data!;

  return (
    <div>
      <MockFlag />
      <PageHead
        title={<>{e.event.label}<span className="mono muted small"> · {e.event.event_id}</span></>}
        sub={<span className="row" style={{ gap: 6 }}><Chip value={e.event.event_type ?? "UNKNOWN"} tone="info" /><Chip value={e.event.status} /><span className="small muted">{e.event.description ?? ""}</span></span>}
        right={<div className="inputs"><Link className="btn sm" to="/events">← 事件</Link><Link className="btn sm" to={`/graph?scope=event:${e.event.event_id}`}>图谱</Link><Link className="btn sm ghost" to={`/audit?object_ref=event:${e.event.event_id}`}>审计</Link></div>}
      />
      <div className="law-banner">事件描述来自史料<b>主张</b>的聚合；争议项按原样标出，不会被平滑成单一叙述。</div>

      <div className="cols side">
        <div>
          <Block title="时间范围 time range" count={e.time_range.length}>
            {e.time_range.length === 0 ? <Empty title="时间未知" hint="UNKNOWN 不是「无时间」，而是尚未解析。" /> : e.time_range.map((t, i) => (
              <div key={i} className="card flat" style={{ marginBottom: 8 }}>
                <OrigDate
                  original={t.original_expression} normalizedStart={t.normalized_start} normalizedEnd={t.normalized_end}
                  ruleVersion={t.rule_version} status={t.status} uncertainty={t.uncertainty_note} confidence={t.confidence}
                  calendarSystem={t.calendar_system} evidence={t.evidence}
                />
                <div className="meta-line" style={{ marginTop: 4 }}>
                  {t.reign_title ? `年号 ${t.reign_title}${t.reign_year ?? ""}年 · ` : ""}换算规则 {t.conversion_rule_id ?? "—"}
                </div>
              </div>
            ))}
          </Block>

          <Block title="地点 places" count={e.places.length}>
            <div className="card">
              {e.places.map((p) => (
                <div key={p.place_id} className="row" style={{ padding: "6px 0", borderBottom: "1px dotted var(--line)" }}>
                  <b>{p.label}</b>
                  {p.unresolved
                    ? <span><Chip value="PLACE_UNRESOLVED" tone="unknown" label="UNKNOWN" /><span className="small muted"> 未匹配坐标，不猜测</span></span>
                    : <Chip value="RESOLVED" tone="ok" />}
                  <span className="mono small muted">{p.place_id}</span>
                  <span className="spacer" />
                  {p.evidence && <Link className="btn sm" to={`/entities/${p.place_id}`}>实体页</Link>}
                </div>
              ))}
              {e.places.length === 0 && <Empty title="地点未记录" />}
            </div>
          </Block>

          <Block title="参与者 actors" count={e.actors.length}>
            <table className="t">
              <thead><tr><th>实体</th><th>角色</th><th className="num">置信</th></tr></thead>
              <tbody>{e.actors.map((a) => (
                <tr key={`${a.entity_id}:${a.role}`}>
                  <td><Link to={`/entities/${a.entity_id}`}>{a.label}</Link> <span className="mono small muted">{a.entity_id}</span></td>
                  <td><Chip value={a.role} tone="info" /></td>
                  <td className="num">{a.confidence.toFixed(2)}</td>
                </tr>
              ))}</tbody>
            </table>
          </Block>

          <Block title="主张 claims" count={e.claims.length}>
            <div className="card">
              {e.claims.map((c) => (
                <div key={c.claim_id} className="item">
                  <div className="item-main">
                    <div className="item-title"><Link to={`/claims/${c.claim_id}`}>{c.text}</Link></div>
                    <div className="item-meta"><Chip value={c.epistemic_status} /> <span className="mono">{c.claim_id}</span> · {c.locator_label}</div>
                  </div>
                </div>
              ))}
              {e.claims.length === 0 && <Empty title="无相关 claim" />}
            </div>
          </Block>

          <Block title="支持证据 supporting">
            <EvidenceList items={e.supporting_evidence} />
          </Block>

          <Block title="反证 contradicting" count={e.contradicting_evidence.length}>
            <div className="small muted">反证默认显示，不折叠、不平均进主叙述。</div>
            <EvidenceList items={e.contradicting_evidence} empty="当前没有记录的反对证据（这不等于没有反对证据存在）" />
          </Block>

          <Block title="冲突与异文" count={e.conflicts.length + e.variants.length}>
            <div className="row">
              {e.conflicts.map((c) => <Link key={c.conflict_id} className="btn sm" to={`/conflicts/${c.conflict_id}`}>冲突 {c.conflict_id} · {c.topic_key} <Chip value={c.status} /></Link>)}
            </div>
            {e.variants.map((v) => (
              <div key={v.variant_id} className="item" style={{ marginTop: 6 }}>
                <div className="item-main">
                  <div className="row"><Chip value={v.variant_type} /><b>{v.variant_text}</b></div>
                  <div className="item-meta mono">{v.locator_label}</div>
                </div>
              </div>
            ))}
            {e.conflicts.length === 0 && e.variants.length === 0 && <Empty title="无冲突/异文记录" />}
          </Block>
        </div>

        <div className="stack">
          <div className="card">
            <h3>未决问题 unresolved</h3>
            {e.unresolved_issues.length === 0 ? <Empty title="无未决问题记录" /> : e.unresolved_issues.map((u, i) => (
              <div key={i} className="notice warn small" style={{ marginTop: 6 }}>
                <Chip value={u.code} tone="warn" /> {u.message}
                <div style={{ marginTop: 4 }}><Missingness value={u.missingness} /></div>
              </div>
            ))}
          </div>

          <div className="card">
            <h3>缺口 → 采集</h3>
            <div className="small muted">对该事件发起缺口检索：同时寻找支持、反对与独立来源，而不是只找佐证。</div>
            <div style={{ marginTop: 6 }}><Link className="btn sm" to={`/acquisition?gap_object=event:${e.event.event_id}`}>发起 gap search →</Link></div>
          </div>

          <div className="card">
            <h3>生成来源</h3>
            <ProvenanceFoot p={e.event.provenance} />
          </div>
        </div>
      </div>
    </div>
  );
}
