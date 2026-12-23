//! Egy 256 m-es terület teljes geometriája (src/world/chunkBuild.ts, chunkWorker.ts)
use super::{earcut::earcut, mb::*, noise::*, surface::*, terrain::Terrain, types::{c, is_drive, ph, s, PRIO}, wd::WorldData};
use std::{collections::HashMap};
pub const PHYS_OF_SURF: [u8; 7] = [ph::ASPHALT, ph::CONCRETE, ph::PAVER, ph::GRAVEL, ph::RAIL, ph::WATER, ph::DIRT];
/// előre csoportosított elemek chunkonként
#[derive(Default)] pub struct Aux { rail_skip: HashMap<usize, Vec<(f64, f64)>>, fence: HashMap<i64, Vec<usize>>, point: HashMap<i64, Vec<usize>>, wire: HashMap<i64, Vec<usize>> }
pub fn prepare(w: &WorldData) -> Aux {
    let mut a = Aux::default(); let n = &w.net; let ck = |x: f64, z: f64| ((z - w.meta.z0) / w.meta.chunk).floor() as i64 * 4096 + ((x - w.meta.x0) / w.meta.chunk).floor() as i64;
    if let Some(r) = &w.roads { let (js, jc, jk) = (&r.a["js"], &r.a["jc"], &r.a["jk"]);
        for j in 0..r.a["jt"].len() { let mut hw = 0f64; let mut rails = vec![]; for q in js.get(j) as usize..js.get(j + 1) as usize { let c_ = jc.get(q) as usize; let i = n.cs[c_] as usize + jk.get(q) as usize; let cl = n.at_of(i).c; if cl == c::RAIL || cl == c::LIGHT_RAIL { rails.push((c_, n.s[i] as f64)); } else if cl <= 14 { hw = hw.max(n.l(i)).max(n.r(i)); } } if hw > 0. { for (c_, s) in rails { a.rail_skip.entry(c_).or_default().push((s - hw * 1.25 - 0.4, s + hw * 1.25 + 0.4)); } } } }
    if let Some(e) = &w.ext { let d = &w.ext_d; let fs = &e.a["fs"];
        for i in 0..e.a["ft"].len() { let m = (fs.get(i) as usize + fs.get(i + 1) as usize) >> 1; a.fence.entry(ck((d.fx[m - 1] as f64 + d.fx[m] as f64) / 2., (d.fz[m - 1] as f64 + d.fz[m] as f64) / 2.)).or_default().push(i); }
        for i in 0..e.a["pk"].len() { a.point.entry(ck(d.px[i] as f64, d.pz[i] as f64)).or_default().push(i); }
        let wa = &e.a["wa"]; for i in 0..wa.len() { let q = wa.get(i) as usize; a.wire.entry(ck(d.px[q] as f64, d.pz[q] as f64)).or_default().push(i); } }
    a
}
#[derive(Clone, Default, Debug)] pub struct Ground { pub pos: Vec<f32>, pub nor: Vec<i8>, pub idx: Vec<u32>, pub w1: Vec<u8>, pub w2: Vec<u8>, pub tint: Vec<u8> }
/// ütközőháló: járható felület vagy szilárd falak
#[derive(Clone, Default, Debug)] pub struct ColMesh { pub pos: Vec<f32>, pub idx: Vec<u32>, pub mat: Vec<u8> }
#[derive(Clone, Default, Debug)] pub struct Chunk { pub cx: i32, pub cz: i32, pub lod: i32, pub ground: Ground, pub road: Option<Mesh>, pub build: Option<Mesh>, pub cut: Option<Mesh>, pub leaf: Option<Mesh>, pub water: Option<Mesh>, pub wire: Vec<f32>, /** x,y,z,yaw,scale,aux,kind */ pub inst: Vec<f32>, pub mask: Option<Vec<u8>>, pub col: Option<ColMesh>, pub solid: Option<ColMesh>, pub min_y: f64, pub max_y: f64 }
pub type C3 = [f64; 3];
const WALLC: [C3; 16] = [[232., 200., 134.], [238., 222., 186.], [240., 236., 226.], [214., 208., 196.], [228., 184., 142.], [208., 160., 134.], [204., 212., 180.], [196., 206., 212.], [222., 196., 156.], [240., 214., 120.], [236., 232., 214.], [186., 176., 160.], [226., 150., 96.], [244., 240., 236.], [216., 190., 128.], [230., 206., 178.]];
const CROPC: [C3; 8] = [[214., 190., 122.], [112., 142., 58.], [138., 112., 84.], [206., 188., 78.], [168., 174., 96.], [92., 128., 48.], [190., 158., 104.], [146., 162., 76.]];
pub const FENCE_H: [f64; 11] = [1.35, 1.5, 1.45, 1.7, 1.5, 1.7, 0.78, 3.7, 1.05, 0.85, 1.2];
pub fn q4(a: C3, b: C3, c: C3, d: C3) -> [f64; 12] { [a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2], d[0], d[1], d[2]] }
pub fn t3(a: C3, b: C3, c: C3) -> [f64; 9] { [a[0], a[1], a[2], b[0], b[1], b[2], c[0], c[1], c[2]] }
pub fn tc(m: &mut MB, l: i32, c: C3) { m.m1(l).tint(c[0], c[1], c[2]); }
/// talajmagasság tárgyakhoz: burkolaton a burkolaté
struct Gy<'a, 'w> { t: &'a mut Terrain<'w>, smp: Option<&'a SurfSampler>, ox: f64, oz: f64 }
impl Gy<'_, '_> { fn y(&mut self, x: f64, z: f64) -> f64 { self.smp.and_then(|s| s.at(x - self.ox, z - self.oz)).unwrap_or_else(|| self.t.height(x, z)) } }

pub fn build_chunk(w: &WorldData, aux: &Aux, cx: i32, cz: i32, lod: i32) -> Chunk {
    let sf = if lod < 2 { w.surf.as_ref().and_then(|s| s.get(cx, cz)) } else { None }; let m_ = &w.meta; let ch = m_.chunk; let (ox, oz) = (m_.x0 + cx as f64 * ch, m_.z0 + cz as f64 * ch); let nn = &w.net; let key = cz as i64 * 4096 + cx as i64;
    let mut tr = Terrain::new(w, ox - 6., oz - 6., ox + ch + 6., oz + ch + 6.); let stepi = if lod == 0 { 4 } else if lod == 1 { 8 } else { 16 }; let step = stepi as f64; let n = ch as usize / stepi; let ww = n + 3; let (mut col, mut solid) = (CB::default(), CB::default()); let (mut min_y, mut max_y) = (1e9f64, -1e9f64);
    let mut h = vec![0f32; ww * ww]; let mut e = vec![0f32; ww * ww]; let mut ec = vec![0i32; ww * ww]; let mut cn = vec![false; ww * ww];
    for j in 0..ww { for i in 0..ww { let k = j * ww + i; let (gx, gz) = (ox + (i as f64 - 1.) * step, oz + (j as f64 - 1.) * step); h[k] = tr.height(gx, gz) as f32; e[k] = tr.edge as f32; ec[k] = tr.ecls; if lod == 2 && tr.edge > 7. && (w.landuse)(gx, gz) == 2 { h[k] = (h[k] as f64 + 6. + 5. * hash2(gx, gz, 77)) as f32; cn[k] = true; } min_y = min_y.min(h[k] as f64); max_y = max_y.max(h[k] as f64); } }
    let mut clip = None; if let Some(sf) = &sf { let mut hh = vec![0f32; (n + 1) * (n + 1)]; for j in 0..=n { for i in 0..=n { hh[j * (n + 1) + i] = h[(j + 1) * ww + i + 1]; } } clip = Some(clip_ground(sf, n, step, &mut hh)); for j in 0..=n { for i in 0..=n { h[(j + 1) * ww + i + 1] = hh[j * (n + 1) + i]; } } }
    let xv = clip.as_ref().map_or(0, |c: &Clip| c.v.len()); let v0 = (n + 1) * (n + 1); let tot = v0 + xv + (n + 1) * 4; let mut g = Ground { pos: vec![0.; tot * 3], nor: vec![0; tot * 4], idx: vec![], w1: vec![0; tot * 4], w2: vec![0; tot * 4], tint: vec![0; tot * 4] };
    for j in 0..=n { for i in 0..=n {
        let v = j * (n + 1) + i; let k = (j + 1) * ww + i + 1; let (x, z) = (ox + i as f64 * step, oz + j as f64 * step); g.pos[v * 3] = (i as f64 * step + GOFF) as f32; g.pos[v * 3 + 1] = h[k]; g.pos[v * 3 + 2] = (j as f64 * step + GOFF) as f32;
        let (nx, nz) = (h[k - 1] as f64 - h[k + 1] as f64, h[k - ww] as f64 - h[k + ww] as f64); let ny = 2. * step; let l = hypot3(nx, ny, nz); g.nor[v * 4] = i8w(nx / l * 127.); g.nor[v * 4 + 1] = i8w((ny / l) * 127.); g.nor[v * 4 + 2] = i8w(nz / l * 127.);
        let mut wt = [0f32; 8]; let mut add = |q: usize, d: f64| wt[q] = (wt[q] as f64 + d) as f32; let (mut t0, mut t1, mut t2) = (0., 0., 0.); let (jx, jz) = ((hash2(x, z, 1) - 0.5) * 5., (hash2(x, z, 2) - 0.5) * 5.); let (e_, ec_) = (e[k] as f64, ec[k]);
        for q in 0..4 {
            let mut lu = (w.landuse)(x + jx + if q & 1 != 0 { 3. } else { -3. }, z + jz + if q & 2 != 0 { 3. } else { -3. }); if lu >= 16 && e_ < 7. { lu = 1; } let (mut r, mut gg, mut b) = (255., 255., 255.);
            if lu >= 16 { let c = lu - 16; let cc = CROPC[c as usize]; let dry = c == 0 || c == 3 || c == 6; add(if dry { 5 } else if c == 2 { 3 } else { 4 }, 1.); let lm = if dry { 0.92 } else { 1.05 }; r = clamp(cc[0] * 1.15 * lm, 0., 255.); gg = clamp(cc[1] * 1.2 * lm, 0., 255.); b = clamp(cc[2] * 1.35 * lm, 0., 255.); if c == 2 { r = 220.; gg = 212.; b = 205.; } }
            else if lu == 0 || lu == 3 || lu == 10 || lu == 8 { let d = vnoise(x * 0.03, z * 0.03, 5); let dry = smooth(0.35, 0.85, vnoise(x * 0.06, z * 0.06, 6)) * 0.62; add(0, 1. - dry); add(1, dry); r = 226. + 24. * d; gg = 232.; b = 212.; if lu == 3 { let p = hash2(((x + jx) / 17.).floor(), ((z + jz) / 17.).floor(), 9); let v = vnoise(x * 0.16, z * 0.16, 12); if p < 0.16 && v > 0.35 { add(0, -0.8 * (1. - dry)); add(1, -0.8 * dry); add(3, 0.8); r = 205.; gg = 196.; b = 186.; } else { let y = 0.8 + 0.28 * p; r *= y * (0.94 + 0.16 * v); gg *= y; b *= y * 0.94; if p > 0.72 { add(0, -0.5 * (1. - dry)); add(1, 0.5 * (1. - dry)); } } } if lu == 8 { r = 205.; gg = 250.; b = 190.; } }
            else { match lu { 1 | 9 | 11 => add(1, 1.), 2 => add(2, 1.), 4 => { add(6, 1.); r = 235.; gg = 235.; b = 235.; } 5 => { add(3, 0.55); add(1, 0.45); } 6 => { add(3, 1.); r = 150.; gg = 160.; b = 140.; } 7 => { add(0, 0.6); add(3, 0.4); } _ => {} } }
            t0 += r; t1 += gg; t2 += b;
        }
        if e_ < 6. && ec_ >= 0 { let f = 1. - smooth(1.5, 6., e_); let d = if is_drive(ec_) && ec_ != c::TRACK { 0.34 } else if ec_ == c::STREAM { 0.4 } else if (15..=16).contains(&ec_) { 0.7 } else { 0.1 }; for q in wt.iter_mut() { *q = (*q as f64 * (1. - f)) as f32; } let mut add = |q: usize, d: f64| wt[q] = (wt[q] as f64 + d) as f32; add(0, 4. * f * (1. - d) * 0.6); add(1, 4. * f * (1. - d) * 0.4); add(6, 4. * f * d * 0.45); add(3, 4. * f * d * 0.4); add(1, 4. * f * d * 0.15); t0 = lerp(t0, 4. * 240., f); t1 = lerp(t1, 4. * 244., f); t2 = lerp(t2, 4. * 230., f); }
        if cn[k] { wt = [0.; 8]; wt[1] = 4.; let v = 0.75 + 0.5 * hash2(x, z, 78); t0 = 4. * 96. * v; t1 = 4. * 124. * v; t2 = 4. * 76. * v; }
        let slope = if cn[k] { 0. } else { 1. - ny / l }; if slope > 0.12 { let f = smooth(0.12, 0.3, slope) * 0.6; for q in wt.iter_mut() { *q = (*q as f64 * (1. - f)) as f32; } wt[3] = (wt[3] as f64 + 4. * f) as f32; }
        let sum: f64 = wt.iter().map(|v| *v as f64).sum(); for q in 0..4 { g.w1[v * 4 + q] = u8w((wt[q] as f64 / sum) * 255.); g.w2[v * 4 + q] = u8w((wt[q + 4] as f64 / sum) * 255.); }
        let mac = 0.8 + 0.4 * fbm(x * 0.011, z * 0.011, 3, 11); for (q, t) in [t0, t1, t2].iter().enumerate() { g.tint[v * 4 + q] = u8w(clamp((t / 4.) * mac, 0., 255.)); } g.tint[v * 4 + 3] = 255;
    } }
    let mut gi: Vec<u32> = vec![];
    for j in 0..n { for i in 0..n { if clip.as_ref().is_some_and(|c| c.cell[j * n + i] != 0) { continue; } let a = (j * (n + 1) + i) as u32; let b = a + 1; let c = a + n as u32 + 1; let d = c + 1; if (i + j) & 1 == 1 { gi.extend([a, c, b, b, c, d]) } else { gi.extend([a, c, d, a, d, b]) } } }
    let clip_a = gi.len();
    if let Some(cl) = &clip {
        for (e, p) in cl.v.iter().enumerate() { let [x, y, z, c] = *p; let c = c as usize; let (i, j) = (c % n, c / n); let o = j * (n + 1) + i; let u = clamp((x - GOFF) / step - i as f64, 0., 1.); let q = clamp((z - GOFF) / step - j as f64, 0., 1.); let v = v0 + e; g.pos[v * 3] = x as f32; g.pos[v * 3 + 1] = y as f32; g.pos[v * 3 + 2] = z as f32;
            let mix = |a: &dyn Fn(usize) -> f64| lerp(lerp(a(o), a(o + 1), u), lerp(a(o + n + 1), a(o + n + 2), u), q);
            for k in 0..4 { g.nor[v * 4 + k] = i8w(mix(&|i| g.nor[i * 4 + k] as f64)); g.w1[v * 4 + k] = u8w(mix(&|i| g.w1[i * 4 + k] as f64)); g.w2[v * 4 + k] = u8w(mix(&|i| g.w2[i * 4 + k] as f64)); g.tint[v * 4 + k] = u8w(mix(&|i| g.tint[i * 4 + k] as f64)); } }
        gi.extend(cl.t.iter().map(|&t| if t < 0 { (-1 - t) as u32 } else { (v0 as i64 + t) as u32 }));
    }
    let gcol = gi.len(); let mut sv = v0 + xv; let sk = if lod == 0 { 1.5 } else if lod == 1 { 3. } else { 7. };
    for side in 0..4 { let f = |i: usize| match side { 0 => i, 1 => n * (n + 1) + i, 2 => i * (n + 1), _ => i * (n + 1) + n }; let s0 = sv; for i in 0..=n { let v = f(i); g.pos[sv * 3] = g.pos[v * 3]; g.pos[sv * 3 + 1] = (g.pos[v * 3 + 1] as f64 - sk) as f32; g.pos[sv * 3 + 2] = g.pos[v * 3 + 2]; for q in 0..4 { g.nor[sv * 4 + q] = g.nor[v * 4 + q]; g.w1[sv * 4 + q] = g.w1[v * 4 + q]; g.w2[sv * 4 + q] = g.w2[v * 4 + q]; g.tint[sv * 4 + q] = g.tint[v * 4 + q]; } sv += 1; } for i in 0..n { let (a, b, c) = (f(i) as u32, f(i + 1) as u32, (s0 + i) as u32); let d = c + 1; gi.extend([a, b, c, b, d, c, a, c, b, b, c, d]); } }
    // ---------------------------------------------------------------- utak
    let (mut r, mut b, mut k_, mut lf, mut wt) = (MB::new(), MB::new(), MB::new(), MB::new(), MB::new()); let lift = if lod == 2 { 0.5 } else if sf.is_some() || lod == 0 { 0. } else { 0.12 }; let mut smp = None;
    if let Some(sf) = &sf { let mut sm = emit_surface(sf, &mut r, (lod == 0).then_some(&mut col), ox, oz); if lod == 0 { border_surface(w.surf.as_ref().unwrap(), cx, cz, ch, &mut sm, Some(&mut col)); } for p in r.o.pos.chunks(3) { min_y = min_y.min(p[1] as f64); max_y = max_y.max(p[1] as f64); } smp = Some(sm); }
    let mut segs: Vec<usize> = nn.query(ox - 40., oz - 40., ox + ch + 40., oz + ch + 40.).into_iter().filter(|&i| { let (mx, mz) = ((nn.px(i) + nn.px(i + 1)) / 2., (nn.pz(i) + nn.pz(i + 1)) / 2.); mx >= ox && mx < ox + ch && mz >= oz && mz < oz + ch }).collect(); segs.sort();
    let mit = |i: usize| -> [f64; 2] { let c = nn.chain[i] as usize; let u = |a: usize, b: usize| { let (x, z) = (nn.px(b) - nn.px(a), nn.pz(b) - nn.pz(a)); let l = or(hypot(x, z), 1.); (x / l, z / l) }; let p = (i > nn.cs[c] as usize).then(|| u(i - 1, i)); let q = (i + 1 < nn.cs[c + 1] as usize).then(|| u(i, i + 1)); let (a, b) = match (p, q) { (Some(a), Some(b)) => (a, b), (Some(a), None) => (a, a), (None, Some(b)) => (b, b), _ => ((0., 0.), (0., 0.)) }; let (tx, tz) = (a.0 + b.0, a.1 + b.1); let l = or(hypot(tx, tz), 1.); let (tx, tz) = (tx / l, tz / l); let k = 1. / clamp(tx * b.0 + tz * b.1, 0.62, 1.); [-tz * k, tx * k] };
    let joins = |x: f64, z: f64, y: f64, me: u32| nn.query(x - 14., z - 14., x + 14., z + 14.).into_iter().any(|i| { let a = nn.at_of(i); if a.tu != 0 || (a.c > 9 && a.c != 13 && a.c != 14) || nn.chain[i] == me { return false; } let (dx, dz) = (nn.px(i + 1) - nn.px(i), nn.pz(i + 1) - nn.pz(i)); let l2 = or(dx * dx + dz * dz, 1.); let t = (((x - nn.px(i)) * dx + (z - nn.pz(i)) * dz) / l2).clamp(0., 1.); let (ex, ez) = (x - nn.px(i) - dx * t, z - nn.pz(i) - dz * t); let w = if -ex * dz + ez * dx > 0. { nn.r(i) } else { nn.l(i) }; hypot(ex, ez) < w + 0.5 && (nn.ph(i) + (nn.ph(i + 1) - nn.ph(i)) * t - y).abs() < 1.3 });
    let gp = |i: u32| (g.pos[i as usize * 3] as f64, g.pos[i as usize * 3 + 2] as f64);
    let on_clip = |x: f64, z: f64| gi[clip_a..gcol].chunks(3).any(|t| { let (a, b, c) = (gp(t[0]), gp(t[1]), gp(t[2])); let d = |a: (f64, f64), b: (f64, f64)| (b.0 - a.0) * (z - a.1) - (b.1 - a.1) * (x - a.0); let (u, v, q) = (d(a, b), d(b, c), d(c, a)); (u >= -1e-4 && v >= -1e-4 && q >= -1e-4) || (u <= 1e-4 && v <= 1e-4 && q <= 1e-4) });
    let holey = |i: usize| -> bool { let Some(smp) = &smp else { return false }; let (x0, z0) = (nn.px(i), nn.pz(i)); let (dx, dz) = (nn.px(i + 1) - x0, nn.pz(i + 1) - z0); let l = hypot(dx, dz); if l < 0.05 { return false; } let m = (l / 1.2).ceil().max(2.); for q in 0..=m as i32 { for o in [-0.8, -0.35, 0., 0.35, 0.8] { let h = o * if o < 0. { nn.l(i) } else { nn.r(i) }; let (x, z) = (x0 + (dx * q as f64) / m - (dz / l) * h - ox, z0 + (dz * q as f64) / m + (dx / l) * h - oz); if x < 0.03 || z < 0.03 || x > ch - 0.03 || z > ch - 0.03 || smp.at(x, z).is_some() { continue; } let c = ((z - GOFF) / step).floor() as usize * n + ((x - GOFF) / step).floor() as usize; if clip.as_ref().is_some_and(|k| k.cell[c] == 0) { continue; } if !on_clip(x, z) { return true; } } } false };
    for i in segs {
        let a = nn.at_of(i); let c_ = a.c; let chn = nn.chain[i]; if a.tu != 0 && c_ != c::STREAM { continue; } let patch = sf.is_some() && c_ <= 14 && a.ly <= 0; if patch && !holey(i) { continue; }
        if lod == 2 && ((c_ > 6 && c_ < 13) || c_ == c::STREAM) || lod == 1 && (c_ == c::PATH || c_ == c::FOOTWAY) { continue; }
        let (ma, mb) = (mit(i), mit(i + 1)); let (x0, z0, x1, z1) = (nn.px(i) - ox, nn.pz(i) - oz, nn.px(i + 1) - ox, nn.pz(i + 1) - oz); let (s0, s1) = (nn.s[i] as f64, nn.s[i + 1] as f64); let l = s1 - s0; if l < 0.01 { continue; }
        let (y0, y1) = (nn.ph(i), nn.ph(i + 1)); min_y = min_y.min(y0); max_y = max_y.max(y0); let (wl0, wr0, wl1, wr1) = (nn.l(i), nn.r(i), nn.l(i + 1), nn.r(i + 1));
        if c_ == c::STREAM { if a.tu != 0 { continue; } wt.quad8([x0 - ma[0] * 1.5, y0 - 0.72, z0 - ma[1] * 1.5, x0 + ma[0] * 1.5, y0 - 0.72, z0 + ma[1] * 1.5, x1 + mb[0] * 1.5, y1 - 0.72, z1 + mb[1] * 1.5, x1 - mb[0] * 1.5, y1 - 0.72, z1 - mb[1] * 1.5], [0., 1., 0.], [0., s0, 3., s0, 3., s1, 0., s1], [255., 255.]); continue; }
        let yo = (if sf.is_some() { 0. } else { PRIO[c_ as usize] * 0.0028 }) + lift - if patch { 0.03 } else { 0. };
        let gq = |t: f64, u: f64, dy: f64| -> C3 { [lerp(x0, x1, t) + lerp(ma[0], mb[0], t) * u, lerp(y0, y1, t) + dy, lerp(z0, z1, t) + lerp(ma[1], mb[1], t) * u] };
        if c_ == c::RAIL || c_ == c::LIGHT_RAIL {
            let mut pieces = vec![]; let mut cur = s0; let mut sk = aux.rail_skip.get(&(chn as usize)).cloned().unwrap_or_default(); sk.sort_by(|a, b| a.0.total_cmp(&b.0)); for (p, q) in sk { if q <= cur || p >= s1 { continue; } if p > cur { pieces.push((cur, p, false)); } pieces.push((cur.max(p), s1.min(q), true)); cur = s1.min(q); } if cur < s1 { pieces.push((cur, s1, false)); }
            for (p, q, cross) in pieces {
                let (ta, tb) = ((p - s0) / l, (q - s0) / l); let pp = |t: f64, u: f64, dy: f64| gq(t, u, dy + lift);
                if !cross { r.mat(s::BALLAST, 9, 0, 0).tint(255., 255., 255.); let pr = [(-2.75, -0.62), (-1.75, -0.02), (1.75, -0.02), (2.75, -0.62)]; for j in 0..3 { let f = [pp(ta, pr[j].0, pr[j].1), pp(ta, pr[j + 1].0, pr[j + 1].1), pp(tb, pr[j + 1].0, pr[j + 1].1), pp(tb, pr[j].0, pr[j].1)]; let k = [-0.5, 0., 0.5][j]; let v = q4(f[0], f[1], f[2], f[3]); r.quad8(v, [ma[0] * k, if j == 1 { 1. } else { 0.86 }, ma[1] * k], [pr[j].0, p, pr[j + 1].0, p, pr[j + 1].0, q, pr[j].0, q], [255., 255.]); if lod == 0 { col.quad(v, ph::GRAVEL); } } }
                if lod < 2 { for rx in [-0.755, 0.755] { b.m1(s::RUST).tint(200., 200., 205.); let top = if cross { 0.035 } else { 0.17 }; let w2 = 0.036; let (a0, b0, b1, a1) = (pp(ta, rx - w2, top), pp(ta, rx + w2, top), pp(tb, rx + w2, top), pp(tb, rx - w2, top)); b.quad8(q4(a0, b0, b1, a1), [0., 1., 0.], [0., p * 0.2, 0.05, p * 0.2, 0.05, q * 0.2, 0., q * 0.2], [255., 255.]);
                    if !cross { for sd in [-1., 1.] { let u = rx + sd * w2; b.tint(120., 96., 80.); b.quad(q4(pp(ta, u, 0.), pp(tb, u, 0.), pp(tb, u, top), pp(ta, u, top)), [ma[0] * sd, 0., ma[1] * sd], [p * 0.3, 0., q * 0.3, 0.1]); } if lod == 0 { col.quad(q4([a0[0] - 0.05, a0[1], a0[2]], [b0[0] + 0.05, b0[1], b0[2]], b1, a1), ph::METAL); } } } }
            }
            continue;
        }
        let big = c_ <= 1; let wd = wl0 + wr0; let layer = match a.s { 1 => s::CONCRETE, 2 => s::PAVER, 3 => s::GRAVEL, 6 => s::TRACK, _ => s::ASPHALT }; let mut mark = 0;
        if a.lm != 0 && a.s < 2 { if big { mark = 2 } else if c_ == c::RAMP { mark = 3 } else if c_ <= 4 && wd >= 5.4 { mark = if a.ow != 0 { if a.lanes > 1 { 5 } else { 0 } } else if a.sp >= 70. { 1 } else { 4 } } else if c_ == c::UNCLASSIFIED && a.sp >= 70. && wd > 5.4 { mark = 4 } else if c_ == c::LINK { mark = 3 } } if a.rb != 0 { mark = 0 }
        r.e(clamp(jround(((wl0 + wl1) / 2.) * 10.), 0., 255.), clamp(jround(((wr0 + wr1) / 2.) * 10.), 0., 255.), if c_ <= 1 { 40. } else if c_ <= 4 { 110. } else if c_ <= 8 { 170. } else { 90. }, (hash2(chn as f64, 3., 0) * 255.).floor()).tint(255., 255., 255.);
        let br = a.br != 0 && a.ly > 0; let sh = if big || c_ == c::RAMP || c_ == c::LINK { 0.9 } else if c_ <= 5 { 0.5 } else { 0.35 }; let shd = if br { 0. } else { 0.17 }; let phys = PHYS_OF_SURF.get(a.s as usize).copied().unwrap_or(ph::ASPHALT);
        if s1 - s0 >= 0.02 {
            r.mat(layer, mark, a.lanes, 0); let mut ex = |r: &mut MB, t: f64, u: f64, dy: f64, uu: f64, s: f64| { let p = gq(t, u, yo + dy); r.v(p[0], p[1], p[2], 0., 1., 0., uu, s) }; let (a0, b0, a1, b1) = (ex(&mut r, 0., -wl0, 0., -wl0, s0), ex(&mut r, 0., wr0, 0., wr0, s0), ex(&mut r, 1., -wl1, 0., -wl1, s1), ex(&mut r, 1., wr1, 0., wr1, s1)); r.t(a0, b0, b1); r.t(a0, b1, a1);
            if lod < 2 && !br && c_ != c::PATH {
                r.mat(if a.s == 6 || a.s == 3 { layer } else { s::GRAVEL }, 10, 0, 0); let (la, lb, ra, rb) = (wl0, wl1, wr0, wr1); let e = &mut ex; let rr = &mut r; let c0 = e(rr, 0., -la - sh, -shd - yo, -la - sh, s0); let c1 = e(rr, 1., -lb - sh, -shd - yo, -lb - sh, s1); let d0 = e(rr, 0., ra + sh, -shd - yo, ra + sh, s0); let d1 = e(rr, 1., rb + sh, -shd - yo, rb + sh, s1); let i0 = e(rr, 0., -la, 0., -la, s0); let i1 = e(rr, 1., -lb, 0., -lb, s1); let j0 = e(rr, 0., ra, 0., ra, s0); let j1 = e(rr, 1., rb, 0., rb, s1);
                rr.t(c0, i0, i1); rr.t(c0, i1, c1); rr.t(j0, d0, d1); rr.t(j0, d1, j1); rr.m1(s::CONCRETE); let sk = 1.1; let k0 = e(rr, 0., -la - sh, -sk, -la - sh - sk, s0); let k1 = e(rr, 1., -lb - sh, -sk, -lb - sh - sk, s1); let l0 = e(rr, 0., ra + sh, -sk, ra + sh + sk, s0); let l1 = e(rr, 1., rb + sh, -sk, rb + sh + sk, s1); rr.t(k0, c0, c1); rr.t(k0, c1, k1); rr.t(d0, l0, l1); rr.t(d0, l1, d1);
            }
        }
        if lod == 0 { let gy = |t, u, dy: f64| gq(t, u, yo + dy); let (a0, b0, b1, a1) = (gy(0., -wl0, 0.), gy(0., wr0, 0.), gy(1., wr1, 0.), gy(1., -wl1, 0.)); col.quad(q4(a0, b0, b1, a1), phys); if !br { col.quad(q4(gy(0., -wl0 - sh, -shd), a0, a1, gy(1., -wl1 - sh, -shd)), ph::GRAVEL); col.quad(q4(b0, gy(0., wr0 + sh, -shd), gy(1., wr1 + sh, -shd), b1), ph::GRAVEL); } }
        if br { // híd: pályalemez, szegély, korlát, pillér
            let foot = (10..=12).contains(&c_); let d = if foot { 0.45 } else { 1.15 }; let ov = if foot { 0.15 } else { 0.55 }; let kb = if foot { 0.05 } else { 0.22 }; let bt = if foot { [170., 175., 180.] } else { [215., 213., 208.] }; tc(&mut b, s::CONCWALL, bt);
            let f = |b: &mut MB, p: C3, q: C3, r_: C3, s: C3, n: C3, h: f64| b.quad8(q4(p, q, r_, s), n, [s0, 0., s1, 0., s1, h, s0, h], [255., 255.]);
            for sd in [-1., 1.] {
                let (w0a, w1a) = if sd < 0. { (wl0, wl1) } else { (wr0, wr1) }; let (rx, rz) = (ma[0] * sd, ma[1] * sd); let nq = (if foot { l } else { l / 2. }).ceil().max(1.); let mut runs: Vec<(f64, f64)> = vec![];
                for k in 0..nq as i32 { let k = k as f64; let t = (k + 0.5) / nq; let p = gq(t, sd * (lerp(w0a, w1a, t) + ov * 0.5), 0.); if joins(p[0] + ox, p[2] + oz, p[1], chn) { continue; } match runs.last_mut() { Some(r) if (r.1 - k / nq).abs() < 1e-6 => r.1 = (k + 1.) / nq, _ => runs.push((k / nq, (k + 1.) / nq)) } }
                for (ta, tb) in runs {
                    let (w0, w1) = (lerp(w0a, w1a, ta), lerp(w0a, w1a, tb)); let (u0, u1) = (sd * (w0 + ov), sd * (w1 + ov)); f(&mut b, gq(ta, u0, -d), gq(tb, u1, -d), gq(tb, u1, kb), gq(ta, u0, kb), [rx, 0., rz], d + kb); f(&mut b, gq(ta, sd * w0, kb), gq(tb, sd * w1, kb), gq(tb, u1, kb), gq(ta, u0, kb), [0., 1., 0.], ov); f(&mut b, gq(ta, sd * w0, 0.), gq(tb, sd * w1, 0.), gq(tb, sd * w1, kb), gq(ta, sd * w0, kb), [-rx, 0., -rz], kb);
                    let (e0, e1) = (gq(ta, sd * (w0 + ov * 0.6), kb), gq(tb, sd * (w1 + ov * 0.6), kb)); let hh = 1.05; k_.m1(4).tint(150., 155., 160.); if lod < 2 { k_.quad(q4(e0, e1, [e1[0], e1[1] + hh, e1[2]], [e0[0], e0[1] + hh, e0[2]]), [-rx, 0., -rz], [lerp(s0, s1, ta) / 1.5, 0., lerp(s0, s1, tb) / 1.5, 1.]); } solid.wall(e0[0], e0[2], e1[0], e1[2], e0[1] - 1.5, e1[1] - 1.5, e1[1] + hh, e0[1] + hh, 2);
                }
            }
            f(&mut b, gq(0., -wl0 - ov, -d), gq(0., wr0 + ov, -d), gq(1., wr1 + ov, -d), gq(1., -wl1 - ov, -d), [0., -1., 0.], 4.);
            if !foot { let mut s = (s0 / 17.).ceil() * 17.; while s < s1 { let t = (s - s0) / l; let p = gq(t, (wr0 - wl0) / 2., -d); let gy = tr.height(p[0] + ox, p[2] + oz); let hw = (wl0 + wr0) / 2.; if p[1] - gy > 3.2 && tr.edge > 1.4 { let (dx, dz) = (mb[1], -mb[0]); for &u in if wd > 9. { &[-0.55, 0.55][..] } else { &[0.][..] } { let q = gq(t, (wr0 - wl0) / 2. + u * hw, -d); b.bx(q[0], gy - 0.6, q[2], 0.55, q[1], 0.55, dx, dz); solid.wall(q[0] - 0.55, q[2], q[0] + 0.55, q[2], gy - 1., gy - 1., q[1], q[1], 2); solid.wall(q[0], q[2] - 0.55, q[0], q[2] + 0.55, gy - 1., gy - 1., q[1], q[1], 2); } b.boxx(p[0], p[1] - 0.8, p[2], hw * 0.8, p[1], 0.7, mb[0], mb[1], 1., true, true); } s += 17.; } }
        }
    }
    // tavak
    let (wx, wz) = (&w.ext_d.wx, &w.ext_d.wz);
    for q in &tr.water { let (mx, mz) = ((q.x0 + q.x1) / 2., (q.z0 + q.z1) / 2.); if mx < ox || mx >= ox + ch || mz < oz || mz >= oz + ch { continue; } let fl: Vec<f64> = (q.a..q.b).flat_map(|i| [wx[i] as f64, wz[i] as f64]).collect(); let o = wt.n(); for p in fl.chunks(2) { wt.v(p[0] - ox, q.y, p[1] - oz, 0., 1., 0., p[0], p[1]); }
        poly_tris(&fl, |p, r_, u, neg| { if neg { wt.t(o + p, o + r_, o + u) } else { wt.t(o + p, o + u, o + r_) } if lod == 0 { let v = |i: u32| [fl[i as usize * 2] - ox, q.y - 0.5, fl[i as usize * 2 + 1] - oz]; col.tri(t3(v(p), v(r_), v(u)), ph::WATER); } }); }
    if w.bld.is_some() { super::house::buildings(w, &mut tr, cx, cz, ox, oz, lod, &mut b, &mut col, &mut solid, nn); }
    let mut inst: Vec<f32> = vec![]; let mut wire: Vec<f32> = vec![];
    if lod < 2 { let mut gy = Gy { t: &mut tr, smp: smp.as_ref(), ox, oz }; if w.ext.is_some() { fences(w, &mut gy, aux.fence.get(&key).map_or(&[][..], |v| v), lod, &mut b, &mut k_, &mut lf, &mut solid); } if w.squares.is_some() { squares(w, &mut gy, key, ch, lod, &mut r, &mut col, &mut inst); } instances(w, &mut gy, aux, key, ch, lod, &mut inst, &mut wire, &mut b, &mut k_, &mut solid); }
    for v in [&b, &k_] { for p in v.o.pos.chunks(3) { max_y = max_y.max(p[1] as f64); } }
    let mask = (lod == 0).then(|| raster_mask(w, cx, cz, ox, oz, ch, smp.as_ref()));
    let (mut col_o, mut sol_o) = (None, None);
    if lod == 0 { let nv = v0 + xv; let mut pos = g.pos[..nv * 3].to_vec(); pos.extend(&col.p); let mut idx = gi[..gcol].to_vec(); idx.extend(col.i.iter().map(|i| i + nv as u32));
        let mut mat: Vec<u8> = gi[..gcol].chunks(3).map(|t| { let v = t[0] as usize; if g.w2[v * 4 + 2] > 120 { ph::GRAVEL } else if g.w1[v * 4 + 2] > 120 { ph::FOREST } else if g.w1[v * 4 + 3] > 130 { ph::DIRT } else { ph::GRASS } }).collect(); mat.extend(&col.m); col_o = Some(ColMesh { pos, idx, mat }); if !solid.i.is_empty() { sol_o = Some(ColMesh { pos: solid.p, idx: solid.i, mat: solid.m }); } }
    g.idx = gi; Chunk { cx, cz, lod, ground: g, road: r.out(), build: b.out(), cut: k_.out(), leaf: lf.out(), water: wt.out(), wire, inst, mask, col: col_o, solid: sol_o, min_y: min_y - 8., max_y: max_y + 2. }
}
/// sokszög háromszögei; `neg`: a webes körüljárási feltétel
pub fn poly_tris(fl: &[f64], mut f: impl FnMut(u32, u32, u32, bool)) { for t in earcut(fl, &[]).chunks(3) { let (p, r, u) = (t[0], t[1], t[2]); let cr = (fl[r * 2] - fl[p * 2]) * (fl[u * 2 + 1] - fl[p * 2 + 1]) - (fl[r * 2 + 1] - fl[p * 2 + 1]) * (fl[u * 2] - fl[p * 2]); f(p as u32, r as u32, u as u32, cr < 0.); } }

/// terek bútorai, pumpapálya
fn squares(w: &WorldData, gy: &mut Gy, key: i64, ch: f64, lod: i32, r: &mut MB, col: &mut CB, out: &mut Vec<f32>) {
    let q = w.squares.as_ref().unwrap(); let (ox, oz) = (gy.ox, gy.oz);
    for h in &q.hf {
        if ((h.z - w.meta.z0) / ch).floor() as i64 * 4096 + ((h.x - w.meta.x0) / ch).floor() as i64 != key { continue; } let (c, s_) = (h.a.cos(), h.a.sin()); let st = if lod != 0 { 2 } else { 1 }; let b0 = r.n(); let (nx, nz) = ((h.nx - 1) / st + 1, (h.nz - 1) / st + 1); let (mut xx, mut yy, mut zz) = (vec![0f32; nx * nz], vec![0f32; nx * nz], vec![0f32; nx * nz]);
        for j in 0..nz { for i in 0..nx { let a = ((i * st) as f64 - (h.nx as f64 - 1.) / 2.) * h.st; let b = ((j * st) as f64 - (h.nz as f64 - 1.) / 2.) * h.st; let (x, z) = (h.x + a * c - b * s_, h.z + a * s_ + b * c); let k = j * nx + i; let v = h.h[j * st * h.nx + i * st]; xx[k] = (x - ox) as f32; zz[k] = (z - oz) as f32; yy[k] = (gy.t.height(x, z) + if v > 0. { 0.03 + v / 100. } else { -0.35 }) as f32; } }
        for j in 0..nz { for i in 0..nx { let k = j * nx + i; let q = h.st * st as f64; let y = |j: usize, i: usize| yy[j * nx + i] as f64; let dx = (y(j, (i + 1).min(nx - 1)) - y(j, i.saturating_sub(1))) / (2. * q); let dz = (y((j + 1).min(nz - 1), i) - y(j.saturating_sub(1), i)) / (2. * q); let l = hypot3(dx, 1., dz); let on = h.m[j * st * h.nx + i * st] != 0.; r.e(200., 200., 40., 3.); r.m1(if on { h.s } else { s::TRACK }); if on { r.tint(h.t[0], h.t[1], h.t[2]); } else { r.tint(170., 176., 130.); } r.v(xx[k] as f64, yy[k] as f64, zz[k] as f64, (-dx * c + dz * s_) / l, 1. / l, (-dx * s_ - dz * c) / l, i as f64 * q, j as f64 * q); } }
        for j in 0..nz - 1 { for i in 0..nx - 1 { let k = j * nx + i; let a = b0 + k as u32; let (b, d) = (a + 1, a + nx as u32); let e = d + 1; let v = |n: usize| h.h[(n / nx) * st * h.nx + (n % nx) * st]; if v(k) + v(k + 1) + v(k + nx) + v(k + nx + 1) <= 0. { continue; } r.t(a, d, b); r.t(b, d, e); if lod == 0 { let mut t = |p: usize, q: usize, r: usize| { let f = |i: usize| [xx[i] as f64, yy[i] as f64, zz[i] as f64]; col.tri(t3(f(p), f(q), f(r)), if h.m[p] != 0. { h.p as u8 } else { ph::DIRT }) }; t(k, k + nx, k + 1); t(k + 1, k + nx, k + nx + 1); } } }
    }
    for p in &q.pts { let (x, z, k, yaw, aux, sc) = (p[0], p[1], p[2] as i32, p[3], p[4], p[5]); if x < ox || z < oz || x >= ox + ch || z >= oz + ch { continue; } let tree = is_tree(k); if lod == 1 && !tree { continue; } let y = gy.y(x, z); out.extend([x, y + if tree { -0.05 } else { 0. }, z, yaw, sc, aux, k as f64].map(|v| v as f32)); if k == 18 { out.extend([x, y + 0.42, z, yaw, 0.95, hash2(x * 7., z * 7., 0), 19.].map(|v| v as f32)); } }
}
pub fn is_tree(k: i32) -> bool { matches!(k, 2 | 3 | 4 | 20 | 36 | 37 | 42) }
/// 1 m-es foglaltsági rács: 1 = út/járda/vasút, 2 = épület, 3 = út környéke
fn raster_mask(w: &WorldData, cx: i32, cz: i32, ox: f64, oz: f64, ch: f64, smp: Option<&SurfSampler>) -> Vec<u8> {
    let cn = ch as usize; let mut m = vec![0u8; cn * cn]; let nn = &w.net;
    let cap = |m: &mut Vec<u8>, x0: f64, z0: f64, x1: f64, z1: f64, r: f64, v: u8| { let (dx, dz) = (x1 - x0, z1 - z0); let l2 = dx * dx + dz * dz + 1e-9; let lo = |a: f64, b: f64| (a.min(b) - r).floor().max(0.) as i64; let hi = |a: f64, b: f64| (a.max(b) + r).floor().min(ch - 1.) as i64; for j in lo(z0, z1)..=hi(z0, z1) { for i in lo(x0, x1)..=hi(x0, x1) { let (px, pz) = (i as f64 + 0.5 - x0, j as f64 + 0.5 - z0); let t = clamp((px * dx + pz * dz) / l2, 0., 1.); let (ex, ez) = (px - dx * t, pz - dz * t); if ex * ex + ez * ez < r * r { m[j as usize * cn + i as usize] = v; } } } };
    for i in nn.query(ox - 24., oz - 24., ox + ch + 24., oz + ch + 24.) { let a = nn.at_of(i); if a.tu != 0 || !is_drive(a.c) { continue; } cap(&mut m, nn.px(i) - ox, nn.pz(i) - oz, nn.px(i + 1) - ox, nn.pz(i + 1) - oz, nn.l(i).max(nn.r(i)) + if a.c <= 2 { 9. } else { 5. }, 3); }
    for i in nn.query(ox - 16., oz - 16., ox + ch + 16., oz + ch + 16.) { let a = nn.at_of(i); if a.tu != 0 || a.br != 0 && a.ly > 0 || a.c == c::SHORE { continue; } let rail = a.c == c::RAIL || a.c == c::LIGHT_RAIL; let off = (nn.r(i) - nn.l(i)) / 2.; let hw = if rail { 2.7 } else if a.c == c::STREAM { 1.4 } else { (nn.l(i) + nn.r(i)) / 2. + 0.3 }; let (dx, dz) = (nn.px(i + 1) - nn.px(i), nn.pz(i + 1) - nn.pz(i)); let l = or(hypot(dx, dz), 1.); let (rx, rz) = ((-dz / l) * off, (dx / l) * off); cap(&mut m, nn.px(i) + rx - ox, nn.pz(i) + rz - oz, nn.px(i + 1) + rx - ox, nn.pz(i + 1) + rz - oz, hw, 1); }
    if let Some(s) = smp { s.mask(&mut m, cn); }
    if let Some(sq) = &w.squares { for h in &sq.hf { let (c, s) = (h.a.cos(), h.a.sin()); let (a, b) = ((h.nx as f64 * h.st) / 2., (h.nz as f64 * h.st) / 2.); if (h.x - ox - ch / 2.).abs() > ch || (h.z - oz - ch / 2.).abs() > ch { continue; } for j in 0..cn { for i in 0..cn { let (dx, dz) = (ox + i as f64 + 0.5 - h.x, oz + j as f64 + 0.5 - h.z); if (dx * c + dz * s).abs() < a && (-dx * s + dz * c).abs() < b { m[j * cn + i] = 1; } } } } }
    if let (Some(bl), true) = (&w.bld, cx >= 0 && cz >= 0 && cx < w.meta.ncx && cz < w.meta.ncz) { let (chn, ps, pts) = (bl.u32("chunk"), bl.u32("ps"), bl.i16("pts")); let q = 1. / super::wd::num(&bl.meta["q"]); let c = (cz * w.meta.ncx + cx) as usize; let h = ch / 2.;
        for i in chn[c] as usize..chn[c + 1] as usize { let (mut x0, mut x1, mut z0, mut z1) = (1e9f64, -1e9f64, 1e9f64, -1e9f64); let p: Vec<(f64, f64)> = (ps[i] as usize..ps[i + 1] as usize).map(|k| (pts[k * 2] as f64 * q + h, pts[k * 2 + 1] as f64 * q + h)).collect(); for &(x, z) in &p { x0 = x0.min(x); x1 = x1.max(x); z0 = z0.min(z); z1 = z1.max(z); }
            for j in z0.floor().max(0.) as i64..=z1.floor().min(ch - 1.) as i64 { for ii in x0.floor().max(0.) as i64..=x1.floor().min(ch - 1.) as i64 { let (x, z) = (ii as f64 + 0.5, j as f64 + 0.5); let mut ins = false; let mut g = p.len() - 1; for k in 0..p.len() { let (a, b) = (p[k], p[g]); if (a.1 > z) != (b.1 > z) && x < ((b.0 - a.0) * (z - a.1)) / (b.1 - a.1) + a.0 { ins = !ins } g = k; } if ins { m[j as usize * cn + ii as usize] = 2; } } } } }
    m
}
// ==================================================================== kerítések, korlátok
fn fences(w: &WorldData, gy: &mut Gy, list: &[usize], lod: i32, b: &mut MB, k_: &mut MB, lf: &mut MB, solid: &mut CB) {
    let e = w.ext.as_ref().unwrap(); let d = &w.ext_d; let (ft, fr, fs) = (e.u8("ft"), e.u8("fr"), e.u32("fs")); let (ox, oz) = (gy.ox, gy.oz); const NB: [C3; 5] = [[150., 168., 128.], [168., 150., 112.], [190., 160., 110.], [140., 160., 120.], [176., 172., 156.]];
    for &f in list {
        let ty = ft[f]; let rv = fr[f] as f64 / 255.; let h = FENCE_H[ty as usize] * if ty == 6 || ty == 7 { 1. } else { 0.88 + 0.3 * rv }; if lod == 1 && matches!(ty, 2 | 8 | 10) { continue; } let post = if ty == 7 || ty == 6 { 4. } else { 2.5 }; let mut acc = 0.; let i0 = fs[f] as usize; let _ = i0;
        for i in i0..(fs[f + 1] as usize).saturating_sub(1) {
            let (xa, za, xb, zb) = (d.fx[i] as f64, d.fz[i] as f64, d.fx[i + 1] as f64, d.fz[i + 1] as f64); let l = hypot(xb - xa, zb - za); if l < 0.15 { continue; } let (dx, dz) = ((xb - xa) / l, (zb - za) / l); let (nx, nz) = (-dz, dx); let cnt = jround(l / if lod != 0 { post * 2. } else { post }).max(1.); let mut yp = gy.y(xa, za);
            for k in 0..cnt as i32 {
                let kf = k as f64; let (s0, s1) = ((kf / cnt) * l, ((kf + 1.) / cnt) * l); let (x0, z0, x1, z1) = (xa + dx * s0 - ox, za + dz * s0 - oz, xa + dx * s1 - ox, za + dz * s1 - oz); let y0 = yp; let y1 = gy.y(xa + dx * s1, za + dz * s1); let (u0, u1) = (acc + s0, acc + s1); yp = y1;
                let slab = |m: &mut MB, o: f64, lo: f64, hi: f64, us: f64, vs: f64, both: bool| { for &sd in if both { &[1., -1.][..] } else { &[1.][..] } { m.quad_ao([x0 + nx * o * sd, y0 + lo, z0 + nz * o * sd, x1 + nx * o * sd, y1 + lo, z1 + nz * o * sd, x1 + nx * o * sd, y1 + hi, z1 + nz * o * sd, x0 + nx * o * sd, y0 + hi, z0 + nz * o * sd], [nx * sd, 0., nz * sd], [u0 * us, lo * vs, u1 * us, hi * vs], [190., 255.]); } };
                let cap = |m: &mut MB, o: f64, hi: f64| m.quad([x0 + nx * o, y0 + hi, z0 + nz * o, x1 + nx * o, y1 + hi, z1 + nz * o, x1 - nx * o, y1 + hi, z1 - nz * o, x0 - nx * o, y0 + hi, z0 - nz * o], [0., 1., 0.], [u0, 0., u1, o * 2.]);
                let pst = |b: &mut MB, sz: f64, h: f64, l: i32, c: C3| if lod == 0 || ty == 7 { tc(b, l, c); b.bx(x0, y0.min(y1) - 0.3, z0, sz, y0 + h, sz, dx, dz); };
                match ty {
                    0 => { let wc = if rv < 0.4 { [205., 200., 190.] } else if rv < 0.7 { [225., 205., 165.] } else { [170., 160., 150.] }; let l = if rv < 0.45 { s::PLASTER2 } else if rv < 0.75 { s::STONE } else { s::CONCWALL }; tc(b, l, wc); slab(b, 0.12, -0.5, 0.5, 1., 1., true); cap(b, 0.12, 0.5); tc(k_, 0, if rv < 0.5 { [60., 62., 66.] } else { [96., 58., 46.] }); slab(k_, 0., 0.5, h, 1., 1. / (h - 0.5), false); pst(b, 0.17, h + 0.08, l, wc); }
                    1 => { let c = if rv < 0.35 { [150., 110., 80.] } else if rv < 0.7 { [120., 90., 70.] } else { [190., 150., 110.] }; if rv < 0.55 { tc(b, s::WOOD, c); slab(b, 0.025, 0.05, h, 1., 1., true); } else { tc(k_, 2, c); slab(k_, 0., 0.08, h, 1., 1. / h, false); } pst(b, 0.06, h + 0.05, s::WOOD, [120., 100., 84.]); }
                    2 | 10 => { tc(k_, 1, [140., 150., 146.]); slab(k_, 0., 0., h, 1., 1. / h * 1.4, false); pst(b, 0.05, h + 0.1, s::CONCWALL, [180., 178., 170.]); }
                    3 => { tc(b, s::PLASTER2, WALLC[(rv * 15.9).floor() as usize]); slab(b, 0.13, -0.5, h, 1., 1., true); tc(b, s::ROOFBROWN, [230., 220., 215.]); cap(b, 0.2, h + 0.05); }
                    4 => { lf.m1(3).tint(255., 255., 255.); let h2 = h * (0.94 + 0.12 * hash2(f as f64, kf, 0)); for sd in [1., -1.] { let (a, c) = (0.36 * sd, 0.3 * sd); lf.quad_ao([x0 + nx * a, y0 - 0.1, z0 + nz * a, x1 + nx * a, y1 - 0.1, z1 + nz * a, x1 + nx * c, y1 + h2 * 0.86, z1 + nz * c, x0 + nx * c, y0 + h2 * 0.86, z0 + nz * c], [nx * sd, 0.15, nz * sd], [u0, 0., u1, h * 0.8], [120., 230.]); } for sd in [1., -1.] { let c = 0.3 * sd; lf.quad([x0 + nx * c, y0 + h2 * 0.86, z0 + nz * c, x1 + nx * c, y1 + h2 * 0.86, z1 + nz * c, x1, y1 + h2, z1, x0, y0 + h2, z0], [nx * 0.4 * sd, 0.9, nz * 0.4 * sd], [u0, 0., u1, 0.35]); } }
                    5 => { tc(b, s::METAL, if rv < 0.4 { [46., 84., 58.] } else if rv < 0.7 { [110., 60., 46.] } else { [150., 156., 160.] }); slab(b, 0.02, 0.05, h, 1.6, 1., true); pst(b, 0.05, h, s::METAL, [90., 92., 94.]); }
                    6 => { b.mat(s::PLASTER, 2, 0, 0).tint(176., 182., 188.); let pr: &[(f64, f64)] = if lod != 0 { &[(0.06, 0.44), (0.06, 0.76)] } else { &[(0.02, 0.44), (0.085, 0.5), (0.085, 0.55), (0.03, 0.6), (0.085, 0.65), (0.085, 0.7), (0.02, 0.76)] }; for g in pr.windows(2) { let ((o0, h0), (o1, h1)) = (g[0], g[1]); let sn = clamp((o0 - o1) * 6., -0.8, 0.8); for sd in [1., -1.] { b.quad([x0 + nx * o0 * sd, y0 + h0, z0 + nz * o0 * sd, x1 + nx * o0 * sd, y1 + h0, z1 + nz * o0 * sd, x1 + nx * o1 * sd, y1 + h1, z1 + nz * o1 * sd, x0 + nx * o1 * sd, y0 + h1, z0 + nz * o1 * sd], [nx * sd * 0.8, sn, nz * sd * 0.8], [u0, h0, u1, h1]); } } b.mat(s::PLASTER, 2, 0, 0).tint(150., 154., 158.); if lod == 0 { b.bx(x0, y0.min(y1) - 0.3, z0, 0.03, y0 + 0.74, 0.05, dx, dz); } }
                    7 => { let (c, c2) = (NB[(hash2(f as f64, kf + i as f64 * 9., 0) * 5.).floor() as usize], NB[(hash2(f as f64, kf + 77. + i as f64 * 9., 0) * 5.).floor() as usize]); b.m1(s::CONCWALL).tint(190., 188., 182.); slab(b, 0.1, -0.5, 0.5, 1., 1., true); for q in 0..3 { tc(b, s::METAL, if q == 1 { c2 } else { c }); slab(b, 0.09, 0.5 + q as f64 * 0.9, 1.4 + q as f64 * 0.9, 1.4, 1., true); } b.m1(s::METAL).tint(52., 50., 52.); slab(b, 0.16, 3.2, h, 3., 1., true); cap(b, 0.16, h); b.m1(s::CONCWALL).tint(205., 205., 202.); b.bx(x0, y0 - 0.5, z0, 0.13, y0 + 3.25, 0.16, dx, dz); }
                    8 => { tc(k_, 4, [170., 172., 176.]); slab(k_, 0., 0., h, 1. / 1.5, 1. / h, false); }
                    9 => { tc(b, s::STONE, [225., 220., 212.]); slab(b, 0.2, -0.6, h, 1., 1., true); cap(b, 0.2, h); }
                    _ => {}
                }
                if lod == 0 { solid.wall(x0, z0, x1, z1, y0 - 0.5, y1 - 0.5, y1 + h, y0 + h, if ty == 6 { 3 } else if ty == 4 || ty == 2 { 4 } else { 1 }); }
            }
            acc += l;
        }
    }
}
/// ütközési sugár példánytípusonként (0: nincs)
pub fn inst_r(k: i32) -> f64 { match k { 0 => 0.17, 1 => 0.1, 2 | 3 => 0.24, 6 => 0.17, 7..=9 => 0.05, 10 => 0.06, 11 => 0.05, 12 => 0.09, 13 => 0.05, 15 => 0.4, 16 => 0.2, 17 => 0.12, 18 => 0.5, 20 | 23 => 0.16, 27 => 0.7, 28 => 1.2, 31 => 0.5, 32 => 1.4, 33 => 0.8, 34 => 0.4, 36 => 0.24, 37 => 0.17, 42 => 0.32, 44 => 0.12, 46 => 1.2, 48 => 1.6, _ => 0. } }
fn instances(w: &WorldData, gy: &mut Gy, a: &Aux, key: i64, ch: f64, lod: i32, out: &mut Vec<f32>, wire: &mut Vec<f32>, b: &mut MB, k_: &mut MB, solid: &mut CB) {
    let (ox, oz) = (gy.ox, gy.oz); let mut push = |v: [f64; 7]| out.extend(v.map(|x| x as f32));
    if let Some(e) = &w.ext { let d = &w.ext_d; let (pk, py, pa) = (e.u8("pk"), e.i16("py"), e.u16("pa"));
        for &p in a.point.get(&key).map_or(&[][..], |v| v) { let k = pk[p] as i32; let (x, z) = (d.px[p] as f64, d.pz[p] as f64); let y = gy.y(x, z); let yaw = py[p] as f64 / 10000.; let aux = pa[p]; if k == 21 { gate(b, k_, solid, x - ox, y, z - oz, yaw, (aux >> 8) as i32, (aux & 255) as f64 / 255., lod); continue; }
            let tree = is_tree(k); if lod == 1 && !tree && !matches!(k, 0 | 5 | 6 | 23) { continue; } push([x, y - if tree { 0.08 } else { 0. }, z, yaw, if tree { aux as f64 / 160. } else { 1. }, if tree { hash2(x * 10., z * 10., 0) } else { aux as f64 }, k as f64]); if k == 18 { push([x, y + 0.4, z, yaw, 0.95, hash2(x * 7., z * 7., 0), 19.]); } }
        let (wa, wb) = (e.u32("wa"), e.u32("wb"));
        for &q in a.wire.get(&key).map_or(&[][..], |v| v) { let (ia, ib) = (wa[q] as usize, wb[q] as usize); let tw = pk[ia] == 5; let (x0, z0, x1, z1) = (d.px[ia] as f64, d.pz[ia] as f64, d.px[ib] as f64, d.pz[ib] as f64); if lod == 1 && !tw { continue; } let y0 = gy.y(x0, z0); let l = hypot(x1 - x0, z1 - z0); let (nx, nz) = (-(z1 - z0) / l, (x1 - x0) / l);
            let yb = if (x1 - ox - ch / 2.).abs() > ch / 2. + 8. || (z1 - oz - ch / 2.).abs() > ch / 2. + 8. { ground_approx(w, x1, z1) } else { gy.t.height(clamp(x1, ox - 8., ox + ch + 8.), clamp(z1, oz - 8., oz + ch + 8.)) };
            let lines: [(f64, f64); 5] = if tw { [(-6.2, 24.), (6.2, 24.), (-4.2, 30.), (4.2, 30.), (0., 34.)] } else { let h = 8.6 - 0.35; [(-0.62, h), (-0.2, h), (0.2, h), (0.62, h), (0., 7.)] }; let sag = if tw { l * 0.028 } else { 0.35 + l * 0.006 }; let m = if tw { 10 } else { 6 };
            for (o, h) in lines { for s in 0..m { for t in [s as f64 / m as f64, (s + 1) as f64 / m as f64] { wire.extend([x0 + (x1 - x0) * t + nx * o - ox, lerp(y0, yb, t) + h - 4. * sag * t * (1. - t), z0 + (z1 - z0) * t + nz * o - oz].map(|v| v as f32)); } } } } }
    // erdők, bozótok, gyümölcsösök
    let st = if lod == 0 { 5.2 } else { 10.4 }; let c = |v: f64| (v / st).ceil() as i64;
    for j in c(oz)..c(oz + ch) { for i in c(ox)..c(ox + ch) {
        let (bi, bj) = if lod == 0 { (i, j) } else { (i * 2, j * 2) }; let (bf, bg) = (bi as f64, bj as f64); let h1 = hash2(bf, bg, 21); let (x, z) = (bf * 5.2 + (h1 - 0.5) * 4.4, bg * 5.2 + (hash2(bf, bg, 22) - 0.5) * 4.4); if x < ox || x >= ox + ch || z < oz || z >= oz + ch { continue; }
        let lu = (w.landuse)(x, z); let g = hash2(bf, bg, 23); let (mut kind, mut sc) = (-1, 1.);
        match lu { 2 => if g < 0.8 { let pine = vnoise(x * 0.004, z * 0.004, 31) > 0.62; kind = if pine { 3 } else if g < 0.62 { 2 } else if g < 0.7 { 37 } else { 4 }; sc = if kind == 4 { 1.1 } else { 0.85 + 0.6 * h1 }; }, 9 => if g < 0.4 { kind = if g < 0.3 { 4 } else { 2 }; sc = 0.5 + 0.5 * h1; }, 7 => if bi & 1 == 0 && g < 0.9 { kind = 2; sc = 0.42; }, 10 => if g < 0.09 { kind = if g < 0.06 { 2 } else { 42 }; sc = 1. + 0.4 * h1; }, 1 => if g < 0.012 { kind = if g < 0.006 { 2 } else { 4 }; sc = 0.8 + 0.5 * h1; }, 11 => if g < 0.06 { kind = 3; sc = 0.7; }, _ => {} }
        if kind < 0 { continue; } let y = gy.t.height(x, z); if gy.t.edrive < if kind == 4 { 1.6 } else { 2.6 } || gy.t.edge < 1.2 { continue; } push([x, y - 0.1, z, h1 * 6.283, sc * if lod == 1 && lu == 2 { 1.25 } else { 1. }, g, kind as f64]);
    } }
}
/// terepmagasság a chunkon kívül eső ponthoz
pub fn ground_approx(w: &WorldData, x: f64, z: f64) -> f64 { Terrain::new(w, x - 1., z - 1., x + 1., z + 1.).height(x, z) }
fn gate(b: &mut MB, k_: &mut MB, solid: &mut CB, x: f64, y: f64, z: f64, yaw: f64, ty: i32, rv: f64, lod: i32) {
    let (ux, uz) = (yaw.sin(), yaw.cos()); let hw = 1.7; let h = 1.35 + 0.25 * rv; let wall = ty == 5 || ty == 3; let c = if ty == 1 { [150., 112., 82.] } else if rv < 0.3 { [52., 88., 62.] } else if rv < 0.6 { [64., 60., 60.] } else if rv < 0.8 { [120., 72., 52.] } else { [170., 172., 174.] };
    if wall || rv > 0.72 { tc(b, if ty == 1 { s::WOOD } else { s::METAL }, c); b.boxx(x, y + 0.08, z, hw, y + h, 0.025, ux, uz, 1.5, true, true); } else { tc(k_, if ty == 1 { 2 } else { 0 }, c); k_.quad([x - ux * hw, y + 0.1, z - uz * hw, x + ux * hw, y + 0.1, z + uz * hw, x + ux * hw, y + h, z + uz * hw, x - ux * hw, y + h, z - uz * hw], [-uz, 0., ux], [0., 0., 3.4, 1.]); if lod == 0 { tc(b, s::METAL, c); for q in [0.1, h - 0.05] { b.boxx(x, y + q, z, hw, y + q + 0.06, 0.03, ux, uz, 1., true, true); } } }
    if lod == 0 { for sd in [-1., 1.] { b.m1(if ty == 1 || ty == 2 { s::CONCWALL } else { s::PLASTER2 }).tint(205., 198., 186.); b.bx(x + ux * (hw + 0.17) * sd, y - 0.4, z + uz * (hw + 0.17) * sd, 0.17, y + h + 0.14, 0.17, ux, uz); solid.wall(x + ux * (hw + 0.34) * sd, z + uz * (hw + 0.34) * sd, x + ux * hw * sd, z + uz * hw * sd, y - 0.5, y - 0.5, y + h, y + h, 1); } solid.wall(x - ux * hw, z - uz * hw, x + ux * hw, z + uz * hw, y - 0.5, y - 0.5, y + h, y + h, 1); }
}
/// 4×4 chunk egyetlen távoli csempévé fűzve
pub fn build_tile(w: &WorldData, aux: &Aux, tx: i32, tz: i32) -> Chunk {
    let ch = w.meta.chunk as f32; let mut o = Chunk { cx: tx, cz: tz, lod: 2, min_y: 1e9, max_y: -1e9, ..Default::default() };
    fn ap(d: &mut Option<Mesh>, s: Option<Mesh>, dx: f32, dz: f32) { let Some(mut s) = s else { return }; for p in s.pos.chunks_mut(3) { p[0] += dx; p[2] += dz; } let d = d.get_or_insert_with(Mesh::default); let b = (d.pos.len() / 3) as u32; d.pos.extend(s.pos); d.nor.extend(s.nor); d.uv.extend(s.uv); d.info.extend(s.info); d.ext.extend(s.ext); d.col.extend(s.col); d.idx.extend(s.idx.iter().map(|i| i + b)); }
    for j in 0..4 { for i in 0..4 { let (cx, cz) = (tx * 4 + i, tz * 4 + j); if cx < 0 || cz < 0 || cx >= w.meta.ncx || cz >= w.meta.ncz { continue; } let r = build_chunk(w, aux, cx, cz, 2); let (dx, dz) = (i as f32 * ch, j as f32 * ch); o.min_y = o.min_y.min(r.min_y); o.max_y = o.max_y.max(r.max_y);
        let mut g = r.ground; for p in g.pos.chunks_mut(3) { p[0] += dx; p[2] += dz; } let b = (o.ground.pos.len() / 3) as u32; o.ground.pos.extend(g.pos); o.ground.nor.extend(g.nor); o.ground.w1.extend(g.w1); o.ground.w2.extend(g.w2); o.ground.tint.extend(g.tint); o.ground.idx.extend(g.idx.iter().map(|i| i + b)); ap(&mut o.road, r.road, dx, dz); ap(&mut o.build, r.build, dx, dz); ap(&mut o.water, r.water, dx, dz); } }
    o
}
