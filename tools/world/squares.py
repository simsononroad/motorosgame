"""Pécel terei, parkjai, játszóterei: burkolat, szegély, bútorok, pumpapálya -> public/world/squares.json
Elrendezés: OSM poligonok + Mapillary utcaképek alapján (csak megnézve)."""
import sys; sys.path.insert(0, 'tools/world')
import math, random, gzip, json
import os, pickle, shapely, shapely.ops
from readbin import buildings
from common import OUT, CACHE
from net import RoadSurf
from shapely.geometry import Polygon, Point, LineString, box, MultiPolygon
from shapely.ops import unary_union
import numpy as np
R = random.Random(5)
OSM = json.loads(gzip.open('tools/data/osm_raw.json.gz').read())['elements']; ND = {e['id']: (e['lon'], e['lat']) for e in OSM if e['type'] == 'node'}
def xy(lon, lat): return ((lon - 19.3417) * 111320 * math.cos(math.radians(47.4893)), -(lat - 47.4893) * 111195)
def way(i):
    e = next(e for e in OSM if e['type'] == 'way' and e['id'] == i); g = e.get('geometry'); return Polygon([xy(q['lon'], q['lat']) for q in g] if g else [xy(*ND[k]) for k in e['nodes']])
RS = RoadSurf()
def road_shape(cx, cz, Q, m=0.35):
    """úttest + parkoló + sarokív az egységes felületből (surfA), ráhagyással"""
    q = RS.T.query(box(cx - Q, cz - Q, cx + Q, cz + Q)); return shapely.union_all(RS.P[RS.car[q]]).buffer(m, join_style='mitre')
PADS, PTS, HF = [], [], []
S = dict(asphalt=0, concrete=2, paver=3, slab=4, gravel=5, dirt=6)
PH = dict(asphalt=0, concrete=1, paver=2, slab=2, gravel=3, dirt=6, tartan=0)
def pad(P, surf, tint, kerb=1, up=1, absorb=0):
    """burkolt terület az egységes felülethez (surf_b.py vágja az úthoz); a később felvett van felül. absorb: a szervizutakat is elnyeli"""
    P = P.buffer(0)
    if not P.is_empty: PADS.append((P, S.get(surf, 0), PH[surf], tuple(tint), up, kerb, absorb))
def pt(x, z, k, yaw=0., aux=0., sc=1.): PTS.append([round(x, 2), round(z, 2), k, round(yaw, 3), aux, round(sc, 2)])
def around(cx, cz, r, n, k, a0=0., face=True, **kw):
    for i in range(n): a = a0 + i * 2 * math.pi / n; pt(cx + math.cos(a) * r, cz + math.sin(a) * r, k, math.atan2(-math.cos(a), -math.sin(a)) if face else R.random() * 6, **kw)
def tree(x, z, k=2, s=1.): pt(x, z, k, R.random() * 6.28, R.random(), s * (.85 + .3 * R.random()))
def free(P, cx, cz, Q, b=.35, m=.35): return P.difference(road_shape(cx, cz, Q, m)).difference(unary_union([Polygon(p).buffer(b) for p, k, i in buildings(cx, cz, Q) if len(p) > 2])).buffer(-.3).buffer(.3)
def big(P): return max(P.geoms, key=lambda g: g.area) if hasattr(P, 'geoms') else P
RED, GREY, YEL = [206, 176, 150], [208, 204, 196], [214, 196, 160]
def ell(x, z, a, b, r=0.): return Polygon([(x + a * math.cos(t) * math.cos(r) - b * math.sin(t) * math.sin(r), z + a * math.cos(t) * math.sin(r) + b * math.sin(t) * math.cos(r)) for t in np.linspace(0, 2 * math.pi, 29)[:-1]])

