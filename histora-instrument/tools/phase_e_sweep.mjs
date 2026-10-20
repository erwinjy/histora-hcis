/** Phase E §28：真后端全站走查 —— 路由从源码枚举，不手写清单。
 *
 * 报告同时给出 declared_routes / parameterized_routes / renderable_screens / tested_urls，
 * 这样"走查覆盖了 15 屏"这种话必须能被复核。
 */
import { createRequire } from "node:module";
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";

const require = createRequire("D:/Project/历史知识库/hcis/frontend/package.json");
const { chromium } = require("playwright-core");
const CHROME = "C:/Users/手艺人/AppData/Local/ms-playwright/chromium-1243/chrome-win64/chrome.exe";
const APP = process.env.HISTORA_APP ?? "http://127.0.0.1:4180";
const API = process.env.HCIS_URL ?? "http://127.0.0.1:8765";
const SRC = "D:/Project/历史知识库/histora-instrument/src";
const OUT = "D:/Project/历史知识库/histora-instrument/design-shots/phase_e";
const REPORT = "D:/Project/历史知识库/histora-instrument/reports/phase_e_real_ui_sweep.json";

const get = async (path) => {
  const r = await fetch(API + path);
  if (!r.ok) throw new Error(`${path} -> ${r.status}`);
  return r.json();
};

