"""Motorépítő eszköztár: minden méret mm-ben, (s,h,w) = előre a hátsó tengelytől, magasság, oldalirány (+ = bal).
A játékban x=w, y=h, z=s. Burkolatok: oldalnézeti körvonal + mélységfelület; csövek, forgástestek, lemezek, loftok."""
import bpy, math, json, gzip, os, sys, numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
from contextlib import contextmanager
A = np.array; pi = math.pi; bpy.ops.wm.read_factory_settings(use_empty=True)
# név: (sRGB, fémesség, érdesség, szemcse, különleges: 1 fényszóró 2 hátsó 3 féklámpa 4 bal index 5 jobb index 6 nappali fény 7 karbon 8 műszer háttér)
MATS = dict(black=((71, 71, 75), 0, .5, .5, 0), blackg=((42, 42, 46), 0, .2, 0, 0), dark=((88, 89, 93), 0, .6, .6, 0), grey=((98, 101, 105), 0, .5, .3, 0), silver=((176, 179, 183), .55, .36, .1, 0),
    engine=((86, 85, 86), .3, .46, .8, 0), engsil=((152, 152, 150), .7, .42, .8, 0), alu=((198, 200, 203), .95, .3, .15, 0), alud=((122, 124, 128), .9, .38, .3, 0), steel=((196, 197, 200), .85, .3, .05, 0), chrome=((228, 228, 230), 1, .06, 0, 0),
    inox=((176, 168, 158), 1, .28, .05, 0), inoxb=((140, 112, 92), 1, .33, .05, 0), titan=((150, 140, 136), 1, .3, .05, 0), gold=((200, 152, 58), .95, .28, .05, 0), rimgold=((190, 160, 102), .9, .34, .1, 0), bronze=((120, 84, 52), .9, .4, .2, 0),
    rubber=((58, 58, 60), 0, .86, .6, 0), tyre=((62, 62, 64), 0, .9, .8, 0), seat=((68, 68, 73), 0, .78, .9, 9), frame=((68, 68, 72), .1, .4, .2, 11), red=((186, 18, 20), 0, .34, 0, 0), white=((232, 232, 230), 0, .32, 0, 0), blue=((24, 60, 150), 0, .34, 0, 0), yellow=((236, 190, 20), 0, .4, 0, 0), green=((60, 170, 40), 0, .34, 0, 0), orange=((236, 96, 16), 0, .36, 0, 0),
    disc=((206, 207, 210), .8, .3, .05, 0), chain=((160, 148, 126), .8, .42, .2, 0), rad=((62, 62, 66), .4, .62, .3, 0), carbon=((30, 30, 32), 0, .24, 0, 7), refl=((210, 214, 220), 1, .1, 0, 0), lampin=((44, 45, 49), .4, .25, 0, 0),
    head=((235, 240, 250), 0, .2, 0, 1), drl=((235, 240, 250), 0, .2, 0, 6), tail=((160, 8, 8), 0, .16, 0, 2), brake=((160, 8, 8), 0, .16, 0, 3), indl=((224, 110, 10), 0, .2, 0, 4), indr=((224, 110, 10), 0, .2, 0, 5), plate=((236, 236, 232), 0, .5, 0, 0), dashb=((10, 10, 12), 0, .25, 0, 8))
class Bike:
    def __init__(b, id, wb, rf, rr, rect, lod=0):
        b.id, b.wb, b.rf, b.rr, b.rect, b.lod, b.g, b.meta = id, wb, rf, rr, rect, lod, {}, {}; b.T = [np.eye(4)]; b.node = 'body'; b.mats = dict(MATS); b.q = .5 if lod else 1.; b.persp = None; b.rw = None
B = None
def use(b): global B; B = b; return b
@contextmanager
def node(n): o = B.node; B.node = n; yield; B.node = o
@contextmanager
def at(p=(0, 0, 0), rs=0, rh=0, rw=0, sc=1.):
    """helyi rendszer: eltolás (s,h,w), forgatás a tengelyek körül (fok); rw: oldalnézeti forgatás (s->h)"""
    M = np.eye(4); M[:3, 3] = p; a, c, d = [math.radians(v) for v in (rs, rh, rw)]
    Rw = A([[math.cos(d), -math.sin(d), 0], [math.sin(d), math.cos(d), 0], [0, 0, 1]]); Rh = A([[math.cos(c), 0, math.sin(c)], [0, 1, 0], [-math.sin(c), 0, math.cos(c)]]); Rs = A([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    sc3 = sc if hasattr(sc, '__len__') else (sc, sc, sc); M[:3, :3] = Rw @ Rh @ Rs @ np.diag(sc3); B.T.append(B.T[-1] @ M); yield; B.T.pop()
@contextmanager
def photo(cs=0, ch=0, D=1e9, k=1., s0=0., h0=0.):
    """a benne megadott pontok oldalnézeti fotóról leolvasott (perspektivikus) értékek: a közelebbi (|w|) részek nagyítását visszaszámolja"""
    o = B.persp; B.persp = (cs, ch, D, k, s0, h0); yield; B.persp = o
@contextmanager
def rigid(w):
    """merev alkatrész: a perspektíva-visszaszámolás egységesen a w távolságban történik (nem törik meg a középsíkon)"""
    o = B.rw
    if o is None: B.rw = abs(w)
    yield; B.rw = o
def warp(V):
    if not B.persp: return V
    cs, ch, D, k, s0, h0 = B.persp; W = np.sqrt(V[:, 2] ** 2 + 1600.) - 40 if B.rw is None else B.rw; f = 1 - W / D; return np.c_[cs + (s0 + k * V[:, 0] - cs) * f, ch + (h0 + k * V[:, 1] - ch) * f, V[:, 2]]
def mat(m):
    if isinstance(m, tuple): return (m[1],) + tuple(B.mats[m[0]][1:]) if len(m) == 2 else m
    return B.mats[m]
def acc(m, k): c = mat(m); return tuple(c[:4]) + (k,)
def rim(m): return acc(m, 10)
def tint(m, c): return (c,) + tuple(mat(m)[1:])
def smooth(V, F, deg=38):
    """élsimítás szögküszöbbel -> (V', N', F')"""
    fn = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); ar = np.linalg.norm(fn, axis=1); ok = ar > 1e-9; F, fn, ar = F[ok], fn[ok], ar[ok]; un = fn / ar[:, None]
    cv = F.reshape(-1); cf = np.repeat(np.arange(len(F)), 3); o = np.argsort(cv, kind='stable'); cv, cf2, ci = cv[o], cf[o], o; N = np.zeros((len(F) * 3, 3)); st = np.flatnonzero(np.r_[True, cv[1:] != cv[:-1]]); cnt = np.diff(np.r_[st, len(cv)]); c = math.cos(math.radians(deg))
    for k in np.unique(cnt): s = st[cnt == k]; I = s[:, None] + np.arange(k); f = cf2[I]; u = un[f]; w = fn[f]; m = np.einsum('aic,ajc->aij', u, u) >= c; N[ci[I]] = np.einsum('aij,ajc->aic', m.astype(float), w)
    N /= np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None]; key = np.c_[F.reshape(-1), np.round(N * 50).astype(int)]; _, i, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); j = F.reshape(-1)[i]; return V[j], N[i], inv.reshape(-1, 3), j
