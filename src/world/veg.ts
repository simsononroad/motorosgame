// Növényzet: fagenerátor, közeli példányok, távoli táblák (impostor), fűcsomók.
import * as THREE from 'three';
import { COMMON, OUT, VSH } from './shaders';
import { U, worldMaterial } from './materials';
import { L } from './types';
import { hash2, rng, smooth, vnoise } from './noise';
import type { Chunk, ChunkManager } from './chunks';
import type { WorldData } from './worldData';

class TB { p: number[] = []; n: number[] = []; u: number[] = []; i: number[] = []; idx: number[] = [];
  v(x: number, y: number, z: number, nx: number, ny: number, nz: number, a: number, b: number, layer: number, ao: number, ph: number, fl: number) { const l = Math.hypot(nx, ny, nz) || 1; this.p.push(x, y, z); this.n.push((nx / l) * 127, (ny / l) * 127, (nz / l) * 127, 0); this.u.push(a, b); this.i.push(layer, ao * 255, ph * 255, fl * 255); return this.p.length / 3 - 1; }
  tube(a: number[], b: number[], r0: number, r1: number, seg: number, v0 = 0, ao = 0.8) { const d = [b[0] - a[0], b[1] - a[1], b[2] - a[2]], l = Math.hypot(d[0], d[1], d[2]) || 1, w = d.map((q) => q / l), s0 = Math.abs(w[1]) > 0.9 ? [1, 0, 0] : [0, 1, 0]; let s = [w[1] * s0[2] - w[2] * s0[1], w[2] * s0[0] - w[0] * s0[2], w[0] * s0[1] - w[1] * s0[0]]; const q = Math.hypot(s[0], s[1], s[2]); s = s.map((k) => k / q); const t = [w[1] * s[2] - w[2] * s[1], w[2] * s[0] - w[0] * s[2], w[0] * s[1] - w[1] * s[0]], st = this.p.length / 3; for (const [c, r, vv] of [[a, r0, v0], [b, r1, v0 + l * 0.5]] as [number[], number, number][]) for (let k = 0; k <= seg; k++) { const an = (k / seg) * 6.2832, ca = Math.cos(an), sa = Math.sin(an), n = [0, 1, 2].map((e) => s[e] * ca + t[e] * sa); this.v(c[0] + n[0] * r, c[1] + n[1] * r, c[2] + n[2] * r, n[0], n[1], n[2], (k / seg) * Math.max(1, Math.round(r0 * 5)), vv, L.x_bark, ao, 0, 0); } for (let k = 0; k < seg; k++) { const e = st + k, f = e + seg + 1; this.idx.push(e, e + 1, f + 1, e, f + 1, f); } }
  geo() { const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(this.p), 3)); g.setAttribute('normal', new THREE.BufferAttribute(new Int8Array(this.n), 4, true)); g.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(this.u), 2)); g.setAttribute('info', new THREE.BufferAttribute(new Uint8Array(this.i.map((v) => Math.max(0, Math.min(255, v)))), 4)); g.setIndex(this.idx); return g; } }
interface TS { h: number; tr: number; cy: number; rx: number; ry: number; cards: number; cs: number; layer: number; clear: number; limbs: number; lump: number; seed: number; conifer?: boolean }
const T: Record<number, TS> = {
  2: { h: 11.5, tr: 0.2, cy: 7, rx: 3.7, ry: 4.2, cards: 330, cs: 1.5, layer: L.l_broad, clear: 2.3, limbs: 9, lump: 0.42, seed: 3 }, 3: { h: 14, tr: 0.21, cy: 7, rx: 2.9, ry: 6, cards: 150, cs: 1, layer: L.l_conifer, clear: 1.1, limbs: 0, lump: 0, seed: 7, conifer: true },
  4: { h: 2.2, tr: 0.04, cy: 1.05, rx: 1.25, ry: 1.1, cards: 90, cs: 0.95, layer: L.l_bush, clear: 0.1, limbs: 5, lump: 0.4, seed: 11 }, 19: { h: 1, tr: 0.03, cy: 0.5, rx: 0.48, ry: 0.46, cards: 70, cs: 0.42, layer: L.l_bush, clear: 0.05, limbs: 3, lump: 0, seed: 13 },
  20: { h: 5.2, tr: 0.1, cy: 3.5, rx: 1.75, ry: 1.75, cards: 190, cs: 0.95, layer: L.l_plum, clear: 1.7, limbs: 7, lump: 0.25, seed: 17 }, 36: { h: 21, tr: 0.27, cy: 11.4, rx: 1.75, ry: 9.8, cards: 330, cs: 1.45, layer: L.l_birch, clear: 1.5, limbs: 14, lump: 0.25, seed: 19 },
  37: { h: 12.5, tr: 0.13, cy: 7.6, rx: 2.5, ry: 4.7, cards: 230, cs: 1.35, layer: L.l_birch, clear: 2.6, limbs: 10, lump: 0.45, seed: 23 }, 42: { h: 13, tr: 0.3, cy: 7.9, rx: 4.6, ry: 5, cards: 350, cs: 1.8, layer: L.l_chestnut, clear: 2.5, limbs: 10, lump: 0.3, seed: 29 } };
