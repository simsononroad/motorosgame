import sys; sys.path.insert(0, 'tools/world')
from readbin import *; from PIL import Image, ImageDraw
N = roads(); K = 6; import math
def view(name, cx, cz, R):
    im = Image.new('RGB', (2 * R * K, 2 * R * K), (190, 215, 170)); d = ImageDraw.Draw(im); T = lambda x, z: ((x - cx + R) * K, (z - cz + R) * K)
    for c in range(len(N['cs']) - 1):
        a, b = N['cs'][c], N['cs'][c + 1]; x, z = N['x'][a:b], N['z'][a:b]
        if x.max() < cx - R or x.min() > cx + R or z.max() < cz - R or z.min() > cz + R: continue
        at = N['attr'][N['sa'][a]]; col = (90, 90, 95) if at['c'] <= 9 or at['c'] in (13, 14) else (220, 160, 120) if at['c'] != 17 else (90, 140, 220)
        for i in range(a, b - 1):
            dx, dz = N['x'][i + 1] - N['x'][i], N['z'][i + 1] - N['z'][i]; l = math.hypot(dx, dz) or 1; rx, rz = -dz / l, dx / l
            d.polygon([T(N['x'][i] - rx * N['wl'][i], N['z'][i] - rz * N['wl'][i]), T(N['x'][i + 1] - rx * N['wl'][i + 1], N['z'][i + 1] - rz * N['wl'][i + 1]), T(N['x'][i + 1] + rx * N['wr'][i + 1], N['z'][i + 1] + rz * N['wr'][i + 1]), T(N['x'][i] + rx * N['wr'][i], N['z'][i] + rz * N['wr'][i])], fill=col)
    for p, k, i in buildings(cx, cz, R): d.polygon([T(*q) for q in p], fill=(200, 130, 100), outline=(60, 30, 20))
    for g in range(-R, R, 20):
        X = math.ceil((cx - R) / 20) * 20 + g + R; Z = math.ceil((cz - R) / 20) * 20 + g + R
        d.line([T(X, cz - R), T(X, cz + R)], fill=(255, 255, 255), width=1); d.line([T(cx - R, Z), T(cx + R, Z)], fill=(255, 255, 255), width=1); d.text(T(X, cz - R + 1), str(X), fill=(0, 0, 0)); d.text(T(cx - R + 1, Z), str(Z), fill=(0, 0, 0))
    d.text((K * R, 4), name, fill=(200, 0, 0)); return im
V = [('Kossuth', -76, 80, 60), ('Kalvin', 70, 270, 85), ('Koztarsasag', -440, -75, 60), ('Raday', 15, -195, 50), ('Pumpa', -680, -435, 60), ('Petofi+jatszo', -375, -1080, 90)]
ims = [view(*v).resize((640, 640)) for v in V]; o = Image.new('RGB', (1920, 1280)); [o.paste(m, (i % 3 * 640, i // 3 * 640)) for i, m in enumerate(ims)]; o.save(sys.argv[1])
