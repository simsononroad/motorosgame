//! Mérőpad (src/game/dyno.ts): emelvény görgővel a hátsó kerék alatt, első kerékszorító, hevederek, ventilátor, műszerállvány.
use super::solid::{Mt, Solid}; use crate::world::types::s as L; use std::f64::consts::TAU;
/// az emelvény magassága (m)
pub const DH: f64 = 0.26;
/// a ventilátor lapátkerekének és a görgőnek a helye: magasság, hossz
pub fn at(wb: f64) -> [[f64; 2]; 2] { [[0.72, wb / 2. + 1.63], [DH - 0.2, -wb / 2.]] }
/// állvány, ventilátorlapátok, görgő; `wb`: tengelytáv méterben
pub fn stand(wb: f64) -> [Solid; 3] {
    let m = |c: u32, r: f64, m: f64| Mt { l: L::METAL, c, r, m, fx: 0, a: 1. }; let (zr, zf) = (-wb / 2., wb / 2.); let mut s = Solid::new();
    s.mm(m(0x1c4f96, 0.45, 0.3)); for x in [-0.52, 0.52] { s.bx(x, DH / 2. - 0.01, 0., 0.1, DH / 2. - 0.01, wb / 2. + 0.55, 0.012); } s.bx(0., DH / 2., zf + 0.5, 0.42, DH / 2., 0.05, 0.01).bx(0., DH / 2., zr - 0.5, 0.42, DH / 2., 0.05, 0.01);
    let (z0, z1) = (zr + 0.24, zf + 0.55); s.mm(m(0x70767c, 0.5, 0.7)).bx(0., DH - 0.012, (z0 + z1) / 2., 0.42, 0.012, (z1 - z0) / 2., 0.004).bx(0., DH - 0.012, zr - 0.4, 0.42, 0.012, 0.15, 0.004).prism(&[[zr - 1.55, 0.], [zr - 0.55, 0.], [zr - 0.55, DH - 0.005]], -0.42, 0.42, true);
    s.mm(m(0xf3b61f, 0.45, 0.2)); for x in [-0.09, 0.09] { s.bx(x, DH + 0.1, zf + 0.02, 0.012, 0.1, 0.3, 0.004); } s.bx(0., DH + 0.13, zf + 0.33, 0.1, 0.13, 0.015, 0.004);
    s.mm(m(0x16181b, 0.8, 0.)); for x in [-1., 1.] { s.tube(&[[x * 0.5, DH, zf + 0.42], [x * 0.2, DH + 0.72, zf - 0.32]], 0.012, 6); }
    s.mm(m(0x2a2f35, 0.5, 0.4)).push(-1.5, 0., zf + 0.1, 118., 0., 0.).bx(0., 0.5, 0., 0.24, 0.5, 0.17, 0.015).bx(0., 1.25, -0.02, 0.36, 0.24, 0.035, 0.012).tube(&[[0., 1., 0.], [0., 1.1, 0.]], 0.03, 8); s.mm(Mt { fx: 1, a: 0.25, ..m(0xdfe7ea, 0.3, 0.) }).bx(0., 1.25, 0.018, 0.33, 0.21, 0.004, 0.001).pop();
    s.push(0., 0., zf + 1.55, 0., 0., 0.).mm(m(0x1b1d20, 0.6, 0.)).torus([0., 0.72, 0.], 0.42, 0.025, 36, 8).torus([0., 0.72, 0.16], 0.42, 0.025, 36, 8); for i in 0..12 { let (q, c) = (i as f64 / 12. * TAU).sin_cos(); s.cyl([c * 0.05, 0.72 + q * 0.05, 0.], [c * 0.42, 0.72 + q * 0.42, 0.], 0.004, 0.004, 5); } s.tube(&[[-0.3, 0.42, 0.08], [-0.4, 0., 0.08]], 0.02, 6).tube(&[[0.3, 0.42, 0.08], [0.4, 0., 0.08]], 0.02, 6).pop();
    let mut f = Solid::new(); f.mm(m(0xc8172b, 0.4, 0.2)).cyl([0., 0., -0.05], [0., 0., 0.05], 0.06, 0.06, 14); for i in 0..5 { f.push(0., 0., 0., 0., 0., i as f64 * 72.).push(0., 0.21, 0., 28., 0., 0.).bx(0., 0., 0., 0.07, 0.17, 0.004, 0.002).pop().pop(); }
    let mut d = Solid::new(); d.mm(m(0x9aa0a6, 0.35, 0.9)).cyl([-0.4, 0., 0.], [0.4, 0., 0.], 0.2, 0.2, 40).mm(m(0x3a3f45, 0.6, 0.6)); for i in 0..20 { let (q, c) = (i as f64 / 20. * TAU).sin_cos(); d.bx(0., q * 0.2, c * 0.2, 0.36, 0.004, 0.004, 0.001); } [s, f, d]
}