def side_uv(V, right):
    s0, s1, h0, h1 = B.rect; u = (V[:, 0] - s0) / (s1 - s0); v = (h1 - V[:, 1]) / (h1 - h0) * .42; return np.c_[u, v] if right else np.c_[1 - u, v + .42]
def top_uv(V): s0, s1, h0, h1 = B.rect; return np.c_[(V[:, 0] - s0) / (s1 - s0), .845 + np.clip((V[:, 2] + 300) / 600, 0, 1) * .15]
def add(V, F, m='black', N=None, deg=38, uv=None, proj='side', group=None, orient=False, mirror=False, ao=None):
    if getattr(B, 'cw', 0): # a középvonalnál összezárt fél-héjak: a pici eltérés a síkra húzva
        V = np.array(V, float); k = np.abs(V[:, 2]) < B.cw; V[k, 2] = 0
        if N is not None: N = np.array(N, float); N[k, 2] = 0; N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
    V = np.asarray(V, float); F = np.asarray(F, int)
    if len(F) == 0: return
    T = B.T[-1]; V = V @ T[:3, :3].T + T[:3, 3]; fl = np.linalg.det(T[:3, :3]) < 0
    if N is not None: N = N @ np.linalg.inv(T[:3, :3]); N /= np.maximum(np.linalg.norm(N, axis=1), 1e-9)[:, None]
    if fl: F = F[:, ::-1]
    if orient:
        c = V.mean(0); vol = np.einsum('ij,ij->', V[F[:, 0]] - c, np.cross(V[F[:, 1]] - c, V[F[:, 2]] - c))
        if vol < 0: F = F[:, ::-1]
    if N is None: V, N, F, j = smooth(V, F, deg); uv = None if uv is None else uv[j]
    paint = m == 'paint'; group = group or ('paint' if paint else 'std')
    if uv is None:
        if paint and proj == 'side':
            R = V[:, 2] < 0; uv = np.where(R[:, None], side_uv(V, True), side_uv(V, False))
            mix = R[F].any(1) & ~R[F].all(1)
            if mix.any(): # középen átnyúló háromszögek: külön csúcsok
                tr = F[mix].reshape(-1); rm = np.repeat(V[F[mix]][:, :, 2].mean(1) < 0, 3); n0 = len(V); V2 = V[tr]; uv = np.r_[uv, np.where(rm[:, None], side_uv(V2, True), side_uv(V2, False))]; F = np.r_[F[~mix], (n0 + np.arange(len(tr))).reshape(-1, 3)]; V = np.r_[V, V2]; N = np.r_[N, N[tr]]
        elif paint: uv = top_uv(V)
        else: uv = np.zeros((len(V), 2))
    V = warp(V)
    c = ((255, 255, 255), 0, .3, 0, 0) if paint else mat(m) if group in ('std',) else ((255, 255, 255), 0, .1, 0, 0) if not isinstance(m, tuple) else mat(m)
    col = np.tile(A(list(c[0]) + [255], float), (len(V), 1)); mr = np.tile(A([c[1] * 255, c[2] * 255, c[3] * 255, c[4]], float), (len(V), 1)); B.g.setdefault((B.node, group), []).append((V, N, uv, col, mr, F))
    if mirror: V2 = V * [1, 1, -1]; N2 = N * [1, 1, -1]; uv2 = uv if not paint else np.where((V2[:, 2] < 0)[:, None], side_uv(V2, True), side_uv(V2, False)) if proj == 'side' else top_uv(V2); B.g[(B.node, group)].append((V2, N2, uv2, col.copy(), mr.copy(), F[:, ::-1]))
# ------------------------------------------------------------------ görbék
def crom(P, n=None, step=None, closed=False):
    P = np.asarray(P, float); k = len(P)
    if k < 2: return P
    if k == 2 and not closed: L = np.linalg.norm(P[1] - P[0]); n = n or max(1, int(math.ceil(L / step))); t = np.linspace(0, 1, n + 1)[:, None]; return P[0] * (1 - t) + P[1] * t
    Q = np.r_[P[-1:], P, P[:2]] if closed else np.r_[2 * P[:1] - P[1:2], P, 2 * P[-1:] - P[-2:-1]]; out = []; m = k if closed else k - 1
    d = np.maximum(np.linalg.norm(np.diff(Q, axis=0), axis=1), 1e-6) ** .5
    for i in range(m):
        p0, p1, p2, p3 = Q[i:i + 4]; t0 = 0; t1 = d[i]; t2 = t1 + d[i + 1]; t3 = t2 + d[i + 2]; L = d[i + 1] ** 2; c = n if n else max(1, int(math.ceil(L / step))); t = (t1 + (t2 - t1) * np.arange(c) / c)[:, None]
        a1 = (t1 - t) / t1 * p0 + t / t1 * p1; a2 = (t2 - t) / (t2 - t1) * p1 + (t - t1) / (t2 - t1) * p2; a3 = (t3 - t) / (t3 - t2) * p2 + (t - t2) / (t3 - t2) * p3; b1 = (t2 - t) / t2 * a1 + t / t2 * a2; b2 = (t3 - t) / (t3 - t1) * a2 + (t - t1) / (t3 - t1) * a3; out.append((t2 - t) / (t2 - t1) * b1 + (t - t1) / (t2 - t1) * b2)
    o = np.concatenate(out); return o if closed else np.r_[o, P[-1:]]
