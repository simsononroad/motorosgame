//! Forgalmi járművek adatai (src/game/cars.ts); a kirajzolás a grafikai részben van.
use crate::world::{bundle::{data_dir, Bundle}, wd::num}; use std::sync::Arc;
pub const CARS: [&str; 7] = ["hatch", "sedan", "estate", "suv", "van", "truck", "bus"];
pub const VAN: usize = 4; pub const TRUCK: usize = 5; pub const BUS: usize = 6;
#[derive(Clone, Debug, Default)] pub struct CarMeta { pub wb: f64, pub tw: f64, pub ax: Vec<f64>, pub r: f64, pub hw: f64, pub s0: f64, pub s1: f64, pub hh: f64, pub dual: bool }
#[derive(Clone, Debug, Default)] pub struct CarGeo { pub id: &'static str, pub m: CarMeta, pub b: Arc<Bundle>, pub len: f64, pub hw: f64, pub hh: f64, /** a doboz közepe előre */ pub cz: f64 }
pub fn load_car(id: &'static str) -> Result<CarGeo, String> { let b = Bundle::load(data_dir().join(format!("cars/{id}.bin")))?; let m = &b.meta; let g = |k: &str| num(&m[k]); let m = CarMeta { wb: g("wb"), tw: g("tw"), ax: crate::world::wd::nums(&m["ax"]), r: g("r"), hw: g("hw"), s0: g("s0"), s1: g("s1"), hh: g("hh"), dual: g("dual") != 0. }; Ok(CarGeo { id, len: (m.s1 - m.s0) / 1000., hw: m.hw / 1000., hh: m.hh / 1000., cz: (m.s1 + m.s0 - m.wb) / 2000., m, b: Arc::new(b) }) }
pub fn load_all() -> Result<Vec<Arc<CarGeo>>, String> { CARS.iter().map(|id| load_car(id).map(Arc::new)).collect() }
