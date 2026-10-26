import { Link, useNavigate, useParams, useSearchParams } from 'react-router-dom';
import { Badge } from '@/components/ui/badge';
import {
  Table, TableBody, TableCell, TableHead, TableHeader, TableRow,
} from '@/components/ui/table';
import { EmptyState, GapNote, Panel, ProvenanceTag, Readout, StatusChip } from '@/components/histora/primitives';
import { api, type EvidenceRef, type FactDetail } from '@/api/client';
import { useRemote } from '@/api/live';

/* ==========================================================================
   ObjectDetail —— 从球上点进来的对象档案。
   结构即认识论结构：对象 → 证据行 → 主张/观测 → SourceLocation → Reader。
   Phase E：全部字段来自真实端点；没有的格子写「未记录 / 未计算」，不填数。
   ========================================================================== */

/** 每个类别对应的真实端点：出处标注必须与实际调用一致，不能写成通配符 */
const ENDPOINT_BY_KIND: Record<string, string> = {
  FACT_CANDIDATE: 'GET /api/fact_candidates/{id}',
  CLAIM: 'GET /api/claims/{id}',
  EVIDENCE: 'GET /api/evidence/{id}',
  ENTITY: 'GET /api/entities/{id}',
  EVENT: 'GET /api/events/{id}',
  LOCATION: 'GET /api/sources/locations/{id}',
  SOURCE: 'GET /api/sources/{id}',
  SOURCE_VERSION: 'GET /api/sources/versions/{id}',
};

const SCALARS = (o: Record<string, unknown>) =>
  Object.entries(o).filter(([, v]) => v === null || typeof v !== 'object');

const asRows = (v: unknown): Array<Record<string, unknown>> =>
  Array.isArray(v) ? v.filter((x): x is Record<string, unknown> => !!x && typeof x === 'object') : [];

const str = (v: unknown): string | null => (typeof v === 'string' && v ? v : null);
const num = (v: unknown): number | null => (typeof v === 'number' ? v : null);

/** 下钻链接带上当前作用域，否则从球体点进对象、再点进证据，已选的研究问题就丢了。 */
function useScopedObjectLink() {
  const [params] = useSearchParams();
  const rq = params.get('rq');
  return (id: string, kind: string) =>
    `/object/${id}?kind=${encodeURIComponent(kind)}${rq ? `&rq=${encodeURIComponent(rq)}` : ''}`;
}

