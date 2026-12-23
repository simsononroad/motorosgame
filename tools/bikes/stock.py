"""Közös részegységek a további motorokhoz: motorblokkok, csőkormány, futómű, farok."""
from cockpit import *
def PHOTO(cs=700, ch=600, D=4500, w=100): k = 1 / (1 - w / D); return photo(cs, ch, D, k, -cs * (k - 1), -ch * (k - 1)) # a w mélységben mért pontok önmagukra képződnek
def both(f):
    for s in (1, -1): f(s)
# ---------------------------------------------------------------- blokkok (helyi pontok: s,h)
def cp2(ds=0, dh=0, m='engine'):
    """Yamaha CP2 (R7, MT-07, Ténéré)"""
    with at((ds, dh, 0)):
        crankcase([(520, 300, 20), (520, 430, 30), (556, 540, 30), (610, 572, 40), (730, 560, 30), (830, 500, 20), (880, 450, 16), (880, 360, 20), (850, 300, 20), (730, 262, 14), (600, 262, 14)], 224, m); cylblock((800, 470), 24, 232, 130, 88, m, head=80, cam=46, plugs=2)
        plate([(552, 400), (548, 480), (575, 545), (640, 562), (700, 545), (735, 500), (742, 440), (730, 380), (700, 330), (650, 300), (590, 318)], -148, -106, m, 12, step=14); cover((645, 462), 88, -146, m, 26, -1, 6, .5, bm='steel'); bolts([(552, 400), (548, 478), (574, 544), (640, 560), (700, 544), (735, 498), (650, 302), (590, 320)], -145, 6.5, 'steel', -1); cover((640, 330), 34, -138, m, 14, -1, 4, .5); cover((795, 455), 34, -128, m, 14, -1, 4, .5)
        plate([(580, 380), (570, 480), (640, 548), (730, 530), (752, 450), (720, 360), (650, 330)], 104, 138, m, 12); cover((662, 445), 74, 136, m, 20, 1, 8, .5); plate([(505, 340), (500, 430), (550, 470), (585, 430), (585, 350)], 94, 122, m, 8)
        for z in (-52, 52): tube([(770, 590, z), (720, 620, z), (680, 650, z)], [24, 23, 26], 'rubber', 16)
        cyl((845, 345, -40), (905, 335, -40), 33, 'black', 24, ch=3)
def four(c=(640, 420), tilt=26, W=330, head=(76, 46), H=92, m='engine', sc=1., front=250, air=True, cc=88, cyl_at=(168, 60), plugs=4, c2=(168, -26, 50)):
    """soros négyhengeres: c = főtengely/kuplung közepe (s,h); a doboz a kuplungfedél köré épül"""
    x, y = c
    with at((x, y, 0), sc=sc):
        crankcase([(-120, -118, 20), (-126, 10, 30), (-92, 96, 30), (-30, 132, 40), (96, 122, 30), (190, 70, 20), (232, 14, 16), (232, -70, 20), (200, -128, 20), (90, -150, 14), (-40, -150, 14)], W * .74, m); cylblock(cyl_at, tilt, W, 132, H, m, head=head[0], cam=head[1], plugs=plugs)
        plate([(-98, -52), (-100, 26), (-70, 86), (-8, 104), (52, 88), (90, 46), (150, 34, 14), (212, 26, 14), (222, -46, 14), (170, -86), (84, -102), (20, -126), (-50, -112)], -W * .5, -W * .36, m, 12, step=14); cover((0, 0), cc, -W * .5 + 2, m, 28, -1, 6, .5); cover(c2[:2], c2[2], -W * .5 + 4, m, 18, -1, 5, .5); bolts([(-96, -50), (-98, 26), (-68, 86), (-8, 102), (52, 86), (90, 46), (210, 24), (220, -44), (168, -84), (84, -100), (20, -124), (-50, -110)], -W * .5, 6.5, 'steel', -1)
        plate([(80, -70), (74, 30), (130, 78), (212, 60), (232, -20), (204, -84), (140, -100)], W * .34, W * .48, m, 12); cover((160, -14), 74, W * .48 - 2, m, 26, 1, 8, .55); plate([(-120, -70), (-124, 40), (-60, 76), (0, 52), (6, -40), (-40, -90)], W * .3, W * .4, m, 9); bolts([(-112, -60), (-114, 34), (-60, 66), (-6, 46), (0, -36)], W * .4, 6, 'steel', 1)
        cyl((214, -86, -30), (282, -96, -30), 34, 'black', 24, ch=3); plate([(-60, -140, 10), (150, -140, 10), (110, -205, 20), (-10, -205, 20)], -80, 80, m, 10)
        if air:
            for i in range(4): z = (i - 1.5) * W * .235; a = math.radians(tilt); q = (cyl_at[0] + math.sin(a) * (H + 40) - 62, cyl_at[1] + math.cos(a) * (H + 40) + 10); tube([(q[0], q[1], z), (q[0] - 46, q[1] + 26, z), (q[0] - 80, q[1] + 60, z)], [25, 24, 27], 'rubber', 14)