def outline(pts, step=8., closed=True):
    """(x,y) sima pont, (x,y,0) éles sarok, (x,y,r) r sugarú lekerekítés"""
    P = []; n = len(pts)
    for i, p in enumerate(pts): # sarok lekerekítések
        if len(p) > 2 and p[2] > 0 and (closed or 0 < i < n - 1):
            a, c, r = A(pts[i - 1][:2], float), A(pts[(i + 1) % n][:2], float), p[2]; q = A(p[:2], float); u, v = a - q, c - q; lu, lv = np.linalg.norm(u), np.linalg.norm(v); u /= lu; v /= lv; ang = math.acos(max(-1, min(1, u @ v))); t = min(r / max(math.tan(ang / 2), .05), lu * .45, lv * .45); A0, C0 = q + u * t, q + v * t; k = 3
            P.append((*A0, 0)); [P.append((*((1 - x) ** 2 * A0 + 2 * x * (1 - x) * q + x * x * C0), 1)) for x in np.linspace(0, 1, k + 2)[1:-1]]; P.append((*C0, 0))
        else: P.append((p[0], p[1], 0 if len(p) > 2 else 1))
    cr = [i for i, p in enumerate(P) if p[2] == 0]; X = A([p[:2] for p in P], float)
    if not closed: cr = sorted(set([0, len(P) - 1] + cr)); return np.concatenate([crom(X[a:b + 1], step=step)[:-1] for a, b in zip(cr, cr[1:])] + [X[-1:]])
    if not cr: return crom(X, step=step, closed=True)
    X = np.roll(X, -cr[0], 0); cr = [c - cr[0] for c in cr] + [len(X)]; X = np.r_[X, X[:1]]; return np.concatenate([crom(X[a:b + 1], step=step)[:-1] for a, b in zip(cr, cr[1:])])
class TPS:
    def __init__(f, c, lam=1e-4):
        c = np.asarray(c, float); f.m = c[:, :2].mean(0); f.k = 300.; f.n = len(c)
        if f.n < 4: X = np.c_[np.ones(f.n), (c[:, :2] - f.m) / f.k]; f.a = np.linalg.lstsq(X, c[:, 2], rcond=None)[0]; f.w = None; return
        X = (c[:, :2] - f.m) / f.k; f.X = X; n = f.n; K = f.phi(np.linalg.norm(X[:, None] - X[None], axis=2)) + np.eye(n) * lam; Q = np.c_[np.ones(n), X]; M = np.zeros((n + 3, n + 3)); M[:n, :n] = K; M[:n, n:] = Q; M[n:, :n] = Q.T; s = np.linalg.solve(M, np.r_[c[:, 2], 0, 0, 0]); f.w, f.a = s[:n], s[n:]
    @staticmethod
    def phi(r): return np.where(r > 1e-9, r * r * np.log(np.maximum(r, 1e-9)), 0)
    def __call__(f, s, h):
        x = (np.c_[np.ravel(s), np.ravel(h)] - f.m) / f.k; o = f.a[0] + x @ f.a[1:]
        if f.w is not None: o = o + f.phi(np.linalg.norm(x[:, None] - f.X[None], axis=2)) @ f.w
        return o.reshape(np.shape(s))
class TPS3(TPS):
    """r^3 magú, simító felület: a görbülete is folytonos, ezért a tükröződés nem hullámzik a mérési pontoknál"""
    @staticmethod
    def phi(r): return r ** 3
def pdist(P, L):
    """előjeles távolság törött vonaltól (bal oldal +)"""
    L = np.asarray(L, float); best = np.full(len(P), 1e9); sg = np.ones(len(P))
    for a, b in zip(L, L[1:]): d = b - a; t = np.clip(((P - a) @ d) / (d @ d + 1e-9), 0, 1); q = P - a - t[:, None] * d; r = np.linalg.norm(q, axis=1); s = np.sign(d[0] * q[:, 1] - d[1] * q[:, 0]); m = r < best; best[m] = r[m]; sg[m] = s[m]
    return best * sg
OLD5 = ('transalp', 'nx500', 'r7', 's1000rr', 'varadero125')
def foldline(L):
    """élhajtás vonala; a két végén egyenesen tovább (különben a vonal végén ugrana a felület)"""
    Q = outline([tuple(p) for p in L], 12, False)
    if B.id in OLD5: return Q
    u = lambda d: d / max(np.linalg.norm(d), 1e-9) * 500; return np.r_[[Q[0] + u(Q[0] - Q[1])], Q, [Q[-1] + u(Q[-1] - Q[-2])]]
def depthfn(ctrl, folds=()):
    F = [(foldline(L), kl, kr, r) for L, kl, kr, r in folds]
    def fo(s, h):
        o = 0.
        for L, kl, kr, r in F: d = pdist(np.c_[np.ravel(s), np.ravel(h)], L).reshape(np.shape(s)); so = lambda x: .5 * (x + np.sqrt(x * x + r * r)) - r / 2; o = o + kl * so(d) + kr * so(-d)
        return o
    if folds and not callable(ctrl) and not np.isscalar(ctrl) and B.id not in OLD5: C = np.array(ctrl, float); C[:, 2] -= fo(C[:, 0], C[:, 1]); ctrl = C # a mért pontokon az élhajtással együtt is pontosan átmegy
    f = ctrl if callable(ctrl) else (lambda s, h, c=float(ctrl): np.full(np.shape(s), c)) if np.isscalar(ctrl) else TPS(ctrl)
    def g(s, h): return f(s, h) + fo(s, h)
    return g
