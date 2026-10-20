/**
 * Source Reader (spec 09 §Source Reader + §Text Layers).
 * Mandatory: facsimile/page, OCR-parsed text, optional side-by-side, SourceVersion,
 * edition, SHA256, SourceCriticism status, variants, claims from current locus.
 * Text layers switchable: Original / OCR / Normalized / Translation — derived layers
 * are always labelled as derived and can be traced back to the original.
 */
import { useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { useResource } from "../hooks";
import type { TextLayer } from "../types";
import { Chip, Empty, ErrorState, Loading, MockFlag, PageHead, PrivacyChip } from "../ui";

const LAYER_ORDER: TextLayer["layer_type"][] = ["ORIGINAL", "OCR", "NORMALIZED", "TRANSLATION"];
const LAYER_ZH: Record<string, string> = { ORIGINAL: "原文", OCR: "OCR", NORMALIZED: "规范化", TRANSLATION: "译文" };

export default function Reader() {
  const { versionId = "SV-001" } = useParams();
  const [sp, setSp] = useSearchParams();
  const page = Number(sp.get("page") ?? 1);
  const para = sp.get("para");
  const block = sp.get("block");
  const start = sp.get("start") != null ? Number(sp.get("start")) : null;
  const end = sp.get("end") != null ? Number(sp.get("end")) : null;
  const [layerType, setLayerType] = useState<TextLayer["layer_type"] | null>(null);
  const [sideBySide, setSideBySide] = useState(true);

  const st = useResource(() => api.getReader(versionId, page), [versionId, page]);
  const r = st.data;

  const layers = r?.layers ?? [];
  const activeLayer = useMemo(() => {
    const wanted = layerType ?? LAYER_ORDER.find((t) => layers.some((l) => l.layer_type === t)) ?? "ORIGINAL";
    return layers.find((l) => l.layer_type === wanted) ?? layers[0] ?? null;
  }, [layers, layerType]);

  if (st.loading) return <Loading label={`读取 ${versionId} 第 ${page} 页…`} />;
  if (st.error) return <><MockFlag /><ErrorState error={st.error} onRetry={st.reload} /></>;
  if (!r) return <Empty title="无 reader 数据" />;

  const goto = (p: number) => {
    const n = new URLSearchParams(sp);
    n.set("page", String(p));
    ["block", "para", "start", "end", "q"].forEach((k) => n.delete(k));
    setSp(n);
  };

  const hit = (s: { locus: { block_id?: string | null; paragraph_id?: string | null; char_start?: number | null } }) =>
    (!block || s.locus.block_id === block) && (!para || s.locus.paragraph_id === para);

  return (
    <div>
      <MockFlag />
      <PageHead
        title={<>{r.version.filename}<span className="muted mono small"> · {r.version.version_id} p.{page}</span></>}
        sub={<span>
          <Link to={`/sources/${r.version.source_id}`}>{r.version.source_id}</Link> ·
          edition <b>{r.edition ?? "—"}</b> · SHA256 <span className="mono" title={r.sha256}>{r.sha256}</span> ·
          总页 {r.version.page_count} · <PrivacyChip value={r.privacy_class} />
        </span>}
        right={
          <div className="inputs">
            <button className="btn sm" disabled={page <= 1} onClick={() => goto(page - 1)}>← 上一页</button>
            <input type="number" value={page} min={1} style={{ width: 70 }} onChange={(e) => goto(Math.max(1, Number(e.target.value) || 1))} />
            <button className="btn sm" disabled={page >= r.version.page_count} onClick={() => goto(page + 1)}>下一页 →</button>
            <Link className="btn sm" to={`/datasets/${versionId}`}>数据集视图</Link>
          </div>
        }
      />

      <div className="card row" style={{ marginBottom: 12, alignItems: "center" }}>
        <b>文本层 Text Layer：</b>
        {LAYER_ORDER.map((t) => {
          const has = layers.some((l) => l.layer_type === t);
          return (
            <button key={t} className={`btn sm${(activeLayer?.layer_type ?? "ORIGINAL") === t ? " primary" : ""}`}
              disabled={!has} title={has ? "" : "本版本无该层"} onClick={() => setLayerType(t)}>
              {LAYER_ZH[t]}{t === "ORIGINAL" ? "" : ` · ${t}`}
            </button>
          );
        })}
        <label className="check"><input type="checkbox" checked={sideBySide} onChange={(e) => setSideBySide(e.target.checked)} /> side-by-side 影像</label>
        {activeLayer?.is_derived && (
          <span className="chip loud warn">当前层为派生层：不是原始证据</span>
        )}
        <span className="spacer" />
        <span className="small muted mono">layer_id {activeLayer?.layer_id ?? "—"} · lang {activeLayer?.language ?? "—"} · script {activeLayer?.script ?? "—"}</span>
      </div>

      <div className="reader">
        <div className="stack">
          {sideBySide && (
            <div>
              <div className="block-title" style={{ fontSize: 11, color: "var(--ink-3)", textTransform: "uppercase", letterSpacing: ".08em", marginBottom: 6 }}>
                原始影像 / 页（不可变层）
              </div>
              <div className="facsimile" aria-label="原始影像占位">
                {r.page_image_url
                  ? <img src={r.page_image_url} alt="page" style={{ maxWidth: "100%" }} />
                  : <div className="col">{r.segments.map((s) => <div key={s.segment_id}>{s.text}</div>)}</div>}
                <div className="meta-line" style={{ marginTop: 8 }}>
                  影像占位渲染：真实页面图由后端 <span className="mono">page_image_url</span> 提供（Vault 内不可变文件）。
                </div>
              </div>
            </div>
          )}

          <div>
            <div style={{ fontSize: 11, color: "var(--ink-3)", textTransform: "uppercase", letterSpacing: ".08em", marginBottom: 6 }}>
              {LAYER_ZH[activeLayer?.layer_type ?? "ORIGINAL"]}层文本
              {activeLayer?.is_derived ? <span className="derived-tag warn" style={{ marginLeft: 6 }}>派生 {activeLayer.layer_type}</span> : <span className="chip ok" style={{ marginLeft: 6 }}>原始层</span>}
            </div>
            {activeLayer?.is_derived && activeLayer.derivation_note && (
              <div className="notice warn small">{activeLayer.derivation_note}</div>
            )}
            {activeLayer?.generated_by && (
              <div className="meta-line" style={{ margin: "4px 0" }}>generated_by {activeLayer.generated_by}{activeLayer.model_version ? ` (${activeLayer.model_version})` : ""} · confidence {activeLayer.confidence?.toFixed(2) ?? "—"}
                {" · "}<Link to={`/reader/${versionId}?page=${page}`}>切回原文层</Link>
                {" · "}<LayerTraceLink layerId={activeLayer.layer_id} />
              </div>
            )}
            <div className="card flat">
              {r.segments.length === 0 ? <Empty title="本页无分段文本" /> : r.segments.map((s) => {
                const isHit = hit(s);
                const derived = activeLayer?.is_derived ? activeLayer : null;
                return (
                  <div key={s.segment_id} className="segment" style={isHit ? { background: "#fdf0d8" } : undefined}>
                    <div className="seg-loc">
                      p.{s.locus.page ?? page} · {s.locus.block_id ?? "—"}/{s.locus.paragraph_id ?? "—"} · 字 {s.locus.char_start ?? "—"}–{s.locus.char_end ?? "—"}
                      {isHit && <span className="chip warn" style={{ marginLeft: 6 }}>证据定位</span>}
                    </div>
                    {/* 原文始终先显示，派生层只作为第二顺序的参考 */}
                    <div className="orig" style={{ marginTop: 4, borderLeftColor: isHit ? "var(--accent)" : "var(--line-2)" }}>
                      {start != null && end != null && isHit
                        ? <>{s.text.slice(0, start)}<mark>{s.text.slice(start, end)}</mark>{s.text.slice(end)}</>
                        : s.text}
                    </div>
                    {derived && (
                      <div className="norm">
                        <span className="derived-tag warn">当前层 {derived.layer_type}</span>
                        {derived.content}
                        <div className="meta-line">上方才是可引用的原始证据；本层为派生（{derived.generated_by ?? "—"}{derived.model_version ? ` · ${derived.model_version}` : ""}）。</div>
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        <div className="stack">
          <div className="card">
            <h3>SourceCriticism 状态</h3>
            <div className="row" style={{ marginTop: 6 }}>
              <Chip value={r.criticism.authenticity_status} label={`真伪 ${r.criticism.authenticity_status}`} />
              <Chip value={r.criticism.independence_status} label={`独立性 ${r.criticism.independence_status}`} />
              <span className="chip mono muted">confidence {r.criticism.confidence.toFixed(2)}</span>
            </div>
            <div className="item-meta">同时代性：{r.criticism.contemporaneity ?? "—"}</div>
            <div className="item-meta">直接性：{r.criticism.directness ?? "—"}</div>
            <div className="row" style={{ marginTop: 4 }}>
              {(r.criticism.known_biases ?? []).map((b) => <span key={b} className="chip warn">{b}</span>)}
            </div>
            <div className="item-meta">流传偏倚：{r.criticism.survival_bias_notes ?? "—"}</div>
          </div>

          <div className="card">
            <h3>本页异文 variants <span className="chip muted">{r.variants.length}</span></h3>
            {r.variants.length === 0 ? <Empty title="本页无异文记录" /> : (
              <div className="stack">
                {r.variants.map((v) => (
                  <div key={v.variant_id} className="ev">
                    <div className="ev-head">
                      <Chip value={v.variant_type} />
                      <span className="ev-src">{v.source_title} · {v.edition ?? "—"}</span>
                      <span className="ev-loc">{v.locator_label}</span>
                    </div>
                    <div className="ev-quote">{v.variant_text}</div>
                    <div className="ev-foot">
                      {v.variant_type === "OCR_ERROR_CANDIDATE" && <span className="notice warn small">这是派生 OCR 与影像不一致，属 <b>OCR_ERROR_CANDIDATE</b>，不是古籍异文。</span>}
                      <Link className="btn sm" to={`/conflicts?variant=${v.variant_group_id}`}>异文组并排 →</Link>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          <div className="card">
            <h3>本页 locus 的 Claims <span className="chip muted">{r.claims.length}</span></h3>
            {r.claims.length === 0 ? <Empty title="本页尚无 Claim" hint="可能未跑叙事管线，或抽取未产出主张。" /> : r.claims.map((c) => (
              <div key={c.claim_id} className="item">
                <div className="item-main">
                  <div className="item-title"><Link to={`/claims/${c.claim_id}`}>{c.text}</Link></div>
                  <div className="item-meta"><Chip value={c.epistemic_status} /> <span className="mono">{c.claim_id}</span> · 置信 {c.confidence.toFixed(2)}</div>
                </div>
              </div>
            ))}
          </div>

          <div className="card">
            <h3>本页可用层</h3>
            {layers.map((l) => (
              <div key={l.layer_id} className="row" style={{ marginBottom: 4 }}>
                <button className="btn sm ghost mono" onClick={() => setLayerType(l.layer_type)}>{l.layer_type}</button>
                <span className="small">{LAYER_ZH[l.layer_type]} · {l.language}</span>
                {l.is_derived ? <span className="chip warn">派生</span> : <span className="chip ok">原始</span>}
                {l.parent_layer_id && <span className="mono small muted">← {l.parent_layer_id}</span>}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}

function LayerTraceLink({ layerId }: { layerId: string }) {
  const [open, setOpen] = useState(false);
  const st = useResource(() => api.traceLayer(layerId), [open, layerId]);
  if (!open) return <button className="btn sm ghost" onClick={() => setOpen(true)}>推导链</button>;
  return (
    <span style={{ marginLeft: 6 }}>
      <button className="btn sm ghost" onClick={() => setOpen(false)}>收起</button>
      {st.loading && <span className="small muted">读取中…</span>}
      {st.error && <span className="notice bad small">{(st.error as Error).message}</span>}
      <div className="stack" style={{ marginTop: 6 }}>
        {st.data?.chain.map((c, i) => (
          <div key={c.layer_id} className={c.derived ? "norm" : "orig small"}>
            <span className={c.derived ? "derived-tag warn" : ""}>{c.derived ? `派生第 ${i + 1} 层` : "原始层"}</span>
            <b className="mono">{c.layer_type}</b> · {c.language}
            <div>{c.excerpt}</div>
            {c.generated_by && <div className="meta-line">generated_by {c.generated_by}</div>}
          </div>
        ))}
        <div className="small muted">译文/Ocr/规范化都只是派生层；引用与证据计数只认原始层。</div>
      </div>
    </span>
  );
}
