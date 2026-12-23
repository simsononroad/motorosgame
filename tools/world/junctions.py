"""Csomópontok formázása: a mellékút a főút pályaszintjére fut be. roads.pkl -> net.pkl (több csúcs, összehangolt magasság, rangsor)."""
import collections, math, os, pickle, sys, time
import numpy as np, shapely
from shapely import STRtree
from common import *
from roads import CLS, CI, DRIVE
from net import Net, PR, PATHS, RIB, cutpairs

def insert(R, adds):
    """csúcsok beszúrása: adds = {lánc: [ívhossz,...]}; frissíti a tömböket és a csomópont-hivatkozásokat"""
    keys = ('X', 'Z', 'H', 'wl', 'wr'); new = {k: [] for k in keys}; SA, YI, CH, remap = [], [], [], {}
    pos = 0
    for c in range(R.nc):
        b, n = R.CH[c]; S = R.S[b:b + n]; ad = sorted(adds.get(c, ())); out = []; last = -1e9
        for d in ad:                              # túl közeli pontok elhagyása
            j = int(np.searchsorted(S, d))
            if d - last < .4 or d < .35 or d > S[-1] - .35 or min(abs(d - S[min(n - 1, j)]), abs(d - S[max(0, j - 1)])) < .35: continue
            out.append(d); last = d
        s2 = np.sort(np.concatenate([S, out])) if out else S; k = np.clip(np.searchsorted(S, s2, side='right') - 1, 0, n - 2); L = np.maximum(R.L[b + k], 1e-9); t = np.clip((s2 - S[k]) / L, 0, 1)
        for q in keys: a = getattr(R, q); new[q].append(a[b + k] * (1 - t) + a[b + k + 1] * t)
        sa = R.SA[b + k].copy(); sa[-1] = R.SA[b + n - 1]; SA.append(sa); YI.append(R.yi[b + k]); remap[c] = np.searchsorted(s2, S, side='left'); CH.append((pos, len(s2))); pos += len(s2)
    d = dict(R.raw); d.update({q: np.concatenate(new[q]) for q in keys}); d['SA'] = np.concatenate(SA); d['CH'] = np.array(CH, np.int64); d['yi'] = np.concatenate(YI)
    d['chain_of'] = np.repeat(np.arange(R.nc), d['CH'][:, 1]); d['jn'] = {n: [(c, int(remap[c][k])) for c, k in L] for n, L in R.jn.items()}
    return d

def load(d):
    R = Net.__new__(Net); R.raw = d; Net.setup(R, d)
    if not hasattr(R, 'yi'): R.yi = np.zeros(R.N, np.int8)
    return R

def rank(R):
    """szakaszonkénti rangsor: osztály, azon belül a hosszabb lánc; a becsatlakozó láncvég hátrább sorol"""
    ln = np.array([R.length(c) for c in range(R.nc)]); order = np.argsort(np.argsort(ln)) / max(1, R.nc)
    return PR[R.A['c'][R.SA]] * 100 + order[R.chain_of] * 9 - R.yi.astype(float) * 1000

def cover(R, rk, segs):
    """(szakasz, fedő szakasz) párok: a fedő rangja nagyobb, másik lánc, azonos (talaj)szint"""
    g = np.nonzero(R.ground)[0]; Q = R.quad(g); T = STRtree(Q); ln = R.lines[np.searchsorted(R.seg, segs)]; a, b = T.query(ln, predicate='intersects'); a, b = segs[a], g[b]
    ok = (R.chain_of[a] != R.chain_of[b]) & (rk[b] > rk[a]) & np.isin(R.A['c'][R.SA[b]], list(RIB)); return a[ok], b[ok]

