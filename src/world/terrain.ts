// Terepmagasság egy területre: domborzat + utakhoz illesztés ("kúpos" korlát: bevágás/töltés rézsűvel) + vizek.
import { C, isDrive } from './types';
import { clamp, fbm, smooth } from './noise';
import type { WorldData } from './worldData';

const FLAT = [6, 6, 5, 4.6, 4.4, 4, 4, 3.6, 1.6, 1.4, 0.8, 0.8, 1, 5, 4.5, 2.2, 2.2, 0.6, 1.2];
const SLOPE = [0.52, 0.52, 0.5, 0.45, 0.42, 0.4, 0.38, 0.38, 0.4, 0.5, 0.7, 0.6, 0.5, 0.52, 0.5, 0.7, 0.7, 0.8, 0.6];
const BIN = 16;
export class Terrain {
  /** hidak pályalemeze: a talaj nem nőhet föléjük */
  deck: number[] = []; segs: number[]; bx: number; bz: number; nx: number; nz: number; bins: number[][]; water: { x: Float32Array; z: Float32Array; y: number; x0: number; x1: number; z0: number; z1: number }[] = [];
  constructor(public w: WorldData, x0: number, z0: number, x1: number, z1: number) {
    const R = 46, N = w.net; this.segs = [];
    for (const i of N.query(x0 - R, z0 - R, x1 + R, z1 + R)) { const a = N.attr[N.sa[i]]; if (a.tu || a.c === C.shore) continue; if (a.br && a.ly > 0) { if (a.c <= C.light_rail) this.deck.push(i); continue; } this.segs.push(i); }
    this.bx = x0 - 8; this.bz = z0 - 8; this.nx = Math.ceil((x1 - x0 + 16) / BIN); this.nz = Math.ceil((z1 - z0 + 16) / BIN); this.bins = Array.from({ length: this.nx * this.nz }, () => []);
    for (const i of this.segs) {
      const ax = Math.min(N.x[i], N.x[i + 1]) - R, bx = Math.max(N.x[i], N.x[i + 1]) + R, az = Math.min(N.z[i], N.z[i + 1]) - R, bz = Math.max(N.z[i], N.z[i + 1]) + R;
      const dx = N.x[i + 1] - N.x[i], dz = N.z[i + 1] - N.z[i], l2 = dx * dx + dz * dz + 1e-9, rr = R + BIN * 0.71;
      for (let gz = Math.max(0, Math.floor((az - this.bz) / BIN)); gz <= Math.min(this.nz - 1, Math.floor((bz - this.bz) / BIN)); gz++) for (let gx = Math.max(0, Math.floor((ax - this.bx) / BIN)); gx <= Math.min(this.nx - 1, Math.floor((bx - this.bx) / BIN)); gx++) {
        const mx = this.bx + (gx + 0.5) * BIN, mz = this.bz + (gz + 0.5) * BIN, t = clamp(((mx - N.x[i]) * dx + (mz - N.z[i]) * dz) / l2, 0, 1);
        const ex = N.x[i] + dx * t - mx, ez = N.z[i] + dz * t - mz; if (ex * ex + ez * ez < rr * rr) this.bins[gz * this.nx + gx].push(i);
      }
    }
    if (w.ext) {
      const e = w.ext.a, D = w.extD;
      for (let k = 0; k < e.wh.length; k++) {
        const a = e.ws[k], b = e.ws[k + 1]; let ax = 1e9, bx = -1e9, az = 1e9, bz = -1e9;
        for (let i = a; i < b; i++) { ax = Math.min(ax, D.wx[i]); bx = Math.max(bx, D.wx[i]); az = Math.min(az, D.wz[i]); bz = Math.max(bz, D.wz[i]); }
        if (ax > x1 + 14 || bx < x0 - 14 || az > z1 + 14 || bz < z0 - 14) continue;
        this.water.push({ x: D.wx.subarray(a, b), z: D.wz.subarray(a, b), y: e.wh[k], x0: ax, x1: bx, z0: az, z1: bz });
      }
    }
  }
  private cd = new Float64Array(400); private ci = new Int32Array(400); private ch = new Float64Array(400); private cs = new Float64Array(400);
  /** legutóbbi lekérdezés: távolság a legközelebbi út szélétől és osztálya */
  edge = 99; ecls = -1; edrive = 99;
  height(x: number, z: number): number {
    const w = this.w, N = w.net; let h = w.dem.h(x, z);
    const gx = clamp(Math.floor((x - this.bx) / BIN), 0, this.nx - 1), gz = clamp(Math.floor((z - this.bz) / BIN), 0, this.nz - 1), bin = this.bins[gz * this.nx + gx];
    let n = 0, cap = 1e9; this.edge = 99; this.ecls = -1; this.edrive = 99;
    for (let k = 0; k < bin.length && n < 399; k++) {
      const i = bin[k], x0 = N.x[i], z0 = N.z[i], dx = N.x[i + 1] - x0, dz = N.z[i + 1] - z0, l2 = dx * dx + dz * dz + 1e-9;
      let t = ((x - x0) * dx + (z - z0) * dz) / l2; t = t < 0 ? 0 : t > 1 ? 1 : t;
      const ex = x0 + dx * t - x, ez = z0 + dz * t - z, d = Math.sqrt(ex * ex + ez * ez), right = dx * (z - z0) - dz * (x - x0) > 0;
      const c = N.attr[N.sa[i]].c, hw = right ? N.wr[i] : N.wl[i], e = d - hw; if (e > 44) continue;
      if (e < this.edge) { this.edge = e; this.ecls = c; } if (isDrive(c)) { if (e < this.edrive) this.edrive = e; if (e < 7) cap = Math.min(cap, N.h[i] + (N.h[i + 1] - N.h[i]) * t - 0.1 + Math.max(0, e - 3.4) * 0.55); }
      const f = e - FLAT[c];
      this.cd[n] = f > 0 ? f : -1 + 0.01 * e; this.cs[n] = SLOPE[c]; this.ci[n] = c;
      this.ch[n] = N.h[i] + (N.h[i + 1] - N.h[i]) * t - (c === C.stream ? 1.0 : c >= 15 && c <= 16 ? 0.62 : c >= 10 && c <= 12 ? 0.06 : 0.13); n++;
    }
    // mikrodomborzat a nyílt terepen
    const far = smooth(5, 26, this.edge); if (far > 0) h += (fbm(x * 0.045, z * 0.045, 3, 7) - 0.5) * 1.1 * far + (fbm(x * 0.21, z * 0.21, 2, 3) - 0.5) * 0.24 * far;
    // közeliek utoljára (beszúrásos rendezés, kis n)
    for (let a = 1; a < n; a++) {
      const d = this.cd[a], hh = this.ch[a], s = this.cs[a]; let b = a - 1;
      while (b >= 0 && this.cd[b] < d) { this.cd[b + 1] = this.cd[b]; this.ch[b + 1] = this.ch[b]; this.cs[b + 1] = this.cs[b]; b--; }
      this.cd[b + 1] = d; this.ch[b + 1] = hh; this.cs[b + 1] = s;
    }
    for (let a = 0; a < n; a++) { const s = Math.max(0, this.cd[a]) * this.cs[a], lo = this.ch[a] - s, up = this.ch[a] + s; if (h < lo) h = lo; else if (h > up) h = up; } if (h > cap) h = cap; // az úttest fölé sosem nőhet
    for (const i of this.deck) {
      const x0 = N.x[i], z0 = N.z[i], dx = N.x[i + 1] - x0, dz = N.z[i + 1] - z0, l2 = dx * dx + dz * dz + 1e-9, t = clamp(((x - x0) * dx + (z - z0) * dz) / l2, 0, 1), ex = x0 + dx * t - x, ez = z0 + dz * t - z; if (ex * ex + ez * ez > 625) continue; const right = dx * (z - z0) - dz * (x - x0) > 0, e = Math.sqrt(ex * ex + ez * ez) - (right ? N.wr[i] : N.wl[i]); if (e > 4.5) continue;
      const y = N.h[i] + (N.h[i + 1] - N.h[i]) * t - 0.55 + Math.max(0, e - 1.2) * 0.5; if (h > y) h = y; if (y - h < 2.6 && e < this.edge) { this.edge = e; this.ecls = N.attr[N.sa[i]].c; }
    }
    for (const q of this.water) {
      if (x < q.x0 - 12 || x > q.x1 + 12 || z < q.z0 - 12 || z > q.z1 + 12) continue;
      let ins = false, dm = 1e9; const m = q.x.length;
      for (let i = 0, j = m - 1; i < m; j = i++) {
        const xi = q.x[i], zi = q.z[i], xj = q.x[j], zj = q.z[j]; if (zi > z !== zj > z && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi) ins = !ins;
        const dx = xj - xi, dz = zj - zi, t = clamp(((x - xi) * dx + (z - zi) * dz) / (dx * dx + dz * dz + 1e-9), 0, 1), d = Math.hypot(xi + dx * t - x, zi + dz * t - z); if (d < dm) dm = d;
      }
      if (this.edrive < 1.5) continue;
      if (ins) h = Math.min(h, q.y - 0.25 - Math.min(1.6, dm * 0.3)); else if (dm < 12) { const k = 1 - dm / 12; h = h * (1 - k) + Math.max(h, q.y + 0.18) * k; if (dm < 5) h = Math.max(h, q.y + 0.1); }
    }
    return h > cap ? cap : h;
  }
}
