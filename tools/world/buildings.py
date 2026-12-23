"""Épületek: típus, szintszám, tető-felbontás téglalapokra (nyereg/konty/sátor), színek."""
import math, os, pickle, sys, time
import numpy as np, shapely
from shapely.geometry import Polygon, box
from shapely import affinity, STRtree
from common import *
from areas import collect
from roads import CLS as CLS_

KIND = dict(house=0, shed=1, garage=2, apartment=3, industrial=4, retail=5, church=6, school=7, canopy=8, greenhouse=9, tank=10, public=11, ruin=12, farm=13)
FLAT, GABLE, HIP, PYR, PENT, POLYR = range(6)

def dom_angle(P):
    c = np.asarray(P.exterior.coords); d = np.diff(c, axis=0); l = np.hypot(d[:, 0], d[:, 1]); a = np.arctan2(d[:, 1], d[:, 0])
    s = (l * l * np.exp(4j * a)).sum(); return float(np.angle(s) / 4)

def decompose(P, maxr=4):
    """-> (szög, [(x0,z0,x1,z1)...] elforgatott térben, fedettség)"""
    th = dom_angle(P); Q = affinity.rotate(P, -th, origin=(0, 0), use_radians=True); x0, z0, x1, z1 = Q.bounds
    A = Q.area; bb = (x1 - x0) * (z1 - z0)
    if A / bb > .86: return th, [(x0, z0, x1, z1)], A / bb
    c = np.asarray(Q.exterior.coords)[:-1]
    def uniq(v):
        v = np.sort(v); o = [v[0]]
        for q in v[1:]:
            if q - o[-1] > .7: o.append(q)
        o[-1] = v[-1] if v[-1] - o[-1] < .7 else o[-1]
        return np.array(o)
    gx, gz = uniq(c[:, 0]), uniq(c[:, 1])
    if len(gx) > 11 or len(gz) > 11 or len(gx) < 2 or len(gz) < 2: return th, None, 0
    nx, nz = len(gx) - 1, len(gz) - 1; ins = np.zeros((nz, nx), bool)
    shapely.prepare(Q)
    for j in range(nz):
        for i in range(nx):
            ins[j, i] = Q.intersection(box(gx[i], gz[j], gx[i + 1], gz[j + 1])).area > .55 * (gx[i + 1] - gx[i]) * (gz[j + 1] - gz[j])
    left = ins.copy(); R = []
    while left.any() and len(R) < maxr:
        best = None
        for j0 in range(nz):
            for i0 in range(nx):
                if not left[j0, i0]: continue
                for j1 in range(j0, nz):
                    if not ins[j1, i0]: break
                    for i1 in range(i0, nx):
                        if not ins[j0:j1 + 1, i1].all(): break
                        # új fedés súlya + teljes téglalap
                        new = sum((gx[i + 1] - gx[i]) * (gz[j + 1] - gz[j]) for j in range(j0, j1 + 1) for i in range(i0, i1 + 1) if left[j, i])
                        a = (gx[i1 + 1] - gx[i0]) * (gz[j1 + 1] - gz[j0])
                        s = new + .02 * a if not R else new - .25 * (a - new) + .001 * a
                        if best is None or s > best[0]: best = (s, j0, i0, j1, i1, new)
        if best is None or best[5] < 5: break
        _, j0, i0, j1, i1, _n = best; left[j0:j1 + 1, i0:i1 + 1] = False
        R.append((gx[i0], gz[j0], gx[i1 + 1], gz[j1 + 1]))
    if not R: return th, None, 0
    cov = shapely.union_all([box(*r) for r in R]).intersection(Q).area / A
    # a szárnyak nyúljanak be a főtömeg gerincéig, hogy a tetők szépen áthatoljanak
    m = R[0]; mw, mh = m[2] - m[0], m[3] - m[1]; cx, cz = (m[0] + m[2]) / 2, (m[1] + m[3]) / 2; O = [m]
    for r in R[1:]:
        r = list(r)
        if mw >= mh:
            if abs(r[3] - m[1]) < .8 and r[0] > m[0] - .8 and r[2] < m[2] + .8: r[3] = cz
            elif abs(r[1] - m[3]) < .8 and r[0] > m[0] - .8 and r[2] < m[2] + .8: r[1] = cz
        else:
            if abs(r[2] - m[0]) < .8 and r[1] > m[1] - .8 and r[3] < m[3] + .8: r[2] = cx
            elif abs(r[0] - m[2]) < .8 and r[1] > m[1] - .8 and r[3] < m[3] + .8: r[0] = cx
        O.append(tuple(r))
    return th, O, cov