def tri2d(loops, res=None):
    """zárt hurkok (első a külső) háromszögelése, belső rácspontokkal"""
    V = np.concatenate(loops); E = []; Fa = []; k = 0
    for L in loops: n = len(L); E += [(k + i, k + (i + 1) % n) for i in range(n)]; Fa.append(list(range(k, k + n))); k += n
    if res:
        lo, hi = loops[0].min(0), loops[0].max(0); dy = res * .866; ys = np.arange(lo[1] + dy * .5, hi[1], dy); G = np.concatenate([np.c_[np.arange(lo[0] + (res * .5 if j % 2 else 0), hi[0], res), np.full(len(np.arange(lo[0] + (res * .5 if j % 2 else 0), hi[0], res)), y)] for j, y in enumerate(ys)]) if len(ys) else np.zeros((0, 2))
        if len(G):
            ins = np.zeros(len(G), bool); dm = np.full(len(G), 1e9)
            for L in loops:
                a, b = L, np.roll(L, -1, 0)
                for p, q in zip(a, b): c = ((p[1] > G[:, 1]) != (q[1] > G[:, 1])); x = (q[0] - p[0]) * (G[:, 1] - p[1]) / ((q[1] - p[1]) or 1e-9) + p[0]; ins ^= c & (G[:, 0] < x); d = q - p; t = np.clip(((G - p) @ d) / (d @ d + 1e-9), 0, 1); dm = np.minimum(dm, np.linalg.norm(G - p - t[:, None] * d, axis=1))
            V = np.r_[V, G[ins & (dm > res * .42)]]
    r = delaunay_2d_cdt([Vector(p) for p in V.tolist()], [], Fa, 3, 1e-5); X = A([tuple(p) for p in r[0]], float).reshape(-1, 2); F = A([(f[0], f[i], f[i + 1]) for f in r[2] for i in range(1, len(f) - 1)], int).reshape(-1, 3); a = np.cross(np.c_[X[F[:, 1]] - X[F[:, 0]], np.zeros(len(F))], np.c_[X[F[:, 2]] - X[F[:, 0]], np.zeros(len(F))])[:, 2]; F[a < 0] = F[a < 0][:, ::-1]; return X, F
def area(L): x, y = L[:, 0], L[:, 1]; return .5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))
def sheet(loops, g, m, t, r, sides, res, back, proj='side', E=None):
    """lemez a (a,b) síkon g(P) mélységgel, legömbölyített peremmel és hátlappal; E: a nézeti bázis (sorok: e1, e2, kifelé) – None = oldalnézet"""
    loops = [L if (area(L) > 0) == (i == 0) else L[::-1] for i, L in enumerate(loops)]; X, F = tri2d(loops, res); e = 1.
    def nor(P): gs = (g(P + [e, 0]) - g(P - [e, 0])) / (2 * e); gh = (g(P + [0, e]) - g(P - [0, e])) / (2 * e); n = np.c_[-gs, -gh, np.ones(len(P))]; return n / np.linalg.norm(n, axis=1)[:, None]
    w = g(X); N = nor(X); Vo = np.c_[X, w]; parts = [(Vo, N, F, m)]
    th = [0, .5, 1] if not B.lod else [0, 1]
    for L in loops: # legömbölyített perem
        n = len(L); T = np.roll(L, -1, 0) - np.roll(L, 1, 0); T /= np.maximum(np.linalg.norm(T, axis=1), 1e-9)[:, None]; O = np.c_[T[:, 1], -T[:, 0]]; NL = nor(L); wl = g(L); O3 = np.c_[O, np.zeros(n)]; O3 = O3 - NL * np.einsum('ij,ij->i', O3, NL)[:, None]; O3 /= np.maximum(np.linalg.norm(O3, axis=1), 1e-9)[:, None]; P0 = np.c_[L, wl]; R = []; NN = []
        for q in th: a = q * pi / 2; R.append(P0 + O3 * r * math.sin(a) - NL * r * (1 - math.cos(a))); NN.append(NL * math.cos(a) + O3 * math.sin(a))
        R.append(P0 + O3 * r - NL * max(t, r)); NN.append(O3); k = len(R); i = np.arange(n); j = (i + 1) % n; FF = np.concatenate([np.r_[np.c_[a * n + i, (a + 1) * n + i, (a + 1) * n + j], np.c_[a * n + i, (a + 1) * n + j, a * n + j]] for a in range(k - 1)]); parts.append((np.concatenate(R), np.concatenate(NN), FF, m))
    if back and not B.lod: parts.append((Vo - N * t, -N, F[:, ::-1], back))
    for V, N, F_, mm in parts:
        if E is not None: V, N = V @ E, N @ E
        for sd in sides: add(V * [1, 1, sd], F_ if sd > 0 else F_[:, ::-1], mm, N * [1, 1, sd], proj=proj)
def panel(pts, depth, m='paint', t=3., r=2.6, side=0, holes=(), folds=(), res=20., back='black', bs=None, off=0., proj='side'):
    """burkolati idom: körvonal (s,h), mélység w(s,h) pozitív = kifelé; side 0 = mindkét oldal, 1 bal, -1 jobb"""
    bs = (bs or 9.) / B.q; f = depthfn(depth, folds); sheet([outline(pts, bs)] + [outline(h, bs) for h in holes], lambda P: f(P[:, 0], P[:, 1]) + off, m, t, r, (1, -1) if side == 0 else (side,), res / B.q, back, proj)
def basis3(n):
    """nézeti bázis (e1 vízszintes, e2 fölfelé, n kifelé) az (s,h,w) térben"""
    n = A(n, float); n /= np.linalg.norm(n); u = A([0, 1., 0]) if abs(n[1]) < .95 else A([-1., 0, 0]); a = np.cross(u, n); a /= np.linalg.norm(a); return A([a, np.cross(n, a), n])
