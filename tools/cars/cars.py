"""Forgalmi járművek: ~/.cache/motorozas-venv/bin/python tools/cars/cars.py [név…] → .cache/cars/<név>.bin, utána node tools/cars/lod.mjs
Koordináták mm-ben: s előre a hátsó tengelytől, h fel, w bal. Alsó test: alaprajzi körvonal × magassági profil; kabin: öv- és tetőkörvonal közti felület; ablak, lámpa, rés: a felületre simuló foltok."""
import sys, os, math, numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '../bikes'))
import kit; from kit import *
A = np.array; OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../.cache/cars'); os.makedirs(OUT, exist_ok=True)
EX = dict(paint1=((255, 255, 255), 0, .24, 0, 20), paint2=((255, 255, 255), 0, .3, 0, 23), glassd=((14, 17, 19), 0, .05, 0, 21), rubb=((22, 22, 24), 0, .75, .2, 0), plast=((46, 47, 50), 0, .62, .6, 0), dkin=((16, 16, 17), 0, .9, 0, 0), lampg=((52, 55, 60), .5, .16, 0, 0), plat=((238, 238, 234), 0, .45, 0, 22), alloy=((176, 178, 182), .85, .3, .1, 0), white2=((236, 236, 234), 0, .38, 0, 0), grey2=((150, 153, 156), 0, .5, .2, 0), redr=((150, 10, 10), 0, .2, 0, 0))
LOW = False; K_ = {k: globals()[k] for k in ('tube', 'cyl', 'box', 'lathe', 'plate')}
def tube(*a, **k): return None if LOW else K_['tube'](*a, **k)
def cyl(*a, **k): return None if LOW else K_['cyl'](*a, **k)
def plate(*a, **k): return None if LOW else K_['plate'](*a, **k)
def lathe(P, *a, **k): return None if LOW else K_['lathe'](P, *a, **k)
def box(c, sz, m, r=0, **k):
    if not LOW: return K_['box'](c, sz, m, r, **k)
    if max(sz) < 1000: return
    h = A(sz, float) / 2; V = A([[c[0] + h[0] * i, c[1] + h[1] * j, c[2] + h[2] * l] for i in (-1, 1) for j in (-1, 1) for l in (-1, 1)]); F = A([(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)]); C = V.mean(0); fl = (np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]) * (V[F].mean(1) - C)).sum(1) < 0; F[fl] = F[fl][:, ::-1]; add(V, F, m, deg=20)
def pch(P):
    P = A(P, float); P = P[np.argsort(P[:, 0])]; x, y = P[:, 0], P[:, 1]; h = np.diff(x); d = np.diff(y) / h; m = np.r_[d[0], [0 if a * b <= 0 else 3 * (h0 + h1) / ((2 * h1 + h0) / a + (h1 + 2 * h0) / b) for a, b, h0, h1 in zip(d[:-1], d[1:], h[:-1], h[1:])], d[-1]]
    def f(q): q = np.clip(np.asarray(q, float), x[0], x[-1]); i = np.clip(np.searchsorted(x, q) - 1, 0, len(h) - 1); t = (q - x[i]) / h[i]; t2, t3 = t * t, t * t * t; return y[i] * (2 * t3 - 3 * t2 + 1) + h[i] * m[i] * (t3 - 2 * t2 + t) + y[i + 1] * (-2 * t3 + 3 * t2) + h[i] * m[i + 1] * (t3 - t2)
    return f
class Lower:
    """alsó test: P(a, h) a fél körvonal ívhossza (0 = elöl középen) és a magasság függvényében, bal oldal"""
    def __init__(f, c):
        f.c = c; pl = crom(A(c['plan'], float), step=6); f.arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pl, axis=0), axis=1))]; f.pl = pl; f.L = f.arc[-1]; T = np.gradient(pl, f.arc, axis=0); f.n = np.c_[T[:, 1], -T[:, 0]]; f.n = np.where((f.n[:, 1] < 0)[:, None], -f.n, f.n) if False else f.n
        cen = pl.mean(0); sg = np.sign(((pl - [cen[0], 0]) * f.n).sum(1).mean()); f.n *= sg; k = 30; pad = np.r_[np.repeat(f.n[:1], k, 0), f.n, np.repeat(f.n[-1:], k, 0)]; f.n = np.stack([np.convolve(pad[:, i], np.ones(2 * k + 1) / (2 * k + 1), 'valid') for i in (0, 1)], 1); f.n /= np.linalg.norm(f.n, axis=1)[:, None]
        f.top = pch(c['belt']); f.df, f.ds, f.dr = pch(c['df']), pch(c['ds']), pch(c['dr']); j = np.argsort(pl[:, 0]); f.s2a = lambda s: np.interp(s, pl[j, 0], f.arc[j])
    def xy(f, a): return np.stack([np.interp(a, f.arc, f.pl[:, i]) for i in (0, 1)], -1), np.stack([np.interp(a, f.arc, f.n[:, i]) for i in (0, 1)], -1)
    def P(f, a, h, off=0.):
        a, h = np.broadcast_arrays(np.asarray(a, float), np.asarray(h, float)); p, n = f.xy(a); nf, nr, ns = np.clip(n[..., 0], 0, 1) ** 1.6, np.clip(-n[..., 0], 0, 1) ** 1.6, np.abs(n[..., 1]) ** 1.6; w = nf + nr + ns + 1e-9; d = (f.df(h) * nf + f.dr(h) * nr + f.ds(h) * ns) / w; q = p + n * d[..., None]; e = 1.
        o = np.stack([q[..., 0], h, np.maximum(q[..., 1], 0)], -1)
        if np.any(off): N = f.N(a, h); o = o + N * np.asarray(off)[..., None] if np.ndim(off) else o + N * off
        return o
    def N(f, a, h): e = 4.; u = f.P(a + e, h) - f.P(np.maximum(a - e, 0), h); v = f.P(a, h + e) - f.P(a, h - e); n = np.cross(v, u); n /= np.maximum(np.linalg.norm(n, axis=-1), 1e-9)[..., None]; p, m = f.xy(a); s = np.sign(n[..., 0] * m[..., 0] + n[..., 2] * m[..., 1]); s = np.where(s == 0, 1, s); return n * s[..., None]
