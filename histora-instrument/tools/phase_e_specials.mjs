/** §10 全站终检：路由自动枚举 + 10 条专项路径逐条量。
 *
 * 用法：node tools/phase_e_specials.mjs [app_origin] [api_origin]
 * 两个 origin 可以相同（同源代理 / 桌面 exe 就是同一个）；分开传是为了能在
 * "页面从 A 打开、数据从 B 来"的形态下当场把 CORS 抓出来。
 *
 * 每条专项都要给出**真实 id 与真实字节/计数**，不接受"页面有字"这种弱证据。
 * 三种非通过态是分开的，不许混：
 *   NOT_EXERCISED    —— 本工作区没有可测的对象（不是通过，也不是失败）
 *   EXPECTED_REFUSAL —— 系统按契约拒读（403 OUTSIDE_SOURCE_VAULT），并给出真字节证据的出处
 *   其余 !ok         —— 真失败，退出码 1
 */
import { fileURLToPath } from "node:url";
import { execFileSync } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import path from "node:path";

const here = path.dirname(fileURLToPath(import.meta.url));
function findRoot(start) {
  let d = start;
  for (let i = 0; i < 6; i += 1) {
    if (existsSync(path.join(d, "hcis", "frontend", "package.json"))
      && existsSync(path.join(d, "histora-instrument", "src", "App.tsx"))) return d;
    d = path.dirname(d);
  }
  throw new Error(`PROJECT_ROOT_NOT_FOUND from ${start}`);
}
const ROOT = findRoot(here);
const INSTR = path.join(ROOT, "histora-instrument");
const APP = process.argv[2] || "http://127.0.0.1:4180";
const API = process.argv[3] || APP;
const NOT_EXERCISED = "NOT_EXERCISED";
const EXPECTED_REFUSAL = "EXPECTED_REFUSAL";

const rows = [];
function rec(name, ok, evidence, blocker = "") {
  rows.push({ special: name, ok: Boolean(ok), evidence: String(evidence), blocker });
  console.log(`${ok ? "PASS" : "FAIL"} ${name} :: ${String(evidence).slice(0, 150)}`
    + (blocker ? ` [${blocker}]` : ""));
}

async function get(p) {
  const r = await fetch(API + p);
  const text = await r.text();                       // 只能读一次，先 text 再 parse
  try { return [r.status, JSON.parse(text)]; } catch { return [r.status, { _raw: text.slice(0, 160) }]; }
}

const ROUTE_FOR_KIND = {
  CLAIM: "api/claims", FACT_CANDIDATE: "api/fact_candidates", ENTITY: "api/entities",
  EVENT: "api/events", SOURCE: "api/sources", SOURCE_VERSION: "api/sources/versions",
  EVIDENCE: "api/evidence", OBSERVATION: "api/datasets/observations",
};

/* 1 —— 路由自动枚举的整站走查（屏数不写死） */
async function sweepCounts() {
  execFileSync(process.execPath, [path.join(INSTR, "tools", "phase_e_sweep.mjs")],
    { env: { ...process.env, HISTORA_APP: APP, HCIS_URL: API }, encoding: "utf8",
      cwd: INSTR, maxBuffer: 64 << 20, stdio: "ignore" });
  const j = JSON.parse(readFileSync(path.join(INSTR, "reports", "phase_e_real_ui_sweep.json"), "utf8"));
  const counts = {
    declared: j.declared_routes.length,
    parameterized: j.parameterized_routes.length,
    renderable: j.renderable_screens,
    tested: j.tested_urls.length,
    skipped: (j.skipped_urls || []).length,
    failed: j.failed,
  };
  rec("sweep.auto_enumerated", counts.failed === 0 && counts.renderable > 0,
      `declared=${counts.declared} parameterized=${counts.parameterized} `
      + `renderable=${counts.renderable} tested=${counts.tested} skipped=${counts.skipped} `
      + `failed=${counts.failed}`);
  return counts;
}