class Skin:
    """térbeli pontokra feszített idom: a felület átmegy a körvonal (s,h,w[,sarok]) és a belső (s,h,w) pontokon; n = átlagos kifelé irány.
    sym: a körvonal fele (w>=0, a felső középponttól az alsóig), tükrözve; ridge>0: gerinc a középvonalon ekkora lekerekítéssel"""
    def __init__(f, pts, inner=(), n=(0, 0, 1), sym=False, ridge=0., folds=(), lam=4e-4):
        f.E = basis3(n); f.sym, f.ridge = sym, ridge; pts = [tuple(p) for p in pts]
        if sym: full = pts + [(p[0], p[1], -p[2]) + tuple(p[3:]) for p in pts[::-1] if abs(p[2]) > .01]
        else: full = pts
        f.pts = full; C = A([p[:3] for p in (pts if ridge else full)] + [p[:3] for p in inner] + ([(p[0], p[1], -p[2]) for p in inner if abs(p[2]) > .01] if sym and not ridge else []), float) @ f.E.T
        if ridge: C[:, 0] = np.abs(C[:, 0])
        _, i = np.unique(np.round(C[:, :2] / 1.5), axis=0, return_index=True); C = C[i]; f.F = [(outline([tuple((A(p[:3], float) @ f.E.T)[:2]) for p in L], 12, False), kl, kr, r) for L, kl, kr, r in folds]
        C[:, 2] -= f.fold(C[:, 0], C[:, 1]); f.T = TPS3(C, lam)
        if os.environ.get('SKIN'): d = f.T(C[:, 0], C[:, 1]) - C[:, 2]; X = np.c_[C[:, :2], C[:, 2] + f.fold(C[:, 0], C[:, 1])] @ f.E; j = np.argsort(-np.abs(d))[:3]; print(f'  skin {len(C):3d} pont  rms {np.sqrt((d ** 2).mean()):.2f} ', '  '.join(f'{d[i]:+.1f} @ {np.round(X[i]).astype(int).tolist()}' for i in j))
    def fold(f, a, b):
        o = 0.
        for L, kl, kr, r in f.F: d = pdist(np.c_[np.ravel(a), np.ravel(b)], L).reshape(np.shape(a)); so = lambda x: .5 * (x + np.sqrt(x * x + r * r)) - r / 2; o = o + kl * so(d) + kr * so(-d)
        return o
    def d(f, P): a = np.sqrt(P[:, 0] ** 2 + f.ridge ** 2) - f.ridge if f.ridge else P[:, 0]; return f.T(a, P[:, 1]) + f.fold(a, P[:, 1])
    def ab(f, p): return tuple((A(p[:3], float) @ f.E.T)[:2]) + tuple(p[3:])
    def at(f, p, off=0.):
        """a p ponthoz (nézeti irányban) tartozó felületi pont és normális"""
        P = A([f.ab(p)[:2]], float); z = f.d(P)[0]; e = 1.; gs = (f.d(P + [e, 0]) - f.d(P - [e, 0]))[0] / 2; gh = (f.d(P + [0, e]) - f.d(P - [0, e]))[0] / 2; n = A([-gs, -gh, 1.]); n /= np.linalg.norm(n); q = A([*P[0], z]) + n * off; return q @ f.E, n @ f.E
    def build(f, m='paint', t=3., r=2.6, side=0, holes=(), res=16., back='black', bs=9., off=0., proj='side', loop=None):
        bs = bs / B.q; L = [outline([f.ab(p) for p in (loop or f.pts)], bs)] + [outline([f.ab(p) for p in h], bs) for h in holes]; sheet(L, lambda P: f.d(P) + off, m, t, r, (1,) if f.sym else (1, -1) if side == 0 else (side,), res / B.q, back, proj, f.E); return f
def skin(pts, inner=(), n=(0, 0, 1), sym=False, ridge=0., folds=(), lam=4e-4, **k): return Skin(pts, inner, n, sym, ridge, folds, lam).build(**k)
HONDA_ = [([(0, 0), (30, 0), (30, 14), (24, 14), (24, 40), (66, 40), (66, 14), (60, 14), (60, 0), (90, 0), (90, 14), (84, 14), (84, 86), (90, 86), (90, 100), (60, 100), (60, 86), (66, 86), (66, 56), (24, 56), (24, 86), (30, 86), (30, 100), (0, 100), (0, 86), (6, 86), (6, 14), (0, 14)], (), 90),
    ([(0, 0, 38), (94, 0, 38), (94, 100, 38), (0, 100, 38)], [(20, 17, 22), (74, 17, 22), (74, 83, 22), (20, 83, 22)], 94), ([(0, 0), (28, 0), (66, 58), (66, 14), (60, 14), (60, 0), (88, 0), (88, 14), (82, 14), (82, 100), (62, 100), (22, 40), (22, 86), (28, 86), (28, 100), (0, 100), (0, 86), (6, 86), (6, 14), (0, 14)], (), 88),
    ([(0, 0), (56, 0, 30), (92, 0, 40), (92, 100, 40), (56, 100, 30), (0, 100), (0, 86), (6, 86), (6, 14), (0, 14)], [(25, 17), (56, 17, 14), (71, 20, 24), (71, 80, 24), (56, 83, 14), (25, 83)], 92), ([(34, 0), (58, 0), (86, 86), (92, 86), (92, 100), (62, 100), (62, 86), (67, 86), (63, 74), (29, 74), (25, 86), (30, 86), (30, 100), (0, 100), (0, 86), (6, 86)], [(46, 20), (34, 59), (58, 59)], 92)]
def honda(f, p, q, size, m='grey', off=.5, side=1, wd=1.):
    """HONDA felirat az f idomra simítva; p->q a felirat közepén átmenő, előre mutató irány; a bal oldalon is olvasható marad"""
    if B.lod: return
    a, b = A(f.ab(p)[:2]), A(f.ab(q)[:2]); c = (a + b) / 2; u = (b - a) / np.linalg.norm(b - a); v = A([u[1], -u[0]]) if f.sym else A([-u[1], u[0]]); u = u if f.sym else u * -side; k = size / 100.; x = -(456 + 48) / 2
    for o, h, w in HONDA_:
        fix = lambda L: A(outline([(z[0], z[1], z[2]) if len(z) > 2 else (z[0], z[1], 0) for z in L], 14)); T = lambda L: c + u * ((L[:, :1] + x) * k * wd) + v * ((50 - L[:, 1:]) * k); L = [T(fix(o))] + ([T(fix(h))] if len(h) else []); L = [z if (area(z) > 0) == (i == 0) else z[::-1] for i, z in enumerate(L)]; X, F = tri2d(L, 14.)
        z = f.d(X) + off; e = 1.; gs = (f.d(X + [e, 0]) - f.d(X - [e, 0])) / 2; gh = (f.d(X + [0, e]) - f.d(X - [0, e])) / 2; N = np.c_[-gs, -gh, np.ones(len(X))]; N /= np.linalg.norm(N, axis=1)[:, None]; add((np.c_[X, z] @ f.E) * [1, 1, side], F if side > 0 else F[:, ::-1], m, (N @ f.E) * [1, 1, side]); x += w + 12
