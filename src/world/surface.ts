// Sütött, átfedés nélküli útfelület (tools/world/surf_b.py): csempénként töltődik; a terepet pontosan a burkolat széléhez vágja.
import earcut from 'earcut';
import { loadBundle } from './bundle';
import { clamp } from './noise';
import type { MB, CB } from './meshBuilder';

export interface SurfTile { a: Record<string, any>; vo: Uint32Array; to: Uint32Array }
/** egy chunk felülete méterben, a chunk sarkához képest */
export interface Surf { t: SurfTile; q: number }
export class SurfStore {
  tiles = new Map<string, SurfTile | null>(); private use: string[] = [];
  constructor(public base: string) {}
  async need(cx: number, cz: number, nx = 1e9, nz = 1e9) {
    if (cx < 0 || cz < 0 || cx >= nx || cz >= nz) return; const k = (cx >> 2) + '_' + (cz >> 2); if (this.tiles.has(k)) return;
    let t: SurfTile | null = null; try { const b = await loadBundle(this.base + 'world/surf/' + k + '.bin'), a = b.a, n = a.gv.length, vo = new Uint32Array(n + 1), to = new Uint32Array(n + 1); for (let i = 0; i < n; i++) { vo[i + 1] = vo[i] + a.gv[i]; to[i + 1] = to[i] + a.gt[i]; } t = { a, vo, to }; } catch (e) { console.warn('útfelület hiányzik', k, e); }
    this.tiles.set(k, t); this.use.push(k); if (this.use.length > 40) this.tiles.delete(this.use.shift()!);
  }
  get(cx: number, cz: number): Surf | null { const t = this.tiles.get((cx >> 2) + '_' + (cz >> 2)); return t ? { t, q: (cz & 3) * 4 + (cx & 3) } : null; }
}

/** burkolat a látható hálóba és az ütközőbe */
export function emitSurface(s: Surf, R: MB, col: CB | null, ox: number, oz: number, S_SLAB: number, S_ASPH: number): SurfSampler {
  const { a, vo, to } = s.t, q = s.q, by = a.by[q], smp = new SurfSampler();
  for (let g = a.gs[q]; g < a.gs[q + 1]; g++) {
    const at = a.ga.subarray(g * 13, g * 13 + 13) as Uint8Array, nv = a.gv[g], v0 = vo[g], uvm = at[12], b = R.n; R.mat(at[0], at[1], at[2], at[3]); R.e0 = at[4]; R.e1 = at[5]; R.e2 = at[6]; R.e3 = at[7]; R.tint(at[8], at[9], at[10]);
    const X = new Float32Array(nv), Y = new Float32Array(nv), Z = new Float32Array(nv), N = new Float32Array(nv * 3);
    for (let i = 0; i < nv; i++) { X[i] = a.vx[v0 + i] / 100; Y[i] = by + a.vy[v0 + i] / 400; Z[i] = a.vz[v0 + i] / 100; }
    const t = a.t as Uint16Array, t0 = to[g] * 3, t1 = to[g + 1] * 3;
    for (let i = t0; i < t1; i += 3) { const p = t[i], r = t[i + 1], u = t[i + 2], ax = X[r] - X[p], ay = Y[r] - Y[p], az = Z[r] - Z[p], bx = X[u] - X[p], by_ = Y[u] - Y[p], bz = Z[u] - Z[p], nx = ay * bz - az * by_, ny = az * bx - ax * bz, nz = ax * by_ - ay * bx; for (const k of [p, r, u]) { N[k * 3] += nx; N[k * 3 + 1] += ny; N[k * 3 + 2] += nz; } smp.add(X[p], Y[p], Z[p], X[r], Y[r], Z[r], X[u], Y[u], Z[u]); if (col) col.tri(X[p], Y[p], Z[p], X[r], Y[r], Z[r], X[u], Y[u], Z[u], at[11]); }
    for (let i = 0; i < nv; i++) { const nx = N[i * 3], ny = N[i * 3 + 1], nz = N[i * 3 + 2], l = Math.hypot(nx, ny, nz) || 1; let u = a.vu[v0 + i] / 100, w = a.vv[v0 + i] / 50; if (uvm === 1) { u = X[i] + ox; w = Z[i] + oz; } R.v(X[i], Y[i], Z[i], nx / l, ny / l || 1, nz / l, u, w); }
    for (let i = t0; i < t1; i += 3) R.t(b + t[i], b + t[i + 1], b + t[i + 2]);
  }
  // szegélykő homloklapja
  R.mat(S_SLAB, 0).tint(226, 224, 218); R.e0 = R.e1 = 200; R.e2 = 60; R.e3 = 7;
  for (let i = a.ks[q]; i < a.ks[q + 1]; i++) { const k = a.k.subarray(i * 8, i * 8 + 8), x0 = k[0] / 100, z0 = k[1] / 100, x1 = k[4] / 100, z1 = k[5] / 100, y = (v: number) => by + (v & 0xffff) / 400, L = Math.hypot(x1 - x0, z1 - z0) || 1, nx = (z1 - z0) / L, nz = -(x1 - x0) / L; R.quad(x0, y(k[3]), z0, x1, y(k[7]), z1, x1, y(k[6]), z1, x0, y(k[2]), z0, nx, 0, nz, 0, 0, L, 0.15); }
  // zebra, megállásvonal
  R.tint(255, 255, 255); for (let i = a.ds[q]; i < a.ds[q + 1]; i++) { const d = a.d.subarray(i * 21, i * 21 + 21), b = R.n; R.mat(S_ASPH, 20 + d[0]); R.e2 = 100; for (let j = 0; j < 4; j++) { const o = 1 + j * 5; R.v(d[o] / 100, by + (d[o + 2] & 0xffff) / 400, d[o + 1] / 100, 0, 1, 0, d[o + 3] / 100, d[o + 4] / 100); } const P = R.pos, cr = (P[b * 3 + 3] - P[b * 3]) * (P[b * 3 + 8] - P[b * 3 + 2]) - (P[b * 3 + 5] - P[b * 3 + 2]) * (P[b * 3 + 6] - P[b * 3]); if (cr < 0) { R.t(b, b + 1, b + 2); R.t(b, b + 2, b + 3); } else { R.t(b, b + 2, b + 1); R.t(b, b + 3, b + 2); } }
  return smp;
}

