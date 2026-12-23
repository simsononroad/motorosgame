"""Motoralkatrészek a kit.py primitíveiből: kerék, gumi, fék, villa, kormány, blokk, kipufogó, lánc…"""
from kit import *
import kit
def bk(): return kit.B
def wp(p): return kit.warp(A([p], float))[0].tolist()
def polar(a, r): return r * math.cos(a), r * math.sin(a)
# ------------------------------------------------------------------ kerekek
def tyre(c, R, W, rim, style='sport', rw=None):
    b = bk(); rw = rw or W * .72; H = R - rim; d = dict(sport=.25, road=.2, dual=.13, knob=.09, classic=.22)[style]; th = np.linspace(-1, 1, 13 if not b.lod else 7); tw = W * (.5 if style != 'knob' else .46); cr = [(R - W * d * (abs(t) ** 2.1), tw * math.sin(t * pi / 2 * .93) / math.sin(pi / 2 * .93)) for t in th]
    side = [(rim - 4, rw / 2 - 6), (rim + 5, rw / 2 + 1), (rim + H * .28, W * .485), (rim + H * .5, W * .5)]; pr = [(r, -w) for r, w in side] + cr + [(r, w) for r, w in side[::-1]]; pr = A(pr, float); L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pr, axis=0), axis=1))]; n = (72 if style in ('dual', 'knob') else 64) if not b.lod else 28; sub = 2 if style in ('dual', 'knob') and not b.lod else 1; n *= sub
    a = np.arange(n + 1) * 2 * pi / n; rp = dict(sport=7, road=9, dual=12, knob=14, classic=12)[style]; Q = np.zeros((n + 1, len(pr), 3)); U = np.zeros((n + 1, len(pr), 2)); i0, i1 = 4, len(pr) - 4
    for i, t in enumerate(a):
        r = pr[:, 0].copy()
        if style in ('dual', 'knob') and not b.lod: k = np.arange(len(pr)); m = (k >= i0) & (k < i1) & (np.abs(pr[:, 1]) > W * .22); r[m] -= np.where((i // 2 + (pr[m, 1] > 0)) % 2 == 1, 0, 6.5 if style == 'dual' else 10)
        Q[i] = np.c_[c[0] + np.cos(t) * r, c[1] + np.sin(t) * r, pr[:, 1]]; U[i] = np.c_[L / L[-1], np.full(len(pr), i / n)]
    V = Q.reshape(-1, 3); m = len(pr); I, J = np.meshgrid(np.arange(n), np.arange(m - 1), indexing='ij'); I, J = I.ravel(), J.ravel(); F = np.r_[np.c_[I * m + J, (I + 1) * m + J, (I + 1) * m + J + 1], np.c_[I * m + J, (I + 1) * m + J + 1, I * m + J + 1]]; dr = np.gradient(pr, axis=0); nr = np.c_[dr[:, 1], -dr[:, 0]]; nr /= np.linalg.norm(nr, axis=1)[:, None]; N = np.stack([np.c_[np.cos(t) * nr[:, 0], np.sin(t) * nr[:, 0], nr[:, 1]] for t in a]).reshape(-1, 3)
    f = F[0]; cc = np.cross(V[f[1]] - V[f[0]], V[f[2]] - V[f[0]]); F = F if cc @ N[f[0]] > 0 else F[:, ::-1]; add(V, F, 'tyre', None if style in ('dual', 'knob') and not b.lod else N, deg=32, uv=U.reshape(-1, 2), group='tyre'); b.meta.setdefault('tyres', {})[b.node] = dict(style=style, rep=rp, W=W, R=R)
def rimring(c, rim, rw, m, deep=26, edge=None):
    h = rw / 2; lathe([(rim + 9, -h - 3), (rim + 9, -h + 3), (rim - 3, -h + 9), (rim - 18, -h * .45), (rim - 18, h * .45), (rim - 3, h - 9), (rim + 9, h - 3), (rim + 9, h + 3), (rim + 1, h + 4), (rim - 10, h - 2), (rim - deep, h * .55), (rim - deep - 4, 0), (rim - deep, -h * .55), (rim - 10, -h + 2), (rim + 1, -h - 4)], (c[0], c[1], 0), (0, 0, 1), m, 72, closed=True, deg=42)
    if edge: [lathe([(rim + 7, sg * (h + 3.4)), (rim + 1.5, sg * (h + 4.6)), (rim - 1, sg * (h + 4.2))], (c[0], c[1], 0), (0, 0, 1), edge, 72, orient=False) for sg in (1, -1)]
def rsec(w, t, r=.32): # lekerekített téglalap keresztmetszet (8 pont)
    a, b, q = w / 2, t / 2, min(w, t) * r; return [(-a + q, -b), (a - q, -b), (a, -b + q), (a, b - q), (a - q, b), (-a + q, b), (-a, b - q), (-a, -b + q)]
def spoke(c, a0, r0, r1, w0, w1, t0, t1, m, z0=0., z1=0., a1=None, bow=0., k=4):
    a1 = a0 if a1 is None else a1; S = []
    for q in np.linspace(0, 1, k): a = a0 + (a1 - a0) * q; r = r0 + (r1 - r0) * q; w = w0 + (w1 - w0) * q - bow * math.sin(q * pi); t = t0 + (t1 - t0) * q; z = z0 + (z1 - z0) * q; er = (math.cos(a), math.sin(a)); et = (-er[1], er[0]); S.append([(c[0] + er[0] * r + et[0] * x, c[1] + er[1] * r + et[1] * x, z + y) for x, y in rsec(w, t)])
    loft(S, m, 2, 1, True, caps=(False, False), deg=44)
def cast(c, R, W, rimR, rimW, style='sport', spokes=5, kind='Y', m='black', hub=38, edge=None, a=None, hw=62, w=(30, 20), deep=26, phase=0.):
    """öntött felni: kind 'I' egyenes, 'Y' villás, 'V' páros"""
    tyre(c, R, W, rimR, style, rimW); rimring(c, rimR, rimW, m, deep, edge); r1 = rimR - deep + 4; h = hw / 2
    lathe([(12, -h), (hub - 4, -h), (hub, -h + 5), (hub - 3, -h * .3), (hub - 3, h * .3), (hub, h - 5), (hub - 4, h), (12, h)], (c[0], c[1], 0), (0, 0, 1), m, 32, closed=True)
    for i in range(spokes):
        q = phase + i * 2 * pi / spokes; T = rimW * .42
        if kind == 'I': spoke(c, q, hub - 6, r1, w[0], w[1], hw * .7, T, m, bow=w[0] * .2, k=5)
        elif kind == 'Y':
            rm = hub + (r1 - hub) * .34; spoke(c, q, hub - 6, rm + 6, w[0] * 1.15, w[0], hw * .72, T * 1.05, m); d = (a or .3)
            for s in (-1, 1): spoke(c, q + s * .03, rm - 4, r1, w[0] * .62, w[1] * .82, T, T * .9, m, a1=q + s * d, k=5)
        elif kind == 'V':
            d = (a or .2)
            for s in (-1, 1): spoke(c, q + s * d * .35, hub - 6, r1, w[0] * .7, w[1] * .75, hw * .66, T * .9, m, a1=q + s * d, k=5)
def wire(c, R, W, rimR, rimW, style='dual', m='rimgold', n=36, hub=(30, 46, 74), hm='black', sm='steel', cross=.42, seg=3):
    """küllős kerék; hub = (agy sugár, perem sugár, perem táv)"""
    tyre(c, R, W, rimR, style, rimW); rimring(c, rimR, rimW, m, 17); rb, rf, hw = hub; h = hw / 2; lathe([(10, -h - 8), (rf - 8, -h - 8), (rf, -h - 3), (rf, -h + 3), (rb, -h + 12), (rb, h - 12), (rf, h - 3), (rf, h + 3), (rf - 8, h + 8), (10, h + 8)], (c[0], c[1], 0), (0, 0, 1), hm, 36, closed=True)
    n = n if not bk().lod else n // 2
    for i in range(n):
        s = 1 if i % 2 else -1; g = 1 if (i // 2) % 2 else -1; a1 = (i // 2) * 4 * pi / n + (2 * pi / n if s > 0 else 0); a = a1 - g * cross * 2.4; p0 = (c[0] + math.cos(a) * (rf - 4), c[1] + math.sin(a) * (rf - 4), s * h); p1 = (c[0] + math.cos(a1) * (rimR - 15), c[1] + math.sin(a1) * (rimR - 15), s * 5); tube([p0, p1], 1.9, sm, 5 if not bk().lod else 3, raw=True, cap=False)
        if not bk().lod: e = A(p1) - A(p0); e /= np.linalg.norm(e); tube([A(p1) - e * 14, A(p1)], 3.4, 'alu', 6, raw=True, cap=False)
def disc(c, r, w, ri=None, t=5., wave=0, holes=40, m='disc', carrier='black', bolts_=5, hub=42, rows=2, cw=0., mirror=False):
    b = bk(); ri = ri or r * .72; n = 90 if not b.lod else 30; out = [(c[0] + (r - (wave and 5 * (.5 + .5 * math.cos(a * wave)))) * math.cos(a), c[1] + (r - (wave and 5 * (.5 + .5 * math.cos(a * wave)))) * math.sin(a)) for a in np.arange(n) * 2 * pi / n]; inn = [(c[0] + (ri + (wave and 4 * math.cos(a * wave))) * math.cos(a), c[1] + (ri + (wave and 4 * math.cos(a * wave))) * math.sin(a)) for a in np.arange(n // 2) * 4 * pi / n]; H = []
    if not b.lod and holes:
        for i in range(holes): a = i * 2 * pi / holes; q = i % (rows + 1); rr = ri + (r - ri) * (.22 + .28 * q * 2 / max(rows, 1)); H.append(circ(c[0] + rr * math.cos(a), c[1] + rr * math.sin(a), 3.6, 6))
    for s in (1, -1) if mirror else (1,):
        w2 = w * s; loops = [inn] + H if not b.lod else [inn]; lo = outline(out, 1e3); X, F = tri2d([lo if area(lo) > 0 else lo[::-1]] + [(lambda L: L[::-1] if area(L) > 0 else L)(A(h, float)) for h in loops])
        for z, f in ((w2 + t / 2, F), (w2 - t / 2, F[:, ::-1])): add(np.c_[X, np.full(len(X), z)], f, m, np.tile([0, 0, 1. if z > w2 else -1.], (len(X), 1)))
        for L, o in ((A(out), 1), (A(inn), -1)): k = len(L); i = np.arange(k); j = (i + 1) % k; d = (L - A(c)) * o; d /= np.linalg.norm(d, axis=1)[:, None]; V = np.r_[np.c_[L, np.full(k, w2 + t / 2)], np.c_[L, np.full(k, w2 - t / 2)]]; f = np.r_[np.c_[i, i + k, j + k], np.c_[i, j + k, j]]; f = f if o < 0 else f[:, ::-1]; cc = np.cross(V[f[0, 1]] - V[f[0, 0]], V[f[0, 2]] - V[f[0, 0]]); f = f if cc[:2] @ d[0] > 0 else f[:, ::-1]; add(V, f, m, np.r_[np.c_[d, np.zeros(k)], np.c_[d, np.zeros(k)]])
        z = w2 - s * (3 + cw); lathe([(hub * .55, -3), (hub + 6, -3), (hub + 6, 3), (hub * .55, 3)], (c[0], c[1], z), (0, 0, 1), carrier, 28, closed=True)
        for i in range(bolts_ * 2): a = i * pi / bolts_; r2 = ri + 7; spoke(c, a, hub, r2, 17, 12, 5, 5, carrier, z, z + s * (3 + cw * .6), k=2); bolt((c[0] + r2 * math.cos(a), c[1] + r2 * math.sin(a), w2 + s * t / 2), (0, 0, s), 6.5, 'steel', 2)
def caliper(p, rw=0., w=0., m='black', sz=1., pads=2, txt=None):
    """radiális féknyereg a tárcsa síkja (w) körül; helyi rendszer: s = hossz"""
    with at((p[0], p[1], w), rw=rw, sc=sz):
        for s in (1, -1): plate([(-62, -20, 10), (-58, 24, 12), (-30, 34, 14), (30, 34, 14), (58, 24, 12), (62, -20, 10), (34, -30, 10), (-34, -30, 10)], s * 8, s * 34, m, 5); [cyl((x, 2, s * 33), (x, 2, s * 37.5), 14.5, m, 20, ch=2) for x in (-26, 26)] if not bk().lod else None
        plate([(-44, 20, 6), (-40, 33, 6), (40, 33, 6), (44, 20, 6)], -10, 10, m, 2); [bolt((x, 8, 34), (0, 0, 1), 6, 'steel', 4) for x in (-52, 52)]; box((0, -4, 0), (92, 34, 11), 'dark', 4)
def caliper1(p, rw=0., w=0., m='gold', side=1): # úszónyereg (egy/két dugattyús)
    with at((p[0], p[1], w), rw=rw):
        plate([(-48, -18, 8), (-44, 22, 12), (44, 22, 12), (48, -18, 8), (0, -26, 14)], side * 7, side * 34, m, 6); plate([(-40, 14, 6), (-36, 28, 8), (36, 28, 8), (40, 14, 6)], -side * 16, side * 10, m, 4); plate([(-38, -14, 8), (-34, 20, 8), (34, 20, 8), (38, -14, 8)], -side * 26, -side * 12, m, 5); [cyl((x, 0, side * 33), (x, 0, side * 38), 12, 'dark', 16, ch=2) for x in (-20, 20)]; [bolt((x, -2, side * 30), (0, 0, side), 5.5, 'steel') for x in (-44, 44)]
# ------------------------------------------------------------------ futómű
def fork(rake, low, off=30, wf=105, usd=True, ro=27, ri=21.5, top=None, split=.5, mo='black', mi='steel', ml=None, lowcut=0., foot=None, dust=True, steer=38, stem=True, cl=(44, 30), clm='black', brk=None):
    """low = villaszár tengelyének pontja a tengely magasságában (s,h); top = villaszár teteje h; split = külső cső vége (arány)"""
    b = bk(); t = math.radians(rake); u = A([-math.sin(t), math.cos(t)]); lo = A(low, float); ht = top; L = (ht - lo[1]) / u[1]; p = lambda q, w=0: (lo[0] + u[0] * q, lo[1] + u[1] * q, w); b.meta['fork'] = dict(u=u.tolist(), low=list(low), rake=rake); f = L * split
    for s in (1, -1):
        w = s * wf
        if usd:
            with node('steer'): cyl(p(f, w), p(L, w), ro, mo, 28, ch=1.5); cyl(p(f - 1, w), p(f + 16, w), ro + 2.2, mo, 28, ch=1.5); lathe([(0.01, 5), (8, 5), (9, 7), (ro - 5, 7), (ro - 3, 4), (ro - 3, 0)], p(L, w), (*u, 0), 'alud', 24, orient=False)
            with node('fork'): cyl(p(40, w), p(f + 150, w), ri, mi, 24)
        else:
            with node('steer'): cyl(p(f - 60, w), p(L, w), ri, mi, 24); lathe([(0.01, 6), (7, 6), (8, 9), (ri - 2, 9), (ri + 1, 5), (ri + 1, 0)], p(L, w), (*u, 0), 'alud', 24, orient=False)
            with node('fork'): lathe([(0.01, 0)] + [(ro + x, y) for x, y in ((-2, 0), (0, 2))] + [(ro + t, 12 + (f - 12) * t) for t in (.08, .16, .26, .38, .5, .62, .74, .85, .94, 1.)] + [(0.01, f + 10)], p(-10, w), (*u, 0), ml or mo, 28); cyl(p(f - 3, w), p(f + 13, w), ro + 3.5, 'rubber' if dust else ml or mo, 28, ch=2)
        with node('fork'):
            if usd or foot: # tengelycsonk
                ft = foot or 1.; ax = (b.wb, b.rf); q0 = p(72 * ft, w); S = []; ml_ = ml or 'black'
                for (x, y), r1, r2 in (((q0[0], q0[1]), ri + 6, ri + 6), ((lo[0] + u[0] * 45, lo[1] + u[1] * 45), ri + 7, ri + 7), (((lo[0] + ax[0]) / 2 + 2, (lo[1] + ax[1]) / 2 + 12), ri + 7, ri + 2), ((ax[0] + 1, ax[1] - 4), ri + 3, ri - 1), ((ax[0] + 5, ax[1] - 22), ri - 6, ri - 8)): S.append([(x + r1 * math.cos(a) * u[1], y - r1 * math.cos(a) * u[0], w + r2 * math.sin(a)) for a in np.arange(12) * pi / 6])
                loft(S, ml_, 3, 1, True); bolts([(lo[0] - 8, lo[1] - 6), (lo[0] - 14, lo[1] + 12)], w + s * (ri + 3), 4.5, 'steel', s)
            cyl((b.wb, b.rf, w - s * 24), (b.wb, b.rf, w + s * (ri + 6)), 13, 'alud', 20, ch=2)
    if stem:
        with node('steer'):
            for q, th, m2, r in ((L - cl[0], 26, clm, 8), (f + 62 if usd else f + 105, 34, clm, 10)):
                c = p(q); with_ = [(steer + 22, 34), (steer + 20, -34)]
                with at(c, rw=-rake):
                    with at((0, 0, 0), rs=-90): plate([(-steer - 24, -30, 18), (-steer - 24, 30, 18), (-14, wf + ro + 9, 18), (ro + 7, wf + ro + 9, 20), (ro + 9, wf - ro - 8, 16), (-4, 38, 20), (-4, -38, 20), (ro + 9, -wf + ro + 8, 16), (ro + 7, -wf - ro - 9, 20), (-14, -wf - ro - 9, 18)], -th / 2, th / 2, m2, 3)
            cyl((p(L - cl[0] + 10)[0] - steer * u[1], p(L - cl[0] + 10)[1] + steer * u[0], 0), (p(L - cl[0] + 24)[0] - steer * u[1], p(L - cl[0] + 24)[1] + steer * u[0], 0), 16, 'alud', 20, ch=3)
        cyl((p(f + 80)[0] - steer * u[1], p(f + 80)[1] + steer * u[0], 0), (p(L - cl[0] - 14)[0] - steer * u[1], p(L - cl[0] - 14)[1] + steer * u[0], 0), 32, 'black', 24)
    b.meta['steer'] = dict(p=[lo[0] - steer * u[1] , lo[1] + steer * u[0]], u=u.tolist()); return p, L, f
def shock(a, b_, R=36, sm='red', body='alud', r=5.5, turns=7): a, b_ = A(a, float), A(b_, float); d = (b_ - a); q = lambda t: a + d * t; cyl(q(0), q(.34), 20, body, 20, ch=2); cyl(q(.3), q(.98), 9, 'steel', 14); spring(q(.18), q(.86), R, r, turns, sm); lathe([(R + 4, 0), (R + 4, 6), (12, 8), (12, 0)], q(.16), d, 'black', 24, closed=True); lathe([(R + 4, 0), (R + 4, 6), (12, 8), (12, 0)], q(.85), d, 'black', 24, closed=True); [cyl(q(t) - A([0, 0, 18]), q(t) + A([0, 0, 18]), 13, 'black', 16) for t in (0, 1)]
def sprocket(c, r, w, t=7, m='alud', teeth=42, hub=40, holes=5):
    b = bk(); n = teeth if not b.lod else 20; P = []
    for i in range(n): a = i * 2 * pi / n; P += [(c[0] + (r - 5) * math.cos(a - .3 * 2 * pi / n), c[1] + (r - 5) * math.sin(a - .3 * 2 * pi / n), 0), (c[0] + (r + 4) * math.cos(a), c[1] + (r + 4) * math.sin(a), 0)]
    plate(P, w - t / 2, w + t / 2, m, 1.2, [circ(c[0] + (r + hub) * .5 * math.cos(a), c[1] + (r + hub) * .5 * math.sin(a), (r - hub) * .3, 10) for a in np.arange(holes) * 2 * pi / holes] if holes else (), step=99); bolts([(c[0] + (hub + 2) * math.cos(a + .6), c[1] + (hub + 2) * math.sin(a + .6)) for a in np.arange(6) * pi / 3], w + math.copysign(t / 2, w), 6, 'steel', 1 if w > 0 else -1)
def chain(f, rf_, r, rr_, w, m='chain', sag=8):
    """lánc két lánckerék körül"""
    b = bk(); f, r = A(f, float), A(r, float); d = f - r; L = np.linalg.norm(d); a = math.atan2(d[1], d[0]); g = math.asin((rr_ - rf_) / L); up = a + pi / 2 - g; dn = a - pi / 2 + g; P = []
    for t in np.linspace(up, dn + 2 * pi, 22): P.append(r + rr_ * A([math.cos(t), math.sin(t)]))
    f0 = f + rf_ * A([math.cos(dn), math.sin(dn)]); r0 = P[-1]; P += [r0 + (f0 - r0) * t - A([0, sag * 4 * t * (1 - t)]) for t in np.linspace(0, 1, 12)[1:-1]]
    for t in np.linspace(dn, up, 10): P.append(f + rf_ * A([math.cos(t), math.sin(t)]))
    P = A(P + [P[0]]); s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; n = int(round(s[-1] / 15.875 / 2) * 2); q = np.linspace(0, s[-1], n + 1); X = np.c_[np.interp(q, s, P[:, 0]), np.interp(q, s, P[:, 1])]
    if b.lod: tube(np.c_[X[::3], np.full(len(X[::3]), w)], 7, m, 4, raw=True, cap=False); return
    for i in range(n):
        p, e = X[i], X[i + 1]; c = (p + e) / 2; t = e - p; an = math.degrees(math.atan2(t[1], t[0])); z = 8.5 if i % 2 else 6
        with at((c[0], c[1], w), rw=an):
            V = A([(-13, 0), (-10, 6.6), (-3, 5.2), (3, 5.2), (10, 6.6), (13, 0), (10, -6.6), (3, -5.2), (-3, -5.2), (-10, -6.6)], float); k = 10; ii = np.arange(1, k - 1); f_ = np.c_[np.zeros(k - 2, int), ii, ii + 1]
            for sg in (1, -1): v = np.r_[np.c_[V, np.full(k, sg * z)], np.c_[V, np.full(k, sg * (z - 2))]]; j = np.arange(k); ff = np.r_[f_, np.c_[j, j + k, (j + 1) % k + k], np.c_[j, (j + 1) % k + k, (j + 1) % k]]; add(v, ff if sg < 0 else ff[:, ::-1], m, deg=20)
            add(A([[-8 + 4.5 * math.cos(o), 4.5 * math.sin(o), zz] for zz in (-6, 6) for o in np.arange(6) * pi / 3]), A([[j, (j + 1) % 6, (j + 1) % 6 + 6] for j in range(6)] + [[j, (j + 1) % 6 + 6, j + 6] for j in range(6)]), 'steel')
# ------------------------------------------------------------------ kezelőszervek
def grip(a, b_, m='rubber', r=16.5, end='black'):
    a, b_ = A(a, float), A(b_, float); d = b_ - a; L = np.linalg.norm(d); n = 14; pr = [(0.01, 0), (r + 3, 0), (r + 3, 5)] + [(r + (1.2 if i % 2 else -.4), 7 + (L - 14) * i / (n * 2)) for i in range(n * 2 + 1)] + [(r + 2, L - 6), (r + 2, L), (0.01, L)]; lathe(pr, a, d, m, 20, deg=50); u = d / L
    if end: lathe([(0.01, 24), (13, 24), (16, 20), (17, 6), (14, 0), (0.01, 0)], b_, d, end, 20)
def lever(p0, p1, m='alu', side=1, r=6.5): # tengelytől a végéig ívben
    p0, p1 = A(p0, float), A(p1, float); d = p1 - p0; q = lambda t, o: p0 + d * t + A(o, float); tube([q(0, (0, 0, 0)), q(.2, (10, 0, 0)), q(.45, (13, -1, 0)), q(.75, (8, -2, 0)), q(.93, (4, -2, 0)), q(1, (6, -2, 0))], [r * 1.25, r * 1.1, r, r * .9, r * .85, r * 1.15], m, 10, el=1.3)
def controls(gL, gI, clutch=True, lever_m='alu', res='box', hyd=False, bar=11, heat=False, guard=None, dz=0):
    """bal oldal pozitív w; gI = markolat belső vége, gL = külső vége; tükrözve jobbra (fék, gáz)"""
    for sg in (1, -1):
        a, e = A([gI[0], gI[1], gI[2] * sg], float), A([gL[0], gL[1], gL[2] * sg], float); u = (e - a) / np.linalg.norm(e - a); grip(a, e); c = a - u * 24; ang = math.degrees(math.atan2(u[0], abs(u[2]))) * -1
        with at(c, rh=-ang * sg): box((0, 0, 0), (46, 50, 40), 'black', 12); box((-20, 6, sg * 2), (16, 34, 30), 'black', 6); box((-28, 12, sg * 2), (5, 9, 12), 'red' if sg < 0 else 'dark', 2); box((-28, -4, sg * 6), (6, 10, 14), 'dark', 3); box((-27, -15, sg * 2), (5, 7, 16), 'grey' if sg > 0 else 'yellow', 2)
        c2 = a - u * 62 + A([8, 2, 0]); box(c2, (32, 28, 34), 'black', 9); L0 = a - u * 52 + A([34, -4, 0]); lever(L0, e - u * 16 + A([46, -10, 0]), lever_m); cyl(L0 - A([0, 12, 0]), L0 + A([0, 12, 0]), 9, 'black', 14, ch=1)
        if sg < 0 or hyd: # tartály
            c3 = a - u * 78 + A([18, 34 + dz, 0])
            if res == 'box': box(c3, (46, 34, 62), 'black', 8); box(c3 + A([0, 19, 0]), (48, 6, 64), 'dark', 3)
            else: cyl(c3 - A([0, 20, 0]), c3 + A([0, 20, 0]), 21, 'grey', 24, ch=2); cyl(c3 + A([0, 20, 0]), c3 + A([0, 30, 0]), 23, 'black', 24, ch=2)
def bar(P, m='black', r=11.2): P = [tuple(p) for p in P]; Q = [(p[0], p[1], -p[2]) for p in P[::-1]] + [p for p in P if p[2] > 0]; tube(Q, r, m, 14, step=16)
def mirror(b0, hd, sz=(120, 78), tilt=8, yaw=0, shape='hex', m='black', stem=5.5, bend=None, side=0):
    """b0 = szár töve, hd = fej közepe (s,h,w>0); a tükörlap hátrafelé néz"""
    for sg in (1, -1) if side == 0 else (side,):
        p, h = A([b0[0], b0[1], b0[2] * sg], float), A([hd[0], hd[1], hd[2] * sg], float); mid = A([bend[0], bend[1], bend[2] * sg], float) if bend is not None else (p + h) / 2 + A([6, 0, 0]); tube([p, p * .55 + mid * .45 + A([0, 6, 0]), mid, h + A([14, -sz[1] * .3, 0])], [stem + 1.5, stem, stem, stem + 1], m, 10); lathe([(0.01, 0), (stem + 5, 0), (stem + 6, 4), (stem + 5, 22), (stem + 1, 28)], p - A([0, 6, 0]), (0, 1, 0), m, 16, orient=False)
        W, H = sz[0] / 2, sz[1] / 2; S = dict(hex=[(-W, -H * .1), (-W * .72, H * .8), (W * .2, H), (W * .95, H * .62), (W, -H * .2), (W * .55, -H * .95), (-W * .55, -H * .9)], oval=[(-W, 0), (-W * .7, H * .75), (0, H), (W * .7, H * .75), (W, 0), (W * .7, -H * .75), (0, -H), (-W * .7, -H * .75)], round=[(math.cos(a) * W, math.sin(a) * H) for a in np.arange(10) * pi / 5], super=[(-W, H * .1), (-W * .93, H * .66), (-W * .55, H * .97), (W * .1, H), (W * .7, H * .9), (W * .97, H * .45), (W, -H * .15), (W * .85, -H * .7), (W * .4, -H), (-W * .4, -H * .98), (-W * .85, -H * .66)], blade=[(-W, H * .2), (-W * .5, H * .85), (W * .4, H), (W, H * .45), (W * .92, -H * .5), (W * .3, -H), (-W * .7, -H * .55)])[shape]; k, f = ([-6, -2, 8, 20, 31, 38, 41], [.9, 1, .985, .88, .66, .36, .05]) if shape == 'super' else ([-6, -2, 8, 22, 34], [.9, 1, .98, .78, .35])
        with at(h, rw=-tilt, rh=yaw * sg):
            RR = {'hex': 15, 'blade': 13}.get(shape, 0); C = outline([(x, y, RR) if RR else (x, y) for x, y in S], 11 if not bk().lod else 40); loft([[(d, y * q, x * q * sg) for x, y in C] for d, q in zip(k, f)], m, 2, 1, True, deg=50); O = outline([(x * .9, y * .9, RR) if RR else (x * .9, y * .9) for x, y in S], 12); X, F = tri2d([O if area(O) > 0 else O[::-1]]); V = np.c_[np.full(len(X), -6.6), X[:, 1], X[:, 0] * sg]; F = F if np.cross(V[F[0, 1]] - V[F[0, 0]], V[F[0, 2]] - V[F[0, 0]])[0] < 0 else F[:, ::-1]; lo, hi = X.min(0), X.max(0); add(V, F, 'refl', np.tile([-1., 0, 0], (len(V), 1)), uv=np.c_[(X[:, 0] * -sg - lo[0] * (sg < 0) + hi[0] * (sg > 0)) / (hi[0] - lo[0]), (hi[1] - X[:, 1]) / (hi[1] - lo[1])], group='mirror')
def indicator(p, L=70, side=1, front=True, m='black', sz=1., tilt=0, sweep=0.):
    with at(p, rh=0, rw=tilt):
        d = (sweep * L, 0, side * L * .45); tube([(0, 0, 0), d], [7 * sz, 6 * sz], m, 10); a = (d[0], 0, d[2]); e = (d[0] + sweep * L * .5, 0, d[2] + side * L * .55); S = []
        for t, r in ((0, .55), (.12, .95), (.5, 1), (.85, .8), (1, .4)): c = A(a) * (1 - t) + A(e) * t; S.append([(c[0] + 15 * sz * r * x, c[1] + 10.5 * sz * r * y, c[2]) for x, y in ((1, .3), (.6, 1), (-.6, 1), (-1, .3), (-1, -.3), (-.6, -1), (.6, -1), (1, -.3))])
        loft(S, m, 2, 2); f = 1 if front else -1; S2 = []
        for t, r in ((.1, .85), (.5, .92), (.88, .7)): c = A(a) * (1 - t) + A(e) * t; S2.append([(c[0] + f * (13.5 * r + 2.6) * sz, c[1] + y * 7.2 * sz * r, c[2]) for y in (-1, 0, 1)] + [(c[0] + f * 4 * sz, c[1] + y * 7 * sz * r, c[2]) for y in (1, 0, -1)])
        loft(S2, 'indl' if side > 0 else 'indr', 2, 1)
def dash(c, w, h, tilt, dep=26, m='black', r=12, margin=6, bez='blackg', rh=0): # c a kijelző közepe; a lap hátra-fel néz
    """tilt: a kijelző síkjának dőlése a vízszintestől (90 = függőleges)"""
    bk().meta['dash'] = dict(c=wp(c), w=w, h=h, tilt=tilt)
    with kit.rigid(0), (node('steer') if bk().meta.get('dash_steer') else node(bk().node)):
        t = math.radians(tilt); up = A([math.cos(t), math.sin(t), 0]); n = A([-math.sin(t), math.cos(t), 0]); ri = A([0, 0, -1.]); C = A(c, float)
        with at(C - n * 2, rw=tilt - 90):
            with at((0, 0, 0), rh=90): plate(rrect(-w / 2 - margin, -h / 2 - margin, w / 2 + margin, h / 2 + margin, r), 0, dep, m, 4)
            with at((0, 0, 0), rh=90): plate(rrect(-w / 2 - 2, -h / 2 - 2, w / 2 + 2, h / 2 + 2, r * .6), -1.2, 0, bez, .4)
        q = lambda x, y: C + n * .2 + ri * x + up * y; quad_uv([q(-w / 2, h / 2), q(w / 2, h / 2), q(w / 2, -h / 2), q(-w / 2, -h / 2)], 'dashb', 'dash', f=1)
def numplate(c, tilt=62, w=220, h=168, m='black'):
    t = math.radians(tilt); up = A([math.cos(t), math.sin(t), 0]); n = A([-math.sin(t), math.cos(t), 0]); C = A([c[0], c[1], 0], float); ri = A([0, 0, -1.]); q = lambda x, y, z: C + n * z + ri * x + up * y
    with kit.rigid(0):
        with at(C, rw=tilt - 90):
            with at((0, 0, 0), rh=90): plate(rrect(-w / 2 - 5, -h / 2 - 5, w / 2 + 5, h / 2 + 5, 9), 1, 5, m, 1)
        quad_uv([q(-w / 2, h / 2, 0), q(w / 2, h / 2, 0), q(w / 2, -h / 2, 0), q(-w / 2, -h / 2, 0)], ('plate', (240, 240, 236)), 'plate', f=1)
def peg(p, L=95, m='alu', rub=True, r=13, mirror=True):
    bk().meta['peg'] = wp([p[0], p[1], p[2] + L * .55])
    for sg in (1, -1): a = A([p[0], p[1], p[2] * sg]); box(a + A([0, 0, sg * L / 2]), (30, 13, L), m, 5); [box(a + A([0, 8, sg * (L * (i + .7) / 6)]), (27, 6, 7), 'rubber' if rub else m, 2) for i in range(6)] if not bk().lod else None; cyl(a - A([0, 16, 0]), a + A([0, 16, 0]), 8, 'black', 12)
def pedals(pv, tip, w=118, m='alud', shift=True, br=True):
    """fékpedál jobbra, váltókar balra; pv tengely, tip a lábtartó előtti vég"""
    for sg, on in ((-1, br), (1, shift)):
        if on: tube([(pv[0], pv[1], sg * w), ((pv[0] + tip[0]) / 2, (pv[1] + tip[1]) / 2 - 8, sg * (w + 6)), (tip[0], tip[1], sg * (w + 8))], [7, 6.5, 6], m, 10, el=.7); cyl((tip[0], tip[1], sg * (w + 2)), (tip[0], tip[1], sg * (w + 36)), 7.5 if sg > 0 else 6, 'rubber' if sg > 0 else m, 12, ch=1); cyl((pv[0], pv[1], sg * (w - 10)), (pv[0], pv[1], sg * (w + 9)), 11, m, 16, ch=1)
def stand(p=(480, 300), L=210, w=95): tube([(p[0], p[1], w), (p[0] - L * .5, p[1] - 22, w + 14), (p[0] - L, p[1] - 14, w + 24)], [10, 8.5, 8], 'black', 10); box((p[0] - L - 8, p[1] - 14, w + 26), (44, 10, 30), 'black', 4); spring((p[0] - 10, p[1] - 12, w + 12), (p[0] - L * .42, p[1] - 36, w + 18), 5, 1.4, 12, 'steel', 4)
def radiator(c, sz, tilt=0, m='rad', curve=0, hoses=True):
    """sz = (magasság, szélesség, vastagság)"""
    h, w, t = sz
    with at((c[0], c[1], 0), rw=tilt):
        S = []; k = 7
        for i in range(k): z = (i / (k - 1) - .5) * w; d = curve * (2 * z / w) ** 2; S.append([(d + x, y, z) for x, y in rsec(t, h, .1)])
        loft(S, 'rad', 2, 1, True, deg=30)
        for y in (-h / 2, h / 2): tube([(curve * (2 * z / w) ** 2, y, z) for z in np.linspace(-w / 2, w / 2, 7)], t * .55, 'black', 8)
        for z in (-w / 2, w / 2): box((curve, 0, z), (t * 1.1, h + 12, 16), 'black', 5)
        if not bk().lod: lathe([(12, -2), (min(h, w) * .42, -2), (min(h, w) * .42, 6), (min(h, w) * .4, 6), (min(h, w) * .4, 0), (12, 0)], (-t * .9, 0, 0), (-1, 0, 0), 'black', 28, closed=True); [spoke_fan(-t * .9 - 3, a, min(h, w) * .4) for a in np.arange(7) * 2 * pi / 7]
def spoke_fan(x, a, r): V = A([[x, 14 * math.cos(a - .3), 14 * math.sin(a - .3)], [x - 6, 14 * math.cos(a + .4), 14 * math.sin(a + .4)], [x - 6, r * math.cos(a + .35), r * math.sin(a + .35)], [x, r * math.cos(a - .1), r * math.sin(a - .1)]]); add(np.r_[V, V], A([[0, 1, 2], [0, 2, 3], [6, 5, 4], [7, 6, 4]]), 'black')
# ------------------------------------------------------------------ kipufogó
def header(ports, collect, r=20, m='inox', spread=None, mid=None, step=18):
    """ports: [(s,h,w)] hengerfejtől; mid: közbenső pontok függvénye; collect: gyűjtő pont"""
    for p in ports: P = [p] + [(q[0], q[1], p[2] * q[2] + (q[3] if len(q) > 3 else 0)) for q in mid] + [collect if len(collect) == 3 else (collect[0], collect[1], p[2] * .4)]; tube(P, r, m, 14, step=step); d = A(P[1]) - A(P[0]); lathe([(r - 2, -4), (r + 15, -4), (r + 15, 4), (r + 4, 8), (r - 2, 8)], p, d, 'alud', 20, closed=True)
def can(a, b_, sec, m='black', cap='inox', inl='inox', capL=60, tip=('hole', 24), inL=46, tw=0., taper=(.62, 1, 1, .92), mat2=None, node_='exhaust_stock', shield=None, off=None):
    """hangtompító a (belépő) -> b (kimenet) tengelyen, sec: keresztmetszet [(oldal, magasság)]"""
    a, b_ = A(a, float), A(b_, float); d = b_ - a; L = np.linalg.norm(d); d /= L; v = A([0, 1., 0]) - d * d[1]; v /= np.linalg.norm(v); u = np.cross(d, v); u = u if u[2] > 0 else -u; S = lambda t, k, dx=0: [tuple(a + d * t + u * x * k + v * y * k) for x, y in sec]
    with node(node_):
        loft([S(0, taper[0]), S(inL * .5, taper[0] + (taper[1] - taper[0]) * .55), S(inL, taper[1])], inl, 4, 3, True); loft([S(inL - 1, taper[1] * 1.012), S(inL + 6, taper[1] * 1.02), S(L * .5, taper[2] * 1.02), S(L - capL, taper[2] * 1.02)], m, 3, 3, True, caps=(True, True)); loft([S(L - capL - 2, taper[2]), S(L - capL * .5, (taper[2] * .6 + taper[3] * .4)), S(L - 5, taper[3]), S(L, taper[3] * .95), S(L + .1, taper[3] * .62), S(L - 26, taper[3] * .5)], cap, 3, 3, True, caps=(False, True), deg=30)
        cyl(b_ - d * 20, b_ - d * 12, tip[1], 'blackg', 20); lathe([(tip[1] - 3, -18), (tip[1] + 1, -18), (tip[1] + 1, 5), (tip[1] - 3, 5)], b_, d, cap, 24, closed=True)
        for t in (inL + 5, L - capL - 4): Q = A(S(t, taper[1] * 1.035)); tube(np.r_[Q, Q[:1]], 2.2, cap, 6, step=30, cap=False)
    bk().meta['tip'] = wp(b_); bk().meta['tipd'] = d.tolist()
def rsec2(w, h, r=.35): # íves, lekerekített (16 pontos) kipufogó-keresztmetszet
    P = []; q = min(w, h) * r
    for cx, cy, a0 in ((w / 2 - q, h / 2 - q, 0), (-w / 2 + q, h / 2 - q, 90), (-w / 2 + q, -h / 2 + q, 180), (w / 2 - q, -h / 2 + q, 270)): P += [(cx + q * math.cos(math.radians(a0 + x)), cy + q * math.sin(math.radians(a0 + x))) for x in (0, 30, 60, 90)]
    return P
def slipons(mp, d, up=(0, 1, 0)):
    """választható végdobok a leömlő végén: mp pont, d irány"""
    bk().meta['slip'] = dict(p=list(mp), d=list((A(d, float) / np.linalg.norm(d))))
# ------------------------------------------------------------------ blokk
def cover(c, r, w, m='engine', d=22, sg=-1, n=8, boss=.5, ring=True, bm='steel'):
    """kerek oldalfedél: c (s,h), w a fal síkja, sg a kifelé irány"""
    lathe([(0.01, d), (r * boss * .8, d), (r * boss, d - 3), (r * boss + 4, d - 6), (r * .86, d - 9), (r * .97, d - 14), (r, d * .2), (r, -6)], (c[0], c[1], w), (0, 0, sg), m, 40, orient=False)
    if ring: lathe([(r * .55, d - 5.6), (r * .57, d - 3.6), (r * .61, d - 3.6), (r * .63, d - 6.2)], (c[0], c[1], w), (0, 0, sg), m, 32, orient=False)
    bolts([(c[0] + (r + 7) * math.cos(a), c[1] + (r + 7) * math.sin(a)) for a in np.arange(n) * 2 * pi / n + .3], w + sg * 4, 6, bm, sg)
def cylblock(b0, t, W, D, H, m='engine', fins=0, head=70, cam=44, hm=None, cm=None, plugs=0, w0=0.):
    """hengertömb+fej+szelepfedél: b0 alap közép (s,h), t dőlés előre (fok), W szélesség (w), D mélység (s), H magasság"""
    with at((b0[0], b0[1], w0), rw=-t):
        if fins:
            box((0, H / 2, 0), (D * .74, H, W * .78), m, 8); k = fins
            for i in range(k): y = H * (i + .5) / k; plate_h(y, D, W, 3.2, m, 14)
        else: box((0, H / 2, 0), (D * .94, H + 6, W * .96), m, 12); [box((0, H * q, 0), (D * .97, 5, W * .985), m, 6) for q in (.12, .5, .88)] if not bk().lod else None
        y = H; plate(rrect(-D / 2, y, D / 2, y + head, 12), -W / 2, W / 2, hm or m, 7); plate([(-D * .47, y + head - 2, 6), (D * .47, y + head - 2, 6), (D * .42, y + head + cam * .72, 18), (D * .2, y + head + cam, 14), (-D * .2, y + head + cam, 14), (-D * .42, y + head + cam * .72, 18)], -W * .485, W * .485, cm or hm or m, 8)
        if not bk().lod:
            for sg in (1, -1): [bolt((x, y + head * .5, sg * W / 2), (0, 0, sg), 7, 'steel') for x in (-D * .3, D * .3)]; [cyl((x, y + head + cam * .52, sg * W * .47), (x, y + head + cam * .52, sg * W * .5), cam * .3, cm or hm or m, 20, ch=2) for x in (-D * .22, D * .22)]
            for i in range(plugs): z = (i + .5) / plugs * W * .9 - W * .45; cyl((0, y + head + cam - 2, z), (0, y + head + cam + 16, z), 9, 'black', 12, ch=2)
def plate_h(y, D, W, t, m, r):
    with at((0, y, 0), rs=-90): plate(rrect(-D / 2, -W / 2, D / 2, W / 2, r), -t / 2, t / 2, m, .8, step=40)
def crankcase(pts, W, m='engine', bev=14): plate(pts, -W / 2, W / 2, m, bev, step=16)
def frame(P, r=16, m='black', mir=True, el=1.): [tube(p, r, m, 12, step=26, mirror=mir, el=el) for p in P]
def hose(P, r=5, m='rubber', mirror=False): tube(P, r, m, 8, step=18, mirror=mirror)
def swing(pv, w=112, h=(62, 44), m='alud', pts=None, brace=True, t=30, ax=None):
    """hátsó lengővilla: pv forgáspont (s,h); pts: oldalnézeti körvonal"""
    b = bk(); b.meta['pivot'] = list(pv); ax = ax or (0, b.rr); d = A(pv) - A(ax); a = math.degrees(math.atan2(d[1], d[0])); L = np.linalg.norm(d)
    with node('swingarm'):
        if pts: plate(pts, w - t / 2, w + t / 2, m, 7, mirror=True)
        else:
            with at((ax[0], ax[1], 0), rw=a): plate([(-34, -h[1] / 2, 10), (-34, h[1] / 2, 10), (60, h[1] / 2, 30), (L * .55, h[0] / 2, 60), (L + 24, h[0] * .42, 20), (L + 24, -h[0] * .42, 20), (L * .55, -h[0] / 2, 60), (60, -h[1] / 2, 30)], w - t / 2, w + t / 2, m, 8, mirror=True)
        with at((ax[0], ax[1], 0), rw=a):
            if brace: box((L * .72, 0, 0), (70, h[0] * .7, w * 2 - 20), m, 12)
            cyl((L, 0, -w - 6), (L, 0, w + 6), 26, m, 24, ch=2)
        cyl((ax[0], ax[1], -w - 30), (ax[0], ax[1], w + 30), 11, 'steel', 16, ch=1); [lathe([(0.01, 10), (13, 10), (17, 8), (17, 0)], (ax[0], ax[1], sg * (w + t / 2 + 2)), (0, 0, sg), 'alud', 6, orient=False) for sg in (1, -1)]
def meta(**k):
    for q in ('grip', 'head', 'tail', 'eye', 'tank', 'seat'):
        if q in k: v = list(k[q]) + [0] * (3 - len(k[q])); k[q] = wp(v)
    bk().meta.update(k)
def fender(st, m='black', cr=(2,), nu=3, nv=3, cu=(), lip=.3):
    """sárvédő ív: [((gerinc s,h),(perem s,h), félszélesség)]"""
    sym([(sr, [(0, hr, 0), (w * .55, hr - 3, 0), (w * .93, hr + (he - hr) * lip, (se - sr) * lip), (w, he, se - sr)]) for (sr, hr), (se, he), w in st], m, nu, nv, cr=cr, cu=cu)
def rimarc(c, r0, r1, w, a0, a1, m, n=22):
    """felnicsík: színes körívdarab a kerék oldalán"""
    for s in (1, -1): grid(A([[(c[0] + r * math.cos(math.radians(a)), c[1] + r * math.sin(math.radians(a)), s * w) for a in (np.linspace(a0, a1, n) if s > 0 else np.linspace(a1, a0, n))] for r in (r0, r1)]), m)
def nose(rows, m='paint', n=15, p=2.2, inner=None, group=None):
    """orridom vízszintes szeletekből: [(h, középvonal s, félszélesség, szél s)]; inner = belső félszélesség (nyílás), soronként"""
    if inner is None: grid(A([[(r[1] - (r[1] - r[3]) * abs(t) ** p, r[0], t * r[2]) for t in np.linspace(-1, 1, n)] for r in rows]), m, **({'group': group} if group else {})); return
    for s in (1, -1):
        Q = []
        for r, i in zip(rows, inner):
            t = np.linspace(i / r[2], 1, n); t = t if s > 0 else t[::-1]; Q.append([(r[1] - (r[1] - r[3]) * x ** p, r[0], s * x * r[2]) for x in t])
        grid(A(Q), m, **({'group': group} if group else {}))
def screen(rows, m='black', group='glass', n=21, p=2.3, drop=10):
    """plexi: [(h, középvonal s, félszélesség, szél s, [lelógás])]"""
    grid(A([[(r[1] - (r[1] - r[3]) * abs(t) ** p, r[0] - (r[4] if len(r) > 4 else drop) * abs(t) ** 3, t * r[2]) for t in np.linspace(-1, 1, n)] for r in rows]), m, group=group)