class Cabin:
    """kabin: G(u, v): u 0 szélvédő közepe, 1 A-oszlop, 2 oldal közepe, 3 hátsó oszlop, 4 hátsó ablak közepe; v 0 öv, 1 tetőél"""
    def __init__(f, c): f.c = c; f.b, f.r = [f.curve(c[k]) for k in ('gb', 'gr')]; f.hb = pch(c['ghb']); f.hr = pch(c['ghr']); f.bul = c.get('bulge', 16.)
    def curve(f, P): P = A(P, float); Q = np.c_[P, np.linspace(0, 4, len(P))]; X = crom(P[:, :2], n=24); t = np.linspace(0, 4, len(X)); return lambda u: np.stack([np.interp(u, t, X[:, i]) for i in (0, 1)], -1)
    def G(f, u, v, off=0.):
        u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float)); b, r = f.b(u), f.r(u); hb, hr = f.hb(b[..., 0]), f.hr(r[..., 0]) ; vv = v[..., None]; p = b * (1 - vv) + r * vv; h = hb * (1 - v) + hr * v; d = r - b; d = d / np.maximum(np.linalg.norm(d, axis=-1), 1)[..., None]; k = f.bul * 4 * v * (1 - v); p = p - d * k[..., None] * .55; h = h + k * .55; o = np.stack([p[..., 0], h, np.maximum(p[..., 1], 0)], -1)
        return o + f.N(u, v) * off if np.any(off) else o
    def N(f, u, v): e = .012; a = f.G(u + e, v) - f.G(np.maximum(u - e, 0), v); b = f.G(u, np.minimum(v + e, 1)) - f.G(u, np.maximum(v - e, 0)); n = np.cross(b, a); n /= np.maximum(np.linalg.norm(n, axis=-1), 1e-9)[..., None]; p = f.G(u, v); s = np.sign(n[..., 0] * (p[..., 0] - f.c['mid']) + n[..., 2] * p[..., 2] + n[..., 1] * 300); return n * np.where(s == 0, 1, s)[..., None]
def patch(fn, pts, m, off=2., sc=(1, 1), res=45., mirror=True, both=False, step=14., rim=None):
    """felületre simuló folt: körvonal a paramétersíkon (mm-re skálázva), fn(x, y, off) → pont; both: a középvonalon átnyúlik"""
    if LOW:
        A_ = A([(p[0] * sc[0], p[1] * sc[1]) for p in pts]); ar = np.ptp(A_, axis=0).prod()
        if ar < 9000 or m in ('silver', 'chrome', 'refl', 'plat', 'drl', 'plast') or (m == 'rubb' and ar < 90000): return
        n = max(1, int(np.ptp(A_[:, 0]) // (150 if both else 700))); q = [A_[i] for i in range(4)] if len(A_) >= 4 else None
        if q is None: return
        if len(A_) != 4: x0, y0, x1, y1 = *A_.min(0), *A_.max(0); q = [A([x0, y0]), A([x1, y0]), A([x1, y1]), A([x0, y1])] if len(A_) > 8 else q
        t = np.linspace(0, 1, n + 1)[:, None]; b0, b1 = q[0] + (q[1] - q[0]) * t, q[3] + (q[2] - q[3]) * t; X = np.r_[b0, b1]; F = A([f for i in range(n) for f in ((i, i + 1, n + 2 + i), (i, n + 2 + i, n + 1 + i))]); off = off + (34 if both else 14)
    else: L = outline([(p[0] * sc[0], p[1] * sc[1], *p[2:]) for p in pts], step); X, F = tri2d([L], res)
    x, y = X[:, 0] / sc[0], X[:, 1] / sc[1]
    if both: V = fn(np.abs(x), y, off); V[:, 2] *= np.where(x < 0, -1, 1)
    else: V = fn(x, y, off)
    N = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]); c = V[F].mean(1); out = c - A([kit.CEN[0], kit.CEN[1], 0]); fl = (N * out).sum() < 0; F = F[:, ::-1] if fl else F; add(V, F, m, deg=50, mirror=mirror and not both)
def plate_uv(b):
    for k, Ls in b.g.items():
        for p in Ls:
            j = p[4][:, 3] == 22
            if j.any(): V = p[0][j]; w, h = V[:, 2], V[:, 1]; bk = V[:, 0].mean() < b.wb / 2; u = (w - w.min()) / max(np.ptp(w), 1); p[3][j, 0] = 255 * (u if bk else 1 - u); p[3][j, 1] = 255 * (h - h.min()) / max(np.ptp(h), 1); p[3][j, 2] = 0
def strip(fn, P, m='rubb', wd=5., off=1.2, mirror=True, step=40.):
    if LOW: return
    P = crom(A(P, float), step=step) if len(P) > 2 else crom(A(P, float), step=step); T = np.gradient(P, axis=0); T /= np.maximum(np.linalg.norm(T, axis=1), 1e-9)[:, None]; n = np.c_[-T[:, 1], T[:, 0]] * wd / 2; a, b = fn(P[:, 0] + n[:, 0], P[:, 1] + n[:, 1], off), fn(P[:, 0] - n[:, 0], P[:, 1] - n[:, 1], off); Q = np.stack([a, b], 1); N = np.cross(Q[1, 0] - Q[0, 0], Q[0, 1] - Q[0, 0]); grid(Q if N @ (Q[0, 0] - A([kit.CEN[0], kit.CEN[1], 0])) > 0 else Q[:, ::-1], m, mirror=mirror)
def ell(c, r, m, n=(14, 10), mirror=True, sq=.8):
    if LOW: return
    t, p = np.linspace(0, 2 * pi, n[0] + 1)[:-1], np.linspace(-pi / 2, pi / 2, n[1]); S = lambda x: np.sign(x) * np.abs(x) ** sq; Q = A([[(c[0] + r[0] * S(math.cos(q)) * S(math.cos(a)), c[1] + r[1] * S(math.sin(q)), c[2] + r[2] * S(math.cos(q)) * S(math.sin(a))) for a in t] for q in p]); grid(Q, m, False, True, 60, orient=True, mirror=mirror)
def wheel(r, wd, m='alloy', kind='alloy'):
    if LOW:
        t = np.linspace(0, 2 * pi, 12)[:-1]; h = wd / 2; c = np.stack([np.cos(t), np.sin(t)], 1); R = lambda q, z: np.c_[c * q, np.full(len(t), z)]; Q = np.stack([R(.1, h), R(r * .64, h * .9), R(r * .66, h), R(r, h), R(r, -h)]); V = Q.reshape(-1, 3); n = len(t); F = lambda i: A([f for j in range(n) for f in ((i * n + j, (i + 1) * n + j, (i + 1) * n + (j + 1) % n), (i * n + j, (i + 1) * n + (j + 1) % n, i * n + (j + 1) % n))]); add(V, F(0), 'grey2', deg=30); add(V, np.r_[F(2), F(3)], 'tyre', deg=30); return
    h = wd / 2; rr = r * .66 if kind != 'truck' else r * .56; lathe([(rr, -h * .86), (rr + 8, -h * .95), (r * .86, -h), (r - 12, -h * .92), (r, -h * .72), (r, h * .72), (r - 12, h * .92), (r * .86, h), (rr + 8, h * .95), (rr, h * .86)], m='tyre', n=30); lathe([(rr + 2, -h * .9), (rr - 8, -h * .6), (rr - 14, h * .5), (rr - 4, h * .82), (rr + 3, h * .9)], m=m, n=30, deg=50); lathe([(.01, h * .1), (rr - 12, h * .1)], m='dkin', n=24)
    if kind == 'alloy':
        lathe([(.01, h * .74), (22, h * .74), (30, h * .66), (34, h * .2)], m=m, n=14)
        for i in range(5):
            for d in (-9, 9):
                with at((0, 0, 0), rw=i * 72 + d): plate([(18, -9), (rr - 8, -12 if d < 0 else -7), (rr - 8, 7 if d < 0 else 12), (18, 9)], h * .42, h * .68, m, 3.)
    elif kind == 'steel': lathe([(.01, h * .62), (rr * .35, h * .62), (rr * .5, h * .42), (rr * .8, h * .5), (rr - 6, h * .74)], m='grey2', n=26, deg=50); [cyl((math.cos(a) * rr * .68, math.sin(a) * rr * .68, h * .44), (math.cos(a) * rr * .68, math.sin(a) * rr * .68, h * .5), rr * .07, 'dkin', 8) for a in np.arange(8) * pi / 4]
    else: lathe([(.01, h * .35), (60, h * .35), (85, h * .1), (rr * .72, -h * .1), (rr * .86, h * .3), (rr - 6, h * .74)], m='grey2', n=24, deg=50); lathe([(.01, h * .62), (58, h * .6), (70, h * .3)], m='plast', n=12)