/** a szomszéd chunkokból átnyúló háromszögek is számítsanak (a háromszög ahhoz tartozik, amelyikben a súlypontja van) */
export function borderSurface(st: SurfStore, cx: number, cz: number, CH: number, smp: SurfSampler, col: CB | null = null) {
  for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) {
    if ((!i && !j) || cx + i < 0 || cz + j < 0) continue; const s = st.get(cx + i, cz + j); if (!s) continue; const { a, vo, to } = s.t, q = s.q, by = a.by[q], dx = i * CH, dz = j * CH, t = a.t as Uint16Array;
    for (let g = a.gs[q]; g < a.gs[q + 1]; g++) { const v0 = vo[g]; for (let e = to[g] * 3; e < to[g + 1] * 3; e += 3) {
      const p = v0 + t[e], r = v0 + t[e + 1], u = v0 + t[e + 2], x0 = a.vx[p] / 100 + dx, x1 = a.vx[r] / 100 + dx, x2 = a.vx[u] / 100 + dx; if (Math.max(x0, x1, x2) < 0 || Math.min(x0, x1, x2) > CH) continue;
      const z0 = a.vz[p] / 100 + dz, z1 = a.vz[r] / 100 + dz, z2 = a.vz[u] / 100 + dz; if (Math.max(z0, z1, z2) < 0 || Math.min(z0, z1, z2) > CH) continue; const y0 = by + a.vy[p] / 400, y1 = by + a.vy[r] / 400, y2 = by + a.vy[u] / 400; smp.add(x0, y0, z0, x1, y1, z1, x2, y2, z2); col?.tri(x0, y0, z0, x1, y1, z1, x2, y2, z2, a.ga[g * 13 + 11]); } }
  }
}