# ---- Kossuth tér: vöröses térkő, szökőkút (−86,90), gömbbokros fák, virágládák, zöld öntöttvas lámpák, telefonfülke
K = big(free(Polygon([(-97, 60), (-72, 57), (-64, 88), (-57, 116), (-68, 121), (-88, 112), (-93, 102), (-104, 86), (-119, 86), (-104, 72)]), -80, 88, 70))
isl = [ell(-78, 68, 4.4, 2.6, .5), ell(-73, 99, 5.2, 2.3, 1.25), ell(-94, 77, 4.2, 2.1, 2.3), ell(-70.5, 82, 3.4, 1.6, 1.35)]
isl = [i.intersection(K.buffer(-1.3)) for i in isl]; ring = Point(-86, 90).buffer(5.2, 32).difference(Point(-86, 90).buffer(4.5, 32)); K2 = K.difference(unary_union(isl)); pad(K2.difference(ring), 'paver', RED); pad(ring.intersection(K2), 'slab', GREY, 0); curve = LineString([(-96, 64), (-88, 72), (-80, 80), (-74, 90), (-68, 106)]).buffer(.45, 12); pad(curve.intersection(K2).difference(Point(-86, 90).buffer(5.3)), 'slab', [232, 228, 218], 0)
around(-86, 90, 6.3, 6, 15, .3)
for i in isl:
    c = i.centroid; tree(c.x, c.y, 2, .62); x0, z0, x1, z1 = i.bounds
    for q in range(9):
        p = Point(R.uniform(x0, x1), R.uniform(z0, z1))
        if i.buffer(-.55).contains(p) and p.distance(c) > .8: pt(p.x, p.y, 19, 0, R.random(), .75 + .4 * R.random())
for x, z in [(-91, 66), (-83, 63.5), (-76, 75), (-69, 91), (-65, 105), (-97, 83), (-79, 97), (-90, 82)]:
    if K2.contains(Point(x, z)): pt(x, z, 18)
for x, z in [(-88, 65.5), (-74.5, 63), (-70, 75), (-66.5, 96), (-62, 110), (-101, 81), (-79, 106), (-81, 84)]: pt(x, z, 17, R.random() * 6.28)
pt(-71.6, 71, 31, 1.4); pt(-88.5, 70, 16); pt(-75, 87, 16); pt(-82, 104, 16); pt(-93.5, 96, 30, .5); pt(-95.6, 94, 30, .5)

# ---- Ráday Gedeon tér: körforgalom közepe: virágágy, szobor; mellette pihenőpark asztalokkal
c = (4, -185); pad(Point(c).buffer(8.4, 40).difference(Point(c).buffer(7.2, 40)), 'paver', GREY); pad(Point(c).buffer(2.4, 24), 'slab', GREY); pt(c[0], c[1], 27, 2.6)
around(*c, 4.6, 16, 19, 0, False); around(*c, 6, 10, 18, .2)
PK = free(Polygon([(8, -206), (40, -211), (44, -240), (34, -246), (20, -226)]), 24, -222, 45, .3, .8); path = LineString([(12, -207), (20, -214), (27, -224), (36, -238)]).buffer(1.1, 8); pad(path.intersection(PK), 'paver', GREY)
for x, z, k in [(16, -216, 2), (24, -213, 42), (33, -217, 2), (39, -224, 20), (30, -231, 20), (41, -236, 2)]: tree(x, z, k, .8)
for x, z in [(18, -210), (25, -219.5), (33, -229)]: pt(x, z, 17, 1)
pt(22, -217.5, 15, .7); pt(30, -226.5, 15, .7); pt(28, -221, 16)

# ---- Kálvin tér: a kastély melletti nagy park sétánnyal, fákkal, emlékművel
KP = way(237968918); fr = free(KP, 99, 279, 90, 1.2, 1.); W = [LineString([(38, 262), (62, 268), (90, 262), (118, 244), (140, 232)]), LineString([(118, 244), (124, 270), (118, 300), (96, 316)]), LineString([(124, 270), (150, 276)])]; pw = unary_union([w.buffer(1.3, 8) for w in W] + [Point(121, 268).buffer(7, 32)]); pad(pw.intersection(fr), 'paver', YEL); pt(121, 268, 27, 3.6); around(121, 268, 5.6, 5, 15, .5); around(121, 268, 3, 6, 18, .1)
n = 0
while n < 34:
    x0, z0, x1, z1 = KP.bounds; p = Point(R.uniform(x0, x1), R.uniform(z0, z1))
    if fr.buffer(-1.5).contains(p) and pw.distance(p) > 2 and all(math.hypot(p.x - q[0], p.y - q[1]) > 6.5 for q in PTS if q[2] in (2, 42, 37, 3, 20)): tree(p.x, p.y, R.choice([2, 2, 42, 42, 37, 3, 20])); n += 1
