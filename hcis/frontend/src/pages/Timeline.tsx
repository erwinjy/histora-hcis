/**
 * 时间线 — 原始时间表达在前，归一化区间在后；UNKNOWN / DISPUTED 原样渲染。
 */
import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { useResource } from "../hooks";
import { Chip, Empty, ErrorState, EvidenceInline, Loading, MockFlag, OrigDate, PageHead } from "../ui";

export default function Timeline() {
  const [sp, setSp] = useSearchParams();
  const [from, setFrom] = useState(sp.get("from") ?? "");
  const [to, setTo] = useState(sp.get("to") ?? "");
  const [place, setPlace] = useState(sp.get("place") ?? "");
  const [kind, setKind] = useState("all");

  const st = useResource(() => api.timeline(sp.get("from") ?? undefined, sp.get("to") ?? undefined, sp.get("place") ?? undefined), [sp.toString()]);
  const rows = (st.data ?? []).filter((t) => kind === "all" || t.kind === kind);

  const apply = () => {
    const n = new URLSearchParams();
    if (from.trim()) n.set("from", from.trim());
    if (to.trim()) n.set("to", to.trim());
    if (place.trim()) n.set("place", place.trim());
    setSp(n);
  };

  return (
    <div>
      <MockFlag />
      <PageHead
        title="时间线"
        sub="每条时间都保留原文表达（如 崇祯二年十一月己巳），归一化区间作为第二顺位的推定值，并显示规则版本与不确定范围。"
        right={<Link className="btn sm" to="/graph">图谱视图</Link>}
      />

      <div className="card row" style={{ marginBottom: 12 }}>
        <label className="field"><span>起（ISO）</span><input type="text" className="mono" value={from} onChange={(e) => setFrom(e.target.value)} placeholder="1628-01-01" /></label>
        <label className="field"><span>止（ISO）</span><input type="text" className="mono" value={to} onChange={(e) => setTo(e.target.value)} placeholder="1644-12-31" /></label>
        <label className="field"><span>地点</span><input type="text" value={place} onChange={(e) => setPlace(e.target.value)} placeholder="京师" /></label>
        <button className="btn" onClick={apply}>筛选</button>
        <button className="btn ghost" onClick={() => { setFrom(""); setTo(""); setPlace(""); setSp(new URLSearchParams()); }}>清除</button>
        <span className="spacer" />
        {["all", "EVENT", "CLAIM", "OBSERVATION"].map((k) => <button key={k} className={`btn sm${kind === k ? " primary" : ""}`} onClick={() => setKind(k)}>{k}</button>)}
      </div>

      {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : rows.length === 0 ? (
        <Empty title="此筛选下无条目" hint="空结果不等于事件未发生（missingness 保留）。" />
      ) : (
        <div className="tl">
          {rows.map((t) => (
            <div key={t.item_id} className={`tl-item${t.time_status === "UNKNOWN" ? " unknown" : t.time_status === "DISPUTED" ? " disputed" : ""}`}>
              <div className="row" style={{ marginBottom: 4 }}>
                <Chip value={t.kind} tone="info" />
                <b>
                  {t.kind === "EVENT" ? <Link to={`/events/${t.ref_id}`}>{t.label}</Link>
                    : t.kind === "CLAIM" ? <Link to={`/claims/${t.ref_id}`}>{t.label}</Link>
                      : <Link to={`/datasets/${t.version_id ?? ""}?obs=${t.ref_id}`}>{t.label}</Link>}
                </b>
                {t.place && <span className="chip muted">{t.place}</span>}
                <Chip value={t.time_status} />
                <span className="spacer" />
                {t.evidence ? <EvidenceInline ev={t.evidence} /> : <span className="small muted">無定位證據</span>}
              </div>
              <OrigDate
                original={t.original_time}
                normalizedStart={t.normalized_start} normalizedEnd={t.normalized_end}
                ruleVersion={t.rule_version} status={t.time_status}
                uncertainty={t.time_status === "UNKNOWN" ? "归一化未完成：无朔闰表匹配或原文缺项。系统不猜测日期。" : "干支/朔闰推定，存在 ±1 日级别的不确定性。"}
                evidence={t.evidence}
              />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
