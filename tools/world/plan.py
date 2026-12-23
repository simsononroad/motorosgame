"""Felülnézeti ellenőrző rajz: plan.py ki.png 'x,z,méret' ['x,z,méret' ...]"""
import sys, os, math, pickle; sys.path.insert(0, 'tools/world')
import numpy as np, shapely
from shapely import STRtree
from shapely.geometry import box
from PIL import Image, ImageDraw, ImageFont
from net import *
R = Net(); A = pickle.load(open(os.path.join(CACHE, 'surfA.pkl'), 'rb')); V = A['vis']; T = STRtree(V); F = np.array([f[0] for f in A['fil']]); FT_ = STRtree(F); LO = np.array([l[0] for l in A['lots']]); LT = STRtree(LO)
B = [b[0] for b in pickle.load(open(os.path.join(CACHE, 'buildings.pkl'), 'rb'))]; BT = STRtree(B); W = 640; ims = []
COL = {0: (70, 70, 84), 1: (60, 66, 90), 2: (92, 92, 104), 3: (100, 100, 110), 4: (116, 116, 122), 5: (128, 128, 130), 6: (140, 140, 140), 7: (150, 150, 146), 8: (164, 160, 150), 9: (176, 150, 116), 10: (196, 170, 130), 11: (206, 190, 170), 12: (190, 150, 150), 13: (84, 100, 120), 14: (110, 120, 130)}
for a in sys.argv[2:]:
    x, z, s = map(float, a.split(',')); im = Image.new('RGB', (W, W), (122, 156, 92)); d = ImageDraw.Draw(im, 'RGBA'); bx = box(x - s / 2, z - s / 2, x + s / 2, z + s / 2); k = W / s
    P = lambda c: [((u - x + s / 2) * k, (v - z + s / 2) * k) for u, v in c]
    def dr(g, col, ol=None):
        for q in polys(g):
            d.polygon(P(q.exterior.coords), fill=col, outline=ol)
            for h in q.interiors: d.polygon(P(h.coords), fill=(122, 156, 92))
    for i in LT.query(bx): dr(LO[i], (120, 130, 160) if A['lots'][i][1] == 0 else (200, 140, 120), (40, 40, 160))
    for i in T.query(bx): dr(V[i], COL[int(R.A['c'][R.SA[A['pk'][i]]])], (30, 30, 30, 90) if s < 200 else None)
    for i in FT_.query(bx): dr(F[i], (210, 120, 40), (120, 40, 0) if s < 200 else None)
    for g in A.get('isl', ()):
        if g.intersects(bx): dr(g, (90, 200, 90), (255, 255, 255))
    for i in BT.query(bx): dr(B[i], (190, 70, 60))
    d.text((6, 6), a, fill=(255, 255, 255)); ims.append(im)
n = len(ims); c = min(3, n); o = Image.new('RGB', (c * W, -(-n // c) * W))
for i, im in enumerate(ims): o.paste(im, (i % c * W, i // c * W))
o.save(sys.argv[1])