for w in W:
    for d in np.arange(8, w.length, 19): p, q = w.interpolate(d), w.interpolate(d + .5); a = math.atan2(q.x - p.x, q.y - p.y); s = math.cos(a), -math.sin(a); pt(p.x + s[0] * 1.9, p.y + s[1] * 1.9, 17, a); pt(p.x - s[0] * 1.8, p.y - s[1] * 1.8, 15, a + math.pi / 2)
pt(60, 270.5, 24, .6); pt(66, 273, 26, 1.2)

# ---- Köztársaság tér: benzinkút udvara, automaták, háromszögű zöld a patak mellett
KZ = free(Polygon([(-487, -92), (-438, -92), (-470, -38), (-481, -62)]), -462, -70, 60, .3); g = Polygon([(-483, -60), (-458, -60), (-470, -40), (-478, -52)]); pad(KZ.difference(g), 'asphalt', [225, 225, 225], 0, 0)
for x, z in [(-474, -56), (-468, -52)]: tree(x, z, 2, .8)
pt(-466, -57.5, 15, 3.1); G2 = free(Polygon([(-434, -88), (-416, -92), (-408, -78), (-436, -62), (-448, -62)]), -425, -75, 40, .3, .5); 
for x, z, k in [(-428, -84, 2), (-420, -86, 42), (-416, -80, 20), (-432, -68, 2)]: tree(x, z, k, .8)
pt(-424, -77.5, 15, .35); pt(-429, -74, 17); pt(-417, -76.5, 15, .35); pt(-421, -74, 16)

# ---- Mátyás király tér
MT = way(106300343); c = MT.centroid; pad(LineString([(MT.bounds[0], c.y), (MT.bounds[2], c.y)]).buffer(1).union(Point(c).buffer(4.2, 24)).intersection(free(MT, c.x, c.y, 60, .3, .6)), 'paver', RED); around(c.x, c.y, 3.4, 4, 15, .8); pt(c.x, c.y, 29)
for q in range(9): a = q * .698; tree(c.x + 11 * math.cos(a), c.y + 8 * math.sin(a), R.choice([42, 2, 20]), .85)

# ---- Petőfi park + sportpálya + játszótér
PP = way(583354553); c = PP.centroid
for q in range(10):
    p = Point(R.uniform(*PP.bounds[::2]), R.uniform(*PP.bounds[1::2]))
    if PP.buffer(-2).contains(p): tree(p.x, p.y, R.choice([2, 42, 37]), .95)
pad(LineString([(c.x - 14, c.y - 6), (c.x, c.y), (c.x + 10, c.y + 12)]).buffer(1).intersection(PP), 'gravel', [236, 226, 206], 0, 0); pt(c.x + 1.8, c.y - 1.2, 15, .7); pt(c.x - 7, c.y - 5.4, 15, .3); pt(c.x, c.y + 3, 27, 1.)
def playground(P, tint, items=(24, 26, 25, 24)):
    pad(P, 'tartan', tint); c = P.centroid; r = math.sqrt(P.area) * .27
    for i, k in enumerate(items): a = .6 + i * 2 * math.pi / len(items); pt(c.x + math.cos(a) * r, c.y + math.sin(a) * r, k, a)
    q = P.exterior
    for i in range(4): p = q.interpolate((i + .5) / 4, True); v = (c.x - p.x, c.y - p.y); l = math.hypot(*v); pt(p.x + v[0] / l * 1.1, p.y + v[1] / l * 1.1, 15, math.atan2(v[0], v[1]))
