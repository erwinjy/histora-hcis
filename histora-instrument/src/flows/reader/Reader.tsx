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

/* 纯文本源没有 TextLayer：以前 Reader 只能如实说「无可读层」，用户看不到刚导入的正文。
   这里直接读 Vault 的同源 content 出口，按 BOM / UTF-8 / GB18030 的顺序安全解码；
   解不出来就报错，不猜、不把另一份史料顶上来。客户端还会用 WebCrypto 复算 SHA256，
   与版本记录不一致时当场判红 —— 显示的是不是这份字节，由摘要说话。 */
const TEXT_EXTENSIONS = new Set(['txt', 'md', 'csv', 'tsv', 'log']);
const MAX_RENDER_BYTES = 2_000_000;

type SourceTextReading =
  | { state: 'loading' }
  | { state: 'error'; status: number | null; detail: string }
  | { state: 'ok'; text: string; encoding: string; bytes: number; shaMatch: boolean | null;
      truncated: boolean; lines: number };

function looksLikeTextFile(filename: string): boolean {
  const dot = filename.lastIndexOf('.');
  return dot >= 0 && TEXT_EXTENSIONS.has(filename.slice(dot + 1).toLowerCase());
}

function decodeSourceBytes(buffer: ArrayBuffer): { text: string; encoding: string } {
  const bytes = new Uint8Array(buffer);
  const candidates: Array<{ encoding: string; skip: number }> = [];
  if (bytes.length >= 3 && bytes[0] === 0xef && bytes[1] === 0xbb && bytes[2] === 0xbf) {
    candidates.push({ encoding: 'utf-8', skip: 3 });
  } else if (bytes.length >= 2 && bytes[0] === 0xff && bytes[1] === 0xfe) {
    candidates.push({ encoding: 'utf-16le', skip: 2 });
  } else if (bytes.length >= 2 && bytes[0] === 0xfe && bytes[1] === 0xff) {
    candidates.push({ encoding: 'utf-16be', skip: 2 });
  }
  candidates.push({ encoding: 'utf-8', skip: 0 });
  candidates.push({ encoding: 'gb18030', skip: 0 });
  let lastError = '';
  for (const candidate of candidates) {
    try {
      const text = new TextDecoder(candidate.encoding, { fatal: true })
        .decode(bytes.subarray(candidate.skip));
      return { text: text.replace(/^\uFEFF/, ''), encoding: candidate.encoding };
    } catch (error) {
      lastError = error instanceof Error ? error.message : String(error);
    }
  }
  throw new Error(`UNDECODABLE_TEXT：试过 UTF-8 / UTF-16 / GB18030 都不能安全解码（${lastError}）`);
}

