/** F13 / 封板复跑：两套浏览器 Profile 的真 DOM 走查（不写死屏数，不硬编码路由）。
 *
 * 用法：
 *   node tools/rc0_browser_sweep.mjs --api http://127.0.0.1:18993 --web 4181 \
 *        --profile real --out histora-instrument/reports/rc0_browser_real.json
 *
 * 三条不容妥协：
 *  1. 路由来自 src/App.tsx 的 <Route path>，"覆盖了 N 屏"必须是数出来的；
 *  2. 参数化路由要真实 id（向运行中的实例要）；要不到就记 SKIPPED_NO_DATA 并写原因，
 *     绝不编一个 id 让页面演一遍"看起来能用"；
 *  3. 空 Profile 必须证明"没有语料"：库里逐类计数为 0，且 /api/gates 里
 *     没有任何 corpus_* 报 SUCCEEDED —— 空不等于绿。
 */
import { createRequire } from "node:module";
import { spawn } from "node:child_process";
import { readFileSync, writeFileSync, mkdirSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, "..");           // histora-instrument
const PARENT = path.resolve(ROOT, "..");
const require = createRequire(path.join(PARENT, "hcis", "frontend", "package.json"));
const { chromium } = require("playwright-core");
const CHROME = "C:/Users/手艺人/AppData/Local/ms-playwright/chromium-1243/chrome-win64/chrome.exe";

const argv = Object.fromEntries(process.argv.slice(2)
  .map((a, i, arr) => (a.startsWith("--") ? [a.slice(2), arr[i + 1]] : null))
  .filter(Boolean));
const API = argv.api || "http://127.0.0.1:18993";
const WEB_PORT = Number(argv.web || 4181);
const PROFILE = argv.profile || "real";
const OUT = path.resolve(PARENT, argv.out || `histora-instrument/reports/rc0_browser_${PROFILE}.json`);
const SHOTS = path.resolve(PARENT, argv.shots || `histora-instrument/design-shots/rc0_${PROFILE}`);
const BAD = ["[object Object]", "NaN"];

const appSource = readFileSync(path.join(ROOT, "src", "App.tsx"), "utf8");
const declared = [...appSource.matchAll(/<Route\s+path="([^"]+)"/g)].map((m) => m[1]).filter((p) => p !== "*");
const parameterized = declared.filter((p) => p.includes(":"));
const statics = declared.filter((p) => !p.includes(":"));

const api = async (p) => {
  try {
    const r = await fetch(API + p);
    return r.ok ? await r.json() : null;
  } catch { return null; }
};

const pick = (rows, keys) => {
  for (const r of rows || []) for (const k of keys) if (r?.[k]) return r[k];
  return null;
};

