// Közös típusok és azonosítók (egyezzen a tools/world/*.py-nal)
export const CLS = ['motorway', 'trunk', 'primary', 'secondary', 'tertiary', 'unclassified', 'residential', 'living_street', 'service', 'track', 'path', 'footway', 'cycleway', 'ramp', 'link', 'rail', 'light_rail', 'stream', 'shore'] as const;
export const C = Object.fromEntries(CLS.map((c, i) => [c, i])) as Record<(typeof CLS)[number], number>;
export const PRIO = [10, 9.5, 9, 8, 7, 6, 5, 4.5, 4, 2, 1, 1.2, 1.1, 8.5, 7.5, 9.8, 9.7, 0.5, 0.2];
export const isDrive = (c: number) => c <= 9 || c === 13 || c === 14;
/** felület-rétegek a "surf" textúratömbben */
export const SURF = ['s_asphalt', 's_asphalt2', 's_concrete', 's_paver', 's_slab', 's_gravel', 's_track', 's_ballast', 's_plaster', 's_plaster2', 's_roofred', 's_roofbrown', 's_roofgrey', 's_metal', 's_concwall', 's_brick', 's_wood', 's_stone', 's_bitumen', 's_rust', 'a_window', 'a_door', 'a_shop', 'a_sign'] as const;
export const LEAF = ['l_broad', 'l_birch', 'l_plum', 'l_bush', 'l_chestnut', 'l_conifer', 'l_hedge', 'l_grass', 'l_meadow', 'l_wheat', 'l_flowers', 'l_corn', 'x_bark'] as const;
export const L = Object.fromEntries(LEAF.map((c, i) => [c, i])) as Record<(typeof LEAF)[number], number>;
export const S = Object.fromEntries(SURF.map((c, i) => [c, i])) as Record<(typeof SURF)[number], number>;
export const GROUND = ['g_grass', 'g_meadow', 'g_forest', 'g_dirt', 'g_crop', 'g_stubble', 'g_gravel', 'g_rock'] as const;
/** egy m-re eső textúraismétlés (1/csempeméret) felületenként */
export const SURF_SCALE = [1 / 4.5, 1 / 5, 1 / 3, 1 / 1.6, 1 / 1.8, 1 / 2.2, 1 / 3, 1 / 2.4, 1 / 3, 1 / 3.2, 1 / 2.1, 1 / 2.3, 1 / 2.4, 1 / 2.2, 1 / 3, 1 / 1.5, 1 / 2, 1 / 1.6, 1 / 4, 1 / 2, 1, 1, 1, 1];
/** fizikai felület a csúszáshoz/hanghoz */
export const enum Phys { Asphalt = 0, Concrete = 1, Paver = 2, Gravel = 3, Rail = 4, Water = 5, Dirt = 6, Grass = 7, Forest = 8, Wood = 9, Metal = 10, Ice = 11, Oil = 12, Sand = 13, Mud = 14, Boost = 15 }
export const GRIP = [1.0, 0.95, 0.86, 0.62, 0.5, 0.25, 0.6, 0.55, 0.55, 0.8, 0.72, 0.12, 0.16, 0.5, 0.38, 1.0];
export const ROLL = [0.013, 0.013, 0.016, 0.045, 0.06, 0.35, 0.05, 0.07, 0.075, 0.02, 0.015, 0.01, 0.013, 0.1, 0.12, 0.01];
export interface Meta { x0: number; z0: number; chunk: number; ncx: number; ncz: number; places: { n: string; k: string; x: number; z: number }[] }
export interface MeshData { pos: Float32Array; nor: Int8Array; idx: Uint32Array; [k: string]: any }
export interface ChunkResult {
  key: string; cx: number; cz: number; lod: number; ms: number;
  ground: MeshData | null; road: MeshData | null; build: MeshData | null; cut: MeshData | null; leaf: MeshData | null; water: MeshData | null; wire: Float32Array | null;
  /** x,y,z,yaw,scale,aux,kind */
  inst: Float32Array | null;
  /** 1 m-es foglaltság: 0 szabad, 1 út/járda, 2 épület */
  mask?: Uint8Array | null;
  /** ütközés: járható felület és szilárd falak */
  col: { pos: Float32Array; idx: Uint32Array; mat: Uint8Array; bvh: any } | null;
  solid: { pos: Float32Array; idx: Uint32Array; mat: Uint8Array; bvh: any } | null;
  minY: number; maxY: number;
}
