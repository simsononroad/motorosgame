"""Részletes vezetőállás: kapcsolócsoportok, karok, főfékhenger, bowdenek, kormánybilincs, villahíd, gyújtáskapcsoló, műszerház.
A parts.py egyszerűbb controls/bar/dash változatait írja felül; a fotóról leolvasott pontokat egyszer számolja át, így az illesztések pontosak."""
from parts import *
import parts
from contextlib import contextmanager
LBL = ((225, 228, 230), 0, .5, 0, 0)
@contextmanager
def flat():
    b = bk(); o = b.persp; b.persp = None; yield; b.persp = o
@contextmanager
def frm(o, X, Y, Z):
    """helyi rendszer tetszőleges tengelyekkel"""
    M = np.eye(4); M[:3, 0], M[:3, 1], M[:3, 2], M[:3, 3] = X, Y, Z, o; b = bk(); b.T.append(b.T[-1] @ M); yield b.T[-1]; b.T.pop()
W_ = lambda P: [wp(p) for p in P]
def bar(P, m='black', r=11.2):
    P = W_(P); Q = [(p[0], p[1], -p[2]) for p in P[::-1]] + [p for p in P if p[2] > 1]
    with flat(): tube(Q, r, m, 18, step=12)
def sect(o, cs, ch, a, b, e=.62, n=20): t = np.arange(n) * 2 * pi / n; c, s = np.cos(t), np.sin(t); return [(cs + a * np.sign(x) * abs(x) ** e, ch + b * np.sign(y) * abs(y) ** e, o) for x, y in zip(c, s)]
def face(s): return at((s, 0, 0), rh=90) # lap a vezető felé: x jobbra, y fel, -z a vezető felé
def button(x, y, w, h, z0, ht, m='dark', r=3): plate([(x + a, y + b_, r_) for a, b_, r_ in rrect(-w / 2, -h / 2, w / 2, h / 2, min(r, w / 2.1, h / 2.1))], z0 - ht, z0 + 4, m, 1.1, step=4)
def mark(P, z, m=LBL):
    if not bk().lod: plate(P, z - .35, z + 1, m, 0, step=3)
def ring(o, r0, r1, w0, w1, m='black', n=28): lathe([(r0, w0), (r1 - 1, w0), (r1, w0 + 1), (r1, w1 - 1), (r1 - 1, w1), (r0, w1)], o, (0, 0, 1), m, n, closed=True)
def switchL(sg, tilt, kind):
    with at((0, 0, 0), rw=-tilt):
        loft([sect(sg * o, cs, 0, a, b_) for o, cs, a, b_ in ((-54, -3, 15, 17), (-52, -4, 21, 24), (-45, -6, 25, 29), (-30, -7, 26, 31), (-14, -6, 25, 29), (-7, -4, 22, 24), (-5, -3, 17, 18))], 'black', 3, 1, deg=30); ring((0, 0, sg * -30), 0.1, 0.2, 0, 2) if 0 else None
        loft([sect(sg * o, -7, 0, 26.4, .7, .4) for o in (-51, -30, -8)], 'dark', 2, 1) # az osztósík
        X = lambda o: -sg * o; z = -31.5
        with face(0):
            if kind == 'bmw': button(X(-20), 15, 30, 11, z, 5, 'dark', 3); mark([(X(-20) - 9, 12), (X(-20) - 3, 12), (X(-20) - 3, 18), (X(-20) - 9, 18)], z - 5); button(X(-42), 12, 10, 16, z + 1.5, 5, 'dark', 3)
            else:
                lathe([(0.01, 6), (6, 6), (9.5, 4.5), (10, -4)], (X(-35), 13, z + 1), (0, 0, -1), 'dark', 24, orient=False); [mark([(X(-35) + 7.4 * c - 1.9 * s, 13 + 7.4 * s + 1.9 * c), (X(-35) + 7.4 * c + 1.9 * s, 13 + 7.4 * s - 1.9 * c), (X(-35) + 9 * c, 13 + 9 * s)], z - 4.4) for c, s in ((1, 0), (0, 1), (-1, 0), (0, -1))]; button(X(-15), 15, 13, 9, z + 1, 4, 'dark'); mark(rrect(X(-15) - 4, 14.2, X(-15) + 4, 15.8, .5), z - 3)
            button(X(-26), -2, 34, 11, z + .2, 1.2, 'blackg', 4); button(X(-26) + 1, -2, 11, 9, z, 9, 'grey', 3); [mark([(X(-26) + d * 15, -2), (X(-26) + d * 10.5, 1.6), (X(-26) + d * 10.5, -5.6)], z - 1.1, ((60, 220, 110), 0, .5, 0, 0)) for d in (-1, 1)]
            button(X(-28), -18, 23, 12, z + 2.5, 6, 'dark', 6); mark([(X(-28) - 5, -19.4), (X(-28) - 1, -19.4), (X(-28) + 5, -22.5), (X(-28) + 5, -13.5), (X(-28) - 1, -16.6), (X(-28) - 5, -16.6)], z - 3.5)
        box((22, 7, sg * -26), (12, 26, 17), 'dark', 5); [bolt((5, -30, sg * o), (0, -1, 0), 3.4, 'steel', 2) for o in (-44, -14)]
        if kind == 'bmw': # forgó vezérlőgyűrű a markolat mellett
            n = 28; [ring((0, 0, sg * -1), 15, 22.5, -5, 5, 'dark', n)]; [box((22.4 * math.cos(a), 22.4 * math.sin(a), sg * -1), (2.4, 1.6, 9), 'grey', .5, rw=math.degrees(a)) for a in np.arange(14) * 2 * pi / 14 if not bk().lod]
