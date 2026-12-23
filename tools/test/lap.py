"""képek egy lapra: lap.py ki.jpg oszlop szélesség kép..."""
import sys; from PIL import Image, ImageDraw
o, c, w = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]); I = []
for f in sys.argv[4:]: m = Image.open(f).convert('RGB'); m = m.resize((w, m.height * w // m.width)); ImageDraw.Draw(m).text((8, 6), f.split('/')[-1], fill=(255, 255, 0)); I.append(m)
h = max(m.height for m in I); L = Image.new('RGB', (c * w, -(-len(I) // c) * h)); [L.paste(m, (i % c * w, i // c * h)) for i, m in enumerate(I)]; L.save(o, quality=88)
