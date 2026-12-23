#!/bin/bash
# Hézagkeresés az összes úton, tíz szálon (~20 mp)
node tools/test/bundle.mjs tools/test/tilegap.ts "$PWD/.cache/tilegap.mjs" || exit 1
for p in 0 1 2 3 4 5 6 7 8 9; do timeout 100 node --max-old-space-size=3000 .cache/tilegap.mjs $p 10 > .cache/tmp/tg$p.json 2>&1 & done; wait
python3 - <<'PY'
import json; from collections import Counter; L=[]; pts=0
for p in range(10):
    s=open(f'.cache/tmp/tg{p}.json').read().strip()
    try: d=json.loads(s.split('\n')[-1]); L+=d['out']; pts+=d['pts']
    except Exception: print(p,'HIBA',s[-300:])
L.sort(key=lambda o:-o['n']); print('pont',pts,'lyukas hely',len(L),'pontszám',sum(o['n'] for o in L),'osztály',dict(Counter(o['c'] for o in L)),'határon',sum(o['e']<1 for o in L)); [print(o) for o in L[:10]]; json.dump(L,open('.cache/tilegap.json','w'))
PY