playground(way(1375180397), [214, 96, 72], (24, 26, 25, 26, 24)); playground(way(436997326), [96, 150, 200])
for e in OSM:
    if e['type'] == 'way' and e.get('tags', {}).get('leisure') == 'playground' and e['id'] not in (1375180397, 436997326):
        P = way(e['id'])
        if P.is_valid and P.area > 60: playground(P, R.choice([[206, 104, 80], [110, 160, 120], [216, 190, 140]]))
pt(-631, -429, 40); pt(-634, -426, 26)

# ---- Pumpapálya (aszfalt) és BMX pálya (föld): domborzati felület
def frame(P):
    r = P.minimum_rotated_rectangle; c = list(r.exterior.coords); a, b = LineString(c[:2]).length, LineString(c[1:3]).length; i = 0 if a >= b else 1; ux, uz = c[i + 1][0] - c[i][0], c[i + 1][1] - c[i][1]; l = math.hypot(ux, uz); return P.centroid.x, P.centroid.y, math.atan2(uz, ux), max(a, b), min(a, b)
def hf(P, surf, tint, f, st=.5):
    cx, cz, an, L, B = frame(P); nx, nz = int(L / st) + 1, int(B / st) + 1; H, A = [], []
    for j in range(nz):
        for i in range(nx): h, m = f((i - (nx - 1) / 2) * st, (j - (nz - 1) / 2) * st, L, B); H.append(int(round(max(0, h) * 100))); A.append(m)
    HF.append(dict(x=round(cx, 2), z=round(cz, 2), a=round(an, 4), nx=nx, nz=nz, st=st, h=H, m=A, s=S[surf], p=PH[surf], t=tint))
def pump(x, z, L, B):
    a, b, w = L / 2 - 6, B / 2 - 3.2, 1.5; r = b; e = max(abs(x) - (a - r) - 0, 0) * (1 if x > 0 else -1)
    s = a - r; q = max(-s, min(s, x)); d = math.hypot(x - q, z); o = d - r; k = abs(o)
    per = 4 * s + 2 * math.pi * r
    if abs(x) <= s: t = (x + s) if z < 0 else (2 * s + math.pi * r + (s - x))
    else: an = math.atan2(z, x - q); t = (2 * s + (an + math.pi / 2) * r) if x > 0 else (4 * s + math.pi * r + ((an - math.pi / 2) % (2 * math.pi)) * r)
    n = round(per / 5.2); roll = .27 * (1 - math.cos(t / per * n * 2 * math.pi)) if abs(x) <= s + 1 else .12
    berm = max(0, o + 1.2) * .55 * min(1, max(0, (abs(x) - s) / 2)); h = .12 + roll + berm; edge = max(0, k - w); return h - edge * .75, 1 if k < w else 0
hf(way(1498698962), 'asphalt', [215, 215, 220], pump)
def bmx(x, z, L, B):
    lane = 0 if z < 0 else 1; zc = -B / 4 if lane == 0 else B / 4; k = abs(z - zc); w = B * .17; J = [(-L * .3, .9, 2.6, 1.6), (-L * .06, 1.2, 3, 2), (L * .2, 1.1, 2.8, 1.8)] if lane == 0 else [(-L * .33 + 4.4 * i, .5, 1.7, .3) for i in range(int(L * .66 / 4.4) + 1)]; h = .05
    for c, H, up, top in J: d = abs(x - c); h = max(h, H * (1 if d < top / 2 else .5 + .5 * math.cos(math.pi * min(1, (d - top / 2) / up))))
    return h - max(0, k - w) * .7, 1 if k < w else 0
hf(way(930189559), 'dirt', [214, 184, 150], bmx)
# ==== Sportpályák, HÉV-megállók, parkok, templomterek az egész térképen (Kistarcsa ugyanolyan részletes, mint Pécel)
import collections
from net import Net, CI
NT = RS.R; WAYS = {e['id']: e for e in OSM if e['type'] == 'way'}
def obb(P):
    r = P.minimum_rotated_rectangle; c = np.array(r.exterior.coords)[:4]; a, b = c[1] - c[0], c[2] - c[1]; la, lb = np.hypot(*a), np.hypot(*b)
    if la < lb: a, b, la, lb = b, a, lb, la
    return np.array([r.centroid.x, r.centroid.y]), a / la, b / lb, la, lb
