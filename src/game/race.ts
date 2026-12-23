// Verseny a játékban: pálya és ellenfelek felállítása, visszaszámlálás, ellenőrzőpontok, befutó, díjazás.
import { S } from './settings';
import { SPEC, SPECS, type Cls } from '../bikes/specs';
import { effective, type Build } from '../bikes/tuning';
import { liveryDef } from '../bikes/livery';
import { rng } from '../world/noise';
import { type RandomWorld } from '../world/randomWorld';
import { Actor, hasModel, stock } from './actor';
import { buildCourse, type Course } from './course';
import { Driver } from './driver';
import type { Game } from './game';
import { ASSIST } from './physics';
import { DIFFS, RaceCore, type Racer } from './raceCore';
import { ROUTES, routePath } from './routes';
import { P, plateNo, save, type Placed } from './save';
export interface RaceOpt { map: 'random' | 'pecel'; seed: number; /** útvonal a valódi térképen */ route?: string; biome?: number; km?: number; diff: number; laps: number; /** ellenfelek száma */ n?: number; /** saját pálya akadályai */ custom?: Placed[]; layout?: string; /** akadályok nélkül */ none?: boolean; bike: string; build: Build }
export interface Result { place: number; time: number; prize: number; best: boolean; old: number; falls: number; rows: { n: string; bike: string; t: number; me: boolean; falls: number; prize: number }[] }
/** osztályonként ennyiszeres a díj: a drágább motorhoz nagyobb a tét */
export const CLASS_K: Record<Cls, number> = { veterán: 1, '125': 1, A2: 1.5, naked: 2.2, túra: 2.2, cruiser: 2, sport: 2.4, szupersport: 3.2, hiper: 3.6 };
const SHARE = [1, 0.6, 0.35];
/** díj dollárban a helyezés szerint; a negyediktől nulla */
export const prize = (total: number, cls: Cls, diff: number, place: number) => place > 3 ? 0 : Math.round(((350 + 0.045 * total) * CLASS_K[cls] * DIFFS[diff].k * SHARE[place - 1]) / 10) * 10;
export const raceKey = (o: RaceOpt) => [o.map, o.layout ?? o.route ?? o.seed + '.' + (o.biome ?? 0), o.map === 'pecel' && !o.layout ? o.seed : '', o.diff, o.laps, o.bike].join('|') + (o.none ? '|ures' : '');
const NAMES = ['Kormos Bence', 'Villám Vera', 'Rév Gergő', 'Szikra Dóri', 'Bajnok Márk', 'Tárnok Lili', 'Kanyar Zoli', 'Fóti Ádám', 'Gödi Petra', 'Maglódi Tomi', 'Isaszegi Réka', 'Csömöri Dani', 'Ferihegyi Norbi', 'Kereki Zsófi', 'Ráday Máté', 'Szilas Hanna'];
export const fmt = (t: number) => { const m = Math.floor(t / 60), s = t - m * 60; return `${m}:${s < 10 ? '0' : ''}${s.toFixed(2).replace('.', ',')}`; };
/** hasonló erejű ellenfelek: az erő/tömeg arány szerint a legközelebbiek közül */
export function pickRivals(id: string, b: Build, n: number, seed: number) { const r = rng(seed * 7 + 3), pw = (i: string, bd: Build) => { const e = effective(i, bd); return Math.log(e.ps / (e.mass + 78)); }, me = pw(id, b), L = SPECS.filter((s) => hasModel(s.id)).map((s) => ({ id: s.id, d: Math.abs(pw(s.id, stock()) - me) })).sort((a, c) => a.d - c.d), near = L.filter((q) => q.d < 0.28), pool = near.length ? near : L.slice(0, 1); return Array.from({ length: n }, (_, i) => pool[Math.floor(r() * pool.length + i) % pool.length].id); }
export class Race {
  core!: RaceCore; C!: Course; me!: Racer; result: Result | null = null; path: RandomWorld | null = null; light = 0; /** utolsó részidő eltérése a legjobbtól; felirat ideje */ split: number | null = null; splits: number[] = []; flash = ''; flashT = 0; over = false; onEnd?: (r: Result) => void; private act = new Map<Racer, Actor>(); private gates: any[] = []; private step = (dt: number) => this.tick(dt); private started = false; private wrongT = 0;
  constructor(public g: Game, public o: RaceOpt) {}
  get phase() { return this.core.phase; }
  /** hátralévő visszaszámlálás nélkül: felépít mindent, a rajtrácson áll meg */
  async load(prog?: (f: number, t: string) => void) {
    const g = this.g, o = this.o, eff = effective(o.bike, o.build); g.traffic.clear(); prog?.(0.1, 'Pálya építése'); await new Promise((r) => setTimeout(r, 30));
    let path, closed = true, bad: [number, number][] = []; if (o.map === 'random') { const { data } = g.e.useRandom({ seed: o.seed, biome: o.biome, km: o.km }); this.path = data; path = data.path.concat([data.path[0]]); } else { g.e.usePecel(); const R = ROUTES.find((r) => r.id === o.route) ?? ROUTES[0], q = routePath(g.graph, R); if (!q) throw new Error('Nincs útvonal: ' + R.id); path = q.P; closed = R.closed; bad = q.bad; }
    this.C = buildCourse(path, { closed, seed: o.seed, diff: o.diff, eff, laps: closed ? o.laps : 1, bad, custom: o.none ? undefined : o.custom, none: o.none }); g.bind(); g.mode = 'race'; g.applyAssist(); g.obs.set([...this.C.obs, ...this.C.gates]); this.gates = g.obs.list.filter((r) => r.T.id === 'cp' || r.T.id === 'start');
    const cm = g.e.world!.cm; this.core = new RaceCore(this.C, g.obs, o.diff, o.seed, { solid: (x, z) => cm.solidAt(x, z, 4), col: () => S.oppCol, help: () => S.help, onCount: (n) => this.count(n), onCp: (r, i, lap) => this.cp(r, i, lap), onFinish: (r) => this.finish(r), onRespawn: (r) => { const a = this.act.get(r); if (a && !r.me) a.endCrash(); }, onDead: (r, w, v) => { if (!r.me) this.act.get(r)?.startCrash(w, v); } });
    prog?.(0.35, 'Ellenfelek'); const n = o.n ?? 5, ids = pickRivals(o.bike, o.build, n, o.seed), rnd = rng(o.seed * 17 + 1), nm = NAMES.slice().sort(() => rnd() - 0.5), slot = Math.min(n, 3); // a játékos a negyedik rajtkockából indul
    const at = this.core.grid(slot); for (const r of g.rivals) r.dispose(); g.rivals.length = 0; g.e.cam.position.set(at.x, at.y + 3, at.z); await g.spawn(o.bike, o.build, at); g.obs.update(0.001, [], g.e.cam.position);
    const A = await Promise.all(ids.map(async (id, i) => { const b = stock(); b.liv = Math.floor(rnd() * liveryDef(id).v.length); const a = new Actor(id, b, g.e.col, { ...ASSIST }, { name: nm[i], plate: plateNo(), gear: undefined }); await a.load(g.base); g.e.scene.add(a.root); return a; }));
    let k = 0; for (let i = 0; i <= n; i++) { if (i === slot) { this.me = this.core.add(o.bike, P.name, g.me!.sim, true); this.act.set(this.me, g.me!); this.core.toGrid(this.me, i); continue; } const a = A[k++]; if (!a) break; const R = this.core.add(a.id, a.name, a.sim, false), q = this.core.toGrid(R, i); a.place(q.x, q.y, q.z, q.yaw); a.update(0.001); this.act.set(R, a); g.rivals.push(a); }
    prog?.(0.6, 'Környezet'); await cm.ready; g.steps.push(this.step); g.onRespawn = () => { this.core.respawn(this.me); const p = this.core.spot(this.me); this.say(this.me.tries >= 3 && S.help ? 'Az akadály után folytatod' : 'Vissza az ellenőrzőponthoz'); return p; }; g.rig.cut(); g.rig.yaw = at.yaw; prog?.(1, 'Kész');
  }
  /** a játékos akadálymentesen vár a rajtrácson, a lámpák innen indulnak */
  go() { if (this.started) return; this.started = true; this.core.go(); }
  private say(t: string) { this.flash = t; this.flashT = 2.4; }
  private count(n: number) { this.light = n; for (const q of this.gates) if (q.T.id === 'start') q.d.n = n; if (n === 6) { this.g.snd.ui('go', 0.8); this.say('Rajt!'); } else if (n > 0) this.g.snd.ui('beep', 0.6); }
  private cp(r: Racer, i: number, lap: boolean) {
    if (!r.me) return; const t = this.core.t, B = (P as any).spl?.[raceKey(this.o)] as number[] | undefined, k = this.splits.length; this.splits.push(t); this.split = B?.[k] !== undefined ? t - B[k] : null; this.g.snd.ui('check', 0.6);
    if (lap) { this.say(r.lap + 1 === this.C.laps ? 'Utolsó kör' : `${r.lap + 1}. kör`); for (const q of this.gates) if (q.T.id === 'cp') q.d.on = false; } else { this.say(`${i}. ellenőrzőpont`); const c = this.C.cp[i - 1]; for (const q of this.gates) if (q.T.id === 'cp' && Math.hypot(q.o.x - c.x, q.o.z - c.z) < 3) q.d.on = true; }
  }
  private finish(r: Racer) {
    if (!r.me) return; const o = this.o, cls = SPEC[o.bike].cls, key = raceKey(o), old = P.best[key] ?? 0, best = !old || r.time < old, pz = prize(this.C.total, cls, o.diff, r.place); P.races++; if (r.place === 1) P.wins++; if (r.place <= 3) P.pod++; P.money += pz; if (best) { P.best[key] = r.time; ((P as any).spl ??= {})[key] = [...this.splits]; } save();
    this.result = { place: r.place, time: r.time, prize: pz, best, old, falls: r.falls, rows: [] }; this.rows(); this.g.snd.ui(r.place <= 3 ? 'win' : 'lose', 0.8); this.say(r.place <= 3 ? `${r.place}. hely!` : `${r.place}. helyezés`);
    // a célban a gép viszi tovább a motort
    const d = new Driver(r.sim, this.C.T); d.mods = this.core.obs.mods(this.C.T); d.vmul = 0.55; d.reset(r.i); this.g.auto = d; setTimeout(() => { if (!this.over) { this.rows(); this.onEnd?.(this.result!); } }, 2600);
  }
  /** végeredmény: aki még úton van, annak becsült ideje a hátralévő távból */
  rows() { const c = this.core, tot = this.C.total, cls = SPEC[this.o.bike].cls; if (!this.result) return; const L = c.racers.map((r) => ({ r, t: r.time || c.t + Math.max(1, tot - r.prog) / Math.max(8, (r.prog / Math.max(1, c.t)) * 0.98) })).sort((a, b) => (a.r.time && b.r.time ? a.r.time - b.r.time : a.r.time ? -1 : b.r.time ? 1 : a.t - b.t)); this.result.rows = L.map(({ r, t }, i) => ({ n: r.name, bike: SPEC[r.id].name, t, me: r.me, falls: r.falls, prize: prize(tot, cls, this.o.diff, i + 1) })); }
  private tick(dt: number) {
    const g = this.g, c = this.core, me = g.me!; if (this.flashT > 0 && (this.flashT -= dt) <= 0) this.flash = ''; if (c.phase === 'grid' || c.phase === 'count') { const k = g.ctl(); k.clutch = 1; k.bf = k.br = 1; g.assist.rev = false; /* álló motornál a tartott fék tolatást jelentene */ k.steer = 0; k.nos = false; }
    if (me.crash && !this.me.dead) this.me.dead = 0.001; c.update(dt); if (this.result && g.auto && !this.C.T.closed) { const d = g.auto; d.cap = Math.sqrt(Math.max(0, 6 * (d.tr.len - 14 - d.s))); if (d.s > d.tr.len - 20) { const k = g.ctl(); k.thr = 0; k.bf = 1; k.steer = 0; } }
    for (const [r, a] of this.act) { if (r.me) continue; const dx = r.sim.x - me.sim.x, dz = r.sim.z - me.sim.z, d = Math.hypot(dx, dz); a.root.visible = d < 700; if (r.ghost) { const q = c.C.T.at(r.gs, 0), s = r.sim; s.fx = q.ux; s.fz = q.uz; s.fy = 0; } a.setLod(d < 32 ? 1 : 2); if (d < 700 || a.crash) a.update(dt); a.contact(); }
    if (this.me.wrong) { this.wrongT += dt; } else this.wrongT = 0;
  }
  /** a kijelző adatai */
  get hud() { const c = this.core, m = this.me, L = c.order, i = L.indexOf(m), A = L[i - 1], B = L[i + 1], gap = (a: Racer, b: Racer) => (a.prog - b.prog) / Math.max(6, b.sim.v), nx = c.C.cp[m.next], T = c.C.T; let dist = nx ? nx.s - m.i : c.C.T.closed ? c.C.start + T.len - m.i : c.C.len + c.C.start - m.i; if (T.closed) dist = ((dist % T.len) + T.len) % T.len; return { phase: c.phase, light: this.light, t: c.t, lap: m.lap + 1, laps: c.C.laps, place: m.place, n: c.racers.length, cp: m.next, ncp: c.C.cp.length, dist, wrong: this.wrongT > 0.8, miss: m.miss, a: A ? { n: A.name, g: gap(A, m) } : null, b: B ? { n: B.name, g: gap(m, B) } : null, split: this.split, flash: this.flash, prog: Math.max(0, m.prog) / c.C.total }; }
  /** kilépés: minden visszaáll */
  end() { const g = this.g; this.over = true; const i = g.steps.indexOf(this.step); if (i >= 0) g.steps.splice(i, 1); g.onRespawn = undefined; g.onDead = undefined; g.auto = null; for (const a of g.rivals) a.dispose(); g.rivals.length = 0; g.obs.clear(); this.act.clear(); g.mode = 'menu'; g.applyAssist(); }
}
