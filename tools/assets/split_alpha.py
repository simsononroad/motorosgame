"""RGBA webp -> RGB webp + külön szürke maszk (_a.webp): a böngésző vászna az átlátszó képpontok színét eldobná."""
import sys, glob
from PIL import Image
for f in (sys.argv[1:] or glob.glob('public/tex/a_*.webp') + glob.glob('public/tex/l_*.webp')):
    if f.endswith('_a.webp'): continue
    im = Image.open(f)
    if im.mode != 'RGBA': continue
    r, g, b, a = im.split(); a.convert('RGB').save(f[:-5] + '_a.webp', quality=90, method=6); Image.merge('RGB', (r, g, b)).save(f, quality=84, method=6); print(f)
