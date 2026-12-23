"""Levélcsokor-, fűcsomó- és virágtextúrák: egyenként modellezett levelek, Cycles -> public/tex/l_*.webp (alfa = kivágás)."""
import bpy, sys, math, random, os
import numpy as np
from PIL import Image, ImageFilter
KIND, TMP = sys.argv[1], sys.argv[2]; random.seed(sum(map(ord, KIND)) * 7)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; V, F, C = [], [], []
def lin(c): return tuple((v / 255 / 12.92 if v <= 10 else ((v / 255 + .055) / 1.055) ** 2.4) for v in c)
def frame(d, up):
    l = math.sqrt(sum(a * a for a in d)) or 1; d = [a / l for a in d]; s = [d[1] * up[2] - d[2] * up[1], d[2] * up[0] - d[0] * up[2], d[0] * up[1] - d[1] * up[0]]; l = math.sqrt(sum(a * a for a in s)) or 1; s = [a / l for a in s]; n = [s[1] * d[2] - s[2] * d[1], s[2] * d[0] - s[0] * d[2], s[0] * d[1] - s[1] * d[0]]; return d, s, n
def leaf(p, d, up, L, W, col, shape='ovate', curl=.15, fold=.25):
    """p: tő, d: irány, up: levéllap normálja körülbelül"""
    d, s, n = frame(d, up); k = 6; b = len(V); prof = {'ovate': [0, .62, 1, .92, .62, .28, 0], 'round': [0, .8, 1, 1, .85, .5, 0], 'lance': [0, .7, 1, .9, .65, .35, 0], 'needle': [1, 1, 1, 1, 1, .8, .2]}[shape]
    for i in range(k + 1):
        t = i / k; w = W * .5 * prof[i]; c = curl * L * (t * t); 
        for q, h in ((-1, fold), (0, 0), (1, fold)): V.append(tuple(p[a] + d[a] * L * t + s[a] * w * q + n[a] * (w * h - c) for a in range(3)))
    v = random.uniform(.78, 1.2); cc = tuple(min(1, x * v) for x in col)
    for i in range(k):
        for q in (0, 1): a = b + i * 3 + q; F.append((a, a + 1, a + 4, a + 3)); C.append(cc if q else tuple(x * 1.08 for x in cc))
def stick(p, q, r0, r1, col, n=5):
    d = [q[i] - p[i] for i in range(3)]; d, s, m = frame(d, (.31, .22, .9)); b = len(V)
    for c, r in ((p, r0), (q, r1)):
        for i in range(n): a = 2 * math.pi * i / n; V.append(tuple(c[j] + (s[j] * math.cos(a) + m[j] * math.sin(a)) * r for j in range(3)))
    for i in range(n): F.append((b + i, b + (i + 1) % n, b + n + (i + 1) % n, b + n + i)); C.append(col)
R = random.uniform; bark = lin((92, 78, 62))
def rnd(c, d=14): return lin(tuple(max(0, min(255, v + R(-d, d))) for v in c))
def cluster(cols, n, L, W, shape, r=.44, twigs=7, spread=1., wood=bark):
    """gömbszerű csokor középről kifelé (y = kamera felé mélység)"""
    for t in range(twigs):
        a = 2 * math.pi * (t + R(-.3, .3)) / twigs; q = (.5 + math.cos(a) * r * .8, R(-.1, .1), .5 + math.sin(a) * r * .8); stick((.5, 0, .5), q, .006, .002, wood)
    for i in range(n):
        a = R(0, 2 * math.pi); q = math.sqrt(R(0, 1)) * r * R(.82, 1.08); y = R(-1, 1) * .16 * math.sqrt(max(0, 1 - (q / r) ** 2)); p = (.5 + q * math.cos(a), y, .5 + q * math.sin(a)); b = a + R(-1.1, 1.1); d = (math.cos(b), R(-.5, .3), math.sin(b) * .8 - .25); up = (R(-.6, .6), -1, R(-.1, .9)); c = random.choice(cols); leaf(p, d, up, L * R(.7, 1.15), W * R(.8, 1.1), rnd(c), shape, R(-.05, .3), R(.1, .5))
W1 = 1.
if KIND == 'broad': cluster([(74, 104, 40), (88, 118, 46), (62, 92, 36), (104, 130, 58)], 330, .085, .062, 'ovate')
elif KIND == 'birch': cluster([(96, 122, 52), (112, 136, 60), (84, 110, 46)], 250, .058, .044, 'ovate', .45, 11)
elif KIND == 'plum': cluster([(84, 36, 44), (102, 44, 50), (66, 30, 40), (118, 62, 58)], 330, .075, .046, 'ovate')
elif KIND == 'bush': cluster([(70, 98, 42), (86, 114, 50), (58, 84, 38)], 420, .062, .04, 'ovate', .46, 9)
elif KIND == 'chestnut':
    for i in range(46):
        a = R(0, 2 * math.pi); q = math.sqrt(R(0, 1)) * .4; p = (.5 + q * math.cos(a), R(-.12, .12), .5 + q * math.sin(a)); col = rnd(random.choice([(70, 102, 40), (86, 116, 46), (60, 90, 36)])); a0 = R(0, 6.28)
        for k in range(7): b = a0 + (k - 3) * .62; l = .115 * (1 - .12 * abs(k - 3)); leaf(p, (math.cos(b), -.12, math.sin(b)), (R(-.3, .3), -1, R(0, .5)), l, l * .36, col, 'lance', .2, .3)