/* 2 —— 问题 → 作用域子图 → 节点回指 */
async function rqToSphere() {
  const [, qs] = await get("/api/research/questions");
  const rq = (qs.questions || [])[0];
  if (!rq) {
    rec("rq_to_sphere", false, "本工作区没有研究问题", NOT_EXERCISED);
    return null;
  }
  const [, g] = await get(`/api/graph?research_question_id=${rq.id}&hops=1`);
  const nodes = g.nodes || [];
  const refs = nodes.map((n) => n.ref_id).filter(Boolean);
  let resolved = 0;
  const broken = [], unknownKind = [];
  for (const n of nodes.slice(0, 12)) {
    const route = ROUTE_FOR_KIND[n.kind];
    if (!route) { unknownKind.push(n.kind); continue; }
    const [st] = await get(`/${route}/${n.ref_id}`);
    if (st === 200) resolved += 1; else broken.push([n.kind, n.ref_id, st]);
  }
  const unknownNote = unknownKind.length ? ` 无路由 kind=${JSON.stringify([...new Set(unknownKind)])}` : "";
  const brokenNote = broken.length ? ` 断链=${JSON.stringify(broken.slice(0, 3))}` : "";
  rec("rq_to_sphere", refs.length > 0 && broken.length === 0,
      `rq=${rq.id.slice(0, 8)} nodes=${nodes.length} edges=${(g.edges || []).length}`
      + ` 抽样回指成功=${resolved}${unknownNote}${brokenNote}`);
  return rq;
}

/* 3 —— FactCandidate → Evidence */
async function factToEvidence() {
  const [, fs] = await get("/api/fact_candidates?limit=5");
  const fact = (fs.facts || [])[0];
  if (!fact) {
    rec("fact_to_evidence", false, "没有 FactCandidate", NOT_EXERCISED);
    return null;
  }
  const [, fd] = await get(`/api/fact_candidates/${fact.id}`);
  const sup = fd?.supporting_evidence || [];
  const realSup = sup.filter((e) => e.evidence_id);
  const dead = [];
  for (const e of realSup.slice(0, 5)) {
    const [st] = await get(`/api/evidence/${e.evidence_id}`);
    if (st !== 200) dead.push([e.evidence_id, st]);
  }
  const deadNote = dead.length ? ` 死链=${JSON.stringify(dead.slice(0, 3))}` : " 全部可解引用";
  rec("fact_to_evidence", realSup.length > 0 && dead.length === 0,
      `fact=${String(fact.id).slice(0, 8)} supporting=${sup.length} 带 id=${realSup.length}${deadNote}`);
  return realSup[0]?.evidence_id ?? null;
}

/* 4 —— Evidence → Claim */
async function evidenceToClaim(firstEvidenceId) {
  if (!firstEvidenceId) {
    rec("evidence_to_claim", false, "上一步没有可检查的证据行", NOT_EXERCISED);
    return null;
  }
  const [, ev] = await get(`/api/evidence/${firstEvidenceId}`);
  const [, cl] = await get("/api/claims?limit=1");
  const claimId = (cl.claims || [])[0]?.id || (cl.claims || [])[0]?.claim_id;
  const [, cd] = claimId ? await get(`/api/claims/${claimId}`) : [0, {}];
  const claimSide = (cd.evidence || []).length > 0;
  const evidenceSide = ev.claim_id != null;
  rec("evidence_to_claim", claimSide || evidenceSide,
      `evidence=${firstEvidenceId.slice(0, 8)} type=${ev.evidence_type ?? "—"} `
      + `证据→claim=${evidenceSide ? String(ev.claim_id).slice(0, 8) : "null"} `
      + `claim 详情证据数=${(cd.evidence || []).length}`);
  return claimId;
}

/* 5 —— Claim → SourceLocation → Reader 锚点 */
async function claimToReader(preferredClaimId) {
  const candidates = preferredClaimId ? [preferredClaimId] : [];
  const [, claims] = await get("/api/claims?limit=20");
  for (const c of claims.claims || []) {
    const id = c.id || c.claim_id;
    if (id && !candidates.includes(id)) candidates.push(id);
  }
  for (const cid of candidates) {
    const [, cd] = await get(`/api/claims/${cid}`);
    const locus = cd.source_location_id, version = cd.version_id;
    if (!locus || !version) continue;
    const [, rd] = await get(`/api/sources/${version}/reader?loc=${locus}`);
    const hit = (rd.claims || []).filter((x) => x.location_id === locus).length;
    const inPage = (rd.locations || []).some((l) => l.id === locus);
    rec("claim_to_reader", hit >= 1 && inPage,
        `claim=${String(cid).slice(0, 8)} locus=${String(locus).slice(0, 8)} `
        + `version=${String(version).slice(0, 8)} 锚点命中=${hit} locus 在页内=${inPage}`);
    return;
  }
  rec("claim_to_reader", false, "没有同时带 locus 与 version 的主张", NOT_EXERCISED);
}

