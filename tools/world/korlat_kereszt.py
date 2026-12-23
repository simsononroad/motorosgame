"""Keresztben áll-e korlát egy úton: a felépített korlátelemek (tools/world/korlat.py 1. lépése) és az úttengelyek metszése azonos szinten.  $PY tools/world/korlat_kereszt.py <korlat.bin>"""
import sys, numpy as np, shapely; sys.path.insert(0, 'tools/world')
from net import *
def main(f):
    R = Net(); W = np.fromfile(f, np.float32).reshape(-1, 10).astype(float); W = W[np.hypot(W[:, 2] - W[:, 0], W[:, 3] - W[:, 1]) > .02]; sg = R.seg[np.isin(R.cc[R.chain_of[R.seg]], list(DRIVE)) & (R.A['tu'][R.SA[R.seg]] == 0)]; out = []
    for o in (-.6, -.3, 0, .3, .6):      # tengely és a sávok közepe
        w = np.where(o < 0, R.wl, R.wr); a = R.cross(sg, 0., o * w[sg]); b = R.cross(sg, 1., o * w[sg + 1]); T = shapely.linestrings(np.stack([a, b], 1)); G = shapely.linestrings(np.stack([W[:, 0:2], W[:, 2:4]], 1)); i, j = STRtree(T).query(G, predicate='intersects'); p = shapely.centroid(shapely.intersection(G[i], T[j])); x = shapely.get_x(p); z = shapely.get_y(p)
        t = np.clip(((x - a[j, 0]) * (b[j, 0] - a[j, 0]) + (z - a[j, 1]) * (b[j, 1] - a[j, 1])) / (((b[j] - a[j]) ** 2).sum(1) + 1e-9), 0, 1); d = W[i, 4] - R.hat(sg[j], t); k = np.abs(d) < 1.6; out += [(round(x[q], 1), round(z[q], 1), CLS[R.cc[R.chain_of[sg[j[q]]]]], int(R.chain_of[sg[j[q]]]), round(d[q], 1), 'szalag' if W[i[q], 6] == 3 else 'híd', o) for q in np.nonzero(k)[0]]
    seen = []; 
    for v in out:
        if not any(abs(v[0] - q[0]) < 14 and abs(v[1] - q[1]) < 14 and v[3] == q[3] for q in seen): seen.append(v)
    print(f'{len(out)} metszés, {len(seen)} hely'); [print('  ', v) for v in seen[:40]]
if __name__ == '__main__': main(sys.argv[1])