def rings(R):
    """körforgalmak: [(közép x, z, sugár, gyűrű-csúcsok, ágak=[[csúcsok kifelé],..])]"""
    sg = R.seg; rb = np.zeros(R.N, bool); rb[sg] = (R.A['rb'][R.SA[sg]] > 0) & np.isin(R.A['c'][R.SA[sg]], (2, 3, 4, 5, 6)); par = {}
    def find(a):
        while par.setdefault(a, a) != a: a = par[a]
        return a
    node = {}
    for nid, L in R.jn.items():
        for c, k in L: node[int(R.CH[c][0] + k)] = nid
    key = lambda i: ('n', node[int(i)]) if int(i) in node else ('v', int(i))
    for k in np.nonzero(rb)[0]: par[find(key(k))] = find(key(k + 1))
    G = collections.defaultdict(set)
    for k in np.nonzero(rb)[0]: G[find(key(k))] |= {int(k), int(k) + 1}
    out = []
    for V in G.values():
        V = np.array(sorted(V)); x, z = (R.X[V].min() + R.X[V].max()) / 2, (R.Z[V].min() + R.Z[V].max()) / 2; d = np.hypot(R.X[V] - x, R.Z[V] - z); r = d.mean()
        if len(V) < 6 or r < 5 or r > 45 or d.std() > .22 * r: continue
        arms = []; seen = set()
        for i in V:
            for c, k in R.jn.get(node.get(int(i), -1), ()):
                b, n = R.CH[c]
                if R.cc[c] not in DRIVE: continue
                for st in (1, -1):
                    j = b + k; s = j if st > 0 else j - 1
                    if not b <= s < b + n - 1 or rb[s] or (c, k, st) in seen: continue
                    seen.add((c, k, st)); A = [j]
                    while b <= j + st < b + n and abs(R.S[j] - R.S[A[0]]) < 75 and not rb[j if st > 0 else j - 1]: j += st; A.append(j)
                    arms.append(A)
        out.append((x, z, r, V, arms, node))
    return out

def densify(R):
    """a körforgalom ágain sűrűbb csúcsok, hogy a pálya ne két távoli pont közt feszüljön"""
    ad = collections.defaultdict(list)
    for x, z, r, V, arms, node in rings(R):
        for A in arms:
            c = R.chain_of[A[0]]; s0 = R.S[A[0]]; sg = 1 if R.S[A[-1]] > s0 else -1; ad[c] += [s0 + sg * d for d in np.arange(2.5, min(45, abs(R.S[A[-1]] - s0)), 2.5)]
    return ad

def ring_heights(R, RG, H):
    """a körpálya egyetlen (enyhén dőlő) sík; a kettéváló ágak azonos magasságban futnak egymás mellett -> {csúcs: magasság}"""
    out = {}; sm = lambda t: (lambda u: u * u * (3 - 2 * u))(np.clip(t, 0, 1))
    for x, z, r, V, arms, node in RG:
        M = np.stack([R.X[V] - x, R.Z[V] - z, np.ones(len(V))], 1); p, *_ = np.linalg.lstsq(M, H[V], rcond=None); g = math.hypot(p[0], p[1]); p[:2] *= min(1, .04 / max(g, 1e-9)); pl = lambda i: (R.X[i] - x) * p[0] + (R.Z[i] - z) * p[1] + p[2]
        for i in V: out[int(i)] = float(pl(i))
        at = [{node[j]: q for q, j in enumerate(A) if j in node and q} for A in arms]; done = set()
        for a in range(len(arms)):
            for b in range(a + 1, len(arms)):
                if a in done or b in done: continue
                com = [(at[a][n], at[b][n]) for n in at[a] if n in at[b]]
                if not com: continue
                qa, qb = min(com); A, B = np.array(arms[a][:qa + 1]), np.array(arms[b][:qb + 1]); D = lambda i: np.hypot(R.X[i] - x, R.Z[i] - z); dn = D(A[-1])
                if dn < r + 6: continue
                done |= {a, b}; f = []
                for I in (A, B): d = np.maximum.accumulate(D(I)); f.append((d, H[I]))
                for I in (A, B): d = D(I); h = (np.interp(d, *f[0]) + np.interp(d, *f[1])) / 2; t = sm((d - r - 2) / (dn - r - 2)); out.update({int(i): float(v) for i, v in zip(I, pl(I) * (1 - t) + h * t)})
        for a, A in enumerate(arms):
            if a in done: continue
            A = np.array(A); d = np.hypot(R.X[A] - x, R.Z[A] - z); m = d < r + 18; m &= np.cumprod(m).astype(bool); I = A[m]; t = sm((d[m] - r - 2) / 14); out.update({int(i): float(v) for i, v in zip(I, pl(I) * (1 - t) + H[I] * t)})
    return out

