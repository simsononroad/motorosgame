// Egy 256 m-es terület teljes geometriája (munkásszálban fut).
import earcut from 'earcut';
import { C, PRIO, S, Phys, isDrive, type ChunkResult } from './types';
import { MB, CB } from './meshBuilder';
import { Terrain } from './terrain';
import { clamp, fbm, hash2, lerp, rng, smooth, vnoise } from './noise';
import { borderSurface, clipGround, emitSurface, GOFF, type SurfSampler } from './surface';
import type { RoadNet, WorldData } from './worldData';

export const PHYS_OF_SURF = [Phys.Asphalt, Phys.Concrete, Phys.Paver, Phys.Gravel, Phys.Rail, Phys.Water, Phys.Dirt];
interface Aux { cutStart: Uint32Array; cutItem: Uint32Array; railSkip: Map<number, [number, number][]>; segChunk?: any; fence: Map<number, number[]>; walk: Map<number, number[]>; fillet: Map<number, number[]>; point: Map<number, number[]>; wire: Map<number, number[]>; deco: Map<number, number[]> }
const auxOf = new WeakMap<WorldData, Aux>();
const ck = (w: WorldData, x: number, z: number) => Math.floor((z - w.meta.z0) / w.meta.chunk) * 4096 + Math.floor((x - w.meta.x0) / w.meta.chunk);

export function prepare(w: WorldData): Aux {
  let A = auxOf.get(w); if (A) return A;
  const N = w.net, r = w.roads?.a, cs = new Uint32Array(N.nc + 1); let item = new Uint32Array(0);
  if (r?.cc) { for (const c of r.cc) cs[c + 1]++; for (let i = 1; i <= N.nc; i++) cs[i] += cs[i - 1]; const p = cs.slice(); item = new Uint32Array(r.cc.length); r.cc.forEach((c: number, i: number) => { item[p[c]++] = i; }); }
  const push = (m: Map<number, number[]>, k: number, v: number) => { const a = m.get(k); if (a) a.push(v); else m.set(k, [v]); };
  A = { cutStart: cs, cutItem: item, railSkip: new Map(), fence: new Map(), walk: new Map(), fillet: new Map(), point: new Map(), wire: new Map(), deco: new Map() };
  if (r) {
    for (let j = 0; j < r.jt.length; j++) {
      let hw = 0; const rails: [number, number][] = [];
      for (let q = r.js[j]; q < r.js[j + 1]; q++) { const c = r.jc[q], i = N.cs[c] + r.jk[q], cl = N.attr[N.sa[i]].c; if (cl === C.rail || cl === C.light_rail) rails.push([c, N.s[i]]); else if (cl <= 14) hw = Math.max(hw, N.wl[i], N.wr[i]); }
      if (hw) for (const [c, s] of rails) { const a = A.railSkip.get(c) ?? []; a.push([s - hw * 1.25 - 0.4, s + hw * 1.25 + 0.4]); A.railSkip.set(c, a); }
    }
    if (r.fx) { let fx = 0, fz = 0; const X = new Float32Array(r.fx.length), Z = new Float32Array(r.fx.length), H = new Float32Array(r.fx.length); let fh = 0;
    for (let i = 0; i < X.length; i++) { fx += r.fx[i]; fz += r.fz[i]; fh += r.fh[i]; X[i] = fx * 0.01; Z[i] = fz * 0.01; H[i] = fh * 0.01; }
    (A as any).fX = X; (A as any).fZ = Z; (A as any).fH = H;
    for (let i = 0; i < r.ft.length; i++) push(A.fillet, ck(w, X[r.fs[i]], Z[r.fs[i]]), i);
    for (let i = 0; i < r.dk.length; i++) push(A.deco, ck(w, r.dv[i * 6], r.dv[i * 6 + 1]), i); }
  }
  if (w.ext) {
    const e = w.ext.a, D = w.extD;
    if (e.st) for (let i = 0; i < e.st.length; i++) { const m = (e.ss[i] + e.ss[i + 1]) >> 1; push(A.walk, ck(w, D.sx[m], D.sz[m]), i); }
    for (let i = 0; i < e.ft.length; i++) { const m = (e.fs[i] + e.fs[i + 1]) >> 1; push(A.fence, ck(w, (D.fx[m - 1] + D.fx[m]) / 2, (D.fz[m - 1] + D.fz[m]) / 2), i); } // a középső szakasz közepe: a határon elvágott darab csúcsa épp a határra esik
    for (let i = 0; i < e.pk.length; i++) push(A.point, ck(w, D.px[i], D.pz[i]), i);
    for (let i = 0; i < e.wa.length; i++) push(A.wire, ck(w, D.px[e.wa[i]], D.pz[e.wa[i]]), i);
  }
  auxOf.set(w, A); return A;
}

const WALLC: [number, number, number][] = [[232, 200, 134], [238, 222, 186], [240, 236, 226], [214, 208, 196], [228, 184, 142], [208, 160, 134], [204, 212, 180], [196, 206, 212], [222, 196, 156], [240, 214, 120], [236, 232, 214], [186, 176, 160], [226, 150, 96], [244, 240, 236], [216, 190, 128], [230, 206, 178]];
const CROPC: [number, number, number][] = [[214, 190, 122], [112, 142, 58], [138, 112, 84], [206, 188, 78], [168, 174, 96], [92, 128, 48], [190, 158, 104], [146, 162, 76]];
export const FENCE_H = [1.35, 1.5, 1.45, 1.7, 1.5, 1.7, 0.78, 3.7, 1.05, 0.85, 1.2];

