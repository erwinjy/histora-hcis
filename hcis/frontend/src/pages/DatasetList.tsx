/**
 * 数据集 — 结构化史料（表格/档册）入口。
 * 用户只需放入材料；schema 推断、Observation 生成、未解析时间/地点/单位计数都由系统完成。
 */
import { Link } from "react-router-dom";
import { api } from "../api/client";
import { useResource } from "../hooks";
import { Empty, ErrorState, Loading, MockFlag, PageHead, PrivacyChip } from "../ui";

export default function DatasetList() {
  const list = useResource(() => api.listSources(), []);
  return (
    <div>
      <MockFlag />
      <PageHead
        title="数据集"
        sub="每个 SourceVersion 都可打开数据集视图：sheet 选择、原始表格、推断 schema、Observation 计数、未解析的时间/地点/单位。点击任一 Observation 可回到它所在的 sheet/row/cell。"
      />
      {list.error ? <ErrorState error={list.error} onRetry={list.reload} /> : list.loading ? <Loading /> : (list.data ?? []).length === 0 ? (
        <Empty title="尚无来源" hint="从首页拖入表格或档册材料。" />
      ) : (
        <div className="grid c2">
          {list.data!.map((s) => (
            <div key={s.source_id} className="card">
              <div className="row"><b>{s.canonical_title}</b><span className="spacer" /><PrivacyChip value={s.privacy_class} /></div>
              <div className="mono small muted">{s.source_id} · {s.source_type ?? "—"} · {s.version_count} 版本</div>
              <div className="row" style={{ marginTop: 8 }}>
                <Link className="btn sm" to={`/datasets/${s.latest_version_id ?? ""}`}>数据集视图 →</Link>
                <Link className="btn sm ghost" to={`/sources/${s.source_id}`}>来源详情</Link>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
