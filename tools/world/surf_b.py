"""Egységes útfelület, 2. rész: réstelen háló chunkonként (út, sarokív, sziget, járda, szegély, tér, kocsibeálló, padka) + a terep kivágási körvonala -> public/world/surface.bin"""
import collections, math, os, pickle, sys, time
from multiprocessing import get_context; Pool = get_context("fork").Pool      # a Python 3.14 alapja (forkserver) nem örökli a globális változókat
import numpy as np, shapely
from shapely import STRtree
from shapely.geometry import LineString, Point, Polygon, box, MultiLineString
from common import *
from roads import CLS, CI, DRIVE
from net import Net, PR, PATHS, RIB, RoadSurf, flat, polys

LAYER = {0: 0, 1: 2, 2: 3, 3: 5, 6: 6}; PHYS = {0: 0, 1: 1, 2: 2, 3: 3, 6: 6}
SHW = np.array([.95, .95, .75, .65, .5, .45, .35, .3, .3, .35, .25, .2, .25, .95, .6, 0, 0, 0]); SHG = [(0, 1, 2, 13), (3, 4, 14, 5), (6, 7, 8, 9), (10, 11, 12)]
FLAT = np.array([3.4, 3.4, 2.4, 2, 1.8, 1.5, 1.3, 1.2, .9, .7, .4, .4, .5, 3, 2.2, 2.2, 2.2, .6]); SLOPE = np.array([.5, .5, .48, .44, .42, .4, .38, .38, .4, .5, .6, .55, .5, .5, .5, .6, .6, .8])
SLAB, PAVER, ASPH = 4, 3, 0
G = {}

def setup():
    RS = RoadSurf(); R = RS.R; A = RS.A; E = pickle.load(open(os.path.join(CACHE, 'extrasB.pkl'), 'rb')); sg = R.seg; g = np.nonzero(R.ground)[0]
    pads = pickle.load(open(os.path.join(CACHE, 'pads.pkl'), 'rb')) if os.path.exists(os.path.join(CACHE, 'pads.pkl')) else []
    B = [b[0] for b in pickle.load(open(os.path.join(CACHE, 'buildings.pkl'), 'rb'))]
    conn = set()
    for L in R.jn.values():
        cs = {c for c, k in L}
        for a in cs:
            for b in cs:
                if a != b: conn.add(a * 100000 + b)
    dr = [(LineString(d[0]).buffer(d[1] / 2, cap_style='flat', join_style='mitre'), d[2], LineString(d[0])) for d in E['drive']]
    wk = collections.defaultdict(list)
    for (c, sd), v in E['walks'].items(): wk[c].append((sd, *v))
    rails = sg[np.isin(R.A['c'][R.SA[sg]], [CI['rail'], CI['light_rail']]) & (R.A['tu'][R.SA[sg]] == 0) & (R.A['ly'][R.SA[sg]] <= 0)]
    G.update(RS=RS, R=R, A=A, gseg=g, gt=STRtree(R.lines[np.searchsorted(sg, g)]), pads=pads, padt=STRtree([p[0] for p in pads]) if pads else None, B=B, bt=STRtree(B), conn=np.array(sorted(conn), np.int64), dr=dr, drt=STRtree([d[0] for d in dr]) if dr else None, wk=wk,
             isl=A['isl'], islt=STRtree(A['isl']), dem=Dem(), rail=shapely.buffer(R.lines[np.searchsorted(sg, rails)], 2.8, cap_style='flat'), dec=E['dec'], pts=E['pts'], style=style)
    G['railt'] = STRtree(G['rail']); G['dect'] = STRtree([Point(d[1], d[2]) for d in E['dec']]); G['ptt'] = STRtree(shapely.points([(p[1], p[2]) for p in E['pts']])); G['pn'] = len(A['vis'])
    G['rbz'] = np.zeros(R.N, bool)
    for x, z, r in getattr(R, 'rings', ()): G['rbz'] |= np.hypot(R.X - x, R.Z - z) < r + 32
    c = R.A['c'][R.SA]; G['drvseg'] = np.isin(c, list(DRIVE)); hw = np.maximum(R.wl, R.wr); G['hw'] = hw

def cat_union(a): return shapely.union_all(a) if len(a) else Polygon()
def dif(a, b, op='difference'):
    try: return getattr(a, op)(b)
    except shapely.errors.GEOSException: return getattr(shapely, op)(shapely.make_valid(a.buffer(0)), shapely.make_valid(b.buffer(0)), grid_size=.004)
def opening(g, r): return g.buffer(-r, join_style='mitre').buffer(r, join_style='mitre', mitre_limit=2)

