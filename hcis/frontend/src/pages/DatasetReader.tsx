/**
 * Dataset Reader (spec 09 §Dataset Reader).
 * sheet selector · raw table · parsed schema · Observation count · unresolved
 * time/place/unit · clicking an Observation jumps to its sheet/row/cell.
 */
import { useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { useResource } from "../hooks";
import type { Observation } from "../types";
import { Chip, Empty, ErrorState, EvidenceCard, Loading, MockFlag, OrigDate, OrigQuantity, PageHead } from "../ui";

export default function DatasetReader() {
  const { versionId = "SV-005" } = useParams();
  const [sp, setSp] = useSearchParams();
  const [sheet, setSheet] = useState(sp.get("sheet") ?? "");
  const focusCell = sp.get("cell");
  const focusObs = sp.get("obs");
  const [picked, setPicked] = useState<Observation | null>(null);

  const ds = useResource(() => api.getDataset(versionId), [versionId]);
  const obs = useResource(() => api.getObservations(versionId, 1), [versionId]);

  const activeSheet = sheet || ds.data?.sheets[0]?.name || "";
  const observations = (obs.data ?? []).filter((o) => !activeSheet || o.sheet === activeSheet || ds.data?.sheets.length === 0);
  const focused = useMemo(() => {
    if (focusObs) return observations.find((o) => o.observation_id === focusObs) ?? null;
    if (focusCell) return observations.find((o) => o.locator.cell === focusCell) ?? null;
    return null;
  }, [observations, focusObs, focusCell]);

  if (ds.loading) return <Loading label={`解析 ${versionId} 表格结构…`} />;
  if (ds.error) return <><MockFlag /><ErrorState error={ds.error} onRetry={ds.reload} /></>;
  const d = ds.data!;
  const notTabular = d.sheets.length === 0;

  const setFocus = (o: Observation) => {
    setPicked(o);
    const n = new URLSearchParams(sp);
    n.set("sheet", o.sheet);
    n.set("cell", o.locator.cell ?? "");
    n.set("obs", o.observation_id);
    setSp(n);
  };

  return (
    <div>
      <MockFlag />
      <PageHead
        title={<>数据集视图 <span className="mono muted">{versionId}</span></>}
        sub={<span>
          Observation <b>{d.observation_count}</b> ·{" "}
          未解析时间 <button className="btn sm ghost" onClick={() => setSheet(d.sheets[0]?.name ?? "")}>{d.unresolved.time}</button> ·{" "}
          未解析地点 <span className="chip warn">{d.unresolved.place}</span> ·{" "}
          未解析单位 <span className="chip warn">{d.unresolved.unit}</span>
          {" — "}未解析项保持未解析，不会被填成假值。
        </span>}
        right={<Link className="btn sm" to={`/reader/${versionId}`}>影像/文本层视图</Link>}
      />

      {notTabular && <div className="notice warn">该 SourceVersion 不是表格型材料：数据集视图无 sheet 可显示。请改用 Reader。这不是错误，也不是空库。</div>}

      {!notTabular && (
        <div className="card row" style={{ marginBottom: 12 }}>
          <b>Sheet：</b>
          {d.sheets.map((s) => (
            <button key={s.name} className={`btn sm${s.name === activeSheet ? " primary" : ""}`} onClick={() => { setSheet(s.name); setPicked(null); }}>
              {s.name} <span className="badge mono">{s.row_count}×{s.column_count}</span>
            </button>
          ))}
          <span className="spacer" />
          <span className="small muted">当前表 {d.table_preview.total_rows} 行（预览 {d.table_preview.rows.length} 行）</span>
        </div>
      )}

      <div className="cols side">
        <div className="stack">
          <div className="card">
            <h3>原始表格 raw table</h3>
            <div className="small muted">单元格值按原文显示；命中单元格高亮（Observation → cell 的反向定位）。</div>
            <div className="scroll-x" style={{ marginTop: 8 }}>
              <table className="t">
                <thead><tr>{d.table_preview.header.map((h) => <th key={h}>{h}</th>)}</tr></thead>
                <tbody>
                  {d.table_preview.rows.map((row, i) => {
                    const rowNum = row[row.length - 1] as number;
                    const isRowHit = focused && (focused.locator.row === rowNum || focused.locator.row === i + 1);
                    return (
                      <tr key={i} className={isRowHit ? "row-hit" : ""}>
                        {row.map((cellv, j) => {
                          const colLetter = String.fromCharCode(65 + j);
                          const cellRef = `${colLetter}${rowNum}`;
                          const isHit = focused?.locator.cell === cellRef || (focusCell === cellRef);
                          return <td key={j} className={isHit ? "cell-hit" : ""}>{cellv === null ? <span className="muted">（空）</span> : String(cellv)}</td>;
                        })}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>

          <div className="card">
            <h3>推断 schema inferred_mapping</h3>
            <table className="t" style={{ marginTop: 6 }}>
              <thead><tr><th>variable</th><th>类型</th><th>值列</th><th>时间列</th><th>地点列</th><th>单位列</th><th className="num">置信</th><th>状态</th></tr></thead>
              <tbody>
                {d.inferred_mapping.map((m) => (
                  <tr key={m.variable}>
                    <td className="mono">{m.variable}</td>
                    <td><Chip value={m.observation_type} /></td>
                    <td>{m.value_column ?? <span className="muted">—</span>}</td>
                    <td>{m.time_column ?? <span className="muted">—</span>}</td>
                    <td>{m.place_column ?? <span className="chip loud unknown">缺地点列</span>}</td>
                    <td>{m.unit_column ?? <span className="chip loud unknown">缺单位</span>}</td>
                    <td className="num">{m.confidence.toFixed(2)}</td>
                    <td><Chip value={m.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
            {d.inferred_mapping.length === 0 && <Empty title="尚无 schema 推断" />}
            <div className="divider" />
            <h4>quality report</h4>
            {d.quality_report.map((q, i) => (
              <div key={i} className="notice small" style={{ marginTop: 4 }}>
                <Chip value={q.code} tone={q.code === "NOT_TABULAR" ? "muted" : "warn"} /> {q.message} <span className="mono muted">影响 {q.rows_affected} 行</span>
              </div>
            ))}
          </div>

          <div className="card">
            <h3>Observations <span className="chip muted">{observations.length}</span>（本 sheet）</h3>
            <div className="small muted">点击任一行 → 高亮其 sheet/row/cell，并显示该观测的原始证据。</div>
            <table className="t" style={{ marginTop: 6 }}>
              <thead><tr><th>id</th><th>variable</th><th>原文值</th><th>换算</th><th>时间（原文→推定）</th><th>地点</th><th>cell</th></tr></thead>
              <tbody>
                {observations.map((o) => (
                  <tr key={o.observation_id} onClick={() => setFocus(o)} style={{ cursor: "pointer", background: picked?.observation_id === o.observation_id ? "#fdf0d8" : undefined }}>
                    <td className="mono">{o.observation_id}</td>
                    <td>{o.variable}<div><Chip value={o.observation_type} /></div></td>
                    <td><b className="orig small" style={{ background: "none", border: "none", padding: 0 }}>{o.original_value}</b>{o.original_unit ? <span className="mono"> /{o.original_unit}</span> : null}</td>
                    <td>{o.parsed_value ? <span className="mono">{o.parsed_value}{o.parsed_unit ? ` ${o.parsed_unit}` : ""}</span> : <Chip value="UNIT_UNRESOLVED" />}</td>
                    <td>{o.time ? <span><span className="mono">{o.time.original_expression}</span>{o.time.normalized_start ? <span className="muted mono"> → {o.time.normalized_start}</span> : <Chip value="TIME_UNRESOLVED" tone="unknown" />}</span> : <Chip value="UNKNOWN" />}</td>
                    <td>{o.place ?? <Chip value="PLACE_UNRESOLVED" tone="unknown" label="UNKNOWN" />}</td>
                    <td className="mono"><button className="btn sm ghost" onClick={(e) => { e.stopPropagation(); setFocus(o); }}>{o.cell_label}</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
            {observations.length === 0 && <Empty title="本 sheet 尚无 Observation 记录" hint="未生成不等于不存在：可能是管线未运行。" />}
          </div>
        </div>

        <div className="stack">
          <div className="card">
            <h3>选中 Observation → 回原始记录</h3>
            {!focused ? <Empty title="未选择 Observation" hint="在左侧表格点击任一行，或从搜索/时间线跳转过来。" /> : (
              <div className="stack">
                <div className="kv">
                  <span className="k">observation_id</span><span className="v">{focused.observation_id}</span>
                  <span className="k">variable</span><span className="v">{focused.variable}</span>
                  <span className="k">sheet / cell</span><span className="v">{focused.sheet} · {focused.cell_label}</span>
                  <span className="k">source</span><span className="v"><Link to={`/reader/${focused.version_id}`}>{focused.source_title} · {focused.version_id} →</Link></span>
                </div>
                <OrigQuantity
                  original={focused.original_value} originalUnit={focused.original_unit}
                  normalized={focused.parsed_value} normalizedUnit={focused.parsed_unit}
                  ruleVersion={focused.conversion_rule_id ?? "無換算規則"}
                  status={focused.conversion_status ?? (focused.parsed_value ? "CANDIDATE" : "UNKNOWN")}
                  uncertainty={focused.uncertainty_note ?? null}
                />
                {focused.parsed_range && (
                  <div className="small muted mono" style={{ marginTop: 2 }}>
                    推定區間 {String(focused.parsed_range.min ?? "—")} – {String(focused.parsed_range.max ?? "—")}
                    {focused.parsed_range.unit ? ` ${focused.parsed_range.unit}` : ""}
                    {focused.parsed_range.is_derived_estimate ? " · 推定值，非原文所載" : ""}
                  </div>
                )}
                {focused.time && (
                  <OrigDate
                    original={focused.time.original_expression} normalizedStart={focused.time.normalized_start}
                    normalizedEnd={focused.time.normalized_end} ruleVersion={focused.time.rule_version}
                    status={focused.time.status} uncertainty={focused.time.uncertainty_note} confidence={focused.time.confidence}
                  />
                )}
                <div>
                  <EvidenceCard ev={{
                    evidence_id: `obs:${focused.observation_id}`,
                    source_id: focused.version_id, source_title: focused.source_title, version_id: focused.version_id,
                    locator: focused.locator, locator_label: `${focused.sheet} · ${focused.cell_label}`,
                    original_text: `${focused.original_value}${focused.original_unit ? `（${focused.original_unit}）` : ""}`,
                    original_language: focused.source_language ?? "—", layer_id: "",
                    relation: "SUPPORTS",
                    independence_cluster: "—", confidence: focused.confidence,
                  }} />
                </div>
                <div className="row">
                  <Link className="btn sm" to={`/timeline?place=${encodeURIComponent(focused.place ?? "")}`}>时间线中的该记录 →</Link>
                </div>
              </div>
            )}
          </div>

          <div className="card">
            <h3>单位/时间/地点口径</h3>
            <div className="small muted">
              历史数值一律<b>先显示原文表达</b>（如 <span className="mono">七钱五分</span>、<span className="mono">崇祯二年十一月己巳</span>），
              再显示换算/归一化区间，并附规则版本与不确定性。UNKNOWN / DISPUTED 原样呈现。
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
