//! Verseny megjelenítés nélkül: verseny <rnd|útvonal> <sorszám> <motor> <nehézség>
use glam::DVec3;
use motor::{bikes::tuning::*, game::{collide::*, course::*, obstacles::*, physics::*, race_core::*, routes::*}, world::{build, graph::Graph, random, wd}};
use rayon::prelude::*;
use std::{collections::{BTreeMap, HashSet}, sync::Arc, time::Instant};
fn main() {
    let a: Vec<String> = std::env::args().skip(1).collect(); let g = |i: usize, d: &str| a.get(i).cloned().unwrap_or(d.into());
    let (map, seed, bike, diff) = (g(0, "rnd"), g(1, "1").parse::<f64>().unwrap(), g(2, "transalp"), g(3, "1").parse::<usize>().unwrap()); let e = effective(&bike, &Build::default());
    let (w, p, bad, closed) = if map == "rnd" { let w = random::create(seed, None, 4.2); let mut p = w.path.clone(); p.push(p[0]); (w, p, vec![], true) }
        else { let w = wd::load_pecel().unwrap(); let g = Graph::new(&w); let r = ROUTES.iter().find(|r| r.id == map).unwrap(); let (p, b) = route_path(&w, &g, r).unwrap(); (w, p, b, r.closed) };
    let c = build_course(&p, &CourseOpt { closed, seed, diff, eff: &e, laps: 1, bad: &bad, custom: None, none: std::env::var("URES").is_ok() });
    let w = Arc::new(w); let mut col = Collider::world(w.clone()); let m = &w.meta; let mut s = HashSet::new();
    for i in 0..c.t.n { let x = ((c.t.x[i] as f64 - m.x0) / m.chunk).floor() as i32; let z = ((c.t.z[i] as f64 - m.z0) / m.chunk).floor() as i32; for j in -1..=1 { for k in -1..=1 { let (x, z) = (x + k, z + j); if x >= 0 && z >= 0 && x < m.ncx && z < m.ncz { s.insert((x, z)); } } } }
    let t0 = Instant::now(); let aux = build::prepare(&w); let view = |c: Option<build::ColMesh>| c.map(|c| Arc::new(View::of(c)));
    let v: Vec<_> = s.into_par_iter().map(|(x, z)| { let c = build::build_chunk(&w, &aux, x, z, 0); (cell_key(x as i64, z as i64), Cell::new(m.x0 + x as f64 * m.chunk, m.z0 + z as f64 * m.chunk, 0, view(c.col), view(c.solid), c.inst)) }).collect(); let nc = v.len(); col.cells.extend(v); let tb = t0.elapsed();
    let mut o = Obstacles::new(); let all: Vec<_> = c.obs.iter().chain(&c.gates).cloned().collect(); o.set(&all, &mut col); let (tot, no) = (c.total, c.obs.len());
    let mut r = RaceCore::new(c, &o, diff, seed); for i in 0..6 { let n = r.add(&bike, &format!("M{}", i + 1), BikeSim::new(e.clone(), Assist::default(), 7, i + 1), false); r.to_grid(n, i as usize); }
    r.go(); let t0 = Instant::now(); let (dt, lim) = (1. / 60., tot / 1000. * 170. + 60.); let (mut t, mut worst, mut n) = (0., 0f64, 0); let mut why: BTreeMap<&str, i32> = BTreeMap::new();
    while t < lim && r.racers.iter().any(|r| r.time == 0.) {
        let f = Instant::now(); let mut l: Vec<_> = r.racers.iter_mut().filter(|r| r.dead == 0.).map(|r| (&mut r.sim, false)).collect(); o.update(dt, &mut l, DVec3::new(1e6, 0., 0.), &mut col); r.update(dt, &mut o, &mut col); o.out.clear();
        for q in &mut r.racers { q.sim.ev.clear(); } for e in r.ev.drain(..) { if let REv::Dead { why: y, .. } = e { *why.entry(y.nev()).or_default() += 1; } } worst = worst.max(f.elapsed().as_secs_f64()); t += dt; n += 1;
    }
    let f: Vec<f64> = r.racers.iter().map(|r| r.time).filter(|t| *t > 0.).collect();
    println!("{map} #{seed} {bike} {diff}: {:.1} km, {no} akadály, célba {}/6, idő {:.0}–{:.0} s, bukás {} {why:?} | {nc} pályadarab {tb:.1?}, lépés átlag {:.2} ms, leghosszabb {:.1} ms", tot / 1000., f.len(), f.iter().copied().fold(1e9, f64::min), f.iter().copied().fold(0., f64::max), r.racers.iter().map(|r| r.falls).sum::<i32>(), t0.elapsed().as_secs_f64() * 1e3 / n as f64, worst * 1e3);
    if f.len() < 6 { for q in &r.racers { if q.time == 0. { println!("   nem ért be: {} s={:.0} next={} v={:.1} hely {:.0},{:.0}", q.name, q.i, q.next, q.sim.v, q.sim.p.x, q.sim.p.z); } } }
}
