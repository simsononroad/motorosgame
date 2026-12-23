//! Véletlen versenypálya világa egyetlen sorszámból (src/world/randomWorld.ts)
use super::{graph::PathPt, noise::{clamp, fbm, hypot, jround, lerp, or, smooth, vnoise, Rng}, types::{c, Meta}, wd::{catmull, ExtD, RoadAttr, RoadNet, WorldData}};
use rayon::prelude::*; use std::{f64::consts::PI, sync::Arc};
pub const BIOMES: [&str; 4] = ["Zöld dombok", "Sziklás pusztaság", "Erdős hegyek", "Aratás"];
type P2 = [f64; 2];
fn ring(r: &mut Rng, km: f64) -> Option<Vec<P2>> {
    let n = jround(9. + km * 1.1 + r.f() * 3.) as usize; let rr = (km * 1000.) / 6.9; let a0 = r.f() * 6.28; let mut v: Vec<P2> = vec![];
    for i in 0..n { let a = a0 + ((i as f64 + (r.f() - 0.5) * 0.62) / n as f64) * 2. * PI; let q = rr * if i % 2 == 1 { 0.62 + 0.3 * r.f() } else { 0.95 + 0.4 * r.f() }; v.push([a.cos() * q * 1.12, a.sin() * q * 0.92]); }
    let mut out: Vec<P2> = vec![];
    for i in 0..n {
        let (a, b, d) = (v[(i + n - 1) % n], v[i], v[(i + 1) % n]); let (ux, uz, vx, vz) = (a[0] - b[0], a[1] - b[1], d[0] - b[0], d[1] - b[1]); let (l1, l2) = (hypot(ux, uz), hypot(vx, vz)); if l1.min(l2) < 130. { return None; } let th = clamp((ux * vx + uz * vz) / l1 / l2, -1., 1.).acos(); if th < 0.75 { return None; }
        let t0 = l1.min(l2) * 0.36; let tn = (th / 2.).tan(); let rad = (t0 * tn).min(42. + 130. * r.f()); let t = rad / tn; if rad < 24. { return None; }
        let p0 = [b[0] + (ux / l1) * t, b[1] + (uz / l1) * t]; let p1 = [b[0] + (vx / l2) * t, b[1] + (vz / l2) * t]; let (bx, bz) = (ux / l1 + vx / l2, uz / l1 + vz / l2); let bl = or(hypot(bx, bz), 1.); let cd = rad / (th / 2.).sin(); let o = [b[0] + (bx / bl) * cd, b[1] + (bz / bl) * cd];
        let a = (p0[1] - o[1]).atan2(p0[0] - o[0]); let mut e = (p1[1] - o[1]).atan2(p1[0] - o[0]); while e - a > PI { e -= 2. * PI } while e - a < -PI { e += 2. * PI } let m = (((e - a).abs() * rad) / 5.).ceil().max(3.) as usize; for k in 0..=m { let q = a + ((e - a) * k as f64) / m as f64; out.push([o[0] + rad * q.cos(), o[1] + rad * q.sin()]); }
    }
    let ol = out.len(); let mut s = vec![0.]; for i in 1..=ol { let (a, b) = (out[i - 1], out[i % ol]); s.push(s[i - 1] + hypot(b[0] - a[0], b[1] - a[1])); } let l = s[ol]; let nn = jround(l / 5.) as usize; let mut q: Vec<P2> = vec![]; let mut j = 0;
    for i in 0..nn { let d = (i as f64 * l) / nn as f64; while s[j + 1] < d { j += 1; } let (a, b) = (out[j], out[(j + 1) % ol]); let t = (d - s[j]) / or(s[j + 1] - s[j], 1.); q.push([lerp(a[0], b[0], t), lerp(a[1], b[1], t)]); }
    for _ in 0..6 { let w = q.clone(); for i in 0..nn { let (a, b, c) = (w[(i + nn - 1) % nn], w[i], w[(i + 1) % nn]); q[i] = [b[0] * 0.5 + (a[0] + c[0]) * 0.25, b[1] * 0.5 + (a[1] + c[1]) * 0.25]; } }
    let mut i = 0; while i < nn { let mut k = i + 24; while k < nn { let g = (k - i).min(nn - (k - i)); if g >= 24 { let d = hypot(q[i][0] - q[k][0], q[i][1] - q[k][1]); if d < 62. && g as f64 * 5. > d * 2.2 { return None; } } k += 3; } i += 3; } Some(q)
}
pub fn create(seed: f64, biome: Option<usize>, km: f64) -> WorldData {
    let mut q = None; for t in 0..400 { let mut r = Rng::new(seed * 7919. + t as f64 * 104729. + 13.); q = ring(&mut r, km); if q.is_some() { break; } }
    let mut q = q.unwrap_or_else(|| (0..800).map(|i| { let a = (i as f64 / 800.) * 6.2832; [a.cos() * 640., a.sin() * 480.] }).collect());
    let biome = biome.unwrap_or_else(|| (Rng::new(seed + 5.).f() * 4.).floor() as usize); let sd = (seed % 997.) as i32 + 3; let n = q.len(); let amp = [70., 95., 150., 40.][biome]; let hs = [0.0011, 0.0013, 0.0012, 0.0009][biome];
    let base = move |x: f64, z: f64| { let e = smooth(1500., 2900., hypot(x, z)); let mut h = 200. + (fbm(x * hs, z * hs, 5, sd) - 0.5) * 2. * amp + (fbm(x * 0.006, z * 0.006, 3, sd + 1) - 0.5) * amp * 0.16; if biome == 1 { let t = vnoise(x * 0.0035, z * 0.0035, sd + 2); h += smooth(0.52, 0.6, t) * 26. + smooth(0.68, 0.73, t) * 22.; } h + e * (90. + 210. * fbm(x * 0.0016, z * 0.0016, 4, sd + 3)) };
    let mut h: Vec<f64> = q.iter().map(|p| base(p[0], p[1])).collect(); let st = 5.;
    for _ in 0..90 { let w = h.clone(); for i in 0..n { h[i] = w[i] * 0.4 + (w[(i + n - 1) % n] + w[(i + 1) % n]) * 0.12 + (w[(i + n - 4) % n] + w[(i + 4) % n]) * 0.18; } }
    { let m = 0.07 * st; let (mut lo, mut hi) = (h.clone(), h.clone()); for q in 0..2 * n { let (i, j) = (q % n, (q + 1) % n); lo[j] = lo[j].min(lo[i] + m); hi[j] = hi[j].max(hi[i] - m); } for q in (1..=2 * n).rev() { let i = q % n; let j = (i + n - 1) % n; lo[j] = lo[j].min(lo[i] + m); hi[j] = hi[j].max(hi[i] - m); } for i in 0..n { h[i] = (lo[i] + hi[i]) / 2.; } }
    for _ in 0..20 { let w = h.clone(); for i in 0..n { h[i] = w[i] * 0.5 + (w[(i + n - 1) % n] + w[(i + 1) % n]) * 0.25; } }
    let bend: Vec<f64> = (0..n as i64).map(|i| { let g = |k: i64| q[(i + k).rem_euclid(n as i64) as usize]; (-10..=26).map(|k| { let (a, b, c) = (g(k - 1), g(k), g(k + 1)); ((b[0] - a[0]) * (c[1] - b[1]) - (b[1] - a[1]) * (c[0] - b[0])).abs() / 25. }).sum() }).collect(); let mut s0 = 0; for i in 1..n { if bend[i] < bend[s0] - 1e-7 { s0 = i } } q.rotate_left(s0); h.rotate_left(s0);
    const HALF: f64 = 5.; const X0: f64 = -3072.; const CH: f64 = 256.; const NC: i32 = 24; let step = 8.; let w = (NC as f64 * CH / step) as usize + 5; let g0 = X0 - 2. * step; let mut g: Vec<f32> = (0..w * w).into_par_iter().map(|m| base(g0 + (m % w) as f64 * step, g0 + (m / w) as f64 * step) as f32).collect(); let mut d = vec![1e9f32; w * w]; let mut rh = vec![0f32; w * w];
    for k in 0..n { let [x, z] = q[k]; let lo = |v: f64| ((v - 130. - g0) / step).floor().max(0.) as usize; let hi = |v: f64| ((v + 130. - g0) / step).ceil().min(w as f64 - 1.) as usize; for j in lo(z)..=hi(z) { for i in lo(x)..=hi(x) { let e = hypot(g0 + i as f64 * step - x, g0 + j as f64 * step - z); let m = j * w + i; if e < d[m] as f64 { d[m] = e as f32; rh[m] = h[k] as f32; } } } }
    for m in 0..g.len() { if d[m] < 130. { g[m] = lerp(rh[m] as f64 - 0.15, g[m] as f64, smooth(17., 125., d[m] as f64)) as f32; } }
    let wf = w as f64; let demf = move |x: f64, z: f64| { let (fx, fz) = (clamp((x - g0) / step, 1., wf - 2.001), clamp((z - g0) / step, 1., wf - 2.001)); let (ix, iz) = (fx as usize, fz as usize); let tx = fx - ix as f64; let r = |j: usize| { let a = j * w + ix; catmull(g[a - 1] as f64, g[a] as f64, g[a + 1] as f64, g[a + 2] as f64, tx) }; catmull(r(iz - 1), r(iz), r(iz + 1), r(iz + 2), fz - iz as f64) };
    let d = Arc::new(d); let landuse = move |x: f64, z: f64| -> i32 { let i = clamp(jround((x - g0) / step), 0., wf - 1.) as usize; let j = clamp(jround((z - g0) / step), 0., wf - 1.) as usize; let d = d[j * w + i] as f64; let v = fbm(x * 0.004, z * 0.004, 3, sd + 9); let u = vnoise(x * 0.012, z * 0.012, sd + 10); if d < 13. { return if biome == 1 { 5 } else { 0 }; }
        match biome { 0 => if v > 0.56 && d > 24. { 2 } else if u > 0.6 { 1 } else { 0 }, 1 => if v > 0.66 && d > 28. { 9 } else if u > 0.35 { 5 } else { 1 }, 2 => if (v > 0.4 || u > 0.72) && d > 21. { 2 } else if u > 0.5 { 1 } else { 0 }, _ => { let f = 16 + ((vnoise((x / 190.).floor(), (z / 150.).floor(), sd) * 97.).abs().floor() as i32 % 7); if v > 0.62 && d > 26. { 2 } else if d < 22. { 1 } else { f } } } };
    let a = |f: &dyn Fn(usize) -> f64| -> Vec<f32> { (0..=n).map(|i| f(i % n) as f32).collect() };
    let mut net = RoadNet { cs: vec![0, n as u32 + 1], x: a(&|i| q[i][0]), z: a(&|i| q[i][1]), h: a(&|i| h[i]), wl: a(&|_| HALF), wr: a(&|_| HALF), sa: vec![0; n + 1], attr: vec![RoadAttr { c: c::TERTIARY, lanes: 2, sp: 90., name: "Versenypálya".into(), lm: 1, ..Default::default() }], ..Default::default() }; net.finish();
    let path = (0..n).map(|i| PathPt { x: q[i][0], z: q[i][1], h: h[i], wl: HALF, wr: HALF, cls: c::TERTIARY, sp: 130., c: 0, ow: 0 }).collect();
    WorldData { pecel: false, meta: Meta { x0: X0, z0: X0, chunk: CH, ncx: NC, ncz: NC, places: vec![] }, net, dem: Box::new(demf), landuse: Box::new(landuse), roads: None, bld: None, ext: None, ext_d: ExtD::default(), gantry: vec![], squares: None, surf: None, path, biome, seed }
}
