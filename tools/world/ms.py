"""Valódi épület-alaprajzok ott, ahol az OpenStreetMap hiányos: Microsoft Global ML Building Footprints (műholdképből felismert körvonalak, ODbL).
    ms.py kivag    a letöltött 120231031 és 120231033 fájlból (.cache/world/ms/*.csv.gz) kivágja a térkép területét -> tools/data/ms_epuletek.json.gz
A buildings.py a `valodi` függvényt hívja: az OSM-ben már meglévő, úton, sínen, téren vagy pályán álló alaprajzok kimaradnak."""
import collections, gzip, json, os, pickle, sys
import numpy as np, shapely
from shapely import STRtree
from shapely.geometry import LineString, Polygon
from common import *

FILE = 'tools/data/ms_epuletek.json.gz'; TILES = ('120231031', '120231033')
STREET = ('residential', 'living_street', 'unclassified', 'tertiary', 'secondary', 'primary', 'pedestrian')

def kivag():
    lo0, la1 = to_lonlat(X0 - 20, Z0 - 20); lo1, la0 = to_lonlat(X1 + 20, Z1 + 20); O = []
    for q in TILES:
        for l in gzip.open(f'.cache/world/ms/{q}.csv.gz', 'rt'):
            i = l.index('[[[') + 3; x, y = l[i:i + 44].split(',')[:2]; x = float(x); y = float(y.split(']')[0])
            if lo0 < x < lo1 and la0 < y < la1: O.append([[round(a, 7), round(b, 7)] for a, b in json.loads(l)['geometry']['coordinates'][0][:-1]])
    O.sort()
    with gzip.open(FILE, 'wt', encoding='utf-8') as f: json.dump({'forras': 'Microsoft Global ML Building Footprints, 2026-02-03, ODbL; ' + ', '.join(TILES), 'p': O}, f, separators=(',', ':'), ensure_ascii=False)
    print('alaprajz', len(O), round(os.path.getsize(FILE) / 1e6, 2), 'MB')

def lines(key, val):
    nodes, _, ways, _ = load_osm(); o = []
    for nd, t in ways.values():
        if t.get(key) in val and t.get('tunnel') != 'yes':
            p = [nodes[n] for n in nd if n in nodes]
            if len(p) > 1: o.append(LineString(p))
    return o

def valodi(B, ban, minarea=13):
    """B: [(alaprajz, címkék, azonosító)] az OSM-ből; ban: tiltott területek -> új épületek ugyanebben az alakban"""
    M = np.array([Polygon([to_xz(*q) for q in p]).buffer(0) for p in json.load(gzip.open(FILE, 'rt', encoding='utf-8'))['p']]); G = np.array([b[0] for b in B]); T = STRtree(G)
    # a két forrás műholdképe kicsit eltolva fekszik: a közös házakból 1 km-es mezőnként kimért eltolás levonva
    a, b = T.query(M, predicate='intersects'); A = shapely.area(M); w = shapely.area(shapely.intersection(M[a], G[b])); r = shapely.area(G[b]) / A[a]; ok = (w > .7 * A[a]) & (r > .8) & (r < 1.25)
    c = shapely.get_coordinates(shapely.centroid(M)); d = c[a[ok]] - shapely.get_coordinates(shapely.centroid(G[b[ok]])); at = c[a[ok]]; md = np.median(d, 0); cell = collections.defaultdict(list)
    for (x, z), e in zip(at, d): cell[int(x // 1000), int(z // 1000)].append(e)
    med = {}
    for k in {(int(x // 1000), int(z // 1000)) for x, z in c}:
        q = [e for i in (-1, 0, 1) for j in (-1, 0, 1) for e in cell.get((k[0] + i, k[1] + j), ())]; med[k] = np.median(q, 0) if len(q) > 40 else md
    sh = np.array([med[int(x // 1000), int(z // 1000)] for x, z in c]); n = shapely.get_num_coordinates(M); P = shapely.get_coordinates(M) - np.repeat(sh, n, 0); M = shapely.set_coordinates(M, P); shapely.prepare(M)
    st = collections.Counter(összes=len(M)); keep = A >= minarea; st['túl kicsi'] = int((~keep).sum())
    def drop(name, bad): st[name] = int((bad & keep).sum()); keep[bad] = False
    a, b = T.query(M, predicate='intersects'); ov = np.zeros(len(M)); np.add.at(ov, a, shapely.area(shapely.intersection(M[a], G[b]))); drop('OSM-ben megvan', ov > .12 * A)
    bt = STRtree(ban); bad = np.zeros(len(M), bool); bad[bt.query(shapely.centroid(M), predicate='intersects')[0]] = True; drop('tér, pálya, víz', bad)
    rt = STRtree(lines('railway', ('rail', 'light_rail', 'tram', 'subway'))); bad = np.zeros(len(M), bool); bad[rt.query(M, predicate='dwithin', distance=2.6)[0]] = True; drop('sínen', bad)
    # úttest: ami belelóg, abból a kilógó rész marad, ha még háznyi
    if os.path.exists(os.path.join(CACHE, 'surfA.pkl')):
        from net import RoadSurf
        RS = RoadSurf(); R = np.array(RS.P); rt = STRtree(R); a, b = rt.query(M, predicate='dwithin', distance=.5); by = collections.defaultdict(list); bad = np.zeros(len(M), bool); cut = 0
        for i, j in zip(a, b):
            if keep[i]: by[i].append(j)
        for i, js in by.items():
            q = shapely.difference(M[i], shapely.union_all(R[js]).buffer(.6, quad_segs=2)).buffer(-.8, join_style=2).buffer(.8, join_style=2); q = max(q.geoms, key=lambda g: g.area) if q.geom_type == 'MultiPolygon' and len(q.geoms) else q
            if q.geom_type != 'Polygon' or q.area < max(minarea, .6 * A[i]): bad[i] = True
            else: M[i] = q.simplify(.3); cut += 1
        drop('úton', bad); st['úthoz igazítva'] = cut
    print('Microsoft:', dict(st), 'marad', int(keep.sum()), '| eltolás m', md.round(2)); return [(M[i], {'building': 'yes', 'ms': 1}, 8 * 10 ** 11 + int(i)) for i in np.nonzero(keep)[0]]

def mellek(B):
    """hátsó épületek: a telken az utca felől nagyobb ház áll előttük -> azonosítók"""
    S = STRtree(lines('highway', STREET)); G = np.array([b[0] for b in B]); A = shapely.area(G)
    i, d = S.query_nearest(G, max_distance=120, return_distance=True, all_matches=False); D = np.full(len(G), 1e9); D[i[0]] = d; T = STRtree(G); small = np.nonzero((A < 80) & (D > 12))[0]
    a, b = T.query(G[small], predicate='dwithin', distance=16); a = small[a]; ok = (b != a) & (A[b] > 60) & (A[b] > .9 * A[a]) & (D[b] < D[a] - 5); return {B[k][2] for k in np.unique(a[ok])}

if __name__ == '__main__' and sys.argv[1:] == ['kivag']: kivag()
