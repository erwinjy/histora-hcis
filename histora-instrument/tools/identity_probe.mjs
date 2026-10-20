/** §3 工作区身份：把"API 说的"和"页面画的"对起来，而不是只看页面有没有字。
 *
 * 用法：node tools/identity_probe.mjs [app_origin]
 * 判定：
 *  1) 页面上的判定徽章文字必须等于 /api/storage/identity 的 verdict（不是前端自己拼的）
 *  2) "N / M 已量测"必须等于后端的 ui_label
 *  3) verdict 不是 MEASURED_MATCH 时，页面不得出现"三方一致"这一类断言
 *     （说明性文字里允许出现"不写「三方一致」"，所以只查断言形式）
 *  4) 三个来源逐行都有值或"未记录"，且缺的那行必须带原因
 */
import { createRequire } from "node:module";
import { fileURLToPath } from "node:url";
import path from "node:path";
import { existsSync, mkdirSync } from "node:fs";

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
const req = createRequire(path.join(ROOT, "hcis", "frontend", "package.json"));
const { chromium } = req("playwright-core");
const CHROME = "C:/Users/手艺人/AppData/Local/ms-playwright/chromium-1243/chrome-win64/chrome.exe";

const APP = process.argv[2] || "http://127.0.0.1:4180";
const OUT = path.join(ROOT, "histora-instrument", "design-shots", "phase_e2");
mkdirSync(OUT, { recursive: true });

const apiRes = await fetch(`${APP}/api/storage/identity`);
if (!apiRes.ok) throw new Error(`IDENTITY_ENDPOINT_${apiRes.status}`);
const id = await apiRes.json();

const browser = await chromium.launch({ executablePath: CHROME, args: ["--no-sandbox"] });
const page = await browser.newPage({ viewport: { width: 1500, height: 980 } });
const errs = [];
page.on("pageerror", (e) => errs.push("PAGEERROR " + String(e).slice(0, 140)));
page.on("console", (m) => { if (m.type() === "error") errs.push("CONSOLE " + m.text().slice(0, 140)); });
await page.goto(`${APP}/tools/storage`, { waitUntil: "networkidle", timeout: 30000 });
await page.waitForTimeout(1600);
const body = await page.evaluate(() => document.body.innerText || "");
await page.screenshot({ path: path.join(OUT, "workspace_identity.png") });
await browser.close();

const checks = [];
const add = (name, ok, note = "") => checks.push({ name, ok, note });

add("verdict 徽章文字来自后端", body.includes(id.verdict), `verdict=${id.verdict}`);
add("显示 N / M 已量测", body.includes(id.ui_label), `ui_label=${id.ui_label}`);
add("三个来源逐行渲染", id.sources.every((s) => body.includes(s.label)),
    id.sources.map((s) => s.key).join(","));
if (id.verdict !== "MEASURED_MATCH") {
  // 只禁"断言形式"，允许解释性文字里出现这个词
  add("未量满时不出现『三方一致 ⇒』式断言", !/三方一致\s*[⇒→]/.test(body));
  add("未量满时不出现 MEASURED_MATCH", !body.includes("MEASURED_MATCH"));
}
add("缺项都带原因", id.sources.filter((s) => s.status !== "MEASURED")
  .every((s) => (s.reason || "").length > 4),
  id.sources.filter((s) => s.status !== "MEASURED").map((s) => s.key).join(",") || "无缺项");
add("runtime 明确标为不计数", body.includes("不计数"));
add("无 pageerror / console error", errs.length === 0, errs.slice(0, 2).join(" | "));

for (const c of checks) console.log(`${c.ok ? "PASS" : "FAIL"} ${c.name}${c.note ? " :: " + c.note : ""}`);
const failed = checks.filter((c) => !c.ok).length;
console.log(`\nAPI verdict=${id.verdict} measured=${id.measured}/${id.expected} consistent=${id.consistent} · ` +
            `browser checks=${checks.length} failed=${failed}`);
console.log(`shot → ${path.join(OUT, "workspace_identity.png")}`);
process.exit(failed ? 1 : 0);
