//! Nagy térkép teleportálással (src/ui/map.ts): domborzat és területhasználat, épületek, utak, feliratok; húzható, nagyítható.
//! A rajz külön szálon, vízszintes sávokban készül; húzás és nagyítás közben a kész kép csúszik, a friss alá érkezik.
use super::hud::{rect, rgb, round, Al, Font, Hud}; use crate::world::wd::{num, WorldData}; use glam::DVec3; use rayon::prelude::*; use std::{collections::HashMap, sync::{mpsc::{channel, Receiver, Sender}, Arc}}; use tiny_skia::{FillRule, FilterQuality, LineCap, LineJoin, Paint, PathBuilder, Pixmap, PixmapMut, PixmapPaint, Stroke, Transform};
const LUC: [u32; 12] = [0x53634a, 0x5d6e4d, 0x38503a, 0x6b6353, 0x6d6d49, 0x77704f, 0x6d6c68, 0x66645f, 0x33566f, 0x5b5f5c, 0x5b5f5c, 0x5b5f5c];
/// útosztály: szélesség (m), szín
pub const ROAD: [(f64, u32); 13] = [(17.0, 0x5b8fd8), (15.0, 0x5b8fd8), (11.0, 0xe6b34a), (10.0, 0xe8d38a), (9.0, 0xf1efe6), (7.0, 0xd6d9dc), (7.0, 0xd6d9dc), (6.4, 0xd6d9dc), (5.0, 0xb9bec3), (3.0, 0x9a8f78), (2.0, 0x8b8f86), (2.0, 0x8b8f86), (2.0, 0x8b8f86)];
/// ismert helyek a gyors ugráshoz (src/ui/ui.ts PLACES)
pub const HELY: [(&str, f64, f64, f64); 6] = [("Kossuth tér", -82., 90., 0.), ("Buszvégállomás", 100., 1300., 0.), ("M0 autóút", -2884., -1868., 0.9), ("Kistarcsa", -5872., -6164., 0.), ("Isaszeg", 4513., -4563., 0.), ("Maglód", 1325., 4930., 0.)];
/// ennyivel nagyobb a kész kép a képernyőnél, hogy húzáskor ne legyen üres a széle
const PAD: f64 = 1.25;
/// egy rajz kérése: nézet (x, z, méter/képpont), képméret, felület nagyítása, saját hely és irány
struct Job { w: Arc<WorldData>, v: [f64; 3], s: (u32, u32), k: f32, me: DVec3, dir: DVec3 }
enum Done { Ground(Pixmap, [f64; 4]), Map(Pixmap, [f64; 3]) }
pub struct MapView { pub on: bool, pub x: f64, pub z: f64, /** méter képpontonként */ pub m: f64, pub dirty: bool, io: Option<(Sender<Job>, Receiver<Done>)>, wait: usize, /** a látható kész kép nézete */ shown: Option<[f64; 3]>, /** az áttekintő háttér helye a világban */ under: Option<[f64; 4]>, top: Option<(String, f64, i32, i32)> }
impl Default for MapView { fn default() -> Self { MapView { on: false, x: 0., z: 0., m: 2., dirty: true, io: None, wait: 0, shown: None, under: None, top: None } } }
/// a rajzoló szál: mindig csak a legutóbbi kérést készíti el
fn worker(rx: Receiver<Job>, tx: Sender<Done>) {
    let Ok(f) = Font::load() else { return }; let mut bg: Option<(Arc<WorldData>, Pixmap)> = None;
    while let Ok(mut j) = rx.recv() {
        while let Ok(q) = rx.try_recv() { j = q; }
        if bg.as_ref().is_none_or(|b| !Arc::ptr_eq(&b.0, &j.w)) { let Some(p) = MapView::ground(&j.w) else { return }; let m = &j.w.meta; let r = [m.x0, m.z0, m.ncx as f64 * m.chunk, m.ncz as f64 * m.chunk]; if tx.send(Done::Ground(p.clone(), r)).is_err() { return; } bg = Some((j.w.clone(), p)); }
        let Some(p) = sheet(&j, &bg.as_ref().unwrap().1, &f) else { return }; if tx.send(Done::Map(p, j.v)).is_err() { return; }
    }
}
impl MapView {
    pub fn open(&mut self, p: DVec3) { self.on = true; self.x = p.x; self.z = p.z; self.dirty = true; }
    pub fn pan(&mut self, dx: f64, dy: f64) { if dx != 0. || dy != 0. { self.x += dx * self.m; self.z += dy * self.m; self.dirty = true; } }
    /// nagyítás egy képpont körül (a kép közepétől mérve)
    pub fn zoom(&mut self, f: f64, px: f64, py: f64) { let o = self.m; self.m = (o * f).clamp(0.3, 26.); self.x += px * (o - self.m); self.z += py * (o - self.m); self.dirty = true; }
    pub fn idle(&self) -> bool { self.wait == 0 }
    /// a látható rajz pontosan a mostani nézetet mutatja
    pub fn fresh(&self) -> bool { !self.dirty && self.wait == 0 && self.shown == Some([self.x, self.z, self.m]) }
    pub fn at(&self, px: f64, py: f64) -> (f64, f64) { (self.x + px * self.m, self.z + py * self.m) }
    fn ground(w: &WorldData) -> Option<Pixmap> { let m = &w.meta; let (sx, sz) = (m.ncx as f64 * m.chunk, m.ncz as f64 * m.chunk); let n = 680u32; let h = (n as f64 * sz / sx).round() as u32; let mut p = Pixmap::new(n, h)?; for (k, q) in p.data_mut().chunks_exact_mut(4).enumerate() { let (i, j) = (k as u32 % n, k as u32 / n); let (x, z) = (m.x0 + (i as f64 + 0.5) / n as f64 * sx, m.z0 + (j as f64 + 0.5) / h as f64 * sz); let c = LUC[(((w.landuse)(x, z)).max(0) as usize).min(23) % 12 * (((w.landuse)(x, z)) < 12) as usize]; let s = (w.dem)(x - 25., z - 25.) - (w.dem)(x + 25., z + 25.); let l = (1. + s * 0.035).clamp(0.72, 1.3); for u in 0..3 { q[u] = (((c >> (16 - 8 * u)) & 255) as f64 * l).min(255.) as u8; } q[3] = 255; } Some(p) }
    /// képkockánként: új rajz kérése, ha a nézet változott, és a kész rajzok feltöltése
    pub fn tick(&mut self, w: &Arc<WorldData>, hud: &mut Hud, sw: i32, sh: i32, k: f32, me: DVec3, dir: DVec3, hint: &str) -> Result<(), String> {
        let io = self.io.get_or_insert_with(|| { let (tx, r) = channel(); let (t, rx) = channel(); std::thread::spawn(move || worker(r, t)); (tx, rx) });
        while let Ok(d) = io.1.try_recv() { match d { Done::Ground(p, r) => { hud.set(6, Some(&p))?; self.under = Some(r); self.shown = None; } Done::Map(p, v) => { hud.set(3, Some(&p))?; self.shown = Some(v); self.wait = 0; } } }
        if self.dirty && self.wait == 0 { let s = |v: i32| (v as f64 * PAD) as u32; if io.0.send(Job { w: w.clone(), v: [self.x, self.z, self.m], s: (s(sw), s(sh)), k, me, dir }).is_ok() { self.wait = 1; self.dirty = false; } }
        let key = (hint.to_string(), self.m, sw, sh); if self.top.as_ref() != Some(&key) { self.labels(hud, sw, k, hint)?; self.top = Some(key); } Ok(())
    }
    /// a kész rétegek a képernyőre: áttekintő háttér, részletes térkép, célkereszt, fejléc, lépték
    pub fn show(&self, hud: &Hud, w: i32, h: i32, k: f32) {
        let (hw, hh, m) = (w as f64 / 2., h as f64 / 2., self.m); let at = |i: usize, x0: f64, z0: f64, a: f64, b: f64| hud.draw_to(i, ((x0 - self.x) / m + hw) as f32, ((z0 - self.z) / m + hh) as f32, (a / m) as f32, (b / m) as f32, w, h);
        if let Some(r) = self.under { at(6, r[0], r[1], r[2], r[3]); }
        if let (Some(v), Some((a, b))) = (self.shown, hud.size(3)) { let (a, b) = (a as f64 * v[2], b as f64 * v[2]); if v == [self.x, self.z, m] { hud.draw(3, ((w - (a / m).round() as i32) / 2) as f32, ((h - (b / m).round() as i32) / 2) as f32, w, h); } else { at(3, v[0] - a / 2., v[1] - b / 2., a, b); } }
        if let Some((a, b)) = hud.size(8) { hud.draw(8, ((w - a) / 2) as f32, ((h - b) / 2) as f32, w, h); } hud.draw(7, 0., 0., w, h); if let Some((a, b)) = hud.size(9) { hud.draw(9, (w - a) as f32, (h - b) as f32, w, h); } let _ = k;
    }
    fn labels(&self, hud: &mut Hud, sw: i32, k: f32, hint: &str) -> Result<(), String> {
        let white = rgb(0xffffff, 1.); let new = |a: f32, b: f32| Pixmap::new(a.ceil().max(1.) as u32, b.ceil().max(1.) as u32).ok_or("térkép".to_string());
        let mut p = new(sw as f32, 58. * k)?; p.fill(rgb(0x003a70, 0.94)); hud.font.text(&mut p, hint, 24. * k, 38. * k, 24. * k, 550., Al::L, white); hud.set(7, Some(&p))?;
        let mut p = new(48. * k, 48. * k)?; let dark = rgb(0x101418, 0.8); let (cx, cy) = (24. * k, 24. * k); for (a, b, c, d) in [(cx - 22. * k, cy - 1.5 * k, 14. * k, 3. * k), (cx + 8. * k, cy - 1.5 * k, 14. * k, 3. * k), (cx - 1.5 * k, cy - 22. * k, 3. * k, 14. * k), (cx - 1.5 * k, cy + 8. * k, 3. * k, 14. * k)] { rect(&mut p, a - k, b - k, c + 2. * k, d + 2. * k, dark); rect(&mut p, a, b, c, d, rgb(0xffcc1f, 1.)); } hud.set(8, Some(&p))?;
        let m = self.m; let d = [50., 100., 200., 500., 1000., 2000., 5000.].into_iter().find(|q| q / m > 70.).unwrap_or(5000.); let l = (d / m) as f32; let (w, h) = ((l + 60. * k).max(460. * k), 100. * k); let mut p = new(w, h)?; let y = h - 60. * k; hud.font.text(&mut p, "Térkép: © OpenStreetMap közreműködők, Microsoft", w - 16. * k, h - 14. * k, 16. * k, 500., Al::R, white); rect(&mut p, w - 24. * k - l, y, l, 3. * k, white); hud.font.text(&mut p, &if d >= 1000. { format!("{} km", d / 1000.) } else { format!("{d} m") }, w - 24. * k - l / 2., y - 10. * k, 18. * k, 600., Al::C, white); hud.set(9, Some(&p))
    }
}
/// egy teljes térképlap: a terep, a házak és az utak sávonként több szálon, a feliratok a végén
fn sheet(j: &Job, bg: &Pixmap, f: &Font) -> Option<Pixmap> {
    let ([vx, vz, m], (sw, sh), k, w, me) = (j.v, j.s, j.k, &*j.w, j.me); let me_t = &w.meta; let (hw, hh) = (sw as f64 / 2., sh as f64 / 2.); let mut p = Pixmap::new(sw, sh)?; let s = (1. / m) as f32; let paint = |c: u32| { let mut q = Paint::default(); q.set_color(rgb(c, 1.)); q.anti_alias = true; q }; let st = |w: f64| Stroke { width: w as f32, line_cap: LineCap::Round, line_join: LineJoin::Round, ..Stroke::default() };
    let max = if m > 12. { 4 } else if m > 6. { 5 } else if m > 3. { 7 } else if m > 1.2 { 9 } else { 12 }; let n = &w.net; let (x0, x1) = (vx - hw * m, vx + hw * m);
    let band = sh.div_ceil(8).max(16);
    p.data_mut().par_chunks_mut((band * sw * 4) as usize).enumerate().try_for_each(|(bi, d)| -> Option<()> {
        let bh = d.len() as u32 / 4 / sw; let mut p = PixmapMut::from_bytes(d, sw, bh)?; let top = (bi as u32 * band) as f64; let hh = hh - top; let (z0, z1) = (vz - hh * m, vz + (bh as f64 - hh) * m); let loc = |x: f64, z: f64| (((x - vx) / m + hw) as f32, ((z - vz) / m + hh) as f32);
        p.fill(rgb(0x2c3530, 1.)); let t = Transform::from_row(s, 0., 0., s, (hw - vx / m) as f32, (hh - vz / m) as f32); let g = (me_t.ncx as f64 * me_t.chunk / bg.width() as f64) as f32; p.draw_pixmap(0, 0, bg.as_ref(), &PixmapPaint { quality: FilterQuality::Bilinear, ..PixmapPaint::default() }, t.pre_translate(me_t.x0 as f32, me_t.z0 as f32).pre_scale(g, g), None);
        if let (Some(b), true) = (&w.bld, m < 1.9) { let q = 1. / num(&b.meta["q"]); let (ch, ps, pts) = (&b.a["chunk"], &b.a["ps"], &b.a["pts"]); let c = |v: f64, o: f64, n: i32| (((v - o) / me_t.chunk).floor() as i32).clamp(0, n - 1); let mut o = PathBuilder::new(); for cz in c(z0, me_t.z0, me_t.ncz)..=c(z1, me_t.z0, me_t.ncz) { for cx in c(x0, me_t.x0, me_t.ncx)..=c(x1, me_t.x0, me_t.ncx) { let i = (cz * me_t.ncx + cx) as usize; let (ox, oz) = (me_t.x0 + (cx as f64 + 0.5) * me_t.chunk, me_t.z0 + (cz as f64 + 0.5) * me_t.chunk); for h in ch.get(i) as usize..ch.get(i + 1) as usize { let (a, e) = (ps.get(h) as usize, ps.get(h + 1) as usize); for v in a..e { let (x, y) = loc(ox + pts.get(v * 2) * q, oz + pts.get(v * 2 + 1) * q); if v == a { o.move_to(x, y); } else { o.line_to(x, y); } } o.close(); } } } if let Some(o) = o.finish() { p.fill_path(&o, &paint(0xa79a8c), FillRule::Winding, Transform::identity(), None); } }
        let seg = n.query(x0, z0 - 24. * m, x1, z1 + 24. * m); let mut by: Vec<PathBuilder> = (0..13).map(|_| PathBuilder::new()).collect(); for &i in &seg { let c = n.at_of(i).c; if c > 14 || (c > max && c < 13) { continue; } let c = match c { 13 => 0, 14 => 2, c => c } as usize; let (a, b) = (loc(n.px(i), n.pz(i)), loc(n.px(i + 1), n.pz(i + 1))); by[c].move_to(a.0, a.1); by[c].line_to(b.0, b.1); } let by: Vec<_> = by.into_iter().map(|b| b.finish()).collect(); 
        for c in (0..7).rev() { if let Some(b) = &by[c] { p.stroke_path(b, &paint(0x20262d), &st((ROAD[c].0 / m + 3.).max(3.4)), Transform::identity(), None); } } for c in (0..13).rev() { if let Some(b) = &by[c] { p.stroke_path(b, &paint(ROAD[c].1), &st((ROAD[c].0 / m).max(if c <= 4 { 2. } else { 1.1 })), Transform::identity(), None); } } Some(())
    })?;
    let (z0, z1) = (vz - hh * m, vz + hh * m); let loc = |x: f64, z: f64| (((x - vx) / m + hw) as f32, ((z - vz) / m + hh) as f32);
    let mut used: Vec<[f32; 4]> = vec![]; let mut fits = |x: f32, y: f32, a: f32, b: f32| { let r = [x - a / 2. - 6., y - b, x + a / 2. + 6., y + b]; if used.iter().any(|q| r[0] < q[2] && r[2] > q[0] && r[1] < q[3] && r[3] > q[1]) { return false; } used.push(r); true }; let mut nul = Pixmap::new(1, 1)?; let white = rgb(0xffffff, 1.); let dark = rgb(0x101418, 0.8);
    let rank = |k: &str| match k { "town" => 0, "village" => 1, "suburb" => 2, _ => 3 }; let mut pl: Vec<_> = me_t.places.iter().filter(|q| ["town", "village", "suburb", "neighbourhood", "quarter", "hamlet", "square"].contains(&q.k.as_str())).collect(); pl.sort_by_key(|q| rank(&q.k)); for q in pl { let r = rank(&q.k); if (r == 2 && m > 9.) || (r == 3 && m > 4.) { continue; } let (x, y) = loc(q.x, q.z); if x < -50. || y < -20. || x > sw as f32 + 50. || y > sh as f32 + 20. { continue; } let z = [26., 22., 18., 16.][r] * k; let a = f.text(&mut nul, &q.n, 0., 0., z, 700., Al::L, white); if !fits(x, y, a, z * 0.9) { continue; } round(&mut p, x - a / 2. - 8. * k, y - z * 0.8, a + 16. * k, z * 1.5, 4. * k, if r < 2 { rgb(0xf5f6f3, 1.) } else { dark }); f.text(&mut p, &q.n, x, y + z * 0.32, z, 700., Al::C, if r < 2 { rgb(0x0c0e10, 1.) } else { white }); }
    if m < 2.2 { let seg = n.query(x0, z0, x1, z1); let mut seen: HashMap<&str, Vec<(f32, f32)>> = HashMap::new(); for &i in &seg { let a = n.at_of(i); if a.name.is_empty() || (a.c > 8 && a.c < 13) || (n.px(i + 1) - n.px(i)).hypot(n.pz(i + 1) - n.pz(i)) / m < 10. { continue; } let (x, y) = loc((n.px(i) + n.px(i + 1)) / 2., (n.pz(i) + n.pz(i + 1)) / 2.); if x < 30. || y < 20. || x > sw as f32 - 30. || y > sh as f32 - 20. { continue; } let l = seen.entry(&a.name).or_default(); if l.iter().any(|q| (q.0 - x).hypot(q.1 - y) < 420. * k) { continue; } let z = 15. * k; let tw = f.text(&mut nul, &a.name, 0., 0., z, 600., Al::L, white); if !fits(x, y, tw + 8., z * 0.8) { continue; } l.push((x, y)); round(&mut p, x - tw / 2. - 5. * k, y - z * 0.75, tw + 10. * k, z * 1.4, 3. * k, dark); f.text(&mut p, &a.name, x, y + z * 0.3, z, 600., Al::C, white); } }
    let (x, y) = loc(me.x, me.z); let l = j.dir.x.hypot(j.dir.z).max(1e-6); let (ux, uy) = ((j.dir.x / l) as f32, (j.dir.z / l) as f32); let r = 17. * k; let mut b = PathBuilder::new(); for (i, (a, s)) in [(1., 0.), (-0.8, 0.72), (-0.42, 0.), (-0.8, -0.72)].into_iter().enumerate() { let q = (x + (ux * a - uy * s) * r, y + (uy * a + ux * s) * r); if i == 0 { b.move_to(q.0, q.1); } else { b.line_to(q.0, q.1); } } b.close(); if let Some(b) = b.finish() { p.fill_path(&b, &paint(0xc8172b), FillRule::Winding, Transform::identity(), None); p.stroke_path(&b, &paint(0xffffff), &st(3. * k as f64), Transform::identity(), None); }
    Some(p)
}