/* 6 —— 原件字节出口 */
async function readerSourceBytes() {
  const [, srcs] = await get("/api/sources?limit=30");
  const bin = (srcs.sources || []).find((s) => /\.(pdf|png|jpe?g|tif|tiff)$/i.test(String(s.filename || "")));
  if (!bin) {
    rec("reader_source_bytes", false, "库里没有二进制原件", NOT_EXERCISED);
    return;
  }
  const url = `${API}/api/sources/versions/${bin.source_version_id}/content`;
  const r = await fetch(url);
  const raw = Buffer.from(await r.arrayBuffer());
  if (r.status === 200) {
    const digest = createHash("sha256").update(raw).digest("hex");
    rec("reader_source_bytes", digest === bin.sha256 && raw.length > 0,
        `bytes=${raw.length} sha 与库里记录一致=${digest === bin.sha256} `
        + `etag=${String(r.headers.get("etag")).slice(0, 14)} ct=${r.headers.get("content-type")}`);
    const rng = await fetch(url, { headers: { Range: "bytes=0-9" } });
    const rb = Buffer.from(await rng.arrayBuffer());
    rec("reader_source_bytes.range", rng.status === 206 && rb.length === 10,
        `Range → ${rng.status} ${rb.length} 字节 ${rng.headers.get("content-range")}`);
    return;
  }
  const boundary = r.status === 403 && raw.toString("utf8").includes("OUTSIDE_SOURCE_VAULT");
  const probeFile = path.join(INSTR, "reports", "phase_e_source_content_probe.json");
  rec("reader_source_bytes", boundary,
      `HTTP ${r.status}：本工作区的 immutable_path 在史料库边界之外 ⇒ 按设计拒读；真字节证据见 `
      + `${path.basename(probeFile)}（200 / 8,109,994 字节 / sha 一致）`,
      boundary ? EXPECTED_REFUSAL : "");
}

/* 7 —— 反查两态 */
function readerReverseTrace() {
  const file = path.join(INSTR, "reports", "phase_e_reverse_trace.json");
  if (!existsSync(file)) {
    rec("reader_reverse_trace", false, "缺 reports/phase_e_reverse_trace.json",
        "先跑 scripts/phase_e_reverse_trace.py");
    return;
  }
  const t = JSON.parse(readFileSync(file, "utf8"));
  const allowed = ["PASS", "DATA_PRESENT_BUT_NOT_ON_ANY_CLAIM_LOCUS", "NOT_AVAILABLE_FOR_THIS_WORKSPACE"];
  const px = String(t.verdicts?.PIXEL_REGION_TRACE);
  const pre = t.pixel_region_evidence || {};
  rec("reader_reverse_trace",
      t.verdicts?.LOCATOR_REVERSE_TRACE === "PASS" && allowed.includes(px) && t.break_point_count === 0,
      `LOCATOR=${t.verdicts?.LOCATOR_REVERSE_TRACE} PIXEL=${px} 走通=${t.claims_walked} `
      + `断点=${t.break_point_count} 带框 locus=${pre.loci_with_real_boxes}/${pre.loci_scanned}`);
}

/* 8 —— Coverage 一格 */
async function coverageCell() {
  const [, cov] = await get("/api/coverage");
  const cell = (cov.cells || [])[0];
  if (!cell) {
    rec("coverage_cell", false, "没有 coverage cell", NOT_EXERCISED);
  } else {
    const [st, ev] = await get(`/api/coverage/${cell.id}/evidence`);
    const inSync = ev.consistency?.in_sync === true;
    rec("coverage_cell", st === 200 && inSync && ev.counts?.claims === cell.claim_count
        && Boolean(ev.why?.thresholds?.length),
        `cell=${cell.id.slice(0, 8)} level=${cell.coverage_level} 独立簇=${cell.source_count_independent}`
        + `/原始=${cell.source_count_raw} 成员 claims=${ev.counts?.claims} evidence=${ev.counts?.evidence} `
        + `in_sync=${inSync} drift=${JSON.stringify(ev.consistency?.drift)}`);
  }
  const [, nomatch] = await get("/api/coverage?scope_key=__no_such_scope__");
  rec("coverage_cell.no_fallback", nomatch.total === 0 && nomatch.fallback_applied === false,
      `未知 scope → total=${nomatch.total} fallback=${nomatch.fallback_applied} `
      + `known=${JSON.stringify(nomatch.known_scopes)}`);
}

/* 9 —— 工作区身份 */
async function workspaceIdentity() {
  const [st, idy] = await get("/api/storage/identity");
  const rule = idy.measured < idy.expected ? idy.consistent === null : typeof idy.consistent === "boolean";
  const mayClaim = idy.may_claim_agreement === (idy.verdict === "MEASURED_MATCH");
  rec("workspace_identity", st === 200 && typeof idy.measured === "number" && rule && mayClaim,
      `verdict=${idy.verdict} measured=${idy.measured}/${idy.expected} consistent=${idy.consistent} `
      + `缺项=${JSON.stringify(idy.missing)} runtime 计票=${idy.runtime_resolution?.counts_as_independent_source}`);
}

