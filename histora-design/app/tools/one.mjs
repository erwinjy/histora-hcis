import { chromium } from 'playwright-core';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const CHROME = 'C:\\Users\\手艺人\\AppData\\Local\\ms-playwright\\chromium-1243\\chrome-win64\\chrome.exe';
const target = process.argv[2] || 'compare.html';
const out = process.argv[3] || 'COMPARE.png';

const b = await chromium.launch({ executablePath: CHROME });
const p = await b.newPage({ viewport: { width: 1920, height: 1200 }, deviceScaleFactor: 1.6 });
const errs = [];
p.on('pageerror', (e) => errs.push(String(e.message)));
const MOCK = path.join(HERE, '..', '..', 'mockups');
const url = 'file:///' + path.join(MOCK, target).replace(new RegExp('\\\\', 'g'), '/');
await p.goto(url, { waitUntil: 'load' });
await p.waitForTimeout(3000);
await p.screenshot({ path: path.join(MOCK, 'renders', out), fullPage: true });
console.log(target, 'errors=' + errs.length, errs.slice(0, 3).join(' | '));
await b.close();
