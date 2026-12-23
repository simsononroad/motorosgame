// Játékos mentése: pénz, motorok, tuning, eredmények, saját pályák.
import { STARTER, SPEC } from '../bikes/specs';
import { STOCK, type Build } from '../bikes/tuning';
export interface Owned { id: string; b: Build; km: number; plate: string }
/** egy lerakott akadály: típus, hely, irány, méretarány */
export interface Placed { t: string; x: number; y: number; z: number; r: number; s?: number; p?: number }
export interface Layout { id: string; n: string; map: 'free' | 'pecel' | 'random'; seed?: number; biome?: number; km?: number; o: Placed[]; route?: string; at: number }
export interface Save { v: number; money: number; bikes: Owned[]; cur: number; free: string; freeB: Record<string, Partial<Build>>; /** a szabad motorozás tuningja típusonként; a verseny motorjaitól és pénzétől független */ tun: Record<string, Build>; best: Record<string, number>; wins: number; races: number; pod: number; km: number; lay: Layout[]; free_o: Placed[]; name: string; seen: Record<string, number>; pos?: [number, number, number]; /** kilométeróra motortípusonként */ kmB: Record<string, number> }
const KEY = 'pecelmoto.save'; const fresh = (): Save => ({ v: 1, money: 500, bikes: [{ id: STARTER, b: { ...STOCK }, km: 0, plate: plateNo() }], cur: 0, free: STARTER, freeB: {}, tun: {}, best: {}, wins: 0, races: 0, pod: 0, km: 0, lay: [], free_o: [], name: 'Te', seen: {}, kmB: {} });
export function plateNo() { const L = 'ABCDEFGHJKLMNPRSTUVXYZ', r = () => L[Math.floor(Math.random() * L.length)]; return `AA${r()}${r()} ${String(Math.floor(Math.random() * 900) + 100)}`; }
/** a saját motor rendszáma, különben a típushoz tartozó állandó rendszám */
export function plateOf(id: string) { const o = P.bikes.find((b) => b.id === id); if (o) return o.plate; let n = 7; for (const c of id) n = (n * 31 + c.charCodeAt(0)) >>> 0; const L = 'ABCDEFGHJKLMNPRSTUVXYZ'; return `AA${L[n % 22]}${L[(n >>> 5) % 22]} ${100 + ((n >>> 9) % 900)}`; }
export let P: Save = fresh();
export function loadSave() { try { const j = JSON.parse(localStorage.getItem(KEY) || 'null'); if (j && Array.isArray(j.bikes) && j.bikes.length) { P = { ...fresh(), ...j }; P.bikes = P.bikes.filter((b) => SPEC[b.id]).map((b) => ({ ...b, b: { ...STOCK, ...b.b } })); if (!P.bikes.length) P.bikes = fresh().bikes; P.cur = Math.min(P.cur, P.bikes.length - 1); if (!SPEC[P.free]) P.free = STARTER; P.tun = Object.fromEntries(Object.entries(P.tun ?? {}).filter(([k]) => SPEC[k]).map(([k, b]) => [k, { ...STOCK, ...b }])); } } catch { /* sérült mentés: új játék */ } }
let t: any = 0; export function save() { clearTimeout(t); t = setTimeout(saveNow, 250); }
let frozen = false; const KEYS_ = ['save', 'settings', 'keys', 'pad'].map((k) => 'pecelmoto.' + k);
/** a teljes mentés (pénz, motorok, pályák, beállítások, gombok) egyetlen szövegként */
export function exportAll() { saveNow(); const k: Record<string, string> = {}; for (const n of KEYS_) { const v = localStorage.getItem(n); if (v) k[n] = v; } return JSON.stringify({ app: 'pecelmoto', v: 1, k }); }
/** visszatöltés; hibás fájlnál hamis, és semmi nem változik. Utána újra kell tölteni az oldalt. */
export function importAll(t: string) { try { const j = JSON.parse(t), k = j?.k; if (j?.app !== 'pecelmoto' || typeof k !== 'object' || typeof k['pecelmoto.save'] !== 'string') return false; const sv = JSON.parse(k['pecelmoto.save']); if (!Array.isArray(sv?.bikes) || !sv.bikes.length || !Number.isFinite(sv.money)) return false; for (const n of KEYS_) if (n in k) JSON.parse(k[n]); frozen = true; for (const n of KEYS_) if (typeof k[n] === 'string') localStorage.setItem(n, k[n]); return true; } catch { return false; } }
export function saveNow() { if (frozen) return; try { localStorage.setItem(KEY, JSON.stringify(P)); } catch { /* nincs tárhely */ } }
export function resetSave() { P = fresh(); saveNow(); }
export const cur = () => P.bikes[P.cur];
export function pay(n: number) { if (P.money < n) return false; P.money -= n; save(); return true; }
export const usd = (n: number) => '$' + Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ' ');
