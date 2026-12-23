"""Motoros alakja távolságmezőkből (SDF): dzseki, nadrág, kesztyű, csizma, sisak, plexi. Kötési póz: vezetőülés.
x = bal, y = fel, z = előre, méter; origó a két csípőízület közepe. Kimenet: .cache/rider.raw.npz → tools/rider/lod.mjs készíti el a public/rider/rider.bin fájlt."""
import numpy as np, json, os
A = np.array; ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
def nz(v): v = A(v, float); return v / np.linalg.norm(v)
UP = nz((0, .927, .375)); FW = nz((0, -.375, .927))  # törzs tengelye és előre iránya
J = dict(pelvis=A((0, 0, 0.)), spine=.13 * UP, chest=.27 * UP, head=.515 * UP + A((0, .02, .012)))
SH = .445 * UP + A((.178, 0, 0)); EL = SH + .285 * nz((.33, -.60, .72)); WR = EL + .262 * nz((-.16, -.22, .96)); GR = WR + A((-.006, -.016, .083)); HIP = A((.092, 0, 0)); KN = HIP + .43 * nz((.27, -.27, .92)); AN = KN + .42 * nz((-.10, -.90, -.42)); TOE = AN + A((.02, -.055, .20))
J.update(up_l=SH, fo_l=EL, ha_l=WR, th_l=HIP, sh_l=KN, ft_l=AN); M = A((-1, 1, 1.)); J.update({k[:-1] + 'r': v * M for k, v in list(J.items()) if k.endswith('_l')})
BONES = ['pelvis', 'spine', 'chest', 'head', 'up_l', 'fo_l', 'ha_l', 'up_r', 'fo_r', 'ha_r', 'th_l', 'sh_l', 'ft_l', 'th_r', 'sh_r', 'ft_r']
# --- alapelemek
def dot(a, b): return a @ b
def rc(P, a, b, ra, rb): ab = b - a; t = np.clip(((P - a) @ ab) / (ab @ ab), 0, 1); return np.linalg.norm(P - a - t[..., None] * ab, axis=-1) - (ra + (rb - ra) * t)
def ell(P, c, r, R=None): q = P - c; q = q @ R.T if R is not None else q; r = A(r, float); k0 = np.linalg.norm(q / r, axis=-1); k1 = np.linalg.norm(q / r ** 2, axis=-1); return k0 * (k0 - 1) / np.maximum(k1, 1e-9)
def smin(a, b, k): h = np.clip(.5 + .5 * (b - a) / k, 0, 1); return b + (a - b) * h - k * h * (1 - h)
def smax(a, b, k): return -smin(-a, -b, k)
def frame(z, y=(0, 1, 0)): z = nz(z); x = nz(np.cross(y, z)); return A([x, np.cross(z, x), z])
def loft(P, o, ax, fw, T):
    """ellipszis-keresztmetszetű test egy tengely mentén: T = [(t, fél szélesség, fél mélység, eltolás előre, kitevő)]"""
    T = A(T, float); q = P - o; t = q @ ax; f = q @ fw; s = q @ np.cross(ax, fw); w, d, c, n = [np.interp(t, T[:, 0], T[:, i]) for i in (1, 2, 3, 4)]; k = (np.abs(s / w) ** n + np.abs((f - c) / d) ** n) ** (1 / n); v = (k - 1) * np.minimum(w, d); return smax(smax(v, t - T[-1, 0], .03), T[0, 0] - t, .03)
rng = np.random.default_rng(5); _T = rng.random((32, 32, 32))
def noise(P):
    i = np.floor(P).astype(int); f = P - i; f = f * f * (3 - 2 * f); r = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1): r = r + _T[(i[..., 0] + a) & 31, (i[..., 1] + b) & 31, (i[..., 2] + c) & 31] * (f[..., 0] if a else 1 - f[..., 0]) * (f[..., 1] if b else 1 - f[..., 1]) * (f[..., 2] if c else 1 - f[..., 2])
    return r * 2 - 1