def poly_ok(P): return P.is_valid and P.area > 60 and -7900 < P.centroid.x < 9000 and -8500 < P.centroid.y < 9000
def lines(c, u, v, seg, w=.1):
    for q in seg: pad(LineString([tuple(c + u * x + v * y) for x, y in q]).buffer(w / 2, cap_style='square'), 'concrete', [255, 255, 255], 0, 0)
def rect(a, b): return [(-a, -b), (a, -b), (a, b), (-a, b), (-a, -b)]
def arc(r, a0, a1, x=0, y=0, n=20): return [(x + r * math.cos(a0 + (a1 - a0) * i / n), y + r * math.sin(a0 + (a1 - a0) * i / n)) for i in range(n + 1)]
def pitch(P, t):
    c, u, v, L, B = obb(P); sp = t.get('sport', 'multi'); yw = math.atan2(u[0], u[1]); a, b = L / 2 - 1.2, B / 2 - 1.2; Q = P.buffer(0)
    if sp == 'skateboard':
        pad(Q, 'concrete', [214, 214, 216])
        for k, (x, y, r) in enumerate([(-a + 1.5, 0, 0), (a - 1.5, 0, math.pi), (0, b * .5, math.pi / 2), (0, -b * .4, 0)]): pt(*(c + u * x + v * y), 48, yw + r)
        return
    if sp == 'tennis': pad(Q, 'gravel', [214, 122, 84], 0, 0); a, b = min(a, 11.9), min(b, 5.5); lines(c, u, v, [rect(a, b), [(-a, b * .75), (a, b * .75)], [(-a, -b * .75), (a, -b * .75)], [(-6.4, -b * .75), (-6.4, b * .75)], [(6.4, -b * .75), (6.4, b * .75)], [(-6.4, 0), (6.4, 0)]], .06); pt(*c, 45, yw); return
    if sp == 'teqball': pad(Q, 'tartan', [70, 120, 170]); pt(*c, 40, yw); return
    if L > 70: big_ = [rect(a, b), [(0, -b), (0, b)], arc(min(9.15, b * .4), 0, 2 * math.pi), *[[(s_ * a, -b * .5), (s_ * (a - min(16.5, a * .3)), -b * .5), (s_ * (a - min(16.5, a * .3)), b * .5), (s_ * a, b * .5)] for s_ in (1, -1)], *[[(s_ * a, -b * .22), (s_ * (a - 5.5), -b * .22), (s_ * (a - 5.5), b * .22), (s_ * a, b * .22)] for s_ in (1, -1)]]; lines(c, u, v, big_); goal = 1
    else:
        hard = t.get('surface') in ('asphalt', 'concrete', 'tartan', 'artificial_turf') or L < 45 and sp != 'soccer'; col = [96, 150, 96] if sp == 'soccer' else [170, 92, 78]
        if hard or sp in ('multi', 'basketball'): pad(Q, 'tartan', col)
        lines(c, u, v, [rect(a, b), [(0, -b), (0, b)], arc(min(3, b * .4), 0, 2 * math.pi), arc(min(6, b * .6), -math.pi / 2, math.pi / 2, -a), arc(min(6, b * .6), math.pi / 2, 3 * math.pi / 2, a)], .08); goal = sp != 'basketball'
    for s_ in (1, -1):
        if goal: pt(*(c + u * s_ * (a + .1)), 43, yw + (math.pi if s_ > 0 else 0), 0, 1 if L > 70 else .62)
        if sp in ('basketball', 'multi') and L < 60: pt(*(c + u * s_ * (a + .9)), 44, yw + (math.pi if s_ > 0 else 0))
        if L > 40: [pt(*(c + u * s_ * a * .62 + v * w_ * (B / 2 + 1.6)), 23, yw + (math.pi / 2 if w_ < 0 else -math.pi / 2)) for w_ in (1, -1)]
    for k in range(3): pt(*(c + u * (k - 1) * 4 + v * (B / 2 + 1.2)), 15, math.atan2(-v[0], -v[1]))
