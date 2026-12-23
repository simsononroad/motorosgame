//! Géppel vezetett motoros (src/game/driver.ts): követi a pályavonalat, féktávval tervez, ugratónál tartja a sebességet.
use super::physics::{BikeSim, Ctl}; use crate::world::{graph::Track, noise::{clamp, hypot, jround, or}};
/// sebesség és oldalhelyzet az akadályok miatt
#[derive(Clone, Copy, Debug)] pub struct LineMod { pub s0: f64, pub s1: f64, pub off: Option<f64>, pub min: f64, pub max: f64 }
#[derive(Clone, Debug)] pub struct Driver { pub tr: Track, pub s: f64, pub off: f64, pub i: f64, pub lane: f64, pub vt: f64, pub lost: f64, pub stuck: f64, pub done: bool, pub mods: Vec<LineMod>, pub push: f64, pub vmul: f64, /** időzített akadály miatti sebességkorlát, sáv és megtartott döntés */ pub cap: f64, pub dy: Option<LineMod>, pub keep: f64, pub kv: f64, /** a motor sebessége */ pub v: f64, st: f64, bk: f64 }
impl Driver {
    pub fn new(tr: Track) -> Self { Driver { tr, s: 0., off: 0., i: -1., lane: 0., vt: 0., lost: 0., stuck: 0., done: false, mods: vec![], push: 0., vmul: 1., cap: 1e9, dy: None, keep: 99., kv: 14., v: 0., st: 0., bk: 0. } }
    pub fn reset(&mut self, s: f64) { self.i = s; self.s = s.max(0.); self.stuck = 0.; self.lost = 0.; }
    fn ix(&self, s: f64) -> usize { let t = &self.tr; t.idx(((if t.closed { s.rem_euclid(t.len) } else { s }) / t.st).floor() as i64) }
    /// két előírt nyomvonal között folyamatos átmenet; távol tőlük a saját sáv
    pub fn off_at(&self, s: f64) -> f64 {
        let t = &self.tr; let base = self.lane + self.push; let mut o = base; let (mut pa, mut pb, mut pc): (Option<LineMod>, Option<LineMod>, Option<LineMod>) = (None, None, None); let cy = if t.closed { t.len } else { 0. };
        for m in self.mods.iter().chain(self.dy.iter()) { if m.off.is_none() { continue; } let (mut a, mut b) = (m.s0, m.s1); if cy > 0. { let q = jround((s - (a + b) / 2.) / cy) * cy; a += q; b += q; } let n = Some(LineMod { s0: a, s1: b, ..*m }); if s >= a && s <= b { if pc.is_none_or(|c| b - a < c.s1 - c.s0) { pc = n; } } else if b < s { if pa.is_none_or(|q| b > q.s1) { pa = n; } } else if pb.is_none_or(|q| a < q.s0) { pb = n; } }
        let sm = |x: f64| { let x = clamp(x, 0., 1.); x * x * (3. - 2. * x) }; let r = 28. + self.v * 1.1; let of = |m: LineMod| m.off.unwrap();
        if let Some(c) = pc { o = of(c); } else { match (pa, pb) { (Some(a), Some(b)) if b.s0 - a.s1 < r + 14. => o = of(a) + (of(b) - of(a)) * sm((s - a.s1) / ((b.s0 - a.s1) * 0.92).max(0.5)), _ => { if let Some(a) = pa { if s - a.s1 < 14. { o = of(a) + (base - of(a)) * sm((s - a.s1) / 14.); } } if let Some(b) = pb { if b.s0 - s < r { o += (of(b) - o) * sm(1. - (b.s0 - s) / r); } } } } }
        let i = self.ix(s); clamp(o, -(t.wl[i] as f64 - 0.7).max(0.2), (t.wr[i] as f64 - 0.7).max(0.2))
    }
    pub fn speed_at(&self, s: f64) -> f64 { let mut v = self.tr.v.as_ref().map_or(14., |v| v[self.ix(s)] as f64) * self.vmul; for m in &self.mods { if s >= m.s0 && s <= m.s1 { v = m.min.max(m.max.min(if m.min > 0. { v.max(m.min) } else { v })); } } v }
    pub fn min_at(&self, s: f64) -> f64 { self.mods.iter().filter(|q| s >= q.s0 - 6. && s <= q.s1).fold(0., |m, q| q.min.max(m)) }
    /// ugrató vagy hurok előtt a célvonalat annak végéig tartja
    fn hold_to(&self, s: f64) -> f64 { self.mods.iter().find(|q| q.min > 0. && s > q.s0 && s <= q.s1).map_or(1e9, |q| q.s1 - 0.3) }
    pub fn update(&mut self, dt: f64, c: &mut Ctl, b: &BikeSim) {
        self.v = b.v; let p = self.tr.project(b.p.x, b.p.z, Some(self.i), 40, Some(b.p.y)); self.lost = if p.d > 25. { self.lost + dt } else { 0. }; if self.lost > 1. { let q = self.tr.project(b.p.x, b.p.z, None, 0, Some(b.p.y)); self.s = q.s; self.i = q.s; self.lost = 0.; } else { self.s = p.s; self.i = p.s; } self.off = p.off; let v = b.v.max(0.); if !self.tr.closed && self.s > self.tr.len - 3. { self.done = true; }
        let sp = hypot(b.vel.x, b.vel.z); let (hx, hz) = if sp > 4. { (b.vel.x / sp, b.vel.z / sp) } else { let l = or(hypot(b.f.x, b.f.z), 1.); (b.f.x / l, b.f.z / l) };
        if b.rail > 0. { *c = Ctl { thr: 1., ..Ctl::default() }; self.lost = 0.; return; }
        let sg = |v: f64| if v > 0. { 1. } else if v < 0. { -1. } else { 0. };
        // előrecsatolt görbület + oldalhiba és irányhiba szabályozása; kis sebességnél célpont-követés
        let tau = 0.3; let sa = self.s + v * tau; let g = self.tr.at(sa, 0.); let (tx, tz) = (g.ux, g.uz); let px = b.p.x + b.vel.x * tau - b.al * hz * tau * tau * 0.5; let pz = b.p.z + b.vel.z * tau + b.al * hx * tau * tau * 0.5; let off = -(px - g.x) * tz + (pz - g.z) * tx; let vr = v * (hz * tx - hx * tz) + b.al * tau; let w = 1.9; let se = self.hold_to(self.s); let want = self.off_at(sa.min(se)); let dw = ((self.off_at((sa + v * 0.4 + 1.).min(se)) - want) / 0.4) * if v > 2. { 1. } else { 0. }; let lc = clamp(b.a_max * 0.72 - (v * v * g.k).abs(), 4.2, 7.); let aw = v * v * g.k + clamp(w * w * clamp(want - off, -4., 4.) + 2. * 0.95 * w * (dw - vr), -lc, lc);
        let ld = clamp(3. + v * 0.6, 4.2, 40.); let q = self.tr.at(self.s + ld, self.off_at((self.s + ld).min(se))); let (dx, dz) = (q.x - b.p.x, q.z - b.p.z); let d2 = (dx * dx + dz * dz).max(4.); let e = -dx * hz + dz * hx; let fwd = dx * hx + dz * hz; let k = if fwd < 0. { sg(or(e, 1.)) * 0.35 } else { 2. * e / d2 }; let ap = k * v * v; let mix = clamp((v - 5.) / 7., 0., 1.); let a = ap * (1. - mix) + aw * mix; let mut st = clamp(a / b.a_max.max(0.6), -1., 1.); if v < 3. { st = clamp(k * 6., -1., 1.); } self.st += clamp(st - self.st, -dt * 9., dt * 9.); if b.air > 0.06 { self.st = 0.; } c.steer = self.st;
        // sebesség: a következő fél-egy másodperc legkisebb célja
        let mut vt = 1e9f64; for h in [0.15, 0.45, 0.8] { vt = vt.min(self.speed_at(self.s + v * h + 1.)); } for m in &self.mods { if m.max < 200. { let mut x = m.s0 - self.s; if self.tr.closed && x < -self.tr.len / 2. { x += self.tr.len; } if x > 0. && x < 260. { vt = vt.min((m.max * m.max + 7.5 * x).sqrt()); } } } let min = self.min_at(self.s + v * 0.2); if min > 0. { vt = vt.max(min); } vt = vt.min(self.cap); vt *= 1. - 0.25 * clamp((p.off - self.off_at(self.s)).abs() / 6. - 0.4, 0., 1.); self.vt = vt; let er = vt - v; c.thr = clamp(er * 0.55 + if er > -0.6 { 0.22 } else { 0. }, 0., 1.);
        // fékezés: dőlésben csak annyi, amennyi tapadás marad
        let lat = clamp(b.al.abs() / b.a_max.max(1.), 0., 1.); let bm = 0.82 * (1. - lat * lat).sqrt() * (1. - 0.45 * lat); let bw = clamp(-er * 0.2 - 0.1, 0., bm); self.bk += clamp(bw - self.bk, -dt * 6., dt * 2.6); if self.bk > bm { self.bk = bm; } if er > 0. { self.bk = 0.; } c.bf = self.bk; c.br = c.bf * 0.5 * (1. - 0.6 * lat); c.lean = 0.; c.up = false; c.down = false; c.clutch = 0.; c.nos = false; c.tuck = if v > 28. && c.thr > 0.8 && c.steer.abs() < 0.4 { 1. } else { 0. };
        self.stuck = if v < 1. && c.thr > 0.5 { self.stuck + dt } else { 0. };
    }
}