def folds(P, c, ax, rad, lam, amp, side=None):
    """ruharedők egy ízület körül: a tengelyre merőleges hullámok, zajjal elhúzva"""
    q = P - c; t = q @ ax; d = np.linalg.norm(q, axis=-1); m = np.clip(1 - d / rad, 0, 1) ** 1.3
    if side is not None: m = m * np.clip(.45 + (q @ side) / rad * 1.6, 0, 1)
    ph = t / lam * 2 * np.pi + noise(P * 9 + 3) * 3.2 + noise(P * 21) * .9; return amp * m * (1 - np.abs(np.sin(ph * .5)) * 2 + .3)
# --- testrészek
def S(P): Q = P.copy(); Q[..., 0] = np.abs(Q[..., 0]); return Q
def torso(P): return loft(P, A((0, 0, 0)), UP, FW, [(-.115, .178, .140, -.004, 2.4), (-.05, .180, .138, -.002, 2.4), (.05, .170, .130, .004, 2.4), (.14, .168, .126, .008, 2.3), (.25, .182, .134, .010, 2.3), (.35, .192, .132, .004, 2.4), (.43, .182, .112, -.008, 2.4), (.475, .118, .090, -.010, 2.2), (.51, .076, .078, .004, 2.1), (.535, .072, .076, .008, 2.1)])
def arm(Q): return rc(Q, SH, EL, .076, .056), rc(Q, EL, WR, .057, .043)
def jacket(P):
    Q = S(P); t = torso(P); u, f = arm(Q); d = smin(t, u, .055); d = smin(d, f, .02)
    d = smin(d, ell(Q, SH + A((.014, .028, .002)), (.070, .046, .074)), .02)  # vállprotektor
    ue = nz(EL - SH); fe = nz(WR - EL); out = nz(ue - fe); d = smin(d, ell(Q, EL + out * .020, (.046, .046, .052)), .025)  # könyökprotektor
    d = smin(d, ell(P, .30 * UP - .105 * FW, (.088, .052, .175), A([(1, 0, 0), -FW, UP])), .035)  # hátprotektor
    inn = -out; d = d - folds(Q, EL + inn * .035, nz(fe + ue), .13, .030, .0042, inn) - folds(Q, SH + A((-.03, -.06, .02)), nz((.5, .7, -.2)), .13, .034, .0045) - folds(P, .02 * UP + .02 * FW, UP, .24, .046, .0050) - folds(Q, WR - .06 * fe, fe, .10, .026, .0030)
    g = ((P @ UP) + .098); d = d + .0035 * np.exp(-(g / .006) ** 2); fb = FW @ P[..., None] if False else P @ FW; zip_ = np.exp(-(P[..., 0] / .005) ** 2) * (fb > .05) * (P @ UP < .5); d = d - .0022 * zip_
    return smax(d, (Q - (WR - .012 * fe)) @ fe - 0, .008)
def pants(P):
    Q = S(P); p = loft(P, A((0, 0, 0)), UP, FW, [(-.155, .150, .115, .005, 2.2), (-.09, .176, .138, -.004, 2.4), (.02, .170, .130, -.002, 2.4), (.075, .160, .122, .002, 2.4)]); th = rc(Q, HIP + A((.004, -.012, .0)), KN, .100, .070); sh = rc(Q, KN, AN, .066, .052); d = smin(p, th, .05); d = smin(d, sh, .02); a = nz(KN - HIP); b = nz(AN - KN); out = nz(a - b)
    d = smin(d, ell(Q, KN + out * .022, (.054, .054, .054)), .03); bk = nz(np.cross(np.cross(b, a), b)); bk = -bk if bk @ (HIP - KN) < 0 else bk; d = smin(d, ell(Q, KN + b * .13 + bk * .016, (.050, .10, .052)), .04)
    return d - folds(Q, KN - out * .055, nz(a + b), .15, .034, .0048, -out) - folds(Q, HIP + A((0, .05, .06)), nz((.1, .7, .7)), .15, .036, .0055) - folds(Q, HIP + (KN - HIP) * .55, a, .13, .05, .0028)
