//! Akadályok kirajzolása (src/game/obstacles.ts háló része): alakzatok, mozgó részek, szakadékfalak, eltört darabok.
use super::{gl::*, scene::Cam}; use crate::game::{dyno, obslib::Kind, obstacles::Obstacles, solid::Solid}; use glam::{DMat4, DVec3}; use glow::HasContext; use std::collections::HashMap;
struct Inst { k: Kind, g: Geo, b: glow::Buffer, d: Vec<[f32; 16]> }
pub struct ObsDraw { gl: Gl, p: Prog, pi: Prog, depth: Prog, di: Prog, geo: HashMap<String, Vec<(Geo, [f32; 4])>>, walls: HashMap<u32, [Geo; 2]>, inst: Vec<Inst>, list: Vec<(String, usize, DMat4, DVec3, f64)>, wl: Vec<(u32, DMat4)>, /** mérőpad a motor alatt: tengelytáv, részek, helyük */ pad: Option<(f64, [Geo; 3])>, pm: Option<[DMat4; 3]> }
fn mesh(gl: &Gl, s: &Solid, inst: i32) -> Result<Geo, String> { Geo::new(gl, &[at("position", 3, glow::FLOAT, false, &s.pos32()), at("normal", 3, glow::BYTE, true, &s.normals8()), at("acol", 4, glow::UNSIGNED_BYTE, true, &s.c), at("amat", 4, glow::UNSIGNED_BYTE, false, &s.m)], &s.i, inst) }
impl ObsDraw {
    pub fn new(gl: &Gl, lib: &Lib) -> Result<Self, String> {
        let inst = Kind::ALL.iter().map(|&k| { let g = mesh(gl, &k.make(), 0)?; let b = unsafe { gl.bind_vertex_array(Some(g.vao)); let b = gl.create_buffer()?; gl.bind_buffer(glow::ARRAY_BUFFER, Some(b)); for i in 0..4 { let l = loc("instanceMatrix") + i; gl.enable_vertex_attrib_array(l); gl.vertex_attrib_pointer_f32(l, 4, glow::FLOAT, false, 64, i as i32 * 16); gl.vertex_attrib_divisor(l, 1); } gl.bind_vertex_array(None); b }; Ok(Inst { k, g, b, d: vec![] }) }).collect::<Result<Vec<_>, String>>()?;
        Ok(ObsDraw { p: lib.at(39)?, pi: lib.at(40)?, depth: lib.at(9)?, di: lib.at(36)?, geo: HashMap::new(), walls: HashMap::new(), inst, list: vec![], wl: vec![], pad: None, pm: None, gl: gl.clone() })
    }
    /// mérőpad: tengelytáv, a motor talppontja, a görgő és a ventilátor szöge
    pub fn stand(&mut self, q: Option<(f64, DMat4, f64, f64)>) -> Result<(), String> { let Some((wb, m, a, b)) = q else { self.pm = None; return Ok(()) }; if self.pad.as_ref().is_none_or(|p| p.0 != wb) { let [s, f, d] = dyno::stand(wb); self.pad = Some((wb, [mesh(&self.gl, &s, -1)?, mesh(&self.gl, &f, -1)?, mesh(&self.gl, &d, -1)?])); } let [f, d] = dyno::at(wb); let t = |q: [f64; 2]| m * DMat4::from_translation(DVec3::new(0., q[0], q[1])); self.pm = Some([m, t(f) * DMat4::from_rotation_z(b), t(d) * DMat4::from_rotation_x(a)]); Ok(()) }
    fn pads(&self) -> impl Iterator<Item = (&Geo, &DMat4)> { self.pad.iter().flat_map(|p| p.1.iter()).zip(self.pm.iter().flatten()) }
    /// képkockánként: mi hol van
    pub fn set(&mut self, o: &Obstacles) -> Result<(), String> {
        self.list.clear(); self.wl.clear(); for i in &mut self.inst { i.d.clear(); } self.walls.retain(|id, _| o.list.iter().any(|r| r.rt.id == *id));
        for r in o.list.iter().filter(|r| r.ready && r.vis) {
            if !self.geo.contains_key(&r.key) { let v = r.b.p.iter().map(|p| Ok((mesh(&self.gl, &p.s, -1)?, p.p.map(|v| v as f32)))).collect::<Result<Vec<_>, String>>()?; self.geo.insert(r.key.clone(), v); }
            for (i, p) in r.rt.p.iter().enumerate().filter(|p| p.1.vis) { self.list.push((r.key.clone(), i, r.rt.m * p.l, r.rt.c, r.rt.r)); }
            if let Some(w) = &r.walls { if !self.walls.contains_key(&r.rt.id) { self.walls.insert(r.rt.id, [mesh(&self.gl, &w.rock, -1)?, mesh(&self.gl, &w.floor, -1)?]); } self.wl.push((r.rt.id, w.m)); }
            for p in &r.pieces { if let Some(i) = self.inst.iter_mut().find(|i| i.k == p.k) { i.d.push(DMat4::from_rotation_translation(p.q, p.p).as_mat4().to_cols_array()); } }
        }
        for i in &mut self.inst { i.g.inst = i.d.len() as i32; if !i.d.is_empty() { unsafe { self.gl.bind_buffer(glow::ARRAY_BUFFER, Some(i.b)); self.gl.buffer_data_u8_slice(glow::ARRAY_BUFFER, bytes(&i.d), glow::STREAM_DRAW); } } } Ok(())
    }
    pub fn draw(&self, cam: &Cam, common: impl Fn(&Prog)) {
        if self.pm.is_none() && self.list.is_empty() && self.inst.iter().all(|i| i.d.is_empty()) { return; } unsafe { self.gl.disable(glow::CULL_FACE); } let f = Frustum::new(&(cam.proj * cam.view)); let p = &self.p; common(p); for (k, i, m, c, r) in &self.list { if !f.sphere(*c, *r + 2.) { continue; } let (g, q) = &self.geo[k][*i]; p.m4("modelMatrix", m); p.f("uP", q); g.draw(); } p.f("uP", &[0.; 4]); for (g, m) in self.pads() { p.m4("modelMatrix", m); g.draw(); } for (id, m) in &self.wl { p.m4("modelMatrix", m); for g in &self.walls[id] { g.draw(); } }
        if self.inst.iter().any(|i| !i.d.is_empty()) { common(&self.pi); self.pi.f("uP", &[0.; 4]); self.pi.m4("modelMatrix", &DMat4::IDENTITY); for i in self.inst.iter().filter(|i| !i.d.is_empty()) { i.g.draw(); } }
    }
    pub fn shadow(&self, proj: &DMat4, view: &DMat4) { let f = Frustum::new(&(*proj * *view)); let p = &self.depth; p.bind(); p.m4("projectionMatrix", proj); p.f("opacity", &[1.]); for (k, i, m, c, r) in &self.list { if f.sphere(*c, *r + 2.) { p.m4("modelViewMatrix", &(*view * *m)); self.geo[k][*i].0.draw(); } } for (g, m) in self.pads() { p.m4("modelViewMatrix", &(*view * *m)); g.draw(); } let p = &self.di; p.bind(); p.m4("projectionMatrix", proj); p.m4("modelViewMatrix", view); p.f("opacity", &[1.]); for i in self.inst.iter().filter(|i| !i.d.is_empty()) { i.g.draw(); } }
}
