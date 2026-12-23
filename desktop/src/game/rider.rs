//! A motoros testtartása (src/game/rider.ts): két-csontos IK (kéz–markolat, láb–lábtartó), ráhasalás, bedőlés, felállás.
use crate::{bikes::model::BikeMeta, world::{bundle::{data_dir, Bundle}, noise::{clamp, hypot3}, wd::nums}}; use glam::{DMat3, DQuat, DVec3}; use std::sync::{Arc, OnceLock};
pub const N: usize = 16; const X: DVec3 = DVec3::X; const Y: DVec3 = DVec3::Y; const Z: DVec3 = DVec3::Z;
#[derive(Debug)] pub struct RiderData { pub b: Bundle, pub j: [DVec3; N], pub grip: DVec3, pub head: DVec3 }
pub fn load_rider() -> Result<Arc<RiderData>, String> { static D: OnceLock<Result<Arc<RiderData>, String>> = OnceLock::new(); D.get_or_init(|| { let b = Bundle::load(data_dir().join("rider/rider.bin"))?; let v = |j: &serde_json::Value| { let n = nums(j); DVec3::new(n[0], n[1], n[2]) }; let m = &b.meta; let j = std::array::from_fn(|i| v(&m["joints"][i])); let (grip, head) = (v(&m["grip"]), v(&m["head"])); Ok(Arc::new(RiderData { j, grip, head, b })) }).clone() }
#[derive(Clone, Copy, Debug, Default)] pub struct RidePose { pub phi: f64, pub tuck: f64, pub steer: f64, pub stand: f64, pub shift: f64, pub look: f64, pub pitch: f64, pub foot: f64 }
#[derive(Clone, Copy, Debug, Default)] struct St { tuck: f64, stand: f64, roll: f64, shift: f64, look: f64, th: f64, foot: f64 }
pub struct Rider { pub d: Arc<RiderData>, pub q: [DQuat; N], pub p: [DVec3; N], /** csontmátrixok a GPU-nak */ pub bones: [f32; N * 16], pub sport: f64, /** szemhely a motor helyi rendszerében */ pub eye: DVec3, s: St, rest: [(DVec3, DVec3); N], m: BikeMeta }
fn basis(x: DVec3, y: DVec3, z: DVec3) -> DQuat { DQuat::from_mat3(&DMat3::from_cols(x, y, z)) }
fn frame(dir: DVec3, out: DVec3) -> DQuat { let y = (out - dir * out.dot(dir)).normalize(); basis(y.cross(dir), y, dir) }
fn ra(a: DVec3, v: f64) -> DQuat { DQuat::from_axis_angle(a, v) }
impl Rider {
    pub fn new(d: Arc<RiderData>, meta: &BikeMeta) -> Self {
        let mut rest = [(Z, Y); N]; for [a, b, c] in [[4, 5, 6], [7, 8, 9], [10, 11, 12], [13, 14, 15]] { for [p, q] in [[a, b], [b, c]] { let d1 = (d.j[b] - d.j[a]).normalize(); let d2 = (d.j[c] - d.j[b]).normalize(); let o = (d1 - d2).normalize(); let dir = (d.j[q] - d.j[p]).normalize(); rest[p] = (dir, (o - dir * o.dot(dir)).normalize()); } }
        Rider { q: [DQuat::IDENTITY; N], p: d.j, d, bones: [0.; N * 16], sport: clamp((280. - (meta.grip[1] - meta.seat[1])) / 220., 0., 1.), eye: DVec3::ZERO, s: St { th: 0.4, ..St::default() }, rest, m: meta.clone() }
    }
    /// két csontos IK
    fn limb(&mut self, [a, b, c]: [usize; 3], from: DVec3, to: DVec3, pole: DVec3) {
        let j = &self.d.j; let (l1, l2) = (j[a].distance(j[b]), j[b].distance(j[c])); let mut v = to - from; let mut l = v.length(); let mx = (l1 + l2) * 0.998; if l > mx { v *= mx / l; l = mx; } let v = v.normalize(); let ca = clamp((l1 * l1 + l * l - l2 * l2) / (2. * l1 * l), -1., 1.); let sa = (1. - ca * ca).sqrt(); let o = (pole - v * pole.dot(v)).normalize(); self.p[a] = from; self.p[b] = from + v * (l1 * ca) + o * (l1 * sa); self.p[c] = from + v * l;
        for [i, k] in [[a, b], [b, c]] { let dir = (self.p[k] - self.p[i]).normalize(); self.q[i] = frame(dir, o) * frame(self.rest[i].0, self.rest[i].1).inverse(); }
    }
    /// testtartás számítása a motor helyi rendszerében; steer_q/steer_p: a kormány forgatása és tengelye
    pub fn pose(&mut self, r: &RidePose, dt: f64, steer_q: DQuat, steer_p: DVec3) {
        let k = 1. - (-dt * 7.).exp(); let sp = self.sport; let s = &mut self.s; s.tuck += (r.tuck - s.tuck) * k; s.stand += (r.stand - s.stand) * k; s.shift += (r.shift - s.shift) * k; s.roll += (r.phi - s.roll) * (1. - (-dt * 9.).exp()); s.look += (r.look - s.look) * k; s.foot += (r.foot - s.foot) * k; let mut s = *s; let m = &self.m;
        let hang = clamp(s.roll * (0.05 + 0.16 * sp), -0.14, 0.14); let mut p = m.pt(m.seat[0] - 25. + s.tuck * -40. * sp - s.shift * 90., m.seat[1] + 92. + s.stand * 175., 0.); p.x -= hang; p.z += s.stand * 0.05 - s.tuck * 0.02;
        // törzsszög: a legkisebb előredőlés, amellyel a kéz eléri a markolatot
        let g = [1., -1.].map(|sg| steer_q * (m.pt(m.grip[0], m.grip[1], sg * m.grip[2]) - steer_p) + steer_p); let peg = [1., -1.].map(|sg| m.pt(m.peg[0], m.peg[1], sg * m.peg[2])); let roll = s.roll * (0.02 + 0.2 * sp); let gm = (g[0] + g[1]) * 0.5; let mut th = 0.1f64; while th < 1.35 { let sh = DVec3::new(0., 0.445 * th.cos(), 0.445 * th.sin()) + p; let dx = (g[0].x.abs() - 0.178).abs(); if hypot3(sh.y - gm.y - 0.03, gm.z - 0.085 - sh.z, dx) < 0.485 { break; } th += 0.03; }
        th += s.tuck * (0.36 + 0.02 * sp) + s.stand * 0.22 - s.shift.max(0.) * 0.1; th = clamp(th, 0.05, 1.32); s.th += (th - s.th) * (1. - (-dt * 10.).exp()); self.s.th = s.th; let j = self.d.j;
        // törzs
        { let t0 = 0.3844; let yaw = -r.steer * 0.25; for (i, a) in [s.th * (0.6 + 0.1 * sp) - t0, s.th * 0.94 - t0, s.th * 1.2 - t0].into_iter().enumerate() { let f = i as f64; self.q[i] = ra(Z, roll * (0.4 + 0.3 * f)) * ra(Y, yaw * f * 0.5) * ra(X, a); } self.p[0] = p; for i in 0..3 { self.p[i + 1] = self.q[i] * (j[i + 1] - j[i]) + self.p[i]; } }
        // fej: vízszinthez közelít, benéz a kanyarba
        let up = s.th * 1.2; self.q[3] = ra(Y, clamp(-s.look * 0.9, -0.8, 0.8)) * ra(Z, -s.roll * 0.45) * ra(X, clamp(-r.pitch * 0.7 + 0.06 + s.tuck * 0.12, up - 1.35, 0.6));
        for i in 0..2 { let sg = if i == 1 { -1. } else { 1. }; let (a, l) = (4 + i * 3, 10 + i * 3); let (sw, dr) = (0.3 + 0.22 * sp, 0.07 + 0.09 * sp); // karok
            let b = steer_q * DVec3::new(sg * f64::cos(sw), -dr, -f64::sin(sw)).normalize(); let sj = self.q[2] * (j[a] - j[2]) + self.p[2]; let mut f = g[i] - sj; f.y = f.y * 0.62 + 0.03; f = (f - b * f.dot(b)).normalize(); let xb = b * sg; self.q[a + 2] = basis(xb, f.cross(xb), f); let mut hw = self.d.grip; hw.x *= sg; let w = g[i] - self.q[a + 2] * (hw - j[a + 2]); let qh = self.q[a + 2]; self.limb([a, a + 1, a + 2], sj, w, DVec3::new(sg * (0.75 + 0.35 * sp), -0.75 + s.tuck * 0.2, -0.12 - s.stand * 0.2)); self.q[a + 2] = qh;
            let hj = self.q[0] * (j[l] - j[0]) + self.p[0]; let down = if i == 0 { s.foot } else { 0. }; let mut ank = peg[i] + DVec3::new(sg * 0.012, 0.104, -0.098); if down > 0.01 { ank = ank.lerp(DVec3::new(sg * 0.4, 0.112, ank.z + 0.1), down); } // lábak
            self.limb([l, l + 1, l + 2], hj, ank, DVec3::new(sg * (0.34 + (-sg * s.roll).max(0.) * (0.4 + 1.3 * sp)), 0.45, 1.)); self.q[l + 2] = ra(Y, sg * 0.1) * ra(X, 0.12 + 0.12 * sp - down * 0.1); self.p[l + 2] = ank; }
        self.write();
    }
    pub fn write(&mut self) { for i in 0..N { let r = DMat3::from_quat(self.q[i]); let t = self.p[i] - r * self.d.j[i]; for (c, v) in [r.x_axis, r.y_axis, r.z_axis, t].into_iter().enumerate() { let k = i * 16 + c * 4; self.bones[k] = v.x as f32; self.bones[k + 1] = v.y as f32; self.bones[k + 2] = v.z as f32; self.bones[k + 3] = (c == 3) as i32 as f32; } } self.eye = self.q[3] * (self.d.head - self.d.j[3] + DVec3::new(0., 0., 0.075)) + self.p[3]; }
}