def switchR(sg, tilt, kind):
    with at((0, 0, 0), rw=-tilt):
        loft([sect(sg * o, cs, 0, a, b_) for o, cs, a, b_ in ((-52, -3, 15, 17), (-50, -4, 21, 24), (-43, -6, 24, 28), (-30, -7, 25, 29), (-12, -6, 25, 28), (-4, -3, 22, 24), (-2, -3, 18, 19))], 'black', 3, 1, deg=30); loft([sect(sg * o, -7, 0, 25.4, .7, .4) for o in (-49, -30, -5)], 'dark', 2, 1)
        X = lambda o: -sg * o; z = -30.5
        with face(0):
            button(X(-25), 13, 30, 15, z + .4, 1.4, 'blackg', 4); x, y = X(-25), 13; plate([(x - 12.5, y - 6, 2), (x + 12.5, y - 6, 2), (x + 12.5, y + 6, 2), (x - 12.5, y + 6, 2)], z - 6, z + 2, 'red', 2, step=4)
            if not bk().lod: plate(circ(x + 6, y, 3.6, 14), z - 6.4, z - 5, LBL, 0, [circ(x + 6, y, 2.5, 12)], step=2); mark([(x - 8, y - .7), (x - 4, y - .7), (x - 4, y + .7), (x - 8, y + .7)], z - 6)
            button(X(-25), -4, 25, 11, z + .4, 5, 'dark', 5); plate(circ(X(-25), -4, 3.2, 14), z - 5, z, LBL, 0, [circ(X(-25), -4, 2.2, 12)], step=2) if not bk().lod else None; mark([(X(-25) + 1, -4.5), (X(-25) - 1.8, -3.4), (X(-25) - .2, -1.2)], z - 5)
            button(X(-25), -19, 18, 11, z + 2.8, 5, 'dark', 3); mark([(X(-25), -14.6), (X(-25) + 5, -22.6), (X(-25) - 5, -22.6)], z - 2.2, ((235, 50, 30), 0, .4, 0, 0)); mark([(X(-25), -17.4), (X(-25) + 2.4, -21.2), (X(-25) - 2.4, -21.2)], z - 2.6, 'dark')
        [bolt((5, -29, sg * o), (0, -1, 0), 3.4, 'steel', 2) for o in (-42, -12)]
    lathe([(15, 0), (22, 0), (23, 1.5), (23, 6), (21, 8), (15, 8)], (0, 0, sg * -2 if sg > 0 else 2 - 8), (0, 0, 1), 'dark', 32, closed=True)
