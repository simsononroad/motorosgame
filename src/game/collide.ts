// Ütközés: sugár és gömb a pályadarabok, akadályok, járművek és oszlopok ellen. Szemétgyűjtés nélkül, saját BVH-bejárással.
import * as THREE from 'three';
import type { MeshBVH } from 'three-mesh-bvh';
import type { Chunk, ChunkManager, Col } from '../world/chunks';
import { groundApprox, INST_R } from '../world/chunkBuild';

export interface View { f: Float32Array; u: Uint32Array; s: Uint16Array; ind: Uint16Array | Uint32Array | null; idx: Uint32Array | Uint16Array; pos: Float32Array; mat: Uint8Array | number }
export function viewOf(bvh: MeshBVH, idx: Uint32Array | Uint16Array, pos: Float32Array, mat: Uint8Array | number): View { const r = (bvh as any)._roots[0] as ArrayBuffer; return { f: new Float32Array(r), u: new Uint32Array(r), s: new Uint16Array(r), ind: (bvh as any)._indirectBuffer ?? null, idx, pos, mat }; }
/** mozgatható szilárd test (akadály): saját háló, helyzet és sebesség */
export interface ColBody { v: View; m: THREE.Matrix4; inv: THREE.Matrix4; c: THREE.Vector3; r: number; vel: THREE.Vector3; ang: THREE.Vector3; on: boolean; walls: boolean; floor: boolean; tag?: any; hit?: (speed: number, x: number, y: number, z: number, who: any) => void }
export interface Hole { x: number; z: number; c: number; s: number; hx: number; hz: number; top: number; depth: number }
/** doboz alakú jármű */
export interface Box { x: number; y: number; z: number; c: number; s: number; hx: number; hy: number; hz: number; vx: number; vz: number; on: boolean; tag?: any }
export class Hit { d = 0; nx = 0; ny = 1; nz = 0; mat = 0; body: ColBody | null = null; box: Box | null = null }
export class Contact { nx = 0; ny = 0; nz = 0; depth = 0; px = 0; py = 0; pz = 0; mat = 0; vx = 0; vy = 0; vz = 0; body: ColBody | null = null; box: Box | null = null; inst: Chunk | null = null; ii = -1; soft = false }
const ST = new Uint32Array(96); let bestT = 0, bnx = 0, bny = 1, bnz = 0, bmat = 0;

