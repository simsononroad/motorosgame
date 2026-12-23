//! Motormodell: a betöltött rajzadatok és a mozgó csomópontok (src/bikes/model.ts); a kirajzolás a grafikai részben van.
use crate::world::{bundle::{data_dir, Bundle}, wd::{num, nums}}; use glam::{DMat4, DQuat, DVec3}; use serde_json::Value as J; use std::{collections::HashMap, sync::{Arc, Mutex, OnceLock}};
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)] pub enum Node { Body, Steer, Fork, WheelF, Swingarm, WheelR, ExhaustStock }
impl Node { pub const N: usize = 7; pub fn of(s: &str) -> Node { match s { "steer" => Node::Steer, "fork" => Node::Fork, "wheel_f" => Node::WheelF, "swingarm" => Node::Swingarm, "wheel_r" => Node::WheelR, "exhaust_stock" => Node::ExhaustStock, _ => Node::Body } } }
#[derive(Clone, Debug, Default)] pub struct DashMeta { pub c: [f64; 3], pub w: f64, pub h: f64, pub tilt: f64, pub a: f64, pub scr: Option<[f64; 4]> }
#[derive(Clone, Debug, Default)] pub struct BikeMeta { pub id: String, pub name: String, pub wb: f64, pub rf: f64, pub rr: f64, pub rect: Vec<f64>, pub steer_p: [f64; 2], pub steer_u: [f64; 2], pub pivot: [f64; 2], pub dash: Option<DashMeta>, pub grip: [f64; 3], pub seat: [f64; 3], pub peg: [f64; 3], pub head: [f64; 3], pub tail: [f64; 3], pub eye: [f64; 3], pub tank: [f64; 3], pub tip: [f64; 3], pub tipd: [f64; 3], /** a kipufogó csatlakozása: hely és irány */ pub slip: Option<([f64; 3], [f64; 3])>, pub tyre: [String; 2], pub raw: J }
fn a3(v: &J, d: [f64; 3]) -> [f64; 3] { let n = nums(v); if n.len() < 2 { return d; } [n[0], n[1], n.get(2).copied().unwrap_or(0.)] }
fn a2(v: &J) -> [f64; 2] { let n = nums(v); [n[0], n[1]] }
impl BikeMeta {
    pub fn parse(m: &J) -> Self { let t = |v: &J, d: &str| v.as_str().unwrap_or(d).to_string(); let z = [0.; 3]; let tail = a3(&m["tail"], z); let ds = &m["dash"]; let sl = &m["slip"]; BikeMeta { id: t(&m["id"], ""), name: t(&m["name"], ""), wb: num(&m["wb"]), rf: num(&m["rf"]), rr: num(&m["rr"]), rect: nums(&m["rect"]), steer_p: a2(&m["steer"]["p"]), steer_u: a2(&m["steer"]["u"]), pivot: a2(&m["pivot"]), dash: ds.is_object().then(|| { let (w, h) = (num(&ds["w"]), num(&ds["h"])); let s = nums(&ds["scr"]); DashMeta { c: a3(&ds["c"], z), w, h, tilt: num(&ds["tilt"]), a: ds["a"].as_f64().unwrap_or(w / h), scr: (s.len() == 4).then(|| [s[0], s[1], s[2], s[3]]) } }), grip: a3(&m["grip"], z), seat: a3(&m["seat"], z), peg: a3(&m["peg"], z), head: a3(&m["head"], z), eye: a3(&m["eye"], z), tank: a3(&m["tank"], z), tip: a3(&m["tip"], tail), tipd: a3(&m["tipd"], [-1., 0.2, 0.]), tail, slip: sl.is_object().then(|| (a3(&sl["p"], z), a3(&sl["d"], z))), tyre: ["wheel_f", "wheel_r"].map(|k| t(&m["tyres"][k]["style"], "road")), raw: m.clone() } }
    /// (hossz, magasság, oldal) mm → a motor helyi métere
    pub fn pt(&self, s: f64, h: f64, w: f64) -> DVec3 { DVec3::new(w / 1000., h / 1000., (s - self.wb / 2.) / 1000.) }
    pub fn base(&self) -> [DVec3; Node::N] { let st = self.pt(self.steer_p[0], self.steer_p[1], 0.); [DVec3::ZERO, st, st, self.pt(self.wb, self.rf, 0.), self.pt(self.pivot[0], self.pivot[1], 0.), self.pt(0., self.rr, 0.), DVec3::ZERO] }
    pub fn steer_axis(&self) -> DVec3 { DVec3::new(0., self.steer_u[1], self.steer_u[0]).normalize() }
}
#[derive(Clone, Debug)] pub struct Part { pub node: Node, pub node_name: String, pub group: String, pub i: usize }
#[derive(Clone, Debug)] pub struct BikeGeo { pub key: String, pub meta: BikeMeta, pub parts: Vec<Part>, pub b: Bundle }
/// a betöltött motorok gyorstára (kulcs: azonosító + részletesség)
pub fn load(id: &str, lod: usize) -> Result<Arc<BikeGeo>, String> {
    static C: OnceLock<Mutex<HashMap<String, Arc<BikeGeo>>>> = OnceLock::new(); let key = format!("{id}{}", ["", ".l1", ".l2"][lod]); let c = C.get_or_init(Default::default); if let Some(g) = c.lock().unwrap().get(&key) { return Ok(g.clone()); }
    let b = Bundle::load(data_dir().join(format!("bikes/{key}.bin")))?; let meta = BikeMeta::parse(&b.meta); let parts = b.meta["parts"].as_array().map(|a| a.iter().enumerate().map(|(i, p)| { let n = p["node"].as_str().unwrap_or("body"); Part { node: Node::of(n), node_name: n.into(), group: p["group"].as_str().unwrap_or("std").into(), i } }).collect()).unwrap_or_default(); let g = Arc::new(BikeGeo { key: key.clone(), meta, parts, b }); c.lock().unwrap().insert(key, g.clone()); Ok(g)
}
/// kormányszög (rad, + = balra), villa/lengővilla rugóút (m), kerékfordulat (rad)
#[derive(Clone, Copy, Debug, Default)] pub struct Pose { pub steer: f64, pub fork: f64, pub swing: f64, pub wf: f64, pub wr: f64 }
/// a csomópontok rajzmátrixai a motor helyi rendszerében (a hálók pontjai a motor rendszerében vannak)
pub fn nodes(m: &BikeMeta, p: &Pose) -> [DMat4; Node::N] {
    let b = m.base(); let ax = m.steer_axis(); let t = DMat4::from_translation; let st = t(b[1]) * DMat4::from_axis_angle(ax, p.steer); let fk = st * t(ax * p.fork); let wf = fk * t(b[3] - b[2]) * DMat4::from_rotation_x(p.wf); let a = (p.swing / (b[5].z - b[4].z).abs().max(0.3)).clamp(-0.5, 0.5).asin(); let sw = t(b[4]) * DMat4::from_rotation_x(a); let wr = sw * t(b[5] - b[4]) * DMat4::from_rotation_x(p.wr); let i = DMat4::IDENTITY; let n = [i, st, fk, wf, sw, wr, i]; std::array::from_fn(|k| n[k] * t(-b[k]))
}
pub fn steer_q(m: &BikeMeta, a: f64) -> DQuat { DQuat::from_axis_angle(m.steer_axis(), a) }
