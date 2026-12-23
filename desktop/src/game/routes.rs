//! Versenyútvonalak a valódi utakon (src/game/routes.ts).
use crate::world::{graph::{GEdge, Graph, Leg, PathPt, RouteOpt}, noise::hypot, types::c as C, wd::WorldData}; use std::collections::HashSet;
pub struct Route { pub id: &'static str, pub n: &'static str, pub info: &'static str, pub closed: bool, /** egyirányú szabály nélkül */ pub free: bool, /** x, z, legfeljebb milyen osztályú út */ pub w: &'static [[f64; 3]] }
pub const ROUTES: [Route; 7] = [
    Route { id: "belvaros", n: "Péceli belváros", info: "Szűk utcák, éles kanyarok a központban és a domboldalon.", closed: true, free: true, w: &[[224., -202., 4.], [620., -420., 4.], [1000., 230., 6.], [420., 620., 6.], [-420., -180., 4.]] },
    Route { id: "dombok", n: "Péceli dombok", info: "Fel az Apácadombra, a Levendulás mellett, vissza a központba.", closed: true, free: true, w: &[[224., -202., 4.], [725., 577., 6.], [1118., 935., 6.], [760., 1000., 6.], [300., 1150., 4.], [-350., 700., 6.]] },
    Route { id: "m0kor", n: "M0 kör", info: "Fel az autóútra Pécelnél, fordulás Nagytarcsánál. Itt számít a végsebesség.", closed: true, free: false, w: &[[-2300., -144., 1.], [-2884., -1868., 1.], [-4332., -2360., 13.], [-4577., -2225., 1.], [-2744., -1698., 1.], [-2363., -420., 1.]] },
    Route { id: "m0", n: "Pécel – M0 – Kistarcsa", info: "A városból ki az M0-ásra, majd le Kistarcsa főutcájáig.", closed: false, free: false, w: &[[-420., -180., 4.], [-2300., -144., 1.], [-5077., -2271., 1.], [-6138., -3064., 1.], [-5872., -6164., 4.]] },
    Route { id: "isaszeg", n: "Pécel – Isaszeg", info: "Országút az erdő szélén, gyors ívekkel.", closed: false, free: true, w: &[[224., -202., 4.], [4513., -4563., 4.]] },
    Route { id: "maglod", n: "Pécel – Maglód", info: "Dombokon át dél felé: kevés ház, hosszú egyenesek.", closed: false, free: true, w: &[[224., -202., 4.], [1325., 4930., 4.]] },
    Route { id: "kistarcsa", n: "Kistarcsai kör", info: "Kistarcsa utcái körben, derékszögű sarkokkal.", closed: true, free: true, w: &[[-5872., -6164., 6.], [-5400., -6480., 6.], [-5000., -6000., 6.], [-5644., -5223., 6.], [-6300., -5600., 6.]] },
];
/// az útvonal pontsora és azok a helyek, ahová nem kerülhet akadály; None, ha valahol nincs összeköttetés
pub fn route_path(w: &WorldData, g: &Graph, r: &Route) -> Option<(Vec<PathPt>, Vec<[f64; 2]>)> {
    let mut ids: Vec<usize> = r.w.iter().map(|&[x, z, m]| { let m = m as i32; let big = |n: usize| g.nodes[n].e.iter().any(|&e| { let c = g.edges[e].cls; if m == 13 { c == 13 } else { c <= m && (m < 2 || c > 1) } }); let (mut b, mut bd) = (0, 1e18); for (i, n) in g.nodes.iter().enumerate() { let d = (n.x - x).powi(2) + (n.z - z).powi(2); if d < bd && n.e.len() > 1 && big(i) { bd = d; b = i; } } b }).collect(); if r.closed { ids.push(ids[0]); }
    let cost = |e: &GEdge| e.len * if e.cls <= C::TERTIARY || e.cls >= 13 { 1. } else if e.cls <= C::RESIDENTIAL { 1.3 } else { 5. }; let mut used: HashSet<usize> = HashSet::new(); let mut l: Vec<Leg> = vec![];
    for q in ids.windows(2) { if q[0] == q[1] { continue; } let go = |free: bool, avoid: Option<&HashSet<usize>>| g.route(w, q[0], q[1], &RouteOpt { free, avoid, cost: Some(&cost) }); let p = go(r.free, Some(&used)).or_else(|| go(r.free, None)).or_else(|| go(true, None))?; used.extend(p.iter().map(|q| q.e)); l.extend(p); }
    let mut k: i64 = 0; while (k as usize) < l.len() { let i = k as usize; if i + 1 < l.len() && l[i].e == l[i + 1].e && l[i].f != l[i + 1].f { l.drain(i..i + 2); k = (k - 2).max(-1); } k += 1; }
    while r.closed && l.len() > 2 && l[0].e == l[l.len() - 1].e && l[0].f != l[l.len() - 1].f { l.pop(); l.remove(0); } if l.len() < 2 { return None; }
    let mut p = g.polyline(w, &l); if r.closed { let (a, b) = (p[0], p[p.len() - 1]); if hypot(a.x - b.x, a.z - b.z) > 0.05 { p.push(a); } }
    let n = &w.net; let at = |i: usize| [n.x[i] as f64, n.z[i] as f64]; let hid = |i: usize| { let a = &n.attr[n.sa[i] as usize]; a.br != 0 || a.tu != 0 || a.ly > 0 || a.rb != 0 }; let mut bad = vec![]; for q in &l { let e = &g.edges[q.e]; if hid(e.i0) { bad.push(at((e.i0 + e.i1) >> 1)); } for i in e.i0..e.i1 { if hid(i) { bad.push(at(i)); bad.push(at(i + 1)); } } } Some((p, bad))
}
