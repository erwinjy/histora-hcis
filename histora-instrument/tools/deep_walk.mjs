/** 全站走查：每个路由都开一次，抓错误、抓 undefined/NaN、截图 */
import { createRequire } from "node:module";
const require = createRequire("D:/Project/历史知识库/hcis/frontend/package.json");
const { chromium } = require("playwright-core");
const CHROME = "C:/Users/手艺人/AppData/Local/ms-playwright/chromium-1243/chrome-win64/chrome.exe";
const OUT = "D:/Project/历史知识库/histora-instrument/design-shots";
const ROUTES = [
  ["sphere", "/"],
  ["object", "/object/N9"],
  ["reader", "/reader/N9"],
  ["rq", "/rq/RQ-01"],
  ["timeline", "/timeline"],
  ["coverage", "/coverage"],
  ["conflicts", "/conflicts"],
  ["entities", "/entities"],
  ["tool_models", "/tools/models"],
  ["tool_runs", "/tools/runs"],
];
const browser = await chromium.launch({ executablePath: CHROME, args: ["--no-sandbox"] });
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const rows = [];
for (const [name, path] of ROUTES) {
  const errs = [];
  page.removeAllListeners("pageerror"); page.removeAllListeners("console");
  page.on("pageerror", (e) => errs.push("pageerror: " + String(e.message).slice(0, 160)));
  page.on("console", (m) => { if (m.type() === "error") errs.push("console: " + m.text().slice(0, 160)); });
  await page.goto("http://localhost:5201" + path, { waitUntil: "networkidle" });
  await page.waitForTimeout(700);
  const r = await page.evaluate(() => {
    const txt = document.body.innerText;
    return {
      chars: txt.trim().length,
      panels: document.querySelectorAll("h2").length,
      rows: document.querySelectorAll("tbody tr").length,
      gaps: document.querySelectorAll("[role=note]").length,
      mock: (txt.match(/MOCK/g) || []).length,
      srcTags: (txt.match(/\[GET |\[RC0 |\[未计算|\[mock/g) || []).length,
      notComputed: /未计算|未记录|未接入|尚未查询|BLOCKED|UNIT_RULE_ABSENT|取年失败/.test(txt),
      bad: [...txt.matchAll(/undefined|NaN|\[object/g)].slice(0, 4).map((m) => m[0]),
      overflowX: document.documentElement.scrollWidth > window.innerWidth + 2,
    };
  });
  await page.screenshot({ path: `${OUT}/deep_${name}.png`, fullPage: true });
  rows.push({ name, path, ...r, errs });
}
await browser.close();
console.log(JSON.stringify(rows, null, 1));
