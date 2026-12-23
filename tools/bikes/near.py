"""near.py <motor> s h w [sugár] – mely alkatrészek vannak egy pont közelében (hibakeresés)"""
import sys, importlib, numpy as np
import kit
B = importlib.import_module(sys.argv[1]).build(0); q = np.array(list(map(float, sys.argv[2:5]))); R = float(sys.argv[5]) if len(sys.argv) > 5 else 8
for k, L in B.g.items():
    for i, p in enumerate(L):
        V, F = p[0], p[5]; T = V[F]; c = T.mean(1); d = np.linalg.norm(c - q, axis=1); a, b, e = T[:, 0], T[:, 1], T[:, 2]; n = np.cross(b - a, e - a); ln = np.linalg.norm(n, axis=1) + 1e-9; h = np.abs(((q - a) * n).sum(1)) / ln; mn, mx = T.min(1) - R, T.max(1) + R
        ok = (h < R) & ((q >= mn) & (q <= mx)).all(1)
        if ok.any(): print(k, i, 'háromszög', len(F), 'befoglaló', V.min(0).round().tolist(), V.max(0).round().tolist(), 'szín', p[3][F[ok][0][0]][:3].tolist() if hasattr(p[3], 'tolist') else p[3])