def boot(Q):
    b = nz(KN - AN); f = nz(TOE - AN); heel = AN + A((0, -.052, -.050)); toe = AN + A((.016, -.062, .185)); d = rc(Q, AN + b * .185, AN + b * .02, .063, .054); d = smin(d, rc(Q, AN + A((0, -.022, -.01)), AN + A((.010, -.035, .10)), .049, .042), .04); d = smin(d, rc(Q, heel + A((0, .012, 0)), toe, .038, .034), .03); d = smin(d, ell(Q, toe + A((0, .008, -.008)), (.045, .032, .062)), .025)
    so = loft(Q, A((AN[0] + .004, AN[1] - .092, AN[2] + .055)), A((0, 1, 0.)), A((.07, 0, 1.)) / np.linalg.norm((.07, 0, 1.)), [(-.012, .043, .150, 0, 3), (.004, .046, .153, 0, 3), (.016, .045, .150, 0, 3)]); d = np.minimum(d, so) ; d = smin(d, ell(Q, AN + b * .10 + f * .044, (.040, .082, .024), frame(f, b)[[0, 1, 2]]), .015)
    d = d - folds(Q, AN + f * .035 + A((0, -.004, 0)), nz(f + b * .3), .085, .021, .0030); return smax(d, (Q - (AN + b * .195)) @ b, .010)
def finger(Q, k):
    x = GR[0] + (.031 - .0215 * k); L = [0, 0, .001, .0035][k]; r = [.0118, .0122, .0118, .0104][k]; P0 = GR + A((0, .034 - L * .4, .020)); P0[0] = x; P1 = GR + A((0, .008, .045 - L)); P1[0] = x; P2 = GR + A((0, -.024, .036 - L)); P2[0] = x; P3 = GR + A((0, -.034 + L, .010)); P3[0] = x
    return smin(smin(rc(Q, P0, P1, r * 1.08, r), rc(Q, P1, P2, r, r * .96), .006), rc(Q, P2, P3, r * .96, r * .86), .006)
def glove(Q):
    f = nz(WR - EL); pal = GR + A((0, .022, -.012)); R = frame(nz(pal - WR), nz((0, 1, .2))); d = ell(Q, WR + (pal - WR) * .70, (.047, .024, .052), R); d = smin(d, ell(Q, GR + A((0, .030, .008)), (.049, .021, .030)), .018); d = smin(d, rc(Q, WR + f * .0, WR + (pal - WR) * .5, .034, .030), .02)
    for k in range(4): d = smin(d, finger(Q, k), .0055)
    for k in range(4): x = GR[0] + (.031 - .0215 * k); d = smin(d, ell(Q, A((x, GR[1] + .046, GR[2] + .020)), (.0098, .0085, .015)), .004)  # bütyökvédő
    t0 = WR + (pal - WR) * .35 + A((-.030, -.012, .0)); t1 = GR + A((-.042, -.018, -.006)); t2 = GR + A((-.030, -.030, .018)); d = smin(d, rc(Q, t0, t1, .017, .0135), .014); d = smin(d, rc(Q, t1, t2, .0132, .0112), .006)
    cuff = rc(Q, WR - f * .085, WR - f * .010, .056, .041); cuff = smax(cuff, (WR - f * .082 - Q) @ f, .006); d = smin(d, cuff, .012); d = d + .0022 * np.exp(-(((Q - WR) @ f + .012) / .005) ** 2); return d - folds(Q, WR + (pal - WR) * .25, f, .07, .016, .0016)
HC = J['head'] + A((0, .112, .030))
def shell(P):
    q = P - HC; d = ell(P, HC + A((0, .012, -.012)), (.130, .136, .152)); d = smin(d, ell(P, HC + A((0, -.070, .048)), (.104, .066, .128)), .055); d = smax(d, -.128 - q[..., 1] - q[..., 2] * .12, .018)
    d = smin(d, ell(P, HC + A((0, .070, -.132)), (.080, .026, .046)), .030)  # légterelő
    for s in (-1, 1): d = smin(d, ell(P, HC + A((s * .040, .137, .045)), (.016, .012, .042)), .010)  # felső szellőzők
    d = d + .006 * np.exp(-((q[..., 1] + .080) / .0085) ** 2) * (q[..., 2] > .10) * np.exp(-(q[..., 0] / .034) ** 4); return d
