// Akadálypróba megjelenítés nélkül: a gépi vezető sík betonon minden akadályon átmegy, több időzítéssel.
// node .cache/obsim.mjs <motor[,motor]> [akadály,...|*] [próbák] [méret] [v]
import * as THREE from 'three';
import { effective } from '../../src/bikes/tuning';
import { Collider } from '../../src/game/collide';
import { Driver } from '../../src/game/driver';
import { Obstacles } from '../../src/game/obstacles';
import { OBS } from '../../src/game/obslib';
import { BikeSim, ASSIST, ctl } from '../../src/game/physics';
import { Track } from '../../src/world/graph';
const [bk = 'varadero125', ob = '*', nt = '4', ks = '0', verb = ''] = process.argv.slice(2); const cam = new THREE.Vector3(1e6, 0, 0); // messze: ne készüljön látvány
const P = Array.from({ length: 121 }, (_, i) => ({ x: 0, z: i * 5, h: 0, wl: 4, wr: 4, cls: 4, sp: 90, c: 0, ow: 0 })); let bad = 0, all = 0; const out: string[] = [];
for (const id of bk.split(',')) for (const T of OBS) {
  if (ob !== '*' && !ob.split(',').includes(T.id)) continue; const why: Record<string, number> = {}; let ok = 0; let tm = 0, vmin = 1e9; const N = +nt, k = +ks || T.s[1], col = new Collider(null, 0), O = new Obstacles(col), E = effective(id); const r = O.add({ t: T.id, x: 0, y: 0, z: 300, r: 0, s: k })!; if (!r.ready) { out.push(T.id + ' nem illeszkedett'); continue; }
  for (let n = 0; n < N; n++) {
    O.reset(); O.t = n * 1.37; const s = new BikeSim(E, col, { ...ASSIST, tough: 1 }), tr = Track.from(P as any); tr.profile(6, 5, (v) => Math.min(7, (E.ps * 735 * 0.85) / Math.max(4, v) / E.mass), 24); s.place(0, 0.02, 120, 0, 12); const d = new Driver(s, tr); d.mods = O.mods(tr); const TT = O.timed(tr), c = ctl(); let t = 0; s.onCrash = (w, v) => { why[w] = (why[w] ?? 0) + 1; if (verb) out.push(`   ${id} ${T.id} ${w} v=${v.toFixed(1)} z=${(s.z - 300).toFixed(1)} x=${s.x.toFixed(1)} y=${(s.y - E.h).toFixed(1)}`); };
    while (t < 60 && !s.dead && s.z < 390) { O.update(1 / 60, [{ sim: s, me: false }], cam); if (s.dead) break; O.pace(d, TT); d.update(1 / 60, c); s.step(1 / 60, c); t += 1 / 60; if (s.z > 285) vmin = Math.min(vmin, s.v); if (verb === 'full' && Math.floor(t * 5) !== Math.floor((t - 1 / 60) * 5) && Math.abs(s.z - 300) < 40) out.push(`     t=${t.toFixed(1)} z=${(s.z - 300).toFixed(1)} x=${s.x.toFixed(2)} y=${(s.y - E.h).toFixed(2)} v=${s.v.toFixed(1)} rail=${s.rail} vt=${d.vt.toFixed(1)} cap=${d.cap.toFixed(1)} keep=${d.keep} ${verb === 'full' ? r.p.slice(1).map((q) => q.pos.x.toFixed(1) + ',' + (q.pos.z - 300).toFixed(0)).join(' ') : ''}`); }
    all++; if (s.z >= 390 && !s.dead) { ok++; tm += t; } else { bad++; if (!s.dead) { why['elakadt'] = (why['elakadt'] ?? 0) + 1; if (verb) out.push(`   ${id} ${T.id} elakadt z=${(s.z - 300).toFixed(1)} x=${s.x.toFixed(1)} v=${s.v.toFixed(1)}`); } }
  }
  if (ok < N || verb) out.push(`${id.padEnd(12)} ${T.id.padEnd(11)} ${ok}/${N} ${JSON.stringify(why)} ${ok ? (tm / ok).toFixed(1) + ' s' : ''} vmin ${vmin.toFixed(1)}`); O.clear();
}
console.log(out.join('\n')); console.log(`${all - bad}/${all} sikeres`);
