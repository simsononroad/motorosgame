// Billentyűzet, egér és kontroller; átállítható gombok; a kormányt a billentyűkhöz simítja.
import { S } from './settings';
import { ctl, type Ctl } from './physics';
export const ACTIONS = { gas: 'Gáz', brake: 'Fék (első + hátsó)', left: 'Balra', right: 'Jobbra', rear: 'Hátsó fék', back: 'Testsúly hátra (egykerék)', fwd: 'Testsúly előre', up: 'Váltás fel', down: 'Váltás le', clutch: 'Kuplung', nos: 'Nitro', tuck: 'Ráhasalás', cam: 'Kameraváltás', rearview: 'Hátranézés', horn: 'Duda', light: 'Távfény', reset: 'Visszaállás', map: 'Nagy térkép', traffic: 'Forgalom ki/be', build: 'Akadálylerakó', bike: 'Motorváltás', sky: 'Napszak váltása', pause: 'Szünet', hud: 'Kijelző ki/be' } as const;
export type Act = keyof typeof ACTIONS;
export const KEYS: Record<Act, string[]> = { gas: ['KeyW', 'ArrowUp'], brake: ['KeyS', 'ArrowDown'], left: ['KeyA', 'ArrowLeft'], right: ['KeyD', 'ArrowRight'], rear: ['Space'], back: ['KeyQ'], fwd: ['KeyE'], up: ['ShiftLeft', 'PageUp'], down: ['KeyZ', 'PageDown'], clutch: ['KeyX'], nos: ['KeyF'], tuck: ['KeyB'], cam: ['KeyC'], rearview: ['KeyV'], horn: ['KeyH'], light: ['KeyL'], reset: ['KeyR'], map: ['KeyM'], traffic: ['KeyT'], build: ['KeyG'], bike: ['Tab'], sky: ['KeyN'], pause: ['Escape', 'KeyP'], hud: ['KeyU'] };
/** kontrollergombok: jobb ravasz gáz, bal ravasz kuplung, felettük a váltás */
export const PAD: Record<Act, number[]> = { gas: [7], clutch: [6], up: [5], down: [4], brake: [0], rear: [1, 2], cam: [3], nos: [10], rearview: [11], reset: [8], pause: [9], horn: [12], map: [13], traffic: [14], build: [15], left: [], right: [], back: [], fwd: [], tuck: [], light: [], bike: [], sky: [], hud: [] };
export const PADN = ['A', 'B', 'X', 'Y', 'LB', 'RB', 'LT', 'RT', 'View', 'Menu', 'Bal kar gomb', 'Jobb kar gomb', 'Kereszt fel', 'Kereszt le', 'Kereszt balra', 'Kereszt jobbra', 'Xbox'];
const KKEY = 'pecelmoto.keys', PKEY = 'pecelmoto.pad', DK = JSON.stringify(KEYS), DP = JSON.stringify(PAD);
export class Input {
  down = new Set<string>(); private hits = new Set<Act>(); c: Ctl = ctl(); private st = 0; private pad: Gamepad | null = null; private pprev: boolean[] = []; usingPad = false; mx = 0; my = 0; mdx = 0; mdy = 0; wheel = 0; drag = false; btn = 0; enabled = true; capture: ((code: string) => void) | null = null; onAct?: (a: Act) => void; lookX = 0; lookY = 0; ai: ((c: Ctl) => void) | null = null; names = new Map<string, string>();
  constructor(public el: HTMLElement) {
    try { const j = JSON.parse(localStorage.getItem(KKEY) || '{}'); for (const a of Object.keys(KEYS) as Act[]) if (Array.isArray(j[a])) KEYS[a] = j[a]; const p = JSON.parse(localStorage.getItem(PKEY) || '{}'); for (const a of Object.keys(PAD) as Act[]) if (Array.isArray(p[a])) PAD[a] = p[a].filter((n: unknown) => typeof n === 'number'); } catch { /* alap gombok */ }
    addEventListener('keydown', (e) => { if (this.capture) { e.preventDefault(); const f = this.capture; this.capture = null; f(e.code); return; } if ((e.target as HTMLElement)?.tagName === 'INPUT' && (e.target as HTMLInputElement).type === 'text') return; if (e.ctrlKey || e.metaKey || e.altKey) return; const a = this.actOf(e.code); if (a) this.usingPad = false; if (a && (this.enabled || a === 'pause')) { if (['Tab', 'Space', 'ArrowUp', 'ArrowDown', 'ArrowLeft', 'ArrowRight', 'PageUp', 'PageDown'].includes(e.code) && this.enabled) e.preventDefault(); if (!e.repeat) { this.hits.add(a); this.onAct?.(a); } } this.down.add(e.code); this.usingPad = false; });
    addEventListener('keyup', (e) => this.down.delete(e.code)); addEventListener('blur', () => { this.down.clear(); this.drag = false; });
    el.addEventListener('mousemove', (e) => { this.mdx += e.clientX - this.mx; this.mdy += e.clientY - this.my; this.mx = e.clientX; this.my = e.clientY; }); el.addEventListener('mousedown', (e) => { this.drag = true; this.btn = e.button; }); addEventListener('mouseup', () => (this.drag = false)); el.addEventListener('wheel', (e) => { this.wheel += Math.sign(e.deltaY); }, { passive: true }); el.addEventListener('contextmenu', (e) => e.preventDefault());
    (navigator as any).keyboard?.getLayoutMap?.().then((m: any) => m.forEach((v: string, k: string) => this.names.set(k, v.toUpperCase()))).catch(() => {});
  }
  actOf(code: string): Act | null { for (const a of Object.keys(KEYS) as Act[]) if (KEYS[a].includes(code)) return a; return null; }
  key(code: string) { const N: Record<string, string> = { ArrowUp: '↑', ArrowDown: '↓', ArrowLeft: '←', ArrowRight: '→', Space: 'Szóköz', ShiftLeft: 'Shift', ShiftRight: 'Jobb Shift', Escape: 'Esc', PageUp: 'PgUp', PageDown: 'PgDn', Enter: 'Enter', Tab: 'Tab' }; return N[code] ?? this.names.get(code) ?? code.replace(/^(Key|Digit|Numpad)/, ''); }
  label(a: Act) { return this.usingPad && PAD[a].length ? PADN[PAD[a][0]] : KEYS[a][0] ? this.key(KEYS[a][0]) : '–'; }
  bindPad(a: Act, i: number) { for (const b of Object.keys(PAD) as Act[]) PAD[b] = PAD[b].filter((k) => k !== i); PAD[a] = [i, ...PAD[a].slice(1)]; localStorage.setItem(PKEY, JSON.stringify(PAD)); }
  /** a most lenyomott gombok ne számítsanak új lenyomásnak */
  sync() { Input.gamepad()?.buttons.forEach((b, i) => (this.pprev[i] = b.pressed)); this.hits.clear(); }
  resetKeys() { Object.assign(KEYS, JSON.parse(DK)); Object.assign(PAD, JSON.parse(DP)); localStorage.removeItem(KKEY); localStorage.removeItem(PKEY); }
  /** a csatlakoztatott kontroller; ha a böngésző nem ismeri a kiosztását, akkor is az első */
  static gamepad(): Gamepad | null { const L = [...(navigator.getGamepads?.() ?? [])].filter((g): g is Gamepad => !!g && g.connected); return L.find((g) => g.mapping === 'standard') ?? L.find((g) => g.buttons.length >= 10 && g.axes.length >= 4) ?? null; }
  bind(a: Act, code: string) { for (const b of Object.keys(KEYS) as Act[]) KEYS[b] = KEYS[b].filter((k) => k !== code); KEYS[a] = [code, ...KEYS[a].slice(1)]; localStorage.setItem(KKEY, JSON.stringify(KEYS)); }
  is(a: Act) { if (KEYS[a].some((k) => this.down.has(k))) return true; return PAD[a].some((i) => !!this.pad?.buttons[i]?.pressed); }
  hit(a: Act) { const h = this.hits.has(a); this.hits.delete(a); return h; }
  private val(a: Act) { if (KEYS[a].some((k) => this.down.has(k))) return 1; return this.pv(a); }
  private pv(a: Act) { let v = 0; for (const i of PAD[a]) v = Math.max(v, this.pad?.buttons[i]?.value ?? 0); return v; }
  private kv(a: Act) { return KEYS[a].some((k) => this.down.has(k)) ? 1 : 0; }
  rumble(s: number, w: number, ms: number) { if (S.vib > 0 && this.usingPad) (this.pad as any)?.vibrationActuator?.playEffect?.('dual-rumble', { duration: ms, strongMagnitude: Math.min(1, s * S.vib), weakMagnitude: Math.min(1, w * S.vib) }).catch?.(() => {}); }
  /** képkockánként: gombok → vezérlés; v = sebesség m/s, air = levegőben */
  update(dt: number, v: number, air: boolean): Ctl {
    const c = this.c; this.pad = Input.gamepad(); const p = this.pad;
    if (p) { p.buttons.forEach((b, i) => { if (b.pressed && !this.pprev[i]) { this.usingPad = true; for (const a of Object.keys(PAD) as Act[]) if (PAD[a].includes(i)) { this.hits.add(a); if (this.enabled || a === 'pause') this.onAct?.(a); } } this.pprev[i] = b.pressed; }); if (Math.abs(p.axes[0]) > 0.3) this.usingPad = true; } else this.usingPad = false;
    const dz = (x: number) => { const a = Math.abs(x); return a < S.dead ? 0 : Math.sign(x) * Math.pow((a - S.dead) / (1 - S.dead), S.curve); };
    if (this.ai) { this.ai(c); return c; } if (!this.enabled) { c.thr = 0; c.steer = 0; c.bf = c.br = 0; c.lean = 0; c.up = c.down = c.nos = false; c.tuck = 0; c.clutch = 0; this.hits.clear(); return c; }
    const k = (this.val('right') ? 1 : 0) - (this.val('left') ? 1 : 0), js = p ? dz(p.axes[0]) : 0; let t = Math.abs(js) > 0.01 ? js : k; const kb = Math.abs(js) <= 0.01;
    // nagy sebességnél finomabb, visszatérésnél gyorsabb
    const rate = kb ? (k === 0 ? 5.5 : Math.sign(k) !== Math.sign(this.st) && Math.abs(this.st) > 0.02 ? 8 : 2.6 / (1 + v * 0.018)) * S.kspeed : 14; const lim = kb ? 1 - 0.42 * Math.min(1, Math.max(0, (v - 12) / 55)) : 1; t *= lim * Math.min(1.25, S.sens); this.st += Math.max(-rate * dt, Math.min(rate * dt, t - this.st)); c.steer = Math.max(-1, Math.min(1, this.st));
    // ravaszok: a gáz állítható ponton kezd fogni és telik meg; a kuplung a fogáspont körül csúszik
    const lin = (v: number, a: number, b: number) => Math.max(0, Math.min(1, (v - a) / Math.max(0.05, b - a))), ry = p ? p.axes[3] : 0; c.thr = Math.max(this.kv('gas'), lin(this.pv('gas'), S.tr0, S.tr1)); const b = this.kv('brake'), pb = Math.max(this.pv('brake'), S.rsb ? lin(ry, Math.max(0.12, S.dead), 0.95) : 0); c.bf = Math.max(b, pb); c.br = Math.max(b * 0.7, this.val('rear')); let L = this.val('back') - this.val('fwd'); if (p && Math.abs(p.axes[1]) > 0.25) L += dz(p.axes[1]); if (air && !L && kb) L = 0; c.lean = Math.max(-1, Math.min(1, S.invert ? -L : L)); c.nos = this.is('nos'); c.clutch = Math.max(this.kv('clutch'), lin(this.pv('clutch'), S.clb - 0.22, S.clb + 0.22));
    c.tuck = this.is('tuck') || (S.autotuck && v > 27 && c.thr > 0.85 && Math.abs(c.steer) < 0.55) ? 1 : 0; c.up = this.hit('up'); c.down = this.hit('down');
    if (p) { this.lookX = dz(p.axes[2]); this.lookY = S.rsb ? Math.min(0, dz(ry)) : dz(ry); } else this.lookX = this.lookY = 0; return c;
  }
  endFrame() { this.mdx = this.mdy = 0; this.wheel = 0; }
}
