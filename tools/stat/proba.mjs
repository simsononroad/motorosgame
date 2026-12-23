// a statisztikaoldal működésének próbája: bt tools/stat/proba.mjs <mappa>
import { chromium } from 'playwright-core'; import os from 'os';
const o = process.argv[2]; const b = await chromium.launch({ executablePath: (process.env.MOTO_CHROME || os.homedir() + '/.cache/ms-playwright/chromium-1234/chrome-linux64/chrome'), headless: true }); const p = await b.newPage({ viewport: { width: 1280, height: 860 }, reducedMotion: 'reduce' });
const hi = [], ki = []; p.on('pageerror', e => hi.push(String(e))); p.on('console', m => m.type() === 'error' && hi.push(m.text())); p.on('request', r => /^https?:/.test(r.url()) && ki.push(r.url()));
await p.goto('file://' + process.cwd() + '/statisztika.html'); await p.waitForTimeout(500); const R = {};
R.kepnelkul = await p.evaluate(() => [...document.images].filter(i => !i.closest('dialog') && !(i.complete && i.naturalWidth)).length);
R.betu = await p.evaluate(() => document.fonts.check('700 20px "Ubuntu Sans"') && [...document.fonts].map(f => f.status).join());
R.hivatkozas = await p.evaluate(() => [...document.querySelectorAll('a[href^="#"]')].filter(a => !document.getElementById(a.getAttribute('href').slice(1))).length);
await p.locator('.oszlopok i').nth(8).hover(); R.buborek = await p.locator('.buborek').textContent(); await p.screenshot({ path: o + '/p0.jpg', type: 'jpeg', quality: 80 });
const s = p.locator('.hasonlito').first(); await s.scrollIntoViewIfNeeded(); const q = await s.boundingBox(); await p.mouse.move(q.x + q.width / 2, q.y + q.height / 2); await p.mouse.down(); await p.mouse.move(q.x + q.width * .82, q.y + q.height / 2, { steps: 6 }); await p.mouse.up(); R.csuszka = await s.evaluate(e => e.style.getPropertyValue('--p')); await p.screenshot({ path: o + '/p1.jpg', type: 'jpeg', quality: 80 });
await p.locator('.nagyit').nth(3).click(); await p.waitForTimeout(200); R.nyitva = await p.evaluate(() => document.querySelector('dialog').open); await p.screenshot({ path: o + '/p2.jpg', type: 'jpeg', quality: 80 }); await p.keyboard.press('Escape'); R.zarva = await p.evaluate(() => !document.querySelector('dialog').open);
await p.locator('.dontve a').nth(5).click(); await p.waitForTimeout(200); R.cel = await p.evaluate(() => document.querySelector(':target h4')?.textContent); await p.screenshot({ path: o + '/p3.jpg', type: 'jpeg', quality: 80 });
await p.locator('summary').click(); await p.waitForTimeout(150); await p.locator('details').evaluate(e => scrollTo(0, e.getBoundingClientRect().top + scrollY - 20)); R.naplo = await p.locator('.naplo li').count(); await p.screenshot({ path: o + '/p4.jpg', type: 'jpeg', quality: 80 });
console.log({ ...R, hibak: hi, kulsoKeres: ki }); await b.close();
