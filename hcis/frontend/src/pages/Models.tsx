/**
 * Model Control Center (spec 20 §15).
 * Providers / Local Models(Ollama 自动发现) / API Models(发现+手工) / Routing /
 * Usage / Budget & Privacy. 密钥只显示状态，永不回显值。
 */
import { useState } from "react";
import { api } from "../api/client";
import { useResource } from "../hooks";
import type { ModelProfile, Provider, RoutingPreview, RoutingRow } from "../types";
import { ActionForm, Chip, Empty, ErrorState, JsonPre, Loading, MockFlag, PageHead, PrivacyChip } from "../ui";

const TABS = ["Providers", "Local Models", "API Models", "Routing", "Usage", "Budget / Privacy", "Benchmark"];

export default function Models({ embedded = false }: { embedded?: boolean }) {
  const [tab, setTab] = useState(TABS[0]);
  return (
    <div>
      {!embedded && <MockFlag />}
      {!embedded && <PageHead title="Model Control Center" sub="模型即插即用与硬隐私限制：LOCAL_ONLY 材料没有本地合格模型时返回 BLOCKED_PRIVACY_POLICY，绝不静默走云端。" />}
      <div className="tabs">
        {TABS.map((t) => <button key={t} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>{t}</button>)}
      </div>
      {tab === "Providers" && <ProvidersTab />}
      {tab === "Local Models" && <LocalTab />}
      {tab === "API Models" && <ApiTab />}
      {tab === "Routing" && <RoutingTab />}
      {tab === "Usage" && <UsageTab />}
      {tab === "Budget / Privacy" && <BudgetTab />}
      {tab === "Benchmark" && <BenchmarkTab />}
    </div>
  );
}