export const TREES = Object.keys(T).map(Number);
export { T as TREE_SPEC, build as treeGeo };
function build(s: TS, lod: number, seed = 0): THREE.BufferGeometry {
  const b = new TB(), r = rng(s.seed * 991 + seed * 77), n = lod ? Math.round(s.cards / 5.2) : s.cards, k = lod ? 2.05 : 1, seg = lod ? 4 : 8, bend = (r() - 0.5) * s.h * 0.03; const top = s.conifer ? s.h : s.cy + s.ry * 0.45;
  const tp = (t: number) => [bend * Math.sin(t * 3), t * top, bend * Math.sin(t * 4 + 1)]; const ts = lod ? 2 : 5; for (let i = 0; i < ts; i++) { const f = (t: number) => s.tr * (t === 0 ? 1.45 : 1 - t * 0.82); b.tube(tp(i / ts), tp((i + 1) / ts), f(i / ts), f((i + 1) / ts), seg, i * top * 0.5 / ts); }
  if (s.conifer) { // spirálban álló, lekonyuló ágak, több síkkal, hogy ne tányéros legyen
    const nb = lod ? 62 : 200; for (let i = 0; i < nb; i++) { const t = Math.pow((i + r() * 0.9) / nb, 0.86), y = s.clear + (s.h - s.clear - 0.15) * t, R = s.rx * Math.pow(1 - t, 0.78) * (0.84 + 0.3 * r()) + 0.22, a = i * 2.39996 + r() * 0.5, len = R, dr = -0.5 + t * 0.95 - 0.18 * r(), w = len * (lod ? 0.62 : 0.44) + 0.12, ca = Math.cos(a), sa = Math.sin(a), ph = r();
      for (const roll of lod ? [0.5] : [0.62, -0.62]) { const id: number[] = []; for (const [u, v] of [[0, 0], [1, 0], [1, 1], [0, 1]]) { const o = u * len, q = (v - 0.5) * 2 * w, qy = -Math.abs(q) * 0.25 + q * roll; id.push(b.v(ca * o - sa * q * 0.85, y + o * dr - u * u * len * 0.16 + qy, sa * o + ca * q * 0.85, ca * (0.35 + 0.6 * u) - sa * q * 0.2, 0.62, sa * (0.35 + 0.6 * u) + ca * q * 0.2, u, 1 - v, s.layer, 0.42 + 0.58 * u, ph, u)); } b.idx.push(id[0], id[1], id[2], id[0], id[2], id[3]); } }
    return b.geo(); }
  const lump = (d: number[]) => 1 - s.lump + s.lump * 1.7 * vnoise(d[0] * 1.9 + s.seed + d[1] * 1.3, d[2] * 1.9 - d[1] * 1.7, s.seed + seed);
  for (let i = 0; i < s.limbs; i++) { const a = (i * 2.4 + r()) % 6.283, el = -0.15 + 1.2 * (i / s.limbs), d = [Math.cos(a) * Math.cos(el), Math.sin(el), Math.sin(a) * Math.cos(el)], q = lump(d) * 0.8, e = [d[0] * s.rx * q, s.cy + d[1] * s.ry * q, d[2] * s.rx * q], y0 = Math.min(top * 0.95, s.clear + (s.cy + s.ry * 0.2 - s.clear) * Math.max(0, i / s.limbs * 0.9)), o = tp(y0 / top), m = [o[0] + (e[0] - o[0]) * 0.45, o[1] + (e[1] - o[1]) * 0.35, o[2] + (e[2] - o[2]) * 0.45], rr = s.tr * 0.42 * (1 - (i / s.limbs) * 0.45); b.tube(o, m, rr, rr * 0.62, lod ? 3 : 5, 0, 0.6); b.tube(m, e, rr * 0.62, rr * 0.16, lod ? 3 : 5, 1, 0.55); if (!lod) for (let g = 0; g < 2; g++) { const a2 = r() * 6.28, f = [m[0] + (e[0] - m[0]) * 0.3 + Math.cos(a2) * s.rx * 0.34, m[1] + s.ry * (0.1 + 0.3 * r()), m[2] + (e[2] - m[2]) * 0.3 + Math.sin(a2) * s.rx * 0.34]; b.tube(m, f, rr * 0.4, rr * 0.1, 4, 1, 0.55); } }
  for (let i = 0; i < n; i++) {
    const y = 1 - (2 * (i + 0.5)) / n, a = i * 2.39996 + r() * 0.8, c = Math.sqrt(1 - y * y), d = [Math.cos(a) * c, y, Math.sin(a) * c], q = lump(d), rad = q * (0.52 + 0.48 * Math.sqrt(r())), P = [d[0] * s.rx * rad, s.cy + d[1] * s.ry * rad * (d[1] < 0 ? 0.86 : 1), d[2] * s.rx * rad]; if (P[1] < s.clear * 0.75 && s.clear > 1) continue;
    let N = [d[0] * 0.8 + (r() - 0.5) * 1.3, d[1] * 0.8 + (r() - 0.5) * 1.1 + 0.15, d[2] * 0.8 + (r() - 0.5) * 1.3]; const nl = Math.hypot(...(N as [number, number, number])); N = N.map((v) => v / nl); const h = Math.abs(N[1]) > 0.95 ? [1, 0, 0] : [0, 1, 0]; let A = [h[1] * N[2] - h[2] * N[1], h[2] * N[0] - h[0] * N[2], h[0] * N[1] - h[1] * N[0]]; const al = Math.hypot(...(A as [number, number, number])); A = A.map((v) => v / al); const Bv = [N[1] * A[2] - N[2] * A[1], N[2] * A[0] - N[0] * A[2], N[0] * A[1] - N[1] * A[0]], ro = (r() - 0.5) * 2.2, cr = Math.cos(ro), sr = Math.sin(ro), sz = s.cs * k * (0.78 + 0.5 * r()) * 0.5, ph = r(), ao = (0.36 + 0.64 * smooth(0.5, 0.98, rad / Math.max(q, 0.01))) * (0.74 + 0.26 * (d[1] * 0.5 + 0.5)); const id: number[] = [];
    for (const [u, v] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) { const x = u * cr - v * sr, z = u * sr + v * cr, p = [0, 1, 2].map((e) => P[e] + (A[e] * x + Bv[e] * z) * sz), o = [p[0] / s.rx, (p[1] - s.cy) / s.ry, p[2] / s.rx]; id.push(b.v(p[0], p[1], p[2], o[0] + N[0] * 0.25, o[1] + N[1] * 0.25 + 0.12, o[2] + N[2] * 0.25, (u + 1) / 2, (1 - v) / 2, s.layer, ao, ph, 0.6)); }
    b.idx.push(id[0], id[1], id[2], id[0], id[2], id[3]);
  }
  return b.geo();
}
/** egy fűcsomó */
export function grassGeo() { const gg = new THREE.BufferGeometry(), gp: number[] = [], gu: number[] = [], gi: number[] = [], gr = rng(77); for (let i = 0; i < 11; i++) { const a = i * 1.9 + gr() * 1.2, k = 0.36 + 0.2 * gr(), c = Math.cos(a) * k * 0.5, q = Math.sin(a) * k * 0.5, rd = Math.sqrt((i + 0.5) / 11) * 0.58, an = i * 2.39996, x = Math.cos(an) * rd, z = Math.sin(an) * rd, h = 0.72 + 0.5 * gr(), ln = 0.22, lx = (gr() - 0.5) * ln, lz = (gr() - 0.5) * ln, v = gp.length / 3, u0 = gr(); gp.push(x - c, 0, z - q, x + c, 0, z + q, x + c + lx, h, z + q + lz, x - c + lx, h, z - q + lz); gu.push(u0, 1, u0 + k * 2.2, 1, u0 + k * 2.2, 0.02, u0, 0.02); gi.push(v, v + 1, v + 2, v, v + 2, v + 3); } gg.setAttribute('position', new THREE.BufferAttribute(new Float32Array(gp), 3)); gg.setAttribute('uv', new THREE.BufferAttribute(new Float32Array(gu), 2)); gg.setIndex(gi); return gg; }
/** szakadékba eső növény nem látszik */
const HOLE = /* glsl */ `uniform vec4 uHoleA[8], uHoleB[8]; uniform int uHoleN; bool inHole(vec3 B){ for(int i=0;i<uHoleN;i++){ vec2 d=B.xz-uHoleA[i].xy; vec2 l=vec2(d.x*uHoleA[i].z+d.y*uHoleA[i].w,-d.x*uHoleA[i].w+d.y*uHoleA[i].z); if(abs(l.x)<uHoleB[i].x+.35&&abs(l.y)<uHoleB[i].y+.35&&B.y>uHoleB[i].z-uHoleB[i].w&&B.y<uHoleB[i].z+4.) return true; } return false; }
`;
const WIND = /* glsl */ `uniform vec3 uWind; vec3 wind(vec3 p, vec3 o, float ph, float fl, float s){ float t=uTime*(1.2+ph*.6); float h=p.y; float sw=sin(uTime*.9+o.x*.07+o.z*.05)*.6+sin(uTime*2.1+o.x*.13)*.25; p.xz+=uWind.xy*(sw+.7)*h*h*.0011*uWind.z; p+=vec3(sin(t*3.1+ph*40.),sin(t*2.3+ph*70.)*.6,cos(t*2.7+ph*55.))*fl*.035*uWind.z; return p; }`;
const treeV = /* glsl */ `uniform float uTime; attribute vec4 iP, iQ, info; varying vec2 vU; varying vec3 vW, vN; varying vec4 vF; ${VSH} ${HOLE} ${WIND}
void main(){ vU=uv; float s=sin(iP.w),c=cos(iP.w); vec3 p=position,n=normal; p=wind(p,iP.xyz,info.z/255.,info.w/255.,iQ.x); p*=iQ.x*vec3(1.,.9+.2*iQ.z,1.); p=vec3(p.x*c+p.z*s,p.y,-p.x*s+p.z*c)+iP.xyz; vN=vec3(n.x*c+n.z*s,n.y,-n.x*s+n.z*c); vec4 w=modelMatrix*vec4(p,1.); vW=w.xyz; vF=vec4(info.x,info.y/255.,iQ.z,info.w/255.);
#ifndef DEPTH
 shadowCoords(vW+vN*.2,vN);
#endif
 gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.); if(uHoleN>0&&inHole((modelMatrix*vec4(iP.xyz,1.)).xyz)) gl_Position=vec4(2.,2.,2.,1.); }`;