const main = async () => {
  mkdirSync(SHOTS, { recursive: true });
  // 语料 id 一律向运行中的实例要。逐个 await 而不是 Promise.all + 位置解构：
  // 上一版就是位置错位把 /api/coverage 的返回当成 questions，于是 /rq/:id 永远"没数据"。
  const sources = await api("/api/sources?limit=30");
  const claims = await api("/api/claims?limit=10");
  const facts = await api("/api/fact_candidates?limit=10");
  const entities = await api("/api/entities?limit=10");
  const questions = await api("/api/research/questions");
  const coverages = await api("/api/coverage?limit=10");
  const firstFact = (facts?.facts || [])[0];
  const factDetail = firstFact ? await api(`/api/fact_candidates/${firstFact.id ?? firstFact.fact_id}`) : null;
  const evidenceRow = (factDetail?.supporting_evidence || [])[0];
  const ids = {
    object: pick(entities?.entities, ["entity_id", "id"]),
    reader: pick(sources?.sources, ["source_version_id", "version_id"]),
    rq: pick(questions?.questions, ["id"]),
    claim: pick(claims?.claims || claims?.items, ["id", "claim_id"]),
    fact: firstFact?.id ?? firstFact?.fact_id ?? null,
    // 证据 id 从真事实的证据列表里取：顺带把 GAP-E28 的"事实→证据"链在浏览器层再走一次
    evidence: evidenceRow?.id ?? evidenceRow?.evidence_id ?? null,
  };
  const corpusCounts = {
    sources: (sources?.sources || []).length,
    claims: (claims?.claims || claims?.items || []).length,
    fact_candidates: (facts?.facts || []).length,
    entities: (entities?.entities || []).length,
    questions: (questions?.questions || []).length,
    cells: (coverages?.cells || []).length,
  };
  // URL 集合与 tools/exe_ui_verify.mjs 同一模型：静态路由 + AppShell 的 TOOLS 逐个展开
  // + 参数化路由用实例里真 id 填。少一类就是一次静默缩面，封板不许缩面。
  const shellSource = readFileSync(path.join(ROOT, "src", "flows", "shell", "AppShell.tsx"), "utf8");
  const toolsBlock = shellSource.slice(shellSource.indexOf("export const TOOLS"),
                                       shellSource.indexOf("export const VIEWS"));
  const toolIds = [...toolsBlock.matchAll(/\{\s*id:\s*'([a-z_]+)',\s*label:/g)].map((m) => m[1]);
  const urls = [];
  for (const p of statics) urls.push({ url: p, kind: "static", needs: [] });
  for (const id of toolIds) urls.push({ url: `/tools/${id}`, kind: "tool", needs: [] });
  for (const p of parameterized) {
    if (p === "/tools/:id") continue;                 // 已由 toolIds 逐个展开
    const name = p.split("/")[1];                     // /object/:id → object
    const value = ids[name];
    urls.push({ url: value ? p.replace(/:id/, value) : null, kind: "parameterized",
                needs: [name], resolved: Boolean(value), raw: p });
  }
  // /object/:id 要按对象种类各走一遍：事实页/证据页/主张页的渲染路径与实体页不同，
  // 只测实体页会漏掉那一整类死端（GAP-E28 就是这么被发现的）。
  const kinds = [["entity", ids.object], ["claim", ids.claim], ["fact", ids.fact],
                 ["evidence", ids.evidence]];
  for (const [kind, value] of kinds) {
    if (value) urls.push({ url: `/object/${value}?kind=${kind.toUpperCase()}`,
                           kind: "object_kind", needs: [kind], resolved: true,
                           raw: `/object/:id?kind=${kind}` });
  }
  const realIdsUsed = urls.filter((u) => u.resolved && u.kind !== "static" && u.kind !== "tool").length;

  const browser = await chromium.launch({ executablePath: CHROME, args: ["--no-sandbox"] });
  const results = []; const skips = [];
  let pageErrors = 0, consoleErrors = 0, failedRequests = 0;
  const target = `http://127.0.0.1:${WEB_PORT}`;

  for (const item of urls) {
    if (!item.url) {
      skips.push({ route: item.raw, reason: "SKIPPED_NO_DATA：这个实例里没有 " +
        `${item.needs[0]} 的真实 id ⇒ 不编一个 id 让页面演一遍"看起来能用"` });
      continue;
    }
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    const url = item.url;
    const errs = []; const cons = []; const net = [];
    const onPageErr = (e) => errs.push(String(e).slice(0, 160));
    const onConsole = (m) => { if (m.type() === "error") cons.push(m.text().slice(0, 160)); };
    const onFail = (r) => net.push(`${r.url().slice(-60)} ${r.failure()?.errorText}`);
    page.on("pageerror", onPageErr); page.on("console", onConsole); page.on("requestfailed", onFail);
    let chars = 0, leaked = [];
    try {
      await page.goto(target + url, { waitUntil: "networkidle", timeout: 45000 });
      await page.waitForTimeout(700);
      chars = (await page.evaluate(() => document.body.innerText.length)) || 0;
      const text = await page.evaluate(() => document.body.innerText);
      leaked = BAD.filter((b) => text.includes(b));
      await page.screenshot({ path: path.join(SHOTS, (url.replace(/[^a-z0-9]+/gi, "_") || "root") + ".png") });
    } catch (e) {
      errs.push("NAVIGATE_FAILED " + String(e).slice(0, 120));
    }
    page.removeListener("pageerror", onPageErr); page.removeListener("console", onConsole);
    page.removeListener("requestfailed", onFail);
    await page.close();
    pageErrors += errs.length; consoleErrors += cons.length; failedRequests += net.length;
    results.push({ url, route: item.raw || url, kind: item.kind, chars,
                   page_errors: errs, console_errors: cons.slice(0, 4),
                   failed_requests: net.slice(0, 4), literal_leaks: leaked });
  }
  await browser.close();

  const gatesBody = await api("/api/gates");
  const groups = {};
  const corpusSucceeded = [];
  for (const [k, rows] of Object.entries(gatesBody?.groups || {})) {
    groups[k] = rows.length;
    for (const r of rows) if (k === "research_corpus" && r.status === "SUCCEEDED") corpusSucceeded.push(r.gate);
  }
  const identity = await api("/api/storage/identity");

  const failed = results.filter((r) => r.page_errors.length || r.console_errors.length
    || r.failed_requests.length || r.literal_leaks.length || r.chars < 200);
  const vacuous = PROFILE === "empty" && Object.values(corpusCounts).some((v) => v > 0);
  // real：至少要把 /object /reader /rq 三条参数化链各跑一次真 id
  const neededParams = ["object", "reader", "rq"];
  const resolvedNeeded = neededParams.filter((k) => ids[k]).length;
  const status = (PROFILE === "empty"
    ? (!corpusSucceeded.length && !failed.length && !vacuous && realIdsUsed === 0 ? "PASS" : "FAIL")
    : (!failed.length && resolvedNeeded >= 3 ? "PASS" : "FAIL"));

  const envelope = {
    rc0_profile: PROFILE, tool: "tools/rc0_browser_sweep.mjs",
    app_origin: target, api_origin: API,
    declared_routes: declared.length, parameterized_routes: parameterized.length,
    static_routes: statics.length,
    renderable_screens: results.length, tested_urls: results.map((r) => r.url),
    real_ids_used: realIdsUsed, ids, corpus_counts: corpusCounts,
    skipped_no_data: skips, failed: failed.length, fail_lines: failed.slice(0, 8),
    tallies: { page_errors: pageErrors, console_errors: consoleErrors, failed_requests: failedRequests },
    gates: groups, corpus_succeeded_rows: corpusSucceeded,
    workspace_id: identity?.runtime_resolution?.workspace_id || null,
    identity_verdict: identity?.verdict || null,
    min_chars: results.length ? Math.min(...results.map((r) => r.chars)) : null,
    status, rc0_status: status, results,
    generated_at: new Date().toISOString(),
    measured_at: new Date().toISOString(),
  };
  writeFileSync(OUT, JSON.stringify(envelope, null, 2));
  console.log(`profile=${PROFILE} declared=${declared.length} parameterized=${parameterized.length} ` +
    `renderable=${results.length} skipped=${skips.length} failed=${failed.length} ` +
    `real_ids=${realIdsUsed} min_chars=${envelope.min_chars} corpus_succeeded=${corpusSucceeded.length} ` +
    `status=${status}`);
  console.log("→ " + OUT);
  process.exit(status === "PASS" ? 0 : 1);
};

main().catch((e) => { console.error("SWEEP_CRASH", e); process.exit(2); });