function ProvidersTab() {
  const st = useResource(() => api.providers(), []);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState<string | null>(null);
  const [add, setAdd] = useState({ name: "", provider_type: "OLLAMA", base_url: "", locality: "LOCAL" });
  const [secretDraft, setSecretDraft] = useState<Record<string, string>>({});

  const test = async (p: Provider) => {
    setBusy(p.provider_id); setMsg(null);
    try { setMsg(JSON.stringify(await api.testProvider(p.provider_id))); }
    catch (e) { setMsg((e as Error).message); }
    finally { setBusy(null); }
  };

  return (
    <div className="stack">
      {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : (
        <table className="t">
          <thead><tr><th>Provider</th><th>类型 / locality</th><th>base_url</th><th>Secret 状态</th><th>健康</th><th className="num">延迟</th><th className="num">模型</th><th>动作</th></tr></thead>
          <tbody>{(st.data ?? []).map((p) => (
            <tr key={p.provider_id}>
              <td><b>{p.name}</b><div className="mono small muted">{p.provider_id}</div></td>
              <td>{p.provider_type} <Chip value={p.locality} tone={p.locality === "LOCAL" ? "ok" : "warn"} /></td>
              <td className="mono small trunc" style={{ maxWidth: 200 }}>{p.base_url ?? "—"}</td>
              <td>
                {p.secret_status.configured
                  ? <span className="chip ok">已配置 · {p.secret_status.source}</span>
                  : p.secret_status.source === "ENV"
                    ? <span className="chip muted">ENV · 无需存储</span>
                    : <span className="chip loud bad">MISSING</span>}
                {p.secret_status.hint && <div className="mono small muted">{p.secret_status.hint}</div>}
                <div className="small muted">密钥值永不在此显示或回传。</div>
              </td>
              <td><Chip value={p.health} /></td>
              <td className="num">{p.latency_ms ?? "—"}</td>
              <td className="num">{p.model_count}</td>
              <td className="stack" style={{ gap: 4 }}>
                <span className="row">
                  <button className="btn sm" disabled={busy === p.provider_id} onClick={() => test(p)}>{busy === p.provider_id ? "…" : "Test"}</button>
                  <button className="btn sm ghost" onClick={async () => { const r = await api.patchProvider(p.provider_id, { enabled: !p.enabled }); setMsg(JSON.stringify(r)); st.reload(); }}>{p.enabled ? "禁用" : "启用"}</button>
                  <button className="btn sm ghost" onClick={() => setBusy(`edit:${p.provider_id}`)}>编辑</button>
                  <button className="btn sm danger" onClick={async () => { await api.deleteProvider(p.provider_id); st.reload(); }}>删除</button>
                </span>
                {busy === `edit:${p.provider_id}` && (
                  <span className="row">
                    <input className="mono" style={{ width: 150 }} placeholder="新 base_url" value={secretDraft[`url:${p.provider_id}`] ?? ""} onChange={(e) => setSecretDraft((d) => ({ ...d, [`url:${p.provider_id}`]: e.target.value }))} />
                    <button className="btn sm" onClick={async () => { await api.patchProvider(p.provider_id, { base_url: secretDraft[`url:${p.provider_id}`] }); setBusy(null); st.reload(); }}>保存</button>
                    <button className="btn sm ghost" onClick={() => setBusy(null)}>取消</button>
                  </span>
                )}
              </td>
            </tr>
          ))}</tbody>
        </table>
      )}

      {msg && <div className="notice small mono" style={{ maxHeight: 160, overflow: "auto" }}>{msg}</div>}

      <div className="grid c2">
        <div className="card stack">
          <h3>Add Provider</h3>
          <label className="field"><span>名称</span><input value={add.name} onChange={(e) => setAdd({ ...add, name: e.target.value })} placeholder="本地 Ollama" /></label>
          <label className="field"><span>类型</span>
            <select value={add.provider_type} onChange={(e) => setAdd({ ...add, provider_type: e.target.value })}>
              {["OLLAMA", "LOCAL_HTTP", "OPENAI_COMPATIBLE", "ANTHROPIC", "CUSTOM"].map((t) => <option key={t}>{t}</option>)}
            </select>
          </label>
          <label className="field"><span>base_url</span><input className="mono" value={add.base_url} onChange={(e) => setAdd({ ...add, base_url: e.target.value })} placeholder="http://127.0.0.1:11434" /></label>
          <label className="field"><span>locality</span>
            <select value={add.locality} onChange={(e) => setAdd({ ...add, locality: e.target.value })}><option>LOCAL</option><option>CLOUD</option></select>
          </label>
          <button className="btn primary sm" disabled={!add.name} onClick={async () => {
            const draft = secretDraft[`secret:${add.name}`] ?? "";
            await api.createProvider({ ...add, ...(draft ? { api_key: draft } : {}) });
            setAdd({ ...add, name: "", base_url: "" }); st.reload();
          }}>创建</button>
          <label className="field"><span>api_key（可选；只写进后端密钥库，不进 DB 列、不回显、不写日志）</span>
            <input type="password" value={secretDraft[`secret:${add.name}`] ?? ""} onChange={(e) => setSecretDraft((d) => ({ ...d, [`secret:${add.name}`]: e.target.value }))} placeholder="••••••••" /></label>
        </div>

        <div className="card stack">
          <h3>Secret 状态（只读）</h3>
          <SecretStatus onSaved={setMsg} />
        </div>
      </div>
    </div>
  );
}

function SecretStatus({ onSaved }: { onSaved?: (message: string) => void }) {
  const st = useResource(() => api.secretStatus(), []);
  if (st.loading) return <Loading />;
  if (st.error) return <ErrorState error={st.error} onRetry={st.reload} />;
  const s = st.data;
  if (!s) return <Empty title="后端未返回 secret 状态" />;
  return (
    <div className="stack">
      <div className="kv">
        <span className="k">store</span><span className="v mono">{String(s.backend)}{s.scheme ? ` · ${s.scheme}` : ""}</span>
        <span className="k">persistence</span>
        <span className="v">{s.persistent ? <Chip value="PERSISTENT" tone="ok" /> : <Chip value="PROCESS_LOCAL" tone="warn" />}</span>
        <span className="k">configured</span><span className="v">{String(s.providers_with_secrets)}</span>
      </div>
      <div className="small muted">{String(s.note ?? "")}</div>
      <table className="t">
        <thead><tr><th>provider</th><th>scheme</th><th>ref（地址，非密钥值）</th></tr></thead>
        <tbody>{(s.refs ?? []).map((r, i) => (
          <tr key={i}>
            <td className="mono">{String(r.provider_id)}</td>
            <td className="mono">{String(r.scheme ?? "—")}</td>
            <td className="mono small">{String(r.ref ?? "—")}</td>
          </tr>
        ))}</tbody>
      </table>
      {(s.refs ?? []).length === 0 && <Empty title="尚无 provider 配置密钥" />}
      <h4 style={{ marginTop: 8 }}>为已有 provider 更新密钥</h4>
      <ActionForm
        title={`PUT /api/models/providers/{{provider_id}}/secret → ${String(s.backend)}`}
        fields={[
          { name: "provider_id", label: "provider_id", placeholder: "PRV-OPENAI" },
          { name: "api_key", label: "api_key（password 输入，提交后不回显）", type: "password" },
        ]}
        submitLabel={s.persistent ? "写入密钥库" : "写入（进程内，重启即失效）"}
        note={<span>密钥只进上表所示的 store，DB 里只留 ref；本页面任何位置都不渲染密钥值。</span>}
        onSubmit={async (v) => {
          const r = await api.putSecret(v.provider_id ?? "", v.api_key ?? "");
          const written = String((r as { secret_ref?: string }).secret_ref ?? "");
          onSaved?.(`密钥已写入（${written || "ref 未返回"}），值不回显。`);
          st.reload();
          return { note: "密钥已写入（值不回显）。" };
        }}
      />
    </div>
  );
}

