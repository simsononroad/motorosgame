"""Közös úthálózat-osztály a sütőszkriptekhez: láncok, gérvágott szalagszélek, szakasznégyszögek, gyors lekérdezések."""
import math, os, pickle
import numpy as np, shapely
from shapely import STRtree
from shapely.geometry import Point
from common import CACHE
from roads import CLS, CI, DRIVE

PR = np.array([10, 9.5, 9, 8, 7, 6, 5, 4.5, 4, 2, 1, 1.2, 1.1, 8.5, 7.5, 9.8, 9.7, .5])
PATHS = {10, 11, 12}
RIB = DRIVE | PATHS

def flat(g):
    if g is None or g.is_empty: return []
    if hasattr(g, 'geoms'): return [h for q in g.geoms for h in flat(q)]
    return [g]
def polys(g, area=0.0): return [q for q in flat(g) if q.geom_type == 'Polygon' and q.area > area]
def clean(a):
    """csak érvényes területi rész marad (vonalaknál a vonal)"""
    t = shapely.get_type_id(a); b = np.nonzero(t == 7)[0]
    for q in b: p = [g for g in flat(a[q]) if g.geom_type == 'Polygon' and g.area > 1e-5]; a[q] = shapely.union_all(p) if p else shapely.Polygon()
    v = np.nonzero(~shapely.is_valid(a))[0]
    if len(v): a[v] = shapely.buffer(a[v], 0)
    return a
def cutpairs(A, i, B):
    """A[i] -= B párosával (i ismétlődhet); körönként vektorizálva"""
    if not len(i): return A
    o = np.argsort(i, kind='stable'); i, B = np.asarray(i)[o], np.asarray(B)[o]; st = np.concatenate([[True], i[1:] != i[:-1]]); f = np.nonzero(st)[0]; pos = np.arange(len(i)) - np.repeat(f, np.diff(np.append(f, len(i)))); A = A.copy(); B = clean(B.copy())
    for r in range(pos.max() + 1): m = pos == r; A[i[m]] = clean(shapely.difference(A[i[m]], B[m]))
    return A
def yaw(ux, uz): return math.atan2(ux, uz)     # three.js rotation.y: +z irány -> (ux,uz)

class Net:
    def __init__(s, name='net.pkl'): s.setup(pickle.load(open(os.path.join(CACHE, name), 'rb')))
    def setup(s, r):
        s.__dict__.update(r); s.N = len(s.X)
        s.A = {k: np.array([a[k] for a in s.atab]) for k in ('c', 'ow', 'br', 'tu', 'ly', 'lanes', 's', 'lit', 'sp', 'rb')}
        s.nc = len(s.CH); s.cc = s.A['c'][s.SA[s.CH[:, 0]]]
        last = np.zeros(s.N, bool); last[s.CH[:, 0] + s.CH[:, 1] - 1] = True; first = np.zeros(s.N, bool); first[s.CH[:, 0]] = True
        s.last = last; s.first = first; s.seg = np.nonzero(~last)[0]; sg = s.seg
        s.L = np.zeros(s.N); s.L[sg] = np.hypot(s.X[sg + 1] - s.X[sg], s.Z[sg + 1] - s.Z[sg])
        cs = np.concatenate([[0], np.cumsum(s.L)])[:-1]; s.S = cs - cs[s.CH[:, 0]][s.chain_of]
        s.lines = shapely.linestrings(np.stack([np.stack([s.X[sg], s.Z[sg]], 1), np.stack([s.X[sg + 1], s.Z[sg + 1]], 1)], 1)); s.tree = STRtree(s.lines)
        # a futásidejű hálóval bitre egyező szélesség és gérvágás
        s.wl = np.clip(np.round(s.wl * 10), 1, 255) / 10; s.wr = np.clip(np.round(s.wr * 10), 1, 255) / 10
        ox = np.zeros(s.N); oz = np.zeros(s.N); l = np.maximum(s.L[sg], 1e-9); ox[sg] = (s.X[sg + 1] - s.X[sg]) / l; oz[sg] = (s.Z[sg + 1] - s.Z[sg]) / l
        ix = np.roll(ox, 1); iz = np.roll(oz, 1); ix[first] = ox[first]; iz[first] = oz[first]; ox[last] = ix[last]; oz[last] = iz[last]; s.DX, s.DZ = ox, oz
        tx, tz = ix + ox, iz + oz; l = np.hypot(tx, tz); l[l < 1e-9] = 1; tx /= l; tz /= l; k = 1 / np.clip(tx * ox + tz * oz, .62, 1); s.RX, s.RZ = -tz * k, tx * k
        s.ground = np.zeros(s.N, bool); s.ground[sg] = (s.A['ly'][s.SA[sg]] <= 0) & (s.A['tu'][s.SA[sg]] == 0) & np.isin(s.A['c'][s.SA[sg]], list(RIB)) & (s.L[sg] > .009)
    def pts(s, c): b, n = s.CH[c]; return np.stack([s.X[b:b + n], s.Z[b:b + n]], 1)
    def near(s, x, z, r, mask=None):
        """legközelebbi szakasz: (távolság, seg, t) ; mask: osztály halmaz"""
        q = s.tree.query(Point(x, z), predicate='dwithin', distance=r); best = (1e9, -1, 0)
        for i in q:
            k = s.seg[i]
            if mask is not None and s.A['c'][s.SA[k]] not in mask: continue
            dx, dz = s.X[k + 1] - s.X[k], s.Z[k + 1] - s.Z[k]; l2 = dx * dx + dz * dz + 1e-9
            t = min(1, max(0, ((x - s.X[k]) * dx + (z - s.Z[k]) * dz) / l2)); d = math.hypot(s.X[k] + t * dx - x, s.Z[k] + t * dz - z)
            if d < best[0]: best = (d, k, t)
        return best
    def hat(s, k, t): return s.H[k] * (1 - t) + s.H[k + 1] * t
    def at(s, c, d):
        """láncpont ívhossznál: x,z,h,dirx,dirz,k"""
        b, n = s.CH[c]; k = b + min(n - 2, max(0, int(np.searchsorted(s.S[b:b + n], d, side='right')) - 1)); l = max(s.L[k], 1e-6); t = min(1, max(0, (d - s.S[k]) / l))
        ux, uz = (s.X[k + 1] - s.X[k]) / l, (s.Z[k + 1] - s.Z[k]) / l
        return s.X[k] + (s.X[k + 1] - s.X[k]) * t, s.Z[k] + (s.Z[k + 1] - s.Z[k]) * t, s.hat(k, t), ux, uz, k
    def length(s, c): b, n = s.CH[c]; return s.S[b + n - 1]
    def cross(s, k, t, u):
        """k szakasz t paraméterénél a gérvágott keresztmetszet u oldaltávolságú pontja (tömbökre is)"""
        rx = s.RX[k] * (1 - t) + s.RX[k + 1] * t; rz = s.RZ[k] * (1 - t) + s.RZ[k + 1] * t
        return np.stack([s.X[k] * (1 - t) + s.X[k + 1] * t + rx * u, s.Z[k] * (1 - t) + s.Z[k + 1] * t + rz * u], -1)
    def quad(s, k, a=0.0, b=1.0, el=0.0, er=0.0):
        """szakaszok szalagnégyszögei [a,b] paraméterek közt; el/er: ráhagyás balra/jobbra"""
        k = np.asarray(k); a = np.broadcast_to(np.asarray(a, float), k.shape); b = np.broadcast_to(np.asarray(b, float), k.shape); W = lambda w, t: w[k] * (1 - t) + w[k + 1] * t
        P = np.stack([s.cross(k, a, -W(s.wl, a) - el), s.cross(k, a, W(s.wr, a) + er), s.cross(k, b, W(s.wr, b) + er), s.cross(k, b, -W(s.wl, b) - el)], -2)
        g = shapely.polygons(P); bad = ~shapely.is_valid(g)
        if g.ndim == 0: return shapely.convex_hull(g) if bad else g
        if bad.any(): g[bad] = shapely.convex_hull(g[bad])
        return g
