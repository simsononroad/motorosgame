// Forgalmi járművek megjelenítése: három részletességi szint, példányosítva, egyedi szín és lámpák; a kerekek forognak.
import * as THREE from 'three';
import { loadBundle } from '../world/bundle';
import { patchShaderChunks } from '../render/chunks';
import { U } from '../world/materials';
import { plateTexture } from '../bikes/plate';
export interface CarMeta { id: string; wb: number; tw: number; ax: number[]; r: number; hw: number; s0: number; s1: number; hh: number; dual: number }
export interface CarGeo { id: string; m: CarMeta; b: THREE.BufferGeometry[]; w: THREE.BufferGeometry; len: number; hw: number; hh: number; /** a doboz közepe előre */ cz: number }
export const CARS = ['hatch', 'sedan', 'estate', 'suv', 'van', 'truck', 'bus'] as const; export type CarId = (typeof CARS)[number]; const cache = new Map<string, Promise<CarGeo>>();
export function loadCar(base: string, id: string): Promise<CarGeo> { let p = cache.get(id); if (!p) cache.set(id, (p = loadBundle(`${base}cars/${id}.bin`).then(({ a, meta }) => { const g = (k: string) => { const o = new THREE.BufferGeometry(); o.setAttribute('position', new THREE.BufferAttribute(a[k + 'P'], 4)); o.setAttribute('normal', new THREE.BufferAttribute(a[k + 'N'], 4, true)); o.setAttribute('acol', new THREE.BufferAttribute(a[k + 'C'], 4, true)); o.setAttribute('amr', new THREE.BufferAttribute(a[k + 'M'], 4)); o.setIndex(new THREE.BufferAttribute(a[k + 'I'], 1)); o.boundingSphere = new THREE.Sphere(new THREE.Vector3(), 5e4); return o; }; return { id, m: meta, b: [g('b0'), g('b1'), g('b2')], w: g('w0'), len: (meta.s1 - meta.s0) / 1000, hw: meta.hw / 1000, hh: meta.hh / 1000, cz: (meta.s1 + meta.s0 - meta.wb) / 2000 }; }))); return p; }
/** 32 rendszám egy képen (4 × 8), a járművek magja választ belőle */
let atlas: THREE.CanvasTexture | null = null;
export function plateAtlas() {
  if (atlas) return atlas; const c = document.createElement('canvas'); c.width = 1024; c.height = 512; const g = c.getContext('2d')!; let sd = 7; const R = (n: number) => { sd = (sd * 1103515245 + 12345) & 0x7fffffff; return (sd >> 8) % n; }, L = 'ABCDEFGHIJKLMNPRSTUVXYZ';
  for (let i = 0; i < 32; i++) { const t = i % 3 ? `${L[R(23)]}${L[R(23)]}${L[R(23)]}-${100 + R(900)}` : `AA ${L[R(9)]}${L[R(23)]}-${100 + R(900)}`, p = plateTexture(t, true).image as HTMLCanvasElement; g.drawImage(p, (i % 4) * 256, Math.floor(i / 4) * 64, 256, 64); }
  atlas = new THREE.CanvasTexture(c); atlas.flipY = false; atlas.colorSpace = THREE.SRGBColorSpace; atlas.anisotropy = 4; return atlas;
}
let mat: THREE.MeshStandardMaterial | null = null;
export function carMaterial() {
  if (mat) return mat; patchShaderChunks(); const m = (mat = new THREE.MeshStandardMaterial({ metalness: 1, roughness: 1, side: THREE.DoubleSide })); m.name = 'car';
  m.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, { uNight: U.uNight, uTime: U.uTime, uPlates: { value: plateAtlas() } });
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec4 acol,amr; attribute vec4 iCol,iLit; varying vec4 vC,vM,vI,vJ; varying vec3 vL;').replace('#include <begin_vertex>', 'vec3 transformed=position*.0002; vC=acol; vM=amr; vI=iCol; vJ=iLit; vL=transformed;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec4 vC,vM,vI,vJ; varying vec3 vL; uniform float uNight,uTime; uniform sampler2D uPlates; vec3 emi;`)
      .replace('#include <map_fragment>', /* glsl */ `int sp=int(vM.w+.5); vec3 c=pow(vC.rgb,vec3(2.2)); emi=vec3(0.); float bl=step(.45,fract(uTime*1.4+vI.w));
        if(sp==20||sp==23) c=vI.rgb; if(sp==21) c=vec3(.012,.015,.017);
        if(sp==22){ float k=floor(fract(vI.w*7.31)*32.); vec2 u=clamp(vec2(1.-vC.r,1.-vC.g),.01,.99); c=textureGrad(uPlates,(vec2(mod(k,4.),floor(k/4.))+u)/vec2(4.,8.),dFdx(u)/vec2(4.,8.),dFdy(u)/vec2(4.,8.)).rgb; }
        if(sp==1) emi=vec3(1.,.96,.88)*(vJ.w*mix(1.4,14.,uNight)); if(sp==6) emi=vec3(.9,.95,1.)*(mix(2.4,6.,uNight)); if(sp==2) emi=vec3(1.,.03,.02)*(vJ.w*mix(.5,1.6,uNight)+vJ.x*2.5); if(sp==3) emi=vec3(1.,.03,.02)*vJ.x*6.; if(sp==4){ emi=vec3(1.,.36,.02)*bl*6.*(vL.x>0.?vJ.y:vJ.z); c=mix(c,vec3(.3),.4); } if(sp==5) emi=vec3(1.,.36,.02)*bl*6.*vJ.z; if(sp==24) emi=vec3(1.,.5,.05)*1.6*step(.35,fract(vL.x*14.))*step(.2,fract(vL.y*22.));
        diffuseColor.rgb=c;`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor=clamp(vM.y/255.,.04,1.);').replace('#include <metalnessmap_fragment>', 'float metalnessFactor=vM.x/255.;').replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance+=emi;')
      .replace('#include <aomap_fragment>', 'float ambientOcclusion=vC.a; if(sp==22) ambientOcclusion=1.; reflectedLight.indirectDiffuse*=ambientOcclusion*1.25; { float dNV=saturate(dot(geometryNormal,geometryViewDir)); reflectedLight.indirectSpecular*=saturate(pow(dNV+ambientOcclusion,exp2(-16.*material.roughness-1.))-1.+ambientOcclusion); }');
  }; m.customProgramCacheKey = () => 'car1'; return m;
}
let dmat: THREE.MeshDepthMaterial | null = null; function carDepth() { if (!dmat) { dmat = new THREE.MeshDepthMaterial({ side: THREE.DoubleSide }); dmat.onBeforeCompile = (s) => { s.vertexShader = s.vertexShader.replace('#include <begin_vertex>', 'vec3 transformed=position*.0002;'); }; dmat.customProgramCacheKey = () => 'carDepth'; } return dmat; }
const M4 = new THREE.Matrix4(), M5 = new THREE.Matrix4(), Q = new THREE.Quaternion(), V = new THREE.Vector3(), ONE = new THREE.Vector3(1, 1, 1);
/** egy (alak × részletesség) példánykészlet */
class Batch { mesh: THREE.InstancedMesh; col: THREE.InstancedBufferAttribute; lit: THREE.InstancedBufferAttribute; n = 0; constructor(g: THREE.BufferGeometry, public cap: number, shadow: boolean) { const q = new THREE.BufferGeometry(); q.index = g.index; for (const [k, v] of Object.entries(g.attributes)) q.setAttribute(k, v as THREE.BufferAttribute); q.boundingSphere = g.boundingSphere; this.col = new THREE.InstancedBufferAttribute(new Float32Array(cap * 4), 4); this.lit = new THREE.InstancedBufferAttribute(new Float32Array(cap * 4), 4); for (const a of [this.col, this.lit]) a.setUsage(THREE.DynamicDrawUsage); q.setAttribute('iCol', this.col); q.setAttribute('iLit', this.lit); this.mesh = new THREE.InstancedMesh(q, carMaterial(), cap); this.mesh.instanceMatrix.setUsage(THREE.DynamicDrawUsage); this.mesh.frustumCulled = false; this.mesh.castShadow = shadow; this.mesh.customDepthMaterial = carDepth(); this.mesh.receiveShadow = true; this.mesh.count = 0; this.mesh.name = 'car'; }
  add(m: THREE.Matrix4, c: THREE.Color, w: number, l: number[]) { if (this.n >= this.cap) return; const i = this.n++; this.mesh.setMatrixAt(i, m); this.col.setXYZW(i, c.r, c.g, c.b, w); this.lit.setXYZW(i, l[0], l[1], l[2], l[3]); }
  end() { this.mesh.count = this.n; this.mesh.visible = this.n > 0; if (this.n) { this.mesh.instanceMatrix.needsUpdate = true; this.col.needsUpdate = true; this.lit.needsUpdate = true; } this.n = 0; } }
