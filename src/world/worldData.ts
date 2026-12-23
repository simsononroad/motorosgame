// A sütött világ betöltése. A főszál (minimap, forgalom, útvonal) és a chunk-munkások is ezt használják.
import { loadBundle, undelta, type Bundle } from './bundle';
import { C, type Meta } from './types';
import { clamp } from './noise';
import { SurfStore } from './surface';

export interface RoadAttr { c: number; lanes: number; ow: number; sp: number; s: number; br: number; tu: number; ly: number; lit: number; name: string; ref: string; rb: number; lm: number; steps: number }
export interface Gantry { x: number; z: number; h: number; y: number; wl: number; wr: number; k: number; d: string[]; r: string[]; j: string; own: string }

/** Úthálózat láncokban. Bármely világ (Pécel vagy véletlen pálya) ezt a szerkezetet adja. */
export class RoadNet {
  n = 0; nc = 0;
  cs!: Uint32Array; x!: Float32Array; z!: Float32Array; h!: Float32Array; wl!: Float32Array; wr!: Float32Array; sa!: Uint16Array; s!: Float32Array; chain!: Uint32Array;
  attr: RoadAttr[] = [];
  // térbeli rács a szakaszokhoz
  gx0 = 0; gz0 = 0; gcell = 64; gnx = 0; gnz = 0; gstart!: Uint32Array; gitem!: Uint32Array;
  finish() {
    this.n = this.x.length; this.nc = this.cs.length - 1;
    this.s = new Float32Array(this.n); this.chain = new Uint32Array(this.n);
    let x0 = 1e9, x1 = -1e9, z0 = 1e9, z1 = -1e9;
    for (let c = 0; c < this.nc; c++) {
      let acc = 0;
      for (let i = this.cs[c]; i < this.cs[c + 1]; i++) {
        if (i > this.cs[c]) acc += Math.hypot(this.x[i] - this.x[i - 1], this.z[i] - this.z[i - 1]);
        this.s[i] = acc; this.chain[i] = c;
        if (this.x[i] < x0) x0 = this.x[i]; if (this.x[i] > x1) x1 = this.x[i]; if (this.z[i] < z0) z0 = this.z[i]; if (this.z[i] > z1) z1 = this.z[i];
      }
    }
    const G = this.gcell; this.gx0 = x0 - 1; this.gz0 = z0 - 1; this.gnx = Math.floor((x1 - x0 + 2) / G) + 1; this.gnz = Math.floor((z1 - z0 + 2) / G) + 1;
    const cnt = new Uint32Array(this.gnx * this.gnz + 1);
    const each = (f: (cell: number, i: number) => void) => {
      for (let c = 0; c < this.nc; c++) for (let i = this.cs[c]; i < this.cs[c + 1] - 1; i++) {
        const a = Math.floor((Math.min(this.x[i], this.x[i + 1]) - this.gx0) / G), b = Math.floor((Math.max(this.x[i], this.x[i + 1]) - this.gx0) / G);
        const d = Math.floor((Math.min(this.z[i], this.z[i + 1]) - this.gz0) / G), e = Math.floor((Math.max(this.z[i], this.z[i + 1]) - this.gz0) / G);
        for (let gz = d; gz <= e; gz++) for (let gx = a; gx <= b; gx++) f(gz * this.gnx + gx, i);
      }
    };
    each((k) => { cnt[k + 1]++; });
    for (let i = 1; i < cnt.length; i++) cnt[i] += cnt[i - 1];
    this.gstart = cnt; this.gitem = new Uint32Array(cnt[cnt.length - 1]); const p = cnt.slice();
    each((k, i) => { this.gitem[p[k]++] = i; });
  }
  /** szakaszok (kezdő csúcs) egy téglalapban, ismétlés nélkül */
  query(x0: number, z0: number, x1: number, z1: number, out: number[] = []): number[] {
    const G = this.gcell, a = clamp(Math.floor((x0 - this.gx0) / G), 0, this.gnx - 1), b = clamp(Math.floor((x1 - this.gx0) / G), 0, this.gnx - 1), c = clamp(Math.floor((z0 - this.gz0) / G), 0, this.gnz - 1), d = clamp(Math.floor((z1 - this.gz0) / G), 0, this.gnz - 1);
    const seen = new Set<number>();
    for (let gz = c; gz <= d; gz++) for (let gx = a; gx <= b; gx++) { const k = gz * this.gnx + gx; for (let i = this.gstart[k]; i < this.gstart[k + 1]; i++) seen.add(this.gitem[i]); }
    for (const i of seen) {
      if (Math.max(this.x[i], this.x[i + 1]) < x0 || Math.min(this.x[i], this.x[i + 1]) > x1 || Math.max(this.z[i], this.z[i + 1]) < z0 || Math.min(this.z[i], this.z[i + 1]) > z1) continue;
      out.push(i);
    }
    return out;
  }
  /** legközelebbi szakasz */
  nearest(x: number, z: number, r: number, ok?: (cls: number, a: RoadAttr) => boolean, y?: number): { i: number; t: number; d: number; side: number; h: number } | null {
    let best: any = null;
    for (const i of this.query(x - r, z - r, x + r, z + r)) {
      const a = this.attr[this.sa[i]]; if (ok && !ok(a.c, a)) continue;
      const dx = this.x[i + 1] - this.x[i], dz = this.z[i + 1] - this.z[i], l2 = dx * dx + dz * dz + 1e-9;
      const t = clamp(((x - this.x[i]) * dx + (z - this.z[i]) * dz) / l2, 0, 1), px = this.x[i] + dx * t - x, pz = this.z[i] + dz * t - z, d = Math.hypot(px, pz);
      if (d > r) continue;
      const h = this.h[i] + (this.h[i + 1] - this.h[i]) * t; const cost = d + (y === undefined ? 0 : Math.max(0, Math.abs(h - y) - 1.5) * 4);
      if (!best || cost < best.cost) best = { i, t, d, h, cost, side: dx * (z - this.z[i]) - dz * (x - this.x[i]) > 0 ? 1 : -1 };
    }
    return best;
  }
  /** pont a láncon ívhossznál */
  at(c: number, s: number, o: { x: number; z: number; h: number; ux: number; uz: number; i: number; t: number } = { x: 0, z: 0, h: 0, ux: 0, uz: 1, i: 0, t: 0 }) {
    let a = this.cs[c], b = this.cs[c + 1] - 2; const end = b;
    while (a < b) { const m = (a + b + 1) >> 1; if (this.s[m] <= s) a = m; else b = m - 1; }
    if (a > end) a = end;
    const l = this.s[a + 1] - this.s[a] || 1e-6, t = clamp((s - this.s[a]) / l, 0, 1), dx = this.x[a + 1] - this.x[a], dz = this.z[a + 1] - this.z[a], q = Math.hypot(dx, dz) || 1;
    o.x = this.x[a] + dx * t; o.z = this.z[a] + dz * t; o.h = this.h[a] + (this.h[a + 1] - this.h[a]) * t; o.ux = dx / q; o.uz = dz / q; o.i = a; o.t = t;
    return o;
  }
  len(c: number) { return this.s[this.cs[c + 1] - 1]; }
}