def seg_dist(V, k):
    """(csúcs × szakasz): távolság a szalag szélétől (e), magasság a vetületnél (h)"""
    R = G['R']; x0, z0 = R.X[k], R.Z[k]; dx, dz = R.X[k + 1] - x0, R.Z[k + 1] - z0; l2 = dx * dx + dz * dz + 1e-9; px = V[:, :1] - x0; pz = V[:, 1:] - z0
    t = np.clip((px * dx + pz * dz) / l2, 0, 1); d = np.hypot(px - t * dx, pz - t * dz); side = dx * pz - dz * px > 0
    w = np.where(side, R.wr[k] + (R.wr[k + 1] - R.wr[k]) * t, R.wl[k] + (R.wl[k + 1] - R.wl[k]) * t); return np.maximum(0, d - w), R.H[k] + (R.H[k + 1] - R.H[k]) * t

def terr(V, near):
    """terepmagasság a domborzatból, az utakhoz igazítva (terek, beállók, parkolók csúcsaihoz)"""
    h = G['dem'].at(V[:, 0], V[:, 1]).astype(float)
    if not len(near): return h
    R = G['R']; e, hh = seg_dist(V, near); c = R.A['c'][R.SA[near]]; f = np.maximum(0, e - FLAT[c]) * SLOPE[c]; w = 1 / (e * e + .02); lo = hh - f; up = hh + f; i = lo.argmax(1); j = up.argmin(1); r = np.arange(len(V)); L, U = lo[r, i], up[r, j]; wl, wu = w[r, i], w[r, j]
    return np.where(L <= U, np.clip(h, L, U), (L * wl + U * wu) / (wl + wu))

