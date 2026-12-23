# Péceli motorozás – felépítés

Webes 3D motoros játék (three.js WebGL2 + TypeScript + Vite). Felület: magyar.

## Rögzített döntések
- Motormodellek: saját modellezés Blenderben (bpy, `tools/bikes/*.py`), fotók + gyári méretek alapján. A felhasználó ezt kérte.
- Térkép: OpenStreetMap (ODbL, "© OpenStreetMap contributors" kötelező a játékban), nem Google.
- Textúra/ég: Poly Haven CC0. Letöltési cache: `.cache`, a játékba a `public/tex`, `public/sky` kerül.
- Célgép: Radeon iGPU (2 CU), 1080p -> minőségi szintek + dinamikus felbontás kötelező.
- Nyers térképadat: `tools/data/` (raw OSM + DEM), sütés: `tools/bake_world.py`.

## Koordináták
Origó: lat0 47.4893, lon0 19.3417 (Pécel). x = kelet (m), y = fel, z = dél (m). Észak = -z.

## Világ
- `public/world/`: dem.bin (alap domborzat), roads (gráf + magasságok), buildings, landuse raszter, extra (kerítés, oszlop, jelzőtábla...).
- A chunkokat (256 m) web workerek építik (`src/world/chunkWorker.ts`), BVH-val együtt.
- Talajlekérdezés: SOHA nem height(x,z), hanem sugár a motor saját "le" irányában a chunkok BVH-ján (hurok, felüljáró miatt).
- Szakadék ("hole volume"): orientált téglatest; a terep/út shader eldobja a pixeleket, az ütközés átugorja, külön falmesh készül.

## Terek (felhasználói kérés)
Pécel terei, parkjai, játszóterei legyenek kidolgozva: burkolat, padok, fák, lámpák, szobor/emlékmű, játékok, buszmegálló.
Referencia: mapillary.com utcaképek (csak nézni, képeket nem mentünk a játékba). Forrás: OSM leisure/amenity/place + `tools/world/squares.py`.

## Motorok
- Egyetlen spec tábla: `src/bikes/specs.ts` (tömeg, nyomatékgörbe, áttételek, légellenállás, gyújtási sorrend, ár).
  Fizika, mérőpad, bolt, tuning és hang MIND ebből olvas.
- GLB csomópontnevek: `wheel_f`, `wheel_r`, `steer` (villa+kormány+első kerék), `swingarm`, `body`, `exhaust_stock`, `exhaust_*`.
  Festhető anyagok: `paint_a`, `paint_b`, `paint_c`; matricamaszk UV: oldalnézeti vetítés.

### Műszerfal (felhasználói követelmény)
Minden motor műszerfala MŰKÖDIK: élő sebesség, fordulatszám, fokozat, pontos idő, üzemanyagszint, megtett km (+ napi km, vízhő).
Belső nézetből is olvasható. A GLB-ben `dash_screen` nevű, 0..1 UV-jű felület; a tartalmát `src/bikes/dashboard.ts` rajzolja CanvasTexture-re.
Stílus motoronként a specből (`dash`): pl. Transalp és S1000RR színes TFT, Varadero 125 mutatós (analóg) műszer, mások LCD.

## Játékmódok
1. Szabad motorozás: nyílt Pécel + M0, MINDEN motor elérhető, végtelen pénzzel tuningolható (választólap vagy szünet → Tuning). Az itteni tuning a mentés `tun` mezőjében van motortípusonként, a verseny pénzét és motorjait nem érinti; `ui.build(id)` / `build_of(id)`: `tun` → saját versenymotor → gyári.
2. Verseny: (a) véletlen pálya szakadékokkal, (b) Pécel + M0. Pénz: 1. > 2. > 3. > 0. Bolt, festés, műhely, mérőpad.
3. Szerkesztő: akadályok mindhárom térképen, menthető.

## Tervezési csapdák
- Mindig legyen ingyen kezdőmotor (Varadero 125).
- Ugratók/hurkok sebessége a motorosztályhoz igazodik; checkpoint után legyen elég nekifutás, vagy gurulva éledjen újra.
- Generált pályát az AI-nak végig kell tudnia mennie (automata teszt).
- Legalább 5 induló, hogy legyen 4. hely.

## Teszt
`window.__game` debug API (teleport, sebesség, autopilot, pénz). Playwright-core + ~/.cache/ms-playwright chromium.

## Állás és folytatás
Az érvényes állás és a következő lépés: `docs/FOLYTATAS.md`. Az alábbi a 2026-12-22 22:38-as állapot, a tervek még érvényesek.

**Kész és ellenőrzött:** Pécel + M0 világ, öt motor modellje (Varadero 125, Transalp, NX 500, R7, S1000RR), fizika, motoros, kamerák és tükrök, hang, forgalom.

