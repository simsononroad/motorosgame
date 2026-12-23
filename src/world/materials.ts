import * as THREE from 'three';
import { patchShaderChunks } from '../render/chunks';
import * as G from './shaders';
import type { ArrPair } from './textures';

const v4 = (n: number) => Array.from({ length: n }, () => new THREE.Vector4());
/** minden anyag által közösen használt változók */
export const U = {
  uCam: { value: new THREE.Vector3() }, uSunDir: { value: new THREE.Vector3(0.3, 0.8, 0.5).normalize() }, uSunCol: { value: new THREE.Vector3(10, 10, 9) }, uSH: { value: Array.from({ length: 4 }, () => new THREE.Vector3()) },
  uFogCol: { value: new THREE.Vector3(0.6, 0.7, 0.8) }, uFog: { value: new THREE.Vector4(0.0001, 1 / 700, 150, 0) }, uSky: { value: null as THREE.Texture | null }, uSkyP: { value: new THREE.Vector3(0, 0.515625, 1) }, uTime: { value: 0 }, uWet: { value: 0 }, uNight: { value: 0 }, uLit: { value: 1 },
  uHoleA: { value: v4(8) }, uHoleB: { value: v4(8) }, uHoleN: { value: 0 }, uLamp: { value: v4(12) }, uLampN: { value: 0 }, uHeadP: { value: new THREE.Vector3(0, -1e5, 0) }, uHeadD: { value: new THREE.Vector3(0, 0, 1) }, uHeadC: { value: new THREE.Vector3() }, uRes: { value: new THREE.Vector2(1920, 1080) }, uNear: { value: new THREE.Vector4(0, 0, 3000, 0) }, uWind: { value: new THREE.Vector3(1, 0.3, 0.6) },
};
export type UKey = keyof typeof U;
export function worldMaterial(name: string, vs: string, fs: string, extra: any = {}, o: THREE.ShaderMaterialParameters = {}) {
  patchShaderChunks();
  const m = new THREE.ShaderMaterial({ name, vertexShader: vs, fragmentShader: fs, uniforms: { ...THREE.UniformsUtils.clone(THREE.UniformsLib.lights), receiveShadow: { value: true } }, lights: true, ...o });
  Object.assign(m.uniforms, U, extra); return m;
}
export interface Mats { ground: THREE.ShaderMaterial; road: THREE.ShaderMaterial; build: THREE.ShaderMaterial; buildI: THREE.ShaderMaterial; cut: THREE.ShaderMaterial; water: THREE.ShaderMaterial; wire: THREE.ShaderMaterial; sky: THREE.ShaderMaterial; far: THREE.ShaderMaterial }
export function makeMaterials(tex: Record<string, ArrPair>): Mats {
  const g = tex.ground, s = tex.surf, t = (p: ArrPair) => ({ tC: { value: p.c }, tN: { value: p.n } });
  return {
    ground: worldMaterial('ground', G.groundV, G.groundF, t(g)),
    road: worldMaterial('road', G.surfV, G.roadF, { ...t(s), gC: { value: g.c } }),
    build: worldMaterial('build', G.instV, G.buildF, t(s)),
    buildI: worldMaterial('buildI', G.instV, G.buildF, t(s), { defines: { INST: 1 } }),
    cut: worldMaterial('cut', G.instV, G.cutF, {}, { transparent: true, depthWrite: false, side: THREE.DoubleSide }),
    water: worldMaterial('water', G.surfV, G.waterF),
    wire: worldMaterial('wire', G.wireV, G.wireF, {}, { transparent: true, depthWrite: false, side: THREE.DoubleSide }),
    sky: worldMaterial('sky', G.skyV, G.skyF, {}, { depthWrite: false, side: THREE.DoubleSide }),
    far: worldMaterial('far', G.farV, G.farF),
  };
}