def port(P): q = P - HC; e = np.maximum(np.abs(q[..., 1] - .004 + .10 * np.abs(q[..., 0])) / .052, np.abs(q[..., 0]) / .118); return smax((((np.abs(q[..., 1] - .006 + 1.1 * q[..., 0] ** 2) / .050) ** 4 + (np.abs(q[..., 0]) / .125) ** 4) ** .25 - 1) * .05, .015 - q[..., 2], .01)
def helmet(P): return smax(shell(P), -np.maximum(port(P), -(shell(P) + .016)), .004)
def visor(P): return shell(P) - .0032
def neck(P): return rc(P, .47 * UP, J['head'] + A((0, .06, .01)), .070, .074)
# --- felületháló: surface nets, Newton-vetítés
def mesh(fn, lo, hi, st):
    lo, hi = A(lo, float), A(hi, float); n = np.ceil((hi - lo) / st).astype(int) + 1; ax = [lo[i] + np.arange(n[i]) * st for i in range(3)]; G = np.stack(np.meshgrid(*ax, indexing='ij'), -1); D = fn(G.reshape(-1, 3)).reshape(n)
    s = D < 0; acc = np.zeros(tuple(n - 1) + (3,)); cnt = np.zeros(tuple(n - 1)); C = [(i, j, k) for i in (0, 1) for j in (0, 1) for k in (0, 1)]
    sl = lambda c: tuple(slice(c[i], n[i] - 1 + c[i]) for i in range(3))
    for a in C:
        for x in range(3):
            if a[x]: continue
            b = list(a); b[x] = 1; da, db = D[sl(a)], D[sl(b)]; cr = (da < 0) != (db < 0); t = np.where(cr, da / np.where(cr, da - db, 1), 0); p = [np.full(da.shape, float(a[i])) for i in range(3)]; p[x] = t; acc += np.stack(p, -1) * cr[..., None]; cnt += cr
    act = cnt > 0; ID = -np.ones(cnt.shape, int); ID[act] = np.arange(act.sum()); V = (np.argwhere(act) + acc[act] / cnt[act][:, None]) * st + lo; F = []
    for x in range(3):
        y, z = (x + 1) % 3, (x + 2) % 3; a = [slice(1, n[i] - 1) for i in range(3)]; a[x] = slice(0, n[x] - 1); b = list(a); b[x] = slice(1, n[x]); d0, d1 = s[tuple(a)], s[tuple(b)]; W = np.argwhere(d0 != d1); 
        if not len(W): continue
        o = A([1, 1, 1]); o[x] = 0; c = W + o; e = np.zeros(3, int); f = np.zeros(3, int); e[y] = 1; f[z] = 1; q = [ID[tuple((c - g).T)] for g in (e + f, f, 0 * e, e)]; fl = d0[tuple(W.T)]; Q = np.stack(q, 1); Q[~fl] = Q[~fl][:, ::-1]; F += [Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]]
    F = np.concatenate(F); F = F[(F >= 0).all(1)]
    for _ in range(4): N, d = grad(fn, V, st * .15); V = V - N * np.clip(d, -st, st)[:, None] * .9
    N, _ = grad(fn, V, .0012); return V, F, N