**Megírva, de még semmi nem használja, képernyőn nem volt kipróbálva (csak típusellenőrzés):**
- `src/game/solid.ts` – `Solid` testépítő (box, prism, cyl, tube, torus, ball, grid, push/pop), `MT` anyagok, `FX` különleges felületek, `view(mat)` ütközőháló, `solidMat(P)`. Előtte `initSolid(tex.surf)` kell.
- `src/render/particles.ts` – `Particles`: `add('smoke'|'fire'|'spark'|'water', x, y, z, {...})`, `update(dt)`, `clear()`, `mesh`.

**Nincs kész:** `src/game/obstacles.ts`, `src/game/race.ts`, `src/world/randomWorld.ts` (csak hibát dob), pályaszerkesztő, `src/ui/*` (menü, kijelző, térkép, bolt, festés, műhely, mérőpad, beállítások felülete), a `specs.ts` további 17 motorjának modellje, `daycycle` beállítás, végteszt.

**Terv az akadályokhoz és versenyekhez**
- `obstacles.ts`: `set(Placed[])`, `add`, `remove`, `update(dt, t, riders)`, `mods(track): LineMod[]`, `ents(): Ent[]` (→ `traffic.setExtra`), `clear()`. Testek: `Collider.bodies`, szakadék: `Collider.holes` + `U.uHoleA/B/N`.
- Lyuk: A = (x, z, c, s), B = (hx, hz, top, depth); helyi x = dx·c + dz·s, helyi z = −dx·s + dz·c. A `Box` előjele ettől eltér: helyi x = dx·c − dz·s, helyi z = dx·s + dz·c.
- Hurok: `BikeSim.guide` középre segít; belépő sebesség kb. √(5·g·r). Szakadék és hurok mérete a motorosztályhoz igazodjon, minden ellenőrzőpont után legyen nekifutás.
- Verseny: `game.rivals`, `game.onRespawn` (utolsó ellenőrzőpont), `game.onDead`, `game.onAct`, `game.steps`; ellenfelek: `Driver` + `mods`. Világváltás után `game.bind()`.
- Még nem volt tesztelve: ugrató, hurok, mozgó test, lyuk, éjszakai lámpák, vizes út, gamepad, kipufogók látványa, 1080p sebesség.

**Ellenőrzés:** `npx tsc --noEmit`; `node tools/test/ride.mjs '<query>' '<async js>'`; `node tools/test/tour.mjs <motor>`; `tools/test/roadcheck.ts`; szalagkorlátok: `desktop/examples/korlat.rs` + `tools/world/korlat.py`, `korlat_kereszt.py`.

## Kódtérkép és szabályok (referencia új beszélgetéshez)

**Irányok.** x = kelet, y = fel, z = dél. A motor saját terében x = bal, y = fel, z = előre. `yaw = atan2(ux, uz)`; az (ux,uz) irány jobb keze (−uz, ux). Oldaltávolság, görbület, kormány, dőlés, `sim.al`: pozitív = jobbra.
Ütköződoboz (`Box`): `lx = rx*c − rz*s`, `lz = rx*s + rz*c`. **A lyuk (`Hole`) eltér:** `a = dx*c + dz*s`, `b = −dx*s + dz*c`; `U.uHoleA = (x, z, c, s)`, `U.uHoleB = (hx, hz, tető, mélység)`.

**Világ megjelenítése.** 256 m-es chunkok; LOD0 4 m-es rács 430 m-ig, LOD1 8 m-es 850 m-ig, LOD2 1024 m-es csempék 3000 m-ig. Saját ShaderMaterial-ok közös `U` uniformokkal, fordított mélységpuffer, dinamikus felbontás.
`src/world`: `worldData.ts` (`RoadNet`, `loadPecel`), `terrain.ts` (talaj, út alá szorítás), `chunkBuild.ts` + `chunkWorker.ts` (`buildChunk`, `buildTile`, BVH), `chunks.ts` (`ChunkManager`), `meshBuilder.ts` (`MB`, `CB`), `shaders.ts` (`roadF` jelek: 1 főút, 2 autópálya, 3 ráhajtó, 4 szaggatott, 5 egyirányú, 9 zúzottkő, 10 padka, 21 zebra, 22 stop, 23 elsőbbség; maszk: 1 közép, 2 bal, 4 jobb), `materials.ts` (`U`), `graph.ts` (`Graph.route/polyline`, `Track.from/at/project/profile`), `veg`, `props`, `signs`, `sky`, `far`, `textures`, `randomWorld.ts` (még csak hibát dob; terv: `createRandomWorld(opts): WorldData`).

