import { useEffect, useMemo, useState } from 'react';
import { Link, useParams, useSearchParams } from 'react-router-dom';
import { Badge } from '@/components/ui/badge';
import { GapNote, LayerTag, Panel, ProvenanceTag, StatusChip } from '@/components/histora/primitives';
import { api, precisionOf, regionsOf, type ReaderPayload } from '@/api/client';
import { useRemote } from '@/api/live';
import { cn } from '@/lib/utils';

/* ==========================================================================
   Reader —— 古籍阅读器：五层物理隔离 + 句上反查 + 异文 apparatus。
   Phase E：段落/主张/异文/纪年/度量全部来自 GET /api/sources/{v}/reader；
   影印像素在 G-R1 之下仍不可得 ⇒ 只留结构占位；有真实 bbox 才画行框，没有就写"无版面坐标"。
   ========================================================================== */

const LAYER_NOTE: Record<string, string> = {
  ORIGINAL_IMAGE: '不可变底稿',
  OCR: '派生 · 识别层',
  TRANSCRIPTION: '转录层',
  NORMALIZED_TEXT: '规范派生 · 不可单独引用',
  TRANSLATION: '翻译派生',
  MODERN_LANGUAGE_EXPLANATION: '今译派生',
};

export function Reader() {
  const { id = '' } = useParams();
  const [params, setParams] = useSearchParams();
  const focused = params.get('loc');
  const [main, setMain] = useState<string | null>(null);
  const [showBbox, setShowBbox] = useState(true);
  const [vertical, setVertical] = useState(true);

  const remote = useRemote<ReaderPayload>(() => api.reader(id), [id]);
  const data = remote.data;

  const layerTypes = data?.layer_types_available ?? [];
  useEffect(() => {
    if (layerTypes.length && !layerTypes.includes(main ?? '')) setMain(layerTypes[0]);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [layerTypes.join(','), id]);

  const segments = useMemo(() => (data?.segments ?? []).filter((s) => s.content), [data]);
  const locationById = useMemo(() => new Map((data?.locations ?? []).map((l) => [l.id, l])), [data]);
  const activeLocation = focused && locationById.has(focused) ? locationById.get(focused) ?? null : null;
  const claimsHere = useMemo(
    () => (data?.claims ?? []).filter((c) => !activeLocation || c.location_id === activeLocation.id),
    [data, activeLocation],
  );
  const variantsHere = useMemo(
    () => (data?.variants ?? []).filter((v) => !activeLocation || v.location_id === activeLocation.id),
    [data, activeLocation],
  );
  // reader 的 dates[] 没有 location_id：只能按"版本级"呈现，界面不得假装它是本行的换算
  const versionDates = useMemo(() => (data?.dates ?? []).slice(0, 8), [data]);
  const regions = activeLocation ? regionsOf(activeLocation.locator) : [];
  const precision = activeLocation
    ? precisionOf(activeLocation.locator, activeLocation ?? {})
    : null;

  /* §5 原件字节：page_image 现在只给同源 content_url。这里先用一次 Range 探测问
     "服务器到底能不能给字节"，拿到了才画原件；拿不到就明说不可读取。
     不探测就直接挂 <img>，浏览器 404 时页面会留一个破图 —— 那是"看起来有"的假象。 */
  const image = data?.page_image ?? null;
  const contentUrl = image?.content_url ?? null;
  const [bytes, setBytes] = useState<{ state: 'idle' | 'checking' | 'available' | 'unavailable'; status: number | null }>(
    { state: 'idle', status: null },
  );
  useEffect(() => {
    if (!contentUrl) {
      setBytes({ state: 'idle', status: null });
      return;
    }
    let alive = true;
    setBytes({ state: 'checking', status: null });
    fetch(contentUrl, { headers: { Range: 'bytes=0-0' } })
      .then((r) => alive && setBytes({
        state: r.status === 200 || r.status === 206 ? 'available' : 'unavailable',
        status: r.status,
      }))
      .catch(() => alive && setBytes({ state: 'unavailable', status: null }));
    return () => { alive = false; };
  }, [contentUrl]);

  /* 像素叠加只在"能真算出位置"时才画：底页必须是 <img>（尺寸由浏览器知道），
     且坐标是归一化值。OCR 行框用的是页面像素坐标，而端点没给底页宽高 ⇒
     按比例叠就是猜，宁可不画。 */
  const drawable = image?.kind === 'image'
    && regions.length > 0
    && regions.every((r) => r.box.every((v) => v >= 0 && v <= 1));

  if (!id) {
    return <div className="p-3"><Panel title="缺少版本 id">路由 <code className="readout">/reader/:version_id</code> 需要真实的 SourceVersion 主键。</Panel></div>;
  }
  if (remote.state === 'loading') return <div className="p-3 text-[12px] text-t3">正在读取底稿 {id.slice(0, 8)}… 的真实层</div>;
  if (remote.state === 'error') {
    return (
      <div className="p-3">
        <Panel title="底稿不可读">
          <p className="text-[11.5px] text-gap">GET /api/sources/{'{id}'}/reader → HTTP {remote.status ?? '网络失败'} · {remote.code ?? '—'}</p>
          <p className="mt-1 text-[11.5px] text-t3">{remote.detail}</p>
        </Panel>
      </div>
    );
  }

  const selectLocation = (locationId: string) => {
    const next = new URLSearchParams(params);
    next.set('loc', locationId);
    setParams(next, { replace: false });
  };

  const criticism = (data?.criticism ?? {}) as Record<string, unknown>;
  const genealogy = (data?.genealogy ?? {}) as Record<string, unknown>;

  return (
    <div className="flex h-full flex-col gap-3 p-3">
      <header className="panel-l1 flex flex-wrap items-center gap-3 px-3 py-2">
        <nav className="flex items-center gap-2 text-[11.5px] text-t3">
          <Link to="/" className="text-accentline hover:underline">SPHERE</Link>
          <span className="text-edgeweak">›</span>
          <span className="text-t2">{data?.version.filename ?? id}</span>
        </nav>
        <div className="readout flex flex-wrap items-center gap-2 text-[10.5px] text-t3">
          <span title={data?.version.sha256 ?? ''}>sha256 {data?.version.sha256?.slice(0, 8)}…{data?.version.sha256?.slice(-4)}</span>
          <Badge variant="outline" className="border-line-strong text-chipunknown">privacy {data?.version.privacy_class ?? '未记录'}</Badge>
          <span>license {data?.version.license ?? '未记录'}</span>
          <span>edition {data?.version.edition ?? '未记录'}</span>
          <ProvenanceTag p={{ kind: 'endpoint', ref: 'GET /api/sources/{version_id}/reader' }} />
        </div>
        <div className="ml-auto flex items-center gap-1.5">
          <button type="button" onClick={() => setVertical((v) => !v)}
            className="readout border border-line-strong px-2 py-1 text-[11px] text-t2 hover:border-accentline hover:text-t1">
            {vertical ? '竖排' : '横排'}
          </button>
          <button type="button" onClick={() => setShowBbox((v) => !v)} aria-pressed={showBbox}
            className={cn('readout border px-2 py-1 text-[11px]', showBbox ? 'border-accentline text-accentline' : 'border-line-strong text-t3')}>
            行框
          </button>
          <select value={main ?? ''} onChange={(e) => setMain(e.target.value)}
            className="readout border border-line-strong bg-raised px-2 py-1 text-[11px] text-t2">
            {layerTypes.length ? layerTypes.map((t) => <option key={t} value={t}>主层 {t}</option>)
              : <option value="">无可读层</option>}
          </select>
        </div>
      </header>

      <div className="grid min-h-0 flex-1 grid-cols-[300px_minmax(0,1fr)_360px] gap-3">
        <Panel title="ORIGINAL_IMAGE 影印" bodyClassName="p-0"
          right={<span className="readout text-[10px] text-t4">不可变</span>}>
          <div className="relative m-2.5 h-[420px] border border-dashed border-edge/70 bg-sunken">
            {image && bytes.state === 'available' && contentUrl ? (
              image.kind === 'pdf' ? (
                <iframe title="原始 PDF 字节（同源出口）" src={contentUrl + '#page=' + (image.page ?? 1)}
                  className="absolute inset-0 h-full w-full border-0 bg-canvas" />
              ) : (
                <img src={contentUrl} alt="原始影印图像（同源出口）"
                  className="absolute inset-0 h-full w-full object-contain" />
              )
            ) : (
              <div className="absolute inset-0 grid place-items-center px-4 text-center">
                <div>
                  <div className="readout text-[11px] text-gap">
                    {image ? '原始影印当前不可读取' : '底稿像素不可得'}
                  </div>
                  <p className="mt-1 text-[11px] leading-relaxed text-t3">
                    {bytes.state === 'checking' ? (
                      <>正在按 <code className="readout text-[10.5px]">Range: bytes=0-0</code> 探测原件字节出口…</>
                    ) : image ? (
                      <>原件出口 <code className="readout text-[10.5px]">{contentUrl}</code> 实测 HTTP{' '}
                        <b className="text-t2">{bytes.status ?? '不可达'}</b>；
                        {image.privacy_class === 'LOCAL_ONLY'
                          ? ' 该版本 privacy_class=LOCAL_ONLY，非本机客户端一律拒读。'
                          : ' 库里可能没有这个文件（410）或路径越界（403）。'}
                        <b className="text-t2"> 此处不放假扫描图。</b>
                      </>
                    ) : (
                      <>该 SourceVersion 的 <code className="readout text-[10.5px]">page_image</code> 为空：
                        库里这个版本不是影印/PDF 原件（例如纯文本或结构化数据集）。
                        <b className="text-t2"> 不画伪影印页。</b>
                      </>
                    )}
                  </p>
                  {image ? (
                    <p className="mt-1 readout text-[10px] text-t4">
                      kind {image.kind} · mime {image.mime_type ?? '未记录'} · privacy {image.privacy_class ?? '未记录'}
                    </p>
                  ) : null}
                </div>
              </div>
            )}
            {image && bytes.state === 'available' ? (
              <div className="absolute inset-x-0 bottom-0 readout px-2 py-1 text-[9.5px] text-t4 bg-void/80">
                原件字节 · sha256 {image.sha256.slice(0, 8)} · {image.kind === 'pdf' ? `第 ${image.page ?? 1} 页（浏览器自带渲染）` : '图像原件'}
                {image.note ? ' · ' + image.note : ''}
              </div>
            ) : null}
            {showBbox && activeLocation ? (
              drawable ? (
                regions.map((r, i) => (
                  <div key={i}
                    style={{ left: `${r.box[0] * 100}%`, top: `${r.box[1] * 100}%`,
                             width: `${(r.box[2] - r.box[0]) * 100}%`,
                             height: `${(r.box[3] - r.box[1]) * 100}%` }}
                    className="absolute border-2 border-accentline shadow-[0_0_0_3px_var(--selection)]"
                    title={`归一化版面框 · ${r.space} · 置信 ${r.confidence ?? '未记录'}`} />
                ))
              ) : regions.length ? (
                <div className="absolute inset-x-2 bottom-2 readout text-[10px] text-chipobserve">
                  该定位带 {regions.length} 个真实版面框（坐标空间 {regions[0].space}），
                  但底页宽高没有随端点给出 ⇒ <b className="text-t2">不做像素叠加</b>，框只按数据列在下面
                </div>
              ) : (
                <div className="absolute inset-x-2 bottom-2 readout text-[10px] text-gap">
                  精确图像区域未记录（locator 里既无 bbox 也无 ocr_boxes）⇒ 只定位到{' '}
                  {precision ?? (activeLocation.page ? `p.${activeLocation.page}` : '版本级')}，不估 bbox
                </div>
              )
            ) : null}
            {showBbox && activeLocation && regions.length && !drawable ? (
              <ul className="absolute inset-x-1.5 top-1.5 flex max-h-[46%] flex-col gap-0.5 overflow-auto readout text-[9.5px] text-t3">
                {regions.slice(0, 6).map((r, i) => (
                  <li key={i} className="border border-line bg-void/85 px-1.5 py-0.5">
                    [{r.box.map((n) => Math.round(n)).join(', ')}] {r.space}
                    {r.confidence !== null ? ` · conf ${r.confidence.toFixed(4)}` : ' · conf 未记录'}
                    {r.text ? ` · “${r.text.slice(0, 18)}”` : ''}
                  </li>
                ))}
              </ul>
            ) : null}
            <div className="absolute right-1.5 top-1.5 readout text-[9.5px] text-t4">版心（结构示意）</div>
          </div>
          <div className="px-2.5 pb-2.5 text-[10.5px] leading-relaxed text-t3">
            版面框只在<b className="text-t2">locator 真带坐标</b>时列出，且只有能算出位置时才叠加绘制；
            本版本实测 {(data?.locations ?? []).filter((l) => regionsOf(l.locator).length).length} /{' '}
            {data?.locations.length ?? 0} 个定位带版面框。
          </div>
        </Panel>

        <Panel title="文本层" meta={<span className="readout text-[10px] text-t4">{segments.length} 段（后端 segments）</span>}
          right={<span className="readout text-[10px] text-t3">{main ?? '无主层'} 为主层</span>}>
          <div className={cn('flex gap-4', vertical ? 'flex-row-reverse justify-center' : 'flex-col')}>
            <div className={cn('max-h-[62vh] overflow-auto', vertical ? 'vertical' : 'flex flex-col', 'gap-3 pr-1')}>
              {segments.map((s) => {
                const here = !!activeLocation && s.location_id === activeLocation.id;
                return (
                  <p key={s.id} onClick={() => selectLocation(s.location_id)}
                    className={cn('cursor-pointer text-[16px] leading-[1.9] transition-colors duration-[var(--dur-fast)]',
                      here ? 'text-accentline' : 'text-t1 hover:text-t2')}
                    style={here ? { textShadow: '0 0 12px var(--selection)' } : undefined}>
                    {typeof s.metadata?.char_start === 'number' ? (
                      <span className="readout me-2 text-[10px] text-t4">
                        {s.metadata.char_start}-{typeof s.metadata?.char_end === 'number' ? s.metadata.char_end : '?'}
                      </span>
                    ) : null}
                    {s.content}
                    {!locationById.get(s.location_id)?.page ? <span className="readout ms-2 text-[10px] text-gap">无页码</span> : null}
                  </p>
                );
              })}
              {!segments.length ? <div className="text-[12px] text-gap">该版本后端没有返回任何 segment 文本。</div> : null}
            </div>
            <div className="flex w-[132px] shrink-0 flex-col gap-1.5">
              {(data?.layers ?? []).length ? (
                Array.from(new Map((data?.layers ?? []).map((l) => [l.type, l])).values()).map((l) => (
                  <div key={l.type} className={cn('border px-2 py-1', l.type === main ? 'border-accentline/60' : 'border-line')}>
                    <LayerTag layer={l.type as never} confidence={l.confidence ?? undefined} />
                    <div className="readout mt-0.5 text-[9.5px] text-t4">
                      {LAYER_NOTE[l.type] ?? '派生层'} · {l.generated_by ?? '生成者未记录'}
                      {l.model_version ? ` · ${l.model_version}` : ''}
                    </div>
                    <div className="readout text-[9px] text-t4">{(data?.layers ?? []).filter((x) => x.type === l.type).length} 层实例</div>
                  </div>
                ))
              ) : <div className="text-[10.5px] text-gap">该版本没有 TextLayer 行</div>}
            </div>
          </div>
        </Panel>

        <aside className="flex min-h-0 flex-col gap-3 overflow-auto">
          <Panel title="句上反查" meta={<span className="readout text-[10px] text-t4">≤2 击回指</span>}>
            {activeLocation ? (
              <div className="flex flex-col gap-2">
                <div className="readout flex flex-wrap items-center gap-2 text-[10.5px] text-t3">
                  <span>{activeLocation.page ? `p.${activeLocation.page} · ` : ''}{activeLocation.block_id ?? ''}
                    {activeLocation.char_start !== null ? ` · char ${activeLocation.char_start}–${activeLocation.char_end}` : ''}
                    {!activeLocation.page && !activeLocation.block_id && activeLocation.char_start === null ? '定位仅到版本级' : ''}
                  </span>
                  <span className="font-mono text-[10px] text-t4">{activeLocation.id}</span>
                  <ProvenanceTag p={{ kind: 'endpoint', ref: 'GET /api/sources/locations/{id}' }} />
                </div>
                <div className="readout text-[10.5px] text-t3">
                  本定位上命中主张 {claimsHere.length} 条
                </div>
                {claimsHere.length ? (
                  <ul className="flex flex-col gap-1 text-[11.5px]">
                    {claimsHere.slice(0, 12).map((c) => (
                      <li key={c.id} className="flex items-start gap-2 border border-line bg-sunken px-2 py-1">
                        <StatusChip status={c.epistemic_status as never} shape="claim" />
                        <span className="min-w-0 flex-1">
                          <span className="text-t2">{c.subject ?? '（主语未解析）'} · {c.predicate ?? '（谓词未记录）'}</span>
                          <span className="readout ms-2 text-[10px] text-t3">conf {c.confidence.toFixed(2)}</span>
                          <Link to={`/object/${c.id}?kind=CLAIM`} className="readout ms-2 block text-[10.5px] text-link hover:underline">
                            主张对象 →
                          </Link>
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : <p className="text-[11.5px] text-t3">该定位上没有命中任何主张。</p>}
                {versionDates.length ? (
                  <div className="flex flex-col gap-1 text-[11px]">
                    <span className="readout text-[10px] text-gap">
                      本版本纪年换算 {versionDates.length} 条（版本级：后端 dates[] 不带 location_id，无法归到本行）
                    </span>
                    {versionDates.map((d) => (
                      <div key={d.id} className="border border-line bg-base px-2 py-1">
                        <span className="original text-[13px] text-t1">{d.original}</span>
                        <span className="readout ms-2 text-[10px] text-t2">{(d.normalized ?? []).join(' … ') || '未换算'}</span>
                        <span className="readout ms-2 text-[10px] text-t3">{d.rule ?? '规则未记录'}</span>
                      </div>
                    ))}
                  </div>
                ) : null}
              </div>
            ) : (
              <p className="text-[11.5px] text-t3">点左页任一行以反查（URL 的 <code className="readout">?loc=</code> 即反向高亮锚点）。</p>
            )}
          </Panel>

          <Panel title={`异文 apparatus（本定位 ${variantsHere.length} 条 / 全版本 ${data?.variants.length ?? 0} 条）`}>
            <div className="flex flex-col gap-1.5">
              {(activeLocation ? variantsHere : (data?.variants ?? []).slice(0, 8)).map((v) => (
                <div key={v.id} className="border border-line bg-sunken px-2.5 py-1.5">
                  <div className="flex items-center gap-2">
                    <span className="readout text-[10px] text-t4">{v.group?.slice(0, 8) ?? '无组'}</span>
                    <Badge variant="outline" className="readout border-line-strong text-chipinferred">{v.type ?? '未分类'}</Badge>
                    <span className="readout ml-auto text-[10.5px] text-t3">conf {v.confidence?.toFixed(2) ?? '未记录'}</span>
                  </div>
                  <div className="original mt-1 text-[13.5px] text-t1">{v.text ?? '（异文文本为空）'}</div>
                </div>
              ))}
              {!data?.variants.length ? <Emptyish /> : null}
            </div>
          </Panel>

          <Panel title="来源批评与家谱">
            <dl className="grid grid-cols-[86px_minmax(0,1fr)] gap-y-1.5 text-[11.5px]">
              <dt className="text-t4">真伪</dt><dd className="text-t1">{String(criticism.authenticity_status ?? '未评估')}</dd>
              <dt className="text-t4">独立性</dt><dd className="text-t1">{String(criticism.independence_status ?? '未聚类')}</dd>
              <dt className="text-t4">偏向观测</dt>
              <dd className="text-t2">
                {Array.isArray(criticism.known_biases) && criticism.known_biases.length
                  ? (criticism.known_biases as Array<Record<string, unknown>>).slice(0, 4)
                      .map((b, i) => <div key={i}>{String(b.bias)} · 观测词次 {String(b.observed_terms ?? '未记录')}</div>)
                  : '未记录'}
              </dd>
              <dt className="text-t4">家谱</dt>
              <dd className="text-t2">
                {String(genealogy.status ?? '未计算')} · 原始 {String(genealogy.raw_source_count ?? '—')} /
                独立簇 {String(genealogy.independent_cluster_count ?? '—')}
              </dd>
            </dl>
            <ProvenanceTag p={{ kind: 'endpoint', ref: 'reader → criticism / genealogy' }} />
          </Panel>

          <GapNote id="G-R1" />
          <GapNote id="G-J1" />
        </aside>
      </div>
    </div>
  );
}

function Emptyish() {
  return <p className="text-[11px] text-t3">后端该版本没有 TextualVariant 行（不是"没有异文"，是未检出）。</p>;
}
