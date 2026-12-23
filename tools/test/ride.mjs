// Vezetési teszt valódi pályán: node tools/test/ride.mjs '<query>' '<async js, amely az eredményt adja>' [kép.jpg] [WxH]
// A böngészőben elérhető: g (Game), G (__game), run(mp, {every, f}) – gyorsított léptetés rajzolás nélkül, amely megvárja a pályadarabokat.
import { chromium } from 'playwright-core';
import os from 'os';
const [q, js, img, wh = '1280x720', port = '5199'] = process.argv.slice(2), [w, h] = wh.split('x').map(Number);
const b = await chromium.launch({ executablePath: (process.env.MOTO_CHROME || os.homedir() + '/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome'), headless: true, args: ['--ignore-gpu-blocklist', '--enable-gpu', '--use-angle=gl', '--disable-frame-rate-limit', '--disable-gpu-vsync', '--autoplay-policy=no-user-gesture-required'] });
const p = await b.newPage({ viewport: { width: w, height: h } }); const logs = [];
p.on('console', (m) => { const t = m.text(); if (m.type() === 'error' || m.type() === 'warning') { const er = t.split('\n').filter((l) => /^ERROR|^\s*> \d+/.test(l)).join('\n'); const L = m.type() + ': ' + (er || t.slice(0, 400)); if (logs.length < 20 && !logs.includes(L)) logs.push(L); } }); p.on('pageerror', (e) => logs.push('pageerror: ' + String(e.stack ?? e).slice(0, 900)));
await p.goto(`http://127.0.0.1:${port}/?${q}`); try { await p.waitForFunction(() => window.__game?.ready || window.__game?.err, null, { timeout: 40000 }); } catch { logs.push('nem indult el'); }
await p.evaluate(() => { const G = (window.G = window.__game), g = (window.g = G.g); window.sleep = (ms) => new Promise((r) => setTimeout(r, ms)); window.run = async (sec, o = {}) => { g.hold = true; g.e.draw = false; const n = Math.round(sec * 60); let w = 0; for (let i = 0; i < n; i++) { g.tick(1 / 60); if (g.waiting) { await sleep(20); w++; if (w > 1500) return 'nem töltött be a pálya'; i--; continue; } if (o.f && i % (o.every ?? 6) === 0) if (o.f(i / 60) === false) break; if (i % 60 === 59) await sleep(0); } g.e.draw = true; return 'ok'; }; });
await p.exposeFunction('__shot', (f) => p.screenshot({ path: f, type: 'jpeg', quality: 88 }).then(() => true));
// shot('kép.jpg'): menet közbeni kép; megvárja a pályadarabokat
await p.evaluate(() => { window.shot = async (f) => { const d = g.e.draw; g.e.draw = true; g.hold = true; for (let i = 0; i < 160 && g.e.world && (g.e.world.cm.busy() || !g.e.world.cm.loaded(g.e.cam.position, 180)); i++) { g.e.render(0.001, g.me ? g.me.root.position : g.e.cam.position, { x: 0, y: 0, z: 0 }); await sleep(40); } for (let i = 0; i < 3; i++) g.tick(1 / 60); await window.__shot(f); g.e.draw = d; }; });
console.log(JSON.stringify(await p.evaluate(`(async()=>{${js}})()`).catch((e) => 'HIBA ' + e.message.slice(0, 900)), null, 1));
if (img) { await p.evaluate(async () => { g.hold = false; await sleep(60); for (let i = 0; i < 200 && g.e.world && (g.e.world.cm.busy() || !g.e.world.cm.loaded(g.e.cam.position, 180)); i++) await sleep(60); g.hold = true; g.last = performance.now(); g.tick(1 / 60); g.tick(1 / 60); g.tick(1 / 60); }).catch((e) => logs.push(e.message)); await p.screenshot({ path: img, type: 'jpeg', quality: 88 }); }
if (logs.length) console.log(logs.join('\n')); await b.close();