**Játék (`src/game`).**
- `game.ts` `Game`: `start, bind, spawn(id, build, at), respawn, roadSpot(x, z, yaw, y), drive(from, to, opts), tick`; mezők: `rivals, onAct, onDead, onRespawn, respawnWait, steps, auto, mode ('menu'|'free'|'race'|'edit'), say, focus, vel`. Világváltás után `bind()`. Saját kamerás kép: `g.e.render(1/60, g.focus, g.vel)`. A játékos helye: `g.me.sim.x / .z`.
- `physics.ts` `BikeSim`: `place(x, y, z, yaw, v, up?), step, shift, crash, pose, guide, draft, ghost, speedMul, onCrash/onLand/onShift/onHit`; vezérlés `Ctl {steer, thr, bf, br, lean, up, down, nos, tuck, clutch}`.
- `collide.ts`: `ColBody, Hole, Box, Collider(cm|null, floorY, floorMat)` (`bodies, holes, boxes, ray, sphere`).
- `driver.ts` `Driver` (`lane, push, mods, vmul, skill, done, stuck, lost`), `traffic.ts` `Traffic` (`load, update, draw, clear, setExtra, struck, cars, max`), `cars.ts`, `rider.ts`, `actor.ts`, `crash.ts`, `camera.ts` (`CamRig`, `CAMS`), `engine.ts` (`Engine`: `setWorld, usePecel, render, mirrors, draw`), `audio.ts` (`Sound`), `settings.ts` (`S, SECTIONS, PRESET, SKIES`), `save.ts` (`P, Placed {t,x,y,z,r,s?,p?}, Layout`), `input.ts` (`ACTIONS, KEYS, PAD, Input`: `bind, capture, rumble`; az `Input.update` felülírja a `c.steer`-t).
- Tervezett: `obstacles.ts` (`set, add, remove, update(dt, t, riders), mods(track): LineMod[], ents(): Ent[] → traffic.setExtra, clear`), `race.ts`, `editor.ts`, `src/ui/*`. Egy lépés sorrendje: bevitel → akadályok → játékos → ellenfelek → forgalom → látvány → kamera → hang → kép.

**Motorok.** `tools/bikes` (`kit.py, parts.py, make.py <id> [--fast], lod.mjs, near.py`); új motort a `public/bikes/index.json`-ba is fel kell venni. Modellezési koordináta: (s mm a hátsó tengelytől előre, h magasság, w oldalra, + = a motoros bal keze). Anyagkódok: 1 fényszóró, 2 hátsó lámpa, 3 féklámpa, 4/5 irányjelző, 6 nappali fény, 7 karbon, 8 műszerfal háttér, 9 ülés, 10 felni, 11 váz; autók: 20 fényezés, 21 üveg, 22 rendszám, 23 második szín, 24 busz úticél. LOD0 125–167 ezer háromszög (Varadero 239 157), l1 kb. 25 ezer, l2 8–10 ezer.

**Világadat.** `.bin` = gzip [u32 fejléchossz][JSON {arrays, meta}][8 bájtra igazított tömbök]. Útosztályok: 0 autópálya, 1 autóút, 2 főút, 3 összekötő, 4 bekötő, 5 besorolatlan, 6 lakóutca, 7 lakó-pihenő, 8 szerviz, 9 földút, 10 ösvény, 11 járda, 12 kerékpárút, 13 ráhajtó, 14 átkötő, 15 vasút, 16 HÉV, 17 patak, 18 part. Fizikai felületek: 0 aszfalt, 1 beton, 2 térkő, 3 kavics, 4 sín, 5 víz, 6 föld, 7 fű, 8 erdő, 9 fa, 10 fém, 11 jég, 12 olaj, 13 homok, 14 sár, 15 gyorsító.
Buktató: a shapely `unary_union(tömb)` mindent egybeolvaszt, páronkénti vágáshoz `cutpairs` (`tools/world/net.py`).

**Kipróbálás.** `?m=<motor>` (játék az adott motorral), `?dev=1`, `?bike=<id>` és `?car=` (nézegető); `window.__game = {g, cm, cam, sky, view(x, z, h, yaw, pitch), ready}`.
Hasznos nézetek [x, z, h, yaw, pitch]: M0-portál [−1893, 691, 1.5, 137, 3], Pécel tábla [1253, −504, 1.6, −101, 0], Kossuth tér [−68, 114, 2.2, −28, −6], Ráday [14, −172, 2.2, −35, −6], buszvégállomás [109, 1330, 2.2, 0, −4], légi [0, 300, 60, −10, −16].
Motorfotók csak nézegetéshez (a játékba és a statisztikába nem kerülhetnek): `https://www.1000ps.com/en-us/model/<szám>/<név>`; Transalp 11389, NX500 12214, R7 10661, S1000RR 3723, Varadero 1711, Africa Twin 9895, CBR600RR 1259, MT-07 7574, Ténéré 9557, R1300GS 12167, Panigale 9182, Low Rider S 15635, Z900 1507, Ninja 500 12220, H2 7921, 125 Duke 6673, 390 Duke 7338, ETZ 250 3851, Hayabusa 26, Street Triple 8884.
Hangmérés (earshot, z): Varadero 4,84; S1000RR 4,03; R7 4,14; robbanás 4,50; üveg 4,21; gyenge: kürt 2,32, teherautó 1,64, autó 0,57, váltás −0,20.