def ports4(p, W=330, sc=1.): return [(p[0], p[1], (i - 1.5) * W * .235) for i in range(4)]
def single(c, tilt=12, W=(180, 150), D=120, H=96, head=(70, 44), m='engine', cc=70, S=1., cyl_at=(110, 56), fins=0):
    """vízhűtéses egyhengeres"""
    x, y = c
    with at((x, y, 0), sc=S):
        crankcase([(-120, -96, 20), (-124, 20, 30), (-80, 86, 30), (0, 104, 30), (110, 100, 26), (176, 56, 20), (190, -20, 22), (160, -90, 26), (60, -124, 20), (-60, -122, 20)], W[0], m); cylblock(cyl_at, tilt, W[1], D, H, m, fins=fins, head=head[0], cam=head[1], plugs=1)
        plate([(-88, -60), (-90, 30), (-50, 82), (20, 90), (110, 70), (160, 30), (160, -40), (110, -82), (10, -104)], -W[0] * .5 - 34, -W[0] * .5 + 6, m, 11, step=12); cover((0, 0), cc, -W[0] * .5 - 32, m, 22, -1, 6, .5); cover((112, -6), 40, -W[0] * .5 - 30, m, 14, -1, 4, .5); bolts([(-86, -58), (-88, 30), (-50, 80), (20, 88), (108, 68), (158, 30), (158, -38), (108, -80), (10, -102)], -W[0] * .5 - 33, 6, 'steel', -1)
        plate([(40, -70), (30, 30), (80, 80), (150, 60), (176, -10), (140, -80)], W[0] * .5 - 6, W[0] * .5 + 28, m, 10); cover((104, -6), 62, W[0] * .5 + 26, m, 18, 1, 7, .5); plate([(-112, -50), (-116, 36), (-50, 60), (0, 40), (0, -40), (-50, -70)], W[0] * .5 - 8, W[0] * .5 + 12, m, 8)
# ---------------------------------------------------------------- futómű
def wheels(b, kf='V', nf=5, wf=(120, 216, 89), wr=(180, 216, 140), m='black', style='sport', w=(19, 13), a=.27, disc_f=(149, 68), two=True, disc_r=122, tooth=43, carrier='black', hub=(36, 44), rt=88, edge=None, wave=0, dside=(1, -1), rside=-1, phase=0.):
    c, R = (b.wb, b.rf), (0, b.rr); r = rim(m)
    with node('wheel_f'): cast(c, b.rf, *wf, style, nf, kf, r, hub[0], w=w, a=a, edge=edge, phase=phase); [disc(c, disc_f[0], s * disc_f[1], disc_f[0] * .75, 4.5, wave, 46, 'disc', carrier, 5, 44, 2, 1) for s in (dside if two else (dside[0],))]
    with node('wheel_r'): cast(R, b.rr, *wr, style, nf, kf, r, hub[1], w=(w[0] + 2, w[1] + 2), a=a, edge=edge, phase=phase); disc(R, disc_r, rside * 88, disc_r * .67, 5, wave, 36, 'disc', 'steel', 5, 38, 2, 0); sprocket(R, 88, rt, 7, 'alud', tooth, 46)
