// Ellenőrzés: minden aszfaltos/földes úton végigmegy az új útfelületen. node .cache/roadcheck.mjs <rész> <részek>
// hiány: nincs burkolat az út tengelyében; szint: eltér az út saját magasságától; ugrás: 0,5 m-en belül hirtelen szintváltás.
import fs from 'fs';
import { loadPecel } from '../../src/world/worldData';
import { SurfSampler } from '../../src/world/surface';
import { borderSurface, emitSurface } from '../../src/world/surface';
import { MB } from '../../src/world/meshBuilder';
import { isDrive } from '../../src/world/types';
(globalThis as any).fetch = async (u: string) => { const b = fs.readFileSync(String(u)); return { ok: true, arrayBuffer: async () => b.buffer.slice(b.byteOffset, b.byteOffset + b.byteLength), json: async () => JSON.parse(b.toString()), body: new Blob([b]).stream(), blob: async () => new Blob([b]) } as any; };
const w = await loadPecel('public/', { ext: true, bld: false, lu: false }), N = w.net, M = w.meta, [part, parts] = process.argv.slice(2).map(Number), CH = M.chunk, NX = M.ncx, NZ = M.ncz, by = new Map<number, number[]>();
for (let c = 0; c < N.nc; c++) for (let i = N.cs[c]; i < N.cs[c + 1] - 1; i++) { const a = N.attr[N.sa[i]]; if (!isDrive(a.c) || a.tu || a.br || a.ly) continue; const x = (N.x[i] + N.x[i + 1]) / 2, z = (N.z[i] + N.z[i + 1]) / 2, gx = Math.floor((x - M.x0) / CH), gz = Math.floor((z - M.z0) / CH); if (gx < 0 || gz < 0 || gx >= NX || gz >= NZ) continue; const k = Math.floor((z - M.z0) / CH) * 4096 + Math.floor((x - M.x0) / CH); let l = by.get(k); if (!l) by.set(k, (l = [])); l.push(i); }
type B = { x: number; z: number; d: number; c: number }; const R: Record<string, B[]> = { hiany: [], szint: [], ugras: [] }; let tot = 0; const E = [0, 0, 0], HC: Record<number, number> = {}, UC: Record<number, number> = {};
const keys = [...by.keys()].sort((a, b) => (((a >> 14) - (b >> 14)) || ((a & 4095) >> 2) - ((b & 4095) >> 2) || a - b)).filter((k) => ((k >> 14) * 131 + ((k & 4095) >> 2)) % parts === part);
for (const k of keys) { const cx = k % 4096, cz = Math.floor(k / 4096), ox = M.x0 + cx * CH, oz = M.z0 + cz * CH; for (const j of [-1, 0, 1]) for (const i of [-1, 0, 1]) await w.surf!.need(cx + i, cz + j, NX, NZ); const s = w.surf!.get(cx, cz); if (!s) { for (const i of by.get(k)!) R.hiany.push({ x: N.x[i], z: N.z[i], d: 9, c: N.attr[N.sa[i]].c }); continue; }
  const smp: SurfSampler = emitSurface(s, new MB(1024), null, ox, oz, 0, 0); borderSurface(w.surf!, cx, cz, CH, smp);
  for (const i of by.get(k)!) { const dx = N.x[i + 1] - N.x[i], dz = N.z[i + 1] - N.z[i], l = Math.hypot(dx, dz) || 1, n = Math.max(1, Math.round(l / 0.5)); let p: number | null = null; const gr = Math.abs((N.h[i + 1] - N.h[i]) / l);
    for (let q = 0; q < n; q++) { const t = (q + 0.5) / n, x = N.x[i] + dx * t, z = N.z[i] + dz * t, lx = x - ox, lz = z - oz; if (lx < 0.1 || lz < 0.1 || lx > CH - 0.1 || lz > CH - 0.1) { p = null; continue; } tot++; const y = smp.at(lx, lz, 0.01), e = N.h[i] + (N.h[i + 1] - N.h[i]) * t, c = N.attr[N.sa[i]].c;
      if (y === null) { const e = Math.min(lx, lz, CH - lx, CH - lz); E[e < 0.5 ? 0 : e < 2 ? 1 : 2]++; HC[c] = (HC[c] ?? 0) + 1; if (e < 2) { p = null; continue; } R.hiany.push({ x, z, d: 1, c }); p = null; continue; } if (Math.abs(y - e) > 0.35) R.szint.push({ x, z, d: Math.abs(y - e), c }); if (p !== null) { const j = Math.abs(y - p) - gr * (l / n); if (j > 0.12) UC[c] = (UC[c] ?? 0) + 1; if (j > 0.12 && c !== 9) R.ugras.push({ x, z, d: j, c }); } p = y; } } }
const out: any = { part, tot, szel: E, hianyOsztaly: HC, ugrasOsztaly: UC }; for (const k in R) { const cl: B[] = []; for (const b of R[k].sort((p, q) => q.d - p.d)) if (cl.length < 400 && !cl.some((c) => Math.hypot(c.x - b.x, c.z - b.z) < 25)) cl.push(b); out[k] = { n: R[k].length, hely: cl.length, top: cl.slice(0, 14).map((b) => [Math.round(b.x), Math.round(b.z), +b.d.toFixed(2), b.c]) }; }
console.log(JSON.stringify(out));
