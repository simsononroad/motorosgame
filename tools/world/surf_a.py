"""Egységes útfelület, 1. rész: átfedés nélküli úttest (rangsor szerint levágva), íves sarkok, parkolók, burkolatijel-vágások -> surfA.pkl"""
import collections, math, os, pickle, sys, time
from multiprocessing import get_context; Pool = get_context("fork").Pool      # a Python 3.14 alapja (forkserver) nem örökli a globális változókat
import numpy as np, shapely
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon, box
from common import *
from roads import CLS, CI, DRIVE
from net import Net, PR, PATHS, RIB, flat, polys, cutpairs

RHO = np.array([12, 12, 9, 8, 7, 6, 5, 4, 3.2, 3, 0, 0, 0, 1.3, 7, 0, 0, 0], float)     # sarokív sugara a mellékút osztálya szerint
SURF_OF = lambda sf, d=0: 1 if sf.startswith('concrete') else 2 if sf in ('paving_stones', 'sett', 'cobblestone', 'bricks', 'grass_paver') else 3 if sf in ('gravel', 'fine_gravel', 'compacted', 'pebblestone', 'unpaved') else 6 if sf in ('ground', 'dirt', 'grass', 'earth', 'sand') else d

R = RK = GQ = GT = G = BT = BP = DR = None
def setup():
    global R, RK, G, GQ, GT, BP, BT, DR
    R = Net(); RK = R.rank; G = np.nonzero(R.ground)[0]; GQ = R.quad(G); GT = STRtree(GQ); DR = np.isin(R.A['c'][R.SA[G]], list(DRIVE))
    BP = [b[0] for b in pickle.load(open(os.path.join(CACHE, 'buildings.pkl'), 'rb'))]; BT = STRtree(BP)

def arm(c, k, st):
    """irány a csomóponttól a láncon"""
    b, n = R.CH[c]; i = b + k; j = i
    while 0 <= j + st - b < n and abs(R.S[j] - R.S[i]) < 5: j += st
    dx, dz = R.X[j] - R.X[i], R.Z[j] - R.Z[i]; l = math.hypot(dx, dz) or 1; return dx / l, dz / l

def fillet(nid):
    L = [(c, k) for c, k in R.jn[nid] if R.cc[c] in DRIVE and R.ground[R.CH[c][0] + min(k, R.CH[c][1] - 2)]]; out = []
    if len({c for c, k in L}) < 2: return out
    hw = lambda c, k: max(R.wl[R.CH[c][0] + k], R.wr[R.CH[c][0] + k]); i0 = R.CH[L[0][0]][0] + L[0][1]; x, z = R.X[i0], R.Z[i0]
    base = PR[[R.cc[c] for c, k in L]]; thr = np.array([0 < k < R.CH[c][1] - 1 for c, k in L]); ln = np.array([R.length(c) for c, k in L]); o = np.lexsort((-ln, ~thr, -np.round(base / 2.7))); L = [L[i] for i in o]
    for q in range(1, len(L)):
        m, km = L[q]; cm = R.cc[m]; rho = RHO[cm]
        if rho <= 0 or m == L[0][0]: continue
        up = [c for c, k in L[:q]]; ds = [arm(m, km, s) for s, ok in ((-1, km > 0), (1, km < R.CH[m][1] - 1)) if ok]; reach = 0
        for c, k in L[:q]:
            e = arm(c, k, 1 if k < R.CH[c][1] - 1 else -1)
            for d in ds: reach = max(reach, hw(c, k) / max(.3, abs(d[0] * e[1] - d[1] * e[0])))
        ramp = cm == CI['ramp']; reach = 150 if ramp else min(45, reach + 2.4 * rho + 1); disc = Point(x, z).buffer(reach + 3 * rho + 6); i = GT.query(disc); i = i[DR[i]]; ch = R.chain_of[G[i]]
        A = GQ[i[ch == m]]; B = GQ[i[np.isin(ch, up)]]
        if not len(A) or not len(B): continue
        A = shapely.union_all(A); B = shapely.union_all(B); U = A.union(B).buffer(.02); r = rho
        F = U.buffer(r, quad_segs=6).buffer(-r - .001, quad_segs=6).difference(shapely.union_all(GQ[i]).buffer(.004)).intersection(Point(x, z).buffer(reach))
        near = [BP[j] for j in BT.query(F)] if not F.is_empty else []
        if near: F = F.difference(shapely.union_all(near).buffer(.5))
        s = int(R.atab[R.SA[R.CH[m][0] + min(km, R.CH[m][1] - 2)]]['s'])
        for g in polys(F, .02):
            if g.distance(A) < .06 and g.distance(B) < .06: out.append((g.buffer(.03, join_style=2).simplify(.02), s, int(cm), nid, m, L[0][0]))
    return out

