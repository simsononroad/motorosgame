// TypeScript-modul futtatása Node alatt: node tools/test/bundle.mjs <belépő.ts> <kimenet.mjs>
import { rolldown } from 'rolldown'; import { resolve } from 'node:path'; const [i, o] = process.argv.slice(2);
const b = await rolldown({ input: resolve(i), platform: 'node', external: ['three', 'three-mesh-bvh', 'earcut'], logLevel: 'silent' }); await b.write({ file: o, format: 'esm' }); await b.close();