function LocalTab() {
  const profiles = useResource(() => api.modelProfiles(), []);
  const [disc, setDisc] = useState<Record<string, unknown> | null>(null);
  const [busy, setBusy] = useState(false);
  const localProviders = ["PRV-OLLAMA", "PRV-LLAMACPP"];
  const rows = (profiles.data ?? []).filter((m) => localProviders.includes(m.provider_id));

  return (
    <div className="stack">
      <div className="card row">
        <b>本地模型（Ollama 自动发现）</b>
        <span className="spacer" />
        <button className="btn sm primary" disabled={busy} onClick={async () => { setBusy(true); setDisc(await api.discoverProvider("PRV-OLLAMA")); setBusy(false); }}>{busy ? "发现中…" : "重新发现 Ollama 模型"}</button>
      </div>
      {disc && (
        <div className="card stack">
          <h4>发现结果 → 注册为 ModelProfile</h4>
          <JsonPre value={disc} />
          {((disc as { models?: { model_id: string }[] }).models ?? []).map((m) => (
            <div key={m.model_id} className="row">
              <span className="mono" style={{ flex: 1 }}>{m.model_id}</span>
              <button className="btn sm" onClick={async () => { await api.createModelProfile({ provider_id: String((disc as { provider_id: string }).provider_id), model_id: m.model_id, discovered: true }); profiles.reload(); }}>注册/更新</button>
            </div>
          ))}
        </div>
      )}
      <div className="card">
        <h4>已登记的本地 profile</h4>
        {profiles.error ? <ErrorState error={profiles.error} /> : profiles.loading ? <Loading /> : rows.length === 0 ? <Empty title="未发现本地模型" hint="Ollama 未运行或无模型；系统不会静默改用云端。" /> : (
          <table className="t">
            <thead><tr><th>model_id</th><th>provider</th><th>能力</th><th>状态</th><th className="num">ctx</th><th>来源</th><th></th></tr></thead>
            <tbody>{rows.map((m) => <ProfileRow key={m.model_profile_id} m={m} onDelete={() => profiles.reload()} />)}</tbody>
          </table>
        )}
      </div>
      <div className="notice small">能力门：Vision 任务需 supports_vision；JSON Schema 抽取需 supports_json_schema；Embedding 需 supports_embeddings。能力不匹配不得「先调用再猜」。capability_source 记录为 built-in / user override / capability probe。</div>
    </div>
  );
}

function ProfileRow({ m, onDelete }: { m: ModelProfile; onDelete: () => void }) {
  return (
    <tr>
      <td className="mono"><b>{m.model_id}</b><div className="small muted">{m.model_profile_id}</div></td>
      <td className="mono small">{m.provider_id}</td>
      <td>{m.capabilities.map((c) => <span key={c} className="chip info" style={{ marginRight: 3 }}>{c}</span>)}</td>
      <td><Chip value={m.status} /></td>
      <td className="num">{m.context_length ?? "—"}</td>
      <td>{m.discovered ? <span className="chip ok">自动发现</span> : <span className="chip warn">手工登记</span>}</td>
      <td>
        <span className="row">
          <button className="btn sm ghost" onClick={async () => { await api.patchModelProfile(m.model_profile_id, { status: m.status === "READY" ? "DEGRADED" : "READY" }); onDelete(); }}>切换状态</button>
          <button className="btn sm danger" onClick={async () => { await api.deleteModelProfile(m.model_profile_id); onDelete(); }}>删除</button>
        </span>
      </td>
    </tr>
  );
}