def facets(f, loop, depth, du=14., dv=14., curve=.35, m='refl', side=1, bs=6., gap=0.):
    """sokszög-tükrös fényszóró-foglalat: f = Skin (keret), loop = körvonal, depth(a,b) = mélység a kereten belül; minden cella külön domború kis tükör"""
    from shapely.geometry import Polygon, box as sbox
    P = Polygon(outline([f.ab(p) for p in loop], bs)).buffer(0); x0, y0, x1, y1 = P.bounds; du, dv = du / B.q, dv / B.q
    for i in range(int((x1 - x0) / du) + 1):
        for j in range(int((y1 - y0) / dv) + 1):
            c = P.intersection(sbox(x0 + i * du, y0 + j * dv, x0 + (i + 1) * du, y0 + (j + 1) * dv).buffer(gap, join_style=2) if gap else sbox(x0 + i * du, y0 + j * dv, x0 + (i + 1) * du, y0 + (j + 1) * dv))
            for q in getattr(c, 'geoms', [c]):
                if q.geom_type != 'Polygon' or q.area < 3: continue
                L = A(q.exterior.coords)[:-1]; L = L if area(L) > 0 else L[::-1]; k = len(L); L = np.r_[L, [L.mean(0)]]; z = depth(L[:, 0], L[:, 1]); a0, b0 = x0 + (i + .5) * du, y0 + (j + .5) * dv; e = 2.; gx = (depth(A([a0 + e]), A([b0])) - depth(A([a0 - e]), A([b0])))[0] / (2 * e); gy = (depth(A([a0]), A([b0 + e])) - depth(A([a0]), A([b0 - e])))[0] / (2 * e)
                n = np.c_[-gx + curve * (L[:, 0] - a0) / du * 2, -gy + curve * (L[:, 1] - b0) / dv * 2, np.ones(k + 1)]; n /= np.linalg.norm(n, axis=1)[:, None]; V = np.c_[L, z] @ f.E; N = n @ f.E; t = np.arange(k); F = np.c_[np.full(k, k), t, (t + 1) % k]; add(V * [1, 1, side], F if side > 0 else F[:, ::-1], m, N * [1, 1, side])
def grid(Q, m='black', cu=False, cv=False, deg=38, caps=(False, False), orient=False, **k):
    """(a,b,3) pontháló -> felület"""
    a, b, _ = Q.shape; V = Q.reshape(-1, 3); i = np.arange(a if cu else a - 1); j = np.arange(b if cv else b - 1); I, J = np.meshgrid(i, j, indexing='ij'); I, J = I.ravel(), J.ravel(); I2, J2 = (I + 1) % a, (J + 1) % b; F = np.r_[np.c_[I * b + J, I2 * b + J, I2 * b + J2], np.c_[I * b + J, I2 * b + J2, I * b + J2]]
    if any(caps):
        for e, on in ((0, caps[0]), (a - 1, caps[1])):
            if on: c = len(V); V = np.r_[V, Q[e].mean(0)[None]]; jj = np.arange(b if cv else b - 1); f = np.c_[np.full(len(jj), c), e * b + jj, e * b + (jj + 1) % b]; F = np.r_[F, f if e else f[:, ::-1]]
    add(V, F, m, deg=deg, orient=orient, **k)
def respl(P, n, closed=False, cr=()):
    """pontsor újramintázása szakaszonként n osztással, törésekkel"""
    if closed and not cr: return crom(P, n=n, closed=True)
    if closed: P = np.roll(P, -cr[0], 0); c = [x - cr[0] for x in cr] + [len(P)]; P = np.r_[P, P[:1]]; return np.concatenate([crom(P[a:b + 1], n=n)[:-1] for a, b in zip(c, c[1:])])
    c = sorted(set([0, len(P) - 1] + [x if x >= 0 else len(P) + x for x in cr])); return np.concatenate([crom(P[a:b + 1], n=n)[:-1] for a, b in zip(c, c[1:])] + [P[-1:]])
def loft(S, m='black', nu=4, nv=4, closed=True, cu=(), cv=(), caps=(True, True), deg=38, **k):
    S = np.asarray(S, float); nu, nv = max(1, round(nu * B.q)), max(1, round(nv * B.q)); Q = A([respl(s, nv, closed, cv) for s in S]); Q = np.stack([respl(Q[:, j], nu, False, cu) for j in range(Q.shape[1])], 1); grid(Q, m, False, closed, deg, caps if closed else (False, False), orient=closed, **k)
def sym(st, m='paint', nu=4, nv=4, cr=(), cu=(), deg=38, caps=(False, False), proj='side', flip=False, **k):
    """szimmetrikus héj: állomások [(s,[(w,h) vagy (w,h,ds),...])], félprofil a középső felső ponttól lefelé"""
    S = []; n = len(st[0][1])
    for s, p in st: h = A([(s + (q[2] if len(q) > 2 else 0), q[1], q[0]) for q in p], float); L = h[::-1] * [1, 1, -1]; S.append(np.r_[L[:-1] if p[0][0] == 0 else L, h] if p[0][0] == 0 else np.r_[L, h])
    c = [n - 1 - x for x in cr if n - 1 - x > 0] + [n - 1 + x for x in cr if x < n - 1] + ([n - 1] if 0 in cr else []); S = np.asarray(S); nu, nv = max(1, round(nu * B.q)), max(1, round(nv * B.q)); Q = A([respl(s, nv, False, c) for s in S]); Q = np.stack([respl(Q[:, j], nu, False, cu) for j in range(Q.shape[1])], 1); cen = (Q[:, :1] + Q[:, -1:]) / 2; du = Q[1:, :-1] - Q[:-1, :-1]; dv = Q[:-1, 1:] - Q[:-1, :-1]; o = np.einsum('ijk,ijk->', np.cross(du, dv), Q[:-1, :-1] - cen[:-1]); flip = o < 0; Q = Q[::-1] if flip else Q; grid(Q, m, False, False, deg, (False, False), proj=proj, **k)
    for e, on in ((0, caps[0]), (-1, caps[1])):
        if on: L = Q[e]; c_ = L.mean(0); V = np.r_[L, c_[None]]; i = np.arange(len(L) - 1); f = np.c_[np.full(len(i), len(L)), i, i + 1]; f = np.r_[f, [[len(L), len(L) - 1, 0]]]; add(V, f if (e == 0) == flip else f[:, ::-1], m, proj=proj, **k)
def symdepth(st, off=3.):
    """mélységfüggvény egy sym() héj oldalához: a rá simuló idom w(s,h) értékei"""
    n = len(st[0][1]); H = A([[(s + (q[2] if len(q) > 2 else 0), q[1], q[0]) for q in p] for s, p in st], float); Q = A([respl(x, 10, False, ()) for x in H]); Q = np.stack([respl(Q[:, j], 10, False, ()) for j in range(Q.shape[1])], 1).reshape(-1, 3)
    def f(s, h):
        s, h = np.asarray(s, float), np.asarray(h, float); d = (Q[:, 0] - s.reshape(-1, 1)) ** 2 + (Q[:, 1] - h.reshape(-1, 1)) ** 2 + 4; i = np.argpartition(d, 6, 1)[:, :6]; dd = np.take_along_axis(d, i, 1); w = dd ** -1.5; return ((Q[i, 2] * w).sum(1) / w.sum(1)).reshape(s.shape) + off
    return f
