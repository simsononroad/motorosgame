// A közölt végsebességhez és 0–100 időhöz illeszti a légellenállást és a hajtás hatásfokát → src/bikes/cal.ts
import { writeFileSync } from 'node:fs';
import { BikeSim, ASSIST, ctl } from '../../src/game/physics';
import { Collider } from '../../src/game/collide';
import { effective } from '../../src/bikes/tuning';
import { CAL } from '../../src/bikes/cal';
import { SPECS } from '../../src/bikes/specs';
const run = (id: string, full: boolean) => { const e = effective(id), s = new BikeSim(e, new Collider(null, 0, 0), { ...ASSIST }, 3), c = ctl(); s.place(0, 0, 0, 0); for (let i = 0; i < 30; i++) s.step(1 / 60, c); c.thr = 1; let t = 0, t100 = 0, vm = 0; while (t < (full ? 90 : 45)) { c.tuck = s.v > 25 ? 1 : 0; s.step(1 / 60, c); t += 1 / 60; const k = s.v * 3.6; if (!t100 && k > 100) { t100 = t; if (!full) break; } if (k > vm + 0.02) vm = Math.max(vm, k); else if (t > 60) break; vm = Math.max(vm, k); } return { t100, vm }; };
for (const S of SPECS) {
  const top = S.gears[S.gears.length - 1], v = S.vmax / 3.6, r0 = (S.limit * 0.985) / 9.549 / (S.prim * top * S.final) * S.rr; let fin = r0 < v * 1.03 ? r0 / (v * 1.03) : 1; const k = S.cda[0] / S.cda[1]; let c1 = S.cda[1], eta = S.cc <= 125 ? 0.87 : 0.93; CAL[S.id] = { cda: [c1 * k, c1], eta, fin }; let r = { t100: 0, vm: 0 };
  for (let it = 0; it < 7; it++) { r = run(S.id, true); c1 *= Math.pow(r.vm / S.vmax, it < 3 ? 2.6 : 1.8); c1 = Math.max(0.2, Math.min(1.1, c1)); if (S.t100 < 50 && r.t100) eta = Math.max(0.78, Math.min(0.95, eta * Math.pow(r.t100 / S.t100, 0.6))); CAL[S.id] = { cda: [+(c1 * k).toFixed(4), +c1.toFixed(4)], eta: +eta.toFixed(3), fin: +fin.toFixed(4) }; if (Math.abs(r.vm - S.vmax) < 0.6 && it > 2) break; }
  r = run(S.id, true); console.log(S.id.padEnd(13), 'vég', r.vm.toFixed(1), '/', S.vmax, ' 0–100', r.t100.toFixed(1), '/', S.t100, JSON.stringify(CAL[S.id]));
}
writeFileSync('src/bikes/cal.ts', `// Gépi illesztés (tools/test/calib.ts): légellenállás, hajtás hatásfoka, végáttétel szorzó a közölt végsebességhez és 0–100-hoz.\nexport const CAL: Record<string, { cda: [number, number]; eta: number; fin: number }> = ${JSON.stringify(CAL).replace(/"(\w+)":\{/g, '\n  $1: {').replace(/"/g, '').replace(/\}$/, ',\n}')};\n`);
