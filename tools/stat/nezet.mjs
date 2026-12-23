// a kész statisztikaoldal lefényképezése: bt tools/stat/nezet.mjs <szélesség> <kimenet-előtag> [darab magasság]
import { chromium } from 'playwright-core';
import os from 'os';
const [w, o, dh = '2200'] = process.argv.slice(2); const b = await chromium.launch({ executablePath: (process.env.MOTO_CHROME || os.homedir() + '/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome'), headless: true }); const p = await b.newPage({ viewport: { width: +w, height: +w < 700 ? 800 : 900 }, reducedMotion: 'reduce' });
const hi = []; p.on('pageerror', e => hi.push(String(e))); p.on('console', m => m.type() === 'error' && hi.push(m.text()));
await p.goto('file://' + process.cwd() + '/statisztika.html'); await p.waitForTimeout(700);
const { h, sw, ki } = await p.evaluate(() => { const W = document.documentElement.clientWidth; return { h: document.documentElement.scrollHeight, sw: document.documentElement.scrollWidth - W, ki: [...document.querySelectorAll('body *')].filter(e => { const r = e.getBoundingClientRect(); return r.width && r.right > W + 1 && !e.closest('dialog,.buborek,.hasonlito'); }).slice(0, 8).map(e => e.tagName + '.' + e.className + ' ' + Math.round(e.getBoundingClientRect().right)) }; });
const n = Math.ceil(h / +dh); await p.addStyleTag({ content: '.nyito>img{height:' + Math.min(740, Math.max(350, w * .51)) + 'px!important}' }); await p.setViewportSize({ width: +w, height: +dh });
for (let i = 0; i < n; i++) { await p.evaluate(y => scrollTo(0, y), i * dh); await p.waitForTimeout(120); await p.screenshot({ path: `${o}${i}.jpg`, type: 'jpeg', quality: 82 }); }
console.log({ w, h, n, tullog: sw, ki, hi }); await b.close();