def tube(P, r, m='steel', n=10, step=22., cap=True, raw=False, el=1., mirror=False, deg=50):
    P = np.asarray(P, float); n = max(5, round(n * (.6 if B.lod else 1))); R = np.full(len(P), float(r)) if np.isscalar(r) else np.asarray(r, float); Q = np.c_[P, R] if raw else crom(np.c_[P, R], step=step / B.q); X, R = Q[:, :3], Q[:, 3]; T = np.gradient(X, axis=0); T /= np.maximum(np.linalg.norm(T, axis=1), 1e-9)[:, None]; u = np.cross(T[0], [0, 0, 1.]); u = np.cross(T[0], [0, 1., 0]) if np.linalg.norm(u) < .2 else u; u /= np.linalg.norm(u); O = []; a = np.arange(n) * 2 * pi / n
    for i in range(len(X)): u = u - T[i] * (u @ T[i]); u /= np.linalg.norm(u); v = np.cross(T[i], u); O.append(X[i] + R[i] * (np.outer(np.cos(a), u) + np.outer(np.sin(a), v) * el))
    grid(A(O), m, False, True, deg, (cap, cap), orient=True, mirror=mirror)
def basis(ax): ax = np.asarray(ax, float); ax /= np.linalg.norm(ax); u = np.cross(ax, [0, 1., 0]) if abs(ax[1]) < .9 else np.cross(ax, [1., 0, 0]); u /= np.linalg.norm(u); return ax, u, np.cross(ax, u)
def lathe(pr, c=(0, 0, 0), ax=(0, 0, 1), m='alu', n=32, deg=32, mirror=False, a0=0., a1=360., closed=False, orient=True):
    """profil [(sugár, tengelymenti)], forgástest"""
    ax, u, v = basis(ax); n = max(6, round(n * (.6 if B.lod else 1))); full = a1 - a0 >= 359.9; a = np.radians(np.linspace(a0, a1, n + 1))[:n if full else n + 1]; d = np.outer(np.cos(a), u) + np.outer(np.sin(a), v); Q = np.stack([A(c) + ax * z + d * r for r, z in pr], 0)
    with rigid((B.T[-1][:3, :3] @ Q.reshape(-1, 3).mean(0) + B.T[-1][:3, 3])[2]): grid(Q, m, closed, full, deg, orient=orient and full, mirror=mirror)
def cyl(a, b, r, m='alu', n=16, r2=None, mirror=False, ch=0.): a, b = A(a, float), A(b, float); L = np.linalg.norm(b - a); r2 = r if r2 is None else r2; lathe([(0.01, 0), (r - ch, 0), (r, ch), (r2, L - ch), (r2 - ch, L), (0.01, L)] if ch else [(0.01, 0), (r, 0), (r2, L), (0.01, L)], a, b - a, m, n, mirror=mirror)
def plate(pts, w0, w1, *a, **k):
    with rigid(max(abs(w0), abs(w1)) if w0 * w1 < 0 else (w0 + w1) / 2): plate_(pts, w0, w1, *a, **k)
def plate_(pts, w0, w1, m='alu', bev=1.5, holes=(), res=None, mirror=False, step=9., deg=30):
    """oldalnézeti lemez w0..w1 között, letört élekkel, lyukakkal; helyi (s,h) síkban"""
    lo, hi = min(w0, w1), max(w0, w1); loops = [outline(pts, step / B.q)] + ([] if B.lod else [outline(h, 5.) for h in holes]); loops = [L if (area(L) > 0) == (i == 0) else L[::-1] for i, L in enumerate(loops)]; bev = min(bev, (hi - lo) * .45); sh = []
    for L in loops: T = np.roll(L, -1, 0) - np.roll(L, 1, 0); T /= np.maximum(np.linalg.norm(T, axis=1), 1e-9)[:, None]; sh.append(L - np.c_[T[:, 1], -T[:, 0]] * bev)
    X, F = tri2d(sh, res); add(np.c_[X, np.full(len(X), hi)], F, m, deg=deg, mirror=mirror); add(np.c_[X, np.full(len(X), lo)], F[:, ::-1], m, deg=deg, mirror=mirror)
    for L, s in zip(loops, sh):
        n = len(L); R = np.concatenate([np.c_[s, np.full(n, hi)], np.c_[L, np.full(n, hi - bev)], np.c_[L, np.full(n, lo + bev)], np.c_[s, np.full(n, lo)]]); i = np.arange(n); j = (i + 1) % n; add(R, np.concatenate([np.r_[np.c_[a * n + i, (a + 1) * n + i, (a + 1) * n + j], np.c_[a * n + i, (a + 1) * n + j, a * n + j]] for a in range(3)]), m, deg=deg, mirror=mirror)
def circ(x, y, r, n=12): return [(x + r * math.cos(a), y + r * math.sin(a)) for a in np.arange(n) * 2 * pi / n]
def rrect(x0, y0, x1, y1, r): return [(x0, y0, r), (x1, y0, r), (x1, y1, r), (x0, y1, r)]
def box(c, sz, m='black', r=4., rs=0, rh=0, rw=0, mirror=False):
    with at(c, rs, rh, rw): plate(rrect(-sz[0] / 2, -sz[1] / 2, sz[0] / 2, sz[1] / 2, r), -sz[2] / 2, sz[2] / 2, m, min(r * .7, sz[2] * .3))
    if mirror:
        with at((c[0], c[1], -c[2]), -rs, -rh, rw): plate(rrect(-sz[0] / 2, -sz[1] / 2, sz[0] / 2, sz[1] / 2, r), -sz[2] / 2, sz[2] / 2, m, min(r * .7, sz[2] * .3))
def bolt(p, ax=(0, 0, 1), r=5., m='steel', h=3.5, mirror=False):
    if B.lod: return
    lathe([(0.01, h * .45), (r * .5, h * .45), (r * .52, h), (r * .92, h), (r, h * .7), (r, -1)], p, ax, m, 8, mirror=mirror, orient=False)
def bolts(L, w, r=5., m='steel', sgn=1):
    for s, h in L: bolt((s, h, w), (0, 0, sgn), r, m)
