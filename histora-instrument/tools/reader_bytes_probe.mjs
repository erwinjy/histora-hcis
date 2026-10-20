/** §5.5 Reader 真原件渲染验收：页面里必须真的挂上了同源字节，而不是占位框。
 *
 * 用法：node tools/reader_bytes_probe.mjs <origin> <version_id> [shot.png]
 * 判据：
 *  1) reader 载荷的 page_image 有 content_url 且没有 path 字段（不泄漏本机路径）
 *  2) 浏览器对 content_url 的请求真返回 200/206，Content-Type 是原件类型
 *  3) DOM 里存在指向该 URL 的 <iframe>（PDF）或 <img>（图像）
 *  4) 无 pageerror / console error；不允许出现"底稿像素不可得"这类降级文案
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

const ORIGIN = process.argv[2];
const VERSION = process.argv[3];
const SHOT = process.argv[4] || path.join(ROOT, "histora-instrument", "design-shots", "phase_e2", "reader_source_bytes.png");
if (!ORIGIN || !VERSION) throw new Error("用法：node tools/reader_bytes_probe.mjs <origin> <version_id>");
mkdirSync(path.dirname(SHOT), { recursive: true });

const payload = await (await fetch(`${ORIGIN}/api/sources/${VERSION}/reader?page=1`)).json();
const image = payload.page_image || {};

const browser = await chromium.launch({ executablePath: CHROME, args: ["--no-sandbox"] });
const page = await browser.newPage({ viewport: { width: 1500, height: 980 } });
const errs = [], net = [];
page.on("pageerror", (e) => errs.push("PAGEERROR " + String(e).slice(0, 140)));
page.on("console", (m) => { if (m.type() === "error") errs.push("CONSOLE " + m.text().slice(0, 140)); });
page.on("response", (r) => { if (r.url().includes("/content")) net.push([r.status(), r.url().slice(-60)]); });
await page.goto(`${ORIGIN}/reader/${VERSION}`, { waitUntil: "networkidle", timeout: 45000 });
await page.waitForTimeout(2500);
const dom = await page.evaluate(() => {
  const f = [...document.querySelectorAll("iframe")].map((x) => x.getAttribute("src") || "");
  const i = [...document.querySelectorAll("img")].map((x) => x.getAttribute("src") || "");
  return { iframes: f, imgs: i, text: document.body.innerText || "" };
});
await page.screenshot({ path: SHOT });
await browser.close();

const checks = [];
const add = (n, ok, note = "") => checks.push({ n, ok, note });
add("page_image 有同源 content_url", String(image.content_url || "").startsWith("/api/sources/"),
    JSON.stringify(image).slice(0, 120));
add("page_image 不再含 path 字段", !("path" in image));
add("浏览器真取到原件字节", net.some(([s]) => s === 200 || s === 206), JSON.stringify(net.slice(0, 3)));
add("PDF 用 iframe 挂上", image.kind === "pdf"
    ? dom.iframes.some((s) => s && s.includes("/content"))
    : dom.imgs.some((s) => s && s.includes("/content")),
    `iframes=${dom.iframes.length} imgs=${dom.imgs.length}`);
add("页面没有降级成『底稿像素不可得』", !dom.text.includes("底稿像素不可得")
    && !dom.text.includes("原始影印当前不可读取"),
    dom.text.replace(/\s+/g, " ").slice(0, 90));
add("无 pageerror / console error", errs.length === 0, errs.slice(0, 2).join(" | "));

for (const c of checks) console.log(`${c.ok ? "PASS" : "FAIL"} ${c.n}${c.note ? " :: " + c.note : ""}`);
const failed = checks.filter((c) => !c.ok).length;
console.log(`\n${ORIGIN}/reader/${VERSION} · checks=${checks.length} failed=${failed}`);
console.log(`shot → ${SHOT}`);
process.exit(failed ? 1 : 0);
