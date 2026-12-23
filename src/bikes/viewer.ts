// Fejlesztői stúdiónézet: ?bike=transalp – a modellek fotókkal való összevetéséhez.
import * as THREE from 'three';
import { Post } from '../render/post';
import { Sky } from '../world/sky';
import { makeMaterials, U } from '../world/materials';
import { patchShaderChunks } from '../render/chunks';
import { BikeModel, loadBikeGeo } from './model';
import { liveryTexture } from './livery';
import { Dashboard } from './dashboard';
import { plateTexture } from './plate';
export async function bikeViewer(base: string, id: string, q: URLSearchParams, G: any) {
  const canvas = document.getElementById('c') as HTMLCanvasElement, r = new THREE.WebGLRenderer({ canvas, antialias: false, reversedDepthBuffer: true } as any); r.shadowMap.enabled = true; r.shadowMap.type = THREE.PCFShadowMap; r.toneMapping = THREE.NoToneMapping; patchShaderChunks();
  const scene = new THREE.Scene(), cam = new THREE.PerspectiveCamera(12, 1, 0.1, 200); const post = new Post(r); post.bloom = 0.12; post.vignette = 0; const skyMat = new THREE.ShaderMaterial(); const sky = new Sky(scene, r, base, skyMat); scene.remove(sky.mesh); await sky.load(); await sky.set(q.get('sky') ?? 'day'); sky.setShadows(3); scene.fog = null; scene.background = new THREE.Color(0.42, 0.42, 0.43);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(60, 60).rotateX(-Math.PI / 2), new THREE.MeshStandardMaterial({ color: 0x6f7072, roughness: 0.9 })); floor.receiveShadow = true; scene.add(floor);
  const lod = +(q.get('lod') ?? 0), geo = await loadBikeGeo(base, id, lod), dash = new Dashboard(id, undefined, (geo.meta as any).dash?.a ?? 1.6, (geo.meta as any).dash?.scr); const map = liveryTexture(id, geo.meta, q.get('liv') ? +q.get('liv')! : 0, 2048); const b = new BikeModel(geo, { map, dash: dash.tex, plate: plateTexture() }); scene.add(b.root); G.bike = b; G.dash = dash; dash.draw({ speed: 87, rpm: 5400, gear: 4, fuel: 0.7, odo: 12345.6, trip: 123.4, temp: 78, time: 14 * 60 + 35, n: false, high: false, left: false, right: false, mode: 'STANDARD', abs: true, tc: true, amb: 21 });
  if (q.get('rider')) { const R = await import('../game/rider'), d = await R.loadRider(base), rd = new R.Rider(d, geo.meta, R.gearTexture(d.reg)); b.node.body.add(rd.mesh); G.rider = rd; G.ride = (o: any = {}) => { b.pose(o.steer ?? 0, 0, 0, 0, 0); for (let i = 0; i < 90; i++) rd.pose({ phi: 0, tuck: 0, steer: 0, yaw: 0, stand: 0, shift: 0, look: 0, brake: 0, pitch: 0, foot: 0, ...o }, 1 / 30, b.node.steer.quaternion, b.base.steer); }; G.ride(JSON.parse(q.get('rider') === '1' ? '{}' : q.get('rider')!)); }
  const size = () => { r.setPixelRatio(1); r.setSize(innerWidth, innerHeight, false); post.setSize(innerWidth, innerHeight); cam.aspect = innerWidth / innerHeight; cam.updateProjectionMatrix(); }; size(); addEventListener('resize', size);
  G.THREE = THREE; G.Dashboard = Dashboard; G.cm = { loaded: () => true, busy: () => 0, chunks: new Map(), tiles: new Map(), stats: { ms: 0, n: 1 } }; G.sky = sky; G.post = post; G.cam = cam; G.r = r; G.scene = scene;
  /** nézet: irányszög (0 = jobb oldal, 90 = elölről, 180 = bal), emelés fok, távolság, célpont s,h mm, látószög */
  G.view = (az: number, el: number, dist: number, s = 780, h = 700, fov = 12, w = 0) => { const a = (az * Math.PI) / 180, e = (el * Math.PI) / 180, t = new THREE.Vector3(w / 1000, h / 1000, (s - geo.meta.wb / 2) / 1000); cam.clearViewOffset(); cam.aspect = innerWidth / innerHeight; cam.fov = fov; cam.updateProjectionMatrix(); cam.position.set(-Math.cos(a) * Math.cos(e), Math.sin(e), Math.sin(a) * Math.cos(e)).multiplyScalar(dist).add(t); cam.lookAt(t); };
  /** kalibrált fotó kamerája: E = hely (s,h,w mm), R = sorok: jobbra, fel, előre; f, cx, cy és crop = [x0,y0,x1,y1] képpontban */
  G.photo = (c: { E: number[]; R: number[][]; f: number; cx: number; cy: number }, crop: number[]) => { const g = (v: number[]) => new THREE.Vector3(v[2], v[1], v[0]), F = 4000; cam.position.set(c.E[2] / 1000, c.E[1] / 1000, (c.E[0] - geo.meta.wb / 2) / 1000); cam.quaternion.setFromRotationMatrix(new THREE.Matrix4().makeBasis(g(c.R[0]), g(c.R[1]), g(c.R[2]).negate())); cam.fov = (2 * Math.atan(F / 2 / c.f) * 180) / Math.PI; cam.setViewOffset(F, F, F / 2 + crop[0] - c.cx, F / 2 + crop[1] - c.cy, crop[2] - crop[0], crop[3] - crop[1]); };
  const v = (q.get('v') ?? '35,8,9').split(',').map(Number); (G.view as any)(...v); let n = 0; G.frames = 0;
  const f = () => { requestAnimationFrame(f); if (G.hold) return; cam.updateMatrixWorld(); U.uCam.value.copy(cam.position); sky.follow(new THREE.Vector3(0, 0, 0), new THREE.Vector3(0, 0, 0)); post.exposure = sky.exposure * 0.92; r.info.reset(); post.begin(); r.render(scene, cam); post.end(); G.frames++; G.gpu = post.gpuMs; G.calls = r.info.render.calls; G.tris = r.info.render.triangles; if (++n === 3) G.ready = true; }; r.info.autoReset = false; f();
}
