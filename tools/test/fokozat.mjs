// Minőségi fokozatok mérése valódi menet közben: node tools/test/fokozat.mjs [WxH] [processzorlassítás] [port]   -> fokozatonként FPS, GPU- és CPU-idő; végül az automatika saját választása
import { chromium } from 'playwright-core';
import os from 'os';
const [wh = '1920x1200', slow = '3', port = '5199'] = process.argv.slice(2), [w, h] = wh.split('x').map(Number);
const b = await chromium.launch({ executablePath: process.env.MOTO_CHROME || os.homedir() + '/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome', headless: true, args: ['--ignore-gpu-blocklist', '--enable-gpu', '--use-angle=gl', '--autoplay-policy=no-user-gesture-required'] });
const p = await b.newPage({ viewport: { width: w, height: h } }); p.on('pageerror', (e) => console.log('hiba', String(e).slice(0, 300)));
await p.goto(`http://127.0.0.1:${port}/?m=nx500`); await p.waitForFunction(() => window.__game?.ready, null, { timeout: 60000 });
const c = await p.context().newCDPSession(p); await c.send('Emulation.setCPUThrottlingRate', { rate: +slow });
console.log(await p.evaluate(async ([auto]) => {
  const G = window.__game, g = G.g, e = g.e, sl = (t) => new Promise((r) => setTimeout(r, t)), out = []; const S = G.S ?? window.S;
  const run = async (ms) => { let n = 0, t0 = performance.now(), long = 0, l = t0, on = true; const f = () => { const t = performance.now(); if (t - l > 34) long++; l = t; n++; if (on) requestAnimationFrame(f); }; requestAnimationFrame(f); await sl(ms); on = false; return [(n * 1000) / (performance.now() - t0), long]; };
  const go = () => { g.auto = null; const s = g.roadSpot(4, -240, 180); g.me.place(s.x, s.y, s.z, s.yaw, 8); g.drive([4, -240], [-700, 900], { vmax: 16, free: true }); };
  out.push('kártya: ' + e.gpu + ' | kezdő fokozat ' + e.cut);
  const st = e.step; e.step = () => {}; for (const cut of [0, 3]) { e.cut = cut; e.apply('*'); go(); await sl(1800); const [f, l] = await run(4500); out.push(`fokozat ${cut}: ${f.toFixed(0)} FPS, 34 ms fölött ${l}, GPU ${e.post.gpuMs.toFixed(1)} ms, CPU ${e.cpuMs.toFixed(1)} ms, felbontás ${(e.auto * 100).toFixed(0)}%, kocsi ${g.traffic.cars.length}`); }
  e.step = st; e.cut = 0; e.apply('*'); go(); await run(9000); const [f] = await run(4000); out.push(`automatika 9 mp után: fokozat ${e.cut}, ${f.toFixed(0)} FPS, felbontás ${(e.auto * 100).toFixed(0)}%`); return out.join('\n');
}, [1])); await b.close();
