"""Úthálózat: láncok, íves vonalvezetés, magassági megoldó, felüljárók, csomópont-lekerekítés."""
import collections, heapq, json, math, os, pickle, sys, time
import numpy as np, shapely
from shapely import STRtree
from shapely.geometry import LineString, Polygon, box
from common import *

CLS = ['motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'living_street', 'service',
       'track', 'path', 'footway', 'cycleway', 'ramp', 'link', 'rail', 'light_rail', 'stream']
CI = {c: i for i, c in enumerate(CLS)}
HW = {'motorway': 'motorway', 'trunk': 'trunk', 'primary': 'primary', 'secondary': 'secondary', 'tertiary': 'tertiary',
      'unclassified': 'unclassified', 'residential': 'residential', 'living_street': 'living_street', 'service': 'service', 'busway': 'service',
      'track': 'track', 'path': 'path', 'bridleway': 'path', 'footway': 'footway', 'pedestrian': 'footway', 'steps': 'footway', 'cycleway': 'cycleway',
      'motorway_link': 'ramp', 'trunk_link': 'ramp', 'primary_link': 'link', 'secondary_link': 'link', 'tertiary_link': 'link', 'road': 'unclassified'}
# simítási hossz (m), max lejtő
LAM = dict(motorway=130, trunk=130, primary=70, secondary=60, tertiary=45, unclassified=40, residential=32, living_street=28, service=18,
           track=16, path=8, footway=10, cycleway=20, ramp=70, link=45, rail=220, light_rail=160, stream=25)
for k_ in ('secondary', 'tertiary', 'unclassified', 'residential', 'living_street', 'service', 'track', 'cycleway', 'link'): LAM[k_] *= float(os.environ.get('MOTO_LAM', 0.35))   # rövid simítás: a meredek utcák megmaradnak
GMAX = dict(motorway=.032, trunk=.032, primary=.05, secondary=.055, ramp=.055, link=.06, rail=.018, light_rail=.025)
RAD = dict(motorway=900, trunk=900, primary=160, secondary=110, tertiary=60, unclassified=35, residential=16, living_street=12, service=8,
           track=10, path=4, footway=3, cycleway=8, ramp=70, link=25, rail=500, light_rail=250, stream=6)
# csomópontok, ahol a rövid simítás lépcsőt hagyna (tools/test/roadcheck.ts találatai)
SIMA = [(-1932, -7287), (-1961, -7320), (-7346, 13), (-6434, 1206), (-6461, 1264), (-1572, -3872), (-6915, -5562), (1290, 1147), (-7055, -5587), (2174, -1247), (668, 292), (823, 212)]
DEFSPEED = dict(motorway=130, trunk=110, primary=90, secondary=90, tertiary=70, unclassified=50, residential=50, living_street=20, service=20,
                track=30, path=10, footway=5, cycleway=20, ramp=60, link=50, rail=80, light_rail=60, stream=0)
