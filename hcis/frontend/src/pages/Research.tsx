/**
 * 搜索 / 研究 — Research Workspace (spec 09):
 * Search · Research Questions · Hypotheses · Evidence Coverage · Source Gaps ·
 * Research Runs · Run Comparison（+ Golden/Regression · Memory）
 */
import { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { api } from "../api/client";
import { useResource } from "../hooks";
import type { SearchHit } from "../types";
import { ActionForm, Chip, Empty, ErrorState, EvidenceCard, Loading, MockFlag, OrigDate, PageHead, readerHref } from "../ui";

const TABS = ["搜索", "研究问题", "假设", "证据覆盖", "来源缺口", "研究运行", "运行比较", "Golden / 回归", "记忆"];

export default function Research() {
  const [sp, setSp] = useSearchParams();
  const initial = sp.get("tab") ?? (sp.get("q") ? "搜索" : "研究问题");
  const [tab, setTab] = useState(initial);

  useEffect(() => {
    localStorage.setItem("hcis.research.tab", tab);
    const n = new URLSearchParams(sp);
    n.set("tab", tab);
    setSp(n, { replace: true });
  }, [tab]);

  return (
    <div>
      <MockFlag />
      <PageHead
        title="搜索 / 研究"
        sub="全文检索 + 研究工作区。每个搜索结果、每个覆盖格、每条假设都必须能回到原始句子。"
      />
      <div className="tabs">
        {TABS.map((t) => <button key={t} className={t === tab ? "on" : ""} onClick={() => setTab(t)}>{t}</button>)}
      </div>

      {tab === "搜索" && <SearchPanel q={sp.get("q") ?? ""} onQ={(v) => { const n = new URLSearchParams(); if (v) n.set("q", v); setSp(n); }} />}
      {tab === "研究问题" && <Questions />}
      {tab === "假设" && <Hypotheses />}
      {tab === "证据覆盖" && <Coverage />}
      {tab === "来源缺口" && <Gaps />}
      {tab === "研究运行" && <Runs />}
      {tab === "运行比较" && <RunDiffPanel />}
      {tab === "Golden / 回归" && <Golden />}
      {tab === "记忆" && <Memory />}
    </div>
  );
}

function SearchPanel({ q, onQ }: { q: string; onQ: (v: string) => void }) {
  const [input, setInput] = useState(q);
  const st = useResource(() => (q ? api.search(q, 50) : Promise.resolve<SearchHit[]>([])), [q]);
  return (
    <div className="stack">
      <form className="row" onSubmit={(e) => { e.preventDefault(); onQ(input.trim()); }}>
        <input type="search" style={{ flex: 1 }} placeholder="原文词句、人名、事件、variable、异文…" value={input} onChange={(e) => setInput(e.target.value)} />
        <button className="btn primary">搜索</button>
      </form>
      {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : !q ? (
        <Empty title="输入关键词" hint="搜索命中直接给出原始句子 + 位置，不给出「聚合结论」。" />
      ) : (st.data ?? []).length === 0 ? <Empty title={`「${q}」无命中`} hint="无命中 ≠ 史料中不存在（可能是 OCR/分层未覆盖）。" /> : (
        (st.data ?? []).map((h) => (
          <div key={h.hit_id} className="item">
            <div className="item-main">
              <div className="row">
                <Chip value={h.kind} tone="info" />
                <b>{h.kind === "SOURCE" ? <Link to={`/sources/${h.ref_id}`}>{h.title}</Link>
                  : h.kind === "CLAIM" ? <Link to={`/claims/${h.ref_id}`}>{h.title}</Link>
                    : h.kind === "ENTITY" ? <Link to={`/entities/${h.ref_id}`}>{h.title}</Link>
                      : h.kind === "EVENT" ? <Link to={`/events/${h.ref_id}`}>{h.title}</Link>
                        : h.kind === "OBSERVATION" ? <Link to={`/datasets/${h.version_id}?obs=${h.ref_id}`}>{h.title}</Link>
                          : <Link to={`/conflicts?variant=${h.ref_id}`}>{h.title}</Link>}</b>
                <span className="mono small muted">{h.ref_id}</span>
              </div>
              <div className="orig small" style={{ marginTop: 5 }}>「{h.original_text}」</div>
              <div className="item-meta">{h.snippet}</div>
              <div className="row" style={{ marginTop: 5 }}>
                <Link className="ev-loc mono" to={readerHref(h.locator, h.original_text)}>▤ {h.locator_label}</Link>
                <Link className="btn sm" to={readerHref(h.locator, h.original_text)}>原文位置 →</Link>
              </div>
            </div>
          </div>
        ))
      )}
    </div>
  );
}

function Questions() {
  const st = useResource(() => api.questions(), []);
  const detail = useResource(async () => {
    const first = (await api.questions())[0];
    return first ? api.getQuestion(first.question_id) : null;
  }, []);
  return (
    <div className="cols side">
      <div>
        {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : (st.data ?? []).length === 0 ? <Empty title="尚无研究问题" /> : (
          st.data!.map((q) => (
            <div key={q.question_id} className="item">
              <div className="item-main">
                <div className="item-title">{q.question}</div>
                <div className="item-meta mono">{q.question_id} · {q.status} · 假设 {q.hypothesis_count} · runs {q.run_count} · scope {JSON.stringify(q.scope)}</div>
                <div style={{ marginTop: 6 }}><Link className="btn sm" to={`/research?tab=假设`}>假设 →</Link> <Link className="btn sm ghost" to={`/research?tab=研究运行`}>运行 →</Link></div>
              </div>
            </div>
          ))
        )}
        <div className="card stack" style={{ marginTop: 12 }}>
          <ActionForm
            title="新建研究问题"
            fields={[{ name: "question", label: "问题", type: "textarea", placeholder: "崇祯二年京师守军实际兵力是否被系统性高估？" }, { name: "scope", label: "scope（JSON，可留空）", placeholder: '{"time":"1629-1630"}' }]}
            submitLabel="创建"
            onSubmit={(v) => api.createQuestion(v.question ?? "", v.scope ? JSON.parse(v.scope) : undefined).then(() => st.reload())}
          />
        </div>
      </div>
      <div className="card">
        <h3>问题详情（含假设与运行）</h3>
        {detail.loading ? <Loading /> : detail.error ? <ErrorState error={detail.error} /> : !detail.data ? <Empty title="无问题" /> : (
          <div className="stack">
            <JsonPreish value={detail.data} />
            <div className="small muted">问题、假设与运行都不改动原始记录。</div>
          </div>
        )}
      </div>
    </div>
  );
}

function JsonPreish({ value }: { value: unknown }) {
  return <pre className="json">{JSON.stringify(value, null, 2).slice(0, 4000)}</pre>;
}

function Hypotheses() {
  const q = useResource(() => api.questions(), []);
  const [picked, setPicked] = useState("HYP-1");
  const ev = useResource(() => api.hypothesisEvidence(picked), [picked]);
  return (
    <div className="cols side">
      <div className="stack">
        <div className="card">
          <h3>假设 HYP-1 / HYP-2（fixture）</h3>
          <div className="row">
            {["HYP-1", "HYP-2"].map((h) => <button key={h} className={`btn sm${h === picked ? " primary" : ""}`} onClick={() => setPicked(h)}>{h}</button>)}
          </div>
        </div>
        {ev.error ? <ErrorState error={ev.error} onRetry={ev.reload} /> : ev.loading ? <Loading /> : (() => {
          const d = ev.data as { hypothesis?: import("../types").Hypothesis } | null;
          const h = d?.hypothesis;
          if (!h) return <Empty title="无假设" />;
          return (
            <div className="card stack">
              <div className="row"><b>{h.statement}</b><Chip value={h.status} tone={h.status === "SUPPORTED" ? "ok" : "bad"} /></div>
              <div className="counts">
                <div className="count-box"><div className="k">raw sources</div><div className="v">{h.raw_source_count}</div></div>
                <div className="count-box hl"><div className="k">independent clusters</div><div className="v">{h.independent_cluster_count}</div></div>
              </div>
              <div className="block-title">支持假设的证据</div>
              {h.supporting.map((e) => <EvidenceCard key={e.evidence_id} ev={e} />)}
              <div className="block-title">反对假设的证据（不可隐藏）</div>
              {h.contradicting.length === 0 ? <Empty title="暂无反对证据记录" hint="不等于不存在反对证据。" /> : h.contradicting.map((e) => <EvidenceCard key={e.evidence_id} ev={e} />)}
              <div className="block-title">falsification conditions</div>
              <ul style={{ marginTop: 0 }}>{h.falsification_conditions.map((c, i) => <li key={i} className="small">{c}</li>)}</ul>
              <div className="row">
                <button className="btn sm" onClick={() => api.patchHypothesis(h.hypothesis_id, { status: "CONTESTED" }).then(() => ev.reload())}>标记 CONTESTED</button>
                <Link className="btn sm ghost" to="/acquisition">据此缺口采集 →</Link>
              </div>
            </div>
          );
        })()}
        <div className="card">
          <ActionForm
            title="新建假设"
            fields={[{ name: "research_question_id", label: "所属问题 id", placeholder: (q.data?.[0]?.question_id ?? "RQ-1") }, { name: "statement", label: "陈述", type: "textarea" }, { name: "falsification", label: "可证伪条件（分号分隔）", type: "textarea" }]}
            submitLabel="创建假设"
            onSubmit={(v) => api.createHypothesis({
              research_question_id: v.research_question_id, statement: v.statement,
              falsification_conditions: (v.falsification ?? "").split(/[;；]/).map((s) => s.trim()).filter(Boolean),
            })}
          />
        </div>
      </div>
      <div className="card">
        <h3>规范提示</h3>
        <div className="small">
          假设是解释候选，不是事实。系统不得为了「补足证据」只检索支持材料 —— 见「来源缺口」中 confirming / contradicting / independent 三类查询。
        </div>
      </div>
    </div>
  );
}

function Coverage() {
  const st = useResource(() => api.coverage(), []);
  const [picked, setPicked] = useState<string | null>(null);
  const cells = st.data ?? [];
  const rowsOf = (key: string) => Array.from(new Set(cells.map((c) => c.dimensions[key] ?? "—")));
  const cellAt = (t: string, p: string, o: string) => cells.find((c) => (c.dimensions.time ?? "—") === t && (c.dimensions.place ?? "—") === p && (c.dimensions.topic ?? "—") === o);
  const times = rowsOf("time"), places = rowsOf("place"), topics = rowsOf("topic");
  const chosen = cells.find((c) => c.cell_id === picked);

  return (
    <div className="cols side">
      <div className="stack">
        <div className="row">
          <button className="btn sm" onClick={() => api.recomputeCoverage().then(() => st.reload())}>重算覆盖 recompute</button>
          <span className="small muted">覆盖格 = 时间 × 地点 × 主题；每格显示 raw 与 independent。</span>
        </div>
        {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : cells.length === 0 ? <Empty title="尚无覆盖数据" /> : (
          <div className="scroll-x">
            <table className="cov">
              <thead><tr><th>time ＼ place / topic</th>{places.map((p) => <th key={p}>{p}</th>)}</tr></thead>
              <tbody>
                {times.map((t) => (
                  <tr key={t}>
                    <th>{t}</th>
                    {places.map((p) => {
                      const cell = topics.map((o) => cellAt(t, p, o)).find(Boolean);
                      if (!cell) return <td key={p}><span className="cell UNKNOWN" onClick={() => setPicked(null)}><span className="n">—</span>UNKNOWN</span></td>;
                      return (
                        <td key={p}>
                          <span className={`cell ${cell.coverage_level}`} onClick={() => setPicked(cell.cell_id)} title={`${cell.dimensions.topic ?? ""}`}>
                            <span className="n">{cell.source_count_raw}</span>
                            ind {cell.source_count_independent}
                          </span>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
        <div className="small muted">SINGLE_SOURCE / NONE / UNKNOWN 都按原样渲染，不会被涂成「绿色=已覆盖」。</div>
      </div>
      <div className="card">
        <h3>覆盖格证据</h3>
        {!chosen ? <Empty title="点击任一格" hint="每格都能展开到支撑它的那条原始句子。" /> : (
          <div className="stack">
            <div className="kv">
              <span className="k">dimensions</span><span className="v">{JSON.stringify(chosen.dimensions)}</span>
              <span className="k">raw / independent</span><span className="v">{chosen.source_count_raw} / {chosen.source_count_independent}</span>
              <span className="k">claims / observations</span><span className="v">{chosen.claim_count} / {chosen.observation_count}</span>
              <span className="k">coverage</span><span className="v"><Chip value={chosen.coverage_level} /></span>
            </div>
            {chosen.evidence.length === 0 ? <Empty title="此格无证据引用" hint="覆盖格无证据 = 派生缺陷。" /> : chosen.evidence.map((e) => <EvidenceCard key={e.evidence_id} ev={e} />)}
            <div><Link className="btn sm" to={`/acquisition?gap_object=coverage:${chosen.cell_id}`}>按此缺口检索 →</Link></div>
          </div>
        )}
      </div>
    </div>
  );
}

function Gaps() {
  const st = useResource(() => api.listGaps(), []);
  return (
    <div className="stack">
      <div className="row">
        <span className="small muted">系统从当前知识库自动发现缺口：单源事件、身份 DISPUTED 的人物、缺年份观测、缺独立来源的 Claim。</span>
        <button className="btn sm" onClick={() => api.gapSearch({ gap_id: st.data?.[0]?.gap_id }).then(() => st.reload())}>对所有 OPEN 缺口检索</button>
      </div>
      {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : (st.data ?? []).length === 0 ? <Empty title="无缺口记录" /> :
        st.data!.map((g) => (
          <div key={g.gap_id} className="card">
            <div className="row"><b>{g.object_label}</b><Chip value={g.kind} tone="warn" /><Chip value={g.status} /><span className="mono small muted">{g.gap_id} · {g.object_ref}</span></div>
            <div className="small">{g.what_is_missing}</div>
            <div className="kv" style={{ marginTop: 6 }}>
              <span className="k">目标时间/地点</span><span className="v">{g.target_time ?? "—"} / {g.target_place ?? "—"}</span>
              <span className="k">偏好资料类别</span><span className="v">{g.preferred_source_class ?? "—"}</span>
              <span className="k">候选机构</span><span className="v">{g.candidate_institutions.join(" · ")}</span>
              <span className="k">查询计划</span><span className="v">{g.query_plan.map((q) => <span key={q} className="chip mono muted" style={{ marginRight: 4 }}>{q}</span>)}</span>
              <span className="k">检索三类</span><span className="v">
                <span className="chip ok">confirming {g.searches_for.confirming}</span>{" "}
                <span className="chip bad">contradicting {g.searches_for.contradicting}</span>{" "}
                <span className="chip info">independent {g.searches_for.independent}</span>
              </span>
            </div>
            <div style={{ marginTop: 8 }}><Link className="btn sm" to={`/acquisition?gap_object=${g.object_ref}`}>到「史料采集」执行 →</Link></div>
          </div>
        ))}
    </div>
  );
}

function Runs() {
  const [ids, setIds] = useState(["RUN-2001", "RUN-2002"]);
  const st = useResource(() => Promise.all(ids.map((id) => api.getRun(id))), [ids.join(",")]);
  const rows = st.data ?? [];
  return (
    <div className="stack">
      <div className="card">
        <ActionForm
          title="发起 Research Run（快照 + 证据集 hash + 路由策略版本，保证可复现）"
          fields={[{ name: "question_id", label: "问题 id", placeholder: "RQ-1" }, { name: "query", label: "查询", placeholder: "京师守军 兵额 独立来源" }]}
          submitLabel="运行"
          onSubmit={(v) => api.createRun({ question_id: v.question_id, query: v.query }).then((r) => {
            const newId = String((r as { run_id?: string }).run_id ?? "RUN-2002");
            setIds((cur) => (cur.includes(newId) ? cur : [...cur, newId]));
          })}
        />
      </div>
      {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : rows.length === 0 ? <Empty title="无运行记录" /> : (
        <table className="t">
          <thead><tr><th>run</th><th>query</th><th>source_snapshot_id</th><th>evidence_set_hash</th><th>routing_policy_version</th><th>结果</th><th></th></tr></thead>
          <tbody>{rows.map((r) => (
            <tr key={r.run_id}>
              <td className="mono">{r.run_id}<div className="small muted">{r.created_at.slice(0, 19).replace("T", " ")}</div></td>
              <td>{r.query}</td>
              <td className="mono">{r.source_snapshot_id ?? "—"}</td>
              <td className="mono">{r.evidence_set_hash ?? "—"}</td>
              <td className="mono">{r.routing_policy_version ?? "—"}</td>
              <td>{r.result.summary}<div className="small muted">evidence {r.result.evidence_count} · unresolved {r.result.unresolved}</div></td>
              <td><Link className="btn sm" to={`/research?tab=运行比较`}>比较 →</Link></td>
            </tr>
          ))}</tbody>
        </table>
      )}
    </div>
  );
}

function RunDiffPanel() {
  const st = useResource(() => api.diffRuns("RUN-2001", "RUN-2002"), []);
  const d = st.data;
  return (
    <div className="stack">
      <div className="row small muted">diff 只报告差异；两次 run 的快照与 hash 都列出，便于复现「为什么结果变了」。</div>
      {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : !d ? <Empty title="无比较数据" /> : (
        <div className="grid c3">
          <div className="card"><h4>新增 ({d.added.length})</h4>{d.added.map((a) => <div key={a.ref_id} className="item"><div className="item-main"><div className="item-title">{a.label}</div><div className="mono small">{a.ref_id}</div></div></div>)}</div>
          <div className="card"><h4>移除 ({d.removed.length})</h4>{d.removed.map((a) => <div key={a.ref_id} className="item"><div className="item-main"><div className="item-title">{a.label}</div><div className="mono small">{a.ref_id}</div></div></div>)}</div>
          <div className="card"><h4>变化 ({d.changed.length})</h4>{d.changed.map((a) => (
            <div key={a.ref_id} className="item"><div className="item-main">
              <div className="item-title mono">{a.ref_id}</div>
              <div className="small">{a.before} → <b>{a.after}</b></div>
              <Link className="btn sm ghost" to={`/facts/${a.ref_id}`}>打开 →</Link>
            </div></div>
          ))}
            <div className="notice small" style={{ marginTop: 6 }}>{d.snapshot_note}</div>
          </div>
        </div>
      )}
    </div>
  );
}

function Golden() {
  const cases = useResource(() => api.goldenCases(), []);
  const runs = useResource(() => api.goldenRuns(), []);
  const [msg, setMsg] = useState<string | null>(null);
  return (
    <div className="cols side">
      <div className="stack">
        <div className="card">
          <h3>Golden cases</h3>
          {cases.error ? <ErrorState error={cases.error} /> : cases.loading ? <Loading /> : (
            <table className="t">
              <thead><tr><th>case</th><th>task_class</th><th>label</th><th>ver</th><th>last</th></tr></thead>
              <tbody>{(cases.data ?? []).map((g) => (
                <tr key={g.case_id}>
                  <td className="mono">{g.case_id}</td><td>{g.task_class}</td><td>{g.label}</td>
                  <td className="mono">{g.version}</td><td><Chip value={g.last_result} /></td>
                </tr>
              ))}</tbody>
            </table>
          )}
        </div>
        <div className="card">
          <h3>回归运行</h3>
          {runs.error ? <ErrorState error={runs.error} /> : runs.loading ? <Loading /> : (runs.data ?? []).map((r) => (
            <div key={r.run_id} className="item"><div className="item-main">
              <div className="row"><span className="mono">{r.run_id}</span><span className="small">{r.component}</span><Chip value={`${r.from_version} → ${r.to_version}`} tone="info" /></div>
              <div className="item-meta">pass {r.passed} / fail {r.failed} @ {r.at}</div>
              {r.regressions.map((x) => <div key={x.case_id} className="notice bad small">回归 {x.case_id}: {x.before} → {x.after}</div>)}
            </div></div>
          ))}
          <div className="row" style={{ marginTop: 8 }}>
            <button className="btn sm primary" onClick={async () => { setMsg(JSON.stringify(await api.goldenRegression("claim_extraction", "routing@v8"))); runs.reload(); }}>跑回归 claim_extraction → routing@v8</button>
            {msg && <span className="small muted mono">{msg}</span>}
          </div>
        </div>
      </div>
      <div className="card"><h3>说明</h3><div className="small">benchmark / golden 分数是组件质量度量，<b>不是历史真值</b>；Auto Router 可引用但不得据此宣称结论成立。</div></div>
    </div>
  );
}

function Memory() {
  const st = useResource(() => api.memory(), []);
  return (
    <div className="stack">
      <div className="small muted">记忆层条目默认视为派生；pinned 条目才在后续 run 中固定引用。</div>
      {st.error ? <ErrorState error={st.error} onRetry={st.reload} /> : st.loading ? <Loading /> : (st.data ?? []).map((m) => (
        <div key={m.entry_id} className="card">
          <div className="row"><Chip value={m.level} tone="info" /><b>{m.label}</b>{m.pinned && <span className="chip ok">pinned</span>}{m.derived && <span className="chip warn">derived 派生</span>}<span className="mono small muted">{m.entry_id}</span></div>
          <div className="small" style={{ marginTop: 4 }}>{m.content}</div>
          {m.evidence && <div style={{ marginTop: 6 }}><OrigDate original={m.evidence.original_text} status="CONFIRMED" normalizedStart={null} evidence={m.evidence} /></div>}
        </div>
      ))}
    </div>
  );
}
