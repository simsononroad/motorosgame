//! Útgráf, útvonaltervezés és sima pályavonal (src/world/graph.ts)
use super::{noise::{hypot, jround, or}, types::{c, is_drive}, wd::WorldData};
use std::collections::{BTreeSet, HashMap, HashSet};
#[derive(Clone, Debug)] pub struct GEdge { pub a: usize, pub b: usize, pub c: usize, pub i0: usize, pub i1: usize, pub len: f64, pub cls: i32, pub ow: i32 }
#[derive(Clone, Debug, Default)] pub struct GNode { pub x: f64, pub z: f64, pub h: f64, pub e: Vec<usize> }
#[derive(Clone, Copy, Debug, Default, PartialEq)] pub struct PathPt { pub x: f64, pub z: f64, pub h: f64, pub wl: f64, pub wr: f64, pub cls: i32, pub sp: f64, pub c: usize, pub ow: i32 }
#[derive(Clone, Copy, Debug, PartialEq)] pub struct Leg { pub e: usize, pub f: bool }
fn pen(k: i32) -> f64 { match k { c::MOTORWAY => 0.62, c::TRUNK => 0.68, c::PRIMARY => 0.8, c::SECONDARY => 0.85, c::TERTIARY => 0.92, c::UNCLASSIFIED => 1.05, c::RESIDENTIAL => 1.15, c::LIVING_STREET => 1.4, c::SERVICE => 1.9, c::TRACK => 2.4, c::RAMP => 0.8, c::LINK => 0.9, _ => 1.5 } }
#[derive(Default)] pub struct Graph { pub nodes: Vec<GNode>, pub edges: Vec<GEdge>, pub by_chain: HashMap<usize, Vec<usize>> }
#[derive(Default)] pub struct RouteOpt<'a> { pub free: bool, pub avoid: Option<&'a HashSet<usize>>, pub cost: Option<&'a dyn Fn(&GEdge) -> f64> }
impl Graph {
    pub fn new(w: &WorldData) -> Self {
        let n = &w.net; let mut g = Graph::default(); let mut at: HashMap<(usize, usize), usize> = HashMap::new(); let mut cut: HashMap<usize, BTreeSet<usize>> = HashMap::new();
        let nd = |i: usize| GNode { x: n.px(i), z: n.pz(i), h: n.ph(i), e: vec![] }; let drv = |i: usize| is_drive(n.at_of(i).c);
        if let Some(b) = &w.roads { let (js, jc, jk) = (&b.a["js"], &b.a["jc"], &b.a["jk"]);
            for j in 0..js.len().saturating_sub(1) { let r = js.get(j) as usize..js.get(j + 1) as usize; let mut id = None; for q in r.clone() { let (c, k) = (jc.get(q) as usize, jk.get(q) as usize); if !drv(n.cs[c] as usize + k) { continue; } if id.is_none() { id = at.get(&(c, k)).copied(); } }
                for q in r { let (c, k) = (jc.get(q) as usize, jk.get(q) as usize); let i = n.cs[c] as usize + k; if !drv(i) { continue; } let nn = *id.get_or_insert_with(|| { g.nodes.push(nd(i)); g.nodes.len() - 1 }); at.insert((c, k), nn); cut.entry(c).or_default().insert(k); } } }
        for c in 0..n.nc { let (i0, i1) = (n.cs[c] as usize, n.cs[c + 1] as usize - 1); if !drv(i0) { continue; } let mut ks: Vec<usize> = cut.get(&c).map(|s| s.iter().copied().collect()).unwrap_or_default();
            if ks.first() != Some(&0) { ks.insert(0, 0); at.insert((c, 0), g.nodes.len()); g.nodes.push(nd(i0)); } if ks.last() != Some(&(i1 - i0)) { ks.push(i1 - i0); at.insert((c, i1 - i0), g.nodes.len()); g.nodes.push(nd(i1)); }
            let mut l = vec![]; for q in 0..ks.len() - 1 { let (p0, p1) = (i0 + ks[q], i0 + ks[q + 1]); let e = GEdge { a: at[&(c, ks[q])], b: at[&(c, ks[q + 1])], c, i0: p0, i1: p1, len: n.s[p1] as f64 - n.s[p0] as f64, cls: n.at_of(p0).c, ow: n.at_of(p0).ow }; let id = g.edges.len(); g.nodes[e.a].e.push(id); g.nodes[e.b].e.push(id); g.edges.push(e); l.push(id); } g.by_chain.insert(c, l); }
        g
    }
    pub fn edge_at(&self, w: &WorldData, i: usize) -> Option<usize> { let l = self.by_chain.get(&(w.net.chain[i] as usize))?; l.iter().copied().find(|&e| self.edges[e].i0 <= i && self.edges[e].i1 > i).or(l.last().copied()) }
    pub fn nearest_node(&self, x: f64, z: f64, ok: Option<&dyn Fn(&GNode) -> bool>) -> Option<usize> { let (mut b, mut bd) = (None, 1e18); for (i, n) in self.nodes.iter().enumerate() { if n.e.is_empty() || ok.is_some_and(|f| !f(n)) { continue; } let d = (n.x - x).powi(2) + (n.z - z).powi(2); if d < bd { bd = d; b = Some(i); } } b }
    pub fn route(&self, w: &WorldData, from: usize, to: usize, o: &RouteOpt) -> Option<Vec<Leg>> {
        let nn = &self.nodes; let mut g: HashMap<usize, f64> = HashMap::from([(from, 0.)]); let mut prev: HashMap<usize, (usize, usize, bool)> = HashMap::new(); let (tx, tz) = (nn[to].x, nn[to].z); let hh = |n: usize| hypot(nn[n].x - tx, nn[n].z - tz) * 0.6; let mut hp: Vec<(f64, usize)> = vec![];
        fn push(h: &mut Vec<(f64, usize)>, v: (f64, usize)) { h.push(v); let mut i = h.len() - 1; while i > 0 { let p = (i - 1) >> 1; if h[p].0 <= h[i].0 { break; } h.swap(p, i); i = p; } }
        fn pop(h: &mut Vec<(f64, usize)>) -> (f64, usize) { let r = h[0]; let l = h.pop().unwrap(); if !h.is_empty() { h[0] = l; let mut i = 0; loop { let mut m = i; let a = i * 2 + 1; let b = a + 1; if a < h.len() && h[a].0 < h[m].0 { m = a } if b < h.len() && h[b].0 < h[m].0 { m = b } if m == i { break; } h.swap(m, i); i = m; } } r }
        push(&mut hp, (hh(from), from)); let mut done = HashSet::new();
        while !hp.is_empty() { let (_, n) = pop(&mut hp); if !done.insert(n) { continue; } if n == to { break; } let pv = prev.get(&n).copied();
            for &id in &nn[n].e { let e = &self.edges[id]; let fs: &[bool] = if e.a == e.b { &[true, false] } else if e.a == n { &[true] } else { &[false] };
                for &f in fs { if !o.free && ((f && e.ow < 0) || (!f && e.ow > 0)) { continue; } if pv.is_some_and(|p| p.1 == id) { continue; } let m = if f { e.b } else { e.a }; let mut c = e.len * o.cost.map_or_else(|| pen(e.cls), |k| k(e)); if o.avoid.is_some_and(|s| s.contains(&id)) { c = c * 6. + 400.; } if let Some(p) = pv { c += self.turn(w, p.1, p.2, id, f); }
                    let q = g[&n] + c; if q < g.get(&m).copied().unwrap_or(1e18) { g.insert(m, q); prev.insert(m, (n, id, f)); push(&mut hp, (q + hh(m), m)); } } } }
        if !prev.contains_key(&to) { return None; } let mut out = vec![]; let mut n = to; while n != from { let (p, e, f) = prev[&n]; out.push(Leg { e, f }); n = p; } out.reverse(); Some(out)
    }
    fn dir(&self, w: &WorldData, id: usize, f: bool, end: bool) -> [f64; 2] { let n = &w.net; let e = &self.edges[id]; let (a, b) = if f { let a = if end { e.i1 - 1 } else { e.i0 }; (a, a + 1) } else { let b = if end { e.i0 } else { e.i1 - 1 }; (b + 1, b) }; let (dx, dz) = (n.px(b) - n.px(a), n.pz(b) - n.pz(a)); let l = or(hypot(dx, dz), 1.); [dx / l, dz / l] }
    fn turn(&self, w: &WorldData, e0: usize, f0: bool, e1: usize, f1: bool) -> f64 { let (a, b) = (self.dir(w, e0, f0, true), self.dir(w, e1, f1, false)); let d = a[0] * b[0] + a[1] * b[1]; if d < -0.5 { 180. } else if d < 0.35 { 22. } else { 0. } }
    pub fn polyline(&self, w: &WorldData, r: &[Leg]) -> Vec<PathPt> {
        let n = &w.net; let mut o: Vec<PathPt> = vec![]; for l in r { let e = &self.edges[l.e]; for k in 0..=e.i1 - e.i0 { let i = if l.f { e.i0 + k } else { e.i1 - k }; let a = n.at_of(i); let p = PathPt { x: n.px(i), z: n.pz(i), h: n.ph(i), wl: if l.f { n.l(i) } else { n.r(i) }, wr: if l.f { n.r(i) } else { n.l(i) }, cls: a.c, sp: or(a.sp, 50.), c: e.c, ow: a.ow };
            if let Some(q) = o.last_mut() { if hypot(q.x - p.x, q.z - p.z) < 0.05 { q.cls = p.cls; q.sp = p.sp; q.c = p.c; q.ow = p.ow; continue; } } o.push(p); } } o
    }
}
/// egyenletes osztású pályavonal: hely, irány, görbület, szabad sáv
#[derive(Clone, Default, Debug)] pub struct Track { pub n: usize, pub st: f64, pub x: Vec<f32>, pub y: Vec<f32>, pub z: Vec<f32>, pub ux: Vec<f32>, pub uz: Vec<f32>, pub k: Vec<f32>, pub wl: Vec<f32>, pub wr: Vec<f32>, pub cls: Vec<u8>, pub sp: Vec<u8>, pub ch: Vec<u32>, pub grade: Vec<f32>, pub len: f64, pub closed: bool, pub v: Option<Vec<f32>>, pub ow: Vec<i8> }
#[derive(Clone, Copy, Debug, Default)] pub struct TPt { pub x: f64, pub y: f64, pub z: f64, pub ux: f64, pub uz: f64, pub k: f64, pub i: usize }
#[derive(Clone, Copy, Debug, Default)] pub struct Proj { pub s: f64, pub off: f64, pub i: usize, pub d: f64 }
#[derive(Clone, Copy)] pub struct TrackOpt { pub step: f64, pub closed: bool, pub smooth: usize, pub dev: f64 }
impl Default for TrackOpt { fn default() -> Self { TrackOpt { step: 2., closed: false, smooth: 3, dev: 0.8 } } }
impl Track {
    pub fn from(p: &[PathPt], o: TrackOpt) -> Track {
        let st = o.step; let mut s = vec![0f64]; for i in 1..p.len() { s.push(s[i - 1] + hypot(p[i].x - p[i - 1].x, p[i].z - p[i - 1].z)); } let l = *s.last().unwrap(); let n = (jround(l / st) as i64 + if o.closed { 0 } else { 1 }).max(2) as usize;
        let f = || vec![0f32; n]; let mut t = Track { n, closed: o.closed, len: if o.closed { n as f64 * st } else { (n - 1) as f64 * st }, x: f(), y: f(), z: f(), ux: f(), uz: f(), k: f(), wl: f(), wr: f(), grade: f(), cls: vec![0; n], sp: vec![0; n], ch: vec![0; n], ow: vec![0; n], v: None, st }; let mut j = 0; let q = l / if o.closed { n as f64 } else { n as f64 - 1. };
        for i in 0..n { let d = i as f64 * q; while j + 2 < p.len() && s[j + 1] < d { j += 1; } let r = ((d - s[j]) / or(s[j + 1] - s[j], 1.)).clamp(0., 1.); let (a, b) = (&p[j], &p[j + 1]); let m = |u: f64, v: f64| (u + (v - u) * r) as f32; t.x[i] = m(a.x, b.x); t.y[i] = m(a.h, b.h); t.z[i] = m(a.z, b.z); t.wl[i] = m(a.wl, b.wl); t.wr[i] = m(a.wr, b.wr); let c = if r < 0.5 { a } else { b }; t.cls[i] = c.cls as u8; t.sp[i] = c.sp.min(255.) as u8; t.ch[i] = c.c as u32; t.ow[i] = c.ow as i8; }
        t.st = q; t.relax(o.smooth, o.dev); t.frame(); t
    }
    #[inline] pub fn idx(&self, i: i64) -> usize { let n = self.n as i64; (if self.closed { i.rem_euclid(n) } else { i.clamp(0, n - 1) }) as usize }
    pub fn relax(&mut self, it: usize, dev: f64) {
        let n = self.n; let (ox, oz) = (self.x.clone(), self.z.clone()); let (mut tx, mut tz) = (vec![0f32; n], vec![0f32; n]);
        for _ in 0..it * 10 { for i in 0..n { if !self.closed && (i == 0 || i == n - 1) { tx[i] = self.x[i]; tz[i] = self.z[i]; continue; } let (a, b) = (self.idx(i as i64 - 1), self.idx(i as i64 + 1)); let mid = |v: &Vec<f32>| v[i] as f64 * 0.5 + (v[a] as f64 + v[b] as f64) * 0.25; let (mut x, mut z) = (mid(&self.x), mid(&self.z)); let (dx, dz) = (x - ox[i] as f64, z - oz[i] as f64); let d = hypot(dx, dz); let m = (self.wl[i].min(self.wr[i]) as f64 * dev + 0.6 * dev).min(3.2); if d > m { x = ox[i] as f64 + (dx * m) / d; z = oz[i] as f64 + (dz * m) / d; } tx[i] = x as f32; tz[i] = z as f32; } self.x.copy_from_slice(&tx); self.z.copy_from_slice(&tz); }
        for _ in 0..3 { let c = self.y.clone(); for i in 1..n - 1 { self.y[i] = (c[i] as f64 * 0.5 + (c[i - 1] as f64 + c[i + 1] as f64) * 0.25) as f32; } }
    }
    pub fn frame(&mut self) {
        let n = self.n; for i in 0..n { let (a, b) = (self.idx(i as i64 - 1), self.idx(i as i64 + 1)); let (dx, dz) = (self.x[b] as f64 - self.x[a] as f64, self.z[b] as f64 - self.z[a] as f64); let l = or(hypot(dx, dz), 1.); self.ux[i] = (dx / l) as f32; self.uz[i] = (dz / l) as f32; self.grade[i] = ((self.y[b] as f64 - self.y[a] as f64) / l) as f32; }
        for i in 0..n { let (a, b) = (self.idx(i as i64 - 2), self.idx(i as i64 + 2)); let (ax, az, bx, bz) = (self.ux[a] as f64, self.uz[a] as f64, self.ux[b] as f64, self.uz[b] as f64); self.k[i] = ((ax * bz - az * bx).atan2(ax * bx + az * bz) / (4. * self.st)) as f32; }
    }
    /// hely ívhossznál, oldalirányú eltolással (+ = jobbra)
    pub fn at(&self, s: f64, off: f64) -> TPt {
        let mut f = s / self.st; if self.closed { f = f.rem_euclid(self.n as f64); if f >= self.n as f64 { f = 0. } } else { f = f.min(self.n as f64 - 1.001).max(0.) } let i = f.floor() as usize; let t = f - i as f64; let j = self.idx(i as i64 + 1); let m = |v: &Vec<f32>| v[i] as f64 + (v[j] as f64 - v[i] as f64) * t; let (ux, uz) = (m(&self.ux), m(&self.uz)); let l = or(hypot(ux, uz), 1.); let (ux, uz) = (ux / l, uz / l);
        TPt { ux, uz, x: m(&self.x) - uz * off, y: m(&self.y), z: m(&self.z) + ux * off, k: m(&self.k), i }
    }
    pub fn project(&self, x: f64, z: f64, near: Option<f64>, win: i64, y: Option<f64>) -> Proj {
        let (mut b, mut bd) = (0usize, 1e18); let (a, e) = match near { Some(n) if n >= 0. => { let c = jround(n / self.st) as i64; (c - win, c + win) } _ => (0, self.n as i64 - 1) };
        for q in a..=e { if !self.closed && (q < 0 || q >= self.n as i64) { continue; } let i = self.idx(q); let (dx, dz) = (x - self.x[i] as f64, z - self.z[i] as f64); let dy = y.map_or(0., |y| ((y - self.y[i] as f64).abs() - 3.).max(0.)); let d = dx * dx + dz * dz + dy * dy * 9.; if d < bd { bd = d; b = i; } }
        let (dx, dz, ux, uz) = (x - self.x[b] as f64, z - self.z[b] as f64, self.ux[b] as f64, self.uz[b] as f64); let al = dx * ux + dz * uz; let s = (b as f64 * self.st + al.min(self.st).max(-self.st)).max(0.); Proj { s: if self.closed { s % self.len } else { s.min(self.len) }, off: -dx * uz + dz * ux, i: b, d: bd.sqrt() }
    }
    pub fn profile(&mut self, alat: f64, brk: f64, acc: &dyn Fn(f64) -> f64, vmax: f64, cap: Option<&dyn Fn(usize) -> f64>) -> &Vec<f32> {
        let n = self.n; let mut v = vec![0f32; n]; for i in 0..n { let mut k = 0f64; for j in -2..=2 { k = k.max((self.k[self.idx(i as i64 + j)] as f64).abs()); } v[i] = vmax.min((alat / k.max(1e-4)).sqrt()).min(cap.map_or(1e9, |c| c(i))) as f32; } let ps = if self.closed { 2 } else { 1 };
        for _ in 0..ps { for i in (0..n).rev() { let j = v[self.idx(i as i64 + 1)] as f64; v[i] = (v[i] as f64).min((j * j + 2. * brk * self.st).sqrt()) as f32; } } for _ in 0..ps { for i in 1..n { let j = v[self.idx(i as i64 - 1)] as f64; v[i] = (v[i] as f64).min((j * j + 2. * acc(j).max(0.1) * self.st).sqrt()) as f32; } }
        self.v = Some(v); self.v.as_ref().unwrap()
    }
}
