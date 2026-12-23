//! OpenGL-segédek: látványprogramok a kimentett listából, hálók, közös változók.
use glam::{DMat3, DMat4, DVec3}; use glow::HasContext; use serde_json::Value as J; use std::collections::HashMap; pub use std::rc::Rc; pub type Gl = Rc<glow::Context>;
/// rögzített attribútumhelyek (egy programban ezek közül csak egymást nem fedők fordulnak elő)
const LOC: [(&str, u32); 23] = [("iC", 9), ("iK", 10), ("position", 0), ("normal", 1), ("uv", 2), ("auv", 2), ("info", 3), ("acol", 3), ("ext", 4), ("amr", 4), ("tint", 5), ("w1", 6), ("w2", 7), ("iP", 8), ("iQ", 9), ("iA", 10), ("iB", 11), ("instanceMatrix", 8), ("iCol", 12), ("iLit", 13), ("skinIndex", 12), ("skinWeight", 13), ("aux", 14)];
pub fn loc(n: &str) -> u32 { LOC.iter().find(|l| l.0 == n).map(|l| l.1).unwrap_or(15) }
pub struct Prog { gl: Gl, pub p: glow::Program, u: HashMap<String, glow::UniformLocation>, pub name: String }
impl Prog {
    pub fn new(gl: &Gl, name: &str, vs: &str, fs: &str, attrs: &[&str]) -> Result<Prog, String> { unsafe {
        let p = gl.create_program()?; for (ty, s) in [(glow::VERTEX_SHADER, vs), (glow::FRAGMENT_SHADER, fs)] { let h = gl.create_shader(ty)?; gl.shader_source(h, s); gl.compile_shader(h); if !gl.get_shader_compile_status(h) { return Err(format!("{name}: {}", gl.get_shader_info_log(h))); } gl.attach_shader(p, h); gl.delete_shader(h); } for a in attrs { gl.bind_attrib_location(p, loc(a), a); } gl.link_program(p); if !gl.get_program_link_status(p) { return Err(format!("{name}: {}", gl.get_program_info_log(p))); }
        let u = (0..gl.get_active_uniforms(p)).filter_map(|i| { let n = gl.get_active_uniform(p, i)?.name; Some((n.clone(), gl.get_uniform_location(p, &n)?)) }).collect(); Ok(Prog { gl: gl.clone(), p, u, name: name.into() })
    } }
    pub fn bind(&self) { unsafe { self.gl.use_program(Some(self.p)); } }
    pub fn has(&self, n: &str) -> bool { self.u.contains_key(n) }
    pub fn f(&self, n: &str, v: &[f32]) { if let Some(l) = self.u.get(n) { unsafe { match v.len() { 1 => self.gl.uniform_1_f32(Some(l), v[0]), 2 => self.gl.uniform_2_f32_slice(Some(l), v), 3 => self.gl.uniform_3_f32_slice(Some(l), v), _ => self.gl.uniform_4_f32_slice(Some(l), v) } } } }
    pub fn v3s(&self, n: &str, v: &[f32]) { if let Some(l) = self.u.get(n) { unsafe { self.gl.uniform_3_f32_slice(Some(l), v) } } }
    pub fn v4s(&self, n: &str, v: &[f32]) { if let Some(l) = self.u.get(n) { unsafe { self.gl.uniform_4_f32_slice(Some(l), v) } } }
    pub fn v3(&self, n: &str, v: DVec3) { self.f(n, &v.as_vec3().to_array()); }
    pub fn i(&self, n: &str, v: &[i32]) { if let Some(l) = self.u.get(n) { unsafe { self.gl.uniform_1_i32_slice(Some(l), v) } } }
    pub fn m4(&self, n: &str, m: &DMat4) { self.m4s(n, &m.as_mat4().to_cols_array()); }
    pub fn m3(&self, n: &str, m: &DMat3) { if let Some(l) = self.u.get(n) { unsafe { self.gl.uniform_matrix_3_f32_slice(Some(l), false, &m.as_mat3().to_cols_array()) } } }
    pub fn m4s(&self, n: &str, m: &[f32]) { if let Some(l) = self.u.get(n) { unsafe { self.gl.uniform_matrix_4_f32_slice(Some(l), false, m) } } }
}
/// a webes játékból kimentett programok, igény szerint fordítva
pub struct Lib { gl: Gl, l: Vec<J>, names: HashMap<String, usize> }
impl Lib {
    pub fn new(gl: &Gl) -> Self { let l: Vec<J> = serde_json::from_str(include_str!("programok.json")).unwrap(); let mut names = HashMap::new(); for (i, q) in l.iter().enumerate() { let n = q["name"].as_str().unwrap_or(""); let has = |k: &str| q["uniforms"].as_array().unwrap().iter().any(|u| u[0] == k); let n = if n.is_empty() && has("uDam") { "post" } else if n.is_empty() && has("uF") { "down" } else if n.is_empty() && has("uPx") { "up" } else { n }; if !n.is_empty() { names.entry(n.to_string()).or_insert(i); } } Lib { gl: gl.clone(), l, names } }
    pub fn at(&self, i: usize) -> Result<Prog, String> { self.at_with(i, |f| f.to_string()) }
    /// mint az `at`, de a képpontprogram szövege módosítható
    pub fn at_with(&self, i: usize, f: impl Fn(&str) -> String) -> Result<Prog, String> { let q = &self.l[i]; let a: Vec<&str> = q["attrs"].as_array().unwrap().iter().filter_map(|a| a[0].as_str()).collect(); Prog::new(&self.gl, &format!("{i} {}", q["name"].as_str().unwrap_or("")), q["vs"].as_str().unwrap(), &f(q["fs"].as_str().unwrap()), &a) }
    pub fn get(&self, n: &str) -> Result<Prog, String> { self.at(*self.names.get(n).ok_or(format!("nincs ilyen látványprogram: {n}"))?) }
}
/// egy csúcsadat: név, elemszám, típus, normalizált, példányonkénti
pub struct At<'a> { pub n: &'a str, pub c: i32, pub ty: u32, pub norm: bool, pub inst: bool, pub d: &'a [u8] }
pub fn bytes<T: Copy>(v: &[T]) -> &[u8] { unsafe { std::slice::from_raw_parts(v.as_ptr() as *const u8, std::mem::size_of_val(v)) } }
pub fn at<'a, T: Copy>(n: &'a str, c: i32, ty: u32, norm: bool, d: &'a [T]) -> At<'a> { At { n, c, ty, norm, inst: false, d: bytes(d) } }
pub struct Geo { gl: Gl, pub vao: glow::VertexArray, pub bufs: Vec<glow::Buffer>, pub n: i32, ity: u32, pub inst: i32 }
impl Geo {
    pub fn new(gl: &Gl, a: &[At], idx: &[u32], inst: i32) -> Result<Geo, String> { unsafe {
        let vao = gl.create_vertex_array()?; gl.bind_vertex_array(Some(vao)); let mut bufs = vec![]; let mut nv = 0; for q in a { let b = gl.create_buffer()?; gl.bind_buffer(glow::ARRAY_BUFFER, Some(b)); gl.buffer_data_u8_slice(glow::ARRAY_BUFFER, q.d, glow::STATIC_DRAW); let l = loc(q.n); gl.enable_vertex_attrib_array(l); gl.vertex_attrib_pointer_f32(l, q.c, q.ty, q.norm, 0, 0); if q.inst { gl.vertex_attrib_divisor(l, 1); } if q.n == "position" { nv = q.d.len() / 12; } bufs.push(b); }
        let b = gl.create_buffer()?; gl.bind_buffer(glow::ELEMENT_ARRAY_BUFFER, Some(b)); let ity = if nv < 65536 { let s: Vec<u16> = idx.iter().map(|v| *v as u16).collect(); gl.buffer_data_u8_slice(glow::ELEMENT_ARRAY_BUFFER, bytes(&s), glow::STATIC_DRAW); glow::UNSIGNED_SHORT } else { gl.buffer_data_u8_slice(glow::ELEMENT_ARRAY_BUFFER, bytes(idx), glow::STATIC_DRAW); glow::UNSIGNED_INT }; bufs.push(b); gl.bind_vertex_array(None); Ok(Geo { gl: gl.clone(), vao, bufs, n: idx.len() as i32, ity, inst })
    } }
    pub fn draw(&self) { unsafe { self.gl.bind_vertex_array(Some(self.vao)); if self.inst > 0 { self.gl.draw_elements_instanced(glow::TRIANGLES, self.n, self.ity, 0, self.inst); } else if self.inst < 0 { self.gl.draw_elements(glow::TRIANGLES, self.n, self.ity, 0); } } }
}
impl Drop for Geo { fn drop(&mut self) { unsafe { self.gl.delete_vertex_array(self.vao); for b in &self.bufs { self.gl.delete_buffer(*b); } } } }
/// fordított mélységű vetítés (közel = 1, távol = 0), mint a webes változatban
pub fn persp(fov: f64, aspect: f64, near: f64, far: f64) -> DMat4 { let t = 1. / (fov.to_radians() / 2.).tan(); DMat4::from_cols_array(&[t / aspect, 0., 0., 0., 0., t, 0., 0., 0., 0., near / (far - near), -1., 0., 0., far * near / (far - near), 0.]) }
pub fn ortho(h: f64, near: f64, far: f64) -> DMat4 { let d = 1. / (far - near); DMat4::from_cols_array(&[1. / h, 0., 0., 0., 0., 1. / h, 0., 0., 0., 0., d, 0., 0., 0., far * d, 1.]) }
/// látógúla-síkok; a távoli sík nélkül
#[derive(Clone, Copy, Debug)] pub struct Frustum([(DVec3, f64); 4]);
impl Frustum { pub fn new(pv: &DMat4) -> Self { let r = |i| pv.row(i); let w = r(3); Frustum([w + r(0), w - r(0), w + r(1), w - r(1)].map(|p| { let l = p.truncate().length(); (p.truncate() / l, p.w / l) })) } pub fn sphere(&self, c: DVec3, r: f64) -> bool { self.0.iter().all(|(n, d)| n.dot(c) + d > -r) } }
