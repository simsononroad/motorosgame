// Vezetőállás-képek a stúdiónézetben: node tools/test/ck.mjs <mappa> <motorok,> [nézetek JSON {név:[az,el,táv,s,h,fov,w]}] [WxH] [rider]
import { chromium } from 'playwright-core'; import os from 'os';
const [dir, ids, vj, wh = '1100x750', rider] = process.argv.slice(2), [w, h] = wh.split('x').map(Number);
const b = await chromium.launch({ executablePath: (process.env.MOTO_CHROME || os.homedir() + '/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome'), headless: true, args: ['--ignore-gpu-blocklist', '--enable-gpu', '--use-angle=gl'] });
await Promise.all(ids.split(',').map(async (id) => { const p = await b.newPage({ viewport: { width: w, height: h } }); p.on('pageerror', (e) => console.log(id, 'HIBA', String(e.stack).slice(0, 300))); p.on('console', (m) => { if (m.type() === 'error') console.log(id, m.text().slice(0, 300)); });
  await p.goto(`http://127.0.0.1:5199/?bike=${id}${rider ? '&rider=1' : ''}`); await p.waitForFunction(() => window.__game?.view && window.__game?.frames > 3, null, { timeout: 40000 });
  const E = await p.evaluate(() => ({ e: __game.bike.meta.eye, d: __game.bike.meta.dash?.c }));
  const V = vj ? JSON.parse(vj) : { szem: 'eye', kozel: 'near' };
  for (const [n, v0] of Object.entries(V)) { await p.evaluate(([v, E]) => { const G = __game, s = E.d[0], h = E.d[1]; if (v === 'eye' || v === 'near') { const dx = E.d[0] - E.e[0] - 60, dy = E.e[1] - E.d[1], L = Math.hypot(dx, dy), k = v === 'near' ? 0.62 : 1; G.view(270, (Math.atan2(dy, dx) * 180) / Math.PI, (L / 1000) * k, s - 60 * k, h - 40, v === 'near' ? 44 : 58); } else G.view(...v); G.frames = 0; }, [v0, E]); await p.waitForFunction(() => __game.frames > 2); await p.screenshot({ path: `${dir}/${id}_${n}.jpg`, type: 'jpeg', quality: 90 }); }
  console.log(id, await p.evaluate(() => [__game.tris, +(__game.gpu ?? 0).toFixed(1)])); await p.close(); })); await b.close();