def arches(L, c, R, mat_lip=None, lip=16.):
    if LOW: return
    for sc in c['ax']: # sárvédőív és sötét kerékdob
        a0 = np.linspace(-6, 186, 34); S, H = sc + R * np.cos(np.radians(a0)), c['r'] + R * np.sin(np.radians(a0)); H = np.maximum(H, c['sill'] - 4); w = L.P(L.s2a(S), H)[:, 2]; Q = np.stack([np.c_[S, H, w + 1], np.c_[S, H, w - 26], np.c_[S, H, np.full(len(S), c['tw'] - c['ww'] * .5 - 40)]], 1); grid(Q[:, ::-1] if True else Q, 'dkin', deg=60, mirror=True); grid(Q, 'dkin', deg=60, mirror=True)
        if mat_lip: Sb, Hb = sc + (R + lip) * np.cos(np.radians(a0)), c['r'] + (R + lip) * np.sin(np.radians(a0)); Hb = np.maximum(Hb, c['sill'] - 4); q0, q1 = L.P(L.s2a(S), H, 9.), L.P(L.s2a(Sb), Hb, 7.); q2 = L.P(L.s2a(Sb), Hb, -2.); G = np.stack([np.c_[S, H, w - 20], q0, q1, q2], 1); grid(G[::-1], mat_lip, deg=40, mirror=True); 
def body(c):
    L = Lower(c); R = c['r'] + c.get('gap', 40); sill = c['sill']; a = np.r_[np.arange(0, 1700, 45.), np.arange(1700, L.L - 1500, c.get('da', 60)), np.arange(L.L - 1500, L.L, 50.)]; xs = []
    for sc in c['ax']: al = np.linspace(0, 180, 19); xs += list(L.s2a(sc + R * np.cos(np.radians(al))))
    a = np.unique(np.round(np.r_[a, xs, L.L], 1)); a = a[np.r_[True, np.diff(a) > 7]]; a[-1] = L.L
    if LOW: xs = [float(L.s2a(sc + R * x)) for sc in c['ax'] for x in (-1.001, -.98, -.5, .5, .98, 1.001)]; e = L.L; a = np.unique(np.r_[0, 380, 640, 860, 1100, 1500, xs, e - 1300, e - 900, e - 640, e - 380, e]); a = a[np.r_[True, np.diff(a) > 9]]; a[-1] = e
    sa = L.xy(a)[0][:, 0]; h0 = np.full(len(a), float(sill)); 
    for sc in c['ax']: k = np.abs(sa - sc) < R; h0[k] = np.maximum(h0[k], c['r'] + np.sqrt(R * R - (sa[k] - sc) ** 2))
    lift = c.get('lift'); h0 = np.maximum(h0, pch(lift)(sa)) if lift else h0; h1 = L.top(sa); nt = 4 if LOW else c.get('nt', 13); t = np.linspace(0, 1, nt); H = h0[:, None] * (1 - t) + h1[:, None] * t; Q = L.P(a[:, None], H); Q[0, :, 2] = 0; Q[-1, :, 2] = 0; grid(Q[::-1] if c.get('fl') else Q, 'paint1', deg=42, mirror=True)
    T = Q[:, -1]; cr = pch(c['crown']); skip = c.get('skip'); u = np.linspace(-1, 1, 5 if LOW else 15); u = np.sign(u) * (1 - (1 - np.abs(u)) ** 1.25); rows = []
    def deck(s, w, W): return cr(s) * (1 - np.abs(np.clip(w / max(W, 1), -1, 1)) ** 2.6)
    for i in range(len(a)):
        W = T[i, 2]; rows.append(np.c_[np.full(len(u), T[i, 0]), T[i, 1] + (cr(T[i, 0]) * min(1, W / (c['plan'][5][1] * .8))) * (1 - np.abs(u) ** 2.6), u * W])
    rows = A(rows); keep = np.ones(len(a), bool)
    if skip:
        k0 = (T[:, 0] > skip[1]); k1 = (T[:, 0] < skip[0])
        for k in (k0, k1):
            if k.sum() > 1: grid(rows[k][::-1], c.get('deckm', 'paint1'), deg=40)
    else: grid(rows[::-1], c.get('deckm', 'paint1'), deg=40)
    nf = 12 if LOW else 60; fa = np.linspace(0, L.L, nf); fp, fn_ = L.xy(fa); fp = fp - fn_ * 45; fp[:, 1] = np.maximum(fp[:, 1], 0); w = np.linspace(-1, 1, 3); FL = np.stack([np.stack([fp[:, 0], np.full(nf, sill + 22.), fp[:, 1] * k], 1) for k in w], 1); grid(FL, 'dkin'); grid(FL[::-1], 'dkin')
    arches(L, c, R, c.get('lipm', 'paint1'), c.get('lip', 14)); return L
def cabin(c, m='paint1', roofm=None):
    G = Cabin(c); u = np.array([0, .6, 1, 1.3, 1.7, 2.35, 2.95, 3.2, 3.6, 4]) if LOW else np.linspace(0, 4, 57); v = np.linspace(0, 1, 2 if LOW else 7); Q = G.G(u[:, None], v[None]); Q[0, :, 2] = 0; Q[-1, :, 2] = 0; grid(Q, m, deg=45, mirror=True); T = Q[:, -1]; q = np.linspace(-1, 1, 5 if LOW else 13); q = np.sign(q) * (1 - (1 - np.abs(q)) ** 1.3); W0 = T[:, 2].max(); rows = A([np.c_[np.full(len(q), p[0]), p[1] + c['rc'] * min(1, p[2] / (W0 * .8)) * (1 - np.abs(q) ** 2.4), q * p[2]] for p in T]); grid(rows[::-1], roofm or m, deg=45); return G