def spring(a, b, R, r, turns, m='red', n=6):
    a, b = A(a, float), A(b, float); ax, u, v = basis(b - a); L = np.linalg.norm(b - a); k = int(turns * (8 if B.lod else 14)); t = np.linspace(0, turns * 2 * pi, k); tube([a + ax * L * i / (k - 1) + (u * math.cos(q) + v * math.sin(q)) * R for i, q in enumerate(t)], r, m, n, raw=True)
def quad_uv(p, m, group, **k):
    """négyszög 0..1 UV-vel: bal felső, jobb felső, jobb alsó, bal alsó (a nézőnek)"""
    n = 6; P = A(p, float); g = np.linspace(0, 1, n + 1); Q = A([[(P[0] * (1 - u) + P[1] * u) * (1 - v) + (P[3] * (1 - u) + P[2] * u) * v for u in g] for v in g]); uv = A([[(u, v) for u in g] for v in g]).reshape(-1, 2); V = Q.reshape(-1, 3); I, J = np.meshgrid(np.arange(n), np.arange(n), indexing='ij'); I, J = I.ravel(), J.ravel(); b = n + 1; F = np.r_[np.c_[I * b + J, (I + 1) * b + J, (I + 1) * b + J + 1], np.c_[I * b + J, (I + 1) * b + J + 1, I * b + J + 1]]; nn = np.cross(P[1] - P[0], P[3] - P[0]); nn /= np.linalg.norm(nn); nn = nn if k.get('f', 1) > 0 else -nn
    c = np.cross(V[F[0, 1]] - V[F[0, 0]], V[F[0, 2]] - V[F[0, 0]]); F = F if c @ nn > 0 else F[:, ::-1]; add(V, F, m, np.tile(nn, (len(V), 1)), uv=uv, group=group)
# ------------------------------------------------------------------ mentés
def tris(b): return sum(len(p[5]) for L in b.g.values() for p in L)
def ambient(b, dist=.28, samples=24):
    """környezeti árnyékolás Cycles-szel, csúcsszínbe"""
    keys = [k for k in b.g if k[1] in ('std', 'paint', 'dash')]; Vs, Fs, k0 = [], [], 0
    for k in keys:
        for p in b.g[k]: Vs.append(p[0]); Fs.append(p[5] + k0); k0 += len(p[0])
    V = np.concatenate(Vs); F = np.concatenate(Fs)[:, ::-1]; X = np.c_[V[:, 2], -V[:, 0], V[:, 1]] / 1000.; me = bpy.data.meshes.new('ao'); me.from_pydata([], [], []); me.vertices.add(len(X)); me.vertices.foreach_set('co', X.ravel().astype('f')); me.loops.add(len(F) * 3); me.loops.foreach_set('vertex_index', F.ravel().astype('i')); me.polygons.add(len(F)); me.polygons.foreach_set('loop_start', np.arange(0, len(F) * 3, 3, dtype='i')); me.update(calc_edges=True); me.validate(); N = np.concatenate([p[1] for k in keys for p in b.g[k]]); me.normals_split_custom_set_from_vertices(np.c_[N[:, 2], -N[:, 0], N[:, 1]].tolist()) if len(me.vertices) == len(N) else None
    ob = bpy.data.objects.new('ao', me); sc = bpy.context.scene; sc.collection.objects.link(ob); a = me.color_attributes.new('ao', 'FLOAT_COLOR', 'POINT'); me.color_attributes.active_color = a; mt = bpy.data.materials.new('m'); me.materials.append(mt); sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = samples; sc.world = sc.world or bpy.data.worlds.new('w'); sc.world.light_settings.distance = dist; sc.render.bake.target = 'VERTEX_COLORS'; bpy.context.view_layer.objects.active = ob; ob.select_set(True); bpy.ops.object.bake(type='AO'); o = np.zeros(len(me.vertices) * 4, 'f'); a.data.foreach_get('color', o); o = o.reshape(-1, 4)[:, 0]; bpy.data.objects.remove(ob); bpy.data.meshes.remove(me); i = 0
    for k in keys:
        for p in b.g[k]: n = len(p[0]); p[3][:, 3] = np.clip(.2 + .8 * o[i:i + n] ** .75, 0, 1) * 255; i += n
def save(b, path, ao=True):
    if ao: ambient(b, samples=16 if b.lod else 28)
    arr, blob, off, G = [], [], 0, []; c = A([b.wb / 2, 0, 0])
    def put(name, a):
        nonlocal off; a = np.ascontiguousarray(a); pad = -off % 8; blob.append(b'\0' * pad); off += pad; arr.append(dict(n=name, t=a.dtype.name, o=off, l=int(a.size))); blob.append(a.tobytes()); off += a.nbytes
    for i, ((nd, gr), L) in enumerate(sorted(b.g.items())):
        k0 = 0; F = []
        for p in L: F.append(p[5] + k0); k0 += len(p[0])
        V, N, U, C, M = [np.concatenate([p[j] for p in L]) for j in range(5)]; F = np.concatenate(F)[:, ::-1]; q = np.round((V - c)[:, [2, 1, 0]] * 20).astype(np.int16); n8 = np.round(N[:, [2, 1, 0]] * 127).astype(np.int8); key = np.c_[q, n8, np.round(U * 65535).astype(int), C.astype(int) // 4, M.astype(int)]; _, ix, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); F = inv.reshape(-1)[F]; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
        put(f'p{i}', np.c_[q[ix], np.zeros(len(ix), np.int16)].astype(np.int16)); put(f'n{i}', np.c_[n8[ix], np.zeros(len(ix), np.int8)].astype(np.int8)); put(f'c{i}', np.clip(C[ix], 0, 255).astype(np.uint8)); put(f'm{i}', np.clip(M[ix], 0, 255).astype(np.uint8))
        if gr != 'std': put(f'u{i}', np.clip(np.round(U[ix] * 65535), 0, 65535).astype(np.uint16))
        put(f'i{i}', F.astype(np.uint16 if len(ix) < 65536 else np.uint32)); G.append(dict(node=nd, group=gr))
    b.meta.update(id=b.id, wb=b.wb, rf=b.rf, rr=b.rr, rect=b.rect); head = json.dumps({'arrays': arr, 'meta': dict(b.meta, parts=G)}, ensure_ascii=False).encode(); head += b' ' * (-(len(head) + 4) % 8); raw = len(head).to_bytes(4, 'little') + head + b''.join(blob); open(path, 'wb').write(gzip.compress(raw, 8, mtime=0)); return os.path.getsize(path)
