/** Phase E 真后端冒烟：用真实 id 开真实屏幕，抓 pageerror / 4xx / undefined / NaN / [object Object]
 *
 * 每条屏都带"必现内容"断言：只判"没有报错"等于没测——旧应用顶掉端口也能过。
 */
import { createRequire } from "node:module";
import { writeFileSync, mkdirSync } from "node:fs";

const require = createRequire("D:/Project/历史知识库/hcis/frontend/package.json");
const { chromium } = require("playwright-core");
const CHROME = "C:/Users/手艺人/AppData/Local/ms-playwright/chromium-1243/chrome-win64/chrome.exe";
const APP = process.env.HISTORA_APP ?? "http://127.0.0.1:4180";
const API = process.env.HCIS_URL ?? "http://127.0.0.1:8765";
const OUT = "D:/Project/历史知识库/histora-instrument/design-shots/phase_e";

const get = async (path) => {
  const r = await fetch(API + path);
  if (!r.ok) throw new Error(`${path} -> ${r.status}`);
  return r.json();
};

mkdirSync(OUT, { recursive: true });

/* 真实 id 一律来自后端，脚本自己不编造 */
const questions = await get("/api/research/questions");
const rqId = questions.questions[0]?.id ?? null;
const detail = rqId ? await get(`/api/research/questions/${rqId}`) : null;
const scoped = rqId ? await get(`/api/graph?research_question_id=${rqId}&hops=2`) : null;
const claimNode = scoped?.nodes?.find((n) => n.kind === "CLAIM") ?? null;
const factList = await get("/api/fact_candidates?limit=5");
const factRef = factList.facts[0]?.id ?? null;
const fact = factRef ? await get(`/api/fact_candidates/${factRef}`) : null;
const evidenceId = (fact?.supporting_evidence ?? [])[0]?.evidence_id ?? null;
const tl = await get("/api/timeline?limit=2000");
const tlYears = tl.events.map((e) => e.year).filter((y) => typeof y === "number");
const cov = await get("/api/coverage");
const covCell = cov.cells?.[0] ?? null;
const ent = await get("/api/entities?limit=3");
const entRow = ent.entities?.[0] ?? null;
const cfl = await get("/api/conflicts");
const cflRow = cfl.conflicts?.[0] ?? null;

const ROUTES = [
  {
    screen: "sphere", path: "/",
    must: ["HISTORA · FIELD", "真实对象", "节点", "怎么读"],
    must_not: ["FIXTURE UI"],
  },
  {
    screen: "rq", path: rqId ? `/rq/${rqId}` : null,
    must: [detail?.question?.slice(0, 20) ?? "", "竞争假说", (detail?.hypotheses?.[0]?.statement ?? "").slice(0, 12)],
    must_not: ["RQ-01", "气候冲击说", "[mock]"],
  },
  {
    screen: "fact", path: factRef ? `/object/${factRef}?kind=FACT_CANDIDATE` : null,
    must: [fact?.status ?? "", "支持证据", "反证", "判定档"],
    must_not: ["[mock]", "节点密度占位"],
  },
  {
    screen: "evidence", path: evidenceId ? `/object/${evidenceId}?kind=EVIDENCE` : null,
    must: ["EVIDENCE", evidenceId.slice(0, 8)],
    must_not: ["[mock]"],
  },
  {
    screen: "claim", path: claimNode?.ref_id ? `/object/${claimNode.ref_id}?kind=CLAIM` : null,
    must: ["CLAIM", claimNode.ref_id.slice(0, 8)],
    must_not: ["[mock]"],
  },
  {
    screen: "timeline", path: "/timeline",
    must: ["时间轴", "unresolved_dropped", String(Math.min(...tlYears))],
    must_not: ["1628 — 1644", "MOCK · G-CV1", "[mock]"],
  },
  {
    screen: "coverage", path: "/coverage",
    must: ["证据覆盖矩阵", covCell?.dimensions?.bucket ?? "∅", "未计算"],
    must_not: ["12 维度 × 时间带", "31%", "38%", "45%"],
  },
  {
    screen: "conflicts", path: "/conflicts",
    must: ["冲突组", (cflRow?.topic ?? "∅").slice(0, 10), cflRow?.id.slice(0, 8) ?? "∅"],
    must_not: ["CG-01", "CG-02", "CG-03", "相差 12%"],
  },
  {
    screen: "entities", path: "/entities",
    must: ["实体清单", entRow?.canonical_label ?? "∅", `total ${ent.total}`],
    // 注意：total 就是真实计数（本机为 3051），所以不能把该数字当"旧 mock 残留"禁掉；
    // 禁的是写死的示例行（李自成/高迎祥…）与旧文案 "3,051 条（RC0 真实计数）"
    must_not: ["李自成", "高迎祥", "洪承疇", "3,051 条（RC0 真实计数）", "表内计数为设计占位"],
  },
];