export function buildChunk(w: WorldData, cx: number, cz: number, lod: number): ChunkResult {
  const t0 = performance.now(), SF = lod < 2 ? w.surf?.get(cx, cz) ?? null : null, A = prepare(w), M = w.meta, CH = M.chunk, ox = M.x0 + cx * CH, oz = M.z0 + cz * CH, N = w.net, key = cz * 4096 + cx;
  const T = new Terrain(w, ox - 6, oz - 6, ox + CH + 6, oz + CH + 6);
  const step = lod === 0 ? 4 : lod === 1 ? 8 : 16, n = CH / step, W = n + 3, col = new CB(), solid = new CB(); let minY = 1e9, maxY = -1e9;
  // ---------------------------------------------------------------- terep
  const H = new Float32Array(W * W), E = new Float32Array(W * W), EC = new Int8Array(W * W), CN = new Uint8Array(W * W);
  for (let j = 0; j < W; j++) for (let i = 0; i < W; i++) { const k = j * W + i, gx = ox + (i - 1) * step, gz = oz + (j - 1) * step; H[k] = T.height(gx, gz); E[k] = T.edge; EC[k] = T.ecls; if (lod === 2 && T.edge > 7 && w.landuse(gx, gz) === 2) { H[k] += 6 + 5 * hash2(gx, gz, 77); CN[k] = 1; } if (H[k] < minY) minY = H[k]; if (H[k] > maxY) maxY = H[k]; }
  let clip: ReturnType<typeof clipGround> | null = null;
  if (SF) { const HH = new Float32Array((n + 1) * (n + 1)); for (let j = 0; j <= n; j++) for (let i = 0; i <= n; i++) HH[j * (n + 1) + i] = H[(j + 1) * W + i + 1]; clip = clipGround(SF, n, step, HH); for (let j = 0; j <= n; j++) for (let i = 0; i <= n; i++) H[(j + 1) * W + i + 1] = HH[j * (n + 1) + i]; }
  const XV = clip ? clip.v.length / 4 : 0, V = (n + 1) * (n + 1), sk = (n + 1) * 4 + XV, gpos = new Float32Array((V + sk) * 3), gnor = new Int8Array((V + sk) * 4), w1 = new Uint8Array((V + sk) * 4), w2 = new Uint8Array((V + sk) * 4), tin = new Uint8Array((V + sk) * 4);
  const wt = new Float32Array(8);
  for (let j = 0; j <= n; j++) for (let i = 0; i <= n; i++) {
    const v = j * (n + 1) + i, k = (j + 1) * W + i + 1, x = ox + i * step, z = oz + j * step;
    gpos[v * 3] = i * step + GOFF; gpos[v * 3 + 1] = H[k]; gpos[v * 3 + 2] = j * step + GOFF;
    let nx = H[k - 1] - H[k + 1], nz = H[k - W] - H[k + W]; const ny = 2 * step, l = Math.hypot(nx, ny, nz); nx /= l; nz /= l;
    gnor[v * 4] = nx * 127; gnor[v * 4 + 1] = (ny / l) * 127; gnor[v * 4 + 2] = nz * 127;
    // anyagsúlyok a területhasználatból (elmosott mintavétel)
    wt.fill(0); let tr = 0, tg = 0, tb = 0;
    const jx = (hash2(x, z, 1) - 0.5) * 5, jz = (hash2(x, z, 2) - 0.5) * 5, e = E[k], ec = EC[k];
    for (let q = 0; q < 4; q++) {
      let lu = w.landuse(x + jx + (q & 1 ? 3 : -3), z + jz + (q & 2 ? 3 : -3)); if (lu >= 16 && e < 7) lu = 1; let r = 255, g = 255, b = 255;
      if (lu >= 16) { const c = lu - 16, cc = CROPC[c]; wt[c === 0 || c === 3 || c === 6 ? 5 : c === 2 ? 3 : 4]++; const lm = c === 0 || c === 3 || c === 6 ? 0.92 : 1.05; r = clamp(cc[0] * 1.15 * lm, 0, 255); g = clamp(cc[1] * 1.2 * lm, 0, 255); b = clamp(cc[2] * 1.35 * lm, 0, 255); if (c === 2) { r = 220; g = 212; b = 205; } }
      else if (lu === 0 || lu === 3 || lu === 10 || lu === 8) { const d = vnoise(x * 0.03, z * 0.03, 5), dry = smooth(0.35, 0.85, vnoise(x * 0.06, z * 0.06, 6)) * 0.62; wt[0] += 1 - dry; wt[1] += dry; r = 226 + 24 * d; g = 232; b = 212; if (lu === 3) { const p = hash2(Math.floor((x + jx) / 17), Math.floor((z + jz) / 17), 9), v = vnoise(x * 0.16, z * 0.16, 12); if (p < 0.16 && v > 0.35) { wt[0] -= 0.8 * (1 - dry); wt[1] -= 0.8 * dry; wt[3] += 0.8; r = 205; g = 196; b = 186; } else { const y = 0.8 + 0.28 * p; r *= y * (0.94 + 0.16 * v); g *= y; b *= y * 0.94; if (p > 0.72) { wt[0] -= 0.5 * (1 - dry); wt[1] += 0.5 * (1 - dry); } } } if (lu === 8) { r = 205; g = 250; b = 190; } }
      else if (lu === 1 || lu === 9 || lu === 11) { wt[1]++; } else if (lu === 2) { wt[2]++; } else if (lu === 4) { wt[6]++; r = g = b = 235; } else if (lu === 5) { wt[3] += 0.55; wt[1] += 0.45; } else if (lu === 6) { wt[3]++; r = 150; g = 160; b = 140; } else if (lu === 7) { wt[0] += 0.6; wt[3] += 0.4; }
      tr += r; tg += g; tb += b;
    }
    let sum = 4;
    if (e < 6 && ec >= 0) { // útszegély: fűpadka
      const f = 1 - smooth(1.5, 6, e), dirt = isDrive(ec) && ec !== C.track ? 0.34 : ec === C.stream ? 0.4 : ec >= 15 && ec <= 16 ? 0.7 : 0.1; for (let q = 0; q < 8; q++) wt[q] *= 1 - f; wt[0] += 4 * f * (1 - dirt) * 0.6; wt[1] += 4 * f * (1 - dirt) * 0.4; wt[6] += 4 * f * dirt * 0.45; wt[3] += 4 * f * dirt * 0.4; wt[1] += 4 * f * dirt * 0.15; tr = lerp(tr, 4 * 240, f); tg = lerp(tg, 4 * 244, f); tb = lerp(tb, 4 * 230, f);
    }
    if (CN[k]) { wt.fill(0); wt[1] = 4; const v = 0.75 + 0.5 * hash2(x, z, 78); tr = 4 * 96 * v; tg = 4 * 124 * v; tb = 4 * 76 * v; }
    const slope = CN[k] ? 0 : 1 - ny / l; if (slope > 0.12) { const f = smooth(0.12, 0.3, slope) * 0.6; for (let q = 0; q < 8; q++) wt[q] *= 1 - f; wt[3] += 4 * f; }
    sum = 0; for (let q = 0; q < 8; q++) sum += wt[q];
    for (let q = 0; q < 4; q++) { w1[v * 4 + q] = (wt[q] / sum) * 255; w2[v * 4 + q] = (wt[q + 4] / sum) * 255; }
    const mac = 0.8 + 0.4 * fbm(x * 0.011, z * 0.011, 3, 11);
    tin[v * 4] = clamp((tr / 4) * mac, 0, 255); tin[v * 4 + 1] = clamp((tg / 4) * mac, 0, 255); tin[v * 4 + 2] = clamp((tb / 4) * mac, 0, 255); tin[v * 4 + 3] = 255;
  }
  const gi: number[] = [];
  for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) { if (clip && clip.cell[j * n + i]) continue; const a = j * (n + 1) + i, b = a + 1, c = a + n + 1, d = c + 1; if ((i + j) & 1) gi.push(a, c, b, b, c, d); else gi.push(a, c, d, a, d, b); }
  if (clip) { // vágott cellák: az új csúcsok anyaga a cella sarkaiból
    for (let e = 0; e < XV; e++) { const x = clip.v[e * 4], y = clip.v[e * 4 + 1], z = clip.v[e * 4 + 2], c = clip.v[e * 4 + 3], i = c % n, j = (c / n) | 0, g = j * (n + 1) + i, u = clamp((x - GOFF) / step - i, 0, 1), q = clamp((z - GOFF) / step - j, 0, 1), v = V + e; gpos[v * 3] = x; gpos[v * 3 + 1] = y; gpos[v * 3 + 2] = z; for (const A4 of [gnor, w1, w2, tin]) for (let k = 0; k < 4; k++) A4[v * 4 + k] = lerp(lerp(A4[g * 4 + k], A4[g * 4 + 4 + k], u), lerp(A4[(g + n + 1) * 4 + k], A4[(g + n + 2) * 4 + k], u), q); }
    for (const t of clip.t) gi.push(t < 0 ? -1 - t : V + t);
  }
  const gcolN = gi.length, clipA = gi.length - (clip ? clip.t.length : 0); // eddig valódi felszín
  let sv = V + XV; const skirt = (f: (i: number) => number) => { const s0 = sv; for (let i = 0; i <= n; i++) { const v = f(i); gpos[sv * 3] = gpos[v * 3]; gpos[sv * 3 + 1] = gpos[v * 3 + 1] - (lod === 0 ? 1.5 : lod === 1 ? 3 : 7); gpos[sv * 3 + 2] = gpos[v * 3 + 2]; for (let q = 0; q < 4; q++) { gnor[sv * 4 + q] = gnor[v * 4 + q]; w1[sv * 4 + q] = w1[v * 4 + q]; w2[sv * 4 + q] = w2[v * 4 + q]; tin[sv * 4 + q] = tin[v * 4 + q]; } sv++; } for (let i = 0; i < n; i++) { const a = f(i), b = f(i + 1), c = s0 + i, d = c + 1; gi.push(a, b, c, b, d, c, a, c, b, b, c, d); } };
  skirt((i) => i); skirt((i) => n * (n + 1) + i); skirt((i) => i * (n + 1)); skirt((i) => i * (n + 1) + n);
  const ground = { pos: gpos, nor: gnor, idx: new Uint32Array(gi), w1, w2, tint: tin };
  // ---------------------------------------------------------------- utak
  const R = new MB(lod === 0 ? 16384 : 4096), B = new MB(lod === 0 ? 32768 : 8192), K = new MB(4096), LF = new MB(2048), WT = new MB(256); // K = rácsok (átlátszó), LF = sövény (levéltextúra)
  const lift = lod === 2 ? 0.5 : SF || lod === 0 ? 0 : 0.12; let smp: SurfSampler | null = null;
  if (SF) { smp = emitSurface(SF, R, lod === 0 ? col : null, ox, oz, S.s_slab, S.s_asphalt); if (lod === 0) borderSurface(w.surf!, cx, cz, CH, smp, col); for (let i = 1; i < R.n * 3; i += 3) { if (R.pos[i] < minY) minY = R.pos[i]; if (R.pos[i] > maxY) maxY = R.pos[i]; } }
  /** talajmagasság tárgyakhoz: burkolaton a burkolaté */
  const GY = (x: number, z: number) => smp?.at(x - ox, z - oz) ?? T.height(x, z);
  const segs: number[] = []; for (const i of N.query(ox - 40, oz - 40, ox + CH + 40, oz + CH + 40)) { const mx = (N.x[i] + N.x[i + 1]) / 2, mz = (N.z[i] + N.z[i + 1]) / 2; if (mx >= ox && mx < ox + CH && mz >= oz && mz < oz + CH) segs.push(i); }
  segs.sort((a, b) => a - b);
  const mit = (i: number, o: Float64Array) => { // csúcs jobbra mutató vektora (gérvágás)
    const c = N.chain[i]; let ax = 0, az = 0, bx = 0, bz = 0, q = 0;
    if (i > N.cs[c]) { ax = N.x[i] - N.x[i - 1]; az = N.z[i] - N.z[i - 1]; const l = Math.hypot(ax, az) || 1; ax /= l; az /= l; q |= 1; }
    if (i < N.cs[c + 1] - 1) { bx = N.x[i + 1] - N.x[i]; bz = N.z[i + 1] - N.z[i]; const l = Math.hypot(bx, bz) || 1; bx /= l; bz /= l; q |= 2; }
    if (q === 1) { bx = ax; bz = az; } else if (q === 2) { ax = bx; az = bz; }
    let tx = ax + bx, tz = az + bz; const l = Math.hypot(tx, tz) || 1; tx /= l; tz /= l; const k = 1 / clamp(tx * bx + tz * bz, 0.62, 1);
    o[0] = -tz * k; o[1] = tx * k;
  };
  /** fut-e másik, azonos szintű járható út a pont fölött (csatlakozó sáv) */
  const joins = (x: number, z: number, y: number, me: number) => { for (const i of N.query(x - 14, z - 14, x + 14, z + 14)) { const A2 = N.attr[N.sa[i]]; if (A2.tu || (A2.c > 9 && A2.c !== 13 && A2.c !== 14) || N.chain[i] === me) continue; const dx = N.x[i + 1] - N.x[i], dz = N.z[i + 1] - N.z[i], l2 = dx * dx + dz * dz || 1, t = Math.max(0, Math.min(1, ((x - N.x[i]) * dx + (z - N.z[i]) * dz) / l2)), ex = x - N.x[i] - dx * t, ez = z - N.z[i] - dz * t, sd = -ex * dz + ez * dx, w = sd > 0 ? N.wr[i] : N.wl[i]; if (Math.hypot(ex, ez) < w + 0.5 && Math.abs(N.h[i] + (N.h[i + 1] - N.h[i]) * t - y) < 1.3) return true; } return false; };
  /** fedi-e a pontot a vágott talaj valamelyik háromszöge */
  const onClip = (x: number, z: number) => { for (let q = clipA; q < gcolN; q += 3) { const A = gi[q] * 3, B2 = gi[q + 1] * 3, C2 = gi[q + 2] * 3, ax = gpos[A], az = gpos[A + 2], bx = gpos[B2], bz = gpos[B2 + 2], cx2 = gpos[C2], cz2 = gpos[C2 + 2], d = (a0: number, a1: number, b0: number, b1: number) => (b0 - a0) * (z - a1) - (b1 - a1) * (x - a0), u = d(ax, az, bx, bz), v = d(bx, bz, cx2, cz2), w3 = d(cx2, cz2, ax, az); if ((u >= -1e-4 && v >= -1e-4 && w3 >= -1e-4) || (u <= 1e-4 && v <= 1e-4 && w3 <= 1e-4)) return true; } return false; };
  /** hézag a burkolatban: sem az útfelület, sem a talaj nem fedi le az út egy részét */
  const holey = (i: number) => { const x0 = N.x[i], z0 = N.z[i], dx = N.x[i + 1] - x0, dz = N.z[i + 1] - z0, l = Math.hypot(dx, dz); if (l < 0.05 || !smp) return false; const m = Math.max(2, Math.ceil(l / 1.2)); for (let q = 0; q <= m; q++) for (const o of [-0.8, -0.35, 0, 0.35, 0.8]) { const h = o * (o < 0 ? N.wl[i] : N.wr[i]), x = x0 + (dx * q) / m - (dz / l) * h - ox, z = z0 + (dz * q) / m + (dx / l) * h - oz; if (x < 0.03 || z < 0.03 || x > CH - 0.03 || z > CH - 0.03 || smp.at(x, z) !== null) continue; const c = Math.floor((z - GOFF) / step) * n + Math.floor((x - GOFF) / step); if (clip && !clip.cell[c]) continue; if (!onClip(x, z)) return true; } return false; };
  const ma = new Float64Array(2), mb = new Float64Array(2);
  for (const i of segs) {
    const a = N.attr[N.sa[i]], c = a.c, ch = N.chain[i]; if (a.tu && c !== C.stream) continue; const patch = !!SF && c <= 14 && a.ly <= 0; if (patch && !holey(i)) continue;
    if (lod === 2 && (c > 6 && c < 13 || c === C.stream) || lod === 1 && (c === C.path || c === C.footway)) continue;
    mit(i, ma); mit(i + 1, mb); const x0 = N.x[i] - ox, z0 = N.z[i] - oz, x1 = N.x[i + 1] - ox, z1 = N.z[i + 1] - oz, s0 = N.s[i], s1 = N.s[i + 1], L = s1 - s0; if (L < 0.01) continue;
    const y0 = N.h[i], y1 = N.h[i + 1]; if (y0 < minY) minY = y0; if (y0 > maxY) maxY = y0;
    const wl0 = N.wl[i], wr0 = N.wr[i], wl1 = N.wl[i + 1], wr1 = N.wr[i + 1];
    if (c === C.stream) { if (a.tu) continue; WT.quad(x0 - ma[0] * 1.5, y0 - 0.72, z0 - ma[1] * 1.5, x0 + ma[0] * 1.5, y0 - 0.72, z0 + ma[1] * 1.5, x1 + mb[0] * 1.5, y1 - 0.72, z1 + mb[1] * 1.5, x1 - mb[0] * 1.5, y1 - 0.72, z1 - mb[1] * 1.5, 0, 1, 0, 0, s0, 3, s0, 3, s1, 0, s1); continue; }
    const yo = (SF ? 0 : PRIO[c] * 0.0028) + lift - (patch ? 0.03 : 0), rail = c === C.rail || c === C.light_rail;
    if (rail) {
      const skip = A.railSkip.get(ch), sm = (s0 + s1) / 2;
      const pieces: [number, number, boolean][] = []; // [t0,t1,átjáró]
      let cur = s0; for (const [p, q] of (skip ?? []).slice().sort((u, v) => u[0] - v[0])) { if (q <= cur || p >= s1) continue; if (p > cur) pieces.push([cur, p, false]); pieces.push([Math.max(cur, p), Math.min(s1, q), true]); cur = Math.min(s1, q); } if (cur < s1) pieces.push([cur, s1, false]); void sm;
      for (const [p, q, cross] of pieces) {
        const ta = (p - s0) / L, tb = (q - s0) / L, P = (t: number, u: number, dy: number) => [lerp(x0, x1, t) + lerp(ma[0], mb[0], t) * u, lerp(y0, y1, t) + dy + lift, lerp(z0, z1, t) + lerp(ma[1], mb[1], t) * u];
        if (!cross) { R.mat(S.s_ballast, 9).tint(255, 255, 255); const pr: [number, number][] = [[-2.75, -0.62], [-1.75, -0.02], [1.75, -0.02], [2.75, -0.62]]; for (let g = 0; g < 3; g++) { const a0 = P(ta, pr[g][0], pr[g][1]), b0 = P(ta, pr[g + 1][0], pr[g + 1][1]), b1 = P(tb, pr[g + 1][0], pr[g + 1][1]), a1 = P(tb, pr[g][0], pr[g][1]); const nx = g === 0 ? -ma[0] * 0.5 : g === 2 ? ma[0] * 0.5 : 0, nz = g === 0 ? -ma[1] * 0.5 : g === 2 ? ma[1] * 0.5 : 0; R.quad(a0[0], a0[1], a0[2], b0[0], b0[1], b0[2], b1[0], b1[1], b1[2], a1[0], a1[1], a1[2], nx, g === 1 ? 1 : 0.86, nz, pr[g][0], p, pr[g + 1][0], p, pr[g + 1][0], q, pr[g][0], q); if (lod === 0) col.quad(a0[0], a0[1], a0[2], b0[0], b0[1], b0[2], b1[0], b1[1], b1[2], a1[0], a1[1], a1[2], Phys.Gravel); } }
        if (lod < 2) for (const rx of [-0.755, 0.755]) { // sínszálak
          B.mat(S.s_rust).tint(200, 200, 205); const top = cross ? 0.035 : 0.17, w2_ = 0.036; const a0 = P(ta, rx - w2_, top), b0 = P(ta, rx + w2_, top), b1 = P(tb, rx + w2_, top), a1 = P(tb, rx - w2_, top);
          B.quad(a0[0], a0[1], a0[2], b0[0], b0[1], b0[2], b1[0], b1[1], b1[2], a1[0], a1[1], a1[2], 0, 1, 0, 0, p * 0.2, 0.05, p * 0.2, 0.05, q * 0.2, 0, q * 0.2);
          if (!cross) for (const sd of [-1, 1]) { const u = rx + sd * w2_, t0_ = P(ta, u, top), t1_ = P(tb, u, top), g0 = P(ta, u, 0), g1 = P(tb, u, 0); B.tint(120, 96, 80); B.quad(g0[0], g0[1], g0[2], g1[0], g1[1], g1[2], t1_[0], t1_[1], t1_[2], t0_[0], t0_[1], t0_[2], ma[0] * sd, 0, ma[1] * sd, p * 0.3, 0, q * 0.3, 0.1); }
          if (lod === 0 && !cross) col.quad(a0[0] - 0.05, a0[1], a0[2], b0[0] + 0.05, b0[1], b0[2], b1[0], b1[1], b1[2], a1[0], a1[1], a1[2], Phys.Metal);
        }
      }
      continue;
    }
    // burkolat rétege, burkolati jel típusa
    const big = c <= 1, wd = wl0 + wr0; let layer: number, mark = 0;
    if (a.s === 1) layer = S.s_concrete; else if (a.s === 2) layer = S.s_paver; else if (a.s === 3) layer = S.s_gravel; else if (a.s === 6) layer = S.s_track; else layer = S.s_asphalt;
    if (a.lm && a.s < 2) { if (big) mark = 2; else if (c === C.ramp) mark = 3; else if (c <= 4 && wd >= 5.4) mark = a.ow ? (a.lanes > 1 ? 5 : 0) : a.sp >= 70 ? 1 : 4; else if (c === C.unclassified && a.sp >= 70 && wd > 5.4) mark = 4; else if (c === C.link) mark = 3; }
    if (a.rb) mark = 0;
    const wear = c <= 1 ? 40 : c <= 4 ? 110 : c <= 8 ? 170 : 90;
    R.e0 = clamp(Math.round(((wl0 + wl1) / 2) * 10), 0, 255); R.e1 = clamp(Math.round(((wr0 + wr1) / 2) * 10), 0, 255); R.e2 = wear; R.e3 = Math.floor(hash2(ch, 3) * 255); R.tint(255, 255, 255);
    // vágási határok
    const cutsB: number[] = [s0, s1], cl: number[] = [];
    if (mark && lod < 2 && w.roads?.a.ca) for (let q = A.cutStart[ch]; q < A.cutStart[ch + 1]; q++) { const k = A.cutItem[q], p0 = w.roads!.a.ca[k], p1 = w.roads!.a.cb[k]; if (p1 <= s0 || p0 >= s1) continue; cl.push(k); if (p0 > s0) cutsB.push(p0); if (p1 < s1) cutsB.push(p1); }
    cutsB.sort((p, q) => p - q);
    const br = a.br && a.ly > 0, urbanK = !big && c !== C.ramp, sh = big || c === C.ramp || c === C.link ? 0.9 : c <= 5 ? 0.5 : 0.35, shd = br ? 0 : 0.17, phys = PHYS_OF_SURF[a.s] ?? Phys.Asphalt; void urbanK;
    for (let q = 0; q + 1 < cutsB.length; q++) {
      const p = cutsB[q], r = cutsB[q + 1]; if (r - p < 0.02) continue; const mid = (p + r) / 2; let mask = 0; for (const k of cl) if (w.roads!.a.ca[k] <= mid && w.roads!.a.cb[k] >= mid) mask |= w.roads!.a.cm[k];
      const ta = (p - s0) / L, tb = (r - s0) / L; R.mat(layer, mark, a.lanes, mask);
      const ex = (t: number, u: number, dy: number, uu: number, s: number) => R.v(lerp(x0, x1, t) + lerp(ma[0], mb[0], t) * u, lerp(y0, y1, t) + yo + dy, lerp(z0, z1, t) + lerp(ma[1], mb[1], t) * u, 0, 1, 0, uu, s);
      const la = lerp(wl0, wl1, ta), lb = lerp(wl0, wl1, tb), ra = lerp(wr0, wr1, ta), rb = lerp(wr0, wr1, tb);
      const a0 = ex(ta, -la, 0, -la, p), b0 = ex(ta, ra, 0, ra, p), a1 = ex(tb, -lb, 0, -lb, r), b1 = ex(tb, rb, 0, rb, r); R.t(a0, b0, b1); R.t(a0, b1, a1);
      if (lod < 2 && !br && c !== C.path) { // padka
        R.mat(a.s === 6 || a.s === 3 ? layer : S.s_gravel, 10); const c0 = ex(ta, -la - sh, -shd - yo, -la - sh, p), c1 = ex(tb, -lb - sh, -shd - yo, -lb - sh, r), d0 = ex(ta, ra + sh, -shd - yo, ra + sh, p), d1 = ex(tb, rb + sh, -shd - yo, rb + sh, r), i0 = ex(ta, -la, 0, -la, p), i1 = ex(tb, -lb, 0, -lb, r), j0 = ex(ta, ra, 0, ra, p), j1 = ex(tb, rb, 0, rb, r);
        R.t(c0, i0, i1); R.t(c0, i1, c1); R.t(j0, d0, d1); R.t(j0, d1, j1); // szoknya: a szomszédos, mélyebben futó talajnál se lebegjen az út
        R.mat(S.s_concrete, 0); const sk = 1.1, k0 = ex(ta, -la - sh, -sk, -la - sh - sk, p), k1 = ex(tb, -lb - sh, -sk, -lb - sh - sk, r), l0 = ex(ta, ra + sh, -sk, ra + sh + sk, p), l1 = ex(tb, rb + sh, -sk, rb + sh + sk, r); R.t(k0, c0, c1); R.t(k0, c1, k1); R.t(d0, l0, l1); R.t(d0, l1, d1);
      }
    }
    if (lod === 0) {
      const g = (t: number, u: number, dy: number) => [lerp(x0, x1, t) + lerp(ma[0], mb[0], t) * u, lerp(y0, y1, t) + yo + dy, lerp(z0, z1, t) + lerp(ma[1], mb[1], t) * u], a0 = g(0, -wl0, 0), b0 = g(0, wr0, 0), b1 = g(1, wr1, 0), a1 = g(1, -wl1, 0);
      col.quad(a0[0], a0[1], a0[2], b0[0], b0[1], b0[2], b1[0], b1[1], b1[2], a1[0], a1[1], a1[2], phys);
      if (!br) { const e0 = g(0, -wl0 - sh, -shd), e1 = g(1, -wl1 - sh, -shd), f0 = g(0, wr0 + sh, -shd), f1 = g(1, wr1 + sh, -shd); col.quad(e0[0], e0[1], e0[2], a0[0], a0[1], a0[2], a1[0], a1[1], a1[2], e1[0], e1[1], e1[2], Phys.Gravel); col.quad(b0[0], b0[1], b0[2], f0[0], f0[1], f0[2], f1[0], f1[1], f1[2], b1[0], b1[1], b1[2], Phys.Gravel); }
    }
    if (br) { // híd: pályalemez, szegély, korlát, pillér
      const foot = c >= 10 && c <= 12, D = foot ? 0.45 : 1.15, ov = foot ? 0.15 : 0.55, kb = foot ? 0.05 : 0.22; B.mat(S.s_concwall).tint(foot ? 170 : 215, foot ? 175 : 213, foot ? 180 : 208);
      const g = (t: number, u: number, dy: number) => [lerp(x0, x1, t) + lerp(ma[0], mb[0], t) * u, lerp(y0, y1, t) + dy, lerp(z0, z1, t) + lerp(ma[1], mb[1], t) * u];
      const f = (p: number[], q: number[], r_: number[], s: number[], nx: number, ny: number, nz: number, h: number) => B.quad(p[0], p[1], p[2], q[0], q[1], q[2], r_[0], r_[1], r_[2], s[0], s[1], s[2], nx, ny, nz, s0, 0, s1, 0, s1, h, s0, h);
      for (const sd of [-1, 1]) {
        // a csatlakozó sávoknál (ráhajtó, elágazás), gyaloghídnál az úttesten megszakad a szegély és a korlát, különben keresztben állna az úton
        const W0 = sd < 0 ? wl0 : wr0, W1 = sd < 0 ? wl1 : wr1, rx = ma[0] * sd, rz = ma[1] * sd, nq = Math.max(1, Math.ceil(foot ? L : L / 2)), open = (t: number) => { const p = g(t, sd * (lerp(W0, W1, t) + ov * 0.5), 0); return joins(p[0] + ox, p[2] + oz, p[1], ch); }, runs: [number, number][] = []; for (let k = 0; k < nq; k++) { if (open((k + 0.5) / nq)) continue; const R = runs[runs.length - 1]; if (R && Math.abs(R[1] - k / nq) < 1e-6) R[1] = (k + 1) / nq; else runs.push([k / nq, (k + 1) / nq]); }
        for (const [ta, tb] of runs) {
          const w0 = lerp(W0, W1, ta), w1_ = lerp(W0, W1, tb), u0 = sd * (w0 + ov), u1 = sd * (w1_ + ov);
          f(g(ta, u0, -D), g(tb, u1, -D), g(tb, u1, kb), g(ta, u0, kb), rx, 0, rz, D + kb); f(g(ta, sd * w0, kb), g(tb, sd * w1_, kb), g(tb, u1, kb), g(ta, u0, kb), 0, 1, 0, ov); f(g(ta, sd * w0, 0), g(tb, sd * w1_, 0), g(tb, sd * w1_, kb), g(ta, sd * w0, kb), -rx, 0, -rz, kb);
          const e0 = g(ta, sd * (w0 + ov * 0.6), kb), e1 = g(tb, sd * (w1_ + ov * 0.6), kb), hh = 1.05; K.mat(4).tint(150, 155, 160); if (lod < 2) K.quad(e0[0], e0[1], e0[2], e1[0], e1[1], e1[2], e1[0], e1[1] + hh, e1[2], e0[0], e0[1] + hh, e0[2], -rx, 0, -rz, lerp(s0, s1, ta) / 1.5, 0, lerp(s0, s1, tb) / 1.5, 1); B.mat(S.s_concwall).tint(foot ? 170 : 215, foot ? 175 : 213, foot ? 180 : 208);
          solid.wall(e0[0], e0[2], e1[0], e1[2], e0[1] - 1.5, e1[1] - 1.5, e1[1] + hh, e0[1] + hh, 2);
        }
      }
      f(g(0, -wl0 - ov, -D), g(0, wr0 + ov, -D), g(1, wr1 + ov, -D), g(1, -wl1 - ov, -D), 0, -1, 0, 4);
      if (!foot) for (let s = Math.ceil(s0 / 17) * 17; s < s1; s += 17) { const t = (s - s0) / L, p = g(t, (wr0 - wl0) / 2, -D), gy = T.height(p[0] + ox, p[2] + oz), hw = (wl0 + wr0) / 2; if (p[1] - gy > 3.2 && T.edge > 1.4) { const dx = mb[1], dz = -mb[0]; for (const u of wd > 9 ? [-0.55, 0.55] : [0]) { const q = g(t, (wr0 - wl0) / 2 + u * hw, -D); B.box(q[0], gy - 0.6, q[2], 0.55, q[1], 0.55, dx, dz, 1); solid.wall(q[0] - 0.55, q[2], q[0] + 0.55, q[2], gy - 1, gy - 1, q[1], q[1], 2); solid.wall(q[0], q[2] - 0.55, q[0], q[2] + 0.55, gy - 1, gy - 1, q[1], q[1], 2); } B.box(p[0], p[1] - 0.8, p[2], hw * 0.8, p[1], 0.7, mb[0], mb[1], 1, true); } }
    }
  }
  // lekerekítések, burkolati jelek
  if (w.roads?.a.ft && lod < 2) {
    const r = w.roads.a, X = (A as any).fX, Z = (A as any).fZ, HH = (A as any).fH;
    for (const f of A.fillet.get(key) ?? []) {
      const a = r.fs[f], m = r.fs[f + 1] - a, fl: number[] = []; for (let i = 0; i < m; i++) fl.push(X[a + i], Z[a + i]); const tr = earcut(fl); if (!tr.length) continue;
      const s = r.ft[f]; R.mat(s === 1 ? S.s_concrete : s === 2 ? S.s_paver : s === 3 ? S.s_gravel : s === 6 ? S.s_track : S.s_asphalt).tint(255, 255, 255); R.e2 = 130; R.e3 = 80; const b = R.n;
      for (let i = 0; i < m; i++) R.v(fl[i * 2] - ox, HH[a + i] + 0.006 + lift, fl[i * 2 + 1] - oz, 0, 1, 0, fl[i * 2], fl[i * 2 + 1]);
      for (let i = 0; i < tr.length; i += 3) { const p = tr[i], q = tr[i + 1], u = tr[i + 2], cr = (fl[q * 2] - fl[p * 2]) * (fl[u * 2 + 1] - fl[p * 2 + 1]) - (fl[q * 2 + 1] - fl[p * 2 + 1]) * (fl[u * 2] - fl[p * 2]); if (cr < 0) R.t(b + p, b + q, b + u); else R.t(b + p, b + u, b + q); if (lod === 0) col.tri(fl[p * 2] - ox, HH[a + p] + 0.006, fl[p * 2 + 1] - oz, fl[q * 2] - ox, HH[a + q] + 0.006, fl[q * 2 + 1] - oz, fl[u * 2] - ox, HH[a + u] + 0.006, fl[u * 2 + 1] - oz, PHYS_OF_SURF[s] ?? 0); }
    }
    if (lod === 0) for (const d of A.deco.get(key) ?? []) { // 1 zebra, 2 stopvonal, 3 elsőbbségadás-vonal
      const k = r.dk[d], [x, z, h, yw, wl, wr] = r.dv.subarray(d * 6, d * 6 + 6), ux = Math.sin(yw), uz = Math.cos(yw), rx = -uz, rz = ux, p = (u: number, v: number) => [x + rx * u + ux * v - ox, h + 0.034, z + rz * u + uz * v - oz], q0 = k === 1 ? -wl : 0.25, q1 = wr - 0.15, l0 = k === 1 ? -2 : -0.45, l1 = k === 1 ? 2 : 0;
      R.mat(S.s_asphalt, 20 + k).tint(255, 255, 255); R.e2 = 100; const a0 = p(q0, l0), b0 = p(q1, l0), b1 = p(q1, l1), a1 = p(q0, l1); R.quad(a0[0], a0[1], a0[2], b0[0], b0[1], b0[2], b1[0], b1[1], b1[2], a1[0], a1[1], a1[2], 0, 1, 0, q0, l0, q1, l0, q1, l1, q0, l1);
    }
  }
  // járdák, kapubeállók
  if (w.ext?.a.st && lod < 2) {
    const e = w.ext.a, D = w.extD;
    for (const s of A.walk.get(key) ?? []) {
      const a = e.ss[s], b = e.ss[s + 1], hw = e.sw[s] / 40, st = e.st[s], kerb = e.sk[s]; if (lod === 1 && st >= 2) continue;
      // pontsűrítés a terep követéséhez
      const P: number[][] = []; for (let i = a; i < b; i++) { if (i > a) { const L = Math.hypot(D.sx[i] - D.sx[i - 1], D.sz[i] - D.sz[i - 1]), m = st >= 2 ? Math.ceil(L / 2) : 1; for (let q = 1; q <= m; q++) P.push([lerp(D.sx[i - 1], D.sx[i], q / m), lerp(D.sz[i - 1], D.sz[i], q / m), lerp(D.sh[i - 1], D.sh[i], q / m)]); } else P.push([D.sx[i], D.sz[i], D.sh[i]]); }
      R.mat(st === 0 ? (hash2(s, 1) < 0.3 ? S.s_paver : S.s_asphalt) : st === 1 ? S.s_slab : st === 2 ? S.s_paver : S.s_slab, kerb ? 11 : 0).tint(255, 255, 255); R.e2 = 60; R.e3 = 60; if (st >= 2) { const v = 225 + 30 * hash2(s, 4); R.tint(v, v, v); }
      let acc = 0, pv: number[] | null = null;
      for (let i = 0; i < P.length; i++) {
        const o = P[Math.max(0, i - 1)], q = P[Math.min(P.length - 1, i + 1)]; let tx = q[0] - o[0], tz = q[1] - o[1]; const l = Math.hypot(tx, tz) || 1; tx /= l; tz /= l; if (i) acc += Math.hypot(P[i][0] - P[i - 1][0], P[i][1] - P[i - 1][1]);
        const y = st >= 2 ? (i === 0 ? P[i][2] - 0.012 : Math.max(T.height(P[i][0], P[i][1]) + 0.05, i === 1 ? P[i][2] - 0.1 : -1e9)) : P[i][2] + (kerb ? 0.115 : 0.02), X = P[i][0] - ox, Z = P[i][1] - oz, dr = st >= 2 ? 0.2 : 0.3, sl = st >= 2 ? 0.08 : 0.03;
        const cur = [R.v(X + tz * (hw + sl), y - dr, Z - tx * (hw + sl), tz, 0.2, -tx, -hw - 0.3, acc), R.v(X + tz * hw, y, Z - tx * hw, 0, 1, 0, -hw, acc), R.v(X - tz * hw, y, Z + tx * hw, 0, 1, 0, hw, acc), R.v(X - tz * (hw + sl), y - dr, Z + tx * (hw + sl), -tz, 0.2, tx, hw + 0.3, acc)];
        if (pv) { for (let g = 0; g < 3; g++) { R.t(pv[g], pv[g + 1], cur[g + 1]); R.t(pv[g], cur[g + 1], cur[g]); } if (lod === 0) { const V3 = (k: number) => [R.pos[k * 3], R.pos[k * 3 + 1], R.pos[k * 3 + 2]], [p, q_, r_, s_] = [V3(pv[1]), V3(pv[2]), V3(cur[2]), V3(cur[1])]; col.quad(p[0], p[1], p[2], q_[0], q_[1], q_[2], r_[0], r_[1], r_[2], s_[0], s_[1], s_[2], Phys.Paver); } }
        pv = cur;
      }
    }
  }
  // tavak
  for (const q of T.water) {
    const m = q.x.length, mx = (q.x0 + q.x1) / 2, mz = (q.z0 + q.z1) / 2; if (mx < ox || mx >= ox + CH || mz < oz || mz >= oz + CH) continue; const fl: number[] = []; for (let i = 0; i < m; i++) fl.push(q.x[i], q.z[i]);
    const b = WT.n; for (let i = 0; i < m; i++) WT.v(fl[i * 2] - ox, q.y, fl[i * 2 + 1] - oz, 0, 1, 0, fl[i * 2], fl[i * 2 + 1]); const tr = earcut(fl); for (let i = 0; i < tr.length; i += 3) { const [p, r, u] = [tr[i], tr[i + 1], tr[i + 2]], cr = (fl[r * 2] - fl[p * 2]) * (fl[u * 2 + 1] - fl[p * 2 + 1]) - (fl[r * 2 + 1] - fl[p * 2 + 1]) * (fl[u * 2] - fl[p * 2]); if (cr < 0) WT.t(b + p, b + r, b + u); else WT.t(b + p, b + u, b + r); if (lod === 0) col.tri(fl[p * 2] - ox, q.y - 0.5, fl[p * 2 + 1] - oz, fl[r * 2] - ox, q.y - 0.5, fl[r * 2 + 1] - oz, fl[u * 2] - ox, q.y - 0.5, fl[u * 2 + 1] - oz, Phys.Water); }
  }
  if (w.bld) buildings(w, T, cx, cz, ox, oz, lod, B, K, col, solid, N);
  if (w.ext && lod < 2) fences(w, GY, A.fence.get(key) ?? [], ox, oz, lod, B, K, LF, solid);
  const inst: number[] = [], wire: number[] = [];
  if (w.squares && lod < 2) squares(w, T, GY, cz * 4096 + cx, ox, oz, CH, lod, R, col, inst);
  if (lod < 2) instances(w, T, GY, A, key, ox, oz, CH, lod, inst, wire, B, K, solid);
  for (const v of [B, K]) for (let i = 1; i < v.n * 3; i += 3) if (v.pos[i] > maxY) maxY = v.pos[i];
  const mask = lod === 0 ? rasterMask(w, A, key, cx, cz, ox, oz, CH, smp) : null;
  // terep hozzáadása a járható felülethez
  let colOut: any = null, solidOut: any = null;
  if (lod === 0) {
    const V0 = (V + XV) * 3, cp = new Float32Array(V0 + col.p.length); cp.set(gpos.subarray(0, V0)); cp.set(col.p, V0);
    const ci = new Uint32Array(gcolN + col.i.length); for (let i = 0; i < gcolN; i++) ci[i] = gi[i]; for (let i = 0; i < col.i.length; i++) ci[gcolN + i] = col.i[i] + V + XV;
    const cm = new Uint8Array(ci.length / 3); for (let i = 0; i < gcolN / 3; i++) { const v = gi[i * 3]; cm[i] = w2[v * 4 + 2] > 120 ? Phys.Gravel : w1[v * 4 + 2] > 120 ? Phys.Forest : w1[v * 4 + 3] > 130 ? Phys.Dirt : Phys.Grass; } cm.set(col.m, gcolN / 3);
    colOut = { pos: cp, idx: ci, mat: cm, bvh: null };
    if (solid.i.length) solidOut = { pos: new Float32Array(solid.p), idx: new Uint32Array(solid.i), mat: new Uint8Array(solid.m), bvh: null };
  }
  return { key: cx + ',' + cz, cx, cz, lod, ms: performance.now() - t0, ground, road: R.out() as any, build: B.out() as any, cut: K.out() as any, leaf: LF.out() as any, water: WT.out() as any, wire: wire.length ? new Float32Array(wire) : null, inst: inst.length ? new Float32Array(inst) : null, col: colOut, solid: solidOut, mask, minY: minY - 8, maxY: maxY + 2 } as any;
}

