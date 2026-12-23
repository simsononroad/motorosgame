//! Testek összerakása kódból (src/game/solid.ts): látható háló és ütközőháló.
use super::collide::View; use crate::world::{earcut::earcut, noise::{hypot3, jround}, types::s as L}; use glam::{DMat4, DQuat, DVec3, EulerRot}; use std::{f64::consts::PI, sync::Arc};
pub type V3 = [f64; 3];
pub mod fx { pub const NONE: u8 = 0; pub const GLOW: u8 = 1; pub const CHEVRON: u8 = 2; pub const HAZARD: u8 = 3; pub const REDWHITE: u8 = 4; pub const CHECK: u8 = 5; pub const BELT: u8 = 7; pub const DISC: u8 = 8; pub const TYRE: u8 = 9; pub const OIL: u8 = 10; pub const MUD: u8 = 11; pub const ICE: u8 = 12; pub const ROCK: u8 = 13; pub const DIRT: u8 = 14; pub const JET: u8 = 15; pub const CLOTH: u8 = 16; pub const CORR: u8 = 17; }
/// anyag: réteg, szín (sRGB), érdesség, fémesség, különleges felület, átlátszóság
#[derive(Clone, Copy, Debug)] pub struct Mt { pub l: i32, pub c: u32, pub r: f64, pub m: f64, pub fx: u8, pub a: f64 }
pub const fn mt(l: i32, c: u32, r: f64, m: f64) -> Mt { Mt { l, c, r, m, fx: 0, a: 1. } }
const fn mx(l: i32, c: u32, r: f64, m: f64, fx: u8) -> Mt { Mt { l, c, r, m, fx, a: 1. } }
pub fn named(n: &str) -> Mt { match n {
    "steel" => mt(L::METAL, 0x9aa0a5, 0.42, 0.85), "dark" => mt(L::METAL, 0x3b3f44, 0.5, 0.7), "galv" => mt(L::METAL, 0xc3c8cb, 0.36, 0.9), "rust" => mt(L::RUST, 0xffffff, 0., 0.25), "yellow" => mt(L::METAL, 0xf0b400, 0.4, 0.15), "red" => mt(L::METAL, 0xc3181c, 0.38, 0.15), "blue" => mt(L::METAL, 0x1d4f9e, 0.4, 0.15), "green" => mt(L::METAL, 0x1f6b45, 0.42, 0.15), "white" => mt(L::METAL, 0xeceeee, 0.45, 0.1), "orange" => mt(L::METAL, 0xff5a10, 0.5, 0.), "black" => mt(L::METAL, 0x17181a, 0.6, 0.1),
    "conc" => mt(L::CONCRETE, 0xffffff, 0., 0.), "concw" => mt(L::CONCWALL, 0xffffff, 0., 0.), "wood" => mt(L::WOOD, 0xd9c3a0, 0., 0.), "ply" => mt(L::WOOD, 0xe6cfa4, 0.7, 0.), "brick" => mt(L::BRICK, 0xffffff, 0., 0.), "stone" => mt(L::STONE, 0xffffff, 0., 0.), "asph" => mt(L::ASPHALT, 0xffffff, 0., 0.), "rubber" => mt(L::BITUMEN, 0x2a2a2c, 0.85, 0.),
    "hazard" => mx(L::METAL, 0xffffff, 0.45, 0.1, 3), "redw" => mx(L::METAL, 0xffffff, 0.45, 0.1, 4), "check" => mx(L::METAL, 0xffffff, 0.5, 0., 5), "chev" => mx(L::METAL, 0x19c8ff, 0.3, 0., 2), "belt" => mx(L::BITUMEN, 0x303236, 0.75, 0., 7), "disc" => mx(L::METAL, 0xd0a21a, 0.4, 0.4, 8), "tyre" => mx(L::BITUMEN, 0x1c1c1d, 0.9, 0., 9), "oil" => mx(L::ASPHALT, 0x0a0a0c, 0.08, 0., 10), "mud" => mx(L::GRAVEL, 0x5b4230, 0.5, 0., 11), "ice" => mx(L::PLASTER, 0xcfe6f2, 0.12, 0., 12), "rock" => mx(L::PLASTER, 0xa5937c, 0.95, 0., 13), "dirt" => mx(L::GRAVEL, 0xb18a62, 0.95, 0., 14), "lamp" => mx(L::METAL, 0xfff1d0, 0.4, 0., 1), "rlamp" => mx(L::METAL, 0xff2a18, 0.4, 0., 1), "glamp" => mx(L::METAL, 0x2dff62, 0.4, 0., 1), "blamp" => mx(L::METAL, 0x2fb6ff, 0.4, 0., 1),
    _ => panic!("ismeretlen anyag: {n}") } }