def blade(sg, L, m, brake, short=0):
    """fék-/kuplungkar: lapos, ívelt keresztmetszet, gömbölyű vég; a kar a markolat előtt fut"""
    E = L - 12 - short; P = [(-44, 37, -3, 10, 6), (-34, 38, -3, 11, 6.5), (-20, 44, -4, 9, 5.5), (0, 54, -5, 7.5, 5), (E * .3, 60, -7, 6.4, 5), (E * .55, 60, -8, 5.8, 5), (E * .8, 56, -8, 5.4, 5), (E - 8, 54, -8, 5.2, 5), (E - 1, 56, -8, 7, 6.6), (E + 6, 57, -8, 7, 6.6), (E + 11, 57, -8, 3.6, 3.4)]
    loft([sect(sg * o, s, h, a, b_, .8, 14) for o, s, h, a, b_ in P], m, 4, 1, deg=40)
    cyl((38, -12, sg * -36), (38, 7, sg * -36), 6.5, 'steel', 16, ch=1); bolt((38, 7, sg * -36), (0, 1, 0), 6, 'steel', 3)
    lathe([(0.01, 0), (7.5, 0), (8.5, 1.5), (8.5, 6), (7.5, 7.5), (0.01, 7.5)], (30, -4, sg * -14), (.96, 0, sg * -.28), 'dark', 14, orient=False)
def perch(sg, bar, brake):
    o = -66; ring((0, 0, sg * o), bar - .5, bar + 8, -10, 10, 'black'); loft([sect(sg * q, s, h, a, b_, .7, 16) for q, s, h, a, b_ in ((-76, 16, -1, 9, 9), (-66, 20, -2, 12, 11), (-52, 28, -3, 13, 11), (-38, 37, -3, 12, 10.5), (-28, 40, -3, 8, 9))], 'black', 3, 1, deg=36)
    [bolt((-8, d * (bar + 4), sg * o), (-1, 0, 0), 4.4, 'steel', 9) for d in (1, -1)]
