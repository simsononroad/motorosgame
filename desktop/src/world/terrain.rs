//! Terepmagasság egy területre (src/world/terrain.ts)
use super::{noise::{clamp, fbm, hypot, smooth}, types::{c, is_drive}, wd::WorldData};
const FLAT: [f64; 19] = [6., 6., 5., 4.6, 4.4, 4., 4., 3.6, 1.6, 1.4, 0.8, 0.8, 1., 5., 4.5, 2.2, 2.2, 0.6, 1.2];
const SLOPE: [f64; 19] = [0.52, 0.52, 0.5, 0.45, 0.42, 0.4, 0.38, 0.38, 0.4, 0.5, 0.7, 0.6, 0.5, 0.52, 0.5, 0.7, 0.7, 0.8, 0.6];
const BIN: f64 = 16.;
pub struct Water { pub a: usize, pub b: usize, pub y: f64, pub x0: f64, pub x1: f64, pub z0: f64, pub z1: f64 }
pub struct Terrain<'a> { pub w: &'a WorldData, pub deck: Vec<usize>, pub segs: Vec<usize>, bx: f64, bz: f64, nx: i32, nz: i32, bins: Vec<Vec<usize>>, pub water: Vec<Water>, pub edge: f64, pub ecls: i32, pub edrive: f64, tmp: Vec<(f64, f64, f64)> }
impl<'a> Terrain<'a> {
    pub fn new(w: &'a WorldData, x0: f64, z0: f64, x1: f64, z1: f64) -> Self {
        let r = 46.; let n = &w.net; let (mut segs, mut deck) = (vec![], vec![]);
        for i in n.query(x0 - r, z0 - r, x1 + r, z1 + r) { let a = n.at_of(i); if a.tu != 0 || a.c == c::SHORE { continue; } if a.br != 0 && a.ly > 0 { if a.c <= c::LIGHT_RAIL { deck.push(i); } continue; } segs.push(i); }
        let (bx, bz) = (x0 - 8., z0 - 8.); let nx = ((x1 - x0 + 16.) / BIN).ceil() as i32; let nz = ((z1 - z0 + 16.) / BIN).ceil() as i32; let mut bins = vec![vec![]; (nx * nz) as usize];
        for &i in &segs {
            let (xa, za, xb, zb) = (n.px(i), n.pz(i), n.px(i + 1), n.pz(i + 1)); let (dx, dz) = (xb - xa, zb - za); let l2 = dx * dx + dz * dz + 1e-9; let rr = r + BIN * 0.71;
            let f = |v: f64, o: f64| ((v - o) / BIN).floor() as i32;
            for gz in f(za.min(zb) - r, bz).max(0)..=f(za.max(zb) + r, bz).min(nz - 1) { for gx in f(xa.min(xb) - r, bx).max(0)..=f(xa.max(xb) + r, bx).min(nx - 1) {
                let (mx, mz) = (bx + (gx as f64 + 0.5) * BIN, bz + (gz as f64 + 0.5) * BIN); let t = clamp(((mx - xa) * dx + (mz - za) * dz) / l2, 0., 1.); let (ex, ez) = (xa + dx * t - mx, za + dz * t - mz); if ex * ex + ez * ez < rr * rr { bins[(gz * nx + gx) as usize].push(i); }
            } }
        }
        let mut water = vec![];
        if let Some(e) = &w.ext { let d = &w.ext_d; let ws = &e.a["ws"]; let wh = &e.a["wh"];
            for k in 0..wh.len() { let (a, b) = (ws.get(k) as usize, ws.get(k + 1) as usize); let (mut ax, mut bx, mut az, mut bz) = (1e9f64, -1e9f64, 1e9f64, -1e9f64); for i in a..b { ax = ax.min(d.wx[i] as f64); bx = bx.max(d.wx[i] as f64); az = az.min(d.wz[i] as f64); bz = bz.max(d.wz[i] as f64); }
                if ax > x1 + 14. || bx < x0 - 14. || az > z1 + 14. || bz < z0 - 14. { continue; } water.push(Water { a, b, y: wh.get(k), x0: ax, x1: bx, z0: az, z1: bz }); } }
        Terrain { w, deck, segs, bx, bz, nx, nz, bins, water, edge: 99., ecls: -1, edrive: 99., tmp: Vec::with_capacity(400) }
    }
    pub fn height(&mut self, x: f64, z: f64) -> f64 {
        let w = self.w; let nn = &w.net; let mut h = (w.dem)(x, z);
        let gx = clamp(((x - self.bx) / BIN).floor(), 0., self.nx as f64 - 1.) as usize; let gz = clamp(((z - self.bz) / BIN).floor(), 0., self.nz as f64 - 1.) as usize; let bin = &self.bins[gz * self.nx as usize + gx];
        let mut cap = 1e9f64; self.edge = 99.; self.ecls = -1; self.edrive = 99.; let q = &mut self.tmp; q.clear();
        for &i in bin.iter() {
            if q.len() >= 399 { break; }
            let (x0, z0) = (nn.px(i), nn.pz(i)); let (dx, dz) = (nn.px(i + 1) - x0, nn.pz(i + 1) - z0); let l2 = dx * dx + dz * dz + 1e-9; let t = (((x - x0) * dx + (z - z0) * dz) / l2).clamp(0., 1.);
            let (ex, ez) = (x0 + dx * t - x, z0 + dz * t - z); let d = (ex * ex + ez * ez).sqrt(); let right = dx * (z - z0) - dz * (x - x0) > 0.; let c_ = nn.at_of(i).c; let e = d - if right { nn.r(i) } else { nn.l(i) }; if e > 44. { continue; }
            let rh = nn.ph(i) + (nn.ph(i + 1) - nn.ph(i)) * t;
            if e < self.edge { self.edge = e; self.ecls = c_; } if is_drive(c_) { if e < self.edrive { self.edrive = e; } if e < 7. { cap = cap.min(rh - 0.1 + (e - 3.4).max(0.) * 0.55); } }
            let f = e - FLAT[c_ as usize];
            q.push((if f > 0. { f } else { -1. + 0.01 * e }, rh - if c_ == c::STREAM { 1.0 } else if (15..=16).contains(&c_) { 0.62 } else if (10..=12).contains(&c_) { 0.06 } else { 0.13 }, SLOPE[c_ as usize]));
        }
        let far = smooth(5., 26., self.edge); if far > 0. { h += (fbm(x * 0.045, z * 0.045, 3, 7) - 0.5) * 1.1 * far + (fbm(x * 0.21, z * 0.21, 2, 3) - 0.5) * 0.24 * far; }
        q.sort_by(|a, b| b.0.total_cmp(&a.0));
        for &(d, y, sl) in q.iter() { let s = d.max(0.) * sl; let (lo, up) = (y - s, y + s); if h < lo { h = lo } else if h > up { h = up } } if h > cap { h = cap }
        for &i in &self.deck {
            let (x0, z0) = (nn.px(i), nn.pz(i)); let (dx, dz) = (nn.px(i + 1) - x0, nn.pz(i + 1) - z0); let l2 = dx * dx + dz * dz + 1e-9; let t = clamp(((x - x0) * dx + (z - z0) * dz) / l2, 0., 1.); let (ex, ez) = (x0 + dx * t - x, z0 + dz * t - z); if ex * ex + ez * ez > 625. { continue; }
            let right = dx * (z - z0) - dz * (x - x0) > 0.; let e = (ex * ex + ez * ez).sqrt() - if right { nn.r(i) } else { nn.l(i) }; if e > 4.5 { continue; }
            let y = nn.ph(i) + (nn.ph(i + 1) - nn.ph(i)) * t - 0.55 + (e - 1.2).max(0.) * 0.5; if h > y { h = y } if y - h < 2.6 && e < self.edge { self.edge = e; self.ecls = nn.at_of(i).c; }
        }
        let (wx, wz) = (&w.ext_d.wx, &w.ext_d.wz);
        for q in &self.water {
            if x < q.x0 - 12. || x > q.x1 + 12. || z < q.z0 - 12. || z > q.z1 + 12. { continue; } let (mut ins, mut dm) = (false, 1e9f64); let mut j = q.b - 1;
            for i in q.a..q.b { let (xi, zi, xj, zj) = (wx[i] as f64, wz[i] as f64, wx[j] as f64, wz[j] as f64); if (zi > z) != (zj > z) && x < ((xj - xi) * (z - zi)) / (zj - zi) + xi { ins = !ins }
                let (dx, dz) = (xj - xi, zj - zi); let t = clamp(((x - xi) * dx + (z - zi) * dz) / (dx * dx + dz * dz + 1e-9), 0., 1.); dm = dm.min(hypot(xi + dx * t - x, zi + dz * t - z)); j = i; }
            if self.edrive < 1.5 { continue; }
            if ins { h = h.min(q.y - 0.25 - (dm * 0.3).min(1.6)) } else if dm < 12. { let k = 1. - dm / 12.; h = h * (1. - k) + h.max(q.y + 0.18) * k; if dm < 5. { h = h.max(q.y + 0.1) } }
        }
        if h > cap { cap } else { h }
    }
}
