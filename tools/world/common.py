"""Közös segédek a világ sütéséhez: koordináták, OSM betöltés, DEM, bináris csomagformátum."""
import gzip, json, math, os, pickle, glob
import numpy as np
from PIL import Image

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
DATA = os.path.join(ROOT, 'tools', 'data')
OUT = os.environ.get('MOTO_OUT', os.path.join(ROOT, 'public', 'world'))      # félkész térkép: MOTO_OUT=.cache/world/uj-terkep, így a játék alatt a működő változat marad
CACHE = os.environ.get('MOTO_CACHE', os.path.join(ROOT, '.cache', 'world'))
os.makedirs(CACHE, exist_ok=True); os.makedirs(OUT, exist_ok=True)

LAT0, LON0 = 47.4893, 19.3417
KX = 111319.49 * math.cos(math.radians(LAT0))
KZ = 111195.0
CHUNK = 256
X0, Z0 = -8192, -8704          # világ bal felső sarka
NCX, NCZ = 68, 70              # chunkok száma
X1, Z1 = X0 + NCX * CHUNK, Z0 + NCZ * CHUNK

class _Sorban:
    """párhuzamos medence helyett sorban számol (Windowson ott, ahol a munka nem adható át másik folyamatnak)"""
    def __enter__(s): return s
    def __exit__(s, *a): return False
    def map(s, f, it, chunksize=1): return [f(q) for q in it]
    def imap(s, f, it, chunksize=1): return map(f, it)
    imap_unordered = imap

def Pool(n, init=None, args=()):
    """Linuxon fork: a gyerekek öröklik a globális változókat. Windowson nincs fork: minden folyamat az init függvénnyel tölti be ugyanazt; init nélkül sorban számol."""
    from multiprocessing import get_context
    if os.name != 'nt': return get_context('fork').Pool(n)
    return get_context('spawn').Pool(max(1, min(n, (os.cpu_count() or 4) - 2)), init, args) if init else _Sorban()

def to_xz(lon, lat):
    return (lon - LON0) * KX, -(lat - LAT0) * KZ

def to_lonlat(x, z):
    return LON0 + x / KX, LAT0 - z / KZ

def load_osm():
    p = os.path.join(CACHE, 'osm.pkl')
    src = os.path.join(DATA, 'osm_raw.json.gz')
    if os.path.exists(p) and os.path.getmtime(p) > os.path.getmtime(src):
        return pickle.load(open(p, 'rb'))
    E = json.load(gzip.open(src, 'rt', encoding='utf-8'))['elements']
    nodes, ntags, ways, rels = {}, {}, {}, []
    for e in E:
        if e['type'] == 'node':
            nodes[e['id']] = to_xz(e['lon'], e['lat'])
            if e.get('tags'):
                ntags[e['id']] = e['tags']
        elif e['type'] == 'way':
            old = ways.get(e['id'])
            if old is None or (not old[1] and e.get('tags')):
                ways[e['id']] = (e['nodes'], e.get('tags', {}))
        else:
            rels.append((e['id'], e['members'], e.get('tags', {})))
    r = (nodes, ntags, ways, rels)
    pickle.dump(r, open(p, 'wb'), protocol=4)
    return r

def gauss(a, sigma):
    """Szeparábilis Gauss-simítás numpy-val (nincs scipy)."""
    r = max(1, int(sigma * 3 + 0.5)); k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2); k /= k.sum()
    b = np.pad(a, ((r, r), (0, 0)), mode='edge')
    o = np.zeros_like(a, dtype=np.float64)
    for i, w in enumerate(k): o += w * b[i:i + a.shape[0]]
    b = np.pad(o, ((0, 0), (r, r)), mode='edge'); o2 = np.zeros_like(o)
    for i, w in enumerate(k): o2 += w * b[:, i:i + a.shape[1]]
    return o2

DEM_STEP = 20.0
DEM_X0, DEM_Z0, DEM_X1, DEM_Z1 = X0 - 1400, Z0 - 1400, X1 + 1400, Z1 + 1400