def main():
    t0 = time.time(); R = load(pickle.load(open(os.path.join(CACHE, 'roads.pkl'), 'rb'))); print('csúcsok', R.N)
    hw = np.maximum(R.wl, R.wr)
    def direc(c, k, st):
        b, n = R.CH[c]; i = b + k; j = i
        while 0 <= j + st - b < n and abs(R.S[j] - R.S[i]) < 3: j += st
        dx, dz = R.X[j] - R.X[i], R.Z[j] - R.Z[i]; l = math.hypot(dx, dz) or 1; return dx / l, dz / l
    # 0. elkeskenyítés: az út vége a folytatásához igazodik (nincs szögletes lépcső)
    split = []                       # kétirányú út, amely két egyirányú ágra válik (körforgalom, osztósziget előtt)
    wl0, wr0 = R.wl.copy(), R.wr.copy(); tp = 0; tadd = collections.defaultdict(list); tl = []
    for nid, L in R.jn.items():
        D = [(c, k) for c, k in L if R.cc[c] in DRIVE]
        if len(D) < 2 or any(0 < k < R.CH[c][1] - 1 for c, k in D): continue
        ow = [(c, k) for c, k in D if R.A['ow'][R.SA[R.CH[c][0] + min(k, R.CH[c][1] - 2)]]]; me = [q for q in D if q not in ow]
        if len(ow) == 2 and len(me) == 1 and all(R.cc[c] not in (0, 1, 13) for c, k in D):
            split.append((nid, me[0][0], ow)); D = []
            for c, k in ow: lc = R.length(c); tadd[c] += [d if k == 0 else lc - d for d in np.arange(2.5, min(40, lc * .95), 2.5)]
        for c, k in D:
            i = R.CH[c][0] + k; o = max(max(wl0[R.CH[q][0] + kq], wr0[R.CH[q][0] + kq]) for q, kq in D if (q, kq) != (c, k)); me = max(wl0[i], wr0[i])
            if o < me - .15: T = min(4 + 6 * (me - o), 24, R.length(c) * .45); tl.append((c, k == 0, T, o)); tadd[c] += [T * f if k == 0 else R.length(c) - T * f for f in (.35, .7, 1)]
    R = load(insert(R, tadd)); wl0, wr0 = R.wl.copy(), R.wr.copy()
    for c, first, T, o in tl:
        b, n = R.CH[c]; S = R.S[b:b + n]; d = S if first else S[-1] - S; f = np.clip(d / T, 0, 1); f = f * f * (3 - 2 * f)
        for q, w0 in ((R.wl, wl0), (R.wr, wr0)): q[b:b + n] = np.minimum(q[b:b + n], np.minimum(w0[b:b + n], o) * (1 - f) + w0[b:b + n] * f)
    for nid, mc, ow in split:        # a két ág külső széle a közös út szélét folytatja, nem szűkül össze egy sávra
        km = next(k for c, k in R.jn[nid] if c == mc); im = R.CH[mc][0] + km; W = max(wl0[im], wr0[im]); ex, ez = direc(mc, km, 1 if km == 0 else -1); rx, rz = ez, -ex; nx, nz = R.X[im], R.Z[im]; info = []
        for c, _ in ow:
            k = next(k for q, k in R.jn[nid] if q == c); b, n = R.CH[c]; S = R.S[b:b + n]; d = S if k == 0 else S[-1] - S; lat = (R.X[b:b + n] - nx) * rx + (R.Z[b:b + n] - nz) * rz; m = (d > 4) & (d < 26); info.append((c, k, d, lat, lat[m].mean() if m.any() else lat[-1 if k == 0 else 0]))
        if abs(info[0][4] - info[1][4]) < .3: continue
        for q, (c, k, d, lat, me) in enumerate(info):
            sd = 1 if me > info[1 - q][4] else -1; b, n = R.CH[c]; i = np.arange(b, b + n); dx, dz = direc(c, k, 1 if k == 0 else -1); dx, dz = (dx, dz) if k == 0 else (-dx, -dz)
            arr, w0 = (R.wr, wr0) if (-dz * rx + dx * rz) * sd > 0 else (R.wl, wl0); f = np.clip((40 - d) / 12, 0, 1); need = np.minimum(W - np.maximum(sd * lat, 0), W); arr[i] = np.where(d < 40, np.maximum(w0[i], w0[i] + (need - w0[i]) * f), arr[i])
    R.raw['wl'] = R.wl; R.raw['wr'] = R.wr; R = load(R.raw); hw = np.maximum(R.wl, R.wr); print('elkeskenyített végek', len(tl), 'kettéváló út', len(split))
    R = load(insert(R, densify(R))); hw = np.maximum(R.wl, R.wr)
    # 1. átmenő útba torkolló láncvégek: a végdarab hátrébb sorol
    adds = collections.defaultdict(list); ends = []
    for nid, L in R.jn.items():
        thr = [(c, k) for c, k in L if 0 < k < R.CH[c][1] - 1 and R.cc[c] in DRIVE]
        if not thr: continue
        for c, k in L:
            n = R.CH[c][1]
            if R.cc[c] not in DRIVE or 0 < k < n - 1: continue
            best = 0
            for o, ko in thr:
                if o == c or PR[R.cc[o]] < PR[R.cc[c]] - 2.6: continue
                d = direc(c, k, 1 if k == 0 else -1); e = direc(o, ko, 1); best = max(best, hw[R.CH[o][0] + ko] / max(.35, abs(d[0] * e[1] - d[1] * e[0])) + .25)
            if best: s = min(best, R.length(c) * .45); ends.append((c, k == 0, s)); adds[c].append(s if k == 0 else R.length(c) - s)
    R = load(insert(R, adds)); R.yi[:] = 0
    for c, first, s in ends:
        b, n = R.CH[c]; S = R.S[b:b + n]; m = S[:-1] + .02 < s if first else S[1:] - .02 > S[-1] - s; R.yi[b:b + n - 1][m] = 1
    R.raw['yi'] = R.yi; print('torkolat', len(ends), 'csúcsok', R.N, f'{time.time()-t0:.1f}s')
    # 2. torkolati pontok: ahol a tengely kilép a magasabb rangú szalagból
    rk = rank(R); g = np.nonzero(R.ground)[0]; a, b = cover(R, rk, g)
    ua, idx = np.unique(a, return_inverse=True); D = cutpairs(R.lines[np.searchsorted(R.seg, ua)], idx, shapely.buffer(R.quad(b), .01, quad_segs=1)); adds = collections.defaultdict(list)
    for k, d in zip(ua, D):
        c = R.chain_of[k]; L = R.L[k]; S0 = R.S[k]; drv = R.cc[c] in DRIVE
        for p in shapely.get_parts(d):
            if p.is_empty: continue
            q = shapely.get_coordinates(p); t = np.hypot(q[:, 0] - R.X[k], q[:, 1] - R.Z[k]); u, v = t.min(), t.max()
            for e, sg in ((u, 1), (v, -1)):
                if .02 < e < L - .02: adds[c] += [S0 + e] + [S0 + e + sg * w for w in ((1.5, 4, 8) if drv else (1.2, 3))]
    R = load(insert(R, adds)); print('torkolati csúcsokkal', R.N, f'{time.time()-t0:.1f}s')
    # 3. magasság: a fedett tengelypontok a fedő út szintjén, a környezet simán követi
    rk = rank(R); g = np.nonzero(R.ground)[0]; vert = np.unique(np.concatenate([g, g + 1])); Q = R.quad(g); T = STRtree(Q); a, b = T.query(shapely.points(R.X[vert], R.Z[vert]), predicate='intersects'); a, b = vert[a], g[b]
    lk = np.where(R.ground, rk, -1e9); own = np.maximum(lk, np.concatenate([[-1e9], lk[:-1]])); same = np.concatenate([[False], R.chain_of[1:] == R.chain_of[:-1]]); own = np.where(same, own, lk)
    ok = (R.chain_of[a] != R.chain_of[b]) & (rk[b] > own[a]); a, b = a[ok], b[ok]; o = np.lexsort((-rk[b], a)); a, b = a[o], b[o]; first = np.concatenate([[True], a[1:] != a[:-1]]); a, b = a[first], b[first]
    dx, dz = R.X[b + 1] - R.X[b], R.Z[b + 1] - R.Z[b]; t = np.clip(((R.X[a] - R.X[b]) * dx + (R.Z[a] - R.Z[b]) * dz) / (dx * dx + dz * dz + 1e-9), 0, 1)
    # azonos csomóponthoz tartozó csúcsok együtt mozognak
    grp = np.arange(R.N)
    for L in R.jn.values():
        i = [R.CH[c][0] + k for c, k in L]; grp[i] = i[0]
    _, grp = np.unique(grp, return_inverse=True); ng = grp.max() + 1; H = R.H.copy(); h0 = H.copy()
    lim = np.zeros(R.N, bool); lim[a] = True; seg = R.seg; w = 1 / np.maximum(R.L[seg], .3); ea, eb = grp[seg], grp[seg + 1]; den = np.bincount(ea, w, ng) + np.bincount(eb, w, ng); ls = np.bincount(ea, R.L[seg] / 2, ng) + np.bincount(eb, R.L[seg] / 2, ng)
    LB = np.where(np.isin(R.A['c'][R.SA], [0, 1, 2, 13]), 14., 7.); lb = np.zeros(ng); np.maximum.at(lb, grp, LB); beta = ls / lb ** 2; prv = np.zeros(ng); np.maximum.at(prv, grp, own)
    RG = rings(R); R.raw['rings'] = [q[:3] for q in RG]; print('körforgalom', len(RG))
    def spread(d0, fix):
        d = np.where(fix, d0, 0.)
        for _ in range(260):
            dn = (np.bincount(ea, w * d[eb], ng) + np.bincount(eb, w * d[ea], ng)) / (den + beta); d = np.where(fix, d0, .1 * d + .9 * dn)
        return d
    for rnd in range(4):
        rt = ring_heights(R, RG, H) if rnd == 0 else rt; rg = np.zeros(ng, bool); rd = np.zeros(ng)
        for i, v in rt.items(): rg[grp[i]] = True; rd[grp[i]] = v - H[i]
        H = H + spread(rd, rg)[grp]
        tgt = H[b] * (1 - t) + H[b + 1] * t; e = tgt - H[a]; print(f'  kör {rnd}: fedett csúcs {len(a)}, eltérés átlag {np.abs(e).mean()*100:.1f} cm, 99% {np.percentile(np.abs(e),99)*100:.0f} cm, max {np.abs(e).max()*100:.0f} cm')
        sel = np.abs(e) < 4; d = np.zeros(ng); fix = np.zeros(ng, bool); gi = grp[a[sel]]; cnt = np.bincount(gi, minlength=ng); d0 = np.bincount(gi, e[sel], ng) / np.maximum(cnt, 1); fix = (cnt > 0) | rg; d0[rg] = 0; H = H + spread(d0, fix)[grp]
    R.raw['H'] = H; R.raw['rank'] = rk; print('módosítás: medián', f'{np.median(np.abs(H-h0))*100:.2f} cm, 99% {np.percentile(np.abs(H-h0),99)*100:.0f} cm')
    gr = np.abs(H[seg + 1] - H[seg]) / np.maximum(R.L[seg], .3)
    for cn in ('trunk', 'ramp', 'secondary', 'tertiary', 'residential', 'service', 'track'): m = (R.A['c'][R.SA[seg]] == CI[cn]) & R.ground[seg]; print(f'  lejtés {cn}: 99% {np.percentile(gr[m],99)*100:.1f}%  99,9% {np.percentile(gr[m],99.9)*100:.1f}%  max {gr[m].max()*100:.0f}%')
    pickle.dump(R.raw, open(os.path.join(CACHE, 'net.pkl'), 'wb'), protocol=4); print('kész', R.N, f'{time.time()-t0:.1f}s')

if __name__ == '__main__': main()