/** terek burkolata, bútorai, pumpapálya */
function squares(w: WorldData, T: Terrain, GY: (x: number, z: number) => number, key: number, ox: number, oz: number, CH: number, lod: number, R: MB, col: CB, out: number[]) {
  const Q = w.squares!; for (const p of Q.pads ?? []) {
    if (p.c !== key) continue; const fl = p.o.slice(), hi: number[] = []; for (const h of p.h) { hi.push(fl.length / 2); fl.push(...h); } const tr = earcut(fl, hi.length ? hi : undefined), max = lod ? 12 : 5; R.e0 = R.e1 = 200; R.e2 = 60; R.e3 = 7; R.mat(p.s, 0, 0, 0).tint(p.t[0], p.t[1], p.t[2]);
    const cache = new Map<string, number>(), vx = (x: number, z: number) => { const k = Math.round(x * 50) + ',' + Math.round(z * 50); let v = cache.get(k); if (v === undefined) { v = R.v(x - ox, T.height(x, z) + p.l + (lod ? 0.1 : 0), z - oz, 0, 1, 0, x, z); cache.set(k, v); } return v; };
    const rec = (ax: number, az: number, bx: number, bz: number, cx: number, cz: number, d: number) => { const ab = Math.hypot(ax - bx, az - bz), bc = Math.hypot(bx - cx, bz - cz), ca = Math.hypot(cx - ax, cz - az), m = Math.max(ab, bc, ca); if (m > max && d < 9) { if (m === ab) { const x = (ax + bx) / 2, z = (az + bz) / 2; rec(ax, az, x, z, cx, cz, d + 1); rec(x, z, bx, bz, cx, cz, d + 1); } else if (m === bc) { const x = (bx + cx) / 2, z = (bz + cz) / 2; rec(ax, az, bx, bz, x, z, d + 1); rec(ax, az, x, z, cx, cz, d + 1); } else { const x = (cx + ax) / 2, z = (cz + az) / 2; rec(ax, az, bx, bz, x, z, d + 1); rec(x, z, bx, bz, cx, cz, d + 1); } return; }
      const s = (bx - ax) * (cz - az) - (bz - az) * (cx - ax), a = vx(ax, az), b = vx(bx, bz), c = vx(cx, cz); if (s < 0) R.t(a, b, c); else R.t(a, c, b); if (lod === 0) { const P = R.pos, g = (i: number) => [P[i * 3], P[i * 3 + 1], P[i * 3 + 2]] as [number, number, number]; col.tri(...g(a), ...(s < 0 ? g(b) : g(c)), ...(s < 0 ? g(c) : g(b)), p.p); } };
    for (let i = 0; i < tr.length; i += 3) rec(fl[tr[i] * 2], fl[tr[i] * 2 + 1], fl[tr[i + 1] * 2], fl[tr[i + 1] * 2 + 1], fl[tr[i + 2] * 2], fl[tr[i + 2] * 2 + 1], 0);
    if (p.k && lod === 0) for (const r of [p.o, ...p.h]) { R.mat(S.s_slab).tint(214, 212, 206); const m = r.length / 2, area = r.reduce((a, _, i) => (i & 1 ? a : a + r[i] * r[(i + 3) % r.length] - r[(i + 2) % r.length] * r[i + 1]), 0), sg = (area > 0 ? 1 : -1) * (r === p.o ? 1 : -1); for (let i = 0; i < m; i++) { const j = (i + 1) % m, x0 = r[i * 2], z0 = r[i * 2 + 1], x1 = r[j * 2], z1 = r[j * 2 + 1], L = Math.hypot(x1 - x0, z1 - z0); if (L < 0.05) continue; const on = (a: number, b: number, e: number) => Math.abs(a - e) < 0.02 && Math.abs(b - e) < 0.02; if (on(x0, x1, p.b[0]) || on(x0, x1, p.b[0] + CH) || on(z0, z1, p.b[1]) || on(z0, z1, p.b[1] + CH)) continue; const nx = ((z1 - z0) / L) * sg, nz = (-(x1 - x0) / L) * sg, n = Math.ceil(L / 4); for (let q = 0; q < n; q++) { const a = q / n, b = (q + 1) / n, ax = x0 + (x1 - x0) * a, az = z0 + (z1 - z0) * a, bx = x0 + (x1 - x0) * b, bz = z0 + (z1 - z0) * b, ya = T.height(ax, az) + p.l, yb = T.height(bx, bz) + p.l, X = (x: number) => x - ox, Z = (z: number) => z - oz; R.quad(X(ax - nx * 0.06), ya + 0.045, Z(az - nz * 0.06), X(bx - nx * 0.06), yb + 0.045, Z(bz - nz * 0.06), X(bx + nx * 0.07), yb + 0.045, Z(bz + nz * 0.07), X(ax + nx * 0.07), ya + 0.045, Z(az + nz * 0.07), 0, 1, 0, a * L, 0, b * L, 0.13); for (const [o, d] of [[-0.06, -1], [0.07, 1]]) R.quad(X(ax + nx * o), ya - 0.12, Z(az + nz * o), X(bx + nx * o), yb - 0.12, Z(bz + nz * o), X(bx + nx * o), yb + 0.045, Z(bz + nz * o), X(ax + nx * o), ya + 0.045, Z(az + nz * o), nx * d, 0, nz * d, a * L, 0, b * L, 0.15); } } }
  }
  for (const h of Q.hf) { if (Math.floor((h.z - w.meta.z0) / CH) * 4096 + Math.floor((h.x - w.meta.x0) / CH) !== key) continue; const c = Math.cos(h.a), s = Math.sin(h.a), st = lod ? 2 : 1, b0 = R.n, nx = Math.floor((h.nx - 1) / st) + 1, nz = Math.floor((h.nz - 1) / st) + 1, X = new Float32Array(nx * nz), Y = new Float32Array(nx * nz), Z = new Float32Array(nx * nz);
    for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) { const a = (i * st - (h.nx - 1) / 2) * h.st, b = (j * st - (h.nz - 1) / 2) * h.st, x = h.x + a * c - b * s, z = h.z + a * s + b * c, k = j * nx + i, v = h.h[j * st * h.nx + i * st]; X[k] = x - ox; Z[k] = z - oz; Y[k] = T.height(x, z) + (v > 0 ? 0.03 + v / 100 : -0.35); }
    for (let j = 0; j < nz; j++) for (let i = 0; i < nx; i++) { const k = j * nx + i, q = h.st * st, dx = (Y[j * nx + Math.min(nx - 1, i + 1)] - Y[j * nx + Math.max(0, i - 1)]) / (2 * q), dz = (Y[Math.min(nz - 1, j + 1) * nx + i] - Y[Math.max(0, j - 1) * nx + i]) / (2 * q), l = Math.hypot(dx, 1, dz), on = h.m[j * st * h.nx + i * st]; R.e0 = R.e1 = 200; R.e2 = 40; R.e3 = 3; R.mat(on ? h.s : S.s_track).tint(on ? h.t[0] : 170, on ? h.t[1] : 176, on ? h.t[2] : 130); R.v(X[k], Y[k], Z[k], (-dx * c + dz * s) / l, 1 / l, (-dx * s - dz * c) / l, i * q, j * q); }
    for (let j = 0; j + 1 < nz; j++) for (let i = 0; i + 1 < nx; i++) { const k = j * nx + i, a = b0 + k, b = a + 1, d = a + nx, e = d + 1; const v = (n: number) => h.h[Math.floor(n / nx) * st * h.nx + (n % nx) * st]; if (v(k) + v(k + 1) + v(k + nx) + v(k + nx + 1) <= 0) continue; R.t(a, d, b); R.t(b, d, e); if (lod === 0) { const t = (p: number, q: number, r: number) => col.tri(X[p], Y[p], Z[p], X[q], Y[q], Z[q], X[r], Y[r], Z[r], h.m[p] ? h.p : Phys.Dirt); t(k, k + nx, k + 1); t(k + 1, k + nx, k + nx + 1); } } }
  for (const [x, z, k, yaw, aux, sc] of Q.pts) { if (x < ox || z < oz || x >= ox + CH || z >= oz + CH) continue; const tree = k === 2 || k === 3 || k === 4 || k === 20 || k === 36 || k === 37 || k === 42; if (lod === 1 && !tree) continue; out.push(x, GY(x, z) + (tree ? -0.05 : 0), z, yaw, sc, aux, k); if (k === 18) out.push(x, GY(x, z) + 0.42, z, yaw, 0.95, hash2(x * 7, z * 7), 19); }
}
/** 1 m-es foglaltsági rács: 1 = út/járda/vasút, 2 = épület */
function rasterMask(w: WorldData, A: Aux, key: number, cx: number, cz: number, ox: number, oz: number, CH: number, smp: SurfSampler | null): Uint8Array {
  const M = new Uint8Array(CH * CH), N = w.net;
  const cap = (x0: number, z0: number, x1: number, z1: number, r: number, v: number) => { const dx = x1 - x0, dz = z1 - z0, l2 = dx * dx + dz * dz + 1e-9, a = Math.max(0, Math.floor(Math.min(x0, x1) - r)), b = Math.min(CH - 1, Math.floor(Math.max(x0, x1) + r)), c = Math.max(0, Math.floor(Math.min(z0, z1) - r)), d = Math.min(CH - 1, Math.floor(Math.max(z0, z1) + r)); for (let j = c; j <= d; j++) for (let i = a; i <= b; i++) { const px = i + 0.5 - x0, pz = j + 0.5 - z0, t = clamp((px * dx + pz * dz) / l2, 0, 1), ex = px - dx * t, ez = pz - dz * t; if (ex * ex + ez * ez < r * r) M[j * CH + i] = v; } };
  for (const i of N.query(ox - 24, oz - 24, ox + CH + 24, oz + CH + 24)) { const a = N.attr[N.sa[i]]; if (a.tu || !isDrive(a.c)) continue; cap(N.x[i] - ox, N.z[i] - oz, N.x[i + 1] - ox, N.z[i + 1] - oz, Math.max(N.wl[i], N.wr[i]) + (a.c <= 2 ? 9 : 5), 3); }
  for (const i of N.query(ox - 16, oz - 16, ox + CH + 16, oz + CH + 16)) { const a = N.attr[N.sa[i]]; if (a.tu || a.br && a.ly > 0 || a.c === C.shore) continue; const rail = a.c === C.rail || a.c === C.light_rail, off = (N.wr[i] - N.wl[i]) / 2, hw = rail ? 2.7 : a.c === C.stream ? 1.4 : (N.wl[i] + N.wr[i]) / 2 + 0.3, dx = N.x[i + 1] - N.x[i], dz = N.z[i + 1] - N.z[i], l = Math.hypot(dx, dz) || 1, rx = (-dz / l) * off, rz = (dx / l) * off; cap(N.x[i] + rx - ox, N.z[i] + rz - oz, N.x[i + 1] + rx - ox, N.z[i + 1] + rz - oz, hw, 1); }
  smp?.mask(M, CH); if (w.squares) { const ins = (r: number[], x: number, z: number) => { let q = false; for (let i = 0, j = r.length - 2; i < r.length; j = i, i += 2) if (r[i + 1] > z !== r[j + 1] > z && x < ((r[j] - r[i]) * (z - r[i + 1])) / (r[j + 1] - r[i + 1]) + r[i]) q = !q; return q; }; for (const p of w.squares.pads ?? []) { if (p.c !== cz * 4096 + cx) continue; let x0 = 1e9, x1 = -1e9, z0 = 1e9, z1 = -1e9; for (let i = 0; i < p.o.length; i += 2) { x0 = Math.min(x0, p.o[i]); x1 = Math.max(x1, p.o[i]); z0 = Math.min(z0, p.o[i + 1]); z1 = Math.max(z1, p.o[i + 1]); } for (let j = Math.max(0, Math.floor(z0 - oz)); j <= Math.min(CH - 1, z1 - oz); j++) for (let i = Math.max(0, Math.floor(x0 - ox)); i <= Math.min(CH - 1, x1 - ox); i++) { const x = ox + i + 0.5, z = oz + j + 0.5; if (ins(p.o, x, z) && !p.h.some((h) => ins(h, x, z))) M[j * CH + i] = 1; } } for (const h of w.squares.hf) { const c = Math.cos(h.a), s = Math.sin(h.a), a = (h.nx * h.st) / 2, b = (h.nz * h.st) / 2; if (Math.abs(h.x - ox - CH / 2) > CH || Math.abs(h.z - oz - CH / 2) > CH) continue; for (let j = 0; j < CH; j++) for (let i = 0; i < CH; i++) { const dx = ox + i + 0.5 - h.x, dz = oz + j + 0.5 - h.z; if (Math.abs(dx * c + dz * s) < a && Math.abs(-dx * s + dz * c) < b) M[j * CH + i] = 1; } } }
  if (w.ext?.a.st) { const e = w.ext.a, D = w.extD; for (const s of A.walk.get(key) ?? []) for (let i = e.ss[s]; i + 1 < e.ss[s + 1]; i++) cap(D.sx[i] - ox, D.sz[i] - oz, D.sx[i + 1] - ox, D.sz[i + 1] - oz, e.sw[s] / 40 + 0.35, 1); }
  if (w.bld && cx >= 0 && cz >= 0) { const b = w.bld.a, q = 1 / w.bld.meta.q, c = cz * w.meta.ncx + cx, h = CH / 2; for (let i = b.chunk[c]; i < b.chunk[c + 1]; i++) { const p0 = b.ps[i], m = b.ps[i + 1] - p0; let x0 = 1e9, x1 = -1e9, z0 = 1e9, z1 = -1e9; const P: number[] = []; for (let k = 0; k < m; k++) { const x = b.pts[(p0 + k) * 2] * q + h, z = b.pts[(p0 + k) * 2 + 1] * q + h; P.push(x, z); x0 = Math.min(x0, x); x1 = Math.max(x1, x); z0 = Math.min(z0, z); z1 = Math.max(z1, z); } for (let j = Math.max(0, Math.floor(z0)); j <= Math.min(CH - 1, Math.floor(z1)); j++) for (let ii = Math.max(0, Math.floor(x0)); ii <= Math.min(CH - 1, Math.floor(x1)); ii++) { const x = ii + 0.5, z = j + 0.5; let ins = false; for (let k = 0, g = m - 1; k < m; g = k++) if (P[k * 2 + 1] > z !== P[g * 2 + 1] > z && x < ((P[g * 2] - P[k * 2]) * (z - P[k * 2 + 1])) / (P[g * 2 + 1] - P[k * 2 + 1]) + P[k * 2]) ins = !ins; if (ins) M[j * CH + ii] = 2; } } }
  return M;
}