def controls(gL, gI, clutch=True, lever_m='alu', res='box', hyd=False, bar=11, heat=False, guard=None, dz=0, tilt=30, kind='honda', route=None, routeL=None, loom=None, end='black', short=0, bre='alu'):
    """gL/gI = bal markolat külső/belső vége (s,h,w>0); route = a fékcső pontjai a főfékhenger után (w>0 a saját oldalán), routeL = a kuplungé, loom = kábelköteg"""
    gL, gI = A(wp(gL)), A(wp(gI)); route = W_(route or []); routeL = W_(routeL or []) or route; loom = W_(loom or [])
    with flat():
        for sg in (1, -1):
            m = A([1, 1, sg]); a, e = gI * m, gL * m; L = np.linalg.norm(e - a); Z = (e - a) / L * sg; F = A([1., 0, 0]) - Z[0] * Z; F /= np.linalg.norm(F); U = np.cross(Z, F)
            with frm(a, F, U, Z) as M:
                pt = lambda s, h, o: (M @ A([s, h, sg * o, 1.]))[:3]
                cyl((0, 0, sg * -118), (0, 0, sg * 6), bar, 'black', 20); grip((0, 0, 0), (0, 0, sg * L), end=None); lathe([(0.01, 22), (11, 22), (15, 19), (17, 14), (17, 3), (15.5, 0), (0.01, 0)], (0, 0, sg * L), (0, 0, sg), end, 28); lathe([(0.01, .5), (4.4, .5), (5, 1.6), (9, 1.6), (9.5, 0)], (0, 0, sg * (L + 21.6)), (0, 0, sg), 'steel', 16, orient=False)
                (switchL if sg > 0 else switchR)(sg, tilt, kind); perch(sg, bar, sg < 0); blade(sg, L, lever_m, sg < 0, short)
                if (sg < 0 or hyd) and res != 'none':
                    lathe([(0.01, 0), (10, 0), (12.5, 2), (12.5, 30), (11, 34), (11, 56), (9, 59), (0.01, 59)], (27, 5, sg * -44), (0, 0, -sg), 'black', 24); lathe([(0.01, 0), (8.5, 0), (8.5, 12), (0.01, 12)], (27, 5 - 6, sg * -109), (0, 1, 0), bre, 20, ch=0) if 0 else cyl((27, -2, sg * -110), (27, 12, sg * -110), 8.5, bre, 20, ch=1); lathe([(0.01, 6), (6.5, 6), (7.5, 5), (7.5, 0)], (27, 12, sg * -110), (0, 1, 0), 'steel', 6, orient=False); q0 = pt(27, 5, -118)
                    if res == 'box':
                        c = (25, 33 + dz, sg * -76); loft([[(c[0] + x * k, c[1] + y, c[2] + z_ * k) for x, z_ in A(outline(rrect(-22, -31, 22, 31, 9), 6.))] for y, k in ((-20, .62), (-15, .86), (-8, .97), (14, 1), (15, 1))], 'black', 2, 1, deg=30)
                        with at((c[0], c[1] + 15, c[2]), rs=-90): plate(rrect(-24, -33, 24, 33, 10), 0, 6.5, 'dark', 1.8, step=5); plate(rrect(-15, -20, 15, 20, 5), 6.5, 7.4, 'black', .6, step=5)
                        [bolt((c[0], c[1] + 21.5, c[2] + d * 26), (0, 1, 0), 4, 'steel', 2) for d in (1, -1)]; lathe([(0.01, 1.4), (5.6, 1.6), (6.4, 2.6), (8.4, 2.4), (8.8, -4)], (c[0] - 21.2, c[1] - 1, c[2]), (-1, 0, 0), ((150, 110, 40), 0, .12, 0, 0), 24, orient=False)
                    else:
                        c = A([44, 50 + dz, sg * -92]); lathe([(0.01, -22), (12, -22), (17, -19), (19, -14), (20, 12), (0.01, 12)], c, (0, 1, 0), ((205, 188, 140), 0, .3, .1, 0), 32); lathe([(0.01, 22), (12, 22), (13, 20.4), (21, 20.4), (22.5, 19), (22.5, 10), (20, 10)], c, (0, 1, 0), 'black', 32); lathe([(20.3, -4), (20.9, -4), (20.9, -2.8), (20.3, -2.8)], c, (0, 1, 0), LBL, 32, closed=True)
                        plate([(20, 6, 4), (30, 6, 4), (52, 62, 5), (42, 66, 5)], sg * -72 - 2, sg * -72 + 2, 'black', 1); tube([c + A([0, -22, 0]), c + A([-3, -32, sg * 2]), A([30, 22, sg * -84]), A([28, 14, sg * -82])], 5, 'rubber', 10, step=6)
                    q1 = [q0, pt(30, 6, -140)]; R = route; rr_, mm = 5.2, 'rubber'
                else:
                    lathe([(0.01, 0), (7, 0), (8, 1), (8, 11), (7, 12), (5, 12), (5, 18), (6, 19), (5.5, 30), (3.6, 42), (0.01, 42)], (30, 0, sg * -70), (0, 0, -sg), 'black' if lever_m == 'black' else 'alud', 18, orient=False); q1 = [pt(30, 0, -110), pt(33, 1, -134)]; R = routeL if sg > 0 else route; rr_, mm = 4, 'rubber'
                k0 = pt(-2, -20, -50); k1 = pt(0, -16, -84); k2 = pt(2, -15, -112)
            if len(R): tube([*q1, *[A(p) * m for p in R]], rr_, mm, 10, step=12)
            if len(loom): tube([k0, k1, k2, *[A(p) * m for p in loom]], 4.6, 'black', 10, step=12)
            if not bk().lod:
                d = (k2 - k1) / np.linalg.norm(k2 - k1); c = (k1 + k2) / 2 + A([0, 8, 0]); lathe([(19.5, -2), (21, -2), (21, 2), (19.5, 2)], c, d, 'dark', 20, closed=True)
def risers(P, w, hl, m='black', wd=26, m2=None):
    """kormánybilincs: alsó oszlop a hídon és csavarozott felső fél; P = a kormánycső közepe (s,h) a w helyen"""
    P = A(wp((*P, w))); w = P[2]; s, h = P[0], P[1]; hl = wp((P[0], hl, w))[1]
    with flat():
        for sg in (1, -1):
            plate([(s - 25, hl, 3), (s + 25, hl, 3), (s + 21, hl + 14, 6), (s + 20, h - 1.2, 0), (s - 20, h - 1.2, 0), (s - 21, hl + 14, 6)], sg * w - wd / 2, sg * w + wd / 2, m, 2.5); plate([(s - 21, h + 1.2, 2), (s + 21, h + 1.2, 2), (s + 20, h + 10, 6), (s + 9, h + 18, 9), (s - 9, h + 18, 9), (s - 20, h + 10, 6)], sg * w - wd / 2, sg * w + wd / 2, m2 or m, 2.5)
            for d in (1, -1):
                for z in (1, -1): lathe([(0.01, 1), (2.6, 1), (2.8, 5), (4.8, 5), (5.4, 4), (5.4, -6)], (s + d * 15.5, h + 11, sg * w + z * (wd / 2 - 6.5)), (d * .08, 1, 0), 'steel', 14, orient=False)
