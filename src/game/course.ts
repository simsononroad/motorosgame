// Versenypálya összeállítása egy nyomvonalból: ellenőrzőpontok, akadályok a motorhoz mért sebességgel, kapuk, kanyartáblák.
import type { Eff } from '../bikes/tuning';
import { Track, type PathPt } from '../world/graph';
import { rng } from '../world/noise';
import { OB, OBS, type ObType } from './obslib';
import type { Placed } from './save';
export interface CourseOpt { closed: boolean; seed: number; /** 0 könnyű, 1 közepes, 2 nehéz */ diff: number; eff: Eff; laps: number; /** ide nem kerül akadály */ bad?: [number, number][]; /** szerkesztett pálya: ezek az akadályok, semmi más */ custom?: Placed[]; none?: boolean }
export interface CP { s: number; x: number; y: number; z: number; yaw: number; w: number }
export interface Course { T: Track; cp: CP[]; obs: Placed[]; gates: Placed[]; start: number; laps: number; len: number; /** a teljes táv méterben */ total: number }
export const accOf = (E: Eff) => (v: number) => Math.min(7, (E.ps * 735 * 0.85) / Math.max(4, v) / (E.mass + 78) - (0.6 * 0.45 * v * v) / (E.mass + 78));
/** szükséges legkisebb sebesség az akadályhoz */
const need = (t: ObType, k: number) => Math.max(0, ...(t.line?.(k, { t: t.id, x: 0, y: 0, z: 0, r: 0, s: k }) ?? []).map((l) => l.min ?? 0));
export function buildCourse(P: PathPt[], o: CourseOpt): Course {
  const T = Track.from(P, { closed: o.closed, smooth: 3, dev: 0.5 }), n = T.n, st = T.st, E = o.eff, r = rng(o.seed * 31 + 7), acc = accOf(E), L = T.len; T.profile(5.4, 4.5, acc, Math.min(62, (E.ps * 0.6 + 100) / 3.6)); const V = T.v!;
  // egyenes szakasz-e a környék; lejtés egyenletessége; más pályaszakasz közelsége
  const near = new Uint8Array(n); { const cell = new Map<number, number[]>(), K = (x: number, z: number) => Math.floor(x / 24) * 100003 + Math.floor(z / 24); for (let i = 0; i < n; i++) { const k = K(T.x[i], T.z[i]); (cell.get(k) ?? cell.set(k, []).get(k)!).push(i); } for (let i = 0; i < n; i++) for (let a = -1; a <= 1 && !near[i]; a++) for (let b = -1; b <= 1; b++) for (const j of cell.get(K(T.x[i] + a * 24, T.z[i] + b * 24)) ?? []) { let d = Math.abs(i - j); if (T.closed) d = Math.min(d, n - d); if (d * st > 70 && Math.hypot(T.x[i] - T.x[j], T.z[i] - T.z[j]) < 20) { near[i] = 1; break; } } }
  if (o.bad) for (const [x, z] of o.bad) for (let i = 0; i < n; i++) if (Math.hypot(T.x[i] - x, T.z[i] - z) < 16) near[i] = 2;
  const at = (s: number) => T.idx(Math.floor(s / st)), hw = (s: number) => Math.min(T.wl[at(s)], T.wr[at(s)]);
  const free = (a: number, b: number, kmax: number, gmax = 0.085) => { let g0 = 9, g1 = -9; for (let s = a; s <= b; s += st) { const i = at(s); if (near[i] || Math.abs(T.k[i]) > kmax || Math.abs(T.grade[i]) > gmax) return false; g0 = Math.min(g0, T.grade[i]); g1 = Math.max(g1, T.grade[i]); } return g1 - g0 < 0.07; };
  const place = (t: string, s: number, k: number, extra: Partial<Placed> = {}): Placed => { const q = T.at(s, 0), i = at(s), off = (T.wr[i] - T.wl[i]) / 2, x = q.x - q.uz * off, z = q.z + q.ux * off; return { t, x: +x.toFixed(2), y: +q.y.toFixed(2), z: +z.toFixed(2), r: +Math.atan2(q.ux, q.uz).toFixed(4), s: +k.toFixed(2), ...extra }; };
  const start = T.closed ? 0 : 34, end = T.closed ? L : L - 95, cps: number[] = [], obs: Placed[] = [];
  if (o.custom || o.none) { const m = Math.max(2, Math.round((end - start) / 480)), busy = (o.custom ?? []).map((p) => { const q = T.project(p.x, p.z, -1, 0, p.y), t = OB[p.t], z = t?.z(p.s ?? t.s[1]) ?? [0, 0]; return [q.s + z[0] - need(t!, p.s ?? 1) * 4 - 25, q.s + z[1] + 14, q.d]; }).filter((q) => q[2] < 12); for (let i = 1; i < m; i++) { let s = start + ((end - start) * i) / m; for (const b of busy) if (s > b[0] && s < b[1]) s = Math.max(cps[cps.length - 1] ?? 0, start) + 20 < b[0] ? b[0] : b[1]; if (s > (cps[cps.length - 1] ?? start) + 60 && s < end - 60) cps.push(s); } if (o.custom) obs.push(...o.custom); }
  else {
    const gapM = [170, 125, 88][o.diff], lvM = [3, 4, 5][o.diff], use = OBS.filter((t) => t.lv <= lvM), bag: ObType[] = []; const last: Record<string, number> = {}; let must = ['gap', 'loop', 'gap', 'loop'], cp = start, vr = 0, s = start + (T.closed ? 150 : 130), lastCp = start;
    const refill = () => { const q = use.slice(); while (q.length) bag.push(q.splice(Math.floor(r() * q.length), 1)[0]); };
    // elérhető sebesség az utolsó ellenőrzőponttól álló helyből
    const reach = (a: number, b: number) => { let v = 0; for (let x = a; x < b; x += st) v = Math.min(V[at(x)], Math.sqrt(v * v + 2 * Math.max(0.05, acc(v) * 0.88 - 9.81 * Math.max(0, T.grade[at(x)])) * st)); return v; };
    const fits = (t: ObType, s: number): { k: number; a: number; b: number } | null => {
      const w = hw(s), wide = t.hole ? 0 : t.id === 'loop' ? t.w - 1.6 : t.w - 1.1; if (w < Math.min(wide, 3.4) || (!t.hole && t.w > w + 1.6)) return null; const mv = need(t, t.s[0]) > 0, va = reach(cp, s); let k = t.s[1];
      if (mv) { let best = 0; for (let q = t.s[0]; q <= t.s[2] + 1e-6; q += (t.s[2] - t.s[0]) / 14) if (need(t, q) <= va * [0.7, 0.8, 0.86][o.diff]) best = q; if (!best) return null; k = best * (0.86 + 0.14 * r()); if (k < t.s[0]) k = t.s[0]; } else k = t.s[1] * (0.92 + 0.2 * r()); k = Math.min(t.s[2], Math.max(t.s[0], k)); const [z0, z1] = t.z(k), a = s, c = s - z0 + (mv ? 22 : 10), e = c + z1 + (mv ? 40 : 14); if (e > end - 70) return null; const lim = mv ? 0.0022 : t.solid ? 0.006 : 0.012; if (!free(a, e, lim, t.id === 'loop' ? 0.035 : mv ? 0.06 : 0.1)) return null; const vj = need(t, k) * (t.id === 'loop' ? 1.3 : 1.15); if (mv && V[at(c + z1 + 6)] < vj + 1) return null; /* legyen hely lefékezni a következő kanyar előtt */ if ((t.id === 'boost' || t.id === 'jumppad') && !free(a, e + 130, 0.004, 0.075)) return null; return { k, a: c, b: c + z1 };
    };
    let guard = 0; while (s < end - 110 && guard++ < 4000) {
      if (s - lastCp > 430 && !near[at(s)] && Math.abs(T.k[at(s)]) < 0.01) { cps.push(s); cp = lastCp = s; s += 26; continue; }
      let ok = false; const tryT = (t: ObType) => { if (s - (last[t.id] ?? -1e9) < 900 && t.id !== 'gap') return false; if (s - (last[t.id] ?? -1e9) < 420) return false; const q = fits(t, s); if (!q) return false; obs.push(place(t.id, q.a, q.k, t.hole ? { p: +(Math.max(T.wl[at(q.a)], T.wr[at(q.a)]) + 1.8).toFixed(1) } : {})); last[t.id] = s; s = q.b + gapM * (0.75 + 0.5 * r()); return true; };
      for (const m of must) if (OB[m] && tryT(OB[m])) { must.splice(must.indexOf(m), 1); ok = true; break; }
      if (!ok && (!must.length || r() < 0.24 || s % 7 < 3)) { if (bag.length < 6) refill(); for (let i = 0; i < Math.min(9, bag.length); i++) if (tryT(bag[i])) { bag.splice(i, 1); ok = true; break; } }
      if (ok) { vr = reach(cp, s); void vr; if (s - lastCp > 330 && s < end - 120) { let q = s - gapM * 0.55; while (near[at(q)] === 2 && q < s) q += 4; cps.push(q); cp = lastCp = q; s = Math.max(s, q + 24); } } else s += 7;
    }
  }
  const CPs: CP[] = cps.sort((a, b) => a - b).map((s) => { const q = T.at(s, 0), i = at(s); return { s, x: q.x, y: q.y, z: q.z, yaw: Math.atan2(q.ux, q.uz), w: Math.max(T.wl[i], T.wr[i]) }; });
  const gates: Placed[] = CPs.map((c) => place('cp', c.s, Math.max(2.6, c.w))); gates.push(place('start', start, Math.max(3, hw(start) + 0.4))); if (!T.closed) gates.push(place('start', end, Math.max(3, hw(end) + 0.4)));
  // kanyartáblák a szűk íveknél, a külső oldalon
  let ls = -99; for (let i = 0; i < n; i++) { const k = T.k[i], s = i * st; if (Math.abs(k) < 0.028 || s - ls < 26 || (i > 0 && Math.abs(T.k[T.idx(i + 2)]) > Math.abs(k))) continue; ls = s; const q = T.at(s - 7, 0), sg = Math.sign(k), out = k > 0 ? T.wl[i] : T.wr[i], j = T.at(s, 0), side = -sg * (out + 1.7); gates.push({ t: 'turn', x: +(j.x - j.uz * side + q.ux * 5).toFixed(2), y: +j.y.toFixed(2), z: +(j.z + j.ux * side + q.uz * 5).toFixed(2), r: +Math.atan2(q.ux, q.uz).toFixed(4), s: sg }); }
  const laps = T.closed ? o.laps : 1; return { T, cp: CPs, obs, gates, start, laps, len: end - start, total: T.closed ? L * laps : end - start };
}