export class CarPool {
  group = new THREE.Group(); geo = new Map<string, CarGeo>(); private B = new Map<string, Batch[]>(); private W = new Map<string, Batch>();
  constructor(public cap = 80) { this.group.name = 'járművek'; }
  async load(base: string, ids: readonly string[] = CARS) { const G = await Promise.all(ids.map((i) => loadCar(base, i))); for (const g of G) { if (this.geo.has(g.id)) continue; this.geo.set(g.id, g); const b = [new Batch(g.b[0], 24, true), new Batch(g.b[1], this.cap, true), new Batch(g.b[2], this.cap, false)], w = new Batch(g.w, 24 * 6, true); this.B.set(g.id, b); this.W.set(g.id, w); for (const x of [...b, w]) this.group.add(x.mesh); } return this; }
  /** egy jármű kirajzolása: talajpont a tengelytáv közepén, tájolás, kerékfordulat, kormányszög; lit: fék, bal, jobb index, lámpa */
  draw(id: string, p: THREE.Vector3, q: THREE.Quaternion, col: THREE.Color, seed: number, lit: number[], d: number, spin = 0, steer = 0) {
    const g = this.geo.get(id); if (!g) return; const l = d < 26 ? 0 : d < 95 ? 1 : 2; M4.compose(p, q, ONE); this.B.get(id)![l].add(M4, col, seed, lit); if (l) return; const m = g.m, w = this.W.get(id)!; for (const ax of m.ax) for (const sd of [1, -1]) for (const dl of m.dual && ax === 0 ? [0, 1] : [0]) { V.set((sd * (m.tw - dl * 320)) / 1000, m.r / 1000, (ax - m.wb / 2) / 1000); Q.setFromEuler(E.set(sd > 0 ? spin : -spin, (sd > 0 ? 0 : Math.PI) + (ax > 0 ? steer : 0), 0, 'YXZ')); M5.compose(V, Q, ONE).premultiply(M4); w.add(M5, col, seed, lit); }
  }
  end() { for (const b of this.B.values()) for (const x of b) x.end(); for (const w of this.W.values()) w.end(); }
}
const E = new THREE.Euler();
