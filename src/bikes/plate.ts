// Magyar rendszámtábla rajza.
import * as THREE from 'three';
const cache = new Map<string, THREE.CanvasTexture>();
export function plateTexture(text = 'AA PE-119', wide = false) {
  const key = text + wide; let t = cache.get(key); if (t) return t; const c = document.createElement('canvas'); c.width = wide ? 512 : 256; c.height = wide ? 112 : 192; const g = c.getContext('2d')!, W = c.width, H = c.height; g.fillStyle = '#eceeea'; g.fillRect(0, 0, W, H); g.strokeStyle = '#1b1b1b'; g.lineWidth = 5; g.beginPath(); g.roundRect(5, 5, W - 10, H - 10, 14); g.stroke(); const b = wide ? 46 : 40; g.fillStyle = '#1b3f9c'; g.beginPath(); g.roundRect(8, 8, b, H - 16, [10, 0, 0, 10]); g.fill(); g.fillStyle = '#ffd83a'; const cy = wide ? 36 : 56; for (let i = 0; i < 12; i++) { const a = (i * Math.PI) / 6; g.beginPath(); g.arc(8 + b / 2 + Math.cos(a) * b * 0.32, cy + Math.sin(a) * b * 0.32, 2, 0, 7); g.fill(); } g.fillStyle = '#fff'; g.font = `700 ${wide ? 24 : 26}px US`; g.textAlign = 'center'; g.fillText('H', 8 + b / 2, H - (wide ? 18 : 34)); g.fillStyle = '#151515';
  if (wide) { g.font = '700 86px US'; (g as any).letterSpacing = '4px'; g.fillText(text, b + 8 + (W - b - 8) / 2, 88, W - b - 40); } else { const [a, r] = text.includes(' ') ? text.split(' ') : [text.slice(0, 2), text.slice(2)]; g.font = '700 74px US'; g.fillText(a, b + 8 + (W - b - 8) / 2, 86, W - b - 34); g.fillText(r.replace(/^-/, ''), b + 8 + (W - b - 8) / 2, 164, W - b - 34); }
  t = new THREE.CanvasTexture(c); t.flipY = false; t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 4; cache.set(key, t); return t;
}
