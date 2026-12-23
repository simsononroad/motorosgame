import * as THREE from 'three';
import { loadFonts } from './bikes/fonts';
import { Game } from './game/game';
import { groundApprox } from './world/chunkBuild';
import { U } from './world/materials';

const base = import.meta.env.BASE_URL, q = new URLSearchParams(location.search), G: any = ((window as any).__game = { ready: false });
async function boot() {
  const load = document.getElementById('load'), bar = load?.querySelector('i'), txt = load?.querySelector('p');
  const t0 = performance.now(), T: any = (G.t = {}); await loadFonts(base); const g = new Game(document.getElementById('c') as HTMLCanvasElement, document.getElementById('ui')!, base); Object.assign(G, { g, U, THREE });
  await g.start((f, t) => { G.prog = [f, t]; if (bar) bar.style.width = `${Math.round(f * 100)}%`; if (txt) txt.textContent = t; T[t] ??= Math.round(performance.now() - t0); }); const e = g.e; Object.defineProperties(G, { cm: { get: () => e.world!.cm }, cam: { get: () => e.cam }, sky: { get: () => e.sky }, post: { get: () => e.post }, frames: { get: () => e.frames }, gpu: { get: () => e.post.gpuMs }, calls: { get: () => e.calls }, tris: { get: () => e.tris }, me: { get: () => g.me }, hold: { get: () => g.hold, set: (v) => (g.hold = v) } });
  // fejlesztői nézet: szabad kamera a világban
  G.view = (x: number, z: number, h: number, yaw: number, pitch: number) => { if (g.me) { g.me.dispose(); g.me = null; } const y = groundApprox(e.world!.data, x, z); e.cam.position.set(x, y + h, z); e.cam.rotation.order = 'YXZ'; e.cam.rotation.set((pitch * Math.PI) / 180, (-yaw * Math.PI) / 180, 0); };
  if (q.get('rnd')) { const R = e.useRandom({ seed: +q.get('rnd')! }); await R.W.cm.ready; g.bind(); const p = R.data.path[0]; G.view(p.x, p.z, 1.7, 0, 0); G.ready = true; return; }
  if (q.get('dev') || q.get('rnd') || q.get('m')) load?.remove(); if (q.get('dev')) { G.view(-82, 90, 1.7, 0, 0); G.ready = true; return; } if (!q.get('m')) { const { UI } = await import('./ui/ui'); const ui = (G.ui = new UI(g)); load?.remove(); await ui.title(); G.ready = true; return; } const s = g.roadSpot(-82, 90, 0); g.mode = 'free'; await g.spawn(q.get('m') ?? 'varadero125', undefined, s); G.ready = true;
}
if (q.get('car') || q.get('bike')) document.getElementById('load')?.remove();
(q.get('car') ? import('./game/carViewer').then((m) => m.carViewer(base, q.get('car')!, q, G)) : q.get('bike') ? loadFonts(base).then(() => import('./bikes/viewer')).then((m) => m.bikeViewer(base, q.get('bike')!, q, G)) : boot()).catch((e) => { console.error(e?.stack ?? e); G.err = String(e?.stack ?? e); const p = document.querySelector('#load p'); if (p) p.textContent = 'A játék nem tudott elindulni. Frissítsd az oldalt; ha így sem megy, a böngésződ WebGL 2 támogatását ellenőrizd.'; });