def crown(fk, wf, ro, cl0, steer=38, cap='alud', cap2=None, key=True, off=12, bolts_=True):
    """villahíd részletei: rugóelőfeszítő hatlapok, csillapításállító, szorítócsavarok, központi anya, gyújtáskapcsoló kulccsal"""
    p, L, f = fk; r = bk().meta['fork']['rake']; t = math.radians(r); u = A([-math.sin(t), math.cos(t), 0]); v = A([math.cos(t), math.sin(t), 0]); top = A(p(L))
    with flat(), node('steer'):
        for sg in (1, -1):
            q = top + A([0, 0, sg * wf]); c = cap if sg > 0 or not cap2 else cap2; lathe([(0.01, 15), (ro * .5, 15), (ro * .56, 14), (ro * .58, 6)], q, u, c, 6, deg=20, orient=False); lathe([(0.01, 7), (ro * .78, 7), (ro * .9, 6), (ro * .95, 0)], q, u, c, 36, orient=False); lathe([(0.01, 17), (3.4, 17), (5.6, 18.4), (6.4, 17.6), (6.4, 14)], q, u, 'steel', 18, orient=False); [lathe([(ro * .8, 7.1), (ro * .84, 7.1), (ro * .84, 7.6), (ro * .8, 7.6)], q, u, 'dark', 30, closed=True)]
            if bolts_: # szorítócsavarok a híd hátsó élén
                for z in (-7, 7): lathe([(0.01, 1.5), (3, 1.5), (3.2, 6), (5.4, 6), (6, 5), (6, -5)], q - u * (cl0 + z * .6) - v * 15 + A([0, 0, sg * (ro + 12 - 0)]), (0, 0, sg), 'steel', 14, orient=False)
        c = top - u * (cl0 - 13) - v * steer; lathe([(0.01, 5), (9, 5), (10, 13), (17, 13), (18.5, 11.5), (18.5, 2), (24, 2), (24, 0)], c, u, 'alud', 6 if 0 else 32, orient=False)
        if key:
            c = top - u * (cl0 - 13) + v * off; lathe([(0.01, 17), (9.5, 17), (10.5, 18), (19, 18), (21, 16), (21.5, 0), (23, -2)], c, u, 'black', 36, orient=False); lathe([(11, 18.1), (16.5, 18.1), (16.5, 18.6), (11, 18.6)], c, u, 'dark', 32, closed=True); [lathe([(0.01, 19), (1.2, 19), (1.2, 18)], c + (v * math.cos(a) + A([0, 0, 1]) * math.sin(a)) * 13.8, u, LBL, 8, orient=False) for a in (2.2, 3.1, 4.0)]
            with frm(c + u * 17, v, u, A([0, 0, 1])): box((0, 6, 0), (2.4, 14, 9), 'steel', 1); loft([[(x * 1.0 + 0, y, z * k) for x, z in A(outline(rrect(-4.5, -13, 4.5, 13, 4), 3.))] for y, k in ((11, .8), (13, 1), (32, 1.05), (36, .9), (37, .6))], 'black', 2, 1, deg=30); lathe([(9, -.8), (10.6, -.8), (10.6, .8), (9, .8)], (0, 41, 0), (1, 0, 0), 'steel', 24, closed=True)
def clipon(fk, q, wf, ro, gI, m='black', r=11.5, wd=30):
    """csutakkormány bilincse: kettéosztott gyűrű a villaszáron (q = távolság a szár tetejétől) és kinyúló cső a markolatig"""
    p, L, f = fk; r0 = bk().meta['fork']['rake']; t = math.radians(r0); u = A([-math.sin(t), math.cos(t), 0]); v = A([math.cos(t), math.sin(t), 0]); g = A(wp(gI))
    with flat(), node('steer'):
        for sg in (1, -1):
            c = A(p(L - q)) + A([0, 0, sg * wf]); lathe([(ro, -wd / 2), (ro + 9, -wd / 2), (ro + 10.5, -wd / 2 + 1.5), (ro + 10.5, wd / 2 - 1.5), (ro + 9, wd / 2), (ro, wd / 2)], c, u, m, 40, closed=True); e = g * [1, 1, sg]; d = e - c; d /= np.linalg.norm(d); a = c + (d - u * (d @ u)) / np.linalg.norm(d - u * (d @ u)) * (ro + 4); tube([a, a * .55 + e * .45, e], [r + 5, r + 1, r], m, 18, step=10)
            b0 = c + v * -1 * (ro + 8) + A([0, 0, -sg * 10]); [lathe([(0.01, 1.5), (3, 1.5), (3.2, 6), (5.4, 6), (6, 5), (6, -12)], b0 + u * z, (0, 0, -sg), 'steel', 14, orient=False) for z in (-8, 8)]; box(b0 + A([0, 0, sg * 6]), (14, wd - 4, 24), m, 3, rw=-r0)
