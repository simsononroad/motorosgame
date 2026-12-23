// Mérések sík pályán: gyorsulás, végsebesség, fékút, kanyar – a gyári adatokhoz hasonlítva.
import { BikeSim, ASSIST, ctl } from '../../src/game/physics';
import { Collider } from '../../src/game/collide';
import { effective } from '../../src/bikes/tuning';
import { SPECS } from '../../src/bikes/specs';
const ids = process.argv[2] ? process.argv[2].split(',') : SPECS.map((s) => s.id); const f1 = (v: number) => (v === 0 ? '  –  ' : v.toFixed(1)).padStart(6);
console.log('motor           0–50  0–100  0–200  vég (gyári)   0–100 gyári  fékút100  kanyar30m/s  LE     Nm   max.dőlés');
for (const id of ids) {
  const e = effective(id), col = new Collider(null, 0, 0), s = new BikeSim(e, col, { ...ASSIST }, 7), c = ctl(); s.place(0, 0, 0, 0); let t = 0; for (let i = 0; i < 60; i++) s.step(1 / 60, c); c.thr = 1; let t50 = 0, t100 = 0, t200 = 0, vm = 0, pm = 0; const crash: string[] = []; s.onCrash = (w, v) => crash.push(w + ' ' + v.toFixed(1));
  while (t < 70) { c.tuck = s.v > 25 ? 1 : 0; s.step(1 / 60, c); t += 1 / 60; const k = s.v * 3.6; if (!t50 && k > 50) t50 = t; if (!t100 && k > 100) t100 = t; if (!t200 && k > 200) t200 = t; vm = Math.max(vm, k); pm = Math.max(pm, Math.asin(s.fy)); }
  // fékút 100-ról (vagy a végsebességről)
  const v0 = Math.min(100 / 3.6, vm / 3.6 - 1); s.place(0, 0, 0, 0, v0); c.thr = 0; c.tuck = 0; for (let i = 0; i < 6; i++) s.step(1 / 60, c); const z0 = s.z; c.bf = 1; c.br = 0.6; let n = 0, stop = 0; while (s.v > 0.4 && n++ < 900) { s.step(1 / 60, c); stop = Math.max(stop, -Math.asin(s.fy)); } const bd = s.z - z0;
  // állandósult kanyar
  c.bf = c.br = 0; const vt = Math.min(30, (vm / 3.6) * 0.8); s.place(0, 0, 0, 0, vt); let mx = 0, mr = 0; for (let i = 0; i < 300; i++) { c.steer = Math.min(1, i / 30); c.thr = s.v < vt ? 0.6 : 0.1; s.step(1 / 60, c); if (i > 150) { mx = Math.max(mx, Math.abs(s.v * s.yaw) / 9.81); mr = Math.max(mr, (Math.abs(s.phi) * 180) / Math.PI); } }
  const S = e.spec; console.log(id.padEnd(14), f1(t50), f1(t100), f1(t200), f1(vm), `(${S.vmax})`.padStart(6), f1(S.t100).padStart(9), f1(bd).padStart(10), `${mx.toFixed(2)}g ${s.v.toFixed(0)}m/s`.padStart(12), f1(e.ps), f1(e.nm), f1(mr), `orr+${((pm * 180) / Math.PI).toFixed(0)}° orr−${((stop * 180) / Math.PI).toFixed(0)}°`, crash.join('; '));
}