def S(L): return lambda s, h, o=0.: L.P(L.s2a(s), h, o) # oldalnézeti paraméterezés
def AH(L): return lambda a, h, o=0.: L.P(a, h, o)
def car(c):
    b = use(Bike(c['id'], c['wb'], c['r'], c['r'], [0, 1, 0, 1])); b.mats.update(EX); kit.CEN = (c['mid'], 700); c.setdefault('ax', (0, c['wb'])); c['hwx'] = max(p[1] for p in c['plan']); L = body(c); G = cabin(c, 'paint1', c.get('roofm')); g = lambda u, v, o=0.: G.G(u, v, o); sc = (420, 430); s, f = S(L), AH(L)
    # üvegek: fekete gumikeret + üveg
    if c.get('band'): patch(g, c['band'], 'rubb', 3, sc, 45)
    for k, (p, both) in c['glass'].items(): patch(g, p, 'rubb', 5. if both else 2.5, sc, 45, both=both); cx, cy = np.mean([q[0] for q in p]), np.mean([q[1] for q in p]); ex = c.get('gi', 14); patch(g, [(q[0] - np.sign(q[0] - cx) * ex / sc[0], q[1] - np.sign(q[1] - cy) * ex / sc[1], *q[2:]) for q in p], 'glassd', 8. if both else 4.5, sc, 45, both=both)
    for p in c['seams']: strip(s, p, 'rubb', 5)
    for p in c.get('gseams', []): strip(g_mm(g, sc), [(x * sc[0], y * sc[1]) for x, y in p], 'rubb', 5, 1.4)
    for (p, m, o, both) in c['front']: patch(f, p, m, o + (4 if both else 0), res=34 if both else 45, both=both)
    for (p, m, o, both) in c['rear']: patch(f if not both else (lambda x, y, o=0.: L.P(L.L - x, y, o)), p, m, o, res=60, both=both)
    for q in c.get('handles', []): x = L.P(L.s2a(q[0]), q[1]); ell((x[0], x[1], x[2] + 8), (82, 13, 14), 'paint1', (10, 6))
    if c.get('mirr') and not LOW: m = c['mirr']; ell((m[0], m[1], m[2]), (62, 74, 118), 'paint1', (14, 9)); tube([(m[0] - 5, m[1] - 40, m[2] - 200), (m[0], m[1] - 40, m[2] - 60)], 18, 'plast', 8); patch_flat([(m[0] - 60, m[1], m[2])], 'refl')
    if c.get('hoodl'): [strip(lambda x, y, o=0.: dk(L, c, x, y, o), [(p[0], p[1]) for p in q], 'rubb', 6, 1.5) for q in c['hoodl']]
    if c.get('extra'): c['extra'](L, G, c)
    if c['id'] != 'van':
        for x0, x1 in ((.62, -.1), (-.18, -.86)): V = lambda x, y, o=0.: g(np.abs(x), y, o) * np.stack([np.ones_like(x), np.ones_like(x), np.where(x < 0, -1., 1.)], -1); strip(V_mm(V, sc), [(x0 * sc[0], .02 * sc[1]), (x1 * sc[0], .1 * sc[1])], 'rubb', 12, 16, mirror=False, step=30)
        x = c['ax']; s0, s1 = x[0] + c['r'] + 70, x[1] - c['r'] - 70; patch(s, [(s0, c['sill'] + 6, 4), (s1, c['sill'] + 6, 4), (s1 - 14, c['sill'] + 74, 10), (s0 + 14, c['sill'] + 74, 10)], c.get('sillm', 'plast'), 3, res=120); q = c['gr'][-1][0]; zz = pch(c['ghr'])(q + 160) + c['rc'] - 6; tube([(q + 170, zz, 0), (q + 90, zz + 70, 0), (q + 40, zz + 105, 0)], 6, 'plast', 6); tube([(q + 215, zz - 4, 0), (q + 165, zz + 8, 0)], 20, 'plast', 8)
        for u0, u1 in ((1.36, 2.92),): strip(g_mm(g, sc), [(u * sc[0], .03 * sc[1]) for u in np.linspace(u0, u1, 14)], c.get('trim', 'silver'), 11, 3.5, step=30)
        patch(f, circ(700 if c['id'] != 'suv' else 760, 330 if c['id'] != 'suv' else 410, 42, 12), 'refl', 5); cyl((c['plan'][-1][0] - 26, c['sill'] + 30, c['hwx'] * .55), (c['plan'][-1][0] + 160, c['sill'] + 30, c['hwx'] * .55), 30, 'silver', 12)
        for q in rearline(L, c): strip(f, q, 'rubb', 5, 1.5)
    with node('wheel'): wheel(c['r'], c['ww'], kind=c.get('wk', 'alloy'))
    b.meta = dict(tw=c['tw'], ax=list(c['ax']), r=c['r'], hw=max(p[1] for p in c['plan']), s0=c['plan'][-1][0], s1=c['plan'][0][0], hh=c['H'], dual=c.get('dual', 0)); return b
def V_mm(V, sc): return lambda x, y, o=0.: V(x / sc[0], y / sc[1], o)
def rearline(L, c): e = L.L; h = c['sill'] + 235; t = pch(c['belt'])(c['plan'][-1][0] + 60) - 10; return [[(e, h), (e - 520, h), (e - 620, h + 60), (e - 640, h + 200)], [(e - 5, h + 1), (e - 5, h)]][:1] + [[(0, c['sill'] + 210), (430, c['sill'] + 212), (640, c['sill'] + 260)]][:0]
def g_mm(g, sc): return lambda x, y, o=0.: g(x / sc[0], y / sc[1], o)
def dk(L, c, s, w, o=0.): a = L.s2a(s); h = L.top(s); T = L.P(a, h); cr = pch(c['crown'])(s); return np.stack([np.asarray(s, float), T[..., 1] + cr * (1 - np.abs(w / np.maximum(T[..., 2], 1)) ** 2.6) + o, np.asarray(w, float)], -1)
def patch_flat(P, m):
    for p in P: V = A([(p[0], p[1] + y, p[2] + x) for x, y in ((-85, -52), (85, -52), (92, 40), (-80, 52))]); add(V, A([(0, 1, 2), (0, 2, 3)]), m, mirror=True); 
