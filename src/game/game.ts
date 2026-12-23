// A játék: módok, képkocka-ciklus, játékos, bukás és visszatérés, hang, forgalom.
import * as THREE from 'three';
import { U } from '../world/materials';
import { C, isDrive } from '../world/types';
import { Graph, Track } from '../world/graph';
import { Actor, loadModels, stock } from './actor';
import { Sound } from './audio';
import { CamRig, CAMS } from './camera';
import { Hit, type Contact } from './collide';
import { Driver } from './driver';
import { Engine } from './engine';
import { Input, type Act } from './input';
import { Obstacles } from './obstacles';
import { initSolid } from './solid';
import type { Build } from '../bikes/tuning';
import { ASSIST, type Assist, type Ctl } from './physics';
import { Race, type RaceOpt } from './race';
import { loadSave, P, plateOf, save, saveNow } from './save';
import { loadSettings, onSetting, S, setS, SKIES } from './settings';
import { Car, Traffic, type Ent } from './traffic';
const V = () => new THREE.Vector3(), clamp = (v: number, a: number, b: number) => (v < a ? a : v > b ? b : v);
export type Mode = 'menu' | 'free' | 'race' | 'edit';
export interface Spot { x: number; y: number; z: number; yaw: number; v?: number }
/** az égbolthoz tartozó óra (perc) */
export const HOUR: Record<string, number> = { day: 780, noon: 720, morning: 480, afternoon: 960, sunset: 1170, dawn: 330, overcast: 660, night: 1320 };
export class Game {
  e: Engine; inp: Input; snd: Sound; rig!: CamRig; me: Actor | null = null; mode: Mode = 'menu'; paused = false; hold = false; assist: Assist = { ...ASSIST };
  dt = 0; time = 0; clock = 780; graph!: Graph; traffic!: Traffic; obs!: Obstacles; auto: Driver | null = null; waiting = false; steps: ((dt: number) => void)[] = []; msg = ''; msgT = 0;
  /** a halál óta eltelt idő; utolsó biztonságos hely az úton */
  private dayT = 0; deadT = 0; safe: Spot | null = null; private safeT = 0; private last = 0; private focus = V(); private vel = V(); private dir = V(); private ent: Ent = { x: 0, y: 0, z: 0, fx: 0, fz: 1, v: 0, hl: 1, hw: 0.42, me: true };
  /** ellenfelek és egyéb lépések: a verseny állítja be */
  rivals: Actor[] = []; private riders: { sim: Actor['sim']; me: boolean }[] = []; onAct?: (a: Act) => boolean | void; onPause?: (p: boolean) => void; onDead?: () => void; onRespawn?: () => Spot | null; respawnWait = 2.6;
  constructor(canvas: HTMLCanvasElement, public ui: HTMLElement, public base: string) {
    loadSettings(); loadSave(); this.snd = new Sound(base); this.e = new Engine(canvas, base); this.inp = new Input(canvas); this.inp.onAct = (a) => this.act(a);
    onSetting((k) => { this.applyAssist(); if (k === 'sky' || k === '*') this.clock = HOUR[S.sky] ?? 780; }); this.applyAssist(); this.clock = HOUR[S.sky] ?? 780; addEventListener('beforeunload', () => { this.keepKm(); saveNow(); });
  }
  applyAssist() { const A = this.assist, imm = S.immortal && this.mode !== 'race'; A.auto = S.auto; A.tc = S.tc; A.abs = S.abs; A.wheelie = S.wheelie; A.corner = S.corner; A.air = S.airhelp; A.tough = imm ? 1e3 : S.tough; A.wet = S.wet; A.rev = S.reverse; if (this.me) this.me.sim.speedMul = this.mode === 'free' ? S.power : 1; }
  async start(prog: (f: number, t: string) => void) {
    await Promise.all([this.e.init(prog), loadModels(this.base)]); this.rig = new CamRig(this.e.cam, this.e.col); this.rig.mode = S.cam; const W = this.e.usePecel(); await W.cm.ready; this.graph = new Graph(this.e.pecel!); this.traffic = new Traffic(this.graph, this.e.col); await this.traffic.load(this.base); this.e.scene.add(this.traffic.pool.group); initSolid(this.e.tex.surf); this.obs = new Obstacles(this.e.col); this.obs.snd = this.snd; this.obs.changed = () => this.traffic.setExtra(this.obs.ents()); this.e.scene.add(this.obs.group); this.traffic.onHonk = (c, v) => this.snd.play(c.big ? 'horn2' : 'horn', { v, at: c.pos, ref: 9, bus: 'traf', rate: 0.92 + c.seed * 0.2 }); this.bind(); prog(1, 'Kész'); this.last = performance.now(); requestAnimationFrame(this.frame);
  }
  /** világváltás után: minden az új ütközővilágot használja */
  bind() { const c = this.e.col; this.rig.col = c; this.traffic.col = c; this.obs.setCollider(c); for (const a of [this.me, ...this.rivals]) if (a) { a.col = c; a.sim.col = c; } }
  /** a játékos motorja a megadott helyen */
  async spawn(id: string, build = stock(), at?: Spot) {
    this.keepKm(); const old = this.me, a = new Actor(id, build, this.e.col, this.assist, { player: true, plate: plateOf(id), name: P.name }); await a.load(this.base); this.e.scene.add(a.root); const s = at ?? (old ? { x: old.o.p[0], y: old.o.p[1], z: old.o.p[2], yaw: old.sim.heading() } : { x: -82, y: 0, z: 90, yaw: 0 }); this.me = a; old?.dispose(); a.sim.place(s.x, s.y + 0.02, s.z, s.yaw, s.v ?? 0); a.odo = P.kmB[id] ?? 0; this.hook(a); this.safe = { ...s }; this.snd.setPlayer(a.eff); this.rig.cut(); return a;
  }
  /** a játékos eseményei: kameralökés, hang, rezgés */
  private hook(a: Actor) {
    const s = a.sim, n = this.snd; s.onCrash = (w, v) => { if (s.dead) this.crashed(w, v); };
    s.onLand = (v, air) => { this.rig.kick(Math.min(1.4, v * 0.14)); if (v > 1.2) n.play('thud', { v: clamp(v * 0.11, 0.08, 1), gap: 0.12 }); if (v > 6 && air > 0.4) n.play('clang', { v: 0.18, rate: 0.8 }); this.inp.rumble(clamp(v * 0.1, 0, 1), 0.3, 120); };
    s.onShift = () => n.play('shift', { v: 0.32, bus: 'eng', gap: 0.08 });
    s.onHit = (v, c) => this.hitSound(v, c);
  }
  private fxHit = new Hit();
  /** por laza talajon, gumifüst kipörgésnél, szikra a csúszó motor alatt */
  private fx(dt: number, l: Actor[]) {
    const P = this.obs.parts, cam = this.e.cam.position, r = (a: number) => (Math.random() - 0.5) * 2 * a, dry = S.wet < 0.4, loose = (m: number) => m === 3 || (m >= 6 && m <= 8) || m === 13, times = (n: number, f: () => void) => { for (; n > 0; n--) { if (n < 1 && Math.random() > n) break; f(); } };
    for (const a of l) {
      const o = a.o.p, s = a.sim, c = a.crash; if (Math.hypot(o[0] - cam.x, o[1] - cam.y, o[2] - cam.z) > 90) continue; const col = (m: number): [number, number, number] => (m === 7 || m === 8 ? [0.52, 0.47, 0.35] : [0.68, 0.58, 0.45]);
      if (c) {
        const v = Math.hypot(c.bv.x, c.bv.z); if (v > 2.5) times(Math.min(110, v * 7) * dt, () => { const x = c.bp.x + r(0.35), z = c.bp.z + r(0.35), h = this.fxHit; if (!this.e.col.ray(x, c.bp.y, z, 0, -1, 0, 1.4, h)) return; const y = c.bp.y - h.d + 0.04; if (loose(h.mat)) { if (dry) P.add('smoke', x, y, z, { v: [c.bv.x * 0.3 + r(1), 0.9, c.bv.z * 0.3 + r(1)], size: 0.4, grow: 1.4, life: 1.2, col: col(h.mat), a: 0.34, drag: 1.4 }); } else { const k = 0.62 + r(0.3); P.add('spark', x, y, z, { v: [c.bv.x * k + r(1.3), 1.6 + r(1.4), c.bv.z * k + r(1.3)], size: 0.026 + r(0.01), life: 0.42 + r(0.2), col: [1, 0.6, 0.24], a: 1, g: 9.8, drag: 0.3 }); } }); continue;
      }
      const v = Math.abs(s.v), w = s.rw, L = loose(w.mat), rate = !w.on ? 0 : L ? (dry && v > 4 ? Math.min(150, v * 5 + w.slip * 30) : 0) : w.slip > 1.1 && w.mat <= 2 ? 46 : 0, b = s.e.wb / 2 + 0.12;
      times(rate * dt, () => P.add('smoke', o[0] - s.fx * b + r(0.12), o[1] - s.fy * b + 0.12, o[2] - s.fz * b + r(0.12), { v: [s.vx * (L ? 0.66 : 0.4) + r(0.9), s.vy * 0.4 + 0.9 + r(0.5), s.vz * (L ? 0.66 : 0.4) + r(0.9)], ...(L ? { size: 0.24, grow: 2.4, life: 0.85 + r(0.2), col: col(w.mat), a: Math.min(0.6, 0.25 + v * 0.02), drag: 1.5 } : { size: 0.24, grow: 1.7, life: 1.1, col: [0.8, 0.8, 0.83] as [number, number, number], a: 0.2, g: -0.3, drag: 1.2 }) }));
    }
  }
  private hitSound(v: number, c: Contact) {
    this.rig.kick(Math.min(1.2, v * 0.1)); this.inp.rumble(0.6, 0.4, 120); const n = this.snd, k = clamp(v * 0.09, 0.05, 1); if (c.soft) { n.play('clang', { v: clamp(0.25 + v * 0.03, 0, 0.9), gap: 0.1 }); this.e.props.onChunk(); } else if (c.box) { n.play(v > 3 ? 'crash1' : 'thud', { v: k, gap: 0.2 }); if (c.box.tag instanceof Car) this.traffic.struck(c.box.tag, v); } else if (v > 1) n.play(v > 5 ? 'crash1' : 'thud', { v: k, gap: 0.2 }); if (v < 5 && Math.abs(this.me!.sim.v) > 3) n.scrape = Math.min(1, n.scrape + 0.4 + Math.abs(this.me!.sim.v) * 0.015);
  }
  say(t: string) { this.msg = t; this.msgT = 2.2; }
  crashed(w: string, v: number) { const a = this.me!; a.startCrash(w, v); this.deadT = 0; this.rig.kick(1); this.inp.rumble(1, 1, 400); this.say(w); const n = this.snd; if (w === 'víz') n.play('splash', { v: 1 }); else if (w === 'robbanás') n.play('boom', { v: 1 }); else if (w === 'tűz') n.play('spray', { v: 0.8, rate: 0.6 }); else if (w !== 'szakadék') n.play(v > 14 ? 'crash3' : 'crash2', { v: clamp(0.45 + v * 0.03, 0, 1) }); if (w === 'jármű') n.play('glass', { v: 0.4, rate: 1.05 }); this.onDead?.(); }
  /** legközelebbi út jobb sávja, menetirányban */
  roadSpot(x: number, z: number, yaw = 0, y?: number): Spot {
    const N = this.e.world!.data.net, q = N.nearest(x, z, 400, (c, a) => isDrive(c) && !a.tu, y) ?? N.nearest(x, z, 3000, (c) => isDrive(c)); if (!q) return { x, y: y ?? 0, z, yaw }; const A = N.attr[N.sa[q.i]]; let ux = N.x[q.i + 1] - N.x[q.i], uz = N.z[q.i + 1] - N.z[q.i]; const l = Math.hypot(ux, uz) || 1; ux /= l; uz /= l; let sg = ux * Math.sin(yaw) + uz * Math.cos(yaw) >= 0 ? 1 : -1; if (A.ow) sg = A.ow > 0 ? 1 : -1; const w = sg > 0 ? N.wr[q.i] : N.wl[q.i], off = A.ow ? 0 : Math.min(w * 0.5, 2) * sg, px = N.x[q.i] + (N.x[q.i + 1] - N.x[q.i]) * q.t, pz = N.z[q.i] + (N.z[q.i + 1] - N.z[q.i]) * q.t; return { x: px - uz * off, y: q.h + 0.05, z: pz + ux * off, yaw: Math.atan2(ux * sg, uz * sg) };
  }
  respawn() { this.me!.sim.fuel = 1; const a = this.me!, s = a.sim, p = a.crash?.p[0]; const at = this.onRespawn?.() ?? (this.mode === 'free' ? this.roadSpot(p?.x ?? s.x, p?.z ?? s.z, s.heading(), this.safe?.y ?? s.y) : this.safe!); a.place(at.x, at.y, at.z, at.yaw, at.v ?? 0); this.deadT = 0; this.rig.cut(); this.rig.yaw = at.yaw; }
  act(a: Act) {
    if (this.mode === 'menu' || this.onAct?.(a)) return; if (a === 'cam') { this.rig.next(); this.say(CAMS[this.rig.mode]); } else if (a === 'reset' && this.me) this.respawn(); else if (a === 'light' && this.me) { this.me.high = !this.me.high; this.snd.ui('click', 0.3); } else if (a === 'traffic') { setS('traffic', !S.traffic); this.say(S.traffic ? 'Forgalom be' : 'Forgalom ki'); } else if (a === 'sky') { const i = SKIES.findIndex((q) => q[0] === S.sky), n = SKIES[(i + 1) % SKIES.length]; setS('sky', n[0]); this.say(n[1]); } else if (a === 'pause') { this.paused = !this.paused; this.onPause?.(this.paused); }
  }
  private frame = (now: number) => { requestAnimationFrame(this.frame); if (this.hold) return; const dt = clamp((now - this.last) / 1000, 0.0005, 0.1); this.last = now; this.tick(dt); };
  tick(dt: number) {
    this.dt = dt; const a = this.me, e = this.e; if (this.msgT > 0 && (this.msgT -= dt) <= 0) this.msg = ''; if (a && !this.paused) this.play(dt, a); else if (this.paused || !a) { this.snd.quiet(); if (!a || this.mode === 'edit') this.obs.update(dt, [], e.cam.position); }
    if (!a || this.mode === 'edit') { this.focus.copy(e.cam.position); this.vel.set(0, 0, 0); } this.mirrors(a); this.inp.endFrame(); if (this.mode !== 'edit' || a) this.traffic.draw(e.cam, U.uNight.value); e.render(dt, this.focus, this.vel);
  }
  /** egy lépés a játékossal: vezérlés → akadályok, ellenfelek → fizika → forgalom → kamera → hang */
  private play(dt: number, a: Actor) {
    const e = this.e, s = a.sim, M = e.world!.data.meta; this.time += dt; this.clock = (this.clock + dt / 60) % 1440; this.waiting = !e.world!.cm.solidAt(s.x, s.z, 6); const c = this.inp.update(dt, s.v, s.air > 0.1); this.assist.auto = S.auto || !!this.auto; this.assist.rev = S.reverse && !this.auto && !this.show; if (this.auto && !a.crash) this.auto.update(dt, c);
    if (!this.waiting) { this.riders.length = 0; for (const q of [a, ...this.rivals]) if (!q.crash) this.riders.push({ sim: q.sim, me: q === a }); this.obs.update(dt, this.riders, e.cam.position); this.steps.forEach((f) => f(dt)); if (!a.crash) { s.step(dt, c); this.track(dt); } } if (a.crash) { this.deadT += dt; if (this.deadT > this.respawnWait || (this.deadT > 0.9 && this.inp.hit('gas'))) this.respawn(); } if (this.mode === 'free' && S.fuel && !a.crash) { s.fuel = Math.max(0, s.fuel - (Math.abs(s.v) * dt * s.e.cons * 1e-5 * 10) / s.e.tank); if (s.fuel <= 0 && Math.abs(s.v) < 0.5) this.say(`Üres a tank. ${this.inp.label('reset')}: tankolás`); } if (S.daycycle && !this.show && this.mode !== 'race' && (this.dayT += dt) > 180) { this.dayT = 0; const D = ['dawn', 'morning', 'day', 'afternoon', 'sunset', 'night']; setS('sky', D[(D.indexOf(S.sky) + 1) % D.length]); } a.clockMin = this.clock; if (this.show) { s.vx = s.vz = 0; if (this.dyno) { s.rpm = this.dyno.rpm; s.rw.a += (this.dyno.v / s.e.rr) * dt; } } a.update(dt); if (this.show) { if (this.lift) a.root.position.y += this.lift; else a.root.rotateZ(-0.13); a.root.updateMatrixWorld(true); } if (!this.waiting && !this.show) this.fx(dt, [a, ...this.rivals]); a.contact(); a.dash?.update(a.dashState(S.unit === 'mph' ? 0.621371 : 1), this.time * 1000, this.rig.mode >= 2 ? 30 : 12); this.focus.set(...a.o.p); this.vel.set(s.vx, s.vy, s.vz); if (a.crash) { const p = a.crash.p[0]; this.focus.set(p.x, p.y, p.z); this.vel.set(0, 0, 0); }
    const en = this.ent, w = a.crash; en.x = this.focus.x; en.y = this.focus.y; en.z = this.focus.z; const l = Math.hypot(s.fx, s.fz) || 1; en.fx = s.fx / l; en.fz = s.fz / l; en.v = w ? 0 : s.v; en.hw = w ? 0.9 : 0.42; en.still = !!w || Math.abs(s.v) < 0.3; e.cam.getWorldDirection(this.dir); if (this.mode !== 'race') this.traffic.update(dt, this.focus, this.dir, Math.abs(s.v), en);
    this.rig.update(dt, a, this.inp); this.onTick?.(dt); this.lights(a); const v = Math.abs(s.v), k = S.blur * clamp((v - 18) / 55, 0, 1); e.post.blurV.set(0.5, 0.5, this.rig.mode === 4 || this.rig.mode === 5 ? 0 : k * 0.05); this.sound(a, c);
  }
  private sound(a: Actor, c: Ctl) {
    if (this.show && !this.dyno) { this.snd.quiet(); return; }
    const n = this.snd, s = a.sim, sh = s.shiftT > 0, w = a.crash; n.listener(this.e.cam, this.vel); n.setHorn(this.inp.is('horn') && !w, a.eff.mass > 260);
    const m = { rpm: w ? s.rpm * 0.5 : s.rpm, load: this.dyno ? this.dyno.load : w || sh ? 0.03 : c.thr > 0 ? clamp(s.load + 0.1, 0.25, 1) : 0, cut: s.cut > 0 || sh ? 1 : 0, boost: s.boost, back: s.backfire > 0.07, v: w ? 0 : s.v, air: s.air, slip: w ? 0 : clamp(Math.max(s.rw.slip, s.fw.slip * 0.8), 0, 1.5), mat: s.rw.mat, on: s.rw.on, fp: this.rig.mode === 2 || this.rig.mode === 3, exh: a.eff.exh, inWorld: true, rain: 0 };
    const R = this.rivals.map((r) => ({ s: { x: r.sim.x, y: r.sim.y, z: r.sim.z, vx: r.sim.vx, vy: r.sim.vy, vz: r.sim.vz }, e: r.eff, rpm: r.sim.rpm, load: r.sim.shiftT > 0 ? 0.03 : clamp(r.sim.load, 0, 1), cut: r.sim.cut > 0 || r.sim.shiftT > 0 ? 1 : 0, boost: r.sim.boost, id: r })); const T = this.traffic.cars.filter((q) => q.d < 130).map((q) => ({ s: { x: q.pos.x, y: q.pos.y, z: q.pos.z, vx: q.fx * q.v, vy: 0, vz: q.fz * q.v }, big: q.big, id: q })); n.update(m, R, T, { night: U.uNight.value, green: 0.6 });
  }
  private mirrors(M: Actor | null) { const e = this.e; if (!M) { e.preRender = null; return; } const on = S.mirror && e.lv.mir && !M.crash && (this.rig.mode === 2 || this.rig.mode === 3) && e.draw; (M.lods[0]?.mats.mirror.userData.mir as any).uMon.value = on ? 1 : 0; e.preRender = on ? (r) => e.mirrors(r, M.root, M.main.meta.eye[1] / 1000 - 0.12, (M.main.meta.head[0] - M.main.meta.wb / 2) / 1000) : null; }
  /** utolsó biztonságos hely az úton */
  /** a kilométeróra állása motortípusonként megmarad */
  private kmT = 0; private keepKm() { const a = this.me; if (a && a.odo > (P.kmB[a.id] ?? 0) + 1e-3) { P.kmB[a.id] = a.odo; save(); } }
  private track(dt: number) { const s = this.me!.sim; if ((this.kmT += dt) > 10) { this.kmT = 0; this.keepKm(); } this.safeT += dt; if (this.safeT > 0.5 && s.rw.on && s.fw.on && s.rw.mat <= 2) { this.safeT = 0; this.safe = { x: s.x, y: s.rw.py, z: s.z, yaw: s.heading() }; } }
  private lights(a: Actor) { const M = a.main.meta, h = M.head, q = a.root.quaternion; U.uHeadP.value.set(0, h[1] / 1000, (h[0] - M.wb / 2) / 1000 + 0.1).applyQuaternion(q).add(a.root.position); const st = a.main.node.steer; U.uHeadD.value.set(0, a.high ? -0.02 : -0.07, 1).applyAxisAngle(a.main.steerAxis, st.quaternion.y * 2 * 0.7).applyQuaternion(q).normalize(); const k = a.high ? 85 : 52; U.uHeadC.value.set(k, k * 0.95, k * 0.86); }
  /** teszt: automata vezető két pont között */
  drive(from: [number, number], to: [number, number], o: { alat?: number; brk?: number; vmax?: number; lane?: number; free?: boolean } = {}) { const G = this.graph, a = G.nearestNode(from[0], from[1]), b = G.nearestNode(to[0], to[1]), r = G.route(a, b, { free: o.free }); if (!r) return null; const T = Track.from(G.polyline(r)), E = this.me!.eff; T.profile(o.alat ?? 5.5, o.brk ?? 5, (v) => Math.min(7, (E.ps * 735 * 0.85) / Math.max(4, v) / E.mass), o.vmax ?? 60); const d = new Driver(this.me!.sim, T); d.lane = o.lane ?? 0; this.auto = d; const p = T.at(4, d.lane); this.me!.place(p.x, p.y + 0.05, p.z, Math.atan2(p.ux, p.uz), 0); this.rig.cut(); this.rig.yaw = Math.atan2(p.ux, p.uz); return { len: T.len, n: r.length }; }
  ctl(): Ctl { return this.inp.c; }
  race: Race | null = null;
  /** bemutató (menü, garázs): áll a motor, körbejárható kamera, nincs vezető; dyno: a mérőpad fordulata és terhelése */
  show = false; /** a mérőpad emelvényének magassága */ lift = 0; dyno: { rpm: number; load: number; v: number } | null = null; onTick?: (dt: number) => void; SPOT: Spot = { x: -84, y: 0, z: 77, yaw: 0.5 };
  async enterShow(id: string, build: Build) { this.race?.end(); this.race = null; this.auto = null; this.dyno = null; const same = this.show && this.me?.id === id; this.mode = 'menu'; this.paused = false; this.applyAssist(); const W = this.e.usePecel(); this.bind(); if (this.obs.list.length) this.obs.clear(); if (!same) { const y = this.e.world!.data.net.nearest(this.SPOT.x, this.SPOT.z, 60)?.h ?? 0; this.show = true; await this.spawn(id, build, { ...this.SPOT, y }); this.rig.cut(); } else this.me!.rebuild(build); if (this.me!.rider) this.me!.rider.mesh.visible = false; this.rig.orbit ??= { yaw: 2.4, pitch: 0.16, d: 3.6, h: 0.55, sx: 0.2, spin: 0.12 }; this.inp.enabled = false; void W; }
  leaveShow() { this.show = false; this.dyno = null; this.lift = 0; this.rig.orbit = null; this.inp.enabled = true; if (this.me?.rider) this.me.rider.mesh.visible = true; this.rig.cut(); }
  /** verseny felépítése; a rajtot a race.go() indítja */
  async startRace(o: RaceOpt, prog?: (f: number, t: string) => void) { this.race?.end(); this.paused = false; const r = (this.race = new Race(this, o)); await r.load(prog); return r; }
}
export { C };
