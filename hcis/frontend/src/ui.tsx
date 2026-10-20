import { ReactNode, useState } from "react";
import { Link } from "react-router-dom";
import type {
  ClaimEpistemicStatus, EvidenceRef, FactStatus, Locus, MissingnessStatus, PrivacyClass, Provenance,
} from "./types";
import { ApiError } from "./types";
import { IS_MOCK } from "./api/client";

/* ------------------------------------------------------------ primitives -- */

export function Loading({ label = "载入中…" }: { label?: string }) {
  return (
    <div className="stack" aria-busy>
      <div className="skeleton" style={{ width: "40%" }} />
      <div className="skeleton" style={{ width: "72%" }} />
      <div className="skeleton" style={{ width: "58%" }} />
      <div className="small muted">{label}</div>
    </div>
  );
}

/** Errors are never swallowed into an empty list: the code and cause stay visible. */
export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  const e = error as ApiError;
  const code = e?.code ?? "ERROR";
  const isStorage = code === "STORAGE_UNAVAILABLE" || code === "DRIVE_MISSING";
  const isBackend = code === "BACKEND_UNREACHABLE";
  return (
    <div className="notice bad" role="alert">
      <div className="row" style={{ marginBottom: 4 }}>
        <span className="chip mono bad">{code}</span>
        {isStorage && <span className="chip loud bad">STORAGE_UNAVAILABLE</span>}
        {isBackend && <span className="chip warn">后端未启动？</span>}
      </div>
      <div className="small">{e?.message ?? String(error)}</div>
      {isBackend && !IS_MOCK && (
        <div className="small muted" style={{ marginTop: 6 }}>
          默认模式需要后端在 <span className="mono">http://127.0.0.1:8765</span> 运行；或以 fixture 模式预览界面：
          <span className="mono"> VITE_HCIS_MOCK=1 npm run dev</span>。
        </div>
      )}
      {onRetry && <div style={{ marginTop: 8 }}><button className="btn sm" onClick={onRetry}>重试 Retry</button></div>}
    </div>
  );
}

export function Empty({ title, hint }: { title: string; hint?: string }) {
  return <div className="empty"><div>{title}</div>{hint && <div className="small" style={{ marginTop: 4 }}>{hint}</div>}</div>;
}

export function PageHead({ title, sub, right }: { title: ReactNode; sub?: ReactNode; right?: ReactNode }) {
  return (
    <div className="page-head row" style={{ alignItems: "flex-start" }}>
      <div style={{ flex: 1, minWidth: 0 }}>
        <h1>{title}</h1>
        {sub && <div className="sub">{sub}</div>}
      </div>
      {right}
    </div>
  );
}

export function Block({ title, count, children, right }: { title: string; count?: number | string; children: ReactNode; right?: ReactNode }) {
  return (
    <section className="block">
      <div className="block-title">
        <span>{title}</span>
        {count !== undefined && <span className="count">{count}</span>}
        <span className="right row" style={{ gap: 6 }}>{right}</span>
      </div>
      {children}
    </section>
  );
}

export function MockFlag() {
  if (!IS_MOCK) return null;
  return (
    <div className="notice mock" style={{ marginBottom: 12 }}>
      <b>MOCK FIXTURE 模式</b> — 屏幕上的每条来源、主张、观测、用量数字都来自
      <span className="mono"> src/api/fixtures*.ts</span> 的合成样本，<b>不是真实史料、不是真实抽取结果</b>，
      不可作为任何真实数据验证依据。接入后端时去掉 <span className="mono">VITE_HCIS_MOCK=1</span>。
    </div>
  );
}

/* ----------------------------------------------------------------- chips -- */

