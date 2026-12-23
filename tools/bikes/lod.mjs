// node tools/bikes/lod.mjs <id…>  : <id>.l1.bin (python lod=1) -> egyszerűsített .l1.bin (~24e háromszög) és .l2.bin (~7e)
import fs from 'fs'; import zlib from 'zlib'; import { MeshoptSimplifier as M } from 'meshoptimizer';
await M.ready; const T = { int16: Int16Array, int8: Int8Array, uint8: Uint8Array, uint16: Uint16Array, uint32: Uint32Array };
for (const id of process.argv.slice(2)) {
  const f = `public/bikes/${id}.l1.bin`, raw = zlib.gunzipSync(fs.readFileSync(f)), n = raw.readUInt32LE(0), H = JSON.parse(raw.subarray(4, 4 + n)), buf = raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.length), A = {}; for (const a of H.arrays) A[a.n] = new T[a.t](buf, 4 + n + a.o, a.l);
  const total = H.meta.parts.reduce((s, _, i) => s + A['i' + i].length / 3, 0);
  for (const [lv, target, err] of [[1, 24000, 0.012], [2, 7000, 0.05]]) {
    const arr = [], blob = []; let off = 0, cnt = 0; const put = (name, a) => { const pad = (8 - (off % 8)) % 8; blob.push(Buffer.alloc(pad)); off += pad; arr.push({ n: name, t: a.constructor.name.replace('Array', '').toLowerCase(), o: off, l: a.length }); blob.push(Buffer.from(a.buffer, a.byteOffset, a.byteLength)); off += a.byteLength; };
    H.meta.parts.forEach((p, i) => {
      const P = A['p' + i], N = A['n' + i], C = A['c' + i], Mr = A['m' + i], U0 = A['u' + i], I = Uint32Array.from(A['i' + i]), nv = P.length / 4, pos = new Float32Array(nv * 3), at = new Float32Array(nv * 8); for (let k = 0; k < nv; k++) { for (let j = 0; j < 3; j++) { pos[k * 3 + j] = P[k * 4 + j] / 20000; at[k * 8 + j] = N[k * 4 + j] / 127; at[k * 8 + 3 + j] = C[k * 4 + j] / 255; } at[k * 8 + 6] = U0 ? U0[k * 2] / 65535 : Mr[k * 4 + 3] / 12; at[k * 8 + 7] = U0 ? U0[k * 2 + 1] / 65535 : Mr[k * 4 + 1] / 255; }
      const w = p.group === 'paint' ? [0.25, 0.25, 0.25, 0, 0, 0, 2, 2] : [0.12, 0.12, 0.12, 0.35, 0.35, 0.35, 1, 0.1]; let tg = Math.max(60, Math.floor((I.length / 3) * (target / total) * (p.group === 'paint' ? 1.5 : p.group === 'dash' || p.group === 'plate' ? 9 : 1))) * 3; tg = Math.min(tg, I.length);
      const [R] = tg < I.length ? M.simplifyWithAttributes(I, pos, 3, at, 8, w, null, tg, err, p.group === 'std' ? ['Prune'] : []) : [I]; const map = new Int32Array(nv).fill(-1); let m = 0; for (const k of R) if (map[k] < 0) map[k] = m++; const sel = (S, c) => { const o = new S.constructor(m * c); for (let k = 0; k < nv; k++) if (map[k] >= 0) for (let j = 0; j < c; j++) o[map[k] * c + j] = S[k * c + j]; return o; };
      put('p' + i, sel(P, 4)); put('n' + i, sel(N, 4)); put('c' + i, sel(C, 4)); put('m' + i, sel(Mr, 4)); if (U0) put('u' + i, sel(U0, 2)); put('i' + i, m < 65536 ? Uint16Array.from(R, (k) => map[k]) : Uint32Array.from(R, (k) => map[k])); cnt += R.length / 3;
    });
    let head = Buffer.from(JSON.stringify({ arrays: arr, meta: H.meta })); head = Buffer.concat([head, Buffer.alloc((8 - ((head.length + 4) % 8)) % 8, 32)]); const l = Buffer.alloc(4); l.writeUInt32LE(head.length); const z = zlib.gzipSync(Buffer.concat([l, head, ...blob]), { level: 8 }); fs.writeFileSync(`public/bikes/${id}.l${lv}.bin`, z); console.log(id, 'l' + lv, cnt, 'háromszög', (z.length / 1024) | 0, 'KB');
  }
}
// a játék ebből tudja, melyik motornak van kész modellje (mindhárom részletesség megvan)
{ const fs = await import('node:fs'), d = new URL('../../public/bikes/', import.meta.url), f = new Set(fs.readdirSync(d)); const l = [...f].filter((x) => /^[a-z0-9]+\.bin$/.test(x)).map((x) => x.slice(0, -4)).filter((x) => f.has(x + '.l1.bin') && f.has(x + '.l2.bin')).sort(); fs.writeFileSync(new URL('index.json', d), JSON.stringify(l)); console.log('modellek:', l.length); }