def axle_nuts(b, w=122): both(lambda s: lathe([(0.01, 9), (9, 9), (14, 6), (14, 0)], (b.wb, b.rf, s * w), (0, 0, s), 'black', 6, orient=False))
def reflector(p, w): both(lambda s: lathe([(0.01, 7), (17, 7), (21, 2), (21, -3)], (p[0], p[1], s * w), (0, 0, s), 'orange', 24, orient=False))
# ---------------------------------------------------------------- kormány
def barset(gL, gI, cl, w=(385, 262), wc=50, hl=None, kind='yamaha', res='box', m='black', mid=None, lever_m='black', route=None, mir=None, tilt=30, up=22, hyd=False, r=11.2, end='black', msz=(150, 92), mshape='blade', mt=(6, 6), ms=0, mm='black'):
    """csőkormány bilincsekkel, kapcsolókkal, tükörrel: gL/gI = markolat külső/belső vége (s,h), cl = a cső közepe a hídnál, mir = tükörfej (s,h,w)"""
    s, h = cl; mid = mid or [(s - 14, h + (gI[1] - h) * .55, 150)]; bar([(s, h, 0), (s, h, wc + 14), *mid, (*gI, w[1] - 26), (*gI, w[1])], m, r); risers((s, h), wc, hl or h - 42, m if m != 'gold' else 'black')
    x, y = s + 46, h; controls((*gL, w[0]), (*gI, w[1]), res=res, kind=kind, tilt=tilt, lever_m=lever_m, hyd=hyd, end=end, route=route or [(gI[0] + 74, gI[1] + 16, 170), (x + 26, y + 34, 96), (x + 40, y - 60, 62), (x + 36, y - 170, 50)], routeL=[(gI[0] + 70, gI[1] + 8, 176), (x + 20, y + 18, 118), (x + 34, y - 90, 88), (x + 14, y - 210, 82)], loom=[(gI[0] + 54, gI[1] - 26, 150), (x, y - 26, 96), (x + 18, y - 120, 64)])
    if mir: mirror((gI[0] + 14, gI[1] + up, w[1] - 62), mir, msz, *mt, mshape, bend=((gI[0] + mir[0]) / 2 + 12, gI[1] * .45 + mir[1] * .55, (w[1] - 62) * .55 + mir[2] * .45), m=mm, stem=ms or 5.5)
def tail(pts, w0=26, w1=40, plate_=(-330, 600), tilt=66, ind=None, m='black', L=66, size=(200, 150), sz=1.):
    """rendszámtábla-tartó: oldalnézeti körvonal, tábla, irányjelzők"""
    plate(pts, -w0, w0, m, 5, step=14); numplate(plate_, tilt, *size)
    if ind: both(lambda s: indicator((*ind, s * w1), L, s, False, sz=sz))
def prof(ht, hb, W, kt=.55, hm=.5, wb=.95, kc=.9): H = ht - hb; return [(0, ht), (W * kt, ht - .018 * H), (W * kc, ht - .15 * H), (W, ht - hm * H), (W * wb, hb)]
def hull(st, m='paint', nu=6, nv=5, cr=(), caps=(False, False), **k):
    """szimmetrikus test oldalnézeti felső/alsó élből: (s, felső h, alsó h, félszélesség[, lapos tető aránya, legszélesebb pont, alsó arány])"""
    sym([(r[0], prof(*r[1:])) for r in st], m, nu, nv, cr=cr, caps=caps, **k)
def saddle(st, m='seat'): sym([(r[0], prof(*r[1:4], *(r[4:] or (.68, .55, .96)), kc=.94)) for r in st], m, 5, 4, caps=(True, True))
def seam(P, w, r=2, m='dark'): tube([(s, h, w) for s, h in P], r, m, 6, mirror=True)
def projector(c, r, ax=(1, 0, 0), m='blackg', lens='head'): lathe([(0.01, r * .3), (r * .7, r * .22), (r, 0)], c, ax, lens, 32, orient=False); lathe([(r, 0), (r + 4, 7), (r + 9, 7), (r + 11, -24)], c, ax, m, 32, orient=False)
def sheets(L, m='black', w=(-90, 90)): [plate(p, *w, m, 4) for p in L]
def seat(st, nu=5, nv=4, m='seat'): sym(st, m, nu, nv, caps=(True, True))
def frontbolts(P, w, r=8): bolts(P, w, r, 'steel', 1); bolts(P, -w, r, 'steel', -1)
def stays(P, r=8, m='black'): tube(P, r, m, 10, mirror=True)
def clipset(fk, gL, gI, w=(336, 216), q=52, wf=105, ro=26, kind='yamaha', res='cyl', tilt=26, lever_m='black', **k):
    """csutakkormány bilincsekkel, kapcsolókkal, vezetékekkel"""
    clipon(fk, q, wf, ro, (*gI, w[1])); x, y = gI; controls((*gL, w[0]), (*gI, w[1]), res=res, kind=kind, tilt=tilt, lever_m=lever_m, route=[(x + 88, y + 34, 96), (x + 96, y - 14, 60), (x + 78, y - 84, 50), (x + 60, y - 164, 46)], routeL=[(x + 84, y + 26, 100), (x + 86, y - 24, 70), (x + 70, y - 104, 64), (x + 50, y - 184, 60)], loom=[(x + 50, y - 32, 66), (x + 60, y - 84, 56), (x + 60, y - 144, 50)], **k)
