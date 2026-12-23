// Részecskék egy rajzolással: füst, por, tűz, szikra, víz. A CPU mozgatja, a formájukat zaj adja.
import * as THREE from 'three';
import { COMMON_NS, OUT } from '../world/shaders';
import { worldMaterial } from '../world/materials';
const vs = /* glsl */ `attribute vec4 iP, iC, iK; varying vec2 vU; varying vec4 vC, vK; varying vec3 vW; void main(){ vC=iC; vK=iK; float a=iK.y, c=cos(a), s=sin(a); vec2 q=position.xy; q.y*=iK.w; q=vec2(q.x*c-q.y*s,q.x*s+q.y*c); vU=position.xy*2.; vec4 m=viewMatrix*vec4(iP.xyz,1.); m.xy+=q*iP.w; vW=iP.xyz; gl_Position=projectionMatrix*m; }`;
const fs = COMMON_NS + /* glsl */ `varying vec2 vU; varying vec4 vC, vK; varying vec3 vW; void main(){ float r=length(vU); if(r>1.) discard; int T=int(vK.x+.5); float a; vec3 c=vC.rgb; float sd=vK.z*37.;
 if(T==0){ float n=vn(vU*1.6+sd)*.6+vn(vU*3.7-sd)*.4; a=smoothstep(1.,.15,r+(n-.5)*.7)*vC.a; vec3 L=ambient(vec3(0.,1.,0.))+uSunCol*.16*(.6+.4*(-vU.y*.0+dot(normalize(vec3(vU,.6)),vec3(0.,.7,.7)))); if(uNight>0.) L+=localLights(vW,vec3(0.,1.,0.))*.5; c*=L; c=applyFog(c,vW); gl_FragColor=vec4(c*a,a); }
 else if(T==1){ float n=vn(vec2(vU.x*2.2,vU.y*1.4-uTime*3.)+sd); a=smoothstep(1.,.0,r+(n-.5)*1.1)*vC.a; gl_FragColor=vec4(c*a*mix(5.,2.5,uNight),a*.12); }
 else if(T==2){ a=smoothstep(1.,.3,r)*vC.a; gl_FragColor=vec4(c*a*8.,0.); }
 else { float n=vn(vU*5.+sd); a=smoothstep(1.,.35,r+(n-.5)*.9)*vC.a; vec3 L=ambient(vec3(0.,1.,0.))*1.2+uSunCol*.2; c=applyFog(c*L,vW); gl_FragColor=vec4(c*a,a*.85); }
 ${OUT} }`;
export type PKind = 'smoke' | 'fire' | 'spark' | 'water'; const KI: Record<PKind, number> = { smoke: 0, fire: 1, spark: 2, water: 3 };
export interface POpt { v?: [number, number, number]; size?: number; grow?: number; life?: number; col?: [number, number, number]; a?: number; g?: number; drag?: number; stretch?: number; spin?: number }
export class Particles {
  mesh: THREE.Mesh; private n = 0; private P: Float32Array; private C: Float32Array; private K: Float32Array; private D: Float32Array; private a: THREE.InstancedBufferAttribute[]; private g: THREE.InstancedBufferGeometry;
  constructor(public cap = 1400) {
    const g = (this.g = new THREE.InstancedBufferGeometry()); g.setAttribute('position', new THREE.Float32BufferAttribute([-0.5, -0.5, 0, 0.5, -0.5, 0, 0.5, 0.5, 0, -0.5, 0.5, 0], 3)); g.setIndex([0, 1, 2, 0, 2, 3]); this.P = new Float32Array(cap * 4); this.C = new Float32Array(cap * 4); this.K = new Float32Array(cap * 4); /* sebesség xyz, élettartam, eltelt, növekedés, súly, lassulás, alfa, forgás */ this.D = new Float32Array(cap * 10); this.a = [this.P, this.C, this.K].map((b) => new THREE.InstancedBufferAttribute(b, 4).setUsage(THREE.DynamicDrawUsage)); g.setAttribute('iP', this.a[0]); g.setAttribute('iC', this.a[1]); g.setAttribute('iK', this.a[2]); g.instanceCount = 0;
    const m = worldMaterial('particle', vs, fs, {}, { transparent: true, depthWrite: false, lights: true, blending: THREE.CustomBlending, blendSrc: THREE.OneFactor, blendDst: THREE.OneMinusSrcAlphaFactor, blendEquation: THREE.AddEquation }); this.mesh = new THREE.Mesh(g, m); this.mesh.frustumCulled = false; this.mesh.renderOrder = 60; this.mesh.name = 'részecskék'; this.mesh.visible = false;
  }
  add(k: PKind, x: number, y: number, z: number, o: POpt = {}) { if (this.n >= this.cap) return; const i = this.n++, a = i * 4, d = i * 10, c = o.col ?? [1, 1, 1], v = o.v ?? [0, 0, 0]; this.P[a] = x; this.P[a + 1] = y; this.P[a + 2] = z; this.P[a + 3] = o.size ?? 0.5; this.C[a] = c[0]; this.C[a + 1] = c[1]; this.C[a + 2] = c[2]; this.C[a + 3] = 0; this.K[a] = KI[k]; this.K[a + 1] = Math.random() * 6.28; this.K[a + 2] = Math.random(); this.K[a + 3] = o.stretch ?? 1; this.D[d] = v[0]; this.D[d + 1] = v[1]; this.D[d + 2] = v[2]; this.D[d + 3] = o.life ?? 1; this.D[d + 4] = 0; this.D[d + 5] = o.grow ?? 0; this.D[d + 6] = o.g ?? 0; this.D[d + 7] = o.drag ?? 0.5; this.D[d + 8] = o.a ?? 0.5; this.D[d + 9] = (o.spin ?? 0.5) * (Math.random() - 0.5) * 2; }
  update(dt: number) {
    const { P, C, K, D } = this; for (let i = 0; i < this.n; i++) { const a = i * 4, d = i * 10; D[d + 4] += dt; const t = D[d + 4] / D[d + 3]; if (t >= 1) { const l = --this.n; if (l !== i) { P.copyWithin(a, l * 4, l * 4 + 4); C.copyWithin(a, l * 4, l * 4 + 4); K.copyWithin(a, l * 4, l * 4 + 4); D.copyWithin(d, l * 10, l * 10 + 10); } i--; continue; } const f = Math.exp(-D[d + 7] * dt); D[d] *= f; D[d + 1] = D[d + 1] * f - D[d + 6] * dt; D[d + 2] *= f; P[a] += D[d] * dt; P[a + 1] += D[d + 1] * dt; P[a + 2] += D[d + 2] * dt; P[a + 3] += D[d + 5] * dt; K[a + 1] += D[d + 9] * dt; C[a + 3] = D[d + 8] * Math.min(1, t * 9) * (1 - t) * (1 + t * 0.4); }
    this.g.instanceCount = this.n; this.mesh.visible = this.n > 0; if (this.n) for (const b of this.a) { b.clearUpdateRanges(); b.addUpdateRange(0, this.n * 4); b.needsUpdate = true; }
  }
  clear() { this.n = 0; this.g.instanceCount = 0; this.mesh.visible = false; }
}
