"""Webes (w-*.png) és natív (n-*.png) műszerfalak összevetése:  $PY tools/desktop/elteres.py <mappa>/<állapot>   -> átlagos eltérés és összehasonlító kép (web | natív | eltérés x3)"""
import glob, os, sys
import numpy as np
from PIL import Image, ImageDraw
O = sys.argv[1]; R = []
for f in sorted(glob.glob(f'{O}/w-*.png')):
    i = os.path.basename(f)[2:-4]; g = f'{O}/n-{i}.png'
    if not os.path.exists(g): print(i, 'nincs natív kép'); continue
    a, b = Image.open(f).convert('RGB'), Image.open(g).convert('RGB')
    if a.size != b.size: print(i, 'más méret', a.size, b.size); continue
    x, y = np.asarray(a, float), np.asarray(b, float); d = np.abs(x - y); R.append((d.mean(), (d.max(2) > 60).mean() * 100, i, a, b, Image.fromarray(np.clip(d * 3, 0, 255).astype('uint8'))))
R.sort(key=lambda r: -r[1])
for m, p, i, *_ in R[:4]: print(f'  {i:14} átlag {m:5.2f}/255   erősen eltérő képpont {p:5.2f}%')
print(f'{os.path.basename(O.rstrip("/"))}: összesen {len(R)} műszerfal, átlag {sum(r[0] for r in R) / len(R):.2f}, legrosszabb {R[0][2]} {R[0][1]:.2f}%')
for n in range(0, len(R), 6):
    rows = [[q.resize((620, round(q.height * 620 / q.width))) for q in r[3:6]] for r in R[n:n + 6]]; S = Image.new('RGB', (1880, sum(r[0].height + 26 for r in rows)), '#222'); y = 0
    for r, q in zip(rows, R[n:n + 6]):
        ImageDraw.Draw(S).text((8, y + 6), f'{q[2]}   web | nativ | elteres x3   {q[1]:.2f}%', fill='white'); y += 26
        for k, im in enumerate(r): S.paste(im, (k * 630, y))
        y += r[0].height
    S.save(f'{O}/osszevetes{n // 6 + 1}.png')
