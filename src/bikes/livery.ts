// Fényezések: oldalnézeti mm-koordinátákban rajzolt matricák (jobb és bal oldal külön, a felirat mindkettőn olvasható).
import * as THREE from 'three';
import type { BikeMeta } from './model';
import { LIVERIES } from './liveries';
export type P2 = number[];
export interface LiverySpec { n: string; c: string[]; metal?: number; matt?: number }
export interface LiveryDef { v: LiverySpec[]; draw: (k: Kit, c: string[], v: number) => void }
export class Kit {
  g: CanvasRenderingContext2D; side = 1; sx: number; sy: number; W: number; H: number; s0: number; h1: number; s1: number;
  constructor(public cv: HTMLCanvasElement, rect: number[]) { this.g = cv.getContext('2d')!; this.W = cv.width; this.H = cv.height; this.s0 = rect[0]; this.s1 = rect[1]; this.h1 = rect[3]; this.sx = this.W / (rect[1] - rect[0]); this.sy = (this.H * 0.42) / (rect[3] - rect[2]); }
  /** mm -> vászon */
  X(s: number) { return this.side > 0 ? (s - this.s0) * this.sx : this.W - (s - this.s0) * this.sx; } Y(h: number) { return (this.h1 - h) * this.sy + (this.side > 0 ? 0 : this.H * 0.42); }
  both(f: () => void) { for (const s of [1, -1]) { this.side = s; const g = this.g; g.save(); g.beginPath(); g.rect(0, s > 0 ? 0 : this.H * 0.42, this.W, this.H * 0.42); g.clip(); f(); g.restore(); } }
  base(c: string) { this.g.fillStyle = c; this.g.fillRect(0, 0, this.W, this.H); }
  top(c: string, h0 = 0, h1 = 1) { this.g.fillStyle = c; const y = this.H * 0.845, h = this.H * 0.15; this.g.fillRect(0, y + h * h0, this.W, h * (h1 - h0)); }
  /** zárt alakzat; smooth esetén Catmull–Rom ív, [s,h,1] = éles sarok */
  path(p: P2[], close = true, smooth = false) {
    const g = this.g, n = p.length; g.beginPath(); g.moveTo(this.X(p[0][0]), this.Y(p[0][1])); const L = close ? n : n - 1;
    for (let i = 0; i < L; i++) { const b = p[i], c = p[(i + 1) % n]; if (!smooth) { g.lineTo(this.X(c[0]), this.Y(c[1])); continue; } const a = b[2] ? b : close ? p[(i - 1 + n) % n] : p[Math.max(0, i - 1)], d = c[2] ? c : close ? p[(i + 2) % n] : p[Math.min(n - 1, i + 2)]; g.bezierCurveTo(this.X(b[0] + (c[0] - a[0]) / 6), this.Y(b[1] + (c[1] - a[1]) / 6), this.X(c[0] - (d[0] - b[0]) / 6), this.Y(c[1] - (d[1] - b[1]) / 6), this.X(c[0]), this.Y(c[1])); } if (close) g.closePath();
  }
  poly(p: P2[], c: string | CanvasGradient, smooth = false) { this.path(p, true, smooth); this.g.fillStyle = c; this.g.fill(); }
  line(p: P2[], w: number, c: string, smooth = true) { this.path(p, false, smooth); this.g.strokeStyle = c; this.g.lineWidth = w * this.sx; this.g.lineJoin = 'round'; this.g.lineCap = 'butt'; this.g.stroke(); }
  grad(a: P2, b: P2, st: [number, string][]) { const q = this.g.createLinearGradient(this.X(a[0]), this.Y(a[1]), this.X(b[0]), this.Y(b[1])); st.forEach(([t, c]) => q.addColorStop(t, c)); return q; }
  /** felirat középpontra; ang: emelkedés előre (fok), wd: széthúzás, sk: döntés */
  text(t: string, s: number, h: number, size: number, c: string, o: { ang?: number; font?: string; wd?: number; sk?: number; sp?: number; ol?: string; olw?: number; max?: number } = {}) {
    const g = this.g; g.save(); g.translate(this.X(s), this.Y(h)); g.rotate((-(o.ang ?? 0) * this.side * Math.PI) / 180); g.transform(1, 0, -(o.sk ?? 0), 1, 0, 0); g.scale((o.wd ?? 1) * this.sx, this.sy); g.font = (o.font ?? 'italic 700 100px LS').replace('100px', '100px'); (g as any).letterSpacing = (o.sp ?? 0) + 'px'; const k = size / 72; g.scale(k, k); g.textAlign = 'center'; g.textBaseline = 'alphabetic'; if (o.ol) { g.strokeStyle = o.ol; g.lineWidth = (o.olw ?? 4) / k; g.lineJoin = 'round'; g.strokeText(t, 0, 36); } g.fillStyle = c; g.fillText(t, 0, 36); g.restore();
  }
  /** saját rajzolat helyi mm-rendszerben (x jobbra, y le), nem tükrözve */
  local(s: number, h: number, ang: number, f: (g: CanvasRenderingContext2D) => void, sc = 1) { const g = this.g; g.save(); g.translate(this.X(s), this.Y(h)); g.rotate((-ang * this.side * Math.PI) / 180); g.scale(this.sx * sc, this.sy * sc); f(g); g.restore(); }
  /** HONDA felirat, széles talpas betűkkel, középre; h = betűmagasság mm */
  honda(s: number, h: number, size: number, c: string, ang = 0) {
    this.local(s, h, ang, (g) => { g.fillStyle = c; const L = [[[0, 0, 30, 0, 30, 14, 24, 14, 24, 40, 66, 40, 66, 14, 60, 14, 60, 0, 90, 0, 90, 14, 84, 14, 84, 86, 90, 86, 90, 100, 60, 100, 60, 86, 66, 86, 66, 56, 24, 56, 24, 86, 30, 86, 30, 100, 0, 100, 0, 86, 6, 86, 6, 14, 0, 14]], 'O', [[0, 0, 28, 0, 66, 58, 66, 14, 60, 14, 60, 0, 88, 0, 88, 14, 82, 14, 82, 100, 62, 100, 22, 40, 22, 86, 28, 86, 28, 100, 0, 100, 0, 86, 6, 86, 6, 14, 0, 14]], 'D', [[34, 0, 58, 0, 86, 86, 92, 86, 92, 100, 62, 100, 62, 86, 67, 86, 63, 74, 29, 74, 25, 86, 30, 86, 30, 100, 0, 100, 0, 86, 6, 86], [46, 20, 34, 59, 58, 59]]] as any[]; let x = -((90 + 94 + 88 + 92 + 92) + 4 * 12) / 2; const k = 1 / 100;
      for (const q of L) { g.save(); g.scale(size * k, size * k); g.translate(x, -50); g.beginPath(); if (q === 'O') { g.roundRect(0, 0, 94, 100, 40); g.roundRect(20, 17, 54, 66, 24); } else if (q === 'D') { g.moveTo(0, 0); g.lineTo(52, 0); g.bezierCurveTo(100, 0, 100, 100, 52, 100); g.lineTo(0, 100); g.lineTo(0, 86); g.lineTo(6, 86); g.lineTo(6, 14); g.lineTo(0, 14); g.closePath(); g.moveTo(25, 17); g.lineTo(25, 83); g.lineTo(48, 83); g.bezierCurveTo(78, 83, 78, 17, 48, 17); g.closePath(); } else for (const p of q) { for (let i = 0; i < p.length; i += 2) i ? g.lineTo(p[i], p[i + 1]) : g.moveTo(p[i], p[i + 1]); g.closePath(); } g.fill('evenodd'); g.restore(); x += (q === 'O' ? 94 : q === 'D' ? 92 : q === L[0] ? 90 : q === L[2] ? 88 : 92) + 12; } });
  }
  /** szárny embléma (toll-szárny), a szárny hátrafelé nyílik; size = szélesség mm */
  wing(s: number, h: number, size: number, c: string) {
    this.local(s, h, 0, (g) => { const m = this.side; g.scale((size / 100) * m, size / 100); g.fillStyle = c; const F = [[-46, -44, 34, 4, 9], [-42, -28, 34, 9, 8.5], [-36, -13, 33, 14, 8], [-28, 1, 31, 19, 7], [-17, 14, 28, 23, 6]]; F.forEach(([x0, y0, x1, y1, w]) => { g.beginPath(); g.moveTo(x0, y0); g.quadraticCurveTo((x0 + x1) / 2 - 2, y0 + (y1 - y0) * 0.45 + 9, x1, y1); g.lineTo(x1 - 4, y1 + w * 0.62); g.quadraticCurveTo((x0 + x1) / 2 - 8, y0 + (y1 - y0) * 0.62 + 13, x0, y0); g.fill(); }); g.beginPath(); g.moveTo(20, -20); g.quadraticCurveTo(48, 0, 46, 22); g.quadraticCurveTo(44, 31, 28, 30); g.lineTo(26, 26); g.quadraticCurveTo(37, 20, 33, 4); g.quadraticCurveTo(30, -8, 20, -20); g.fill(); });
  }
  roundel(s: number, h: number, r: number) { this.local(s, h, 0, (g) => { g.beginPath(); g.arc(0, 0, r, 0, 7); g.fillStyle = '#e8eaec'; g.fill(); g.beginPath(); g.arc(0, 0, r * 0.95, 0, 7); g.fillStyle = '#0b0c0e'; g.fill(); for (let i = 0; i < 4; i++) { g.beginPath(); g.moveTo(0, 0); g.arc(0, 0, r * 0.58, (i * Math.PI) / 2, ((i + 1) * Math.PI) / 2); g.closePath(); g.fillStyle = i % 2 ? '#1a77c9' : '#f4f6f8'; g.fill(); } g.beginPath(); g.arc(0, 0, r * 0.6, 0, 7); g.lineWidth = r * 0.05; g.strokeStyle = '#e8eaec'; g.stroke(); g.fillStyle = '#fff'; g.font = `700 ${r * 0.36}px US`; g.textAlign = 'center'; g.textBaseline = 'middle'; ['B', 'M', 'W'].forEach((c, i) => { g.save(); g.rotate((i - 1) * 0.75); g.fillText(c, 0, -r * 0.77); g.restore(); }); }); }
  /** három hangvilla körben */
  forks(s: number, h: number, r: number, c: string, bg?: string) { this.local(s, h, 0, (g) => { if (bg) { g.beginPath(); g.arc(0, 0, r * 1.06, 0, 7); g.fillStyle = bg; g.fill(); } g.strokeStyle = g.fillStyle = c; g.lineWidth = r * 0.09; g.beginPath(); g.arc(0, 0, r * 0.94, 0, 7); g.stroke(); for (let i = 0; i < 3; i++) { g.save(); g.rotate((i * 2 * Math.PI) / 3); g.fillRect(-r * 0.05, -r * 0.42, r * 0.1, r * 0.42); g.fillRect(-r * 0.19, -r * 0.46, r * 0.38, r * 0.08); g.fillRect(-r * 0.19, -r * 0.88, r * 0.08, r * 0.46); g.fillRect(r * 0.11, -r * 0.88, r * 0.08, r * 0.46); g.restore(); } }); }
}
const DEF: LiveryDef = { v: [{ n: 'Alap', c: ['#b8bcc2', '#22252a', '#c81e1e'] }], draw: (k, c) => { k.base(c[0]); } };
export const liveryDef = (id: string): LiveryDef => LIVERIES[id] ?? DEF;
/** kész fényezés textúra; colors felülírja a gyári színeket */
export function liveryTexture(id: string, meta: BikeMeta, variant = 0, size = 2048, colors?: string[]) {
  const D = liveryDef(id), V = D.v[Math.min(variant, D.v.length - 1)], cv = document.createElement('canvas'); cv.width = size; cv.height = size; const k = new Kit(cv, meta.rect), c = V.c.map((x, i) => colors?.[i] || x); k.base(c[0]); D.draw(k, c, variant);
  const t = new THREE.CanvasTexture(cv); t.flipY = false; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8; t.generateMipmaps = true; t.minFilter = THREE.LinearMipmapLinearFilter; t.wrapS = t.wrapT = THREE.ClampToEdgeWrapping; return t;
}
