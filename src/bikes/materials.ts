// Motoranyagok: egy közös "std" anyag csúcsonkénti szín/fémesség/érdesség értékekkel, külön fényezés, gumi, üveg, műszer.
import * as THREE from 'three';
import { patchShaderChunks } from '../render/chunks';
import { U } from '../world/materials';
/** egy motor saját, állítható értékei */
export interface BikeUniforms { uAcc: { value: THREE.Vector4[] }; uLights: { value: THREE.Vector4 }; uInd: { value: THREE.Vector2 }; uDirt: { value: number } }
export const bikeUniforms = (): BikeUniforms => ({ uAcc: { value: [0, 1, 2].map(() => new THREE.Vector4(0, 0, 0, 0)) }, uLights: { value: new THREE.Vector4(1, 0.35, 0, 0) }, uInd: { value: new THREE.Vector2() }, uDirt: { value: 0 } });
const NOISE = /* glsl */ `float bh(vec3 p){ p=fract(p*.3183+.1); p*=17.; return fract(p.x*p.y*p.z*(p.x+p.y+p.z)); } float bn(vec3 x){ vec3 i=floor(x),f=fract(x); f=f*f*(3.-2.*f); return mix(mix(mix(bh(i),bh(i+vec3(1,0,0)),f.x),mix(bh(i+vec3(0,1,0)),bh(i+vec3(1,1,0)),f.x),f.y),mix(mix(bh(i+vec3(0,0,1)),bh(i+vec3(1,0,1)),f.x),mix(bh(i+vec3(0,1,1)),bh(i+vec3(1,1,1)),f.x),f.y),f.z); }`;
/** std: color.rgb = sRGB alapszín, color.a = AO, mr = fémesség, érdesség, szemcse, különleges kód */
export function stdMaterial(u: BikeUniforms) {
  patchShaderChunks(); const m = new THREE.MeshStandardMaterial({ vertexColors: false, side: THREE.DoubleSide, metalness: 1, roughness: 1 }); m.name = 'bikeStd';
  m.onBeforeCompile = (s) => {
    Object.assign(s.uniforms, u, { uNight: U.uNight });
    s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec4 acol,amr; varying vec4 vC,vM; varying vec3 vL;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvC=acol; vM=amr; vL=position;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying vec4 vC,vM; varying vec3 vL; uniform vec4 uAcc[3]; uniform vec4 uLights; uniform vec2 uInd; uniform float uNight,uDirt; ${NOISE} vec3 emi;`)
      .replace('#include <map_fragment>', /* glsl */ `vec3 c=pow(vC.rgb,vec3(2.2)); int sp=int(vM.w*255.+.5); emi=vec3(0.); float gr=vM.z, dl=length(vViewPosition); float gn=0.;
        if(sp>=9&&sp<=11){ vec4 a=uAcc[sp-9]; c=mix(c,a.rgb,a.a); }
        if(gr>.02&&dl<5.){ gn=(bn(vL*900.)+.5*bn(vL*1900.))/1.5-.5; gn*=smoothstep(5.,1.,dl)*gr; c*=1.+gn*.55; }
        if(sp==7){ vec2 q=(abs(normalize(cross(dFdx(vL),dFdy(vL))).x)>.6?vL.zy:vL.zx)*260.; vec2 f=fract(q),i=floor(q); float tw=mod(i.x+i.y,2.)>.5?f.x:f.y; c=mix(vec3(.012),vec3(.05),tw*smoothstep(6.,1.5,dl)+.3*smoothstep(1.5,6.,dl)); }
        if(sp==1) emi=vec3(1.,.98,.93)*uLights.x*mix(1.6,16.,uNight); if(sp==6) emi=vec3(.92,.96,1.)*max(uLights.x,.0)*mix(3.,8.,uNight); if(sp==2) emi=vec3(1.,.03,.02)*uLights.y*3.; if(sp==3) emi=vec3(1.,.03,.02)*max(uLights.y*1.4,uLights.z*7.); if(sp==4) emi=vec3(1.,.38,.02)*uInd.x*7.; if(sp==5) emi=vec3(1.,.38,.02)*uInd.y*7.;
        if(uDirt>.001&&sp!=8){ float d=smoothstep(.62-.35*uDirt,1.,bn(vL*9.)*.6+bn(vL*37.)*.4+(.45-vL.y)*.35)*uDirt; c=mix(c,vec3(.16,.115,.07),d); gn=mix(gn,.2,d); }
        diffuseColor.rgb=c;`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor=clamp(vM.y+gn*.5,.04,1.);').replace('#include <metalnessmap_fragment>', 'float metalnessFactor=vM.x;')
      .replace('#include <emissivemap_fragment>', 'totalEmissiveRadiance+=emi;')
      .replace('#include <aomap_fragment>', 'float ambientOcclusion=vC.a; reflectedLight.indirectDiffuse*=ambientOcclusion*1.5; { float dNV=saturate(dot(geometryNormal,geometryViewDir)); reflectedLight.indirectSpecular*=saturate(pow(dNV+ambientOcclusion,exp2(-16.*material.roughness-1.))-1.+ambientOcclusion); } reflectedLight.directDiffuse*=mix(.55,1.,ambientOcclusion); reflectedLight.directSpecular*=smoothstep(0.,.5,ambientOcclusion);');
  }; m.customProgramCacheKey = () => 'bikeStd2'; return m;
}
const AOV = (s: any) => { s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec4 acol; varying float vAO; varying vec3 vL;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvAO=acol.a; vL=position;'); };
const AOF = 'float ambientOcclusion=vAO; reflectedLight.indirectDiffuse*=ambientOcclusion; { float dNV=saturate(dot(geometryNormal,geometryViewDir)); float so=saturate(pow(dNV+ambientOcclusion,exp2(-16.*material.roughness-1.))-1.+ambientOcclusion); reflectedLight.indirectSpecular*=so;\n#ifdef USE_CLEARCOAT\n clearcoatSpecularIndirect*=so;\n#endif\n }';
/** fényezés: livery textúra, lakkréteg, metál szemcse */
export function paintMaterial(map: THREE.Texture, u: BikeUniforms, o: { metal?: number; matt?: number } = {}) {
  patchShaderChunks(); const p = { uPm: { value: new THREE.Vector2(o.metal ?? 0, o.matt ?? 0) } }; const m = new THREE.MeshPhysicalMaterial({ map, side: THREE.DoubleSide, metalness: 0, roughness: 0.42, clearcoat: 1, clearcoatRoughness: 0.045 }); m.name = 'bikePaint'; m.userData.p = p;
  m.onBeforeCompile = (s) => { Object.assign(s.uniforms, u, p); AOV(s); s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying float vAO; varying vec3 vL; uniform vec2 uPm; uniform float uDirt; float dd; ${NOISE}`)
      .replace('#include <map_fragment>', '#include <map_fragment>\n diffuseColor.rgb*=.8; dd=0.; if(uDirt>.001){ dd=smoothstep(.66-.35*uDirt,1.,bn(vL*7.)*.6+bn(vL*31.)*.4+(.5-vL.y)*.4)*uDirt; diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.16,.115,.07),dd); }')
      .replace('#include <roughnessmap_fragment>', 'float fl=bn(vL*2600.); float roughnessFactor=clamp(mix(.42,.3,uPm.x)+uPm.x*(fl-.5)*.3+dd*.4,.05,1.);').replace('#include <metalnessmap_fragment>', 'float metalnessFactor=uPm.x*(.55+.35*fl);').replace('#include <aomap_fragment>', AOF)
      .replace('#include <lights_physical_fragment>', '#include <lights_physical_fragment>\n material.clearcoat*=(1.-uPm.y)*(1.-dd); '); }; m.customProgramCacheKey = () => 'bikePaint2'; return m;
}
export function simpleMaterial(name: string, o: THREE.MeshStandardMaterialParameters, u: BikeUniforms) { patchShaderChunks(); const m = new THREE.MeshStandardMaterial(o); m.name = name; m.onBeforeCompile = (s) => { Object.assign(s.uniforms, u); AOV(s); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vAO; varying vec3 vL;').replace('#include <aomap_fragment>', AOF); }; m.customProgramCacheKey = () => 'bikeS' + name; return m; }
/** hátranéző kamera képe a tükrökhöz (közös), és tükrönként a közép + félméret */
export const MIR = { uRear: { value: null as THREE.Texture | null }, uRearM: { value: new THREE.Matrix4() } };
export function mirrorMaterial(u: BikeUniforms) {
  patchShaderChunks(); const m = new THREE.MeshStandardMaterial({ color: 0xdfe5ea, roughness: 0.04, metalness: 1 }), c = { uMc: { value: [new THREE.Vector4(0.3, 1.2, 0.06, 0.04), new THREE.Vector4(-0.3, 1.2, 0.06, 0.04)] }, uMon: { value: 0 } }; m.name = 'mirror'; m.userData.mir = c;
  m.onBeforeCompile = (s) => { Object.assign(s.uniforms, u, MIR, c); AOV(s); s.fragmentShader = s.fragmentShader.replace('#include <common>', '#include <common>\nvarying float vAO; varying vec3 vL; uniform sampler2D uRear; uniform mat4 uRearM; uniform vec4 uMc[2]; uniform float uMon;').replace('#include <aomap_fragment>', AOF)
    .replace('#include <opaque_fragment>', 'if(uMon>.5){ vec4 K=vL.x>0.?uMc[0]:uMc[1]; vec2 e=(vL.xy-K.xy)/K.z; float sd=sign(K.x); vec3 d=vec3(e.x*.36+sd*.13,e.y*.36-.045,-1.); vec4 q=uRearM*vec4(d,0.); vec2 v=q.xy/q.w*.5+.5; float ed=smoothstep(1.,.86,max(abs(e.x),abs((vL.y-K.y)/K.w))); outgoingLight=texture2D(uRear,clamp(v,.002,.998)).rgb*vec3(.86,.9,.93)*mix(.55,1.,ed); }\n#include <opaque_fragment>'); }; m.customProgramCacheKey = () => 'bikeMirror2'; return m;
}
/** gumi: futófelület-mintázat eljárással */
export function tyreMaterial(style: string, u: BikeUniforms) {
  patchShaderChunks(); const m = new THREE.MeshStandardMaterial({ color: 0x343436, roughness: 0.92, metalness: 0 }); m.name = 'bikeTyre'; const k = ({ sport: 0, road: 1, dual: 2, knob: 3, classic: 4 } as any)[style] ?? 0;
  m.onBeforeCompile = (s) => { Object.assign(s.uniforms, u); AOV(s); s.vertexShader = s.vertexShader.replace('varying float vAO;', 'varying float vAO; varying vec2 vT; attribute vec2 auv;').replace('vAO=acol.a;', 'vAO=acol.a; vT=auv;');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying float vAO; varying vec3 vL; varying vec2 vT; uniform float uDirt; ${NOISE}\n float grv(vec2 p){ float x=p.x*2.-1.,a=abs(x),y=p.y; float g=0.;
      ${k === 0 ? 'float t=y*13.+(x>0.?.0:.5); float c=abs(fract(t-a*1.3)-.5); g=(1.-smoothstep(.035,.06,c))*step(.1,a)*step(a,.55); float c2=abs(fract(t*1.+a*.9+.35)-.5); g=max(g,(1.-smoothstep(.02,.04,c2))*step(.28,a)*step(a,.62));' : k === 1 || k === 4 ? 'g=1.-smoothstep(.012,.03,abs(a-.0)); g=max(g,1.-smoothstep(.012,.03,abs(a-.22))); float t=y*22.+(x>0.?.0:.5); float c=abs(fract(t+a*1.1)-.5); g=max(g,(1.-smoothstep(.05,.09,c))*step(.22,a)*step(a,.66));' : 'g=0.;'} return g; }`)
      .replace('#include <map_fragment>', `float gv=grv(vT); diffuseColor.rgb*=1.-gv*.75; float ed=smoothstep(.62,.74,abs(vT.x*2.-1.)); diffuseColor.rgb*=mix(1.12,.9,ed)*(.92+.16*bn(vL*300.)); if(uDirt>.001) diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.15,.11,.07),uDirt*.7*bn(vL*18.));`)
      .replace('#include <normal_fragment_maps>', 'vec3 gx=dFdx(-vViewPosition),gy=dFdy(-vViewPosition); float gh=-gv*.0025; vec3 r1=cross(gy,normal),r2=cross(normal,gx); float dt=dot(gx,r1); normal=normalize(abs(dt)*normal-sign(dt)*(dFdx(gh)*r1+dFdy(gh)*r2));').replace('#include <aomap_fragment>', AOF); }; m.customProgramCacheKey = () => 'bikeTyre' + k; return m;
}
/** ruha és sisak: textúra, szövet-szemcse; uHide: első személyben a sisak és a gallér elrejtve */
export function riderMaterial(map: THREE.Texture, u: BikeUniforms) {
  patchShaderChunks(); const m = new THREE.MeshStandardMaterial({ map, roughness: 1, metalness: 1 }); m.name = 'rider'; const h = { uHide: { value: 0 } }; m.userData.hide = h.uHide;
  m.onBeforeCompile = (s) => { Object.assign(s.uniforms, u, h); s.vertexShader = s.vertexShader.replace('#include <common>', '#include <common>\nattribute vec4 acol,amr; uniform float uHide; varying float vAO; varying vec4 vM; varying vec3 vL;').replace('#include <begin_vertex>', '#include <begin_vertex>\nvAO=acol.a; vL=position; vM=amr;').replace('#include <project_vertex>', '#include <project_vertex>\n if(uHide>.5&&(amr.w*255.>3.5||(amr.w<.002&&position.y>.41&&abs(position.x)<.17))) gl_Position=vec4(2.,2.,2.,1.);');
    s.fragmentShader = s.fragmentShader.replace('#include <common>', `#include <common>\nvarying float vAO; varying vec4 vM; varying vec3 vL; uniform float uDirt; float gn; ${NOISE}`)
      .replace('#include <map_fragment>', `#include <map_fragment>\n float dl=length(vViewPosition); gn=0.; if(dl<4.){ vec3 q=vL*1400.; gn=(sin(q.x)*sin(q.y)*sin(q.z)*.6+bn(vL*420.)-.5)*vM.z*smoothstep(4.,.8,dl); } diffuseColor.rgb*=1.+gn*.5; if(uDirt>.001) diffuseColor.rgb=mix(diffuseColor.rgb,vec3(.15,.11,.07),uDirt*.6*bn(vL*12.));`)
      .replace('#include <roughnessmap_fragment>', 'float roughnessFactor=clamp(vM.y+gn*.3,.04,1.);').replace('#include <metalnessmap_fragment>', 'float metalnessFactor=vM.x;').replace('#include <aomap_fragment>', AOF); }; m.customProgramCacheKey = () => 'rider1'; return m;
}
