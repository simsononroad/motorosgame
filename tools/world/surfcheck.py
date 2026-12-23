"""a kisütött útfelület ellenőrzése csempénként, párhuzamosan: meredek háromszögek, hibás indexek.  surfcheck.py [hány hely]"""
import sys, gzip, json, glob, numpy as np
from multiprocessing import get_context; Pool = get_context("fork").Pool      # a Python 3.14 alapja (forkserver) nem örökli a globális változókat
sys.path.insert(0, 'tools/world'); from common import *
def load(p):
    r = gzip.open(p).read(); n = int.from_bytes(r[:4], 'little'); h = json.loads(r[4:4 + n]); b = 4 + n; return {a['n']: np.frombuffer(r, a['t'], a['l'], b + a['o']) for a in h['arrays']}
def mesh(p):
    tx, tz = map(int, os.path.basename(p)[:-4].split('_')); D = load(p); ga = D['ga'].reshape(-1, 13); ch = np.repeat(np.arange(16), np.diff(D['gs']).astype(int)); vo = np.concatenate([[0], np.cumsum(D['gv'])]).astype(np.int64); vg = np.repeat(np.arange(len(ga)), D['gv']); tg = np.repeat(np.arange(len(ga)), D['gt']); c = ch[vg]
    P = np.stack([X0 + (tx * 4 + c % 4) * CHUNK + D['vx'] / 100, D['by'][c] + D['vy'] / 400, Z0 + (tz * 4 + c // 4) * CHUNK + D['vz'] / 100], 1); t = D['t'].reshape(-1, 3).astype(np.int64); assert (t < D['gv'][tg][:, None]).all(), p
    return P, t + vo[tg][:, None].astype(np.int64), ga[tg], D
def one(p):
    P, t, g, D = mesh(p); a, b, c = P[t[:, 0]], P[t[:, 1]], P[t[:, 2]]; n = np.cross(b - a, c - a); pl = np.abs(n[:, 1]) / 2; sl = np.hypot(n[:, 0], n[:, 2]) / np.maximum(1e-9, np.abs(n[:, 1])); m = (sl > .45) & (pl > .05)
    return len(t), float((n[:, 1] > 0).sum()), pl.sum(), [float(pl[(sl > l) & (pl > .02)].sum()) for l in (.15, .25, .4, .7, 1.5)], np.concatenate([((a + b + c) / 3)[m][:, [0, 2]], pl[m][:, None], sl[m][:, None], g[m][:, [0, 1, 12]], P[t[m]][:, :, 1]], 1)
if __name__ == '__main__':
    with Pool(8) as pool: R = pool.map(one, glob.glob(os.path.join(OUT, 'surf', '*.bin')))
    print('háromszög', sum(r[0] for r in R), 'felfelé néz', sum(r[1] for r in R) / sum(r[0] for r in R), 'terület ha', round(sum(r[2] for r in R) / 1e4, 1)); print('m2 meredekebb mint .15 .25 .4 .7 1.5:', np.round(np.sum([r[3] for r in R], 0), 1))
    B = np.concatenate([r[4] for r in R]); print('ebből burkolt út m2', round(B[B[:, 4] < 5, 2].sum(), 1), 'földút', round(B[B[:, 4] >= 5, 2].sum(), 1)); B = B[B[:, 4] < 5]; cell = np.round(B[:, :2] / 20).astype(int); u, inv = np.unique(cell, axis=0, return_inverse=True); inv = inv.ravel(); w = np.bincount(inv, B[:, 2]); print('gyanús helyek', len(u))
    for q in np.argsort(-w)[:int(sys.argv[1]) if len(sys.argv) > 1 else 25]: j = np.nonzero(inv == q)[0]; k = j[np.argmax(B[j, 2])]; print((u[q] * 20).tolist(), 'm2', round(w[q], 1), 'lejtés', round(B[k, 3], 2), 'réteg/jel/uv', B[k, 4:7].astype(int).tolist(), 'y', B[k, 7:].round(2).tolist())