def plan(Sf, Sr, W, fr=1., rr=1.): return [(Sf, 0), (Sf - 14, W * .42), (Sf - 62 * fr, W * .7), (Sf - 170 * fr, W * .885), (Sf - 400 * fr, W * .965), (Sf - 900, W * .995), ((Sf + Sr) / 2, W), (Sr + 900, W), (Sr + 340 * rr, W * .978), (Sr + 130 * rr, W * .905), (Sr + 42 * rr, W * .73), (Sr + 8, W * .42), (Sr, 0)]
RN = 18
def std(id, wb, fo, ro, W, H, r, ww, sill, belt, df, ds, dr, cw, rf, rr, rb, wb0, wr, ghr, **k):
    Sf, Sr = wb + fo, -ro; bf = pch(belt); mid = (cw + rb) / 2; bw = lambda s, x: bf(s) - 6
    c = dict(id=id, wb=wb, r=r, ww=ww, tw=W - ww / 2 - 28, sill=sill, plan=plan(Sf, Sr, W, k.get('fr', 1), k.get('rrn', 1)), belt=belt, df=df, ds=ds, dr=dr, mid=mid, H=H, crown=k.get('crown', [(Sr, 6), (Sr + 300, 26), (rb, 30), (cw, 62), (Sf - 300, 48), (Sf, 8)]), skip=(rb + 120, cw - 420),
        gb=[(cw, 0), (cw - 40, wb0 * .5), (cw - 150, wb0 * .82), (cw - 330, wb0 * .97), (cw - 700, wb0), (mid, wb0), (rb + 700, wb0 * .995), (rb + 260, wb0 * .955), (rb + 90, wb0 * .84), (rb + 20, wb0 * .5), (rb, 0)],
        gr=[(rf, 0), (rf - 18, wr * .5), (rf - 70, wr * .84), (rf - 170, wr * .97), (rf - 420, wr), ((rf + rr) / 2, wr * 1.0), (rr + 420, wr * .985), (rr + 170, wr * .95), (rr + 60, wr * .83), (rr + 12, wr * .5), (rr, 0)],
        ghb=[(Sr, bf(Sr + 60) - 14), (rb, bf(rb) + 6), (rb + 300, bf(rb + 300) - 8), (cw - 400, bf(cw - 400) - 8), (cw - 100, bf(cw - 100) + 16), (cw, bf(cw) + 36)], ghr=ghr, rc=k.get('rc', 46)); c.update({q: v for q, v in k.items() if q not in ('fr', 'rrn', 'crown', 'rc')}); return c
# --- típusok
def doors(sl, bl, x0, x1, x2, r): # első és hátsó ajtó rései: x0 elöl, x1 középen, x2 hátul
    q = [[(x0, sl), (x0 + 12, sl + 260), (x0 - 6, bl(x0) - 6)], [(x1, sl), (x1, bl(x1) - 6)], [(x0, sl), (x1 if x2 is None else x2 + 210, sl)]]
    if x2 is not None: q.append([(x2 + 210, sl), (x2 + 160, sl + 170), (x2 + 40, sl + 380), (x2, bl(x2) - 6)])
    return q
def lampset(L0, h0, h1, a0, a1, drl=True): # fényszóró: fekete búra, két lencse, nappali fény
    m = (h0 + h1) / 2; return [([(a0, h0 + 14, 20), (a1, h0 + 30, 26), (a1 + 40, h1 + 8, 20), (a0 + 30, h1 - 14, 24)], 'lampg', 3, False), (circ(a0 + (a1 - a0) * .34, m, (h1 - h0) * .3, 12), 'head', 6, False), (circ(a0 + (a1 - a0) * .66, m + 6, (h1 - h0) * .27, 12), 'head', 6, False)] + ([([(a0 + 14, h0 + 20, 4), (a1 - 8, h0 + 36, 4), (a1 - 4, h0 + 48, 4), (a0 + 18, h0 + 33, 4)], 'drl', 7, False)] if drl else []) + [([(a1 - 26, h0 + 52, 6), (a1 + 6, h0 + 56, 6), (a1 + 22, h1 - 8, 6), (a1 - 10, h1 - 14, 6)], 'indl', 7, False)]
def plateq(h, w=260, t=56): return ([(-w, h - t, 8), (w, h - t, 8), (w, h + t, 8), (-w, h + t, 8)], 'plat', 9, True)
def hatch():
    wb, fo, ro = 2530, 830, 640; Sf, Sr = wb + fo, -ro; belt = [(Sr, 905), (Sr + 160, 935), (0, 940), (900, 925), (1900, 900), (2300, 878), (2800, 812), (Sf - 180, 742), (Sf, 700)]; bl = pch(belt); c = std('hatch', wb, fo, ro, 868, 1480, 308, 195, 205, belt, [(190, -90), (300, -22), (420, 0), (560, -6), (650, -34), (720, -92), (800, -190)], [(190, -58), (300, -24), (430, -6), (600, 0), (720, -8), (800, -4), (900, -36), (960, -62)], [(190, -70), (320, -12), (450, 0), (600, -10), (700, -34), (860, -40), (950, -72)], 2240, 1540, -330, -500, 806, 598, [(-700, 1360), (-330, 1392), (300, 1444), (900, 1456), (1400, 1428), (1540, 1408)], rrn=.8)
    c.update(band=[(1.33, .05, 16), (2.93, .05, 40), (2.8, .95, 50), (2.0, .95, 20), (1.38, .95, 70)], glass=dict(ws=([(-.92, .04, 30), (.92, .04, 30), (.9, .95, 26), (-.9, .95, 26)], True), fd=([(1.34, .07, 16), (1.98, .07, 10), (1.98, .93, 10), (1.38, .93, 60)], False), rd=([(2.05, .07, 10), (2.86, .1, 40), (2.74, .93, 40), (2.05, .93, 10)], False), rw=([(3.16, .16, 30), (4.0, .16, 0), (4.0, .9, 0), (3.2, .9, 26)], False)), seams=doors(232, bl, 1985, 960, 60, 308), front=[([(-560, 250, 40), (560, 250, 40), (500, 400, 40), (-500, 400, 40)], 'plast', 3, True), ([(-430, 585, 16), (430, 585, 16), (480, 655, 16), (-480, 655, 16)], 'rubb', 3, True), plateq(470)] + lampset(0, 575, 715, 560, 960), rear=[plateq(620)[:3] + (True,)], handles=[(1120, 805), (190, 822)], mirr=(1850, 985, 935), wk='alloy', hoodl=[[(2300, -650), (2900, -640), (3240, -560), (3310, -260), (3322, 0), (3310, 260), (3240, 560), (2900, 640), (2300, 650)]]); return c