def park(P, n=None, mono=0, dens=95):
    """sétány két átlóban, középen kis tér, padok, lámpák, fák"""
    fr = free(P, P.centroid.x, P.centroid.y, 120, .5, .6); c, u, v, L, B = obb(P)
    if fr.is_empty: return
    r = min(5.5, B * .16); W = [LineString([tuple(c - u * L / 2), tuple(c - u * L * .2 + v * B * .06), tuple(c), tuple(c + u * L * .22 - v * B * .07), tuple(c + u * L / 2)]), LineString([tuple(c - v * B / 2), tuple(c + u * L * .03), tuple(c + v * B / 2)])]; pw = unary_union([w.buffer(1.1, 8) for w in W] + [Point(*c).buffer(r, 28)]); pad(pw.intersection(fr), 'paver', R.choice([RED, GREY, YEL]))
    if mono: pt(*c, mono, 1.2)
    if r > 2.6: around(*c, r * .78, 4, 15, .7); around(*c, r * .9, 4, 18, .1)
    for w in W:
        for d in np.arange(6, w.length - 3, 17):
            p, q = w.interpolate(d), w.interpolate(d + .4); a = math.atan2(q.x - p.x, q.y - p.y); s_ = math.cos(a), -math.sin(a)
            if fr.contains(p): pt(p.x + s_[0] * 1.7, p.y + s_[1] * 1.7, 17, a); pt(p.x - s_[0] * 1.6, p.y - s_[1] * 1.6, 15, a + math.pi / 2); pt(p.x - s_[0] * 1.5 + 1.6, p.y - s_[1] * 1.5 + .6, 16)
    x0, z0, x1, z1 = P.bounds; g = fr.buffer(-1.4).difference(pw.buffer(1.8)); T = []; k = 0
    while len(T) < (n or min(40, int(P.area / dens))) and k < 900:
        k += 1; p = Point(R.uniform(x0, x1), R.uniform(z0, z1))
        if g.contains(p) and all(math.hypot(p.x - q[0], p.y - q[1]) > 6 for q in T): T.append((p.x, p.y)); tree(p.x, p.y, R.choice([2, 42, 42, 37, 2, 20, 3]), .9)
np_ = [0, 0]
SK = {106300343, 583354553, 237968918}
for i, e in WAYS.items():
    t = e.get('tags') or {}
    if e.get('nodes') and e['nodes'][0] != e['nodes'][-1] or not t or 'building' in t: continue
    if t.get('leisure') == 'pitch' and t.get('sport') != 'equestrian':
        P = way(i)
        if poly_ok(P) and i not in (1498698962, 930189559) and t.get('sport') not in ('bmx', 'cycling', 'horse_racing', 'motocross', 'shooting', 'model_aerodrome') and P.area < 14000: pitch(P, t); np_[0] += 1
    elif t.get('leisure') == 'park' and i not in SK:
        P = way(i)
        if poly_ok(P) and P.area > 300: park(P, mono={545318192: 27, 1358673061: 28, 545318190: 27}.get(i, 0)); np_[1] += 1