// ==================================================================== épületek
function buildings(w: WorldData, T: Terrain, cx: number, cz: number, ox: number, oz: number, lod: number, B: MB, K: MB, col: CB, solid: CB, N: RoadNet) {
  const b = w.bld!.a, q = 1 / w.bld!.meta.q, c = cz * w.meta.ncx + cx, h = w.meta.chunk / 2; if (cx < 0 || cz < 0 || cx >= w.meta.ncx || cz >= w.meta.ncz) return;
  for (let i = b.chunk[c]; i < b.chunk[c + 1]; i++) {
    const p0 = b.ps[i], m = b.ps[i + 1] - p0, P: number[] = []; for (let k = 0; k < m; k++) P.push(b.pts[(p0 + k) * 2] * q + h, b.pts[(p0 + k) * 2 + 1] * q + h);
    const kind = b.kind[i], lev = b.lev[i], wh = b.wh[i] / 5, rt = b.rt[i], seed = b.seed[i], r = rng(seed * 7919 + 13), ang = b.ang[i] / 10000, ca = Math.cos(ang), sa = Math.sin(ang);
    if (lod === 2 && (kind === 1 || kind === 2)) { if (seed & 3) continue; }
    let gmin = 1e9, gmax = -1e9, mx = 0, mz = 0; for (let k = 0; k < m; k++) { const y = T.height(P[k * 2] + ox, P[k * 2 + 1] + oz); gmin = Math.min(gmin, y); gmax = Math.max(gmax, y); mx += P[k * 2]; mz += P[k * 2 + 1]; } mx /= m; mz /= m;
    const base = Math.min(gmax, gmin + 1.6) + (kind === 0 || kind === 7 || kind === 11 ? 0.28 : 0.08), ye = base + wh, floorH = lev > 0 ? (wh - (kind === 3 ? 0.6 : 0.2)) / lev : wh;
    const wc = WALLC[Math.floor(r() * WALLC.length)], big = kind === 4 || kind === 5; let wl: number = r() < 0.7 ? S.s_plaster : S.s_plaster2; const wv = 0.8 + 0.14 * r(); let wt: number[] = wc.map((v) => v * wv);
    if (kind === 6) wt = [240, 226, 186]; if (kind === 4) { wl = r() < 0.6 ? S.s_metal : S.s_concwall; const g = r(); wt = g < 0.5 ? [225, 226, 226] : g < 0.7 ? [150, 170, 196] : g < 0.85 ? [204, 196, 178] : [150, 160, 150]; }
    if (kind === 1) { wl = r() < 0.4 ? S.s_wood : r() < 0.6 ? S.s_metal : S.s_plaster2; } if (kind === 3 && lev >= 5) { wl = S.s_concwall; wt = [[226, 220, 206], [214, 196, 160], [206, 212, 214]][seed % 3]; } if (kind === 13) wl = S.s_brick; if (wl === S.s_brick) wt = [255, 255, 255]; if ((kind === 0 || kind === 2) && r() < 0.05) { wl = S.s_brick; wt = [255, 255, 255]; }
    if (kind === 8) { canopy(B, solid, P, m, mx, mz, base, ye, r); continue; }
    if (kind === 10) { tank(B, solid, mx, mz, base, ye, Math.sqrt(polyArea(P) / Math.PI)); continue; }
    // homlokzat iránya: az utca felé néző fal
    let fx = 0, fz = 0; { const nr = lod < 2 ? N.nearest(mx + ox, mz + oz, 45, (cl) => cl >= 2 && cl <= 8) : null; if (nr) { const px = N.x[nr.i] + (N.x[nr.i + 1] - N.x[nr.i]) * nr.t - ox - mx, pz = N.z[nr.i] + (N.z[nr.i + 1] - N.z[nr.i]) * nr.t - oz - mz, l = Math.hypot(px, pz) || 1; fx = px / l; fz = pz / l; } }
    const flat = rt === 0, par = flat ? (kind === 0 ? 0.35 : 0.5) : 0, plinth = kind === 0 && r() < 0.72 ? 0.45 + 0.25 * r() : 0, plL = r() < 0.4 ? S.s_stone : S.s_plaster2, plC = plL === S.s_stone ? 255 : 130 + 50 * r();
    const winT = kind === 3 && lev >= 5 ? 5 : kind === 6 ? 7 : big ? 6 : Math.floor(r() * 5), shut = r() < 0.3, winW = kind === 6 ? 1.0 : winT === 4 ? 1.9 : 1.15 + 0.35 * r(), winH = kind === 6 ? 3 : 1.4;
    let bestF = -1, bestD = 0.35; if (fx || fz) for (let k = 0; k < m; k++) { const j = (k + 1) % m, dx = P[j * 2] - P[k * 2], dz = P[j * 2 + 1] - P[k * 2 + 1], l = Math.hypot(dx, dz); if (l < 2.4) continue; const d = (dz / l) * fx + (-dx / l) * fz; if (d > bestD) { bestD = d; bestF = k; } }
    let acc = 0;
    for (let k = 0; k < m; k++) {
      const j = (k + 1) % m, x0 = P[k * 2], z0 = P[k * 2 + 1], x1 = P[j * 2], z1 = P[j * 2 + 1], dx = x1 - x0, dz = z1 - z0, L = Math.hypot(dx, dz); if (L < 0.05) continue; const nx = dz / L, nz = -dx / L, top = ye + par, bot = gmin - 0.5;
      B.mat(wl).tint(wt[0], wt[1], wt[2]);
      if (plinth && lod < 2) { B.quad(x0, base + plinth - 0.28, z0, x1, base + plinth - 0.28, z1, x1, top, z1, x0, top, z0, nx, 0, nz, acc, plinth, acc + L, top - base); B.mat(plL).tint(plC, plC, plC); const o = 0.04; B.quad(x0 + nx * o, bot, z0 + nz * o, x1 + nx * o, bot, z1 + nz * o, x1 + nx * o, base + plinth - 0.28, z1 + nz * o, x0 + nx * o, base + plinth - 0.28, z0 + nz * o, nx, 0, nz, acc, bot - base, acc + L, plinth); }
      else B.quad(x0, bot, z0, x1, bot, z1, x1, top, z1, x0, top, z0, nx, 0, nz, acc, bot - base, acc + L, top - base, undefined, undefined, undefined, undefined, 205, 255);
      if (lod === 0) solid.wall(x0, z0, x1, z1, bot, bot, top, top, 1);
      if (lod < 2 && kind !== 1 && !(kind === 2 && k !== bestF) && L > 1.7) { // nyílászárók
        const put = (s: number, y: number, ww: number, hh: number, cell: number, lay: number, o = 0.045) => { const sx = x0 + (dx / L) * (s - ww / 2) + nx * o, sz = z0 + (dz / L) * (s - ww / 2) + nz * o, ex = x0 + (dx / L) * (s + ww / 2) + nx * o, ez = z0 + (dz / L) * (s + ww / 2) + nz * o, u = (cell % 4) / 4, v = Math.floor(cell / 4) / 4, e = 0.004; B.mat(lay).quad(sx, y, sz, ex, y, ez, ex, y + hh, ez, sx, y + hh, sz, nx, 0, nz, u + 0.25 - e, v + 0.25 - e, u + e, v + e); };
        B.tint(255, 255, 255);
        if (big) {
          if (kind === 5 && k === bestF) { const cnt = Math.max(1, Math.floor(L / 4.2)); for (let s = 0; s < cnt; s++) put(((s + 0.5) * L) / cnt, base, Math.min(4, L / cnt - 0.2), 3.1, Math.floor(r() * 8), S.a_shop); }
          else if (L > 9) { const cnt = Math.floor(L / 7); for (let s = 0; s < cnt; s++) { const g = hash2(seed, k * 17 + s); if (g < 0.3 && wh > 4.4) put(((s + 0.5) * L) / cnt, base, 3.8, 4, 8 + (seed % 4), S.a_shop); else if (g < 0.75) put(((s + 0.5) * L) / cnt, base + Math.min(wh - 1.7, 2.6), 3.6, 1.2, 12 + (seed % 2), S.a_shop); } }
        } else if (kind === 2) { put(L / 2, base, Math.min(2.7, L - 0.3), Math.min(2.2, wh - 0.15), 8 + Math.floor(r() * 4), S.a_door); }
        else {
          const sp = kind === 3 ? 2.9 : kind === 6 ? 4 : 2.7 + 0.5 * r(), cnt = Math.max(1, Math.floor((L - 0.5) / sp)), door = k === bestF ? Math.floor(r() * cnt) : -1, gar = k === bestF && kind === 0 && L > 7.5 && r() < 0.28 ? (door === 0 ? cnt - 1 : 0) : -1;
          for (let f = 0; f < lev; f++) for (let s = 0; s < cnt; s++) {
            const u = ((s + 0.5) * L) / cnt, y = base + f * floorH; if (f === 0 && s === gar) { put(u, base - 0.15, 2.5, 2.2, 8 + Math.floor(r() * 4), S.a_door); continue; } if (f === 0 && s === door) { put(u, base - 0.05, 1.05, 2.15, Math.floor(r() * 8), S.a_door); continue; }
            if (kind === 0 && k !== bestF && hash2(seed, k * 31 + s * 7 + f) < 0.35) continue; if (L / cnt < 1.5) continue;
            const cell = shut && hash2(seed, s + 40 * f + k * 5) < 0.55 ? 8 + (seed % 4) : winT === 5 ? 12 + ((s + f) & 1) : winT === 7 ? 14 : winT + (hash2(seed, s * 3 + f * 11 + k) < 0.4 ? 4 : 0) % 8;
            const yy = y + (kind === 6 ? 2 : 0.92), hh = Math.min(winH, floorH - 1.1); if (hh < 0.6) continue; const ww = Math.min(winW, L / cnt - 0.4); put(u, yy, ww, hh, cell, S.a_window);
            if (lod === 0) { B.mat(S.s_concwall).tint(236, 234, 228); const px = x0 + (dx / L) * u + nx * 0.09, pz = z0 + (dz / L) * u + nz * 0.09; B.box(px, yy - 0.05, pz, ww / 2 + 0.07, yy, 0.09, dx / L, dz / L, 1, true); B.tint(255, 255, 255); }
          }
        }
      }
      acc += L;
    }
    // ---------- tető
    const rr = r(), rl = big || kind === 13 && rr < 0.3 ? S.s_metal : kind === 6 ? S.s_roofred : rr < 0.44 ? S.s_roofred : rr < 0.76 ? S.s_roofbrown : rr < 0.93 ? S.s_roofgrey : S.s_metal, v = 0.82 + 0.26 * r();
    const rc: number[] = rl === S.s_metal ? (big ? [205, 208, 212] : [[150, 62, 52], [96, 104, 112], [120, 88, 66]][seed % 3]) : [255 * Math.min(1, v), 250 * Math.min(1, v), 246 * Math.min(1, v)];
    const r0 = b.rs[i], rn = b.rs[i + 1] - r0;
    if (flat || rt === 5 || !rn) {
      const tr = earcut(P); let ax = 0, az = 0, s2 = 0; for (let k = 0; k < m; k++) { const j = (k + 1) % m, f = P[k * 2] * P[j * 2 + 1] - P[j * 2] * P[k * 2 + 1]; ax += (P[k * 2] + P[j * 2]) * f; az += (P[k * 2 + 1] + P[j * 2 + 1]) * f; s2 += f; } ax /= 3 * s2 || 1; az /= 3 * s2 || 1;
      if (rt === 5) { B.mat(rl).tint(rc[0], rc[1], rc[2]); const ah = Math.min(3.2, Math.sqrt(Math.abs(s2) / 2) * 0.32); for (let k = 0; k < m; k++) { const j = (k + 1) % m, dx = P[j * 2] - P[k * 2], dz = P[j * 2 + 1] - P[k * 2 + 1], L = Math.hypot(dx, dz) || 1, nx = dz / L, nz = -dx / L, o = 0.4; const d = Math.abs((ax - P[k * 2]) * nx + (az - P[k * 2 + 1]) * nz), sl = Math.hypot(d, ah) || 1; const e = ye - (o * ah) / (d || 1), X0 = P[k * 2] + (P[k * 2] - ax) * 0.07, Z0 = P[k * 2 + 1] + (P[k * 2 + 1] - az) * 0.07, X1 = P[j * 2] + (P[j * 2] - ax) * 0.07, Z1 = P[j * 2 + 1] + (P[j * 2 + 1] - az) * 0.07; void e; B.tri(X0, ye - 0.05, Z0, X1, ye - 0.05, Z1, ax, ye + ah, az, (nx * ah) / sl, d / sl, (nz * ah) / sl, 0, 0, L, 0, L / 2, sl); if (lod === 0) col.tri(X0, ye, Z0, X1, ye, Z1, ax, ye + ah, az, Phys.Paver); } }
      else {
        B.mat(big && r() < 0.5 ? S.s_metal : S.s_bitumen).tint(...((big ? [200, 202, 205] : [235, 230, 224]) as [number, number, number])); const o = B.n; for (let k = 0; k < m; k++) B.v(P[k * 2], ye, P[k * 2 + 1], 0, 1, 0, P[k * 2], P[k * 2 + 1]); for (let k = 0; k < tr.length; k += 3) { const [a, c_, d] = [tr[k], tr[k + 1], tr[k + 2]], cr = (P[c_ * 2] - P[a * 2]) * (P[d * 2 + 1] - P[a * 2 + 1]) - (P[c_ * 2 + 1] - P[a * 2 + 1]) * (P[d * 2] - P[a * 2]); if (cr < 0) B.t(o + a, o + c_, o + d); else B.t(o + a, o + d, o + c_); if (lod === 0) col.tri(P[a * 2], ye, P[a * 2 + 1], P[c_ * 2], ye, P[c_ * 2 + 1], P[d * 2], ye, P[d * 2 + 1], Phys.Concrete); }
        if (lod < 2) { B.mat(S.s_concwall).tint(215, 212, 206); for (let k = 0; k < m; k++) { const j = (k + 1) % m, dx = P[j * 2] - P[k * 2], dz = P[j * 2 + 1] - P[k * 2 + 1], L = Math.hypot(dx, dz) || 1, ix = -(dz / L) * 0.25, iz = (dx / L) * 0.25, t = ye + par; B.quad(P[k * 2], t, P[k * 2 + 1], P[j * 2], t, P[j * 2 + 1], P[j * 2] + ix, t, P[j * 2 + 1] + iz, P[k * 2] + ix, t, P[k * 2 + 1] + iz, 0, 1, 0, 0, 0, L, 0.25); B.quad(P[k * 2] + ix, ye, P[k * 2 + 1] + iz, P[j * 2] + ix, ye, P[j * 2 + 1] + iz, P[j * 2] + ix, t, P[j * 2 + 1] + iz, P[k * 2] + ix, t, P[k * 2 + 1] + iz, ix * 4, 0, iz * 4, 0, 0, L, par); } }
      }
    } else for (let k = 0; k < rn; k++) roofRect(B, col, lod, b.rects[(r0 + k) * 4] * q + h, b.rects[(r0 + k) * 4 + 1] * q + h, b.rects[(r0 + k) * 4 + 2] * q, b.rects[(r0 + k) * 4 + 3] * q, ca, sa, ye, b.pit[i], rt, rl, rc, wl, wt, k, big, winT);
    // ---------- kémény, torony
    if (rn && lod === 0 && (kind === 0 || kind === 7 || kind === 11) && r() < 0.85) { const hx = b.rects[r0 * 4 + 2] * q, hz = b.rects[r0 * 4 + 3] * q, rh = Math.min(hx, hz) * Math.tan((b.pit[i] * Math.PI) / 180), X = b.rects[r0 * 4] * q + h, Z = b.rects[r0 * 4 + 1] * q + h, u = (r() - 0.5) * hx, u2 = (r() < 0.5 ? 1 : -1) * Math.min(hx, hz) * 0.25, lx = hx >= hz ? u : u2, lz = hx >= hz ? u2 : u; B.mat(r() < 0.6 ? S.s_brick : S.s_plaster2).tint(225, 215, 208); B.box(X + lx * ca - lz * sa, ye + rh * 0.4, Z + lx * sa + lz * ca, 0.28, ye + rh + 0.65, 0.24, ca, sa); B.mat(S.s_concwall).tint(190, 188, 182); B.box(X + lx * ca - lz * sa, ye + rh + 0.65, Z + lx * sa + lz * ca, 0.34, ye + rh + 0.73, 0.3, ca, sa, 1, true); }
    if (kind === 6 && rn && polyArea(P) > 60) church(B, solid, b, r0, q, h, ca, sa, base, ye, fx, fz, wt, wl, lod);
  }
}
const polyArea = (P: number[]) => { let s = 0; for (let k = 0, m = P.length / 2; k < m; k++) { const j = (k + 1) % m; s += P[k * 2] * P[j * 2 + 1] - P[j * 2] * P[k * 2 + 1]; } return Math.abs(s) / 2; };

