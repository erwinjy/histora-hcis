/**
 * 设置 — Storage（工作区）/ Models（Model Control Center）/ 通用与隐私 / 关于。
 * Settings → Storage 必须显示 workspace_id、DB path/size、Vault、Derived、
 * Cache、free space、verify/backup/move（spec 09）。
 */
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, API_BASE, IS_MOCK, MOCK_STORAGE } from "../api/client";
import type { StorageStatus } from "../types";
import { useResource } from "../hooks";
import { Chip, ErrorState, JsonPre, Loading, MockFlag, PageHead, PrivacyChip } from "../ui";
import { StoragePanel } from "./Workspace";
import Models from "./Models";

const TABS = ["存储 Storage", "模型 Models", "通用 General", "关于 About"];

export default function Settings({ storage }: { storage: StorageStatus }) {
  const [tab, setTab] = useState(TABS[0]);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const health = useResource(() => api.health(), []);

  return (
    <div>
      <MockFlag />
      <PageHead title="设置" sub="本地优先：数据留在你选的目录；模型、隐私与采集策略在此集中控制。" />
      <div className="tabs">
        {TABS.map((t) => <button key={t} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>{t}</button>)}
      </div>

      {tab === "存储 Storage" && <StoragePanel storage={storage} onChange={() => window.location.reload()} />}
      {tab === "模型 Models" && <Models embedded />}
      {tab === "通用 General" && (
        <div className="grid c2">
          <div className="card stack">
            <h3>默认隐私策略</h3>
            <div className="small muted">新导入材料的默认 privacy class；LOCAL_ONLY 会硬禁止任何云端模型。</div>
            <div className="row">
              {["LOCAL_ONLY", "LOCAL_PREFERRED", "CLOUD_ALLOWED"].map((p) => (
                <button key={p} className="btn sm" onClick={async () => { setBusy(true); await api.setPrivacy("SRC-005", p); setBusy(false); setMsg(`默认策略示例已应用到 SRC-005 → ${p}`); }}>{p}</button>
              ))}
              <PrivacyChip value="LOCAL_ONLY" />
            </div>
            {msg && <div className="notice ok small">{msg}</div>}
            {busy && <div className="small muted">应用中…</div>}
          </div>

          <div className="card stack">
            <h3>后端连接</h3>
            <div className="kv">
              <span className="k">mode</span><span className="v">{IS_MOCK ? <Chip value="MOCK FIXTURES" tone="unknown" label="MOCK FIXTURES（非真实数据）" /> : <Chip value="LIVE" tone="ok" />}</span>
              <span className="k">API base</span><span className="v mono">{API_BASE || "same-origin（Vite 代理 → http://127.0.0.1:8765）"}</span>
              <span className="k">mock storage</span><span className="v mono">{IS_MOCK ? MOCK_STORAGE : "—"}</span>
              <span className="k">health</span><span className="v mono">{health.loading ? "…" : health.data ? `${health.data.status} · app ${health.data.app_version} · schema ${health.data.schema_version}` : "—"}</span>
            </div>
            {health.error && <ErrorState error={health.error} onRetry={health.reload} />}
            <div className="small muted">切换模式：<span className="mono">VITE_HCIS_MOCK=1 npm run dev</span>（fixture）/ <span className="mono">npm run dev</span>（真实后端）。</div>
            <button className="btn sm" onClick={health.reload}>重新检查健康</button>
          </div>

          <div className="card stack">
            <h3>模型健康检查</h3>
            <div className="small muted">对全部 provider 做可达性 / 认证 / 结构化输出探测（不会发送史料内容）。</div>
            <button className="btn sm" onClick={async () => { setBusy(true); setMsg(JSON.stringify(await api.healthcheckModels())); setBusy(false); }}>运行 healthcheck</button>
            {busy && <Loading />}
            {msg && <JsonPre value={safeParse(msg)} />}
          </div>

          <div className="card stack">
            <h3>危险动作</h3>
            <div className="small muted">只删派生层：图谱、索引、覆盖格可重建；原始 Source / SourceVersion / Claim 文本不受影响。</div>
            <button className="btn danger sm" onClick={async () => setMsg(JSON.stringify(await api.clearGraph()))}>删除派生图谱</button>
            {msg && <div className="notice small mono">{msg}</div>}
          </div>
        </div>
      )}
      {tab === "关于 About" && (
        <div className="grid c2">
          <div className="card">
            <h3>HCIS RC0</h3>
            <div className="small">本地优先的历史资料炼化应用。设计律：<b>Evidence First</b> —— 任何核心对象 1–2 次点击内回到原始证据；原文永远先于任何归一化/派生估计显示。</div>
            <div className="kv" style={{ marginTop: 8 }}>
              <span className="k">app version</span><span className="v mono">{health.data?.app_version ?? "—"}</span>
              <span className="k">schema version</span><span className="v mono">{health.data?.schema_version ?? "—"}</span>
              <span className="k">frontend</span><span className="v mono">vite 5.4.11 / react 18.3.1 / react-router 6.26.2</span>
            </div>
          </div>
          <div className="card">
            <h3>参考窗口</h3>
            <div className="small">Late Ming 1572–1644（core 1627–1644）仅作为首个测试窗口，不硬编码进核心模型。</div>
            <div style={{ marginTop: 6 }}><Link className="btn sm ghost" to="/research?tab=来源缺口">查看当前缺口 →</Link></div>
          </div>
        </div>
      )}
    </div>
  );
}

function safeParse(s: string) { try { return JSON.parse(s); } catch { return { raw: s }; } }
