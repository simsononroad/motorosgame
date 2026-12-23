"""Ablak-, ajtó- és kirakatatlaszok: Blenderben modellezve, Cycles-szel sütve -> public/tex/a_*.webp (alfa = üveg) + a_*_n.jpg (normál, érdesség)."""
import bpy, sys, math, random, os
import numpy as np
from PIL import Image
KIND = sys.argv[1]; TMP = sys.argv[2]; N = 4; RES = 1024
random.seed({'window': 5, 'door': 8, 'shop': 11}[KIND])
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; mats = {}; objs = []
def srgb(c): return tuple((v / 255 / 12.92 if v <= 10 else ((v / 255 + .055) / 1.055) ** 2.4) for v in c)
def mat(name, col, noise=0., rough=.5):
    k = (name, col)
    if k in mats: return mats[k]
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); o = nt.nodes.new('ShaderNodeOutputMaterial'); d = nt.nodes.new('ShaderNodeBsdfDiffuse'); c = srgb(col) + (1,); d.inputs[0].default_value = c
    if noise:
        t = nt.nodes.new('ShaderNodeTexNoise'); t.inputs['Scale'].default_value = 9; t.inputs['Detail'].default_value = 6; g = nt.nodes.new('ShaderNodeTexCoord'); mp = nt.nodes.new('ShaderNodeMapping'); mp.inputs['Scale'].default_value = (6, 6, .6) if name == 'wood' else (1, 1, 1); nt.links.new(g.outputs['Object'], mp.inputs[0]); nt.links.new(mp.outputs[0], t.inputs['Vector']); r = nt.nodes.new('ShaderNodeValToRGB'); r.color_ramp.elements[0].color = tuple(v * (1 - noise) for v in c[:3]) + (1,); r.color_ramp.elements[1].color = tuple(min(1, v * (1 + noise)) for v in c[:3]) + (1,); r.color_ramp.elements[0].position = .3; r.color_ramp.elements[1].position = .7; nt.links.new(t.outputs[0], r.inputs[0]); nt.links.new(r.outputs[0], d.inputs[0])
    nt.links.new(d.outputs[0], o.inputs[0]); m['rough'] = rough; m['glass'] = 0.; mats[k] = m; return m
def emit(name, col, s=1.):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); o = nt.nodes.new('ShaderNodeOutputMaterial'); e = nt.nodes.new('ShaderNodeEmission'); e.inputs[0].default_value = col + (1,); e.inputs[1].default_value = s; nt.links.new(e.outputs[0], o.inputs[0]); return m
GL = bpy.data.materials.new('glass'); GL.use_nodes = True; _nt = GL.node_tree; _nt.nodes.clear(); _o = _nt.nodes.new('ShaderNodeOutputMaterial'); _t = _nt.nodes.new('ShaderNodeBsdfTransparent'); _t.inputs[0].default_value = (.80, .84, .84, 1); _nt.links.new(_t.outputs[0], _o.inputs[0]); GL['rough'] = .05; GL['glass'] = 1.
class Cell:
    """valós méretű (W x H méter) elem egy cellába skálázva"""
    def __init__(s, i, W, H): s.cx = i % N; s.cy = N - 1 - i // N; s.W = W; s.H = H
    def P(s, x, y, z): return (s.cx + x / s.W, y, s.cy + z / s.H)
    n = 0
    def box(s, x0, x1, z0, z1, y0, y1, m, bev=.006):
        Cell.n += 1; e = (Cell.n * 7 % 11) * .0011; y0 -= e; y1 += e * .3  # nincs egybeeső sík
        me = bpy.data.meshes.new('b'); v = [s.P(a, b, c) for a in (x0, x1) for b in (y0, y1) for c in (z0, z1)]; me.from_pydata(v, [], [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]); o = bpy.data.objects.new('b', me); o.data.materials.append(m); sc.collection.objects.link(o)
        if bev and min(x1 - x0, z1 - z0) > bev * 3: b = o.modifiers.new('b', 'BEVEL'); b.width = bev / max(s.W, s.H); b.segments = 2
        return o
    def quad(s, pts, m):
        me = bpy.data.meshes.new('q'); me.from_pydata([s.P(*p) for p in pts], [], [tuple(range(len(pts)))]); o = bpy.data.objects.new('q', me); o.data.materials.append(m); sc.collection.objects.link(o); return o
    def curtain(s, x0, x1, z0, z1, y, m, n=9, amp=.03):
        k = 80; v = []; f = []
        for i in range(k + 1): x = x0 + (x1 - x0) * i / k; yy = y + amp * math.sin(i / k * n * 2 * math.pi + s.cx) + amp * .4 * math.sin(i * 1.7); v += [s.P(x, yy, z0), s.P(x, yy, z1)]
        for i in range(k): f.append((i * 2, i * 2 + 2, i * 2 + 3, i * 2 + 1))
        me = bpy.data.meshes.new('c'); me.from_pydata(v, [], f); [setattr(p, 'use_smooth', True) for p in me.polygons]; o = bpy.data.objects.new('c', me); o.data.materials.append(m); sc.collection.objects.link(o); return o
    def slats(s, x0, x1, z0, z1, y, m, h=.05, tilt=.012):
        n = int((z1 - z0) / h)
        for i in range(n): a = z0 + (z1 - z0) * i / n; b = z0 + (z1 - z0) * (i + 1) / n; s.quad([(x0, y, a + .004), (x1, y, a + .004), (x1, y + tilt, b), (x0, y + tilt, b)], m)
        s.box(x0, x1, z0, z1, y + .02, y + .03, mat('dark', (20, 18, 16)), 0)
    def text(s, t, x, z, h, m, y=-.03):
        cu = bpy.data.curves.new('t', 'FONT'); cu.body = t; cu.align_x = 'CENTER'; cu.align_y = 'CENTER'; cu.extrude = .01; f = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
        if os.path.exists(f): cu.font = bpy.data.fonts.load(f, check_existing=True)
        cu.size = 1; o = bpy.data.objects.new('t', cu); o.data.materials.append(m); sc.collection.objects.link(o); o.rotation_euler = (math.pi / 2, 0, 0); o.location = s.P(x, y, z); o.scale = (h / s.W, h / s.H, 1); return o
