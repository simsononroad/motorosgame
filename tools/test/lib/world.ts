// Valódi pályadarabok ütközője megjelenítés nélkül: a ChunkManager felületének az a része, amit a fizika használ.
import { readFileSync } from 'node:fs';
import * as THREE from 'three';
import { MeshBVH } from 'three-mesh-bvh';
import { buildChunk } from '../../../src/world/chunkBuild';
import { loadPecel, type WorldData } from '../../../src/world/worldData';
(globalThis as any).fetch = async (u: string) => { try { return new Response(readFileSync(u)); } catch { return new Response('', { status: 404 }); } };
export const pecel = () => loadPecel(process.cwd() + '/public/');
export class FakeCM {
  m = new Map<number, any>(); lru: number[] = []; constructor(public w: WorldData, public max = 220) {}
  private col(c: any, ox: number, oz: number) { if (!c) return null; const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(c.pos, 3)); g.setIndex(new THREE.BufferAttribute(c.idx, 1)); return { bvh: new MeshBVH(g, { indirect: true, targetLeafSize: 8 } as any), mat: c.mat, ox, oz, idx: c.idx, pos: c.pos }; }
  /** a surf fájlok betöltése az útvonal mentén (aszinkron) */
  async need(P: { x: number; z: number }[]) { const M = this.w.meta, S = new Set<string>(); for (const p of P) for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) S.add(Math.floor((p.x - M.x0) / M.chunk + i * 0.5) + ',' + Math.floor((p.z - M.z0) / M.chunk + j * 0.5)); if (this.w.surf) for (const k of S) { const [x, z] = k.split(',').map(Number); for (let j = -1; j <= 1; j++) for (let i = -1; i <= 1; i++) await this.w.surf.need(x + i, z + j, M.ncx, M.ncz); } return S.size; }
  grid(cx: number, cz: number) { const M = this.w.meta; if (cx < 0 || cz < 0 || cx >= M.ncx || cz >= M.ncz) return undefined; const k = cz * 4096 + cx; let c = this.m.get(k); if (!c) { const r = buildChunk(this.w, cx, cz, 0), ox = M.x0 + cx * M.chunk, oz = M.z0 + cz * M.chunk; c = { cx, cz, lod: 0, ox, oz, inst: r.inst, col: this.col(r.col, ox, oz), solid: this.col(r.solid, ox, oz), extra: {} }; this.m.set(k, c); } return c; }
  solidAt() { return true; }
}