class RoadSurf:
    """az 1. rész felületei: 0 úttest, 1 gyalogút, 2 parkoló/tér, 3 sarokív; gyors távolság- és kivágás-lekérdezéssel"""
    def __init__(s, pads=False):
        A = pickle.load(open(os.path.join(CACHE, 'surfA.pkl'), 'rb')); s.A = A; R = s.R = Net(); c = R.A['c'][R.SA[A['pk']]]; nv, nf, nl = len(A['vis']), len(A['fil']), len(A['lots'])
        s.P = np.array(list(A['vis']) + [f[0] for f in A['fil']] + [l[0] for l in A['lots']]); s.kind = np.concatenate([np.where(np.isin(c, list(PATHS)), 1, 0), np.full(nf, 3), np.full(nl, 2)]); s.ch = np.concatenate([R.chain_of[A['pk']], np.full(nf + nl, -1)])
        f = os.path.join(CACHE, 'pads.pkl')
        if pads and os.path.exists(f): E = [p[0] for p in pickle.load(open(f, 'rb')) if p[6]]; s.P = np.concatenate([s.P, np.array(E, object)]); s.kind = np.append(s.kind, np.full(len(E), 2)); s.ch = np.append(s.ch, np.full(len(E), -1))      # nagy összefüggő burkolat: kerítés, oszlop, kapu nem állhat rajta
        shapely.prepare(s.P); s.car = np.nonzero(s.kind != 1)[0]; s.T = STRtree(s.P[s.car]); s.Ta = STRtree(s.P)
    def dist(s, x, z, r=12., paths=False):
        """távolság a legközelebbi úttesttől (0: rajta áll), legfeljebb r"""
        T, I = (s.Ta, None) if paths else (s.T, s.car); p = Point(x, z); q = T.query(p, predicate='dwithin', distance=r)
        if not len(q): return r
        return float(shapely.distance(s.P[q if I is None else I[q]], p).min())
    def near(s, g, buf, paths=False, skip=None):
        q = (s.Ta if paths else s.T).query(g, predicate='dwithin', distance=max(buf, .01)); q = q if paths else s.car[q]
        return q if skip is None else q[s.ch[q] != skip]
    def clip(s, g, buf, paths=False, skip=None):
        """g mínusz a (ráhagyással bővített) burkolat"""
        q = s.near(g, buf, paths, skip); return g.difference(shapely.union_all(s.P[q]).buffer(buf, quad_segs=3)) if len(q) else g
