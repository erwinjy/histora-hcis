/**
 * Real-backend UI sweep: every main route must render without a page error, and the
 * derived-data control must actually work from the audit screen.
 *
 * The point is the class of defect a fixture screen cannot show: a page that reads a
 * field the real API never sends crashes on real data while looking fine in mock mode.
 */
import { chromium } from "playwright-core";
import { readFileSync, mkdirSync } from "node:fs";
import { resolve } from "node:path";

const BASE = process.env.HCIS_URL ?? "http://127.0.0.1:5199";
const CHROME = process.env.CHROME_PATH ?? "C:/Users/手艺人/AppData/Local/ms-playwright/chromium-1243/chrome-win64/chrome.exe";
const OUT = resolve(process.env.OUT_DIR ?? "D:/Project/历史知识库/hcis/.scratch/ui-verify");
const SEEDED = JSON.parse(readFileSync(resolve(OUT, "seeded.json"), "utf-8"));
mkdirSync(OUT, { recursive: true });

const ROUTES = ["/", "/sources", "/datasets", "/jobs", "/entities", "/events", "/claims",
  "/conflicts", "/timeline", "/graph", "/research", "/acquisition", "/audit", "/settings",
  "/settings/models"];

const results = [];
const check = (name, ok, detail) => {
  results.push({ name, ok: Boolean(ok), detail: detail === undefined ? null : String(detail).slice(0, 300) });
  console.log(`${ok ? "PASS" : "FAIL"}  ${name}${ok ? "" : ` — ${String(detail).slice(0, 300)}`}`);
};

const browser = await chromium.launch({ executablePath: CHROME, args: ["--no-sandbox"] });
const page = await browser.newPage({ viewport: { width: 1440, height: 1200 } });
page.setDefaultTimeout(45000);
let errors = [];
const badResponses = [];
page.on("pageerror", (e) => errors.push(`${e.name}: ${String(e.message).slice(0, 200)}`));
page.on("console", (m) => { if (m.type() === "error") errors.push(`console: ${m.text().slice(0, 200)}`); });
// A console 404 line carries no URL, which made one report entry unfixable. Record the
// request itself so "the / page logged a 404" names the resource or disappears.
page.on("response", (r) => { if (r.status() >= 400) badResponses.push(`${r.status()} ${r.url().slice(0, 180)}`); });

for (const route of ROUTES) {
  errors = [];
  const responseMark = badResponses.length;
  let text = "";
  try {
    await page.goto(`${BASE}${route}`, { waitUntil: "networkidle", timeout: 60000 });
    text = await page.evaluate(() => document.body.innerText || "");
  } catch (error) {
    check(`route ${route} loads`, false, error.message);
    continue;
  }
  check(`route ${route} renders content`, text.trim().length > 200, text.slice(0, 120));
  check(`route ${route} has no page error`, errors.length === 0,
        [errors.slice(0, 3).join(" | "), badResponses.slice(responseMark).join(" | ")]
          .filter(Boolean).join(" || "));
  check(`route ${route} is not the fixture UI`, !/FIXTURE UI|非真实数据/.test(text), "fixture banner");
}

