//! A motorok adattáblája: a webes specs.ts-ből készített adat.json (tools/desktop/adat.sh)
use crate::world::wd::{num, nums}; use serde_json::Value as J; use std::sync::LazyLock;
#[derive(Clone, Debug, Default)] pub struct Snd { pub f: Vec<f64>, pub cyc: f64, pub pipe: f64, pub bass: f64, pub rasp: f64, pub mech: f64, pub intake: f64, pub whine: f64, pub blow: f64 }
#[derive(Clone, Debug, Default)] pub struct DashSpec { pub style: String, pub red: f64, pub max: f64, pub vmax: f64 }
#[derive(Clone, Debug, Default)] pub struct BikeSpec { pub id: String, pub brand: String, pub name: String, pub year: String, pub cls: String, pub price: f64, pub cc: f64, pub eng: String, pub stroke: i32, pub ps: f64, pub ps_rpm: f64, pub nm: f64, pub nm_rpm: f64, pub idle: f64, pub limit: f64, pub curve: Vec<(f64, f64)>, pub prim: f64, pub gears: Vec<f64>, pub fin: f64, pub mass: f64, pub wb: f64, pub seat: f64, pub rr: f64, pub rf: f64, pub cog: [f64; 2], pub cda: [f64; 2], pub travel: [f64; 2], pub grip: f64, pub off: f64, pub brake: f64, pub agil: f64, pub tank: f64, pub cons: f64, pub shift: f64, pub snd: Snd, pub dash: DashSpec, pub vmax: f64, pub t100: f64, pub desc: String, pub cal: Cal }
#[derive(Clone, Copy, Debug, Default)] pub struct Cal { pub cda: [f64; 2], pub eta: f64, pub fin: f64 }
pub struct PartLv { pub n: String, pub k: f64, pub min: f64, pub d: String }
pub struct PartDef { pub key: String, pub name: String, pub info: String, pub lv: Vec<PartLv> }
pub struct Tab { pub specs: Vec<BikeSpec>, pub parts: Vec<PartDef> }
pub fn st(j: &J) -> String { j.as_str().unwrap_or("").to_string() }
fn a2(j: &J) -> [f64; 2] { [num(&j[0]), num(&j[1])] }
pub static TAB: LazyLock<Tab> = LazyLock::new(|| {
    let j: J = serde_json::from_str(include_str!("adat.json")).expect("adat.json");
    let specs = j["specs"].as_array().unwrap().iter().map(|b| { let n = |k: &str| num(&b[k]); let s = |k: &str| st(&b[k]); let q = &b["snd"]; let c = &j["cal"][b["id"].as_str().unwrap()]; let cda = a2(&b["cda"]);
        BikeSpec { id: s("id"), brand: s("brand"), name: s("name"), year: s("year"), cls: s("cls"), price: n("price"), cc: n("cc"), eng: s("eng"), stroke: n("stroke") as i32, ps: n("ps"), ps_rpm: n("psRpm"), nm: n("nm"), nm_rpm: n("nmRpm"), idle: n("idle"), limit: n("limit"), curve: b["curve"].as_array().unwrap().iter().map(|p| (num(&p[0]), num(&p[1]))).collect(), prim: n("prim"), gears: nums(&b["gears"]), fin: n("final"), mass: n("mass"), wb: n("wb"), seat: n("seat"), rr: n("rr"), rf: n("rf"), cog: a2(&b["cog"]), cda, travel: a2(&b["travel"]), grip: n("grip"), off: n("off"), brake: n("brake"), agil: n("agil"), tank: n("tank"), cons: n("cons"), shift: n("shift"),
            snd: Snd { f: nums(&q["f"]), cyc: num(&q["cyc"]), pipe: num(&q["pipe"]), bass: num(&q["bass"]), rasp: num(&q["rasp"]), mech: num(&q["mech"]), intake: num(&q["intake"]), whine: num(&q["whine"]), blow: num(&q["blow"]) }, dash: DashSpec { style: st(&b["dash"]["style"]), red: num(&b["dash"]["red"]), max: num(&b["dash"]["max"]), vmax: num(&b["dash"]["vmax"]) }, vmax: n("vmax"), t100: n("t100"), desc: s("desc"),
            cal: if c.is_null() { Cal { cda, eta: 0.93, fin: 1. } } else { Cal { cda: a2(&c["cda"]), eta: num(&c["eta"]), fin: num(&c["fin"]) } } } }).collect();
    let parts = j["parts"].as_array().unwrap().iter().map(|p| PartDef { key: st(&p["key"]), name: st(&p["name"]), info: st(&p["info"]), lv: p["lv"].as_array().unwrap().iter().map(|l| PartLv { n: st(&l["n"]), k: num(&l["k"]), min: num(&l["min"]), d: st(&l["d"]) }).collect() }).collect();
    Tab { specs, parts }
});
pub fn specs() -> &'static [BikeSpec] { &TAB.specs }
pub fn find(id: &str) -> Option<&'static BikeSpec> { TAB.specs.iter().find(|s| s.id == id) }
/// ismeretlen azonosítónál a kezdőmotor
pub fn spec(id: &str) -> &'static BikeSpec { find(id).unwrap_or(&TAB.specs[0]) }
pub const STARTER: &str = "varadero125";
/// monoton (Fritsch–Carlson) görbeillesztés
#[derive(Clone, Debug, Default)] pub struct Curve { p: Vec<(f64, f64)>, m: Vec<f64> }
impl Curve {
    pub fn new(p: &[(f64, f64)]) -> Self { let n = p.len(); let d: Vec<f64> = p.windows(2).map(|w| (w[1].1 - w[0].1) / (w[1].0 - w[0].0)).collect(); let mut m = vec![0.; n]; m[0] = d[0]; m[n - 1] = d[n - 2]; for i in 1..n - 1 { m[i] = if d[i - 1] * d[i] <= 0. { 0. } else { (2. * d[i - 1] * d[i]) / (d[i - 1] + d[i]) }; } Curve { p: p.to_vec(), m } }
    pub fn at(&self, r: f64) -> f64 { let (p, m) = (&self.p, &self.m); let n = p.len(); if r <= p[0].0 { return p[0].1 * (r / p[0].0).max(0.3); } if r >= p[n - 1].0 { return 0.; } let mut i = 0; while r > p[i + 1].0 { i += 1; } let h = p[i + 1].0 - p[i].0; let t = (r - p[i].0) / h; let t2 = t * t; let t3 = t2 * t; (2. * t3 - 3. * t2 + 1.) * p[i].1 + (t3 - 2. * t2 + t) * h * m[i] + (-2. * t3 + 3. * t2) * p[i + 1].1 + (t3 - t2) * h * m[i + 1] }
}