function ApiTab() {
  const profiles = useResource(() => api.modelProfiles(), []);
  const providers = useResource(() => api.providers(), []);
  const cloudIds = (providers.data ?? []).filter((p) => p.locality === "CLOUD").map((p) => p.provider_id);
  const rows = (profiles.data ?? []).filter((m) => cloudIds.includes(m.provider_id));
  const [manual, setManual] = useState({ provider_id: cloudIds[0] ?? "", model_id: "" });

  return (
    <div className="stack">
      <div className="card">
        <h4>API 模型（provider 列表 + 手工 model id）</h4>
        {profiles.loading ? <Loading /> : profiles.error ? <ErrorState error={profiles.error} /> : rows.length === 0 ? <Empty title="无 API 模型" /> : (
          <table className="t">
            <thead><tr><th>model_id</th><th>provider</th><th>能力</th><th>状态</th><th className="num">$/1k in</th><th className="num">$/1k out</th><th>来源</th><th></th></tr></thead>
            <tbody>{rows.map((m) => (
              <tr key={m.model_profile_id}>
                <td className="mono"><b>{m.model_id}</b></td>
                <td className="mono small">{m.provider_id}</td>
                <td>{m.capabilities.map((c) => <span key={c} className="chip info">{c}</span>)}</td>
                <td><Chip value={m.status} /></td>
                <td className="num">{m.cost_per_1k_input ?? "—"}</td>
                <td className="num">{m.cost_per_1k_output ?? "—"}</td>
                <td>{m.discovered ? <span className="chip ok">自动发现</span> : <span className="chip warn">手工登记</span>}</td>
                <td>
                  <span className="row">
                    <button className="btn sm ghost" onClick={async () => { await api.patchModelProfile(m.model_profile_id, { status: m.status === "READY" ? "DEGRADED" : "READY" }); profiles.reload(); }}>切换状态</button>
                    <button className="btn sm danger" onClick={async () => { await api.deleteModelProfile(m.model_profile_id); profiles.reload(); }}>删除</button>
                  </span>
                </td>
              </tr>
            ))}</tbody>
          </table>
        )}
      </div>
      <div className="card stack">
        <h4>手工登记 model id（provider 不支持发现时）</h4>
        <div className="row">
          <select value={manual.provider_id} onChange={(e) => setManual({ ...manual, provider_id: e.target.value })}>
            <option value="">provider…</option>
            {(providers.data ?? []).map((p) => <option key={p.provider_id} value={p.provider_id}>{p.name}</option>)}
          </select>
          <input className="mono" placeholder="model id，例如 gpt-4o-2024-08-06" value={manual.model_id} onChange={(e) => setManual({ ...manual, model_id: e.target.value })} />
          <button className="btn sm primary" disabled={!manual.provider_id || !manual.model_id} onClick={async () => {
            await api.createModelProfile({ provider_id: manual.provider_id, model_id: manual.model_id, discovered: false, capabilities: ["TEXT"] });
            setManual({ ...manual, model_id: "" }); profiles.reload();
          }}>添加</button>
        </div>
        <div className="small muted">手工模型必须显式声明能力（capability_source=user override），否则能力门会拒绝调用。</div>
      </div>
    </div>
  );
}

