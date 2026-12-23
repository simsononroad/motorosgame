pub fn hash2(x: f64, z: f64, s: i32) -> f64 {
    let (x, z) = (x as i64 as i32, z as i64 as i32);
    let mut h = x.wrapping_mul(374761393).wrapping_add(z.wrapping_mul(668265263)).wrapping_add(s.wrapping_mul(1274126177));
    h = (h ^ ((h as u32) >> 13) as i32).wrapping_mul(1274126177); h ^= ((h as u32) >> 16) as i32;
    h as u32 as f64 / 4294967296.0
}
pub fn vnoise(x: f64, z: f64, s: i32) -> f64 {
    let (ix, iz) = (x.floor(), z.floor()); let (fx, fz) = (x - ix, z - iz);
    let (u, v) = (fx * fx * (3. - 2. * fx), fz * fz * (3. - 2. * fz));
    let (a, b, c, d) = (hash2(ix, iz, s), hash2(ix + 1., iz, s), hash2(ix, iz + 1., s), hash2(ix + 1., iz + 1., s));
    (a + (b - a) * u) * (1. - v) + (c + (d - c) * u) * v
}
pub fn fbm(mut x: f64, mut z: f64, o: i32, s: i32) -> f64 {
    let (mut a, mut r, mut n) = (0.5, 0., 0.);
    for i in 0..o { r += a * vnoise(x, z, s + i); n += a; a *= 0.5; x = x * 2.03 + 17.1; z = z * 2.03 - 9.7; }
    r / n
}
/// a webes `rng(seed)` párja
#[derive(Clone)] pub struct Rng(i32);
impl Rng {
    pub fn new(seed: f64) -> Self { let a = (seed as i64) as u32; Rng(if a == 0 { 1 } else { a as i32 }) }
    pub fn f(&mut self) -> f64 {
        self.0 = self.0.wrapping_add(0x6d2b79f5); let a = self.0; let sh = |v: i32, n: u32| ((v as u32) >> n) as i32;
        let mut t = (a ^ sh(a, 15)).wrapping_mul(1 | a); t = t.wrapping_add((t ^ sh(t, 7)).wrapping_mul(61 | t)) ^ t;
        ((t ^ sh(t, 14)) as u32) as f64 / 4294967296.0
    }
}
#[inline] pub fn clamp(v: f64, a: f64, b: f64) -> f64 { if v < a { a } else if v > b { b } else { v } }
#[inline] pub fn lerp(a: f64, b: f64, t: f64) -> f64 { a + (b - a) * t }
#[inline] pub fn smooth(a: f64, b: f64, v: f64) -> f64 { let t = clamp((v - a) / (b - a), 0., 1.); t * t * (3. - 2. * t) }
#[inline] pub fn jround(v: f64) -> f64 { (v + 0.5).floor() }
#[inline] pub fn hypot(a: f64, b: f64) -> f64 { (a * a + b * b).sqrt() }
#[inline] pub fn hypot3(a: f64, b: f64, c: f64) -> f64 { (a * a + b * b + c * c).sqrt() }
/// JS „v || d”
#[inline] pub fn or(v: f64, d: f64) -> f64 { if v == 0. || v.is_nan() { d } else { v } }