def rearset(L, h0, h1, d0=430, d1=900): e = L.L; return [([(e - d1, h0, 14), (e - d0, h0 + 8, 20), (e - d0 + 10, h1 - 20, 24), (e - d1 + 40, h1, 26)], 'tail', 4, False), ([(e - d1 + 40, h0 + 26, 8), (e - d0 - 30, h0 + 30, 8), (e - d0 - 30, h0 + 62, 8), (e - d1 + 44, h0 + 62, 8)], 'brake', 7, False), ([(e - d1 + 46, h1 - 58, 8), (e - d0 - 34, h1 - 60, 8), (e - d0 - 40, h1 - 30, 8), (e - d1 + 60, h1 - 26, 8)], 'indl', 7, False)]
def sedan(est=False):
    wb, fo, ro = 2690, 890, 1110; Sf, Sr = wb + fo, -ro; belt = [(Sr, 925), (Sr + 180, 975), (-300, 972), (500, 945), (1500, 918), (2350, 890), (2900, 828), (Sf - 180, 752), (Sf, 706)]; bl = pch(belt); a = dict(rf=1580, rr=-60, rb=-690, ghr=[(-900, 1300), (-60, 1378), (400, 1420), (900, 1430), (1420, 1402), (1580, 1378)]) if not est else dict(rf=1580, rr=-820, rb=-1010, ghr=[(-1100, 1330), (-820, 1372), (0, 1440), (800, 1446), (1420, 1408), (1580, 1384)])
    c = std('estate' if est else 'sedan', wb, fo, ro, 908, 1470, 318, 205, 195, belt, [(180, -96), (290, -24), (410, 0), (560, -6), (660, -38), (740, -110), (820, -220)], [(180, -62), (290, -26), (430, -6), (620, 0), (740, -10), (820, -4), (920, -38), (990, -66)], [(180, -84), (320, -16), (460, 0), (620, -8), (760, -30), (900, -36), (985, -76)], 2370, a['rf'], a['rr'], a['rb'], 842, 610, a['ghr'])
    rd = [(2.05, .07, 10), (2.62, .08, 26), (2.58, .5, 60), (2.4, .93, 50), (2.05, .93, 10)] if not est else [(2.05, .07, 10), (2.42, .07, 10), (2.42, .93, 10), (2.05, .93, 10)]; gl = dict(ws=([(-.92, .04, 30), (.92, .04, 30), (.9, .95, 26), (-.9, .95, 26)], True), fd=([(1.36, .07, 16), (1.98, .07, 10), (1.98, .93, 10), (1.42, .93, 70)], False), rd=(rd, False), rw=([(3.12, .1, 30), (4.0, .1, 0), (4.0, .92, 0), (3.2, .92, 26)], False))
    if est: gl['qw'] = ([(2.48, .08, 10), (2.94, .14, 40), (2.86, .9, 40), (2.48, .93, 10)], False)
    c.update(band=[(1.35, .05, 16), (2.66 if not est else 2.96, .05, 26), (2.6 if not est else 2.88, .5 if not est else .95, 60), *([(2.42, .95, 50)] if not est else []), (2.0, .95, 20), (1.42, .95, 70)], glass=gl, seams=doors(225, bl, 2110, 1060, 60, 318), front=[([(-600, 240, 40), (600, 240, 40), (520, 385, 40), (-520, 385, 40)], 'plast', 3, True), ([(-470, 545, 40), (470, 545, 40), (520, 690, 26), (-520, 690, 26)], 'rubb', 3, True), ([(-478, 690, 4), (478, 690, 4), (484, 704, 4), (-484, 704, 4)], 'chrome', 6, True), plateq(462)] + lampset(0, 590, 722, 590, 980), rear=[plateq(660 if est else 700)], handles=[(1220, 828), (270, 846)], mirr=(1960, 1005, 972), hoodl=[[(2440, -690), (3060, -680), (3420, -590), (3500, -260), (3512, 0), (3500, 260), (3420, 590), (3060, 680), (2440, 690)]]); return c
def suv():
    wb, fo, ro = 2670, 840, 830; Sf, Sr = wb + fo, -ro; belt = [(Sr, 1040), (Sr + 170, 1085), (0, 1080), (900, 1062), (1900, 1040), (2350, 1016), (2900, 962), (Sf - 180, 900), (Sf, 850)]; bl = pch(belt); c = std('suv', wb, fo, ro, 902, 1690, 345, 215, 290, belt, [(270, -70), (380, -16), (520, 0), (680, -4), (800, -26), (880, -84), (960, -180)], [(270, -40), (380, -14), (520, -4), (720, 0), (860, -8), (960, -4), (1050, -36), (1110, -60)], [(270, -60), (400, -10), (540, 0), (720, -8), (900, -30), (1030, -38), (1100, -70)], 2330, 1640, -520, -690, 842, 632, [(-900, 1540), (-520, 1578), (300, 1640), (900, 1650), (1450, 1622), (1640, 1596)], fr=.85, rrn=.75, rc=40)
    c.update(gap=52, lipm='plast', lip=34, wk='alloy', band=[(1.33, .05, 16), (2.93, .05, 40), (2.88, .95, 50), (2.0, .95, 20), (1.38, .95, 70)], glass=dict(ws=([(-.92, .04, 30), (.92, .04, 30), (.9, .95, 26), (-.9, .95, 26)], True), fd=([(1.36, .07, 16), (1.98, .07, 10), (1.98, .93, 10), (1.42, .93, 60)], False), rd=([(2.05, .07, 10), (2.52, .07, 10), (2.52, .93, 10), (2.05, .93, 10)], False), qw=([(2.58, .08, 10), (2.92, .14, 40), (2.86, .9, 40), (2.58, .93, 10)], False), rw=([(3.14, .16, 30), (4.0, .16, 0), (4.0, .9, 0), (3.2, .9, 26)], False)), seams=doors(330, bl, 2080, 1040, 70, 345), front=[([(-640, 330, 40), (640, 330, 40), (560, 470, 40), (-560, 470, 40)], 'plast', 3, True), ([(-520, 700, 24), (520, 700, 24), (560, 812, 24), (-560, 812, 24)], 'rubb', 3, True), ([(-540, 744, 4), (540, 744, 4), (546, 764, 4), (-546, 764, 4)], 'silver', 6, True), plateq(580)] + lampset(0, 712, 846, 610, 960), rear=[plateq(800)], handles=[(1200, 965), (260, 982)], mirr=(1930, 1155, 965), hoodl=[[(2420, -680), (3000, -670), (3350, -590), (3440, -260), (3452, 0), (3440, 260), (3350, 590), (3000, 670), (2420, 680)]], roofrail=1); c['cladding'] = 1; return c