const leafLit = /* glsl */ `vec3 leafLit(vec3 alb, vec3 N, vec3 V, vec3 W, float ao, float sh, float tr){ float nl=dot(N,uSunDir); float d=max(nl*.8+.2,0.); d=d*d*.55+d*.45; float back=max(-nl*.6+.35,0.)*tr*.55; float th=pow(max(dot(-V,uSunDir),0.),4.)*tr*.8; vec3 E=uSunCol*sh; vec3 o=alb*(E*.31831*(d+ (back+th)*vec3(1.05,1.15,.5))*(.45+.55*ao)+ambient(normalize(N+vec3(0.,.5,0.)))*(.3+.85*ao)+uSunCol*.018); vec3 H=normalize(V+uSunDir); o+=E*pow(max(dot(N,H),0.),18.)*.012*ao; if(uNight>0.) o+=alb*localLights(W,N); return o; }`;
const treeF = COMMON + leafLit + /* glsl */ `uniform sampler2DArray tC; varying vec2 vU; varying vec3 vW, vN; varying vec4 vF;
void main(){ vec4 c=texture(tC,vec3(vU,floor(vF.x+.5))); bool bark=vF.x>11.5; float a=c.a;
 float nd=length(uCam-vW), nf=smoothstep(2.2,6.,nd); // a kamera körül áttűnik a lomb

#ifdef HEDGE
 float hole=smoothstep(.6,.3,a); c.rgb=mix(c.rgb,vec3(.02,.035,.012),hole); a=1.;
#elif defined(A2C)
 a=clamp((a-.5)/max(fwidth(a),.001)+.5,0.,1.)*nf; if(a<.02) discard;
#else
 if(a<.5||(nd<6.&&fract(52.9829189*fract(dot(gl_FragCoord.xy,vec2(.06711056,.00583715))))>nf)) discard;
#endif
 vec3 alb=c.rgb*mix(vec3(.92,1.02,.8),vec3(1.42,1.3,1.),vF.z); vec3 N=normalize(vN); vec3 dv=uCam-vW; vec3 V=normalize(dv);
#ifdef UNLIT
 if(bark) alb=c.rgb*1.1; else if(int(vF.x+.5)==5) alb*=vec3(2.2,1.95,1.7); gl_FragColor=vec4(sqrt(clamp(alb*mix(vF.y,1.,.35),0.,1.)),1.); return;
#endif
 if(int(vF.x+.5)==5) alb*=vec3(2.2,1.95,1.7); else alb*=1.1; if(bark) { alb=c.rgb*1.1; if(vF.w>.5) alb=vec3(.7); } float sh=sunVis(); vec3 o=bark?lit(alb,N,V,vW,.95,.02,vF.y,sh):leafLit(alb,N,V,vW,vF.y,sh,1.); o=applyFog(o,vW); gl_FragColor=vec4(o,a); ${OUT} }`;
