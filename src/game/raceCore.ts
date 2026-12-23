// A verseny szabályai megjelenítés nélkül: rajt, haladás, ellenőrzőpontok, helyezés, bukás utáni visszatérés, gépi ellenfelek.
import { rng } from '../world/noise';
import { Track } from '../world/graph';
import { accOf, type Course, type CP } from './course';
import { Driver } from './driver';
import type { Obstacles } from './obstacles';
import { ctl, type BikeSim, type Ctl } from './physics';
const clamp = (v: number, a: number, b: number) => (v < a ? a : v > b ? b : v);
export type Phase = 'grid' | 'count' | 'run' | 'done';
export interface Racer {
  id: string; name: string; sim: BikeSim; me: boolean; d: Driver | null; c: Ctl; /** megtett út a rajttól (körökkel) */ prog: number; lap: number; /** a következő ellenőrzőpont sorszáma (0..n; n = célvonal) */ next: number; s: number; off: number; dead: number; falls: number; time: number; place: number; /** távol a játékostól: ütközés nélkül halad a vonalon */ ghost: boolean; gs: number; gv: number; stuck: number; skill: number; miss: boolean; /** bukások az utolsó ellenőrzőpont óta */ tries: number; /** hol bukott utoljára (pályahossz) */ ds: number; wrong: number; back: number; i: number;
}
export const DIFFS = [{ n: 'Könnyű', alat: 4.4, brk: 4, v: 0.86, k: 0.8 }, { n: 'Közepes', alat: 5.7, brk: 4.8, v: 0.95, k: 1 }, { n: 'Nehéz', alat: 7, brk: 5.6, v: 1.02, k: 1.4 }];
export interface Hooks { /** ütköznek-e egymással a motorok */ col?(): boolean; /** három bukás után az akadály mögé kerül-e a játékos */ help?(): boolean; /** van-e betöltött ütköző a helyen */ solid(x: number, z: number): boolean; onCount?(n: number): void; onCp?(r: Racer, i: number, lap: boolean): void; onFinish?(r: Racer): void; onRespawn?(r: Racer): void; onDead?(r: Racer, w: string, v: number): void; onContact?(a: Racer, b: Racer, v: number): void }
export class RaceCore {
  phase: Phase = 'grid'; t = 0; cd = 0; racers: Racer[] = []; order: Racer[] = []; fin = 0; private timed: ReturnType<Obstacles['timed']>; private light = -1;
  constructor(public C: Course, public obs: Obstacles, public diff: number, public seed: number, public H: Hooks) { this.timed = obs.timed(C.T); }
  /** a rajtrács helyei: két oszlop, egymás mögött */
  grid(i: number) { const T = this.C.T, s = this.C.start - 5 - i * 4.2, w = Math.min(T.wl[T.idx(Math.floor(((s + T.len) % T.len) / T.st))], 3.2), off = (i % 2 ? 1 : -1) * w * 0.48, q = T.at(T.closed ? s : Math.max(1, s), off); return { x: q.x, y: q.y + 0.05, z: q.z, yaw: Math.atan2(q.ux, q.uz), s, off }; }
  add(id: string, name: string, sim: BikeSim, me: boolean): Racer {
    const n = this.racers.length, r = rng(this.seed * 13 + n * 77 + 5), D = DIFFS[this.diff]; let d: Driver | null = null; const skill = me ? 1 : D.v * (0.955 + 0.075 * r());
    if (!me) { const T = Object.assign(new Track(), this.C.T), E = sim.e; T.profile(D.alat * (0.92 + 0.16 * r()), D.brk, accOf(E), 75, undefined); d = new Driver(sim, T); d.mods = this.obs.mods(T); d.lane = (r() - 0.5) * 1.6; d.vmul = skill; }
    const R: Racer = { id, name, sim, me, d, c: ctl(), prog: 0, lap: 0, next: 0, s: 0, off: 0, dead: 0, falls: 0, time: 0, place: n + 1, ghost: false, gs: 0, gv: 0, stuck: 0, skill, miss: false, tries: 0, ds: 0, wrong: 0, back: 0, i: -1 }; const old = sim.onCrash; sim.onCrash = (w, v, ...z) => { old?.(w, v, ...z); if (sim.dead && !R.dead) { R.dead = 0.001; R.falls++; R.tries++; R.ds = R.i; this.H.onDead?.(R, w, v); } }; this.racers.push(R); this.order.push(R); return R;
  }
  /** a versenyzőt a rajtrácsra */
  toGrid(R: Racer, i: number) { const g = this.grid(i); R.s = g.s; R.i = this.C.T.closed ? (g.s + this.C.T.len) % this.C.T.len : g.s; R.prog = g.s - this.C.start; R.d?.reset(R.i); return g; }
  go() { this.phase = 'count'; this.cd = 5.4; this.light = -1; }
  private cps(): number { return this.C.cp.length; }
  /** hol van a k. ellenőrzőpont a rajttól mérve (az utolsó a cél) */
  private cpAt(k: number) { return k >= this.cps() ? this.C.T.closed ? this.C.T.len : this.C.len : this.C.cp[k].s - this.C.start; }
  /** háromszori bukás után: a bukást okozó akadály mögötti első szabad hely, de a következő ellenőrzőpont előtt */
  private past(R: Racer): number | null { const T = this.C.T, base = R.next ? this.C.cp[R.next - 1].s : this.C.start, w = (s: number) => (T.closed ? (((s - base) % T.len) + T.len) % T.len : s - base), d = w(R.ds), end = w(this.C.start + this.cpAt(R.next)) || T.len; if (d > end) return null; let c = d; for (const m of (this.md ??= this.obs.mods(T)).map((m) => ({ a: w(m.s0), b: w(m.s0) + m.s1 - m.s0 })).sort((x, y) => x.a - y.a)) if (m.a < c + (c === d ? 20 : 2) && m.b > d - 25) c = Math.max(c, m.b + 10); if (c === d) c += 20; c = Math.min(c, end - 8); if (c <= 0) return null; const s = base + c; return T.closed ? s % T.len : s; }
  private md: ReturnType<Obstacles['mods']> | null = null;
  /** ide kerül vissza bukás után */
  spot(R: Racer): { x: number; y: number; z: number; yaw: number; s: number } { const T = this.C.T; const k = R.me && R.tries >= 3 && this.H.help?.() ? this.past(R) : null; if (k !== null) { const q = T.at(k, 0); return { x: q.x, y: q.y + 0.05, z: q.z, yaw: Math.atan2(q.ux, q.uz), s: k }; } if (R.next === 0 && R.lap === 0) { const g = this.grid(this.racers.indexOf(R)); return g; } const s = R.next === 0 ? this.C.start : this.C.cp[R.next - 1].s, off = R.me ? 0 : (this.racers.indexOf(R) % 2 ? 1 : -1) * 1.1, q = T.at(s + 1, off); return { x: q.x, y: q.y + 0.05, z: q.z, yaw: Math.atan2(q.ux, q.uz), s }; }
  private progress(R: Racer, dt: number) {
    const T = this.C.T, b = R.sim; if (!R.ghost) { const p = T.project(b.x, b.z, R.i, 40, b.y); R.off = p.off; if (p.d > 45) { const q = T.project(b.x, b.z, -1, 0, b.y); if (q.d < 20) { R.i = q.s; } } else R.i = p.s; R.miss = p.d > 30; }
    // előrehaladás a körön belül: a következő ellenőrzőpontnál tovább nem számít
    let q = R.i - this.C.start; if (T.closed) { const base = R.next ? this.cpAt(R.next - 1) : 0; while (q < base - T.len / 2) q += T.len; while (q > base + T.len / 2) q -= T.len; } const goal = this.cpAt(R.next), prev = R.back; R.back = q;
    const w = R.next < this.cps() ? this.C.cp[R.next].w : 6, ok = R.ghost || Math.abs(R.off) < w + 5; if (q >= goal && prev < goal + 30 && ok && !R.dead) { this.pass(R); } R.wrong = 0; if (!R.ghost && !R.dead && Math.abs(b.v) > 3) { const a = T.at(R.i, 0), l = Math.hypot(b.fx, b.fz) || 1; if ((a.ux * b.fx + a.uz * b.fz) / l < -0.4) R.wrong = 1; } if (q > goal + 12 && !ok) R.miss = true; R.prog = R.lap * (T.closed ? T.len : 0) + Math.min(q, this.cpAt(R.next) + 1); void dt;
  }
  private pass(R: Racer) { const last = R.next >= this.cps(); if (last) { R.lap++; R.next = 0; if (R.lap >= this.C.laps) { R.lap = this.C.laps - 1; R.next = this.cps(); if (!R.time) { R.time = this.t; R.place = ++this.fin; this.H.onFinish?.(R); if (R.me) this.phase = 'done'; } return; } R.back -= this.C.T.closed ? this.C.T.len : 0; this.H.onCp?.(R, 0, true); } else { R.next++; R.tries = 0; this.H.onCp?.(R, R.next, false); } }
  /** gépi vezető kézbe veszi a célba ért játékost */
  update(dt: number) {
    if (this.phase === 'grid') { for (const R of this.racers) this.hold(R, dt); return; }
    if (this.phase === 'count') { this.cd -= dt; const n = Math.min(5, Math.floor(6.4 - this.cd - 1)); if (n !== this.light) { this.light = n; this.H.onCount?.(Math.max(0, n)); } for (const R of this.racers) this.hold(R, dt); if (this.cd <= 0) { this.phase = 'run'; this.t = 0; this.H.onCount?.(6); } return; }
    this.t += dt; const me = this.racers.find((r) => r.me);
    for (const R of this.racers) {
      if (R.me) { if (R.sim.dead) R.dead += dt; else R.dead = 0; if (!R.time) this.progress(R, dt); continue; }
      const d = R.d!, s = R.sim, gap = me ? me.prog - R.prog : 0; d.vmul = R.skill * (1 + (me && !me.time ? clamp(gap / 900, -0.07, 0.09) : 0)); if (R.time) d.vmul = 0.55;
      if (R.dead) { R.dead += dt; if (R.dead > 3.2 && !(R.time && !d.tr.closed)) this.respawn(R); else { continue; } }
      const p = R.ghost ? d.tr.at(R.gs, d.offAt(R.gs)) : null, solid = R.tries < 3 && this.H.solid(p ? p.x : s.x, p ? p.z : s.z); /* háromszori bukás után a következő ellenőrzőpontig a vonalon halad */
      if (!solid) { if (!R.ghost) { R.ghost = true; R.gs = R.i; R.gv = Math.max(4, s.v); } this.ghost(R, dt); } else {
        if (R.ghost) { R.ghost = false; const q = d.tr.at(R.gs, d.offAt(R.gs)); s.place(q.x, q.y + 0.05, q.z, Math.atan2(q.ux, q.uz), R.gv); d.reset(R.gs); }
        const hold = d.minAt(d.s + 5) > 0 || d.minAt(d.s + s.v * 0.5) > 0 || s.rail > 0; /* ugrató és hurok előtt a vonalon marad */ d.push += ((hold ? 0 : this.avoid(R)) - d.push) * Math.min(1, dt * (hold ? 9 : 3)); this.obs.pace(d, this.timed); if (R.time && !d.tr.closed) d.cap = Math.min(d.cap, Math.sqrt(Math.max(0, 7 * (d.tr.len - 12 - d.s)))); d.update(dt, R.c); if (R.time && s.v < 1.5 && !d.tr.closed) { R.c.thr = R.c.steer = 0; R.c.bf = R.c.br = 1; } s.step(dt, R.c); if (s.v < 1.2 && !R.time) R.stuck += dt; else R.stuck = 0; if (R.stuck > 5 || (R.miss && R.stuck > 2)) this.respawn(R);
      } this.progress(R, dt);
    }
    this.contacts(dt); this.order.sort((a, b) => (a.time && b.time ? a.time - b.time : a.time ? -1 : b.time ? 1 : b.prog - a.prog)); this.order.forEach((r, i) => { if (!r.time) r.place = i + 1; });
  }
  private hold(R: Racer, dt: number) { const c = R.c; c.thr = 0.12 + 0.3 * Math.max(0, Math.sin(performance.now() * 0.004 + R.skill * 90)); c.clutch = 1; c.bf = c.br = 1; c.steer = c.lean = c.tuck = 0; c.up = c.down = c.nos = false; if (!R.me && this.H.solid(R.sim.x, R.sim.z)) R.sim.step(dt, c); }
  private ghost(R: Racer, dt: number) { const d = R.d!, T = d.tr, i = T.idx(Math.floor(R.gs / T.st)), vt = T.v![i] * d.vmul * 0.96; R.gv += clamp(vt - R.gv, -5 * dt, accOf(R.sim.e)(R.gv) * dt); R.gs += R.gv * dt; if (T.closed) R.gs %= T.len; else R.gs = Math.min(R.gs, T.len - 1); R.i = R.gs; R.off = 0; const q = T.at(R.gs, d.offAt(R.gs)); R.sim.x = q.x; R.sim.y = q.y + R.sim.e.h; R.sim.z = q.z; R.sim.v = R.gv; R.sim.vx = q.ux * R.gv; R.sim.vz = q.uz * R.gv; }
  respawn(R: Racer) { const p = this.spot(R); R.sim.place(p.x, p.y, p.z, p.yaw, R.me ? 0 : 3); R.dead = 0; R.stuck = 0; R.ghost = false; R.i = this.C.T.closed ? (p.s + this.C.T.len) % this.C.T.len : Math.max(0, p.s); R.back = p.s - this.C.start; R.d?.reset(R.i); if (R.d) { R.d.keep = 99; R.d.push = 0; } R.miss = false; this.fresh(p.x, p.z); this.H.onRespawn?.(R); }
  /** az ellenőrzőpont utáni akadályok visszaállnak, ha senki sincs a közelükben */
  private fresh(x: number, z: number) { for (const r of this.obs.list) if (Math.hypot(r.o.x - x, r.o.z - z) < 500 && !this.racers.some((q) => !q.dead && Math.hypot(q.sim.x - r.o.x, q.sim.z - r.o.z) < 40)) this.obs.reset1(r); }
  /** lassabb motoros előttünk: kitérés a szabadabb oldalra */
  private avoid(R: Racer) { const L = this.C.T.len, my = R.off, v = R.sim.v; let o = 0, bd = 1e9; for (const q of this.racers) { if (q === R || q.dead || q.ghost) continue; let g = q.i - R.i; if (this.C.T.closed) { if (g > L / 2) g -= L; if (g < -L / 2) g += L; } if (g < 0.5 || g > 8 + Math.max(0, v - q.sim.v) * 2.2 || g > bd) continue; const lat = q.off - my; if (Math.abs(lat) > 1.7) continue; bd = g; o = q.off + (lat > 0.05 || (Math.abs(lat) <= 0.05 && R.skill * 997 % 1 > 0.5) ? -1.6 : 1.6) - R.d!.lane; } return clamp(o, -2.6, 2.6); }
  /** motor a motorhoz ér: szétlökődnek */
  private contacts(dt: number) { if (this.H.col && !this.H.col()) return; const L = this.racers; for (let i = 0; i < L.length; i++) for (let j = i + 1; j < L.length; j++) { const a = L[i], b = L[j]; if (a.ghost || b.ghost || a.dead || b.dead) continue; const p = a.sim, q = b.sim; if (p.rail > 0 || q.rail > 0) continue; const dx = q.x - p.x, dz = q.z - p.z; if (Math.abs(dx) > 2.4 || Math.abs(dz) > 2.4 || Math.abs(q.y - p.y) > 1.2) continue; const l = Math.hypot(p.fx, p.fz) || 1, fx = p.fx / l, fz = p.fz / l, al = dx * fx + dz * fz, la = -dx * fz + dz * fx; if (Math.abs(al) > 2.05 || Math.abs(la) > 0.66) continue; const rx = q.vx - p.vx, rz = q.vz - p.vz, rel = Math.hypot(rx, rz), sg = la >= 0 ? 1 : -1, pen = 0.66 - Math.abs(la), M = p.e.mass + q.e.mass, wa = q.e.mass / M, wb = p.e.mass / M;
      if (Math.abs(la) > 0.2 || Math.abs(al) < 1.2) { const f = (pen * 26 + 0.8) * dt * 9, X = -fz * sg, Z = fx * sg; p.vx -= X * f * wa; p.vz -= Z * f * wa; q.vx += X * f * wb; q.vz += Z * f * wb; } else { const c = (rx * fx + rz * fz) * (al > 0 ? 1 : -1); if (c < 0) { const k = -c * 0.6 * (al > 0 ? 1 : -1); p.vx -= fx * k * wa; p.vz -= fz * k * wa; q.vx += fx * k * wb; q.vz += fz * k * wb; } } this.H.onContact?.(a, b, rel); } }
}
export type { CP };
