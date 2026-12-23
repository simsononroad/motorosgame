import * as THREE from 'three';
import { U } from './materials';
interface SkyInfo { az: number; el: number; sun: number[]; hor: number[]; zen: number[]; irr: number[]; rows: number }
/** napszakok: égtáj (fok, 0=kelet, 90=dél, 180=nyugat), nap szorzó, köd, expozíció */
export const PRESETS: Record<string, { n: string; phi: number; sun: number; fog: number; exp: number; soft?: number[]; night?: number; sky?: number; el?: number; amb?: number }> = {
  day: { n: 'Nappal, felhős ég', phi: 118, sun: 1.55, fog: 0.00009, exp: 0.62, sky: 1.75, amb: 1.25 }, noon: { n: 'Dél, tiszta ég', phi: 95, sun: 0.4, fog: 0.00008, exp: 0.66, sky: 1.4, amb: 1.35 }, morning: { n: 'Reggel', phi: 28, sun: 0.42, fog: 0.00017, exp: 0.78, amb: 1.35 },
  afternoon: { n: 'Délután', phi: 152, sun: 0.56, fog: 0.00012, exp: 0.8, amb: 1.4 }, sunset: { n: 'Naplemente', phi: 188, sun: 1.25, fog: 0.00018, exp: 0.95, amb: 1.4 }, dawn: { n: 'Hajnal', phi: -12, sun: 0, soft: [0.75, 0.5, 0.36], fog: 0.0003, exp: 1.05, el: 0.2, amb: 1.4 },
  overcast: { n: 'Borult', phi: 100, sun: 0, soft: [0.9, 0.9, 0.9], fog: 0.00028, exp: 0.95, amb: 1.25 }, night: { n: 'Éjszaka', phi: 130, sun: 0, soft: [0.045, 0.055, 0.075], fog: 0.00012, exp: 1.9, night: 1, sky: 0.55 },
};
export class Sky {
  mesh: THREE.Mesh; near: THREE.DirectionalLight; far: THREE.DirectionalLight; info!: Record<string, SkyInfo>; env: THREE.Texture | null = null; exposure = 1; preset = ''; dir = new THREE.Vector3(); tick = 0; shadowQ = 2; private pm: THREE.PMREMGenerator;
  constructor(public scene: THREE.Scene, public r: THREE.WebGLRenderer, public base: string, mat: THREE.ShaderMaterial) {
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
    this.mesh = new THREE.Mesh(g, mat); this.mesh.frustumCulled = false; this.mesh.renderOrder = 900; scene.add(this.mesh); this.pm = new THREE.PMREMGenerator(r);
    const mk = (h: number, size: number, bias: number, nb: number) => { const l = new THREE.DirectionalLight(0xffffff, 1), c = l.shadow.camera; l.castShadow = true; c.left = c.bottom = -h; c.right = c.top = h; c.near = 1; c.far = 700; l.shadow.mapSize.set(size, size); l.shadow.bias = bias; l.shadow.normalBias = nb; l.shadow.radius = 1.1; scene.add(l, l.target); return l; };
    this.near = mk(24, 2048, -0.00004, 0.02); this.far = mk(170, 2048, -0.0005, 0.12); this.far.shadow.autoUpdate = false;
  }
  async load() { this.info = await fetch(this.base + 'sky/sky.json').then((r) => r.json()); }
  setShadows(q: number) { // 0 ki, 1 alacsony, 2 közepes, 3 magas
    this.shadowQ = q; const s = [512, 1024, 2048, 4096][q]; for (const l of [this.near, this.far]) { l.castShadow = q > 0; if (l.shadow.mapSize.x !== s) { l.shadow.mapSize.set(s, s); l.shadow.map?.dispose(); l.shadow.map = null as any; } } this.far.shadow.needsUpdate = true;
  }
  async set(name: string) {
    const P = PRESETS[name] ?? PRESETS.day, I = this.info[name]; if (!I) return; this.preset = name;
    const [img, env] = await Promise.all([new THREE.ImageBitmapLoader().setOptions({ imageOrientation: 'flipY', colorSpaceConversion: 'none' }).loadAsync(this.base + 'sky/' + name + '.jpg'), fetch(this.base + 'sky/' + name + '.env.bin').then((r) => r.arrayBuffer())]);
    const t = new THREE.Texture(img as any); t.flipY = false; t.wrapS = THREE.RepeatWrapping; t.wrapT = THREE.ClampToEdgeWrapping; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.colorSpace = THREE.NoColorSpace; t.needsUpdate = true; U.uSky.value?.dispose(); U.uSky.value = t;
    const phi = (P.phi * Math.PI) / 180, el = P.el ?? I.el, off = (I.az - Math.PI - phi) / (2 * Math.PI); this.dir.set(Math.cos(phi) * Math.cos(el), Math.sin(el), Math.sin(phi) * Math.cos(el)); U.uSunDir.value.copy(this.dir);
    const k = P.sky ?? 1; U.uSkyP.value.set(off, I.rows, k); const E = P.soft ?? I.sun.map((v) => v * P.sun); U.uSunCol.value.fromArray(E); for (const l of [this.near, this.far]) { l.color.setRGB(E[0], E[1], E[2], THREE.LinearSRGBColorSpace); l.shadow.intensity = P.soft && !P.night ? 0.55 : 1; }
    // környezeti fény: gömbfüggvény + PMREM
    const am = P.amb ?? 1, S = new Uint16Array(env), W = 128, H = 64, sh = U.uSH.value, D = new Uint16Array(W * H * 4), one = THREE.DataUtils.toHalfFloat(1); sh.forEach((v) => v.set(0, 0, 0)); const sft = Math.round((((off % 1) + 1) % 1) * W);
    for (let j = 0; j < H; j++) { const th = ((j + 0.5) / H) * Math.PI, st = Math.sin(th), dw = (Math.PI / H) * ((2 * Math.PI) / W) * st; for (let i = 0; i < W; i++) { const q = (j * W + i) * 3, c = [0, 1, 2].map((a) => THREE.DataUtils.fromHalfFloat(S[q + a]) * k * am), fi = ((i + 0.5) / W) * 2 * Math.PI - Math.PI - off * 2 * Math.PI, d = [Math.cos(fi) * st, Math.cos(th), Math.sin(fi) * st]; sh[0].x += (c[0] * dw) / (4 * Math.PI); sh[0].y += (c[1] * dw) / (4 * Math.PI); sh[0].z += (c[2] * dw) / (4 * Math.PI); for (let a = 0; a < 3; a++) { sh[a + 1].x += (c[0] * dw * d[a]) / (2 * Math.PI); sh[a + 1].y += (c[1] * dw * d[a]) / (2 * Math.PI); sh[a + 1].z += (c[2] * dw * d[a]) / (2 * Math.PI); }
      const ii = (i - sft + W) % W, o = ((H - 1 - j) * W + ii) * 4; for (let a = 0; a < 3; a++) D[o + a] = THREE.DataUtils.toHalfFloat(Math.min(c[a], 60)); D[o + 3] = one; } }
    const dt = new THREE.DataTexture(D, W, H, THREE.RGBAFormat, THREE.HalfFloatType); dt.mapping = THREE.EquirectangularReflectionMapping; dt.magFilter = THREE.LinearFilter; dt.minFilter = THREE.LinearFilter; dt.wrapS = THREE.RepeatWrapping; dt.needsUpdate = true; const rt = this.pm.fromEquirectangular(dt); this.env?.dispose(); this.env = rt.texture; this.scene.environment = rt.texture; dt.dispose();
    U.uFog.value.set(P.fog * (this as any).fogMul || P.fog, 1 / 900, 150, 0); U.uNight.value = P.night ?? 0; this.exposure = P.exp; U.uFogCol.value.fromArray(I.hor); this.scene.fog = new THREE.FogExp2(new THREE.Color().setRGB(I.hor[0] * k, I.hor[1] * k, I.hor[2] * k, THREE.LinearSRGBColorSpace), P.fog * 0.9); this.far.shadow.needsUpdate = true;
  }
  /** árnyékkamerák követése, texelhez igazítva */
  follow(p: THREE.Vector3, fwd: THREE.Vector3) {
    this.tick++; const place = (l: THREE.DirectionalLight, ahead: number) => { const h = l.shadow.camera.right, tx = (2 * h) / l.shadow.mapSize.x, c = new THREE.Vector3(p.x + fwd.x * ahead, p.y, p.z + fwd.z * ahead), z = this.dir, x = new THREE.Vector3(0, 1, 0).cross(z).normalize(), y = z.clone().cross(x), a = Math.round(c.dot(x) / tx) * tx, b = Math.round(c.dot(y) / tx) * tx, d = c.dot(z); l.target.position.set(0, 0, 0).addScaledVector(x, a).addScaledVector(y, b).addScaledVector(z, d); l.position.copy(l.target.position).addScaledVector(z, 350); l.target.updateMatrixWorld(); l.updateMatrixWorld(); };
    place(this.near, 14); if (this.tick % 4 === 1) { place(this.far, 95); this.far.shadow.needsUpdate = this.shadowQ > 0; }
  }
}
