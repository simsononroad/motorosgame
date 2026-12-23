import gzip, json, sys, math
sys.path.insert(0, 'tools/world')
from common import *
d = json.loads(gzip.open('tools/data/osm_raw.json.gz').read()); E = d['elements'] if isinstance(d, dict) else d
nd = {e['id']: (e['lon'], e['lat']) for e in E if e['type'] == 'node'}
import common
f = common.ll2xy if hasattr(common, 'll2xy') else None
print([n for n in dir(common) if not n.startswith('_')][:60])
C = [('Kossuth', -74, 68, 60), ('Kalvin', 60, 250, 120), ('Koztarsasag', -440, -70, 70), ('Matyas', -1352, -98, 50), ('Petofi', -384, -1100, 110), ('Raday', 6, -187, 50), ('Pumpa', -680, -428, 60), ('BMX', -357, -1389, 40), ('park99', 99, -818, 50)]
def xy(lon, lat): return ((lon - 19.3417) * 111320 * math.cos(math.radians(47.4893)), -(lat - 47.4893) * 111195)
for n, cx, cz, R in C:
    print('==', n)
    for e in E:
        t = e.get('tags', {})
        if e['type'] == 'node':
            if not t: continue
            x, z = xy(e['lon'], e['lat'])
            if abs(x - cx) < R and abs(z - cz) < R: print('  N', round(x), round(z), {k: v for k, v in t.items() if not k.startswith(('addr', 'contact', 'opening', 'website', 'phone'))} if len(t) < 14 else (t.get('name'), t.get('shop'), t.get('amenity')))
        elif e['type'] == 'way' and t:
            if 'building' in t or t.get('highway') in ('residential', 'secondary', 'tertiary'): continue
            g = e.get('geometry'); P = [xy(q['lon'], q['lat']) for q in g] if g else [xy(*nd[i]) for i in e.get('nodes', []) if i in nd]
            if not P: continue
            mx = sum(p[0] for p in P) / len(P); mz = sum(p[1] for p in P) / len(P)
            if abs(mx - cx) < R and abs(mz - cz) < R: print('  W', e['id'], len(P), 'zart' if P[0] == P[-1] else '', round(mx), round(mz), {k: v for k, v in t.items() if k not in ('source',)})
