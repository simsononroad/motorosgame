//! Sütött, átfedés nélküli útfelület (src/world/surface.ts)
use super::{bundle::Bundle, earcut::earcut, mb::{CB, MB}, noise::{clamp, hypot, hypot3, jround, or}, types::s};
use std::{collections::HashMap, path::PathBuf, sync::{Arc, Mutex}};
pub struct SurfTile { pub b: Bundle, pub vo: Vec<usize>, pub to: Vec<usize> }
#[derive(Clone)] pub struct Surf { pub t: Arc<SurfTile>, pub q: usize }
pub struct SurfStore { dir: PathBuf, tiles: Mutex<(HashMap<(i32, i32), Option<Arc<SurfTile>>>, Vec<(i32, i32)>)> }
impl SurfStore {
    pub fn new(dir: PathBuf) -> Self { SurfStore { dir, tiles: Mutex::new((HashMap::new(), vec![])) } }
    /// a chunk felülete; első kérésre betölti a 4×4-es csempét
    pub fn get(&self, cx: i32, cz: i32) -> Option<Surf> {
        if cx < 0 || cz < 0 { return None; } let k = (cx >> 2, cz >> 2); let q = ((cz & 3) * 4 + (cx & 3)) as usize; let hit = self.tiles.lock().unwrap().0.get(&k).cloned();
        let t = match hit { Some(t) => t, None => {
            let t = Bundle::load(self.dir.join(format!("{}_{}.bin", k.0, k.1))).ok().map(|b| { let ac = |v: &[f64]| { let mut o = vec![0usize]; let mut s = 0; for x in v { s += *x as usize; o.push(s); } o }; let vo = ac(&b.a["gv"].to_f64()); let to = ac(&b.a["gt"].to_f64()); Arc::new(SurfTile { b, vo, to }) });
            let mut g = self.tiles.lock().unwrap(); g.0.insert(k, t.clone()); g.1.push(k); if g.1.len() > 60 { let o = g.1.remove(0); g.0.remove(&o); } t } };
        t.map(|t| Surf { t, q })
    }
}
impl SurfTile { #[inline] fn g(&self, k: &str, i: usize) -> f64 { self.b.a[k].get(i) } }
/// burkolat a látható hálóba és az ütközőbe
pub fn emit_surface(sf: &Surf, r: &mut MB, mut col: Option<&mut CB>, ox: f64, oz: f64) -> SurfSampler {
    let t = &sf.t; let q = sf.q; let by = t.g("by", q); let mut smp = SurfSampler::default(); let (ga, vx, vy, vz, vu, vv, tr) = (t.b.u8("ga"), &t.b.a["vx"], &t.b.a["vy"], &t.b.a["vz"], &t.b.a["vu"], &t.b.a["vv"], &t.b.a["t"]);
    for g in t.g("gs", q) as usize..t.g("gs", q + 1) as usize {
        let at = &ga[g * 13..g * 13 + 13]; let nv = t.g("gv", g) as usize; let v0 = t.vo[g]; let b = r.n(); r.mat(at[0] as i32, at[1] as i32, at[2] as i32, at[3] as i32).e(at[4] as f64, at[5] as f64, at[6] as f64, at[7] as f64).tint(at[8] as f64, at[9] as f64, at[10] as f64);
        let p: Vec<[f64; 3]> = (0..nv).map(|i| [(vx.get(v0 + i) / 100.) as f32 as f64, (by + vy.get(v0 + i) / 400.) as f32 as f64, (vz.get(v0 + i) / 100.) as f32 as f64]).collect(); let mut n = vec![[0f32; 3]; nv];
        for i in t.to[g]..t.to[g + 1] { let id = [tr.get(i * 3) as usize, tr.get(i * 3 + 1) as usize, tr.get(i * 3 + 2) as usize]; let [a, c, d] = id.map(|k| p[k]); let (ax, ay, az, bx, by_, bz) = (c[0] - a[0], c[1] - a[1], c[2] - a[2], d[0] - a[0], d[1] - a[1], d[2] - a[2]); let m = [ay * bz - az * by_, az * bx - ax * bz, ax * by_ - ay * bx];
            for k in id { for j in 0..3 { n[k][j] = (n[k][j] as f64 + m[j]) as f32; } } let f = [a[0], a[1], a[2], c[0], c[1], c[2], d[0], d[1], d[2]]; smp.add(f); if let Some(c) = col.as_deref_mut() { c.tri(f, at[11]); } }
        for i in 0..nv { let [nx, ny, nz] = n[i].map(|v| v as f64); let l = or(hypot3(nx, ny, nz), 1.); let (mut u, mut w) = (vu.get(v0 + i) / 100., vv.get(v0 + i) / 50.); if at[12] == 1 { u = p[i][0] + ox; w = p[i][2] + oz; } r.v(p[i][0], p[i][1], p[i][2], nx / l, or(ny / l, 1.), nz / l, u, w); }
        for i in t.to[g]..t.to[g + 1] { r.t(b + tr.get(i * 3) as u32, b + tr.get(i * 3 + 1) as u32, b + tr.get(i * 3 + 2) as u32); }
    }
    let u16y = |v: f64| by + (v as i64 & 0xffff) as f64 / 400.;
    r.m1(s::SLAB).tint(226., 224., 218.).e(200., 200., 60., 7.); // szegélykő homloklapja
    for i in t.g("ks", q) as usize..t.g("ks", q + 1) as usize { let k: Vec<f64> = (0..8).map(|j| t.g("k", i * 8 + j)).collect(); let (x0, z0, x1, z1) = (k[0] / 100., k[1] / 100., k[4] / 100., k[5] / 100.); let l = or(hypot(x1 - x0, z1 - z0), 1.); r.quad([x0, u16y(k[3]), z0, x1, u16y(k[7]), z1, x1, u16y(k[6]), z1, x0, u16y(k[2]), z0], [(z1 - z0) / l, 0., -(x1 - x0) / l], [0., 0., l, 0.15]); }
    r.tint(255., 255., 255.); // zebra, megállásvonal
    for i in t.g("ds", q) as usize..t.g("ds", q + 1) as usize { let d: Vec<f64> = (0..21).map(|j| t.g("d", i * 21 + j)).collect(); let b = r.n(); r.mat(s::ASPHALT, 20 + d[0] as i32, 0, 0); r.e2 = 100.; for j in 0..4 { let o = 1 + j * 5; r.v(d[o] / 100., u16y(d[o + 2]), d[o + 1] / 100., 0., 1., 0., d[o + 3] / 100., d[o + 4] / 100.); }
        let pp = |k: usize| r.o.pos[b as usize * 3 + k] as f64; let cr = (pp(3) - pp(0)) * (pp(8) - pp(2)) - (pp(5) - pp(2)) * (pp(6) - pp(0)); if cr < 0. { r.t(b, b + 1, b + 2); r.t(b, b + 2, b + 3); } else { r.t(b, b + 2, b + 1); r.t(b, b + 3, b + 2); } }
    smp
}
/// a szomszéd chunkokból átnyúló háromszögek
pub fn border_surface(st: &SurfStore, cx: i32, cz: i32, ch: f64, smp: &mut SurfSampler, mut col: Option<&mut CB>) {
    for j in -1..=1 { for i in -1..=1 { if (i == 0 && j == 0) || cx + i < 0 || cz + j < 0 { continue; } let Some(sf) = st.get(cx + i, cz + j) else { continue }; let t = &sf.t; let q = sf.q; let by = t.g("by", q); let (dx, dz) = (i as f64 * ch, j as f64 * ch); let (vx, vy, vz, tr, ga) = (&t.b.a["vx"], &t.b.a["vy"], &t.b.a["vz"], &t.b.a["t"], t.b.u8("ga"));
        for g in t.g("gs", q) as usize..t.g("gs", q + 1) as usize { let v0 = t.vo[g]; for e in t.to[g]..t.to[g + 1] { let id = [0, 1, 2].map(|k| v0 + tr.get(e * 3 + k) as usize); let x = id.map(|k| vx.get(k) / 100. + dx); if x[0].max(x[1]).max(x[2]) < 0. || x[0].min(x[1]).min(x[2]) > ch { continue; }
            let z = id.map(|k| vz.get(k) / 100. + dz); if z[0].max(z[1]).max(z[2]) < 0. || z[0].min(z[1]).min(z[2]) > ch { continue; } let y = id.map(|k| by + vy.get(k) / 400.); let f = [x[0], y[0], z[0], x[1], y[1], z[1], x[2], y[2], z[2]]; smp.add(f); if let Some(c) = col.as_deref_mut() { c.tri(f, ga[g * 13 + 11]); } } } } }
}
/// a burkolat magassága egy pontban
#[derive(Default)] pub struct SurfSampler { t: Vec<[f64; 9]>, bin: HashMap<(i32, i32), Vec<u32>> }
impl SurfSampler {
    pub fn add(&mut self, p: [f64; 9]) { let i = self.t.len() as u32; self.t.push(p); let f = |a: f64, b: f64, c: f64| ((a.min(b).min(c) / 8.).floor() as i32, (a.max(b).max(c) / 8.).floor() as i32); let (x0, x1) = f(p[0], p[3], p[6]); let (z0, z1) = f(p[2], p[5], p[8]); for j in z0..=z1 { for k in x0..=x1 { self.bin.entry((j, k)).or_default().push(i); } } }
    pub fn at_eps(&self, x: f64, z: f64, eps: f64) -> Option<f64> {
        for &i in self.bin.get(&((z / 8.).floor() as i32, (x / 8.).floor() as i32))? { let t = &self.t[i as usize]; let (x2, z2) = (t[6], t[8]); let (ax, az, bx, bz) = (t[0] - x2, t[2] - z2, t[3] - x2, t[5] - z2); let d = ax * bz - bx * az; if d.abs() < 1e-9 { continue; } let (px, pz) = (x - x2, z - z2); let (u, v) = ((px * bz - bx * pz) / d, (ax * pz - px * az) / d); if u >= -eps && v >= -eps && u + v <= 1. + eps { return Some(u * t[1] + v * t[4] + (1. - u - v) * t[7]); } } None
    }
    pub fn at(&self, x: f64, z: f64) -> Option<f64> { self.at_eps(x, z, 0.002) }
    pub fn mask(&self, m: &mut [u8], n: usize) { for j in 0..n { for i in 0..n { if self.at_eps(i as f64 + 0.5, j as f64 + 0.5, 0.06).is_some() { m[j * n + i] = 1; } } } }
}
pub const GOFF: f64 = 0.0037;
/// `cell`: 0 teljes terep, 1 teljes burkolat, 2 vágott; `v`: x, y, z, cella; `t`: negatív: -(rácscsúcs+1), különben új csúcs
pub struct Clip { pub cell: Vec<u8>, pub v: Vec<[f64; 4]>, pub t: Vec<i64>, pub bad: usize }
/// terepcellák körbevágása; `h`: rácsmagasságok (n+1)²
pub fn clip_ground(sf: &Surf, n: usize, st: f64, h: &mut [f32]) -> Clip {
    let tl = &sf.t; let q = sf.q; let by = tl.g("by", q); let w = n + 1; let mut out = Clip { cell: vec![0; n * n], v: vec![], t: vec![], bad: 0 }; let (e0, e1) = (tl.g("es", q) as usize, tl.g("es", q + 1) as usize); if e0 == e1 { return out; }
    let mut order: Vec<usize> = vec![]; let mut segs: HashMap<usize, Vec<[f64; 6]>> = HashMap::new(); let g_ = GOFF; let mut near = vec![9f32; w * w]; let mut ny = vec![0f32; w * w]; let ea = &tl.b.a["e"]; let nf = n as f64;
    for i in e0..e1 {
        let e = |k: usize| ea.get(i * 7 + k); let y = |v: f64| by + (v as i64 & 0xffff) as f64 / 400.; let (ax, az, ay, bx, bz, by_) = (e(0) / 100., e(1) / 100., y(e(2)), e(3) / 100., e(4) / 100., y(e(5))); let (dx, dz) = (bx - ax, bz - az); let l2 = dx * dx + dz * dz; if l2 < 1e-6 { continue; }
        let rg = |a: f64, b: f64| ((((a.min(b) - 1.4) / st).ceil().max(0.)) as i64, (((a.max(b) + 1.4) / st).floor().min(nf)) as i64); let (j0, j1) = rg(az, bz); let (k0, k1) = rg(ax, bx);
        for j in j0..=j1 { for k in k0..=k1 { let (gx, gz) = (k as f64 * st, j as f64 * st); let t = clamp(((gx - ax) * dx + (gz - az) * dz) / l2, 0., 1.); let d = hypot(ax + dx * t - gx, az + dz * t - gz); let g = j as usize * w + k as usize; if d < near[g] as f64 { near[g] = d as f32; ny[g] = (ay + (by_ - ay) * t) as f32; } } }
        let mut ts = vec![0., 1.]; for (p, d) in [(ax, dx), (az, dz)] { if d.abs() < 1e-9 { continue; } let (lo, hi) = (p.min(p + d), p.max(p + d)); let mut k = ((lo - g_) / st).ceil(); while k <= ((hi - g_) / st).floor() { let t = (k * st + g_ - p) / d; if t > 0. && t < 1. { ts.push(t); } k += 1.; } } ts.sort_by(f64::total_cmp);
        for k in 0..ts.len() - 1 { let (t0, t1) = (ts[k], ts[k + 1]); if t1 - t0 < 1e-7 { continue; } let m = (t0 + t1) / 2.; let (cx, cz) = (((ax + dx * m - g_) / st).floor(), ((az + dz * m - g_) / st).floor()); if cx < 0. || cz < 0. || cx >= nf || cz >= nf { continue; } let c = cz as usize * n + cx as usize; segs.entry(c).or_insert_with(|| { order.push(c); vec![] }).push([ax + dx * t1, ay + (by_ - ay) * t1, az + dz * t1, ax + dx * t0, ay + (by_ - ay) * t0, az + dz * t0]); }
    }
    for g in 0..w * w { if (near[g] as f64) < 1.4 { let d = near[g] as f64; let k = clamp((1.4 - d) / 1.1, 0., 1.); let y = clamp(h[g] as f64, ny[g] as f64 - 0.03 - 0.2 * d, ny[g] as f64 + 0.12 * d); h[g] = (h[g] as f64 + (y - h[g] as f64) * k) as f32; } }
    let mut cs = vec![-1i8; w * w]; let key = |x: f64, z: f64| (jround(x * 2000.) as i64, jround(z * 2000.) as i64);
    for c in order {
        let l = &segs[&c]; let (cx, cz) = (c % n, c / n); let (x0, z0) = (cx as f64 * st + g_, cz as f64 * st + g_); let (x1, z1) = (x0 + st, z0 + st); let gc = [cz * w + cx, cz * w + cx + 1, (cz + 1) * w + cx + 1, (cz + 1) * w + cx]; const E: f64 = 2e-4; out.cell[c] = 2;
        let peri = |x: f64, z: f64| if (z - z0).abs() < E { x - x0 } else if (x - x1).abs() < E { st + z - z0 } else if (z - z1).abs() < E { 2. * st + x1 - x } else if (x - x0).abs() < E { 3. * st + z1 - z } else { -1. };
        let m = l.len(); let mut from: HashMap<(i64, i64), Vec<usize>> = HashMap::new(); let mut into = std::collections::HashSet::new(); for (i, s) in l.iter().enumerate() { from.entry(key(s[0], s[2])).or_default().push(i); into.insert(key(s[3], s[5])); }
        let mut bp: Vec<(f64, usize, u8)> = vec![]; for (i, s) in l.iter().enumerate() { let (ps, pe) = (peri(s[0], s[2]), peri(s[3], s[5])); if ps >= 0. && !into.contains(&key(s[0], s[2])) { bp.push((ps, i, 1)); } if pe >= 0. && !from.contains_key(&key(s[3], s[5])) { bp.push((pe, i, 0)); } } bp.sort_by(|a, b| a.0.total_cmp(&b.0));
        let p4 = 4. * st; let mut used = vec![false; m]; let mut loops: Vec<Vec<i64>> = vec![]; let mut ok = true; let nb = bp.len();
        for i in 0..nb { let (b, d) = (bp[i], bp[(i + 1) % nb]); let v = if b.2 == 0 { 1 } else { 0 }; for k in 0..4 { let p = k as f64 * st; if if b.0 <= d.0 { p > b.0 && p < d.0 } else { p > b.0 || p < d.0 } { cs[gc[k]] = v; } } }
        // pont: -1-k = sarok, különben szakasz*2 + (0 eleje | 1 vége)
        for s0 in 0..m { if !ok { break; } if used[s0] { continue; } let mut lp: Vec<i64> = vec![]; let mut i = s0;
            for _ in 0..4 * m + 8 {
                if used[i] { if i != s0 { ok = false; } break; } used[i] = true; lp.push(i as i64 * 2); let s = l[i]; let f: Vec<usize> = from.get(&key(s[3], s[5])).map(|f| f.iter().copied().filter(|&r| !used[r] || r == s0).collect()).unwrap_or_default();
                if !f.is_empty() { if f.len() == 1 { i = f[0]; } else { let a0 = (s[2] - s[5]).atan2(s[0] - s[3]); let (mut best, mut bi) = (9., f[0]); for r in f { let t = l[r]; let mut an = a0 - (t[5] - t[2]).atan2(t[3] - t[0]); while an <= 1e-6 { an += 2. * std::f64::consts::PI } while an > 2. * std::f64::consts::PI + 1e-6 { an -= 2. * std::f64::consts::PI } if an < best { best = an; bi = r; } } i = bi; } continue; }
                let Some(j) = bp.iter().position(|b| b.1 == i && b.2 == 0) else { ok = false; break }; lp.push(i as i64 * 2 + 1); let d = bp[(j + 1) % nb]; if d.2 != 1 { ok = false; break; } let p = bp[j].0; let pe = if d.0 <= p + 1e-9 { d.0 + p4 } else { d.0 }; let mut k = ((p + 1e-9) / st).ceil() as i64; while (k as f64) * st < pe { lp.push(-1 - (k % 4)); k += 1; } i = d.1;
            }
            if ok && lp.len() > 2 { loops.push(lp); } }
        if !ok { out.bad += 1; out.cell[c] = 0; for g in gc { if ny[g] != 0. && near[g] < 9. { h[g] = h[g].min((ny[g] as f64 - 0.12) as f32); } } continue; }
        let pt = |k: i64| -> (f64, f64, f64) { if k < 0 { (if k == -1 || k == -4 { x0 } else { x1 }, 0., if k == -1 || k == -2 { z0 } else { z1 }) } else { let s = l[(k / 2) as usize]; if k & 1 == 0 { (s[0], s[1], s[2]) } else { (s[3], s[4], s[5]) } } };
        let area = |v: &Vec<i64>| { let mut s = 0.; for i in 0..v.len() { let (a, b) = (pt(v[i]), pt(v[(i + 1) % v.len()])); s += a.0 * b.2 - b.0 * a.2; } s / 2. };
        let mut outer: Vec<Vec<i64>> = loops.iter().filter(|l| area(l) > 1e-5).cloned().collect(); let hole: Vec<Vec<i64>> = loops.iter().filter(|l| area(l) < -1e-5).cloned().collect(); if nb == 0 && !hole.is_empty() && outer.is_empty() { outer.push(vec![-1, -2, -3, -4]); for g in gc { cs[g] = 1; } }
        let mut nv: HashMap<(i64, i64), i64> = HashMap::new(); let ov = &mut out.v; let mut vid = |k: i64| -> i64 { if k < 0 { return -1 - gc[(-1 - k) as usize] as i64; } let p = pt(k); *nv.entry(key(p.0, p.2)).or_insert_with(|| { ov.push([p.0, p.1, p.2, c as f64]); ov.len() as i64 - 1 }) };
        let inside = |v: &Vec<i64>, x: f64, z: f64| { let mut r = false; let mut j = v.len() - 1; for i in 0..v.len() { let (a, b) = (pt(v[i]), pt(v[j])); if (a.2 > z) != (b.2 > z) && x < ((b.0 - a.0) * (z - a.2)) / (b.2 - a.2) + a.0 { r = !r } j = i; } r };
        for lo in &outer { let mut all = lo.clone(); let mut hi = vec![]; for hl in &hole { let p = pt(hl[0]); if outer.len() == 1 || inside(lo, p.0, p.2) { hi.push(all.len()); all.extend(hl); } } let fl: Vec<f64> = all.iter().flat_map(|&k| { let p = pt(k); [p.0, p.2] }).collect();
            for t in earcut(&fl, &hi).chunks(3) { let (p, r, u) = (t[0], t[1], t[2]); let cr = (fl[r * 2] - fl[p * 2]) * (fl[u * 2 + 1] - fl[p * 2 + 1]) - (fl[r * 2 + 1] - fl[p * 2 + 1]) * (fl[u * 2] - fl[p * 2]); if cr.abs() < 1e-7 { continue; } let v = if cr < 0. { [vid(all[p]), vid(all[r]), vid(all[u])] } else { [vid(all[p]), vid(all[u]), vid(all[r])] }; out.t.extend(v); } }
        // aláhajtás: a terep a burkolat alá nyúlik
        for i in 0..m { let s = l[i]; let (dx, dz) = (s[3] - s[0], s[5] - s[2]); let ln = hypot(dx, dz); if ln < 0.02 { continue; } let (ix, iz) = ((dz / ln) * 0.14, (-dx / ln) * 0.14);
            let mut id = |x: f64, y: f64, z: f64| *nv.entry(key(x, z)).or_insert_with(|| { out.v.push([x, y, z, c as f64]); out.v.len() as i64 - 1 }); let (p, r) = (id(s[0], s[1], s[2]), id(s[3], s[4], s[5]));
            let b = out.v.len() as i64; out.v.push([s[0] + ix, s[1] - 0.09, s[2] + iz, c as f64]); out.v.push([s[3] + ix, s[4] - 0.09, s[5] + iz, c as f64]); out.t.extend([p, r, b, r, b + 1, b]); }
    }
    let mut stk: Vec<usize> = (0..w * w).filter(|&g| cs[g] >= 0).collect();
    while let Some(g) = stk.pop() { let (i, j) = ((g % w) as i32, (g / w) as i32); for dj in -1..=0 { for di in -1..=0 { let (x, z) = (i + di, j + dj); if x < 0 || z < 0 || x >= n as i32 || z >= n as i32 || out.cell[z as usize * n + x as usize] == 2 { continue; } let o = z as usize * w + x as usize; for k in [o, o + 1, o + w, o + w + 1] { if cs[k] < 0 { cs[k] = cs[g]; stk.push(k); } } } } }
    for z in 0..n { for x in 0..n { if out.cell[z * n + x] == 0 { let g = z * w + x; if cs[g] == 0 && cs[g + 1] == 0 && cs[g + w] == 0 && cs[g + w + 1] == 0 { out.cell[z * n + x] = 1; } } } }
    out
}