const ming = SEEDED.seeded.find((s) => s.title === "明代倉糧與田土表");
const versionId = ming?.imported?.source_version_id;
try {
  await page.goto(`${BASE}/audit`, { waitUntil: "networkidle", timeout: 60000 });
  let text = await page.evaluate(() => document.body.innerText || "");
  check("audit page lists measured derived layers",
    ["extraction", "graph", "parsed_artifacts", "sources"].every((k) => text.includes(k)),
    ["extraction", "graph", "parsed_artifacts", "sources"].filter((k) => !text.includes(k)));
  check("audit trail shows real events with real ids",
    /SOURCE_IMPORT|PIPELINE|DERIVED_RESET|JOB_/.test(text), text.slice(0, 200));

  await page.fill('input[placeholder="source_version_id"]', versionId ?? "");
  errors = [];
  await page.click('button:has-text("刪除並重建")');
  await page.waitForFunction(() => /vault_bytes_present|SOURCE_VERSION_NOT_FOUND|Error/i.test(document.body.innerText || ""),
    null, { timeout: 180000 });
  text = await page.evaluate(() => document.body.innerText || "");
  check("derived reset ran from the UI and reported deletions",
    /vault_bytes_present":true/.test(text) && /"observations":\s*[1-9]/.test(text) && !/fixture/.test(text),
    (text.match(/\{"source_version_id".{0,300}/s) || [text.slice(0, 200)])[0]);
  check("derived reset rebuilt the structured pipeline",
    /"pipeline":"structured"/.test(text) && /"status":"SUCCEEDED"/.test(text),
    (text.match(/"rebuild".{0,200}/s) || ["none"])[0]);
  check("reset left no page error", errors.length === 0, errors.slice(0, 2).join(" | "));
  await page.screenshot({ path: `${OUT}/real-audit-reset.png`, fullPage: true, timeout: 30000 });

  await page.goto(`${BASE}/datasets/${versionId}`, { waitUntil: "networkidle", timeout: 60000 });
  text = await page.evaluate(() => document.body.innerText || "");
  check("dataset reader shows the Ming rows", /萬曆|崇禎/.test(text), text.slice(0, 160));
  check("a normalised historical unit is visible",
    /SQUARE_METRE|LITRE|GRAM/.test(text), (text.match(/SQUARE_METRE|LITRE|GRAM/) || ["none"])[0]);
  check("an absent conversion rule stays visible as a refusal",
    /UNIT_RULE_ABSENT|無換算規則|無對應換算規則|古怪單位/.test(text), text.slice(0, 200));
  check("no fabricated conversion rule is displayed", !/metrology@v1\.4/.test(text), "hardcoded rule version");
  check("dataset page has no page error", errors.length === 0, errors.slice(0, 2).join(" | "));
  await page.screenshot({ path: `${OUT}/real-dataset.png`, fullPage: true, timeout: 30000 });

  await page.goto(`${BASE}/claims`, { waitUntil: "networkidle", timeout: 60000 });
  text = await page.evaluate(() => document.body.innerText || "");
  check("claims page lists claims extracted from the real corpus",
    /崇禎|京師|虜兵|牆子嶺|戒嚴|賊/.test(text), text.slice(0, 200));
  await page.screenshot({ path: `${OUT}/real-claims.png`, fullPage: true, timeout: 30000 });

  // Entities: list + detail are where a fixture-shaped component finally meets the real
  // payload. The list used to read e.entity.entity_id while the API returned a flat row,
  // so it only ever rendered in mock mode — no route-level check could see that.
  let listText = "";
  let detailText = "";
  await page.goto(`${BASE}/entities`, { waitUntil: "networkidle", timeout: 60000 });
  const entityRows = await page.evaluate(async () => {
    const res = await fetch("/api/entities");
    const body = await res.json();
    return body.entities || [];
  });
  listText = await page.evaluate(() => document.body.innerText || "");
  check("entities list is non-empty on real data", entityRows.length > 0, JSON.stringify(entityRows).slice(0, 140));  check("entities list carries both counts as numbers",
    entityRows.length > 0 && entityRows.every((e) => typeof e.source_count_raw === "number"
      && typeof e.source_count_independent === "number" && typeof e.mentions === "number"),
    JSON.stringify(entityRows[0] ?? {}).slice(0, 200));
  check("entities list has no page error", errors.length === 0, errors.slice(0, 3).join(" | "));

  const entityId = entityRows[0]?.entity_id;
  check("an entity id is present from the real API", Boolean(entityId), JSON.stringify(entityRows[0] ?? {}).slice(0, 160));
  if (entityId) {
    errors = [];
    await page.goto(`${BASE}/entities/${encodeURIComponent(entityId)}`, { waitUntil: "networkidle", timeout: 60000 });
    detailText = await page.evaluate(() => document.body.innerText || "");
    check("entity detail renders on real data", detailText.trim().length > 300, detailText.slice(0, 160));
    check("entity detail quotes the real source text",
      /崇禎|虜|京師|開封|牆子嶺|戒嚴|賊|萬曆/.test(detailText), detailText.slice(0, 200));
    check("entity detail shows raw and independent counts together",
      /raw|獨立|independent/i.test(detailText), "counts");
    check("entity detail has no page error", errors.length === 0, errors.slice(0, 3).join(" | "));
    check("external benchmark block is present", /外部基準候補|外部基准候选/.test(detailText), detailText.slice(0, 120));
    try {
      await page.click('button:has-text("按地名检索外部候选")', { timeout: 15000 });
      await page.waitForFunction(() => /answered|blocked|無法連接後端|BACKEND_UNREACHABLE/.test(document.body.innerText || ""),
        null, { timeout: 240000 });
      detailText = await page.evaluate(() => document.body.innerText || "");
      check("external search reports a measured state per provider",
        /answered|blocked/.test(detailText), (detailText.match(/status[\s\S]{0,240}/) || ["none"])[0]);
    } catch (error) {
      check("external search completes", false, error.message);
    }
      await page.screenshot({ path: `${OUT}/real-entity.png`, fullPage: true, timeout: 30000 });
  }

  // Detail pages: list routes passing says nothing about a detail screen that reads a
  // field the real API never sends (this is exactly how the entity page hid its crash).
  const detailIds = await page.evaluate(async () => {
    const grab = async (url) => {
      try {
        const res = await fetch(url);
        const body = await res.json();
        const arr = Array.isArray(body) ? body
          : (Object.values(body ?? {}).find(Array.isArray) ?? []);
        return arr.slice(0, 2)
          .map((x) => (x && (x.event_id ?? x.claim_id ?? x.fact_candidate_id ?? x.id)) ?? null)
          .filter(Boolean);
      } catch (e) { return []; }
    };
    return {
      claims: await grab("/api/claims?limit=3"),
      events: await grab("/api/events?limit=3"),
      facts: await grab("/api/fact_candidates?limit=3"),
      conflicts: await grab("/api/conflicts?limit=3"),
    };
  });
  const detailRoutes = [
    ...detailIds.claims.map((id) => [`/claims/${id}`, "claim detail"]),
    ...detailIds.events.map((id) => [`/events/${id}`, "event detail"]),
    ...detailIds.facts.map((id) => [`/facts/${id}`, "fact candidate detail"]),
    ...detailIds.conflicts.map((id) => [`/conflicts/${id}`, "conflict detail"]),
  ];
  check("real detail ids were obtainable from the API", detailRoutes.length >= 4,
    JSON.stringify(detailIds).slice(0, 200));
  for (const [route, label] of detailRoutes) {
    errors = [];
    try {
      await page.goto(`${BASE}${route}`, { waitUntil: "networkidle", timeout: 60000 });
    } catch (error) {
      check(`${label} ${route} loads`, false, error.message);
      continue;
    }
    const body = await page.evaluate(() => document.body.innerText || "");
    check(`${label} ${route} renders content`, body.trim().length > 200, body.slice(0, 120));
    check(`${label} ${route} has no page error`, errors.length === 0, errors.slice(0, 2).join(" | "));
  }
  await page.screenshot({ path: `${OUT}/real-details.png`, fullPage: true, timeout: 30000 });
} catch (error) {
  check("interaction phase completed", false, `${error.name}: ${String(error.message).slice(0, 240)}`);
} finally {
  await browser.close();
}

const failed = results.filter((r) => !r.ok);
console.log(JSON.stringify({ total: results.length, failed: failed.length, failures: failed,
                             http_4xx_and_5xx: badResponses.slice(0, 40) }, null, 2));
process.exit(failed.length ? 1 : 0);