function RoutingTab() {
  const st = useResource(() => api.routing(), []);
  const rows = st.data ?? [];
  const [edit, setEdit] = useState<RoutingRow | null>(null);
  const [preview, setPreview] = useState<RoutingPreview | null>(null);
  const [task, setTask] = useState("CLAIM_EXTRACTION");
  const [privacy, setPrivacy] = useState("LOCAL_ONLY");
  const [msg, setMsg] = useState<string | null>(null);

  return (
    <div className="cols side">
      <div className="stack">
        <div className="card scroll-x">
          <h4>Routing table — Task Class | Mode | Primary | Fallback | Privacy | Notes</h4>
          {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : (
            <table className="t">
              <thead><tr><th>Task Class</th><th>Mode</th><th>Primary</th><th>Fallback</th><th>Privacy</th><th>Notes</th><th></th></tr></thead>
              <tbody>{rows.map((r) => (
                <tr key={r.task_class}>
                  <td className="mono"><b>{r.task_class}</b></td>
                  <td><Chip value={r.mode} tone={r.mode === "AUTO" ? "info" : r.mode === "FIXED" ? "muted" : "warn"} /></td>
                  <td className="mono small">{r.primary ?? "—"}</td>
                  <td className="mono small">{r.fallback.join(" → ") || "—"}</td>
                  <td><Chip value={r.privacy} tone={r.privacy === "LOCAL_ONLY" ? "unknown" : "muted"} /></td>
                  <td className="small">{r.notes ?? "—"}</td>
                  <td><button className="btn sm ghost" onClick={() => setEdit(r)}>编辑</button></td>
                </tr>
              ))}</tbody>
            </table>
          )}
        </div>

        {edit && (
          <div className="card stack">
            <h4>编辑 {edit.task_class}</h4>
            <ActionForm
              title="PUT /api/models/routing"
              fields={[
                { name: "mode", label: "Mode", type: "select", options: ["FIXED", "PREFERRED_WITH_FALLBACK", "AUTO"] },
                { name: "primary", label: "Primary model profile", placeholder: edit.primary ?? "MP-1" },
                { name: "fallback", label: "Fallback 链（逗号分隔）", placeholder: edit.fallback.join(",") },
                { name: "privacy", label: "Privacy", type: "select", options: ["SOURCE_POLICY", "LOCAL_ONLY", "LOCAL_PREFERRED", "CLOUD_ALLOWED"] },
                { name: "notes", label: "Notes", type: "textarea", placeholder: edit.notes ?? "" },
              ]}
              submitLabel="保存路由"
              onSubmit={async (v) => {
                const body = { task_class: edit.task_class, mode: v.mode, primary: v.primary, fallback: (v.fallback ?? "").split(/[,，]/).map((s) => s.trim()).filter(Boolean), privacy: v.privacy, notes: v.notes };
                const r = await api.putRouting(body);
                setMsg(JSON.stringify(r)); setEdit(null); st.reload();
              }}
              note={<span>Mode 语义：FIXED 固定；PREFERRED_WITH_FALLBACK 失败后按链；AUTO 依 capability/privacy/复杂度/benchmark/latency/cost/失败率选择。escalation 每次都记原因。</span>}
            />
          </div>
        )}
        {msg && <div className="notice ok small mono">{msg}</div>}
      </div>

      <div className="card stack">
        <h3>路由预览（不落库，仅决策模拟）</h3>
        <label className="field"><span>task_class</span>
          <select value={task} onChange={(e) => setTask(e.target.value)}>{rows.map((r) => <option key={r.task_class}>{r.task_class}</option>)}</select>
        </label>
        <label className="field"><span>source privacy</span>
          <select value={privacy} onChange={(e) => setPrivacy(e.target.value)}><option>LOCAL_ONLY</option><option>LOCAL_PREFERRED</option><option>CLOUD_ALLOWED</option></select>
        </label>
        <button className="btn sm primary" onClick={async () => setPreview(await api.routingPreview(task, privacy))}>预览决策</button>
        {preview && (
          <div className="stack">
            {preview.blocked
              ? <div className="notice bad"><b>BLOCKED_PRIVACY_POLICY</b><div className="small">{preview.block_reason}</div></div>
              : <div className="notice ok">选定：<span className="mono">{preview.chosen}</span></div>}
            <h4>escalation path</h4>
            {preview.escalation_path.map((s) => (
              <div key={s.tier} className="item"><div className="item-main">
                <div className="row"><span className="chip mono muted">Tier {s.tier}</span><span className="mono">{s.model}</span></div>
                <div className="small muted">原因：{s.reason}</div>
              </div></div>
            ))}
            <div className="small muted">Fallback 必须同隐私级别或更严格，且满足能力要求，记录 fallback reason，不得无限重试。</div>
          </div>
        )}
      </div>
    </div>
  );
}