/** téglalap alapú tető: 1 nyereg, 2 konty, 3 sátor, 4 félnyereg */
function roofRect(B: MB, col: CB, lod: number, X: number, Z: number, hx: number, hz: number, ca: number, sa: number, ye: number, pitch: number, rt: number, rl: number, rc: number[], wl: number, wt: number[], k: number, big: boolean, winT: number) {
  let c = ca, s = sa; if (hz > hx) { const t = hx; hx = hz; hz = t; c = -sa; s = ca; } // gerinc a hosszabbik (x) tengely mentén
  const tp = Math.tan((pitch * Math.PI) / 180), rh = rt === 4 ? hz * 2 * Math.tan(((big ? 5 : 11) * Math.PI) / 180) : hz * tp, o = big ? 0.15 : 0.5, og = rt === 1 ? (big ? 0.1 : 0.35) : o, th = big ? 0.12 : 0.17;
  const G = (a: number, b: number) => [X + a * c - b * s, Z + a * s + b * c]; const yo = ye + 0.02;
  const face = (pts: number[][], nx: number, ny: number, nz: number) => { // pts: [a,b,y,u,v]
    const NX = nx * c - nz * s, NZ = nx * s + nz * c; const id = pts.map((p) => { const g = G(p[0], p[1]); return [g[0], p[2], g[1], p[3], p[4]]; });
    B.mat(rl).tint(rc[0], rc[1], rc[2]);
    if (id.length === 4) B.quad(id[0][0], id[0][1], id[0][2], id[1][0], id[1][1], id[1][2], id[2][0], id[2][1], id[2][2], id[3][0], id[3][1], id[3][2], NX, ny, NZ, id[0][3], id[0][4], id[1][3], id[1][4], id[2][3], id[2][4], id[3][3], id[3][4]); else B.tri(id[0][0], id[0][1], id[0][2], id[1][0], id[1][1], id[1][2], id[2][0], id[2][1], id[2][2], NX, ny, NZ, id[0][3], id[0][4], id[1][3], id[1][4], id[2][3], id[2][4]);
    if (lod === 0) { col.tri(id[0][0], id[0][1], id[0][2], id[1][0], id[1][1], id[1][2], id[2][0], id[2][1], id[2][2], Phys.Paver); if (id.length === 4) col.tri(id[0][0], id[0][1], id[0][2], id[2][0], id[2][1], id[2][2], id[3][0], id[3][1], id[3][2], Phys.Paver); }
    if (lod < 2) { // eresz: homloklap + alsó sík
      const a = id[0], b_ = id[1]; B.mat(S.s_wood).tint(rl === S.s_metal ? 200 : 150, 140, 130); B.quad(a[0], a[1] - th, a[2], b_[0], b_[1] - th, b_[2], b_[0], b_[1], b_[2], a[0], a[1], a[2], NX, 0.1, NZ, 0, 0, 4, 0.2);
    }
  };
  const e = yo - o * (rt === 4 ? rh / (2 * hz) : tp), cl = Math.cos(Math.atan(rt === 4 ? rh / (2 * hz) : tp)), sl = Math.sin(Math.atan(rt === 4 ? rh / (2 * hz) : tp)), len = (hz + o) / cl, W = hx + og;
  if (rt === 4) { const E2 = yo + rh + (o * rh) / (2 * hz); face([[-W, hz + o, e, 0, 0], [W, hz + o, e, W * 2, 0], [W, -hz - o, E2, W * 2, (2 * hz + 2 * o) / cl], [-W, -hz - o, E2, 0, (2 * hz + 2 * o) / cl]], 0, cl, sl); }
  else if (rt === 1) { for (const d of [1, -1]) face([[-W, d * (hz + o), e, 0, 0], [W, d * (hz + o), e, W * 2, 0], [W, 0, yo + rh, W * 2, len], [-W, 0, yo + rh, 0, len]], 0, cl, d * sl); }
  else { const rx = rt === 3 ? 0 : Math.max(0, hx - hz), hs = rt === 3 ? rh / Math.max(hx, 0.1) : tp, eh = e; for (const d of [1, -1]) { if (rx > 0.05) face([[-W, d * (hz + o), eh, 0, 0], [W, d * (hz + o), eh, W * 2, 0], [rx, 0, yo + rh, W + rx, len], [-rx, 0, yo + rh, W - rx, len]], 0, cl, d * sl); else face([[-W, d * (hz + o), eh, 0, 0], [W, d * (hz + o), eh, W * 2, 0], [0, 0, yo + rh, W, len]], 0, cl, d * sl); const cs = Math.cos(Math.atan(hs)), ss = Math.sin(Math.atan(hs)); face([[d * W, -(hz + o), eh, 0, 0], [d * W, hz + o, eh, (hz + o) * 2, 0], [d * rx, 0, yo + rh, hz + o, (W - rx) / cs]], d * ss, cs, 0); } }
  const wall = (pts: number[][], nx: number, nz: number) => { const NX = nx * c - nz * s, NZ = nx * s + nz * c, g = pts.map((p) => { const q = G(p[0], p[1]); return [q[0], p[2], q[1], p[1], p[2] - ye]; }); B.mat(wl).tint(wt[0], wt[1], wt[2]); B.tri(g[0][0], g[0][1], g[0][2], g[1][0], g[1][1], g[1][2], g[2][0], g[2][1], g[2][2], NX, 0, NZ, g[0][3], g[0][4], g[1][3], g[1][4], g[2][3], g[2][4]); };
  if (rt === 1) for (const d of [1, -1]) {
    wall([[d * hx, -hz, ye - 0.05], [d * hx, hz, ye - 0.05], [d * hx, 0, ye + rh - 0.04]], d, 0);
    if (lod < 2) { // oromdeszka + padlásablak
      B.mat(S.s_wood).tint(150, 128, 108); for (const f of [1, -1]) { const a = G(d * W, f * (hz + o)), b_ = G(d * W, 0); B.quad(a[0], e - th, a[1], b_[0], yo + rh - th, b_[1], b_[0], yo + rh, b_[1], a[0], e, a[1], d * c, 0, d * s, 0, 0, len, 0.2); }
      if (rh > 2.3 && !big && k === 0) { const y = ye + rh * 0.22, ww = 0.5, g0 = G(d * (hx + 0.045), -ww), g1 = G(d * (hx + 0.045), ww), cell = winT % 4, u = (cell % 4) / 4, v = 0; B.mat(S.a_window).tint(255, 255, 255); B.quad(g0[0], y, g0[1], g1[0], y, g1[1], g1[0], y + 1.1, g1[1], g0[0], y + 1.1, g0[1], d * c, 0, d * s, u + 0.004, v + 0.246, u + 0.246, v + 0.004); }
    }
  }
  if (rt === 4) { for (const d of [1, -1]) wall([[d * hx, hz, ye - 0.05], [d * hx, -hz, ye - 0.05], [d * hx, -hz, ye + rh]], d, 0); const a = G(-hx, -hz), b_ = G(hx, -hz); B.mat(wl).tint(wt[0], wt[1], wt[2]); B.quad(a[0], ye, a[1], b_[0], ye, b_[1], b_[0], ye + rh, b_[1], a[0], ye + rh, a[1], s, 0, -c, 0, 0, hx * 2, rh); }
  if (lod === 0 && !big) { // eresz alja
    B.mat(S.s_wood).tint(170, 150, 130); const y = e - th; for (const d of [1, -1]) { const p0 = G(-W, d * (hz + o)), p1 = G(W, d * (hz + o)), p2 = G(W, d * hz), p3 = G(-W, d * hz); B.quad(p0[0], y, p0[1], p1[0], y, p1[1], p2[0], y, p2[1], p3[0], y, p3[1], 0, -1, 0, 0, 0, W * 2, o); }
    B.mat(S.s_metal).tint(120, 92, 74); for (const d of [1, -1]) { const m = G(0, d * (hz + o + 0.06)); B.box(m[0], e - 0.12, m[1], W, e - 0.01, 0.065, c, s, 1, true); } // csatorna
  }
}
function church(B: MB, solid: CB, b: any, r0: number, q: number, h: number, ca: number, sa: number, base: number, ye: number, fx: number, fz: number, wt: number[], wl: number, lod: number) {
  const X = b.rects[r0 * 4] * q + h, Z = b.rects[r0 * 4 + 1] * q + h; let hx = b.rects[r0 * 4 + 2] * q, hz = b.rects[r0 * 4 + 3] * q, c = ca, s = sa; if (hz > hx) { [hx, hz] = [hz, hx]; c = -sa; s = ca; }
  const d = (fx * c + fz * s) >= 0 ? 1 : -1, t = clamp(hz * 0.55, 1.7, 3.1), px = X + d * (hx - t * 0.6) * c, pz = Z + d * (hx - t * 0.6) * s, H = clamp(hx * 1.55, 15, 27), y1 = base + H;
  B.mat(wl).tint(wt[0], wt[1], wt[2]); B.box(px, base - 1, pz, t, y1, t, c, s, 1); B.mat(S.s_plaster).tint(250, 246, 236); for (const f of [0.36, 0.66, 0.985]) B.box(px, base + H * f, pz, t + 0.16, base + H * f + 0.35, t + 0.16, c, s, 1, true);
  for (const [ax, az] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) solid.wall(px + (ax * c - az * s) * t, pz + (ax * s + az * c) * t, px + (-az * c - ax * s) * t, pz + (-az * s + ax * c) * t, base - 1, base - 1, y1, y1, 1);
  if (lod < 2) for (const [nx, nz] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const NX = nx * c - nz * s, NZ = nx * s + nz * c, tx = -NZ, tz = NX; for (const [yy, ww, hh, cell] of [[H * 0.74, 0.75, 2.5, 14], [H * 0.45, 0.5, 1.6, 14], [H * 0.9, 0.62, 1.24, 15]] as number[][]) { const u = (cell % 4) / 4, v = 0.75; B.mat(S.a_window).tint(255, 255, 255); const o = t + 0.05; B.quad(px + NX * o - tx * ww, base + yy, pz + NZ * o - tz * ww, px + NX * o + tx * ww, base + yy, pz + NZ * o + tz * ww, px + NX * o + tx * ww, base + yy + hh, pz + NZ * o + tz * ww, px + NX * o - tx * ww, base + yy + hh, pz + NZ * o - tz * ww, NX, 0, NZ, u + 0.004, v + 0.246, u + 0.246, v + 0.004); } }
  // toronysisak: nyolcszögű, törtívű
  const pr: [number, number][] = [[t * 1.32, 0.3], [t * 0.95, 1.0], [t * 0.72, 2.2], [t * 0.4, 6.2], [0.06, 12.5]]; B.mat(S.s_roofgrey).tint(120, 116, 120);
  for (let k = 0; k < 8; k++) { const a0 = ((k + 0.5) * Math.PI) / 4, a1 = ((k + 1.5) * Math.PI) / 4, am = (a0 + a1) / 2; for (let j = 0; j + 1 < pr.length; j++) { const [r, y] = pr[j], [r2, y2] = pr[j + 1], n = Math.hypot(y2 - y, r - r2), C1 = (a: number, r_: number) => { const lx = Math.cos(a) * r_, lz = Math.sin(a) * r_; return [px + lx * c - lz * s, pz + lx * s + lz * c]; }, A = C1(a0, r), D = C1(a1, r), E = C1(a1, r2), F = C1(a0, r2), nn = C1(am, 1); B.quad(A[0], y1 + y, A[1], D[0], y1 + y, D[1], E[0], y1 + y2, E[1], F[0], y1 + y2, F[1], (nn[0] - px) * (y2 - y) / n, (r - r2) / n, (nn[1] - pz) * (y2 - y) / n, 0, y, r * 0.77, y, r2 * 0.77, y2, 0, y2); } }
  B.mat(S.s_metal).tint(235, 200, 90); B.box(px, y1 + 12.4, pz, 0.05, y1 + 14, 0.05, c, s); B.box(px, y1 + 13.3, pz, 0.4, y1 + 13.4, 0.05, c, s, 1, true);
}
function canopy(B: MB, solid: CB, P: number[], m: number, mx: number, mz: number, base: number, ye: number, r: () => number) {
  B.mat(S.s_metal).tint(...((r() < 0.5 ? [230, 230, 232] : [180, 60, 50]) as [number, number, number])); const tr = earcut(P);
  for (const [y, ny] of [[ye + 0.45, 1], [ye, -1]]) { const o = B.n; for (let k = 0; k < m; k++) B.v(P[k * 2], y, P[k * 2 + 1], 0, ny, 0, P[k * 2], P[k * 2 + 1]); for (let k = 0; k < tr.length; k += 3) { const [a, c, d] = [tr[k], tr[k + 1], tr[k + 2]], cr = (P[c * 2] - P[a * 2]) * (P[d * 2 + 1] - P[a * 2 + 1]) - (P[c * 2 + 1] - P[a * 2 + 1]) * (P[d * 2] - P[a * 2]); if (cr * ny < 0) B.t(o + a, o + c, o + d); else B.t(o + a, o + d, o + c); } }
  let acc = 0; for (let k = 0; k < m; k++) { const j = (k + 1) % m, dx = P[j * 2] - P[k * 2], dz = P[j * 2 + 1] - P[k * 2 + 1], L = Math.hypot(dx, dz) || 1; B.quad(P[k * 2], ye, P[k * 2 + 1], P[j * 2], ye, P[j * 2 + 1], P[j * 2], ye + 0.45, P[j * 2 + 1], P[k * 2], ye + 0.45, P[k * 2 + 1], dz / L, 0, -dx / L, acc, 0, acc + L, 0.45); acc += L; const px = lerp(P[k * 2], mx, 0.16), pz = lerp(P[k * 2 + 1], mz, 0.16); B.box(px, base - 0.6, pz, 0.12, ye, 0.12, 1, 0); solid.wall(px - 0.15, pz, px + 0.15, pz, base - 1, base - 1, ye, ye, 1); solid.wall(px, pz - 0.15, px, pz + 0.15, base - 1, base - 1, ye, ye, 1); }
}
function tank(B: MB, solid: CB, x: number, z: number, base: number, ye: number, r: number) {
  B.mat(S.s_metal).tint(226, 228, 230); for (let k = 0; k < 16; k++) { const a = (k * Math.PI) / 8, b = ((k + 1) * Math.PI) / 8, m = (a + b) / 2, x0 = x + Math.cos(a) * r, z0 = z + Math.sin(a) * r, x1 = x + Math.cos(b) * r, z1 = z + Math.sin(b) * r; B.quad(x0, base - 1, z0, x1, base - 1, z1, x1, ye, z1, x0, ye, z0, Math.cos(m), 0, Math.sin(m), a * r, 0, b * r, ye - base); B.tri(x0, ye, z0, x1, ye, z1, x, ye + r * 0.25, z, Math.cos(m) * 0.24, 0.97, Math.sin(m) * 0.24, 0, 0, r * 0.4, 0, 0, r); solid.wall(x0, z0, x1, z1, base - 1, base - 1, ye, ye, 1); }
}

