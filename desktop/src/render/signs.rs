//! Helységnévtáblák és autópálya-portálok (src/world/signs.ts): csak a közelben jönnek létre, saját feliratos textúrával.
use super::{bike::upload, canvas::Cv, gl::*, hud::Al, scene::Cam}; use crate::world::{build::ground_approx, mb::MB, types::s, wd::WorldData}; use glam::{DMat4, DVec3}; use glow::HasContext; use std::f64::consts::PI;
#[derive(Clone)] enum What { Town(String, bool), Gantry(usize) }
struct Up { o: DVec3, frame: Geo, faces: Vec<(Geo, glow::Texture)> }
struct It { x: f64, z: f64, r: f64, k: What, yaw: f64, up: Option<Up> }
pub struct Signs { gl: Gl, p: Prog, items: Vec<It>, n: u32 }
fn fit(g: &mut Cv, t: &str, mut z: f64, max: f64, al: Al) { loop { g.font(700., z, 4, al, true); z -= 2.; if g.width(t) <= max || z <= 12. { break; } } }
fn poly(g: &mut Cv, p: &[f64]) { g.bp(); g.mv(p[0], p[1]); for q in p[2..].chunks_exact(2) { g.ln(q[0], q[1]); } g.stroke(); }
/// fehér helységnévtábla, a végén piros áthúzással
pub fn town(t: &str, end: bool) -> Cv { let mut c = Cv::new(512, 256); c.fs("#ffffff"); c.fr(0., 0., 512., 256.); c.boxr(10., 10., 492., 236., 18., "", "#111111", 10.); fit(&mut c, t, 96., 450., Al::C); c.fs("#111111"); c.text(t, 256., 132., 0.); if end { c.ss("#c4161c"); c.lw(20.); poly(&mut c, &[24., 236., 488., 20.]); } c }
/// egyetlen hosszú név két sorba törve, hogy nagy betűvel férjen ki
fn wrap(l: &[String]) -> Vec<String> { let n = l.first().map_or(0, |t| t.chars().count()); if l.len() != 1 || n < 23 { return l.to_vec(); } let w: Vec<&str> = l[0].split(' ').collect(); let (mut k, mut c) = (0, 0); while k + 1 < w.len() && c + w[k].chars().count() < n.div_ceil(2) { c += w[k].chars().count() + 1; k += 1; } if k == 0 { l.to_vec() } else { vec![w[..k].join(" "), w[k..].join(" ")] } }
/// kék autópályatábla: útszámok, legfeljebb három sor, lábléc, nyíl
pub fn panel(lines: &[String], refs: &[String], foot: &str, arrow: &str) -> Cv {
    let mut c = Cv::new(1024, 512); c.fs("#8d9296"); c.fr(0., 0., 1024., 512.); c.boxr(6., 6., 1012., 500., 34., "#1d4f9e", "", 0.); c.boxr(20., 20., 984., 472., 26., "", "#ffffff", 9.); let mut x = 60.; let num = |r: &str| r.chars().take_while(|c| c.is_ascii_digit()).count();
    for r in refs.iter().take(3) { c.font(700., 62., 4, Al::L, true); let w = c.width(r) + 40.; let n = num(r); c.boxr(x, 44., w, 84., 14., if r.starts_with('M') { "#1d4f9e" } else if n == r.len() && (1..3).contains(&n) { "#1c7a45" } else { "#f4f4f0" }, "#ffffff", 5.); c.fs(if n >= 3 { "#111111" } else { "#ffffff" }); c.font(700., 62., 4, Al::L, true); c.text(r, x + 20., 90., 0.); x += w + 22.; }
    let top = if refs.is_empty() { 130. } else { 200. }; for (i, t) in wrap(lines).iter().take(3).enumerate() { fit(&mut c, t, 88., if arrow == "right" { 720. } else { 840. }, Al::L); c.fs("#ffffff"); c.text(t, 64., top + i as f64 * 96., 0.); } if !foot.is_empty() { c.font(700., 66., 4, Al::L, true); c.fs("#ffffff"); c.text(foot, 64., 446., 0.); }
    c.lw(34.); c.ss("#ffffff"); match arrow { "right" => { poly(&mut c, &[820., 440., 930., 300.]); poly(&mut c, &[850., 292., 944., 282., 950., 384.]); } "up" => { poly(&mut c, &[920., 450., 920., 300.]); poly(&mut c, &[864., 360., 920., 296., 976., 360.]); } _ => {} } c
}
fn tube(b: &mut MB, a: [f64; 3], c: [f64; 3], r: f64, n: usize) {
    let (a, c) = (DVec3::from(a), DVec3::from(c)); let l = (c - a).length().max(1e-9); let w = (c - a) / l; let s = w.cross(if w.y.abs() > 0.95 { DVec3::X } else { DVec3::Y }).normalize(); let t = w.cross(s); let st = b.n(); let m = n as u32 + 1; for (p, v) in [(a, 0.), (c, l)] { for k in 0..=n { let an = k as f64 / n as f64 * 6.28318; let q = s * an.cos() + t * an.sin(); let p = p + q * r; b.v(p.x, p.y, p.z, q.x, q.y, q.z, k as f64 / n as f64 * (r * 6.).max(0.3), v); } } for k in 0..n as u32 { b.t(st + k, st + k + 1, st + m + k + 1); b.t(st + k, st + m + k + 1, st + m + k); }
}
/// a kész háló a tábla irányába forgatva (a normálvektorokkal együtt, a látványprogram azokat nem forgatja)
fn geo(gl: &Gl, b: MB, yaw: f64) -> Result<Geo, String> { let mut m = b.out().ok_or("üres tábla")?; let (sn, cs) = yaw.sin_cos(); for p in m.pos.chunks_exact_mut(3) { let (x, z) = (p[0] as f64, p[2] as f64); (p[0], p[2]) = ((x * cs + z * sn) as f32, (z * cs - x * sn) as f32); } for p in m.nor.chunks_exact_mut(4) { let (x, z) = (p[0] as f64, p[2] as f64); (p[0], p[2]) = ((x * cs + z * sn).round() as i8, (z * cs - x * sn).round() as i8); } let u = glow::UNSIGNED_BYTE; Geo::new(gl, &[at("position", 3, glow::FLOAT, false, &m.pos), at("normal", 4, glow::BYTE, true, &m.nor), at("info", 4, u, false, &m.info), at("ext", 4, u, false, &m.ext), at("tint", 4, u, true, &m.col), at("uv", 2, glow::FLOAT, false, &m.uv)], &m.idx, -1) }
impl Signs {
    pub fn new(gl: &Gl, lib: &Lib, w: &WorldData) -> Result<Self, String> { let mut o = Signs { gl: gl.clone(), p: lib.get("sign")?, items: vec![], n: 0 }; o.world(w); Ok(o) }
    /// másik világ tábláinak helye
    pub fn world(&mut self, w: &WorldData) {
        self.clear(); self.items.clear(); self.n = 0; if let Some(e) = &w.ext { let (pk, py, pa) = (&e.a["pk"], &e.a["py"], &e.a["pa"]); let t = &e.meta["texts"]; for i in 0..pk.len() { let k = pk.get(i) as i32; if k != 10 && k != 38 { continue; } self.items.push(It { x: w.ext_d.px[i] as f64, z: w.ext_d.pz[i] as f64, r: 380., yaw: py.get(i) / 10000., k: What::Town(t[pa.get(i) as usize].as_str().unwrap_or("Pécel").into(), k == 38), up: None }); } }
        for (i, q) in w.gantry.iter().enumerate() { self.items.push(It { x: q.x, z: q.z, r: 1100., yaw: q.y + PI, k: What::Gantry(i), up: None }); }
    }
    fn clear(&mut self) { for i in &mut self.items { Self::drop(&self.gl, i); } }
    fn drop(gl: &Gl, i: &mut It) { if let Some(u) = i.up.take() { for f in u.faces { unsafe { gl.delete_texture(f.1); } } } }
    pub fn count(&self) -> (usize, usize) { (self.items.iter().filter(|i| i.up.is_some()).count(), self.items.len()) }
    fn face(&self, c: Cv, w: f64, h: f64, [x, y, z]: [f64; 3], yaw: f64) -> Result<(Geo, glow::Texture), String> { let mut b = MB::new(); let (w, h) = (w / 2., h / 2.); b.m1(0).quad([x - w, y - h, z, x + w, y - h, z, x + w, y + h, z, x - w, y + h, z], [0., 0., 1.], [0., 1., 1., 0.]); Ok((geo(&self.gl, b, yaw)?, upload(&self.gl, c.m.width() as i32, c.m.height() as i32, c.m.data())?)) }
    fn make(&self, w: &WorldData, i: &It) -> Result<Up, String> {
        let mut b = MB::new(); match &i.k {
            What::Town(t, end) => { b.m1(s::PLASTER).tint(176., 180., 184.); for x in [-0.62, 0.62] { tube(&mut b, [x, -0.3, 0.], [x, 2.5, 0.], 0.035, 8); } b.boxx(0., 1.6, -0.01, 0.8, 2.4, 0.012, 1., 0., 1., true, true); Ok(Up { o: DVec3::new(i.x, ground_approx(w, i.x, i.z), i.z), frame: geo(&self.gl, b, i.yaw)?, faces: vec![self.face(town(t, *end), 1.56, 0.78, [0., 2., 0.05], i.yaw)?] }) }
            What::Gantry(k) => {
                let q = &w.gantry[*k]; let (l, r) = (q.wl + 1.3, q.wr + 1.3); let (pw, ph, y0) = (5.6, 2.8, 5.7); b.tint(178., 182., 186.); for x in [l, -r] { b.m1(s::PLASTER).bx(x, -0.6, 0., 0.17, 7.6, 0.17, 1., 0.); b.m1(s::CONCWALL).bx(x, -0.8, 0., 0.4, 0.35, 0.4, 1., 0.); } b.m1(s::PLASTER); for (y, z) in [(6.4, -0.3), (7.4, -0.3), (6.4, 0.25), (7.4, 0.25)] { tube(&mut b, [-r, y, z], [l, y, z], 0.055, 6); }
                let n = (l + r).round() as usize; for i in 0..n { let x = |i: usize| -r + (l + r) * i as f64 / n as f64; let (y, v) = if i % 2 == 1 { (6.4, 7.4) } else { (7.4, 6.4) }; for z in [0.25, -0.3] { tube(&mut b, [x(i), y, z], [x(i + 1), v, z], 0.028, 4); } }
                let mut faces = vec![]; let cx = -q.wr + pw / 2. + 0.2; let y = y0 + ph / 2.; b.boxx(cx, y0, 0.33, pw / 2., y0 + ph, 0.03, 1., 0., 1., true, true); let d = if q.d.is_empty() { vec![if q.j.is_empty() { "Kijárat".into() } else { q.j.clone() }] } else { q.d.clone() }; faces.push(self.face(if q.k == 1 { panel(&d, &q.r, "500 m", "") } else { panel(&d, &q.r, "", "right") }, pw, ph, [cx, y, 0.37], i.yaw)?);
                if l + r > 15. { let c2 = cx + pw + 0.5; b.boxx(c2, y0, 0.33, pw / 2., y0 + ph, 0.03, 1., 0., 1., true, true); let o: Vec<String> = Some(q.own.clone()).filter(|t| !t.is_empty()).into_iter().collect(); faces.push(self.face(panel(&[if q.own == "M0" { "Budapest – körgyűrű" } else { "Egyenesen tovább" }.into()], &o, "", "up"), pw, ph, [c2, y, 0.37], i.yaw)?); } Ok(Up { o: DVec3::new(q.x, q.h, q.z), frame: geo(&self.gl, b, i.yaw)?, faces })
            }
        }
    }
    /// a közelbe érő táblák elkészítése (képkockánként legfeljebb egy), a távoliak törlése
    pub fn update(&mut self, w: &WorldData, p: DVec3) { self.n += 1; if self.n % 8 != 1 { return; } let mut best = None; for (k, i) in self.items.iter_mut().enumerate() { let d = (i.x - p.x).hypot(i.z - p.z); if i.up.is_some() { if d > i.r * 1.2 { Self::drop(&self.gl, i); } } else if d < i.r && best.is_none_or(|b: (f64, usize)| d < b.0) { best = Some((d, k)); } } if let Some((_, k)) = best { match self.make(w, &self.items[k]) { Ok(u) => { self.items[k].up = Some(u); self.n -= 1; } Err(e) => { eprintln!("tábla hiba: {e}"); self.items.remove(k); } } } }
    fn seen(&self, f: &Frustum) -> impl Iterator<Item = &Up> { self.items.iter().filter_map(|i| i.up.as_ref()).filter(move |u| f.sphere(u.o + DVec3::Y * 4., 16.)) }
    /// tartók (a házak látványprogramjával, már bekapcsolva), majd a feliratok
    pub fn draw(&self, build: &Prog, cam: &Cam, common: impl Fn(&Prog)) { let f = Frustum::new(&(cam.proj * cam.view)); let l: Vec<&Up> = self.seen(&f).collect(); if l.is_empty() { return; } let place = |p: &Prog, o: DVec3| { let m = DMat4::from_translation(o); p.m4("modelMatrix", &m); p.m4("modelViewMatrix", &(cam.view * m)); }; for u in &l { place(build, u.o); u.frame.draw(); } common(&self.p); self.p.i("tS", &[10]); for u in &l { place(&self.p, u.o); for (g, t) in &u.faces { unsafe { self.gl.active_texture(glow::TEXTURE10); self.gl.bind_texture(glow::TEXTURE_2D, Some(*t)); } g.draw(); } } }
    pub fn shadow(&self, p: &Prog, proj: &DMat4, view: &DMat4) { for u in self.seen(&Frustum::new(&(*proj * *view))) { p.m4("modelViewMatrix", &(*view * DMat4::from_translation(u.o))); u.frame.draw(); } }
}
