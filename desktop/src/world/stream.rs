//! Területek betöltése és eldobása a játékos körül, háttérszálakkal (src/world/chunks.ts, chunkWorker.ts). A kirajzolást a grafikai rész végzi.
use super::{build::{build_chunk, build_tile, prepare, Aux, Chunk}, wd::WorldData}; use crate::game::collide::{cell_key, Cell, Collider, View}; use glam::DVec3; use std::{collections::{HashMap, HashSet}, sync::{atomic::{AtomicBool, Ordering}, Arc, Condvar, Mutex}, thread::JoinHandle, time::Instant};
/// csempe (4×4 terület, távoli) vagy terület; rács-sorszámokkal
#[derive(Clone, Copy, Debug, PartialEq, Eq, Hash, PartialOrd, Ord)] pub struct Key { pub tile: bool, pub cx: i32, pub cz: i32 }
#[derive(Clone, Copy, Debug)] struct Job { key: Key, lod: i32, p: f64 }
/// kész pályadarab a háttérszáltól: rajzadat + előre felépített ütközők
struct Done { key: Key, lod: i32, c: Chunk, col: Option<Arc<View>>, solid: Option<Arc<View>>, ms: f64 }
pub struct Loaded { pub key: Key, pub lod: i32, pub ox: f64, pub oz: f64, pub size: f64, pub min_y: f64, pub max_y: f64, pub inst: Arc<Vec<f32>>, pub mask: Option<Vec<u8>>, /** talajrács a fűhöz */ pub ground: Option<Arc<View>> }
/// mit kell a rajzolónak tennie
pub enum StreamEv { Add(Key, Box<Chunk>), Drop(Key) }
#[derive(Default)] struct Queue { want: Vec<Job>, pend: HashMap<Key, i32>, done: Vec<Done> }
struct Shared { q: Mutex<Queue>, cv: Condvar, dead: AtomicBool }
pub struct Stream { pub w: Arc<WorldData>, sh: Arc<Shared>, th: Vec<JoinHandle<()>>, pub items: HashMap<Key, Loaded>, pub r0: f64, pub r1: f64, pub r2: f64, cam: DVec3, seq: u32, /** összes ms, darab */ pub ms: f64, pub n: usize }
impl Stream {
    pub fn new(w: Arc<WorldData>, threads: usize) -> Self {
        let sh = Arc::new(Shared { q: Mutex::default(), cv: Condvar::new(), dead: AtomicBool::new(false) }); let aux: Arc<Aux> = Arc::new(prepare(&w)); let th = (0..threads.max(1)).map(|i| { let (sh, w, aux) = (sh.clone(), w.clone(), aux.clone()); std::thread::Builder::new().name(format!("pálya {i}")).stack_size(8 << 20).spawn(move || loop {
            let j = { let mut q = sh.q.lock().unwrap(); loop { if sh.dead.load(Ordering::Relaxed) { return; } if !q.want.is_empty() { let j = q.want.remove(0); if q.pend.contains_key(&j.key) { continue; } q.pend.insert(j.key, j.lod); break j; } q = sh.cv.wait(q).unwrap(); } };
            let t = Instant::now(); let r = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| { let mut c = if j.key.tile { build_tile(&w, &aux, j.key.cx, j.key.cz) } else { build_chunk(&w, &aux, j.key.cx, j.key.cz, j.lod) }; let col = c.col.take().map(|m| Arc::new(View::of(m))); let solid = c.solid.take().map(|m| Arc::new(View::of(m))); (c, col, solid) })); let mut q = sh.q.lock().unwrap(); match r { Ok((c, col, solid)) => q.done.push(Done { key: j.key, lod: j.lod, c, col, solid, ms: t.elapsed().as_secs_f64() * 1e3 }), Err(_) => { eprintln!("pályadarab hiba: {:?}", j.key); q.pend.remove(&j.key); } }
        }).unwrap() }).collect(); Stream { w, sh, th, items: HashMap::new(), r0: 430., r1: 850., r2: 3000., cam: DVec3::new(1e9, 0., 0.), seq: 0, ms: 0., n: 0 }
    }
    /// a következő frissítés mindenképp újratervez (beállításváltozás)
    pub fn replan(&mut self) { self.cam.x = 1e9; }
    fn drop_(&mut self, k: Key, col: &mut Collider, ev: &mut Vec<StreamEv>) { if self.items.remove(&k).is_some() { if !k.tile { col.cells.remove(&cell_key(k.cx as i64, k.cz as i64)); } ev.push(StreamEv::Drop(k)); } }
    fn plan(&mut self, p: DVec3, v: DVec3, col: &mut Collider, ev: &mut Vec<StreamEv>) {
        let w = self.w.clone(); let m = &w.meta; let ch = m.chunk; let ts = ch * 4.; let (px, pz) = (p.x + v.x * 1.5, p.z + v.z * 1.5); let (nt, ntz) = ((m.ncx + 3) / 4, (m.ncz + 3) / 4); let rd = |x: f64, z: f64, s: f64| (x - px).max(0.).max(px - x - s).hypot((z - pz).max(0.).max(pz - z - s)); let g = |v: f64, o: f64| ((v - o) / ts).floor() as i32; let mut want: Vec<Job> = vec![]; let (mut nc, mut ntk) = (HashSet::new(), HashSet::new());
        for tz in g(pz - self.r2, m.z0).max(0)..=g(pz + self.r2, m.z0).min(ntz - 1) { for tx in g(px - self.r2, m.x0).max(0)..=g(px + self.r2, m.x0).min(nt - 1) {
            let (x, z) = (m.x0 + tx as f64 * ts, m.z0 + tz as f64 * ts); let d = rd(x, z, ts); if d > self.r2 { continue; } let tk = Key { tile: true, cx: tx, cz: tz }; let had = self.items.contains_key(&tk);
            if d > self.r1 * if had { 0.96 } else { 1. } { ntk.insert(tk); if !had { want.push(Job { key: tk, lod: 2, p: d + 500. }); } } else { let mut all = true; for j in 0..4 { for i in 0..4 { let (cx, cz) = (tx * 4 + i, tz * 4 + j); if cx >= m.ncx || cz >= m.ncz { continue; } let k = Key { tile: false, cx, cz }; let e = self.items.get(&k).map(|e| e.lod); let dd = rd(x + i as f64 * ch, z + j as f64 * ch, ch); let lod = if dd < self.r0 * if e == Some(0) { 1.12 } else { 1. } { 0 } else { 1 }; nc.insert(k); if e.is_none() { all = false; } if e != Some(lod) { want.push(Job { key: k, lod, p: if e.is_some() { dd + 120. } else { dd } }); } } } if !all && had { ntk.insert(tk); } }
        } }
        // eldobás: terület csak akkor, ha a helyére lépő csempe már kész
        let dead: Vec<Key> = self.items.keys().copied().filter(|k| if k.tile { !ntk.contains(k) } else { !nc.contains(k) && { let t = Key { tile: true, cx: k.cx >> 2, cz: k.cz >> 2 }; !ntk.contains(&t) || self.items.contains_key(&t) } }).collect(); for k in dead { self.drop_(k, col, ev); }
        want.sort_by(|a, b| a.p.total_cmp(&b.p)); let mut q = self.sh.q.lock().unwrap(); want.retain(|j| q.pend.get(&j.key) != Some(&j.lod)); q.want = want; drop(q); self.sh.cv.notify_all();
    }
    /// képkockánként; `max`: legfeljebb ennyi új darab kerül be egyszerre
    pub fn update(&mut self, p: DVec3, v: DVec3, max: usize, col: &mut Collider) -> Vec<StreamEv> {
        let mut ev = vec![]; let done: Vec<Done> = { let mut q = self.sh.q.lock().unwrap(); let n = q.done.len().min(max); let d: Vec<Done> = q.done.drain(..n).collect(); for x in &d { q.pend.remove(&x.key); } d }; for d in done { self.ms += d.ms; self.n += 1; self.drop_(d.key, col, &mut ev); let m = &self.w.meta; let size = m.chunk * if d.key.tile { 4. } else { 1. }; let (ox, oz) = (m.x0 + d.key.cx as f64 * size, m.z0 + d.key.cz as f64 * size); let mut c = d.c; let inst = std::mem::take(&mut c.inst);
            if !d.key.tile { col.cells.insert(cell_key(d.key.cx as i64, d.key.cz as i64), Cell::new(ox, oz, d.lod, d.col.clone(), d.solid, inst.clone())); } self.items.insert(d.key, Loaded { key: d.key, lod: d.lod, ox, oz, size, min_y: c.min_y, max_y: c.max_y, inst: Arc::new(inst), mask: c.mask.take(), ground: d.col }); ev.push(StreamEv::Add(d.key, Box::new(c))); self.cam.x = 1e9; }
        self.seq += 1; if self.cam.distance(p) > 24. || self.seq % 60 == 0 { self.cam = p; self.plan(p, v, col, &mut ev); } ev
    }
    /// a pont körüli terület teljes részletességgel készen áll-e
    pub fn loaded(&self, p: DVec3, r: f64) -> bool { let m = &self.w.meta; let g = |v: f64, o: f64| ((v - o) / m.chunk).floor() as i32; for cz in g(p.z - r, m.z0)..=g(p.z + r, m.z0) { for cx in g(p.x - r, m.x0)..=g(p.x + r, m.x0) { if cx < 0 || cz < 0 || cx >= m.ncx || cz >= m.ncz { continue; } if self.items.get(&Key { tile: false, cx, cz }).is_none_or(|c| c.lod != 0) { return false; } } } true }
    pub fn busy(&self) -> usize { let q = self.sh.q.lock().unwrap(); q.pend.len() + q.want.len() }
    pub fn at(&self, x: f64, z: f64) -> Option<&Loaded> { let m = &self.w.meta; self.items.get(&Key { tile: false, cx: ((x - m.x0) / m.chunk).floor() as i32, cz: ((z - m.z0) / m.chunk).floor() as i32 }) }
}
impl Drop for Stream { fn drop(&mut self) { { let mut q = self.sh.q.lock().unwrap(); q.want.clear(); self.sh.dead.store(true, Ordering::Relaxed); } self.sh.cv.notify_all(); for t in self.th.drain(..) { let _ = t.join(); } } }
