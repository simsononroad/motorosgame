//! Minden állítható dolog egy helyen (src/game/settings.ts); a képernyő leírása a beallitasok.json-ban van.
use crate::world::noise::jround; use serde_json::{json, Value as J}; use std::{path::PathBuf, sync::OnceLock};
/// egy beállítás értéke
#[derive(Clone, Debug, PartialEq)] pub enum Val { B(bool), N(f64), T(String) }
trait V: Sized { fn get(&self) -> Val; fn put(&mut self, v: &Val) -> bool; }
impl V for bool { fn get(&self) -> Val { Val::B(*self) } fn put(&mut self, v: &Val) -> bool { if let Val::B(b) = v { *self = *b; true } else { false } } }
impl V for f64 { fn get(&self) -> Val { Val::N(*self) } fn put(&mut self, v: &Val) -> bool { if let Val::N(b) = v { *self = *b; true } else { false } } }
impl V for String { fn get(&self) -> Val { Val::T(self.clone()) } fn put(&mut self, v: &Val) -> bool { if let Val::T(b) = v { *self = b.clone(); true } else { false } } }
macro_rules! settings { ($($k:ident : $t:ty = $d:expr),* $(,)?) => {
    #[derive(Clone, Debug, PartialEq)] #[allow(non_snake_case)] pub struct Settings { $(pub $k: $t),* }
    impl Default for Settings { fn default() -> Self { Settings { $($k: $d.into()),* } } }
    impl Settings { pub const KEYS: &'static [&'static str] = &[$(stringify!($k)),*];
        pub fn get(&self, k: &str) -> Option<Val> { match k { $(stringify!($k) => Some(self.$k.get()),)* _ => None } }
        fn put(&mut self, k: &str, v: &Val) -> bool { match k { $(stringify!($k) => self.$k.put(v),)* _ => false } } }
} }
settings! {
    preset: String = "auto", scale: f64 = 1., dynres: bool = true, fps: f64 = 60., shadow: f64 = 2., aa: String = "msaa2", dist: f64 = 1., veg: f64 = 1., grass: f64 = 45., props: f64 = 1., texq: f64 = 1024., bloom: f64 = 0.35, sharp: f64 = 0.35, vig: f64 = 0.25, blur: f64 = 0.5, sat: f64 = 1.06, con: f64 = 1.04, gam: f64 = 1., mirror: bool = true, showFps: bool = false, sky: String = "day", wet: f64 = 0., daycycle: bool = false, vsync: bool = true, full: bool = false,
    auto: bool = false, abs: bool = true, tc: f64 = 0.8, wheelie: f64 = 0.8, corner: f64 = 0.85, airhelp: f64 = 0.7, tough: f64 = 1.3, immortal: bool = false, autotuck: bool = true, power: f64 = 1., fuel: bool = false, unit: String = "kmh", reverse: bool = true,
    traffic: bool = true, tdens: f64 = 0.6, tspeed: f64 = 1., tcrash: bool = true,
    cam: f64 = 0., fov1: f64 = 88., eyefwd: f64 = 0.04, fov3: f64 = 82., cdist: f64 = 1., cheight: f64 = 1., csmooth: f64 = 0.6, horizon: f64 = 0.5, shake: f64 = 0.6, speedfov: f64 = 0.7, look: f64 = 0.5, msens: f64 = 1., minv: bool = false,
    vol: f64 = 0.8, veng: f64 = 1., vwind: f64 = 0.7, vtyre: f64 = 0.8, vtraf: f64 = 0.8, vamb: f64 = 0.6, vui: f64 = 0.7, vopp: f64 = 0.7, mute: bool = false,
    sens: f64 = 1., kspeed: f64 = 1., curve: f64 = 1.3, dead: f64 = 0.08, vib: f64 = 0.7, invert: bool = false, tr0: f64 = 0.06, tr1: f64 = 0.95, clb: f64 = 0.45, rsb: bool = true,
    hud: bool = true, hudGauge: bool = true, hudMap: bool = true, hudInfo: bool = true, hudHints: bool = true, mapZoom: f64 = 1., mapRot: bool = true, hudScale: f64 = 1., names: bool = true,
    opp: f64 = 5., diff: f64 = 1., laps: f64 = 2., obst: bool = true, oppCol: bool = true, help: bool = true,
}
#[derive(Clone, Debug)] pub enum Kind { Bool, Range { a: f64, b: f64, s: f64, f: String }, Select(Vec<(Val, String)>) }
#[derive(Clone, Debug)] pub struct Item { pub k: String, pub n: String, pub d: String, pub t: Kind }
#[derive(Clone, Debug)] pub struct Section { pub id: String, pub n: String, pub items: Vec<Item> }
fn val(v: &J) -> Val { match v { J::Bool(b) => Val::B(*b), J::Number(n) => Val::N(n.as_f64().unwrap()), o => Val::T(o.as_str().unwrap_or("").into()) } }
fn js() -> &'static J { static D: OnceLock<J> = OnceLock::new(); D.get_or_init(|| serde_json::from_str(include_str!("beallitasok.json")).unwrap()) }
fn key(k: &str) -> String { if k == "dyn" { "dynres".into() } else { k.into() } }
pub fn sections() -> &'static [Section] {
    static D: OnceLock<Vec<Section>> = OnceLock::new(); D.get_or_init(|| js()["sections"].as_array().unwrap().iter().map(|s| { let t = |v: &J| v.as_str().unwrap_or("").to_string(); let mut items: Vec<Item> = s["items"].as_array().unwrap().iter().map(|i| Item { k: key(i["k"].as_str().unwrap()), n: t(&i["n"]), d: t(&i["d"]), t: match i["t"].as_str().unwrap() { "b" => Kind::Bool, "r" => Kind::Range { a: i["a"].as_f64().unwrap(), b: i["b"].as_f64().unwrap(), s: i["s"].as_f64().unwrap(), f: t(&i["f"]) }, _ => Kind::Select(i["o"].as_array().unwrap().iter().map(|o| (val(&o[0]), t(&o[1]))).collect()) } }).collect();
        if s["id"] == "gfx" { items.push(Item { k: "full".into(), n: "Teljes képernyő".into(), d: "F11 billentyűvel is váltható.".into(), t: Kind::Bool }); items.push(Item { k: "vsync".into(), n: "Képfrissítéshez igazítás".into(), d: "Kikapcsolva szakadozhat a kép.".into(), t: Kind::Bool }); } Section { id: t(&s["id"]), n: t(&s["n"]), items } }).collect())
}
pub fn skies() -> Vec<(String, String)> { js()["skies"].as_array().unwrap().iter().map(|s| (s[0].as_str().unwrap().into(), s[1].as_str().unwrap().into())).collect() }
/// érték kiírása a beállítások képernyőn
pub fn show(f: &str, v: f64) -> String { let pc = |v: f64| format!("{}%", jround(v * 100.)); match f { "pc" => pc(v), "x" => format!("{v:.2}×").replace('.', ","), "wet" => if v == 0. { "Száraz".into() } else { pc(v) }, "m" => format!("{v} m"), "deg" => format!("{v}°"), "cm" => format!("{}{} cm", if v > 0. { "+" } else { "" }, jround(v * 100.)), _ => format!("{v}") } }
/// a mentések mappája: a program mellett (`mentes`), hogy semmi ne kerüljön máshová
pub fn save_dir() -> &'static PathBuf { static D: OnceLock<PathBuf> = OnceLock::new(); D.get_or_init(|| { let d = std::env::var("MOTO_MENTES").map(PathBuf::from).unwrap_or_else(|_| std::env::current_exe().ok().and_then(|p| p.parent().map(|p| p.join("mentes"))).unwrap_or_else(|| "mentes".into())); let _ = std::fs::create_dir_all(&d); d }) }
/// először ideiglenes fájlba ír, hogy megszakadásnál se sérüljön a mentés
pub fn write_json(n: &str, j: &J) { let p = save_dir().join(n); let t = save_dir().join(format!("{n}.uj")); if std::fs::write(&t, j.to_string()).is_ok() { let _ = std::fs::rename(t, p); } }
pub fn read_save(n: &str) -> Option<J> { serde_json::from_slice(&std::fs::read(save_dir().join(n)).ok()?).ok() }
impl Settings {
    pub fn to_json(&self) -> J { let mut m = serde_json::Map::new(); for k in Self::KEYS { m.insert(k.to_string(), match self.get(k).unwrap() { Val::B(b) => json!(b), Val::N(n) => json!(n), Val::T(t) => json!(t) }); } J::Object(m) }
    pub fn from_json(j: &J) -> Self { let mut s = Self::default(); for k in Self::KEYS { if let Some(v) = j.get(k) { if !v.is_null() { s.put(k, &val(v)); } } } s }
    pub fn load() -> Self { read_save("beallitasok.json").map_or_else(Self::default, |j| Self::from_json(&j)) }
    pub fn save(&self) { write_json("beallitasok.json", &self.to_json()); }
    /// érték állítása; a minőségi fokozat több értéket is átír
    pub fn set(&mut self, k: &str, v: Val) { if !self.put(k, &v) { return; } if k == "preset" { if let (Val::T(p), Some(m)) = (&v, js()["preset"].as_object()) { if let Some(o) = m.get(p).and_then(|o| o.as_object()) { for (k, v) in o { self.put(&key(k), &val(v)); } } } } else if ["scale", "aa", "shadow", "dist", "veg", "grass", "props"].contains(&k) && self.preset != "auto" { self.preset = "custom".into(); } }
    /// léptetés billentyűvel vagy kontrollerrel
    pub fn step(&mut self, it: &Item, d: f64) { let Some(v) = self.get(&it.k) else { return }; let n = match (&it.t, v) { (Kind::Bool, Val::B(b)) => Val::B(!b), (Kind::Range { a, b, s, .. }, Val::N(v)) => Val::N(((jround((v + d * s - a) / s) * s + a).clamp(*a, *b) * 1e4).round() / 1e4), (Kind::Select(o), v) => { let i = o.iter().position(|q| q.0 == v).unwrap_or(0) as i64; o[(i + d.signum() as i64).rem_euclid(o.len() as i64) as usize].0.clone() } _ => return }; self.set(&it.k, n); }
}