/** fánként egy nap felé fordított lombkép veti az árnyékot; a felső része a fénysugár mentén hátrébb csúszik, így a korona eleje nem kerül árnyékba, a földön viszont ugyanoda esik */
const shV = /* glsl */ `uniform vec3 uSunDir; ${HOLE} attribute vec4 iP, iQ; varying vec2 vU; varying float vJ; void main(){ vec2 d=normalize(uSunDir.xz+vec2(1e-4,0.)); vec3 r=vec3(d.y,0.,-d.x); vU=iP.w>3.1416?vec2(1.-uv.x,uv.y):uv; vJ=iQ.y; float sz=iQ.x; vec4 w=modelMatrix*vec4(iP.xyz,1.); w.xyz+=r*position.x*sz+vec3(0.,position.y*sz*(.9+.2*iQ.z),0.)-uSunDir*sz*.3*smoothstep(.03,.4,position.y); gl_Position=projectionMatrix*viewMatrix*w; if(uHoleN>0&&inHole((modelMatrix*vec4(iP.xyz,1.)).xyz)) gl_Position=vec4(2.,2.,2.,1.); }`;
const shF = /* glsl */ `uniform sampler2D tB; uniform float uCols; varying vec2 vU; varying float vJ; void main(){ if(texture(tB,vec2((vJ+clamp(vU.x,.01,.99))/uCols,vU.y)).a<.5) discard; gl_FragColor=vec4(1.); }`;
const depthF = /* glsl */ `precision highp sampler2DArray; uniform sampler2DArray tC; varying vec2 vU; varying vec4 vF; void main(){ if(texture(tC,vec3(vU,floor(vF.x+.5))).a<.5) discard; gl_FragColor=vec4(1.); }`;
const bbV = /* glsl */ `${HOLE} uniform vec3 uListC; uniform float uListR; attribute vec4 iP, iQ; varying vec2 vU; varying vec3 vW, vN; varying vec4 vF; void main(){ vec4 w=modelMatrix*vec4(iP.xyz,1.); vec2 d=cameraPosition.xz-w.xz; float dl=length(d); d/=max(dl,.01); vec3 r=vec3(d.y,0.,-d.x); if(iP.w>3.1416) vU=vec2(1.-uv.x,uv.y); else vU=uv; float on=step(uListR,distance(w.xz,uListC.xz)); float sz=iQ.x*iQ.y*on; vec3 o=r*position.x*sz+vec3(0.,position.y*sz*(.9+.2*iQ.z),0.); w.xyz+=o; vW=w.xyz; vec2 q=vec2(position.x*2.,(position.y-.55)*2.); vN=normalize(r*q.x+vec3(0.,q.y+.35,0.)+vec3(d.x,0.,d.y)*.7); vF=vec4(iQ.w,clamp(position.y*1.3+.25,0.,1.),iQ.z,0.); gl_Position=projectionMatrix*viewMatrix*w; if(uHoleN>0&&inHole((modelMatrix*vec4(iP.xyz,1.)).xyz)) gl_Position=vec4(2.,2.,2.,1.); }`;
const bbF = COMMON.replace('#include <shadowmap_pars_fragment>', '') + '\n' + leafLit + /* glsl */ `uniform sampler2D tB; uniform float uCols; varying vec2 vU; varying vec3 vW, vN; varying vec4 vF; void main(){ vec4 c=texture(tB,vec2((vF.x+clamp(vU.x,.01,.99))/uCols,vU.y)); vec2 g=fwidth(vU)*256.; float bias=1.+.22*clamp(log2(max(max(g.x,g.y),1.)),0.,4.); if(c.a*bias<.5) discard; vec3 alb=c.rgb*c.rgb/max(c.a*c.a,.2)*mix(vec3(.92,1.02,.8),vec3(1.42,1.3,1.),vF.z); vec3 V=normalize(uCam-vW); vec3 o=leafLit(alb,normalize(vN),V,vW,vF.y*.85+.1,1.,.6); o=applyFog(o,vW); gl_FragColor=vec4(o,1.); ${OUT} }`;
const grassV = /* glsl */ `uniform float uTime; uniform vec3 uCam; uniform float uGR; attribute vec4 iP, iQ; varying vec2 vU; varying vec3 vW, vN; varying vec4 vF; ${VSH} ${HOLE} uniform vec3 uWind; void main(){ vU=uv; vU.x*=clamp(iQ.x*.42/iQ.y,1.,4.); float s=sin(iP.w),c=cos(iP.w); vec3 p=position*vec3(iQ.x,iQ.y,iQ.x); p=vec3(p.x*c+p.z*s,p.y,-p.x*s+p.z*c); float d=distance((modelMatrix*vec4(iP.xyz,1.)).xz,uCam.xz); float k=smoothstep(uGR,uGR*.72,d+iQ.z*uGR*.25); p.y*=k; float g=sin(uTime*1.7+iP.x*.31+iP.z*.23)*.5+sin(uTime*3.3+iP.x*.9)*.25+.35; p.xz+=uWind.xy*uWind.z*g*p.y*p.y*.32; p+=iP.xyz; vec4 w=modelMatrix*vec4(p,1.); vW=w.xyz; vN=vec3(0.,1.,0.); vF=vec4(iQ.w,mix(.5,1.,uv.y>.5?0.:1.),iQ.z,k); shadowCoords(vW+vec3(0.,.1,0.),vN); gl_Position=projectionMatrix*modelViewMatrix*vec4(p,1.); if(uHoleN>0&&inHole((modelMatrix*vec4(iP.xyz,1.)).xyz)) gl_Position=vec4(2.,2.,2.,1.); }`;
const grassF = COMMON + leafLit + /* glsl */ `uniform sampler2DArray tC; varying vec2 vU; varying vec3 vW, vN; varying vec4 vF; void main(){ if(vF.w<.02) discard; vec4 c=texture(tC,vec3(vU,floor(vF.x+.1))); float a=c.a;
#ifdef A2C
 a=clamp((a-.5)/max(fwidth(a),.001)+.5,0.,1.); if(a<.02) discard;
#else
 if(a<.5) discard;
#endif
 vec3 alb=c.rgb*mix(.95,1.3,vF.z); float ao=vF.y; if(fract(vF.x+.05)>.2){ alb*=mix(vec3(1.5,1.32,1.25),vec3(1.12,1.08,.92),vn(vW.xz*.4)); ao=.75+.25*vF.y; } vec3 V=normalize(uCam-vW); vec3 o=leafLit(alb,vec3(0.,1.,0.),V,vW,ao,sunVis(),.8); o=applyFog(o,vW); gl_FragColor=vec4(o,a); ${OUT} }`;
