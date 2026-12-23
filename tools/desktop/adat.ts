// A közös adattáblák (motorok, kalibráció, alkatrészek) átadása a Rust-változatnak: bash tools/desktop/adat.sh
import { writeFileSync } from 'node:fs'; import { SPECS } from '../../src/bikes/specs'; import { CAL } from '../../src/bikes/cal'; import { PARTS } from '../../src/bikes/tuning';
writeFileSync('desktop/src/bikes/adat.json', JSON.stringify({ specs: SPECS, cal: CAL, parts: PARTS })); console.log('motorok', SPECS.length);
