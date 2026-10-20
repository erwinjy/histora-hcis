import { chromium } from 'playwright-core';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const CHROME = 'C:\\Users\\手艺人\\AppData\\Local\\ms-playwright\\chromium-1243\\chrome-win64\\chrome.exe';
const MOCK = path.resolve(HERE, '..', '..', 'mockups');
const shots = [
  ['hybrid.html?sel=1', 'hybrid-anchored.png'],
  ['hybrid.html?sel=0', 'hybrid-idle.png'],
];
const b = await chromium.launch({ executablePath: CHROME });
for (const [t, out] of shots) {
  const p = await b.newPage({ viewport: { width: 1920, height: 1200 }, deviceScaleFactor: 2 });
  const errs = [];
  p.on('pageerror', (e) => errs.push(String(e.message)));
  const file = t.split('?')[0];
  const qs = t.includes('?') ? '?' + t.split('?')[1] : '';
  const url = 'file:///' + path.join(MOCK, file).replace(new RegExp('\\\\', 'g'), '/') + qs;
  await p.goto(url, { waitUntil: 'load' });
  await p.waitForTimeout(1600);
  await p.screenshot({ path: path.join(MOCK, 'renders', out) });
  console.log(out, 'textlen=' + (await p.evaluate(() => document.body.innerText.length)), 'errors=' + errs.length, errs.slice(0, 2).join(' | '));
  await p.close();
}
await b.close();