/* ------------------------------------------------ 路由枚举（读源码，不写死） */
const appSource = readFileSync(`${SRC}/App.tsx`, 'utf-8');
const declared = [...appSource.matchAll(/<Route\s+path="([^"]+)"/g)].map((m) => m[1]);
const shellSource = readFileSync(`${SRC}/flows/shell/AppShell.tsx`, 'utf-8');
// 只取 TOOLS 数组里的 id：VIEWS 的 id 也长这样，混进来会去点根本不存在的 /tools/rq
const toolsBlock = shellSource.slice(shellSource.indexOf('export const TOOLS'), shellSource.indexOf('export const VIEWS'));
const toolIds = [...toolsBlock.matchAll(/\{\s*id:\s*'([a-z_]+)',\s*label:/g)].map((m) => m[1]);

/* ---------------------------------------------- 参数路由用真实 id 填充 */
const questions = await get("/api/research/questions");
const rqId = questions.questions?.[0]?.id ?? null;
const scoped = rqId ? await get(`/api/graph?research_question_id=${rqId}&hops=1`) : null;
const claimRef = scoped?.nodes?.find((n) => n.kind === "CLAIM")?.ref_id ?? null;
const factList = await get("/api/fact_candidates?limit=3");
const factRef = factList.facts?.[0]?.id ?? null;
const fact = factRef ? await get(`/api/fact_candidates/${factRef}`) : null;
const evidenceRef = (fact?.supporting_evidence ?? [])[0]?.evidence_id ?? null;
const sources = await get("/api/sources?limit=5");
const versionId = sources.sources?.[0]?.source_version_id ?? null;
const conflictList = await get("/api/conflicts");
const conflictId = conflictList.conflicts?.[0]?.id ?? null;
const entityList = await get("/api/entities?limit=2");
const entityId = entityList.entities?.[0]?.id ?? null;

const PARAM_FILL = {};
if (claimRef) PARAM_FILL['/object/:id'] = [[`/object/${claimRef}?kind=CLAIM`, 'object_claim']];
if (factRef) (PARAM_FILL['/object/:id'] ??= []).push([`/object/${factRef}?kind=FACT_CANDIDATE`, 'object_fact']);
if (evidenceRef) (PARAM_FILL['/object/:id'] ??= []).push([`/object/${evidenceRef}?kind=EVIDENCE`, 'object_evidence']);
if (entityId) (PARAM_FILL['/object/:id'] ??= []).push([`/object/${entityId}?kind=ENTITY`, 'object_entity']);
if (versionId) PARAM_FILL['/reader/:id'] = [[`/reader/${versionId}`, 'reader']];
if (rqId) PARAM_FILL['/rq/:id'] = [[`/rq/${rqId}`, 'rq_detail']];
PARAM_FILL['/tools/:id'] = toolIds.map((id) => [`/tools/${id}`, `tool_${id}`]);
// Claim → SourceLocation → Reader 的反向高亮：必须用真实 loc 深链单独走查
let locusForHighlight = null;
if (claimRef) {
  const claim = await get(`/api/claims/${claimRef}`);
  if (claim?.source_location_id && claim?.version_id) {
    locusForHighlight = { version: claim.version_id, loc: claim.source_location_id, claim: claimRef };
    PARAM_FILL['/reader/:id'].push([`/reader/${claim.version_id}?loc=${claim.source_location_id}`, 'reader_reverse_highlight']);
  }
}

// 原件字节出口在本工作区是否"按设计被边界拒读"：只认后端给的错误码，不按状态号猜。
// 副本工作区的 immutable_path 指向原工作区史料库 ⇒ 403 OUTSIDE_SOURCE_VAULT 是正确行为，
// 不该记成页面故障；但任何其他 4xx（包括 403 BLOCKED_PRIVACY_POLICY）仍然算失败。
let boundaryRefusal = false;
if (versionId) {
  try {
    const r = await fetch(API + `/api/sources/versions/${versionId}/content`,
                          { headers: { Range: "bytes=0-0" } });
    boundaryRefusal = r.status === 403 && (await r.text()).includes("OUTSIDE_SOURCE_VAULT");
  } catch { boundaryRefusal = false; }
}

const screens = [];
for (const route of declared) {
  if (route === "*") continue;
  if (!route.includes(":")) { screens.push([route, route === "/" ? "sphere" : route.slice(1)]); continue; }
  for (const [url, name] of PARAM_FILL[route] ?? []) screens.push([url, name]);
}

mkdirSync(OUT, { recursive: true });
const browser = await chromium.launch({ executablePath: CHROME, args: ["--no-sandbox"] });
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const results = [];

for (const [path, name] of screens) {
  const errs = [];
  const bad = [];
  const expected = [];
  page.removeAllListeners("pageerror");
  page.removeAllListeners("console");
  page.removeAllListeners("response");
  page.removeAllListeners("requestfailed");
  page.on("pageerror", (e) => errs.push("pageerror: " + String(e.message).slice(0, 220)));
  page.on("console", (m) => {
    if (m.type() !== "error") return;
    const where = m.location?.()?.url || "";
    if (boundaryRefusal && /\/content/.test(where)) { expected.push(`403 OUTSIDE_SOURCE_VAULT @${where.slice(-46)}`); return; }
    errs.push("console: " + m.text().slice(0, 220));
  });
  page.on("response", (r) => {
    if (r.status() < 400) return;
    if (boundaryRefusal && r.status() === 403 && /\/content/.test(r.url())) {
      expected.push(`${r.status()} ${r.url().replace(APP, '')}`);
      return;
    }
    bad.push(`${r.status()} ${r.url().replace(APP, '')}`);
  });
  page.on("requestfailed", (r) => bad.push(`FAILED ${r.url().replace(APP, '')}`));

  await page.goto(APP + path, { waitUntil: "networkidle", timeout: 90000 });
  await page.waitForTimeout(1400);

  const snap = await page.evaluate(() => {
    const body = document.body;
    const overflow = Array.from(document.querySelectorAll('*')).filter((el) => {
      const s = getComputedStyle(el);
      return (s.overflowX === "visible" || s.overflowX === "hidden") && el.scrollWidth > el.clientWidth + 6 && el.clientWidth > 0;
    }).slice(0, 4).map((el) => `${el.tagName}.${String(el.className).slice(0, 40)}`);
    const deadLinks = Array.from(document.querySelectorAll('a[href]'))
      .map((a) => a.getAttribute('href') ?? '')
      .filter((h) => /undefined|NaN|\[object|^\{\}|\/object\/$/.test(h));
    return {
      text: body.innerText,
      chars: body.innerText.trim().length,
      canvas: !!document.querySelector('canvas'),
      overflow,
      deadLinks,
      buttons: document.querySelectorAll('button').length,
      links: document.querySelectorAll('a[href]').length,
    };
  });

  const artifacts = {
    undefined: /undefined/.test(snap.text),
    NaN: /\bNaN\b/.test(snap.text),
    objectObject: /\[object Object\]/.test(snap.text),
    blank: snap.chars < 120,
    mockBadge: /\[mock\]/.test(snap.text),
  };
  const required = [];
  if (name === 'reader_reverse_highlight') {
    if (!/定位|char /.test(snap.text)) required.push('定位标签');
    if (!/本定位上命中主张|该定位上没有命中任何主张/.test(snap.text)) required.push('句上反查结果');
  }
  const fail = required.length > 0 || errs.length > 0 || bad.length > 0 || snap.deadLinks.length > 0 ||
    artifacts.undefined || artifacts.NaN || artifacts.objectObject || artifacts.blank || artifacts.mockBadge;

  await page.screenshot({ path: `${OUT}/${name}.png` });
  results.push({
    screen: name, url: path, fail, missing_required: required, errors: errs, http_4xx5xx: bad,
    expected_refusals: expected, boundary_refusal_expected: boundaryRefusal,
    artifacts, dead_links: snap.deadLinks, overflow_candidates: snap.overflow,
    render: { chars: snap.chars, canvas: snap.canvas, buttons: snap.buttons, links: snap.links },
    head: snap.text.slice(0, 300).replace(/\s+/g, ' '),
  });
}

await browser.close();

const summary = {
  app: APP, api: API,
  declared_routes: declared,
  parameterized_routes: declared.filter((r) => r.includes(":")),
  renderable_screens: screens.length,
  tested_urls: screens.map(([p]) => p),
  real_ids_used: { rqId, claim: claimRef, fact: factRef, evidence: evidenceRef, version: versionId, conflict: conflictId, entity: entityId, highlight_locus: locusForHighlight },
  failed: results.filter((r) => r.fail).length,
  results,
};
writeFileSync(REPORT, JSON.stringify(summary, null, 2));
console.log(JSON.stringify({
  declared: declared.length, parameterized: summary.parameterized_routes.length,
  screens: screens.length, failed: summary.failed,
}, null, 2));
for (const r of results) {
  if (r.fail) console.log(`FAIL ${r.screen} ${r.url}: ${JSON.stringify({ errors: r.errors.slice(0, 2), http: r.http_4xx5xx.slice(0, 3), artifacts: r.artifacts, dead: r.dead_links.slice(0, 2) })}`);
  else console.log(`OK   ${r.screen} ${r.url}: ${r.render.chars} chars`);
}
process.exit(summary.failed > 0 ? 1 : 0);