def bake(key):
    cx, cz = key; R, RS, A = G['R'], G['RS'], G['A']; ox, oz = X0 + cx * CHUNK, Z0 + cz * CHUNK; C0 = box(ox, oz, ox + CHUNK, oz + CHUNK); BX = box(ox - 16, oz - 16, ox + CHUNK + 16, oz + CHUNK + 16)
    q = RS.Ta.query(BX, predicate='intersects'); pq = G['padt'].query(BX, predicate='intersects') if G['padt'] else []
    if not len(q) and not len(pq): return None
    kd = RS.kind[q]; P = RS.P[q]; car = cat_union(P[kd != 1]).buffer(0); road = cat_union(P[(kd == 0) | (kd == 3)])
    L, M = [], []                                             # poligonok és címkék (fontossági sorrendben)
    def put(g, **m):
        for h in polys(g, .003): L.append(h); M.append(m)
    seg = A['pk']; near_b = lambda g, b: cat_union([G['B'][i] for i in G['bt'].query(g)]).buffer(b, join_style='mitre')
    ab = cat_union([G['pads'][i][0] for i in pq if G['pads'][i][6]]); srv = np.isin(R.A['c'][R.SA[seg[np.minimum(q, len(seg) - 1)]]], (8, 9)) | (kd == 3) if not ab.is_empty else None; road0 = cat_union(P[(kd != 1) & ~srv]) if srv is not None else car      # a teret elnyelő burkolat (végállomás) a szervizutakat is lefedi
    for j, (i, k) in enumerate(zip(q, kd)):
        if srv is not None and srv[j] and k in (0, 3) and RS.P[i].intersects(ab): g = RS.P[i].difference(ab)
        else: g = RS.P[i]
        if k == 0: put(g, t=0, i=int(i))
        elif k == 3: put(g, t=1, s=A['fil'][i - G['pn']][1])
        elif k == 2: put(RS.P[i], t=2, s=A['lots'][i - G['pn'] - len(A['fil'])][1])
    done = [car]; isk = []
    for i in G['islt'].query(BX, predicate='intersects'):
        g = G['isl'][i]; small = g.area < 26
        if not ab.is_empty and g.intersects(ab): continue
        isk.append(g)
        if small: put(g.buffer(-.16), t=6, s=SLAB, up=1)
        put(g.difference(g.buffer(-.16, join_style='mitre')), t=5, up=1)
    rail = cat_union(G['rail'][G['railt'].query(BX)]); bld = near_b(BX, .22)
    pu = []
    for i in sorted(pq, reverse=True):                         # a később felvett burkolat van felül
        p = G['pads'][i]; g = p[0].difference(road0 if not ab.is_empty and p[0].intersects(ab) else car).difference(rail).difference(cat_union(isk))
        if pu: g = g.difference(cat_union(pu))
        g = opening(g, .1) if g.area > 8 else g.buffer(0)
        if p[5]: k = g.intersection(car.buffer(.15)); put(k, t=5, up=1); put(g.difference(k), t=7, s=p[1], ph=p[2], tint=p[3], up=1)
        else: put(g, t=7, s=p[1], ph=p[2], tint=p[3], up=p[4])
        pu.append(g)
    pads = cat_union(pu); islu = cat_union(isk)
    # ----- járdák: az úttest körüli sáv a kijelölt oldalakon
    sk = G['gt'].query(BX, predicate='intersects'); sk = G['gseg'][sk]; st = {1: [], 0: []}
    for k in sk:
        for sd, gap, ww, up in G['wk'].get(R.chain_of[k], ()):
            w = R.wr if sd > 0 else R.wl; D = gap + ww + .45; a, b, c, d = R.cross(k, 0., sd * w[k]), R.cross(k, 1., sd * w[k + 1]), R.cross(k, 1., sd * (w[k + 1] + D)), R.cross(k, 0., sd * (w[k] + D)); g = Polygon([a, b, c, d]); st[up].append(g if g.is_valid else g.convex_hull)
    wks = []
    for up, S in st.items():
        if not S: continue
        S = shapely.union_all(S).buffer(.05); S = S.union(S.buffer(4).buffer(-4)); gap, ww = (0, 1.75) if up else (1., 1.25)
        W = dif(car.buffer(gap + ww, quad_segs=5), car.buffer(gap, quad_segs=5) if gap else car); W = dif(W, S, 'intersection')
        for o in (bld, rail, pads, islu): W = dif(W, o)
        for w in wks: W = W.difference(w)
        if not up: W = W.difference(cat_union([RS.P[i] for i in q[kd == 1]]).buffer(.1))
        W = opening(W, .28); W = cat_union([g for g in polys(W, 2.2)]); wks.append(W.buffer(.004))
        if up: k = W.intersection(car.buffer(.15, quad_segs=3)); put(k, t=5, up=1); put(W.difference(k), t=6, s=G['style'](ox + 128, oz + 128), up=1)
        else: put(W, t=6, s=SLAB, up=0)
    walk = cat_union(wks); high = wks[0] if st[1] else Polygon()
    for i, k in zip(q, kd):
        if k == 1: put(RS.P[i].difference(walk).difference(pads).difference(rail) if not (walk.is_empty and pads.is_empty and rail.is_empty) else RS.P[i], t=0, i=int(i))
    paths = cat_union([RS.P[i] for i in q[kd == 1]]); cutl, ramps = [], []
    if G['drt']:
        for i in G['drt'].query(BX, predicate='intersects'):
            d, s, l = G['dr'][i]; ramps.append(l)
            if not high.is_empty and d.intersects(high): cutl += [d.boundary.intersection(high), d.buffer(1.1, cap_style='flat', join_style='mitre').boundary.intersection(high)]
            g = d.difference(car).difference(walk).difference(pads).difference(paths).difference(bld).difference(rail).difference(islu); put(cat_union([h for h in polys(g, .4)]), t=8, s=s)
    # ----- padka
    allu = cat_union(L).buffer(.004) if L else Polygon(); cls = R.A['c'][R.SA[seg[q[kd < 2]]]] if (kd < 2).any() else np.array([]); PQ = P[kd < 2]
    for gi, gr in enumerate(SHG):
        m = np.isin(cls, gr)
        if not m.any(): continue
        w = SHW[gr[0]]; base = [cat_union(PQ[m])] + ([RS.P[i] for i in q[kd == 3]] if gi == 2 else []); g = cat_union(base).buffer(w, quad_segs=2, join_style='mitre', mitre_limit=1.6).difference(allu).difference(rail.buffer(-1.0))
        dirt = R.A['s'][R.SA[seg[q[kd < 2]]]][m]; s = 6 if np.median(dirt) == 6 else 5; put(cat_union([h for h in polys(g, .02)]), t=9, s=s); allu = allu.union(g.buffer(.004))
    if not L: return None
    # ----- közös csomópontok: minden határvonal egyetlen vonalhálóban
    La = np.array(L); lines = [shapely.boundary(La)]
    big = [g for g, m in zip(L, M) if m['t'] in (2, 7) and g.area > 70]
    if big: gl = [LineString([(x, oz - 16), (x, oz + CHUNK + 16)]) for x in range(ox - 16, ox + CHUNK + 17, 8)] + [LineString([(ox - 16, z), (ox + CHUNK + 16, z)]) for z in range(oz - 16, oz + CHUNK + 17, 8)]; lines.append(np.array([shapely.union_all(gl).intersection(g) for g in big]))
    if cutl: lines.append(np.array([c for c in cutl if not c.is_empty]))
    net = shapely.union_all(np.concatenate(lines), grid_size=.01); F = np.array(flat(shapely.polygonize([net])))
    if not len(F): return None
    near = shapely.box(ox - 3, oz - 3, ox + CHUNK + 3, oz + CHUNK + 3); F = F[shapely.intersects(F, near)]; T = STRtree(La); rp = shapely.point_on_surface(F); a, b = T.query(rp, predicate='dwithin', distance=.004); lab = np.full(len(F), 10 ** 6); np.minimum.at(lab, a, b); ok = lab < 10 ** 6; F, lab = F[ok], lab[ok]
    if not len(F): return None
    F = shapely.orient_polygons(F) if hasattr(shapely, 'orient_polygons') else np.array([shapely.geometry.polygon.orient(f) for f in F])
    # ----- csúcsok
    crd, own = shapely.get_coordinates(shapely.get_rings(F)), None; ic = np.round(crd * 100).astype(np.int64); uid, inv = np.unique(ic[:, 0] * 10 ** 7 + ic[:, 1] + 5 * 10 ** 6, return_inverse=True); VX = np.zeros((len(uid), 2)); VX[inv] = ic / 100.; n = len(uid)
    ring_n = shapely.get_num_coordinates(shapely.get_rings(F)); fr = np.repeat(np.repeat(np.arange(len(F)), 1 + shapely.get_num_interior_rings(F)), ring_n); lt = np.array([M[i]['t'] for i in lab]); ends = np.cumsum(ring_n) - 1; isend = np.zeros(len(inv), bool); isend[ends] = True
    e0 = np.nonzero(~isend)[0]; ea, eb, ef = inv[e0], inv[e0 + 1], fr[e0]; m = ea != eb; ea, eb, ef = ea[m], eb[m], ef[m]
    # tulajdonos szakasz: a csúcsra illeszkedő legmagasabb rangú út-darab
    rk = R.rank; pid = np.array([M[i].get('i', -1) for i in lab]); osg = np.full(n, -1); best = np.full(n, -1e18); isr = lt[fr] == 0; vi, fi = inv[isr], fr[isr]; sgi = seg[pid[fi]]; r_ = rk[sgi]; o = np.argsort(r_, kind='stable'); osg[vi[o]] = sgi[o]; best[vi[o]] = r_[o]
    ns = G['gseg'][G['gt'].query(box(ox - 20, oz - 20, ox + CHUNK + 20, oz + CHUNK + 20), predicate='intersects')]
    if len(ns): e, hh = seg_dist(VX, ns)
    else: e, hh = np.full((n, 1), 99.), np.zeros((n, 1)); ns = np.array([0])
    chn = R.chain_of[ns]; o = np.argsort(chn, kind='stable'); uc, stc = np.unique(chn[o], return_index=True); E = np.minimum.reduceat(e[:, o], stc, 1)     # láncokra összevonva
    am = np.zeros((n, len(uc)), int); lim = np.append(stc, len(o))
    for j in range(len(uc)): am[:, j] = o[lim[j] + e[:, o[lim[j]:lim[j + 1]]].argmin(1)]
    HC = np.take_along_axis(hh, am, 1); RC = rk[ns[am]]; cd = np.isin(R.cc[uc], list(DRIVE)); H = np.zeros(n); ow = osg >= 0
    if ow.any():
        i = np.nonzero(ow)[0]; s = osg[i]; dx, dz = R.X[s + 1] - R.X[s], R.Z[s + 1] - R.Z[s]; t = np.clip(((VX[i, 0] - R.X[s]) * dx + (VX[i, 1] - R.Z[s]) * dz) / (dx * dx + dz * dz + 1e-9), 0, 1); ho = R.H[s] * (1 - t) + R.H[s + 1] * t; co = R.chain_of[s]; cl = np.minimum(np.searchsorted(uc, co), len(uc) - 1); own_ = uc[cl] == co; ho = np.where(own_, HC[i, cl], ho)      # mindig a saját út legközelebbi szakasza: a szilánkcsúcs különben a szomszéd szakasz végpontját kapná
        cc = np.isin((co[:, None] * 100000 + uc).ravel(), G['conn']).reshape(len(i), -1); drv = np.isin(R.cc[co], list(DRIVE)); D = np.where(cc, np.where(drv, 9., 3.)[:, None], .8); u = E[i] / D; lam = np.where((RC[i] > best[i][:, None]) & (uc != co[:, None]) & (u < 1) & (np.abs(HC[i] - ho[:, None]) < 2.2), (np.maximum(0, 1 - u) / (u + .03)) ** 1.5, 0)
        H[i] = (ho + (lam * HC[i]).sum(1)) / (1 + lam.sum(1))
    if (~ow).any():
        i = np.nonzero(~ow)[0]; ee = E[i] + np.where(cd, 0, 1.5); mn = ee.min(1, keepdims=True); w = np.where(ee < 2.2 * mn + .6, 1 / (ee + .04) ** 2, 0); H[i] = (w * HC[i]).sum(1) / w.sum(1)
    emin = E.min(1); far = ~ow & (emin > .05); use = np.zeros(n, bool); use[inv[np.isin(lt[fr], (2, 7, 8))]] = True; tv = np.nonzero(use & far)[0]
    if len(tv):
        nt = G['gseg'][G['gt'].query(BX.buffer(34), predicate='intersects')]; h2 = terr(VX[tv], nt); on = np.zeros(n, bool); on[inv[np.isin(lt[fr], (1, 5, 6, 9))]] = True; f = np.clip((emin[tv] - .3) / 1.5, 0, 1); f = np.where(on[tv] & (emin[tv] < 2.6), 0, f); H[tv] = H[tv] * (1 - f) + h2 * f
    # kiemelt szegély: beállóknál, zebránál lesüllyesztve
    kf = np.ones(n)
    ups = np.nonzero(np.array([bool(M[i].get('up')) for i in lab]))[0]
    if len(ups):
        uv = np.unique(inv[np.isin(fr, ups)]); d = np.full(len(uv), 99.); pp = shapely.points(VX[uv])
        if ramps: d = np.minimum(d, shapely.distance(pp, shapely.union_all(ramps)) - 1.45)
        for j in G['dect'].query(BX):
            if G['dec'][j][0] == 1: d = np.minimum(d, np.hypot(VX[uv, 0] - G['dec'][j][1], VX[uv, 1] - G['dec'][j][2]) - G['dec'][j][6] - 2.2)
        kf[uv] = .16 + .84 * np.clip(d / 1.05, 0, 1)
    def lift(l, v):
        m = M[l]; t = m['t']
        if t == 9: return np.where(sh_in[v], 0., -.05)
        if m.get('up'): return (.115 if m['up'] == 1 else m['up']) * kf[v]
        return np.where(on_road[v], 0., .015) if t in (6, 7, 8) else np.zeros(len(v))
    on_road = np.zeros(n, bool); on_road[inv[np.isin(lt[fr], (0, 1, 2))]] = True; sh_in = np.zeros(n, bool); sh_in[inv[lt[fr] != 9]] = True
    # ----- háromszögek, kimenet
    tri = shapely.constrained_delaunay_triangles(F); tn = shapely.get_num_geometries(tri); tr = shapely.get_coordinates(shapely.get_exterior_ring(shapely.get_parts(tri))).reshape(-1, 4, 2)[:, :3]; ti = np.round(tr * 100).astype(np.int64); tk = ti[..., 0] * 10 ** 7 + ti[..., 1] + 5 * 10 ** 6; tv_ = np.searchsorted(uid, tk); tv_ = np.clip(tv_, 0, n - 1); bad = uid[tv_] != tk; tf = np.repeat(np.arange(len(F)), tn)
    cxy = tr.mean(1); inside = (cxy[:, 0] >= ox) & (cxy[:, 0] < ox + CHUNK) & (cxy[:, 1] >= oz) & (cxy[:, 1] < oz + CHUNK); good = ~bad.any(1); a, b, c = VX[tv_[:, 0]], VX[tv_[:, 1]], VX[tv_[:, 2]]; ar = (b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]); good &= np.abs(ar) > 2e-4
    # a hálót a chunk határa nem vágja: minden háromszög annak a chunknak a része, amelyikbe a súlypontja esik
    sel = np.nonzero(inside & good)[0]; groups = collections.OrderedDict(); OV, OT = [], []
    def attr(l):
        m = M[l]; t = m['t']
        if t == 0:
            k = seg[m['i']]; at = R.atab[R.SA[k]]; c = at['c']; s = at['s']; w0, w1 = (R.wl[k] + R.wl[k + 1]) / 2, (R.wr[k] + R.wr[k + 1]) / 2; wd = w0 + w1; mk = 0
            if at['lm'] and s < 2 and not at['rb']: mk = 2 if c <= 1 else 3 if c in (13, 14) else (5 if at['lanes'] > 1 else 0) if c <= 4 and wd >= 5.4 and at['ow'] else (1 if at['sp'] >= 70 and not at['name'] else 4) if c <= 4 and wd >= 5.4 else 4 if c == 5 and at['sp'] >= 70 and wd > 5.4 else 0
            return (LAYER.get(s, 0), mk, min(255, at['lanes']), int(A['pm'][m['i']]) | (8 if G['rbz'][k] else 0), int(min(255, round(w0 * 10))), int(min(255, round(w1 * 10))), 40 if c <= 1 else 110 if c <= 4 else 170 if c <= 8 else 90, int(h32(int(R.chain_of[k]), 3) * 255), 255, 255, 255, PHYS.get(s, 0)), 0
        if t == 1: return (LAYER.get(m['s'], 0), 0, 0, 0, 200, 200, 130, 80, 255, 255, 255, PHYS.get(m['s'], 0)), 1
        if t == 2: return (LAYER.get(m['s'], 0), 0, 0, 0, 200, 200, 120, 60, 255, 255, 255, PHYS.get(m['s'], 0)), 1
        if t == 5: return (SLAB, 0, 0, 0, 200, 200, 60, 7, 226, 224, 218, 1), 1
        if t == 6: return (m['s'], 0, 0, 0, 200, 200, 60, 60, 255, 255, 255, 2), 1
        if t == 7: return (m['s'], 0, 0, 0, 200, 200, 60, 7, *m['tint'], m['ph']), 1
        if t == 8: return (PAVER if m['s'] == 2 else SLAB, 0, 0, 0, 200, 200, 60, 60, 240, 240, 238, 2), 1
        return (6 if m['s'] == 6 else 5, 10, 0, 0, 0, 0, 90, 3, 255, 255, 255, 3), 2
    tl = lab[tf[sel]]; YY = {}
    for l in np.unique(tl):
        at, uvm = attr(l); g = groups.setdefault((at, uvm), dict(v=[], t=[], n=0)); T_ = tv_[sel[tl == l]]; u = np.unique(T_); y = H[u] + lift(l, u); YY[l] = 1
        if uvm == 0:
            k = seg[M[l]['i']]; px, pz = VX[u, 0], VX[u, 1]; dx, dz = (R.X[k + 1] - R.X[k]) / R.L[k], (R.Z[k + 1] - R.Z[k]) / R.L[k]; t = np.clip(((px - R.X[k]) * dx + (pz - R.Z[k]) * dz) / R.L[k], -.5, 1.5)
            for _ in range(4): rx, rz = R.RX[k] * (1 - t) + R.RX[k + 1] * t, R.RZ[k] * (1 - t) + R.RZ[k + 1] * t; x_, z_ = px - R.X[k] - dx * t * R.L[k], pz - R.Z[k] - dz * t * R.L[k]; uu = (x_ * -dz + z_ * dx) / (rx * -dz + rz * dx); t = ((px - rx * uu - R.X[k]) * dx + (pz - rz * uu - R.Z[k]) * dz) / R.L[k]
            tc = np.clip(t, 0, 1); wn = np.where(uu < 0, R.wl[k] * (1 - tc) + R.wl[k + 1] * tc, R.wr[k] * (1 - tc) + R.wr[k + 1] * tc); wa = np.where(uu < 0, (R.wl[k] + R.wl[k + 1]) / 2, (R.wr[k] + R.wr[k + 1]) / 2); uu = uu * wa / np.maximum(wn, .1)      # változó szélességnél a szélvonal a szélt követi, nem lépcsőzik
            vv = R.S[k] + t * R.L[k] - math.floor(R.S[k] / 900) * 900
        elif uvm == 2: uu, vv = np.where(sh_in[u], 0., .5), VX[u, 0] * .7 + VX[u, 1] * .7
        else: uu = vv = np.zeros(len(u))
        g['v'].append(np.stack([VX[u, 0], VX[u, 1], y, uu, vv], 1)); g['t'].append(np.searchsorted(u, T_) + g['n']); g['n'] += len(u)
    for g in groups.values():                                 # azonos csúcsok összevonása a csoporton belül
        v = np.concatenate(g['v']); t = np.concatenate(g['t']); q = np.round(v * [100, 100, 400, 100, 50]).astype(np.int64); _, first, iv = np.unique(q, axis=0, return_index=True, return_inverse=True); iv = iv.ravel(); o = np.argsort(np.argsort(first)); keep = np.sort(first); g['v'] = [v[keep]]; g['t'] = [o[iv][t]]
    # ----- szegélykő homloklapja + körvonal
    key_ = ea.astype(np.int64) * n + eb; rev = eb.astype(np.int64) * n + ea; so = np.argsort(key_); pos = np.searchsorted(key_[so], rev); pos = np.clip(pos, 0, len(key_) - 1); has = key_[so][pos] == rev; other = np.where(has, ef[so][pos], -1); mid = (VX[ea] + VX[eb]) / 2; ins = (mid[:, 0] >= ox) & (mid[:, 0] < ox + CHUNK) & (mid[:, 1] >= oz) & (mid[:, 1] < oz + CHUNK)
    up = np.array([bool(M[i].get('up')) for i in lab]); K = []
    for i in np.nonzero(up[ef] & ins & ((other < 0) | ~up[np.maximum(other, 0)]))[0]:
        a, b = ea[i], eb[i]; l = lab[ef[i]]; ya, yb = [H[v] + lift(l, np.array([v]))[0] for v in (a, b)]
        if other[i] >= 0: l2 = lab[other[i]]; za, zb = [H[v] + lift(l2, np.array([v]))[0] - .02 for v in (a, b)]
        else: q_ = M[l].get('up'); q_ = .22 if q_ == 1 else max(.22, q_ + .2); za, zb = ya - q_, yb - q_
        if max(ya - za, yb - zb) > .03: K.append((VX[a, 0], VX[a, 1], ya, za, VX[b, 0], VX[b, 1], yb, zb))
    oi = np.nonzero(~has & ((mid[:, 0] > ox - 60) & (mid[:, 0] < ox + CHUNK + 60)))[0]; lo = lab[ef[oi]]; ya = np.zeros(len(oi)); yb = np.zeros(len(oi)); cl = np.zeros(len(oi), int)
    for l in np.unique(lo):
        s = lo == l; ya[s] = H[ea[oi[s]]] + lift(l, ea[oi[s]]); yb[s] = H[eb[oi[s]]] + lift(l, eb[oi[s]]); t = M[l]['t']
        if t != 9: ya[s] -= .02; yb[s] -= .02
        if M[l].get('up', 0) not in (0, 1): ya[s] = H[ea[oi[s]]] - .03; yb[s] = H[eb[oi[s]]] - .03      # magas peron: a terep a lábánál
        cl[s] = 20 if t in (5, 6, 7, 8) else int(R.A['c'][R.SA[seg[M[l]['i']]]]) if t == 0 else -1
    s = cl < 0; 
    if s.any(): cl[s] = R.cc[uc[(E[ea[oi[s]]] + np.where(cd, 0, .3)).argmin(1)]]
    EO = np.stack([VX[ea[oi], 0], VX[ea[oi], 1], ya, VX[eb[oi], 0], VX[eb[oi], 1], yb, cl], 1) if len(oi) else np.zeros((0, 7)); bb = np.minimum(EO[:, 0], EO[:, 3]) < ox + CHUNK + 1.5; bb &= np.maximum(EO[:, 0], EO[:, 3]) > ox - 1.5; bb &= np.minimum(EO[:, 1], EO[:, 4]) < oz + CHUNK + 1.5; bb &= np.maximum(EO[:, 1], EO[:, 4]) > oz - 1.5; EO = EO[bb]
    # ----- burkolati jelek (zebra, megállásvonal)
    def hat(P):
        T = STRtree(F); r = []
        for p in P:
            c = T.query(Point(p), predicate='dwithin', distance=.3)
            if not len(c): r.append(None); continue
            f = c[0]; v = np.unique(inv[fr == f]); d = 1 / (np.hypot(VX[v, 0] - p[0], VX[v, 1] - p[1]) ** 2 + 1e-4); r.append(None if False else (v, d, f))
        return r
    trs = tv_[good]; tA, tB, tC = VX[trs[:, 0]], VX[trs[:, 1]], VX[trs[:, 2]]; tfl = lab[tf[good]]
    def ysurf(p, tol=.02):
        d = (tB[:, 1] - tC[:, 1]) * (tA[:, 0] - tC[:, 0]) + (tC[:, 0] - tB[:, 0]) * (tA[:, 1] - tC[:, 1]); u = ((tB[:, 1] - tC[:, 1]) * (p[0] - tC[:, 0]) + (tC[:, 0] - tB[:, 0]) * (p[1] - tC[:, 1])) / d; v = ((tC[:, 1] - tA[:, 1]) * (p[0] - tC[:, 0]) + (tA[:, 0] - tC[:, 0]) * (p[1] - tC[:, 1])) / d; m = np.minimum(np.minimum(u, v), 1 - u - v); i = int(m.argmax())
        if m[i] < -tol: return None
        vs = trs[i]; l = tfl[i]; return float((H[vs] + lift(l, vs)) @ np.array([u[i], v[i], 1 - u[i] - v[i]]))
    D = []
    for j in G['dect'].query(C0, predicate='intersects'):
        kd_, x, z, h, yw, wl, wr = G['dec'][j][:7]; ux, uz = math.sin(yw), math.cos(yw); rx, rz = -uz, ux; q0 = -wl if kd_ == 1 else .15 - wl if wl > 0 else .25; q1 = wr - .15; l0, l1 = (-2, 2) if kd_ == 1 else (-.45, 0); c4 = [(q0, l0), (q1, l0), (q1, l1), (q0, l1)]; ys = [ysurf((x + rx * u + ux * v, z + rz * u + uz * v), .25) for u, v in c4]
        if any(y is None for y in ys): continue
        D.append((kd_, *[w for (u, v), y in zip(c4, ys) for w in (x + rx * u + ux * v, z + rz * u + uz * v, y + .012, u, v)]))
    PY = []
    for j in G['ptt'].query(C0, predicate='intersects'):
        y = ysurf((G['pts'][j][1], G['pts'][j][2]), 0)
        if y is not None: PY.append((int(j), y))
    out = [(at, uvm, np.concatenate(g['v']), np.concatenate(g['t'])) for (at, uvm), g in groups.items()]
    return key, out, np.array(K).reshape(-1, 8), EO, D, PY, (len(F), int(bad.sum()))

