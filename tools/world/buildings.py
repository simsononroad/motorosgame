"""Épületek: valódi alaprajzok (OSM + Microsoft, ms.py), típus, szintszám, tető-felbontás téglalapokra (nyereg/konty/sátor), boltok, ismert színek."""
import math, os, pickle, sys, time
import numpy as np, shapely
from shapely.geometry import Polygon, box
from shapely import affinity, STRtree
from common import *
from areas import collect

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

SHOPS = ({'convenience', 'supermarket', 'greengrocer', 'butcher', 'beverages', 'alcohol', 'deli', 'dairy', 'farm', 'marketplace'}, {'bakery', 'pastry', 'confectionery'}, {'pharmacy', 'chemist', 'optician', 'medical_supply', 'herbalist'}, {'florist', 'garden_centre'},
         {'hairdresser', 'beauty', 'cosmetics', 'massage', 'tattoo'}, {'cafe', 'restaurant', 'fast_food', 'bar', 'pub', 'ice_cream'}, None, {'hardware', 'doityourself', 'trade', 'electrical', 'car_parts', 'paint', 'tools', 'building_materials', 'car_repair', 'tyres', 'bathroom_furnishing', 'flooring'})
def shop_of(t):
    """bolt vagy vendéglő fajtája -> a kirakat-atlasz cellája, különben -1"""
    v = t.get('shop') or (t.get('amenity') if t.get('amenity') in SHOPS[5] | {'pharmacy', 'post_office', 'bank', 'marketplace'} else None)
    if v in (None, 'no', 'vacant'): return -1
    return next((i for i, s in enumerate(SHOPS) if s and v in s), 6)

CSS = dict(white=(244, 242, 236), grey=(160, 160, 158), gray=(160, 160, 158), black=(58, 58, 60), red=(156, 66, 52), brown=(128, 88, 62), yellow=(232, 206, 130), orange=(214, 140, 86), beige=(226, 210, 178), green=(150, 172, 130), blue=(140, 164, 192), pink=(226, 178, 172),
           silver=(190, 192, 194), maroon=(122, 52, 46), darkred=(122, 52, 46), darkgrey=(92, 94, 98), darkgray=(92, 94, 98), lightgrey=(206, 206, 204), lightgray=(206, 206, 204), cream=(240, 230, 204), ivory=(242, 238, 222), tan=(208, 184, 148), sandybrown=(222, 176, 126), lightyellow=(242, 232, 186), peachpuff=(238, 208, 178))
def colour(s):
    """OSM színcímke -> (r, g, b), 0 0 0 = nincs megadva"""
    s = str(s or '').split(';')[0].strip().lower().replace('_', '').replace(' ', '')
    if s.startswith('#'):
        s = s[1:]; s = ''.join(c * 2 for c in s) if len(s) == 3 else s
        try: return tuple(max(1, int(s[k:k + 2], 16)) for k in (0, 2, 4)) if len(s) == 6 else (0, 0, 0)
        except ValueError: return (0, 0, 0)
    return CSS.get(s, (0, 0, 0))

def tilos():
    """ahová felismert alaprajz nem kerülhet: vizek, pályák, terek"""
    ban = [g for g, t, i in collect(lambda t: t.get('leisure') in ('pitch', 'track', 'playground', 'swimming_pool') or t.get('natural') == 'water' or t.get('waterway') == 'riverbank' or t.get('amenity') in ('parking', 'fountain') or t.get('place') == 'square')]
    pp = os.path.join(CACHE, 'pads.pkl'); return ban + ([p[0] for p in pickle.load(open(pp, 'rb'))] if os.path.exists(pp) else [])

def alap(g):
    P = g.simplify(.18)
    if P.geom_type != 'Polygon' or P.is_empty or len(P.exterior.coords) < 4: P = g
    return shapely.geometry.polygon.orient(Polygon(P.exterior), 1.0)