/** 只有后端真的给了 evidence_id 才画成可点；null 就是"这条记载暂无证据行" */
function EvidenceTable({ rows, title }: { rows: Array<EvidenceRef | null>; title: string }) {
  const live = rows.filter((r): r is EvidenceRef => !!r);
  const objLink = useScopedObjectLink();
  return (
    <Panel title={`${title}（${live.length} 条）`} meta={<span className="readout text-[10px] text-t4">证据 ≠ 事实</span>}>
      {!live.length ? (
        <EmptyState kind="EMPTY_IN_DB" />
      ) : (
        <Table>
          <TableHeader>
            <TableRow>
              <TableHead>来源</TableHead><TableHead>定位</TableHead><TableHead>原文</TableHead>
              <TableHead>立场</TableHead><TableHead>置信</TableHead><TableHead>独立簇</TableHead>
            </TableRow>
          </TableHeader>
          <TableBody>
            {live.map((e, i) => (
              <TableRow key={e.evidence_id ?? `${title}-${i}`}>
                <TableCell className="max-w-[180px] truncate text-t2" title={e.source_title ?? ''}>
                  {e.source_title ?? <span className="text-gap">未记录</span>}
                </TableCell>
                <TableCell>
                  {e.evidence_id ? (
                    <Link to={objLink(e.evidence_id, 'EVIDENCE')}
                      className="readout text-[10.5px] text-link underline decoration-dotted hover:text-accentline"
                      title={e.evidence_id}>
                      {e.locator_label || '定位未记录'}
                    </Link>
                  ) : (
                    <span className="readout text-[10.5px] text-gap">
                      {e.locator_label || '无 Evidence 行'}（不可点进证据详情）
                    </span>
                  )}
                </TableCell>
                <TableCell className="original max-w-[240px] truncate text-[13px] text-t1" title={e.original_text}>
                  {e.original_text || <span className="text-gap">原文未记录</span>}
                </TableCell>
                <TableCell className="readout text-[10.5px] text-t3">{e.relation ?? '未记录'}</TableCell>
                <TableCell className="readout text-t2">{e.confidence === null || e.confidence === undefined ? '未记录' : e.confidence.toFixed(2)}</TableCell>
                <TableCell className="readout text-[10.5px] text-t3">{e.independence_cluster || '未聚类'}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
      )}
      <ProvenanceTag p={{ kind: 'endpoint', ref: 'GET /api/fact_candidates/{id} → supporting_evidence[]' }} />
    </Panel>
  );
}

function FactView({ fact }: { fact: FactDetail }) {
  const provenance = fact.provenance as Record<string, unknown>;
  const objLink = useScopedObjectLink();
  return (
    <div className="flex min-w-0 flex-col gap-3">
      <Panel title={fact.statement} meta={<span className="readout text-[10px] text-t4">{fact.id}</span>}>
        <div className="grid grid-cols-4 gap-3">
          <Readout label="判定档" value={fact.status}
            provenance={{ kind: 'endpoint', ref: 'GET /api/fact_candidates/{id} → status' }} size="md" />
          <Readout label="系统置信" value={fact.confidence ?? '未记录'}
            provenance={{ kind: 'derived', ref: 'FactCandidate.confidence（系统评估，非历史真值概率）' }} size="md" />
          <Readout label="原始记载" value={fact.raw_source_count ?? '未记录'} unit="条"
            provenance={{ kind: 'derived', ref: 'object_json.raw_claim_count' }} size="md" />
          <Readout label="独立簇" value={fact.independent_cluster_count ?? '未记录'} unit="个"
            provenance={{ kind: 'derived', ref: 'CoverageEngine.cluster_index' }} size="md" />
        </div>
        <p className="mt-3 text-[11.5px] leading-relaxed text-t3">
          {fact.banner}<br />
          重算于 {fact.last_recalculated_at ?? '未记录'} · 方法版本 {fact.method_version ?? '未记录'} ·
          缺失态 {fact.missingness ?? '未记录'} · 冲突组 {(fact.conflict_groups ?? []).length} 个
        </p>
      </Panel>

      <EvidenceTable title="支持证据" rows={fact.supporting_evidence ?? []} />
      <EvidenceTable title="反证（不可折叠进支持）" rows={fact.contradicting_evidence ?? []} />

      <Panel title="主张 CLAIM" meta={<span className="readout text-[10px] text-t4">≠ 事实</span>}>
        {!(fact.claims ?? []).length ? <EmptyState kind="EMPTY_IN_DB" /> : (
          <Table>
            <TableHeader>
              <TableRow>
                <TableHead>主词</TableHead><TableHead>谓词</TableHead><TableHead>认识论状态</TableHead>
                <TableHead>置信</TableHead><TableHead>来源</TableHead><TableHead>定位</TableHead>
              </TableRow>
            </TableHeader>
            <TableBody>
              {asRows(fact.claims).map((c) => {
                const claimId = str(c.claim_id);
                return (
                <TableRow key={claimId ?? ''}>
                  <TableCell className="text-t1">{str(c.subject_ref) ?? <span className="text-gap">未解析</span>}</TableCell>
                  <TableCell className="text-t2">{str(c.predicate) ?? '未记录'}</TableCell>
                  <TableCell><StatusChip status={(c.epistemic_status as never) ?? 'UNKNOWN'} shape="claim" /></TableCell>
                  <TableCell className="readout text-t2">{num(c.confidence)?.toFixed(2) ?? '未记录'}</TableCell>
                  <TableCell className="max-w-[180px] truncate text-t3">{str(c.source_title)}</TableCell>
                  <TableCell>
                    {claimId ? (
                      <Link to={objLink(claimId, 'CLAIM')}
                        className="readout text-[10.5px] text-link underline decoration-dotted hover:text-accentline">
                        {str(c.locator_label) ?? '定位未记录'}
                      </Link>
                    ) : (
                      <span className="readout text-[10.5px] text-gap" title="后端这一行没有 claim_id，点进去只会得到 404">
                        {str(c.locator_label) ?? '定位未记录'}（无 claim_id，不可点）
                      </span>
                    )}
                  </TableCell>
                </TableRow>
                );
              })}
            </TableBody>
          </Table>
        )}
      </Panel>

      <Panel title="来源独立性">
        {(fact.independent_clusters ?? []).length ? (
          <div className="flex flex-col gap-1.5 text-[12px]">
            {asRows(fact.independent_clusters).map((cluster) => (
              <div key={str(cluster.cluster_id)} className="flex flex-col gap-1 border border-line bg-sunken px-2.5 py-1.5">
                <div className="flex items-center gap-3">
                  <Badge variant="outline" className="readout border-line-strong text-t2">簇 {str(cluster.cluster_id)?.slice(0, 8)}</Badge>
                  <span className="text-t1">{str(cluster.label)}</span>
                </div>
                {asRows(cluster.members).map((m, i) => (
                  <div key={i} className="flex items-center gap-2 pl-3 text-[11px] text-t3">
                    <span className="truncate">{str(m.source_title) ?? str(m.source_id)}</span>
                    <span className="readout ml-auto text-[10.5px]">{str(m.relation) ?? '关系未记录'} · {str(m.status)}</span>
                  </div>
                ))}
              </div>
            ))}
            <p className="mt-1 text-[11px] text-t3">
              同文两见不等于两重印证：<b className="text-t2">独立性优先于数量</b>。
            </p>
          </div>
        ) : <GapNote id="G-EV1" />}
      </Panel>

      <Panel title="抽取与派生出处">
        <dl className="grid grid-cols-[110px_minmax(0,1fr)] gap-y-1.5 text-[11.5px]">
          <dt className="text-t4">ExtractionRun</dt><dd className="font-mono text-[10.5px] text-t2">{str(provenance.extraction_run_id) ?? '无'}</dd>
          <dt className="text-t4">模型</dt><dd className="text-t2">{str(provenance.model_name) ?? <span className="text-gap">未记录（规则/引擎抽取）</span>}</dd>
          <dt className="text-t4">模型版本</dt><dd className="text-t2">{str(provenance.model_version) ?? '未记录'}</dd>
          <dt className="text-t4">提示版本</dt><dd className="text-t2">{str(provenance.prompt_version) ?? <span className="text-gap">未记录</span>}</dd>
          <dt className="text-t4">规则版本</dt><dd className="text-t2">{str(provenance.rule_version) ?? '未记录'}</dd>
          <dt className="text-t4">派生时刻</dt><dd className="text-t2">{str(provenance.created_at) ?? '未记录'}</dd>
        </dl>
        {str(provenance.note) ? <p className="mt-2 text-[11px] text-gap">{str(provenance.note)}</p> : null}
        <p className="mt-2 text-[11px] leading-relaxed text-t3">
          推翻条件（系统声明，不是史料句子）：<br />
          {(fact.falsification_notes ?? []).map((note, i) => <span key={i} className="block">{note}</span>)}
        </p>
      </Panel>
    </div>
  );
}

function GenericView({ data, kind, id }: { data: Record<string, unknown>; kind: string; id: string }) {
  return (
    <div className="flex min-w-0 flex-col gap-3">
      <Panel title={`${kind} ${id}`} meta={<span className="readout text-[10px] text-t4">GET 真实响应字段</span>}>
        <Table>
          <TableHeader>
            <TableRow><TableHead>字段</TableHead><TableHead>值</TableHead></TableRow>
          </TableHeader>
          <TableBody>
            {SCALARS(data).map(([k, v]) => (
              <TableRow key={k}>
                <TableCell className="readout text-[10.5px] text-t3">{k}</TableCell>
                <TableCell className="text-t1">{v === null ? <span className="text-gap">未记录</span> : String(v)}</TableCell>
              </TableRow>
            ))}
          </TableBody>
        </Table>
        <p className="mt-2 text-[11px] text-t3">
          嵌套结构（列表/对象）在此不逐一展开：{Object.keys(data).filter((k) => typeof data[k] === 'object').join(' · ') || '无'}
        </p>
      </Panel>
    </div>
  );
}

export function ObjectDetail() {
  const { id = '' } = useParams();
  const [params] = useSearchParams();
  const kind = params.get('kind') ?? 'UNKNOWN';
  const nav = useNavigate();

  const rqId = params.get('rq');
  const withScope = (extra?: Record<string, string>) => {
    const q = new URLSearchParams();
    if (rqId) q.set('rq', rqId);
    for (const [k, v] of Object.entries(extra ?? {})) q.set(k, v);
    const s = q.toString();
    return s ? `/?${s}` : '/';
  };

  const remote = useRemote<Record<string, unknown>>(() => {
    switch (kind) {
      case 'FACT_CANDIDATE': return api.fact(id) as unknown as Promise<Record<string, unknown>>;
      case 'CLAIM': return api.claim(id) as unknown as Promise<Record<string, unknown>>;
      case 'EVIDENCE': return api.evidence(id) as unknown as Promise<Record<string, unknown>>;
      case 'ENTITY': return api.entity(id) as unknown as Promise<Record<string, unknown>>;
      case 'EVENT': return api.event(id) as unknown as Promise<Record<string, unknown>>;
      case 'LOCATION': return api.location(id) as unknown as Promise<Record<string, unknown>>;
      case 'SOURCE': return api.source(id) as unknown as Promise<Record<string, unknown>>;
      case 'SOURCE_VERSION': return api.sourceVersion(id) as unknown as Promise<Record<string, unknown>>;
      default: return Promise.reject(new Error(`NO_ENDPOINT_FOR_KIND:${kind}`));
    }
  }, [kind, id]);

  if (!id) {
    return <div className="p-3"><EmptyState kind="NOT_QUERIED" /></div>;
  }

  if (remote.state === 'loading') return <div className="p-3 text-[12px] text-t3">正在读取 {kind} {id} 的真实记录…</div>;

  if (remote.state === 'error') {
    return (
      <div className="p-3">
        <Panel title={`${kind} ${id} 不可读`}>
          <p className="text-[11.5px] text-gap">
            {remote.code ?? 'ERROR'} · HTTP {remote.status ?? '网络失败'}
          </p>
          <p className="mt-1 text-[11.5px] text-t3">{remote.detail}</p>
          <p className="mt-2 text-[11px] text-t3">
            界面不显示推测内容。该对象的真实 id 是 <span className="font-mono">{id}</span>；
            如端点存在但形状不符，请记入 Contract Gap。
          </p>
          <button type="button" onClick={() => nav(withScope())} className="readout mt-3 border border-line-strong px-2.5 py-1.5 text-[11.5px] text-t2">
            ← 回到球体
          </button>
        </Panel>
      </div>
    );
  }

  const data = remote.data ?? {};
  const status = str(data.status) ?? str((data.evidence as Record<string, unknown> | undefined)?.evidence_type) ?? 'UNKNOWN';

  return (
    <div className="flex flex-col gap-3 p-3">
      <header className="panel-l1 flex items-center gap-3 px-3 py-2">
        <nav className="flex items-center gap-2 text-[11.5px] text-t3">
          <Link to={withScope()} className="text-accentline hover:underline">SPHERE</Link>
          <span className="text-edgeweak">›</span>
          <span>{kind}</span>
          <span className="text-edgeweak">›</span>
          <span className="truncate font-mono text-[10.5px] text-t2" title={id}>{id}</span>
        </nav>
        <div className="ml-auto flex items-center gap-2">
          <StatusChip status={status as never} shape={kind.toLowerCase()} />
          <ProvenanceTag p={{ kind: 'endpoint', ref: ENDPOINT_BY_KIND[kind] ?? `无端点：${kind}` }} />
        </div>
      </header>

      <div className="grid grid-cols-[minmax(0,1fr)_360px] gap-3">
        {kind === 'FACT_CANDIDATE' ? <FactView fact={data as unknown as FactDetail} />
          : <GenericView data={data} kind={kind} id={id} />}

        <aside className="flex flex-col gap-3">
          <Panel title="不可计算的三块">
            <div className="flex flex-col gap-2">
              <GapNote id="G-C1" />
              <GapNote id="G-S1" />
              <GapNote id="G-M1" />
            </div>
          </Panel>
          <Panel title="下一步">
            <div className="flex flex-col gap-1.5">
              <button type="button"
                onClick={() => nav(rqId ? `/rq/${rqId}` : '/rq')}
                className="readout border border-line-strong px-2.5 py-1.5 text-left text-[11.5px] text-t2 hover:border-accentline hover:text-t1">
                {rqId ? '送回研究问题' : '去选择研究问题（当前作用域未记录）'}
              </button>
              {/* focus 让球体真的聚焦到这一行，rq 让作用域不丢。
                  只跳 `/` 的话，标签承诺的两件事一件都没做。 */}
              <Link to={withScope({ focus: id })}
                className="readout border border-line-strong px-2.5 py-1.5 text-[11.5px] text-t2 hover:border-accentline hover:text-t1">
                ← 回到球体并定位此节点
              </Link>
            </div>
          </Panel>
        </aside>
      </div>
    </div>
  );
}