DRIVE = {CI[c] for c in ('motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'living_street', 'service', 'track', 'ramp', 'link')}

def num(s, d=None):
    try: return float(str(s).split(';')[0].replace(',', '.').split()[0])
    except Exception: return d

def way_attr(t):
    """egy OSM út -> (osztály, attribútumok) vagy None"""
    hw = t.get('highway'); rw = t.get('railway'); ww = t.get('waterway')
    if hw in HW:
        if t.get('area') == 'yes': return None
        c = HW[hw]
    elif rw == 'rail': c = 'rail'
    elif rw == 'light_rail': c = 'light_rail'
    elif ww in ('stream', 'ditch', 'drain', 'river', 'canal'): c = 'stream'
    else: return None
    if t.get('indoor') == 'yes' or hw == 'corridor': return None
    br = t.get('bridge') not in (None, 'no'); tu = t.get('tunnel') not in (None, 'no')
    if t.get('covered') == 'yes' and not tu: pass
    ly = num(t.get('layer'), 1 if br else (-1 if tu else 0))
    ow = t.get('oneway') in ('yes', '1', 'true') or c == 'motorway' or t.get('junction') in ('roundabout', 'circular')
    rev = t.get('oneway') == '-1'
    if rev: ow = True
    lanes = int(num(t.get('lanes'), 0) or 0)
    if not lanes: lanes = {'motorway': 2, 'trunk': 2, 'primary': 2, 'secondary': 2, 'tertiary': 2, 'unclassified': 2, 'residential': 2, 'link': 1, 'ramp': 1}.get(c, 1)
    if ow and c in ('primary', 'secondary', 'tertiary', 'unclassified', 'residential') and 'lanes' not in t: lanes = 1
    sh = t.get('shoulder') != 'no'
    if c in ('motorway', 'trunk'):
        wl, wr = lanes * 1.875 + 1.0, lanes * 1.875 + (3.2 if sh else 1.0)
    elif c == 'ramp': wl, wr = lanes * 1.9 + 0.7, lanes * 1.9 + 1.4
    elif c == 'primary': wl = wr = lanes * 1.75 + 0.5
    elif c == 'secondary': wl = wr = lanes * 1.62 + 0.3
    elif c == 'tertiary': wl = wr = lanes * 1.55 + 0.15
    elif c == 'link': wl = wr = lanes * 1.75 + 0.6
    else:
        w = {'unclassified': 5.6, 'residential': 5.2, 'living_street': 4.8, 'service': 3.6, 'track': 2.8, 'path': 1.1, 'footway': 1.7,
             'cycleway': 2.4, 'rail': 3.2, 'light_rail': 3.2, 'stream': 2.6}[c]
        if ow and c in ('residential', 'unclassified'): w = 4.2
        if c == 'service' and t.get('service') in ('driveway', 'parking_aisle', 'alley'): w = 3.4 if t['service'] != 'parking_aisle' else 5.5
        ww_ = num(t.get('width'))
        if ww_ and 0.8 <= ww_ <= 14 and c != 'stream': w = ww_
        if lanes > 2 and c != 'service': w = max(w, lanes * 3.1)
        wl = wr = w / 2
    if t.get('junction') in ('roundabout', 'circular') and lanes == 1 and c in ('primary', 'secondary', 'tertiary', 'unclassified'): wl, wr = 2.6, 3.0      # a körpálya szélesebb egy sávnál (balra van a középsziget)
    sf = t.get('surface', '')
    if c in ('rail', 'light_rail'): s = 4
    elif c == 'stream': s = 5
    elif sf.startswith('concrete'): s = 1
    elif sf in ('paving_stones', 'sett', 'cobblestone', 'unhewn_cobblestone', 'bricks', 'grass_paver'): s = 2
    elif sf in ('gravel', 'fine_gravel', 'pebblestone', 'compacted'): s = 3
    elif sf in ('unpaved', 'dirt', 'ground', 'earth', 'sand', 'grass', 'mud', 'woodchips'): s = 6
    elif sf in ('asphalt', 'paved', 'chipseal'): s = 0
    else: s = 6 if c in ('track', 'path') else 0
    sp = num(t.get('maxspeed'), None) or DEFSPEED[c]
    sw = t.get('sidewalk') or t.get('sidewalk:both') or ''
    a = dict(c=CI[c], lanes=lanes, ow=int(ow), sp=int(sp), s=s, br=int(br), tu=int(tu), ly=int(ly), lit=int(t.get('lit') == 'yes'),
             name=t.get('name', '') if c != 'stream' else '', ref=t.get('ref', ''), sw=sw, rb=int(t.get('junction') in ('roundabout', 'circular')),
             lm=int(t.get('lane_markings', 'yes') != 'no'), wl=round(wl, 2), wr=round(wr, 2), steps=int(hw == 'steps'),
             dest=t.get('destination', ''), dref=t.get('destination:ref', ''), sv=t.get('service', ''), acc=t.get('access', ''))
    return c, a, rev

def round_corners(P, fixed, R):
    """Interior törések ívesítése másodfokú Bézierrel. P: Nx2, fixed: csomópontok jelölése. -> [(x,z,orig_idx|-1)]"""
    n = len(P); out = [(P[0][0], P[0][1], 0)]
    for i in range(1, n - 1):
        a = P[i - 1]; b = P[i]; c = P[i + 1]
        d1 = b - a; d2 = c - b; l1 = math.hypot(*d1); l2 = math.hypot(*d2)
        if l1 < 1e-3 or l2 < 1e-3: out.append((b[0], b[1], i)); continue
        d1 = d1 / l1; d2 = d2 / l2
        ang = abs(math.atan2(d1[0] * d2[1] - d1[1] * d2[0], d1 @ d2))
        if ang < 0.012: out.append((b[0], b[1], i)); continue
        t = min(0.48 * l1, 0.48 * l2, R * math.tan(min(ang, 2.6) / 2))
        if fixed[i]: t = min(t, 0.55 / max(0.05, math.tan(ang / 4)), 14 if ang < .5 else 4)
        p0 = b - d1 * t; p2 = b + d2 * t
        k = max(2, min(14, int(ang / 0.11) + 1, int(2 * t / 0.7) + 2))
        if k % 2: k += 1
        for j in range(k + 1):
            u = j / k; q = (1 - u) ** 2 * p0 + 2 * u * (1 - u) * b + u * u * p2
            out.append((q[0], q[1], i if j == k // 2 else -1))
    out.append((P[-1][0], P[-1][1], n - 1))
    return out

def build():
    t0 = time.time()
    nodes, ntags, ways, rels = load_osm(); dem = Dem()
    W = {}
    for wid, (nd, t) in ways.items():
        r = way_attr(t)
        if not r: continue
        c, a, rev = r
        nd = [n for n in nd if n in nodes]
        if rev: nd = nd[::-1]
        nd = [n for i, n in enumerate(nd) if i == 0 or n != nd[i - 1]]
        if len(nd) < 2: continue
        # nagyrészt a világon kívül?
        if not any(X0 - 300 < nodes[n][0] < X1 + 300 and Z0 - 300 < nodes[n][1] < Z1 + 300 for n in nd): continue
        W[wid] = (nd, a)
    print('utak', len(W), f'{time.time()-t0:.1f}s')
    # csomópontok: hányszor érintik
    use = collections.Counter()
    for nd, a in W.values():
        for i, n in enumerate(nd): use[n] += 1 if i in (0, len(nd) - 1) else 2
    # ---- láncok összefűzése a legegyenesebb folytatás szerint
    ends = collections.defaultdict(list)
    for wid, (nd, a) in W.items():
        if nd[0] == nd[-1]: continue
        ends[nd[0]].append((wid, 0)); ends[nd[-1]].append((wid, 1))
    def dirout(wid, e):
        nd = W[wid][0]; p = nodes[nd[0 if e == 0 else -1]]; q = nodes[nd[1 if e == 0 else -2]]
        d = (q[0] - p[0], q[1] - p[1]); l = math.hypot(*d) or 1; return d[0] / l, d[1] / l
    mate = {}
    for n, L in ends.items():
        if len(L) < 2: continue
        cand = []
        for i in range(len(L)):
            for j in range(i + 1, len(L)):
                A, B = W[L[i][0]][1], W[L[j][0]][1]
                if L[i][0] == L[j][0] or A['c'] != B['c'] or A['ow'] != B['ow']: continue
                if A['ow'] and L[i][1] == L[j][1]: continue
                da, db = dirout(*L[i]), dirout(*L[j]); dot = da[0] * db[0] + da[1] * db[1]
                if dot > -0.62: continue
                cand.append((dot - (0.3 if A['name'] == B['name'] and A['ref'] == B['ref'] else 0) - (0.2 if A['wl'] == B['wl'] else 0), L[i], L[j]))
        done = set()
        for s, a, b in sorted(cand):
            if a in done or b in done: continue
            done.add(a); done.add(b); mate[a] = b; mate[b] = a
    chains, seen = [], set()
    for wid in W:
        if wid in seen: continue
        # visszalépés a lánc elejére
        cur, e = wid, 0; vis = {wid}
        while (cur, e) in mate:
            m, me = mate[cur, e]
            if m in vis: break
            vis.add(m); cur, e = m, 1 - me
        seq = []; vis = set()
        while True:
            vis.add(cur); seq.append((cur, e))  # e = melyik végén lépünk be
            k = (cur, 1 - e)
            if k not in mate: break
            m, me = mate[k]
            if m in vis: break
            cur, e = m, me
        seen |= vis
        nd, at = [], []
        for w_, e_ in seq:
            L = W[w_][0] if e_ == 0 else W[w_][0][::-1]
            a = W[w_][1]
            if e_ == 1 and not a['ow']: a = dict(a)
            if nd: L = L[1:]
            nd += L; at += [a] * (len(L) if nd[:1] and at else len(L) - 1)
        chains.append((nd, at[:len(nd) - 1]))
    print('láncok', len(chains), f'{time.time()-t0:.1f}s')
    # ---- geometria: ívesítés + mintavétel
    atab, aidx = [], {}
    VX, VZ, VV, SEG_A, CH, WL, WR = [], [], [], [], [], [], []
    nodevar = {}; nv = 0; jn = collections.defaultdict(list)
    for nd, at in chains:
        c = CLS[at[0]['c']]; P = np.array([nodes[n] for n in nd], np.float64)
        fixed = [use[n] > 2 for n in nd]
        R = RAD[c]
        if any(a['rb'] for a in at): R = 40
        Q = round_corners(P, fixed, R)
        # szakaszonként melyik eredeti él attribútuma
        maxd = {'trunk': 14, 'motorway': 14, 'rail': 16, 'primary': 12, 'secondary': 12}.get(c, 10)
        xs, zs, vs, sa, last = [], [], [], [], 0
        for k, (x, z, oi) in enumerate(Q):
            if xs:
                dx, dz = x - xs[-1], z - zs[-1]; l = math.hypot(dx, dz)
                if l < 0.25 and oi < 0: continue
                m = max(1, int(math.ceil(l / maxd)))
                ei = min(last, len(at) - 1); a = at[ei]
                key = json.dumps(a, sort_keys=True)
                if key not in aidx: aidx[key] = len(atab); atab.append(a)
                x_, z_ = xs[-1], zs[-1]
                for j in range(1, m + 1):
                    xs.append(x_ + dx * j / m); zs.append(z_ + dz * j / m); sa.append(aidx[key])
                    vs.append(nv); nv += 1
            else:
                xs.append(x); zs.append(z); vs.append(nv); nv += 1
            if oi >= 0:
                last = oi
                n = nd[oi]
                if use[n] > 2 or oi in (0, len(nd) - 1):
                    if n in nodevar: vs[-1] = nodevar[n]
                    else: nodevar[n] = vs[-1]
                    jn[n].append((len(CH), len(xs) - 1))
        base = len(VX); CH.append((base, len(xs)))
        VX += xs; VZ += zs; VV += vs; SEG_A += sa + [sa[-1] if sa else 0]
    X = np.array(VX); Z = np.array(VZ); V = np.array(VV); SA = np.array(SEG_A); CH = np.array(CH, np.int64)
    uv, V = np.unique(V, return_inverse=True); nv = len(uv)
    N = len(X); print('csúcsok', N, 'változók', nv, 'attr', len(atab), f'{time.time()-t0:.1f}s')
    A = {k: np.array([a[k] for a in atab]) for k in ('c', 'ow', 'br', 'tu', 'ly', 'wl', 'wr', 'lanes', 's', 'lit', 'sp')}
    chain_of = np.zeros(N, np.int64); lastv = np.zeros(N, bool)
    for i, (b, n) in enumerate(CH): chain_of[b:b + n] = i; lastv[b + n - 1] = True
    segi = np.nonzero(~lastv)[0]          # szakaszok kezdő csúcsai
    # szélesség csúcsonként, simítva
    wl = A['wl'][SA].astype(np.float64); wr = A['wr'][SA].astype(np.float64)
    for arr in (wl, wr):
        for _ in range(6):
            m = arr.copy(); m[1:-1] = (arr[:-2] + 2 * arr[1:-1] + arr[2:]) / 4
            ok = np.ones(N, bool); ok[CH[:, 0]] = False; ok[CH[:, 0] + CH[:, 1] - 1] = False
            arr[ok] = m[ok]
    # ---- magasság
    vx = np.zeros(nv); vz = np.zeros(nv); vx[V] = X; vz[V] = Z
    hd = dem.at(vx, vz)
    lam = np.array([LAM[c] for c in CLS], float)[A['c'][SA]]; vl = np.zeros(nv); np.maximum.at(vl, V, lam)
    for sx, sz in SIMA: d_ = np.hypot(vx - sx, vz - sz); vl = np.maximum(vl, 60 * np.clip((110 - d_) / 60, 0, 1))   # szorosan egymás mellett futó utak: hosszabb simítás, hogy ne legyen köztük lépcső
    ea = V[segi]; eb = V[segi + 1]; L = np.maximum(np.hypot(X[segi + 1] - X[segi], Z[segi + 1] - Z[segi]), 0.3)
    prw = np.array([6, 6, 3, 3, 2, 1.5, 1, 1, .5, .3, .1, .1, .2, 2, 1.5, 8, 6, .15])[A['c'][SA[segi]]]
    w = prw / L
    wsum = np.bincount(ea, w, nv) + np.bincount(eb, w, nv)
    lsum = np.bincount(ea, prw * L / 2, nv) + np.bincount(eb, prw * L / 2, nv)
    beta = lsum / vl ** 2
    def solve(target, h, it):
        den = beta + wsum; bt = beta * target
        for _ in range(it):
            h = 0.12 * h + 0.88 * (bt + np.bincount(ea, w * h[eb], nv) + np.bincount(eb, w * h[ea], nv)) / den
        return h
    h = solve(hd, hd.copy(), 900)
    print('alap magasság kész', f'{time.time()-t0:.1f}s')
    # ---- szintbeli keresztezések
    lines = shapely.linestrings(np.stack([np.stack([X[segi], Z[segi]], 1), np.stack([X[segi + 1], Z[segi + 1]], 1)], 1))
    lay = A['ly'][SA[segi]]
    sp_ = np.nonzero(lay != 0)[0]
    tree = STRtree(lines); q = tree.query(lines[sp_], predicate='intersects')
    pairs = []
    for qi, ti in zip(*q):
        i, j = sp_[qi], ti
        if lay[i] <= lay[j] : continue            # i van felül
        if chain_of[segi[i]] == chain_of[segi[j]] and abs(segi[i] - segi[j]) < 3: continue
        if {ea[i], eb[i]} & {ea[j], eb[j]}: continue
        pairs.append((i, j))
    for i in np.nonzero(lay < 0)[0]:              # alagút a normál szint alatt
        for j in tree.query(lines[i], predicate='intersects'):
            if lay[j] > lay[i] and not ({ea[i], eb[i]} & {ea[j], eb[j]}): pairs.append((j, i))
    pairs = sorted(set(pairs)); print('szintkülönb. keresztezés', len(pairs))
    pi = np.array([p[0] for p in pairs]); pj = np.array([p[1] for p in pairs])
    ip = shapely.intersection(lines[pi], lines[pj]); ip = shapely.centroid(ip); ipx, ipz = shapely.get_x(ip), shapely.get_y(ip)
    ti = np.clip(np.hypot(ipx - X[segi[pi]], ipz - Z[segi[pi]]) / L[pi], 0, 1); tj = np.clip(np.hypot(ipx - X[segi[pj]], ipz - Z[segi[pj]]) / L[pj], 0, 1)
    ci, cj = A['c'][SA[segi[pi]]], A['c'][SA[segi[pj]]]
    need = np.full(len(pairs), 6.0); share = np.full(len(pairs), 0.62)
    RL = (CI['rail'], CI['light_rail']); SM = (CI['path'], CI['footway'], CI['cycleway'], CI['track'])
    for k in range(len(pairs)):
        if cj[k] in RL: need[k] = 7.2; share[k] = 1.0
        elif cj[k] == CI['stream']: need[k] = 2.6; share[k] = 0.25
        elif cj[k] in SM and lay[pj[k]] < 0: need[k] = 3.4; share[k] = 0.1
        elif ci[k] in SM: need[k] = 5.6; share[k] = 1.0
        elif cj[k] in SM: need[k] = 4.6; share[k] = .5
        if ci[k] in RL: share[k] = 0.0
    ap = (ipx > -6700) & (ipx < -5650) & (ipz > 5850) & (ipz < 6800); share[ap] = 1.0      # repülőtéri terminál: sűrűn egymás fölött futó utak, egyetlen emelés elég
    adj = [[] for _ in range(nv)]
    for a, b, l in zip(ea, eb, L): adj[a].append((b, l)); adj[b].append((a, l))
    vg = np.full(nv, 0.075)
    for k, c in enumerate(CLS):
        if c in GMAX: vg[V[A['c'][SA] == k]] = GMAX[c]
    def bump(field, v0, v1, D, sign):
        g = max(0.012, min(vg[v0], vg[v1])); R = max(45.0, abs(D) * 1.62 / g)
        dist = {v0: 0.0, v1: 0.0}; pq = [(0.0, v0), (0.0, v1)]
        while pq:
            d, u = heapq.heappop(pq)
            if d > dist[u]: continue
            f = D * math.cos(math.pi * d / (2 * R)) ** 2 * sign
            if abs(f) > abs(field[u]) or f * field[u] < 0 and abs(f) > .5: field[u] = f
            for b, l in adj[u]:
                nd_ = d + l
                if nd_ < R and nd_ < dist.get(b, 1e9): dist[b] = nd_; heapq.heappush(pq, (nd_, b))
    lift = np.zeros(nv)
    for rnd in range(9):
        hu = h[ea[pi]] * (1 - ti) + h[eb[pi]] * ti; hl = h[ea[pj]] * (1 - tj) + h[eb[pj]] * tj
        df = np.where(ap & (rnd > 0), 0, need - (hu - hl)); bad = np.nonzero(df > 0.06)[0]
        print(f'  kör {rnd}: hiányzó magasság {len(bad)} helyen, max {df.max():.2f} m')
        if not len(bad): break
        f1 = np.zeros(nv); f2 = np.zeros(nv)
        for k in bad:
            D = df[k] * 1.12 + .05
            if share[k] > 0: bump(f1, ea[pi[k]], eb[pi[k]], D * share[k], 1)
            if share[k] < 1: bump(f2, ea[pj[k]], eb[pj[k]], D * (1 - share[k]), -1)
        lift += f1 + f2
        h = solve(hd + lift, h + f1 + f2, 350)
    print('felüljárók kész', f'{time.time()-t0:.1f}s')
    # ---- egymás melletti, fedő szalagok azonos magasságra (ráhajtók, párhuzamos utak)
    PR = np.array([10, 9.5, 9, 8, 7, 6, 5, 4.5, 4, 2, 1, 1.2, 1.1, 8.5, 7.5, 9.8, 9.7, .5])
    vpr = PR[A['c'][SA]]; bridgev = (A['ly'][SA] != 0)
    cand = np.nonzero((vpr < 9.5) & (A['c'][SA] != CI['stream']))[0]
    for rep in range(2):
        pts = shapely.points(X[cand], Z[cand]); hwv = np.maximum(wl, wr)
        qq = tree.query(pts, predicate='dwithin', distance=11.0)
        pin = {}; bestd = {}
        a_, b_ = cand[qq[0]], segi[qq[1]]
        ok = (vpr[b_] > vpr[a_]) & (A['ly'][SA[a_]] == A['ly'][SA[b_]]) & (chain_of[a_] != chain_of[b_])
        a_, b_ = a_[ok], b_[ok]
        dx, dz = X[b_ + 1] - X[b_], Z[b_ + 1] - Z[b_]; ll = dx * dx + dz * dz + 1e-9
        t = np.clip(((X[a_] - X[b_]) * dx + (Z[a_] - Z[b_]) * dz) / ll, 0, 1)
        d = np.hypot(X[b_] + t * dx - X[a_], Z[b_] + t * dz - Z[a_])
        hb = h[V[b_]] * (1 - t) + h[V[b_ + 1]] * t; ha = h[V[a_]]
        over = d - hwv[b_] - 0.4 * hwv[a_]
        k = (over < 1.0) & (np.abs(hb - ha) < 2.6)
        for i, dd, hh in zip(V[a_[k]], d[k], hb[k]):
            if dd < bestd.get(i, 1e9): bestd[i] = dd; pin[i] = hh
        pv = np.array(list(pin.keys()), int); ph = np.array(list(pin.values()))
        tgt = hd + lift; den = beta + wsum; mask = np.zeros(nv, bool); mask[pv] = True
        big = np.zeros(nv, bool); big[V[vpr >= 8.5]] = True; mask &= ~big
        ph_full = h.copy(); ph_full[pv] = ph; base_h = h.copy()
        for _ in range(140):
            h = 0.12 * h + 0.88 * (beta * tgt + np.bincount(ea, w * h[eb], nv) + np.bincount(eb, w * h[ea], nv)) / den
            h[mask] = ph_full[mask]; h[big] = base_h[big]
    print('illesztett csúcsok', int(mask.sum()), f'{time.time()-t0:.1f}s')
    # ---- lejtéskorlát: a pár centis szakaszok ugrásai és a túl meredek utcák
    glim = np.array([.05, .05, .07, .09, .12, .18, .22, .20, .22, .26, .35, .30, .20, .07, .08, .022, .03, .4])[A['c'][SA[segi]]]
    deg = np.bincount(ea, minlength=nv) + np.bincount(eb, minlength=nv)
    for _ in range(400):
        dh = h[eb] - h[ea]; ex = np.sign(dh) * np.maximum(0, np.abs(dh) - glim * L)
        if np.abs(ex).max() < 0.004: break
        h += (np.bincount(ea, ex * .5, nv) - np.bincount(eb, ex * .5, nv)) / np.maximum(deg, 1) * 1.6
    for _ in range(3):      # a korlátozás után visszaemeljük a közúti felüljárókat
        hu = h[ea[pi]] * (1 - ti) + h[eb[pi]] * ti; hl = h[ea[pj]] * (1 - tj) + h[eb[pj]] * tj
        bad = np.nonzero((need - .5 - (hu - hl) > 0) & (cj != CI['stream']) & (ci != CI['footway']) & ~ap)[0]
        if not len(bad): break
        f1 = np.zeros(nv)
        for k in bad: bump(f1, ea[pi[k]], eb[pi[k]], (need[k] - (hu[k] - hl[k])) * 1.05, 1)
        h += f1
    # patakok a hidak alatt: a meder mindig a pálya alatt legyen
    for k in range(len(pairs)):
        if cj[k] != CI['stream']: continue
        hu = h[ea[pi[k]]] * (1 - ti[k]) + h[eb[pi[k]]] * ti[k]
        st = {ea[pj[k]]: 0.0, eb[pj[k]]: 0.0}; fr = list(st)
        while fr:
            u = fr.pop()
            for b, l in adj[u]:
                if st[u] + l < 60 and b not in st: st[b] = st[u] + l; fr.append(b)
        for u, d in st.items():
            if d < 60 and lsum[u] < 9: h[u] = min(h[u], hu - 2.3 + 2.3 * (d / 60) ** 2)
    H = h[V]
    gr = np.abs(np.diff(H))[~lastv[:-1]] / L
    for cn in ('trunk', 'motorway', 'ramp', 'secondary', 'residential', 'rail'):
        g = gr[A['c'][SA[segi]] == CI[cn]]
        if len(g): print(f'  lejtés {cn}: medián {np.median(g)*100:.1f}%  99% {np.percentile(g,99)*100:.1f}%  max {g.max()*100:.1f}%')
    # ---- záró egyeztetés: a gyorsforgalmi út szélére rásimuló ráhajtó annak a síkján fut (a híd előtti szakaszon is)
    lk = np.isin(A['c'][SA], [CI['motorway_link'], CI['trunk_link']]) if 'motorway_link' in CI else np.isin(A['c'][SA], [13, 14])
    cand = np.nonzero(lk & (A['ly'][SA] >= 0) & (A['ly'][SA] <= 1))[0]; hwv = np.maximum(wl, wr); h0 = h.copy()
    qq = tree.query(shapely.points(X[cand], Z[cand]), predicate='dwithin', distance=14.0); a_, b_ = cand[qq[0]], segi[qq[1]]
    ok = (A['c'][SA[b_]] <= 1) & (A['ly'][SA[b_]] >= 0) & (A['ly'][SA[b_]] <= 1); a_, b_ = a_[ok], b_[ok]
    dx, dz = X[b_ + 1] - X[b_], Z[b_ + 1] - Z[b_]; ll = dx * dx + dz * dz + 1e-9; t = np.clip(((X[a_] - X[b_]) * dx + (Z[a_] - Z[b_]) * dz) / ll, 0, 1); d = np.hypot(X[b_] + t * dx - X[a_], Z[b_] + t * dz - Z[a_])
    hb = h[V[b_]] * (1 - t) + h[V[b_ + 1]] * t; k = (d - hwv[b_] - hwv[a_] < 0.3) & (np.abs(hb - h[V[a_]]) < 2.6); pin = {}; bd = {}
    for i, dd, hh in zip(V[a_[k]], d[k], hb[k]):
        if dd < bd.get(i, 1e9): bd[i] = dd; pin[i] = hh
    big = np.zeros(nv, bool); big[V[A['c'][SA] <= 1]] = True; pv = np.array([i for i in pin if not big[i]], int); dl = np.zeros(nv); fx = big.copy(); fx[pv] = True; dl[pv] = np.array([pin[i] for i in pv]) - h[pv]
    move = np.zeros(nv, bool); move[V[lk]] = True; fx |= ~move      # az eltérés a ráhajtó mentén, 45 m alatt simul el
    for _ in range(4000):
        q = dl.copy(); np.maximum.at(q, ea, dl[eb] - L * 0.045 * np.sign(1)); np.maximum.at(q, eb, dl[ea] - L * 0.045); lo = dl.copy(); np.minimum.at(lo, ea, dl[eb] + L * 0.045); np.minimum.at(lo, eb, dl[ea] + L * 0.045)
        nd = np.where(q > 0, q, np.where(lo < 0, lo, dl)); nd[fx] = dl[fx]
        if np.abs(nd - dl).max() < 1e-4: break
        dl = nd
    h += dl; H = h[V]; print('ráhajtó egyeztetés:', len(pv), 'csúcs, eltolás max', round(float(np.abs(dl).max()), 2), 'm; 0,3 m fölött', int((np.abs(dl) > .3).sum()))
    # ---- 3D egyszerűsítés
    keep = np.zeros(N, bool); jv = np.zeros(N, bool)
    for n, L_ in jn.items():
        if use[n] > 2:
            for (ch, k) in L_: jv[CH[ch, 0] + k] = True
    for b, n in CH:
        fix = [b] + [i for i in range(b + 1, b + n - 1) if jv[i] or SA[i] != SA[i - 1]] + [b + n - 1]
        keep[fix] = True; st = [(fix[i], fix[i + 1]) for i in range(len(fix) - 1)]
        tol = .035 if A['c'][SA[b]] not in (9, 10, 11, 17) else .09
        while st:
            i, j = st.pop()
            if j - i < 2: continue
            k = np.arange(i + 1, j); dx, dz, dy = X[j] - X[i], Z[j] - Z[i], H[j] - H[i]; l2 = dx * dx + dz * dz + 1e-9
            t = np.clip(((X[k] - X[i]) * dx + (Z[k] - Z[i]) * dz) / l2, 0, 1)
            e = np.maximum(np.hypot(X[i] + t * dx - X[k], Z[i] + t * dz - Z[k]), np.abs(H[i] + t * dy - H[k]) * .8)
            m = int(e.argmax())
            if e[m] > tol or l2 > 60 ** 2:
                if e[m] <= tol: m = len(k) // 2
                keep[k[m]] = True; st += [(i, k[m]), (k[m], j)]
    newi = np.cumsum(keep) - 1
    nCH = [(newi[b], int(keep[b:b + n].sum())) for b, n in CH]
    jn = {n: [(ch, int(newi[CH[ch, 0] + k] - nCH[ch][0])) for ch, k in L_] for n, L_ in jn.items() if use[n] > 2 or n in ntags}
    X, Z, H, V, SA, wl, wr, chain_of = (a[keep] for a in (X, Z, H, V, SA, wl, wr, chain_of)); CH = np.array(nCH, np.int64)
    print('egyszerűsítés után', len(X), 'csúcs', f'{time.time()-t0:.1f}s')
    res = dict(X=X, Z=Z, H=H, V=V, SA=SA, CH=CH, wl=wl, wr=wr, atab=atab, chain_of=chain_of, jn={k: v for k, v in jn.items() if len(v) > 1 or True}, use=use,
               nodevar=nodevar)
    pickle.dump(res, open(os.path.join(CACHE, 'roads.pkl'), 'wb'), protocol=4)
    print('roads kész', f'{time.time()-t0:.1f}s')

if __name__ == '__main__': build()
