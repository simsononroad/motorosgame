// A natív és a webes motorhang mintánkénti összevetése: node tools/desktop/hangproba.mjs
import { execFileSync } from 'node:child_process'; import fs from 'node:fs'; import { EngineSynth } from '../../public/audio/engine.js';
Math.random = () => 0.5; const X = process.env.CARGO_TARGET_DIR + '/release/examples/hang';
for (const [m, r, l] of [['nx500', 1500, 0], ['nx500', 6500, 1], ['s1000rr', 12500, 1], ['varadero125', 9000, 0.6], ['s51', 5000, 0.1], ['lowrider', 3000, 0.8], ['r7', 8000, 0.9]]) {
  const f = `.cache/tmp/hang-${m}-${r}.f32`, p = JSON.parse(execFileSync(X, [f, m, r, l])); const b = fs.readFileSync(f), N = new Float32Array(b.buffer, b.byteOffset, b.length / 4); const e = new EngineSynth(48000, p.snd, { ...p, seed: 41 }); e.set(r, l, 0, 0); let d = 0, s = 0, mx = 0, k = 0;
  for (let q = 0; q < 375; q++) { const E = new Float32Array(128), I = new Float32Array(128); e.run(E, I, 128); for (let i = 0; i < 128; i++, k++) { const v = E[i] * 0.85 + I[i] * 0.42, x = v - N[k]; d += x * x; s += v * v; mx = Math.max(mx, Math.abs(x)); } }
  console.log(m.padEnd(12), String(r).padStart(6), l, 'jel', Math.sqrt(s / k).toFixed(4), 'eltérés', (20 * Math.log10(Math.sqrt(d / s) + 1e-12)).toFixed(1), 'dB, legnagyobb', mx.toExponential(1));
}
