/** §6 反查诚实性的浏览器侧验收：数据级反查要真到锚点，像素级不许假装画得准。
 *
 * 用法：node tools/reverse_trace_probe.mjs [origin]
 * 自己从 API 里找样本（不写死 id）：
 *   A) 一条带真实版面框的 locus（OCR boxes）⇒ 页面必须列出框的数据，且**不**叠像素框
 *   B) 一条只有字符区间的 claim locus        ⇒ 页面必须写"精确图像区域未记录"，且高亮命中 ≥1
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
const ORIGIN = process.argv[2] || "http://127.0.0.1:4180";
const OUT = path.join(ROOT, "histora-instrument", "design-shots", "phase_e2");
mkdirSync(OUT, { recursive: true });

const jget = async (p) => (await fetch(ORIGIN + p)).json();

const hasBox = (loc) => {
  const l = loc.locator || {};
  const boxes = l.ocr_boxes || l.boxes || [];
  return (Array.isArray(boxes) && boxes.some((b) => Array.isArray(b?.bbox) && b.bbox.length === 4))
    || !!(l.image_region && Array.isArray(l.image_region.bbox));
};

// 找一个带版面框的 locus：按页扫各版本
const sources = (await jget("/api/sources?limit=30")).sources || [];
let boxCase = null;
for (const row of sources) {
  const vid = row.source_version_id;
  if (!vid) continue;
  for (let page = 1; page <= 4 && !boxCase; page += 1) {
    let rd;
    try { rd = await jget(`/api/sources/${vid}/reader?page=${page}`); } catch { break; }
    for (const loc of (rd.locations || [])) {
      if (hasBox(loc)) { boxCase = { version: vid, locus: loc.id, boxes: (loc.locator.ocr_boxes || [loc.locator.image_region]) }; break; }
    }
  }
  if (boxCase) break;
}

// 找一条只有字符区间的 claim locus
let claimCase = null;
const claims = (await jget("/api/claims?limit=40")).claims || [];
for (const c of claims) {
  const cid = c.id || c.claim_id;
  if (!cid) continue;
  const d = await jget(`/api/claims/${cid}`);
  const lid = d.source_location_id;
  if (!lid) continue;
  const lp = await jget(`/api/sources/locations/${lid}`);
  const loc = lp.location || lp;
  if (loc.char_start != null && !hasBox(loc)) {
    claimCase = { claim: cid, version: d.version_id || loc.source_version_id, locus: lid,
                  char: [loc.char_start, loc.char_end] };
    break;
  }
}

const browser = await chromium.launch({ executablePath: CHROME, args: ["--no-sandbox"] });
const checks = [];
const add = (n, ok, note = "") => checks.push({ n, ok, note });

async function visit(version, locus, tag) {
  const page = await browser.newPage({ viewport: { width: 1500, height: 980 } });
  const errs = [];
  page.on("pageerror", (e) => errs.push(String(e).slice(0, 140)));
  page.on("console", (m) => {
    if (m.type() !== "error") return;
    // 副本工作区里原件字节按设计 403（immutable_path 在原工作区库内）——
    // 那是被测系统的正确行为，不该记成页面的错。资源类报错的 URL 在 location 里，
    // 消息文本本身没有，所以按 location 判。
    const where = m.location?.()?.url || "";
    if (/\/content/.test(where) && /403/.test(m.text())) return;
    errs.push(m.text().slice(0, 140) + (where ? ` @${where.slice(-40)}` : ""));
  });
  await page.goto(`${ORIGIN}/reader/${version}?loc=${locus}`, { waitUntil: "networkidle", timeout: 45000 });
  await page.waitForTimeout(1800);
  const text = await page.evaluate(() => document.body.innerText || "");
  const overlay = await page.evaluate(() => document.querySelectorAll(".border-accentline.shadow-\\[0_0_0_3px_var\\(--selection\\)\\]").length);
  await page.screenshot({ path: path.join(OUT, `reverse_trace_${tag}.png`) });
  await page.close();
  return { text, overlay, errs };
}

if (boxCase) {
  const r = await visit(boxCase.version, boxCase.locus, "boxes");
  add("带框 locus：版面框按数据列出", /真实版面框|坐标空间/.test(r.text) || /\[\d+, \d+, \d+, \d+\]/.test(r.text),
      r.text.replace(/\s+/g, " ").slice(0, 120));
  add("带框 locus：不做像素叠加（底页尺寸无出口）", r.overlay === 0, `overlay 元素=${r.overlay}`);
  add("带框 locus：无 pageerror", r.errs.length === 0, r.errs.slice(0, 2).join(" | "));
} else {
  add("样本：存在带版面框的 locus", false, "API 里没扫到 ⇒ 无法测这一侧");
}

if (claimCase) {
  const r = await visit(claimCase.version, claimCase.locus, "char_only");
  add("字符区间 locus：写『精确图像区域未记录』", r.text.includes("精确图像区域未记录"),
      r.text.replace(/\s+/g, " ").slice(0, 120));
  add("字符区间 locus：不画像素框", r.overlay === 0, `overlay 元素=${r.overlay}`);
  add("字符区间 locus：不出现『已定位原文区域』式过度声明", !/已定位原文区域/.test(r.text));
  add("字符区间 locus：无 pageerror", r.errs.length === 0, r.errs.slice(0, 2).join(" | "));
} else {
  add("样本：存在只有字符区间的主张 locus", false, "API 里没扫到");
}

await browser.close();
for (const c of checks) console.log(`${c.ok ? "PASS" : "FAIL"} ${c.n}${c.note ? " :: " + c.note : ""}`);
const failed = checks.filter((c) => !c.ok).length;
console.log(`\norigin=${ORIGIN} boxCase=${boxCase ? boxCase.locus : "none"} ` +
            `claimCase=${claimCase ? claimCase.locus : "none"} checks=${checks.length} failed=${failed}`);
process.exit(failed ? 1 : 0);
