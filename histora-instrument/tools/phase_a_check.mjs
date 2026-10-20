/** Phase A 环境验证：截图 + 计算样式核对（token 是否真的解析出值） */
import { createRequire } from "node:module";
const require = createRequire("D:/Project/历史知识库/hcis/frontend/package.json");
const { chromium } = require("playwright-core");
const CHROME = "C:/Users/手艺人/AppData/Local/ms-playwright/chromium-1243/chrome-win64/chrome.exe";

const browser = await chromium.launch({ executablePath: CHROME, args: ["--no-sandbox"] });
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const errors = [];
page.on("pageerror", (e) => errors.push(String(e.message).slice(0, 200)));
page.on("console", (m) => { if (m.type() === "error") errors.push("console:" + m.text().slice(0, 200)); });
await page.goto("http://localhost:5201/", { waitUntil: "networkidle" });
await page.waitForTimeout(600);

const probe = await page.evaluate(() => {
  const cs = (el) => (el ? getComputedStyle(el) : null);
  const chip = document.querySelector('[class*="bg-chipdisputed-bg"]');
  const gap = document.querySelector('[class*="not-computed"]');
  const readout = document.querySelector('[class*="readout"]');
  const body = cs(document.body);
  return {
    body_bg: body.backgroundColor,
    body_color: body.color,
    body_font: body.fontFamily.slice(0, 40),
    chip_bg: chip ? cs(chip).backgroundColor : "MISSING",
    chip_color: chip ? cs(chip).color : "MISSING",
    gap_border: gap ? cs(gap).borderStyle + " " + cs(gap).borderColor : "MISSING",
    gap_has_hatch: gap ? cs(gap).backgroundImage.includes("repeating-linear") : false,
    readout_family: readout ? cs(readout).fontFamily.slice(0, 30) : "MISSING",
    text_t3: cs(document.querySelector('[class*="text-t3"]'))?.color ?? "MISSING",
    accent: cs(document.querySelector('[class*="text-accentline"]'))?.color ?? "MISSING",
    button_bg: cs(document.querySelector("button[data-slot=button]"))?.backgroundColor ?? "MISSING",
    progress_present: !!document.querySelector('[data-slot="progress"]'),
    select_present: !!document.querySelector('[data-slot="select-trigger"]'),
    tooltip_trigger_count: document.querySelectorAll('[data-slot="tooltip-trigger"], .cursor-help').length,
    h1_count: document.querySelectorAll("h2").length,
  };
});
await page.screenshot({ path: "D:/Project/历史知识库/histora-instrument/design-shots/phaseA_sanity.png", fullPage: true });
await browser.close();
console.log(JSON.stringify({ probe, errors }, null, 1));
