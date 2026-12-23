// Képernyőképek a játékból: node tools/test/shot.mjs <kimeneti mappa> '<json nézetek>' [query] [WxH]
import { chromium } from 'playwright-core';
import os from 'os';
const [out, views, query = '', wh = '1600x900', port = '5199'] = process.argv.slice(2), [w, h] = wh.split('x').map(Number);
const b = await chromium.launch({ executablePath: (process.env.MOTO_CHROME || os.homedir() + '/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome'), headless: true, args: ['--ignore-gpu-blocklist', '--enable-gpu', '--use-angle=gl', '--disable-frame-rate-limit', '--disable-gpu-vsync'] });
const p = await b.newPage({ viewport: { width: w, height: h } }); const logs = [];
p.on('console', (m) => { const t = m.text(); if (m.type() === 'error' || m.type() === 'warning') { const mat = /Material Name: (\S+)/.exec(t), er = t.split('\n').filter((l) => /^ERROR|^\s*> \d+/.test(l)).join('\n'); const L = m.type() + ': ' + (er ? (mat?.[1] ?? '') + ' ' + er : t.slice(0, 160)); if (logs.length < 8 && !logs.includes(L) && !/useProgram: program not valid/.test(t)) logs.push(L); } }); p.on('pageerror', (e) => logs.push('pageerror: ' + String(e.stack ?? e).slice(0, 900)));
await p.goto(`http://127.0.0.1:${port}/?${query}`); const t0 = Date.now();
try { await p.waitForFunction(() => window.__game?.ready || window.__game?.err, null, { timeout: 60000 }); } catch { logs.push('nem indult el 60 mp alatt'); }
console.log('indulás', Date.now() - t0, 'ms', await p.evaluate(() => JSON.stringify({ t: window.__game?.t, err: window.__game?.err?.slice(0, 600) })));
for (const v of JSON.parse(views)) {
  const t1 = Date.now(); await p.evaluate((v) => { window.__game.hold = false; if (v.sky) window.__game.sky.set(v.sky); window.__game.view(...v.v); if (v.js) (0, eval)(v.js); }, v);
  try { await p.waitForFunction(() => { const g = window.__game; return g.cm.loaded(g.cam.position, 180) && g.cm.busy() === 0; }, null, { timeout: 40000, polling: 200 }); } catch { logs.push('nem töltött be: ' + v.n); }
  const f0 = await p.evaluate(() => window.__game.frames); await p.waitForFunction((n) => window.__game.frames > n, f0 + 12, { timeout: 5000, polling: 50 }).catch(() => {}); const s = await p.evaluate(() => { const g = window.__game, m = g.cm; g.hold = true; return { gpu: +g.gpu?.toFixed(1), calls: g.calls, tris: g.tris, chunks: m.chunks.size, tiles: m.tiles.size, avgMs: +(m.stats.ms / m.stats.n).toFixed(1) }; });
  await p.screenshot({ path: `${out}/${v.n}.jpg`, type: 'jpeg', quality: 88 }); console.log(v.n, Date.now() - t1, 'ms', JSON.stringify(s));
}
if (logs.length) console.log(logs.join('\n')); await b.close();
