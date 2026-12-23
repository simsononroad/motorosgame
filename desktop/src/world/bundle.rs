//! Bináris csomag olvasása (tools/world/common.py write_bundle párja)
use std::{collections::HashMap, io::Read, path::{Path, PathBuf}, sync::OnceLock};
#[derive(Clone, Debug)] pub enum Arr { F32(Vec<f32>), I32(Vec<i32>), U32(Vec<u32>), I16(Vec<i16>), U16(Vec<u16>), U8(Vec<u8>), I8(Vec<i8>) }
#[derive(Clone, Debug, Default)] pub struct Bundle { pub a: HashMap<String, Arr>, pub meta: serde_json::Value }
macro_rules! acc { ($f:ident, $v:ident, $t:ty) => { pub fn $f(&self, k: &str) -> &[$t] { match self.a.get(k) { Some(Arr::$v(v)) => v, Some(o) => panic!("{k}: más típus ({})", o.kind()), None => &[] } } } }
impl Arr {
    fn kind(&self) -> &'static str { match self { Arr::F32(_) => "f32", Arr::I32(_) => "i32", Arr::U32(_) => "u32", Arr::I16(_) => "i16", Arr::U16(_) => "u16", Arr::U8(_) => "u8", Arr::I8(_) => "i8" } }
    pub fn len(&self) -> usize { match self { Arr::F32(v) => v.len(), Arr::I32(v) => v.len(), Arr::U32(v) => v.len(), Arr::I16(v) => v.len(), Arr::U16(v) => v.len(), Arr::U8(v) => v.len(), Arr::I8(v) => v.len() } }
    pub fn is_empty(&self) -> bool { self.len() == 0 }
    pub fn get(&self, i: usize) -> f64 { match self { Arr::F32(v) => v[i] as f64, Arr::I32(v) => v[i] as f64, Arr::U32(v) => v[i] as f64, Arr::I16(v) => v[i] as f64, Arr::U16(v) => v[i] as f64, Arr::U8(v) => v[i] as f64, Arr::I8(v) => v[i] as f64 } }
    pub fn to_f64(&self) -> Vec<f64> { (0..self.len()).map(|i| self.get(i)).collect() }
}
impl Bundle {
    acc!(f32, F32, f32); acc!(i32, I32, i32); acc!(u32, U32, u32); acc!(i16, I16, i16); acc!(u16, U16, u16); acc!(u8, U8, u8); acc!(i8, I8, i8);
    pub fn has(&self, k: &str) -> bool { self.a.contains_key(k) }
    pub fn load(p: impl AsRef<Path>) -> Result<Bundle, String> { let p = p.as_ref(); let b = std::fs::read(p).map_err(|e| format!("Nem tölthető be: {} ({e})", p.display()))?; Self::parse(&b).map_err(|e| format!("{}: {e}", p.display())) }
    pub fn parse(b: &[u8]) -> Result<Bundle, String> {
        let mut raw = Vec::new(); let raw: &[u8] = if b.starts_with(&[0x1f, 0x8b]) { flate2::read::GzDecoder::new(b).read_to_end(&mut raw).map_err(|e| e.to_string())?; &raw } else { b };
        let n = u32::from_le_bytes(raw[0..4].try_into().unwrap()) as usize; let head: serde_json::Value = serde_json::from_slice(&raw[4..4 + n]).map_err(|e| e.to_string())?;
        let mut a = HashMap::new();
        for i in head["arrays"].as_array().ok_or("nincs tömblista")? {
            let (nm, t, o, l) = (i["n"].as_str().unwrap(), i["t"].as_str().unwrap(), 4 + n + i["o"].as_u64().unwrap() as usize, i["l"].as_u64().unwrap() as usize);
            macro_rules! rd { ($v:ident, $t:ty) => {{ let s = std::mem::size_of::<$t>(); Arr::$v(raw[o..o + l * s].chunks_exact(s).map(|c| <$t>::from_le_bytes(c.try_into().unwrap())).collect()) }} }
            a.insert(nm.to_string(), match t { "float32" => rd!(F32, f32), "int32" => rd!(I32, i32), "uint32" => rd!(U32, u32), "int16" => rd!(I16, i16), "uint16" => rd!(U16, u16), "uint8" => Arr::U8(raw[o..o + l].to_vec()), "int8" => rd!(I8, i8), _ => return Err(format!("ismeretlen típus: {t}")) });
        }
        Ok(Bundle { a, meta: head["meta"].clone() })
    }
}
/// delta-kódolt cm → méter
pub fn undelta(d: &[i32]) -> Vec<f32> { let mut s = 0i64; d.iter().map(|v| { s += *v as i64; (s as f64 * 0.01) as f32 }).collect() }
/// az adatmappa: a program mellett, a projektben vagy a MOTO_ADAT változóban
pub fn data_dir() -> &'static Path {
    static D: OnceLock<PathBuf> = OnceLock::new();
    D.get_or_init(|| {
        if let Ok(p) = std::env::var("MOTO_ADAT") { return p.into(); } let mut c: Vec<PathBuf> = vec![];
        if let Ok(e) = std::env::current_exe() { let mut d = e.parent().map(|p| p.to_path_buf()); while let Some(p) = d { c.push(p.join("adat")); c.push(p.join("public")); d = p.parent().map(|p| p.to_path_buf()); } }
        if let Ok(p) = std::env::current_dir() { c.push(p.join("adat")); c.push(p.join("public")); c.push(p.join("../public")); }
        c.into_iter().find(|p| p.join("world/meta.json").exists()).unwrap_or_else(|| "adat".into())
    })
}
