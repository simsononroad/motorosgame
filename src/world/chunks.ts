// Területek betöltése/eldobása a játékos körül, munkásszálakkal.
import * as THREE from 'three';
import { MeshBVH } from 'three-mesh-bvh';
import type { Mats } from './materials';
import type { WorldData } from './worldData';
import type { ChunkResult, MeshData } from './types';

export interface Chunk { key: string; cx: number; cz: number; lod: number; ox: number; oz: number; g: THREE.Group; inst: Float32Array | null; col: Col | null; solid: Col | null; extra?: any }
export interface Col { bvh: MeshBVH; mat: Uint8Array; ox: number; oz: number; idx: Uint32Array; pos: Float32Array }
const wireGeo = (() => { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, 0, 0, 1, 0, 0, 1, 1, 0, -1, 1, 0]), 3)); g.setIndex([0, 1, 2, 0, 2, 3]); return g; })();
export class ChunkManager {
  group = new THREE.Group(); chunks = new Map<string, Chunk>(); tiles = new Map<string, Chunk>(); ws: Worker[] = []; idle: Worker[] = []; pend = new Map<string, number>(); r0 = 430; r1 = 850; r2 = 3000; fast = new Map<number, Chunk>(); ready: Promise<void>; onChunk?: (c: Chunk) => void; onDrop?: (c: Chunk) => void; stats = { ms: 0, n: 0, tri: 0 }; private inbox: ChunkResult[] = []; private seq = 0; cam = new THREE.Vector3(1e9, 0, 0); want: { key: string; cx: number; cz: number; lod: number; p: number }[] = []; dead = false;
  constructor(public w: WorldData, public mats: Mats, init: any, nw = Math.max(2, Math.min(6, (navigator.hardwareConcurrency || 4) >> 1))) {
    let ok = 0; this.ready = new Promise((res, rej) => { for (let i = 0; i < nw; i++) { const k = new Worker(new URL('./chunkWorker.ts', import.meta.url), { type: 'module' }); this.ws.push(k); k.onmessage = (e) => { const m = e.data; if (m.t === 'ready') { this.idle.push(k); if (++ok === 1) res(); this.pump(); return; } this.idle.push(k); if (m.t === 'err') { console.error('chunk hiba', m.id, m.msg); this.pend.delete(m.id); if (!m.id) rej(new Error(m.msg)); } else this.inbox.push(m.r); this.pump(); }; k.onerror = (e) => { console.error('worker hiba', e.message); rej(e); }; k.postMessage({ t: 'init', ...init }); } });
  }
  private pump() { while (this.idle.length && this.want.length && !this.dead) { const j = this.want.shift()!; if (this.pend.has(j.key)) continue; const k = this.idle.pop()!; this.pend.set(j.key, j.lod); k.postMessage({ t: 'build', id: j.key, cx: j.cx, cz: j.cz, lod: j.lod }); } }
  private geo(d: MeshData, y0: number, y1: number, size: number) {
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(d.pos, 3)); g.setAttribute('normal', new THREE.BufferAttribute(d.nor, 4, true));
    if (d.uv) g.setAttribute('uv', new THREE.BufferAttribute(d.uv, 2)); for (const [k, n, u] of [['info', 4, false], ['ext', 4, false], ['w1', 4, true], ['w2', 4, true], ['tint', 4, true]] as [string, number, boolean][]) if (d[k]) g.setAttribute(k, new THREE.BufferAttribute(d[k], n, u)); if (d.col) g.setAttribute('tint', new THREE.BufferAttribute(d.col, 4, true));
    const nv = d.pos.length / 3; g.setIndex(new THREE.BufferAttribute(nv < 65536 ? new Uint16Array(d.idx) : d.idx, 1)); const c = new THREE.Vector3(size / 2, (y0 + y1) / 2, size / 2); g.boundingSphere = new THREE.Sphere(c, Math.hypot(size / 2, size / 2, (y1 - y0) / 2) + 6); g.boundingBox = new THREE.Box3(new THREE.Vector3(0, y0, 0), new THREE.Vector3(size, y1, size));
    for (const a of Object.values(g.attributes) as any[]) a.onUpload(function (this: any) { this.array = null; }); g.index!.onUpload(function (this: any) { this.array = null; }); this.stats.tri += d.idx.length / 3; return g;
  }
  private col(c: any, ox: number, oz: number): Col | null { if (!c) return null; const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(c.pos, 3)); g.setIndex(new THREE.BufferAttribute(c.idx, 1)); return { bvh: MeshBVH.deserialize(c.bvh, g, { setIndex: false }), mat: c.mat, ox, oz, idx: c.idx, pos: c.pos }; }
  private make(r: ChunkResult): Chunk {
    const M = this.w.meta, tile = r.lod === 2, S = tile ? M.chunk * 4 : M.chunk, ox = M.x0 + r.cx * S, oz = M.z0 + r.cz * S, g = new THREE.Group(); g.position.set(ox, 0, oz); g.updateMatrixWorld(); g.matrixAutoUpdate = false;
    const add = (d: any, m: THREE.Material, cast: boolean, order: number, name: string) => { if (!d) return; const k = new THREE.Mesh(this.geo(d, r.minY, r.maxY, S), m); k.castShadow = cast && !tile; k.receiveShadow = !tile; k.renderOrder = order; k.matrixAutoUpdate = false; k.name = name; g.add(k); k.updateMatrixWorld(true); };
    add(r.build, this.mats.build, true, 0, 'build'); add(r.road, this.mats.road, false, 1, 'road'); add(r.ground, this.mats.ground, false, 2, 'ground'); add(r.water, this.mats.water, false, 3, 'water'); if ((this.mats as any).hedge) add(r.leaf, (this.mats as any).hedge, true, 4, 'leaf'); add(r.cut, this.mats.cut, false, 950, 'cut');
    if (r.wire) { const w = new THREE.InstancedBufferGeometry(); w.index = wireGeo.index; w.setAttribute('position', wireGeo.getAttribute('position')); const b = new THREE.InstancedInterleavedBuffer(r.wire, 6, 1); w.setAttribute('iA', new THREE.InterleavedBufferAttribute(b, 3, 0)); w.setAttribute('iB', new THREE.InterleavedBufferAttribute(b, 3, 3)); w.instanceCount = r.wire.length / 6; w.boundingSphere = new THREE.Sphere(new THREE.Vector3(S / 2, (r.minY + r.maxY) / 2, S / 2), S); const k = new THREE.Mesh(w, this.mats.wire); k.renderOrder = 960; k.matrixAutoUpdate = false; k.name = 'wire'; g.add(k); k.updateMatrixWorld(true); }
    return { key: r.key, cx: r.cx, cz: r.cz, lod: r.lod, ox, oz, g, inst: r.inst, col: this.col(r.col, ox, oz), solid: this.col(r.solid, ox, oz), extra: { mask: r.mask } };
  }
  private drop(c: Chunk) { this.group.remove(c.g); this.onDrop?.(c); c.g.traverse((o: any) => { if (o.geometry) o.geometry.dispose(); }); }
  private plan(p: THREE.Vector3, v: THREE.Vector3) {
    const M = this.w.meta, CH = M.chunk, TS = CH * 4, want: typeof this.want = [], px = p.x + v.x * 1.5, pz = p.z + v.z * 1.5, needC = new Set<string>(), needT = new Set<string>(); const nt = Math.ceil(M.ncx / 4), ntz = Math.ceil(M.ncz / 4);
    const rd = (x: number, z: number, s: number) => Math.hypot(Math.max(x - px, 0, px - x - s), Math.max(z - pz, 0, pz - z - s));
    const t0x = Math.floor((px - this.r2 - M.x0) / TS), t1x = Math.floor((px + this.r2 - M.x0) / TS), t0z = Math.floor((pz - this.r2 - M.z0) / TS), t1z = Math.floor((pz + this.r2 - M.z0) / TS);
    for (let tz = Math.max(0, t0z); tz <= Math.min(ntz - 1, t1z); tz++) for (let tx = Math.max(0, t0x); tx <= Math.min(nt - 1, t1x); tx++) {
      const x = M.x0 + tx * TS, z = M.z0 + tz * TS, d = rd(x, z, TS), tk = 't' + tx + ',' + tz; if (d > this.r2) continue; const had = this.tiles.get(tk);
      if (d > this.r1 * (had ? 0.96 : 1)) { needT.add(tk); if (!had) want.push({ key: tk, cx: tx, cz: tz, lod: 2, p: d + 500 }); }
      else { let all = true; for (let j = 0; j < 4; j++) for (let i = 0; i < 4; i++) { const cx = tx * 4 + i, cz = tz * 4 + j; if (cx >= M.ncx || cz >= M.ncz) continue; const k = cx + ',' + cz, e = this.chunks.get(k), dd = rd(x + i * CH, z + j * CH, CH), lod = dd < this.r0 * (e?.lod === 0 ? 1.12 : 1) ? 0 : 1; needC.add(k); if (!e) all = false; if (!e || e.lod !== lod) want.push({ key: k, cx, cz, lod, p: e ? dd + 120 : dd }); } if (!all && had) needT.add(tk); (needT as any)[tk] = all; }
    }
    // eldobás: chunk csak akkor, ha a helyére lépő csempe már kész
    for (const [k, c] of this.chunks) if (!needC.has(k)) { const tk = 't' + (c.cx >> 2) + ',' + (c.cz >> 2); if (!needT.has(tk) || this.tiles.has(tk)) { this.chunks.delete(k); this.fast.delete(c.cz * 4096 + c.cx); this.drop(c); } }
    for (const [k, c] of this.tiles) if (!needT.has(k)) { this.tiles.delete(k); this.drop(c); }
    for (const c of this.tiles.values()) { c.g.visible = true; } want.sort((a, b) => a.p - b.p); this.want = want.filter((w) => this.pend.get(w.key) !== w.lod);
  }
  update(p: THREE.Vector3, v: THREE.Vector3, budget = 2.5) {
    const t0 = performance.now(); let n = 0;
    while (this.inbox.length && (n === 0 || performance.now() - t0 < budget)) { const r = this.inbox.shift()!; n++; this.pend.delete(r.key); this.stats.ms += r.ms; this.stats.n++; const map = r.lod === 2 ? this.tiles : this.chunks, o = map.get(r.key), c = this.make(r); if (o) this.drop(o); map.set(r.key, c); if (r.lod < 2) this.fast.set(r.cz * 4096 + r.cx, c); this.group.add(c.g); this.onChunk?.(c); this.cam.x = 1e9; }
    if (this.cam.distanceTo(p) > 24 || ++this.seq % 60 === 0) { this.cam.copy(p); this.plan(p, v); this.pump(); }
  }
  /** a játékos körüli terület készen áll-e */
  /** van-e ütköző a pont körül mindenhol (a csempehatáron a szomszédé is kell) */
  solidAt(x: number, z: number, r: number) { const M = this.w.meta, CH = M.chunk; for (let b = Math.floor((z - r - M.z0) / CH); b <= Math.floor((z + r - M.z0) / CH); b++) for (let a = Math.floor((x - r - M.x0) / CH); a <= Math.floor((x + r - M.x0) / CH); a++) { if (a < 0 || b < 0 || a >= M.ncx || b >= M.ncz) continue; if (!this.grid(a, b)?.col) return false; } return true; }
  loaded(p: THREE.Vector3, r = 220) { const M = this.w.meta, CH = M.chunk; for (let cz = Math.floor((p.z - r - M.z0) / CH); cz <= Math.floor((p.z + r - M.z0) / CH); cz++) for (let cx = Math.floor((p.x - r - M.x0) / CH); cx <= Math.floor((p.x + r - M.x0) / CH); cx++) { if (cx < 0 || cz < 0 || cx >= M.ncx || cz >= M.ncz) continue; const c = this.chunks.get(cx + ',' + cz); if (!c || c.lod !== 0) return false; } return true; }
  busy() { return this.pend.size + this.want.length + this.inbox.length; }
  at(x: number, z: number) { const M = this.w.meta; return this.chunks.get(Math.floor((x - M.x0) / M.chunk) + ',' + Math.floor((z - M.z0) / M.chunk)); }
  /** terület rácsindexszel, csak a teljes részletességű (ütközéshez) */
  grid(cx: number, cz: number): Chunk | undefined { return this.fast.get(cz * 4096 + cx); }
  dispose() { this.dead = true; this.ws.forEach((w) => w.terminate()); for (const c of [...this.chunks.values(), ...this.tiles.values()]) this.drop(c); this.chunks.clear(); this.fast.clear(); this.tiles.clear(); }
}