const CHIP_CLASS: Record<string, "ok" | "warn" | "bad" | "unknown" | "info" | "muted"> = {
  VERIFIED: "ok", PROBABLE: "ok", POSSIBLE: "info", DISPUTED: "bad", UNSUPPORTED: "bad", UNKNOWN: "unknown",
  ASSERTED: "info", REPORTED: "info", RUMORED: "warn", INFERRED: "unknown", DENIED: "bad", UNCERTAIN: "unknown",
  AUTHENTIC: "ok", PROBABLY_AUTHENTIC: "ok", FORGERY_SUSPECTED: "bad",
  READY: "ok", DEGRADED: "warn", UNAVAILABLE: "bad", AUTH_ERROR: "bad", RATE_LIMITED: "warn", CAPABILITY_MISMATCH: "warn",
  QUEUED: "muted", RUNNING: "info", SUCCEEDED: "ok", FAILED: "bad", CANCELLED: "muted",
  BLOCKED_EXTERNAL: "bad", BLOCKED_PRIVACY_POLICY: "bad", BLOCKED_BUDGET_POLICY: "bad",
  BLOCKED_RIGHTS: "bad", BLOCKED_AUTH: "bad", DISCOVERY_ONLY: "unknown", AUTO_DOWNLOAD: "ok", METADATA_AND_LINK: "info",
  LOCAL_ONLY: "unknown", LOCAL_PREFERRED: "info", CLOUD_ALLOWED: "muted",
  ABSENT: "muted", NOT_RECORDED: "warn", LOST_SOURCE: "bad", UNOBSERVABLE: "warn", PARTIALLY_OBSERVED: "warn",
  CLEARED: "ok", RIGHTS_UNKNOWN: "unknown", RESTRICTED: "warn",
  CONFIRMED: "ok", INFERRED_STATUS: "unknown", OPEN: "info", CONTESTED: "bad", SUPPORTED: "ok",
  RICH: "ok", THIN: "warn", SINGLE_SOURCE: "bad", NONE: "muted",
  OCR_ERROR_CANDIDATE: "warn", TEXTUAL_VARIANT: "info", EDITORIAL_CHANGE: "muted",
  MATCH: "ok", MISMATCH: "bad", MISSING_FILE: "bad", NOT_CHECKED: "muted",
  PASS: "ok", FAIL: "bad", NOT_RUN: "muted",
};

/** Statuses in this set are rendered loudly: never smoothed, never collapsed into a neutral grey. */
const LOUD = new Set(["UNKNOWN", "DISPUTED", "RIGHTS_UNKNOWN", "BLOCKED_PRIVACY_POLICY", "BLOCKED_RIGHTS",
  "BLOCKED_AUTH", "DISCOVERY_ONLY", "FORGERY_SUSPECTED", "UNOBSERVABLE", "LOST_SOURCE", "SINGLE_SOURCE",
  "OCR_ERROR_CANDIDATE", "MISMATCH", "CAPABILITY_MISMATCH", "PARTIALLY_OBSERVED", "NOT_RECORDED"]);

export function Chip({ value, tone, label }: { value: string; tone?: "ok" | "warn" | "bad" | "unknown" | "info" | "muted"; label?: string }) {
  const cls = tone ?? CHIP_CLASS[value] ?? "muted";
  return <span className={`chip ${cls}${LOUD.has(value) ? " loud" : ""}`} title={value}>{label ?? value}</span>;
}

export function EpistemicChip({ value }: { value: ClaimEpistemicStatus | string }) {
  const zh: Record<string, string> = {
    ASSERTED: "来源断言", REPORTED: "据称", RUMORED: "传闻", INFERRED: "系统推断", DENIED: "被否认", UNCERTAIN: "不确定",
  };
  return <Chip value={value} label={`${value}${zh[value] ? ` · ${zh[value]}` : ""}`} />;
}

export function FactStatusChip({ value }: { value: FactStatus | string }) {
  const zh: Record<string, string> = { VERIFIED: "已验证", PROBABLE: "较可能", POSSIBLE: "可能", DISPUTED: "有争议", UNSUPPORTED: "无支持", UNKNOWN: "未知" };
  return <Chip value={value} label={`${value}${zh[value] ? ` · ${zh[value]}` : ""}`} />;
}

export function PrivacyChip({ value }: { value: PrivacyClass | string }) {
  return <Chip value={value} label={value === "LOCAL_ONLY" ? "LOCAL_ONLY · 禁云端" : value === "LOCAL_PREFERRED" ? "LOCAL_PREFERRED" : "CLOUD_ALLOWED"} />;
}

export function Missingness({ value }: { value: MissingnessStatus | string | null | undefined }) {
  if (!value) return null;
  return (
    <span className="row" style={{ gap: 6 }}>
      <Chip value={value} />
      <span className="small muted">缺失状态按原样保留；无证据 ≠ 不存在。</span>
    </span>
  );
}

/* ------------------------------------------------- original-first display -- */

