/**
 * First-run workspace selection + STORAGE_UNAVAILABLE recovery.
 * Spec 03: paths must accept drive letters, Chinese, spaces, Unicode, removable
 * drives; recovery offers EXACTLY four actions and never silently creates a new
 * empty db or a new workspace_id impersonating the old one.
 */
import { useState } from "react";
import { api } from "../api/client";
import { useResource } from "../hooks";
import type { StorageStatus } from "../types";
import { Chip, ErrorState, PageHead } from "../ui";

const COMPONENTS = [
  { key: "database", label: "Database（hcis.db）", hint: "SQLite 主库" },
  { key: "source_vault", label: "Source Vault（不可变原始文件）", hint: "byte-preserving" },
  { key: "derived", label: "Derived（派生层）", hint: "可重建" },
  { key: "cache", label: "Cache", hint: "可失效重建" },
  { key: "logs", label: "Logs", hint: "" },
  { key: "backups", label: "Backup", hint: "手动/迁移前/迁移 schema 前" },
];

const PATH_HINTS = ["D:/历史知识库/hcis-workspace", "E:/HCIS 工作区", "F:/my history/Historical Vault (USB)", "C:/Users/名 字/Documents/HCIS"];

function PathField({ value, onChange, label, mono = true }: { value: string; onChange: (v: string) => void; label?: string; mono?: boolean }) {
  return (
    <label className="field" style={{ width: "100%" }}>
      <span>{label ?? "Workspace Root（工作区根目录）"}</span>
      <input type="text" value={value} onChange={(e) => onChange(e.target.value)} placeholder="D:/历史知识库/hcis-workspace" className={mono ? "mono" : ""} style={{ width: "100%" }} />
    </label>
  );
}