def grad(fn, V, e): g = np.stack([fn(V + A(d) * e) - fn(V - A(d) * e) for d in np.eye(3)], 1) / (2 * e); l = np.maximum(np.linalg.norm(g, axis=1), 1e-6); return g / l[:, None], fn(V) / l
# --- csontsúlyok
def w_torso(P): t = P @ UP; w = np.zeros((len(P), 16)); a = np.clip((t - .02) / .13, 0, 1); b = np.clip((t - .15) / .14, 0, 1); a, b = [x * x * (3 - 2 * x) for x in (a, b)]; w[:, 0] = 1 - a; w[:, 1] = a * (1 - b); w[:, 2] = a * b; return w
def blend(P, parts, sg=.016):
    d = np.stack([p[0] for p in parts], 1); m = d.min(1, keepdims=True); k = np.exp(-(d - m) / sg); k /= k.sum(1, keepdims=True); w = np.zeros((len(P), 16))
    for i, p in enumerate(parts): w += k[:, i:i + 1] * (p[1] if hasattr(p[1], 'shape') else np.eye(16)[p[1]])
    return w
def bi(n, P): i, j = BONES.index(n + '_l'), BONES.index(n + '_r'); return np.where((P[:, 0] > 0)[:, None], np.eye(16)[i], np.eye(16)[j])
def wj(P): Q = S(P); u, f = arm(Q); return blend(P, [(torso(P), w_torso(P)), (u, bi('up', P)), (f, bi('fo', P))])
def wp(P): Q = S(P); return blend(P, [(loft(P, A((0, 0, 0)), UP, FW, [(-.155, .150, .115, .005, 2.2), (-.09, .176, .138, -.004, 2.4), (.075, .160, .122, .002, 2.4)]), w_torso(P)), (rc(Q, HIP + (KN - HIP) * .16, KN, .097, .070), bi('th', P)), (rc(Q, KN, AN, .066, .052), bi('sh', P))], .02)
def wb(P): Q = S(P); b = nz(KN - AN); return blend(P, [(rc(Q, AN + b * .2, AN + b * .035, .06, .055), bi('sh', P)), (rc(Q, AN + A((0, -.03, -.03)), TOE, .05, .04), bi('ft', P))], .012)
def wg(P): Q = S(P); f = nz(WR - EL); t = np.clip(((Q - WR) @ f + .03) / .05, 0, 1)[:, None]; t = t * t * (3 - 2 * t); return bi('fo', P) * (1 - t) + bi('ha', P) * t
def wh(P): return np.tile(np.eye(16)[3], (len(P), 1))
def wn(P): t = np.clip((P[:, 1] - (.49 * UP)[1]) / .08, 0, 1)[:, None]; return np.eye(16)[2] * (1 - t) + np.eye(16)[3] * t
# --- textúra-atlasz: törzs elöl/hátul, ujjak, nadrágszárak, kesztyű, csizma, sisak
REG = dict(tf=(0, 0, .375, .42), tb=(.375, 0, .75, .42), sl=(0, .42, .25, .72), sr=(.25, .42, .5, .72), ll=(.5, .42, .75, .82), lr=(.75, .42, 1, .82), gl=(.75, 0, 1, .21), bo=(.75, .21, 1, .42), he=(0, .72, .5, 1), vi=(.5, .82, .75, 1), nk=(.75, .82, 1, 1))
def uvr(r, u, v): x0, y0, x1, y1 = REG[r]; p = .012; return np.stack([x0 + p + (x1 - x0 - 2 * p) * u, y0 + p + (y1 - y0 - 2 * p) * v], -1)
def limb(P, a, b, c, ref):
    """hengeres kiterítés két csont mentén: v = hossz, u = szög a ref irányhoz (varrat a túloldalon)"""
    l1, l2 = np.linalg.norm(b - a), np.linalg.norm(c - b); ab, bc = (b - a) / l1, (c - b) / l2; t1 = (P - a) @ ab; t2 = (P - b) @ bc; m = nz(ab + bc); k = np.clip(((P - b) @ m) / .12 + .5, 0, 1); t = (t1 * (1 - k) + (l1 + t2) * k) / (l1 + l2); ax = nz(ab + bc) * np.ones_like(P); ax = ab * (1 - k[..., None]) + bc * k[..., None]; ax /= np.linalg.norm(ax, axis=-1, keepdims=True); cen = np.where(k[..., None] < .5, a + t1[..., None] * ab, b + t2[..., None] * bc); q = P - cen; r = ref - (ax @ ref)[..., None] * ax; r /= np.linalg.norm(r, axis=-1, keepdims=True); o = np.cross(ax, r); return np.arctan2((q * o).sum(-1), (q * r).sum(-1)), t
