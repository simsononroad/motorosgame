// Versenyútvonalak a valódi utakon (Pécel, M0, Kistarcsa…): a kitűzött pontok között az úthálózat adja a nyomvonalat.
import type { Graph, PathPt } from '../world/graph';
import { C } from '../world/types';
export interface Route { id: string; n: string; info: string; closed: boolean; /** egyirányú szabály nélkül (lezárt pálya) */ free: boolean; /** kitűzött pontok: x, z, legfeljebb milyen osztályú út (alap: 4 = összekötő út) */ w: number[][] }
export const ROUTES: Route[] = [
  { id: 'belvaros', n: 'Péceli belváros', info: 'Szűk utcák, éles kanyarok a központban és a domboldalon.', closed: true, free: true, w: [[224, -202], [620, -420], [1000, 230, 6], [420, 620, 6], [-420, -180]] },
  { id: 'dombok', n: 'Péceli dombok', info: 'Fel az Apácadombra, a Levendulás mellett, vissza a központba.', closed: true, free: true, w: [[224, -202], [725, 577, 6], [1118, 935, 6], [760, 1000, 6], [300, 1150], [-350, 700, 6]] },
  { id: 'm0kor', n: 'M0 kör', info: 'Fel az autóútra Pécelnél, fordulás Nagytarcsánál. Itt számít a végsebesség.', closed: true, free: false, w: [[-2300, -144, 1], [-2884, -1868, 1], [-4332, -2360, 13], [-4577, -2225, 1], [-2744, -1698, 1], [-2363, -420, 1]] },
  { id: 'm0', n: 'Pécel – M0 – Kistarcsa', info: 'A városból ki az M0-ásra, majd le Kistarcsa főutcájáig.', closed: false, free: false, w: [[-420, -180], [-2300, -144, 1], [-5077, -2271, 1], [-6138, -3064, 1], [-5872, -6164]] },
  { id: 'isaszeg', n: 'Pécel – Isaszeg', info: 'Országút az erdő szélén, gyors ívekkel.', closed: false, free: true, w: [[224, -202], [4513, -4563]] },
  { id: 'maglod', n: 'Pécel – Maglód', info: 'Dombokon át dél felé: kevés ház, hosszú egyenesek.', closed: false, free: true, w: [[224, -202], [1325, 4930]] },
  { id: 'kistarcsa', n: 'Kistarcsai kör', info: 'Kistarcsa utcái körben, derékszögű sarkokkal.', closed: true, free: true, w: [[-5872, -6164, 6], [-5400, -6480, 6], [-5000, -6000, 6], [-5644, -5223, 6], [-6300, -5600, 6]] },
];
/** az útvonal pontsora; null, ha valahol nincs összeköttetés */
export function routePath(G: Graph, R: Route): { P: PathPt[]; bad: [number, number][] } | null {
  const ids = R.w.map(([x, z, m = 4]) => { const big = (n: number) => G.nodes[n].e.some((e) => { const c = G.edges[e].cls; return m === 13 ? c === 13 : c <= m && (m < 2 || c > 1); }); let b = -1, bd = 1e18; for (let i = 0; i < G.nodes.length; i++) { const n = G.nodes[i], d = (n.x - x) ** 2 + (n.z - z) ** 2; if (d < bd && n.e.length > 1 && big(i)) { bd = d; b = i; } } return b; }); if (R.closed) ids.push(ids[0]);
  let L: { e: number; f: boolean }[] = []; const cost = (e: { cls: number; len: number }) => e.len * (e.cls <= C.tertiary || e.cls >= 13 ? 1 : e.cls <= C.residential ? 1.3 : 5), used = new Set<number>();
  for (let i = 0; i + 1 < ids.length; i++) { if (ids[i] === ids[i + 1]) continue; const r = G.route(ids[i], ids[i + 1], { free: R.free, avoid: used, cost }) ?? G.route(ids[i], ids[i + 1], { free: R.free, cost }) ?? G.route(ids[i], ids[i + 1], { free: true, cost }); if (!r) return null; for (const q of r) used.add(q.e); L.push(...r); }
  // oda-vissza kitérők kivágása
  for (let k = 0; k < L.length; k++) { const a = L[k], b = L[k + 1]; if (b && a.e === b.e && a.f !== b.f) { L.splice(k, 2); k = Math.max(-1, k - 2); } } while (R.closed && L.length > 2 && L[0].e === L[L.length - 1].e && L[0].f !== L[L.length - 1].f) L = L.slice(1, -1);
  if (L.length < 2) return null; const P = G.polyline(L), N = G.w.net, bad: [number, number][] = []; if (R.closed) { const a = P[0], b = P[P.length - 1]; if (Math.hypot(a.x - b.x, a.z - b.z) > 0.05) P.push({ ...a }); }
  // hidak, alagutak: oda nem kerül akadály
  for (const { e } of L) { const E = G.edges[e], A = N.attr[N.sa[E.i0]]; if (A.br || A.tu || A.ly > 0 || A.rb) { const m = (E.i0 + E.i1) >> 1; bad.push([N.x[m], N.z[m]]); } for (let i = E.i0; i < E.i1; i++) { const q = N.attr[N.sa[i]]; if (q.br || q.tu || q.ly > 0 || q.rb) bad.push([N.x[i], N.z[i]], [N.x[i + 1], N.z[i + 1]]); } }
  return { P, bad };
}
