//! Hálóépítő a statikus felületekhez (src/world/meshBuilder.ts)
#[derive(Clone, Default, Debug)] pub struct Mesh { pub pos: Vec<f32>, pub nor: Vec<i8>, pub uv: Vec<f32>, pub info: Vec<u8>, pub ext: Vec<u8>, pub col: Vec<u8>, pub idx: Vec<u32> }
#[derive(Clone, Default)] pub struct MB { pub o: Mesh, pub layer: f64, pub mark: f64, pub lanes: f64, pub mask: f64, pub e0: f64, pub e1: f64, pub e2: f64, pub e3: f64, pub r: f64, pub g: f64, pub b: f64 }
/// JS Uint8Array/Int8Array írás: csonkolás és körbefordulás
#[inline] pub fn u8w(v: f64) -> u8 { v as i64 as u8 }
#[inline] pub fn i8w(v: f64) -> i8 { v as i64 as i8 }
impl MB {
    pub fn new() -> Self { MB { r: 255., g: 255., b: 255., ..Default::default() } }
    pub fn n(&self) -> u32 { (self.o.pos.len() / 3) as u32 }
    pub fn tint(&mut self, r: f64, g: f64, b: f64) -> &mut Self { self.r = r; self.g = g; self.b = b; self }
    pub fn mat(&mut self, layer: i32, mark: i32, lanes: i32, mask: i32) -> &mut Self { self.layer = layer as f64; self.mark = mark as f64; self.lanes = lanes as f64; self.mask = mask as f64; self }
    pub fn m1(&mut self, layer: i32) -> &mut Self { self.mat(layer, 0, 0, 0) }
    pub fn e(&mut self, a: f64, b: f64, c: f64, d: f64) -> &mut Self { self.e0 = a; self.e1 = b; self.e2 = c; self.e3 = d; self }
    pub fn vao(&mut self, x: f64, y: f64, z: f64, nx: f64, ny: f64, nz: f64, u: f64, w: f64, ao: f64) -> u32 {
        let i = self.n(); let o = &mut self.o; o.pos.extend([x as f32, y as f32, z as f32]); o.nor.extend([i8w(nx * 127.), i8w(ny * 127.), i8w(nz * 127.), 0]); o.uv.extend([u as f32, w as f32]);
        o.info.extend([u8w(self.layer), u8w(self.mark), u8w(self.lanes), u8w(self.mask)]); o.ext.extend([u8w(self.e0), u8w(self.e1), u8w(self.e2), u8w(self.e3)]); o.col.extend([u8w(self.r), u8w(self.g), u8w(self.b), u8w(ao)]); i
    }
    pub fn v(&mut self, x: f64, y: f64, z: f64, nx: f64, ny: f64, nz: f64, u: f64, w: f64) -> u32 { self.vao(x, y, z, nx, ny, nz, u, w, 255.) }
    pub fn t(&mut self, a: u32, b: u32, c: u32) { self.o.idx.extend([a, b, c]); }
    /// négyszög p0..p3 körben; `uv`: u0 v0 u1 v1 u2 v2 u3 v3 (v1 a webeshez hasonlóan a második csúcsnál nem számít), `ao`: alsó és felső él
    pub fn quad8(&mut self, p: [f64; 12], n: [f64; 3], uv: [f64; 8], ao: [f64; 2]) {
        let [x0, y0, z0, x1, y1, z1, x2, y2, z2, x3, y3, z3] = p; let [nx, ny, nz] = n; let (ax, ay, az, bx, by, bz) = (x1 - x0, y1 - y0, z1 - z0, x2 - x0, y2 - y0, z2 - z0);
        let s = (ay * bz - az * by) * nx + (az * bx - ax * bz) * ny + (ax * by - ay * bx) * nz;
        let a = self.vao(x0, y0, z0, nx, ny, nz, uv[0], uv[1], ao[0]); let b = self.vao(x1, y1, z1, nx, ny, nz, uv[2], uv[1], ao[0]); let c = self.vao(x2, y2, z2, nx, ny, nz, uv[4], uv[5], ao[1]); let d = self.vao(x3, y3, z3, nx, ny, nz, uv[6], uv[7], ao[1]);
        if s >= 0. { self.t(a, b, c); self.t(a, c, d); } else { self.t(a, c, b); self.t(a, d, c); }
    }
    /// a webes quad alapértékeivel: u2=u1, v2=v1, u3=u0, v3=v1
    pub fn quad(&mut self, p: [f64; 12], n: [f64; 3], uv: [f64; 4]) { let [u0, v0, u1, v1] = uv; self.quad8(p, n, [u0, v0, u1, v1, u1, v1, u0, v1], [255., 255.]); }
    pub fn quad_ao(&mut self, p: [f64; 12], n: [f64; 3], uv: [f64; 4], ao: [f64; 2]) { let [u0, v0, u1, v1] = uv; self.quad8(p, n, [u0, v0, u1, v1, u1, v1, u0, v1], ao); }
    pub fn tri(&mut self, p: [f64; 9], n: [f64; 3], uv: [f64; 6]) {
        let [x0, y0, z0, x1, y1, z1, x2, y2, z2] = p; let [nx, ny, nz] = n; let (ax, ay, az, bx, by, bz) = (x1 - x0, y1 - y0, z1 - z0, x2 - x0, y2 - y0, z2 - z0); let s = (ay * bz - az * by) * nx + (az * bx - ax * bz) * ny + (ax * by - ay * bx) * nz;
        let a = self.v(x0, y0, z0, nx, ny, nz, uv[0], uv[1]); let b = self.v(x1, y1, z1, nx, ny, nz, uv[2], uv[3]); let c = self.v(x2, y2, z2, nx, ny, nz, uv[4], uv[5]); if s >= 0. { self.t(a, b, c) } else { self.t(a, c, b) }
    }
    /// orientált doboz: középpont, féltengelyek, (cos, sin) az y körül
    pub fn boxx(&mut self, cx: f64, y0: f64, cz: f64, hx: f64, y1: f64, hz: f64, c: f64, s: f64, us: f64, bottom: bool, top: bool) {
        let px = |a: f64, b: f64| cx + a * c - b * s; let pz = |a: f64, b: f64| cz + a * s + b * c; let h = y1 - y0;
        for (a0, b0, a1, b1, nx, nz, w) in [(-hx, hz, hx, hz, 0., 1., hx * 2.), (-hx, -hz, hx, -hz, 0., -1., hx * 2.), (hx, -hz, hx, hz, 1., 0., hz * 2.), (-hx, -hz, -hx, hz, -1., 0., hz * 2.)] {
            self.quad8([px(a0, b0), y0, pz(a0, b0), px(a1, b1), y0, pz(a1, b1), px(a1, b1), y1, pz(a1, b1), px(a0, b0), y1, pz(a0, b0)], [nx * c - nz * s, 0., nx * s + nz * c], [0., 0., w * us, h * us, w * us, h * us, 0., h * us], [255., 255.]);
        }
        let mut cap = |y: f64, n: f64| self.quad8([px(-hx, -hz), y, pz(-hx, -hz), px(hx, -hz), y, pz(hx, -hz), px(hx, hz), y, pz(hx, hz), px(-hx, hz), y, pz(-hx, hz)], [0., n, 0.], [0., 0., hx * 2. * us, 0., hx * 2. * us, hz * 2. * us, 0., hz * 2. * us], [255., 255.]);
        if top { cap(y1, 1.) } if bottom { cap(y0, -1.) }
    }
    pub fn bx(&mut self, cx: f64, y0: f64, cz: f64, hx: f64, y1: f64, hz: f64, c: f64, s: f64) { self.boxx(cx, y0, cz, hx, y1, hz, c, s, 1., false, true); }
    pub fn out(self) -> Option<Mesh> { (!self.o.idx.is_empty()).then_some(self.o) }
}
/// egyszerű ütközőháló
#[derive(Clone, Default, Debug)] pub struct CB { pub p: Vec<f32>, pub i: Vec<u32>, pub m: Vec<u8> }
impl CB {
    fn n(&self) -> u32 { (self.p.len() / 3) as u32 }
    pub fn quad(&mut self, p: [f64; 12], mat: u8) { let n = self.n(); self.p.extend(p.map(|v| v as f32)); self.i.extend([n, n + 1, n + 2, n, n + 2, n + 3]); self.m.extend([mat, mat]); }
    pub fn tri(&mut self, p: [f64; 9], mat: u8) { let n = self.n(); self.p.extend(p.map(|v| v as f32)); self.i.extend([n, n + 1, n + 2]); self.m.push(mat); }
    pub fn wall(&mut self, x0: f64, z0: f64, x1: f64, z1: f64, y0: f64, y1: f64, y2: f64, y3: f64, mat: u8) { self.quad([x0, y0, z0, x1, y1, z1, x1, y2, z1, x0, y3, z0], mat); }
}