def van():
    wb, fo, ro = 3665, 1000, 1240; Sf, Sr = wb + fo, -ro; belt = [(Sr, 1120), (0, 1125), (2600, 1125), (3300, 1110), (3900, 1052), (Sf - 220, 985), (Sf, 930)]; bl = pch(belt); c = std('van', wb, fo, ro, 1010, 2580, 345, 225, 330, belt, [(300, -70), (420, -14), (560, 0), (760, -6), (880, -36), (960, -90), (1060, -190)], [(300, -44), (420, -16), (560, -2), (800, 0), (1000, -4), (1130, -14)], [(300, -40), (420, -6), (560, 0), (1000, -4), (1130, -10)], 3640, 2700, -1180, -1215, 998, 868, [(-1300, 2480), (-600, 2500), (1500, 2520), (2300, 2500), (2700, 2430)], fr=.9, rrn=.45, rc=48, crown=[(Sr, 4), (3000, 20), (3640, 70), (Sf - 300, 60), (Sf, 8)])
    c['gb'] = [(3640, 0), (3600, 500), (3480, 820), (3260, 968), (2700, 996), (1200, 998), (-600, 998), (-1060, 990), (-1190, 930), (-1212, 520), (-1215, 0)]; c['gr'] = [(2700, 0), (2676, 440), (2590, 740), (2420, 850), (2000, 866), (900, 868), (-500, 868), (-1000, 862), (-1150, 800), (-1178, 450), (-1180, 0)]; c['bulge'] = 30; c['skip'] = (-2000, 3200)
    c.update(gap=48, lipm='plast', lip=26, wk='steel', glass=dict(ws=([(-.92, .05, 40), (.92, .05, 40), (.86, .66, 40), (-.86, .66, 40)], True), fd=([(1.13, .04, 24), (1.66, .04, 20), (1.66, .58, 24), (1.3, .58, 50)], False), rw=([(3.34, .1, 30), (3.93, .1, 30), (3.93, .56, 30), (3.34, .56, 30)], False)), gseams=[[(1.73, 0), (1.73, .9)], [(2.35, 0), (2.35, .86)], [(1.73, .86), (2.35, .86)], [(3.985, .02), (3.985, .95)]], seams=[[(3020, 380), (3010, 900), (3000, 1118)], [(2060, 380), (2060, 1118)], [(2060, 380), (3020, 380)], [(860, 380), (860, 1118)], [(860, 380), (2060, 380)]], front=[([(-700, 350, 40), (700, 350, 40), (620, 540, 40), (-620, 540, 40)], 'plast', 3, True), ([(-560, 720, 30), (560, 720, 30), (600, 900, 30), (-600, 900, 30)], 'rubb', 3, True), ([(-572, 800, 4), (572, 800, 4), (576, 822, 4), (-576, 822, 4)], 'silver', 6, True), plateq(630)] + lampset(0, 770, 960, 690, 1010), rear=[plateq(820)], handles=[(2200, 1000)], mirr=(3150, 1390, 1130)); return c
def vanrear(L): e = L.L; return [([(e - 800, 700, 14), (e - 690, 700, 14), (e - 690, 1100, 14), (e - 800, 1100, 14)], 'tail', 4, False), ([(e - 790, 720, 8), (e - 700, 720, 8), (e - 700, 830, 8), (e - 790, 830, 8)], 'brake', 7, False), ([(e - 790, 980, 8), (e - 700, 980, 8), (e - 700, 1080, 8), (e - 790, 1080, 8)], 'indl', 7, False)]
def bus():
    wb, Sf, Sr, W = 6000, 8750, -3250, 1275; b = use(Bike('bus', wb, 480, 480, [0, 1, 0, 1])); b.mats.update(EX); kit.CEN = (wb / 2, 1500); H = 3000
    c = dict(plan=[(Sf, 0), (Sf - 30, W * .5), (Sf - 110, W * .8), (Sf - 260, W * .955), (Sf - 620, W), (Sf - 1500, W), (2750, W), (Sr + 1500, W), (Sr + 420, W), (Sr + 150, W * .955), (Sr + 60, W * .82), (Sr + 14, W * .5), (Sr, 0)], belt=[(Sr, 2890), (Sf, 2890)], df=[(320, -60), (460, -8), (640, 0), (1100, -10), (1900, -70), (2700, -190), (2890, -270)], ds=[(320, -26), (440, -4), (640, 0), (1200, 0), (2300, -40), (2700, -72), (2890, -120)], dr=[(320, -30), (460, 0), (1200, 0), (2500, -40), (2890, -110)], r=480, tw=1120, ww=290, sill=330, ax=(0, wb), gap=60, nt=17, da=170, crown=[(Sr, 10), (Sr + 300, 100), (Sf - 400, 100), (Sf, 10)], lipm='rubb', lip=22, deckm='white2'); L = body(c); f, s, e = AH(L), S(L), L.L
    y0, y1 = 1330, 2480; patch(f, [(-1420, 1150, 60), (1420, 1150, 60), (1300, 2520, 60), (-1300, 2520, 60)], 'rubb', 5, both=True, res=55); patch(f, [(-1395, 1175, 60), (1395, 1175, 60), (1275, 2495, 60), (-1275, 2495, 60)], 'glassd', 12, both=True, res=55); xs = [7300, 5820, 4340, 2860, 1380, -100, -1580, -2700]
    for a0, a1 in zip(xs, xs[1:]): patch(s, [(a1 + 25, y0, 40), (a0 - 25, y0, 40), (a0 - 25, y1, 40), (a1 + 25, y1, 40)], 'glassd', 4, res=160)
    patch(s, [(-2760, y0 - 20, 10), (7330, y0 - 20, 10), (7330, y1 + 20, 10), (-2760, y1 + 20, 10)], 'rubb', 2, res=200); patch(f, [(-700, 2580, 20), (700, 2580, 20), (690, 2790, 20), (-690, 2790, 20)], 'dkin', 4, both=True); patch(f, [(-560, 2620, 6), (560, 2620, 6), (556, 2750, 6), (-556, 2750, 6)], ((236, 150, 20), 0, .3, 0, 4 + 20), 7, both=True)
    patch(f, [(e - 1000, 1500, 60), (e, 1500), (e, 2350), (e - 960, 2350, 60)], 'glassd', 4, res=120); [patch(s, [(x0, 350, 10), (x1, 350, 10), (x1, 560, 10), (x0, 560, 10)], ((236, 236, 234), 0, .3, 0, 0), 3, res=200) for x0, x1 in ((Sr + 500, -590), (590, 5400), (6600, 7440))]
    for d in ((7480, 8060), (3500, 4640)): V = lambda q: q; [strip(lambda x, y, o=0.: L.P(L.s2a(x), y, o) * [1, 1, -1], [(x, 380), (x, 2500)], 'rubb', 24, 5, mirror=False, step=300) for x in d]; patch(lambda x, y, o=0.: L.P(L.s2a(x), y, o) * [1, 1, -1], [(d[0] + 40, 480, 30), (d[1] - 40, 480, 30), (d[1] - 40, 2440, 30), (d[0] + 40, 2440, 30)], 'glassd', 5, mirror=False, res=160)
    for p in lampset(0, 620, 800, 900, 1330): patch(f, p[0], p[1], p[2])
    for x in ([(e - 1240, 700, 20), (e - 1080, 700, 20), (e - 1080, 1250, 20), (e - 1240, 1250, 20)], ): patch(f, x, 'tail', 4); patch(f, [(e - 1220, 720, 10), (e - 1100, 720, 10), (e - 1100, 860, 10), (e - 1220, 860, 10)], 'brake', 7); patch(f, [(e - 1220, 1090, 10), (e - 1100, 1090, 10), (e - 1100, 1230, 10), (e - 1220, 1230, 10)], 'indl', 7)
    for q in (plateq(520), ): patch(f, q[0], q[1], q[2], both=True)
    patch(lambda x, y, o=0.: L.P(e - x, y, o), [(-260, 760, 8), (260, 760, 8), (260, 872, 8), (-260, 872, 8)], 'plat', 8, both=True); box((1200, 3010, 0), (2600, 200, 1700), 'white2', 60); box((5200, 3000, 0), (900, 150, 1100), 'white2', 50); tube([(Sf - 260, 2620, 1230), (Sf + 120, 2560, 1330), (Sf + 170, 2300, 1330)], 22, 'plast', 8, mirror=True); ell((Sf + 160, 2150, 1330), (50, 210, 110), 'plast')
    with node('wheel'): wheel(480, 290, kind='truck')
    b.meta = dict(tw=1120, ax=[0, wb], r=480, hw=W, s0=Sr, s1=Sf, hh=H, dual=0); return b
