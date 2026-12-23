// Megjelenítés és világ: egy renderelő, közös anyagok, minőségi szintek, dinamikus felbontás, világváltás (Pécel / véletlen pálya).
import * as THREE from 'three';
import { Post } from '../render/post';
import { makeMaterials, U, type Mats } from '../world/materials';
import { Props } from '../world/props';
import { Sky } from '../world/sky';
import { loadArrays } from '../world/textures';
import { GROUND, LEAF, SURF } from '../world/types';
import { createRandomWorld, type RandomOpts, type RandomWorld } from '../world/randomWorld';
import { World } from '../world/world';
import { loadPecel, type WorldData } from '../world/worldData';
import { Collider } from './collide';
import { AUTO, onSetting, S, type SKey } from './settings';
import { MIR } from '../bikes/materials';
const AA: Record<string, number> = { off: 0, fxaa: 0, msaa2: 2, msaa4: 4 };
/** az automatikus minőség fokozatai: erős videokártyától (első) a leggyengébb integráltig (utolsó) */
const LV: { dist: number; veg: number; grass: number; props: number; near: number; sh: number; aa: string; mir: boolean; tr: number }[] = [
  { dist: 1.4, veg: 1.25, grass: 1.6, props: 1.5, near: 420, sh: 1, aa: 'msaa4', mir: true, tr: 1 }, { dist: 1.2, veg: 1.1, grass: 1.3, props: 1.25, near: 420, sh: 1, aa: 'msaa4', mir: true, tr: 1 }, { dist: 1, veg: 1, grass: 1, props: 1, near: 420, sh: 0, aa: '', mir: true, tr: 1 },
  { dist: 1, veg: 0.7, grass: 0.75, props: 1, near: 420, sh: -1, aa: '', mir: true, tr: 1 }, { dist: 0.75, veg: 0.6, grass: 0.65, props: 0.8, near: 200, sh: -1, aa: 'fxaa', mir: true, tr: 0.8 }, { dist: 0.6, veg: 0.4, grass: 0.5, props: 0.65, near: 120, sh: -1, aa: 'fxaa', mir: false, tr: 0.6 }];
