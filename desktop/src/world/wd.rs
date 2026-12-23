//! A sütött világ: úthálózat, domborzat, területhasználat (src/world/worldData.ts)
use super::{bundle::{Bundle, data_dir, undelta}, noise::{clamp, hypot}, surface::SurfStore, types::{Meta, Place}};
use std::{collections::HashSet, path::Path};
#[derive(Clone, Debug, Default)] pub struct RoadAttr { pub c: i32, pub lanes: i32, pub ow: i32, pub sp: f64, pub s: i32, pub br: i32, pub tu: i32, pub ly: i32, pub lit: i32, pub name: String, pub rf: String, pub rb: i32, pub lm: i32, pub steps: i32 }
#[derive(Clone, Debug, Default)] pub struct Gantry { pub x: f64, pub z: f64, pub h: f64, pub y: f64, pub wl: f64, pub wr: f64, pub k: i32, pub d: Vec<String>, pub r: Vec<String>, pub j: String, pub own: String }
#[derive(Default)] pub struct RoadNet {
    pub n: usize, pub nc: usize, pub cs: Vec<u32>, pub x: Vec<f32>, pub z: Vec<f32>, pub h: Vec<f32>, pub wl: Vec<f32>, pub wr: Vec<f32>, pub sa: Vec<u16>, pub s: Vec<f32>, pub chain: Vec<u32>, pub attr: Vec<RoadAttr>,
    pub gx0: f64, pub gz0: f64, pub gnx: usize, pub gnz: usize, pub gstart: Vec<u32>, pub gitem: Vec<u32>,
}
const G: f64 = 64.;
#[derive(Clone, Copy, Debug)] pub struct Near { pub i: usize, pub t: f64, pub d: f64, pub side: i32, pub h: f64 }
#[derive(Clone, Copy, Debug, Default)] pub struct NetPt { pub x: f64, pub z: f64, pub h: f64, pub ux: f64, pub uz: f64, pub i: usize, pub t: f64 }
impl RoadNet {
    #[inline] pub fn px(&self, i: usize) -> f64 { self.x[i] as f64 }
    #[inline] pub fn pz(&self, i: usize) -> f64 { self.z[i] as f64 }
    #[inline] pub fn ph(&self, i: usize) -> f64 { self.h[i] as f64 }
    #[inline] pub fn l(&self, i: usize) -> f64 { self.wl[i] as f64 }
    #[inline] pub fn r(&self, i: usize) -> f64 { self.wr[i] as f64 }
    #[inline] pub fn at_of(&self, i: usize) -> &RoadAttr { &self.attr[self.sa[i] as usize] }
    fn cells(&self, i: usize) -> impl Iterator<Item = usize> + use<> {
        let f = |a: f64, b: f64, o: f64| (((a.min(b) - o) / G).floor() as usize, ((a.max(b) - o) / G).floor() as usize);
        let (a, b) = f(self.px(i), self.px(i + 1), self.gx0); let (d, e) = f(self.pz(i), self.pz(i + 1), self.gz0); let w = self.gnx;
        (d..=e).flat_map(move |gz| (a..=b).map(move |gx| gz * w + gx))
    }
    pub fn finish(&mut self) {
        self.n = self.x.len(); self.nc = self.cs.len() - 1; self.s = vec![0.; self.n]; self.chain = vec![0; self.n];
        let (mut x0, mut x1, mut z0, mut z1) = (1e9f64, -1e9f64, 1e9f64, -1e9f64);
        for c in 0..self.nc { let mut acc = 0.; let a = self.cs[c] as usize; for i in a..self.cs[c + 1] as usize { if i > a { acc += hypot(self.px(i) - self.px(i - 1), self.pz(i) - self.pz(i - 1)); } self.s[i] = acc as f32; self.chain[i] = c as u32; x0 = x0.min(self.px(i)); x1 = x1.max(self.px(i)); z0 = z0.min(self.pz(i)); z1 = z1.max(self.pz(i)); } }
        self.gx0 = x0 - 1.; self.gz0 = z0 - 1.; self.gnx = ((x1 - x0 + 2.) / G).floor() as usize + 1; self.gnz = ((z1 - z0 + 2.) / G).floor() as usize + 1;
        let mut cnt = vec![0u32; self.gnx * self.gnz + 1]; let segs = || (0..self.nc).flat_map(|c| self.cs[c] as usize..(self.cs[c + 1] as usize).saturating_sub(1));
        for i in segs() { for k in self.cells(i) { cnt[k + 1] += 1; } } for i in 1..cnt.len() { cnt[i] += cnt[i - 1]; }
        let mut item = vec![0u32; *cnt.last().unwrap() as usize]; let mut p = cnt.clone(); for i in segs() { for k in self.cells(i) { item[p[k] as usize] = i as u32; p[k] += 1; } }
        self.gstart = cnt; self.gitem = item;
    }
    /// szakaszok (kezdő csúcs) egy téglalapban, ismétlés nélkül
    pub fn query(&self, x0: f64, z0: f64, x1: f64, z1: f64) -> Vec<usize> {
        let f = |v: f64, o: f64, n: usize| clamp(((v - o) / G).floor(), 0., n as f64 - 1.) as usize; let (a, b, c, d) = (f(x0, self.gx0, self.gnx), f(x1, self.gx0, self.gnx), f(z0, self.gz0, self.gnz), f(z1, self.gz0, self.gnz));
        let mut seen = HashSet::new(); let mut out = vec![];
        for gz in c..=d { for gx in a..=b { let k = gz * self.gnx + gx; for q in self.gstart[k]..self.gstart[k + 1] { let i = self.gitem[q as usize] as usize; if !seen.insert(i) { continue; }
            if self.px(i).max(self.px(i + 1)) < x0 || self.px(i).min(self.px(i + 1)) > x1 || self.pz(i).max(self.pz(i + 1)) < z0 || self.pz(i).min(self.pz(i + 1)) > z1 { continue; } out.push(i); } } }
        out
    }
    pub fn nearest(&self, x: f64, z: f64, r: f64, ok: Option<&dyn Fn(i32, &RoadAttr) -> bool>, y: Option<f64>) -> Option<Near> {
        let mut best: Option<(f64, Near)> = None;
        for i in self.query(x - r, z - r, x + r, z + r) {
            let a = self.at_of(i); if let Some(f) = ok { if !f(a.c, a) { continue; } }
            let (dx, dz) = (self.px(i + 1) - self.px(i), self.pz(i + 1) - self.pz(i)); let l2 = dx * dx + dz * dz + 1e-9;
            let t = clamp(((x - self.px(i)) * dx + (z - self.pz(i)) * dz) / l2, 0., 1.); let d = hypot(self.px(i) + dx * t - x, self.pz(i) + dz * t - z); if d > r { continue; }
            let h = self.ph(i) + (self.ph(i + 1) - self.ph(i)) * t; let cost = d + y.map_or(0., |y| ((h - y).abs() - 1.5).max(0.) * 4.);
            if best.is_none_or(|b| cost < b.0) { best = Some((cost, Near { i, t, d, h, side: if dx * (z - self.pz(i)) - dz * (x - self.px(i)) > 0. { 1 } else { -1 } })); }
        }
        best.map(|b| b.1)
    }
    /// pont a láncon ívhossznál
    pub fn at(&self, c: usize, s: f64) -> NetPt {
        let mut a = self.cs[c] as usize; let mut b = (self.cs[c + 1] as usize).saturating_sub(2).max(a); let end = b;
        while a < b { let m = (a + b + 1) >> 1; if self.s[m] as f64 <= s { a = m } else { b = m - 1 } } if a > end { a = end }
        let l = super::noise::or((self.s[a + 1] - self.s[a]) as f64, 1e-6); let t = clamp((s - self.s[a] as f64) / l, 0., 1.); let (dx, dz) = (self.px(a + 1) - self.px(a), self.pz(a + 1) - self.pz(a)); let q = super::noise::or(hypot(dx, dz), 1.);
        NetPt { x: self.px(a) + dx * t, z: self.pz(a) + dz * t, h: self.ph(a) + (self.ph(a + 1) - self.ph(a)) * t, ux: dx / q, uz: dz / q, i: a, t }
    }
    pub fn len(&self, c: usize) -> f64 { self.s[self.cs[c + 1] as usize - 1] as f64 }
}
#[derive(Clone, Debug, Default)] pub struct Hf { pub x: f64, pub z: f64, pub a: f64, pub nx: usize, pub nz: usize, pub st: f64, pub h: Vec<f64>, pub m: Vec<f64>, pub s: i32, pub p: i32, pub t: Vec<f64> }
#[derive(Clone, Debug, Default)] pub struct Pad { pub c: i32, pub o: Vec<f64>, pub h: Vec<Vec<f64>>, pub s: i32, pub p: i32, pub t: Vec<f64>, pub k: i32, pub l: f64, pub b: Vec<f64> }
#[derive(Clone, Debug, Default)] pub struct Squares { pub pads: Vec<Pad>, pub pts: Vec<Vec<f64>>, pub hf: Vec<Hf> }
/// az extras.bin méterre váltott vonalai
#[derive(Default)] pub struct ExtD { pub sx: Vec<f32>, pub sz: Vec<f32>, pub sh: Vec<f32>, pub fx: Vec<f32>, pub fz: Vec<f32>, pub px: Vec<f32>, pub pz: Vec<f32>, pub wx: Vec<f32>, pub wz: Vec<f32> }
pub type F2 = Box<dyn Fn(f64, f64) -> f64 + Send + Sync>;
pub struct WorldData {
    pub pecel: bool, pub meta: Meta, pub net: RoadNet, pub dem: F2, pub landuse: Box<dyn Fn(f64, f64) -> i32 + Send + Sync>,
    pub roads: Option<Bundle>, pub bld: Option<Bundle>, pub ext: Option<Bundle>, pub ext_d: ExtD, pub gantry: Vec<Gantry>, pub squares: Option<Squares>, pub surf: Option<SurfStore>,
    /// véletlen pálya: középvonal és tájtípus
    pub path: Vec<super::graph::PathPt>, pub biome: usize, pub seed: f64,
}
pub fn catmull(p0: f64, p1: f64, p2: f64, p3: f64, t: f64) -> f64 { p1 + 0.5 * t * (p2 - p0 + t * (2. * p0 - 5. * p1 + 4. * p2 - p3 + t * (3. * (p1 - p2) + p3 - p0))) }
use serde_json::Value as J;
pub fn num(v: &J) -> f64 { v.as_f64().unwrap_or(if v.as_bool() == Some(true) { 1. } else { 0. }) }
pub fn nums(v: &J) -> Vec<f64> { v.as_array().map(|a| a.iter().map(num).collect()).unwrap_or_default() }
fn txt(v: &J) -> String { v.as_str().unwrap_or("").to_string() }
fn txts(v: &J) -> Vec<String> { v.as_array().map(|a| a.iter().map(txt).collect()).unwrap_or_default() }
pub fn read_json(p: &Path) -> Result<J, String> { serde_json::from_slice(&std::fs::read(p).map_err(|e| format!("{}: {e}", p.display()))?).map_err(|e| format!("{}: {e}", p.display())) }
pub fn load_pecel() -> Result<WorldData, String> {
    let d = data_dir().join("world"); let ld = |n: &str| Bundle::load(d.join(n));
    let ((roads, dem), ((bld, ext), lu)) = rayon::join(|| rayon::join(|| ld("roads.bin"), || ld("dem.bin")), || rayon::join(|| rayon::join(|| ld("buildings.bin"), || ld("extras.bin")), || ld("landuse.bin")));
    let (roads, dem, bld, ext, lu) = (roads?, dem?, bld?, ext?, lu?); let mj = read_json(&d.join("meta.json"))?;
    let meta = Meta { x0: num(&mj["x0"]), z0: num(&mj["z0"]), chunk: num(&mj["chunk"]), ncx: num(&mj["ncx"]) as i32, ncz: num(&mj["ncz"]) as i32, places: mj["places"].as_array().map(|a| a.iter().map(|p| Place { n: txt(&p["n"]), k: txt(&p["k"]), x: num(&p["x"]), z: num(&p["z"]) }).collect()).unwrap_or_default() };
    let mut net = RoadNet { cs: roads.u32("cs").to_vec(), x: undelta(roads.i32("x")), z: undelta(roads.i32("z")), h: undelta(roads.i32("h")), sa: roads.u16("sa").to_vec(), ..Default::default() };
    let w = |k: &str| roads.a[k].to_f64().iter().map(|v| (v / 10.) as f32).collect::<Vec<f32>>(); net.wl = w("wl"); net.wr = w("wr");
    let keys = txts(&roads.meta["attr_keys"]); let ki = |k: &str| keys.iter().position(|x| x == k);
    net.attr = roads.meta["attr"].as_array().unwrap().iter().map(|r| { let n = |k: &str| ki(k).map_or(0., |i| num(&r[i])); let i = |k: &str| n(k) as i32; let s = |k: &str| ki(k).map_or(String::new(), |i| txt(&r[i])); RoadAttr { c: i("c"), lanes: i("lanes"), ow: i("ow"), sp: n("sp"), s: i("s"), br: i("br"), tu: i("tu"), ly: i("ly"), lit: i("lit"), name: s("name"), rf: s("ref"), rb: i("rb"), lm: i("lm"), steps: i("steps") } }).collect();
    net.finish();
    let gantry = roads.meta["gantry"].as_array().map(|a| a.iter().map(|g| Gantry { x: num(&g["x"]), z: num(&g["z"]), h: num(&g["h"]), y: num(&g["y"]), wl: num(&g["wl"]), wr: num(&g["wr"]), k: num(&g["k"]) as i32, d: txts(&g["d"]), r: txts(&g["r"]), j: txt(&g["j"]), own: txt(&g["own"]) }).collect()).unwrap_or_default();
    let m = &dem.meta; let (mx0, mz0, step, dw, dh, base, q) = (num(&m["x0"]), num(&m["z0"]), num(&m["step"]), num(&m["w"]), num(&m["h"]), num(&m["base"]), num(&m["q"])); let dd = dem.u16("h").to_vec();
    let demf: F2 = Box::new(move |x, z| {
        let fx = clamp((x - mx0) / step, 1., dw - 2.001); let fz = clamp((z - mz0) / step, 1., dh - 2.001); let (ix, iz) = (fx as usize, fz as usize); let (tx, tz) = (fx - ix as f64, fz - iz as f64); let w = dw as usize;
        let r = |j: usize| { let o = j * w + ix; catmull(dd[o - 1] as f64, dd[o] as f64, dd[o + 1] as f64, dd[o + 2] as f64, tx) }; base + q * catmull(r(iz - 1), r(iz), r(iz + 1), r(iz + 2), tz)
    });
    let l = &lu.meta; let (lx0, lz0, px, lw, lh) = (num(&l["x0"]), num(&l["z0"]), num(&l["px"]), num(&l["w"]), num(&l["h"])); let ld = lu.u8("lu").to_vec();
    let landuse = Box::new(move |x: f64, z: f64| { let (i, j) = (((x - lx0) / px).floor(), ((z - lz0) / px).floor()); if i < 0. || j < 0. || i >= lw || j >= lh { 1 } else { ld[(j * lw + i) as usize] as i32 } });
    let u = |k: &str| if ext.has(k) { undelta(ext.i32(k)) } else { vec![] }; let ext_d = ExtD { sx: u("sx"), sz: u("sz"), sh: u("sh"), fx: u("fx"), fz: u("fz"), px: u("px"), pz: u("pz"), wx: u("wx"), wz: u("wz") };
    let squares = read_json(&d.join("squares.json")).ok().map(|s| Squares {
        pads: s["pads"].as_array().map(|a| a.iter().map(|p| Pad { c: num(&p["c"]) as i32, o: nums(&p["o"]), h: p["h"].as_array().map(|h| h.iter().map(nums).collect()).unwrap_or_default(), s: num(&p["s"]) as i32, p: num(&p["p"]) as i32, t: nums(&p["t"]), k: num(&p["k"]) as i32, l: num(&p["l"]), b: nums(&p["b"]) }).collect()).unwrap_or_default(),
        pts: s["pts"].as_array().map(|a| a.iter().map(nums).collect()).unwrap_or_default(),
        hf: s["hf"].as_array().map(|a| a.iter().map(|p| Hf { x: num(&p["x"]), z: num(&p["z"]), a: num(&p["a"]), nx: num(&p["nx"]) as usize, nz: num(&p["nz"]) as usize, st: num(&p["st"]), h: nums(&p["h"]), m: nums(&p["m"]), s: num(&p["s"]) as i32, p: num(&p["p"]) as i32, t: nums(&p["t"]) }).collect()).unwrap_or_default(),
    });
    let surf = (!roads.has("fs")).then(|| SurfStore::new(d.join("surf")));
    Ok(WorldData { pecel: true, meta, net, dem: demf, landuse, roads: Some(roads), bld: Some(bld), ext: Some(ext), ext_d, gantry, squares, surf, path: vec![], biome: 0, seed: 0. })
}
