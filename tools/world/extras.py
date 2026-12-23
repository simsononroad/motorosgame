"""Útexport + utcai részletek: lekerekítések, járdák, kerítések, oszlopok, táblák, fák, vizek."""
import collections, json, math, os, pickle, re, sys, time
import numpy as np, shapely
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon, MultiLineString, box
from shapely.ops import unary_union, substring
from common import *
from roads import CLS, CI, DRIVE
from net import Net, PR, PATHS, RoadSurf, flat, polys, yaw

# pont-típusok (a játék a `pk` tömb számai szerint rajzol: desktop/src/render, desktop/src/world; ezekkel egyezzen!)
PT = dict(pole=0, lamp=1, tree=2, conifer=3, bush=4, tower=5, catenary=6, sign_stop=7, sign_give=8, sign_speed=9, sign_town=10, sign_cross=11, signal=12, bus_stop=13, shelter=14,
          bench=15, bin=16, lamp_old=17, planter=18, ball_bush=19, plum=20, gate=21, mbarrier=22, highmast=23, playground=24, slide=25, swing=26, statue=27, fountain=28, well=29,
          flagpole=30, phonebox=31, kiosk=32, parcel=33, cabinet=34, milestone=35, poplar=36, birch=37, sign_town_end=38, delineator=39, picnic=40, mirror=41, chestnut=42)
FT = dict(ironwall=0, wood=1, mesh=2, wall=3, hedge=4, sheet=5, guard=6, noise=7, railing=8, stone=9, field=10)

_DO = None
def _lot(k): return _DO(k)