const browser = await chromium.launch({ executablePath: CHROME, args: ["--no-sandbox"] });
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const results = [];

for (const spec of ROUTES) {
  const { screen, path } = spec;
  if (!path) {
    results.push({ screen, skipped: "后端没有可用于该屏的真实 id", fail: false });
    continue;
  }
  const errs = [];
  const badStatus = [];
  page.removeAllListeners("pageerror");
  page.removeAllListeners("console");
  page.removeAllListeners("response");
  page.removeAllListeners("requestfailed");
  page.on("pageerror", (e) => errs.push("pageerror: " + String(e.message).slice(0, 200)));
  page.on("console", (m) => { if (m.type() === "error") errs.push("console: " + m.text().slice(0, 200)); });
  page.on("response", (r) => { if (r.status() >= 400) badStatus.push(`${r.status()} ${r.url()}`); });
  page.on("requestfailed", (r) => badStatus.push(`FAILED ${r.url()}`));

  await page.goto(APP + path, { waitUntil: "networkidle", timeout: 90000 });
  await page.waitForTimeout(1500);

  const snapshot = await page.evaluate(() => {
    const txt = document.body.innerText;
    return {
      text: txt,
      canvas: !!document.querySelector("canvas"),
      links: Array.from(document.querySelectorAll("a")).length,
      buttons: Array.from(document.querySelectorAll("button")).length,
    };
  });

  const missing = (spec.must ?? []).filter((needle) => needle && !snapshot.text.includes(needle));
  const forbidden = (spec.must_not ?? []).filter((needle) => needle && snapshot.text.includes(needle));
  const artifacts = {
    undefined: /undefined/.test(snapshot.text),
    NaN: /\bNaN\b/.test(snapshot.text),
    objectObject: /\[object Object\]/.test(snapshot.text),
    null: /\bnull\b/.test(snapshot.text),
  };
  const fail = errs.length > 0 || badStatus.length > 0 || missing.length > 0 ||
    forbidden.length > 0 || artifacts.undefined || artifacts.NaN || artifacts.objectObject;

  await page.screenshot({ path: `${OUT}/${screen}.png`, fullPage: false });
  results.push({
    screen, path, fail,
    errors: errs, http_4xx5xx: badStatus, missing_required: missing, forbidden_present: forbidden,
    artifacts,
    render: { textChars: snapshot.text.length, canvas: snapshot.canvas, links: snapshot.links, buttons: snapshot.buttons },
    head: snapshot.text.slice(0, 400).replace(/\s+/g, " "),
  });
}

await browser.close();

const summary = {
  app: APP, api: API,
  real_ids: { rqId, fact: factRef, evidence: evidenceId, claim: claimNode?.ref_id ?? null },
  screens: results.length,
  failed: results.filter((r) => r.fail).length,
  results,
};
writeFileSync("D:/Project/历史知识库/histora-instrument/reports/phase_e_real_ui_sweep.json",
  JSON.stringify(summary, null, 2));
console.log(JSON.stringify({ app: APP, failed: summary.failed, real_ids: summary.real_ids }, null, 2));
for (const r of results) {
  if (r.skipped) console.log(`SKIP ${r.screen}: ${r.skipped}`);
  else if (r.fail) console.log(`FAIL ${r.screen}: ${JSON.stringify({ errors: r.errors, http: r.http_4xx5xx.slice(0, 3), missing: r.missing_required, forbidden: r.forbidden_present, artifacts: r.artifacts })}`);
  else console.log(`OK   ${r.screen}: ${r.render.textChars} chars canvas=${r.render.canvas}`);
}
process.exit(summary.failed > 0 ? 1 : 0);