def holes(a):
    """forgalmi szigetek: az úttest által teljesen körbezárt kis területek"""
    x, z, T, q = a; g = shapely.union_all(HV[q]).buffer(.03, quad_segs=1, join_style=2); o = []
    for q in polys(g):
        for r in q.interiors:
            h = Polygon(r)
            if h.area < 2200 and x <= h.centroid.x < x + T and z <= h.centroid.y < z + T: o.append(h)
    return o

def main():
    t0 = time.time(); setup(); print('szakasz', len(G), 'szélesség ok', f'{time.time()-t0:.1f}s')
    with Pool(8) as pool: FI = [f for r in pool.imap(fillet, [n for n, L in R.jn.items() if len(L) > 1], chunksize=64) for f in r]
    print('sarokív', len(FI), f'{time.time()-t0:.1f}s')
    # --------- burkolati jelek megszakítása
    hw = np.maximum(R.wl, R.wr); cuts = collections.defaultdict(list); MARK = {0, 1, 2, 3, 4, 5, 6, 13, 14}
    fn = collections.defaultdict(list)
    for f in FI: fn[f[3]].append(f)
    nodes, ntags, ways, rels = load_osm(); dec, jrows = [], []
    def sproj(c, P):       # pontok vetülete a láncra: ívhossz, előjeles oldaltáv
        b, n = R.CH[c]; k = np.arange(b, b + n - 1); dx, dz = R.X[k + 1] - R.X[k], R.Z[k + 1] - R.Z[k]; l2 = dx * dx + dz * dz + 1e-9; o = []
        for x, z in P:
            t = np.clip(((x - R.X[k]) * dx + (z - R.Z[k]) * dz) / l2, 0, 1); d = np.hypot(R.X[k] + t * dx - x, R.Z[k] + t * dz - z); j = int(d.argmin()); sg = 1 if dx[j] * (z - R.Z[k[j]]) - dz[j] * (x - R.X[k[j]]) > 0 else -1; o.append((R.S[k[j]] + t[j] * R.L[k[j]], sg * d[j], k[j]))
        return o
    for nid, L in R.jn.items():
        t = ntags.get(nid, {}); hwy = t.get('highway'); drv = [(c, k) for c, k in L if R.cc[c] in DRIVE]
        ty = {'traffic_signals': 1, 'stop': 2, 'give_way': 3, 'crossing': 4, 'motorway_junction': 5, 'mini_roundabout': 6, 'bus_stop': 7}.get(hwy, 0)
        if t.get('railway') in ('level_crossing', 'crossing'): ty = 8
        if len(L) > 1 or ty: jrows.append((ty, L))
        for c, k in drv:
            b, n = R.CH[c]; i = b + k; s0 = R.S[i]; pe = PR[R.cc[c]]
            if R.cc[c] not in MARK: continue
            dx, dz = arm(c, k, 1 if k < n - 1 else -1); 
            if k == n - 1: dx, dz = -dx, -dz
            for o, ko in drv:
                if o == c: continue
                bo, no = R.CH[o]; io = bo + ko; po = PR[R.cc[o]]
                for st, lim in ((-1, ko > 0), (1, ko < no - 1)):
                    if not lim: continue
                    ex, ez = arm(o, ko, st); sin = abs(dx * ez - dz * ex); side = dx * ez - dz * ex
                    if R.cc[o] == CI['ramp'] and pe >= 9.5:       # ráhajtó/lehajtó: a szélvonal nyitott, amíg össze nem ér
                        far = 0; m = io
                        while (m > bo if st < 0 else m < bo + no - 1) and far < 420:
                            m += st; far = abs(R.S[m] - R.S[io]); d_, k_, _t = R.near(R.X[m], R.Z[m], 40, {R.cc[c]})
                            if d_ > hw[i] + R.wl[m] + .4: break
                        fwd = ex * dx + ez * dz > 0; cuts[c].append((s0 - (4 if fwd else far), s0 + (far if fwd else 4), 4 if side > 0 else 2)); continue
                    if po > pe + .01 or abs(po - pe) <= .01 or not 0 < k < n - 1:
                        r = min(26, hw[io] / max(sin, .3) + .8 + .7 * RHO[R.cc[c]]); cuts[c].append((s0 - r, s0 + r, 7)); continue
                    r = hw[io] / max(sin, .35) + .3; a_, b_ = s0 - r, s0 + r            # a mellékút torkolata: a sarokívek érintési pontjáig
                    for f in fn.get(nid, ()):
                        if f[4] != o: continue
                        p = np.asarray(f[0].exterior.coords)[:-1]; q = [s for s, d, kk in sproj(c, p) if d * side > 0 and abs(abs(d) - (R.wr[kk] if d > 0 else R.wl[kk])) < .12 and abs(s - s0) < 40]
                        if q: a_ = min(a_, min(q) - .15); b_ = max(b_, max(q) + .15)
                    cuts[c].append((a_, b_, 4 if side > 0 else 2))
        yw = lambda ux, uz: math.atan2(ux, uz)
        if hwy == 'crossing' and drv:
            c, k = max(drv, key=lambda q: PR[R.cc[q[0]]]); i = R.CH[c][0] + k
            if R.cc[c] in (2, 3, 4, 5, 6, 7, 14) and t.get('crossing') != 'unmarked' and t.get('crossing:markings') != 'no' and R.ground[min(i, R.N - 2)]:
                ux, uz = arm(c, k, 1 if k < R.CH[c][1] - 1 else -1); dec.append((1, R.X[i], R.Z[i], R.H[i], yw(ux, uz), R.wl[i], R.wr[i], c, R.S[i])); cuts[c].append((R.S[i] - 2.6, R.S[i] + 2.6, 7))
    n0 = sum(map(len, cuts.values())); print('vágás', n0, 'zebra', len(dec), f'{time.time()-t0:.1f}s')
    # --------- darabok: szakasz × vágás
    pk, pa, pb, pm = [], [], [], []
    for k in G:
        c = R.chain_of[k]; s0, L = R.S[k], R.L[k]; cl = [q for q in cuts.get(c, ()) if q[1] > s0 + .02 and q[0] < s0 + L - .02]
        if not cl: pk.append(k); pa.append(0.); pb.append(1.); pm.append(0); continue
        e = sorted({0., L} | {min(L, max(0, v - s0)) for q in cl for v in q[:2]}); e = [v for i, v in enumerate(e) if i == 0 or v - e[i - 1] > .12 or v == L]
        if len(e) > 2 and e[-1] - e[-2] < .12: e.pop(-2)
        for u, v in zip(e, e[1:]):
            m = 0; md = s0 + (u + v) / 2
            for q in cl:
                if q[0] <= md <= q[1]: m |= q[2]
            pk.append(k); pa.append(u / L); pb.append(v / L); pm.append(m)
    pk, pa, pb, pm = np.array(pk), np.array(pa), np.array(pb), np.array(pm, np.uint8); Q = R.quad(pk, pa, pb); T = STRtree(Q); rk = RK[pk] - 1e-6 * pk; print('darab', len(pk), f'{time.time()-t0:.1f}s')
    # --------- átfedések levágása rangsor szerint
    i, j = T.query(Q, predicate='intersects'); ch = R.chain_of[pk]; ok = rk[j] > rk[i]; i, j = i[ok], j[ok]; ar = shapely.area(shapely.intersection(Q[i], Q[j])); ok = ar > .002; i, j = i[ok], j[ok]; u = np.unique(i); V = cutpairs(Q, i, Q[j])
    print('átfedő pár', len(i), 'levágott darab', len(u), 'teljesen eltűnt', int((shapely.area(V) < .001).sum()), f'{time.time()-t0:.1f}s')
    drv = np.isin(R.A['c'][R.SA[pk]], list(DRIVE)); fp = np.array([f[0] for f in FI]); frk = np.array([PR[f[2]] for f in FI]); o = np.argsort(-frk, kind='stable'); FI = [FI[q] for q in o]; fp = fp[o]
    def sub(A, B, eps=.002):
        """A elemei mínusz a rájuk eső B uniója"""
        t = STRtree(B); a, b = t.query(A, predicate='intersects'); return cutpairs(A, a, B[b])
    fp = sub(fp, V[drv]); t = STRtree(fp); a, b = t.query(fp, predicate='intersects'); ok = b < a; fp = cutpairs(fp, a[ok], fp[b[ok]])
    # --------- forgalmi szigetek: a sarokív nem nyeli el őket
    tl = []; vd = V[drv]; vt = STRtree(vd); T_ = 640
    for x in range(X0, X1, T_):
        for z in range(Z0, Z1, T_):
            q = vt.query(box(x - 60, z - 60, x + T_ + 60, z + T_ + 60))
            if len(q): tl.append((x, z, T_, q))
    global HV; HV = vd
    with Pool(8) as pool: H = [h for r in pool.imap_unordered(holes, tl, chunksize=2) for h in r]
    H = [h for h in H if h.area > 5 and h.buffer(-.7).area > 1.5]; ft = STRtree(fp); isl = []; dead = [f[0] for f in FI if f[1] in (0, 1, 2)]
    HA = np.array(H); a, b = ft.query(HA, predicate='intersects'); fp = cutpairs(fp, b, HA[a]); gc = R.near
    for h in H:
        d, k, t = gc(h.centroid.x, h.centroid.y, 60, DRIVE); s = int(R.A['s'][R.SA[k]]) if k >= 0 else 0; c = int(R.A['c'][R.SA[k]]) if k >= 0 else 8; o = h.buffer(-.8).buffer(.8, quad_segs=5)
        for g in polys(h.difference(o), .003): FI.append((g, s, c, 0, 0, 0)); fp = np.append(fp, g)
        if s in (0, 1, 2) and c not in (8, 9): isl += [q for q in polys(o, 3)]
    print('forgalmi sziget', len(isl), f'{time.time()-t0:.1f}s')
    # --------- parkolók, gyalogosterek, benzinkutak
    lots = []
    for wid, (nd, tg) in ways.items():
        if len(nd) < 4 or nd[0] != nd[-1]: continue
        am = tg.get('amenity'); pk_ = am == 'parking' and tg.get('parking') not in ('underground', 'multi-storey', 'rooftop'); sf = tg.get('surface', '')
        if pk_: s = SURF_OF(sf, 2 if tg.get('parking') == 'street_side' and h32(wid) < .5 else 0)
        elif am in ('fuel', 'bus_station'): s = SURF_OF(sf, 0)
        elif tg.get('highway') in ('pedestrian', 'service', 'footway') and tg.get('area') == 'yes': s = SURF_OF(sf, 2 if tg['highway'] != 'service' else 0)
        elif am == 'marketplace': s = SURF_OF(sf, 2)
        else: continue
        p = [nodes[n] for n in nd if n in nodes]
        if len(p) < 4: continue
        q = Polygon(p).buffer(0)
        if q.is_empty or q.area < 12 or not (X0 < q.centroid.x < X1 and Z0 < q.centroid.y < Z1): continue
        lots.append((q, s, 'p' if pk_ else 'a', wid))
    vd = V[drv]; vt = STRtree(vd); ft = STRtree(fp); LO = []
    done = []
    for q, s, kd, wid in sorted(lots, key=lambda q: -q[0].area):
        nb = [vd[i] for i in vt.query(q.buffer(4))] + [fp[i] for i in ft.query(q.buffer(4))]; U = shapely.union_all(nb) if nb else Polygon()
        g = q.union(U).buffer(1.1, join_style=2).buffer(-1.1, join_style=2).intersection(q.buffer(1.6, join_style=2)).difference(U) if nb else q
        bl = [BP[i] for i in BT.query(q)]
        if bl: g = g.difference(shapely.union_all(bl).buffer(.35, join_style=2))
        pr = [o for o in done if o.intersects(g)]
        if pr: g = g.difference(shapely.union_all(pr))
        for h in polys(g.buffer(-.15).buffer(.15, join_style=2), 4): LO.append((h.simplify(.05), s, kd, wid)); done.append(h)
    print('parkoló/burkolt terület', len(LO), f'{sum(l[0].area for l in LO)/1e4:.1f} ha', f'{time.time()-t0:.1f}s')
    np_ = ~drv; V[np_] = sub(sub(V[np_], fp), np.array([l[0] for l in LO]))
    keep = shapely.area(V) > .004
    out = dict(pk=pk[keep], pa=pa[keep], pb=pb[keep], pm=pm[keep], vis=V[keep], fil=[(g, f[1], f[2]) for g, f in zip(fp, FI) if g.area > .01], lots=[(l[0], l[1], l[2], l[3]) for l in LO], isl=isl, cuts=dict(cuts), dec=dec, jrows=jrows)
    pickle.dump(out, open(os.path.join(CACHE, 'surfA.pkl'), 'wb'), protocol=4); print('kész', f'{time.time()-t0:.1f}s')

if __name__ == '__main__': main()
