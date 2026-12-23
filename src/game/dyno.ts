// Mérőpad: emelvény görgővel a hátsó kerék alatt, első kerékszorító, hevederek, ventilátor, műszerállvány.
import * as THREE from 'three';
import { Solid, solidMat } from './solid';
/** az emelvény magassága (m) */
export const DH = 0.26;
export function dynoStand(wb: number) {
  if (wb > 10) wb /= 1000; const g = new THREE.Group(), zr = -wb / 2, zf = wb / 2, s = new Solid(), add = (q: Solid) => { const m = new THREE.Mesh(q.geometry(), solidMat()); m.castShadow = m.receiveShadow = true; g.add(m); return m; };
  s.mt({ l: 's_metal', c: '#1c4f96', r: 0.45, m: 0.3 }); for (const x of [-0.52, 0.52]) s.box(x, DH / 2 - 0.01, 0, 0.1, DH / 2 - 0.01, wb / 2 + 0.55, 0.012); s.box(0, DH / 2, zf + 0.5, 0.42, DH / 2, 0.05, 0.01); s.box(0, DH / 2, zr - 0.5, 0.42, DH / 2, 0.05, 0.01);
  s.mt({ l: 's_metal', c: '#70767c', r: 0.5, m: 0.7 }); const z0 = zr + 0.24, z1 = zf + 0.55; s.box(0, DH - 0.012, (z0 + z1) / 2, 0.42, 0.012, (z1 - z0) / 2, 0.004); s.box(0, DH - 0.012, zr - 0.4, 0.42, 0.012, 0.15, 0.004); s.prism([[zr - 1.55, 0], [zr - 0.55, 0], [zr - 0.55, DH - 0.005]], -0.42, 0.42);
  s.mt({ l: 's_metal', c: '#f3b61f', r: 0.45, m: 0.2 }); for (const x of [-0.09, 0.09]) s.box(x, DH + 0.1, zf + 0.02, 0.012, 0.1, 0.3, 0.004); s.box(0, DH + 0.13, zf + 0.33, 0.1, 0.13, 0.015, 0.004);
  s.mt({ l: 's_metal', c: '#16181b', r: 0.8 }); for (const x of [-1, 1]) s.tube([[x * 0.5, DH, zf + 0.42], [x * 0.2, DH + 0.72, zf - 0.32]], 0.012, 6);
  // műszerállvány
  s.mt({ l: 's_metal', c: '#2a2f35', r: 0.5, m: 0.4 }); s.push(-1.5, 0, zf + 0.1, 118); s.box(0, 0.5, 0, 0.24, 0.5, 0.17, 0.015); s.box(0, 1.25, -0.02, 0.36, 0.24, 0.035, 0.012); s.tube([[0, 1, 0], [0, 1.1, 0]], 0.03, 8); s.mt({ l: 's_metal', c: '#dfe7ea', r: 0.3, fx: 1, a: 0.25 }); s.box(0, 1.25, 0.018, 0.33, 0.21, 0.004, 0.001); s.pop();
  // ventilátor a hűtő előtt
  s.push(0, 0, zf + 1.55); s.mt({ l: 's_metal', c: '#1b1d20', r: 0.6 }); s.torus([0, 0.72, 0], 0.42, 0.025, 36, 8); s.torus([0, 0.72, 0.16], 0.42, 0.025, 36, 8); for (let i = 0; i < 12; i++) { const a = (i / 12) * Math.PI * 2; s.cyl([Math.cos(a) * 0.05, 0.72 + Math.sin(a) * 0.05, 0], [Math.cos(a) * 0.42, 0.72 + Math.sin(a) * 0.42, 0], 0.004, 0.004, 5); } s.tube([[-0.3, 0.42, 0.08], [-0.4, 0, 0.08]], 0.02, 6); s.tube([[0.3, 0.42, 0.08], [0.4, 0, 0.08]], 0.02, 6); s.pop(); add(s);
  const f = new Solid(); f.mt({ l: 's_metal', c: '#c8172b', r: 0.4, m: 0.2 }); f.cyl([0, 0, -0.05], [0, 0, 0.05], 0.06, 0.06, 14); for (let i = 0; i < 5; i++) { f.push(0, 0, 0, 0, 0, i * 72); f.push(0, 0.21, 0, 28); f.box(0, 0, 0, 0.07, 0.17, 0.004, 0.002); f.pop(); f.pop(); } const fan = add(f); fan.position.set(0, 0.72, zf + 1.63);
  const d = new Solid(); d.mt({ l: 's_metal', c: '#9aa0a6', r: 0.35, m: 0.9 }); d.cyl([-0.4, 0, 0], [0.4, 0, 0], 0.2, 0.2, 40); d.mt({ l: 's_metal', c: '#3a3f45', r: 0.6, m: 0.6 }); for (let i = 0; i < 20; i++) { const a = (i / 20) * Math.PI * 2; d.box(0, Math.sin(a) * 0.2, Math.cos(a) * 0.2, 0.36, 0.004, 0.004, 0.001); } const drum = add(d); drum.position.set(0, DH - 0.2, zr);
  return { g, drum, fan };
}