/** Original form first, normalised/derived estimate second, with rule version + uncertainty. */
export function OrigDate({
  original, normalizedStart, normalizedEnd, ruleVersion, status, uncertainty, confidence, evidence, calendarSystem,
}: {
  original: string;
  normalizedStart?: string | null;
  normalizedEnd?: string | null;
  ruleVersion?: string | null;
  status?: string | null;
  uncertainty?: string | null;
  confidence?: number | null;
  evidence?: EvidenceRef;
  calendarSystem?: string | null;
}) {
  const norm = normalizedStart ? (normalizedEnd && normalizedEnd !== normalizedStart ? `${normalizedStart} → ${normalizedEnd}` : normalizedStart) : null;
  return (
    <div>
      <div className="orig small">
        <span className="mono muted" style={{ marginRight: 6 }}>原文</span>{original}
      </div>
      <div className="norm">
        <span className="norm-label">推定</span>
        {norm ?? <span className="chip loud unknown">NORMALIZATION_UNKNOWN</span>}
        {calendarSystem && <span className="muted"> · {calendarSystem}</span>}
        {status && <span style={{ marginLeft: 6 }}><Chip value={status} /></span>}
        <div className="meta-line">
          规则版本 {ruleVersion ?? "—"}{confidence != null ? ` · 置信 ${confidence.toFixed(2)}（系统评估，非历史真值概率）` : ""}
        </div>
        {uncertainty && <div className="small" style={{ marginTop: 2 }}>不确定：{uncertainty}</div>}
        {evidence && <div style={{ marginTop: 4 }}>{<EvidenceInline ev={evidence} />}</div>}
      </div>
    </div>
  );
}

export function OrigQuantity({
  original, originalUnit, normalized, normalizedUnit, ruleVersion, status, uncertainty, evidence,
}: {
  original: string; originalUnit?: string | null; normalized?: string | null; normalizedUnit?: string | null;
  ruleVersion?: string | null; status?: string | null; uncertainty?: string | null; evidence?: EvidenceRef;
}) {
  return (
    <div>
      <div className="orig small"><span className="mono muted" style={{ marginRight: 6 }}>原文</span>{original}
        {originalUnit ? <span className="mono"> /{originalUnit}</span> : null}
      </div>
      <div className="norm">
        <span className="norm-label">换算</span>
        {normalized ? `${normalized}${normalizedUnit ? ` ${normalizedUnit}` : ""}` : <span className="chip loud unknown">UNIT_UNRESOLVED</span>}
        {status && <span style={{ marginLeft: 6 }}><Chip value={status} /></span>}
        <div className="meta-line">换算规则 {ruleVersion ?? "—"}</div>
        {uncertainty && <div className="small" style={{ marginTop: 2 }}>不确定：{uncertainty}</div>}
        {evidence && <div style={{ marginTop: 4 }}><EvidenceInline ev={evidence} /></div>}
      </div>
    </div>
  );
}

export function ProvenanceFoot({ p }: { p: Provenance }) {
  return (
    <div className="meta-line" style={{ marginTop: 6 }}>
      {p.derived
        ? <>派生结果 · provider <b>{p.provider ?? "—"}</b> / model <b>{p.model_name ?? "—"}</b> {p.model_version ? `(${p.model_version})` : ""} · prompt {p.prompt_version ?? "—"} · rule {p.rule_version ?? "—"} · run <span className="mono">{p.extraction_run_id ?? "—"}</span></>
        : <>确定性规则产出 · rule {p.rule_version ?? "—"} · run <span className="mono">{p.extraction_run_id ?? "—"}</span></>}
      {" · "}换模型不会改变此记录；重算将生成新版本。
    </div>
  );
}

/* -------------------------------------------------------------- evidence -- */

export function readerHref(locus: Locus, quote?: string): string {
  const q: string[] = [];
  if (locus.page != null) q.push(`page=${locus.page}`);
  if (locus.block_id) q.push(`block=${encodeURIComponent(locus.block_id)}`);
  if (locus.paragraph_id) q.push(`para=${encodeURIComponent(locus.paragraph_id)}`);
  if (locus.char_start != null) q.push(`start=${locus.char_start}`);
  if (locus.char_end != null) q.push(`end=${locus.char_end}`);
  if (quote) q.push(`q=${encodeURIComponent(quote.slice(0, 24))}`);
  if (locus.sheet) {
    const s = new URLSearchParams({ sheet: locus.sheet });
    if (locus.cell) s.set("cell", locus.cell);
    if (locus.row != null) s.set("row", String(locus.row));
    return `/datasets/${locus.source_version_id}?${s.toString()}`;
  }
  return `/reader/${locus.source_version_id}${q.length ? `?${q.join("&")}` : ""}`;
}

function relTone(r: EvidenceRef["relation"]) {
  return r === "CONTRADICTS" ? "contradicts" : r === "COUNTEREVIDENCE" ? "counterevidence" : r === "CONTEXT" ? "context" : "";
}
const REL_LABEL: Record<EvidenceRef["relation"], string> = {
  SUPPORTS: "支持", CONTRADICTS: "反对", CONTEXT: "背景", QUOTED: "引用", COUNTEREVIDENCE: "反证",
};

