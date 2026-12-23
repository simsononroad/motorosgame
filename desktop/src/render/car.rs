//! Forgalmi járművek kirajzolása (src/game/cars.ts): három részletességi szint, példányosítva, egyedi szín és lámpák, forgó kerekek.
use super::{bike::{arr, image, index, Bikes}, gl::*, scene::Cam, sky::Sky}; use crate::{game::{cars::{load_all, CarGeo}, traffic::CarDraw}, world::bundle::{Arr, Bundle}}; use glam::{DMat3, DMat4, DQuat, DVec3, EulerRot}; use glow::HasContext; use std::{f64::consts::PI, sync::Arc};
/// egy alak példányai: mátrix, szín + mag, lámpák
struct Batch { g: Geo, b: glow::Buffer, d: Vec<[f32; 24]>, shadow: bool }
impl Batch {
    fn new(gl: &Gl, b: &Bundle, k: &str, shadow: bool) -> Result<Self, String> {
        let q = |s: &str| format!("{k}{s}"); let pos: Vec<f32> = match b.a.get(&q("P")) { Some(Arr::I16(v)) => v.chunks_exact(4).flat_map(|c| [c[0] as f32, c[1] as f32, c[2] as f32]).collect(), _ => return Err(format!("hiányzó járműháló: {k}")) }; let (n, c, m) = (q("N"), q("C"), q("M")); let mut a = vec![at("position", 3, glow::FLOAT, false, &pos)]; a.extend(arr(b, &n, "normal", 4, true)); a.extend(arr(b, &c, "acol", 4, true)); a.extend(arr(b, &m, "amr", 4, false)); let g = Geo::new(gl, &a, &index(b, &q("I")), 0)?;
        let i = unsafe { gl.bind_vertex_array(Some(g.vao)); let i = gl.create_buffer()?; gl.bind_buffer(glow::ARRAY_BUFFER, Some(i)); for k in 0..6 { let l = loc("instanceMatrix") + k; gl.enable_vertex_attrib_array(l); gl.vertex_attrib_pointer_f32(l, 4, glow::FLOAT, false, 96, k as i32 * 16); gl.vertex_attrib_divisor(l, 1); } gl.bind_vertex_array(None); i }; Ok(Batch { g, b: i, d: vec![], shadow })
    }
}
pub struct Cars { gl: Gl, p: Prog, depth: Prog, plates: glow::Texture, geo: Vec<Arc<CarGeo>>, b: Vec<[Batch; 4]> }
impl Cars {
    pub fn new(gl: &Gl, lib: &Lib) -> Result<Self, String> { let geo = load_all()?; let b = geo.iter().map(|g| Ok([Batch::new(gl, &g.b, "b0", true)?, Batch::new(gl, &g.b, "b1", true)?, Batch::new(gl, &g.b, "b2", false)?, Batch::new(gl, &g.b, "w0", true)?])).collect::<Result<Vec<_>, String>>()?; Ok(Cars { gl: gl.clone(), p: lib.at(11)?, depth: lib.at(36)?, plates: image(gl, "rendszamok.png")?, geo, b }) }
    pub fn clear(&mut self) { for b in self.b.iter_mut().flatten() { b.d.clear(); } }
    pub fn add(&mut self, c: &CarDraw) {
        let l = if c.d < 26. { 0 } else if c.d < 95. { 1 } else { 2 }; let m = DMat4::from_rotation_translation(c.q, c.p); let mut put = |k: usize, m: DMat4| { let mut q = [0f32; 24]; q[..16].copy_from_slice(&m.as_mat4().to_cols_array()); q[16..19].copy_from_slice(&c.col); q[19] = c.seed as f32; q[20..].copy_from_slice(&c.lit); self.b[c.kind][k].d.push(q); }; put(l, m); if l > 0 { return; }
        let g = &self.geo[c.kind].m; for a in &g.ax { for sd in [1., -1.] { for dl in 0..if g.dual && *a == 0. { 2 } else { 1 } { let p = DVec3::new(sd * (g.tw - dl as f64 * 320.) / 1000., g.r / 1000., (a - g.wb / 2.) / 1000.); let q = DQuat::from_euler(EulerRot::YXZ, if sd > 0. { 0. } else { PI } + if *a > 0. { c.steer } else { 0. }, if sd > 0. { c.spin } else { -c.spin }, 0.); put(3, m * DMat4::from_rotation_translation(q, p)); } } }
    }
    pub fn upload(&mut self) { for b in self.b.iter_mut().flatten() { b.g.inst = b.d.len() as i32; if !b.d.is_empty() { unsafe { self.gl.bind_buffer(glow::ARRAY_BUFFER, Some(b.b)); self.gl.buffer_data_u8_slice(glow::ARRAY_BUFFER, bytes(&b.d), glow::STREAM_DRAW); } } } }
    pub fn draw(&self, k: &Bikes, cam: &Cam, sky: &Sky, common: impl Fn(&Prog)) {
        if self.b.iter().flatten().all(|b| b.g.inst == 0) { return; } let p = &self.p; common(p); k.env_bind(); k.tex(10, glow::TEXTURE_2D, self.plates); k.lit(p, cam, sky); p.f("metalness", &[1.]); p.i("uPlates", &[10]); p.m4("modelMatrix", &DMat4::IDENTITY); p.m4("modelViewMatrix", &cam.view); p.m3("normalMatrix", &DMat3::from_mat4(cam.view)); for b in self.b.iter().flatten().filter(|b| b.g.inst > 0) { b.g.draw(); }
    }
    pub fn shadow(&self, proj: &DMat4, view: &DMat4) { let p = &self.depth; p.bind(); p.m4("projectionMatrix", proj); p.m4("modelViewMatrix", view); p.f("opacity", &[1.]); for b in self.b.iter().flatten().filter(|b| b.shadow && b.g.inst > 0) { b.g.draw(); } }
}