WHITE, BROWN, DBR, DARK = (236, 236, 232), (112, 72, 44), (74, 48, 32), (24, 24, 26)
def sash(c, x0, x1, z0, z1, fm, bars_v=0, bars_h=(), fw=.065, y=.05):
    c.box(x0, x0 + fw, z0, z1, y - .035, y + .04, fm); c.box(x1 - fw, x1, z0, z1, y - .035, y + .04, fm); c.box(x0, x1, z0, z0 + fw, y - .035, y + .04, fm); c.box(x0, x1, z1 - fw, z1, y - .035, y + .04, fm)
    for i in range(bars_v): x = x0 + (x1 - x0) * (i + 1) / (bars_v + 1); c.box(x - .013, x + .013, z0, z1, y - .02, y + .02, fm, .003)
    for h in bars_h: z = z0 + (z1 - z0) * h; c.box(x0, x1, z - .013, z + .013, y - .02, y + .02, fm, .003)
    c.quad([(x0 + fw, y, z0 + fw), (x1 - fw, y, z0 + fw), (x1 - fw, y, z1 - fw), (x0 + fw, y, z1 - fw)], GL)
def room(c, W, H, wall=(150, 140, 126)):
    d = .75; m = mat('room', wall); c.box(-.02, W + .02, -.02, H + .02, d, d + .01, m, 0); c.box(-.03, 0, 0, H, .1, d, m, 0); c.box(W, W + .03, 0, H, .1, d, m, 0); c.box(0, W, H, H + .03, .1, d, mat('ceil', (190, 186, 178)), 0); c.box(0, W, -.03, 0, .1, d, mat('floor', (90, 70, 52)), 0)