elif KIND == 'conifer':
    # vízszintes ág: tő a bal szélen, csúcs jobbra
    stick((0, 0, .5), (.97, 0, .5), .012, .003, bark); G = [(48, 74, 46), (58, 86, 52), (40, 64, 42)]
    br = [((0, 0, .5), (.97, 0, .5), 260)]
    for k in range(13):
        x = .08 + .8 * k / 13; l = .44 * (1 - x) ** .7 + .06
        for s in (-1, 1): e = (x + l * .62, R(-.08, .08), .5 + s * l); stick((x, 0, .5), e, .005, .0015, bark); br.append(((x, 0, .5), e, int(260 * l) + 20))
    for p, q, n in br:
        for i in range(n): t = R(.04, 1.); c = [p[j] + (q[j] - p[j]) * t for j in range(3)]; d = [q[j] - p[j] for j in range(3)]; l = math.hypot(*d); d = [v / l for v in d]; a = R(-1.15, 1.15); leaf(c, (d[0] * .6 + -d[2] * a, R(-.7, .3), d[2] * .6 + d[0] * a), (R(-.4, .4), -1, .4), R(.036, .058), .0062, rnd(random.choice(G)), 'needle', 0, 0)
elif KIND == 'hedge':
    G = [(66, 92, 40), (80, 108, 46), (54, 78, 36), (92, 120, 54)]
    for i in range(1500):
        x, z = R(0, 1), R(0, 1); y = R(-.03, .1); b = R(0, 6.28); L = R(.045, .07); col = rnd(random.choice(G))
        up = (R(-.7, .7), -1, R(-.2, .8)); d = (math.cos(b), R(-.6, .2), math.sin(b))
        for ox in (-1, 0, 1):
            for oz in (-1, 0, 1):
                if -.1 < x + ox < 1.1 and -.1 < z + oz < 1.1: leaf((x + ox, y, z + oz), d, up, L, L * .56, col, 'ovate', .1, .3)
elif KIND in ('grass', 'meadow', 'wheat', 'flowers'):
    n = {'grass': 230, 'meadow': 170, 'wheat': 150, 'flowers': 130}[KIND]; G = {'grass': [(92, 120, 52), (108, 132, 60), (78, 106, 46), (138, 140, 80)], 'meadow': [(118, 128, 66), (142, 140, 82), (98, 114, 54), (166, 152, 100)], 'wheat': [(186, 160, 92), (202, 176, 106), (170, 144, 82)], 'flowers': [(70, 106, 46), (84, 122, 54)]}[KIND]
    for i in range(n):
        x = .5 + R(-1, 1) * .44; hh = {'grass': R(.35, .92), 'meadow': R(.4, .98), 'wheat': R(.72, .97), 'flowers': R(.25, .6)}[KIND] * (1 - .35 * abs(x - .5) * 2); lean = R(-.28, .28) * (1.2 if KIND != 'wheat' else .4); y = R(-.12, .12); col = rnd(random.choice(G)); pts = [(x + lean * t * t, y, hh * t) for t in (0, .33, .66, 1)]; w = {'grass': .012, 'meadow': .008, 'wheat': .007, 'flowers': .016}[KIND]; b = len(V)
        for (px, py, pz), k in zip(pts, (1, .9, .65, .12)): V.extend([(px - w * k, py, pz), (px + w * k, py, pz)])
        for q in range(3): F.append((b + q * 2, b + q * 2 + 1, b + q * 2 + 3, b + q * 2 + 2)); C.append(tuple(v * (.55 + .2 * q) for v in col))
        tip = pts[-1]
        if KIND == 'wheat' and i % 2 == 0:
            for k in range(14): s = -1 if k % 2 else 1; leaf((tip[0] + lean * .1 * k / 14, tip[1], tip[2] - .1 + k * .011), (s * .5, -.2, .8), (0, -1, 0), .03, .011, rnd((206, 176, 100)), 'ovate', 0, .2)
        if KIND == 'meadow' and i % 3 == 0:
            kind = i % 4
            for k in range(12 if kind else 8): a = k * .55; (leaf((tip[0], tip[1] - .01, tip[2]), (math.cos(a), -.2, math.sin(a)), (0, -1, 0), .022, .012, lin((236, 232, 216)) if kind == 1 else lin((226, 196, 60)) if kind == 2 else lin((150, 120, 168)), 'round') if kind else leaf((tip[0], tip[1], tip[2] - .1 + k * .014), (R(-1, 1), -.2, .9), (0, -1, 0), .03, .005, rnd((176, 156, 108)), 'lance'))
        if KIND == 'flowers' and i % 2 == 0:
            c = random.choice([(206, 38, 34), (232, 186, 40), (214, 60, 50), (236, 226, 214), (196, 70, 120)])
            for ring in (0, 1):
                for k in range(8): a = k * .785 + ring * .4; leaf((tip[0], tip[1] - .02 - .01 * ring, tip[2]), (math.cos(a), -.35, math.sin(a)), (0, -1, 0), .042 - .014 * ring, .026, rnd(c, 10), 'round', .1, .2)