print('pálya, park', np_)
# ---- HÉV-megállók és vasútállomások: peron a vágány két oldalán, esőbeálló, padok, lámpák
RL = np.array([k for k in NT.seg if NT.A['c'][NT.SA[k]] in (CI['light_rail'], CI['rail']) and NT.A['tu'][NT.SA[k]] == 0 and NT.A['ly'][NT.SA[k]] <= 0]); per = 0; RLS = shapely.linestrings(np.stack([np.stack([NT.X[RL], NT.Z[RL]], 1), np.stack([NT.X[RL + 1], NT.Z[RL + 1]], 1)], 1)); RT = shapely.STRtree(RLS); RB = lambda g: shapely.union_all(RLS[RT.query(g)]).buffer(2.75, cap_style='flat')
BL = lambda g: unary_union([Polygon(p).buffer(.4) for p, k, i in buildings(g.centroid.x, g.centroid.y, 90) if len(p) > 2])
for e in OSM:
    t = e.get('tags') or {}
    if e['type'] != 'node' or t.get('railway') not in ('halt', 'station'): continue
    x, z = xy(e['lon'], e['lat']); q = RT.query(Point(x, z), predicate='dwithin', distance=60)
    if not len(q) or not (-7900 < x < 9000 and -8500 < z < 9000): continue
    k = min(q, key=lambda j: RLS[j].distance(Point(x, z))); c_ = NT.chain_of[RL[k]]; near = LineString(NT.pts(c_)); s0 = near.project(Point(x, z)); hl = 55 if NT.cc[c_] == CI['light_rail'] else 70; trk = shapely.ops.substring(near, max(0, s0 - hl), min(near.length, s0 + hl))
    if trk.length < 40: continue
    for sd in (1, -1):
        g = trk.buffer(sd * 6.4, single_sided=True, cap_style='flat'); g = big(g.difference(RB(g)).difference(RS_u := road_shape(x, z, 110, .5)).difference(BL(g)).buffer(-.6).buffer(.6))
        if g.is_empty or g.area < 60 or g.length < 60: continue
        pad(g, 'paver', GREY, 0, .32); edge = trk.offset_curve(sd * 3.25); pad(edge.buffer(.2, cap_style='flat').intersection(g), 'concrete', [250, 206, 70], 0, .325); per += 1; row = trk.offset_curve(sd * 5.4)
        for d in np.arange(6, row.length - 4, 12.5):
            p, r_ = row.interpolate(d), trk.interpolate(trk.project(row.interpolate(d))); a = math.atan2(r_.x - p.x, r_.y - p.y)
            if not g.buffer(-.4).contains(p): continue
            i = int(d / 12.5); 
            if i % 3 == 1: pt(p.x, p.y, 14, a)
            elif i % 3 == 0: pt(p.x, p.y, 1, a)
            else: pt(p.x, p.y, 15, a); w = row.interpolate(d + 1.8); pt(w.x, w.y, 16)
print('peron', per)
# ---- Kistarcsa: városháza tere, piac, kórház, templomkertek, uszoda, sportközpont
def plaza(pts_, col, trees=0, mono=0, flags=0, benches=6, extra=()):
    P = Polygon(pts_); g = free(P, P.centroid.x, P.centroid.y, 80, .4, .3)
    if g.is_empty: return print('üres tér', pts_[0])
    g = big(g); pad(g, 'paver', col); c = g.representative_point() if not g.contains(g.centroid) else g.centroid
    if mono: pt(c.x, c.y, mono, .8); around(c.x, c.y, 3.4, 4, 15, .4)
    q = g.buffer(-1.3); q = big(q) if not q.is_empty else q
    if q.is_empty: return
    n_ = max(4, int(q.exterior.length / 11))
    for i in range(n_):
        p = q.exterior.interpolate((i + .5) / n_, normalized=True); a = math.atan2(c.x - p.x, c.y - p.y); k = (17, 18, 15, 16)[i % 4]; pt(p.x, p.y, k, a)
    for i in range(flags): pt(c.x + (i - flags / 2) * 1.8, c.y - 4.6, 30, .5)
    i = 0; T = []
    while len(T) < trees and i < 400:
        i += 1; x0, z0, x1, z1 = q.bounds; p = Point(R.uniform(x0, x1), R.uniform(z0, z1))
        if q.buffer(-1).contains(p) and p.distance(c) > 5 and all(p.distance(o) > 6 for o in T): T.append(p); tree(p.x, p.y, R.choice([2, 42]), .75)
    for x, z, k, a in extra: pt(x, z, k, a)
def ring_plaza(i, w, col, **kw):
    """burkolt sáv egy épület körül"""
    B_ = way(i); e = B_.minimum_rotated_rectangle.buffer(w, join_style='mitre'); plaza(list(e.exterior.coords)[:-1], col, **kw)