def ellipsoid(c, r, m, n=18, k=9): x, y, z = c; loft([[(x + r[0] * math.cos(a) * q, y + r[1] * math.sin(a) * q, z + r[2] * t) for a in np.arange(n) * 2 * pi / n] for t, q in [(math.sin(u), max(.02, math.cos(u))) for u in np.linspace(-1.5, 1.5, k)]], m, 1, 1)
# ---------------------------------------------------------------- egykarú villa, kerek órák, V-motor
def onearm(st, m='black', hub=(66, 100, 40), c=None, r=.4):
    """bal oldali egykarú lengővilla: st = [(s, h, w közép, szélesség, magasság)], hub = (r, w belső, mélység)"""
    b = bk(); loft([[(s, h0 + y, w0 + z) for z, y in rsec2(w, hh, r)] for s, h0, w0, w, hh in st], m, 3, 3); R, w, d = hub; lathe([(26, d), (R * .72, d), (R * .95, d - 8), (R, d - 18), (R, -d * .4), (R * .8, -d * .8), (26, -d * .8)], (0, b.rr, w), (0, 0, 1), m, 44, closed=True); cyl((0, b.rr, -60), (0, b.rr, w), 26, 'alud', 28)
def dialface(O, c, tilt, w, h):
    """kör vagy bármilyen körvonalú, élő számlap; O = [(x, y)] a számlap síkjában"""
    b = bk(); c = A(wp(c), float); t = math.radians(tilt); up = A([math.cos(t), math.sin(t), 0]); n = A([-math.sin(t), math.cos(t), 0]); b.meta['dash'] = dict(c=c.tolist(), w=w, h=h, tilt=tilt, a=w / h); O = A(O, float); O = O if area(O) > 0 else O[::-1]
    with flat(), node(b.node):
        X, F = tri2d([O], 40); V = c + X[:, 1:] * up + X[:, :1] * A([0, 0, -1.]) + n * .3; F = F if np.cross(V[F[0, 1]] - V[F[0, 0]], V[F[0, 2]] - V[F[0, 0]]) @ n > 0 else F[:, ::-1]; add(V, F, 'dashb', np.tile(n, (len(V), 1)), uv=np.c_[X[:, 0] / w + .5, .5 - X[:, 1] / h], group='dash')
    return c, up, n
def gauge(c, tilt, R=50, ring='chrome', body='black', dep=54, lip=7):
    """egyetlen kerek óra"""
    c, up, n = dialface(circ(0, 0, R + 1, 48), c, tilt, 2 * R, 2 * R)
    with flat(): lathe([(R - 1, 1), (R + .5, lip), (R + 3, lip + 1), (R + 6, lip - 1), (R + 7, 0), (R + 7, -6)], c, n, ring, 56, orient=False); lathe([(R + 6, -5), (R + 5, -dep * .6), (R * .8, -dep * .9), (R * .4, -dep), (.01, -dep)], c, n, body, 40, orient=False)
def gauge2(c, tilt, R=40, ring='black', body='black', dep=50):
    """két egyforma kerek óra közös lapon (sebesség + fordulatszám), köztük a jelzőlámpák"""
    w = R / 236 * 1024; h = 2 * R * 1.1; D = 250 / 1024 * w; O = [(D + (h / 2) * math.cos(a), (h / 2) * math.sin(a)) for a in np.linspace(-pi / 2, pi / 2, 24)]; O += [(-x, -y) for x, y in O]; c, up, n = dialface(O, c, tilt, w, h); ri = A([0, 0, -1.])
    with flat():
        for d in (1, -1): q = c + ri * d * D; lathe([(R + .2, 0), (R + .6, 6), (R + 2.6, 7), (R + 4.4, 5), (R + 4.6, -4)], q, n, ring, 48, orient=False); lathe([(R + 4, -2), (R + 3, -dep * .6), (R * .8, -dep * .9), (R * .4, -dep), (.01, -dep)], q, n, body, 36, orient=False)
        loft([[c + ri * x * k + up * y * k - n * z for x, y in O] for z, k in ((1.2, 1.03), (6, 1.03), (12, .96), (13, .5))], body, 1, 1, deg=30)
