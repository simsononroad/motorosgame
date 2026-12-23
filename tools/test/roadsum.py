"""roadcheck részeredmények összesítése"""
import json, sys
T = {}; tot = 0
for i in range(6):
    t = open(f'.cache/tmp/rc{i}.txt').read().strip().split('\n')[-1]; d = json.loads(t); tot += d['tot']
    for k in ('hiany', 'ugras', 'szint'): T.setdefault(k, []).extend(d[k]['top']); T[k + 'n'] = T.get(k + 'n', 0) + d[k]['n']; T[k + 'h'] = T.get(k + 'h', 0) + d[k]['hely']
print('pont', tot)
for k in ('hiany', 'ugras', 'szint'): print(k, T[k + 'n'], 'hely', T[k + 'h'], sorted(T[k], key=lambda t: -t[2])[:26])