function UsageTab() {
  const st = useResource(() => api.usage("2026-10-04", "2026-10-05", "model,task_class"), []);
  const rows = st.data ?? [];
  const today = rows.filter((r) => r.day === "2026-10-05");
  const sum = (f: (r: typeof rows[number]) => number) => rows.reduce((a, r) => a + f(r), 0);
  const todaySum = (f: (r: typeof rows[number]) => number) => today.reduce((a, r) => a + f(r), 0);

  return (
    <div className="stack">
      <div className="counts">
        <div className="count-box"><div className="k">today tokens</div><div className="v">{(todaySum((r) => r.input_tokens + r.output_tokens)).toLocaleString()}</div></div>
        <div className="count-box"><div className="k">today cost</div><div className="v">${todaySum((r) => r.cost_usd).toFixed(4)}</div></div>
        <div className="count-box"><div className="k">total calls</div><div className="v">{sum((r) => r.calls).toLocaleString()}</div></div>
        <div className="count-box hl"><div className="k">failure rate</div><div className="v">{(100 * sum((r) => r.failures) / Math.max(sum((r) => r.calls), 1)).toFixed(1)}%</div></div>
        <div className="count-box hl"><div className="k">fallback rate</div><div className="v">{(100 * sum((r) => r.fallbacks) / Math.max(sum((r) => r.calls), 1)).toFixed(1)}%</div></div>
      </div>

      <div className="card scroll-x">
        <h4>按 model × task_class</h4>
        {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : (
          <table className="t">
            <thead><tr><th>day</th><th>task_class</th><th>provider</th><th>model</th><th>local</th><th className="num">calls</th><th className="num">in</th><th className="num">out</th><th className="num">cost</th><th className="num">fail</th><th className="num">fb</th></tr></thead>
            <tbody>{rows.map((r, i) => (
              <tr key={i}>
                <td className="mono">{r.day}</td><td className="mono small">{r.task_class}</td>
                <td className="small">{r.provider}</td><td className="mono small">{r.model}</td>
                <td><Chip value={r.locality} tone={r.locality === "LOCAL" ? "ok" : "warn"} /></td>
                <td className="num">{r.calls}</td>
                <td className="num">{r.input_tokens.toLocaleString()}</td>
                <td className="num">{r.output_tokens.toLocaleString()}</td>
                <td className="num">${r.cost_usd.toFixed(4)}</td>
                <td className="num">{r.failures}</td>
                <td className="num">{r.fallbacks}</td>
              </tr>
            ))}</tbody>
          </table>
        )}
        <div className="small muted" style={{ marginTop: 6 }}>每次调用记 request_id / task_class / provider / model / source refs / local-cloud / tokens（含可选 cached tokens）。</div>
      </div>
    </div>
  );
}

