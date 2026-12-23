//! Sokszög-háromszögelő: a mapbox/earcut 3.3 (ISC licenc) átirata, z-rendezés nélkül (az eredmény azonos)
#[derive(Clone, Copy)] struct Nd { i: usize, x: f64, y: f64, prev: usize, next: usize }
struct E { n: Vec<Nd>, steiner: Vec<usize>, filtered: bool, split: Vec<usize>, tri: Vec<usize> }
impl E {
    fn insert(&mut self, i: usize, x: f64, y: f64, last: Option<usize>) -> usize { let p = self.n.len(); match last { None => self.n.push(Nd { i, x, y, prev: p, next: p }), Some(l) => { let nx = self.n[l].next; self.n.push(Nd { i, x, y, prev: l, next: nx }); self.n[nx].prev = p; self.n[l].next = p; } } p }
    fn remove(&mut self, p: usize) { let Nd { prev, next, .. } = self.n[p]; self.n[next].prev = prev; self.n[prev].next = next; }
    fn eq(&self, a: usize, b: usize) -> bool { self.n[a].x == self.n[b].x && self.n[a].y == self.n[b].y }
    fn area(&self, p: usize, q: usize, r: usize) -> f64 { let (p, q, r) = (&self.n[p], &self.n[q], &self.n[r]); (q.y - p.y) * (r.x - q.x) - (q.x - p.x) * (r.y - q.y) }
    fn pv(&self, p: usize) -> usize { self.n[p].prev } fn nx(&self, p: usize) -> usize { self.n[p].next }
    fn list(&mut self, d: &[f64], s: usize, e: usize, cw: bool) -> Option<usize> {
        let mut sum = 0.; let mut j = e.wrapping_sub(1); for i in s..e { sum += (d[j * 2] - d[i * 2]) * (d[i * 2 + 1] + d[j * 2 + 1]); j = i; }
        let mut last = None; if cw == (sum > 0.) { for i in s..e { last = Some(self.insert(i, d[i * 2], d[i * 2 + 1], last)); } } else { for i in (s..e).rev() { last = Some(self.insert(i, d[i * 2], d[i * 2 + 1], last)); } }
        if let Some(l) = last { let nx = self.nx(l); if self.eq(l, nx) { self.remove(l); last = Some(nx); } } last
    }
    fn filter(&mut self, start: usize, end: Option<usize>) -> usize {
        let mut end = end.unwrap_or(start); let full = end == start; let mut p = start;
        loop {
            let mut again = false; let (pr, nx) = (self.pv(p), self.nx(p));
            if p != nx && !self.steiner.contains(&p) && (self.eq(p, nx) || self.area(pr, p, nx) == 0.) { if full || p == end { end = pr; } self.filtered = true; self.remove(p); p = pr; again = true; }
            else if full || p != end { p = nx; again = !full; }
            if !(again || p != end) { return end; }
        }
    }
    fn linked(&mut self, mut ear: usize) {
        let (mut stop, mut cured) = (ear, false);
        while self.pv(ear) != self.nx(ear) {
            let (prev, next) = (self.pv(ear), self.nx(ear));
            if self.area(prev, ear, next) < 0. && self.is_ear(ear) { let t = [self.n[prev].i, self.n[ear].i, self.n[next].i]; self.tri.extend(t); self.remove(ear); ear = next; stop = next; continue; }
            ear = next;
            if ear == stop { self.filtered = false; ear = self.filter(ear, None); if self.filtered { stop = ear; continue; } if !cured { ear = self.cure(ear); stop = ear; cured = true; continue; } self.split_ear(ear); break; }
        }
    }
    fn is_ear(&self, b: usize) -> bool {
        let (a, c) = (self.pv(b), self.nx(b)); let (pa, pb, pc) = (self.n[a], self.n[b], self.n[c]); let (x0, x1) = (pa.x.min(pb.x).min(pc.x), pa.x.max(pb.x).max(pc.x)); let (y0, y1) = (pa.y.min(pb.y).min(pc.y), pa.y.max(pb.y).max(pc.y)); let mut p = pc.next;
        while p != a { let q = self.n[p]; if q.x >= x0 && q.x <= x1 && q.y >= y0 && q.y <= y1 && !(pa.x == q.x && pa.y == q.y) && pit(pa.x, pa.y, pb.x, pb.y, pc.x, pc.y, q.x, q.y) && self.area(q.prev, p, q.next) >= 0. { return false; } p = q.next; } true
    }
    fn cure(&mut self, mut start: usize) -> usize {
        let mut p = start; let mut cured = false;
        loop { let a = self.pv(p); let pn = self.nx(p); let b = self.nx(pn);
            if self.inter(a, p, pn, b, false) && self.loc_in(a, b) && self.loc_in(b, a) { let t = [self.n[a].i, self.n[p].i, self.n[b].i]; self.tri.extend(t); self.remove(p); let q = self.nx(p); self.remove(q); p = b; start = b; cured = true; }
            p = self.nx(p); if p == start { break; } }
        if cured { self.filter(p, None) } else { p }
    }
    fn split_ear(&mut self, start: usize) {
        let mut a = start;
        loop { let mut b = self.nx(self.nx(a)); while b != self.pv(a) { if self.n[a].i != self.n[b].i && self.valid(a, b) { let c = self.split_poly(a, b); let an = self.nx(a); let a2 = self.filter(a, Some(an)); let cn = self.nx(c); let c2 = self.filter(c, Some(cn)); self.split.push(c2); self.split.push(a2); return; } b = self.nx(b); } a = self.nx(a); if a == start { break; } }
    }
    fn split_poly(&mut self, a: usize, b: usize) -> usize {
        let (na, nb) = (self.n[a], self.n[b]); let a2 = self.n.len(); let b2 = a2 + 1; let (an, bp) = (na.next, nb.prev);
        self.n.push(Nd { i: na.i, x: na.x, y: na.y, prev: b2, next: an }); self.n.push(Nd { i: nb.i, x: nb.x, y: nb.y, prev: bp, next: a2 });
        self.n[a].next = b; self.n[b].prev = a; self.n[an].prev = a2; self.n[bp].next = b2; if an == b { /* szomszédos pontok */ } b2
    }
    fn holes(&mut self, d: &[f64], hi: &[usize], mut outer: usize) -> usize {
        let mut q = vec![]; for (k, &s) in hi.iter().enumerate() { let e = hi.get(k + 1).copied().unwrap_or(d.len() / 2); if let Some(l) = self.list(d, s, e, false) { if l == self.nx(l) { self.steiner.push(l); } let (mut p, mut m) = (l, l); loop { let (a, b) = (self.n[p], self.n[m]); if a.x < b.x || (a.x == b.x && a.y < b.y) { m = p } p = a.next; if p == l { break; } } q.push(m); } }
        let sl = |s: &Self, a: usize| { let (p, n) = (s.n[a], s.n[s.n[a].next]); (n.y - p.y) / (n.x - p.x) };
        q.sort_by(|&a, &b| { let (p, r) = (self.n[a], self.n[b]); p.x.total_cmp(&r.x).then(p.y.total_cmp(&r.y)).then(sl(self, a).partial_cmp(&sl(self, b)).unwrap_or(std::cmp::Ordering::Equal)) });
        for h in q { outer = self.hole(h, outer); } self.filter(outer, None)
    }
    fn hole(&mut self, h: usize, outer: usize) -> usize {
        let Some(br) = self.bridge(h, outer) else { return outer }; let rev = self.split_poly(br, h); let rp = self.pv(rev); self.filter(rp, Some(rev));
        let a = self.pv(br); let (pa, pb, ph) = (self.n[a], self.n[br], self.n[h]); if self.area(a, br, h) == 0. && (pa.x - pb.x) * (ph.x - pb.x) + (pa.y - pb.y) * (ph.y - pb.y) < 0. { return br; } let n = self.nx(br); self.filter(br, Some(n))
    }
    fn bridge(&self, h: usize, outer: usize) -> Option<usize> {
        let (hx, hy) = (self.n[h].x, self.n[h].y); let (mut qx, mut m) = (f64::NEG_INFINITY, None); if self.eq(h, outer) { return Some(outer); } let mut p = outer;
        loop { let a = self.n[p]; let b = self.n[a.next]; if self.eq(h, a.next) { return Some(a.next); } if hy <= a.y && hy >= b.y && b.y != a.y { let x = a.x + (hy - a.y) * (b.x - a.x) / (b.y - a.y); if x <= hx && x > qx { qx = x; m = Some(if a.x < b.x { p } else { a.next }); if x == hx { return m; } } } p = a.next; if p == outer { break; } }
        let mut m = m?; let (mx, my) = (self.n[m].x, self.n[m].y); let mut tmin = f64::INFINITY; let mut p = outer;
        loop { let a = self.n[p]; if hx >= a.x && a.x >= mx && hx != a.x && pit(if hy < my { hx } else { qx }, hy, mx, my, if hy < my { qx } else { hx }, hy, a.x, a.y) {
                let tan = (hy - a.y).abs() / (hx - a.x); let nn = self.n[a.next]; let mn = self.n[m];
                if (self.loc_in(p, h) || (a.y == hy && nn.y == hy && nn.x > hx)) && (tan < tmin || (tan == tmin && (a.x > mn.x || (a.x == mn.x && self.area(mn.prev, m, a.prev) < 0. && self.area(a.next, m, mn.next) < 0.)))) { m = p; tmin = tan; } }
            p = a.next; if p == outer { break; } }
        Some(m)
    }
    fn valid(&self, a: usize, b: usize) -> bool {
        let (pa, pb) = (self.n[a], self.n[b]); let zero = self.eq(a, b) && self.area(pa.prev, a, pa.next) > 0. && self.area(pb.prev, b, pb.next) > 0.;
        self.n[pa.next].i != pb.i && (zero || self.loc_in(a, b) && self.loc_in(b, a) && (self.area(pa.prev, a, pb.prev) != 0. || self.area(a, pb.prev, b) != 0.)) && !self.inter_poly(a, b) && (zero || self.mid_in(a, b))
    }
    fn inter(&self, p1: usize, q1: usize, p2: usize, q2: usize, bound: bool) -> bool {
        let (o1, o2, o3, o4) = (self.area(p1, q1, p2), self.area(p1, q1, q2), self.area(p2, q2, p1), self.area(p2, q2, q1)); if ((o1 > 0. && o2 < 0.) || (o1 < 0. && o2 > 0.)) && ((o3 > 0. && o4 < 0.) || (o3 < 0. && o4 > 0.)) { return true; } if !bound { return false; }
        let on = |p: usize, q: usize, r: usize| { let (p, q, r) = (self.n[p], self.n[q], self.n[r]); q.x <= p.x.max(r.x) && q.x >= p.x.min(r.x) && q.y <= p.y.max(r.y) && q.y >= p.y.min(r.y) }; (o1 == 0. && on(p1, p2, q1)) || (o2 == 0. && on(p1, q2, q1)) || (o3 == 0. && on(p2, p1, q2)) || (o4 == 0. && on(p2, q1, q2))
    }
    fn inter_poly(&self, a: usize, b: usize) -> bool { let (ia, ib) = (self.n[a].i, self.n[b].i); let mut p = a; loop { let n = self.nx(p); let (i, j) = (self.n[p].i, self.n[n].i); if i != ia && j != ia && i != ib && j != ib && self.inter(p, n, a, b, true) { return true; } p = n; if p == a { return false; } } }
    fn loc_in(&self, a: usize, b: usize) -> bool { let (p, n) = (self.pv(a), self.nx(a)); if self.area(p, a, n) < 0. { self.area(a, b, n) >= 0. && self.area(a, p, b) >= 0. } else { self.area(a, b, p) < 0. || self.area(a, n, b) < 0. } }
    fn mid_in(&self, a: usize, b: usize) -> bool { let (px, py) = ((self.n[a].x + self.n[b].x) / 2., (self.n[a].y + self.n[b].y) / 2.); let mut ins = false; let mut p = a; loop { let (q, n) = (self.n[p], self.n[self.nx(p)]); if (q.y > py) != (n.y > py) && px < (n.x - q.x) * (py - q.y) / (n.y - q.y) + q.x { ins = !ins } p = q.next; if p == a { return ins; } } }
}
fn pit(ax: f64, ay: f64, bx: f64, by: f64, cx: f64, cy: f64, px: f64, py: f64) -> bool { (cx - px) * (ay - py) >= (ax - px) * (cy - py) && (ax - px) * (by - py) >= (bx - px) * (ay - py) && (bx - px) * (cy - py) >= (cx - px) * (by - py) }
/// `d`: x,y párok; `holes`: a lyukak kezdő csúcsai
pub fn earcut(d: &[f64], holes: &[usize]) -> Vec<usize> {
    let mut e = E { n: Vec::with_capacity(d.len() / 2 + holes.len() * 2 + 8), steiner: vec![], filtered: false, split: vec![], tri: vec![] }; let end = holes.first().copied().unwrap_or(d.len() / 2);
    let Some(mut o) = e.list(d, 0, end, true) else { return vec![] }; if e.nx(o) == e.pv(o) { return vec![]; } if !holes.is_empty() { o = e.holes(d, holes, o); } e.linked(o); while let Some(s) = e.split.pop() { e.linked(s); } e.tri
}
