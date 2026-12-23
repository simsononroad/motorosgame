"""házak ellenőrzése: hány van településenként, és áll-e ház az úttesten.  hazcheck.py [másik buildings.bin az összevetéshez]"""
import pickle, sys
import numpy as np, shapely
from shapely import STRtree
from common import *
from net import RoadSurf
from readbin import load
T = dict(Pécel=(224, -202, 2600), Kistarcsa=(-5872, -6164, 1900), Kerepes=(-4122, -8041, 1500), Nagytarcsa=(-4377, -4167, 1400), Isaszeg=(4513, -4563, 1500), Maglód=(1325, 4930, 1500), Gyömrő=(3972, 7446, 1500), Ecser=(-1748, 4981, 1300), Rákoscsaba=(-3784, 974, 1500)); R = []
for f in [os.path.join(OUT, 'buildings.bin')] + sys.argv[1:]:
    a, m = load(f); ch = np.repeat(np.arange(len(a['chunk']) - 1), np.diff(a['chunk'].astype(int))); p = a['pts'].reshape(-1, 2) / m['q']; ps = a['ps'].astype(int); c = np.stack([np.add.reduceat(p[:, k], ps[:-1]) / np.diff(ps) for k in (0, 1)], 1); x, z = X0 + (ch % NCX + .5) * CHUNK + c[:, 0], Z0 + (ch // NCX + .5) * CHUNK + c[:, 1]
    print(f, 'épület', len(ch)); R.append([int(((abs(x - q[0]) < q[2]) & (abs(z - q[1]) < q[2])).sum()) for q in T.values()])
for i, k in enumerate(T): print(f'{k:12}', *(f'{r[i]:6}' for r in R))
B = pickle.load(open(os.path.join(CACHE, 'buildings.pkl'), 'rb')); P = np.array(RoadSurf().P); G = np.array([b[0] for b in B]); a, b = STRtree(P).query(G, predicate='intersects'); w = np.zeros(len(G)); np.add.at(w, a, shapely.area(shapely.intersection(G[a], P[b]))); ms = np.array(['ms' in b[9] for b in B])
print('1 m2-nél többel az úttestre lóg: OSM-ház', int((w[~ms] > 1).sum()), 'Microsoft-alaprajz', int((w[ms] > 1).sum()), 'ebből a legnagyobb m2', round(float(w[ms].max()), 1))
