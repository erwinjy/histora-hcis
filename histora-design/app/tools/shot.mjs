import { chromium } from 'playwright-core';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.join(HERE, '..', '..', 'mockups', 'renders');
const CHROME = 'C:\\Users\\手艺人\\AppData\\Local\\ms-playwright\\chromium-1243\\chrome-win64\\chrome.exe';
const files = process.argv.slice(2);
const browser = await chromium.launch({ executablePath: CHROME, args: ['--force-color-profile=srgb'] });
let bad = 0;
for (const f of files) {
  const page = await browser.newPage({ viewport: { width: 1920, height: 1200 }, deviceScaleFactor: 2 });
  const url = 'file:///' + path.join(HERE, '..', '..', 'mockups', f).replace(/\\/g, '/');
  const errs = [];
  page.on('pageerror', (e) => errs.push('pageerror: ' + e.message));
  page.on('console', (m) => { if (m.type() === 'error') errs.push('console: ' + m.text()); });
  await page.goto(url, { waitUntil: 'load' });
  await page.waitForTimeout(1500);
  const text = await page.evaluate(() => document.body.innerText.length);
  await page.screenshot({ path: path.join(OUT, f.replace('.html', '.png')) });
  console.log(`${f}  textlen=${text}  errors=${errs.length}`);
  errs.forEach((e) => console.log('   ', String(e).slice(0, 240)));
  if (errs.length) bad++;
  await page.close();
}
await browser.close();
process.exit(bad ? 1 : 0);