/** az útdarabok legfeljebb ennyivel lógnak át a szomszéd pályadarabba (mért legnagyobb: 33,5 m) */
const OVER = 34;
export class Collider {
  bodies: ColBody[] = []; holes: Hole[] = []; boxes: Box[] = []; C: Contact[] = Array.from({ length: 48 }, () => new Contact()); n = 0; private l = new THREE.Vector3(); private d = new THREE.Vector3();
  constructor(public cm: ChunkManager | null, public floorY: number | null = null, public floorMat = 0) {}
  private view(c: Col): View { return ((c as any).vw ??= viewOf(c.bvh, c.idx, c.pos, c.mat)); }
  holeAt(x: number, y: number, z: number) { return this.holes.length > 0 && this.inHole(x, y, z); }
  private inHole(x: number, y: number, z: number) { for (const h of this.holes) { const dx = x - h.x, dz = z - h.z, a = dx * h.c + dz * h.s, b = -dx * h.s + dz * h.c; if (a > -h.hx && a < h.hx && b > -h.hz && b < h.hz && y > h.top - h.depth) return true; } return false; }
  /** háló elleni sugár; ox..: a háló saját rendszerében; bx,bz: eltolás a lyukvizsgálathoz */
  private rayView(w: View, ox: number, oy: number, oz: number, dx: number, dy: number, dz: number, bx: number, bz: number, holes: boolean) {
    const f = w.f, u = w.u, s = w.s, ix = 1 / (dx || 1e-12), iy = 1 / (dy || 1e-12), iz = 1 / (dz || 1e-12); let sp = 0, any = false; ST[sp++] = 0;
    while (sp) {
      const n = ST[--sp]; let a = (f[n] - ox) * ix, b = (f[n + 3] - ox) * ix, t0 = a < b ? a : b, t1 = a < b ? b : a; a = (f[n + 1] - oy) * iy; b = (f[n + 4] - oy) * iy; if (a > b) { const q = a; a = b; b = q; } if (a > t0) t0 = a; if (b < t1) t1 = b; a = (f[n + 2] - oz) * iz; b = (f[n + 5] - oz) * iz; if (a > b) { const q = a; a = b; b = q; } if (a > t0) t0 = a; if (b < t1) t1 = b;
      if (t1 < 0 || t0 > t1 + 1e-6 || t0 > bestT) continue;
      if (s[2 * n + 15] === 0xffff) {
        const o = u[n + 6], c = s[2 * n + 14];
        for (let k = o; k < o + c; k++) {
          const t = w.ind ? w.ind[k] : k, i0 = w.idx[t * 3] * 3, i1 = w.idx[t * 3 + 1] * 3, i2 = w.idx[t * 3 + 2] * 3, P = w.pos, ax = P[i0], ay = P[i0 + 1], az = P[i0 + 2], e1x = P[i1] - ax, e1y = P[i1 + 1] - ay, e1z = P[i1 + 2] - az, e2x = P[i2] - ax, e2y = P[i2 + 1] - ay, e2z = P[i2 + 2] - az;
          const px = dy * e2z - dz * e2y, py = dz * e2x - dx * e2z, pz = dx * e2y - dy * e2x, det = e1x * px + e1y * py + e1z * pz; if (det > -1e-10 && det < 1e-10) continue; const iv = 1 / det, tx = ox - ax, ty = oy - ay, tz = oz - az, U = (tx * px + ty * py + tz * pz) * iv; if (U < -1e-5 || U > 1.00001) continue;
          const qx = ty * e1z - tz * e1y, qy = tz * e1x - tx * e1z, qz = tx * e1y - ty * e1x, V = (dx * qx + dy * qy + dz * qz) * iv; if (V < -1e-5 || U + V > 1.00001) continue; const T = (e2x * qx + e2y * qy + e2z * qz) * iv; if (T < 0 || T >= bestT) continue;
          if (holes && this.inHole(ox + dx * T + bx, oy + dy * T, oz + dz * T + bz)) continue;
          bestT = T; any = true; bnx = e1y * e2z - e1z * e2y; bny = e1z * e2x - e1x * e2z; bnz = e1x * e2y - e1y * e2x; bmat = typeof w.mat === 'number' ? w.mat : w.mat[t];
        }
      } else { ST[sp++] = n + 8; ST[sp++] = n + u[n + 6] * 8; }
    }
    if (any) { const l = 1 / (Math.hypot(bnx, bny, bnz) || 1), q = bnx * dx + bny * dy + bnz * dz > 0 ? -l : l; bnx *= q; bny *= q; bnz *= q; } return any;
  }
  /** a domborzat magassága (burkolat nélkül) */
  ground(x: number, z: number) { return this.cm ? groundApprox(this.cm.w, x, z) : this.floorY ?? 0; }
  private bh = new Hit();
  private below(x: number, y: number, z: number) { const b = bestT, r = this.ray(x, y, z, 0, -1, 0, 70, this.bh); bestT = b; return r; }
  /** legközelebbi találat max távolságon belül; walls: falakat is néz (kamerához) */
  ray(ox: number, oy: number, oz: number, dx: number, dy: number, dz: number, max: number, out: Hit, walls = false): boolean {
    bestT = max; let ok = false; out.body = null; out.box = null; const cm = this.cm;
    if (this.floorY !== null && dy < -1e-6) { const t = (this.floorY - oy) / dy; if (t >= 0 && t < bestT && !this.inHole(ox + dx * t, this.floorY, oz + dz * t)) { bestT = t; ok = true; out.nx = 0; out.ny = 1; out.nz = 0; out.mat = this.floorMat; } }
    if (cm) { const M = cm.w.meta, S = M.chunk, ex = ox + dx * max, ez = oz + dz * max, x0 = Math.floor(((ox < ex ? ox : ex) - OVER - M.x0) / S), x1 = Math.floor(((ox < ex ? ex : ox) + OVER - M.x0) / S), z0 = Math.floor(((oz < ez ? oz : ez) - OVER - M.z0) / S), z1 = Math.floor(((oz < ez ? ez : oz) + OVER - M.z0) / S), H = this.holes.length > 0;
      for (let cz = z0; cz <= z1; cz++) for (let cx = x0; cx <= x1; cx++) { const c = cm.grid(cx, cz); if (!c) continue; if (c.col && this.rayView(this.view(c.col), ox - c.ox, oy, oz - c.oz, dx, dy, dz, c.ox, c.oz, H)) { ok = true; out.nx = bnx; out.ny = bny; out.nz = bnz; out.mat = bmat; } if (walls && c.solid && this.rayView(this.view(c.solid), ox - c.ox, oy, oz - c.oz, dx, dy, dz, c.ox, c.oz, false)) { ok = true; out.nx = bnx; out.ny = bny; out.nz = bnz; out.mat = 100; } } }
    for (const b of this.bodies) { if (!b.on || !(b.floor || walls)) continue; const cx = b.c.x - ox, cy = b.c.y - oy, cz = b.c.z - oz, t = Math.max(0, Math.min(bestT, cx * dx + cy * dy + cz * dz)), qx = cx - dx * t, qy = cy - dy * t, qz = cz - dz * t; if (qx * qx + qy * qy + qz * qz > b.r * b.r) continue;
      const e = b.inv.elements, lx = e[0] * ox + e[4] * oy + e[8] * oz + e[12], ly = e[1] * ox + e[5] * oy + e[9] * oz + e[13], lz = e[2] * ox + e[6] * oy + e[10] * oz + e[14], ddx = e[0] * dx + e[4] * dy + e[8] * dz, ddy = e[1] * dx + e[5] * dy + e[9] * dz, ddz = e[2] * dx + e[6] * dy + e[10] * dz;
      if (this.rayView(b.v, lx, ly, lz, ddx, ddy, ddz, 0, 0, false)) { ok = true; const g = b.m.elements; out.nx = g[0] * bnx + g[4] * bny + g[8] * bnz; out.ny = g[1] * bnx + g[5] * bny + g[9] * bnz; out.nz = g[2] * bnx + g[6] * bny + g[10] * bnz; out.mat = bmat; out.body = b; out.box = null; } }
    for (const b of this.boxes) { if (!b.on) continue; const rx = ox - b.x, rz = oz - b.z; if (rx * rx + rz * rz > (max + 11) * (max + 11)) continue; const lx = rx * b.c - rz * b.s, lz = rx * b.s + rz * b.c, ly = oy - b.y, ddx = dx * b.c - dz * b.s, ddz = dx * b.s + dz * b.c; let t0 = -1e9, t1 = 1e9, ax = 0, sg = 0; const S = (o: number, d: number, h: number, a: number) => { if (Math.abs(d) < 1e-9) { if (Math.abs(o) > h) t1 = -1e9; return; } let p = (-h - o) / d, q = (h - o) / d, g = -1; if (p > q) { const w = p; p = q; q = w; g = 1; } if (p > t0) { t0 = p; ax = a; sg = g; } if (q < t1) t1 = q; }; S(lx, ddx, b.hx, 0); S(ly, dy, b.hy, 1); S(lz, ddz, b.hz, 2);
      if (t0 > t1 || t0 < 0 || t0 >= bestT) continue; bestT = t0; ok = true; out.box = b; out.body = null; out.mat = 10; out.nx = ax === 0 ? sg * b.c : ax === 2 ? sg * b.s : 0; out.ny = ax === 1 ? sg : 0; out.nz = ax === 0 ? -sg * b.s : ax === 2 ? sg * b.c : 0; }
    if (!ok && cm && dy < -0.4 && max < 3) { /* védőháló: ha egy apró hézagon át alatta egyáltalán nincs semmi, a domborzat magassága tartja meg */
      const G = this.ground(ox, oz) - 0.12, t = (G - oy) / dy; if (t >= -0.6 / -dy && t < max && !this.inHole(ox + dx * Math.max(0, t), G, oz + dz * Math.max(0, t)) && !this.below(ox, Math.max(oy, G + 0.3), oz)) { bestT = Math.max(0, t); ok = true; out.nx = 0; out.ny = 1; out.nz = 0; out.mat = 2; } }
    if (ok) out.d = bestT; return ok;
  }
  private add(nx: number, ny: number, nz: number, depth: number, px: number, py: number, pz: number, mat: number): Contact | null { if (this.n >= this.C.length) return null; const c = this.C[this.n++]; c.nx = nx; c.ny = ny; c.nz = nz; c.depth = depth; c.px = px; c.py = py; c.pz = pz; c.mat = mat; c.vx = c.vy = c.vz = 0; c.body = null; c.box = null; c.inst = null; c.ii = -1; c.soft = false; return c; }
  private sphView(w: View, x: number, y: number, z: number, r: number, bx: number, bz: number, b: ColBody | null) {
    const f = w.f, u = w.u, s = w.s, r2 = r * r; let sp = 0; ST[sp++] = 0;
    while (sp) {
      const n = ST[--sp]; if (f[n] > x + r || f[n + 3] < x - r || f[n + 1] > y + r || f[n + 4] < y - r || f[n + 2] > z + r || f[n + 5] < z - r) continue;
      if (s[2 * n + 15] !== 0xffff) { ST[sp++] = n + 8; ST[sp++] = n + u[n + 6] * 8; continue; }
      const o = u[n + 6], c = s[2 * n + 14];
      for (let k = o; k < o + c; k++) {
        const t = w.ind ? w.ind[k] : k, P = w.pos, i0 = w.idx[t * 3] * 3, i1 = w.idx[t * 3 + 1] * 3, i2 = w.idx[t * 3 + 2] * 3; const p = closest(x, y, z, P[i0], P[i0 + 1], P[i0 + 2], P[i1], P[i1 + 1], P[i1 + 2], P[i2], P[i2 + 1], P[i2 + 2]);
        const dx = x - p[0], dy = y - p[1], dz = z - p[2], d2 = dx * dx + dy * dy + dz * dz; if (!(d2 <= r2) || d2 < 1e-12) continue; const d = Math.sqrt(d2);
        if (b) { const g = b.m.elements, nx = dx / d, ny = dy / d, nz = dz / d, wx = g[0] * p[0] + g[4] * p[1] + g[8] * p[2] + g[12], wy = g[1] * p[0] + g[5] * p[1] + g[9] * p[2] + g[13], wz = g[2] * p[0] + g[6] * p[1] + g[10] * p[2] + g[14]; const q = this.add(g[0] * nx + g[4] * ny + g[8] * nz, g[1] * nx + g[5] * ny + g[9] * nz, g[2] * nx + g[6] * ny + g[10] * nz, r - d, wx, wy, wz, typeof w.mat === 'number' ? w.mat : w.mat[t]); if (q) { q.body = b; const X = wx - g[12], Y = wy - g[13], Z = wz - g[14]; q.vx = b.vel.x + b.ang.y * Z - b.ang.z * Y; q.vy = b.vel.y + b.ang.z * X - b.ang.x * Z; q.vz = b.vel.z + b.ang.x * Y - b.ang.y * X; } }
        else this.add(dx / d, dy / d, dz / d, r - d, p[0] + bx, p[1], p[2] + bz, 100 + (typeof w.mat === 'number' ? w.mat : w.mat[t]));
      }
    }
  }
  /** gömb érintkezései falakkal, akadályokkal, oszlopokkal, járművekkel; az eredmény this.C[0..n) */
  sphere(x: number, y: number, z: number, r: number, self: any = null): number {
    this.n = 0; const cm = this.cm;
    if (cm) { const M = cm.w.meta, S = M.chunk, x0 = Math.floor((x - r - OVER - M.x0) / S), x1 = Math.floor((x + r + OVER - M.x0) / S), z0 = Math.floor((z - r - OVER - M.z0) / S), z1 = Math.floor((z + r + OVER - M.z0) / S);
      for (let cz = z0; cz <= z1; cz++) for (let cx = x0; cx <= x1; cx++) { const c = cm.grid(cx, cz); if (!c) continue; if (c.solid) this.sphView(this.view(c.solid), x - c.ox, y, z - c.oz, r, c.ox, c.oz, null); if (c.inst && c.lod === 0) this.poles(c, x, y, z, r); } }
    for (const b of this.bodies) { if (!b.on || !b.walls) continue; const dx = x - b.c.x, dy = y - b.c.y, dz = z - b.c.z, R = r + b.r; if (dx * dx + dy * dy + dz * dz > R * R) continue; const l = this.l.set(x, y, z).applyMatrix4(b.inv); this.sphView(b.v, l.x, l.y, l.z, r, 0, 0, b); }
    for (const b of this.boxes) { if (!b.on || b.tag === self) continue; const rx = x - b.x, rz = z - b.z; if (rx * rx + rz * rz > 150) continue; const lx = rx * b.c - rz * b.s, lz = rx * b.s + rz * b.c, ly = y - b.y, qx = Math.max(-b.hx, Math.min(b.hx, lx)), qy = Math.max(-b.hy, Math.min(b.hy, ly)), qz = Math.max(-b.hz, Math.min(b.hz, lz)); let dx = lx - qx, dy = ly - qy, dz = lz - qz; const d2 = dx * dx + dy * dy + dz * dz; if (d2 > r * r) continue; let dep: number;
      if (d2 < 1e-9) { const ex = b.hx - Math.abs(lx), ez = b.hz - Math.abs(lz); if (ex < ez) { dx = Math.sign(lx) || 1; dy = dz = 0; dep = ex + r; } else { dz = Math.sign(lz) || 1; dx = dy = 0; dep = ez + r; } } else { const d = Math.sqrt(d2); dx /= d; dy /= d; dz /= d; dep = r - d; }
      const c = this.add(dx * b.c + dz * b.s, dy, -dx * b.s + dz * b.c, dep, b.x + qx * b.c + qz * b.s, b.y + qy, b.z - qx * b.s + qz * b.c, 110); if (c) { c.box = b; c.vx = b.vx; c.vz = b.vz; } }
    return this.n;
  }
  /** oszlopok, fák rácsban */
  private poles(c: Chunk, x: number, y: number, z: number, r: number) {
    const G = (c.extra.grid ??= poleGrid(c)) as { h: Int32Array; n: Int32Array }, I = c.inst!, a = Math.floor((x - c.ox - 1.6) / 8), b = Math.floor((x - c.ox + 1.6) / 8), d = Math.floor((z - c.oz - 1.6) / 8), e = Math.floor((z - c.oz + 1.6) / 8);
    for (let j = Math.max(0, d); j <= Math.min(31, e); j++) for (let i = Math.max(0, a); i <= Math.min(31, b); i++) for (let k = G.h[j * 32 + i]; k >= 0; k = G.n[k]) {
      const o = k * 7, sc = I[o + 4]; if (sc <= 0) continue; const kd = I[o + 6], R = (INST_R[kd] ?? 0) * sc, dx = x - I[o], dz = z - I[o + 2], d2 = dx * dx + dz * dz, s = R + r; if (d2 > s * s || y - r > I[o + 1] + (POLE_H[kd] ?? 7) * sc) continue; if (this.holes.length && this.inHole(I[o], I[o + 1], I[o + 2])) continue; const l = Math.sqrt(d2) || 1e-4, q = this.add(dx / l, 0, dz / l, s - l, x - (dx / l) * r, y, z - (dz / l) * r, 101); if (q) { q.inst = c; q.ii = o; q.soft = R <= 0.065; }
    }
  }
}
const POLE_H: Record<number, number> = { 12: 0.9, 15: 1.2, 16: 1.1, 18: 0.6, 27: 1.4, 28: 1.0, 31: 1.0, 32: 1.2, 33: 0.9, 34: 1.1 };
function poleGrid(c: Chunk) { const I = c.inst!, m = I.length / 7, h = new Int32Array(1024).fill(-1), n = new Int32Array(m); for (let k = 0; k < m; k++) { const kd = I[k * 7 + 6]; n[k] = -1; if (!INST_R[kd]) continue; const i = Math.max(0, Math.min(31, Math.floor((I[k * 7] - c.ox) / 8))), j = Math.max(0, Math.min(31, Math.floor((I[k * 7 + 2] - c.oz) / 8))), g = j * 32 + i; n[k] = h[g]; h[g] = k; } return { h, n }; }
const CP: [number, number, number] = [0, 0, 0];
function closest(px: number, py: number, pz: number, ax: number, ay: number, az: number, bx: number, by: number, bz: number, cx: number, cy: number, cz: number) {
  const abx = bx - ax, aby = by - ay, abz = bz - az, acx = cx - ax, acy = cy - ay, acz = cz - az, apx = px - ax, apy = py - ay, apz = pz - az, d1 = abx * apx + aby * apy + abz * apz, d2 = acx * apx + acy * apy + acz * apz, S = (x: number, y: number, z: number) => { CP[0] = x; CP[1] = y; CP[2] = z; return CP; };
  if (d1 <= 0 && d2 <= 0) return S(ax, ay, az); const bpx = px - bx, bpy = py - by, bpz = pz - bz, d3 = abx * bpx + aby * bpy + abz * bpz, d4 = acx * bpx + acy * bpy + acz * bpz; if (d3 >= 0 && d4 <= d3) return S(bx, by, bz);
  const vc = d1 * d4 - d3 * d2; if (vc <= 0 && d1 >= 0 && d3 <= 0) { const v = d1 / (d1 - d3); return S(ax + v * abx, ay + v * aby, az + v * abz); } const cpx = px - cx, cpy = py - cy, cpz = pz - cz, d5 = abx * cpx + aby * cpy + abz * cpz, d6 = acx * cpx + acy * cpy + acz * cpz; if (d6 >= 0 && d5 <= d6) return S(cx, cy, cz);
  const vb = d5 * d2 - d1 * d6; if (vb <= 0 && d2 >= 0 && d6 <= 0) { const w = d2 / (d2 - d6); return S(ax + w * acx, ay + w * acy, az + w * acz); } const va = d3 * d6 - d5 * d4; if (va <= 0 && d4 - d3 >= 0 && d5 - d6 >= 0) { const w = (d4 - d3) / (d4 - d3 + (d5 - d6)); return S(bx + w * (cx - bx), by + w * (cy - by), bz + w * (cz - bz)); }
  const dn = 1 / (va + vb + vc), v = vb * dn, w = vc * dn; return S(ax + abx * v + acx * w, ay + aby * v + acy * w, az + abz * v + acz * w);
}