def build_dem():
    p = os.path.join(CACHE, 'dem.npz')
    if os.path.exists(p):
        d = np.load(p); return d['h']
    z = 13; n = 2 ** z; tiles = {}
    for f in glob.glob(os.path.join(DATA, 'dem', '13_*.png')):
        _, x, y = os.path.basename(f)[:-4].split('_'); tiles[int(x), int(y)] = f
    xs = sorted({k[0] for k in tiles}); ys = sorted({k[1] for k in tiles})
    big = np.zeros((len(ys) * 256, len(xs) * 256), np.float64)
    for (x, y), f in tiles.items():
        a = np.asarray(Image.open(f).convert('RGB')).astype(np.float64)
        h = a[..., 0] * 256 + a[..., 1] + a[..., 2] / 256 - 32768
        big[(y - ys[0]) * 256:(y - ys[0] + 1) * 256, (x - xs[0]) * 256:(x - xs[0] + 1) * 256] = h
    gx = np.arange(DEM_X0, DEM_X1 + 1, DEM_STEP); gz = np.arange(DEM_Z0, DEM_Z1 + 1, DEM_STEP)
    lon = LON0 + gx / KX; lat = LAT0 - gz / KZ
    px = ((lon + 180) / 360 * n - xs[0]) * 256 - 0.5
    py = ((1 - np.arcsinh(np.tan(np.radians(lat))) / math.pi) / 2 * n - ys[0]) * 256 - 0.5
    px = np.clip(px, 0, big.shape[1] - 1.001); py = np.clip(py, 0, big.shape[0] - 1.001)
    ix = px.astype(int); iy = py.astype(int); fx = px - ix; fy = (py - iy)[:, None]
    A = big[np.ix_(iy, ix)]; B = big[np.ix_(iy, ix + 1)]; C = big[np.ix_(iy + 1, ix)]; D = big[np.ix_(iy + 1, ix + 1)]
    h = (A * (1 - fx) + B * fx) * (1 - fy) + (C * (1 - fx) + D * fx) * fy
    h = gauss(h, float(os.environ.get('MOTO_DEMS', 0.7)))            # ~14 m: a forrás eleve sima, erősebb szűrés ellapítja a domboldalakat
    np.savez_compressed(p, h=h.astype(np.float32))
    return h.astype(np.float32)

class Dem:
    def __init__(self): self.h = build_dem()
    def at(self, x, z):
        x = np.asarray(x, np.float64); z = np.asarray(z, np.float64)
        fx = np.clip((x - DEM_X0) / DEM_STEP, 0, self.h.shape[1] - 1.001); fz = np.clip((z - DEM_Z0) / DEM_STEP, 0, self.h.shape[0] - 1.001)
        ix = fx.astype(int); iz = fz.astype(int); a = fx - ix; b = fz - iz; H = self.h
        return (H[iz, ix] * (1 - a) + H[iz, ix + 1] * a) * (1 - b) + (H[iz + 1, ix] * (1 - a) + H[iz + 1, ix + 1] * a) * b

def write_bundle(name, arrays, meta=None, quiet=False):
    """gzip: [u32 fejléc hossz][JSON fejléc][igazított tömbök]. A .bin kiterjesztés miatt a szerver nem tömöríti újra."""
    items, blob, off = [], [], 0
    for k, a in arrays.items():
        a = np.ascontiguousarray(a)
        pad = (-off) % 8
        if pad: blob.append(b'\0' * pad); off += pad
        b = a.tobytes(); items.append({'n': k, 't': a.dtype.name, 'o': off, 'l': int(a.size)})
        blob.append(b); off += len(b)
    head = json.dumps({'arrays': items, 'meta': meta or {}}, ensure_ascii=False).encode('utf-8')
    head += b' ' * ((-(len(head) + 4)) % 8)
    raw = len(head).to_bytes(4, 'little') + head + b''.join(blob)
    p = os.path.join(OUT, name + '.bin')
    with open(p, 'wb') as f: f.write(gzip.compress(raw, 9, mtime=0))
    if not quiet: print(f'  {name}.bin {os.path.getsize(p)/1e6:.2f} MB (nyers {len(raw)/1e6:.1f} MB)')
    return os.path.getsize(p)

def h32(*v):
    """Determinisztikus hash 0..1"""
    x = 2166136261
    for a in v:
        x = ((x ^ (int(a) & 0xffffffff)) * 16777619) & 0xffffffff
    x ^= x >> 15; x = (x * 2246822519) & 0xffffffff; x ^= x >> 13
    return x / 4294967296.0