def style(x, z):
    """járdaburkolat körzetenként: lap vagy térkő"""
    return SLAB if h32(int(x) // 700, int(z) // 700, 9) < .55 else PAVER

def one(key):
    try: return bake(key)
    except Exception as ex:
        import traceback; return key, 'HIBA', traceback.format_exc()

def tile(a):
    """egy 4×4-es csempe fájlja; chunkonként csoportosítva, a tömbök a csempén belül folytonosak"""
    (tx, tz), M = a; gs, ks, es, ds, by = [0], [0], [0], [0], []; ga, gn, vv, tt, kk, ee, dd = [], [], [], [], [], [], []
    for j in range(16):
        r = M.get((tx * 4 + j % 4, tz * 4 + j // 4)); by.append(0.)
        if r:
            key, gr, K, E, D, PY, st = r; ox, oz = X0 + key[0] * CHUNK, Z0 + key[1] * CHUNK; ys = np.concatenate([g[2][:, 2] for g in gr]) if gr else np.array([0.]); b = float(np.floor(min(ys.min(), E[:, [2, 5]].min() if len(E) else 1e9, K[:, [3, 7]].min() if len(K) else 1e9)) - 1); by[-1] = b
            for at, uvm, v, t in gr:
                ga.append([*at, uvm]); gn.append([len(v), len(t)]); u = v[:, 3] if uvm != 1 else np.zeros(len(v)); w = v[:, 4] if uvm != 1 else np.zeros(len(v))
                if uvm == 2 and len(w): w = w - np.floor(w.min() / 12) * 12
                vv.append(np.stack([np.round((v[:, 0] - ox) * 100), np.round((v[:, 1] - oz) * 100), np.round((v[:, 2] - b) * 400), np.round(u * 100), np.round(np.maximum(w, 0) * 50)], 1)); tt.append(t)
            q = lambda a, i: np.stack([np.round((a[:, i] - ox) * 100), np.round((a[:, i + 1] - oz) * 100)], 1); Y = lambda a: np.round((a - b) * 400)
            if len(K): kk.append(np.concatenate([q(K, 0), Y(K[:, 2:4]), q(K, 4), Y(K[:, 6:8])], 1))
            if len(E): ee.append(np.concatenate([q(E, 0), Y(E[:, 2:3]), q(E, 3), Y(E[:, 5:6]), E[:, 6:7]], 1))
            for d in D: a_ = np.array(d[1:]).reshape(4, 5); dd.append(np.concatenate([[d[0]], np.stack([(a_[:, 0] - ox) * 100, (a_[:, 1] - oz) * 100, (a_[:, 2] - b) * 400, a_[:, 3] * 100, a_[:, 4] * 100], 1).ravel()]))
        gs.append(len(ga)); ks.append(sum(map(len, kk))); es.append(sum(map(len, ee))); ds.append(len(dd))
    i16 = lambda a: np.clip(np.round(a), -32768, 32767).astype(np.int16).ravel(); u32 = lambda a: np.array(a, np.uint32); V = np.concatenate(vv) if vv else np.zeros((0, 5)); gn = np.array(gn).reshape(-1, 2); cat = lambda a, n: np.concatenate(a) if a else np.zeros((0, n))
    assert not len(V) or V[:, 2].max() < 65535, (tx, tz, V[:, 2].max())
    n = write_bundle(f'surf/{tx}_{tz}', dict(gs=u32(gs), ks=u32(ks), es=u32(es), ds=u32(ds), by=np.array(by, np.float32), ga=np.array(ga, np.uint8).ravel(), gv=u32(gn[:, 0]), gt=u32(gn[:, 1]), vx=i16(V[:, 0]), vz=i16(V[:, 1]), vy=V[:, 2].astype(np.uint16), vu=i16(V[:, 3]), vv=np.minimum(65535, V[:, 4]).astype(np.uint16), t=(np.concatenate(tt) if tt else np.zeros(0)).astype(np.uint16).ravel(), k=i16(cat(kk, 8)), e=i16(cat(ee, 7)), d=i16(np.array(dd))), quiet=True); return n, len(V), int(gn[:, 1].sum())

def write(res):
    os.makedirs(os.path.join(OUT, 'surf'), exist_ok=True); T = collections.defaultdict(dict)
    for r in res: T[r[0][0] // 4, r[0][1] // 4][r[0]] = r
    with Pool(12) as pool: S = pool.map(tile, sorted(T.items()), chunksize=2)
    S = np.array(S); print('csempe', len(S), 'összesen MB', round(S[:, 0].sum() / 1e6, 1), 'legnagyobb kB', S[:, 0].max() // 1000, 'csúcs', S[:, 1].sum(), 'háromszög', S[:, 2].sum())

if __name__ == '__main__':
    t0 = time.time(); setup(); print('betöltve', f'{time.time()-t0:.1f}s', flush=True); a = sys.argv[1:]
    if a and a[0] == 'test':
        ks = [tuple(int(v) for v in s.split(',')) for s in a[1:]]
        for k in ks:
            t = time.time(); r = bake(k); print(k, f'{time.time()-t:.2f}s', None if r is None else (r[6], [(g[0][:3], len(g[2]), len(g[3])) for g in r[1]][:12], len(r[2]), len(r[3]), len(r[4])))
        sys.exit()
    keys = [(x, z) for z in range(NCZ) for x in range(NCX)]; res, bad = [], []
    with Pool(12) as pool:
        for n, r in enumerate(pool.imap_unordered(one, keys, chunksize=4)):
            if r and r[1] == 'HIBA': bad.append(r)
            elif r: res.append(r)
            if n % 800 == 799: print(n + 1, f'{time.time()-t0:.0f}s', flush=True)
    print('kész', len(res), 'hibás', len(bad), f'{time.time()-t0:.0f}s')
    for b in bad[:4]: print(b[0], b[2][-900:])
    write(res); print('összesen', f'{time.time()-t0:.0f}s')