# ---------------------------------------------------------------- orr felületére simuló lámpák, betétek
def ndepth(R, p=2.2):
    """az orridom (nose sorai) félszélessége adott (s,h) pontban"""
    R = sorted(R, key=lambda r: r[0]); H = [r[0] for r in R]
    def f(s, h): h = np.asarray(h, float); c, w, e = (np.interp(h, H, [r[i] for r in R]) for i in (1, 2, 3)); return w * np.clip((c - np.asarray(s, float)) / np.maximum(c - e, 1), 0, 1) ** (1 / p)
    return f
def onnose(R, pts, m='head', off=4, back=0, t=4, r=2, **k): f = ndepth(R); P = [(q[0], q[1]) for q in pts]; c = np.mean(P, axis=0); Q = P + [tuple((A(q) + c) / 2) for q in P] + [tuple(c)]; both(lambda s: panel(pts, [(x, y, float(f(x, y))) for x, y in Q], m, t, r, side=s, back=back, off=off, **k))
def nosepatch(R, W, m='lampin', off=3, n=17, p=2.2):
    """középső betét az orron: W = [(h, félszélesség)]"""
    R = sorted(R, key=lambda r: r[0]); H = [r[0] for r in R]; I = lambda h, i: float(np.interp(h, H, [r[i] for r in R])); W = crom(A(W, float), n=5)
    grid(A([[(I(h, 1) + off - (I(h, 1) - I(h, 3)) * abs(t * w / I(h, 2)) ** p, h, t * w) for t in np.linspace(-1, 1, n)] for h, w in W]), m)
# ---------------------------------------------------------------- veteránok: dobfék, bordás henger, gumiharmonika, kerek lámpa, dupla rugóstag
def drumwheel(c, R, W, rimR, rimW, r=80, w=110, m='alu', style='dual', hub='alud', pw=1, n=36, rm=None):
    """küllős kerék teljes szélességű dobfékkel; pw = a fékpajzs oldala"""
    wire(c, R, W, rimR, rimW, style, rm or rim('alu'), n, hub=(r, r + 7, w), hm=hub, cross=.3); h = w / 2 + 8
    lathe([(0.01, 11), (14, 11), (20, 8), (r * .5, 7), (r * .55, 4), (r * .86, 4), (r * .92, 1), (r * .92, -8)], (*c, pw * h), (0, 0, pw), m, 48, orient=False); lathe([(0.01, 6), (18, 6), (24, 2), (r * .8, 0), (r * .8, -8)], (*c, -pw * h), (0, 0, -pw), hub, 48, orient=False)
    [lathe([(r - 2, z - 1.6), (r + 3, z - 1.6), (r + 3, z + 1.6), (r - 2, z + 1.6)], (c[0], c[1], 0), (0, 0, 1), hub, 40, closed=True) for z in np.linspace(-w * .3, w * .3, 5)] if not bk().lod else None
def axle(c, w, r=12): cyl((*c, -w), (*c, w), 7, 'steel', 12); both(lambda s: lathe([(0.01, 9), (r - 4, 9), (r, 6), (r, 0)], (*c, s * w), (0, 0, s), 'steel', 6, orient=False))
def bellows(a, b_, r0=24, r1=32, n=11, m='rubber'):
    """gumiharmonika a és b között"""
    a, b_ = A(a, float), A(b_, float); L = np.linalg.norm(b_ - a); P = [(r0 - 3, 0)]
    for i in range(n): P += [(r1, L * (i + .5) / n), (r0, L * (i + 1) / n)]
    lathe(P, a, (b_ - a) / L, m, 28, orient=False)