/**
 * The evidence card: raw ORIGINAL text first and verbatim, then derived layers
 * labelled as derived, then a one-click jump to the exact locus (page/para/char
 * or sheet/cell). Every core object in the app routes through this component.
 */
export function EvidenceCard({ ev, showRelation = true }: { ev: EvidenceRef; showRelation?: boolean }) {
  const [openTrace, setOpenTrace] = useState(false);
  return (
    <div className={`ev ${relTone(ev.relation)}`}>
      <div className="ev-head">
        {showRelation && <Chip value={ev.relation} tone={ev.relation === "CONTRADICTS" || ev.relation === "COUNTEREVIDENCE" ? "bad" : "info"} label={REL_LABEL[ev.relation]} />}
        <span className="ev-src">
          <Link to={`/sources/${ev.source_id}`}>{ev.source_title}</Link>
          <span className="muted"> · {ev.version_id}</span>
          {ev.edition ? <span className="muted"> · {ev.edition}</span> : null}
        </span>
        <Link className="ev-loc" to={readerHref(ev.locator, ev.original_text)}>▤ {ev.locator_label}</Link>
      </div>

      <div className="ev-quote">「{ev.original_text}」</div>
      <div className="meta-line" style={{ marginTop: 3 }}>
        原始层 · {ev.original_language}{ev.derived_layer_type ? "" : "（非派生）"}
        {ev.extracted_by ? ` · 提取 ${ev.extracted_by}` : ""}{ev.rule_version ? ` · rule ${ev.rule_version}` : ""}
      </div>

      {ev.derived_text && (
        <div className="norm">
          <span className="derived-tag warn">派生 {ev.derived_layer_type}</span>
          下列文本是{ev.derived_layer_type === "TRANSLATION" ? "译文" : ev.derived_layer_type === "OCR" ? "OCR" : "规范化"}结果，<b>不是原始证据</b>：{ev.derived_text}
          <div style={{ marginTop: 3 }}>
            <button className="btn sm ghost" onClick={() => setOpenTrace((v) => !v)}>
              {openTrace ? "收起推导链" : "查看推导链 → 原文"}
            </button>
          </div>
          {openTrace && <LayerTrace layerId={ev.layer_id} />}
        </div>
      )}

      <div className="ev-foot">
        <span className="ev-cluster" title="独立来源簇（来源血缘聚类后）">独立簇 {ev.independence_cluster}</span>
        <span className="chip mono muted">置信 {ev.confidence.toFixed(2)}</span>
        <Link className="btn sm" to={readerHref(ev.locator, ev.original_text)}>打开原文位置 →</Link>
        <Link className="btn sm ghost" to={`/audit?object_ref=${encodeURIComponent(`evidence:${ev.evidence_id}`)}`}>审计</Link>
      </div>
    </div>
  );
}

function LayerTrace({ layerId }: { layerId: string }) {
  const [state, setState] = useState<{ loading: boolean; data: { chain: { layer_id: string; layer_type: string; language: string; excerpt: string; derived: boolean; generated_by: string | null }[] } | null; error: string | null }>({ loading: false, data: null, error: null });
  const load = async () => {
    setState((s) => ({ ...s, loading: true, error: null }));
    try {
      const { api } = await import("./api/client");
      const d = await api.traceLayer(layerId);
      setState({ loading: false, data: d, error: null });
    } catch (e) {
      setState({ loading: false, data: null, error: (e as ApiError).message });
    }
  };
  return (
    <div>
      {!state.data && !state.error && <button className="btn sm" onClick={load}>加载推导链</button>}
      {state.loading && <span className="small muted">加载中…</span>}
      {state.error && <div className="notice bad small">{state.error}</div>}
      {state.data?.chain.map((c, i) => (
        <div key={c.layer_id} className={c.derived ? "norm" : "orig small"} style={{ marginTop: i ? 4 : 0 }}>
          <span className={c.derived ? "derived-tag warn" : "layer-chip"}>{c.derived ? `派生 ${i + 1}` : "原文层"}</span>
          <b className="mono">{c.layer_type}</b> · {c.language}
          <div style={{ marginTop: 2 }}>{c.excerpt}</div>
          {c.generated_by && <div className="meta-line">generated_by {c.generated_by}</div>}
          {i < state.data!.chain.length - 1 && <div className="meta-line">↓ 回指</div>}
        </div>
      ))}
    </div>
  );
}

/** Compact one-line evidence pointer, for lists and tables. */
export function EvidenceInline({ ev }: { ev: EvidenceRef }) {
  return (
    <span className="row" style={{ gap: 6 }}>
      <Link className="ev-loc" to={readerHref(ev.locator, ev.original_text)} title={ev.original_text}>▤ {ev.locator_label}</Link>
      <span className="ev-cluster">{ev.independence_cluster}</span>
    </span>
  );
}