def window(i, W=1.3, H=1.4, frame=WHITE, sashes=2, bv=0, bh=(), cur=None, shut=0., sc_=(206, 176, 120), fr=.05, plant=False, reveal=(214, 208, 196)):
    c = Cell(i, W, H); room(c, W, H); fm = mat('frame', frame, .04 if frame == WHITE else .18); rv = mat('rev', reveal)
    c.box(0, W, 0, H, -.02, .0, rv, 0) if False else None
    for a in ((0, .03, 0, H), (W - .03, W, 0, H), (0, W, H - .03, H), (0, W, 0, .03)): c.box(*a, -.015, .12, rv, .004)
    c.box(.03, .03 + fr, .03, H - .03, -.0, .1, fm); c.box(W - .03 - fr, W - .03, .03, H - .03, -.0, .1, fm); c.box(.03, W - .03, .03, .03 + fr, -.0, .1, fm); c.box(.03, W - .03, H - .03 - fr, H - .03, 0, .1, fm)
    a, b = .03 + fr, W - .03 - fr; w = (b - a) / sashes
    for k in range(sashes): sash(c, a + k * w + .004, a + (k + 1) * w - .004, .03 + fr, H - .03 - fr, fm, bv, bh)
    if cur == 'sheer': c.curtain(.08, W - .08, .05, H - .05, .2, mat('sheer', (232, 230, 222)), 13, .02)
    if cur == 'sides': c.curtain(.08, W * .3, .05, H - .05, .22, mat('cur', (196, 160, 112)), 5, .03); c.curtain(W * .7, W - .08, .05, H - .05, .22, mat('cur', (196, 160, 112)), 5, .03); c.curtain(.08, W - .08, .05, H - .05, .3, mat('sheer', (214, 212, 204)), 13, .02)
    if cur == 'half': c.curtain(.08, W - .08, .05, H * .56, .16, mat('lace', (238, 236, 228)), 15, .015)
    if cur == 'blind': c.slats(.09, W - .09, .1, H - .08, .16, mat('blind', (222, 220, 212)), .05)
    if plant:
        for k in range(3): x = W * (.25 + .25 * k); c.box(x - .07, x + .07, .1, .22, .14, .26, mat('pot', (166, 92, 62))); [c.box(x + random.uniform(-.12, .12) - .03, x + random.uniform(-.12, .12) + .03, .24 + random.random() * .12, .34 + random.random() * .16, .12, .2, mat('leaf', (58, 96, 44), .3), 0) for _ in range(9)]
    if shut: c.box(.03, W - .03, H - .15, H - .03, -.012, .05, mat('sbox', sc_)); z = H - .15 - (H - .18) * shut; c.slats(.05, W - .05, z, H - .14, .008, mat('shut', sc_, .05), .048); c.box(.05, W - .05, z - .035, z, .0, .02, mat('sbar', tuple(int(v * .85) for v in sc_)))
def shutters(i, W, H, col):
    c = Cell(i, W, H); room(c, W, H); m = mat('wood', col, .15)
    for a in ((0, .04, 0, H), (W - .04, W, 0, H), (0, W, H - .04, H), (0, W, 0, .04)): c.box(*a, -.01, .1, m)
    for s in (0, 1):
        x0 = .05 + s * (W / 2 - .05); x1 = x0 + W / 2 - .06
        for a in ((x0, x0 + .07, .05, H - .05), (x1 - .07, x1, .05, H - .05), (x0, x1, .05, .14), (x0, x1, H - .14, H - .05), (x0, x1, H * .5 - .04, H * .5 + .04)): c.box(*a, 0., .04, m)
        for z0, z1 in ((.14, H * .5 - .04), (H * .5 + .04, H - .14)): c.slats(x0 + .07, x1 - .07, z0, z1, .008, m, .045, .025)
def arch(i):
    W, H = 1., 3.; c = Cell(i, W, H); wl = mat('wall', (240, 228, 194)); d = mat('frame', DBR); n = 24; R = .42; cz = H - .55
    # fal: ív fölötti rész
    for k in range(n):
        a0, a1 = math.pi * k / n, math.pi * (k + 1) / n; p0, p1 = (W / 2 + R * math.cos(a0), cz + R * math.sin(a0)), (W / 2 + R * math.cos(a1), cz + R * math.sin(a1)); c.quad([(p0[0], 0, p0[1]), (p0[0], 0, H), (p1[0], 0, H), (p1[0], 0, p1[1])], wl); c.quad([(p0[0], 0, p0[1]), (p1[0], 0, p1[1]), (p1[0], .2, p1[1]), (p0[0], .2, p0[1])], wl)
    c.box(0, W / 2 - R, 0, H, 0, .2, wl, 0); c.box(W / 2 + R, W, 0, H, 0, .2, wl, 0); c.box(0, W, 0, .12, -.02, .2, wl)
    c.box(0, W, 0, H, .6, .61, mat('dark', (30, 30, 34)), 0); c.quad([(0, .16, 0), (W, .16, 0), (W, .16, H), (0, .16, H)], GL)
    for x in (W / 2 - .24, W / 2, W / 2 + .24): c.box(x - .014, x + .014, .1, H, .12, .16, d, 0)
    for k in range(1, 9): c.box(0, W, k * .33 - .012, k * .33 + .012, .12, .16, d, 0)