def dash(c, w, h, tilt, dep=26, m='black', r=12, margin=6, bez=None, rh=0, g=(15, 9, 15, 11), hood=16, back=.72, slim=0):
    """műszerház: élő kijelző a teljes üveglapon (g = üvegkeret a képernyő körül: bal, fent, jobb, lent mm), perem, fényellenző, hátsó ház, gumibakok"""
    b = bk(); Wd, Hh = w + g[0] + g[2], h + g[1] + g[3]; c = A(wp(c), float); b.meta['dash'] = dict(c=c.tolist(), w=Wd, h=Hh, tilt=tilt, a=Wd / Hh, scr=[g[0] / Wd, g[1] / Hh, 1 - g[2] / Wd, 1 - g[3] / Hh]); t = math.radians(tilt); up = A([math.cos(t), math.sin(t), 0]); n = A([-math.sin(t), math.cos(t), 0]); ri = A([0, 0, -1.])
    with flat(), node(b.node):
        q = lambda x, y, z=0.: c + ri * x + up * y + n * z; quad_uv([q(-Wd / 2, Hh / 2), q(Wd / 2, Hh / 2), q(Wd / 2, -Hh / 2), q(-Wd / 2, -Hh / 2)], 'dashb', 'dash', f=1); x, y = Wd / 2 + margin, Hh / 2 + margin
        O = lambda x_, y_, r_: outline(rrect(-x_, -y_, x_, y_, r_), 6.)
        with at(c, rw=tilt - 90), at((0, 0, 0), rh=90): plate(rrect(-x, -y, x, y, r + margin), -3.2, 5, m, 2.4, [rrect(-Wd / 2 + 1.2, -Hh / 2 + 1.2, Wd / 2 - 1.2, Hh / 2 - 1.2, r)], step=5)
        loft([[q(px * k, py * k - dy, -z) for px, py in O(x - .5, y - .5, r + margin)] for z, k, dy in ((4, 1, 0), (10, .985, 0), (dep * .6, .93, 1), (dep, back, 3), (dep + 2, back * .8, 3))], m, 2, 1, deg=34)
        if hood: # fényellenző: a felső él mentén végigfutó, oldalt elfogyó perem
            P = [(-x, -y * .35, 0)] + [(-x, y * v_, k) for v_, k in ((.1, .35), (.55, .75))] + [(-x + r * .3, y - r * .3, .95), (-x + r * 1.4, y, 1), (-x * .4, y + 1.5, 1), (0, y + 2, 1)]; P = P + [(-a, b_, k) for a, b_, k in P[:-1][::-1]]; C = crom(A(P, float), step=9.); T = np.gradient(C[:, :2], axis=0); T /= np.linalg.norm(T, axis=1)[:, None]; Nn = np.c_[-T[:, 1], T[:, 0]]
            loft([[q(*(p_[:2] + nn * a), z * (.15 + p_[2]) if z > 0 else z) for a, z in ((-1.6, -2), (-1.6 + p_[2] * 1.2, hood * .7), (-1.2 + p_[2] * 2.2, hood), (.6 + p_[2] * 2.2, hood), (1.6 + p_[2] * 1., hood * .6), (1.8, -6))] for p_, nn in zip(C, Nn)], m, 1, 1, deg=50)
        for d in (1, -1): lathe([(0.01, 1.2), (2.4, 1.2), (2.6, 3.4), (4.4, 3.4), (4.8, 2.4), (4.8, -3)], q(d * (Wd / 2 - 7), -Hh / 2 - margin * .45, 2.4), n, 'steel', 14, orient=False) if margin >= 9 else None; cyl(q(d * Wd * .3, -Hh * .2, -dep + 2), q(d * Wd * .3, -Hh * .2, -dep - 16), 9, 'rubber', 18, ch=2)
        tube([q(0, -Hh * .25, -dep), q(0, -Hh * .5, -dep - 20), q(6, -Hh * .9, -dep - 24)], 7, 'black', 12, step=8)