function BudgetTab() {
  const st = useResource(() => api.budget(), []);
  const b = st.data;
  const [draft, setDraft] = useState<Record<string, string>>({});
  const [msg, setMsg] = useState<string | null>(null);
  return (
    <div className="grid c2">
      <div className="card stack">
        <h3>Budget</h3>
        {st.loading ? <Loading /> : st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : !b ? null : (
          <>
            <div className="kv">
              <span className="k">spent today</span><span className="v mono">${b.spent_today_usd.toFixed(4)} / {b.daily_limit_usd == null ? "∞" : `$${b.daily_limit_usd}`}</span>
              <span className="k">spent month</span><span className="v mono">${b.spent_month_usd.toFixed(4)} / {b.monthly_limit_usd == null ? "∞" : `$${b.monthly_limit_usd}`}</span>
              <span className="k">block on limit</span><span className="v"><Chip value={b.block_on_limit ? "BLOCKED_BUDGET_POLICY" : "WARN_ONLY"} tone={b.block_on_limit ? "bad" : "warn"} /></span>
              <span className="k">cloud allowed</span><span className="v"><Chip value={b.cloud_allowed ? "CLOUD_ALLOWED" : "LOCAL_ONLY"} tone={b.cloud_allowed ? "warn" : "unknown"} /></span>
            </div>
            <div className="divider" />
            <label className="field"><span>daily_limit_usd</span><input type="number" step="0.01" value={draft.daily ?? String(b.daily_limit_usd ?? "")} onChange={(e) => setDraft({ ...draft, daily: e.target.value })} /></label>
            <label className="field"><span>monthly_limit_usd</span><input type="number" step="0.01" value={draft.monthly ?? String(b.monthly_limit_usd ?? "")} onChange={(e) => setDraft({ ...draft, monthly: e.target.value })} /></label>
            <label className="check"><input type="checkbox" checked={draft.block ? draft.block === "true" : b.block_on_limit} onChange={(e) => setDraft({ ...draft, block: String(e.target.checked) })} /> 超限时阻断任务（而非仅警告）</label>
            <label className="check"><input type="checkbox" checked={draft.cloud ? draft.cloud === "true" : b.cloud_allowed} onChange={(e) => setDraft({ ...draft, cloud: String(e.target.checked) })} /> 允许云端模型</label>
            <button className="btn primary sm" onClick={async () => {
              const r = await api.putBudget({
                daily_limit_usd: Number(draft.daily ?? b.daily_limit_usd ?? 0),
                monthly_limit_usd: Number(draft.monthly ?? b.monthly_limit_usd ?? 0),
                block_on_limit: draft.block === undefined ? b.block_on_limit : draft.block === "true",
                cloud_allowed: draft.cloud === undefined ? b.cloud_allowed : draft.cloud === "true",
              });
              setMsg(JSON.stringify(r)); st.reload();
            }}>保存预算策略</button>
            {msg && <div className="notice ok small mono">{msg}</div>}
          </>
        )}
      </div>
      <div className="card stack">
        <h3>Privacy rules（硬限制）</h3>
        <div className="small">
          SourceVersion 的 privacy class 决定可用 provider 集合：
          <div className="row" style={{ marginTop: 6 }}><PrivacyChip value="LOCAL_ONLY" /><span className="small muted">禁 cloud LLM / cloud embedding / cloud OCR / cloud rerank</span></div>
          <div className="row"><PrivacyChip value="LOCAL_PREFERRED" /><span className="small muted">优先本地，允许但记录</span></div>
          <div className="row"><PrivacyChip value="CLOUD_ALLOWED" /></div>
        </div>
        <div className="notice bad small">
          LOCAL_ONLY 且本地无合格模型时：<b>BLOCKED_PRIVACY_POLICY</b>，任务停止，不得静默 fallback 到云端。
        </div>
        <RoutingQuickPreview />
      </div>
    </div>
  );
}

function RoutingQuickPreview() {
  const [out, setOut] = useState<RoutingPreview | null>(null);
  return (
    <div className="stack">
      <h4>验证硬限制</h4>
      <button className="btn sm" onClick={async () => setOut(await api.routingPreview("SOURCE_CRITICISM", "LOCAL_ONLY"))}>SOURCE_CRITICISM × LOCAL_ONLY → 预览</button>
      {out && (
        <div className={out.blocked ? "notice bad small" : "notice ok small"}>
          {JSON.stringify(out, null, 1)}
        </div>
      )}
    </div>
  );
}

function BenchmarkTab() {
  const st = useResource(() => api.benchmarks(), []);
  const [msg, setMsg] = useState<string | null>(null);
  return (
    <div className="stack">
      <div className="card row">
        <b>Model Benchmark</b>
        <span className="spacer" />
        <button className="btn sm primary" onClick={async () => { setMsg(JSON.stringify(await api.runBenchmark())); st.reload(); }}>运行 benchmark</button>
      </div>
      {msg && <div className="notice ok small mono">{msg}</div>}
      {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : (
        <table className="t">
          <thead><tr><th>run</th><th>component</th><th>at</th><th className="num">cases</th><th className="num">pass</th><th className="num">fail</th><th>note</th></tr></thead>
          <tbody>{(st.data ?? []).map((b) => (
            <tr key={b.run_id}><td className="mono">{b.run_id}</td><td>{b.component}</td><td className="mono small">{b.at.replace("T", " ")}</td>
              <td className="num">{b.cases}</td><td className="num">{b.passed}</td><td className="num">{b.failed}</td><td className="small muted">{b.note}</td></tr>
          ))}</tbody>
        </table>
      )}
      <div className="notice small">benchmark 分数是组件质量度量，Auto Router 可引用，但<b>不得当作历史真值</b>。</div>
    </div>
  );
}
