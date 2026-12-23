// Bináris csomag olvasása (tools/world/common.py write_bundle párja). gzip a fájlon belül.
export type Bundle = { a: Record<string, any>; meta: any };
const T: Record<string, any> = { float32: Float32Array, int32: Int32Array, uint32: Uint32Array, int16: Int16Array, uint16: Uint16Array, uint8: Uint8Array, int8: Int8Array };
export async function gunzip(buf: ArrayBuffer): Promise<ArrayBuffer> {
  const u = new Uint8Array(buf);
  if (u[0] !== 0x1f || u[1] !== 0x8b) return buf; // a szerver már kibontotta
  return new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
}
export async function loadBundle(url: string): Promise<Bundle> {
  const r = await fetch(url);
  if (!r.ok) throw new Error(`Nem tölthető be: ${url} (${r.status})`);
  if (r.headers?.get('content-type')?.includes('text/html')) throw new Error(`Hiányzó fájl: ${url}`);
  const raw = await gunzip(await r.arrayBuffer());
  const n = new DataView(raw).getUint32(0, true);
  const head = JSON.parse(new TextDecoder().decode(new Uint8Array(raw, 4, n)));
  const a: Record<string, any> = {};
  for (const i of head.arrays) a[i.n] = new T[i.t](raw, 4 + n + i.o, i.l);
  return { a, meta: head.meta };
}
/** delta-kódolt cm -> méter */
export function undelta(d: Int32Array): Float32Array {
  const o = new Float32Array(d.length); let s = 0;
  for (let i = 0; i < d.length; i++) { s += d[i]; o[i] = s * 0.01; }
  return o;
}
