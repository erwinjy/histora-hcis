/**
 * 图谱 — 派生视图（spec 09 §Graph）。
 * 自绘 SVG，不依赖图表库：**每条边点击必须打开它的原始证据**，
 * 无法显示原文的图谱按规范视为失败。
 */
import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { useResource } from "../hooks";
import type { GraphEdge, GraphNode } from "../types";
import { Chip, Empty, ErrorState, EvidenceCard, Loading, MockFlag, PageHead } from "../ui";

const KIND_LABEL: Record<string, string> = { ENTITY: "实体", EVENT: "事件", PLACE: "地点", SOURCE: "来源" };

export default function Graph() {
  const [sp, setSp] = useSearchParams();
  const scope = sp.get("scope") ?? "event:EVT-001";
  const node = sp.get("node") ?? undefined;
  const [picked, setPicked] = useState<GraphEdge | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const st = useResource(() => api.graph(scope, node), [scope, node]);
  const g = st.data;

  const layout = useMemo(() => {
    if (!g) return { pos: new Map<string, { x: number; y: number }>(), w: 900, h: 460 };
    const w = 900, h = 460, cx = w / 2, cy = h / 2;
    const pos = new Map<string, { x: number; y: number }>();
    const nodes = g.nodes;
    if (node && nodes.some((n) => n.node_id === node)) {
      pos.set(node, { x: cx, y: cy });
      const others = nodes.filter((n) => n.node_id !== node);
      const R = 165;
      others.forEach((n, i) => {
        const a = (i / Math.max(others.length, 1)) * Math.PI * 2 - Math.PI / 2;
        pos.set(n.node_id, { x: cx + R * Math.cos(a) * 1.55, y: cy + R * Math.sin(a) });
      });
    } else {
      const R = 150;
      nodes.forEach((n, i) => {
        const a = (i / Math.max(nodes.length, 1)) * Math.PI * 2 - Math.PI / 2;
        pos.set(n.node_id, { x: cx + R * Math.cos(a) * 1.7, y: cy + R * Math.sin(a) });
      });
    }
    return { pos, w, h };
  }, [g, node]);

  const noEvidenceEdges = (g?.edges ?? []).filter((e) => e.evidence.length === 0);

  const select = (n: GraphNode) => {
    const s = new URLSearchParams(sp);
    s.set("scope", scope);
    s.set("node", n.node_id);
    setSp(s);
    setPicked(null);
  };

  return (
    <div>
      <MockFlag />
      <PageHead
        title="图谱"
        sub={<>派生视图：边由 Claim/Evidence 聚合生成，<b>不是原始记录</b>。点击任意边 → 右侧显示其原始证据并可一键进原文。</>}
        right={
          <div className="inputs">
            <Link className="btn sm" to="/graph">全视图</Link>
            <button className="btn sm" disabled={busy !== null} onClick={async () => { setBusy("rb"); setMsg(JSON.stringify(await api.rebuildGraph())); setBusy(null); st.reload(); }}>{busy === "rb" ? "重建中…" : "重建 rebuild"}</button>
            <button className="btn sm danger" disabled={busy !== null} onClick={async () => { setBusy("del"); const r = await api.clearGraph(); setMsg(JSON.stringify(r)); setBusy(null); st.reload(); }}>删除派生图</button>
          </div>
        }
      />

      <div className="card row" style={{ marginBottom: 12 }}>
        <b>scope：</b>
        {/* scope keys name a stored projection, not a filter: only GLOBAL is real here */}
        <button className={`btn sm${!scope || scope === "GLOBAL" ? " primary" : ""}`}
          onClick={() => { const x = new URLSearchParams(); x.delete("scope"); setSp(x); setPicked(null); }}>GLOBAL</button>
        {scope && scope !== "GLOBAL"
          ? <span className="chip mono warn">scope_key {scope}（由 URL 指定：僅已構建的投影有意義）</span>
          : <span className="small muted">節點下鑽請直接點圖中的節點</span>}
        {node && <span className="chip info">邻域中心 {node}<button className="btn sm ghost" onClick={() => { const x = new URLSearchParams(); x.set("scope", scope); setSp(x); setPicked(null); }}>返回</button></span>}
        <span className="spacer" />
        <span className="small muted mono">derived_at {g?.derived_at ?? "—"}{g?.rebuild_required ? " · STALE" : ""}</span>
      </div>

      {msg && <div className="notice ok small" style={{ marginBottom: 10 }}>{msg}</div>}
      {noEvidenceEdges.length > 0 && (
        <div className="notice bad" style={{ marginBottom: 10 }}>
          警告：{noEvidenceEdges.length} 条边缺少原始证据引用 —— 按规范这是图谱失败，应显示为缺陷而不是隐藏。
        </div>
      )}

      <div className="cols side">
        {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading && !g ? <Loading /> : !g ? <Empty title="无图数据" hint="图谱是派生视图；未构建不等于史料缺失。" /> : (
          <div className="graph-wrap">
            <svg viewBox={`0 0 ${layout.w} ${layout.h}`} role="img" aria-label="知识图谱">
              {g.edges.map((e) => {
                const a = layout.pos.get(e.from), b = layout.pos.get(e.to);
                if (!a || !b) return null;
                const mid = { x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 };
                const sel = picked?.edge_id === e.edge_id;
                const disputed = /DISPUTED|CONTRADICT/i.test(e.relation);
                return (
                  <g key={e.edge_id} className="gedge" onClick={() => setPicked(e)}>
                    <line x1={a.x} y1={a.y} x2={b.x} y2={b.y} className={disputed ? "disputed" : ""} strokeWidth={sel ? 3 : 1.4} stroke={sel ? "var(--accent)" : undefined} />
                    <rect x={mid.x - 46} y={mid.y - 9} width={92} height={16} rx={4} fill="#fffdf6" stroke={sel ? "var(--accent)" : "var(--line)"} />
                    <text x={mid.x} y={mid.y + 3} textAnchor="middle">{e.relation}</text>
                  </g>
                );
              })}
              {g.nodes.map((n) => {
                const p = layout.pos.get(n.node_id);
                if (!p) return null;
                return (
                  <g key={n.node_id} className="gnode" onClick={() => select(n)}>
                    <circle cx={p.x} cy={p.y} r={n.kind === "EVENT" ? 20 : 14} className={n.kind === "EVENT" ? "event" : n.kind === "SOURCE" ? "source" : ""} />
                    <text x={p.x} y={p.y + 30} textAnchor="middle">{n.label}</text>
                    <text x={p.x} y={p.y + 3} textAnchor="middle" style={{ fontSize: 9, fill: "var(--ink-3)" }}>{KIND_LABEL[n.kind]?.[0]}</text>
                  </g>
                );
              })}
            </svg>
            <div className="small muted" style={{ padding: "6px 10px" }}>
              {g.nodes.length} 节点 / {g.edges.length} 边。点节点 = 邻域下钻；点边 = 原始证据。
            </div>
          </div>
        )}

        <div className="stack">
          <div className="card">
            <h3>{picked ? `边的证据 · ${picked.relation}` : "点击一条边"}</h3>
            {!picked ? <Empty title="未选择边" hint="规范要求：每条 edge 必须可查证据。选边后此处显示原始句子与位置。" /> : (
              <div>
                <div className="row">
                  <span className="mono small">{picked.from} → {picked.to}</span>
                  <Chip value="DERIVED" tone="warn" />
                  <span className="chip mono muted">conf {picked.confidence.toFixed(2)}</span>
                </div>
                {picked.evidence.length === 0 ? <div className="notice bad small" style={{ marginTop: 8 }}>此边无证据引用（缺陷，请重算或删除该派生视图）。</div> : picked.evidence.map((e) => (
                  <div key={e.evidence_id} style={{ marginTop: 8 }}><EvidenceCard ev={e} /></div>
                ))}
                <div className="row" style={{ marginTop: 8 }}>
                  <Link className="btn sm" to="/claims">Claims 列表 →</Link>
                  <button className="btn sm ghost" onClick={() => setPicked(null)}>关闭</button>
                </div>
              </div>
            )}
          </div>

          <div className="card">
            <h3>图谱是派生的</h3>
            <div className="small">重建/删除只影响派生层；原始 Source、SourceVersion、Claim 记录不被触碰。删除后 raw_preserved=true。</div>
            <div style={{ marginTop: 6 }}><Link className="btn sm ghost" to="/audit?object_ref=derived:graph">重建审计 →</Link></div>
          </div>

          {node && (
            <div className="card">
              <h3>节点对象</h3>
              <div className="row">
                {/^(ENT|EVT|SRC)/.test(node) && (
                  <>
                    {node.startsWith("ENT") && <Link className="btn sm" to={`/entities/${node}`}>实体页 →</Link>}
                    {node.startsWith("EVT") && <Link className="btn sm" to={`/events/${node}`}>事件页 →</Link>}
                    {node.startsWith("SRC") && <Link className="btn sm" to={`/sources/${node}`}>来源页 →</Link>}
                  </>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
