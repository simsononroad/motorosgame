"""Szalagkorlátok ellenőrzése az M0-n (és minden autópályán, autóúton, ráhajtón) a TÉNYLEGESEN felépített pályán.
1) .cache/target/gyors/examples/korlat .cache/tmp/korlat.bin      (MOTO_ADAT=$PWD/public; minden térképrészt megépít, kiírja a korlátelemeket)
2) $PY tools/world/korlat.py .cache/tmp/korlat.bin                (2 méterenként mindkét útszél, majd maguk a korlátelemek)"""
import sys, os, math, collections, json, numpy as np, shapely
sys.path.insert(0, 'tools/world')
from readbin import roads
from shapely import STRtree
from net import RoadSurf
NEV = {0: 'M31 (autópálya)', 1: 'M0, M4 (autóút)', 13: 'ráhajtók'}
def main(f, cls=(0, 1, 13), out=None):
    r = roads(); mt = json.load(open('public/world/meta.json')); X, Z, H, SA, WL, WR, cs = r['x'], r['z'], r['h'], r['sa'], r['wl'], r['wr'], r['cs'].astype(int); at = r['attr']; C = np.array([a['c'] for a in at]); TU = np.array([a['tu'] for a in at]); BR = np.array([bool(a['br'] and a['ly'] > 0) for a in at])
    bx, bz, ch = mt['x0'], mt['z0'], mt['chunk']; ex_, ez_ = bx + ch * mt['ncx'], bz + ch * mt['ncz']
    W = np.fromfile(f, np.float32).reshape(-1, 10).astype(float); W = W[np.hypot(W[:, 2] - W[:, 0], W[:, 3] - W[:, 1]) > .05]; mx, mz = (W[:, 0] + W[:, 2]) / 2, (W[:, 1] + W[:, 3]) / 2; far = np.maximum(np.abs(np.floor((mx - bx) / ch) - W[:, 7]), np.abs(np.floor((mz - bz) / ch) - W[:, 8])); len_ = np.hypot(W[:, 2] - W[:, 0], W[:, 3] - W[:, 1])
    WT = STRtree(shapely.linestrings(np.stack([W[:, 0:2], W[:, 2:4]], 1)))
    N = len(X); chain = np.repeat(np.arange(len(cs) - 1), np.diff(cs)); last = np.zeros(N, bool); last[cs[1:] - 1] = True; sg = np.nonzero(~last)[0]; dr = sg[np.isin(C[SA[sg]], [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 13, 14]) & (TU[SA[sg]] == 0)]
    RT = STRtree(shapely.linestrings(np.stack([np.c_[X[dr], Z[dr]], np.c_[X[dr + 1], Z[dr + 1]]], 1)))
    def road(px, pz, rad=14.):   # minden közeli úttest: (távolság a szélétől, magasság, lánc, szakasz)
        o = []
        for q in RT.query(shapely.points(px, pz), predicate='dwithin', distance=rad):
            k = dr[q]; dx, dz = X[k + 1] - X[k], Z[k + 1] - Z[k]; l2 = dx * dx + dz * dz + 1e-9; t = min(1, max(0, ((px - X[k]) * dx + (pz - Z[k]) * dz) / l2)); ex, ez = px - X[k] - dx * t, pz - Z[k] - dz * t; w = (WR[k] + (WR[k + 1] - WR[k]) * t) if -ex * dz + ez * dx > 0 else (WL[k] + (WL[k + 1] - WL[k]) * t); o.append((math.hypot(ex, ez) - w, H[k] + (H[k + 1] - H[k]) * t, chain[k], k))
        return o
    tot = collections.Counter(); bad = []; RS = RoadSurf(True)
    for c in range(len(cs) - 1):
        b, n = cs[c], cs[c + 1] - cs[c]
        if C[SA[b]] not in cls: continue
        k = np.arange(b, b + n - 1); L = np.hypot(X[k + 1] - X[k], Z[k + 1] - Z[k]); S = np.r_[0, np.cumsum(L)]
        if S[-1] < 30: continue
        for sd in (1, -1):
            for d in np.arange(1, S[-1], 2.):
                i = min(n - 2, int(np.searchsorted(S, d, side='right')) - 1); j = b + i; t = (d - S[i]) / max(L[i], 1e-9); ux, uz = (X[j + 1] - X[j]) / max(L[i], 1e-9), (Z[j + 1] - Z[j]) / max(L[i], 1e-9); w = (WR if sd > 0 else WL); w = w[j] + (w[j + 1] - w[j]) * t; x, z, h = X[j] + (X[j + 1] - X[j]) * t, Z[j] + (Z[j + 1] - Z[j]) * t, H[j] + (H[j + 1] - H[j]) * t
                if not (bx < x < ex_ and bz < z < ez_): continue
                nx, nz = -uz * sd, ux * sd; br = BR[SA[j]]; st = None
                if TU[SA[j]]: st = 'alagút'
                else:
                    q = WT.query(shapely.linestrings([(x + nx * (w - 2.4), z + nz * (w - 2.4)), (x + nx * (w + 2.6), z + nz * (w + 2.6))]), predicate='intersects'); g = []
                    for a in q:
                        x0, z0, x1, z1, y0, y1 = W[a, :6]; den = (x1 - x0) * nz - (z1 - z0) * nx; s = ((x - x0) * nz - (z - z0) * nx) / (den if abs(den) > 1e-9 else 1e-9); s = min(1, max(0, s)); off = (x0 + (x1 - x0) * s - x) * nx + (z0 + (z1 - z0) * s - z) * nz - w; g.append((abs(off - .5), off, y0 + (y1 - y0) * s - h, far[a]))
                    lev = [v for v in g if abs(v[2]) < 1.5]
                    if g and not lev: lev = [min(g)] if abs(min(g)[2]) < 6 else []
                    if lev:
                        _, off, dy, fr = min(lev); st = 'ÚTTESTEN' if off < .1 else 'LEBEG' if dy > .4 else 'SÜLLYED' if dy < -.45 else 'MÁSHOL TÖLTŐDIK' if fr > 1 else ('burkolt ék' if RS.dist(x + nx * (w + .6), z + nz * (w + .6)) < .45 else 'TÁVOL') if off > 1.5 else 'jó'
                    else:
                        st = 'csomópont' if any(v[0] < .75 and abs(v[1] - h) < 1.5 and v[2] != c for v in road(x + nx * (w + .6), z + nz * (w + .6))) else 'burkolt ék' if RS.dist(x + nx * (w + .6), z + nz * (w + .6)) < .45 else 'HÍD KORLÁT NÉLKÜL' if br else 'HIÁNYZIK'
                tot[(int(C[SA[b]]), st)] += 2
                if st not in ('jó', 'csomópont', 'alagút', 'burkolt ék'): bad.append((st, c, sd, d, x, z))
    print('--- az utak széle, 2 méterenként')
    for q in cls:
        s = {k[1]: v for k, v in tot.items() if k[0] == q}; T = sum(s.values()) or 1; print(f"{NEV.get(q, q)}: {T/1000:.1f} km útszél | " + ', '.join(f'{k} {v/1000:.2f} km ({v*100/T:.1f}%)' for k, v in sorted(s.items(), key=lambda q: -q[1])))
    print('--- összefüggő hibás szakaszok (hossz, hely)')
    run = {}; prev = None
    for b in bad:
        if prev and prev[:3] == b[:3] and b[3] - prev[3] < 5: run[key][1] = b
        else: key = (b[0], b[1], b[2], b[3]); run[key] = [b, b]
        prev = b
    R_ = sorted(run.values(), key=lambda v: -(v[1][3] - v[0][3])); cnt = collections.Counter(v[0][0] for v in R_); print(dict(cnt))
    for k in cnt: print(' ', k, [(f'{v[1][3]-v[0][3]+2:.0f} m', v[0][1], 'j' if v[0][2] > 0 else 'b', round((v[0][4] + v[1][4]) / 2), round((v[0][5] + v[1][5]) / 2)) for v in R_ if v[0][0] == k][:int(os.environ.get('N', 8))])
    # maguk a korlátelemek
    g3 = np.nonzero(W[:, 6] == 3)[0]; e = collections.Counter(); ex = collections.defaultdict(list)
    for a in g3:
        x, z, y = mx[a], mz[a], (W[a, 4] + W[a, 5]) / 2; o = road(x, z); s = 'jó'
        if not (bx <= x <= ex_ and bz <= z <= ez_): s = 'térképen kívül'
        elif far[a] > 1: s = 'másik térképrészben tárolva'
        elif any(v[0] < .05 and abs(v[1] - y) < 1.5 for v in o): s = 'úttesten'
        elif y - W[a, 9] > .45: s = 'lebeg a talaj fölött'
        elif y - W[a, 9] < -.45: s = 'talajban'
        e[s] += len_[a]; 
        if s != 'jó': ex[s].append((round(x), round(z), round(y - W[a, 9], 1)))
    print(f'--- a korlátelemek ({e.total()/1000:.1f} km)'); print(', '.join(f'{k} {v/1000:.2f} km' for k, v in e.most_common()))
    for k, v in ex.items(): print(' ', k, v[::max(1, len(v) // 6)][:7])
    if out: json.dump([(b[0], int(b[1]), b[2], round(float(b[4]), 1), round(float(b[5]), 1)) for b in bad], open(out, 'w'), ensure_ascii=False)
if __name__ == '__main__': main(sys.argv[1], out=sys.argv[2] if len(sys.argv) > 2 else None)