/** terek: burkolt poligonok, tárgyak, domborzati felületek (pumpapálya) */
export interface Squares { pads?: { c: number; o: number[]; h: number[][]; s: number; p: number; t: number[]; k: number; l: number; b: number[] }[]; pts: number[][]; hf: { x: number; z: number; a: number; nx: number; nz: number; st: number; h: number[]; m: number[]; s: number; p: number; t: number[] }[] }
export interface WorldData {
  kind: 'pecel' | 'random'; meta: Meta; net: RoadNet;
  dem: { h: (x: number, z: number) => number };
  landuse: (x: number, z: number) => number;
  roads?: Bundle; bld?: Bundle; ext?: Bundle; extD?: any; gantry: Gantry[]; squares?: Squares; /** sütött útfelület (csempénként) */ surf?: SurfStore;
  chunkBuildings?: (k: number) => [number, number];
}

export async function loadPecel(base: string, need: { ext?: boolean; bld?: boolean; lu?: boolean } = { ext: true, bld: true, lu: true }): Promise<WorldData> {
  const [squares, meta, roads, dem, bld, ext, lu] = await Promise.all([
    fetch(base + 'world/squares.json').then((r) => (r.ok ? r.json() : undefined)).catch(() => undefined),
    fetch(base + 'world/meta.json').then((r) => r.json()), loadBundle(base + 'world/roads.bin'), loadBundle(base + 'world/dem.bin'),
    need.bld ? loadBundle(base + 'world/buildings.bin') : undefined, need.ext ? loadBundle(base + 'world/extras.bin') : undefined, need.lu ? loadBundle(base + 'world/landuse.bin') : undefined]);
  const net = new RoadNet(), a = roads.a;
  net.cs = a.cs; net.x = undelta(a.x); net.z = undelta(a.z); net.h = undelta(a.h); net.wl = Float32Array.from(a.wl, (v: number) => v / 10); net.wr = Float32Array.from(a.wr, (v: number) => v / 10); net.sa = a.sa;
  const K = roads.meta.attr_keys as string[]; net.attr = roads.meta.attr.map((r: any[]) => Object.fromEntries(K.map((k, i) => [k, r[i]])));
  net.finish();
  const D = dem.a.h as Uint16Array, m = dem.meta;
  // bikubikus (Catmull-Rom) mintavétel: sima dombok
  const cr = (p0: number, p1: number, p2: number, p3: number, t: number) => p1 + 0.5 * t * (p2 - p0 + t * (2 * p0 - 5 * p1 + 4 * p2 - p3 + t * (3 * (p1 - p2) + p3 - p0)));
  const h = (x: number, z: number) => {
    const fx = clamp((x - m.x0) / m.step, 1, m.w - 2.001), fz = clamp((z - m.z0) / m.step, 1, m.h - 2.001), ix = fx | 0, iz = fz | 0, tx = fx - ix, tz = fz - iz, w = m.w;
    const r = (j: number) => { const o = j * w + ix; return cr(D[o - 1], D[o], D[o + 1], D[o + 2], tx); };
    return m.base + m.q * cr(r(iz - 1), r(iz), r(iz + 1), r(iz + 2), tz);
  };
  const L = lu?.a.lu as Uint8Array, lm = lu?.meta;
  const landuse = (x: number, z: number) => { if (!L) return 0; const i = Math.floor((x - lm.x0) / lm.px), j = Math.floor((z - lm.z0) / lm.px); return i < 0 || j < 0 || i >= lm.w || j >= lm.h ? 1 : L[j * lm.w + i]; };
  const e = ext?.a; const extD = e && { ...(e.sx ? { sx: undelta(e.sx), sz: undelta(e.sz), sh: undelta(e.sh) } : {}), fx: undelta(e.fx), fz: undelta(e.fz), px: undelta(e.px), pz: undelta(e.pz), wx: undelta(e.wx), wz: undelta(e.wz) };
  return { kind: 'pecel', meta, net, dem: { h }, landuse, roads, bld, ext, extD, gantry: roads.meta.gantry, squares, surf: a.fs ? undefined : new SurfStore(base) };
}
export const RC = C;