def regions(kind, V, F):
    """arconként (régió), majd csúcsonként uv; varratnál csúcskettőzés"""
    C = V[F].mean(1); out = []
    def emit(r, sel, fu):
        f = F[sel]; 
        if not len(f): return
        P = V[f]; c = P.mean(1); uv = fu(P, c); out.append((f, uvr(r, uv[..., 0], uv[..., 1])))
    cyl = lambda a, b, c_, ref, pad=0.: (lambda P, c: (lambda th, t, tc: np.stack([.5 + (tc[:, None] + (th - tc[:, None] + np.pi) % (2 * np.pi) - np.pi) / (2 * np.pi), np.clip((t + pad) / (1 + 2 * pad), 0, 1)], -1))(*limb(P, a, b, c_, ref), limb(c, a, b, c_, ref)[0]))
    if kind == 'jacket':
        Q = S(C); u, f = arm(Q); sl = np.minimum(u, f) < torso(C) - .004; fr = (C @ FW) > 0; pl = lambda s: (lambda P, c: np.stack([.5 + s * P[..., 0] / .50, 1 - ((P @ UP) + .13) / .70], -1)); emit('tf', ~sl & fr, pl(1)); emit('tb', ~sl & ~fr, pl(-1)); emit('sl', sl & (C[:, 0] > 0), cyl(SH, EL, WR, A((1, .5, 0.)), .06)); emit('sr', sl & (C[:, 0] < 0), cyl(SH * M, EL * M, WR * M, A((-1, .5, 0.)), .06))
    elif kind == 'pants': emit('ll', C[:, 0] >= 0, cyl(HIP, KN, AN, A((1, .35, .25)), .10)); emit('lr', C[:, 0] < 0, cyl(HIP * M, KN * M, AN * M, A((-1, .35, .25)), .10))
    elif kind == 'gloves': emit('gl', C[:, 0] >= 0, lambda P, c: np.stack([(P[..., 0] - GR[0]) / .16 + .5, (P[..., 2] - WR[2] + .1) / .25], -1)); emit('gl', C[:, 0] < 0, lambda P, c: np.stack([(-P[..., 0] - GR[0]) / .16 + .5, (P[..., 2] - WR[2] + .1) / .25], -1))
    elif kind == 'boots': emit('bo', C[:, 0] >= 0, lambda P, c: np.stack([(P[..., 2] - AN[2] + .15) / .42, 1 - (P[..., 1] - AN[1] + .12) / .36], -1)); emit('bo', C[:, 0] < 0, lambda P, c: np.stack([(P[..., 2] - AN[2] + .15) / .42, 1 - (P[..., 1] - AN[1] + .12) / .36], -1))
    elif kind in ('helmet', 'visor'): emit('he' if kind == 'helmet' else 'vi', np.ones(len(F), bool), lambda P, c: (lambda th, tc: np.stack([.5 + (tc[:, None] + (th - tc[:, None] + np.pi) % (2 * np.pi) - np.pi) / (2 * np.pi), np.clip(.5 - (P[..., 1] - HC[1]) / .32, 0, 1)], -1))(np.arctan2(P[..., 0] - HC[0], P[..., 2] - HC[2]), np.arctan2(c[:, 0] - HC[0], c[:, 2] - HC[2])))
    else: emit('nk', np.ones(len(F), bool), lambda P, c: np.stack([P[..., 0] / .3 + .5, P[..., 2] / .3 + .5], -1))
    f = np.concatenate([o[0] for o in out]).reshape(-1); uv = np.concatenate([o[1] for o in out]).reshape(-1, 2); key = np.c_[f, np.round(uv * 20000).astype(int)]; _, i, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); return f[i], uv[i], inv.reshape(-1, 3)
