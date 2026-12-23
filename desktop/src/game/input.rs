//! Billentyűzet, egér és kontroller (src/game/input.ts); átállítható gombok; a kormányt a billentyűkhöz simítja.
//! A billentyűk a böngészőben is használt fizikai kódnevek (KeyW, ArrowUp…), a kontrollergombok a szabványos sorszámok.
use super::{physics::Ctl, settings::{read_save, write_json, Settings}}; use serde_json::{json, Value as J}; use std::collections::{HashMap, HashSet};
macro_rules! acts { ($($v:ident $id:literal $n:literal [$($k:literal),*] [$($p:literal),*];)*) => {
    #[derive(Clone, Copy, Debug, PartialEq, Eq, Hash)] pub enum Act { $($v),* }
    impl Act { pub const ALL: &'static [Act] = &[$(Act::$v),*]; pub fn id(self) -> &'static str { match self { $(Act::$v => $id),* } } /** magyar név */ pub fn nev(self) -> &'static str { match self { $(Act::$v => $n),* } } pub fn def_keys(self) -> Vec<String> { match self { $(Act::$v => vec![$($k.to_string()),*]),* } } pub fn def_pad(self) -> Vec<usize> { match self { $(Act::$v => vec![$($p),*]),* } } }
} }
acts! {
    Gas "gas" "Gáz" ["KeyW", "ArrowUp"] [7]; Brake "brake" "Fék (első + hátsó)" ["KeyS", "ArrowDown"] [0]; Left "left" "Balra" ["KeyA", "ArrowLeft"] []; Right "right" "Jobbra" ["KeyD", "ArrowRight"] []; Rear "rear" "Hátsó fék" ["Space"] [1, 2]; Back "back" "Testsúly hátra (egykerék)" ["KeyQ"] []; Fwd "fwd" "Testsúly előre" ["KeyE"] []; Up "up" "Váltás fel" ["ShiftLeft", "PageUp"] [5]; Down "down" "Váltás le" ["KeyZ", "PageDown"] [4]; Clutch "clutch" "Kuplung" ["KeyX"] [6]; Nos "nos" "Nitro" ["KeyF"] [10]; Tuck "tuck" "Ráhasalás" ["KeyB"] []; Cam "cam" "Kameraváltás" ["KeyC"] [3]; Rearview "rearview" "Hátranézés" ["KeyV"] [11]; Horn "horn" "Duda" ["KeyH"] [12]; Light "light" "Távfény" ["KeyL"] []; Reset "reset" "Visszaállás" ["KeyR"] [8]; Map "map" "Nagy térkép" ["KeyM"] [13]; Traffic "traffic" "Forgalom ki/be" ["KeyT"] [14]; Build "build" "Akadálylerakó" ["KeyG"] [15]; Bike "bike" "Motorváltás" ["Tab"] []; Sky "sky" "Napszak váltása" ["KeyN"] []; Pause "pause" "Szünet" ["Escape", "KeyP"] [9]; Hud "hud" "Kijelző ki/be" ["KeyU"] [];
}
pub const PADN: [&str; 17] = ["A", "B", "X", "Y", "LB", "RB", "LT", "RT", "View", "Menu", "Bal kar gomb", "Jobb kar gomb", "Kereszt fel", "Kereszt le", "Kereszt balra", "Kereszt jobbra", "Xbox"];
/// a kontroller pillanatnyi állása: gombok 0–1, karok (lefelé és jobbra pozitív)
#[derive(Clone, Copy, Debug, Default)] pub struct Pad { pub on: bool, pub v: [f64; 17], pub ax: [f64; 4] }
impl Pad { fn down(&self, i: usize) -> bool { self.v.get(i).is_some_and(|v| *v > 0.5) } }
pub struct Input { pub down: HashSet<String>, hits: HashSet<Act>, pub c: Ctl, st: f64, pub pad: Pad, prev: [bool; 17], pub using_pad: bool, pub mx: f64, pub my: f64, pub mdx: f64, pub mdy: f64, pub wheel: f64, pub drag: bool, pub enabled: bool, pub look_x: f64, pub look_y: f64, /** a kiosztás szerinti billentyűnevek, a leütésekből tanulva */ pub names: HashMap<String, String>, pub keys: HashMap<Act, Vec<String>>, pub pads: HashMap<Act, Vec<usize>>, /** az új lenyomások sorban */ pub acts: Vec<Act>, /** a következő billentyű vagy gomb elkapása a beállításokhoz */ pub capture: bool, pub captured: Option<String>, pub cap_pad: Option<usize>, /** rezgés: erős, gyenge, ms */ pub rumble: Option<(f64, f64, f64)> }
impl Default for Input { fn default() -> Self { let mut names = HashMap::new(); if ["LANG", "LC_ALL", "LC_CTYPE"].iter().any(|k| std::env::var(k).is_ok_and(|v| v.starts_with("hu"))) { names.insert("KeyZ".into(), "Y".into()); names.insert("KeyY".into(), "Z".into()); } let mut i = Input { down: HashSet::new(), hits: HashSet::new(), c: Ctl::default(), st: 0., pad: Pad::default(), prev: [false; 17], using_pad: false, mx: 0., my: 0., mdx: 0., mdy: 0., wheel: 0., drag: false, enabled: true, look_x: 0., look_y: 0., names, keys: HashMap::new(), pads: HashMap::new(), acts: vec![], capture: false, captured: None, cap_pad: None, rumble: None }; i.defaults(); i } }
impl Input {
    fn defaults(&mut self) { self.keys = Act::ALL.iter().map(|a| (*a, a.def_keys())).collect(); self.pads = Act::ALL.iter().map(|a| (*a, a.def_pad())).collect(); }
    pub fn load() -> Self { let mut i = Self::default(); if let Some(j) = read_save("gombok.json") { for a in Act::ALL { if let Some(l) = j["keys"][a.id()].as_array() { i.keys.insert(*a, l.iter().filter_map(|v| Some(v.as_str()?.to_string())).collect()); } if let Some(l) = j["pad"][a.id()].as_array() { i.pads.insert(*a, l.iter().filter_map(|v| Some(v.as_u64()? as usize)).collect()); } } } i }
    fn store(&self) { let f = |m: &dyn Fn(Act) -> J| Act::ALL.iter().map(|a| (a.id().to_string(), m(*a))).collect::<serde_json::Map<_, _>>(); write_json("gombok.json", &json!({ "keys": f(&|a| json!(self.keys[&a])), "pad": f(&|a| json!(self.pads[&a])) })); }
    pub fn reset_keys(&mut self) { self.defaults(); self.store(); }
    pub fn act_of(&self, code: &str) -> Option<Act> { Act::ALL.iter().copied().find(|a| self.keys[a].iter().any(|k| k == code)) }
    /// billentyű neve a felületen
    pub fn key(&self, code: &str) -> String { match code { "ArrowUp" => "Fel nyíl".into(), "ArrowDown" => "Le nyíl".into(), "ArrowLeft" => "Bal nyíl".into(), "ArrowRight" => "Jobb nyíl".into(), "Space" => "Szóköz".into(), "ShiftLeft" => "Shift".into(), "ShiftRight" => "Jobb Shift".into(), "Escape" => "Esc".into(), "PageUp" => "PgUp".into(), "PageDown" => "PgDn".into(), _ => self.names.get(code).cloned().unwrap_or_else(|| code.trim_start_matches("Key").trim_start_matches("Digit").trim_start_matches("Numpad").to_string()) } }
    pub fn label(&self, a: Act) -> String { if self.using_pad { if let Some(i) = self.pads[&a].first() { return PADN[*i].into(); } } self.keys[&a].first().map_or("–".into(), |k| self.key(k)) }
    pub fn bind(&mut self, a: Act, code: &str) { for l in self.keys.values_mut() { l.retain(|k| k != code); } let l = self.keys.get_mut(&a).unwrap(); if l.is_empty() { l.push(code.into()); } else { l[0] = code.into(); } self.store(); }
    pub fn bind_pad(&mut self, a: Act, i: usize) { for l in self.pads.values_mut() { l.retain(|k| *k != i); } let l = self.pads.get_mut(&a).unwrap(); if l.is_empty() { l.push(i); } else { l[0] = i; } self.store(); }
    /// billentyű le; `text`: a kiosztás szerinti betű
    pub fn key_down(&mut self, code: &str, text: Option<&str>, repeat: bool) { if let Some(t) = text { if t.chars().count() == 1 && !t.trim().is_empty() { self.names.insert(code.into(), t.to_uppercase()); } } if self.capture { if !repeat { self.capture = false; self.captured = Some(code.into()); } return; } self.using_pad = false; if let Some(a) = self.act_of(code) { if !repeat && (self.enabled || a == Act::Pause) { self.hits.insert(a); self.acts.push(a); } } self.down.insert(code.into()); }
    pub fn key_up(&mut self, code: &str) { self.down.remove(code); }
    pub fn blur(&mut self) { self.down.clear(); self.drag = false; }
    /// a most lenyomott gombok ne számítsanak új lenyomásnak
    pub fn sync(&mut self) { for i in 0..17 { self.prev[i] = self.pad.down(i); } self.hits.clear(); }
    fn kv(&self, a: Act) -> f64 { self.keys[&a].iter().any(|k| self.down.contains(k)) as i32 as f64 }
    fn pv(&self, a: Act) -> f64 { self.pads[&a].iter().fold(0., |v, i| v.max(self.pad.v.get(*i).copied().unwrap_or(0.))) }
    fn val(&self, a: Act) -> f64 { self.kv(a).max(self.pv(a)) }
    pub fn is(&self, a: Act) -> bool { self.kv(a) > 0. || self.pads[&a].iter().any(|i| self.pad.down(*i)) }
    pub fn hit(&mut self, a: Act) -> bool { self.hits.remove(&a) }
    pub fn shake(&mut self, s: f64, w: f64, ms: f64, vib: f64) { if vib > 0. && self.using_pad { self.rumble = Some(((s * vib).min(1.), (w * vib).min(1.), ms)); } }
    /// új gomblenyomások a kontrollerről (menüben is hívandó)
    pub fn poll(&mut self) -> Vec<usize> { let mut n = vec![]; if !self.pad.on { self.using_pad = false; self.prev = [false; 17]; return n; } for i in 0..17 { let d = self.pad.down(i); if d && !self.prev[i] { self.using_pad = true; if self.capture { self.capture = false; self.cap_pad = Some(i); } else { n.push(i); for a in Act::ALL { if self.pads[a].contains(&i) && (self.enabled || *a == Act::Pause) { self.hits.insert(*a); self.acts.push(*a); } } } } self.prev[i] = d; } if self.pad.ax[0].abs() > 0.3 { self.using_pad = true; } n }
    /// képkockánként: gombok → vezérlés; v = sebesség m/s, air = levegőben
    pub fn update(&mut self, dt: f64, v: f64, air: bool, s: &Settings) -> Ctl {
        let p = self.pad; let dz = |x: f64| { let a = x.abs(); if a < s.dead { 0. } else { x.signum() * ((a - s.dead) / (1. - s.dead)).powf(s.curve) } }; if !self.enabled { self.c = Ctl::default(); self.hits.clear(); return self.c; } let mut c = self.c;
        let k = (self.val(Act::Right) > 0.) as i32 as f64 - (self.val(Act::Left) > 0.) as i32 as f64; let js = if p.on { dz(p.ax[0]) } else { 0. }; let kb = js.abs() <= 0.01; let mut t = if kb { k } else { js };
        // nagy sebességnél finomabb, visszatérésnél gyorsabb
        let rate = if kb { (if k == 0. { 5.5 } else if k * self.st < 0. && self.st.abs() > 0.02 { 8. } else { 2.6 / (1. + v * 0.018) }) * s.kspeed } else { 14. }; let lim = if kb { 1. - 0.42 * ((v - 12.) / 55.).clamp(0., 1.) } else { 1. }; t *= lim * s.sens.min(1.25); self.st += (t - self.st).clamp(-rate * dt, rate * dt); c.steer = self.st.clamp(-1., 1.);
        // ravaszok: a gáz állítható ponton kezd fogni és telik meg; a kuplung a fogáspont körül csúszik
        let lin = |v: f64, a: f64, b: f64| ((v - a) / (b - a).max(0.05)).clamp(0., 1.); let ry = if p.on { p.ax[3] } else { 0. }; c.thr = self.kv(Act::Gas).max(lin(self.pv(Act::Gas), s.tr0, s.tr1)); let b = self.kv(Act::Brake); let pb = self.pv(Act::Brake).max(if s.rsb { lin(ry, s.dead.max(0.12), 0.95) } else { 0. }); c.bf = b.max(pb); c.br = (b * 0.7).max(self.val(Act::Rear)); let mut l = self.val(Act::Back) - self.val(Act::Fwd); if p.on && p.ax[1].abs() > 0.25 { l += dz(p.ax[1]); } let _ = air; c.lean = (if s.invert { -l } else { l }).clamp(-1., 1.); c.nos = self.is(Act::Nos); c.clutch = self.kv(Act::Clutch).max(lin(self.pv(Act::Clutch), s.clb - 0.22, s.clb + 0.22));
        c.tuck = (self.is(Act::Tuck) || (s.autotuck && v > 27. && c.thr > 0.85 && c.steer.abs() < 0.55)) as i32 as f64; c.up = self.hit(Act::Up); c.down = self.hit(Act::Down); if p.on { self.look_x = dz(p.ax[2]); self.look_y = if s.rsb { dz(ry).min(0.) } else { dz(ry) }; } else { self.look_x = 0.; self.look_y = 0.; } self.c = c; c
    }
    pub fn end_frame(&mut self) { self.mdx = 0.; self.mdy = 0.; self.wheel = 0.; self.acts.clear(); }
}
