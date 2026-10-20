/** 桌面 exe 的真浏览器验收（自动枚举路由，不手写清单，不写死屏数）。
 *
 * 用法：node desktop/verify_exe_ui.mjs <base_url> [out_dir]
 *
 * 三条不容妥协的口径：
 * 1. 路由来自 src/App.tsx 的 <Route path>，工具页 id 来自 AppShell 的 TOOLS 块，
 *    "覆盖了 N 屏"必须是数出来的，不是声明的。
 * 2. 参数化路由要真实的 id：向运行中的实例要；要不到就记 SKIPPED_NO_DATA 并写明原因，
 *    绝不编一个 id 让页面演一遍"看起来能用"。
 * 3. 判定看像素与运行时：pageerror / console error / 请求失败 / 空白 body /
 *    [object Object] 与 NaN 泄漏，任一即 FAIL。
 */
import { createRequire } from "node:module";
import { readFileSync, mkdirSync, existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import path from "node:path";

/** 自我定位：从脚本所在目录往上找项目根（同时含 hcis/frontend 与 histora-instrument/src）。
 *  这份文件既放在 desktop/ 也被复制到 histora-instrument/tools/，写死相对层级
 *  会在其中一个位置指到不存在的包 —— 量具必须走到哪儿都能自证位置。 */
function findRoot(start) {
  let dir = start;
  for (let i = 0; i < 6; i += 1) {
    if (existsSync(path.join(dir, "hcis", "frontend", "package.json"))
      && existsSync(path.join(dir, "histora-instrument", "src", "App.tsx"))) return dir;
    dir = path.dirname(dir);
  }
  throw new Error(`PROJECT_ROOT_NOT_FOUND from ${start}`);
}

const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = findRoot(HERE);
const require = createRequire(path.join(ROOT, "hcis", "frontend", "package.json"));
const { chromium } = require("playwright-core");
const CHROME = "C:/Users/手艺人/AppData/Local/ms-playwright/chromium-1243/chrome-win64/chrome.exe";

const SRC = path.join(ROOT, "histora-instrument", "src");
const BASE = process.argv[2] || "http://127.0.0.1:8899";
const OUT = process.argv[3] || path.join(HERE, "shots");
const BAD = ["[object Object]", "NaN", "undefined"];

/* ------------------------------------------------------------ 路由自动枚举 */
const appSource = readFileSync(path.join(SRC, "App.tsx"), "utf8");
const declared = [...appSource.matchAll(/<Route\s+path="([^"]+)"/g)].map((m) => m[1])
  .filter((p) => p !== "*");
const parameterized = declared.filter((p) => p.includes(":"));
const statics = declared.filter((p) => !p.includes(":"));

const shellSource = readFileSync(path.join(SRC, "flows", "shell", "AppShell.tsx"), "utf8");
const toolsBlock = shellSource.slice(shellSource.indexOf("export const TOOLS"),
                                     shellSource.indexOf("export const VIEWS"));
const toolIds = [...toolsBlock.matchAll(/\{\s*id:\s*'([a-z_]+)',\s*label:/g)].map((m) => m[1]);

const api = async (p) => {
  try {
    const r = await fetch(BASE + p);
    return r.ok ? await r.json() : null;
  } catch {
    return null;
  }
};

// 参数化路由要真实的 id：字段名按实测响应取（/api/sources 的行是
// {source_id, source_version_id, ...}，没有 id / latest_version_id）。
const sourcesBody = await api("/api/sources");
const ids = {
  object: (await api("/api/entities"))?.entities?.[0]?.entity_id ?? null,
  reader: sourcesBody?.sources?.[0]?.source_version_id ?? null,
  rq: (await api("/api/research/questions"))?.questions?.[0]?.id ?? null,
};

const urls = [];
for (const p of statics) urls.push({ url: p, kind: "static", needs: [] });
for (const id of toolIds) urls.push({ url: `/tools/${id}`, kind: "tool", needs: [] });
for (const p of parameterized) {
  if (p === "/tools/:id") continue;              // 已由 toolIds 逐个展开，不重复计
  const name = p.split("/")[1];                 // object/:id → object
  const value = ids[name];
  urls.push({ url: value ? p.replace(`:${p.split("/:")[1]}`, value) : null,
              kind: "parameterized", needs: [name], resolved: Boolean(value), raw: p });
}

mkdirSync(OUT, { recursive: true });
const browser = await chromium.launch({ executablePath: CHROME, args: ["--no-sandbox"] });
const results = [];
let failures = 0, skipped = 0;

for (const target of urls) {
  if (!target.url) {
    skipped += 1;
    results.push({ ...target, ok: null, verdict: "SKIPPED_NO_DATA" });
    console.log(`SKIP ${target.raw} :: 实例里没有${target.needs[0]}的真实 id（空工作区），不编造`);
    continue;
  }
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  const errs = [];
  page.on("pageerror", (e) => errs.push("PAGEERROR " + String(e).slice(0, 140)));
  page.on("console", (m) => { if (m.type() === "error") errs.push("CONSOLE " + m.text().slice(0, 140)); });
  page.on("requestfailed", (r) => errs.push("REQFAILED " + r.url().slice(-90)));
  const rec = { ...target, status: null, chars: 0, leaks: [], errors: errs };
  try {
    const resp = await page.goto(BASE + target.url, { waitUntil: "networkidle", timeout: 30000 });
    rec.status = resp ? resp.status() : 0;
    await page.waitForTimeout(600);
    const body = await page.evaluate(() => document.body.innerText || "");
    rec.chars = body.trim().length;
    rec.leaks = BAD.filter((t) => body.includes(t));
    rec.head = body.replace(/\s+/g, " ").slice(0, 110);
    rec.shot = path.join(OUT, (target.url === "/" ? "home" : target.url.replace(/\W+/g, "_")) + ".png");
    await page.screenshot({ path: rec.shot });
  } catch (e) {
    rec.errors.push("NAVIGATE " + String(e).slice(0, 140));
  }
  rec.ok = rec.status === 200 && rec.chars > 40 && !rec.leaks.length && !rec.errors.length;
  rec.verdict = rec.ok ? "PASS" : "FAIL";
  if (!rec.ok) failures += 1;
  console.log(`${rec.verdict} ${target.url} status=${rec.status} chars=${rec.chars}` +
              `${rec.leaks.length ? " leaks=" + rec.leaks.join(",") : ""}` +
              `${rec.errors.length ? " errors=" + rec.errors.slice(0, 2).join(" | ") : ""}`);
  results.push(rec);
  await page.close();
}

/* ------------------------------------------------------- 交互抽查：不点示例行 */
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const interErrs = [];
page.on("pageerror", (e) => interErrs.push(String(e).slice(0, 140)));
let clickLabel = null;
try {
  await page.goto(BASE + "/", { waitUntil: "networkidle", timeout: 30000 });
  await page.waitForTimeout(900);
  await page.screenshot({ path: path.join(OUT, "home_before_click.png") });
  clickLabel = await page.evaluate(() => {
    const bs = [...document.querySelectorAll("button")].map((b) => b.innerText.trim());
    return bs.find((t) => t && t.length > 1 && !/^[0-9.,%]+$/.test(t)) || null;
  });
  if (clickLabel) {
    await page.getByRole("button", { name: clickLabel, exact: false }).first().click();
    await page.waitForTimeout(1000);
    await page.screenshot({ path: path.join(OUT, "home_after_click.png") });
  }
  interErrs.forEach((e) => console.log("FAIL 交互抽查 " + e));
  if (interErrs.length) failures += 1;
  else console.log(`PASS 交互抽查 · 点的是真实渲染出的按钮 "${clickLabel || "（首页无可点按钮）"}"`);
} catch (e) {
  failures += 1;
  console.log("FAIL 交互抽查 " + String(e).slice(0, 140));
}
await browser.close();

const renderable = results.filter((r) => r.verdict !== "SKIPPED_NO_DATA").length;
console.log(`\nURL=${BASE}`);
console.log(`declared_routes=${declared.length} parameterized_routes=${parameterized.length} ` +
            `tool_pages=${toolIds.length} renderable_screens=${renderable} ` +
            `tested_urls=${results.filter((r) => r.url).length} skipped_no_data=${skipped} ` +
            `failed=${failures}`);
console.log(`shots → ${OUT}`);
process.exit(failures ? 1 : 0);