fn sub(a: V3, b: V3) -> V3 { [a[0] - b[0], a[1] - b[1], a[2] - b[2]] }
fn cross(a: V3, b: V3) -> V3 { [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]] }
fn nrm(a: V3) -> V3 { let l = hypot3(a[0], a[1], a[2]); let l = if l == 0. { 1. } else { l }; [a[0] / l, a[1] / l, a[2] / l] }
/// helyi mátrix: eltolás és YXZ sorrendű forgatás fokban
pub fn local(x: f64, y: f64, z: f64, ry: f64, rx: f64, rz: f64) -> DMat4 { let d = PI / 180.; DMat4::from_rotation_translation(DQuat::from_euler(EulerRot::YXZ, ry * d, rx * d, rz * d), DVec3::new(x, y, z)) }
/// ütközőháló a befoglaló gömbbel
#[derive(Clone, Debug)] pub struct SView { pub v: Arc<View>, pub r: f64, pub c: DVec3 }
#[derive(Clone, Debug)] pub struct Solid { pub p: Vec<f64>, pub n: Vec<f64>, pub c: Vec<u8>, pub m: Vec<u8>, pub i: Vec<u32>, k: [u8; 4], q: [u8; 4], t: DMat4, st: Vec<DMat4> }
impl Default for Solid { fn default() -> Self { Self::new() } }
impl Solid {
    pub fn new() -> Self { let mut s = Solid { p: vec![], n: vec![], c: vec![], m: vec![], i: vec![], k: [255; 4], q: [0; 4], t: DMat4::IDENTITY, st: vec![] }; s.mt("steel"); s }
    pub fn mt(&mut self, n: &str) -> &mut Self { self.mm(named(n)) }
    pub fn mm(&mut self, t: Mt) -> &mut Self { self.k = [(t.c >> 16) as u8, (t.c >> 8) as u8, t.c as u8, jround(t.a * 255.) as u8]; self.q = [t.l as u8, jround(t.r * 255.) as u8, jround(t.m * 255.) as u8, t.fx]; self }
    pub fn push(&mut self, x: f64, y: f64, z: f64, ry: f64, rx: f64, rz: f64) -> &mut Self { self.st.push(self.t); self.t *= local(x, y, z, ry, rx, rz); self }
    pub fn pop(&mut self) -> &mut Self { self.t = self.st.pop().unwrap(); self }
    pub fn vert(&mut self, a: V3, n: V3) -> u32 { let v = self.t.transform_point3(a.into()); self.p.extend([v.x, v.y, v.z]); let n = self.t.transform_vector3(n.into()).normalize_or_zero(); self.n.extend([n.x, n.y, n.z]); self.c.extend(self.k); self.m.extend(self.q); (self.p.len() / 3 - 1) as u32 }
    pub fn quad(&mut self, a: V3, b: V3, c: V3, d: V3) -> &mut Self { let n = nrm(cross(sub(c, a), sub(d, b))); let k = [a, b, c, d].map(|x| self.vert(x, n)); self.i.extend([k[0], k[1], k[2], k[0], k[2], k[3]]); self }
    pub fn tri(&mut self, a: V3, b: V3, c: V3) -> &mut Self { self.tri_n(a, b, c, nrm(cross(sub(b, a), sub(c, a)))) }
    /// háromszög ismert normálissal (nulla területűnél a számított normális csak kerekítési zaj lenne)
    fn tri_n(&mut self, a: V3, b: V3, c: V3, n: V3) -> &mut Self { let k = [a, b, c].map(|x| self.vert(x, n)); self.i.extend(k); self }
    /// téglatest: közép és félméretek, letört éllel
    pub fn bx(&mut self, x: f64, y: f64, z: f64, hx: f64, hy: f64, hz: f64, bev: f64) -> &mut Self {
        let b = bev.min(hx * 0.45).min(hy * 0.45).min(hz * 0.45); let h = [hx, hy, hz]; let c = [x, y, z]; let p = |s: [f64; 3], ax: usize| { let mut o = [0.; 3]; for i in 0..3 { o[i] = c[i] + s[i] * if i == ax { h[i] } else { h[i] - b }; } o };
        for ax in 0..3 { for s in [-1., 1.] { let (u, w) = ((ax + 1) % 3, (ax + 2) % 3); let g = |a: f64, c: f64| { let mut t = [0.; 3]; t[ax] = s; t[u] = a; t[w] = c; p(t, ax) }; if s > 0. { self.quad(g(-1., -1.), g(1., -1.), g(1., 1.), g(-1., 1.)); } else { self.quad(g(-1., 1.), g(1., 1.), g(1., -1.), g(-1., -1.)); } } }
        if b > 0.001 { for ax in 0..3 { let (u, w) = ((ax + 1) % 3, (ax + 2) % 3); for s in [-1., 1.] { for t in [-1., 1.] { let g = |e: f64, f: usize| { let mut q = [0.; 3]; q[ax] = e; q[u] = s; q[w] = t; p(q, f) }; let (a, b, c, d) = (g(-1., u), g(1., u), g(1., w), g(-1., w)); if s * t > 0. { self.quad(a, b, c, d); } else { self.quad(d, c, b, a); } } } }
            for a in [-1., 1.] { for c in [-1., 1.] { for d in [-1., 1.] { let s = [a, c, d]; if a * c * d > 0. { self.tri(p(s, 0), p(s, 1), p(s, 2)); } else { self.tri(p(s, 2), p(s, 1), p(s, 0)); } } } } } self
    }
    pub fn grid(&mut self, r: &[Vec<V3>], flip: bool, closed: bool) -> &mut Self { self.grid_sh(r, flip, closed, None) }
    /// rács felület sima normálisokkal; flip: a másik oldal a külső; sh: soronkénti sötétítés
    pub fn grid_sh(&mut self, r: &[Vec<V3>], flip: bool, closed: bool, sh: Option<&dyn Fn(usize) -> f64>) -> &mut Self {
        let (a, b) = (r.len(), r[0].len()); let mut id = vec![vec![0u32; b]; a];
        for i in 0..a { for j in 0..b { let (i0, i1) = (i.saturating_sub(1), (i + 1).min(a - 1)); let (j0, j1) = if closed { ((j + b - 2) % (b - 1), (j + 1) % (b - 1)) } else { (j.saturating_sub(1), (j + 1).min(b - 1)) }; let mut n = cross(sub(r[i][j1], r[i][j0]), sub(r[i1][j], r[i0][j])); if hypot3(n[0], n[1], n[2]) < 1e-9 { n = [0., 1., 0.]; } n = nrm(n); if flip { n = n.map(|v| -v); } id[i][j] = self.vert(r[i][j], n); if let Some(f) = sh { let k = f(i); let o = self.c.len() - 4; for q in 0..3 { self.c[o + q] = jround(self.c[o + q] as f64 * k) as u8; } } } }
        for i in 0..a - 1 { for j in 0..b - 1 { let (q, w, e, r) = (id[i][j], id[i][j + 1], id[i + 1][j + 1], id[i + 1][j]); self.i.extend(if flip { [q, r, e, q, e, w] } else { [q, w, e, q, e, r] }); } } self
    }
    /// hasáb: (z, y) körvonal az x tengely mentén x0..x1
    pub fn prism(&mut self, p: &[[f64; 2]], x0: f64, x1: f64, caps: bool) -> &mut Self {
        let n = p.len(); for i in 0..n { let (a, b) = (p[i], p[(i + 1) % n]); self.quad([x1, a[1], a[0]], [x0, a[1], a[0]], [x0, b[1], b[0]], [x1, b[1], b[0]]); }
        if caps { let flat: Vec<f64> = p.iter().flatten().copied().collect(); for t in earcut(&flat, &[]).chunks(3) { let (a, b, c) = (t[0], t[1], t[2]); let f = |x: f64, i: usize| [x, p[i][1], p[i][0]]; let (pa, pb, pc) = (p[a], p[b], p[c]); if (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pb[1] - pa[1]) * (pc[0] - pa[0]) > 1e-9 { self.tri_n(f(x0, a), f(x0, b), f(x0, c), [-1., 0., 0.]); self.tri_n(f(x1, c), f(x1, b), f(x1, a), [1., 0., 0.]); } else { self.tri_n(f(x0, c), f(x0, b), f(x0, a), [-1., 0., 0.]); self.tri_n(f(x1, a), f(x1, b), f(x1, c), [1., 0., 0.]); } } } self
    }
    pub fn cyl(&mut self, a: V3, b: V3, r0: f64, r1: f64, seg: usize) -> &mut Self { self.cylc(a, b, r0, r1, seg, true) }
    /// henger vagy csonkakúp két pont között
    pub fn cylc(&mut self, a: V3, b: V3, r0: f64, r1: f64, seg: usize, caps: bool) -> &mut Self {
        let d = nrm(sub(b, a)); let s = if d[1].abs() > 0.9 { [1., 0., 0.] } else { [0., 1., 0.] }; let u = nrm(cross(s, d)); let w = cross(d, u); let ring = |o: V3, r: f64| -> Vec<V3> { (0..=seg).map(|k| { let t = k as f64 / seg as f64 * 2. * PI; let (c, q) = (t.cos(), t.sin()); [o[0] + (u[0] * c + w[0] * q) * r, o[1] + (u[1] * c + w[1] * q) * r, o[2] + (u[2] * c + w[2] * q) * r] }).collect() }; let r = [ring(a, r0), ring(b, r1)]; self.grid(&r, false, true);
        if caps { for (i, o) in [a, b].into_iter().enumerate() { let n = if i == 1 { d } else { d.map(|v| -v) }; let c = self.vert(o, n); let k: Vec<u32> = r[i].iter().map(|p| self.vert(*p, n)).collect(); for q in 0..seg { self.i.extend(if i == 1 { [c, k[q], k[q + 1]] } else { [c, k[q + 1], k[q]] }); } } } self
    }
    pub fn tube(&mut self, p: &[V3], r: f64, seg: usize) -> &mut Self { for i in 0..p.len() - 1 { self.cylc(p[i], p[i + 1], r, r, seg, i == 0 || i + 2 == p.len()); } self }
    pub fn torus(&mut self, c: V3, r0: f64, r: f64, seg: usize, s2: usize) -> &mut Self { self.torusa(c, r0, r, seg, s2, 0., 360.) }
    /// tórusz a z tengely körül, a0..a1 fok között
    pub fn torusa(&mut self, c: V3, r0: f64, r: f64, seg: usize, s2: usize, a0: f64, a1: f64) -> &mut Self { let g: Vec<Vec<V3>> = (0..=seg).map(|i| { let t = (a0 + (a1 - a0) * i as f64 / seg as f64) * PI / 180.; (0..=s2).map(|j| { let u = j as f64 / s2 as f64 * 2. * PI; let q = r0 + r * u.cos(); [c[0] + t.cos() * q, c[1] + t.sin() * q, c[2] + r * u.sin()] }).collect() }).collect(); self.grid(&g, true, true) }
    pub fn ball(&mut self, c: V3, r: f64, seg: usize) -> &mut Self { self.rock(c, r, seg, 0., 1.) }
    /// gömb egyenetlenséggel (szikla)
    pub fn rock(&mut self, c: V3, r: f64, seg: usize, rough: f64, seed: f64) -> &mut Self { let h = |a: f64, b: f64, d: f64| (a * 3.1 + seed).sin() * (b * 2.7 + seed * 1.7).sin() * (d * 3.7 + seed * 0.6).sin() + 0.5 * (a * 6.3 + seed * 2.).sin() * (b * 7.1).sin() * (d * 5.9 + seed).sin(); let m = seg >> 1; let g: Vec<Vec<V3>> = (0..=m).map(|i| { let f = i as f64 / m as f64 * PI; (0..=seg).map(|j| { let t = j as f64 / seg as f64 * 2. * PI; let n = [f.sin() * t.cos(), f.cos(), f.sin() * t.sin()]; let q = r * (1. + rough * h(n[0], n[1], n[2])); [c[0] + n[0] * q, c[1] + n[1] * q, c[2] + n[2] * q] }).collect() }).collect(); self.grid(&g, false, true) }
    pub fn merge(&mut self, b: &Solid) -> &mut Self { let o = (self.p.len() / 3) as u32; self.p.extend(&b.p); self.n.extend(&b.n); self.c.extend(&b.c); self.m.extend(&b.m); self.i.extend(b.i.iter().map(|i| i + o)); self }
    pub fn normals8(&self) -> Vec<i8> { self.n.iter().map(|v| jround(v * 127.) as i8).collect() }
    pub fn pos32(&self) -> Vec<f32> { self.p.iter().map(|v| *v as f32).collect() }
    /// ütközőháló; mat: felszínkód a kerék tapadásához
    pub fn view(&self, mat: u8) -> SView { let p = self.pos32(); let (mut a, mut b) = (DVec3::splat(1e18), DVec3::splat(-1e18)); let at = |q: &[f32]| DVec3::new(q[0] as f64, q[1] as f64, q[2] as f64); for q in p.chunks(3) { a = a.min(at(q)); b = b.max(at(q)); } let c = (a + b) * 0.5; let r = p.chunks(3).map(|q| (at(q) - c).length_squared()).fold(0., f64::max).sqrt(); SView { v: Arc::new(View::new(p, self.i.clone(), vec![mat; self.i.len() / 3])), r, c } }
}
