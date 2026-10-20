/** 壳层走查：球首页 + 侧栏折叠/展开 + 两个工具页 */
import { createRequire } from "node:module";
const require = createRequire("D:/Project/历史知识库/hcis/frontend/package.json");
const { chromium } = require("playwright-core");
const CHROME = "C:/Users/手艺人/AppData/Local/ms-playwright/chromium-1243/chrome-win64/chrome.exe";
const OUT = "D:/Project/历史知识库/histora-instrument/design-shots";
const browser = await chromium.launch({ executablePath: CHROME, args: ["--no-sandbox"] });
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const errs = [];
page.on("pageerror", (e) => errs.push("pageerror: " + String(e.message).slice(0, 200)));
page.on("console", (m) => { if (m.type() === "error") errs.push("console: " + m.text().slice(0, 200)); });
const out = {};

await page.goto("http://localhost:5201/", { waitUntil: "networkidle" });
await page.waitForTimeout(800);
out.home = await page.evaluate(() => ({
  canvas: !!document.querySelector("canvas"),
  railWidth: document.querySelector("aside")?.getBoundingClientRect().width ?? null,
  navCount: document.querySelectorAll("aside a").length,
  strip: (document.querySelector("footer")?.innerText || "").replace(/\s+/g, " ").slice(0, 90),
  stripHeight: document.querySelector("footer")?.getBoundingClientRect().height ?? null,
}));
await page.screenshot({ path: `${OUT}/shell_1_sphere.png` });

await page.hover("aside");
await page.waitForTimeout(500);
out.railExpanded = await page.evaluate(() => document.querySelector("aside")?.getBoundingClientRect().width ?? null);
await page.screenshot({ path: `${OUT}/shell_2_rail_open.png` });

for (const id of ["models", "audit"]) {
  await page.goto(`http://localhost:5201/tools/${id}`, { waitUntil: "networkidle" });
  await page.waitForTimeout(500);
  out[id] = await page.evaluate(() => ({
    h2: [...document.querySelectorAll("h2")].map((h) => h.textContent).slice(0, 4),
    rows: document.querySelectorAll("tbody tr").length,
    gapNotes: [...document.querySelectorAll("[role=note]")].length,
    bodyHas: {
      blocked: /BLOCKED_PRIVACY_POLICY/.test(document.body.innerText),
      notQueried: /NOT_QUERIED|尚未查询/.test(document.body.innerText),
      endpointTags: /\[GET \//.test(document.body.innerText),
    },
    badText: [...document.body.innerText.matchAll(/undefined|NaN|\[object/g)].slice(0, 3).map((m) => m[0]),
  }));
  await page.screenshot({ path: `${OUT}/shell_3_tool_${id}.png` });
}
out.errs = errs;
await browser.close();
console.log(JSON.stringify(out, null, 1));