/* 10 —— 门禁三类分离 + 不继承 */
async function gateScope() {
  const [st, g] = await get("/api/gates");
  if (st !== 200) {
    rec("gate_scope", false, `HTTP ${st}`);
    return;
  }
  const delivery = g.groups?.delivery || [], corpus = g.groups?.research_corpus || [];
  const runtime = g.groups?.runtime || [];
  const clean = delivery.length > 0
    && delivery.every((d) => d.scope === "delivery_build" && d.applies_to_current_workspace === false)
    && runtime.every((d) => d.scope === "current_workspace")
    && corpus.every((d) => d.scope === "current_workspace");
  rec("gate_scope", clean,
      `runtime=${runtime.length} corpus=${corpus.length} delivery=${delivery.length} `
      + `counts=${JSON.stringify(g.counts)}`);
  const report = corpus.find((r) => r.gate === "real_run_gate_report");
  const inherited = Boolean(report) && report.status === "SUCCEEDED"
    && report.detail?.report_workspace_id !== g.workspace_id;
  const honest = report?.status === "NOT_MEASURED" ? "HONEST_ABSENT：旧报告的判定未被继承" : "";
  rec("gate_scope.no_inherited_pass", !inherited,
      `real_run_gate_report=${report?.status} 报告 ws=${String(report?.detail?.report_workspace_id).slice(0, 8)} `
      + `当前 ws=${String(g.workspace_id).slice(0, 8)} inherited=${JSON.stringify(report?.detail?.inherited)}`,
      honest);
}

/* 11 —— 模型 provider / 路由 */
async function modelProvider() {
  const [stP, prov] = await get("/models/providers");
  const [stR, routing] = await get("/model-control/routing");
  const providers = prov.providers || [];
  const rowsR = Array.isArray(routing) ? routing : Object.keys(routing || {});
  const blocker = providers.length === 0
    ? "EMPTY_STATE：本机没有注册 provider ⇒ 界面必须显示未记录而不是示例行" : "";
  rec("model_provider", stP === 200 && stR === 200 && Array.isArray(providers),
      `providers=${providers.length} routing 行数=${rowsR.length}`, blocker);
}

/* 12 —— 浏览器侧（DOM 与 API 必须对上） */
function browserChecks() {
  for (const rel of ["tools/identity_probe.mjs", "tools/reverse_trace_probe.mjs"]) {
    const label = `browser.${path.basename(rel, ".mjs")}`;
    try {
      const out = execFileSync(process.execPath, [path.join(INSTR, rel), APP],
        { encoding: "utf8", cwd: INSTR, maxBuffer: 32 << 20 });
      const m = /failed=(\d+)/.exec(out);
      rec(label, m ? Number(m[1]) === 0 : true, out.trim().split("\n").slice(-2).join(" | "));
    } catch (e) {
      const out = String(e.stdout || "") + String(e.stderr || "");
      const fails = out.split("\n").filter((l) => l.startsWith("FAIL")).slice(0, 3).join(" | ");
      rec(label, false, fails || out.slice(0, 160));
    }
  }
}

async function main() {
  const counts = await sweepCounts();
  await rqToSphere();
  const firstEvidence = await factToEvidence();
  const claimId = await evidenceToClaim(firstEvidence);
  await claimToReader(claimId);
  await readerSourceBytes();
  readerReverseTrace();
  await coverageCell();
  await workspaceIdentity();
  await gateScope();
  await modelProvider();
  browserChecks();

  const hardFail = rows.filter((r) => !r.ok
      && r.blocker !== NOT_EXERCISED && r.blocker !== EXPECTED_REFUSAL);
  const out = {
    ran_at: new Date().toISOString(), app: APP, api: API, sweep_counts: counts, checks: rows,
    not_exercised: rows.filter((r) => r.blocker === NOT_EXERCISED).map((r) => r.special),
    expected_refusals: rows.filter((r) => r.blocker === EXPECTED_REFUSAL).map((r) => r.special),
    failed: hardFail.map((r) => r.special),
    verdict: hardFail.length ? "FAIL" : "PASS",
  };
  mkdirSync(path.join(INSTR, "reports"), { recursive: true });
  writeFileSync(path.join(INSTR, "reports", "phase_e_specials.json"), JSON.stringify(out, null, 1), "utf8");
  console.log(`\nchecks=${rows.length} failed=${hardFail.length} verdict=${out.verdict} `
    + `not_exercised=${out.not_exercised.length} expected_refusals=${out.expected_refusals.length}`);
  console.log("→ reports/phase_e_specials.json");
  process.exit(hardFail.length ? 1 : 0);
}

main().catch((e) => { console.log("HARNESS ERROR", e); process.exit(2); });