def felbont(P): return decompose(P) if P.area >= 5 else (0, None, 0)

def main():
    t0 = time.time()
    B = collect(lambda t: t.get('building') not in (None, 'no', 'proposed'))
    ar = pickle.load(open(os.path.join(CACHE, 'areas.pkl'), 'rb'))['areas'] if os.path.exists(os.path.join(CACHE, 'areas.pkl')) else collect(lambda t: 'landuse' in t)
    ind = [g for g, t, i in ar if t.get('landuse') in ('industrial', 'commercial', 'retail', 'farmyard', 'military')]; itree = STRtree(ind)
    if '--osm' not in sys.argv:                              # a hiányzó házak valódi alaprajzzal; körforgalom közepére nem kerül
        import ms
        pn = os.path.join(CACHE, 'net.pkl'); rg = pickle.load(open(pn, 'rb')).get('rings', []) if os.path.exists(pn) else []
        B = B + [b for b in ms.valodi(B, tilos()) if not any(math.hypot(b[0].centroid.x - x, b[0].centroid.y - z) < r + 6 for x, z, r in rg)]
    import ms; back = ms.mellek(B); nodes, ntags, _w, _r = load_osm(); shop = {}
    poi = [(nodes[n], shop_of(q)) for n, q in ntags.items() if n in nodes and shop_of(q) >= 0]; bt = STRtree([b[0] for b in B]); a_, b_ = bt.query_nearest(shapely.points([p[0] for p in poi]), max_distance=5, all_matches=False)
    for i, j in zip(a_, b_): shop.setdefault(B[j][2], poi[i][1])
    # közintézmény, amely a térképen csak pontként szerepel (pl. Kistarcsa városháza): az épület kapja meg
    KOZ = ('townhall', 'library', 'police', 'theatre', 'community_centre', 'fire_station', 'post_office', 'school', 'kindergarten', 'hospital', 'clinic', 'place_of_worship'); poi = [(nodes[n], q) for n, q in ntags.items() if n in nodes and q.get('amenity') in KOZ]
    a_, b_ = bt.query_nearest(shapely.points([p[0] for p in poi]), max_distance=4, all_matches=False)
    for i, j in zip(a_, b_):
        g, q, w = B[j]
        if q.get('building') == 'yes' and not q.get('amenity') and g.area > 90: B[j] = (g, {'name': poi[i][1].get('name', ''), 'amenity': 'imaház' if poi[i][1]['amenity'] == 'place_of_worship' else poi[i][1]['amenity'], **q}, w)
    print('épületek', len(B), f'{time.time()-t0:.1f}s')
    out = []; st = {}; Q = [alap(g) for g, t, i in B]
    with Pool(8, dict) as pool: D = pool.map(felbont, Q, chunksize=400)
    for (g, t, bid), P, (th, R, cov) in zip(B, Q, D):
        cx, cz = g.centroid.x, g.centroid.y
        if not (X0 + 4 < cx < X1 - 4 and Z0 + 4 < cz < Z1 - 4): continue
        a = P.area
        if a < 5: continue
        r1, r2, r3, r4 = h32(bid, 1), h32(bid, 2), h32(bid, 3), h32(bid, 4)
        b = t['building']; lv = num(t.get('building:levels')); inz = len(itree.query(P.centroid, predicate='intersects')) > 0
        if b in ('church', 'chapel', 'cathedral', 'temple', 'synagogue') or t.get('amenity') == 'place_of_worship' and b == 'yes': k = 'church'
        elif b in ('apartments', 'dormitory', 'hotel'): k = 'apartment'
        elif b in ('industrial', 'warehouse', 'hangar', 'manufacture', 'factory', 'storage'): k = 'industrial'
        elif b in ('retail', 'commercial', 'supermarket', 'kiosk', 'office') or t.get('shop') == 'supermarket': k = 'retail'
        elif b in ('school', 'kindergarten', 'hospital', 'university', 'college') or b == 'yes' and t.get('amenity') in ('school', 'kindergarten'): k = 'school'
        elif b in ('public', 'civic', 'government', 'fire_station', 'train_station', 'transportation', 'palace', 'castle', 'museum', 'sports_hall', 'sports_centre') or b == 'yes' and (t.get('historic') in ('castle', 'manor') or t.get('amenity') in ('townhall', 'hospital', 'doctors', 'clinic', 'community_centre', 'theatre', 'library', 'social_centre', 'social_facility', 'police', 'post_office', 'fire_station', 'imaház') or 'nkormányzat' in t.get('name', '')): k = 'public'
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
        if k == 'house' and bid in back: k = 'shed'
        sh = shop_of(t); sh = shop.get(bid, -1) if sh < 0 else sh
        if b == 'residential' and a > 420: k = 'apartment'
        if k == 'house' and (lv or 0) >= 4: k = 'apartment'
        L = lv if lv else dict(house=1 if r1 < .62 or a < 70 else 2, shed=1, garage=1, apartment=4 if a > 350 else 3, industrial=1, retail=1, church=1, school=2, canopy=1, greenhouse=1, tank=1, public=2, ruin=1, farm=1)[k]
        L = max(1, min(14, int(L + .01)))
        wh = {'house': 2.75 * L + .35 + (0.45 * r2 if L == 1 else 0), 'shed': 2.1 + .3 * r2, 'garage': 2.4 + .4 * r2, 'apartment': 2.8 * L + .8, 'industrial': (4.6 + 3 * r2 + min(2.5, a / 2500)) if L == 1 else 3.6 * L + .6,
              'retail': 4.4 + 3.3 * (L - 1), 'church': 7.5 + min(4, a / 120), 'school': 3.5 * L + .5, 'canopy': 2.6 if a < 60 else 4.8, 'greenhouse': 2.6, 'tank': 5 + math.sqrt(a) * .5, 'public': 3.5 * L + .6, 'ruin': 2, 'farm': 3.4}[k]
        H = num(t.get('height'))
        rt = RS.get(t.get('roof:shape')); style = 1 if t.get('historic') in ('castle', 'manor') or b in ('castle', 'palace') else 2 if k == 'public' and (t.get('historic') or t.get('amenity') == 'townhall' or 'nkormányzat' in t.get('name', '')) else 0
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
        out.append((P, KIND[k], L, wh, rt, th, R or [], pitch, bid, t, sh + 1, style)); st[k] = st.get(k, 0) + 1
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
    wc = np.array([colour(o[9].get('building:colour')) for o in out], np.uint8).ravel(); rc_ = np.array([colour(o[9].get('roof:colour')) for o in out], np.uint8).ravel(); print('boltos ház', sum(o[10] > 0 for o in out), 'ismert falszín', int((wc.reshape(-1, 3).sum(1) > 0).sum()), 'tetőszín', int((rc_.reshape(-1, 3).sum(1) > 0).sum()), 'hátsó épület', len(back))
    cs = np.searchsorted(ch, np.arange(NCX * NCZ + 1)).astype(np.uint32)
    write_bundle('buildings', dict(chunk=cs, ps=np.array(ps, np.uint32), pts=np.concatenate(px).ravel(), rs=np.array(rs, np.uint32), rects=np.clip(np.array(rc), -32767, 32767).astype(np.int16).ravel(),
                                   kind=kind, lev=lev, wh=wh, rt=rt, pit=pit, seed=seed, ang=ang, shop=np.array([o[10] for o in out], np.uint8), style=np.array([o[11] for o in out], np.uint8), wcol=wc, rcol=rc_), {'q': q})
    print('épületek kész', n, f'{time.time()-t0:.1f}s')

def num(s, d=None):
    try: return float(str(s).split(';')[0].replace(',', '.').split()[0])
    except Exception: return d

if __name__ == '__main__': main()