export function FirstRun({ onDone }: { onDone: () => void }) {
  const [root, setRoot] = useState("");
  const [advanced, setAdvanced] = useState(false);
  const [paths, setPaths] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<{ kind: "ok" | "bad"; text: string } | null>(null);
  const [probe, setProbe] = useState<{ ok: boolean; text: string } | null>(null);

  const validate = () => {
    if (!root.trim()) { setProbe({ ok: false, text: "路径不能为空。" }); return false; }
    // Deliberate tolerance: Chinese, spaces, parentheses and drive letters are legal.
    const bad = /[<>"]/.test(root) || (/\s$/.test(root));
    setProbe(bad
      ? { ok: false, text: "路径含非法字符（< > \" 或结尾空格）。中文、空格、盘符均允许。" }
      : { ok: true, text: "路径格式可接受：支持盘符 / 中文 / 空格 / Unicode / 可移动磁盘。" });
    return !bad;
  };

  const submit = async () => {
    if (!validate()) return;
    setBusy(true); setMsg(null);
    try {
      const components = advanced && Object.keys(paths).length ? paths : undefined;
      const r = await api.initWorkspace(root.trim(), components);
      setMsg({ kind: "ok", text: `工作区已初始化：${r.workspace_id ?? ""} @ ${r.workspace_root ?? root}` });
      setTimeout(onDone, 450);
    } catch (e) {
      setMsg({ kind: "bad", text: (e as Error).message });
    } finally { setBusy(false); }
  };

  const locate = async () => {
    if (!validate()) return;
    setBusy(true);
    try { const r = await api.locateWorkspace(root.trim()); setMsg({ kind: "ok", text: `已定位现有工作区 ${r.workspace_id ?? ""}` }); setTimeout(onDone, 400); }
    catch (e) { setMsg({ kind: "bad", text: (e as Error).message }); }
    finally { setBusy(false); }
  };

  return (
    <div className="gate">
      <div className="box stack">
        <PageHead
          title="初始化本地工作区"
          sub="HCIS 是本地优先应用：原始史料、数据库、派生层全部留在你自己选择的目录。系统不会要求你手工维护知识图谱——你只需要把材料放进来。"
        />
        <div className="card stack">
          <div className="row">
            <button className={`btn sm${!advanced ? " primary" : ""}`} onClick={() => setAdvanced(false)}>简单模式</button>
            <button className={`btn sm${advanced ? " primary" : ""}`} onClick={() => setAdvanced(true)}>高级模式（分别设置组件路径）</button>
          </div>

          <PathField value={root} onChange={(v) => { setRoot(v); setProbe(null); }} />
          <div className="small muted">建议结构：<span className="mono">&lt;Workspace&gt;/workspace.json · database/hcis.db · source_vault/ · derived/ · cache/ · logs/ · backups/</span></div>
          <div className="row">
            <span className="small muted">示例：</span>
            {PATH_HINTS.map((p) => <button key={p} className="btn sm ghost mono" onClick={() => { setRoot(p); setProbe(null); }}>{p}</button>)}
          </div>
          {probe && <div className={probe.ok ? "notice ok small" : "notice bad small"}>{probe.text}</div>}

          {advanced && (
            <div className="stack">
              <div className="divider" />
              <h4>组件路径（留空则使用 Workspace Root 下的默认子目录）</h4>
              {COMPONENTS.map((c) => (
                <div key={c.key} className="row" style={{ alignItems: "flex-end" }}>
                  <div style={{ flex: 1 }}>
                    <PathField
                      label={`${c.label}${c.hint ? ` — ${c.hint}` : ""}`}
                      value={paths[c.key] ?? ""}
                      onChange={(v) => setPaths((p) => ({ ...p, [c.key]: v }))}
                    />
                  </div>
                  <button className="btn sm" onClick={() => setPaths((p) => ({ ...p, [c.key]: `${root.trim()}/${c.key}` }))}>用默认</button>
                </div>
              ))}
              <div className="notice small">
                网络盘（SMB/UNC/NAS）为 <b>EXPERIMENTAL</b>：检测到网络文件系统会警告并可能停用 WAL。可移动磁盘受支持，但拔出将进入 STORAGE_UNAVAILABLE。
              </div>
            </div>
          )}

          {msg && <div className={msg.kind === "ok" ? "notice ok small" : "notice bad small"}>{msg.text}</div>}

          <div className="row">
            <button className="btn primary" disabled={busy} onClick={submit}>{busy ? "初始化中…" : "初始化工作区"}</button>
            <button className="btn" disabled={busy} onClick={locate}>定位已有工作区</button>
            <span className="small muted">不得强制系统盘。</span>
          </div>
        </div>
      </div>
    </div>
  );
}

export function Recovery({ storage, onRetry }: { storage: StorageStatus; onRetry: () => void }) {
  const [root, setRoot] = useState(storage.workspace_root ?? "");
  const [busy, setBusy] = useState<string | null>(null);
  const [msg, setMsg] = useState<{ kind: "ok" | "bad"; text: string } | null>(null);
  const backups = useResource(() => api.listBackups(), []);
  const [restorePath, setRestorePath] = useState("");

  const act = async (name: string, fn: () => Promise<unknown>) => {
    setBusy(name); setMsg(null);
    try { const r = await fn(); setMsg({ kind: "ok", text: JSON.stringify(r).slice(0, 260) }); if (name === "retry") setTimeout(onRetry, 300); }
    catch (e) { setMsg({ kind: "bad", text: (e as Error).message }); }
    finally { setBusy(null); }
  };

  const allowed = storage.allowed_actions ?? [];
  const may = (a: string) => allowed.length === 0 || allowed.includes(a);

  return (
    <div className="gate">
      <div className="box stack">
        <PageHead
          title={<span>存储不可用 <Chip value="STORAGE_UNAVAILABLE" /></span>}
          sub="记录在册的工作区当前无法访问。系统不会新建空 hcis.db，也不会创建新的 workspace_id 冒充原工作区；史料库不会被显示为「空」。"
        />
        <div className="card stack">
          <div className="kv">
            <span className="k">workspace_id</span><span className="v">{storage.workspace_id ?? "—"}</span>
            <span className="k">记录的根路径</span><span className="v">{storage.workspace_root ?? "—"}</span>
            <span className="k">维护状态</span><span className="v">{storage.maintenance_paused ? "MAINTENANCE_PAUSED（已暂停写入与任务）" : "—"}</span>
          </div>
          {storage.problems?.map((p, i) => (
            <div key={i} className="notice bad small">{p.code}：{p.message}</div>
          ))}
        </div>

        <div className="card stack">
          <h3>仅允许的四个动作</h3>
          <div className="small muted">spec 03 §8：STORAGE_UNAVAILABLE 下只有 Retry / Locate Existing Workspace / Choose New Location / Restore Backup。</div>
          <div className="stack">
            <div className="row">
              <button className="btn primary" disabled={!may("RETRY") || busy !== null} onClick={() => act("retry", () => api.storageStatus())}>
                {busy === "retry" ? "重试中…" : "① Retry 重试当前路径"}
              </button>
              <span className="small muted">重新挂载 E:/ 后点此恢复原工作区。</span>
            </div>

            <div className="divider" />
            <PathField label="② Locate Existing Workspace — 指向原工作区（盘符变化时）" value={root} onChange={setRoot} />
            <div className="row">
              <button className="btn" disabled={!may("LOCATE_EXISTING_WORKSPACE") || busy !== null} onClick={() => act("locate", () => api.locateWorkspace(root.trim()))}>定位已有工作区</button>
              <span className="small muted">会同时校验 config path / workspace_id / DB 内的 workspace_id 元数据。</span>
            </div>

            <div className="divider" />
            <PathField label="③ Choose New Location — 新建空工作区（明确不与原 workspace_id 混淆）" value={root} onChange={setRoot} />
            <div className="row">
              <button className="btn" disabled={!may("CHOOSE_NEW_LOCATION") || busy !== null} onClick={() => act("new", () => api.initWorkspace(root.trim()))}>选择新位置</button>
              <span className="notice warn small">这将创建一个<b>新的</b> workspace_id；原工作区数据不会被覆盖、不会被冒充。</span>
            </div>

            <div className="divider" />
            <h4>④ Restore Backup 从备份恢复</h4>
            {backups.error && <ErrorState error={backups.error} onRetry={backups.reload} />}
            {backups.loading && <div className="small muted">读取备份列表…</div>}
            {backups.data?.length ? (
              <table className="t">
                <thead><tr><th>backup_id</th><th>时间</th><th>app/schema</th><th>workspace_id</th><th>checksum</th><th></th></tr></thead>
                <tbody>
                  {backups.data.map((b) => (
                    <tr key={b.backup_id}>
                      <td className="mono">{b.backup_id}</td>
                      <td className="mono">{b.created_at}</td>
                      <td className="mono">{b.app_version}/{b.schema_version}</td>
                      <td className="mono trunc" style={{ maxWidth: 150 }}>{b.workspace_id}</td>
                      <td className="mono">{b.checksum}</td>
                      <td><button className="btn sm" disabled={!may("RESTORE_BACKUP") || busy !== null} onClick={() => act(`restore:${b.backup_id}`, () => api.restoreWorkspace(b.path))}>{busy === `restore:${b.backup_id}` ? "恢复中…" : "恢复"}</button></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            ) : !backups.loading && <div className="small muted">未列出备份文件。</div>}
            <div className="row">
              <input type="text" className="mono" style={{ flex: 1 }} placeholder="或手工输入备份文件路径 backups/BK-….zip" value={restorePath} onChange={(e) => setRestorePath(e.target.value)} />
              <button className="btn sm" disabled={!may("RESTORE_BACKUP") || !restorePath.trim()} onClick={() => act("restoreManual", () => api.restoreWorkspace(restorePath.trim()))}>恢复此路径</button>
            </div>
          </div>
          {msg && <div className={msg.kind === "ok" ? "notice ok small" : "notice bad small"}>{msg.text}</div>}
        </div>
      </div>
    </div>
  );
}

/** Storage panel used inside Settings when state is OK. */
export function StoragePanel({ storage, onChange }: { storage: StorageStatus; onChange: () => void }) {
  const [root, setRoot] = useState(storage.workspace_root ?? "");
  const [busy, setBusy] = useState<string | null>(null);
  const [report, setReport] = useState<string | null>(null);
  const backups = useResource(() => api.listBackups(), []);

  const run = async (name: string, fn: () => Promise<unknown>) => {
    setBusy(name); setReport(null);
    try { setReport(JSON.stringify(await fn(), null, 1)); setTimeout(onChange, 200); }
    catch (e) { setReport(`失败：${(e as Error).message}`); }
    finally { setBusy(null); }
  };

  const fmt = (n?: number) => (n == null ? "—" : `${(n / 1024 / 1024).toFixed(1)} MB`);

  return (
    <div className="stack">
      <div className="card">
        <div className="kv">
          <span className="k">state</span><span className="v"><Chip value={storage.state} tone={storage.state === "OK" ? "ok" : "warn"} /></span>
          <span className="k">workspace_id</span><span className="v">{storage.workspace_id ?? "—"}</span>
          <span className="k">workspace_root</span><span className="v">{storage.workspace_root ?? "—"}</span>
          <span className="k">free space</span><span className="v">{storage.free_bytes == null ? "—" : `${(storage.free_bytes / 1024 ** 3).toFixed(1)} GB 可用`}</span>
          <span className="k">maintenance</span><span className="v">{storage.maintenance_paused ? "PAUSED" : "正常"}</span>
        </div>
        <div className="divider" />
        <table className="t">
          <thead><tr><th>组件</th><th>路径</th><th className="num">大小</th><th>状态</th><th>迁移动作</th></tr></thead>
          <tbody>
            {Object.entries(storage.components).map(([k, c]) => (
              <tr key={k}>
                <td><b>{k}</b>{c.kind && <span className="mono small muted"> {c.kind}</span>}</td>
                <td className="mono trunc" style={{ maxWidth: 380 }} title={c.path ?? ""}>{c.path ?? "—"}</td>
                <td className="num">{fmt(storage.sizes?.[k])}</td>
                <td>
                  {c.present ? <Chip value="present" tone="ok" /> : <Chip value="missing" tone="bad" />}
                  {c.writable ? null : <Chip value="READ_ONLY" tone="warn" />}
                  {c.wal_enabled === false && <Chip value="NO_WAL" tone="warn" />}
                </td>
                <td><ComponentMover component={k} busy={busy} onRun={run} /></td>
              </tr>
            ))}
          </tbody>
        </table>
        {storage.warnings?.length ? <div className="notice warn small" style={{ marginTop: 8 }}>{storage.warnings.map((w, i) => <div key={i}>{w.code}: {w.message}</div>)}</div> : null}
        {storage.problems?.length ? <div className="notice bad small" style={{ marginTop: 8 }}>{storage.problems.map((p, i) => <div key={i}>{p.code}: {p.message}</div>)}</div> : null}
      </div>

      <div className="card stack">
        <h3>verify / backup / move</h3>
        <div className="row">
          <button className="btn" disabled={busy !== null} onClick={() => run("verify", () => api.verifyWorkspace())}>{busy === "verify" ? "校验中…" : "Verify 校验工作区"}</button>
          <button className="btn" disabled={busy !== null} onClick={() => run("backup", () => api.backupWorkspace())}>{busy === "backup" ? "备份中…" : "Backup 立即备份"}</button>
          <span className="small muted">备份元数据含 app version / schema version / workspace_id / timestamp / checksum。DB 迁移前与 schema 迁移前会自动备份。</span>
        </div>
        <label className="field"><span>迁移根路径（atomic switch：失败保留旧库，不删唯一副本）</span>
          <div className="row"><input type="text" className="mono" style={{ flex: 1 }} value={root} onChange={(e) => setRoot(e.target.value)} />
            <button className="btn sm" disabled={!root.trim() || busy !== null} onClick={() => run("move", () => api.setComponent("workspace_root", root.trim()))}>迁移</button>
          </div>
        </label>
        {report && <pre className="json">{report}</pre>}
      </div>

      <div className="card">
        <h3>备份列表</h3>
        {backups.error ? <ErrorState error={backups.error} onRetry={backups.reload} /> : backups.loading ? <div className="small muted">读取中…</div> : (
          <table className="t">
            <thead><tr><th>backup_id</th><th>时间</th><th>schema</th><th className="num">大小</th><th>checksum</th></tr></thead>
            <tbody>{backups.data?.map((b) => (
              <tr key={b.backup_id}><td className="mono">{b.backup_id}</td><td className="mono">{b.created_at}</td><td className="mono">{b.schema_version}</td><td className="num">{fmt(b.size_bytes)}</td><td className="mono">{b.checksum}</td></tr>
            ))}</tbody>
          </table>
        )}
      </div>
    </div>
  );
}

function ComponentMover({ component, busy, onRun }: { component: string; busy: string | null; onRun: (n: string, f: () => Promise<unknown>) => void }) {
  const [open, setOpen] = useState(false);
  const [p, setP] = useState("");
  if (!open) return <button className="btn sm ghost" onClick={() => setOpen(true)}>迁移</button>;
  return (
    <span className="row" style={{ gap: 4 }}>
      <input className="mono" style={{ width: 190 }} placeholder="新路径" value={p} onChange={(e) => setP(e.target.value)} />
      <button className="btn sm" disabled={!p.trim() || busy !== null} onClick={() => onRun(`move:${component}`, () => api.setComponent(component, p.trim()))}>确定</button>
      <button className="btn sm ghost" onClick={() => setOpen(false)}>取消</button>
    </span>
  );
}
