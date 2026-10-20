/** V3 FIELD React 版四态走查：默认 / 选中 / 底稿 / 播放中 */
import { createRequire } from "node:module";
const require = createRequire("D:/Project/历史知识库/hcis/frontend/package.json");
const { chromium } = require("playwright-core");
import { mkdirSync } from "node:fs";
const CHROME = "C:/Users/手艺人/AppData/Local/ms-playwright/chromium-1243/chrome-win64/chrome.exe";
const OUT = "D:/Project/历史知识库/histora-instrument/design-shots";
mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch({ executablePath: CHROME, args: ["--no-sandbox"] });
const page = await browser.newPage({ viewport: { width: 1600, height: 1000 } });
const errs = [];
page.on("pageerror", (e) => errs.push("pageerror: " + String(e.message).slice(0, 200)));
page.on("console", (m) => { if (m.type() === "error") errs.push("console: " + m.text().slice(0, 200)); });
await page.goto("http://localhost:5201/", { waitUntil: "networkidle" });
await page.waitForTimeout(900);

const shot = (n) => page.screenshot({ path: `${OUT}/${n}.png` });
const painted = () => page.evaluate(() => {
  const c = document.querySelector("canvas");
  const g = c.getContext("2d");
  const d = g.getImageData(0, 0, c.width, c.height).data;
  let lit = 0;
  for (let i = 0; i < d.length; i += 4 * 97) if (d[i] + d[i + 1] + d[i + 2] > 120) lit++;
  return { lit, w: c.width, h: c.height };
});
const r = { errs: [] };
r.default = await painted();
await shot("react_V3_1_default");

/* 扫点选中：节点落在半径 0.26–0.40×min(边) 的壳层上，按环扫（不是按中心小步长） */
const box = await (await page.$("canvas")).boundingBox();
const cx = box.x + box.width / 2, cy = box.y + box.height / 2, m = Math.min(box.width, box.height);
const offs = [];
for (const rr of [0.26, 0.31, 0.36, 0.4]) for (let a = 0; a < 360; a += 15) offs.push([rr, (a * Math.PI) / 180]);
let sel = null, hitAt = null;
for (const [rr, ang] of offs) {
  await page.mouse.click(cx + Math.cos(ang) * m * rr, cy + Math.sin(ang) * m * rr);
  await page.waitForTimeout(90);
  sel = await page.evaluate(() =>
    /主张 CLAIM/.test(document.body.innerText)
      ? ((document.body.innerText.match(/已生长出[\s\S]{0,44}/) || [""])[0].replace(/\s+/g, " "))
      : null);
  if (sel) { hitAt = [rr, +(ang * 57.3).toFixed(0)]; break; }
}
r.selected = !!sel;
r.hitAt = hitAt;
r.bandSample = sel;
if (sel) await shot("react_V3_2_selected");

/* 1 击落底稿 */
const docBtn = await page.$('button:has-text("影印原文")');
r.hasDocButton = !!docBtn;
if (docBtn) {
  await docBtn.click();
  await page.waitForTimeout(500);
  r.docOpened = await page.evaluate(() => document.body.innerText.includes("LOCAL_ONLY") && !!document.querySelector(".vertical"));
  if (r.docOpened) await shot("react_V3_3_facsimile");
  await page.keyboard.press("Escape");
  await page.waitForTimeout(300);
}

/* 播放时间 */
const play = await page.$('button:has-text("播放时间")');
if (play) {
  await play.click();
  await page.waitForTimeout(1600);
  r.yearAfterPlay = await page.evaluate(() => document.body.innerText.match(/^\d{4}/m)?.[0] ?? null);
  await shot("react_V3_4_playing");
  const pause = await page.$('button:has-text("暂停")');
  if (pause) await pause.click();
}

/* 拖拽旋转证明联动 */
await page.mouse.move(cx + 40, cy); await page.mouse.down();
await page.mouse.move(cx + 260, cy - 60, { steps: 14 }); await page.mouse.up();
await page.waitForTimeout(400);
r.afterRotate = await painted();
await shot("react_V3_5_rotated");

r.errs = errs;
await browser.close();
console.log(JSON.stringify(r, null, 1));