def main():
    t0 = time.time(); R = Net(); dem = Dem(); nodes, ntags, ways, rels = load_osm()
    ar = pickle.load(open(os.path.join(CACHE, 'areas.pkl'), 'rb')); urban = ar['urban']; shapely.prepare(urban)
    B = pickle.load(open(os.path.join(CACHE, 'buildings.pkl'), 'rb')); bp = [b[0] for b in B]; bt = STRtree(bp)
    X, Z, H, S, SA, CH, A = R.X, R.Z, R.H, R.S, R.SA, R.CH, R.A
    hw = np.maximum(R.wl, R.wr)
    pts, texts = [], []
    def add(kind, x, z, y=0.0, aux=0):
        if X0 < x < X1 and Z0 < z < Z1: pts.append((PT[kind], x, z, y, int(aux)))
    # ---------- burkolatok az 1. részből + hidak
    rs = RoadSurf(True); sg = R.seg; up = sg[~R.ground[sg] & (R.cc[R.chain_of[sg]] <= 16) & (A['tu'][SA[sg]] == 0) & (A['ly'][SA[sg]] > 0)]; UP = R.quad(up, el=.6, er=.6); ut = STRtree(UP); jrows = rs.A['jrows']; cuts = [(c, a, b, m) for c, L in rs.A['cuts'].items() for a, b, m in L]; dec = [d[:7] for d in rs.A['dec']]
    rails = sg[np.isin(A['c'][SA[sg]], [CI['rail'], CI['light_rail']]) & (A['tu'][SA[sg]] == 0)]; RQ = shapely.buffer(R.lines[np.searchsorted(sg, rails)], 2.6); rlt = STRtree(RQ)
    def roadside(c, s_, sd, off=.6, far=8.):
        """szabad hely az út szélén: a burkolaton kívül (csomópontban a sarokíven túl), épületen kívül -> x,z,ux,uz | None"""
        x, z, h, ux, uz, k = R.at(c, s_); w = R.wr[k] if sd > 0 else R.wl[k]; d = w + off
        while d < w + off + far:
            px, pz = x - uz * sd * d, z + ux * sd * d; g = rs.dist(px, pz, off + 3)
            if g >= off - .03:
                p = Point(px, pz); return None if len(bt.query(p, predicate='dwithin', distance=.4)) or len(rlt.query(p, predicate='dwithin', distance=.1)) else (px, pz, ux, uz)
            d += max(.12, off - g)
        return None
    def stopline(c, s_, f):
        """a megállásvonal helye: a saját sáv vonala még a csomópont előtt van (f: haladási irány)"""
        L_ = R.length(c); s1 = s_
        for _ in range(34):
            x, z, h, ux, uz, k = R.at(c, min(L_, max(0, s1))); w = R.wr[k] if f > 0 else R.wl[k]; l = LineString([(x + ux * f * .5, z + uz * f * .5), (x - uz * f * (w - .3) + ux * f * .5, z + ux * f * (w - .3) + uz * f * .5)]); q = rs.near(l, .01, skip=c)
            if not len(q) or all(rs.kind[i] in (0, 3) and rs.P[i].intersection(l).length < .25 for i in q): return s1
            s1 -= .5 * f
            if not 0 < s1 < L_: return None
        return None
    signed = set(); hwm = lambda c, k: hw[CH[c][0] + k]
    def approach(c, s_, f, kind, mark):
        s1 = stopline(c, s_, f)
        if s1 is None: return False
        p = roadside(c, s1, f, .55)
        if p: add(kind, p[0], p[1], yaw(-p[2] * f, -p[3] * f))
        x, z, h, ux, uz, k = R.at(c, s1); dec.append((mark, x, z, h, yaw(ux * f, uz * f), R.wl[k] if A['ow'][SA[k]] and mark != 1 else 0, R.wr[k] if f > 0 else R.wl[k])); return True
    for nid, L in R.jn.items():
        t = ntags.get(nid, {}); hwy = t.get('highway'); drv = [(c, k) for c, k in L if R.cc[c] in DRIVE and R.ground[CH[c][0] + min(k, CH[c][1] - 2)]]
        if not drv: continue
        if hwy == 'crossing':
            c, k = max(drv, key=lambda q: PR[R.cc[q[0]]])
            if R.cc[c] in (2, 3, 4, 5, 6, 7, 14) and t.get('crossing') != 'unmarked' and t.get('crossing:markings') != 'no':
                for sd in (1, -1):
                    p = roadside(c, min(R.length(c), max(0, S[CH[c][0] + k] - 3 * sd)), sd, .5)
                    if p: add('sign_cross', p[0], p[1], yaw(-p[2] * sd, -p[3] * sd))
        ty = {'traffic_signals': 1, 'stop': 2, 'give_way': 3}.get(hwy, 0)
        if ty:
            for c, k in drv:
                b, n = CH[c]; i = b + k; sL = R.length(c)
                if len(drv) > 1 and ty == 1:                 # csomópontban: minden ágra lámpa
                    big_ = max([hwm(o, ko) for o, ko in drv if (o, ko) != (c, k)] or [3])
                    for st, ok in ((-1, k > 0), (1, k < n - 1)):
                        if ok: approach(c, min(sL, max(0, S[i] + st * (big_ + 3))), -st, 'signal', 2)
                    continue
                d = t.get('direction') or t.get('traffic_signals:direction'); f = 1
                if d == 'backward': f = -1
                elif d != 'forward' and k < n / 2 and S[i] < sL - S[i]: f = -1
                if A['ow'][SA[i]]: f = 1
                if approach(c, S[i], f, {1: 'signal', 2: 'sign_stop', 3: 'sign_give'}[ty], 2 if ty != 3 else 3): signed.add((c, f))
    for nid, L in R.jn.items():                               # körforgalomba érkező ág: elsőbbségadás a teljes sávon
        if not any(A['rb'][SA[CH[c][0] + q]] for c, k in L for q in (k - 1, k) if 0 <= q < CH[c][1] - 1): continue
        for c, k in L:
            b, n = CH[c]
            if R.cc[c] not in (2, 3, 4, 5, 6) or R.length(c) < 12: continue
            for f, ok in ((1, k > 0 and not A['rb'][SA[b + k - 1]]), (-1, k < n - 1 and not A['rb'][SA[b + k]] and not A['ow'][SA[b + k]])):
                if ok and (c, f) not in signed and approach(c, S[b + k] - f * .5, f, 'sign_give', 3): signed.add((c, f))
    yl = 0                                                    # főútra torkolló mellékutcák: elsőbbségadás tábla és vonal
    for nid, L in R.jn.items():
        thr = [(c, k) for c, k in L if R.cc[c] in (2, 3, 4) and 0 < k < CH[c][1] - 1]
        if not thr: continue
        M = max(PR[R.cc[c]] for c, k in thr)
        for c, k in L:
            if R.cc[c] not in (4, 5, 6) or PR[R.cc[c]] >= M or R.length(c) < 30 or 0 < k < CH[c][1] - 1 or A['rb'][SA[CH[c][0]]]: continue
            f = 1 if k else -1
            if A['ow'][SA[CH[c][0]]] and f < 0 or (c, f) in signed: continue
            if approach(c, S[CH[c][0] + k] - f * .5, f, 'sign_give', 3): yl += 1
    print('elsőbbségadás', yl, 'burkolati jel', len(dec), f'{time.time()-t0:.1f}s')
    # ---------- járdák: melyik út melyik oldalán (a poligonokat a 2. rész készíti)
    walks = {}
    for c in range(R.nc):
        cl = R.cc[c]
        if cl not in (2, 3, 4, 5, 6, 7): continue
        b, n = CH[c]; L_ = R.length(c)
        if L_ < 18: continue
        mid = R.at(c, L_ / 2)
        if not (urban.contains(Point(mid[0], mid[1])) or urban.contains(Point(X[b], Z[b])) and urban.contains(Point(X[b + n - 1], Z[b + n - 1]))): continue
        tag = R.atab[SA[b]]['sw']; r = h32(int(X[b]), int(Z[b]), 5)
        if tag in ('no', 'none', 'separate'): continue
        both = tag in ('both', 'yes') or cl <= 4; sides = (1, -1) if both or r < .35 else ((1,) if tag == 'right' or tag != 'left' and r < .75 else (-1,)) if r < .9 or tag else ()
        for sd in sides: walks[c, sd] = (0., 1.75, 1) if cl <= 4 else (1.0, 1.25, 0)      # rés az úttól, szélesség, kiemelt szegély
    for x_, z_, r_ in getattr(R, 'rings', ()):                 # körforgalom: a körpálya és a kettéváló ágak külső oldalán összefüggő járda, ha bármelyik ágon van
        cs = {int(R.chain_of[k]) for k in np.nonzero(np.hypot(X - x_, Z - z_) < r_ + 16)[0]}; cs = [c for c in cs if R.cc[c] in (3, 4, 5, 6)]
        if sum((c, sd) in walks and walks[c, sd][2] == 1 for c in cs for sd in (1, -1)) < 2: continue
        for c in cs:
            if A['ow'][SA[CH[c][0]]] and R.length(c) < 90:
                for sd in (1, -1): walks[c, sd] = (0., 1.75, 1)
    print('járdás útoldal', len(walks), f'{time.time()-t0:.1f}s')
    # ---------- telkek: kerítés, kapubeálló, kertfák
    lots = collections.defaultdict(list); STREET = {3, 4, 5, 6, 7, 2}
    cen = np.array([(b[0].centroid.x, b[0].centroid.y) for b in B])
    main_b = [i for i, b in enumerate(B) if b[1] in (0, 3) and b[0].area > 42]
    for i in main_b:
        x, z = cen[i]; d, k, t = R.near(x, z, 42, STREET)
        if k < 0 or A['br'][SA[k]]: continue
        c = R.chain_of[k]; ux, uz = X[k + 1] - X[k], Z[k + 1] - Z[k]; sd = 1 if ux * (z - Z[k]) - uz * (x - X[k]) > 0 else -1; lots[c, sd].append((S[k] + t * R.L[k], i, d))
    fences, drive = [], []
    btree = bt
    def free(x, z, rb, rr):
        p = Point(x, z)
        return rs.dist(x, z, rr + .5, True) >= rr and not len(btree.query(p, predicate='dwithin', distance=rb)) and not len(ut.query(p, predicate='dwithin', distance=rr)) and not len(rlt.query(p, predicate='dwithin', distance=max(0, rr - .3)))
    def do_lot(key):
        (c, sd), L = key; fences, drive, pts = [], [], []
        def add(kind, x, z, y=0.0, aux=0):
            if X0 < x < X1 and Z0 < z < Z1: pts.append((PT[kind], x, z, y, int(aux)))
        L.sort(); b, n = CH[c]; sl = R.length(c); w_ = float(np.max(hw[b:b + n])); line = LineString(R.pts(c))
        # hátsó épületek kiszűrése: túl közeli vetületnél az utcához közelebbi marad
        F = []
        for s, i, d in L:
            if F and s - F[-1][0] < 7:
                if d < F[-1][2]: F[-1] = (s, i, d)
            else: F.append((s, i, d))
        for q, (s, i, d) in enumerate(F):
            a = max(0, s - 13 if q == 0 else max(s - 16, (F[q - 1][0] + s) / 2)); e_ = min(sl, s + 13 if q == len(F) - 1 else min(s + 16, (F[q + 1][0] + s) / 2))
            if e_ - a < 5: continue
            P = bp[i]; front = max(0, line.distance(P)); wk = walks.get((c, sd)); lo_ = w_ + (wk[0] + wk[1] + .3 if wk else 1.0); df = max(lo_, min(max(lo_, w_ + 2.6) + .8 * h32(c, 3), front + .25)); r1, r2 = h32(i, 21), h32(i, 22)
            ty = FT['ironwall'] if r1 < .40 else FT['mesh'] if r1 < .56 else FT['wood'] if r1 < .70 else FT['wall'] if r1 < .78 else FT['hedge'] if r1 < .90 else FT['sheet'] if r1 < .95 else FT['stone']
            sub = substring(line, a, e_)
            if sub.length < 5: continue
            o = sub.offset_curve(sd * df)
            if o.is_empty or o.geom_type != 'LineString': continue
            o = rs.clip(o, .55, True); near = [bp[j] for j in btree.query(o.buffer(.3))]
            if near: o = o.difference(shapely.union_all(near).buffer(.05))
            # kapu: a ház szélesebb oldalán
            pr = line.project(P.centroid); hb = math.sqrt(P.area) / 2; right = (e_ - pr) > (pr - a); gs = (min(e_ - 2.4, pr + hb + 2.6) if right else max(a + 2.4, pr - hb - 2.6)); gx, gz, gh, ux, uz, _k = R.at(c, gs)
            gp = (gx - uz * sd * df, gz + ux * sd * df); gap = Point(gp).buffer(1.75)
            has = False
            for l in flat(o):
                if l.geom_type != 'LineString' or l.length < .8: continue
                if l.distance(Point(gp)) < .3: has = True
                for m in flat(l.difference(gap)):
                    if m.geom_type == 'LineString' and m.length > .7: fences.append((np.asarray(m.simplify(.05).coords), ty, i))
            if has and rs.dist(gp[0], gp[1], 3, True) > .8:
                add('gate', gp[0], gp[1], yaw(ux, uz), (ty << 8) | int(r2 * 255))
                depth = max(1.5, min(front + 1.5, 14)); q0 = (gx - uz * sd * (w_ - .15), gz + ux * sd * (w_ - .15)); q1 = (gx - uz * sd * (df + depth * .8), gz + ux * sd * (df + depth * .8))
                drive.append((np.array([q0, gp, q1]), 2.7, 2 if r2 < .5 else 3))
            # oldalkerítés hátrafelé a telekhatáron
            if q < len(F) - 1 and F[q + 1][0] - s < 34 and r2 > .12:
                x, z, h, ux, uz, _k = R.at(c, e_); D = 24 + 10 * h32(i, 23); l = LineString([(x - uz * sd * (df + .1), z + ux * sd * (df + .1)), (x - uz * sd * (df + D), z + ux * sd * (df + D))])
                nb = [bp[j] for j in btree.query(l.buffer(.4))]
                if nb: l = l.difference(shapely.union_all(nb).buffer(.2))
                l = rs.clip(l, .5, True)
                for m in flat(l):
                    if m.geom_type == 'LineString' and m.length > 2: fences.append((np.asarray(m.coords), FT['mesh'] if r2 < .74 else FT['hedge'] if r2 < .86 else FT['wood'], i))
            # hátsó kerítés a kert végében
            if h32(i, 24) < .5:
                D = front + 4 + math.sqrt(P.area) + 13 + 8 * h32(c, sd, 25); q_ = [R.at(c, v) for v in (a + .2, e_ - .2)]; l = LineString([(v[0] - v[4] * sd * D, v[1] + v[3] * sd * D) for v in q_]); nb = [bp[j] for j in btree.query(l.buffer(.6))]
                if nb: l = l.difference(shapely.union_all(nb).buffer(.4))
                for m in flat(rs.clip(l, .8, True)):
                    if m.geom_type == 'LineString' and m.length > 3 and rs.dist(m.centroid.x, m.centroid.y, 12, True) >= 5: fences.append((np.asarray(m.coords), FT['mesh'] if r1 < .6 else FT['hedge'] if r1 < .85 else FT['wood'], i))
            # kertfák, bokrok
            for m in range(6):
                if h32(i, 31, m) > (.66, .56, .42, .3, .4, .26)[m]: continue
                sa = a + 1.5 + (e_ - a - 3) * h32(i, 32, m); dd = (df + 1.4 + (front - df) * h32(i, 33, m)) if m == 3 and front - df > 4 else front + 4 + math.sqrt(P.area) * .8 + (16 if m < 4 else 26) * h32(i, 34, m)
                x, z, h, ux, uz, _k = R.at(c, sa); tx, tz = x - uz * sd * dd, z + ux * sd * dd
                if free(tx, tz, 1.6, 1.2):
                    v = h32(i, 35, m); kd = 'tree' if v < .5 else 'conifer' if v < .68 else 'bush' if v < .8 else 'birch' if v < .88 else 'plum' if v < .94 else 'poplar'
                    add(kd, tx, tz, v * 6.28, int(110 + 120 * h32(i, 36, m)) if m != 3 else 120)
        return fences, drive, pts
    global _DO; _DO = do_lot
    with Pool(14) as pool:
        for f_, d_, p_ in pool.imap(_lot, sorted(lots.items(), key=lambda q: q[0]), chunksize=24): fences += f_; drive += d_; pts += p_
    print('telkek', sum(len(v) for v in lots.values()), 'kerítés', len(fences), 'kapubeálló', len(drive), f'{time.time()-t0:.1f}s')
    # OSM kerítések
    for wid, (nd, t) in ways.items():
        ba = t.get('barrier')
        if ba in ('fence', 'wall', 'hedge', 'retaining_wall', 'city_wall', 'guard_rail', 'noise_barrier'):
            p = [nodes[n] for n in nd if n in nodes]
            if len(p) < 2 or not (X0 < p[0][0] < X1 and Z0 < p[0][1] < Z1): continue
            ty = {'fence': FT['mesh'], 'wall': FT['wall'], 'hedge': FT['hedge'], 'retaining_wall': FT['stone'], 'city_wall': FT['stone'], 'guard_rail': FT['guard'], 'noise_barrier': FT['noise']}[ba]
            if t.get('wall') == 'noise_barrier': ty = FT['noise']
            for l in flat(rs.clip(LineString(p).simplify(.1), .35, True)):
                if l.geom_type == 'LineString' and l.length > 1: fences.append((np.asarray(l.coords), ty, wid))
    # szalagkorlát: autópálya, autóút, ráhajtók + zajvédő fal házak mellett. A korlát pontról pontra a HELYI útszélt követi (egy lánc 2-4 sávos részekből áll, a láncra vett középérték az úttestre tenné)
    drv = sg[np.isin(A['c'][SA[sg]], [0, 1, 2, 3, 4, 5, 6, 7, 8, 13, 14]) & (A['tu'][SA[sg]] == 0)]; dtree = STRtree(shapely.linestrings(np.stack([np.c_[R.X[drv], R.Z[drv]], np.c_[R.X[drv + 1], R.Z[drv + 1]]], 1)))
    def edge(c, sd, off, step=1.5):
        """az út széle off ráhagyással: pontok, ívhossz, magasság, szakasz (sűrítve, a csúcsokkal együtt)"""
        b, n = CH[c]; k = np.arange(b, b + n - 1); m = np.maximum(1, np.ceil(R.L[k] / step)).astype(int); q = np.repeat(k, m); t = (np.arange(m.sum()) - np.repeat(np.cumsum(m) - m, m)) / np.repeat(m, m); q = np.append(q, k[-1]); t = np.append(t, 1.0); W = R.wr if sd > 0 else R.wl
        return R.cross(q, t, sd * (W[q] * (1 - t) + W[q + 1] * t + off)), S[q] + R.L[q] * t, R.hat(q, t), q
    def busy(xy, s_, h, c, buf):
        """fut-e ott másik, azonos szintű út (ráhajtó, kihajtó, másik pálya, vagy önmaga egy hurokban); további eredmény: a legközelebbi idegen út szélének távolsága és lánca"""
        n = len(xy); hit = np.zeros(n, bool); gap = np.full(n, 99.0); a_, b_ = dtree.query(shapely.points(xy), predicate='dwithin', distance=14.0); k = drv[b_]; ex = R.X[k + 1] - R.X[k]; ez = R.Z[k + 1] - R.Z[k]; ll = ex * ex + ez * ez + 1e-9; t = np.clip(((xy[a_, 0] - R.X[k]) * ex + (xy[a_, 1] - R.Z[k]) * ez) / ll, 0, 1)
        qx = xy[a_, 0] - R.X[k] - ex * t; qz = xy[a_, 1] - R.Z[k] - ez * t; w = np.where(-qx * ez + qz * ex > 0, R.wr[k] * (1 - t) + R.wr[k + 1] * t, R.wl[k] * (1 - t) + R.wl[k + 1] * t); g = np.hypot(qx, qz) - w; o = ((R.chain_of[k] != c) | (np.abs(S[k] + R.L[k] * t - s_[a_]) > 60)) & (np.abs(R.hat(k, t) - h[a_]) < 1.4)
        z = np.lexsort((-g[o], a_[o])); who = np.full(n, -1); gap[a_[o][z]] = g[o][z]; who[a_[o][z]] = R.chain_of[k[o][z]]; return gap < buf, gap, who      # a legkisebb kerül utoljára a helyére
    inmap = lambda P: (P[:, 0] > X0) & (P[:, 0] < X1) & (P[:, 1] > Z0) & (P[:, 1] < Z1)
    def runs(ok):
        d = np.diff(np.concatenate([[0], ok.astype(np.int8), [0]])); return zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0])
    up_ = lambda q: (A['br'][SA[q]] > 0) & (A['ly'][SA[q]] > 0) | (A['tu'][SA[q]] > 0)      # hídon a pályalemez saját korlátja áll, alagútban nincs
    def rail(P, ok, ty, c, least, tol):
        for a, b in runs(ok):
            if b - a < 2: continue
            p = P[a:b]; l = LineString(p[np.concatenate([[True], np.hypot(*np.diff(p, axis=0).T) > .02])]) if np.hypot(*np.diff(p, axis=0).T).max() > .02 else None
            if l is not None and l.length > least: fences.append((np.asarray(l.simplify(tol).coords), ty, c))
    GAP = .55
    for c in range(R.nc):
        cl = R.cc[c]
        if cl not in (0, 1, 13): continue
        b, n = CH[c]; L_ = R.length(c)
        if L_ < 30: continue
        for sd in (1, -1):
            P, s_, h_, q_ = edge(c, sd, GAP); E_, _, _, _ = edge(c, sd, 0.); hit, gap, _ = busy(P, s_, h_, c, .4); _, g0, nb = busy(E_, s_, h_, c, 0); base = inmap(P) & ~up_(q_)
            # keskeny elválasztósáv vagy ék: két pálya közé egyetlen korlát fér, középre; a fontosabb (azonos rangnál a kisebb sorszámú) pálya teszi le
            slim = base & (g0 > .3) & (g0 < 1.6)
            for u, v, w in ((slim, 7, False), (~slim & base, 9, True)):      # néhány méteres ide-oda váltás kisimítva
                for a, b_ in list(runs(u)):
                    if s_[min(b_, len(s_) - 1)] - s_[a] < v and (not w or (a > 0 and b_ < len(slim) and slim[a - 1] and slim[b_] and g0[a:b_].max() < 2.4)): slim[a:b_] = w
            ok = base & ~hit & ~slim; cand = np.nonzero(ok)[0]
            i_, j_ = rs.T.query(shapely.points(P[cand]), predicate='dwithin', distance=.4); f = (rs.ch[rs.car[j_]] != c) & (gap[cand[i_]] > .4); ok[cand[i_[f]]] = False      # sarokív, parkoló, egyéb burkolat
            rail(P, ok, FT['guard'], c, 8, .04)
            if slim.any():
                O, _, _, _ = edge(c, sd, 1.); M = E_ + (O - E_) * (np.clip(g0, 0, 2.4) / 2)[:, None]; pr = np.where(np.isin(R.cc[nb], (0, 1)), 0, 1); me = 0 if cl in (0, 1) else 1; slim &= (nb >= 0) & ((pr > me) | (pr == me) & (nb > c)); J = np.nonzero(slim)[0]; i_, j_ = rs.T.query(shapely.points(M[J]), predicate='dwithin', distance=.12); slim[J[i_[np.isin(rs.kind[rs.car[j_]], (2, 3))]]] = False
                for a, b_ in list(runs(slim)): slim[max(0, a - 1):a] |= base[max(0, a - 1):a] & (g0[max(0, a - 1):a] > 1.); slim[b_:b_ + 1] |= base[b_:b_ + 1] & (g0[b_:b_ + 1] > 1.)
                rail(M, slim, FT['guard'], c, 5, .04)
            if cl == 1 and sd == 1:
                Q, _, _, qn = edge(c, sd, 3.2); d = 0; run = None; zone = np.zeros(len(Q), bool)
                while d < L_:
                    x, z, h, ux, uz, _k = R.at(c, d); bx, bz = x - uz * 55, z + ux * 55; m = len(btree.query(Point(bx, bz).buffer(45))) >= 5
                    if m and run is None: run = d
                    if (not m or d + 40 >= L_) and run is not None:
                        if d - run > 80: zone |= (s_ >= run) & (s_ <= d)
                        run = None
                    d += 40
                zone &= inmap(Q) & ~up_(qn); cand = np.nonzero(zone)[0]
                if len(cand): i_, _j = rs.T.query(shapely.points(Q[cand]), predicate='dwithin', distance=1.6); zone[cand[i_]] = False; rail(Q, zone, FT['noise'], c, 30, .08)
            d = 25.0
            while d < L_:                      # vezetőoszlop
                x, z, h, ux, uz, _k = R.at(c, d); p = roadside(c, d, sd, .9, 1.5) if A['ly'][SA[_k]] == 0 else None; d += 50
                if p: add('delineator', p[0], p[1], yaw(-ux, -uz))
    # becsatlakozások: a két út közti lekerekítő ív szélét egyik út korlátja sem követi -> a burkolat tényleges körvonala mentén pótolva, ahol még nincs korlát
    big = {0, 1, 13}; F = []; K3 = np.nonzero(rs.kind == 3)[0]; near_big = STRtree(R.lines[np.isin(R.cc[R.chain_of[sg]], list(big))]); a_, _b = near_big.query(rs.P[K3], predicate='dwithin', distance=12.); n1 = len(fences)
    for i in K3[np.unique(a_)]:
        q = rs.near(rs.P[i], .06); cl_ = {int(R.cc[rs.ch[j]]) for j in q if rs.kind[j] == 0}
        if cl_ and cl_ <= big: F.append(i)
    GT = STRtree([LineString(f[0]) for f in fences if f[1] == FT['guard']]); GL = GT.geometries
    ends = [Point(R.X[k], R.Z[k]) for c in range(R.nc) if R.cc[c] in big and R.length(c) >= 30 for k in (CH[c][0], CH[c][0] + CH[c][1] - 1)]
    grp = [g for g in flat(shapely.union_all([rs.P[i].buffer(18) for i in F] + [p.buffer(18) for p in ends])) if X0 < g.centroid.x < X1 and Z0 < g.centroid.y < Z1]
    for g in grp:      # a csomópont körüli burkolat együttes körvonala; csak a nagy utaké, más (városi) úthoz közel nem
        J = rs.near(g, 8.); k0 = rs.kind[J] == 0; bg = np.array([k and int(R.cc[max(0, rs.ch[j])]) in big for j, k in zip(J, k0)], bool); oth = J[k0 & ~bg]; fl = J[(rs.kind[J] == 3) & np.isin(J, F)]
        O = shapely.union_all(rs.P[J]).buffer(GAP).boundary.intersection(shapely.union_all(rs.P[np.concatenate([J[bg], fl])]).buffer(GAP + .06)).intersection(g)
        if len(oth): O = O.difference(shapely.union_all(rs.P[oth]).buffer(3.))
        q = GT.query(g, predicate='intersects')
        if len(q): O = O.difference(shapely.union_all(GL[q]).buffer(.45, cap_style='flat'))
        if len(uq := ut.query(g, predicate='dwithin', distance=1.)): O = O.difference(shapely.union_all(UP[uq]).buffer(.3))
        for l in flat(shapely.line_merge(O) if O.geom_type == 'MultiLineString' else O):
            if l.geom_type == 'LineString' and l.length > 1.5 and X0 < l.coords[0][0] < X1 and Z0 < l.coords[0][1] < Z1: fences.append((np.asarray(l.simplify(.04).coords), FT['guard'], 1))
    print('szalagkorlát a becsatlakozó íveknél', len(grp), 'csomópont', len(fences) - n1, 'darab')
    # a térképrészek határán minden kerítést el kell vágni: egy darabot csak a saját térképrésze rajzol ki, a saját talajával (a hosszú korlát különben messze lebegne vagy meg sem jelenne)
    def split(p):
        seg = p[1:] - p[:-1]; T = [np.zeros(1)]; out = []
        for i in range(len(seg)):
            t = [0.]
            for a, o in ((0, X0), (1, Z0)):
                u, v = (p[i, a] - o) / CHUNK, (p[i + 1, a] - o) / CHUNK
                if abs(v - u) > 1e-9: t += [(g - u) / (v - u) for g in range(math.floor(min(u, v)) + 1, math.ceil(max(u, v)))]
            out.append(sorted(q for q in t if 0 <= q < 1))
        L = []; cur = [p[0]]; key = None
        for i, t in enumerate(out):
            for j, a in enumerate(t):
                e = t[j + 1] if j + 1 < len(t) else 1.; m = p[i] + seg[i] * (a + e) / 2; k = (math.floor((m[0] - X0) / CHUNK), math.floor((m[1] - Z0) / CHUNK))
                if key is not None and k != key and len(cur) > 1: L.append(np.array(cur)); cur = [cur[-1]]
                key = k; cur.append(p[i] + seg[i] * e)
        if len(cur) > 1: L.append(np.array(cur))
        return [q for q in L if np.hypot(*np.diff(q, axis=0).T).sum() > .12] or [p]
    n0 = len(fences); fences = [(q, ty, i) for p, ty, i in fences for q in split(np.asarray(p, float))]
    print('kerítés+korlát', n0, '→ térképrészenként', len(fences), f'{time.time()-t0:.1f}s')
    # ---------- villanyoszlopok vezetékkel, kandeláberek, magas oszlopok
    wires = []
    CEN = Point(-60, 60)
    for c in range(R.nc):
        cl = R.cc[c]; b, n = CH[c]; L_ = R.length(c)
        if cl in (3, 4, 5, 6, 7) and L_ > 30:
            m = R.at(c, L_ / 2)
            if not urban.contains(Point(m[0], m[1])): continue
            sd = 1 if h32(int(X[b]), int(Z[b]), 8) < .5 else -1; d = 9 + 10 * h32(int(X[b]), 9); prev = None; latt = h32(int(X[b]), 10) < (.5 if cl <= 4 else .12)
            old = cl <= 4 and CEN.distance(Point(m[0], m[1])) < 520       # belváros: zöld díszkandeláber
            while d < L_ - 5:
                x, z, h, ux, uz, k = R.at(c, d); w_ = hw[k] + (.5 if walks.get((c, sd), (1,))[0] and (c, sd) in walks else 1.0 if cl > 4 else 2.1); px, pz = x - uz * sd * w_, z + ux * sd * w_
                if free(px, pz, .5, .35):
                    y = yaw(uz * sd, -ux * sd)
                    if old:
                        add('lamp_old', px, pz, y); prev = None
                        px2, pz2 = x + uz * sd * w_, z - ux * sd * w_
                        if free(px2, pz2, .5, .3) and int(d / 34) % 2: add('lamp_old', px2, pz2, yaw(-uz * sd, ux * sd))
                    else:
                        i = len(pts); add('pole', px, pz, y, (1 if latt else 0) | (2 if h32(int(px), int(pz)) < .8 else 0))
                        if len(pts) > i:
                            if prev is not None and d - prev[1] < 62: wires.append((prev[0], i))
                            prev = (i, d)
                else: prev = prev if prev and d - prev[1] < 30 else None
                d += 34 if old else 37
        elif cl in (0, 1, 13, 2) and L_ > 40:
            d = 20
            while d < L_:
                x, z, h, ux, uz, k = R.at(c, d)
                if A['lit'][SA[k]] and not A['br'][SA[k]]:
                    px, pz = x - uz * (R.wr[k] + 2.0), z + ux * (R.wr[k] + 2.0)
                    if free(px, pz, .5, .4): add('highmast', px, pz, yaw(uz, -ux))
                d += 44
        elif cl == CI['rail'] and L_ > 60:
            d = 15; sd = 1 if h32(c, 4) < .5 else -1; prev = None
            while d < L_:
                x, z, h, ux, uz, k = R.at(c, d); px, pz = x - uz * sd * 3.1, z + ux * sd * 3.1
                if A['ly'][SA[k]] == 0 and R.near(px, pz, 2.4, {CI['rail'], 6, 5, 4, 3, 7, 8})[1] < 0: add('catenary', px, pz, yaw(uz * sd, -ux * sd))
                d += 58
    for nid, t in ntags.items():
        if nid not in nodes: continue
        x, z = nodes[nid]
        if not (X0 < x < X1 and Z0 < z < Z1): continue
        hx, am, na, mm = t.get('highway'), t.get('amenity'), t.get('natural'), t.get('man_made')
        if hx == 'street_lamp': add('lamp', x, z, 0)
        elif hx == 'bus_stop':
            d, k, tt = R.near(x, z, 14, DRIVE)
            if k >= 0 and R.ground[k]:
                c = R.chain_of[k]; ux, uz = X[k + 1] - X[k], Z[k + 1] - Z[k]; sd = 1 if ux * (z - Z[k]) - uz * (x - X[k]) > 0 else -1; s_ = S[k] + tt * R.L[k]; p = roadside(c, s_, sd, .65, 6)
                if not p: continue
                add('bus_stop', p[0], p[1], yaw(-p[2] * sd, -p[3] * sd))
                if t.get('shelter') == 'yes' or t.get('shelter') != 'no' and h32(nid) < .55:
                    for ds in (4, -4, 7, -7):
                        s2 = s_ + ds * sd
                        if not 1 < s2 < R.length(c) - 1: continue
                        q = roadside(c, s2, sd, 1.95 if (c, sd) in walks else 1.7, 3)
                        if q and all(rs.dist(q[0] + q[2] * e, q[1] + q[3] * e, 3) > 1.2 for e in (-2, 2)) and not len(btree.query(Point(q[0], q[1]).buffer(2.4))): add('shelter', q[0], q[1], yaw(q[3] * sd, -q[2] * sd)); break
        elif na == 'tree': add('conifer' if t.get('leaf_type') == 'needleleaved' else 'tree', x, z, h32(nid) * 6.28, 130 + 90 * h32(nid, 2))
        elif am == 'bench': add('bench', x, z, math.radians(-(float(re.sub('[^0-9.]', '', t.get('direction', '0')) or 0))))
        elif am == 'waste_basket': add('bin', x, z)
        elif am in ('drinking_water',) or mm == 'water_tap': add('well', x, z)
        elif am == 'fountain': add('fountain', x, z)
        elif am == 'telephone': add('phonebox', x, z)
        elif am == 'parcel_locker': add('parcel', x, z)
        elif mm == 'street_cabinet': add('cabinet', x, z)
        elif mm == 'flagpole': add('flagpole', x, z)
        elif hx == 'traffic_mirror': add('mirror', x, z)
        elif t.get('leisure') == 'picnic_table': add('picnic', x, z)
        elif t.get('historic') in ('memorial', 'monument', 'wayside_cross', 'wayside_shrine') or t.get('tourism') == 'artwork': add('statue', x, z, 0, 1 if 'wayside' in t.get('historic', '') else 0)
        elif t.get('power') == 'tower': pass
    # fasorok
    for wid, (nd, t) in ways.items():
        if t.get('natural') == 'tree_row':
            p = [nodes[n] for n in nd if n in nodes]
            if len(p) < 2: continue
            l = LineString(p); d = 2
            while d < l.length:
                q = l.interpolate(d)
                if free(q.x, q.y, 1.2, .8): add('poplar' if h32(wid) < .25 else 'tree', q.x, q.y, d % 6, 140 + 60 * h32(wid, int(d)))
                d += 7.5
    # távvezeték-oszlopok
    plines = []
    for wid, (nd, t) in ways.items():
        if t.get('power') == 'line':
            pr = None
            for n in nd:
                if n not in nodes or ntags.get(n, {}).get('power') not in ('tower', 'portal'): continue
                x, z = nodes[n]
                if not (X0 < x < X1 and Z0 < z < Z1): pr = None; continue
                plines.append((wid, n, x, z))
    tw = {}; prv = None
    for j, (wid, n, x, z) in enumerate(plines):
        nx_ = plines[j + 1] if j + 1 < len(plines) and plines[j + 1][0] == wid else None; pv = plines[j - 1] if j and plines[j - 1][0] == wid else None; a, b_ = pv or (0, 0, x, z), nx_ or (0, 0, x, z)
        if n not in tw: tw[n] = len(pts); add('tower', x, z, yaw(b_[2] - a[2], b_[3] - a[3]), 0)
        if pv and pv[1] in tw and tw[pv[1]] != tw[n]: wires.append((tw[pv[1]], tw[n]))
    # ---------- táblák: sebesség, helységnév, portálok
    adm = {}
    from areas import rings
    for rid, mem, t in rels:
        if t.get('admin_level') == '8' and t.get('name'):
            g = rings(mem, ways, nodes, ('outer',)); 
            if g: adm[t['name']] = unary_union(g)
    speeds = 0
    for c in range(R.nc):
        cl = R.cc[c]
        if cl not in (0, 1, 2, 3, 4, 5, 13): continue
        b, n = CH[c]; hist = None
        for i in range(b, b + n - 1):
            sp = A['sp'][SA[i]]
            if hist is not None and sp != hist:
                for f_, v_ in ((1, sp), (-1, hist)):
                    if A['ly'][SA[i]] or f_ < 0 and A['ow'][SA[i]]: continue
                    p = roadside(c, S[i], f_, .8)
                    if p: add('sign_speed', p[0], p[1], yaw(-p[2] * f_, -p[3] * f_), v_); speeds += 1
            hist = sp
    ue = urban.buffer(30).buffer(-30); big_urb = unary_union([g for g in flat(ue) if g.area > 2.5e5]).buffer(12)
    town = 0; bl = big_urb.boundary
    for c in range(R.nc):
        if R.cc[c] not in (2, 3, 4): continue
        l = LineString(R.pts(c)); I = l.intersection(bl)
        for g in flat(I):
            p = g if g.geom_type == 'Point' else g.centroid; s_ = l.project(p); x, z, h, ux, uz, k = R.at(c, s_)
            ins = big_urb.contains(Point(x + ux * 60, z + uz * 60)); out_ = big_urb.contains(Point(x - ux * 60, z - uz * 60))
            if ins == out_: continue
            f = 1 if ins else -1; q = Point(x + ux * f * 80, z + uz * f * 80); nm = next((n_ for n_, g_ in adm.items() if g_.contains(q)), None)
            if not nm: continue
            p1, p2 = roadside(c, s_, f, 1.3), roadside(c, s_, -f, 1.3)
            if not p1: continue
            tid = len(texts); texts.append(nm); add('sign_town', p1[0], p1[1], yaw(-ux * f, -uz * f), tid); town += 1
            if p2: add('sign_town_end', p2[0], p2[1], yaw(ux * f, uz * f), tid)
    gan = []
    names = {'Pécel': (0, 0)}
    for nid, L in R.jn.items():
        big_ = [(c, k) for c, k in L if R.cc[c] in (0, 1)]; rm = [(c, k) for c, k in L if R.cc[c] == 13 and k < CH[c][1] - 1]
        if not big_ or not rm: continue
        for c, k in big_:
            if k == 0: continue
            rc, rk = rm[0]
            if rk != 0: continue
            # célok: a ráhajtólánc mentén talált destination, különben a legközelebbi település az irányban
            b, n = CH[rc]; ds = []; rf = []
            for a in dict.fromkeys(SA[b:b + n]):
                if R.atab[a]['dest']: ds += R.atab[a]['dest'].split(';')
                if R.atab[a]['dref']: rf += R.atab[a]['dref'].split(';')
            t = ntags.get(nid, {})
            if not ds:
                e_ = b + n - 1; d_, kk, _t = R.near(X[e_], Z[e_], 25, {2, 3, 4, 5}); cand = []
                for nn, tt in ntags.items():
                    if tt.get('place') in ('town', 'village', 'suburb') and nn in nodes and tt.get('name'):
                        q = nodes[nn]; dd = math.hypot(q[0] - X[e_], q[1] - Z[e_]); cand.append((dd * (1 if tt['place'] != 'suburb' else 1.5), tt['name']))
                ds = [c_[1] for c_ in sorted(cand)[:2]]; rf = [R.atab[SA[kk]]['ref']] if kk >= 0 and R.atab[SA[kk]]['ref'] else []
            i = CH[c][0] + k
            for back, kind in ((520, 1), (30, 2)):
                s_ = S[i] - back
                if s_ < 5: continue
                x, z, h, ux, uz, kq = R.at(c, s_)
                gan.append(dict(x=round(x, 2), z=round(z, 2), h=round(h, 2), y=round(yaw(-ux, -uz), 4), wl=round(float(R.wl[kq]), 2), wr=round(float(R.wr[kq]), 2), k=kind, d=ds[:3], r=list(dict.fromkeys(rf))[:3], j=t.get('ref', ''), own=R.atab[SA[kq]]['ref']))
    print('sebességtábla', speeds, 'helységnév', town, 'portál', len(gan), 'pontok', len(pts), 'vezeték', len(wires), f'{time.time()-t0:.1f}s')
    # ---------- végső ellenőrzés: tárgy nem állhat úttesten, sínen, épületben
    MAR = {2: .8, 3: .8, 4: .7, 5: 3, 12: .3, 14: 1.1, 15: .5, 18: .6, 20: .7, 27: .8, 28: 1.5, 31: .6, 32: 1.5, 33: .9, 34: .5, 36: .8, 37: .8, 40: 1, 42: .8}; SKIP = {21, 22, 6}; keepi, moved, lost = [], 0, 0
    P_ = shapely.points([(p[1], p[2]) for p in pts]); mr = np.array([MAR.get(p[0], .3) for p in pts]); bad = np.zeros(len(pts), bool)
    qa, _ = rs.T.query(P_, predicate='dwithin', distance=mr - .03); bad[qa] = True; qa, _ = rlt.query(P_, predicate='intersects'); bad[qa] = True; qa, _ = btree.query(P_, predicate='intersects'); bad[qa] = True
    for i, p in enumerate(pts):
        if not bad[i] or p[0] in SKIP: keepi.append(i); continue
        k, x, z, y, aux = p; m = MAR.get(k, .3); best = None
        for r in (.4, .8, 1.3, 1.9, 2.6, 3.4, 4.4, 5.6):
            for q in range(16):
                u, v = x + r * math.cos(q * math.pi / 8), z + r * math.sin(q * math.pi / 8); pp = Point(u, v)
                if rs.dist(u, v, m + .1) >= m and not len(btree.query(pp, predicate='dwithin', distance=.25)) and not len(rlt.query(pp, predicate='intersects')): best = (u, v); break
            if best: break
        if best: pts[i] = (k, best[0], best[1], y, aux); keepi.append(i); moved += 1
        else: lost += 1
    new = {o: n for n, o in enumerate(keepi)}; pts = [pts[i] for i in keepi]; wires = [(new[a], new[b]) for a, b in wires if a in new and b in new]; print('tárgyak: arrébb téve', moved, 'elhagyva', lost, 'marad', len(pts), f'{time.time()-t0:.1f}s')
    # ---------- vizek
    ws, wx, wz, wh_ = [0], [], [], []
    for g, t in ar['water']:
        if g.area < 25: continue
        g = g.simplify(.6)
        for q in flat(g):
            p = np.asarray(q.exterior.coords)[:-1]
            if len(p) < 3 or not (X0 < p[0][0] < X1 and Z0 < p[0][1] < Z1): continue
            lv = float(np.percentile(dem.at(p[:, 0], p[:, 1]), 20)); wx += list(p[:, 0]); wz += list(p[:, 1]); ws.append(len(wx)); wh_.append(lv)
    # ---------- kiírás
    dq = lambda a: np.diff(np.round(np.asarray(a) * 100).astype(np.int64), prepend=0).astype(np.int32)
    js, jc, jk, jt = [0], [], [], []
    for ty, L in jrows:
        for c, k in L: jc.append(c); jk.append(k)
        js.append(len(jc)); jt.append(ty)
    keys = ('c', 'lanes', 'ow', 'sp', 's', 'br', 'tu', 'ly', 'lit', 'name', 'ref', 'rb', 'lm', 'steps')
    uniq, remap = {}, np.zeros(len(R.atab), np.uint16)
    for i, a in enumerate(R.atab): remap[i] = uniq.setdefault(tuple(a[k] for k in keys), len(uniq))
    write_bundle('roads', dict(cs=np.concatenate([CH[:, 0], [R.N]]).astype(np.uint32), x=dq(X), z=dq(Z), h=dq(H), wl=np.clip(np.round(R.wl * 10), 1, 255).astype(np.uint8), wr=np.clip(np.round(R.wr * 10), 1, 255).astype(np.uint8), sa=remap[SA],
        js=np.array(js, np.uint32), jc=np.array(jc, np.uint32), jk=np.array(jk, np.uint16), jt=np.array(jt, np.uint8)),
        dict(cls=CLS, attr_keys=keys, attr=[list(k) for k in uniq], gantry=gan))
    pickle.dump(dict(walks=walks, drive=drive, dec=dec, pts=pts), open(os.path.join(CACHE, 'extrasB.pkl'), 'wb'), protocol=4)
    fc = np.concatenate([[0], np.cumsum([len(a[0]) for a in fences])]).astype(np.uint32); fp = np.concatenate([a[0] for a in fences]); pa = np.array([(p[1], p[2]) for p in pts])
    write_bundle('extras', dict(
        fs=fc, fx=dq(fp[:, 0]), fz=dq(fp[:, 1]), ft=np.array([f[1] for f in fences], np.uint8), fr=np.array([int(h32(f[2], 40) * 255) for f in fences], np.uint8),
        pk=np.array([p[0] for p in pts], np.uint8), px=dq(pa[:, 0]), pz=dq(pa[:, 1]), py=np.array([round(((p[3] + math.pi) % (2 * math.pi) - math.pi) * 10000) for p in pts], np.int16), pa=np.array([p[4] for p in pts], np.uint16),
        wa=np.array([w[0] for w in wires], np.uint32), wb=np.array([w[1] for w in wires], np.uint32),
        ws=np.array(ws, np.uint32), wx=dq(wx), wz=dq(wz), wh=np.array(wh_, np.float32)), dict(texts=texts, pt=PT, ft=FT))
    h = dem.h; write_bundle('dem', dict(h=np.round((h - 90) * 100).astype(np.uint16).ravel()), dict(w=h.shape[1], h=h.shape[0], step=DEM_STEP, x0=DEM_X0, z0=DEM_Z0, base=90, q=.01))
    pl = [dict(n=t['name'], k=t['place'], x=round(nodes[n][0]), z=round(nodes[n][1])) for n, t in ntags.items() if t.get('place') and t.get('name') and n in nodes]
    json.dump(dict(x0=X0, z0=Z0, chunk=CHUNK, ncx=NCX, ncz=NCZ, lat0=LAT0, lon0=LON0, kx=KX, kz=KZ, places=pl), open(os.path.join(OUT, 'meta.json'), 'w'), ensure_ascii=False)
    print('extras kész', f'{time.time()-t0:.1f}s')

if __name__ == '__main__': main()