export function EvidenceList({ items, empty }: { items: EvidenceRef[]; empty?: string }) {
  if (!items?.length) return <Empty title={empty ?? "暂无原始证据记录"} hint="没有证据不会被记为「不存在」；这里是「尚无记录」。" />;
  return <div>{items.map((e) => <EvidenceCard key={e.evidence_id} ev={e} />)}</div>;
}

/** raw vs independent counts, always shown together (spec 06 §3 / 18). */
export function SourceCounts({ raw, independent, clusters }: { raw: number; independent: number; clusters?: { cluster_id: string; label: string; members: { source_id: string; source_title: string; relation: string | null; status: string }[] }[] }) {
  return (
    <div>
      <div className="counts">
        <div className="count-box"><div className="k">原始来源数 raw</div><div className="v">{raw}</div></div>
        <div className="count-box hl"><div className="k">独立来源簇 independent</div><div className="v">{independent}</div></div>
      </div>
      <div className="notice" style={{ marginTop: 8 }}>
        「{raw} 本都这么说」≠「{raw} 个独立证据」：若它们共用同一上游，只计一个独立簇。
      </div>
      {clusters?.length ? (
        <div className="grid c2" style={{ marginTop: 8 }}>
          {clusters.map((c) => (
            <div key={c.cluster_id} className="card flat">
              <div className="row"><Chip value={c.cluster_id} tone="info" /><b>{c.label}</b></div>
              <ul style={{ margin: "6px 0 0", paddingLeft: 18 }}>
                {c.members.map((m) => (
                  <li key={m.source_id}>
                    <Link to={`/sources/${m.source_id}`}>{m.source_title}</Link>
                    {m.relation && <span className="mono small muted"> ← {m.relation}</span>}
                    <span style={{ marginLeft: 6 }}><Chip value={m.status} /></span>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </div>
      ) : null}
    </div>
  );
}

/* ----------------------------------------------------------------- table -- */

export function JsonPre({ value }: { value: unknown }) {
  return <pre className="json">{JSON.stringify(value, null, 2)}</pre>;
}

export function Toggle({ label, children }: { label: string; children: ReactNode }) {
  const [open, setOpen] = useState(false);
  return (
    <div>
      <button className="btn sm ghost" onClick={() => setOpen((v) => !v)}>{open ? "收起" : label}</button>
      {open && <div style={{ marginTop: 6 }}>{children}</div>}
    </div>
  );
}

export function ActionForm({ title, fields, submitLabel, onSubmit, note }: {
  title: string;
  fields: { name: string; label: string; type?: "text" | "textarea" | "number" | "select" | "password"; options?: string[]; placeholder?: string; required?: boolean }[];
  submitLabel: string;
  onSubmit: (values: Record<string, string>) => Promise<unknown> | void;
  note?: ReactNode;
}) {
  const [vals, setVals] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  return (
    <form className="stack" onSubmit={async (e) => {
      e.preventDefault();
      setBusy(true); setMsg(null);
      try { const r = await onSubmit(vals); setMsg(typeof r === "object" && r && "note" in r ? String((r as { note: string }).note) : "已提交（派生动作，不改动原始记录）。"); }
      catch (err) { setMsg(`失败：${(err as ApiError).message ?? String(err)}`); }
      finally { setBusy(false); }
    }}>
      <h4>{title}</h4>
      {note && <div className="small muted">{note}</div>}
      {fields.map((f) => (
        <label key={f.name} className="field">
          <span>{f.label}</span>
          {f.type === "textarea"
            ? <textarea rows={3} value={vals[f.name] ?? ""} placeholder={f.placeholder} onChange={(e) => setVals((v) => ({ ...v, [f.name]: e.target.value }))} />
            : f.type === "select"
              ? <select value={vals[f.name] ?? ""} onChange={(e) => setVals((v) => ({ ...v, [f.name]: e.target.value }))}><option value="">（选择）</option>{f.options?.map((o) => <option key={o} value={o}>{o}</option>)}</select>
              : <input type={f.type ?? "text"} value={vals[f.name] ?? ""} placeholder={f.placeholder} onChange={(e) => setVals((v) => ({ ...v, [f.name]: e.target.value }))} />}
        </label>
      ))}
      <div className="row">
        <button className="btn primary sm" disabled={busy}>{busy ? "提交中…" : submitLabel}</button>
        {msg && <span className="small">{msg}</span>}
      </div>
    </form>
  );
}