def headlamp(c, r=84, dep=110, m='black', ring='chrome', tilt=2, ax=None):
    t = math.radians(tilt); ax = (math.cos(t), math.sin(t), 0); lathe([(r + 5, 0), (r + 4, -14), (r, -dep * .3), (r * .86, -dep * .62), (r * .55, -dep * .92), (.01, -dep)], c, ax, m, 48, orient=False); lathe([(r - 4, 5), (r + 1, 9), (r + 6, 6), (r + 7, 0), (r + 5, -8)], c, ax, ring, 56, orient=False); lathe([(0.01, 15), (r * .2, 14.5), (r * .46, 12.4)], c, ax, 'head', 40, orient=False); lathe([(r * .46, 12.4), (r * .75, 8), (r - 3, 1)], c, ax, ((206, 214, 222), .75, .16, 0, 0), 48, orient=False)
def jug(c, t, W, D, H, n=9, hd=3, m='engsil', w0=0, hdm=None, r=16):
    """léghűtéses kétütemű henger: bordák + bordás hengerfej + gyertya"""
    with at((c[0], c[1], w0), rw=-t):
        box((0, H / 2, 0), (D * .66, H, W * .66), m, 14)
        for i in range(n): plate_h(H * (i + .6) / n, D * (.86 if i == 0 else 1), W * (.86 if i == 0 else 1), H / n * .3, m, r)
        g = H / n
        for i in range(hd): plate_h(H + g * (i + .7), D * (1 - .1 * i), W * (1 - .1 * i), g * .34, hdm or m, r)
        box((0, H + g * hd * .5, 0), (D * .5, g * hd, W * .5), hdm or m, 10); cyl((0, H + g * hd - 4, 0), (0, H + g * hd + 14, 0), 9, 'white', 12); cyl((0, H + g * hd + 12, 0), (0, H + g * hd + 34, 0), 11, 'black', 14, ch=3); cyl((0, H + g * hd + 26, 0), (-24, H + g * hd + 32, 0), 9, 'black', 12, ch=2)
        [cyl((x * D * .3, H * .1, z * W * .3), (x * D * .3, H + g * (hd - .4), z * W * .3), 5, 'steel', 8) for x in (1, -1) for z in (1, -1)] if not bk().lod else None
def carb(c, d=(1, 0, 0), r=22, m='alud'): c, d = A(c, float), A(d, float); cyl(c - d * 34, c + d * 34, r, m, 20, ch=2); cyl(c + A([0, -44, 0]), c + A([0, 6, 0]), r + 2, m, 20, ch=4); cyl(c, c + A([0, 48, 0]), r * .8, m, 18, ch=2); cyl(c + A([0, 46, 0]), c + A([0, 58, 0]), r * .9, 'black', 18, ch=2); cyl(c - d * 70, c - d * 32, r + 5, 'rubber', 18)
def twinshock(a, b_, w, R=24, sm='chrome', top=None, r=4, turns=12):
    def f(s): p, q = A([*a, s * w], float), A([*b_, s * w], float); t = lambda k: p + (q - p) * k; spring(t(.12), t(.8), R - r, r, turns, sm, 6); cyl(t(0), t(.86), 9, 'steel', 14); cyl(t(.7), t(1), 15, 'alud', 18, ch=2); cyl(t(.06), t(.34 if top else .13), R + 3, top or 'chrome', 22, ch=2); [cyl(A(q_) - [0, 0, 14], A(q_) + [0, 0, 14], 13, 'black', 16, ch=2) for q_ in (p, q)]
    both(f)
def roundind(p, s, r=30, front=True, L=60, m='black'): d = 1 if front else -1; q = (p[0], p[1], s * p[2]); lathe([(0.01, 12), (r * .7, 9), (r, 2)], (q[0] + d * 14, q[1], q[2]), (d, 0, 0), 'indl' if s > 0 else 'indr', 28, orient=False); lathe([(r, 3), (r + 2, 0), (r * .9, -20), (r * .4, -34), (.01, -36)], (q[0] + d * 14, q[1], q[2]), (d, 0, 0), m, 28, orient=False); cyl((q[0] - d * 6, q[1], q[2]), (q[0] - d * 6, q[1], q[2] - s * L), 8, m, 12)
def pipe2t(P, r, a, b_, R, cap='chrome', m='chrome', tip=16, taper=(.45, 1, 1, .8), inL=120, capL=70, slip=None, nd='exhaust_stock'): tube(P, r, 'chrome', 18); can(a, b_, rsec2(2 * R, 2 * R, .5), m, cap, m, capL, ('hole', tip), inL, taper=taper, node_=nd); slipons(slip or P[-1], tuple(A(b_, float) - A(a, float)))
