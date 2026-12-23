// Modell és kalibrált referenciafotó összevetése: node tools/test/fotocmp.mjs <ki mappa> <motor> '<json: [{n,cam,crop,liv,fil}]>' <kamerák.json> [px]
// A fotót a böngésző csak megjeleníti (eredeti helyéről), a projektbe nem kerül mentésre.
import { chromium } from 'playwright-core';
import os from 'os'; import fs from 'fs';
const [out, bike, list, camf, px = '900'] = process.argv.slice(2), L = JSON.parse(list), C = JSON.parse(fs.readFileSync(camf, 'utf8'));
const b = await chromium.launch({ executablePath: (process.env.MOTO_CHROME || os.homedir() + '/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome'), headless: true, args: ['--ignore-gpu-blocklist', '--enable-gpu', '--use-angle=gl', '--disable-frame-rate-limit', '--disable-gpu-vsync'] }); const logs = [];
await Promise.all(Object.entries(L.reduce((o, v) => ((o[v.liv ?? 0] ??= []).push(v), o), {})).map(async ([liv, V]) => {
  const p = await b.newPage({ viewport: { width: 800, height: 800 } }); p.on('pageerror', (e) => logs.push(String(e).slice(0, 500))); p.on('console', (m) => { if (m.type() === 'error' && logs.length < 6) logs.push(m.text().slice(0, 500)); });
  await p.goto(`http://127.0.0.1:5199/?bike=${bike}&liv=${liv}&sky=${V[0].sky ?? 'day'}`); await p.waitForFunction(() => window.__game?.ready, null, { timeout: 40000 });
  for (const v of V) {
    const c = C[v.cam], k = +px / (v.crop[2] - v.crop[0]), w = +px, h = Math.round((v.crop[3] - v.crop[1]) * k); await p.setViewportSize({ width: w, height: h });
    await p.evaluate(([c, crop, js]) => { const o = document.getElementById('fo'); if (o) o.remove(); const G = window.__game; G.hold = false; dispatchEvent(new Event('resize')); G.photo(c, crop); if (js) (0, eval)(js); }, [c, v.crop, v.js]); const f0 = await p.evaluate(() => window.__game.frames); await p.waitForFunction((n) => window.__game.frames > n + 10, f0, { polling: 40 }); await p.screenshot({ path: `${out}/${v.n}_m.png` });
    if (v.kep === 0) continue;
    await p.evaluate(async ([c, crop, k, w, h, fil, gr]) => { window.__game.hold = true; const I = new Image(); I.src = c.url; await I.decode(); const cv = document.createElement('canvas'); cv.id = 'fo'; cv.width = w; cv.height = h; cv.style.cssText = 'position:fixed;left:0;top:0;z-index:99'; const g = cv.getContext('2d'); g.imageSmoothingQuality = 'high'; g.filter = fil ?? 'none'; g.scale(k, k); g.translate(-crop[0], -crop[1]); if (c.m) g.transform(...c.m); g.drawImage(I, 0, 0); if (gr) { g.setTransform(k, 0, 0, k, 0, 0); g.filter = 'none'; g.lineWidth = .8 / k; g.font = `${11 / k}px sans-serif`; for (let x = Math.ceil(crop[0] / gr) * gr; x < crop[2]; x += gr) { g.strokeStyle = 'rgba(255,40,40,.55)'; g.beginPath(); g.moveTo(x - crop[0], 0); g.lineTo(x - crop[0], h / k); g.stroke(); g.fillStyle = '#e00'; g.fillText(x, x - crop[0] + 1 / k, 10 / k); } for (let y = Math.ceil(crop[1] / gr) * gr; y < crop[3]; y += gr) { g.strokeStyle = 'rgba(30,90,255,.55)'; g.beginPath(); g.moveTo(0, y - crop[1]); g.lineTo(w / k, y - crop[1]); g.stroke(); g.fillStyle = '#03f'; g.fillText(c.m ? -y : y, 1 / k, y - crop[1] - 2 / k); } } document.body.append(cv); }, [c, v.crop, k, w, h, v.fil, v.gr]); await p.screenshot({ path: `${out}/${v.n}_f.png` });
  }
}));
if (logs.length) console.log(logs.join('\n')); await b.close();
