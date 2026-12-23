"""Területek (landuse/natural/leisure/víz) és épület-poligonok összerakása + területhasználati raszter."""
import collections, os, pickle, time
import numpy as np, shapely
from shapely.geometry import Polygon, MultiPolygon, LineString, box
from shapely.ops import polygonize, unary_union
from PIL import Image, ImageDraw
from common import *

def rings(members, ways, nodes, roles):
    ls = []
    for m in members:
        if m['type'] == 'way' and m['ref'] in ways and (m.get('role') or 'outer') in roles:
            p = [nodes[n] for n in ways[m['ref']][0] if n in nodes]
            if len(p) > 1: ls.append(LineString(p))
    if not ls: return []
    return list(polygonize(unary_union(ls)))

def poly(nd, nodes):
    p = [nodes[n] for n in nd if n in nodes]
    if len(p) < 4: return None
    q = Polygon(p)
    if not q.is_valid: q = q.buffer(0)
    return q if not q.is_empty and q.area > .5 else None

def collect(pred):
    nodes, ntags, ways, rels = load_osm(); out = []
    inrel = set()
    for rid, mem, t in rels:
        if t.get('type') not in ('multipolygon', 'building', None) or not pred(t): continue
        o = rings(mem, ways, nodes, ('outer', 'outline')); i = rings(mem, ways, nodes, ('inner',))
        if not o: continue
        g = unary_union(o)
        if i: g = g.difference(unary_union(i))
        for m in mem: inrel.add(m['ref'])
        for q in (g.geoms if hasattr(g, 'geoms') else [g]):
            if q.geom_type == 'Polygon' and q.area > 1: out.append((q, t, rid))
    for wid, (nd, t) in ways.items():
        if not pred(t) or nd[0] != nd[-1] or wid in inrel and not t: continue
        q = poly(nd, nodes)
        if q is None: continue
        for g in (q.geoms if hasattr(q, 'geoms') else [q]):
            if g.geom_type == 'Polygon': out.append((g, t, wid))
    return out

# raszter osztályok
GRASS, MEADOW, FOREST, GARDEN, PAVED, DIRT, WATER, ORCHARD, PITCH, SCRUB, PARK, CEMETERY = range(12)
CROP = 16  # 16..23 szántó-változat
PX = 5.12
RW, RH = int(NCX * CHUNK / PX), int(NCZ * CHUNK / PX)

def cls_of(t, i):
    lu, na, le, am = t.get('landuse'), t.get('natural'), t.get('leisure'), t.get('amenity')
    if na == 'water' or lu in ('reservoir', 'basin') or le == 'swimming_pool': return WATER, 90
    if le in ('pitch', 'track'): return PITCH, 80
    if am == 'parking' or t.get('aeroway') in ('apron', 'runway', 'taxiway'): return PAVED, 85
    if lu == 'forest' or na == 'wood': return FOREST, 50
    if na == 'scrub': return SCRUB, 48
    if lu in ('orchard', 'vineyard', 'plant_nursery'): return ORCHARD, 46
    if lu == 'farmland': return CROP + (i * 2654435761 >> 7) % 8, 20
    if lu in ('meadow', 'grass', 'greenfield', 'village_green', 'flowerbed') or na in ('grassland', 'heath'): return MEADOW if lu != 'grass' else GRASS, 40
    if lu == 'cemetery': return CEMETERY, 45
    if le in ('park', 'garden', 'playground', 'golf_course', 'dog_park', 'nature_reserve'):
        return (PARK, 42) if le != 'nature_reserve' else (None, 0)
    if lu in ('residential', 'allotments'): return GARDEN, 10
    if lu in ('industrial', 'commercial', 'retail', 'railway', 'garages', 'military', 'depot'): return PAVED if lu in ('commercial', 'retail') else DIRT, 12
    if lu in ('construction', 'landfill', 'quarry', 'brownfield', 'farmyard') or na in ('sand', 'bare_rock', 'scree', 'mud'): return DIRT, 44
    if na == 'wetland': return SCRUB, 47
    return None, 0

