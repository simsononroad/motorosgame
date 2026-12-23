"""A sütött világ (.bin) beolvasása Pythonból: utak szélességgel, épület-alaprajzok."""
import gzip, json, numpy as np
def load(p):
    b = gzip.open(p).read(); n = int.from_bytes(b[:4], 'little'); h = json.loads(b[4:4 + n])
    return {i['n']: np.frombuffer(b, i['t'], i['l'], 4 + n + i['o']) for i in h['arrays']}, h['meta']
def roads():
    a, m = load('public/world/roads.bin'); u = lambda k: np.cumsum(a[k].astype(np.int64)) * .01
    return dict(cs=a['cs'], x=u('x'), z=u('z'), h=u('h'), wl=a['wl'] / 10, wr=a['wr'] / 10, sa=a['sa'], attr=[dict(zip(m['attr_keys'], r)) for r in m['attr']], raw=a, meta=m)
def buildings(cx, cz, R):
    a, m = load('public/world/buildings.bin'); mt = json.load(open('public/world/meta.json')); C = mt['chunk']; q = 1 / m['q']; out = []
    for c in range(len(a['chunk']) - 1):
        ox = mt['x0'] + (c % mt['ncx'] + .5) * C; oz = mt['z0'] + (c // mt['ncx'] + .5) * C
        if abs(ox - cx) > R + C or abs(oz - cz) > R + C: continue
        for i in range(a['chunk'][c], a['chunk'][c + 1]): p = a['pts'][a['ps'][i] * 2:a['ps'][i + 1] * 2].reshape(-1, 2) * q + (ox, oz); out.append((p, int(a['kind'][i]), int(i)))
    return out