def truck():
    wb, Sf, Sr = 4900, 6270, 3950; W = 1240; b = use(Bike('truck', wb, 490, 490, [0, 1, 0, 1])); b.mats.update(EX); kit.CEN = ((Sf + Sr) / 2, 1800)
    c = dict(plan=[(Sf, 0), (Sf - 26, W * .5), (Sf - 90, W * .8), (Sf - 230, W * .95), (Sf - 420, W), (Sf - 900, W), (Sf - 1100, W), (Sf - 1400, W), (Sr + 260, W), (Sr + 60, W * .97), (Sr + 10, W * .86), (Sr + 2, W * .5), (Sr, 0)], belt=[(Sr, 3060), (Sf - 500, 3060), (Sf, 3000)], df=[(430, -50), (560, -6), (760, 0), (1500, -20), (2100, -80), (2700, -260), (3060, -470)], ds=[(430, -20), (640, 0), (1600, 0), (2500, -30), (3060, -90)], dr=[(430, -10), (3060, -40)], r=490, tw=1060, ww=300, sill=440, ax=(wb,), gap=64, nt=18, da=110, crown=[(Sr, 10), (Sr + 260, 40), (Sf - 500, 46), (Sf - 120, 24), (Sf, 6)], lipm='plast', lip=40); L = body(c); f, s, e = AH(L), S(L), L.L
    patch(f, [(-1240, 1700, 50), (1240, 1700, 50), (1130, 2560, 60), (-1130, 2560, 60)], 'rubb', 6, both=True, res=55); patch(f, [(-1215, 1730, 50), (1215, 1730, 50), (1105, 2535, 60), (-1105, 2535, 60)], 'glassd', 14, both=True, res=55); patch(s, [(4640, 1760, 40), (5560, 1700, 40), (5420, 2480, 60), (4640, 2480, 40)], 'glassd', 4, res=100); patch(f, [(-900, 900, 40), (900, 900, 40), (860, 1560, 40), (-860, 1560, 40)], 'rubb', 9, both=True, res=50); [patch(f, [(-840, y, 6), (840, y, 6), (840, y + 26, 6), (-840, y + 26, 6)], 'silver', 16, both=True) for y in (1080, 1240, 1400)]
    for p in lampset(0, 640, 830, 880, 1240): patch(f, p[0], p[1], p[2])
    for q in ([(4560, 620), (4560, 2560)], [(5660, 1150), (5640, 1650), (5480, 2560)], [(4560, 2560), (5480, 2560)]): strip(s, q, 'rubb', 9, 2, step=160)
    q = plateq(560); patch(f, q[0], q[1], q[2], both=True); tube([(Sf - 300, 2500, 1150), (Sf + 60, 2480, 1420), (Sf + 60, 2200, 1440)], 20, 'plast', 8, mirror=True); ell((Sf + 40, 2150, 1440), (50, 250, 115), 'plast'); tube([(Sf - 420, 3090, -1000), (Sf - 420, 3090, 1000)], 14, 'silver', 6)
    # doboz, alváz, lökhárító, tartályok
    B0, B1 = -2900, 3800; box(((B0 + B1) / 2, 2420, 0), (B1 - B0, 2560, 2540), 'white2', 26); box(((B0 + B1) / 2, 1120, 0), (B1 - B0, 70, 2556), 'grey2', 10); box(((B0 + B1) / 2, 3712, 0), (B1 - B0 + 8, 34, 2562), 'grey2', 8)
    for y in (1700, 2500): box(((B0 + B1) / 2 , y, 0), (B1 - B0 - 500, 300 if y < 2000 else 34, 2546), 'paint2', 10)
    for w in (-420, 420): box((900, 900, w), (7600, 240, 90), 'plast', 10)
    for x in (B0 - 4,): box((x, 2400, 0), (14, 2400, 30), 'rubb', 4); [box((x - 4, 2400, w), (30, 2440, 26), 'grey2', 8) for w in (-700, -320, 320, 700)]
    box((B0 + 40, 760, 0), (90, 130, 2400), 'grey2', 20); [box((B0 - 16, 930, w), (40, 130, 380), 'tail', 14) for w in (-960, 960)]; [box((B0 - 26, 930, w * 1.02), (40, 90, 110), 'brake', 12) for w in (-960, 960)]; [box((B0 - 26, 930, w), (40, 90, 100), 'indl' if w > 0 else 'indr', 12) for w in (-1090, 1090)]; box((2700, 780, 930), (1100, 520, 520), 'alud', 60); box((2700, 780, -930), (900, 520, 520), 'plast', 40)
    for x in (-640, 640): box((x, 1070, 0), (24, 60, 2300), 'plast', 6)
    with node('wheel'): wheel(490, 300, kind='truck')
    b.meta = dict(tw=1060, ax=[0, wb], r=490, hw=1270, s0=B0, s1=Sf, hh=3730, dual=1); return b
def build(n):
    if n == 'bus': return bus()
    if n == 'truck': return truck()
    c = dict(hatch=hatch, sedan=sedan, estate=lambda: sedan(True), suv=suv, van=van)[n](); L = Lower(c); c['rear'] = c['rear'] + (vanrear(L) if n == 'van' else rearset(L, *dict(hatch=(690, 880), sedan=(700, 860), estate=(690, 900), suv=(800, 1010))[n]) + [([(-620, 250, 30), (0, 250), (0, 360), (-560, 360, 30)], 'plast', 3, False)][:0]); return car(c)
if __name__ == '__main__':
    import time
    for n in sys.argv[1:] or ['hatch', 'sedan', 'estate', 'suv', 'van', 'truck', 'bus']:
        for LOW in (False, True):
            t = time.time(); b = build(n); plate_uv(b)
            for k, Ls in b.g.items(): b.g[k] = [(p[0] * .25, *p[1:]) for p in Ls]
            ambient(b, .16, 24); [p[3].__setitem__((slice(None), 3), np.maximum(p[3][:, 3], 205)) for Ls in b.g.values() for p in Ls if LOW and p[3].shape[1] > 3]; wb = b.wb; b.wb = wb * .25; W = [k for k in b.g if k[0] == 'wheel']
            for k in W: b.g[k] = [(p[0] + [wb * .125, 0, 0], *p[1:]) for p in b.g[k]] # a mentés a tengelytáv felét levonja
            print(n, tris(b), 'háromszög', kit.save(b, f'{OUT}/{n}{"_l" if LOW else ""}.bin', ao=False) // 1024, 'KB', f'{time.time() - t:.1f} s', flush=True)
