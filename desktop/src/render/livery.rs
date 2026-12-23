//! Fényezések lejátszása (src/bikes/livery.ts, liveries*.ts): a webes festőkód kimentett rajzparancsai (tools/desktop/festes.ts) bármilyen színnel.
use super::{bike::art_dir, canvas::{col, Cv, Ink}, hud::Al}; use serde_json::Value as J; use std::{collections::HashMap, io::Read, sync::LazyLock}; use tiny_skia::{Color, Pixmap};
/// egy gyári fényezés: név, színek, fémes és matt hatás, rajzparancsok
pub struct Look { pub n: String, pub c: Vec<String>, pub metal: f32, pub matt: f32, o: Vec<J> }
static ALL: LazyLock<HashMap<String, Vec<Look>>> = LazyLock::new(|| {
    let read = || -> Option<J> { let b = std::fs::read(art_dir().join("festes.bin")).ok()?; let mut d = vec![]; flate2::read::DeflateDecoder::new(&b[..]).read_to_end(&mut d).ok()?; serde_json::from_slice(&d).ok() }; let Some(J::Object(m)) = read() else { return HashMap::new() }; let f = |v: &J| v.as_f64().unwrap_or(0.) as f32;
    m.into_iter().map(|(id, v)| (id, v.as_array().map(|a| a.iter().map(|l| Look { n: l["n"].as_str().unwrap_or("").into(), c: l["c"].as_array().map(|c| c.iter().map(|c| c.as_str().unwrap_or("").to_string()).collect()).unwrap_or_default(), metal: f(&l["metal"]), matt: f(&l["matt"]), o: l["o"].as_array().cloned().unwrap_or_default() }).collect()).unwrap_or_default())).collect()
});
/// a motor gyári fényezései
pub fn looks(id: &str) -> &'static [Look] { ALL.get(id).map_or(&[], |v| v) }
pub fn look(id: &str, liv: usize) -> Option<&'static Look> { let l = looks(id); l.get(liv.min(l.len().max(1) - 1)) }
fn color(v: &J, c: &[Color]) -> Color { if let Some(s) = v.as_str() { return col(s); } let mut q = v[0].as_u64().and_then(|i| c.get(i as usize)).copied().unwrap_or(Color::BLACK); q.set_alpha(v[1].as_f64().unwrap_or(1.).clamp(0., 1.) as f32); q }
fn ink(v: &J, c: &[Color]) -> Ink { if let Some(l) = v["l"].as_array() { let n = |i: usize| l[i].as_f64().unwrap_or(0.); Ink::Lin([n(0), n(1), n(2), n(3)], v["s"].as_array().map(|s| s.iter().map(|q| (q[0].as_f64().unwrap_or(0.), color(&q[1], c))).collect()).unwrap_or_default()) } else { Ink::C(color(v, c)) } }
/// a kész fényezés képe; `cols`: a gyári helyett választott színek
pub fn paint(id: &str, liv: usize, cols: &[Option<String>], size: u32) -> Option<Pixmap> {
    let l = look(id, liv)?; let c: Vec<Color> = l.c.iter().enumerate().map(|(i, d)| col(cols.get(i).and_then(|c| c.as_deref()).unwrap_or(d))).collect(); let mut g = Cv::new(size, size); let z = size as f64 / 2048.; g.scale(z, z); let mut al = Al::L; let (mut face, mut sz, mut w, mut mid, mut sp) = (0, 10., 400., false, 0.); let mut st: Vec<(Al, usize, f64, f64, bool, f64)> = vec![];
    for o in &l.o {
        let n = |i: usize| o[i].as_f64().unwrap_or(0.); let s = |i: usize| o[i].as_str().unwrap_or("");
        match s(0) {
            "=fillStyle" => g.fink(ink(&o[1], &c)), "=strokeStyle" => g.sink(ink(&o[1], &c)), "=lineWidth" => g.lw(n(1)), "=lineJoin" => g.join_round(), "=lineCap" => g.butt(), "=letterSpacing" => sp = s(1).trim_end_matches("px").parse().unwrap_or(0.), "=textAlign" => al = if s(1) == "center" { Al::C } else { Al::L }, "=textBaseline" => mid = s(1) == "middle",
            "=font" => { let t = s(1); let it = t.starts_with("italic"); let mut q = t.trim_start_matches("italic ").split(' '); w = q.next().and_then(|v| v.parse().ok()).unwrap_or(400.); sz = q.next().and_then(|v| v.trim_end_matches("px").parse().ok()).unwrap_or(10.); face = match q.next() { Some("LS") => 2, Some("LT") => 3, _ => it as usize }; }
            "save" => { g.save(); st.push((al, face, sz, w, mid, sp)); } "restore" => { g.restore(); if let Some(q) = st.pop() { (al, face, sz, w, mid, sp) = q; } }
            "translate" => g.translate(n(1), n(2)), "rotate" => g.rotate(n(1)), "scale" => g.scale(n(1), n(2)), "transform" => g.transform(n(1), n(2), n(3), n(4), n(5), n(6)),
            "beginPath" => g.bp(), "closePath" => g.cp(), "moveTo" => g.mv(n(1), n(2)), "lineTo" => g.ln(n(1), n(2)), "bezierCurveTo" => g.bz(n(1), n(2), n(3), n(4), n(5), n(6)), "quadraticCurveTo" => g.qd(n(1), n(2), n(3), n(4)), "arc" => g.arc(n(1), n(2), n(3), n(4), n(5)),
            "rect" => { let (x, y, w, h) = (n(1), n(2), n(3), n(4)); g.mv(x, y); g.ln(x + w, y); g.ln(x + w, y + h); g.ln(x, y + h); g.cp(); } "roundRect" => g.rr(n(1), n(2), n(3), n(4), [n(5); 4]), "fillRect" => g.fr(n(1), n(2), n(3), n(4)),
            "clip" => g.clip(), "fill" => if s(1) == "evenodd" { g.fill_eo() } else { g.fill() }, "stroke" => g.stroke(), k @ ("fillText" | "strokeText") => { g.font(w, sz, face, al, mid); g.spacing(sp); if k == "fillText" { g.text(s(1), n(2), n(3), n(4)); } else { g.text_line(s(1), n(2), n(3)); } } _ => {}
        }
    } Some(g.m)
}
/// magyar rendszám (src/bikes/plate.ts), két sorban
pub fn plate(t: &str) -> Pixmap {
    let mut g = Cv::new(256, 192); let (w, h) = (256., 192.); g.fs("#eceeea"); g.fr(0., 0., w, h); g.ss("#1b1b1b"); g.lw(5.); g.bp(); g.rr(5., 5., w - 10., h - 10., [14.; 4]); g.stroke(); let b = 40.; g.fs("#1b3f9c"); g.bp(); g.rr(8., 8., b, h - 16., [10., 0., 0., 10.]); g.fill(); g.fs("#ffd83a"); for i in 0..12 { let a = i as f64 * std::f64::consts::PI / 6.; g.bp(); g.arc(8. + b / 2. + a.cos() * b * 0.32, 56. + a.sin() * b * 0.32, 2., 0., 7.); g.fill(); }
    g.fs("#ffffff"); g.font(700., 26., 0, Al::C, false); g.text("H", 8. + b / 2., h - 34., 0.); g.fs("#151515"); g.font(700., 74., 0, Al::C, false); let (a, r) = t.split_once(' ').unwrap_or_else(|| t.split_at(t.len().min(2))); let x = b + 8. + (w - b - 8.) / 2.; g.text(a, x, 86., w - b - 34.); g.text(r.trim_start_matches('-'), x, 164., w - b - 34.); g.m
}
