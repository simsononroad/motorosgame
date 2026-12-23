import * as THREE from 'three';
export interface ArrPair { c: THREE.Texture; n: THREE.Texture }
class Pool {
  ws: Worker[] = []; idle: Worker[] = []; q: { m: any; f: (r: any) => void }[] = []; cb = new Map<number, (r: any) => void>(); id = 0;
  constructor(n: number) { for (let i = 0; i < n; i++) { const w = new Worker(new URL('./texWorker.ts', import.meta.url), { type: 'module' }); w.onmessage = (e) => { this.idle.push(w); const f = this.cb.get(e.data.id)!; this.cb.delete(e.data.id); this.pump(); f(e.data); }; this.ws.push(w); this.idle.push(w); } }
  run(m: any) { return new Promise<any>((f) => { this.q.push({ m, f }); this.pump(); }); }
  pump() { while (this.idle.length && this.q.length) { const w = this.idle.pop()!, j = this.q.shift()!, id = ++this.id; this.cb.set(id, j.f); w.postMessage({ ...j.m, id }); } }
  end() { this.ws.forEach((w) => w.terminate()); }
}
export function bcSupport(r: THREE.WebGLRenderer) { const e = r.extensions; return !!(e.has('WEBGL_compressed_texture_s3tc') && e.has('WEBGL_compressed_texture_s3tc_srgb') && e.has('EXT_texture_compression_rgtc')); }
/** textúratömbök: szín (alfa=érdesség vagy üvegmaszk) és normál */
export async function loadArrays(r: THREE.WebGLRenderer, base: string, sets: Record<string, { names: readonly string[]; alpha?: readonly string[]; cover?: boolean; size?: number }>, size: number, aniso: number, prog: (f: number) => void): Promise<Record<string, ArrPair>> {
  const bc = bcSupport(r), pool = new Pool(Math.max(2, Math.min(8, (navigator.hardwareConcurrency || 4) - 2))); let done = 0; const total = Object.values(sets).reduce((a, s) => a + s.names.length, 0), out: Record<string, ArrPair> = {};
  await Promise.all(Object.entries(sets).map(async ([key, set]) => {
    const D = set.names.length, sz = Math.min(set.size ?? size, size), res = await Promise.all(set.names.map((name) => pool.run({ base, name, size: sz, nsize: sz >> 1, bc, alpha: set.alpha?.includes(name), cover: set.cover, noN: set.cover }).then((x) => { if (x.err) throw new Error(name + ': ' + x.err); prog(++done / total); return x; })));
    const make = (k: 'cm' | 'nm', s: number, srgb: boolean) => {
      const mips = res[0][k].map((m: Uint8Array, l: number) => { const L = m.length, a = new Uint8Array(L * D); res.forEach((x, i) => a.set(x[k][l], i * L)); return { data: a, width: Math.max(1, s >> l), height: Math.max(1, s >> l) }; });
      let t: any; if (bc) { t = new THREE.CompressedArrayTexture(mips as any, s, s, D, srgb ? THREE.RGBA_S3TC_DXT5_Format : (THREE as any).RED_GREEN_RGTC2_Format, THREE.UnsignedByteType); } else { t = new THREE.DataArrayTexture(mips[0].data, s, s, D); t.mipmaps = []; t.generateMipmaps = true; }
      t.colorSpace = srgb ? THREE.SRGBColorSpace : THREE.NoColorSpace; t.wrapS = t.wrapT = THREE.RepeatWrapping; t.minFilter = THREE.LinearMipmapLinearFilter; t.magFilter = THREE.LinearFilter; t.anisotropy = aniso; t.needsUpdate = true; t.name = key + k; return t as THREE.Texture;
    };
    out[key] = { c: make('cm', sz, true), n: set.cover ? (null as any) : make('nm', sz >> 1, false) };
  }));
  pool.end(); return out;
}