def clock(i):
    c = Cell(i, 1, 1); c.box(0, 1, 0, 1, .02, .05, mat('wall', (240, 228, 194)), 0); n = 48
    def disk(r, y, m, a0=0): c.quad([(.5 + r * math.cos(k / n * 2 * math.pi), y, .5 + r * math.sin(k / n * 2 * math.pi)) for k in range(n)], m)
    disk(.49, .01, mat('ring', (60, 52, 44))); disk(.455, .005, mat('face', (246, 244, 236))); bk = mat('black', (18, 18, 20))
    for h in range(12):
        a = math.pi / 2 - h * math.pi / 6; r0, r1, w = (.33 if h % 3 == 0 else .37), .43, (.022 if h % 3 == 0 else .013); ca, sa = math.cos(a), math.sin(a); c.quad([(.5 + r0 * ca - w * sa, 0, .5 + r0 * sa + w * ca), (.5 + r1 * ca - w * sa, 0, .5 + r1 * sa + w * ca), (.5 + r1 * ca + w * sa, 0, .5 + r1 * sa - w * ca), (.5 + r0 * ca + w * sa, 0, .5 + r0 * sa - w * ca)], bk)
    for a, l, w in ((math.radians(90 - 10 * 30 - 5), .24, .02), (math.radians(90 - 60), .36, .013)): ca, sa = math.cos(a), math.sin(a); c.quad([(.5 - .05 * ca - w * sa, -.01, .5 - .05 * sa + w * ca), (.5 + l * ca - w * .4 * sa, -.01, .5 + l * sa + w * .4 * ca), (.5 + l * ca + w * .4 * sa, -.01, .5 + l * sa - w * .4 * ca), (.5 - .05 * ca + w * sa, -.01, .5 - .05 * sa - w * ca)], bk)
def door(i, col, style):
    W, H = 1.05, 2.15; c = Cell(i, W, H); m = mat('wood' if col != WHITE else 'frame', col, .14 if col != WHITE else .03); c.box(0, W, 0, H, .05, .08, m, 0)
    for a in ((0, .07, 0, H), (W - .07, W, 0, H), (0, W, H - .07, H)): c.box(*a, -.02, .1, m)
    x0, x1 = .09, W - .09
    if style == 0:
        for z0, z1 in ((.12, .62), (.72, 1.22), (1.32, 1.98)):
            for a, b in ((x0 + .06, W / 2 - .04), (W / 2 + .04, x1 - .06)): c.box(a, b, z0, z1, .03, .05, m, .02); c.box(a + .05, b - .05, z0 + .05, z1 - .05, .012, .04, m, .025)
    elif style == 1:
        c.box(W * .3, W * .7, .95, 1.95, .035, .06, mat('frame', DARK)); c.quad([(W * .33, .03, .99), (W * .67, .03, .99), (W * .67, .03, 1.91), (W * .33, .03, 1.91)], GL); c.box(W * .33, W * .67, .99, 1.91, .04, .045, mat('frost', (150, 160, 160)), 0); c.box(x0 + .08, x1 - .08, .15, .8, .03, .05, m, .02)
    elif style == 2:
        for k in range(7): a = x0 + (x1 - x0) * k / 7; c.box(a + .004, a + (x1 - x0) / 7 - .004, .05, H - .1, .03, .055, m, .008)
        c.box(W * .36, W * .64, 1.45, 1.85, .02, .06, mat('frame', DARK)); c.quad([(W * .39, .015, 1.49), (W * .61, .015, 1.49), (W * .61, .015, 1.81), (W * .39, .015, 1.81)], GL)
    elif style == 3:
        for k in range(4): z = .35 + k * .42; c.box(x0 + .22, x1 - .08, z, z + .16, .03, .05, mat('frame', DARK)); c.quad([(x0 + .24, .026, z + .02), (x1 - .1, .026, z + .02), (x1 - .1, .026, z + .14), (x0 + .24, .026, z + .14)], GL)
    elif style == 4:
        c.box(x0, W / 2 - .01, .04, H - .1, .02, .06, m); c.box(W / 2 + .01, x1, .04, H - .1, .02, .06, m)
        for a, b in ((x0 + .06, W / 2 - .06), (W / 2 + .06, x1 - .06)): c.box(a, b, 1.05, 1.95, .015, .05, mat('frame', DARK), 0); c.quad([(a + .015, .01, 1.07), (b - .015, .01, 1.07), (b - .015, .01, 1.93), (a + .015, .01, 1.93)], GL); c.box(a, b, .2, .9, .005, .05, m, .02)
    st = mat('steel', (178, 178, 180)); c.box(x1 - .1, x1 - .07, .9, 1.14, .0, .05, st); c.box(x1 - .2, x1 - .07, 1.04, 1.065, -.03, .0, st); c.box(0, W, 0, .025, -.03, .1, mat('step', (150, 146, 138)))