const hedgeV = /* glsl */ `attribute vec4 info, tint; varying vec2 vU; varying vec3 vW, vN; varying vec4 vF; ${VSH} void main(){ vU=uv*vec2(.8,.8); vec4 w=modelMatrix*vec4(position,1.); vW=w.xyz; vN=normal; vF=vec4(6.,tint.a,fract(w.x*.013+w.z*.017),0.);
#ifndef DEPTH
 shadowCoords(vW,vN);
#endif
 gl_Position=projectionMatrix*viewMatrix*w; }`;
interface Pool { mesh: THREE.Mesh; g: THREE.InstancedBufferGeometry; a: THREE.InstancedBufferAttribute; b: THREE.InstancedBufferAttribute; cap: number; n: number }
export function makePool(geo: THREE.BufferGeometry, mat: THREE.Material, depth: THREE.Material | null, cap = 64): Pool {
  const g = new THREE.InstancedBufferGeometry(); g.index = geo.index; for (const [k, v] of Object.entries(geo.attributes)) g.setAttribute(k, v as any); const a = new THREE.InstancedBufferAttribute(new Float32Array(cap * 4), 4), b = new THREE.InstancedBufferAttribute(new Float32Array(cap * 4), 4); a.setUsage(THREE.DynamicDrawUsage); b.setUsage(THREE.DynamicDrawUsage); g.setAttribute('iP', a); g.setAttribute('iQ', b); g.instanceCount = 0; const mesh = new THREE.Mesh(g, mat); mesh.frustumCulled = false; mesh.receiveShadow = true; if (depth) { mesh.castShadow = true; mesh.customDepthMaterial = depth; } return { mesh, g, a, b, cap, n: 0 };
}
export function poolAdd(p: Pool, x: number, y: number, z: number, yaw: number, s: number, q1: number, q2: number, q3: number) {
  if (p.n >= p.cap) { p.cap *= 2; const f = (o: THREE.InstancedBufferAttribute) => { const n = new THREE.InstancedBufferAttribute(new Float32Array(p.cap * 4), 4); n.setUsage(THREE.DynamicDrawUsage); (n.array as Float32Array).set(o.array as Float32Array); return n; }; p.a = f(p.a); p.b = f(p.b); p.g.setAttribute('iP', p.a); p.g.setAttribute('iQ', p.b); }
  const i = p.n++ * 4, A = p.a.array as Float32Array, B = p.b.array as Float32Array; A[i] = x; A[i + 1] = y; A[i + 2] = z; A[i + 3] = yaw; B[i] = s; B[i + 1] = q1; B[i + 2] = q2; B[i + 3] = q3;
}
export function poolEnd(p: Pool) { p.g.instanceCount = p.n; p.mesh.visible = p.n > 0; if (p.n) for (const a of [p.a, p.b]) { a.clearUpdateRanges(); a.addUpdateRange(0, p.n * 4); a.needsUpdate = true; } }
export class Vegetation {
  group = new THREE.Group(); near = new Map<number, [Pool, Pool]>(); d0 = 30; d1 = 115; /** ennyi fa lehet egyszerre térbeli */ maxNear = 420; private d1c = 115; grassR = 46; density = 1.3; bbMat: THREE.ShaderMaterial; mats: THREE.ShaderMaterial[] = []; hedge: THREE.ShaderMaterial; private bbGeo: THREE.BufferGeometry; private listC = { value: new THREE.Vector3(1e9, 0, 1e9) }; private listR = { value: 115 }; private grass: Pool; private shade: Pool; private tiles = new Map<string, Float32Array>(); private list: Float32Array[] = []; private nl = new Float32Array(7 * 4096); private nn = 0; private dirty = true; private gKey = ''; private gr = { value: 46 }; col: { value: THREE.Texture };
  private fr = new THREE.Frustum(); private pm = new THREE.Matrix4(); private sp = new THREE.Sphere();
  constructor(public w: WorldData, leaf: THREE.Texture, r: THREE.WebGLRenderer, public a2c: boolean) {
    const tC = (this.col = { value: leaf }), o = { side: THREE.DoubleSide }, D = { A2C: 1 } as any; const tm = worldMaterial('tree', treeV, treeF, { tC }, { ...o, defines: { ...D } }), dm = worldMaterial('treeDepth', treeV, depthF, { tC }, { ...o, defines: { DEPTH: 1 }, lights: false }); tm.alphaToCoverage = true; this.mats.push(tm);
    this.hedge = worldMaterial('hedge', hedgeV, treeF, { tC }, { ...o, defines: { HEDGE: 1 } });
    for (const k of TREES) { const p0 = makePool(build(T[k], 0), tm, dm), p1 = makePool(build(T[k], 1), tm, dm, 256); this.near.set(k, [p0, p1]); this.group.add(p0.mesh, p1.mesh); }
    const q = new THREE.BufferGeometry(); q.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-0.5, 0, 0, 0.5, 0, 0, 0.5, 1, 0, -0.5, 1, 0]), 3)); q.setAttribute('uv', new THREE.BufferAttribute(new Float32Array([0, 0, 1, 0, 1, 1, 0, 1]), 2)); q.setIndex([0, 1, 2, 0, 2, 3]); this.bbGeo = q;
    this.bbMat = worldMaterial('treeFar', bbV, bbF, { tB: { value: this.impostors(r, tC) }, uCols: { value: TREES.length }, uListC: this.listC, uListR: this.listR }, { side: THREE.DoubleSide, defines: { NOSH: 1 } });
    for (const v of this.near.values()) for (const p of v) p.mesh.castShadow = false;
    { const sd = worldMaterial('treeShadow', shV, shF, { tB: this.bbMat.uniforms.tB, uCols: this.bbMat.uniforms.uCols }, { side: THREE.DoubleSide, lights: false }), no = new THREE.ShaderMaterial({ name: 'csakárnyék', vertexShader: 'void main(){ gl_Position=vec4(2.,2.,2.,1.); }', fragmentShader: 'void main(){ gl_FragColor=vec4(0.); }', colorWrite: false, depthWrite: false, side: THREE.DoubleSide }); this.shade = makePool(q, no, sd, 512); this.shade.mesh.receiveShadow = false; this.group.add(this.shade.mesh); }
    const gg = grassGeo();
    const gm = worldMaterial('grass', grassV, grassF, { tC, uGR: this.gr }, { ...o, defines: { ...D } }); gm.alphaToCoverage = true; this.mats.push(gm); this.grass = makePool(gg, gm, null, 8192); this.group.add(this.grass.mesh);
  }
  setA2C(on: boolean) { for (const m of this.mats) { if (on) m.defines.A2C = 1; else delete m.defines.A2C; m.alphaToCoverage = on; m.needsUpdate = true; } }
  /** távoli fatáblák előre kirajzolása */
  private impostors(r: THREE.WebGLRenderer, tC: any) {
    const S = 256, n = TREES.length, rt = new THREE.WebGLRenderTarget(S * n, S, { generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter, magFilter: THREE.LinearFilter }), sc = new THREE.Scene(), m = worldMaterial('treeBake', treeV, treeF, { tC }, { side: THREE.DoubleSide, defines: { UNLIT: 1, DEPTH: 1, NOSH: 1 }, lights: true }); m.fragmentShader = m.fragmentShader.replace('#include <shadowmap_pars_fragment>', '');
    const old = r.getRenderTarget(), cc = new THREE.Color(); r.getClearColor(cc); const ca = r.getClearAlpha(); r.setClearColor(0x000000, 0); r.setRenderTarget(rt); r.clear(); const ac = r.autoClear; r.autoClear = false;
    TREES.forEach((k, i) => { const s = Math.max(T[k].h, T[k].rx * 2.3) * 1.04, cam = new THREE.OrthographicCamera(-s / 2, s / 2, s, 0, 0.1, 100); cam.position.set(0, 0, 50); cam.updateMatrixWorld(); const p = makePool(build(T[k], 0), m, null, 1); poolAdd(p, 0, 0, 0, 0.4, 1, 0, 0.5, 0); poolEnd(p); sc.clear(); sc.add(p.mesh); rt.viewport.set(i * S, 0, S, S); rt.scissor.set(i * S, 0, S, S); r.setRenderTarget(rt); r.render(sc, cam); }); r.autoClear = ac; r.setRenderTarget(old); r.setClearColor(cc, ca); return rt.texture;
  }
  size(k: number) { return Math.max(T[k].h, T[k].rx * 2.3) * 1.04; }
  onChunk(c: Chunk) {
    this.dirty = true; if (!c.inst) return; const I = c.inst, P: number[] = [], Q: number[] = []; for (let i = 0; i < I.length; i += 7) { const j = TREES.indexOf(I[i + 6]); if (j < 0 || I[i + 6] === 19) continue; P.push(I[i] - c.ox, I[i + 1], I[i + 2] - c.oz, I[i + 3] % 6.2832); Q.push(I[i + 4], this.size(I[i + 6]), I[i + 5], j); }
    if (P.length) { const g = new THREE.InstancedBufferGeometry(); g.index = this.bbGeo.index; g.setAttribute('position', this.bbGeo.getAttribute('position')); g.setAttribute('uv', this.bbGeo.getAttribute('uv')); g.setAttribute('iP', new THREE.InstancedBufferAttribute(new Float32Array(P), 4)); g.setAttribute('iQ', new THREE.InstancedBufferAttribute(new Float32Array(Q), 4)); g.instanceCount = P.length / 4; let y0 = 1e9, y1 = -1e9; for (let i = 1; i < P.length; i += 4) { y0 = Math.min(y0, P[i]); y1 = Math.max(y1, P[i]); } g.boundingSphere = new THREE.Sphere(new THREE.Vector3(128, (y0 + y1) / 2 + 8, 128), 190 + (y1 - y0) / 2); const m = new THREE.Mesh(g, this.bbMat); m.renderOrder = 600; m.matrixAutoUpdate = false; m.name = 'bb'; c.g.add(m); m.updateMatrixWorld(true); }
  }
  onDrop() { this.dirty = true; }
  private tile(cm: ChunkManager, tx: number, tz: number): Float32Array | null {
    const x0 = tx * 8, z0 = tz * 8, c = cm.at(x0 + 4, z0 + 4); if (!c || c.lod !== 0 || !c.col || !c.extra?.mask) return null; const n = Math.round(64 * this.density), o: number[] = [], H = c.col.pos, M = c.extra.mask as Uint8Array;
    for (let i = 0; i < n; i++) { const a = hash2(tx * 131 + i, tz, 41), b = hash2(tx, tz * 157 + i, 42), h = hash2(tx + i * 7, tz - i * 3, 43), x = x0 + a * 8, z = z0 + b * 8, lx = x - c.ox, lz = z - c.oz; if (lx < 0 || lz < 0 || lx >= 256 || lz >= 256) continue; const mk = M[(lz | 0) * 256 + (lx | 0)]; if (mk === 1 || mk === 2) continue;
      const gx = Math.min(63, (lx / 4) | 0), gz = Math.min(63, (lz / 4) | 0), fx = lx / 4 - gx, fz = lz / 4 - gz, q = gz * 65 + gx, h0 = H[q * 3 + 1], h1 = H[(q + 1) * 3 + 1], h2 = H[(q + 65) * 3 + 1], h3 = H[(q + 66) * 3 + 1], y = ((gx + gz) & 1) ? (fx + fz < 1 ? h0 + (h1 - h0) * fx + (h2 - h0) * fz : h3 + (h2 - h3) * (1 - fx) + (h1 - h3) * (1 - fz)) : (fz > fx ? h0 + (h2 - h0) * fz + (h3 - h2) * fx : h0 + (h1 - h0) * fx + (h3 - h1) * fz);
      let lu = this.w.landuse(x, z); if (mk === 3 && lu >= 16) lu = 1; let ly: number = L.l_grass, w = 1.05, ht = 0.3;
      if (lu === 0 || lu === 3 || lu === 10) { ht = 0.07 + 0.06 * h; w = 0.62; if (h > 0.965) { ly = L.l_meadow; ht = 0.2; w = 0.7; } else ly += 0.3; } else if (lu === 8) { ht = 0.055; w = 0.6; ly += 0.3; } else if (lu === 1 || lu === 9 || lu === 11) { ly = h < 0.6 ? L.l_meadow : L.l_grass; ht = 0.26 + 0.34 * h; w = 1.15; } else if (lu === 2) { if (h < 0.7) continue; ht = 0.24; } else if (lu === 4 || lu === 5 || lu === 6) { if (h < 0.82) continue; ht = 0.16; w = 0.8; } else if (lu === 7) ht = 0.28; else if (lu === 16) { ly = L.l_wheat; ht = 0.86; w = 1.25; } else if (lu === 21) { if (h < 0.35) continue; ly = L.l_corn; ht = 2; w = 1.7; } else if (lu === 18 || lu === 22) { if (h < 0.93) continue; ht = 0.16; w = 0.7; } else if (lu === 19) { ly = L.l_flowers; ht = 0.7; w = 1.2; } else if (lu >= 16) { ht = 0.34; w = 1.2; }
      o.push(x, y - (ht > 0.15 ? 0.07 : 0.02), z, a * 6.28, w * (0.8 + 0.5 * h), ht * (0.75 + 0.5 * b), h, ly); }
    return new Float32Array(o);
  }
  private shR = 200; private col3 = new Map(TREES.map((k, i) => [k, i]));
  private rings = new Map<number, [number, number][]>();
  /** csempék a nézőtől kifelé haladva */
  private ring(R: number) { let r = this.rings.get(R); if (!r) { r = []; for (let j = -R; j <= R; j++) for (let i = -R; i <= R; i++) if (i * i + j * j <= (R + 0.5) * (R + 0.5)) r.push([i, j]); r.sort((a, b) => a[0] * a[0] + a[1] * a[1] - b[0] * b[0] - b[1] * b[1]); this.rings.set(R, r); } return r; }
  update(cm: ChunkManager, cam: THREE.PerspectiveCamera) {
    const p = cam.position, C = this.listC.value, o = this.group.position, ox = Math.floor(p.x / 256) * 256, oz = Math.floor(p.z / 256) * 256; o.set(ox, 0, oz); this.gr.value = this.grassR;
    if (this.dirty || Math.hypot(C.x - p.x, C.z - p.z) > 9) { this.dirty = false; C.copy(p); this.nn = 0; const R = this.d1; for (const c of cm.chunks.values()) { if (!c.inst || p.x < c.ox - R || p.x > c.ox + 256 + R || p.z < c.oz - R || p.z > c.oz + 256 + R) continue; const I = c.inst; for (let i = 0; i < I.length; i += 7) { const dx = I[i] - p.x, dz = I[i + 2] - p.z; if (dx * dx + dz * dz >= R * R || !this.near.has(I[i + 6])) continue; if (this.nn * 7 + 7 > this.nl.length) { const n = new Float32Array(this.nl.length * 2); n.set(this.nl); this.nl = n; } for (let q = 0; q < 7; q++) this.nl[this.nn * 7 + q] = I[i + q]; this.nn++; } } 
      { /* közelről távolra rendezve (a takart lomb így nem kerül árnyalásra); sűrű erdőben csak a legközelebbi fák térbeliek, a többi előre rajzolt kép */
        const n = this.nn, cap = this.maxNear, D = new Float32Array(n), O = new Uint32Array(n); for (let k = 0; k < n; k++) { D[k] = Math.hypot(this.nl[k * 7] - p.x, this.nl[k * 7 + 2] - p.z); O[k] = k; } O.sort((a, b) => D[a] - D[b]);
        this.d1c = n > cap ? Math.max(48, D[O[cap]]) : this.d1; const m = new Float32Array(this.nl.length); let c = 0; for (let k = 0; k < n && D[O[k]] < this.d1c; k++) m.set(this.nl.subarray(O[k] * 7, O[k] * 7 + 7), 7 * c++); this.nl = m; this.nn = c; this.listR.value = this.d1c; }
    }
    this.pm.multiplyMatrices(cam.projectionMatrix, cam.matrixWorldInverse); this.fr.setFromProjectionMatrix(this.pm, (cam as any).coordinateSystem, (cam as any).reversedDepth); for (const q of this.near.values()) { q[0].n = 0; q[1].n = 0; } this.shade.n = 0;
    const d0 = Math.min(this.d0, this.d1c * 0.3); const N = this.nl; for (let i = 0; i < this.nn * 7; i += 7) { const dx = N[i] - p.x, dz = N[i + 2] - p.z, d = dx * dx + dz * dz, k = N[i + 6], s = N[i + 4]; if (d < this.shR * this.shR) poolAdd(this.shade, N[i] - ox, N[i + 1], N[i + 2] - oz, N[i + 3] % 6.2832, s * this.size(k), this.col3.get(k)!, N[i + 5], 0); if (d > 45 * 45) { this.sp.center.set(N[i], N[i + 1] + 5 * s, N[i + 2]); this.sp.radius = 9 * s; if (!this.fr.intersectsSphere(this.sp)) continue; } poolAdd(this.near.get(k)![d < d0 * d0 ? 0 : 1], N[i] - ox, N[i + 1], N[i + 2] - oz, N[i + 3], s, 0, N[i + 5], 0); }
    for (const q of this.near.values()) { poolEnd(q[0]); poolEnd(q[1]); } poolEnd(this.shade);
    // fű 8 m-es csempékben
    const tx = Math.floor(p.x / 8), tz = Math.floor(p.z / 8), key = tx + ',' + tz + ',' + cm.stats.n + ',' + this.density + ',' + this.grassR; if (this.density > 0 && key !== this.gKey) { this.gKey = key; const R = Math.ceil(this.grassR / 8), G = this.grass; G.n = 0; if (this.tiles.size > 900) this.tiles.clear(); for (const [i, j] of this.ring(R)) { const k = tx + i + ',' + (tz + j) + ',' + this.density; let a = this.tiles.get(k); if (!a) { const b = this.tile(cm, tx + i, tz + j); if (!b) continue; this.tiles.set(k, (a = b)); } for (let q = 0; q < a.length; q += 8) poolAdd(G, a[q] - ox, a[q + 1], a[q + 2] - oz, a[q + 3], a[q + 4], a[q + 5], a[q + 6], a[q + 7]); } poolEnd(G); } else if (this.density <= 0) { this.grass.mesh.visible = false; }
  }
}
void U;
