// Egy motoros a pályán: fizika + modell + vezető + műszerfal + lámpák.
import * as THREE from 'three';
import { BikeModel, loadBikeGeo, type BikeGeo } from '../bikes/model';
import { Dashboard, type DashState } from '../bikes/dashboard';
import { liveryDef, liveryTexture } from '../bikes/livery';
import { plateTexture } from '../bikes/plate';
import { SPEC } from '../bikes/specs';
import { effective, STOCK, type Build, type Eff } from '../bikes/tuning';
import { BikeSim, type Assist } from './physics';
import type { Collider } from './collide';
import { Rider, loadRider, gearTexture, type Gear } from './rider';
import { Crash } from './crash';
import { exhaustFor } from '../bikes/exhaust';
const q = new THREE.Quaternion(), clamp = (v: number, a: number, b: number) => (v < a ? a : v > b ? b : v), hide = new THREE.MeshBasicMaterial({ colorWrite: false, depthWrite: false }); hide.name = 'csakárnyék';
export const hasModel = (id: string) => MODELS.has(id); export const MODELS = new Set<string>();
export async function loadModels(base: string) { const l = await fetch(base + 'bikes/index.json').then((r) => r.json()).catch(() => ['varadero125', 'transalp', 'nx500', 'r7', 's1000rr']); l.forEach((i: string) => MODELS.add(i)); }
export interface ActorOpt { player?: boolean; gear?: Gear; name?: string; plate?: string; texSize?: number }
let blob: THREE.MeshBasicMaterial | null = null; const blobG = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2), bY = new THREE.Vector3(), bZ = new THREE.Vector3(), bX = new THREE.Vector3(), bM = new THREE.Matrix4(), bA = new THREE.Vector3();
/** lágy sötétítés a kerekek és a motor alatt: az árnyéktérkép ott már túl durva */
function blobMat() { if (blob) return blob; const c = document.createElement('canvas'); c.width = c.height = 64; const g = c.getContext('2d')!, r = g.createRadialGradient(32, 32, 2, 32, 32, 32); r.addColorStop(0, 'rgba(0,0,0,.82)'); r.addColorStop(0.35, 'rgba(0,0,0,.5)'); r.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = r; g.fillRect(0, 0, 64, 64); return (blob = new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(c), transparent: true, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -20, fog: false })); }
export class Actor {
  private ao: THREE.Mesh[] = [];
  /** sötétítés a talajon: hátsó kerék, első kerék, motorblokk alatt */
  contact() {
    const P = this.root.parent, s = this.sim; if (!P) return; if (!this.ao.length) for (let i = 0; i < 3; i++) { const m = new THREE.Mesh(blobG, blobMat()); m.matrixAutoUpdate = false; m.renderOrder = 2; m.name = 'talajárnyék'; this.ao.push(m); P.add(m); } const show = this.root.visible && !this.crash && s.rail <= 0;
    this.ao.forEach((m, i) => { const w = i === 1 ? s.fw : s.rw, on = i < 2 ? w.on : s.rw.on && s.fw.on; m.visible = show && on && this.lodN < 2; if (!m.visible) return; bY.set(w.nx, w.ny, w.nz); bZ.set(s.fx, s.fy, s.fz); bX.crossVectors(bY, bZ).normalize(); bZ.crossVectors(bX, bY); const k = i === 0 ? -s.e.wb / 2 : i === 1 ? s.e.wb / 2 : 0; bM.makeBasis(bX, bY, bZ).scale(i < 2 ? bA.set(0.3, 1, 0.52) : bA.set(0.75, 1, 1.5)); bM.setPosition(this.o.p[0] + bZ.x * k + bY.x * 0.012, this.o.p[1] + bZ.y * k + bY.y * 0.012, this.o.p[2] + bZ.z * k + bY.z * 0.012); m.matrix.copy(bM); m.matrixWorldNeedsUpdate = true; });
  }
  root = new THREE.Group(); lods: (BikeModel | null)[] = [null, null, null]; shadow: BikeModel | null = null; rider: Rider | null = null; dash: Dashboard | null = null; sim: BikeSim; eff: Eff; crash: Crash | null = null; o: { p: [number, number, number]; q: [number, number, number, number] } = { p: [0, 0, 0], q: [0, 0, 0, 1] }; high = false; indL = 0; indR = 0; odo = 0; trip = 0; temp = 32; lodN = 0; look = 0; stand = 0; name: string; dirt = 0; private blink = 0; fp = false; dashOut: DashState | null = null; page = 0; nav: DashState['nav']; leanMax = 0; rpmMax = 0; private rpmT = 0; ex: THREE.Object3D[] = []; tipW = new THREE.Vector3(); tipD = new THREE.Vector3(0, 0, -1); rough = 0; clockMin = 780; exhLevel = 0;
  constructor(public id: string, public build: Build, public col: Collider, assist: Assist, public opt: ActorOpt) { this.eff = effective(id, build); this.sim = new BikeSim(this.eff, col, assist, opt.player ? 7 : 3); this.name = opt.name ?? ''; this.root.name = 'motor:' + id; }
  get main() { return this.lods[this.lodN] ?? this.lods.find((m) => m)!; }
  async load(base: string) {
    const m = hasModel(this.id) ? this.id : 'nx500', want = this.opt.player ? [0, 2] : [1, 2]; const [rd, ...geo] = await Promise.all([loadRider(base), ...want.map((l) => loadBikeGeo(base, m, l))]) as [Awaited<ReturnType<typeof loadRider>>, ...BikeGeo[]]; const map = this.livery(m, geo[0]), plate = plateTexture(this.opt.plate ?? 'AAPM 125');
    if (this.opt.player) { const s = SPEC[this.id].dash; this.dash = new Dashboard(this.id, s, (geo[0].meta as any).dash?.a ?? ((geo[0].meta.dash?.w ?? 1.6) / (geo[0].meta.dash?.h ?? 1)), (geo[0].meta as any).dash?.scr); }
    want.forEach((l, i) => { if (this.opt.player && l === 2) return; const b = new BikeModel(geo[i], { map, dash: this.dash?.tex ?? null, plate, metal: this.fin(m)[0], matt: this.fin(m)[1] }); this.lods[l] = b; b.root.visible = false; this.root.add(b.root); if (this.opt.player) b.meshes.forEach((k) => (k.castShadow = false)); this.dress(b); });
    // árnyékhoz egyszerű változat
    if (this.opt.player) { this.shadow = new BikeModel(geo[1], { map, dash: null, plate: null }); this.shadow.meshes.forEach((k) => { k.material = hide; k.receiveShadow = false; k.renderOrder = -5; if (k.name.endsWith(':glass')) k.visible = false; }); this.root.add(this.shadow.root); this.dress(this.shadow, true); }
    this.lodN = want[0]; this.main.root.visible = true; this.rider = new Rider(rd, geo[0].meta, gearTexture(rd.reg, this.opt.gear, this.opt.player ? 2048 : 1024), this.opt.player ? 0 : 1); this.root.add(this.rider.mesh); this.refit(); return this;
  }
  private livery(m: string, g: BikeGeo) { const v = this.build.liv, D = liveryDef(m); return liveryTexture(m, g.meta, Math.min(v, D.v.length - 1), this.opt.texSize ?? (this.opt.player ? 2048 : 1024), this.build.col.map((c) => c ?? '')); }
  /** fémesség és mattság: gyári felületnél a fényezés sajátja */
  private fin(m: string): [number, number] { const f = this.build.fin; if (f) return [f === 1 ? 1 : 0, f === 2 ? 1 : 0]; const D = liveryDef(m).v, v = D[Math.min(this.build.liv, D.length - 1)]; return [v.metal ?? 0, v.matt ?? 0]; }
  /** kipufogó, felni-, váz- és ülésszín */
  private dress(b: BikeModel, sh = false) { const st = b.node.exhaust_stock, old = b.node.body.getObjectByName('kipufogó'); old?.removeFromParent(); st.visible = true; if (this.build.exh > 0 && b.meta.slip) { const e = exhaustFor(b.meta, this.build.exh, b.mats.std as THREE.Material, b.u); e.name = 'kipufogó'; if (this.build.exh >= 1) st.visible = false; if (sh) e.traverse((k: any) => { if (k.isMesh) { k.material = hide; k.castShadow = true; } }); b.node.body.add(e); } const C = [this.build.rim, this.build.frame, this.build.seat], k = [1, 2, 0]; void k; C.forEach((c, i) => { const slot = [1, 2, 0][i], u = b.u.uAcc.value[slot]; if (c) { const x = new THREE.Color(c); u.set(x.r, x.g, x.b, 1); } else u.w = 0; }); }
  /** átalakítás után: új fizikai adatok és külső */
  rebuild(bd: Build) { this.build = bd; this.eff = effective(this.id, bd); this.sim.setup(this.eff); const m = hasModel(this.id) ? this.id : 'nx500'; for (const b of [...this.lods, this.shadow]) if (b) { this.dress(b, b === this.shadow); if (b !== this.shadow) { const p = b.mats.paint as THREE.MeshPhysicalMaterial; const t = this.livery(m, b.data); p.map?.dispose(); p.map = t; (p.userData.p as any).uPm.value.set(...this.fin(m)); } } }
  refit() { this.root.updateMatrixWorld(true); }
  setLod(l: number) { if (this.lodN === l || !this.lods[l]) return; this.lods[this.lodN]!.root.visible = false; this.lodN = l; this.lods[l]!.root.visible = true; }
  startCrash(why: string, sp: number) { if (this.crash || !this.rider) return; this.crash = new Crash(this, why, sp); }
  endCrash() { this.crash = null; this.root.visible = true; for (const b of [...this.lods, this.shadow]) if (b) { b.root.position.set(0, 0, 0); b.root.quaternion.identity(); } }
  place(x: number, y: number, z: number, yaw: number, v = 0, up?: [number, number, number]) { this.endCrash(); this.sim.place(x, y, z, yaw, v, up); }
  /** megjelenítés a fizikai állapotból */
  update(dt: number) {
    const s = this.sim, E = this.eff; this.blink += dt; if (this.crash) { this.crash.update(dt); } else { s.pose(this.o); this.root.position.set(...this.o.p); this.root.quaternion.set(...this.o.q); }
    const v = s.v, st = clamp(Math.atan2(E.wb * -s.yaw, Math.max(1.5, Math.abs(v)) * (v < -0.05 ? -1 : 1)) * -1, -0.62, 0.62), low = Math.abs(v) < 0.6 ? s.steer * -0.35 : 0, sa = clamp(st + low - s.dphi * 0.012, -0.62, 0.62), ff = clamp(s.fw.s - s.fw.sag, -0.07, E.tf), rr = clamp(s.rw.s - s.rw.sag, -0.07, E.tr);
    const inL = this.indL > 0, inR = this.indR > 0, bl = this.blink % 0.72 < 0.38 ? 1 : 0, brk = s.brakeOn ? 1 : 0; for (const b of [this.lods[this.lodN], this.shadow]) { if (!b) continue; if (!this.crash) b.pose(sa, ff, rr, s.fw.a, s.rw.a); b.u.uLights.value.set(this.high ? 1.6 : 1, 0.35, brk, 0); b.u.uInd.value.set(inL ? bl : 0, inR ? bl : 0); b.u.uDirt.value = this.dirt; }
    const loose = [3, 6, 7, 8, 13, 14].includes(s.rw.mat) && s.rw.on; this.rough += ((loose && Math.abs(v) > 5 ? 1 : 0) - this.rough) * Math.min(1, dt * 3); if (loose && Math.abs(v) > 4) this.dirt = Math.min(0.85, this.dirt + dt * 0.006);
    if (this.rider && !this.crash) { const off = 1 - this.rider.sport, stand = s.air > 0.12 ? 0.75 : this.rough * off * 0.8; this.rider.pose({ phi: s.phi, tuck: s.tuck, steer: sa, yaw: s.yaw, stand, shift: clamp((s.ax < -4 ? 0.25 : 0) + (s.fw.on ? 0 : 0.6), 0, 1), look: clamp(-s.yaw * 0.55 - sa * 0.3, -0.7, 0.7) * -1 * -1, brake: brk, pitch: Math.asin(clamp(s.fy, -1, 1)), foot: Math.abs(v) < 0.7 && s.rw.on ? 1 : 0 }, dt, this.main.node.steer.quaternion, this.main.base.steer); }
    const M = this.main.meta, tp = M.tip ?? M.tail, td = M.tipd ?? [-1, 0.2, 0]; this.tipW.set(tp[2] / 1000, tp[1] / 1000, (tp[0] - M.wb / 2) / 1000).applyQuaternion(this.root.quaternion).add(this.root.position); this.tipD.set(td[2], td[1], td[0]).applyQuaternion(this.root.quaternion);
    const ln = Math.abs((s.roll() * 180) / Math.PI); if (!this.crash && ln < 65 && ln > this.leanMax) this.leanMax = ln; if (s.rpm > this.rpmMax) { this.rpmMax = s.rpm; this.rpmT = 2.5; } else if ((this.rpmT -= dt) < 0) this.rpmMax += (s.rpm - this.rpmMax) * Math.min(1, dt * 4);
    // folyadékhő, kilométeróra
    const heat = 82 + 14 * clamp(s.load, 0, 1) * (Math.abs(v) < 8 ? 1.4 : 0.6); this.temp += (heat - this.temp) * dt * 0.02; const d = Math.abs(v) * dt; this.odo += d / 1000; this.trip += d / 1000;
    this.root.updateMatrixWorld(true);
  }
  dashState(unit: number): DashState { const s = this.sim; return { speed: Math.abs(s.v) * 3.6 * unit, mph: unit < 1, rpm: s.rpm, gear: s.gear, fuel: s.fuel, odo: this.odo, trip: this.trip, temp: this.temp, time: this.clockMin, n: Math.abs(s.v) < 0.4 && s.thr < 0.02, high: this.high, left: this.indL > 0 && this.blink % 0.72 < 0.38, right: this.indR > 0 && this.blink % 0.72 < 0.38, mode: (this.rider?.sport ?? 0) > 0.5 ? 'SPORT' : 'STANDARD', thr: s.thr, brk: s.brakeOn ? 1 : 0, leanMax: this.leanMax, rpmMax: this.rpmMax, page: this.page, nav: this.nav, slip: Math.abs(s.rw.w * s.rw.r - s.v) > 2.5 && s.rw.on && s.thr > 0.1, abs: s.as.abs, tc: s.as.tc > 0, amb: 21, lean: (s.roll() * 180) / Math.PI, warn: s.dead !== null }; }
  /** első személyű szemhely (világ) */
  eye(o: THREE.Vector3) { return o.copy(this.rider!.eye).applyQuaternion(q.copy(this.root.quaternion)).add(this.root.position); }
  dispose() { this.ao.forEach((m) => m.removeFromParent()); this.root.removeFromParent(); this.lods.forEach((b) => b?.dispose()); this.shadow?.dispose(); this.rider?.dispose(); this.dash?.tex.dispose(); }
}
export const stock = (): Build => ({ ...STOCK, col: [] });