// ==================================================================== kerítések, korlátok
function fences(w: WorldData, GY: (x: number, z: number) => number, list: number[], ox: number, oz: number, lod: number, B: MB, K: MB, LF: MB, solid: CB) {
  const e = w.ext!.a, D = w.extD; const NB: [number, number, number][] = [[150, 168, 128], [168, 150, 112], [190, 160, 110], [140, 160, 120], [176, 172, 156]];
  for (const f of list) {
    const ty = e.ft[f], rv = e.fr[f] / 255, a = e.fs[f], b = e.fs[f + 1], H = FENCE_H[ty] * (ty === 6 || ty === 7 ? 1 : 0.88 + 0.3 * rv); if (lod === 1 && (ty === 2 || ty === 8 || ty === 10)) continue;
    const post = ty === 7 ? 4 : ty === 6 ? 4 : 2.5; let acc = 0;
    for (let i = a; i + 1 < b; i++) {
      const X0 = D.fx[i], Z0 = D.fz[i], X1 = D.fx[i + 1], Z1 = D.fz[i + 1], L = Math.hypot(X1 - X0, Z1 - Z0); if (L < 0.15) continue; const dx = (X1 - X0) / L, dz = (Z1 - Z0) / L, nx = -dz, nz = dx, cnt = Math.max(1, Math.round(L / (lod ? post * 2 : post)));
      let yp = GY(X0, Z0);
      for (let k = 0; k < cnt; k++) {
        const s0 = (k / cnt) * L, s1 = ((k + 1) / cnt) * L, x0 = X0 + dx * s0 - ox, z0 = Z0 + dz * s0 - oz, x1 = X0 + dx * s1 - ox, z1 = Z0 + dz * s1 - oz, y0 = yp, y1 = GY(X0 + dx * s1, Z0 + dz * s1), u0 = acc + s0, u1 = acc + s1, mx = (x0 + x1) / 2, mz = (z0 + z1) / 2, hl = (s1 - s0) / 2; yp = y1;
        const slab = (M: MB, o: number, lo: number, hi: number, us = 1, vs = 1, both = true) => { for (const sd of both ? [1, -1] : [1]) M.quad(x0 + nx * o * sd, y0 + lo, z0 + nz * o * sd, x1 + nx * o * sd, y1 + lo, z1 + nz * o * sd, x1 + nx * o * sd, y1 + hi, z1 + nz * o * sd, x0 + nx * o * sd, y0 + hi, z0 + nz * o * sd, nx * sd, 0, nz * sd, u0 * us, lo * vs, u1 * us, hi * vs, undefined, undefined, undefined, undefined, 190, 255); };
        const cap = (M: MB, o: number, hi: number) => M.quad(x0 + nx * o, y0 + hi, z0 + nz * o, x1 + nx * o, y1 + hi, z1 + nz * o, x1 - nx * o, y1 + hi, z1 - nz * o, x0 - nx * o, y0 + hi, z0 - nz * o, 0, 1, 0, u0, 0, u1, o * 2);
        const pst = (sz: number, h: number, l: number, c: [number, number, number]) => { if (lod === 0 || ty === 7) { B.mat(l).tint(...c); B.box(x0, Math.min(y0, y1) - 0.3, z0, sz, y0 + h, sz, dx, dz); } };
        switch (ty) {
          case 0: { const wc: [number, number, number] = rv < 0.4 ? [205, 200, 190] : rv < 0.7 ? [225, 205, 165] : [170, 160, 150], l = rv < 0.45 ? S.s_plaster2 : rv < 0.75 ? S.s_stone : S.s_concwall; B.mat(l).tint(...wc); slab(B, 0.12, -0.5, 0.5); cap(B, 0.12, 0.5); K.mat(0).tint(rv < 0.5 ? 60 : 96, rv < 0.5 ? 62 : 58, rv < 0.5 ? 66 : 46); slab(K, 0, 0.5, H, 1, 1 / (H - 0.5), false); pst(0.17, H + 0.08, l, wc); break; }
          case 1: { const c: [number, number, number] = rv < 0.35 ? [150, 110, 80] : rv < 0.7 ? [120, 90, 70] : [190, 150, 110]; if (rv < 0.55) { B.mat(S.s_wood).tint(...c); slab(B, 0.025, 0.05, H); } else { K.mat(2).tint(...c); slab(K, 0, 0.08, H, 1, 1 / H, false); } pst(0.06, H + 0.05, S.s_wood, [120, 100, 84]); break; }
          case 2: case 10: { K.mat(1).tint(140, 150, 146); slab(K, 0, 0, H, 1, 1 / H * 1.4, false); pst(0.05, H + 0.1, S.s_concwall, [180, 178, 170]); break; }
          case 3: { const c = WALLC[Math.floor(rv * 15.9)]; B.mat(S.s_plaster2).tint(...c); slab(B, 0.13, -0.5, H); B.mat(S.s_roofbrown).tint(230, 220, 215); cap(B, 0.2, H + 0.05); break; }
          case 4: { LF.mat(3).tint(255, 255, 255); const h2 = H * (0.94 + 0.12 * hash2(f, k)); LF.quad(x0 + nx * 0.36, y0 - 0.1, z0 + nz * 0.36, x1 + nx * 0.36, y1 - 0.1, z1 + nz * 0.36, x1 + nx * 0.3, y1 + h2 * 0.86, z1 + nz * 0.3, x0 + nx * 0.3, y0 + h2 * 0.86, z0 + nz * 0.3, nx, 0.15, nz, u0, 0, u1, H * 0.8, undefined, undefined, undefined, undefined, 120, 230); LF.quad(x0 - nx * 0.36, y0 - 0.1, z0 - nz * 0.36, x1 - nx * 0.36, y1 - 0.1, z1 - nz * 0.36, x1 - nx * 0.3, y1 + h2 * 0.86, z1 - nz * 0.3, x0 - nx * 0.3, y0 + h2 * 0.86, z0 - nz * 0.3, -nx, 0.15, -nz, u0, 0, u1, H * 0.8, undefined, undefined, undefined, undefined, 120, 230); LF.quad(x0 + nx * 0.3, y0 + h2 * 0.86, z0 + nz * 0.3, x1 + nx * 0.3, y1 + h2 * 0.86, z1 + nz * 0.3, x1, y1 + h2, z1, x0, y0 + h2, z0, nx * 0.4, 0.9, nz * 0.4, u0, 0, u1, 0.35); LF.quad(x0 - nx * 0.3, y0 + h2 * 0.86, z0 - nz * 0.3, x1 - nx * 0.3, y1 + h2 * 0.86, z1 - nz * 0.3, x1, y1 + h2, z1, x0, y0 + h2, z0, -nx * 0.4, 0.9, -nz * 0.4, u0, 0, u1, 0.35); break; }
          case 5: { B.mat(S.s_metal).tint(...((rv < 0.4 ? [46, 84, 58] : rv < 0.7 ? [110, 60, 46] : [150, 156, 160]) as [number, number, number])); slab(B, 0.02, 0.05, H, 1.6, 1); pst(0.05, H, S.s_metal, [90, 92, 94]); break; }
          case 6: { // W-szalagkorlát
            B.mat(S.s_plaster, 2).tint(176, 182, 188); const pr: [number, number][] = [[0.02, 0.44], [0.085, 0.5], [0.085, 0.55], [0.03, 0.6], [0.085, 0.65], [0.085, 0.7], [0.02, 0.76]]; const seg = lod ? [[0.06, 0.44], [0.06, 0.76]] as [number, number][] : pr;
            for (let g = 0; g + 1 < seg.length; g++) { const [o0, h0] = seg[g], [o1, h1] = seg[g + 1], sn = clamp((o0 - o1) * 6, -0.8, 0.8); for (const sd of [1, -1]) B.quad(x0 + nx * o0 * sd, y0 + h0, z0 + nz * o0 * sd, x1 + nx * o0 * sd, y1 + h0, z1 + nz * o0 * sd, x1 + nx * o1 * sd, y1 + h1, z1 + nz * o1 * sd, x0 + nx * o1 * sd, y0 + h1, z0 + nz * o1 * sd, nx * sd * 0.8, sn, nz * sd * 0.8, u0, h0, u1, h1); }
            B.mat(S.s_plaster, 2).tint(150, 154, 158); if (lod === 0) B.box(x0, Math.min(y0, y1) - 0.3, z0, 0.03, y0 + 0.74, 0.05, dx, dz); break; }
          case 7: { const c = NB[Math.floor(hash2(f, k + i * 9) * NB.length)], c2 = NB[Math.floor(hash2(f, k + 77 + i * 9) * NB.length)]; B.mat(S.s_concwall).tint(190, 188, 182); slab(B, 0.1, -0.5, 0.5); for (let q = 0; q < 3; q++) { B.mat(S.s_metal).tint(...(q === 1 ? c2 : c)); slab(B, 0.09, 0.5 + q * 0.9, 1.4 + q * 0.9, 1.4, 1); } B.mat(S.s_metal).tint(52, 50, 52); slab(B, 0.16, 3.2, H, 3, 1); cap(B, 0.16, H); B.mat(S.s_concwall).tint(205, 205, 202); B.box(x0, y0 - 0.5, z0, 0.13, y0 + 3.25, 0.16, dx, dz); break; }
          case 8: { K.mat(4).tint(170, 172, 176); slab(K, 0, 0, H, 1 / 1.5, 1 / H, false); break; }
          case 9: { B.mat(S.s_stone).tint(225, 220, 212); slab(B, 0.2, -0.6, H); cap(B, 0.2, H); break; }
        }
        void mx; void mz; void hl; if (lod === 0) solid.wall(x0, z0, x1, z1, y0 - 0.5, y1 - 0.5, y1 + H, y0 + H, ty === 6 ? 3 : ty === 4 || ty === 2 ? 4 : 1);
      }
      acc += L;
    }
  }
}