function SourceText({ versionId, version }: {
  versionId: string;
  version: { filename: string; sha256: string };
}) {
  const [reading, setReading] = useState<SourceTextReading>({ state: 'loading' });
  const url = `/api/sources/versions/${encodeURIComponent(versionId)}/content`;

  useEffect(() => {
    let alive = true;
    setReading({ state: 'loading' });
    (async () => {
      try {
        const response = await fetch(url, { cache: 'no-store' });
        if (!response.ok) {
          let detail = `HTTP ${response.status}`;
          try {
            const body = await response.json() as { detail?: unknown };
            detail = JSON.stringify(body.detail ?? body).slice(0, 300);
          } catch { /* 非 JSON 错误体就保留 HTTP 状态 */ }
          if (alive) setReading({ state: 'error', status: response.status, detail });
          return;
        }
        const buffer = await response.arrayBuffer();
        let shaMatch: boolean | null = null;
        try {
          const digest = await crypto.subtle.digest('SHA-256', buffer);
          const hex = Array.from(new Uint8Array(digest))
            .map((n) => n.toString(16).padStart(2, '0')).join('');
          shaMatch = hex === version.sha256.toLowerCase();
        } catch { shaMatch = null; }
        let decoded: { text: string; encoding: string };
        try {
          decoded = decodeSourceBytes(buffer);
        } catch (error) {
          if (alive) {
            setReading({ state: 'error', status: response.status,
                         detail: error instanceof Error ? error.message : String(error) });
          }
          return;
        }
        const bytes = buffer.byteLength;
        const truncated = bytes > MAX_RENDER_BYTES;
        let text = decoded.text;
        if (truncated) {
          const sliced = new TextDecoder(decoded.encoding, { fatal: false })
            .decode(new Uint8Array(buffer).subarray(0, MAX_RENDER_BYTES));
          text = sliced.replace(/^\uFEFF/, '');
        }
        if (alive) {
          setReading({ state: 'ok', text, encoding: decoded.encoding, bytes,
                       shaMatch, truncated, lines: text.split(/\r\n|\r|\n/).length });
        }
      } catch (error) {
        if (alive) setReading({ state: 'error', status: null,
                                detail: error instanceof Error ? error.message : String(error) });
      }
    })();
    return () => { alive = false; };
  }, [url, version.sha256]);

  if (reading.state === 'loading') {
    return <p className="text-[11.5px] text-t3">正在从 Vault 读取源文件字节并按编码解码…</p>;
  }
  if (reading.state === 'error') {
    return (
      <div className="border border-line bg-sunken p-2.5 text-[11.5px] leading-relaxed">
        <p className="text-chipoppose">
          源文件正文不可读 <span className="readout">HTTP {reading.status ?? '网络失败'}</span>
        </p>
        <p className="readout mt-1 break-all text-[10.5px] text-t3">{reading.detail}</p>
        <p className="mt-1 text-t3">没有伪造 OCR / 转录层，也没有用别的史料代替。</p>
      </div>
    );
  }
  return (
    <div className="flex flex-col gap-2" style={{ writingMode: 'horizontal-tb' }}>
      <div className="flex flex-wrap items-center gap-2 border border-line bg-sunken px-2.5 py-1.5 text-[10.5px] text-t3">
        <b className="text-t2">源文件正文（不是 OCR / 转录层）</b>
        <span className="readout">编码 {reading.encoding}</span>
        <span className="readout">{reading.bytes.toLocaleString()} 字节</span>
        <span className="readout">{reading.lines.toLocaleString()} 行</span>
        <span className="readout">sha256 {version.sha256.slice(0, 8)}…{version.sha256.slice(-4)}</span>
        {reading.shaMatch === true
          ? <span className="readout text-chipsupport">客户端复算一致</span>
          : reading.shaMatch === false
            ? <span className="readout text-chipoppose">客户端复算与版本记录不一致</span>
            : <span className="readout text-t4">客户端复算不可用</span>}
        <ProvenanceTag p={{ kind: 'endpoint', ref: 'GET /api/sources/versions/{id}/content' }} />
      </div>
      {reading.shaMatch === false ? (
        <p className="text-[11.5px] text-chipoppose">
          这份字节与 SourceVersion 记录的摘要不同，下面只作为“读到的内容”展示，不能当作该版本的正文。
        </p>
      ) : null}
      {reading.truncated ? (
        <p className="text-[11px] text-chipdisputed">
          文件超过 {MAX_RENDER_BYTES.toLocaleString()} 字节，下面只显示前 {MAX_RENDER_BYTES.toLocaleString()} 字节（按字节截断，末尾可能不完整）；完整字节仍在 Vault。
        </p>
      ) : null}
      <pre className="max-h-[62vh] overflow-auto whitespace-pre-wrap break-words border border-line bg-base p-3 text-[14px] leading-[1.8] text-t1">
        {reading.text}
      </pre>
      <p className="text-[10.5px] leading-relaxed text-t4">
        该 SourceVersion 没有任何 TextLayer；此屏直接显示 Vault 源字节的解码结果，
        不生成分页、行框或 OCR 层，也不改写 Source / SourceVersion 身份。
      </p>
    </div>
  );
}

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

  /* 「主层」这个下拉以前只改一行标签和一层卡片的高亮边框，读到的正文一个字都不变 ——
     是个看着能用其实不接线的控件。现在它真的决定正文：segments[].layer_id →
     layers[].id → layers[].type。layer_id 为空（或指向不在本响应里的层）的 segment
     不属于任何层，既不能算进所选主层，也不能悄悄丢掉，所以单独成组并写明数量。 */
  const layerTypeById = useMemo(
    () => new Map((data?.layers ?? []).map((l) => [l.id, l.type])), [data]);
  const allSegments = useMemo(() => (data?.segments ?? []).filter((s) => s.content), [data]);
  const unattributed = useMemo(
    () => allSegments.filter((s) => !s.layer_id || !layerTypeById.has(s.layer_id)),
    [allSegments, layerTypeById]);
  const segments = useMemo(() => {
    if (!main) return allSegments;
    return allSegments.filter((s) => !!s.layer_id && layerTypeById.get(s.layer_id) === main);
  }, [allSegments, layerTypeById, main]);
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

  if (!data) {
    return <div className="p-3"><Panel title="底稿无数据">接口返回成功但 payload 为空；不合成任何正文。</Panel></div>;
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

        <Panel title={layerTypes.length ? '文本层' : '源文件正文'} meta={
          <span className="readout text-[10px] text-t4">
            {layerTypes.length
              ? (main ? `${segments.length} / ${allSegments.length} 段属于主层 ${main}`
                      : `${allSegments.length} 段（未按层过滤）`)
              : '该版本没有 TextLayer；下面读 Vault 源字节'}
            {unattributed.length ? ` · 未归属任何层 ${unattributed.length} 段` : ''}
          </span>}
          right={<span className="readout text-[10px] text-t3">
            {layerTypes.length ? `${main ?? '无主层'} 为主层` : '非 OCR / 转录层'}
          </span>}>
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
              {!segments.length ? (
                !allSegments.length ? (
                  !layerTypes.length && looksLikeTextFile(data.version.filename) ? (
                    <SourceText versionId={id} version={data.version} />
                  ) : (
                    <div className="text-[12px] text-gap">
                      该版本后端没有返回任何 segment 文本
                      {!layerTypes.length && !looksLikeTextFile(data.version.filename)
                        ? '；它也没有可读层，且扩展名不在文本白名单（txt/md/csv/tsv/log）——界面不猜内容类型，也不伪造层。'
                        : '。'}
                    </div>
                  )
                ) : (
                  <div className="text-[12px] text-gap">
                    主层 {main ?? '（未选）'} 下没有归属的 segment：该版本共 {allSegments.length} 段，
                    其中 {unattributed.length} 段的 layer_id 为空或指向本响应之外的层。
                  </div>
                )
              ) : null}
              {unattributed.length ? (
                <div className="mt-3 border-t border-line pt-2">
                  <div className="readout text-[10px] text-t4">
                    未归属到任何文本层的 segment（{unattributed.length} 段）—— 后端给了正文但没给可用的 layer_id，
                    不计入上面所选主层，也不隐藏。
                  </div>
                  {unattributed.map((s) => (
                    <p key={s.id} onClick={() => selectLocation(s.location_id)}
                      className="cursor-pointer text-[14px] leading-[1.8] text-t3 hover:text-t2">
                      {s.content}
                    </p>
                  ))}
                </div>
              ) : null}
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
