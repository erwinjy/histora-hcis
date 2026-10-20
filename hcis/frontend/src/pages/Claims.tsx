/** Claims & Evidence — 列表 */
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { useResource } from "../hooks";
import { Chip, Empty, ErrorState, Loading, MockFlag, PageHead } from "../ui";

const STATUSES = ["ASSERTED", "REPORTED", "RUMORED", "INFERRED", "DENIED", "UNCERTAIN"];

export default function Claims() {
  const [f, setF] = useState("all");
  const st = useResource(() => api.listClaims(), []);
  const rows = (st.data ?? []).filter((c) => f === "all" || c.epistemic_status === f);

  return (
    <div>
      <MockFlag />
      <PageHead
        title="Claims & Evidence"
        sub="Claim 是来源的主张，不是事实。FactCandidate 才是系统对「是否成立」的当前评估——两者页面严格分开。"
        right={<Link className="btn" to="/conflicts">冲突与异文 →</Link>}
      />
      <div className="card row" style={{ marginBottom: 12 }}>
        <b>认知状态：</b>
        <button className={`btn sm${f === "all" ? " primary" : ""}`} onClick={() => setF("all")}>全部</button>
        {STATUSES.map((s) => <button key={s} className={`btn sm${f === s ? " primary" : ""}`} onClick={() => setF(s)}>{s}</button>)}
      </div>
      {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : rows.length === 0 ? (
        <Empty title="无 Claim" hint="未抽取到主张 ≠ 主张不存在。" />
      ) : (
        <table className="t">
          <thead><tr><th>主张</th><th>认知状态</th><th>确切来源</th><th>确切位置</th><th className="num">置信</th><th></th></tr></thead>
          <tbody>
            {rows.map((c) => (
              <tr key={c.claim_id}>
                <td><Link to={`/claims/${c.claim_id}`}>{c.text}</Link><div className="mono small muted">{c.claim_id}</div></td>
                <td><Chip value={c.epistemic_status} /></td>
                <td>{c.source_title}</td>
                <td className="mono small">{c.locator_label}</td>
                <td className="num">{c.confidence.toFixed(2)}</td>
                <td><Link className="btn sm" to={`/claims/${c.claim_id}`}>原文 →</Link></td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