ring_plaza(371483562, 9, [222, 206, 178], trees=6, benches=6); ring_plaza(688696179, 6, GREY, trees=4); ring_plaza(730006803, 6, GREY, trees=4)
plaza([(-6152, -6262), (-6116, -6262), (-6100, -6236), (-6112, -6212), (-6150, -6218)], RED, trees=5, mono=28, flags=3)
plaza([(-5806, -6586), (-5770, -6590), (-5716, -6540), (-5712, -6500), (-5752, -6476), (-5800, -6520)], YEL, trees=3)
for i in range(9): f = (i + .5) / 9; pt(-5792 + 51 * f - 5.2, -6543 + 56 * f + 4.9, 46, math.atan2(-.74, .67))
plaza([(-6420, -5650), (-6375, -5680), (-6350, -5650), (-6392, -5612)], GREY, trees=6, mono=27, flags=3)
for x, z, r_ in [(-6120, -6470, 8), (-6100, -6452, 0)]: pt(x, z, 18, r_)

# ---- Kun József utcai buszvégállomás: egyetlen összefüggő aszfalt a Maglódi út mellett, peronnal, állásjelöléssel
pad(Polygon([(99, 1286), (104.5, 1286), (111, 1296.5), (116.5, 1304), (118.6, 1302.6), (121, 1306), (124.6, 1311.5), (126, 1318), (128.5, 1329), (122.5, 1331), (119, 1329.8), (99, 1329.8)]), 'asphalt', [255, 255, 255], 0, 0, 1)
pad(Polygon([(104.5, 1286), (107, 1284.6), (113.4, 1294), (119, 1302.4), (116.5, 1304), (111, 1296.5)]), 'paver', GREY)
def line(a, b, w=.12): pad(LineString([a, b]).buffer(w / 2, cap_style='flat'), 'concrete', [255, 255, 250], 0, 0)
u = np.array([116.5 - 104.5, 1304 - 1286]); u = u / math.hypot(*u); n_ = np.array([-u[1], u[0]]); o = np.array([105.6, 1287.9])
q = o + n_ * 3.1; line(q, q + u * 19.5)
for d in (0, 13., 19.5): line(o + n_ * .25 + u * d, o + n_ * 3.1 + u * d)
for k in range(5): line(o + n_ * .5 + u * (1.2 + 2.3 * k), o + n_ * 2.8 + u * (2.5 + 2.3 * k))
w = lambda d, e: tuple(o - n_ * e + u * d); y = math.atan2(n_[0], n_[1])
pt(*w(7, 1.7), 14, y); pt(*w(12.6, .7), 13, y); pt(*w(3.2, 1.8), 16); pt(*w(10.6, 1.9), 15, y); pt(*w(16.5, 1.9), 34, y); pt(*w(1.4, 1.5), 1, y); pt(*w(18.3, 1.5), 1, y)

# ---- tárgy nem állhat úttesten: a legközelebbi szabad helyre kerül
BP = [b[0] for b in pickle.load(open(os.path.join(CACHE, 'buildings.pkl'), 'rb'))]; BT_ = shapely.STRtree(BP); PTS = [p for p in PTS if not len(BT_.query(Point(p[0], p[1]), predicate='dwithin', distance=.3)) and not len(RT.query(Point(p[0], p[1]), predicate='dwithin', distance=2.6))]
MAR = {31: .7, 17: .35, 2: .8, 42: .8, 15: .6, 18: .6}; mv = 0; keep = []
for p in PTS:
    m = MAR.get(p[2], .3)
    if RS.dist(p[0], p[1], m + .1) < m and not (p[2] in (13, 14)):
        c = [(r * math.cos(a * math.pi / 8), r * math.sin(a * math.pi / 8)) for r in (.4, .8, 1.3, 1.9, 2.6, 3.4, 4.4, 5.6) for a in range(16)]; g = next((q for q in c if RS.dist(p[0] + q[0], p[1] + q[1], m + .1) >= m), None)
        if g is None: continue
        p[0] = round(p[0] + g[0], 2); p[1] = round(p[1] + g[1], 2); mv += 1
    keep.append(p)
PTS = keep
pickle.dump(PADS, open(os.path.join(CACHE, 'pads.pkl'), 'wb'), protocol=4); json.dump(dict(pts=PTS, hf=HF), open(os.path.join(OUT, 'squares.json'), 'w'), separators=(',', ':'))
print(len(PADS), 'burkolat', len(PTS), 'tárgy, arrébb téve', mv, len(HF), 'felület')
