// Textúrák betöltése és BC tömörítése munkásszálban (gyors, "bounding box" eljárás).
const p565 = (r: number, g: number, b: number) => ((r >> 3) << 11) | ((g >> 2) << 5) | (b >> 3);
function colorBlock(s: Uint8ClampedArray, w: number, bx: number, by: number, bw: number, bh: number, o: Uint8Array, q: number) {
  let r0 = 255, g0 = 255, b0 = 255, r1 = 0, g1 = 0, b1 = 0, mr = 0, mg = 0, mb = 0;
  for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) { const i = (Math.min(by + y, bh) * w + Math.min(bx + x, bw)) * 4, r = s[i], g = s[i + 1], b = s[i + 2]; if (r < r0) r0 = r; if (r > r1) r1 = r; if (g < g0) g0 = g; if (g > g1) g1 = g; if (b < b0) b0 = b; if (b > b1) b1 = b; mr += r; mg += g; mb += b; }
  mr /= 16; mg /= 16; mb /= 16; let crg = 0, cbg = 0;
  for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) { const i = (Math.min(by + y, bh) * w + Math.min(bx + x, bw)) * 4, g = s[i + 1] - mg; crg += (s[i] - mr) * g; cbg += (s[i + 2] - mb) * g; }
  let t; if (crg < 0) { t = r0; r0 = r1; r1 = t; } if (cbg < 0) { t = b0; b0 = b1; b1 = t; }
  const ir = (r1 - r0) / 16, ig = (g1 - g0) / 16, ib = (b1 - b0) / 16; r0 += ir; g0 += ig; b0 += ib; r1 -= ir; g1 -= ig; b1 -= ib;
  let c0 = p565(Math.min(255, r1 + 4) | 0, Math.min(255, g1 + 2) | 0, Math.min(255, b1 + 4) | 0), c1 = p565(Math.min(255, r0 + 4) | 0, Math.min(255, g0 + 2) | 0, Math.min(255, b0 + 4) | 0), bits = 0;
  if (c0 < c1) { t = c0; c0 = c1; c1 = t; t = r0; r0 = r1; r1 = t; t = g0; g0 = g1; g1 = t; t = b0; b0 = b1; b1 = t; }
  if (c0 !== c1) {
    const dr = r1 - r0, dg = g1 - g0, db = b1 - b0, k = 3 / (dr * dr + dg * dg + db * db + 1e-6);
    for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) { const i = (Math.min(by + y, bh) * w + Math.min(bx + x, bw)) * 4; let v = ((s[i] - r0) * dr + (s[i + 1] - g0) * dg + (s[i + 2] - b0) * db) * k + 0.5; v = v < 0 ? 0 : v > 3 ? 3 : v | 0; bits |= (v === 3 ? 0 : v === 0 ? 1 : v === 2 ? 2 : 3) << ((y * 4 + x) * 2); }
  }
  o[q] = c0 & 255; o[q + 1] = c0 >> 8; o[q + 2] = c1 & 255; o[q + 3] = c1 >> 8; o[q + 4] = bits & 255; o[q + 5] = (bits >> 8) & 255; o[q + 6] = (bits >> 16) & 255; o[q + 7] = (bits >>> 24) & 255;
}
const V = new Uint8Array(16);
function oneBlock(s: Uint8ClampedArray, ch: number, w: number, bx: number, by: number, bw: number, bh: number, o: Uint8Array, q: number) {
  let lo = 255, hi = 0; for (let y = 0; y < 4; y++) for (let x = 0; x < 4; x++) { const v = s[(Math.min(by + y, bh) * w + Math.min(bx + x, bw)) * 4 + ch]; V[y * 4 + x] = v; if (v < lo) lo = v; if (v > hi) hi = v; }
  o[q] = hi; o[q + 1] = lo; for (let i = 2; i < 8; i++) o[q + i] = 0; if (hi === lo) return; const k = 7 / (hi - lo);
  for (let i = 0; i < 16; i++) { const t = ((V[i] - lo) * k + 0.5) | 0, c = t === 7 ? 0 : t === 0 ? 1 : 8 - t, b = i * 3, y = q + 2 + (b >> 3), sh = b & 7; o[y] |= (c << sh) & 255; if (sh > 5) o[y + 1] |= c >> (8 - sh); }
}
function half(s: Uint8ClampedArray, w: number, h: number) { const W = Math.max(1, w >> 1), H = Math.max(1, h >> 1), o = new Uint8ClampedArray(W * H * 4), dx = w > 1 ? 4 : 0, dy = h > 1 ? w * 4 : 0; for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const a = ((h > 1 ? y * 2 : 0) * w + (w > 1 ? x * 2 : 0)) * 4, q = (y * W + x) * 4; for (let c = 0; c < 4; c++) o[q + c] = (s[a + c] + s[a + dx + c] + s[a + dy + c] + s[a + dx + dy + c] + 2) >> 2; } return o; }
async function pixels(url: string, size: number): Promise<Uint8ClampedArray | null> {
  const r = await fetch(url); if (!r.ok || !(r.headers.get('content-type') ?? '').startsWith('image')) return null;
  const b = await createImageBitmap(await r.blob(), { resizeWidth: size, resizeHeight: size, resizeQuality: 'high', premultiplyAlpha: 'none', colorSpaceConversion: 'none' });
  const c = new OffscreenCanvas(size, size), g = c.getContext('2d', { willReadFrequently: true })!; g.drawImage(b, 0, 0); b.close(); return g.getImageData(0, 0, size, size).data;
}
/** alfa-lefedettség megőrzése a kicsinyített szinteken, hogy távolról se kopaszodjon a lomb */
function keep(p: Uint8ClampedArray, cov: number) { const h = new Uint32Array(256), n = p.length / 4; for (let i = 3; i < p.length; i += 4) h[p[i]]++; let a = 0, t = 255; while (t > 1 && a < cov * n) a += h[t--]; const k = 127.5 / Math.max(8, t + 1); for (let i = 3; i < p.length; i += 4) p[i] = Math.min(255, p[i] * k); }
/** közlekedési táblák 4x4-es atlasza */
function signs(S: number): Uint8ClampedArray {
  const cv = new OffscreenCanvas(S, S), g = cv.getContext('2d', { willReadFrequently: true })!, q = S / 4; g.fillStyle = '#c9ccce'; g.fillRect(0, 0, S, S); const at = (i: number, f: () => void) => { g.save(); g.translate(((i % 4) + 0.5) * q, (Math.floor(i / 4) + 0.5) * q); g.scale(q / 200, q / 200); f(); g.restore(); };
  const T = (t: string, s: number, y = 0, c = '#111', w = '700') => { g.fillStyle = c; g.font = `${w} ${s}px "DejaVu Sans Condensed","Arial Narrow",Arial,sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText(t, 0, y + s * 0.06); }, disc = (r: number, c: string) => { g.fillStyle = c; g.beginPath(); g.arc(0, 0, r, 0, 7); g.fill(); }, tri = (r: number, c: string, up: number) => { g.fillStyle = c; g.beginPath(); for (let i = 0; i < 3; i++) { const a = -Math.PI / 2 * up + (i * 2 * Math.PI) / 3; g.lineTo(Math.cos(a) * r, Math.sin(a) * r - up * -0); } g.closePath(); g.fill(); };
  at(0, () => { g.fillStyle = '#c4161c'; g.fillRect(-100, -100, 200, 200); g.strokeStyle = '#fff'; g.lineWidth = 7; g.beginPath(); for (let i = 0; i < 8; i++) g.lineTo(Math.cos((i + 0.5) * Math.PI / 4) * 98, Math.sin((i + 0.5) * Math.PI / 4) * 98); g.closePath(); g.stroke(); T('STOP', 66, 0, '#fff'); });
  at(1, () => { g.fillStyle = '#c4161c'; g.fillRect(-100, -100, 200, 200); tri(68, '#fff', -1); });
  [30, 40, 50, 60, 70, 80, 90, 110, 130].forEach((v, i) => at(2 + i, () => { g.fillStyle = '#c4161c'; g.fillRect(-100, -100, 200, 200); disc(76, '#fff'); T(String(v), v > 99 ? 74 : 92, 0); }));
  at(11, () => { g.fillStyle = '#1b4fa0'; g.fillRect(-100, -100, 200, 200); g.fillStyle = '#fff'; g.beginPath(); g.moveTo(0, -82); g.lineTo(84, 70); g.lineTo(-84, 70); g.fill(); g.fillStyle = '#111'; g.beginPath(); g.arc(4, -38, 10, 0, 7); g.fill(); g.lineWidth = 11; g.lineCap = 'round'; g.strokeStyle = '#111'; g.beginPath(); g.moveTo(3, -22); g.lineTo(0, 12); g.lineTo(-20, 48); g.moveTo(0, 12); g.lineTo(20, 48); g.moveTo(-20, 2); g.lineTo(2, -16); g.lineTo(24, 0); g.stroke(); g.lineWidth = 6; for (let i = -3; i < 4; i++) { g.beginPath(); g.moveTo(i * 17, 56); g.lineTo(i * 19, 66); g.stroke(); } });
  at(12, () => { g.fillStyle = '#1b4fa0'; g.fillRect(-100, -100, 200, 200); g.fillStyle = '#fff'; g.fillRect(-66, -78, 132, 156); g.fillStyle = '#111'; g.fillRect(-46, -52, 92, 76); g.fillStyle = '#fff'; g.fillRect(-38, -42, 34, 30); g.fillRect(4, -42, 34, 30); g.fillStyle = '#111'; g.fillRect(-38, 26, 18, 14); g.fillRect(20, 26, 18, 14); T('BUSZ', 30, 58); });
  at(13, () => { g.fillStyle = '#f4f4f0'; g.fillRect(-100, -100, 200, 200); g.lineWidth = 10; g.strokeStyle = '#c4161c'; g.strokeRect(-92, -92, 184, 184); T('P', 130, 0, '#1b4fa0'); });
  at(14, () => { g.fillStyle = '#fff'; g.fillRect(-100, -100, 200, 200); g.fillStyle = '#f2b705'; g.fillRect(-68, -68, 136, 136); g.lineWidth = 5; g.strokeStyle = '#111'; g.strokeRect(-97, -97, 194, 194); });
  at(15, () => { g.fillStyle = '#c4161c'; g.fillRect(-100, -100, 200, 200); g.fillStyle = '#fff'; g.fillRect(-72, -18, 144, 36); });
  const d = g.getImageData(0, 0, S, S).data; for (let i = 3; i < d.length; i += 4) d[i] = 0; return d;
}
self.onmessage = async (e: MessageEvent) => {
  const { id, base, name, size, nsize, bc, alpha, cover, noN } = e.data;
  try {
    let c = name === 'a_sign' ? signs(size) : await pixels(base + 'tex/' + name + '.webp', size), n = noN || name === 'a_sign' ? null : await pixels(base + 'tex/' + name + '_n.jpg', nsize);
    if (!c) { c = new Uint8ClampedArray(size * size * 4).fill(200); } if (!n) { n = new Uint8ClampedArray(nsize * nsize * 4); for (let i = 0; i < n.length; i += 4) { n[i] = n[i + 1] = 128; n[i + 2] = 200; n[i + 3] = 255; } }
    if (alpha && name !== 'a_sign') { const m = await pixels(base + 'tex/' + name + '_a.webp', size); for (let i = 0; i < c.length; i += 4) c[i + 3] = m ? m[i] : 255; }
    if (!alpha) { const k = nsize / size; for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) c[(y * size + x) * 4 + 3] = n[((((y * k) | 0) * nsize + ((x * k) | 0)) * 4) + 2]; }
    const cm: Uint8Array[] = [], nm: Uint8Array[] = []; let cov = 0; if (cover) { for (let i = 3; i < c.length; i += 4) if (c[i] > 127) cov++; cov /= size * size; }
    for (let s = size, p = c; ; s >>= 1) { if (bc) { const B = Math.max(1, s >> 2), o = new Uint8Array(B * B * 16), l = s - 1; for (let y = 0; y < B; y++) for (let x = 0; x < B; x++) { const q = (y * B + x) * 16; oneBlock(p, 3, s, x * 4, y * 4, l, l, o, q); colorBlock(p, s, x * 4, y * 4, l, l, o, q + 8); } cm.push(o); } else cm.push(new Uint8Array(p.buffer.slice(0))); if (s === 1) break; p = half(p, s, s); if (cover && cov < 0.99) keep(p, cov); }
    if (!noN) for (let s = nsize, p = n; ; s >>= 1) { if (bc) { const B = Math.max(1, s >> 2), o = new Uint8Array(B * B * 16), l = s - 1; for (let y = 0; y < B; y++) for (let x = 0; x < B; x++) { const q = (y * B + x) * 16; oneBlock(p, 0, s, x * 4, y * 4, l, l, o, q); oneBlock(p, 1, s, x * 4, y * 4, l, l, o, q + 8); } nm.push(o); } else nm.push(new Uint8Array(p.buffer.slice(0))); if (s === 1) break; p = half(p, s, s); }
    (self as any).postMessage({ id, cm, nm }, [...cm, ...nm].map((a) => a.buffer));
  } catch (err: any) { (self as any).postMessage({ id, err: String(err?.stack ?? err) }); }
};
