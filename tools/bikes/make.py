"""python make.py <id|all> [--fast]  -> public/bikes/<id>.bin és <id>.l1.bin"""
import sys, os, time, importlib
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import save, tris
ids = [a for a in sys.argv[1:] if not a.startswith('-')]; out = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../public/bikes')
for i in ids:
    m = importlib.import_module(i)
    for lod in ((0,) if '--fast' in sys.argv else (0, 1)): t = time.time(); b = m.build(lod); n = tris(b); t1 = time.time(); s = save(b, f'{out}/{i}{".l1" if lod else ""}.bin'); print(i, 'lod', lod, n, 'háromszög', s // 1024, 'KB', f'{t1 - t:.1f}+{time.time() - t1:.1f} s', flush=True)