def garage(i, col, style):
    W, H = 2.6, 2.2; c = Cell(i, W, H); m = mat('wood' if style == 1 else 'paint', col, .16 if style == 1 else .04); c.box(0, W, 0, H, .1, .12, mat('dark', (30, 28, 26)), 0)
    for a in ((0, .07, 0, H), (W - .07, W, 0, H), (0, W, H - .07, H)): c.box(*a, -.01, .12, mat('conc', (196, 190, 180)))
    if style == 0:
        for k in range(5): z = .02 + k * .422; c.box(.08, W - .08, z, z + .414, .05, .1, m, .012); [c.box(.08 + (W - .16) * (j + .08) / 5, .08 + (W - .16) * (j + .92) / 5, z + .07, z + .345, .035, .06, m, .02) for j in range(5)]
    elif style == 1:
        for k in range(18): a = .08 + (W - .16) * k / 18; c.box(a + .003, a + (W - .16) / 18 - .003, .03, H - .08, .05, .1, m, .008)
        c.box(W / 2 - .012, W / 2 + .012, .03, H - .08, .03, .06, mat('dark', (30, 28, 26))); [c.box(.12, W - .12, z, z + .1, .035, .06, m) for z in (.35, 1.65)]
    elif style == 2:
        for k in range(24): z = .02 + k * .088; c.box(.08, W - .08, z, z + .082, .05, .1, m, .012)
    else:
        for k in range(26): a = .08 + (W - .16) * k / 26; c.box(a, a + (W - .16) / 52, .03, H - .08, .05, .08, m, .006)
        c.box(.08, W - .08, .03, H - .08, .078, .1, m, 0); c.box(W / 2 - .01, W / 2 + .01, .03, H - .08, .02, .06, mat('dark', (30, 28, 26)))
    c.box(W * .5 + .04, W * .5 + .2, 1.0, 1.05, .0, .05, mat('steel', (178, 178, 180)))
def entr(i, col):
    W, H = 1.8, 2.3; c = Cell(i, W, H); room(c, W, H, (170, 164, 150)); f = mat('frame', col, .04)
    for a, b in ((0, W / 2), (W / 2, W)): sash(c, a + .02, b - .02, .02, H - .4, f, 0, (.45,), .08, .04)
    sash(c, .02, W - .02, H - .4, H - .02, f, 1, (), .06, .04)
def shop(i, name, sign, fg, frame, awn=None):
    W, H = 4., 3.1; c = Cell(i, W, H); room(c, W, H, (206, 200, 186)); f = mat('frame', frame, .04); hz = 2.45
    c.box(0, W, hz, H, -.02, .1, mat('sign', sign)); c.box(.06, W - .06, hz + .07, H - .07, -.035, .0, mat('sign2', tuple(min(255, int(v * 1.08)) for v in sign))); c.text(name, W / 2, (hz + H) / 2, .42 if len(name) < 11 else .33, mat('letter', fg), -.05)
    c.box(0, W, 0, .32, -.0, .1, mat('stone', (150, 144, 134), .1)); d = random.choice((0, 1)) ; dx = .1 if d else W - 1.1; sash(c, dx, dx + 1., .02, hz - .02, f, 0, (.36,), .07, .04); a, b = (1.15, W - .08) if d else (.08, W - 1.15); sash(c, a, (a + b) / 2, .34, hz - .02, f, 0, (), .05, .04); sash(c, (a + b) / 2, b, .34, hz - .02, f, 0, (), .05, .04)
    cols = [(196, 60, 48), (230, 180, 60), (70, 120, 170), (90, 150, 80), (230, 226, 216), (150, 90, 60), (200, 120, 150)]
    for sh in range(4):
        z = .45 + sh * .48; c.box(a + .1, b - .1, z, z + .03, .35, .7, mat('shelf', (190, 170, 140)), 0); x = a + .14
        while x < b - .2: w = random.uniform(.06, .2); h = random.uniform(.12, .36); c.box(x, x + w, z + .03, z + .03 + h, .4, .6, mat('p', random.choice(cols)), .01); x += w + random.uniform(.01, .06)
    for k in range(3): x = W * (k + .5) / 3; c.box(x - .35, x + .35, hz - .1, hz - .07, .3, .5, emit('lamp', (1, .95, .85), 1.6), 0)
    if awn:
        n = 16; z0, z1 = hz - .28, hz + .06
        for k in range(n): x0, x1 = W * k / n, W * (k + 1) / n; c.quad([(x0, -.3, z0), (x1, -.3, z0), (x1, -.03, z1), (x0, -.03, z1)], mat('aw', awn if k % 2 else (240, 238, 230)))