def screen(rows, m='black', group='glass', n=33, p=2.3, drop=10, trim=True):
    """plexi: [(h, középvonal s, félszélesség, szél s, [lelógás])] – finom háló, legömbölyített sarkok, peremcsík"""
    R = A([(r[0], r[1], r[2], r[3], r[4] if len(r) > 4 else drop) for r in rows], float); up = R[-1, 0] > R[0, 0]; R = crom(R, n=6 if not bk().lod else 2); T = np.linspace(-1, 1, n if not bk().lod else 13)
    Q = A([[(r[1] - (r[1] - r[3]) * abs(t) ** p, r[0] - r[4] * abs(t) ** 3, t * r[2]) for t in T] for r in R]); grid(Q, m, group=group)
    if trim and not bk().lod:
        E = np.r_[Q[:, 0], Q[-1, 1:], Q[::-1, -1][1:]]; tube(E[::2], .8, ((120, 128, 134), 0, .12, 0, 0), 5, step=14, cap=False)
def fuelcap(c, ax=(0, 1, 0), R=45, m='alud', ring_m=None, n=7, key=True):
    """tanksapka: csavarozott perem, árok, homorú fedél, kulcslyukat takaró csapófül"""
    ax = A(ax, float) / np.linalg.norm(ax); c = A(c, float); rm = ring_m or m; f = A([1., 0, 0]) - ax[0] * ax; f /= np.linalg.norm(f); w = np.cross(f, ax)
    lathe([(0.01, 1.5), (R * .7, 1.5), (R * .72, 4.5), (R * .74, 5.5), (R * .95, 5.5), (R * .985, 4.4), (R, 2.4), (R + 1.5, -1.5), (R + 1.5, -6)], c, ax, rm, 56, orient=False)
    lathe([(0.01, 8), (R * .2, 8.2), (R * .4, 9), (R * .55, 10.2), (R * .61, 10.2), (R * .65, 9), (R * .665, 7), (R * .67, 1)], c, ax, m, 56, orient=False)
    if bk().lod: return
    for i in range(n): a = (i + .5) * 2 * pi / n; q = c + (f * math.cos(a) + w * math.sin(a)) * R * .845; lathe([(0.01, 6.2), (2, 6.2), (2.2, 8), (3.8, 8), (4.4, 7.2), (4.4, 5)], q, ax, 'steel', 14, orient=False)
    if key:
        with frm(c + ax * 8.4 - f * R * .12, f, ax, np.cross(f, ax)): loft([[(x * k + dx, y, z * k) for x, z in A(outline(rrect(-R * .4, -R * .19, R * .22, R * .19, R * .17), 3.))] for y, k, dx in ((-2, 1, 0), (2.2, 1, 0), (3.8, .93, 0), (4.4, .8, 0))], rm if rm != m else 'dark', 2, 1, deg=30); cyl((R * .24, 2.4, -R * .16), (R * .24, 2.4, R * .16), 2.4, 'steel', 12); box((-R * .34, 4.2, 0), (3, 1.6, R * .2), 'grey', .6)
def socket(c, ax, m='black'):
    c, ax = A(c, float), A(ax, float); lathe([(0.01, 6), (12, 6), (13.5, 5), (14, 2), (18, 2), (19, 0), (19, -8)], c, ax, m, 32, orient=False); lathe([(8.5, 6), (10.5, 6), (10.5, 6.6), (8.5, 6.6)], c, ax, 'dark', 28, closed=True); ax, u, v = basis(ax); box(c + ax * 6.4, (1.4, 1.4, 7), LBL, .3)
def bead(P, r=2.2, m='dark'): tube([(p[0], p[1], p[2]) for p in P], r, m, 8, step=12); tube([(p[0], p[1], -p[2]) for p in P], r, m, 8, step=12)
def clips(L, m='dark'): [lathe([(0.01, 1.6), (3.2, 1.6), (3.6, 2.6), (6.4, 2.2), (7.6, .6), (7.8, -3)], (s, h, w * sg), ax, m, 18, orient=False) for s, h, w, ax in L for sg in (1, -1)]
