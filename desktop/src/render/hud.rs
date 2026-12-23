//! Kétdimenziós felület: szöveg és alakzatok rajzolása képre, majd a képernyőre (a webes HUD első, egyszerű natív megfelelője).
use super::gl::*; use crate::world::bundle::data_dir; use glow::HasContext; use tiny_skia::{Color, FillRule, Paint, PathBuilder, Pixmap, Rect, Stroke, Transform}; use ttf_parser::{Face, OutlineBuilder, Tag};
pub struct Font(Vec<u8>);
struct Pen { b: PathBuilder, x: f32, y: f32, k: f32 }
impl OutlineBuilder for Pen {
    fn move_to(&mut self, x: f32, y: f32) { self.b.move_to(self.x + x * self.k, self.y - y * self.k); } fn line_to(&mut self, x: f32, y: f32) { self.b.line_to(self.x + x * self.k, self.y - y * self.k); }
    fn quad_to(&mut self, a: f32, b: f32, x: f32, y: f32) { self.b.quad_to(self.x + a * self.k, self.y - b * self.k, self.x + x * self.k, self.y - y * self.k); } fn curve_to(&mut self, a: f32, b: f32, c: f32, d: f32, x: f32, y: f32) { self.b.cubic_to(self.x + a * self.k, self.y - b * self.k, self.x + c * self.k, self.y - d * self.k, self.x + x * self.k, self.y - y * self.k); } fn close(&mut self) { self.b.close(); }
}
#[derive(Clone, Copy, PartialEq)] pub enum Al { L, C, R }
pub fn rgb(v: u32, a: f32) -> Color { let q = |s: u32| ((v >> s) & 255) as f32 / 255.; Color::from_rgba(q(16), q(8), q(0), a).unwrap() }
fn paint(c: Color) -> Paint<'static> { let mut p = Paint::default(); p.set_color(c); p.anti_alias = true; p }
impl Font {
    pub fn load() -> Result<Self, String> { let p = data_dir().join("fonts/UbuntuSans.ttf"); std::fs::read(&p).map(Font).map_err(|e| format!("{}: {e}", p.display())) }
    /// szöveg az alapvonalra; visszaadja a szélességet
    pub fn text(&self, m: &mut Pixmap, s: &str, x: f32, y: f32, size: f32, w: f32, al: Al, c: Color) -> f32 {
        let Ok(mut f) = Face::parse(&self.0, 0) else { return 0. }; f.set_variation(Tag::from_bytes(b"wght"), w); let k = size / f.units_per_em() as f32; let g = super::canvas::run(&f, s); let wd: f32 = g.iter().map(|g| g.1 as f32 * k).sum(); let mut p = Pen { b: PathBuilder::new(), x: x - match al { Al::L => 0., Al::C => wd / 2., Al::R => wd }, y, k };
        for (i, a) in g { f.outline_glyph(i, &mut p); p.x += a as f32 * k; } if let Some(q) = p.b.finish() { m.fill_path(&q, &paint(c), FillRule::Winding, Transform::identity(), None); } wd
    }
}
pub fn round(m: &mut Pixmap, x: f32, y: f32, w: f32, h: f32, r: f32, c: Color) { let mut b = PathBuilder::new(); let k = r * 0.4477; b.move_to(x + r, y); b.line_to(x + w - r, y); b.cubic_to(x + w - k, y, x + w, y + k, x + w, y + r); b.line_to(x + w, y + h - r); b.cubic_to(x + w, y + h - k, x + w - k, y + h, x + w - r, y + h); b.line_to(x + r, y + h); b.cubic_to(x + k, y + h, x, y + h - k, x, y + h - r); b.line_to(x, y + r); b.cubic_to(x, y + k, x + k, y, x + r, y); b.close(); if let Some(p) = b.finish() { m.fill_path(&p, &paint(c), FillRule::Winding, Transform::identity(), None); } }
pub fn rect(m: &mut Pixmap, x: f32, y: f32, w: f32, h: f32, c: Color) { if let Some(r) = Rect::from_xywh(x, y, w.max(0.01), h.max(0.01)) { m.fill_rect(r, &paint(c), Transform::identity(), None); } }
/// körív a mutatóhoz (fok, 0 = jobbra, óramutató szerint)
pub fn arc(m: &mut Pixmap, x: f32, y: f32, r: f32, a: f32, b: f32, w: f32, c: Color) { let n = ((b - a).abs() / 4.).ceil().max(1.) as i32; let mut p = PathBuilder::new(); for i in 0..=n { let t = (a + (b - a) * i as f32 / n as f32).to_radians(); let q = (x + r * t.cos(), y + r * t.sin()); if i == 0 { p.move_to(q.0, q.1); } else { p.line_to(q.0, q.1); } } if let Some(p) = p.finish() { m.stroke_path(&p, &paint(c), &Stroke { width: w, ..Stroke::default() }, Transform::identity(), None); } }
/// egy kép a képernyőn; csak változáskor kell újra feltölteni
pub struct Sprite { t: Option<(glow::Texture, i32, i32)> }
/// lekerekített, árnyékolt kép (a webes .muszer stílusa); a textúra lineáris színt ad, ezért vissza kell alakítani
const GAUGE: &str = "#version 430 core\nin vec2 vU; uniform sampler2D tA; uniform vec4 uQ; uniform vec2 uS; out vec4 o; float bx(vec2 p,vec2 b,float r){ vec2 q=abs(p)-b+r; return length(max(q,0.))+min(max(q.x,q.y),0.)-r; } void main(){ vec2 s=uQ.xy, p=vU*(s+2.*uQ.w)-uQ.w-s*.5; float a=clamp(.5-bx(p,s*.5,uQ.z),0.,1.); vec3 c=texture(tA,p/s+.5).rgb; c=mix(c*12.92,1.055*pow(max(c,0.),vec3(1./2.4))-.055,step(.0031308,c)); float h=.5*(1.-smoothstep(-2.,2.,bx(p-vec2(0.,uS.y),s*.5,uQ.z)/uS.x)); o=vec4(c*a,a+(1.-a)*h); }";
pub struct Hud { gl: Gl, p: Prog, pg: Prog, tri: Geo, pub font: Font, pub s: Vec<Sprite> }
impl Hud {
    pub fn new(gl: &Gl, n: usize) -> Result<Self, String> {
        let p = Prog::new(gl, "felület", "#version 430 core\nin vec3 position; in vec2 uv; uniform vec4 uR; out vec2 vU; void main(){ vU=uv; gl_Position=vec4(uR.xy+uv*uR.zw,1.,1.); }", "#version 430 core\nin vec2 vU; uniform sampler2D tA; uniform float uA; out vec4 o; void main(){ o=texture(tA,vU)*uA; }", &["position", "uv"])?;
        let pg = Prog::new(gl, "műszer", "#version 430 core\nin vec3 position; in vec2 uv; uniform vec4 uR; out vec2 vU; void main(){ vU=uv; gl_Position=vec4(uR.xy+uv*uR.zw,1.,1.); }", GAUGE, &["position", "uv"])?;
        let tri = Geo::new(gl, &[at("position", 3, glow::FLOAT, false, &[0f32; 12]), at("uv", 2, glow::FLOAT, false, &[0f32, 0., 1., 0., 1., 1., 0., 1.])], &[0, 1, 2, 0, 2, 3], -1)?; Ok(Hud { gl: gl.clone(), p, pg, tri, font: Font::load()?, s: (0..n).map(|_| Sprite { t: None }).collect() })
    }
    pub fn set(&mut self, i: usize, m: Option<&Pixmap>) -> Result<(), String> { let gl = &self.gl; let s = &mut self.s[i]; let t2 = glow::TEXTURE_2D; let Some(m) = m else { if let Some(t) = s.t.take() { unsafe { gl.delete_texture(t.0); } } return Ok(()); }; let (w, h) = (m.width() as i32, m.height() as i32); unsafe { gl.active_texture(glow::TEXTURE0); if s.t.is_none_or(|t| (t.1, t.2) != (w, h)) { if let Some(t) = s.t.take() { gl.delete_texture(t.0); } let t = gl.create_texture()?; gl.bind_texture(t2, Some(t)); gl.tex_storage_2d(t2, 1, glow::RGBA8, w, h); for (k, v) in [(glow::TEXTURE_MIN_FILTER, glow::LINEAR), (glow::TEXTURE_MAG_FILTER, glow::LINEAR), (glow::TEXTURE_WRAP_S, glow::CLAMP_TO_EDGE), (glow::TEXTURE_WRAP_T, glow::CLAMP_TO_EDGE)] { gl.tex_parameter_i32(t2, k, v as i32); } s.t = Some((t, w, h)); } gl.bind_texture(t2, Some(s.t.unwrap().0)); gl.tex_sub_image_2d(t2, 0, 0, 0, w, h, glow::RGBA, glow::UNSIGNED_BYTE, glow::PixelUnpackData::Slice(Some(m.data()))); } Ok(()) }
    /// az élő műszerfal a képernyőn: bal felső sarok, szélesség és magasság képpontban, k = méretarány
    pub fn gauge(&self, t: glow::Texture, x: f32, y: f32, w: f32, h: f32, k: f32, sw: i32, sh: i32) { let m = 24. * k; let gl = &self.gl; let (sw, sh) = (sw as f32, sh as f32); unsafe { gl.disable(glow::DEPTH_TEST); gl.disable(glow::CULL_FACE); gl.enable(glow::BLEND); gl.blend_func(glow::ONE, glow::ONE_MINUS_SRC_ALPHA); gl.active_texture(glow::TEXTURE0); gl.bind_texture(glow::TEXTURE_2D, Some(t)); } let p = &self.pg; p.bind(); p.i("tA", &[0]); p.f("uQ", &[w, h, 11.2 * k, m]); p.f("uS", &[8. * k, 3. * k]); p.f("uR", &[(x - m) / sw * 2. - 1., 1. - (y - m) / sh * 2., (w + 2. * m) / sw * 2., -(h + 2. * m) / sh * 2.]); self.tri.draw(); unsafe { gl.disable(glow::BLEND); } }
    /// kirajzolás a bal felső sarkával (képpont) a megadott méretű képernyőre
    pub fn size(&self, i: usize) -> Option<(i32, i32)> { self.s[i].t.map(|t| (t.1, t.2)) }
    pub fn draw(&self, i: usize, x: f32, y: f32, sw: i32, sh: i32) { if let Some((w, h)) = self.size(i) { self.draw_to(i, x.round(), y.round(), w as f32, h as f32, sw, sh); } }
    /// réteg adott helyre és méretre (nyújtva is)
    pub fn draw_to(&self, i: usize, x: f32, y: f32, w: f32, h: f32, sw: i32, sh: i32) { self.put(i, x, y, w, h, 1., sw, sh); }
    /// áttűnő réteg eredeti méretben
    pub fn draw_a(&self, i: usize, x: f32, y: f32, a: f32, sw: i32, sh: i32) { if let Some((w, h)) = self.size(i) { self.put(i, x, y, w as f32, h as f32, a, sw, sh); } }
    #[allow(clippy::too_many_arguments)] fn put(&self, i: usize, x: f32, y: f32, w: f32, h: f32, a: f32, sw: i32, sh: i32) { let Some((t, _, _)) = self.s[i].t else { return }; let gl = &self.gl; let (sw, sh) = (sw as f32, sh as f32); unsafe { gl.disable(glow::DEPTH_TEST); gl.disable(glow::CULL_FACE); gl.enable(glow::BLEND); gl.blend_func(glow::ONE, glow::ONE_MINUS_SRC_ALPHA); gl.active_texture(glow::TEXTURE0); gl.bind_texture(glow::TEXTURE_2D, Some(t)); } self.p.bind(); self.p.i("tA", &[0]); self.p.f("uA", &[a]); self.p.f("uR", &[x / sw * 2. - 1., 1. - y / sh * 2., w / sw * 2., -h / sh * 2.]); self.tri.draw(); unsafe { gl.disable(glow::BLEND); } }
}