def igate(i, col, win):
    W, H = 3.8, 4.; c = Cell(i, W, H); m = mat('paint', col, .05); c.box(0, W, 0, H, .12, .14, mat('dark', (28, 28, 30)), 0)
    for a in ((0, .12, 0, H), (W - .12, W, 0, H), (0, W, H - .14, H)): c.box(*a, -.02, .12, mat('steelg', (120, 124, 128)))
    for k in range(9): z = .02 + k * .426; c.box(.13, W - .13, z, z + .418, .05, .1, m, .012); (win and k == 3) and [(c.box(.35 + j * .82, .35 + j * .82 + .62, z + .08, z + .34, .035, .06, mat('frame', DARK), .02), c.quad([(.38 + j * .82, .03, z + .11), (.35 + j * .82 + .59, .03, z + .11), (.35 + j * .82 + .59, .03, z + .31), (.38 + j * .82, .03, z + .31)], GL)) for j in range(4)]
    [c.box(x, x + .1, .0, .9, -.05, .0, mat('bol', (226, 180, 40))) for x in (.0, W - .1)]
def strip(i, frame):
    W, H = 3.6, 1.2; c = Cell(i, W, H); room(c, W, H, (160, 160, 158)); f = mat('frame', frame, .04)
    for k in range(4): sash(c, k * W / 4 + .01, (k + 1) * W / 4 - .01, .01, H - .01, f, 0, (.62,) if frame == WHITE else (), .05, .04)
if KIND == 'window':
    window(0, cur='sheer'); window(1, W=1.25, sashes=1, cur='sides', plant=True); window(2, frame=BROWN, bh=(.68,), cur='half'); window(3, bv=1, bh=(.34, .67), cur='half', fr=.04)
    window(4, cur='sheer', shut=.38); window(5, frame=BROWN, cur='sides'); window(6, bh=(.7,), cur='half', plant=True, fr=.04); window(7, bv=1, bh=(.5,), cur='blind', shut=.2, sc_=(232, 230, 224))
    window(8, shut=1., sc_=(228, 226, 218)); window(9, shut=1., sc_=(150, 108, 72), frame=BROWN); window(10, shut=.86, sc_=(206, 176, 120)); shutters(11, 1.3, 1.4, (70, 92, 66))
    window(12, W=1.9, H=1.4, sashes=3, cur='sheer', reveal=(196, 190, 180)); window(13, W=1.9, H=1.4, sashes=2, cur='sides', reveal=(196, 190, 180), shut=.15, sc_=(224, 220, 210)); arch(14); clock(15)
elif KIND == 'door':
    for k, (cl, st) in enumerate([(DBR, 0), (WHITE, 1), ((122, 74, 40), 2), ((52, 54, 58), 3), (BROWN, 4), ((46, 78, 58), 0), (WHITE, 3), ((140, 88, 50), 1)]): door(k, cl, st)
    for k, (cl, st) in enumerate([((232, 232, 228), 0), ((112, 72, 46), 1), ((150, 104, 66), 2), ((160, 164, 168), 3)]): garage(8 + k, cl, st)
    for k, cl in enumerate([WHITE, BROWN, (70, 74, 80), (46, 78, 58)]): entr(12 + k, cl)