RS = {'flat': FLAT, 'gabled': GABLE, 'hipped': HIP, 'half-hipped': HIP, 'pyramidal': PYR, 'skillion': PENT, 'gambrel': GABLE, 'mansard': HIP, 'round': GABLE, 'dome': PYR, 'onion': PYR, 'side_hipped': HIP}

def infill(B, ar):
    """Ahol az OSM-ből hiányoznak a házak (Kistarcsa, Kerepes): lakóutcák mentén családi házak, telkenként egy, utca felé néző homlokzattal.
    Nem valódi alaprajzok: csak a beépítés jellege hiteles (telekszélesség, előkert, melléképület)."""
    from net import RoadSurf
    from shapely import STRtree
    RS = RoadSurf(); R = RS.R; res = STRtree([g for g, t, i in ar if t.get('landuse') == 'residential'])
    NO = ('park', 'pitch', 'playground', 'sports_centre', 'stadium', 'garden', 'track', 'nature_reserve', 'schoolyard', 'golf_course')
    ban = [g for g, t, i in collect(lambda t: t.get('leisure') in NO or t.get('amenity') in ('school', 'kindergarten', 'parking', 'marketplace', 'grave_yard', 'hospital', 'fuel', 'college') or t.get('natural') in ('water', 'wood', 'wetland', 'scrub') or t.get('landuse') in ('cemetery', 'forest', 'industrial', 'commercial', 'retail', 'recreation_ground', 'village_green', 'farmland', 'meadow', 'railway', 'grass', 'construction', 'basin', 'allotments', 'orchard', 'vineyard') or t.get('place') == 'square')]
    pp = os.path.join(CACHE, 'pads.pkl'); ban += [p[0] for p in pickle.load(open(pp, 'rb'))] if os.path.exists(pp) else []; ban = STRtree(ban); old = STRtree([b[0] for b in B]); big_ = STRtree([b[0] for b in B if b[0].area > 38]); road = STRtree(RS.P)
    ch = [c for c in range(R.nc) if CLS_[R.cc[c]] in ('residential', 'living_street', 'unclassified', 'tertiary', 'secondary')]; ch.sort(key=lambda c: (R.cc[c], -R.length(c))); new = []; grid = {}
    def clash(P, m):
        x0, z0, x1, z1 = P.bounds
        for i in range(int((x0 - 30) // 40), int((x1 + 30) // 40) + 1):
            for j in range(int((z0 - 30) // 40), int((z1 + 30) // 40) + 1):
                if any(P.distance(o) < m for o in grid.get((i, j), ())): return True
        return False
    def put(P, tag, i):
        new.append((P, {'building': tag, 'infill': 1}, i)); c = P.centroid; grid.setdefault((int(c.x // 40), int(c.y // 40)), []).append(P)
    for c in ch:
        L = R.length(c)
        if L < 26: continue
        for sd in (1, -1):
            s = 9 + 5 * h32(c, sd, 1); lot = 17 + 4 * h32(c, sd, 2); fr = 4.2 + 2.6 * h32(c, sd, 3); n = 0
            while s < L - 7:
                n += 1; r = [h32(c, sd, n, k) for k in range(8)]; x, z, _h, ux, uz, k = R.at(c, s); W = 8.2 + 3.2 * r[0]; D = 9.5 + 4.5 * r[1]
                if r[2] < .3: W, D = D, W * .95                          # néhány ház hosszában áll
                w = (R.wr if sd > 0 else R.wl)[k]; step = max(lot, W + 5); nx, nz = -uz * sd, ux * sd; off = w + fr + 1.6 + 1.2 * r[3]
                a = lambda u, v: (x + ux * u + nx * (off + v), z + uz * u + nz * (off + v)); s0 = s; s += step * (.94 + .16 * r[4])
                if r[5] < .035: continue                                 # üres telek
                j = (r[6] - .5) * 2; P = Polygon([a(j - W / 2, 0), a(j + W / 2, 0), a(j + W / 2, D), a(j - W / 2, D)])
                if r[7] < .34: e = W * (.35 + .2 * r[0]); t = 2.2 + 2 * r[1]; g = 1 if r[6] < .5 else -1; P = P.union(Polygon([a(j + g * W / 2, D - t - 2), a(j + g * (W / 2 - e), D - t - 2), a(j + g * (W / 2 - e), D + t), a(j + g * W / 2, D + t)]))
                if P.geom_type != 'Polygon' or not P.is_valid: continue
                ct = P.centroid; plot = Polygon([a(j - 9, -fr), a(j + 9, -fr), a(j + 9, 33), a(j - 9, 33)])
                if len(big_.query(plot, predicate='intersects')): continue      # a telken már áll valódi ház
                if not len(res.query(ct, predicate='intersects')) or len(old.query(P, predicate='dwithin', distance=3.4)) or len(ban.query(P, predicate='dwithin', distance=1.2)) or len(road.query(P, predicate='dwithin', distance=2.6)) or clash(P, 3.4): continue
                put(P, 'house', 9 * 10 ** 11 + c * 4000 + n * 8 + (sd > 0) * 4)
                if r[3] < .5:                                            # melléképület a telek végében
                    q = 1 if r[6] < .5 else -1; g = 3.2 + 1.2 * r[2]; h = 5 + 1.6 * r[4]; v = D + 5 + 6 * r[0]; o = j - q * (W / 2 - g / 2 + .8); P = Polygon([a(o - g / 2, v), a(o + g / 2, v), a(o + g / 2, v + h), a(o - g / 2, v + h)])
                    if not (len(old.query(P, predicate='dwithin', distance=2)) or len(ban.query(P, predicate='intersects')) or len(road.query(P, predicate='dwithin', distance=2)) or clash(P, 2)): put(P, 'garage', 9 * 10 ** 11 + c * 4000 + n * 8 + (sd > 0) * 4 + 1)
    T = dict(Kistarcsa=(-5872, -6164, 1900), Pécel=(224, -202, 2600), Kerepes=(-4122, -8041, 1500), Nagytarcsa=(-4377, -4167, 1400), Isaszeg=(4513, -4563, 1500), Maglód=(1325, 4930, 1500), Gyömrő=(3972, 7446, 1500), Ecser=(-1748, 4981, 1300)); print({k: sum(b[1]['building'] == 'house' and abs(b[0].centroid.x - x) < r and abs(b[0].centroid.y - z) < r for b in new) for k, (x, z, r) in T.items()})
    print('pótolt ház', sum(b[1]['building'] == 'house' for b in new), 'melléképület', sum(b[1]['building'] == 'garage' for b in new)); return new

def main():
    t0 = time.time()
    B = collect(lambda t: t.get('building') not in (None, 'no', 'proposed'))
    ar = pickle.load(open(os.path.join(CACHE, 'areas.pkl'), 'rb'))['areas'] if os.path.exists(os.path.join(CACHE, 'areas.pkl')) else collect(lambda t: 'landuse' in t)
    ind = [g for g, t, i in ar if t.get('landuse') in ('industrial', 'commercial', 'retail', 'farmyard', 'military')]; itree = STRtree(ind)
    if '--nyers' not in sys.argv: rg = pickle.load(open(os.path.join(CACHE, 'net.pkl'), 'rb')).get('rings', []); B = B + [b for b in infill(B, ar) if not any(math.hypot(b[0].centroid.x - x, b[0].centroid.y - z) < r + 6 for x, z, r in rg)]      # körforgalom közepére nem kerül pótolt ház
    print('épületek', len(B), f'{time.time()-t0:.1f}s')
    out = []; st = {}
    for g, t, bid in B:
        cx, cz = g.centroid.x, g.centroid.y
        if not (X0 + 4 < cx < X1 - 4 and Z0 + 4 < cz < Z1 - 4): continue
        P = g.simplify(.18)
        if P.geom_type != 'Polygon' or P.is_empty or len(P.exterior.coords) < 4: P = g
        P = shapely.geometry.polygon.orient(Polygon(P.exterior), 1.0); a = P.area
        if a < 5: continue
        r1, r2, r3, r4 = h32(bid, 1), h32(bid, 2), h32(bid, 3), h32(bid, 4)
        b = t['building']; lv = num(t.get('building:levels')); inz = len(itree.query(P.centroid, predicate='intersects')) > 0
        if b in ('church', 'chapel', 'cathedral', 'temple', 'synagogue') or t.get('amenity') == 'place_of_worship' and b == 'yes': k = 'church'
        elif b in ('apartments', 'dormitory', 'hotel'): k = 'apartment'
        elif b in ('industrial', 'warehouse', 'hangar', 'manufacture', 'factory', 'storage'): k = 'industrial'
        elif b in ('retail', 'commercial', 'supermarket', 'kiosk', 'office'): k = 'retail'
        elif b in ('school', 'kindergarten', 'hospital', 'university', 'college'): k = 'school'
        elif b in ('public', 'civic', 'government', 'fire_station', 'train_station', 'transportation', 'palace', 'castle', 'museum', 'sports_hall', 'sports_centre'): k = 'public'
        elif b in ('roof', 'carport', 'canopy'): k = 'canopy'
        elif b in ('greenhouse',): k = 'greenhouse'
        elif b in ('storage_tank', 'silo', 'water_tower', 'tank', 'digester'): k = 'tank'
        elif b in ('garage', 'garages'): k = 'garage'
        elif b in ('shed', 'hut', 'service', 'cabin', 'toilets', 'transformer_tower', 'container'): k = 'shed'
        elif b in ('farm_auxiliary', 'barn', 'stable', 'cowshed', 'sty', 'farm'): k = 'farm'
        elif b == 'ruins': k = 'ruin'
        elif b in ('house', 'detached', 'semidetached_house', 'terrace', 'bungalow', 'residential') or a >= 48 and a < 420 and not inz: k = 'house'
        elif a < 24: k = 'shed'
        elif a < 48: k = 'garage'
        elif inz: k = 'industrial' if a > 180 else 'garage'
        elif a >= 420: k = 'public' if a < 1400 else 'industrial'
        else: k = 'house'
        if b == 'residential' and a > 420: k = 'apartment'
        if k == 'house' and (lv or 0) >= 4: k = 'apartment'
        L = lv if lv else dict(house=1 if r1 < .62 or a < 70 else 2, shed=1, garage=1, apartment=4 if a > 350 else 3, industrial=1, retail=1, church=1, school=2, canopy=1, greenhouse=1, tank=1, public=2, ruin=1, farm=1)[k]
        L = max(1, min(14, int(L + .01)))
        wh = {'house': 2.75 * L + .35 + (0.45 * r2 if L == 1 else 0), 'shed': 2.1 + .3 * r2, 'garage': 2.4 + .4 * r2, 'apartment': 2.8 * L + .8, 'industrial': (4.6 + 3 * r2 + min(2.5, a / 2500)) if L == 1 else 3.6 * L + .6,
              'retail': 4.4 + 3.3 * (L - 1), 'church': 7.5 + min(4, a / 120), 'school': 3.5 * L + .5, 'canopy': 2.6 if a < 60 else 4.8, 'greenhouse': 2.6, 'tank': 5 + math.sqrt(a) * .5, 'public': 3.5 * L + .6, 'ruin': 2, 'farm': 3.4}[k]
        H = num(t.get('height'))
        th, R, cov = decompose(P)
        rt = RS.get(t.get('roof:shape'))
        lng = shr = 0
        if R: lng, shr = max(R[0][2] - R[0][0], R[0][3] - R[0][1]), min(R[0][2] - R[0][0], R[0][3] - R[0][1])
        if rt is None:
            if k in ('industrial', 'retail', 'canopy', 'tank'): rt = FLAT if a > 260 or r3 < .6 else GABLE
            elif k == 'apartment': rt = FLAT if L >= 4 or r3 < .3 else (GABLE if r3 < .7 else HIP)
            elif k == 'garage': rt = [FLAT, GABLE, PENT][int(r3 * 3)]
            elif k == 'shed': rt = PENT if r3 < .55 else GABLE
            elif k == 'house':
                if R and len(R) == 1 and lng / max(shr, 1) < 1.22 and a < 150: rt = PYR if r3 < .62 else (GABLE if r3 < .9 else HIP)
                else: rt = GABLE if r3 < .68 else HIP
                if r3 > .965 and a > 90: rt = FLAT
            elif k == 'greenhouse': rt = GABLE
            else: rt = HIP if r3 < .5 else GABLE
        if rt != FLAT and (R is None or cov < .8 or shr > 26):
            rt = POLYR if a < 500 and P.convex_hull.area / a < 1.12 and k in ('house', 'garage', 'shed', 'public', 'school') else FLAT
        if rt in (FLAT, POLYR): R = R if R and cov > .8 else None
        pitch = {'house': 30 + 14 * r4, 'church': 48, 'industrial': 9, 'retail': 14, 'garage': 24, 'shed': 16, 'farm': 32, 'greenhouse': 28}.get(k, 32)
        rh = num(t.get('roof:height'))
        if rh and shr: pitch = math.degrees(math.atan(min(1.6, rh / max(1, shr / 2))))
        if H and H > 2.2:
            wh = max(2.0, H - (math.tan(math.radians(pitch)) * shr / 2 if rt not in (FLAT, POLYR) and shr else 0))
        out.append((P, KIND[k], L, wh, rt, th, R or [], pitch, bid, t)); st[k] = st.get(k, 0) + 1
    print(st, 'tetők', np.bincount([o[4] for o in out]), f'{time.time()-t0:.1f}s')
    # chunk szerinti sorrend
    ch = np.array([int((o[0].centroid.y - Z0) // CHUNK) * NCX + int((o[0].centroid.x - X0) // CHUNK) for o in out]); od = np.argsort(ch, kind='stable'); out = [out[i] for i in od]; ch = ch[od]
    pickle.dump(out, open(os.path.join(CACHE, 'buildings.pkl'), 'wb'), protocol=4)
    ps, px, rs, rc = [0], [], [0], []; q = 20
    n = len(out); kind = np.zeros(n, np.uint8); lev = np.zeros(n, np.uint8); wh = np.zeros(n, np.uint8); rt = np.zeros(n, np.uint8); pit = np.zeros(n, np.uint8); seed = np.zeros(n, np.uint16); ang = np.zeros(n, np.int16)
    for i, o in enumerate(out):
        c = ch[i]; ox = X0 + (c % NCX + .5) * CHUNK; oz = Z0 + (c // NCX + .5) * CHUNK
        p = np.asarray(o[0].exterior.coords)[:-1]; px.append(np.clip(np.round((p - [ox, oz]) * q), -32767, 32767).astype(np.int16)); ps.append(ps[-1] + len(p))
        ca, sa = math.cos(o[5]), math.sin(o[5])
        for r in o[6]:
            mx, mz = (r[0] + r[2]) / 2, (r[1] + r[3]) / 2
            rc.append([round((mx * ca - mz * sa - ox) * q), round((mx * sa + mz * ca - oz) * q), round((r[2] - r[0]) / 2 * q), round((r[3] - r[1]) / 2 * q)])
        rs.append(len(rc)); kind[i] = o[1]; lev[i] = o[2]; wh[i] = min(255, round(o[3] * 5)); rt[i] = o[4]; pit[i] = round(o[7]); seed[i] = int(h32(o[8], 9) * 65535); ang[i] = round(o[5] * 10000)
    cs = np.searchsorted(ch, np.arange(NCX * NCZ + 1)).astype(np.uint32)
    write_bundle('buildings', dict(chunk=cs, ps=np.array(ps, np.uint32), pts=np.concatenate(px).ravel(), rs=np.array(rs, np.uint32), rects=np.clip(np.array(rc), -32767, 32767).astype(np.int16).ravel(),
                                   kind=kind, lev=lev, wh=wh, rt=rt, pit=pit, seed=seed, ang=ang), {'q': q})
    print('épületek kész', n, f'{time.time()-t0:.1f}s')

def num(s, d=None):
    try: return float(str(s).split(';')[0].replace(',', '.').split()[0])
    except Exception: return d

if __name__ == '__main__': main()