elif KIND == 'corn':
    for i in range(5):
        x = .1 + .2 * i + R(-.03, .03); h = R(.82, .96); stick((x, 0, 0), (x + R(-.02, .02), 0, h), .011, .005, lin((110, 124, 60)))
        for k in range(9): z = .08 + k * .095; s = 1 if (k + i) % 2 else -1; leaf((x, R(-.04, .04), z), (s * .7, R(-.5, .3), .75), (-s * .7, -.5, .6), R(.24, .34), .034, rnd((86, 118, 48)), 'lance', .75, .4)
        for k in range(9): leaf((x, 0, h - .02), (R(-.5, .5), 0, 1), (0, -1, 0), .09, .006, lin((184, 160, 96)), 'lance')
me = bpy.data.meshes.new('m'); me.from_pydata(V, [], F); ca = me.attributes.new('c', 'FLOAT_COLOR', 'FACE') if False else None
co = me.color_attributes.new(name='c', type='FLOAT_COLOR', domain='CORNER'); buf = np.empty(len(me.loops) * 4, np.float32); li = 0
for p, c in zip(me.polygons, C): n = p.loop_total; buf[li * 4:(li + n) * 4] = (list(c) + [1]) * n; li += n
co.data.foreach_set('color', buf); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); ob = bpy.data.objects.new('m', me); sc.collection.objects.link(ob)
m = bpy.data.materials.new('l'); m.use_nodes = True; nt = m.node_tree; nt.nodes.clear(); o = nt.nodes.new('ShaderNodeOutputMaterial'); a = nt.nodes.new('ShaderNodeVertexColor'); a.layer_name = 'c'; d = nt.nodes.new('ShaderNodeBsdfDiffuse'); t = nt.nodes.new('ShaderNodeBsdfTranslucent'); x = nt.nodes.new('ShaderNodeMixShader'); x.inputs[0].default_value = .3; nt.links.new(a.outputs[0], d.inputs[0]); nt.links.new(a.outputs[0], t.inputs[0]); nt.links.new(d.outputs[0], x.inputs[1]); nt.links.new(t.outputs[0], x.inputs[2]); nt.links.new(x.outputs[0], o.inputs[0]); me.materials.append(m)
cam = bpy.data.cameras.new('c'); cam.type = 'ORTHO'; cam.ortho_scale = 1; c = bpy.data.objects.new('c', cam); sc.collection.objects.link(c); c.location = (.5, -3, .5); c.rotation_euler = (math.pi / 2, 0, 0); sc.camera = c
w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True; w.node_tree.nodes['Background'].inputs[0].default_value = (1, 1, 1, 1); w.node_tree.nodes['Background'].inputs[1].default_value = .8; s = bpy.data.lights.new('s', 'SUN'); s.energy = 1.3; s.angle = .5; so = bpy.data.objects.new('s', s); so.rotation_euler = (math.radians(42), math.radians(-18), 0); sc.collection.objects.link(so)
sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 40; sc.render.film_transparent = True; sc.render.resolution_x = sc.render.resolution_y = 512; sc.render.image_settings.file_format = 'PNG'; sc.render.image_settings.color_mode = 'RGBA'; sc.view_settings.view_transform = 'Standard'; sc.cycles.max_bounces = 4; sc.render.threads_mode = 'FIXED'; sc.render.threads = 3; sc.render.filepath = f'{TMP}/{KIND}.png'; bpy.ops.render.render(write_still=True)
im = np.asarray(Image.open(f'{TMP}/{KIND}.png').convert('RGBA')).astype(float) / 255; al = im[..., 3:]; rgb = im[..., :3] * 1.
def box(q, r):
    for ax in (0, 1): c = np.cumsum(np.concatenate([np.take(q, [0], ax).repeat(r + 1, ax), q, np.take(q, [-1], ax).repeat(r, ax)], ax), ax); n = q.shape[ax]; q = (np.take(c, range(2 * r + 1, 2 * r + 1 + n), ax) - np.take(c, range(0, n), ax)) / (2 * r + 1)
    return q
P = rgb * al; acc = P.copy(); aw = al.copy()
for r in (2, 5, 12, 40):
    f = lambda q: box(q, r); b, ba = f(P), f(al); acc += b * .02 / r; aw += ba * .02 / r
rgb = np.where(al > .98, rgb, acc / np.maximum(aw, 1e-6)); Image.fromarray((np.clip(np.dstack([rgb, al]), 0, 1) * 255).astype(np.uint8), 'RGBA').save(f'public/tex/l_{KIND}.webp', quality=90, method=6, exact=True); print('kész', KIND, 'fedés', round(float((al > .5).mean()), 2))
