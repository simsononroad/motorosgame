// Arany minta: teljes pályadarabok (talaj, út, épület, rács, sövény, víz, vezeték, példányok, ütközés, foglaltság)
import './fetch'; import { writeFileSync } from 'node:fs';
import { loadPecel } from '../../src/world/worldData'; import { buildChunk } from '../../src/world/chunkBuild'; import { createRandomWorld } from '../../src/world/randomWorld';
const W = await loadPecel('public/'), CH = W.meta.chunk, at = (x: number, z: number) => [Math.floor((x - W.meta.x0) / CH), Math.floor((z - W.meta.z0) / CH)];
const P: [number, number][] = [[-82, 90], [-1900, 690], [-5872, -6164], [-7000, -2000], [600, -400], [1500, 1200], [-3500, -3000], [-5000, 1000]];
const sig = (a: any) => { if (!a) return null; let s = 0, q = 0; for (let i = 0; i < a.length; i++) { s += a[i]; q += a[i] * ((i % 97) + 1); } const st = Math.max(1, Math.floor(a.length / 60)), p: number[] = []; for (let i = 0; i < a.length; i += st) p.push(a[i]); return { n: a.length, s, q, st, p }; };
const pack = (r: any) => { const o: any = { cx: r.cx, cz: r.cz, lod: r.lod, minY: r.minY, maxY: r.maxY, wire: sig(r.wire), inst: sig(r.inst), mask: sig(r.mask) }; for (const k of ['ground', 'road', 'build', 'cut', 'leaf', 'water', 'col', 'solid']) { o[k] = null; if (r[k]) { o[k] = {}; for (const f of Object.keys(r[k])) if (r[k][f]?.length !== undefined && r[k][f].buffer) o[k][f] = sig(r[k][f]); } } return o; };
const out: any = { pecel: [], rnd: [] };
for (const [x, z] of P) { const [cx, cz] = at(x, z); for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) await W.surf!.need(cx + i, cz + j, W.meta.ncx, W.meta.ncz); for (const lod of [0, 1, 2]) out.pecel.push(pack(buildChunk(W, cx, cz, lod))); }
for (const seed of [1, 42]) { const R = createRandomWorld({ seed }), p = R.path[Math.floor(R.path.length / 3)], cx = Math.floor((p.x - R.meta.x0) / R.meta.chunk), cz = Math.floor((p.z - R.meta.z0) / R.meta.chunk); for (const lod of [0, 1, 2]) out.rnd.push({ seed, ...pack(buildChunk(R, cx, cz, lod)) }); }
writeFileSync('.cache/arany/a2.json', JSON.stringify(out)); console.log('kész', out.pecel.map((c: any) => Object.keys(c.build ?? {}).join()).slice(0, 1), Object.keys(out.pecel[0].road));
