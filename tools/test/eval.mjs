import { chromium } from 'playwright-core';
import os from 'os';
const [q, js] = process.argv.slice(2);
const b = await chromium.launch({ executablePath: (process.env.MOTO_CHROME || os.homedir() + '/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome'), headless: true, args: ['--ignore-gpu-blocklist', '--enable-gpu', '--use-angle=gl'] });
const p = await b.newPage({ viewport: { width: 900, height: 600 } }); p.on('pageerror', e => console.log('ERR', String(e.stack).slice(0, 600))); p.on('console', m => { if (m.type() === 'error') console.log('CON', m.text().slice(0, 500)); });
await p.goto('http://127.0.0.1:5199/?' + q); await p.waitForFunction(() => window.__game?.ready || window.__game?.err, null, { timeout: 30000 });
console.log(JSON.stringify(await p.evaluate(js), null, 1)); await b.close();
