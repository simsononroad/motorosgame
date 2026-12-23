import pickle, sys, numpy as np, shapely
from shapely import STRtree
sys.path.insert(0, 'tools/world')
from common import *; from roads import CLS, CI
r = pickle.load(open(os.path.join(CACHE, 'roads.pkl'), 'rb'))
X, Z, H, V, SA, CH, at, co = r['X'], r['Z'], r['H'], r['V'], r['SA'], r['CH'], r['atab'], r['chain_of']
N = len(X); last = np.zeros(N, bool); last[CH[:, 0] + CH[:, 1] - 1] = True; s = np.nonzero(~last)[0]
L = np.maximum(np.hypot(X[s+1]-X[s], Z[s+1]-Z[s]), .3); g = np.abs(H[s+1]-H[s]) / L
c = np.array([a['c'] for a in at])[SA[s]]; ly = np.array([a['ly'] for a in at])[SA[s]]
o = np.argsort(-g)
print('legmeredekebb közúti szakaszok:')
k = 0
for i in o:
    if c[i] in (10, 11, 12, 17): continue
    a = at[SA[s[i]]]; print(f"  {CLS[c[i]]:12s} {g[i]*100:6.1f}% L={L[i]:.1f} dh={H[s[i]+1]-H[s[i]]:.2f} ({X[s[i]]:.0f},{Z[s[i]]:.0f}) {a['name']} ly{a['ly']}"); k += 1
    if k > 14: break
for cn in ('secondary', 'residential', 'unclassified', 'tertiary', 'service', 'ramp', 'trunk'):
    m = c == CI[cn]; print(cn, 'szakasz >12%:', int((g[m] > .12).sum()), '/', int(m.sum()))
ln = shapely.linestrings(np.stack([np.stack([X[s], Z[s]], 1), np.stack([X[s+1], Z[s+1]], 1)], 1)); t = STRtree(ln)
b = np.nonzero(ly != 0)[0]; q = t.query(ln[b], predicate='intersects'); seen = 0
print('hiányos keresztezések:')
for i, j in zip(b[q[0]], q[1]):
    if ly[i] <= ly[j] or {V[s[i]], V[s[i]+1]} & {V[s[j]], V[s[j]+1]}: continue
    d = (H[s[i]] + H[s[i]+1]) / 2 - (H[s[j]] + H[s[j]+1]) / 2
    if d < 2.2 or (d < 4.5 and c[j] not in (10, 11, 12, 17)):
        a, e = at[SA[s[i]]], at[SA[s[j]]]
        print(f"  dh={d:.2f} fent {CLS[c[i]]} '{a['name'] or a['ref']}' br{a['br']} ly{a['ly']} / lent {CLS[c[j]]} '{e['name'] or e['ref']}' tu{e['tu']} ly{e['ly']} ({X[s[i]]:.0f},{Z[s[i]]:.0f})"); seen += 1
print(seen)
