//! Ütközés: sugár és gömb a pályadarabok, akadályok, járművek és oszlopok ellen (src/game/collide.ts), saját BVH-val
use crate::world::{build::{ground_approx, inst_r, ColMesh}, noise::or, wd::WorldData}; use glam::{DMat4, DVec3}; use std::{collections::HashMap, sync::Arc};
#[derive(Clone, Copy, Debug)] struct Node { lo: [f32; 3], hi: [f32; 3], a: u32, n: u32 } // n>0: levél (a = első), n==0: bal gyerek = saját+1, jobb = a
/// háromszögháló gyorsítófával; `mat` lehet egyetlen elemű (közös anyag)
#[derive(Clone, Debug, Default)] pub struct View { nodes: Vec<Node>, ind: Vec<u32>, pub idx: Vec<u32>, pub pos: Vec<f32>, pub mat: Vec<u8> }
impl View {
    pub fn new(pos: Vec<f32>, idx: Vec<u32>, mat: Vec<u8>) -> Self {
        let nt = idx.len() / 3; let mut bb: Vec<([f32; 3], [f32; 3])> = Vec::with_capacity(nt); for t in idx.chunks_exact(3) { let mut lo = [f32::MAX; 3]; let mut hi = [f32::MIN; 3]; for &v in t { for k in 0..3 { let p = pos[v as usize * 3 + k]; lo[k] = lo[k].min(p); hi[k] = hi[k].max(p); } } bb.push((lo, hi)); }
        let mut v = View { nodes: Vec::with_capacity(nt / 2 + 1), ind: (0..nt as u32).collect(), idx, pos, mat }; if nt > 0 { let mut ind = std::mem::take(&mut v.ind); v.split(&bb, &mut ind, 0); v.ind = ind; } v
    }
    pub fn of(c: ColMesh) -> Self { Self::new(c.pos, c.idx, c.mat) }
    fn split(&mut self, bb: &[([f32; 3], [f32; 3])], ind: &mut [u32], off: u32) {
        let me = self.nodes.len(); let (mut lo, mut hi, mut cl, mut ch) = ([f32::MAX; 3], [f32::MIN; 3], [f32::MAX; 3], [f32::MIN; 3]); for &t in ind.iter() { let b = &bb[t as usize]; for k in 0..3 { lo[k] = lo[k].min(b.0[k]); hi[k] = hi[k].max(b.1[k]); let c = b.0[k] + b.1[k]; cl[k] = cl[k].min(c); ch[k] = ch[k].max(c); } }
        self.nodes.push(Node { lo, hi, a: off, n: ind.len() as u32 }); if ind.len() <= 8 { return; } let ax = (0..3).max_by(|&a, &b| (ch[a] - cl[a]).total_cmp(&(ch[b] - cl[b]))).unwrap(); let mid = ind.len() / 2; let c = |t: u32| bb[t as usize].0[ax] + bb[t as usize].1[ax]; ind.select_nth_unstable_by(mid, |&a, &b| c(a).total_cmp(&c(b)));
        let (l, r) = ind.split_at_mut(mid); self.split(bb, l, off); let ri = self.nodes.len() as u32; self.split(bb, r, off + mid as u32); self.nodes[me].a = ri; self.nodes[me].n = 0;
    }
    #[inline] fn m(&self, t: usize) -> u8 { if self.mat.len() == 1 { self.mat[0] } else { self.mat[t] } }
    #[inline] fn tri(&self, t: usize) -> [f64; 9] { let mut o = [0.; 9]; for k in 0..3 { let i = self.idx[t * 3 + k] as usize * 3; for q in 0..3 { o[k * 3 + q] = self.pos[i + q] as f64; } } o }
    /// legközelebbi metszés `best`-nél közelebb: (t, normális a sugárral szemben, anyag)
    pub fn ray(&self, o: DVec3, d: DVec3, mut best: f64, skip: impl Fn(DVec3) -> bool) -> Option<(f64, DVec3, u8)> {
        if self.nodes.is_empty() { return None; } let iv = [1. / or(d.x, 1e-12), 1. / or(d.y, 1e-12), 1. / or(d.z, 1e-12)]; let oa = [o.x, o.y, o.z]; let mut st = [0u32; 64]; let mut sp = 1; let mut hit = None;
        while sp > 0 { sp -= 1; let ni = st[sp] as usize; let n = &self.nodes[ni]; let (mut t0, mut t1) = (f64::MIN, f64::MAX); for k in 0..3 { let a = (n.lo[k] as f64 - oa[k]) * iv[k]; let b = (n.hi[k] as f64 - oa[k]) * iv[k]; t0 = t0.max(a.min(b)); t1 = t1.min(a.max(b)); } if t1 < 0. || t0 > t1 + 1e-6 || t0 > best { continue; }
            if n.n == 0 { st[sp] = ni as u32 + 1; st[sp + 1] = n.a; sp += 2; continue; }
            for k in n.a..n.a + n.n { let t = self.ind[k as usize] as usize; let p = self.tri(t); let a = DVec3::new(p[0], p[1], p[2]); let e1 = DVec3::new(p[3], p[4], p[5]) - a; let e2 = DVec3::new(p[6], p[7], p[8]) - a; let pv = d.cross(e2); let det = e1.dot(pv); if det > -1e-10 && det < 1e-10 { continue; } let iv = 1. / det; let tv = o - a; let u = tv.dot(pv) * iv; if !(-1e-5..=1.00001).contains(&u) { continue; } let q = tv.cross(e1); let v = d.dot(q) * iv; if v < -1e-5 || u + v > 1.00001 { continue; } let tt = e2.dot(q) * iv; if tt < 0. || tt >= best { continue; } if skip(o + d * tt) { continue; } best = tt; hit = Some((tt, e1.cross(e2), t)); } }
        hit.map(|(t, n, ti)| { let l = 1. / or(n.length(), 1.); (t, n * if n.dot(d) > 0. { -l } else { l }, self.m(ti)) })
    }
    /// gömbbel érintkező háromszögek: (legközelebbi pont, irány, távolság, anyag)
    pub fn sphere(&self, c: DVec3, r: f64, mut f: impl FnMut(DVec3, DVec3, f64, u8)) {
        if self.nodes.is_empty() { return; } let ca = [c.x, c.y, c.z]; let mut st = [0u32; 64]; let mut sp = 1;
        while sp > 0 { sp -= 1; let ni = st[sp] as usize; let n = &self.nodes[ni]; if (0..3).any(|k| n.lo[k] as f64 > ca[k] + r || (n.hi[k] as f64) < ca[k] - r) { continue; } if n.n == 0 { st[sp] = ni as u32 + 1; st[sp + 1] = n.a; sp += 2; continue; }
            for k in n.a..n.a + n.n { let t = self.ind[k as usize] as usize; let p = self.tri(t); let q = closest(c, DVec3::new(p[0], p[1], p[2]), DVec3::new(p[3], p[4], p[5]), DVec3::new(p[6], p[7], p[8])); let d = c - q; let d2 = d.length_squared(); if !(d2 <= r * r) || d2 < 1e-12 { continue; } let l = d2.sqrt(); f(q, d / l, l, self.m(t)); } }
    }
}
fn closest(p: DVec3, a: DVec3, b: DVec3, c: DVec3) -> DVec3 {
    let (ab, ac, ap) = (b - a, c - a, p - a); let (d1, d2) = (ab.dot(ap), ac.dot(ap)); if d1 <= 0. && d2 <= 0. { return a; } let bp = p - b; let (d3, d4) = (ab.dot(bp), ac.dot(bp)); if d3 >= 0. && d4 <= d3 { return b; }
    let vc = d1 * d4 - d3 * d2; if vc <= 0. && d1 >= 0. && d3 <= 0. { return a + ab * (d1 / (d1 - d3)); } let cp = p - c; let (d5, d6) = (ab.dot(cp), ac.dot(cp)); if d6 >= 0. && d5 <= d6 { return c; }
    let vb = d5 * d2 - d1 * d6; if vb <= 0. && d2 >= 0. && d6 <= 0. { return a + ac * (d2 / (d2 - d6)); } let va = d3 * d6 - d5 * d4; if va <= 0. && d4 - d3 >= 0. && d5 - d6 >= 0. { return b + (c - b) * ((d4 - d3) / (d4 - d3 + (d5 - d6))); }
    let dn = 1. / (va + vb + vc); a + ab * (vb * dn) + ac * (vc * dn)
}
/// mozgatható szilárd test (akadály)
#[derive(Clone, Debug)] pub struct ColBody { pub v: Arc<View>, pub m: DMat4, pub inv: DMat4, pub c: DVec3, pub r: f64, pub vel: DVec3, pub ang: DVec3, pub on: bool, pub walls: bool, pub floor: bool, /** kér-e ütközési eseményt */ pub hit: bool, pub tag: usize }
#[derive(Clone, Copy, Debug, Default)] pub struct Hole { pub x: f64, pub z: f64, pub c: f64, pub s: f64, pub hx: f64, pub hz: f64, pub top: f64, pub depth: f64 }
/// doboz alakú jármű; `tag`: a tulajdonos motor sorszáma (0: nincs)
#[derive(Clone, Copy, Debug, Default)] pub struct CarBox { pub x: f64, pub y: f64, pub z: f64, pub c: f64, pub s: f64, pub hx: f64, pub hy: f64, pub hz: f64, pub vx: f64, pub vz: f64, pub on: bool, pub tag: u32 }
#[derive(Clone, Copy, Debug, Default, PartialEq)] pub enum Obj { #[default] None, Body(usize), Box(usize) }
#[derive(Clone, Copy, Debug, Default)] pub struct Hit { pub d: f64, pub n: DVec3, pub mat: u8, pub obj: Obj }
/// `inst`: (pályadarab kulcsa, az oszlop/fa kezdőindexe a példánytömbben)
#[derive(Clone, Copy, Debug, Default)] pub struct Contact { pub n: DVec3, pub depth: f64, pub p: DVec3, pub mat: i32, pub v: DVec3, pub obj: Obj, pub inst: Option<(i64, usize)>, pub soft: bool }
/// egy betöltött pályadarab ütközői
#[derive(Default)] pub struct Cell { pub ox: f64, pub oz: f64, pub lod: i32, pub col: Option<Arc<View>>, pub solid: Option<Arc<View>>, pub inst: Vec<f32>, head: Vec<i32>, next: Vec<i32>, /** ledöntött oszlopok (a megjelenítésnek) */ pub down: Vec<usize> }
impl Cell {
    pub fn new(ox: f64, oz: f64, lod: i32, col: Option<Arc<View>>, solid: Option<Arc<View>>, inst: Vec<f32>) -> Self {
        let m = inst.len() / 7; let (mut head, mut next) = (vec![-1; 1024], vec![-1; m]); for k in 0..m { if inst_r(inst[k * 7 + 6] as i32) == 0. { continue; } let g = |v: f64| (v / 8.).floor().clamp(0., 31.) as usize; let c = g(inst[k * 7 + 2] as f64 - oz) * 32 + g(inst[k * 7] as f64 - ox); next[k] = head[c]; head[c] = k as i32; }
        Cell { ox, oz, lod, col, solid, inst, head, next, down: vec![] }
    }
}
pub fn cell_key(cx: i64, cz: i64) -> i64 { cz * 4096 + cx }
fn pole_h(k: i32) -> f64 { match k { 12 => 0.9, 15 => 1.2, 16 => 1.1, 18 => 0.6, 27 => 1.4, 28 | 31 => 1.0, 32 => 1.2, 33 => 0.9, 34 => 1.1, _ => 7. } }
/// az útdarabok legfeljebb ennyivel lógnak át a szomszéd pályadarabba
const OVER: f64 = 34.;
#[derive(Default)] pub struct Collider { pub w: Option<Arc<WorldData>>, pub cells: HashMap<i64, Cell>, pub floor_y: Option<f64>, pub floor_mat: u8, pub bodies: Vec<ColBody>, pub holes: Vec<Hole>, pub boxes: Vec<CarBox>, pub c: Vec<Contact> }
impl Collider {
    pub fn floor(y: f64, mat: u8) -> Self { Collider { floor_y: Some(y), floor_mat: mat, ..Default::default() } }
    pub fn world(w: Arc<WorldData>) -> Self { Collider { w: Some(w), ..Default::default() } }
    pub fn in_hole(&self, x: f64, y: f64, z: f64) -> bool { self.holes.iter().any(|h| { let (dx, dz) = (x - h.x, z - h.z); let (a, b) = (dx * h.c + dz * h.s, -dx * h.s + dz * h.c); a > -h.hx && a < h.hx && b > -h.hz && b < h.hz && y > h.top - h.depth }) }
    /// a domborzat magassága (burkolat nélkül)
    pub fn ground(&self, x: f64, z: f64) -> f64 { match &self.w { Some(w) => ground_approx(w, x, z), None => self.floor_y.unwrap_or(0.) } }
    fn range(&self, x0: f64, x1: f64, z0: f64, z1: f64) -> Option<[i64; 4]> { let m = &self.w.as_ref()?.meta; let s = m.chunk; let f = |v: f64, o: f64| ((v - o) / s).floor() as i64; Some([f(x0.min(x1) - OVER, m.x0), f(x0.max(x1) + OVER, m.x0), f(z0.min(z1) - OVER, m.z0), f(z0.max(z1) + OVER, m.z0)]) }
    /// legközelebbi találat max távolságon belül; walls: a falakat is nézi (kamerához)
    pub fn ray(&self, o: DVec3, d: DVec3, max: f64, walls: bool) -> Option<Hit> { self.ray_(o, d, max, walls, false) }
    /// találat a puszta terepen és utakon (akadályok, falak, járművek nélkül)
    pub fn ray_w(&self, o: DVec3, d: DVec3, max: f64) -> Option<Hit> { self.ray_(o, d, max, false, true) }
    /// magasság a puszta világon (akadályok, lyukak és járművek nélkül), y fölött up-tól y alatt dn-ig
    pub fn world_y(&self, x: f64, z: f64, y: f64, up: f64, dn: f64) -> Option<f64> { self.ray_(DVec3::new(x, y + up, z), DVec3::NEG_Y, up + dn, false, true).map(|h| y + up - h.d) }
    /// van-e itt betöltött, részletes ütköző
    pub fn solid_at(&self, x: f64, z: f64) -> bool { match &self.w { None => true, Some(w) => { let m = &w.meta; self.cells.get(&cell_key(((x - m.x0) / m.chunk).floor() as i64, ((z - m.z0) / m.chunk).floor() as i64)).is_some_and(|c| c.lod == 0) } } }
    fn ih(&self, raw: bool, x: f64, y: f64, z: f64) -> bool { !raw && self.in_hole(x, y, z) }
    fn ray_(&self, o: DVec3, d: DVec3, max: f64, walls: bool, raw: bool) -> Option<Hit> {
        let mut best = max; let mut out: Option<Hit> = None;
        if let Some(fy) = self.floor_y { if d.y < -1e-6 { let t = (fy - o.y) / d.y; if t >= 0. && t < best && !self.ih(raw, o.x + d.x * t, fy, o.z + d.z * t) { best = t; out = Some(Hit { d: t, n: DVec3::Y, mat: self.floor_mat, obj: Obj::None }); } } }
        if let Some([x0, x1, z0, z1]) = self.range(o.x, o.x + d.x * max, o.z, o.z + d.z * max) { let h = !self.holes.is_empty(); for cz in z0..=z1 { for cx in x0..=x1 { let Some(c) = self.cells.get(&cell_key(cx, cz)) else { continue }; let off = DVec3::new(c.ox, 0., c.oz);
            if let Some(v) = &c.col { if let Some((t, n, mat)) = v.ray(o - off, d, best, |p| h && self.ih(raw, p.x + c.ox, p.y, p.z + c.oz)) { best = t; out = Some(Hit { d: t, n, mat, obj: Obj::None }); } }
            if walls { if let Some(v) = &c.solid { if let Some((t, n, _)) = v.ray(o - off, d, best, |_| false) { best = t; out = Some(Hit { d: t, n, mat: 100, obj: Obj::None }); } } } } } }
        for (i, b) in self.bodies.iter().enumerate() { if raw || !b.on || !(b.floor || walls) { continue; } let c = b.c - o; let t = c.dot(d).min(best).max(0.); if (c - d * t).length_squared() > b.r * b.r { continue; } if let Some((t, n, mat)) = b.v.ray(b.inv.transform_point3(o), b.inv.transform_vector3(d), best, |_| false) { best = t; out = Some(Hit { d: t, n: b.m.transform_vector3(n), mat, obj: Obj::Body(i) }); } }
        for (i, b) in self.boxes.iter().enumerate() { if raw || !b.on { continue; } let (rx, rz) = (o.x - b.x, o.z - b.z); if rx * rx + rz * rz > (max + 11.) * (max + 11.) { continue; } let (mut t0, mut t1, mut ax, mut sg) = (-1e9, 1e9, 0, 0.); let mut s = |o: f64, d: f64, h: f64, a: i32| { if d.abs() < 1e-9 { if o.abs() > h { t1 = -1e9; } return; } let (mut p, mut q, mut g) = ((-h - o) / d, (h - o) / d, -1.); if p > q { std::mem::swap(&mut p, &mut q); g = 1.; } if p > t0 { t0 = p; ax = a; sg = g; } if q < t1 { t1 = q; } };
            s(rx * b.c - rz * b.s, d.x * b.c - d.z * b.s, b.hx, 0); s(o.y - b.y, d.y, b.hy, 1); s(rx * b.s + rz * b.c, d.x * b.s + d.z * b.c, b.hz, 2); if t0 > t1 || t0 < 0. || t0 >= best { continue; } best = t0; out = Some(Hit { d: t0, n: match ax { 0 => DVec3::new(sg * b.c, 0., -sg * b.s), 1 => DVec3::new(0., sg, 0.), _ => DVec3::new(sg * b.s, 0., sg * b.c) }, mat: 10, obj: Obj::Box(i) }); }
        // védőháló: ha egy apró hézagon át alatta egyáltalán nincs semmi, a domborzat magassága tartja meg
        if out.is_none() && self.w.is_some() && d.y < -0.4 && max < 3. { let g = self.ground(o.x, o.z) - 0.12; let t = (g - o.y) / d.y; let tp = t.max(0.); if t >= -0.6 / -d.y && t < max && !self.ih(raw, o.x + d.x * tp, g, o.z + d.z * tp) && self.ray(DVec3::new(o.x, o.y.max(g + 0.3), o.z), DVec3::NEG_Y, 70., false).is_none() { out = Some(Hit { d: tp, n: DVec3::Y, mat: 2, obj: Obj::None }); } }
        out
    }
    /// gömb érintkezései falakkal, akadályokkal, oszlopokkal, járművekkel → self.c
    pub fn sphere(&mut self, p: DVec3, r: f64, me: u32) {
        let mut out = std::mem::take(&mut self.c); out.clear(); let holes = !self.holes.is_empty(); let full = |o: &Vec<Contact>| o.len() >= 48;
        if let Some([x0, x1, z0, z1]) = self.range(p.x - r, p.x + r, p.z - r, p.z + r) { for cz in z0..=z1 { for cx in x0..=x1 { let key = cell_key(cx, cz); let Some(c) = self.cells.get(&key) else { continue }; let off = DVec3::new(c.ox, 0., c.oz);
            if let Some(v) = &c.solid { v.sphere(p - off, r, |q, n, d, m| if !full(&out) { out.push(Contact { n, depth: r - d, p: q + off, mat: 100 + m as i32, ..Default::default() }) }); }
            if !c.inst.is_empty() && c.lod == 0 { let g = |v: f64| (v / 8.).floor() as i64; for j in g(p.z - c.oz - 1.6).max(0)..=g(p.z - c.oz + 1.6).min(31) { for i in g(p.x - c.ox - 1.6).max(0)..=g(p.x - c.ox + 1.6).min(31) { let mut k = c.head[(j * 32 + i) as usize]; while k >= 0 { let o = k as usize * 7; k = c.next[k as usize]; let f = |q: usize| c.inst[o + q] as f64; let sc = f(4); if sc <= 0. { continue; } let kd = f(6) as i32; let rr = inst_r(kd) * sc; let (dx, dz) = (p.x - f(0), p.z - f(2)); let d2 = dx * dx + dz * dz; let s = rr + r; if d2 > s * s || p.y - r > f(1) + pole_h(kd) * sc { continue; } if holes && self.in_hole(f(0), f(1), f(2)) { continue; } let l = or(d2.sqrt(), 1e-4); if !full(&out) { out.push(Contact { n: DVec3::new(dx / l, 0., dz / l), depth: s - l, p: DVec3::new(p.x - (dx / l) * r, p.y, p.z - (dz / l) * r), mat: 101, inst: Some((key, o)), soft: rr <= 0.065, ..Default::default() }); } } } } } } } }
        for (i, b) in self.bodies.iter().enumerate() { if !b.on || !b.walls || (p - b.c).length_squared() > (r + b.r) * (r + b.r) { continue; } b.v.sphere(b.inv.transform_point3(p), r, |q, n, d, m| if !full(&out) { let w = b.m.transform_point3(q); let rel = w - b.m.w_axis.truncate(); out.push(Contact { n: b.m.transform_vector3(n), depth: r - d, p: w, mat: m as i32, v: b.vel + b.ang.cross(rel), obj: Obj::Body(i), ..Default::default() }); }); }
        for (i, b) in self.boxes.iter().enumerate() { if !b.on || (me != 0 && b.tag == me) { continue; } let (rx, rz) = (p.x - b.x, p.z - b.z); if rx * rx + rz * rz > 150. { continue; } let l = DVec3::new(rx * b.c - rz * b.s, p.y - b.y, rx * b.s + rz * b.c); let h = DVec3::new(b.hx, b.hy, b.hz); let q = l.clamp(-h, h); let mut d = l - q; let d2 = d.length_squared(); if d2 > r * r { continue; } let sg = |v: f64| if v < 0. { -1. } else { 1. }; let dep;
            if d2 < 1e-9 { let (ex, ez) = (b.hx - l.x.abs(), b.hz - l.z.abs()); if ex < ez { d = DVec3::new(sg(l.x), 0., 0.); dep = ex + r; } else { d = DVec3::new(0., 0., sg(l.z)); dep = ez + r; } } else { let k = d2.sqrt(); d /= k; dep = r - k; }
            if !full(&out) { out.push(Contact { n: DVec3::new(d.x * b.c + d.z * b.s, d.y, -d.x * b.s + d.z * b.c), depth: dep, p: DVec3::new(b.x + q.x * b.c + q.z * b.s, b.y + q.y, b.z - q.x * b.s + q.z * b.c), mat: 110, v: DVec3::new(b.vx, 0., b.vz), obj: Obj::Box(i), ..Default::default() }); } }
        self.c = out;
    }
    /// oszlop kidöntése
    pub fn knock(&mut self, key: i64, o: usize) { if let Some(c) = self.cells.get_mut(&key) { c.inst[o + 4] = 0.; c.down.push(o); } }
    /// felület sebessége egy pontban
    pub fn surf_vel(&self, o: Obj, p: DVec3) -> DVec3 { match o { Obj::None => DVec3::ZERO, Obj::Body(i) => { let b = &self.bodies[i]; b.vel + b.ang.cross(p - b.m.w_axis.truncate()) } Obj::Box(i) => DVec3::new(self.boxes[i].vx, 0., self.boxes[i].vz) } }
}