export class Engine {
  r: THREE.WebGLRenderer; scene = new THREE.Scene(); cam = new THREE.PerspectiveCamera(60, 1, 0.08, 24000); post: Post; sky!: Sky; mats!: Mats; tex: any; props!: Props; world: World | null = null; col = new Collider(null); w = 1; h = 1; fps = 60; cpuMs = 0; auto = 1; frames = 0; base: string; calls = 0; tris = 0; private f = new THREE.Vector3(); private tAuto = 0; private seen = 0; private missed = 0; private bias = 1; private calm = 0; private jump = new THREE.Vector3(1e9, 0, 0); private lowT = 0; /** automatikus minőség fokozata: 3 = leggyengébb gép, 0 = alap, -2 = erős videokártya */ cut = 0; private hiT = 0; private ceil = -2; private gpu = ''; private slow = 0; private fast = 0; lampT = 0; pecel: WorldData | null = null; private tierT = 0; tier = 2; onResize?: () => void; wet = 0; draw = true; preRender: ((r: THREE.WebGLRenderer) => void) | null = null;
  constructor(public canvas: HTMLCanvasElement, base: string) {
    this.base = base; const r = (this.r = new THREE.WebGLRenderer({ canvas, antialias: false, powerPreference: 'high-performance', reversedDepthBuffer: true, stencil: false } as any)); r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap; r.info.autoReset = false; r.toneMapping = THREE.NoToneMapping; r.setPixelRatio(1); this.post = new Post(r); addEventListener('resize', () => this.size()); onSetting((k) => this.apply(k)); this.guess();
  }
  /** kezdő fokozat: a gépen legutóbb bevált, első indításkor a videokártya neve alapján */
  private guess() {
    const g = this.r.getContext(), x = g.getExtension('WEBGL_debug_renderer_info'); this.gpu = String(g.getParameter(x ? x.UNMASKED_RENDERER_WEBGL : g.RENDERER)); const n = this.gpu;
    let c = /swiftshader|llvmpipe|software/i.test(n) ? 3 : /\bU?HD Graphics\b|Mali|Adreno [1-6]/i.test(n) ? 2 : /RTX|Radeon RX|Arc A7|Arc B|Apple M\d (Pro|Max|Ultra)/i.test(n) ? -1 : 0; if ((navigator.hardwareConcurrency || 8) <= 4) c = Math.max(c, 1);
    try { const j = JSON.parse(localStorage.getItem('pecelmoto.fokozat') || 'null'); if (j && j.gpu === n && j.c >= -2 && j.c <= 3) c = j.c; } catch { /* nincs mentés */ } this.cut = c;
  }
  private step(d: number) { if (d > 0) this.ceil = this.cut + 1; this.cut += d; this.lowT = this.hiT = 0; this.gpuReset(); const a = this.auto; this.apply('*'); this.auto = d > 0 ? Math.min(1, a * 1.15) : a; try { localStorage.setItem('pecelmoto.fokozat', JSON.stringify({ gpu: this.gpu, c: this.cut })); } catch { /* nincs tárhely */ } }
  private gpuReset() { this.post.gpuMs = 0; }
  /** az automatikus fokozat szorzói (más beállításnál nincs hatása) */
  get lv() { return LV[(S.preset === 'auto' ? this.cut : 0) + 2]; }
  async init(prog: (f: number, t: string) => void) {
    prog(0.02, 'Textúrák'); const T = loadArrays(this.r, this.base, { surf: { names: SURF, alpha: ['a_window', 'a_door', 'a_shop', 'a_sign'] }, ground: { names: GROUND }, leaf: { names: LEAF, alpha: LEAF, cover: true, size: 512 } }, S.texq, S.texq >= 1024 ? 8 : 4, (f) => prog(0.02 + 0.6 * f, 'Textúrák')); const D = loadPecel(this.base); [this.tex, this.pecel] = await Promise.all([T, D]); prog(0.66, 'Égbolt');
    this.mats = makeMaterials(this.tex); this.sky = new Sky(this.scene, this.r, this.base, this.mats.sky); await this.sky.load(); await this.sky.set(S.sky); this.props = new Props(this.mats.buildI); this.scene.add(this.props.group); this.size(); this.apply('*'); prog(0.74, 'Pálya');
  }
  size() { const w = Math.max(2, innerWidth), h = Math.max(2, innerHeight), k = Math.min(devicePixelRatio || 1, 1.5); this.w = Math.round(w * k); this.h = Math.round(h * k); if (this.w * this.h > 2560 * 1440) { const q = Math.sqrt((2560 * 1440) / (this.w * this.h)); this.w = Math.round(this.w * q); this.h = Math.round(this.h * q); } this.r.setSize(this.w, this.h, false); this.post.setSize(this.w, this.h); this.cam.aspect = this.w / this.h; this.cam.updateProjectionMatrix(); U.uRes.value.set(this.w, this.h); this.onResize?.(); }
  /** beállítások érvényesítése */
  apply(k: SKey | '*') {
    const P = this.post, W = this.world, any = k === '*' || k === 'preset'; const V = this.lv, au = S.preset === 'auto'; if (k === 'preset') { this.bias = 1; this.ceil = -2; } P.bloom = S.bloom; P.sharpen = S.sharp; P.vignette = S.vig; P.sat = S.sat; P.contrast = S.con; P.gamma = S.gam; const aa = au && V.aa ? V.aa : S.aa; P.fxaa = aa === 'fxaa'; if (any || k === 'aa') { P.msaa = AA[aa] ?? 0; P.setSize(this.w, this.h); } if (any || k === 'shadow') this.sky?.setShadows(S.shadow ? Math.max(1, Math.min(3, V.sh > 0 ? S.shadow + V.sh : V.sh < 0 ? Math.min(1, S.shadow) : S.shadow)) : 0); if (any || k === 'scale' || k === 'dyn') this.auto = Math.min(this.auto, 1);
    if (W) { AUTO.tr = V.tr; const d = S.dist * V.dist; W.cm.r0 = 300 + 130 * Math.min(1.3, d); W.cm.r1 = W.cm.r0 + 420 * d; W.cm.r2 = 1100 + 1900 * d; W.veg.density = 1.3 * S.veg * V.veg; W.veg.grassR = S.grass * V.grass; W.veg.maxNear = V.near; W.cm.cam.x = 1e9; } if (this.props) this.props.range = S.props * V.props; if (this.props) this.props.onChunk(); if ((k === 'sky' || k === '*') && this.sky && this.sky.preset !== S.sky) void this.sky.set(S.sky); U.uWet.value = S.wet; if (k === 'dyn' || any) this.auto = 1;
  }
  setWorld(data: WorldData, init: any) { if (this.world?.data === data) return this.world; this.world?.dispose(); this.props.onChunk(); const W = (this.world = new World(data, this.mats, this.tex, this.r, this.props, init)); this.scene.add(W.group); this.col = new Collider(W.cm); this.apply('*'); return W; }
  usePecel() { return this.setWorld(this.pecel!, { kind: 'pecel', base: new URL(this.base, location.href).href }); }
  /** véletlen pálya a sorszámból (a legutóbbit megtartja) */
  useRandom(o: RandomOpts) { const k = JSON.stringify(o); if (this.rnd?.k !== k) this.rnd = { k, w: createRandomWorld(o) }; return { W: this.setWorld(this.rnd.w, { kind: 'random', opts: o }), data: this.rnd.w }; }
  private rnd: { k: string; w: RandomWorld } | null = null;
  /** éjszakai lámpák: a nézőhöz legközelebbi 12 */
  /** éjjel az útról visszaverődő fény a motorokon és az autókon */
  private bounce = new THREE.HemisphereLight(0x8fa2c4, 0xffdfb4, 0);
  private lamps(p: THREE.Vector3, f: THREE.Vector3) { if (!this.bounce.parent) this.scene.add(this.bounce); this.bounce.intensity = U.uNight.value * 0.55; if (U.uNight.value <= 0) { U.uLampN.value = 0; return; } if (this.frames % 6) return; const L = this.props.lamps, s: [number, number][] = []; for (let i = 0; i < L.length; i++) { const l = L[i], dx = l[0] - p.x - f.x * 22, dz = l[2] - p.z - f.z * 22; s.push([dx * dx + dz * dz, i]); } s.sort((a, b) => a[0] - b[0]); const n = Math.min(12, s.length); for (let i = 0; i < n; i++) { const l = L[s[i][1]]; U.uLamp.value[i].set(l[0], l[1], l[2], l[3]); } U.uLampN.value = n; }
  private rt: THREE.WebGLRenderTarget | null = null; private rc = new THREE.PerspectiveCamera(34, 3, 0.35, 650); private rq = new THREE.Matrix4();
  /** tükörkép: kis felbontású hátranéző kamera, minden harmadik képkockában */
  mirrors(r: THREE.WebGLRenderer, root: THREE.Object3D, y: number, z: number) {
    if (!this.rt) { this.rt = new THREE.WebGLRenderTarget(512, 170, { type: THREE.HalfFloatType, minFilter: THREE.LinearFilter, magFilter: THREE.LinearFilter, depthBuffer: true }); MIR.uRear.value = this.rt.texture; } const c = this.rc, q = root.quaternion, f = this.f2.set(0, 0, 1).applyQuaternion(q);
    this.rq.makeRotationFromQuaternion(q); if (this.frames % 3) { MIR.uRearM.value.multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse).multiply(this.rq); return; } c.position.set(0, y, z).applyQuaternion(q).add(root.position); this.p2.copy(c.position).sub(f); c.up.set(0, 1, 0); c.lookAt(this.p2); c.updateMatrixWorld(); MIR.uRearM.value.multiplyMatrices(c.projectionMatrix, c.matrixWorldInverse).multiply(this.rq);
    const W = this.world, vis = root.visible, g = W?.veg.group.visible ?? true, au = r.shadowMap.autoUpdate, uc = this.p3.copy(U.uCam.value as any); root.visible = false; r.shadowMap.autoUpdate = false; U.uCam.value.copy(c.position); const old = r.getRenderTarget(); r.setRenderTarget(this.rt); r.render(this.scene, c); r.setRenderTarget(old); U.uCam.value.copy(uc); r.shadowMap.autoUpdate = au; root.visible = vis; if (W) W.veg.group.visible = g;
  }
  private f2 = new THREE.Vector3(); private p2 = new THREE.Vector3(); private p3 = new THREE.Vector3();
  /** egy képkocka */
  render(dt: number, focus: THREE.Vector3, vel: THREE.Vector3, stream = true) {
    const cam = this.cam, t0 = performance.now(); this.frames++; if (!this.draw) { if (this.world && stream) this.world.cm.update(focus, vel, 20); return; } U.uTime.value = (U.uTime.value + dt) % 3600; cam.updateMatrixWorld(); cam.getWorldDirection(this.f); U.uCam.value.copy(cam.position); if (this.world) { const W = this.world; U.uNear.value.set(cam.position.x, cam.position.z, W.cm.r2 - 200, 0); if (stream) W.update(cam, vel, 3); } this.lamps(focus, this.f); this.sky.follow(focus, this.f); this.post.exposure = this.sky.exposure; this.r.info.reset(); this.preRender?.(this.r); this.post.scale = S.scale * (S.dyn ? this.auto : 1); this.post.begin(); this.r.render(this.scene, cam); this.post.end(); this.calls = this.r.info.render.calls; this.tris = this.r.info.render.triangles; this.cpuMs += (performance.now() - t0 - this.cpuMs) * 0.1;
    // dinamikus felbontás: a GPU-idő alapján, lassan
    // indulás és ugrás után a betöltés akadozik, nem a videokártya lassú: 5 másodpercig nem számít
    if (this.jump.distanceToSquared(cam.position) > 3600) this.calm = 0; this.jump.copy(cam.position); this.calm += dt; const calm = this.calm > 5;
    this.seen++; if (dt > 1.35 / S.fps) this.missed++;
    if (S.dyn && (this.tAuto += dt) > 0.35) { this.tAuto = 0; const miss = this.missed / Math.max(1, this.seen); this.missed = this.seen = 0; /* lekésett képkockák: szigorúbb cél, majd kevesebb részlet */
      if (!calm) { this.lowT = 0; if (this.auto < 0.75) this.auto = 0.75; } const tight = this.post.gpuMs > (1000 / S.fps) * 0.6 || !this.post.gpuMs; if (calm) this.bias = miss > 0.07 && tight ? Math.max(0.68, this.bias * 0.95) : Math.min(1, this.bias * 1.005); if (S.preset === 'auto' && calm) { const low = this.auto <= 0.52 / S.scale + 0.01 && miss > 0.14; this.lowT = low ? this.lowT + 1 : Math.max(0, this.lowT - 1); if (this.lowT > (this.cut < 1 ? 7 : 12) && this.cut < 3) this.step(1); /* tartós tartalék: egy fokozattal szebb, de oda nem megy vissza, ahol már egyszer akadozott */
        const sp = this.auto >= 0.995 && miss < 0.03 && this.post.gpuMs > 0 && this.post.gpuMs < (1000 / S.fps) * (this.cut > 0 ? 0.55 : 0.36) && this.cpuMs < (1000 / S.fps) * 0.5; this.hiT = sp ? this.hiT + 1 : Math.max(0, this.hiT - 3); if (this.hiT > 45 && this.cut > this.ceil) this.step(-1); }
      const tgt = (1000 / S.fps) * 0.78 * this.bias, g = this.post.gpuMs || (dt > (1.12 / S.fps) ? tgt * 1.25 : tgt * 0.9); const k = Math.sqrt(tgt / Math.max(1, g)); if (k < 0.97) this.auto = Math.max((calm ? 0.45 : 0.75) / S.scale, this.auto * Math.max(0.86, k)); else if (k > 1.06) this.auto = Math.min(1, this.auto * Math.min(1.05, k)); }
  }
}
