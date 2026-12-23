// Növekvő típusos tömbökbe író hálóépítő a statikus felületekhez.
export class MB {
  n = 0; m = 0; cap = 0; icap = 0;
  pos!: Float32Array; nor!: Int8Array; uv!: Float32Array; info!: Uint8Array; ext!: Uint8Array; col!: Uint8Array; idx!: Uint32Array;
  // aktuális állapot
  layer = 0; mark = 0; lanes = 0; mask = 0; e0 = 0; e1 = 0; e2 = 0; e3 = 0; r = 255; g = 255; b = 255;
  constructor(v = 4096) { this.grow(v); this.growI(v * 2); }
  private grow(c: number) {
    const f = (T: any, k: number, o?: any) => { const a = new T(c * k); if (o) a.set(o); return a; };
    this.pos = f(Float32Array, 3, this.pos); this.nor = f(Int8Array, 4, this.nor); this.uv = f(Float32Array, 2, this.uv); this.info = f(Uint8Array, 4, this.info); this.ext = f(Uint8Array, 4, this.ext); this.col = f(Uint8Array, 4, this.col); this.cap = c;
  }
  private growI(c: number) { const a = new Uint32Array(c); if (this.idx) a.set(this.idx); this.idx = a; this.icap = c; }
  tint(r: number, g: number, b: number) { this.r = r; this.g = g; this.b = b; return this; }
  mat(layer: number, mark = 0, lanes = 0, mask = 0) { this.layer = layer; this.mark = mark; this.lanes = lanes; this.mask = mask; return this; }
  v(x: number, y: number, z: number, nx: number, ny: number, nz: number, u: number, w: number, ao = 255): number {
    if (this.n >= this.cap) this.grow(this.cap * 2);
    const i = this.n++, a = i * 3, q = i * 4;
    this.pos[a] = x; this.pos[a + 1] = y; this.pos[a + 2] = z; this.nor[q] = nx * 127; this.nor[q + 1] = ny * 127; this.nor[q + 2] = nz * 127; this.uv[i * 2] = u; this.uv[i * 2 + 1] = w;
    this.info[q] = this.layer; this.info[q + 1] = this.mark; this.info[q + 2] = this.lanes; this.info[q + 3] = this.mask; this.ext[q] = this.e0; this.ext[q + 1] = this.e1; this.ext[q + 2] = this.e2; this.ext[q + 3] = this.e3;
    this.col[q] = this.r; this.col[q + 1] = this.g; this.col[q + 2] = this.b; this.col[q + 3] = ao; return i;
  }
  t(a: number, b: number, c: number) { if (this.m + 3 > this.icap) this.growI(this.icap * 2); this.idx[this.m++] = a; this.idx[this.m++] = b; this.idx[this.m++] = c; }
  /** négyszög p0..p3 körben; a körüljárást a megadott normálhoz igazítja */
  quad(x0: number, y0: number, z0: number, x1: number, y1: number, z1: number, x2: number, y2: number, z2: number, x3: number, y3: number, z3: number, nx: number, ny: number, nz: number, u0: number, v0: number, u1: number, v1: number, u2 = u1, v2 = v1, u3 = u0, v3 = v1, ao0 = 255, ao1 = 255) {
    const ax = x1 - x0, ay = y1 - y0, az = z1 - z0, bx = x2 - x0, by = y2 - y0, bz = z2 - z0;
    const s = (ay * bz - az * by) * nx + (az * bx - ax * bz) * ny + (ax * by - ay * bx) * nz;
    const a = this.v(x0, y0, z0, nx, ny, nz, u0, v0, ao0), b = this.v(x1, y1, z1, nx, ny, nz, u1, v0 === v1 ? v0 : v0, ao0), c = this.v(x2, y2, z2, nx, ny, nz, u2, v2, ao1), d = this.v(x3, y3, z3, nx, ny, nz, u3, v3, ao1);
    if (s >= 0) { this.t(a, b, c); this.t(a, c, d); } else { this.t(a, c, b); this.t(a, d, c); }
  }
  tri(x0: number, y0: number, z0: number, x1: number, y1: number, z1: number, x2: number, y2: number, z2: number, nx: number, ny: number, nz: number, u0: number, v0: number, u1: number, v1: number, u2: number, v2: number) {
    const ax = x1 - x0, ay = y1 - y0, az = z1 - z0, bx = x2 - x0, by = y2 - y0, bz = z2 - z0, s = (ay * bz - az * by) * nx + (az * bx - ax * bz) * ny + (ax * by - ay * bx) * nz;
    const a = this.v(x0, y0, z0, nx, ny, nz, u0, v0), b = this.v(x1, y1, z1, nx, ny, nz, u1, v1), c = this.v(x2, y2, z2, nx, ny, nz, u2, v2);
    if (s >= 0) this.t(a, b, c); else this.t(a, c, b);
  }
  /** orientált doboz: középpont, féltengelyek, forgatás (cos,sin) az y körül; alj opcionális */
  box(cx: number, y0: number, cz: number, hx: number, y1: number, hz: number, c: number, s: number, us = 1, bottom = false, top = true) {
    const px = (a: number, b: number) => cx + a * c - b * s, pz = (a: number, b: number) => cz + a * s + b * c, h = y1 - y0;
    const f = (a0: number, b0: number, a1: number, b1: number, nx: number, nz: number, w: number) => this.quad(px(a0, b0), y0, pz(a0, b0), px(a1, b1), y0, pz(a1, b1), px(a1, b1), y1, pz(a1, b1), px(a0, b0), y1, pz(a0, b0), nx * c - nz * s, 0, nx * s + nz * c, 0, 0, w * us, h * us, w * us, h * us, 0, h * us);
    f(-hx, hz, hx, hz, 0, 1, hx * 2); f(-hx, -hz, hx, -hz, 0, -1, hx * 2); f(hx, -hz, hx, hz, 1, 0, hz * 2); f(-hx, -hz, -hx, hz, -1, 0, hz * 2);
    const cap = (y: number, n: number) => this.quad(px(-hx, -hz), y, pz(-hx, -hz), px(hx, -hz), y, pz(hx, -hz), px(hx, hz), y, pz(hx, hz), px(-hx, hz), y, pz(-hx, hz), 0, n, 0, 0, 0, hx * 2 * us, 0, hx * 2 * us, hz * 2 * us, 0, hz * 2 * us);
    if (top) cap(y1, 1); if (bottom) cap(y0, -1);
  }
  out() { return this.m ? { pos: this.pos.slice(0, this.n * 3), nor: this.nor.slice(0, this.n * 4), uv: this.uv.slice(0, this.n * 2), info: this.info.slice(0, this.n * 4), ext: this.ext.slice(0, this.n * 4), col: this.col.slice(0, this.n * 4), idx: this.idx.slice(0, this.m) } : null; }
}
/** egyszerű ütközőháló */
export class CB {
  p: number[] = []; i: number[] = []; m: number[] = [];
  quad(x0: number, y0: number, z0: number, x1: number, y1: number, z1: number, x2: number, y2: number, z2: number, x3: number, y3: number, z3: number, mat: number) { const n = this.p.length / 3; this.p.push(x0, y0, z0, x1, y1, z1, x2, y2, z2, x3, y3, z3); this.i.push(n, n + 1, n + 2, n, n + 2, n + 3); this.m.push(mat, mat); }
  tri(x0: number, y0: number, z0: number, x1: number, y1: number, z1: number, x2: number, y2: number, z2: number, mat: number) { const n = this.p.length / 3; this.p.push(x0, y0, z0, x1, y1, z1, x2, y2, z2); this.i.push(n, n + 1, n + 2); this.m.push(mat); }
  wall(x0: number, z0: number, x1: number, z1: number, y0: number, y1: number, y2: number, y3: number, mat: number) { this.quad(x0, y0, z0, x1, y1, z1, x1, y2, z1, x0, y3, z0, mat); }
}