// ==================================================================== példányosított elemek (fák, oszlopok, táblák…)
/** ütközési sugár típusonként (0: nincs) */
export const INST_R: Record<number, number> = { 0: 0.17, 1: 0.1, 2: 0.24, 3: 0.24, 6: 0.17, 7: 0.05, 8: 0.05, 9: 0.05, 10: 0.06, 11: 0.05, 12: 0.09, 13: 0.05, 15: 0.4, 16: 0.2, 17: 0.12, 18: 0.5, 20: 0.16, 23: 0.16, 27: 0.7, 28: 1.2, 31: 0.5, 32: 1.4, 33: 0.8, 34: 0.4, 36: 0.24, 37: 0.17, 42: 0.32, 44: 0.12, 46: 1.2, 48: 1.6 };
function instances(w: WorldData, T: Terrain, GY: (x: number, z: number) => number, A: Aux, key: number, ox: number, oz: number, CH: number, lod: number, out: number[], wire: number[], B: MB, K: MB, solid: CB) {
  const PH = [8.6, 7];
  if (w.ext) {
    const e = w.ext.a, D = w.extD;
    for (const p of A.point.get(key) ?? []) {
      const k = e.pk[p], x = D.px[p], z = D.pz[p], y = GY(x, z), yaw = e.py[p] / 10000, aux = e.pa[p];
      if (k === 21) { gate(B, K, solid, x - ox, y, z - oz, yaw, aux >> 8, (aux & 255) / 255, lod); continue; }
      const tree = k === 2 || k === 3 || k === 4 || k === 20 || k === 36 || k === 37 || k === 42;
      if (lod === 1 && !tree && k !== 0 && k !== 5 && k !== 6 && k !== 23) continue;
      out.push(x, y - (tree ? 0.08 : 0), z, yaw, tree ? aux / 160 : 1, tree ? hash2(x * 10, z * 10) : aux, k); if (k === 18) out.push(x, y + 0.4, z, yaw, 0.95, hash2(x * 7, z * 7), 19);
    }
    for (const q of A.wire.get(key) ?? []) { // vezetékek
      const a = e.wa[q], b = e.wb[q], tw = e.pk[a] === 5, x0 = D.px[a], z0 = D.pz[a], x1 = D.px[b], z1 = D.pz[b], y0 = GY(x0, z0), y1 = w.dem.h(x1, z1) * 0 + T.height(clamp(x1, ox - 8, ox + CH + 8), clamp(z1, oz - 8, oz + CH + 8)), L = Math.hypot(x1 - x0, z1 - z0), nx = -(z1 - z0) / L, nz = (x1 - x0) / L; if (lod === 1 && !tw) continue;
      const yb = Math.abs(x1 - ox - CH / 2) > CH / 2 + 8 || Math.abs(z1 - oz - CH / 2) > CH / 2 + 8 ? groundApprox(w, x1, z1) : y1;
      const lines: [number, number][] = tw ? [[-6.2, 24], [6.2, 24], [-4.2, 30], [4.2, 30], [0, 34]] : [[-0.62, PH[0] - 0.35], [-0.2, PH[0] - 0.35], [0.2, PH[0] - 0.35], [0.62, PH[0] - 0.35], [0, PH[1]]], sag = tw ? L * 0.028 : 0.35 + L * 0.006, m = tw ? 10 : 6;
      for (const [o, h] of lines) for (let s = 0; s < m; s++) { const t0 = s / m, t1 = (s + 1) / m, f = (t: number) => [x0 + (x1 - x0) * t + nx * o - ox, lerp(y0, yb, t) + h - 4 * sag * t * (1 - t), z0 + (z1 - z0) * t + nz * o - oz]; wire.push(...f(t0), ...f(t1)); }
    }
  }
  // erdők, bozótok, gyümölcsösök
  const st = lod === 0 ? 5.2 : 10.4, r0 = Math.ceil(ox / st), r1 = Math.ceil((ox + CH) / st), q0 = Math.ceil(oz / st), q1 = Math.ceil((oz + CH) / st);
  for (let j = q0; j < q1; j++) for (let i = r0; i < r1; i++) {
    const bi = lod === 0 ? i : i * 2, bj = lod === 0 ? j : j * 2, h1 = hash2(bi, bj, 21), x = bi * 5.2 + (h1 - 0.5) * 4.4, z = bj * 5.2 + (hash2(bi, bj, 22) - 0.5) * 4.4; if (x < ox || x >= ox + CH || z < oz || z >= oz + CH) continue;
    const lu = w.landuse(x, z), g = hash2(bi, bj, 23); let kind = -1, sc = 1;
    if (lu === 2) { if (g < 0.8) { const pine = vnoise(x * 0.004, z * 0.004, 31) > 0.62; kind = pine ? 3 : g < 0.62 ? 2 : g < 0.7 ? 37 : 4; sc = 0.85 + 0.6 * h1; if (kind === 4) sc = 1.1; } }
    else if (lu === 9) { if (g < 0.4) { kind = g < 0.3 ? 4 : 2; sc = 0.5 + 0.5 * h1; } } else if (lu === 7) { if ((bi & 1) === 0 && g < 0.9) { kind = 2; sc = 0.42; } } else if (lu === 10) { if (g < 0.09) { kind = g < 0.06 ? 2 : 42; sc = 1 + 0.4 * h1; } } else if (lu === 1) { if (g < 0.012) { kind = g < 0.006 ? 2 : 4; sc = 0.8 + 0.5 * h1; } } else if (lu === 11) { if (g < 0.06) { kind = 3; sc = 0.7; } }
    if (kind < 0) continue; const y = T.height(x, z); if (T.edrive < (kind === 4 ? 1.6 : 2.6) || T.edge < 1.2) continue;
    out.push(x, y - 0.1, z, h1 * 6.283, sc * (lod === 1 && lu === 2 ? 1.25 : 1), g, kind);
  }
}
const gcache = new WeakMap<WorldData, { t: Terrain; x: number; z: number }>();
/** terepmagasság a chunkon kívül eső ponthoz */
export function groundApprox(w: WorldData, x: number, z: number) { let c = gcache.get(w); if (!c || Math.abs(c.x - x) > 1 || Math.abs(c.z - z) > 1) { c = { t: new Terrain(w, x - 1, z - 1, x + 1, z + 1), x, z }; gcache.set(w, c); } return c.t.height(x, z); }
function gate(B: MB, K: MB, solid: CB, x: number, y: number, z: number, yaw: number, ty: number, rv: number, lod: number) {
  const ux = Math.sin(yaw), uz = Math.cos(yaw), hw = 1.7, H = 1.35 + 0.25 * rv; const wall = ty === 5 || ty === 3, c: [number, number, number] = ty === 1 ? [150, 112, 82] : rv < 0.3 ? [52, 88, 62] : rv < 0.6 ? [64, 60, 60] : rv < 0.8 ? [120, 72, 52] : [170, 172, 174];
  if (wall || rv > 0.72) { B.mat(ty === 1 ? S.s_wood : S.s_metal).tint(...c); B.box(x, y + 0.08, z, hw, y + H, 0.025, ux, uz, 1.5, true); } else { K.mat(ty === 1 ? 2 : 0).tint(...c); K.quad(x - ux * hw, y + 0.1, z - uz * hw, x + ux * hw, y + 0.1, z + uz * hw, x + ux * hw, y + H, z + uz * hw, x - ux * hw, y + H, z - uz * hw, -uz, 0, ux, 0, 0, 3.4, 1); if (lod === 0) { B.mat(S.s_metal).tint(...c); for (const h of [0.1, H - 0.05]) B.box(x, y + h, z, hw, y + h + 0.06, 0.03, ux, uz, 1, true); } }
  if (lod === 0) for (const s of [-1, 1]) { B.mat(ty === 1 || ty === 2 ? S.s_concwall : S.s_plaster2).tint(205, 198, 186); B.box(x + ux * (hw + 0.17) * s, y - 0.4, z + uz * (hw + 0.17) * s, 0.17, y + H + 0.14, 0.17, ux, uz); solid.wall(x + ux * (hw + 0.34) * s, z + uz * (hw + 0.34) * s, x + ux * hw * s, z + uz * hw * s, y - 0.5, y - 0.5, y + H, y + H, 1); }
  if (lod === 0) solid.wall(x - ux * hw, z - uz * hw, x + ux * hw, z + uz * hw, y - 0.5, y - 0.5, y + H, y + H, 1);
}
