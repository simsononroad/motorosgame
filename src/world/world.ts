// Egy pálya világa: adatok, területkezelő, növényzet, táblák, távoli domborzat. Pécel vagy véletlen pálya.
import * as THREE from 'three';
import { ChunkManager } from './chunks';
import { makeFar } from './far';
import type { Mats } from './materials';
import type { Props } from './props';
import { Signs } from './signs';
import { Vegetation } from './veg';
import type { WorldData } from './worldData';
export class World {
  cm: ChunkManager; veg: Vegetation; signs: Signs; far: THREE.Mesh; group = new THREE.Group();
  constructor(public data: WorldData, public mats: Mats, public tex: any, r: THREE.WebGLRenderer, public props: Props, init: any) {
    this.veg = new Vegetation(data, tex.leaf.c, r, true); (mats as any).hedge = this.veg.hedge; this.signs = new Signs(data, mats.build); this.far = makeFar(data, mats.far); this.cm = new ChunkManager(data, mats, init); this.group.add(this.veg.group, this.signs.group, this.far, this.cm.group); this.cm.onChunk = (c) => { this.veg.onChunk(c); props.onChunk(); }; this.cm.onDrop = () => { this.veg.onDrop(); props.onChunk(); };
  }
  update(cam: THREE.PerspectiveCamera, v: THREE.Vector3, budget = 3) { this.cm.update(cam.position, v, budget); this.veg.update(this.cm, cam); this.props.update(this.cm, cam.position); this.signs.update(cam.position); }
  dispose() { this.cm.dispose(); this.group.removeFromParent(); this.far.geometry.dispose(); this.props.onChunk(); }
}