/** a burkolat magassága egy pontban (tárgyak, kerítések talpához) és 1 m-es foglaltsága */
export class SurfSampler {
  private t: number[] = []; private bin = new Map<number, number[]>();
  add(...p: number[]) { const i = this.t.length; this.t.push(...p); const x0 = Math.min(p[0], p[3], p[6]), x1 = Math.max(p[0], p[3], p[6]), z0 = Math.min(p[2], p[5], p[8]), z1 = Math.max(p[2], p[5], p[8]); for (let j = Math.floor(z0 / 8); j <= Math.floor(z1 / 8); j++) for (let k = Math.floor(x0 / 8); k <= Math.floor(x1 / 8); k++) { const q = (j + 8) * 64 + k + 8, b = this.bin.get(q); if (b) b.push(i); else this.bin.set(q, [i]); } }
  at(x: number, z: number, eps = 0.002): number | null {
    const b = this.bin.get((Math.floor(z / 8) + 8) * 64 + Math.floor(x / 8) + 8); if (!b) return null; const t = this.t;
    for (const i of b) { const x2 = t[i + 6], z2 = t[i + 8], ax = t[i] - x2, az = t[i + 2] - z2, bx = t[i + 3] - x2, bz = t[i + 5] - z2, d = ax * bz - bx * az; if (Math.abs(d) < 1e-9) continue; const px = x - x2, pz = z - z2, u = (px * bz - bx * pz) / d, v = (ax * pz - px * az) / d; if (u >= -eps && v >= -eps && u + v <= 1 + eps) return u * t[i + 1] + v * t[i + 4] + (1 - u - v) * t[i + 7]; }
    return null;
  }
  mask(M: Uint8Array, n: number) { for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) if (this.at(i + 0.5, j + 0.5, 0.06) !== null) M[j * n + i] = 1; }
}