ALL = [jacket, pants, lambda P: boot(S(P)), lambda P: glove(S(P)), shell]
def ao(V, N):
    o = np.zeros(len(V)); P = V + N * .003
    for d, w in ((.012, .22), (.03, .24), (.06, .22), (.12, .2), (.22, .16)): q = P + N * d; s = np.min([g(q) for g in ALL], 0); o += w * np.clip(1 - s / d, 0, 1)
    return np.clip(1 - o * 1.05, .12, 1)
def main():
    b = lambda *p, m=.09: (np.min(p, 0) - m, np.max(p, 0) + m); G = []
    jobs = [('jacket', jacket, wj, .0085, *b(-SH, SH, EL, WR, EL * M, WR * M, .53 * UP, -.12 * UP - .12 * FW, -.12 * UP + .1 * FW), (0, .74, .55, 0)), ('pants', pants, wp, .009, *b(KN, AN, KN * M, AN * M, A((0, .06, -.12)), A((0, -.16, 0)), HIP), (0, .8, .6, 0)), ('gloves', lambda P: glove(S(P)), wg, .0042, *b(WR - nz(WR - EL) * .09, GR, m=.07), (0, .62, .5, 0)), ('boots', lambda P: boot(S(P)), wb, .0068, *b(AN + nz(KN - AN) * .2, TOE, AN + A((0, -.09, -.07)), m=.07), (0, .5, .35, 0)), ('helmet', helmet, wh, .0066, HC - .2, HC + .21, (0, .13, 0, 0)), ('visor', visor, wh, .0085, HC - .2, HC + .21, (.35, .07, 0, 0)), ('neck', neck, wn, .012, *b(.45 * UP, J['head'] + A((0, .05, 0)), m=.1), (0, .9, .4, 0))]
    out = {}; meta = dict(bones=BONES, joints=[J[k].round(5).tolist() for k in BONES], grip=GR.round(5).tolist(), toe=TOE.round(5).tolist(), head=HC.round(5).tolist(), up=UP.round(5).tolist(), parts=[], reg=REG)
    for name, fn, wf, st, lo, hi, mr in jobs:
        V, F, N = mesh(fn, lo, hi, st)
        if name in ('gloves', 'boots'): n = len(V); V = np.r_[V, V * M]; N = np.r_[N, N * M]; F = np.r_[F, F[:, ::-1] + n]
        if name == 'visor': k = port(V) < .0105; F = F[k[F].all(1)]
        Wt = wf(V); a = ao(V, N) if name != 'visor' else np.ones(len(V)); 
        if name == 'helmet': a = np.minimum(a, np.clip((port(V) + .001) / .004, .0, 1) * (shell(V) < -.004) + (shell(V) >= -.004))
        i, uv, F2 = regions(name, V, F); u, inv = np.unique(F2, return_inverse=True); i, uv, F2 = i[u], uv[u], inv.reshape(-1, 3); T = np.argsort(-Wt, 1)[:, :4]; w4 = np.take_along_axis(Wt, T, 1); w4 /= w4.sum(1, keepdims=True); k = len(meta['parts']); meta['parts'].append(dict(n=name, mr=mr))
        out |= {f'p{k}': V[i].astype('f4'), f'n{k}': N[i].astype('f4'), f'a{k}': a[i].astype('f4'), f'u{k}': uv.astype('f4'), f'b{k}': T[i].astype('u1'), f'w{k}': w4[i].astype('f4'), f'i{k}': F2.astype('u4')}; print(name, len(V), 'pont', len(F2), 'háromszög')
    os.makedirs(os.path.join(ROOT, '.cache'), exist_ok=True)
    with open(os.path.join(ROOT, '.cache', 'rider.raw'), 'wb') as fo:
        arr, blob, off = [], [], 0
        for k, v in out.items(): v = np.ascontiguousarray(v); arr.append(dict(n=k, t=str(v.dtype), o=off, l=int(v.size))); blob.append(v.tobytes()); off += v.nbytes
        h = json.dumps(dict(arrays=arr, meta=meta)).encode(); h += b' ' * ((8 - (len(h) + 4) % 8) % 8); fo.write(np.uint32(len(h)).tobytes() + h + b''.join(blob))
main()
