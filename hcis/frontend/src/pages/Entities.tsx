/**
 * 人物与实体 — 列表。每行同时显示 raw 与 independent 两个计数，
 * 避免「有几本书支持」这一单一指标误导（spec 06 §3）。
 */
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { useResource } from "../hooks";
import { Chip, Empty, ErrorState, Loading, MockFlag, PageHead } from "../ui";

const TYPES = ["PERSON", "PLACE", "ORGANIZATION", "INSTITUTION", "TECHNOLOGY", "CONCEPT"];

export default function Entities() {
  const [params] = useSearchParams();
  const type = params.get("type") ?? undefined;
  const query = params.get("q") ?? undefined;
  const st = useResource(() => api.listEntities(query, type), [type, query]);
  const rows = st.data ?? [];
  return (
    <div>
      <MockFlag />
      <PageHead
        title="人物与实体"
        sub="实体由系统自动识别与消解；未解析候选保持未解析。任何实体页都能在一到两次点击内回到原始史料句子。"
        right={<Link className="btn" to="/graph?scope=era:1627-1644">图谱视图</Link>}
      />
      <div className="card row" style={{ marginBottom: 12 }}>
        <b>类型：</b>
        {TYPES.map((t) => <Link key={t} className={`btn sm ghost${t === type ? " primary" : ""}`}
                                to={`/entities?type=${t}`}>{t}</Link>)}
        {type && <Link className="btn sm ghost" to="/entities">清除筛选</Link>}
        <span className="spacer" />
        <span className="small muted">raw = 提及它的来源数；independent = 血缘聚类后的独立簇数。</span>
      </div>
      {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : rows.length === 0 ? (
        <Empty title={type ? `没有类型为 ${type} 的实体` : "尚无实体"}
               hint="运行处理任务后系统会自动建立实体候选；这一行是后端真实返回，不是占位。" />
      ) : (
        <table className="t">
          <thead><tr><th>canonical</th><th>类型</th><th>状态</th><th className="num">raw</th><th className="num">independent</th><th className="num">mentions</th><th className="num">claims</th><th></th></tr></thead>
          <tbody>
            {rows.map((e) => (
              <tr key={e.entity_id}>
                <td>
                  <Link to={`/entities/${e.entity_id}`}><b>{e.canonical_label}</b></Link>
                  <div className="mono small muted">{e.entity_id}</div>
                </td>
                <td><Chip value={e.entity_type} tone="info" /></td>
                <td><Chip value={e.status} /></td>
                <td className="num">{e.source_count_raw}</td>
                <td className="num"><b style={{ color: "var(--accent)" }}>{e.source_count_independent}</b></td>
                <td className="num">{e.mentions}</td>
                <td className="num">{e.claims}</td>
                <td><Link className="btn sm" to={`/entities/${e.entity_id}`}>证据 →</Link></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
