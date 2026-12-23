// Lerakott akadályok kezelése: talajra illesztés, mozgatás, ütközőtestek, lyukak, eltörő darabok, segítség a gépi motorosoknak.
import * as THREE from 'three';
import { Particles } from '../render/particles';
import type { Track } from '../world/graph';
import { U } from '../world/materials';
import { Collider, Hit, type ColBody } from './collide';
import type { Driver, LineMod } from './driver';
import { OB, PIECE, type Api, type Kind, type ObType, type Part, type Rider, type Rt } from './obslib';
import type { BikeSim, CrashWhy } from './physics';
import type { Placed } from './save';
import { Solid, solidMat, type V3 } from './solid';
import type { Ent } from './traffic';
const V = () => new THREE.Vector3(), Q = () => new THREE.Quaternion(), M4 = () => new THREE.Matrix4(), D = Math.PI / 180, hit = new Hit(), e1 = new THREE.Euler(), v1 = V(), v2 = V(), v3 = V(), q1 = Q(), q2 = Q(), m1 = M4(), ONE = new THREE.Vector3(1, 1, 1);
interface Built { p: Part[]; g: THREE.BufferGeometry[]; v: ({ v: ColBody['v']; r: number; c: THREE.Vector3 } | null)[] }
interface Piece { k: Kind; i: number; p: THREE.Vector3; q: THREE.Quaternion; v: THREE.Vector3; w: THREE.Vector3; hp: THREE.Vector3; hq: THREE.Quaternion; awake: boolean; gone: number; own: Run; gy: number }
export interface Run extends Rt { b: Built; c: THREE.Vector3; pieces: Piece[]; walls: THREE.Mesh | null; wb: ColBody | null; hz: { x: number; z: number; c: number; s: number; hx: number; hz: number; top: number; depth: number; gy: number } | null; ready: boolean }
export interface Snd { play(n: string, o: any): void; spot(key: any, n: string, p: { x: number; y: number; z: number }, vol: number, rate?: number): void }
export class Obstacles {
  group = new THREE.Group(); list: Run[] = []; parts: Particles; t = 0; range = 420; private built = new Map<string, Built>(); private gc: Collider; private inst: Record<string, { m: THREE.InstancedMesh; n: number; P: (Piece | null)[] }> = {}; private A: Api; private cam = V(); private riders: { sim: BikeSim; me: boolean }[] = []; private dirty = new Set<string>(); snd: Snd | null = null;
  constructor(public col: Collider) {
    this.gc = new Collider(col.cm, col.floorY); this.parts = new Particles(1800); this.group.add(this.parts.mesh); this.group.name = 'akadályok'; const s = this;
    this.A = {
      t: 0, dt: 0, near: true,
      puff(r, k, x, y, z, o = {}) { v1.set(x, y, z).applyMatrix4(r.m); const v = o.v; if (v) { v2.set(v[0], v[1], v[2]).transformDirection(r.m).multiplyScalar(Math.hypot(...v)); s.parts.add(k, v1.x, v1.y, v1.z, { ...o, v: [v2.x, v2.y, v2.z] }); } else s.parts.add(k, v1.x, v1.y, v1.z, o); },
      snd(r, n, v, o = {}) { if (!s.snd || r.far > 160) return; v1.set(o.x ?? 0, 1, o.z ?? 0).applyMatrix4(r.m); s.snd.play(n, { v, rate: o.rate, gap: o.gap, at: { x: v1.x, y: v1.y, z: v1.z }, ref: 9 }); },
      loop(r, n, v, rate = 1) { s.snd?.spot(r, n, (r as Run).c, v, rate); },
      kill(R, why: CrashWhy) { if (!R.sim.dead) R.sim.crash(why, Math.max(6, Math.abs(R.sim.v))); },
      push(r, R, x, y, z) { v2.set(x, y, z); const l = v2.length(); if (!l) return; v2.transformDirection(r.m).multiplyScalar(l * s.A.dt); R.sim.vx += v2.x; R.sim.vy += v2.y; R.sim.vz += v2.z; },
      piece(r, k, x, y, z, ry = 0) { s.addPiece(r as Run, k, x, y + (k === 'cone' ? PIECE.cone.h : 0), z, ry); },
    };
  }
  setCollider(c: Collider) { this.col = c; this.gc = new Collider(c.cm, c.floorY); }
  private build(T: ObType, k: number, o: Placed): Built { const key = `${T.id}|${k.toFixed(2)}|${o.p ?? ''}`; let b = this.built.get(key); if (!b) { const p = T.build(k, o); b = { p, g: p.map((q) => q.s.geometry()), v: p.map((q) => (q.c === null ? null : (q.c ?? q.s).i.length ? (q.c ?? q.s).view(q.mat ?? 10) : null)) }; this.built.set(key, b); } return b; }
  private ground(x: number, z: number, y: number, up = 9, dn = 30): number | null { return this.gc.ray(x, y + up, z, 0, -1, 0, up + dn, hit) ? y + up - hit.d : null; }
  add(o: Placed): Run | null {
    const T = OB[o.t]; if (!T) return null; const k = o.s ?? T.s[1], b = this.build(T, k, o), g = new THREE.Group(), z = T.z(k); g.matrixAutoUpdate = false; g.name = T.n;
    const r = { o, T, k, b, g, m: M4(), inv: M4(), p: [], d: {}, ok: false, ready: false, r: Math.max(T.w + 4, (z[1] - z[0]) / 2 + 3), ph: Math.abs(Math.sin(o.x * 12.99 + o.z * 78.2) * 43758.5) % 1, hole: null, far: 1e9, c: new THREE.Vector3(o.x, o.y + 1, o.z), pieces: [], walls: null, wb: null, hz: null } as unknown as Run;
    b.p.forEach((q, i) => { const mesh = new THREE.Mesh(b.g[i], solidMat(q.P ?? [0, 0, 0, 0])); mesh.castShadow = mesh.receiveShadow = true; mesh.matrixAutoUpdate = false; g.add(mesh); const w = b.v[i], B: ColBody | null = w && { v: w.v, m: M4(), inv: M4(), c: V(), r: w.r + 0.05, vel: V(), ang: V(), on: false, walls: q.walls ?? true, floor: q.floor ?? true, tag: r }; r.p.push({ mesh, b: B, l: M4(), pos: V(), q: Q(), init: false }); });
    r.set = (i, x, y, zz, ry = 0, rx = 0, rz = 0) => { const p = r.p[i]; p.l.compose(v3.set(x, y, zz), q2.setFromEuler(e1.set(rx * D, ry * D, rz * D, 'YXZ')), ONE); this.move(r, i); };
    this.list.push(r); this.group.add(g); g.visible = false; this.fit(r); return r;
  }
  /** egy test új helye: rajz + ütköző mátrix, sebesség a különbségből */
  private move(r: Run, i: number) {
    const p = r.p[i]; p.mesh.matrix.copy(p.l); p.mesh.matrixWorldNeedsUpdate = true; m1.multiplyMatrices(r.m, p.l); v1.setFromMatrixPosition(m1); q1.setFromRotationMatrix(m1); const b = p.b, dt = this.A.dt;
    if (b) { if (p.init && dt > 0 && v1.distanceTo(p.pos) < 3) { b.vel.copy(v1).sub(p.pos).divideScalar(dt); q2.copy(p.q).invert().premultiply(q1); if (q2.w < 0) q2.set(-q2.x, -q2.y, -q2.z, -q2.w); const s = Math.sqrt(Math.max(0, 1 - q2.w * q2.w)), a = 2 * Math.acos(Math.min(1, q2.w)); if (s > 1e-6) b.ang.set(q2.x, q2.y, q2.z).multiplyScalar(a / s / dt); else b.ang.set(0, 0, 0); } else { b.vel.set(0, 0, 0); b.ang.set(0, 0, 0); } b.m.copy(m1); b.inv.copy(m1).invert(); const w = r.b.v[i]!; b.c.copy(w.c).applyMatrix4(m1); }
    p.pos.copy(v1); p.q.copy(q1); p.init = true;
  }
  /** talajra illesztés: magasság és hosszirányú lejtés; ha még nincs betöltve a pályadarab, később */
  private fit(r: Run) {
    const o = r.o, s = Math.sin(o.r), c = Math.cos(o.r), [z0, z1] = r.T.z(r.k), at = (z: number, x = 0) => this.ground(o.x + s * z + c * x, o.z + c * z - s * x, o.y); let a = at(z0 + 0.3), b = at(z1 - 0.3); const m = at(0); if (m === null || a === null || b === null) return false; let y = (a + b) / 2, p = Math.atan2(b - a, z1 - z0 - 0.6); if (Math.abs(p) > 0.3) { p = Math.sign(p) * 0.3; y = m; } else if (z1 - z0 < 7) y = Math.max(y, m); void (a = b = 0);
    const zc = (z0 + z1) / 2; r.m.compose(v1.set(o.x, y - Math.tan(p) * zc, o.z), q1.setFromEuler(e1.set(-p, o.r, 0, 'YXZ')), ONE); r.inv.copy(r.m).invert(); r.g.matrix.copy(r.m); r.g.matrixWorldNeedsUpdate = true; r.c.set(0, 1, zc).applyMatrix4(r.m);
    const H = r.T.hole?.(r.k, o); if (H && !r.hz) this.dig(r, H, p); this.A.dt = 0; for (let i = 0; i < r.p.length; i++) { r.p[i].l.identity(); r.p[i].init = false; this.move(r, i); } if (!r.pieces.length) { r.T.init?.(r, this.A); } r.T.anim?.(r, this.A); for (const q of r.p) if (q.b) { q.b.on = true; if (!this.col.bodies.includes(q.b)) this.col.bodies.push(q.b); } r.ok = r.ready = true; r.g.visible = true; this.changed?.(); return true;
  }
  /** szakadék: lyuk a talajban, sziklafalak a valódi terep széléhez igazítva */
  private dig(r: Run, H: { z: number; hz: number; hx: number; depth: number; floor?: string }, pitch: number) {
    const o = r.o, s = Math.sin(o.r), c = Math.cos(o.r), W = (x: number, z: number): [number, number] => [o.x + c * x + s * z, o.z - s * x + c * z], cp = Math.cos(pitch), hz = H.hz * cp, N: [number, number][] = []; const nx = Math.max(6, Math.ceil((2 * H.hx) / 1.4)), nz = Math.max(6, Math.ceil((2 * hz) / 1.4)); for (let i = 0; i < nx; i++) N.push([-H.hx + (2 * H.hx * i) / nx, -hz]); for (let i = 0; i < nz; i++) N.push([H.hx, -hz + (2 * hz * i) / nz]); for (let i = 0; i < nx; i++) N.push([H.hx - (2 * H.hx * i) / nx, hz]); for (let i = 0; i < nz; i++) N.push([-H.hx, hz - (2 * hz * i) / nz]);
    let top = -1e9, lo = 1e9; const Y = N.map(([x, z]) => { const [X, Z] = W(x * 1.004, z * 1.004), g = this.ground(X, Z, o.y, 14, 40) ?? o.y; top = Math.max(top, g); lo = Math.min(lo, g); return g; }); const v = new Solid(), base = o.y, bot = lo - H.depth - base, rn = (a: number, b: number) => { const t = Math.sin(a * 12.9 + b * 78.2) * 43758.5; return t - Math.floor(t) - 0.5; };
    const L = 9, n = N.length, ring = (j: number): V3[] => { const t = j / L, o2: V3[] = []; for (let i = 0; i <= n; i++) { const q = i % n, [x, z] = N[q], y0 = Y[q] - base - 0.02, y = y0 + (bot - y0) * t, f = j === 0 ? 0 : 1, k = 0.5 * Math.min(1, j) + 1.1 * rn(q * 0.37, j) * f; const ox = Math.abs(Math.abs(x) - H.hx) < 0.01 ? Math.sign(x) * (j ? 0.35 + k * 0.8 : 0) : 0, oz = Math.abs(Math.abs(z) - hz) < 0.01 ? Math.sign(z) * (j ? 0.35 + k * 0.8 : 0) : 0; o2.push([x + ox, y, z + oz]); } return o2; }; v.mt('rock'); const R: V3[][] = []; for (let j = 0; j <= L; j++) R.push(ring(j)); v.grid(R, true, true, (i) => (i === 0 ? 1 : Math.max(0.25, 1 - (i / L) * 0.9)));
    // perem: törött aszfalt- és kőszegély a vágás mentén
    v.mt('dirt'); const rim = (off: number, dy: number): V3[] => { const q: V3[] = []; for (let i = 0; i <= n; i++) { const [x, z] = N[i % n], j = 0.5 + rn(i % n, 3) * 0.7, ex = Math.abs(Math.abs(x) - H.hx) < 0.01 ? Math.sign(x) : 0, ez = Math.abs(Math.abs(z) - hz) < 0.01 ? Math.sign(z) : 0; q.push([x + ex * off * j, Y[i % n] - base + dy, z + ez * off * j]); } return q; }; v.grid([rim(1.5, 0.004), rim(0.9, 0.028), rim(0, 0.035), rim(-0.12, -0.12)], true, true);
    const fl = new Solid(); fl.mt(H.floor === 'lava' ? { l: 's_stone', c: '#ff5a12', r: 0.6, fx: 1, a: 0.35 } : { l: 's_metal', c: '#0d2b33', r: 0.05, m: 0.5 }); fl.box(0, bot + 1.5, 0, H.hx + 2, 0.05, hz + 2, 0); const g = new THREE.Mesh(v.geometry(), solidMat()), f = new THREE.Mesh(fl.geometry(), solidMat()); g.receiveShadow = true; g.add(f); g.position.set(o.x, base, o.z); g.rotation.y = o.r; g.updateMatrixWorld(true); this.group.add(g); r.walls = g; const w = v.view(17); w.v.mat = 1; r.wb = { v: w.v, m: g.matrixWorld.clone(), inv: g.matrixWorld.clone().invert(), c: w.c.applyMatrix4(g.matrixWorld), r: w.r + 0.1, vel: V(), ang: V(), on: true, walls: true, floor: true, tag: r }; this.col.bodies.push(r.wb);
    // Hole: helyi x = dx·c + dz·s, z = −dx·s + dz·c; az akadály bal iránya (c, −s) → c' = c, s' = −s
    r.hz = { x: o.x, z: o.z, c, s: -s, hx: H.hx, hz, top: top + 0.4, depth: top - lo + H.depth + 1, gy: lo }; r.hole = { x: 0, z: 0, hx: H.hx, hz }; this.col.holes.push(r.hz);
  }
  remove(r: Run) { const i = this.list.indexOf(r); if (i < 0) return; this.list.splice(i, 1); r.g.removeFromParent(); for (const p of r.p) if (p.b) this.drop(p.b); if (r.wb) this.drop(r.wb); if (r.walls) { r.walls.removeFromParent(); r.walls.geometry.dispose(); (r.walls.children[0] as THREE.Mesh)?.geometry.dispose(); } if (r.hz) { const h = this.col.holes.indexOf(r.hz); if (h >= 0) this.col.holes.splice(h, 1); } for (const p of r.pieces) { const I = this.inst[p.k]; if (I) I.P[p.i] = null; } r.pieces.length = 0; for (const k in this.inst) this.compact(k); this.changed?.(); }
  private drop(b: ColBody) { const i = this.col.bodies.indexOf(b); if (i >= 0) this.col.bodies.splice(i, 1); }
  /** változott a lista: a forgalom is tudjon róla */ changed: (() => void) | null = null;
  set(L: Placed[]) { this.clear(); for (const o of L) this.add(o); }
  clear() { while (this.list.length) this.remove(this.list[this.list.length - 1]); this.parts.clear(); U.uHoleN.value = 0; }
  /** minden eltört darab vissza a helyére, mozgó állapotok alaphelyzetbe */
  reset() { for (const r of this.list) this.reset1(r); }
  reset1(r: Run) { if (!r.T.lv) return; for (const p of r.pieces) { p.p.copy(p.hp); p.q.copy(p.hq); p.v.set(0, 0, 0); p.awake = false; p.gone = 0; this.dirty.add(p.k); } if (r.ready && !r.pieces.length) { r.d = {}; r.T.init?.(r, this.A); } }
  /* ---- eltörő darabok ---- */
  private pool(k: Kind) { return (this.inst[k] ??= (() => { const m = new THREE.InstancedMesh(PIECE[k].make().geometry(), solidMat(), 700); m.count = 0; m.frustumCulled = false; m.castShadow = m.receiveShadow = true; this.group.add(m); return { m, n: 0, P: [] }; })()); }
  private addPiece(r: Run, k: Kind, x: number, y: number, z: number, ry: number) { const I = this.pool(k); if (I.P.length >= 700) return; const p = v1.set(x, y, z).applyMatrix4(r.m).clone(), q = q1.setFromEuler(e1.set(0, ry * D, 0)).premultiply(q2.setFromRotationMatrix(r.m)).clone(), P: Piece = { k, i: I.P.length, p, q, v: V(), w: V(), hp: p.clone(), hq: q.clone(), awake: false, gone: 0, own: r, gy: p.y - y }; I.P.push(P); r.pieces.push(P); this.dirty.add(k); }
  private compact(k: string) { const I = this.inst[k]; I.P = I.P.filter((p) => p); I.P.forEach((p, i) => (p!.i = i)); this.dirty.add(k); }
  private hitPieces(r: Run, R: { sim: BikeSim; me: boolean }) {
    const s = R.sim, l = Math.hypot(s.fx, s.fz) || 1, fx = s.fx / l, fz = s.fz / l, by = s.y - s.e.h; let imp = 0, n = 0, nm: Kind | null = null; const v0 = Math.hypot(s.vx, s.vz), mn = r.d.min as number | undefined;
    for (const p of r.pieces) { const K = PIECE[p.k], dx = p.p.x - s.x, dz = p.p.z - s.z, f = dx * fx + dz * fz, a = Math.abs(-dx * fz + dz * fx), rr = K.r; if (f > 0.85 + rr * 0.6 || f < -0.75 - rr || a > 0.36 + rr * 0.8 || p.p.y > by + 1.7 + K.h || p.p.y < by - 0.3) continue; const rv = (s.vx - p.v.x) * dx + (s.vz - p.v.z) * dz; if (p.awake && rv <= 0) continue;
      if (!p.awake && mn && v0 < mn && !s.dead) { if (v0 > 1) { s.crash('fal', v0); this.A.snd(r, K.snd, 0.8); } return; }
      const j = 0.75 + Math.random() * 0.5, up = 0.8 + Math.random() * 0.16 * v0, sd = (Math.random() - 0.5) * 0.35 * v0; p.v.set(s.vx * j - fz * sd + dx * 1.5, up, s.vz * j + fx * sd + dz * 1.5); p.w.set((Math.random() - 0.5) * v0 * 1.4, (Math.random() - 0.5) * v0, (Math.random() - 0.5) * v0 * 1.4); p.awake = true; p.gone = 0; imp += K.m; n++; nm = p.k; }
    if (n && nm) { const f = Math.max(0.55, 1 - imp / s.e.mass); s.vx *= f; s.vz *= f; const K = PIECE[nm]; this.A.snd(r, K.snd, Math.min(1, K.v * (0.5 + v0 * 0.05) * Math.sqrt(n)), { gap: 0.06 }); if (R.me) s.onHit?.(0.8, { soft: false } as any); for (const p of r.pieces) if (!p.awake && p.p.y > p.gy + PIECE[p.k].h * 1.5) { const dx = p.p.x - s.x, dz = p.p.z - s.z; if (dx * dx + dz * dz < 6) { p.awake = true; p.gone = 0; p.v.set((Math.random() - 0.5) * 1.5 + s.vx * 0.08, 0, (Math.random() - 0.5) * 1.5 + s.vz * 0.08); p.w.set(Math.random() - 0.5, 0, Math.random() - 0.5).multiplyScalar(3); } } }
  }
  private stepPieces(r: Run, dt: number) { for (const p of r.pieces) { if (!p.awake) continue; this.dirty.add(p.k); p.gone += dt; const K = PIECE[p.k], sp = p.v.length(); p.v.y -= 9.81 * dt; p.v.multiplyScalar(1 - 0.15 * dt); p.p.addScaledVector(p.v, dt); const h = K.h * 0.6; if (p.p.y < p.gy + h) { const g = this.ground(p.p.x, p.p.z, p.gy, 3, 8); if (g !== null && !(r.hole && this.inHole(p.p))) p.gy = g; if (p.p.y < p.gy + h) { p.p.y = p.gy + h; if (p.v.y < -1.5) this.A.snd(r, K.snd, K.v * 0.4, { gap: 0.12, rate: 1.2 }); p.v.y = Math.abs(p.v.y) * 0.32; const f = Math.exp(-dt * 5); p.v.x *= f; p.v.z *= f; p.w.multiplyScalar(Math.exp(-dt * 4)); } } const w = p.w.length(); if (w > 0.01) p.q.premultiply(q1.setFromAxisAngle(v1.copy(p.w).divideScalar(w), w * dt)); if (p.gone > 2 && sp < 0.35) { p.w.set(0, 0, 0); p.v.set(0, 0, 0); if (p.gone > 22 && r.far > 60) { p.p.copy(p.hp); p.q.copy(p.hq); p.awake = false; } } } }
  private inHole(p: { x: number; z: number }) { for (const h of this.col.holes) { const dx = p.x - h.x, dz = p.z - h.z, a = dx * h.c + dz * h.s, b = -dx * h.s + dz * h.c; if (Math.abs(a) < h.hx && Math.abs(b) < h.hz) return true; } return false; }
  /** minden lépésben: riders[0..] a motorosok, cam a néző helye */
  update(dt: number, riders: { sim: BikeSim; me: boolean }[], cam: THREE.Vector3) {
    this.t += dt; const A = this.A; A.t = this.t; A.dt = dt; this.riders = riders; this.cam.copy(cam);
    for (const r of this.list) {
      let d = 1e9; for (const R of riders) d = Math.min(d, Math.hypot(R.sim.x - r.c.x, R.sim.z - r.c.z) - r.r); r.far = Math.hypot(cam.x - r.c.x, cam.z - r.c.z) - r.r; if (!r.ready) { if (Math.min(d, r.far) < 420) this.fit(r); if (!r.ready) continue; }
      const vis = r.far < this.range; r.g.visible = vis; if (r.walls) r.walls.visible = vis; const act = d < 150 || r.far < 260; for (const p of r.p) if (p.b) p.b.on = d < 60 || r.far < 40; A.near = r.far < 170; if (!act) continue; r.T.anim?.(r, A);
      for (const R of riders) { const s = R.sim; if (Math.hypot(s.x - r.c.x, s.z - r.c.z) > r.r + 6) { if (s.guide && (s as any).gr === r) { s.guide = null; s.rail = 0; } continue; } if (s.dead) continue; const H = s.e.h * 0.97; v1.set(s.x - s.ux * H, s.y - s.uy * H, s.z - s.uz * H).applyMatrix4(r.inv); v2.set(s.vx, s.vy, s.vz); const sp = v2.length(); if (sp > 1e-6) v2.transformDirection(r.inv).multiplyScalar(sp); const L: Rider = { sim: s, me: R.me, x: v1.x, y: v1.y, z: v1.z, vx: v2.x, vy: v2.y, vz: v2.z }; if (r.T.guide && (s as any).gr !== r) { (s as any).gr = r; s.guide = r.T.guide(r); } r.T.ride?.(r, L, A); if (r.hz && Math.abs(L.x) < r.hz.hx + 1.4 && Math.abs(L.z) < r.hz.hz + 1.4 && s.y < r.hz.gy - 5) A.kill(L, 'szakadék'); if (r.pieces.length) this.hitPieces(r, R); }
      if (r.pieces.length) this.stepPieces(r, dt);
    }
    for (const k of this.dirty) { const I = this.inst[k]; if (!I) continue; I.P.forEach((p, i) => I.m.setMatrixAt(i, m1.compose(p!.p, p!.q, ONE))); I.m.count = I.P.length; I.m.instanceMatrix.needsUpdate = true; } this.dirty.clear(); this.parts.update(dt);
    // a rajzoló a nézőhöz legközelebbi nyolc lyukat ismeri
    const H = this.list.filter((r) => r.hz).sort((a, b) => a.far - b.far).slice(0, 8); H.forEach((r, i) => { const h = r.hz!; U.uHoleA.value[i].set(h.x, h.z, h.c, h.s); U.uHoleB.value[i].set(h.hx, h.hz, h.top, h.depth); }); U.uHoleN.value = H.length;
  }
  /* ---- gépi motorosok ---- */
  private on(tr: Track, r: Run) { const p = tr.project(r.o.x, r.o.z, -1, 0, r.o.y), a = tr.at(p.s, 0), dot = a.ux * Math.sin(r.o.r) + a.uz * Math.cos(r.o.r); return { s: p.s, off: p.off, d: Math.abs(p.off), dir: dot >= 0 ? 1 : -1, ok: Math.abs(dot) > 0.7 && Math.abs(p.off) < 12 }; }
  /** sebesség- és nyomvonal-előírások a pályavonalhoz */
  mods(tr: Track): LineMod[] { const M: LineMod[] = []; for (const r of this.list) { const L = r.T.line?.(r.k, r.o); if (!L) continue; const q = this.on(tr, r); if (!q.ok) continue; for (const l of L) { const a = q.dir > 0 ? l.z0 : -l.z1, b = q.dir > 0 ? l.z1 : -l.z0; M.push({ s0: q.s + a, s1: q.s + b, off: l.x === undefined || l.x === null ? null : q.off - l.x * q.dir, min: q.dir > 0 ? l.min ?? 0 : 0, max: l.max ?? 1e3 }); } } return M; }
  timed(tr: Track) { return this.list.filter((r) => r.T.bad).map((r) => ({ r, ...this.on(tr, r) })).filter((q) => q.ok).sort((a, b) => a.s - b.s); }
  /** időzített akadály előtt: olyan sebesség és sáv, amellyel szabad az átkelés */
  pace(d: Driver, T: ReturnType<Obstacles['timed']>) {
    const v = Math.max(2, d.sim.v), E = d.sim.e, up = Math.min(6, Math.max(3, (E.ps * 625) / 12 / (E.mass + 78))); for (const q of T) {
      const r = q.r, [a, b] = r.T.z(r.k), z0 = (q.dir > 0 ? a : -b) - 0.8, z1 = (q.dir > 0 ? b : -a) + 1.2; let x = q.s - d.s; if (d.tr.closed && x < -d.tr.len / 2) x += d.tr.len; if (x + z1 < 0) continue; if (x + z0 > 90) continue; const g = x + z0, X = r.T.lanes && g < 13 && g > (z1 - z0 > 25 ? 0 : -1e3) && d.keep !== 99 ? [d.keep] : r.T.lanes ?? [r.T.line ? 0 : (q.off - d.off) * q.dir], want = Math.min(d.speedAt(q.s), 26); let best: { v: number; x: number; c: number } | null = null;
      for (const l of X) for (const f of g > 0.5 ? [1, 0.88, 0.76, 0.65, 0.54, 0.44, 0.35, 0.27] : [d.kv / want, 1, 0.7, 0.5, 0.3, 0.15]) {
        const ve = Math.max(3, want * f), sg = ve > v ? 1 : -1, ac = sg > 0 ? up : 5, tt = Math.abs(ve - v) / ac, xx = (v + ve) * 0.5 * tt, T0 = (u: number) => (u <= 0 ? 0 : u < xx ? (sg * (Math.sqrt(Math.max(0.2, v * v + 2 * sg * ac * u)) - v)) / ac : tt + (u - xx) / ve); let ok = true; for (let z = Math.max(z0, -x); z <= z1 && ok; z += z1 - z0 > 25 ? 1.1 : 0.6) { const t = this.t + T0(x + z); for (const e of g > 6 ? [-0.22, 0, 0.22] : [-0.09, 0, 0.09]) { const Z = z * q.dir; if (r.T.bad!(r, t + e, l, Z) || r.T.bad!(r, t + e, l, Z + 0.95) || r.T.bad!(r, t + e, l, Z - 0.95)) { ok = false; break; } } } if (!ok) continue; const c = (1 - Math.min(1, f)) * 3 + Math.abs(q.off - l * q.dir - d.off) * 0.14 - (d.keep === l ? 0.5 : 0); if (!best || c < best.c) best = { v: ve, x: l, c }; }
      if (best) { d.cap = best.v; d.kv = best.v; d.keep = best.x; } else d.cap = g > 0.5 ? (g < 16 ? Math.min(d.kv, Math.max(0.8, g * 0.5)) : Math.max(5, want * 0.45)) : d.kv; const kx = best ? best.x : d.keep; if (r.T.lanes && kx !== 99) d.dyn = { s0: q.s + z0 - 3, s1: q.s + z1, off: q.off - kx * q.dir, min: 0, max: 1e3 }; else d.dyn = null; return;
    }
    d.cap = 1e9; d.kv = 14; d.dyn = null; d.keep = 99;
  }
  /** a forgalom ezeket kerülje vagy álljon meg előttük */
  ents(): Ent[] { return this.list.filter((r) => r.ready && r.T.lv).map((r) => { const [a, b] = r.T.z(r.k), z = (a + b) / 2, s = Math.sin(r.o.r), c = Math.cos(r.o.r); return { x: r.o.x + s * z, y: r.o.y, z: r.o.z + c * z, fx: s, fz: c, v: 0, hl: (b - a) / 2, hw: Math.min(r.T.w, 3), still: true }; }); }
}