/** a rácsvonalak apró eltolása: a cm-re kerekített körvonalpont sosem esik pontosan rácsvonalra */
export const GOFF = 0.0037;
export interface Clip { /** cellánként: 0 teljes terep, 1 teljes burkolat, 2 vágott */ cell: Uint8Array; /** új csúcsok: x, y, z, cella */ v: number[]; /** háromszögek; negatív: -(rácscsúcs+1), különben új csúcs */ t: number[]; bad: number }
/** terepcellák körbevágása. n: cellaszám, st: cellaméret, H: rácsmagasságok (n+1)² (helyben az út széléhez simul) */
export function clipGround(s: Surf, n: number, st: number, H: Float32Array): Clip {
  const { a } = s.t, q = s.q, by = a.by[q], W = n + 1, cell = new Uint8Array(n * n), out: Clip = { cell, v: [], t: [], bad: 0 }, e0 = a.es[q], e1 = a.es[q + 1]; if (e1 === e0) return out;
  const segs = new Map<number, number[]>(), G = GOFF, near = new Float32Array(W * W).fill(9), ny = new Float32Array(W * W);
  for (let i = e0; i < e1; i++) {
    const o = i * 7, ax = a.e[o] / 100, az = a.e[o + 1] / 100, ay = by + (a.e[o + 2] & 0xffff) / 400, bx = a.e[o + 3] / 100, bz = a.e[o + 4] / 100, by_ = by + (a.e[o + 5] & 0xffff) / 400, dx = bx - ax, dz = bz - az, l2 = dx * dx + dz * dz; if (l2 < 1e-6) continue;
    // a közeli rácspontok az út széléhez simulnak
    for (let j = Math.max(0, Math.ceil((Math.min(az, bz) - 1.4) / st)); j <= Math.min(n, Math.floor((Math.max(az, bz) + 1.4) / st)); j++) for (let k = Math.max(0, Math.ceil((Math.min(ax, bx) - 1.4) / st)); k <= Math.min(n, Math.floor((Math.max(ax, bx) + 1.4) / st)); k++) { const t = clamp(((k * st - ax) * dx + (j * st - az) * dz) / l2, 0, 1), d = Math.hypot(ax + dx * t - k * st, az + dz * t - j * st), g = j * W + k; if (d < near[g]) { near[g] = d; ny[g] = ay + (by_ - ay) * t; } }
    // darabolás a rácsvonalaknál
    const ts = [0, 1]; const cut = (p: number, d: number) => { if (Math.abs(d) < 1e-9) return; const lo = Math.min(p, p + d), hi = Math.max(p, p + d); for (let k = Math.ceil((lo - G) / st); k <= Math.floor((hi - G) / st); k++) { const t = (k * st + G - p) / d; if (t > 0 && t < 1) ts.push(t); } }; cut(ax, dx); cut(az, dz); ts.sort((x, y) => x - y);
    for (let k = 0; k + 1 < ts.length; k++) { const t0 = ts[k], t1 = ts[k + 1]; if (t1 - t0 < 1e-7) continue; const m = (t0 + t1) / 2, cx = Math.floor((ax + dx * m - G) / st), cz = Math.floor((az + dz * m - G) / st); if (cx < 0 || cz < 0 || cx >= n || cz >= n) continue; const c = cz * n + cx; let L = segs.get(c); if (!L) segs.set(c, (L = [])); /* fordított irány: a terep balra */ L.push(ax + dx * t1, ay + (by_ - ay) * t1, az + dz * t1, ax + dx * t0, ay + (by_ - ay) * t0, az + dz * t0); }
  }
  for (let g = 0; g < W * W; g++) if (near[g] < 1.4) { const d = near[g], k = clamp((1.4 - d) / 1.1, 0, 1), y = clamp(H[g], ny[g] - 0.03 - 0.2 * d, ny[g] + 0.12 * d); H[g] += (y - H[g]) * k; }
  const cs = new Int8Array(W * W).fill(-1); // sarok: 1 terep, 0 burkolat
  const key = (x: number, z: number) => Math.round(x * 2000) * 1048576 + Math.round(z * 2000);
  for (const [c, L] of segs) {
    const cx = c % n, cz = (c / n) | 0, x0 = cx * st + G, z0 = cz * st + G, x1 = x0 + st, z1 = z0 + st, gc = [cz * W + cx, cz * W + cx + 1, (cz + 1) * W + cx + 1, (cz + 1) * W + cx], E = 2e-4; cell[c] = 2;
    const peri = (x: number, z: number) => Math.abs(z - z0) < E ? x - x0 : Math.abs(x - x1) < E ? st + z - z0 : Math.abs(z - z1) < E ? 2 * st + x1 - x : Math.abs(x - x0) < E ? 3 * st + z1 - z : -1;
    const m = L.length / 6, from = new Map<number, number[]>(), bp: { p: number; i: number; k: number }[] = []; // k: 1 = itt lép be egy szakasz a cellába, 0 = itt lép ki
    for (let i = 0; i < m; i++) { const o = i * 6, k = key(L[o], L[o + 2]), f = from.get(k); if (f) f.push(i); else from.set(k, [i]); }
    const into = new Map<number, number>(); for (let i = 0; i < m; i++) { const k = key(L[i * 6 + 3], L[i * 6 + 5]); into.set(k, (into.get(k) ?? 0) + 1); }
    for (let i = 0; i < m; i++) { const o = i * 6, ks = key(L[o], L[o + 2]), ke = key(L[o + 3], L[o + 5]); const ps = peri(L[o], L[o + 2]), pe = peri(L[o + 3], L[o + 5]); if (ps >= 0 && !into.has(ks)) bp.push({ p: ps, i, k: 1 }); if (pe >= 0 && !from.has(ke)) bp.push({ p: pe, i, k: 0 }); }
    bp.sort((p, r) => p.p - r.p); const P4 = 4 * st, used = new Uint8Array(m), loops: number[][] = []; let ok = true; // hurok: pontok (sarok: -1-k, különben L-beli index)
    const mark = (p0: number, p1: number, v: number) => { for (let k = 0; k < 4; k++) { const p = k * st; if (p0 <= p1 ? p > p0 && p < p1 : p > p0 || p < p1) cs[gc[k]] = v; } };
    for (let i = 0; i < bp.length; i++) { const b = bp[i], d = bp[(i + 1) % bp.length]; mark(b.p, d.p, b.k === 0 ? 1 : 0); }
    for (let s0 = 0; s0 < m && ok; s0++) {
      if (used[s0]) continue; const loop: number[] = []; let i = s0;
      for (let g = 0; g < 4 * m + 8; g++) {
        if (used[i]) { if (i !== s0) ok = false; break; } used[i] = 1; loop.push(i * 6); const o = i * 6, f = from.get(key(L[o + 3], L[o + 5]))?.filter((r) => !used[r] || r === s0);
        if (f?.length) { if (f.length === 1) i = f[0]; else { const bx = L[o] - L[o + 3], bz = L[o + 2] - L[o + 5], a0 = Math.atan2(bz, bx); let best = 9, bi = f[0]; for (const r of f) { let an = a0 - Math.atan2(L[r * 6 + 5] - L[r * 6 + 2], L[r * 6 + 3] - L[r * 6]); while (an <= 1e-6) an += 2 * Math.PI; while (an > 2 * Math.PI + 1e-6) an -= 2 * Math.PI; if (an < best) { best = an; bi = r; } } i = bi; } continue; }
        const j = bp.findIndex((b) => b.i === i && b.k === 0); if (j < 0) { ok = false; break; } loop.push(o + 3); const d = bp[(j + 1) % bp.length]; if (d.k !== 1) { ok = false; break; }
        let p = bp[j].p; const pe = d.p <= p + 1e-9 ? d.p + P4 : d.p; for (let k = Math.ceil((p + 1e-9) / st); k * st < pe; k++) loop.push(-1 - (k % 4)); i = d.i;
      }
      if (ok && loop.length > 2) loops.push(loop);
    }
    if (!ok) { out.bad++; cell[c] = 0; for (const g of gc) { H[g] = Math.min(H[g], ny[g] && near[g] < 9 ? ny[g] - 0.12 : H[g]); } continue; }
    const px = (k: number) => k < 0 ? (k === -1 || k === -4 ? x0 : x1) : L[k], pz = (k: number) => k < 0 ? (k === -1 || k === -2 ? z0 : z1) : L[k + 2];
    const area = (l: number[]) => { let s = 0; for (let i = 0; i < l.length; i++) { const j = (i + 1) % l.length; s += px(l[i]) * pz(l[j]) - px(l[j]) * pz(l[i]); } return s / 2; };
    const outer = loops.filter((l) => area(l) > 1e-5), hole = loops.filter((l) => area(l) < -1e-5); if (!bp.length && hole.length && !outer.length) { outer.push([-1, -2, -3, -4]); for (const g of gc) cs[g] = 1; }
    const nv = new Map<number, number>(), vid = (k: number) => { if (k < 0) return -1 - gc[-1 - k]; const h = key(L[k], L[k + 2]); let i = nv.get(h); if (i === undefined) { i = out.v.length / 4; out.v.push(L[k], L[k + 1], L[k + 2], c); nv.set(h, i); } return i; };
    const inside = (l: number[], x: number, z: number) => { let r = false; for (let i = 0, j = l.length - 1; i < l.length; j = i++) { const zi = pz(l[i]), zj = pz(l[j]); if (zi > z !== zj > z && x < ((px(l[j]) - px(l[i])) * (z - zi)) / (zj - zi) + px(l[i])) r = !r; } return r; };
    for (const l of outer) { const all = l.slice(), hi: number[] = []; for (const h of hole) if (outer.length === 1 || inside(l, px(h[0]), pz(h[0]))) { hi.push(all.length); all.push(...h); } const fl: number[] = []; for (const k of all) fl.push(px(k), pz(k)); const tr = earcut(fl, hi.length ? hi : undefined); for (let i = 0; i < tr.length; i += 3) { const p = tr[i], r = tr[i + 1], u = tr[i + 2], cr = (fl[r * 2] - fl[p * 2]) * (fl[u * 2 + 1] - fl[p * 2 + 1]) - (fl[r * 2 + 1] - fl[p * 2 + 1]) * (fl[u * 2] - fl[p * 2]); if (Math.abs(cr) < 1e-7) continue; if (cr < 0) out.t.push(vid(all[p]), vid(all[r]), vid(all[u])); else out.t.push(vid(all[p]), vid(all[u]), vid(all[r])); } }
    // aláhajtás: a terep a burkolat alá nyúlik, így illesztési rés nem látszik
    for (let i = 0; i < m; i++) { const o = i * 6, dx = L[o + 3] - L[o], dz = L[o + 5] - L[o + 2], l = Math.hypot(dx, dz); if (l < 0.02) continue; const ix = (dz / l) * 0.14, iz = (-dx / l) * 0.14, p = vid(o), r = vid(o + 3), b = out.v.length / 4; out.v.push(L[o] + ix, L[o + 1] - 0.09, L[o + 2] + iz, c, L[o + 3] + ix, L[o + 4] - 0.09, L[o + 5] + iz, c); out.t.push(p, r, b, r, b + 1, b); }
  }
  // a vágatlan cellák besorolása: elárasztás a sarkok állapotával
  const st_: number[] = []; for (let g = 0; g < W * W; g++) if (cs[g] >= 0) st_.push(g);
  while (st_.length) { const g = st_.pop()!, i = g % W, j = (g / W) | 0; for (let dj = -1; dj <= 0; dj++) for (let di = -1; di <= 0; di++) { const x = i + di, z = j + dj; if (x < 0 || z < 0 || x >= n || z >= n || cell[z * n + x] === 2) continue; for (const h of [z * W + x, z * W + x + 1, (z + 1) * W + x, (z + 1) * W + x + 1]) if (cs[h] < 0) { cs[h] = cs[g]; st_.push(h); } } }
  for (let z = 0; z < n; z++) for (let x = 0; x < n; x++) if (cell[z * n + x] === 0) { const g = z * W + x; if (cs[g] === 0 && cs[g + 1] === 0 && cs[g + W] === 0 && cs[g + W + 1] === 0) cell[z * n + x] = 1; }
  return out;
}
