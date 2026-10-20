/** 事件列表 */
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { useResource } from "../hooks";
import { Chip, Empty, ErrorState, Loading, MockFlag, OrigDate, PageHead } from "../ui";

export default function Events() {
  const st = useResource(() => api.listEvents(), []);
  const rows = st.data ?? [];
  return (
    <div>
      <MockFlag />
      <PageHead title="事件" sub="事件由史料主张聚合而成，状态可为 UNKNOWN / DISPUTED。时间一律「原文表达在前，推定区间在后」。" right={<Link className="btn" to="/timeline">时间线视图</Link>} />
      {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : rows.length === 0 ? (
        <Empty title="尚无事件" hint="运行叙事管线后系统会自动产生 EventCandidate。" />
      ) : (
        <div className="grid c2">
          {rows.map((e) => (
            <div key={e.event_id} className="card">
              <div className="row"><b><Link to={`/events/${e.event_id}`}>{e.label}</Link></b><Chip value={e.status} /><span className="spacer" /><span className="mono small muted">{e.event_id}</span></div>
              <OrigDate original={`${e.time_start ?? "时间未定"}${e.time_end ? ` → ${e.time_end}` : ""}`} status={e.status} normalizedStart={null} />
              <div className="row small muted" style={{ marginTop: 6 }}>
                <span>{e.event_type ?? "类型未定"}</span>
                <span className="spacer" />
                <Link className="btn sm" to={`/events/${e.event_id}`}>证据 →</Link>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
