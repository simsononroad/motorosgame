import { MeshBVH } from 'three-mesh-bvh';
import { BufferAttribute, BufferGeometry } from 'three';
import { buildChunk } from './chunkBuild';
import { loadPecel, type WorldData } from './worldData';
import type { ChunkResult } from './types';

let world: WorldData | null = null;
const PARTS = ['ground', 'road', 'build', 'water', 'cut', 'leaf'] as const;
function bvh(c: { pos: Float32Array; idx: Uint32Array; bvh: any } | null, tr: Transferable[]) {
  if (!c) return;
  const g = new BufferGeometry(); g.setAttribute('position', new BufferAttribute(c.pos, 3)); g.setIndex(new BufferAttribute(c.idx, 1));
  const b = new MeshBVH(g, { indirect: true, targetLeafSize: 8 } as any); c.bvh = MeshBVH.serialize(b, { cloneBuffers: false });
  tr.push(c.pos.buffer as ArrayBuffer, c.idx.buffer as ArrayBuffer, ...(c.bvh.roots as ArrayBuffer[])); if (c.bvh.indirectBuffer) tr.push(c.bvh.indirectBuffer.buffer);
}
/** 4x4 chunk egyetlen távoli csempévé fűzve */
function buildTile(tx: number, tz: number): any {
  const t0 = performance.now(), W = world!, N = 4, CH = W.meta.chunk, R: any[] = []; let minY = 1e9, maxY = -1e9;
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) { const cx = tx * N + i, cz = tz * N + j; if (cx < 0 || cz < 0 || cx >= W.meta.ncx || cz >= W.meta.ncz) continue; const r = buildChunk(W, cx, cz, 2); minY = Math.min(minY, r.minY); maxY = Math.max(maxY, r.maxY); R.push([r, i * CH, j * CH]); }
  const o: any = { key: 't' + tx + ',' + tz, cx: tx, cz: tz, lod: 2, minY, maxY, wire: null, inst: null, col: null, solid: null, cut: null, leaf: null };
  for (const p of PARTS) {
    const L = R.filter(([r]) => r[p]); if (!L.length || p === 'cut' || p === 'leaf') { o[p] = null; continue; } const g: any = {}; const nv = L.reduce((a, [r]) => a + r[p].pos.length / 3, 0), ni = L.reduce((a, [r]) => a + r[p].idx.length, 0);
    for (const k of Object.keys(L[0][0][p])) { const T = L[0][0][p][k].constructor, per = L[0][0][p][k].length / (k === 'idx' ? 1 : L[0][0][p].pos.length / 3); g[k] = new T(k === 'idx' ? ni : nv * per); }
    let v = 0, q = 0; for (const [r, dx, dz] of L) { const s = r[p], n = s.pos.length / 3; for (const k of Object.keys(s)) if (k !== 'idx') g[k].set(s[k], v * (s[k].length / n)); for (let a = v; a < v + n; a++) { g.pos[a * 3] += dx; g.pos[a * 3 + 2] += dz; } for (let a = 0; a < s.idx.length; a++) g.idx[q + a] = s.idx[a] + v; v += n; q += s.idx.length; } o[p] = g;
  }
  o.ms = performance.now() - t0; return o;
}
self.onmessage = async (e: MessageEvent) => {
  const m = e.data;
  try {
    if (m.t === 'init') {
      if (m.kind === 'pecel') world = await loadPecel(m.base); else { const R = await import('./randomWorld'); world = R.createRandomWorld(m.opts); }
      (self as any).postMessage({ t: 'ready' });
    } else if (m.t === 'build') {
      if (m.lod < 2 && world!.surf) { const W = world!, { ncx, ncz } = W.meta, d = m.lod === 0 ? [-1, 0, 1] : [0], q: Promise<void>[] = []; for (const j of d) for (const i of d) q.push(W.surf!.need(m.cx + i, m.cz + j, ncx, ncz)); await Promise.all(q); }
      const r: ChunkResult = m.lod === 2 ? buildTile(m.cx, m.cz) : buildChunk(world!, m.cx, m.cz, m.lod), tr: Transferable[] = [];
      bvh(r.col, tr); bvh(r.solid, tr);
      for (const k of PARTS) { const g = (r as any)[k]; if (g) for (const a of Object.values(g) as any[]) if (a?.buffer) tr.push(a.buffer); }
      if (r.wire) tr.push(r.wire.buffer as ArrayBuffer); if (r.inst) tr.push(r.inst.buffer as ArrayBuffer); if (r.mask) tr.push(r.mask.buffer as ArrayBuffer);
      (self as any).postMessage({ t: 'chunk', id: m.id, r }, [...new Set(tr)]);
    }
  } catch (err: any) { (self as any).postMessage({ t: 'err', id: m.id, msg: String(err?.stack ?? err) }); }
};