def main():
    t0 = time.time()
    A = collect(lambda t: any(k in t for k in ('landuse', 'natural', 'leisure')) or t.get('amenity') == 'parking')
    print('területek', len(A), f'{time.time()-t0:.1f}s')
    L = []
    for g, t, i in A:
        c, pr = cls_of(t, i)
        if c is not None: L.append((pr, -g.area, c, g))
    L.sort(key=lambda a: (a[0], a[1]))
    img = Image.new('L', (RW, RH), 255); d = ImageDraw.Draw(img)
    sc = lambda c: [((x - X0) / PX, (z - Z0) / PX) for x, z in c]
    for pr, a, c, g in L:
        if not g.interiors: d.polygon(sc(g.exterior.coords), fill=c)
        else:
            x0, z0, x1, z1 = g.bounds; bx = (max(0, int((x0 - X0) / PX) - 1), max(0, int((z0 - Z0) / PX) - 1), min(RW, int((x1 - X0) / PX) + 2), min(RH, int((z1 - Z0) / PX) + 2))
            if bx[2] <= bx[0] or bx[3] <= bx[1]: continue
            m = Image.new('1', (bx[2] - bx[0], bx[3] - bx[1]), 0); md = ImageDraw.Draw(m); of = lambda c: [(x - bx[0], y - bx[1]) for x, y in sc(c)]
            md.polygon(of(g.exterior.coords), fill=1)
            for r in g.interiors: md.polygon(of(r.coords), fill=0)
            img.paste(c, bx[:2], m)
    a = np.asarray(img).copy()
    un = (a == 255); print('nem térképezett terület', f'{un.mean()*100:.1f}%')
    # feltérképezetlen rész: nagy, elnyújtott "nadrágszíj" parcellák váltakozó növénnyel
    zz, xx = np.nonzero(un); wx = X0 + xx * PX; wz = Z0 + zz * PX
    cellx = np.floor(wx / 900).astype(np.int64); cellz = np.floor(wz / 900).astype(np.int64)
    hh = ((cellx * 73856093) ^ (cellz * 19349663)) & 0xffff; ang = (hh % 180) * np.pi / 180
    u = np.floor((wx * np.cos(ang) + wz * np.sin(ang)) / (60 + hh % 90)).astype(np.int64); v = np.floor((-wx * np.sin(ang) + wz * np.cos(ang)) / 420).astype(np.int64)
    k = ((u * 83492791) ^ (v * 2971215073) ^ hh * 7) & 0x7fffffff
    a[zz, xx] = np.where(k % 100 < 68, CROP + (k >> 9) % 8, MEADOW)
    write_bundle('landuse', {'lu': a.astype(np.uint8).ravel()}, {'w': RW, 'h': RH, 'px': PX, 'x0': X0, 'z0': Z0})
    pal = np.array([[90,130,60],[130,150,80],[30,80,35],[150,170,110],[140,140,140],[150,120,90],[60,110,180],[120,150,40],[60,170,80],[100,120,60],[80,160,70],[120,140,120]] + [[0,0,0]]*4 +
                   [[210,190,110],[120,150,60],[140,110,80],[230,210,80],[170,180,100],[100,140,50],[190,160,100],[150,170,80]], np.uint8)
    Image.fromarray(pal[a]).resize((RW // 3, RH // 3)).save(os.path.join(CACHE, 'landuse.png'))
    urban = unary_union([g for g, t, i in A if t.get('landuse') in ('residential', 'commercial', 'retail')]).buffer(25).buffer(-20)
    # víz
    water = [(g, t) for g, t, i in A if t.get('natural') == 'water' or t.get('landuse') in ('reservoir', 'basin')]
    pickle.dump(dict(areas=A, urban=urban, water=water), open(os.path.join(CACHE, 'areas.pkl'), 'wb'), protocol=4)
    print('areas kész', f'{time.time()-t0:.1f}s', 'víz', len(water))

if __name__ == '__main__': main()