else:
    for k, a in enumerate([('ÉLELMISZER', (40, 96, 60), (250, 248, 240), WHITE), ('PÉKSÉG', (168, 104, 48), (255, 246, 226), BROWN, (176, 60, 44)), ('GYÓGYSZERTÁR', (236, 238, 236), (30, 130, 70), WHITE), ('VIRÁG', (238, 226, 200), (170, 50, 90), WHITE, (60, 130, 74)), ('FODRÁSZAT', (56, 56, 62), (236, 226, 210), DARK), ('KÁVÉZÓ', (84, 54, 40), (246, 232, 206), DBR, (90, 62, 46)), ('VEGYESBOLT', (36, 78, 140), (252, 250, 240), WHITE), ('VASBOLT', (206, 160, 40), (40, 36, 34), (90, 92, 96))]): shop(k, *a)
    igate(8, (222, 222, 220), 1); igate(9, (52, 92, 146), 1); igate(10, (170, 172, 176), 0); igate(11, (160, 60, 46), 1); strip(12, WHITE); strip(13, (70, 74, 80)); strip(14, WHITE); strip(15, (60, 90, 70))
cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = N; co = bpy.data.objects.new('c', cam); sc.collection.objects.link(co); co.location = (N / 2, -5, N / 2); co.rotation_euler = (math.pi / 2, 0, 0); sc.camera = co
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1)
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 56; sc.cycles.use_denoising = False; sc.render.resolution_x = sc.render.resolution_y = RES; sc.view_settings.view_transform = 'Standard'; sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_depth = '16'; sc.cycles.max_bounces = 4; sc.render.threads_mode = 'FIXED'; sc.render.threads = 5
# lágy felső fény az élek kiemeléséhez
s = bpy.data.lights.new('s', 'SUN'); s.energy = .9; s.angle = .6; so = bpy.data.objects.new('s', s); so.rotation_euler = (math.radians(38), math.radians(-14), 0); sc.collection.objects.link(so); w.node_tree.nodes['Background'].inputs[1].default_value = .85
sc.render.filepath = f'{TMP}/{KIND}_c.png'; bpy.ops.render.render(write_still=True)
# normál és maszk
nm = bpy.data.materials.new('N'); nm.use_nodes = True; nt = nm.node_tree; nt.nodes.clear(); o = nt.nodes.new('ShaderNodeOutputMaterial'); e = nt.nodes.new('ShaderNodeEmission'); g = nt.nodes.new('ShaderNodeNewGeometry'); a = nt.nodes.new('ShaderNodeVectorMath'); a.operation = 'MULTIPLY_ADD'; a.inputs[1].default_value = (.5, .5, .5); a.inputs[2].default_value = (.5, .5, .5); nt.links.new(g.outputs['Normal'], a.inputs[0]); nt.links.new(a.outputs[0], e.inputs[0]); nt.links.new(e.outputs[0], o.inputs[0])
gm = {}
for ob in sc.objects:
    if ob.type in ('MESH', 'FONT') and ob.data.materials: gm[ob.name] = ob.data.materials[0]; ob.data.materials[0] = nm
sc.view_settings.view_transform = 'Raw'; sc.cycles.samples = 12; sc.render.filepath = f'{TMP}/{KIND}_n.png'; bpy.ops.render.render(write_still=True)
wh, bl = emit('W', (1., 1., 1.)), emit('B', (0., 0., 0.))
for ob in sc.objects:
    if ob.name in gm: ob.data.materials[0] = wh if gm[ob.name].name.startswith('glass') else bl
sc.render.filepath = f'{TMP}/{KIND}_m.png'; bpy.ops.render.render(write_still=True)
def ld(k, s): return np.asarray(Image.open(f'{TMP}/{KIND}_{k}.png').convert('RGB').resize((s, s), Image.LANCZOS)).astype(float) / 255
c, m, n = ld('c', RES), ld('m', RES)[..., 0], ld('n', 512) * 2 - 1; Image.fromarray((np.dstack([np.clip(c, 0, 1), np.clip(m, 0, 1)]) * 255).astype(np.uint8), 'RGBA').save(f'public/tex/a_{KIND}.webp', quality=88, method=6, exact=True)
m5 = ld('m', 512)[..., 0]; nx, ny = n[..., 0], n[..., 2]; o = np.dstack([nx * .5 + .5, ny * .5 + .5, .6 - .5 * m5]); Image.fromarray((np.clip(o, 0, 1) * 255).astype(np.uint8)).save(f'public/tex/a_{KIND}_n.jpg', quality=88, subsampling=0); print('kész', KIND)
